# Secret Retrieval in Pipelines

## 1. Objectives and Scope

In CI/CD, secret retrieval is the process by which a running job obtains required credentials from a secret management or PAM system at the exact moment they are needed. Credentials may be deployment passwords, artifact repository access tokens, temporary database accounts, or client certificates.

The goal is not merely moving passwords out of the repository. A sound design must also answer: which job is requesting, which secret the job may retrieve, when the secret expires, which process may use it, and how we know access has ended.

Within PAM scope, a pipeline is a machine principal capable of holding special privileges. A production deployment job can modify configurations, release applications, or execute migrations; therefore, its privileges must be controlled just like an automated administrative session.

After this lesson, learners will be able to:

- Distinguish retrieving a secret, injecting a secret into a process, and using a secret at the target system.
- Design job authentication flows using workload identity instead of long-lived bootstrap credentials.
- Scope privileges by repository, workflow, environment, task, and time.
- Handle credential lifecycles, retrieval errors, job cancellations, retries, and cleanup.
- Specify evidence to record without logging sensitive values.

Configurations and pseudocode below illustrate design concepts, not syntax for a specific product.

## 2. Retrieval Is Only One Part of the Access Chain

A complete access chain typically comprises three distinct activities.

| Activity | Question to Answer | Example |
| --- | --- | --- |
| Retrieval | Is the job permitted to receive this credential? | PAM issues deployment credential to an approved job |
| Injection | How is the credential passed to the consuming process? | Wrapper creates a temp config file readable only by the deploy process |
| Use | What operations does the credential permit at the target system? | Release only one service in one namespace |
| Termination | How are privileges and sensitive traces ended? | Revoke lease, delete temp file, and destroy runner |

Retrieval can be done right while injection is done wrong. For example, the broker issues only the exact secret to a valid job, yet the job writes the secret into a file that gets packaged as an artifact. Both initial steps can also be right while target-system permissions are too broad—for instance, a deployment credential holding cluster-wide administrative rights.

Therefore, do not equate "used a vault" with "controlled privileged access."

A useful model is:

~~~text
CI Identity Source → Job identity → PAM/broker → Scoped credential
                                                    ↓
                                            Deployment process
                                                    ↓
                                              Target system

CI logs + authorization decision + lease + target logs
                    → correlated evidence chain
~~~

The intermediary component may be a PAM capability or an integrated service. Not every system uses the exact name "broker," yet authentication, authorization, and auditing responsibilities must be clearly represented.

## 3. The Bootstrap Problem: Who Is Allowed to Unlock the Secret Store?

If a pipeline needs a long-lived token to retrieve all other secrets, risk is merely shifted onto the bootstrap token. If this token is stolen, an attacker can call the secret-issuance service outside a valid job, subject to remaining constraints.

A generally better option is workload identity federation:

1. CI platform issues a signed assertion for the exact job context.
2. Job sends the assertion to a broker with pre-configured trust.
3. Broker validates the assertion and evaluates policy.
4. Broker grants retrieval permission or returns short-lived credentials for valid requests.

The assertion may be an OIDC token or another form of workload evidence. It proves job context according to an issuer trusted by the broker; it does not prove every line of code in the job is safe.

### 3.1. What Needs Verification

The broker must verify at minimum signature, issuer, audience, expiration, and claims used for policy. Merely reading the token payload and trusting its contents is insufficient.

Relevant claims or attributes may include:

- Organization, repository, or project identifier.
- Workflow identifier and trusted workflow definition source.
- Ref or commit associated with the run.
- Trigger event type and change origin.
- Deployment environment and approval context.
- Run, retry attempt, and job identifiers.

Claim names, availability, and exact semantics depend on the CI platform. Use only attributes actually attested by the identity source. Do not assume every platform includes approval results or all of the above attributes in tokens.

If a decision requires data outside the token, the broker must fetch that data from an authenticated source and bind it to the exact run. An environment variable self-set by a script is not approval evidence.

### 3.2. A Valid Signature Does Not Mean Secret Access Is Granted

A token with a valid signature but wrong audience must still be rejected. A token belonging to the right repository yet originating from an untrusted pull request context may also need to be rejected.

For instance, checking only `repository = payment-service` is insufficient if that repository allows running externally contributed code. Production policy also needs to constrain run context, trusted workflows, and release conditions.

Short-lived tokens can still be replayed within their validity window. Limit token exposure, avoid logging tokens, do not pass tokens to steps that do not need them, and apply appropriate binding or replay protection if supported. Never assume a token is automatically single-use.

## 4. Designing Retrieval Permissions Around Exact Tasks

Pipelines should not hold a blanket permission like "read all project secrets." Start from specific tasks.

Example with a payment application:

| Task | Retrieval Privilege | Target-System Privilege |
| --- | --- | --- |
| Build | Dedicated dependency-read credential, if truly needed | Read only the exact dependency repository |
| Publish artifact | Write credential for one artifact repository | Write artifacts into the exact namespace |
| Deploy staging | Staging deployment credential | Modify exact service in staging |
| Deploy production | Production deployment credential | Modify exact service in production |
| Database migration | Dedicated migration credential | Execute approved set of database changes |

Dependency-read credentials do not need to exist during deployment steps. Deployment credentials also should not automatically execute migrations. Separating privileges helps revocation, investigation, and applying risk-appropriate policies.

### 4.1. Selecting Roles from Managed Policy

A weak design lets scripts pass an arbitrary secret path to the broker. When the script is edited, the editor can request secrets from another environment.

A tighter design maps job identity and task to a role on the broker side:

~~~text
Verified job identity
+ requested task
+ allowed environment
        ↓
Role selected by broker
        ↓
Permitted set of secrets and operations
~~~

The client may send a role or resource name per the API contract, yet the broker must independently check whether that name belongs to the job's permitted set. Client-sent values are requests, not granted privileges.

### 4.2. Illustrative Policy

~~~yaml
# Conceptual model, not directly usable for a specific product.
policy:
  action: retrieve-deployment-credential
  trusted_identity:
    issuer: registered-ci-issuer
    audience: pam-deployment-broker
    repository_id: payment-service-id
    workflow_identity: trusted-release-workflow
    deployment_environment: production
  authorization:
    require_trusted_release_context: true
    require_verified_approval_for_this_run: true
    allowed_role: payment-production-deployer
    allowed_target: payment-production
    maximum_credential_ttl: 10m
  audit:
    correlate_by:
      - run_id
      - job_id
      - attempt_id
      - commit_digest
~~~

Conditions like `trusted_release` and `verified_approval` must be implemented using real platform evidence, not self-declared strings. The ten-minute TTL is merely an example; real limits must reflect the task and target system's revocation capabilities.

Protect workflow definitions, broker policies, and deployment code alike. If someone can arbitrarily edit the production workflow and self-trigger it, adding a broker does not eliminate that overly broad release power.

## 5. Retrieval Flow Throughout a Job

A deployment flow can be organized as follows:

1. Verify artifact and release conditions before requesting privileged credentials.
2. Start the job on a runner matching the environment's trust level.
3. Obtain an assertion scoped specifically to the broker's audience.
4. Send the retrieval request over a server-authenticated connection with identity and required correlation info.
5. Broker verifies identity, policy, and role access permissions.
6. Broker fetches a stored secret or generates dynamic credentials at the target system.
7. Job receives credentials along with lifecycle metadata such as expiration time and lease ID if applicable.
8. Wrapper passes credentials to the exact consuming process.
9. Process performs the bounded task.
10. Job requests revocation, deletes temporary data, and exits.
11. Server-side mechanisms handle lingering leases if the job terminates before cleanup.

Each step has distinct responsibilities. If the broker merely returns a stored static password, never describe it as a dynamic account. If the broker only tracks a checkout session, closing the checkout does not necessarily invalidate the password at the target system.

### 5.1. Retrieve Just When Needed

Do not fetch production credentials at the beginning of a pipeline that still has tens of minutes of building and testing ahead. The time credentials sit on the runner lengthens, while many steps have no need for that privilege.

Place retrieval close to the step using it. If a pipeline has multiple independent jobs, each job should authenticate and request its own privileges. Never pass secrets from one job to another via outputs, artifacts, or shared files.

### 5.2. Only Selected Data Proceeds Forward

In the evidence chain, retaining run ID, artifact digest, grant decision, grant time, and revocation outcome may be necessary. Credential values and assertions must not become job outputs.

Lease IDs must also be classified. If a lease ID can be used to perform lease-management operations, do not expose it as a harmless correlation ID. A separate audit reference can be used to link events.

## 6. Distinguishing Static Secrets, Dynamic Credentials, and Short-Lived Privileges

| Type | Characteristics | What Must Be Checked |
| --- | --- | --- |
| Managed static secret | Broker returns a pre-existing value | Rotation, sharing, checkout sessions, and exposure impact |
| Dynamic credential | Provisioner creates credentials per request or lease | Target permissions, TTL, renewal, and actual revocation |
| Short-lived token or certificate | Privileges typically constrained by expiration or conditions | Audience, scope, verification method, early revocation capability |
| Proxied access | Job uses a brokered session | Session limits, activity logging, behavior when proxy disconnects |

Dynamic credentials facilitate per-run isolation, yet do not automatically guarantee least privilege. A temporary account holding admin rights across the entire database remains overly broad.

Similarly, not all short-lived tokens support instant revocation. A token self-validated by the target system can remain accepted until expiration, depending on target mechanisms. Short-lived certificates also do not automatically close established connections.

Three distinct points in time must be understood:

- When the broker stops issuing new credentials.
- When the current credential is no longer accepted by the target.
- When open sessions or connections actually terminate.

These three times may differ. Incident response design must rely on actual behavior, not solely on a TTL number.

## 7. Injection: Delivering Secrets to the Exact Process

After retrieval, the secret must exist somewhere for the client to use it. No injection method can protect against malicious code running at the same privilege level on the runner.

| Method | Considerations | Key Controls |
| --- | --- | --- |
| SDK or in-memory handle | Avoids creating files, yet apps and debuggers can still read it | Narrow process scope and retention duration |
| Temporary file | Fits clients needing config files; risk of collection or leftovers | File permissions, isolated directory, exclude from artifacts, cleanup |
| Environment variable | Easy integration, yet easily inherited or exposed in diagnostics | Pass only to needed child process, never dump environment |
| Standard input | Avoids CLI arguments if client supports it | Do not log input stream, avoid passing through untrusted tools |
| Proxy or agent | Can reduce handing raw secrets to jobs | Control sessions, runner identity, and agent call permissions |

### 7.1. Avoiding Common Leakage Channels

Never put secrets into:

- Command-line arguments when tooling supports safer input methods.
- URLs, query strings, or filenames.
- Step outputs, job outputs, or error messages.
- Artifacts, caches, container images, or workspace directories to be packaged.
- Test reports, HTTP traces, core dumps, or diagnostic bundles.
- Commands printed by shell tracing.

Masking is a log-leakage reduction layer, not a security boundary. Transformed, split, or encoded values may not be masked as expected. Malicious code in a job can also exfiltrate secrets externally without touching logs.

With temporary files, file permissions help only when other users and processes lack equal or higher privileges. Deleting files after use cannot undo a secret that was already copied or transmitted externally.

### 7.2. Wrappers Must Constrain Child Process Environments

Instead of placing secrets into the global environment of the entire job, a wrapper can construct a minimal environment solely for the deployment process. Build, test, and reporting steps must not inherit credentials automatically.

If the deployment tool invokes plugins, hooks, or extra scripts, those components also lie within reach of the secret. Account for the full child-process chain, not just the first program invoked.

## 8. Lifecycle Management Pseudocode

The example below illustrates a wrapper's responsibilities. Function names are conceptual, not an existing API.

~~~text
function deployApprovedArtifact(context):
    assertTrustedArtifact(context.artifactDigest)

    credential = NONE
    temporaryInput = NONE
    deploymentResult = FAILURE

    try:
        assertion = requestWorkloadAssertion(
            audience = "pam-deployment-broker"
        )

        credential = broker.retrieve(
            identity = assertion,
            requestedAction = "deploy-payment-production",
            correlation = {
                run: context.runId,
                job: context.jobId,
                attempt: context.attemptId,
                artifact: context.artifactDigest
            },
            deadline = context.retrievalDeadline
        )

        discardAssertionReference()

        requireCredentialLifetimeForStart(
            credential.expiresAt,
            context.minimumStartWindow
        )

        temporaryInput = createPrivateConsumerInput(
            secret = credential.value,
            locationOutsideWorkspace = true
        )

        deploymentResult = runDeployment(
            artifactDigest = context.artifactDigest,
            credentialInput = temporaryInput,
            boundedRuntime = context.deploymentDeadline,
            sanitizedEnvironment = true
        )

    finally:
        try:
            if credential exists:
                requestRevocationWithBoundedRetry(
                    credential.managementReference
                )
        finally:
            removeTemporaryInputIfPresent(temporaryInput)
            discardCredentialReferences()
            reportLifecycleOutcomeWithoutSensitiveValues()

    return deploymentResult
~~~

This pseudocode must be augmented in real implementations:

- Never include assertions or secrets in exceptions, telemetry, or serialized objects.
- Enforce timeouts on retrieval, target operations, and cleanup.
- Keep deployment outcome separate from revocation outcome; cleanup failures must not vanish inside success logs.
- Ensure cleanup is still attempted if temp file creation or client invocation fails.
- Provide server-side TTL or reaper mechanisms for cases where the runner loses power, is killed, or fails to run `finally`.
- Minimize in-memory value retention, while not claiming every copy can be wiped in garbage-collected runtimes.

No `finally` block is guaranteed to run when a runner host dies. That is why privilege termination mechanisms independent of the job are required.

## 9. TTL, Renewal, Retries, and Idempotency

### 9.1. Choose TTL by Task, Not Convenience

TTL should cover the expected task plus a controlled buffer, yet should not be extended simply because the pipeline has many unprivileged steps.

For instance, if deployment typically takes four minutes, evaluate client initialization, clock skew, and reasonable slowdowns when selecting TTL. If a job may run for hours, split the task or design bounded renewals instead of issuing a very long credential upfront.

The client should stop before starting an operation if remaining lifetime fails to meet the defined minimum start window. Never auto-switch to a long-lived credential when a short-lived one is insufficient.

### 9.2. Renewal Is a Subsequent Authorization Decision

Renewal should not be an infinite loop simply because the job still holds a lease ID. Define:

- Whether the lease supports renewal.
- Maximum permitted total duration.
- Conditions that revoke continuation rights.
- Identity or evidence required for renewal requests.
- Behavior when renewal is denied mid-operation.

For operations that cannot be aborted arbitrarily, design bounds and recovery within the operation itself. Do not let credential extension needs substitute for transaction management or consistency at the target system.

### 9.3. Retrieval Retry Differs from Deployment Retry

A timed-out credential issuance request may already have been processed by the broker. Uncontrolled retries can spawn multiple credentials or leases.

If the service supports idempotency keys, bind keys to identity, request type, and corresponding attempt. The service must also reject content conflicts on the same key. If unsupported, manage orphaned credentials and cap retries; never assume every timeout means nothing was issued.

Similarly, a timed-out deployment does not mean the deployment did not occur. Before rerunning migrations or releases, inspect target state and operation idempotency.

On authorization denial errors, never iterate through broader roles. Retries suit transient errors; policy changes require a separate decision with evidence.

## 10. Runners, Source Code, and Trust Boundaries

A compromised runner can read credentials it legitimately receives. Therefore, retrieval design must accompany execution environment design.

### 10.1. Separate Untrusted Jobs from Privileged Jobs

Jobs running external pull request code must not receive production secrets. Nor should such jobs be permitted to plant scripts or executables that a production job will later run in a shared workspace.

Splitting into two jobs helps only if data boundaries between them are controlled. Artifacts passed to deployment steps require appropriate provenance, integrity, and release-condition verification.

A trusted deployment job should consume verified artifacts and protected deployment procedures. Avoid retrieving production credentials and then running arbitrary scripts fetched from mutable untrusted sources.

### 10.2. Ephemeral vs. Long-Lived Runners

Per-job ephemeral runners reduce leftover data and opportunities for one job to plant persistence for the next job. However, they do not stop secrets from being stolen within the current job.

Long-lived runners require particular attention to:

- Execution accounts and host administrative rights.
- Leftover workspaces, temp directories, caches, and background processes.
- Container runtimes, control sockets, and host-mounted volumes.
- Access channels to host metadata or underlying machine identities.
- Multiple jobs sharing a single security boundary.

Containers do not automatically create a strong boundary if a job holds host admin rights or container-socket access. Secrets should not be protected solely by believing "each step runs in a container."

### 10.3. Third-Party Components

Third-party actions, plugins, or tools in a step holding secrets can read secrets at the process's privilege level. Govern sources, trusted versions or digests, and restrict components running in privileged jobs.

Do not supply secrets merely so a step can generate reports or send notifications. Place such steps outside credential-holding process scopes whenever design allows.

## 11. Handling Failures Without Expanding Privileges

| Scenario | Appropriate Behavior | Evidence to Retain |
| --- | --- | --- |
| Unable to obtain workload identity | Halt privileged step | Run/job, error type, timestamp |
| Assertion has wrong issuer, audience, or expired | Deny retrieval | Standardized reason, do not retain token |
| Insufficient permissions under policy | Halt, do not try broader roles | Requested role, policy decision reference |
| Broker temporarily unavailable | Bounded retry then halt | Attempt count, timeout, error code |
| Credential lacks sufficient remaining lifetime to start | Re-request or halt per contract | Expiration and decision, do not log value |
| Job canceled | Attempt cleanup, rely additionally on server-side mechanisms | Revocation outcome or unknown status |
| Revocation failed | Record incomplete lifecycle, alert per procedure | Protected credential reference, target, expiration |
| Suspected secret exposure | Block new issuance and handle active target privileges | Impact scope and event sequence |

Fail closed here means missing evidence or denied authorization prevents running the privileged step. It does not mean skipping recording and recovering a partially executed deployment.

If a break-glass path exists, it must be a separately governed workflow with an accountable owner and evidence. Never embed a fallback password in the pipeline to automatically bypass broker errors.

## 12. Logging and Audit Evidence

A useful retrieval record connects job identity to granted privileges and target-system behavior without containing values usable for access.

Example scrubbed record:

~~~json
{
  "event": "pam.credential.issue",
  "run_id": "run-8421",
  "job_id": "deploy-production",
  "attempt_id": "attempt-1",
  "artifact_digest": "sha256:example-artifact-digest",
  "requested_action": "deploy-payment-production",
  "authorized_role": "payment-production-deployer",
  "target": "payment-production",
  "decision": "allow",
  "audit_reference": "audit-5832",
  "expires_at": "2026-01-01T10:10:00Z"
}
~~~

The digest and timestamp above are illustrative data. Actual records should add policy ID or version, verified approval outcome, credential type, and target-side correlation info if available.

Never log assertions, access tokens, refresh tokens, passwords, private keys, or full retrieval responses. Also never enable HTTP debug logging assuming CI log redaction will protect every trace store.

Events to link into a chain:

~~~text
Approval → job authentication → authorization decision → credential issuance
         → target operation → revocation/expiration → job completion
~~~

"Job succeeded" does not prove credentials were revoked. "Sent revoke request" also does not prove the target invalidated credentials or closed related sessions. Clearly record verified outcomes alongside unknowns.

Logs and audit references can also contain sensitive infrastructure details. Read permissions and retention periods are part of audit design.

## 13. Practical Scenario: Deployment and Migration

A team has a job using a shared `automation-admin` account for build, deploy, and migration. Passwords are fetched from a vault yet kept in environment variables across the entire job. The job downloads an additional reporting tool after deployment.

This design has three major issues: overly broad bundled privileges, multiple steps receiving unnecessary secrets, and downloaded components gaining opportunities to access credentials.

The design can be refactored by task:

1. Build job holds no production credentials and produces an artifact with a digest.
2. Trusted deploy job verifies the artifact and run approval conditions.
3. Broker issues a deploy role scoped solely to the exact production application.
4. Wrapper passes credentials to the deploy process, then revokes.
5. If migrations are needed, a step or job receives separate migration privileges per policy.
6. Reporting receives only scrubbed status and audit references.

Separating deploy and migration roles does not mandate two separate approvals in every system. What matters is that privileges, conditions, and accountabilities are explicitly defined rather than accidentally giving every step identical admin power.

If migration fails after deployment completes, evaluate application and database state. Never resolve it by spontaneously requesting a broader credential to retry.

## 14. Scenario: Job Cancellation with Still-Valid Credentials

Suppose a job receives a dynamic credential with a ten-minute TTL. After two minutes, the runner loses connectivity. The cleanup step never runs.

The following states can occur:

- Broker knows the lease still exists, yet does not know how far the task progressed.
- Credentials may remain accepted by the target until expiration or revocation.
- An already-opened connection may have a lifecycle distinct from the initial credential.
- A rerun might mint a second credential and duplicate operations.

Design must handle abandoned leases, detect lost jobs or runners, and verify revocation behavior at the target. On rerun, inspect deployment state rather than relying on the absence of a success log.

If static secrets are used, checkout TTL does not limit password lifespan on its own. Depending on policy and integration capabilities, rotation, session blocking, or other target-side measures may be needed. Any change must consider legitimate consumers sharing the credential.

## 15. Design Practice Exercise

### 15.1. Prompt

A pipeline includes build, integration test, artifact publish, and production deploy. Pull requests from forks also run tests. The system supports workload identity and a broker issuing leased deployment credentials.

Design the retrieval flow so that:

- Tests from forks cannot obtain production credentials.
- The publish step only has write permission to the exact artifact repository.
- Deploy uses only verified artifacts.
- Canceling a job does not leave credentials valid indefinitely.
- Logs suffice to link approval, run, and target activity.

### 15.2. A Compliant Approach

Separate untrusted test jobs from jobs with write or deploy privileges. Do not share runners or workspaces in ways that allow tests to plant code executed in privileged steps.

The broker issues distinct publish and deploy roles. Role selection relies on verified identity and policy conditions. The deploy role is valid only in protected production release contexts, with approval evidence bound to the exact run.

Deploy verifies the artifact before retrieval. Credentials are issued close to time of use, injected into the deployment process, and never emitted as outputs or artifacts. The job attempts revocation on completion; TTL and server-side lease handling bound leftover credentials if the job is lost.

The system records run ID, job ID, attempt ID, artifact digest, policy decision, audit reference, target, and lifecycle outcome. Target-system logs are correlated via issued identifiers or sessions when integration permits.

### 15.3. Verification Tests in a Test Environment

| Test | Expected Result |
| --- | --- |
| Production request from fork context | Broker denies; no credential issued |
| Assertion sent with wrong audience | Authentication fails |
| Using publish role to request deploy privilege | Policy denies |
| Cancel job after credential issuance | Cleanup attempted or lease handled by server-side mechanism |
| Broker unavailable | Job performs bounded retries then halts privileged step |
| Timeout during credential issuance | Does not create unbounded leases via uncontrolled retries |
| Client prints error | No secrets or assertions in logs, outputs, or artifacts |
| Revocation while client is connected | Target behavior accurately recorded for credentials and open sessions |

This is a test plan for executing the practice exercise, not results already run. With real secrets, test only within permitted scope and avoid putting sensitive values into evidence.

## 16. Self-Check Questions

**1. Why doesn't moving passwords into a vault solve all pipeline risks?**

Because jobs can still request overly broad privileges, transmit secrets over leaky channels, or run untrusted code after receiving secrets. Job identity, target permissions, injection, and privilege termination must all be controlled.

**2. Is a validly signed assertion enough to retrieve production credentials?**

No. You also need valid issuer and audience, valid expiration, plus authorization conditions bound to trusted job context.

**3. Why shouldn't job outputs be used to pass credentials to the deploy job?**

Outputs create extra storage and transmission surfaces, widen access reach, and blur consumer identity. The deploy job should authenticate independently and receive its own exact privileges.

**4. Is deleting a credential file equivalent to revoking?**

No. Deleting a file handles only a local copy. Revocation or expiration must make access unacceptable at the target; already-opened sessions may require separate handling.

**5. Why must in-job cleanup be paired with server-side mechanisms?**

Because runners can be killed, lose power, or drop connectivity before cleanup runs. TTL, lease reapers, and server-side revocation create limits that do not depend solely on job cooperation.

**6. Does log masking prevent malicious code from stealing secrets?**

No. Malicious code can transform values or exfiltrate them externally. Masking reduces one observable leak vector; code and runner trust boundaries determine who can read secrets.

## 17. Key Takeaways

Secure secret retrieval starts with a verified job identity and a specific authorized task. Credentials must hold narrow privileges, live briefly, and reach only the exact consuming process.

The lifecycle does not end when the API returns a secret. Injection, retries, job cancellations, revocation, and open target-system sessions all require management. Sound evidence connects that entire chain without becoming a second secret store.
