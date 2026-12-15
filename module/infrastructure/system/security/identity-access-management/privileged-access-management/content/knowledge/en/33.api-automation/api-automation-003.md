# Automation identity

## Lesson objectives

In the **API and automation** chapter of the **Privileged Access Management (PAM)** module, an automation identity is the identity an automated process uses to be authenticated, authorized, and held accountable for its operations. This identity may represent a running workload, a controller, a pipeline, or a scheduled task. It is not another name for a shared password used by every script.

After this lesson, you will be able to:

- Distinguish automation identity, authentication credentials, granted privileges, and execution sessions.
- Design the path from workload evidence to time-bounded privileged access.
- Choose appropriate identity boundaries for pipelines, applications, and infrastructure.
- Control credential lifecycle, privilege revocation, and audit evidence.
- Analyze common failure scenarios without turning machine accounts into administrative backdoors.

The scope of this lesson is controlling privileged access of automation to administrative accounts, services, and sensitive infrastructure. The configurations and protocols below are illustrative models, not configurations to drop directly into a specific PAM product.

## 1. Why does automation need a separate identity?

Suppose the operations team has an application deployment script. Initially, the script author uses their own administrative account to run it. Later, the password is placed into the CI system's variable store so jobs can run overnight. Multiple repositories share that variable, and some scripts are also copied onto administrative hosts.

When an unauthorized change occurs, logs only record the script author's account. You cannot tell whether the change was performed directly by that person, which pipeline caused it, or where the credential was copied. When that person leaves the company, disabling their account may break deployments. If the account is kept active to avoid disruption, the organization continues maintaining an identity without a proper owner.

A well-designed automation identity separates those relationships:

- Humans own, approve, and maintain the automation.
- The workload has its own identity when it runs.
- Policies determine what that workload is allowed to do.
- Credentials or tokens prove identity or carry privileges for a bounded period.
- Logs link operations to the workload, run, and accountable owner.

What matters is not prefixing an account name with `svc-`. The goal is to build a verifiable chain of trust: **who is accountable, which workload is running, what privileges were granted, what operations occurred, and whether the privileges have ended**.

## 2. Four concepts that should not be merged into one

| Concept | Question answered | Example |
|---|---|---|
| Identity | Which principal is requesting access? | Workload deploying the payment service to production |
| Authenticator or credential | What proof does the principal present? | Signed token, certificate, or a managed secret |
| Authorization or grant | What is the principal allowed to do on which resource? | Restart a service in a specific cluster |
| Execution or session | What is the specific instance of privilege use? | Deployment run `run-7f21` at an approved time |

An identity can exist for years in a managed directory, while each of its credentials lives for only a few minutes. Conversely, a secret might be used for years even as the workloads using it constantly change. Identity lifetime and credential lifetime are two distinct quantities.

An identity name alone also creates no trust. If a script sends the string `identity=prod-deployer` in a request, that is merely a self-assertion. The system must verify proof issued by a trusted source and map that proof to an identity per policy.

### 2.1. Automation identity and service account

A service account is usually an account representation inside a specific system, such as a database, operating system, or application account. Automation identity is a broader concept describing the identity of an automated actor and how it is governed.

A workload may authenticate using a federated identity and then receive a credential for a service account on the target system. In that model, two principals must be tracked:

1. The source identity of the workload.
2. The target account the workload is permitted to use.

If the target system only logs the target account, PAM or a proxy must store the mapping between the two principals. The mere fact that a vault returned a password does not prove which commands were actually executed on the target.

### 2.2. Automation identity and personal accounts

Personal accounts serve a human; authentication flows can involve interactivity, personal devices, and MFA. Unattended automation should not rely on a human confirming MFA for each startup or saving a personal login session.

Automation lacking an MFA code prompt does not mean strong authentication can be skipped. Workload evidence, environment-bound keys, issuer verification, and privilege restrictions must form an appropriate control chain for machine actors.

Human approval can still be a condition for granting privileged access. That is a separate authorization step, not an act of emulating a human user so automation can log in.

## 3. Partitioning identities by risk boundary

A common mistake is creating an `automation-admin` account and assigning it to every job. This approach is convenient initially, but makes a single compromised workload an entry point into many systems.

Consider the following dimensions when defining identity boundaries:

| Separation dimension | Design question | Risk if merged too broadly |
|---|---|---|
| Function | Do deployment jobs and backup jobs need the same privileges? | A read-only job may gain write privileges |
| Environment | Does development share an identity with production? | Experimental code becomes a path into production |
| Application or data domain | Do services share the same owner and sensitivity? | One incident spreads to unrelated data |
| Code source and workflow | Who can modify the code running under this identity? | Repository write access turns into administrative privilege |
| Execution location | Do shared runners provide sufficient isolation? | Another job may grab leftover credentials |
| Administrative domain | Does it cross tenants, cloud accounts, or admin domains? | Breaks control boundaries between organizational units |

There is no need to create a new persistent identity for every single run. A logical identity can remain stable by function while issuing short-lived credentials bound to the run ID. That keeps the identity inventory manageable while keeping each run's activity individually traceable.

Nor should identities be split mechanically. If thousands of identities share identical policies without clear owners, the organization merely trades one over-privileged account for an unmanageable directory. Boundaries should reflect differences in privilege, trust source, owner, or compromise impact.

### Example of reasonable boundaries

A payment system might use three logical identities:

- `payment-build-dev`: builds and tests in the development environment.
- `payment-deploy-prod`: deploys approved artifacts into a production scope.
- `payment-backup-prod`: creates scheduled backups with privileges distinct from deployment.

Belonging to the same team is no reason for all three to share credentials. Owning team is a governance attribute; permission set is a security decision for each workload.

## 4. The identity inventory is the starting point of PAM

PAM cannot effectively govern automation that the organization does not know exists. Every identity with privileged access should have a minimal record.

The example record below illustrates design only:

```yaml
identity:
  id: payment-deploy-prod
  kind: workload
  purpose: Deploy approved payment artifacts
  business_owner: payments-platform
  technical_owner: release-engineering
  environment: production

trust:
  issuer_ref: approved-ci-issuer
  subject_binding_ref: payment-production-workflow
  audience: pam-token-exchange
  allowed_runner_pool: production-isolated

access:
  policy_ref: payment-prod-deployment
  target_scope: payment-production-cluster
  interactive_login: prohibited
  standing_privileged_membership: prohibited

lifecycle:
  review_interval_days: 90
  maximum_grant_duration_minutes: 15
  retirement_condition: production-workflow-removed
```

The numbers in the example are hypothetical for discussion. Review cycles and privilege durations must be based on the task, sensitivity, revocation capability, and operational capacity of the real system.

The record should also answer the following questions:

- Who is permitted to modify workflows, source code, images, and authorization policies?
- Where are credentials issued and in which locations can they appear?
- Which target accounts is the identity permitted to access?
- What happens when the owner changes or stops responding?
- What are the emergency disablement and operational recovery procedures?
- Which logs prove that privileges were used and have ended?

"Managed by DevOps team" is too broad if there is no accountable point of contact and backup. An active identity with no valid owner is control debt that must be addressed.

## 5. Trust chain from workload to target system

An access flow can be visualized as follows:

```mermaid
sequenceDiagram
    participant W as Workload
    participant I as Trusted issuer
    participant P as PAM or access broker
    participant A as Approval system
    participant T as Target system

    W->>I: Request evidence for running workload
    I-->>W: Short-lived assertion with audience
    W->>P: Assertion + requested operation + scope
    P->>P: Verify evidence and evaluate policy
    opt Task requires approval
        P->>A: Request scoped, time-bound approval
        A-->>P: Approval decision
    end
    P-->>W: Bounded grant or credential
    W->>T: Execute permitted operation
    T-->>P: Events or reconciliation results
    P->>P: Expire, revoke, and store evidence
```

This is a logical model. In a proxy-based deployment, the workload may never receive the target account credential; the proxy holds the credential and establishes the connection. In another model, the broker issues credentials directly to the workload. Each option has different risk boundaries.

### 5.1. Validating input evidence

If signed tokens or similar assertions are used, the broker must perform checks appropriate to the chosen protocol and configuration, such as:

- Valid signature from a pre-configured issuer.
- Verification key selected by trust rules, not from an arbitrary request-supplied URL.
- Audience matching the broker's token-exchange purpose.
- Appropriate issued-at, not-before, and expiration timestamps.
- Subject and source attributes mapped per policy.
- Algorithm and format within the permitted set.
- Replay protection or proof-of-possession binding if required by the design.

Audience prevents a token meant for one service from being used at another. Audience alone does not prove the workload has permission to deploy; it is just one condition in the verification process.

Never decode a payload and immediately trust its claims. Token contents can be read without ever having been authenticated.

### 5.2. Verified attributes must be strong enough

A condition like "repository named payments" is usually insufficient. It may be necessary to combine a stable repository identifier, owning organization, protected workflow, environment, event type, and change-control conditions.

In particular, distinguish:

- Claims generated by the issuer from verified state.
- Values injected by the workflow or code running inside the job.
- Values self-asserted in the request sent to the broker.

If an untrusted pull request can self-declare `environment=production`, the broker must not treat that string as production environment proof. Authority to modify policy input data is a critical part of the threat model.

### 5.3. The broker is also a privileged system

A broker may hold root credentials or the authority to generate dynamic credentials. Therefore, it must be protected like administrative infrastructure:

- Separate broker administration privileges from workload execution privileges.
- Restrict network access and key store permissions.
- Control changes to policies, issuer configuration, and target account mappings.
- Retain audit trails of administrative operations.
- Test recovery and revocation in case the broker is compromised.

Putting every secret into a broker does not eliminate risk; it concentrates risk so it can be managed with tighter controls.

## 6. Choosing an appropriate authentication mechanism

Not every system supports the same mechanism. Designs should prefer workload-bound evidence and minimize long-lived secrets where possible, while maintaining clear governance for legacy systems.

| Mechanism | Strengths | Conditions and limits to understand |
|---|---|---|
| Platform identity or workload federation | Can avoid distributing long-lived bootstrap secrets to every job | Issuer, subject, audience, runner boundaries, and exchange conditions |
| Certificates or asymmetric keys | Useful when proof of key possession or mutual authentication is required | Private key protection, renewal, revocation, and certificate issuance source |
| Static secrets in a vault | Can integrate with legacy target systems | Bootstrap, secret read permissions, rotation, and locations where secrets are copied |
| Accounts used by a broker via proxy | Workload may avoid receiving target credentials | Broker privileges, operation scope, direct access paths, and correlation logs |

"Passwordless" does not mean "credential-less." Private keys, tokens, and session cookies can all become bearer capabilities. A copied bearer token can be used by whoever holds it within the token's limits, unless additional appropriate bindings are in place.

Nor can any mechanism compensate for a workflow permitted to run arbitrary code under overly broad privileges. If an attacker controls a legitimate workload during an access window, the system must limit blast radius via scope, lifetime, operation restrictions, and change control.

### 6.1. The bootstrap problem

A script needs a secret to log into the vault, yet the vault login secret is stored next to the script. In that case, the vault has not solved the initial weakness.

Solutions can include platform-issued identities, keys protected within the execution environment, or controlled workload registration mechanisms. If a bootstrap secret is unavoidable, restrict its permissions strictly to retrieving the exact credential, limit where it can be used, schedule rotation, and monitor access.

Do not hide a bootstrap secret in a separate repository and treat that as sufficient control. Anyone who can read that repository gains the same authentication capability.

## 7. Least privilege, JIT, and JEA for automation

For automation, "needs admin permissions to run" is usually an insufficiently detailed description. Break the task down into target operations.

For example, deploying an application might require:

1. Reading an approved artifact.
2. Updating one group of deployment resources.
3. Checking rollout status.
4. Rolling back to a previous version within a defined scope.

Not every step needs permission to read secrets across the entire system, create administrative accounts, or modify IAM policies.

### 7.1. Permissions by operation, resource, and condition

An illustrative policy can be expressed as follows:

```yaml
policy:
  identity: payment-deploy-prod
  allow:
    actions:
      - deployment.read
      - deployment.update
      - rollout.status.read
    resources:
      - payment-prod/application/payment-api
    conditions:
      approved_artifact_required: true
      change_reference_required: true
      maximum_duration_minutes: 15
      production_runner_required: true
  deny:
    actions:
      - identity.create
      - role.assign
      - secret.export
      - audit.disable
```

This is an illustrative language. Action names do not represent any vendor's API. A real policy only takes effect if the enforcement system understands and applies those limits; writing a condition in YAML does not enforce a control by itself.

Action lists must also be evaluated for indirect escalation. For example, permission to modify the code of a service running under a very powerful account can lead to exercising that service's privileges. "No permission to assign roles" is insufficient to conclude escalation is impossible.

### 7.2. JIT: privileges appear when needed

Just-in-time access reduces the lifetime of privileged access. The workload receives privileges after conditions are satisfied and loses them when the task completes or expires.

At least four lifetimes must be distinguished:

- Lifetime of the assertion used to authenticate the workload.
- Lifetime of the grant issued by the broker.
- Lifetime of the target credential.
- Lifetime of the session or job already started on the target.

An expired assertion does not necessarily revoke a previously issued credential. An expired credential does not certainly terminate an already-authenticated session, depending on target system behavior. A remote job started within a valid window may keep running after the grant expires.

Therefore, JIT design must determine what actually ends privilege on the target, how sessions are revoked, and how still-running tasks are handled.

### 7.3. JEA: just enough capability to complete the task

Just enough administration aims to reduce the capability granted. Instead of granting an unrestricted administrative shell, expose a narrow operational API or a set of actions with validated parameters.

For instance, a `restartPaymentService` endpoint that verifies identity, environment, and service name can be easier to constrain than permission to run arbitrary command strings. However, a narrow endpoint can still be dangerous if parameters allow command injection, arbitrary path selection, or calls to out-of-scope resources.

If restricting by command, evaluate the invoked program, arguments, config files, environment variables, loaded scripts, and write permissions on those components. Blocking a few character strings in a command is not a solid privilege boundary.

## 8. Approvals for automation must bind to specific requests

Not every run requires direct human approval. Policies may allow automatic execution for low-risk, repeatable, narrowly scoped tasks. High-impact operations may require approval from an authorized person or change-management system.

An approval decision should bind to meaningful attributes:

- Identity and intended run.
- Environment, resource, and operation set.
- Controlled artifact or inputs.
- Time window.
- Change reference and approver.
- Policy version used to make the decision.

If the approver accepts deploying artifact A, but the job swaps in artifact B before running, the old approval should no longer qualify. The broker must re-verify critical attributes at grant-issuance time.

A ticket ID is not a credential. Simply sending a ticket-like string does not prove the request was approved, is still valid, or matches the scope. Status must be fetched from an authoritative source or a properly protected approval decision must be verified.

Separation of duties must also consider permission to modify automation. Someone permitted to modify code running under a privileged identity while also self-approving runs can control the entire execution path.

## 9. End-to-end example: production deployment pipeline

### 9.1. Context

The Payments team deploys a service into production. The task is only permitted to update resources of that service and read rollout status. It must not modify identities, read all secrets, or operate on other applications.

The initial design used a shared administrative account. The new design has:

- Logical identity `payment-deploy-prod`.
- Production runners isolated from untrusted jobs.
- Workload evidence from an approved issuer.
- Policies granting access for the exact environment and resource.
- Time-bounded credentials or connections through the broker.
- Evidence linking run, grant, and target operations.

### 9.2. Illustrative authorization request

```json
{
  "request_id": "req-9d31",
  "run_id": "run-7f21",
  "requested_operation": "deploy",
  "target": "payment-prod/application/payment-api",
  "artifact_digest": "sha256:example-approved-artifact",
  "change_ref": "CHG-2048",
  "requested_duration_seconds": 600
}
```

The request does not contain self-asserted claims to substitute for authentication. The broker derives the real identity from verified proof, then compares the request against policy. `requested_duration_seconds` is also just a request; the broker decides the granted duration.

The illustrative digest is an artifact identifier, not a secret. Still, the broker must verify that the artifact relates to an approval decision and a trusted source. An arbitrary digest does not prove the artifact is safe or approved.

### 9.3. Decision and execution

The flow can be expressed in pseudocode:

```text
claims = verify_workload_assertion(
    trusted_issuer,
    expected_audience,
    accepted_time_window
)

identity = map_verified_claims_to_identity(claims)
policy = load_effective_policy(identity)

assert request.target is within policy.allowed_targets
assert request.operation is allowed by policy
assert runner_context satisfies policy
assert approval is valid for this artifact, target and time

grant = create_bounded_grant(identity, request, policy)
record_grant_decision(grant, run_id, approval_reference)

try:
    execute_bounded_operation(grant, approved_artifact)
    record_target_result(run_id, grant.id)
finally:
    request_grant_cleanup(grant.id)
    record_cleanup_attempt(grant.id)
```

The `finally` block only illustrates cleanup on the normal execution path. If the runner is terminated abruptly, cleanup code may not run. Therefore, TTLs and a server-side reconciler detecting overdue grants or leftover temporary resources are required.

"Cleanup requested" and "successfully revoked" are two different states. Do not record successful revocation merely because the request was sent.

### 9.4. Cases that must be denied

With the same logical identity, the request must be denied if:

- The job originates from a source context that fails policy.
- The artifact differs from the approved artifact.
- Additional permissions to edit roles or export secrets are requested.
- The resource belongs to another application.
- Approval has expired.
- Evidence has the wrong audience or fails verification.
- Runner conditions are no longer satisfied.

Denial logs must sufficiently explain the decision without exposing tokens, private keys, passwords, or secret contents.

## 10. Managing credentials during execution

Short-lived credentials can still leak within their validity window. The runtime environment must limit the places where credentials appear.

### 10.1. Locations prone to exposing credentials

- Printing all environment variables for troubleshooting.
- Placing tokens in observable command-line arguments.
- Enabling trace modes that expose authentication headers in logs.
- Saving config files into the workspace and uploading the workspace as an artifact.
- Generating crash dumps or memory snapshots.
- Keeping credentials in caches shared across multiple jobs.
- Putting secrets into URLs logged by proxies.

All credential-passing channels carry trade-offs. Environment variables, temporary files, and memory are not automatically safe; choices must reflect isolation models, process-inspection rights, and tool behavior.

Minimize lifetime, restrict file or process permissions, avoid writing to disk unnecessarily, and clean up resources upon completion. Deleting a file does not guarantee the data never appeared in caches, logs, snapshots, or artifacts.

### 10.2. Log masking is only a supporting layer

Masking known secret strings in logs is helpful, but cannot guarantee detection of every encoded, truncated, or transformed variant of a secret. Workflows should not rely on "just print it and the system will mask it."

Logs from clients, brokers, proxies, target systems, and telemetry collectors must all be reviewed. An application that avoids printing tokens can still have them exposed by a proxy with debug headers enabled.

### 10.3. Caches must respect identity and privilege lifecycle

If caching tokens is needed to reduce load, cache keys must accurately distinguish identity, audience, scope, environment, and relevant conditions. Never reuse a previous job's token for the next job simply because both ran on the same runner.

When a token nears expiration, the workload should request a new token under current authentication and authorization processes. Unlimited renewal via self-renewal permissions can turn short-lived credentials into effectively standing access.

## 11. Rotation and privilege revocation

### 11.1. Rotation does not equal immediate revocation

Changing a password may prevent new logins with the old password, but an open session may stay active. Revoking a token at the broker may not affect a token that a target system only verifies offline until it expires.

Each mechanism must be mapped:

| Object | Required action | Evidence to verify |
|---|---|---|
| Source identity | Disable or block mapping | New privilege requests are denied |
| Grant at broker | Revoke grant | Revocation status is confirmed |
| Target credential | Rotate, revoke, or wait for controlled expiry | Old credential cannot be used for new access |
| Active session | Terminate session when supported by system | Session has ended at enforcement point |
| Tasks created at target | Cancel, isolate, or continue per operational decision | Actual task state is confirmed |

Not all systems share identical revocation capabilities. Where immediate revocation is impossible, designs must reflect remaining exposure windows and apply TTLs, network restrictions, or compensating mitigations.

### 11.2. Rotation for static secrets

For legacy systems, rotation may require coordination between a vault and multiple consumers. Procedures should define the authoritative source, update sequence, consumer verification, and old credential revocation point.

Some systems support overlapping two credentials to reduce disruption; others allow only one credential at a time. Do not apply the same strategy to every target.

If rotation fails, do not automatically revert to an old secret suspected of compromise just to keep jobs running. Controlled recovery, clear status, and accountable ownership are required.

### 11.3. Dynamic credentials

Dynamic credentials can be created per run with appropriate lifetimes and scopes. The benefit is reducing sharing and strengthening attribution to specific grants.

In return, control the broker's authority to create accounts or leases, limit the number of temporary resources, handle failed cleanups, and reconcile leftover target accounts. "Automatically created" does not mean "will automatically disappear."

## 12. Safe operation under errors, retries, and concurrency

Automation often retries to improve reliability. For privileged access, retries can duplicate grants or repeat dangerous operations.

### 12.1. Safe repeatability

An authorization request should have a correlation ID and appropriate duplicate-prevention mechanism. When the same request is resent due to a lost response, the broker must know whether it is resuming the prior request or creating a new grant.

Idempotency keys do not replace authorization checks. The broker must still verify the resending caller's identity, request contents, expiration, and applicable policy. Never let one party retrieve another's grant result just by guessing a request ID.

Target operations also require repeatability analysis. "Update desired state" behaves differently from "create another admin account." HTTP-layer retries do not guarantee business operations are not duplicated.

### 12.2. Concurrency

Two jobs might attempt to deploy or rotate the same credential simultaneously. Designs need coordination when operations conflict, such as timed leases, state versioning, or rules permitting only one task to modify a resource at a time.

Never let job A revoke a credential that job B is still authorized to use simply because both share a target account. If legacy systems force shared accounts, document distribution, rotation, and tracing under concurrency clearly.

### 12.3. Broker or issuer unavailable

If identity cannot be verified or policies evaluated, new privileged tasks should follow designed failure behavior. Never fail over to a shared administrative account as a hidden fallback.

Availability can be improved through redundancy, bounded caching, and recovery procedures. Emergency access requires a separate break-glass flow with clear scope, lifetime, accountable individuals, and post-incident review.

### 12.4. Partial failures

A classic scenario:

1. Broker creates target credential successfully.
2. Response back to runner is lost.
3. Runner retries.
4. Broker creates a second credential.
5. Job cleans up only the second credential.

The first credential may persist unused or untracked. Handling this requires durable request state, server-side reconciliation, and target-side lifetime limits where possible.

Reconciliation must rely on actual state, not assumptions that the client flow completed.

## 13. Logs and audit evidence

For automation, screen recording often fails to capture full activity. Many tasks only call APIs. Evidence must focus on authorization decisions, structured requests, target outcomes, and cross-system correlation.

A grant issuance event might include:

```json
{
  "event": "privileged_grant_issued",
  "identity_id": "payment-deploy-prod",
  "run_id": "run-7f21",
  "request_id": "req-9d31",
  "grant_id": "grant-63b8",
  "target": "payment-prod/application/payment-api",
  "operation": "deploy",
  "policy_version": "policy-42",
  "approval_ref": "approval-81c2",
  "expires_at": "2030-01-15T03:20:00Z",
  "outcome": "allowed"
}
```

Timestamps in the example only illustrate formatting. Real events need occurrence timestamps and proper clock synchronization across components.

Never log bearer tokens or target credentials to "prove issuance." Use grant, lease, or session identifiers lacking authentication capability. If a design uses credential fingerprints for correlation, evaluate guessability and sensitivity; never assume hashing automatically makes a secret safe.

### 13.1. Three distinct layers of evidence

- **Granted:** what permissions the broker allowed, under which policy.
- **Used:** what operations the target system or execution point observed.
- **Terminated:** how grants, credentials, sessions, and temporary resources were disposed of.

A log stating "vault returned secret successfully" belongs only to the issuance or retrieval layer. It does not prove deployment succeeded, nor does it prove no other operations occurred.

If the target does not support logging the source identity, correlate target account, timestamps, sessions, connections, and grants. With shared accounts and concurrent sessions, attribution may be imperfect; document that limitation instead of claiming absolute traceability.

### 13.2. Monitoring anomalous behavior

Useful indicators to monitor include:

- Identity used off-schedule or from unexpected runners.
- Sudden spike in credential retrievals.
- Requests to access new resources.
- Repeated denials due to wrong audience or scope.
- Grants remaining active after job completion.
- Normally read-only identity starting to request write privileges.
- One run appearing from multiple locations inconsistent with design.

A single indicator is insufficient to conclude compromise. Correlate with approved changes and operational activity. However, machine identities behave quite repetitively, so shifts in scope or execution origin warrant attention.

## 14. Attack paths to include in the design

| Scenario | What an attacker could achieve | Related controls |
|---|---|---|
| Modifying a trusted workflow | Run arbitrary code under a valid identity | Change protection, code review, and target privilege limits |
| Compromising a runner | Capture credentials during execution window | Isolation, short lifetimes, minimized storage, and revocation |
| Using a token out of context | Exchange a token meant for another purpose for PAM privileges | Verify issuer, audience, and source bindings |
| Stealing bootstrap secret | Retrieve credentials from vault like a legitimate workload | Restrict bootstrap, rotation, and workload-bound authentication |
| Modifying policy or identity mapping | Expand privileges without touching workload | Separation of duties, change control, and admin audit |
| Bypassing broker directly to target | Evade part of PAM controls and evidence | Network restrictions, target permissions, and direct-access governance |
| Swapping artifact after approval | Run different content than approved | Bind approval to artifact and re-verify at grant issuance |

Each control protects only part of the path. For instance, strict workload authentication cannot save a policy allowing that identity to administer all environments. Conversely, a narrow policy has little value if an untrusted job can impersonate the exact identity.

## 15. Lifecycle from creation to retirement

### 15.1. Creation

Require a clear purpose, owner, and resource scope before granting privileges. Identify evidence sources and who can modify them. Define failure behaviors and revocation procedures from the outset.

### 15.2. Operation

Monitor grants, credentials, usage levels, and denials. Reconcile state between the broker and target systems. Verify tasks still require their granted privileges.

### 15.3. Change

When moving repositories, runners, owning teams, or environments, review identity mappings and policies. Copying a workflow to a new repository should not implicitly carry production privileges.

Changing owners requires acknowledgment of responsibility transfer. Simply renaming a display label is insufficient if contacts, admin groups, and approval rights still point to the old team.

### 15.4. Review

Owners should confirm the purpose still exists, privileges remain necessary, and no out-of-design usage paths exist. Inactivity over time is a signal to review, not proof an identity can be safely deleted; recovery or rare tasks may run only during incidents.

### 15.5. Retirement

Disable new privilege issuance, revoke active grants, handle target credentials, close sessions as needed, and delete unused bindings. Remove configurations from pipelines, runners, vaults, and policies as well.

Retain required evidence per organizational retention policy. Never keep an active credential just to preserve audit history; history must live in an appropriate evidence store.

## 16. When an identity is suspected of compromise

Suppose `payment-deploy-prod` shows signs of calling the API off-schedule and from an unusual execution origin.

A response sequence may be:

1. Block issuance of new grants for the affected identity or binding.
2. Revoke active grants and credentials per each system's capabilities.
3. Identify still-active target sessions and tasks.
4. Isolate suspected runners or execution origins.
5. Preserve logs, artifacts, and relevant correlation data.
6. Inspect actual changes at targets and newly created identities.
7. Remediate the compromise source before re-enabling automation.
8. Restore using fresh credentials and verified bindings.

Revocation scope must account for credentials issued before blocking the identity. Simply disabling a pipeline in the CI UI may not invalidate tokens or target accounts an attacker has already taken.

If emergency service restoration is needed, use a governed break-glass process. Never redistribute a shared admin secret over chat to replace the blocked flow.

## 17. Verifying the design before operation

Checks should focus on privilege boundaries and failure conditions, not just whether the job runs successfully.

| Check | Expected outcome |
|---|---|
| Valid workload requests right operation and target | Appropriate grant issued with correlated evidence |
| Assertion with wrong issuer or audience | Denied before privilege issuance |
| Untrusted job requests production identity | Not mapped to privileged identity |
| Request exceeding resource scope | Denied with appropriate reason |
| Approval for a different artifact | Not usable to issue grant |
| Runner stops before cleanup | Grant or temporary resources reconciled and handled |
| Privilege request resent | No extra privileges created outside design |
| Identity disabled | No new privileges issued; old privileges handled separately |
| Credential expires while session open | Actual behavior confirmed and controlled |
| Rotation fails mid-way | Clear state and recovery procedure exist |

Perform impactful tests in authorized environments with appropriate test resources. Denial testing should not rely on attempting destructive operations on production data.

Completion criteria go beyond "green pipeline." Prove the pipeline runs under right conditions, is blocked under wrong conditions, and leaves no privileged access beyond its designed lifecycle.

## 18. Common mistakes

### "Having a vault solves automation identity"

Vaults manage credentials, while identity, bootstrap, privilege mapping, and execution points still require design. If every job uses the same vault token able to read all secrets, credential concentration increases without improving privilege separation.

### "Short-lived tokens don't need revocation"

TTL shrinks the risk window. It does not replace emergency revocation and does not guarantee target sessions or tasks end. Understand actual behavior at each enforcement point.

### "Service accounts are non-interactive, so they don't need an owner"

Precisely because no human logs in interactively, ownership accountability must be documented clearly. Owners are responsible for purpose, scope, and lifecycle; this does not mean owners hold credentials.

### "Policy only needs to check branch name"

Branch name can be a useful condition, but does not prove code was reviewed, the workflow is safe, or the request origin is trusted. Evaluate issuer-verified attributes and who can alter them.

### "Grant broad privileges first, narrow later"

Automation rapidly becomes critical infrastructure. Once broad privileges persist, narrowing them becomes harder because dependencies are unknown. Analyze operations and test least privilege early.

### "Secret-retrieval logs are enough for attribution"

They prove only a retrieval event. Correlate with runs and target actions. Where target data is missing, document actual evidence limits explicitly.

## 19. Applied exercises

### Exercise 1: Separating identities

An account `svc-ops` is currently used by a deployment pipeline, a backup job, and an account-creation script. All three run in development and production.

Propose identity boundaries based on function and environment. For each identity, define owner, target privileges, evidence source, and situations requiring approval.

Hint: do not merely rename six accounts while keeping global admin rights. Prove each identity has appropriate permissions and cannot retrieve another function's credentials.

### Exercise 2: Lifetime analysis

An assertion is valid for 5 minutes, a grant for 15 minutes, a target credential for 30 minutes, and the target session does not automatically close when the credential expires.

Explain why you cannot claim privileges only exist for 5 minutes. Propose points to align lifetimes, revocation capabilities, and evidence confirming session termination.

### Exercise 3: Partial failure recovery

The broker created a dynamic credential, but the runner did not receive the response. The runner resends the request with the same correlation ID.

Design how to detect the prior request, avoid unintended duplicate issuance, track created credentials, and handle cases where the runner disappears completely.

### Exercise 4: Verifying the approval chain

A ticket approves deploying artifact A to service X. A job sends a request using artifact B to service Y while attaching that same ticket ID.

Identify the attributes the broker must cross-check and the logs needed to prove the denial decision. Do not use token or credential contents as log evidence.

## 20. Self-assessment

1. How does identity differ from credential in a scheduled pipeline?
2. Why do personal accounts stored in CI cause issues even when passwords sit in a vault?
3. Who can indirectly control an automation identity through permission to edit code or workflows?
4. Is a matching audience sufficient to grant privileged access?
5. When should identities be split by environment or function?
6. Which two risk dimensions do JIT and JEA address?
7. Why does a successful cleanup request on the sending side not prove privileges were revoked?
8. What evidence layers are needed to distinguish privilege granted, privilege used, and privilege terminated?
9. When a source identity is disabled, how might already-issued credentials remain effective?
10. What mechanism handles leftover privileged resources when a runner terminates abruptly?

An automation identity design is operable when each task has a verifiable identity, sufficiently narrow privileges, clear lifetimes, an accountable owner, and evidence linking grant decisions to final target state.
