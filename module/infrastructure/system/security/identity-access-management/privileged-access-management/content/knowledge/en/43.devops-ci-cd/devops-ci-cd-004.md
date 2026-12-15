# Short-Lived Deployment Token

## 1. Why Must Deployment Privileges Be Time-Bounded?

A deployment pipeline can change running images, service configurations, traffic routing, or application versions in the production environment. This is a special form of access: anyone holding it can directly impact system availability and integrity, even without logging in via an interactive administrative account.

If that privilege is represented by a token sitting for months in a CI/CD secret store, the token can remain usable after the pipeline finishes, the runner is reused, or the maintainer changes teams. Every time the token is copied to another project, the risk scope expands further.

A **short-lived deployment token** is authentication material allowing a deployment principal to execute a defined set of actions within a short time interval. The token is issued on demand for a single run or deployment task, rather than pre-stored for shared use across pipelines.

In Privileged Access Management (PAM), the objective is not merely shortening expiration. The design must simultaneously answer:

- Who or which workload is requesting privilege?
- For which environment and resources is the privilege granted?
- Which artifact is permitted to be deployed?
- Which actions are allowed to be performed?
- When does the privilege begin and end?
- How can usage of the privilege be traced, halted, or investigated?

A token living for 5 minutes that grants administrative control over the entire infrastructure still creates massive risk during those 5 minutes. Short duration must go hand in hand with least privilege, request-source verification, and usage evidence.

## 2. Three Concepts to Separate

### 2.1. Job Identity

Job identity proves that a request originates from a specific run of the CI/CD system. For instance, the CI platform issues signed identity evidence for the job after the job starts.

This evidence may contain information about project, workflow, branch, run, and intended recipient. It helps the broker identify the job, yet does not automatically prove the job is permitted to deploy to production.

In particular, a string such as branch name or environment name self-submitted by a script does not carry the same trust level as claims attested by the CI platform. Even signed claims are meaningful only within the issuer's guarantees.

### 2.2. Deployment Authorization Decision

The authorization decision combines verified identity with policy:

~~~text
Job belongs to permitted project
AND deployment workflow belongs to trusted revision
AND run source satisfies policy
AND production approval is still valid
AND artifact matches approved digest
AND deployment target is within allowed scope
=> bounded deployment privilege may be granted
~~~

A identity token having a valid signature only partially answers "who is this?" It does not fully answer "what are they allowed to do?"

### 2.3. Token or Deployment Session at the Target

After authorization, the system may issue:

- A token accepted by a deployment gateway.
- Temporary credentials for the target platform.
- A short-lived privileged session to call deployment APIs.
- A deployment handle for the job to track tasks executed by a deployment service.

These mechanisms are not equivalent in revocation, storage, and privilege scope. For example, a gateway might check a grant in a database on every request, whereas another target checks only token signature and expiration.

This lesson uses the model **CI job → broker/PAM → deployment gateway → target environment**. This is a vendor-neutral illustrative model; field names, endpoints, and policies below are example conventions, not drop-in configuration for a specific product.

## 3. How Do Long-Lived and Short-Lived Tokens Differ?

| Aspect | Shared Long-Lived Deployment Token | Per-Job Short-Lived Token |
|---|---|---|
| When privilege exists | Privilege typically exists even when not deploying | Privilege is granted only when conditions are met |
| Identity in audit | Easily shows only a generic service account | Can correlate to project, job, and run |
| Scope | Easily accumulates across multiple environments or apps | Can be scoped per environment, service, and action |
| Impact of exposure | Can persist until discovered and revoked | New usage is bounded by expiration and revocation mechanisms |
| Operations | Requires distributing and rotating shared secrets | Requires operating broker, policy, and credential lifecycle |
| Remaining weakness | Secret can be copied and reused | Token can still be abused while valid |

Short-lived tokens do not eliminate the need to protect runners. If a runner is compromised at the time a job is authorized to deploy, malicious code in the same environment can request or use valid tokens.

The main benefits are reducing standing privilege, narrowing the window during which credentials can be used, and strengthening binding between privileges and specific deployment context.

## 4. Architecture and Trust Boundaries

A design can divide responsibilities as follows:

| Component | Primary Responsibility | What Should Not Be Implicitly Trusted |
|---|---|---|
| CI platform | Authenticate workload and issue identity evidence | That every workflow in the same project is safe |
| Policy engine | Evaluate grant conditions | Environment values self-declared by scripts as approved |
| Broker or PAM | Issue grants/tokens, record audit, manage lifecycle | That the runner will destroy tokens on time |
| Deployment gateway | Check permissions at call time and constrain requests | That holding a valid token permits changing any service |
| Target system | Enforce scoped permissions of target identity | That an upstream gateway replaces all target-side controls |
| Audit store | Store relationships between approval, token, and deployment | That runner-submitted logs are always complete and immutable |

Typical flow:

~~~mermaid
sequenceDiagram
    participant J as CI job
    participant I as CI identity issuer
    participant B as Broker / PAM
    participant A as Approval / Policy
    participant G as Deployment gateway
    participant T as Target environment

    J->>I: Request identity evidence for broker
    I-->>J: Short-lived identity evidence
    J->>B: Request privilege for release and environment
    B->>B: Verify issuer, audience, times, job origin
    B->>A: Check approval and policy
    A-->>B: Permit specific scope
    B-->>J: Deployment token and expiration info
    J->>G: Send deployment request with token
    G->>G: Verify token, grant, and request
    G->>T: Execute permitted action
    T-->>G: Result or operation ID
    G-->>J: Deployment ID and status
    J->>B: Report completion or request grant closure
~~~

Crucially, both the broker and the gateway check conditions, yet they check at two different points in time. Conditions valid when the token is issued may no longer hold when it is used: approval may be revoked, the job canceled, or the environment locked due to an incident.

If the gateway holds a broad, long-lived underlying credential, issuing short-lived tokens to CI only resolves risk on the CI side. That underlying credential still needs inventory, protection, scoping, and rotation; whenever possible, use workload identity or temporary credentials at the target itself.

## 5. Binding Tokens to a Deployment Context

A good authorization grant explicitly defines its scope. Example:

~~~yaml
# Illustrative policy model, not a specific product schema.
deploymentGrant:
  workload:
    projectId: payments-service
    workflowId: deploy-production
    workflowVersion: reviewed-workflow-revision
    runId: run-8821
    attempt: 1
  target:
    environment: production
    service: payment-api
    namespace: payments
  release:
    artifactDigest: sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
    releaseId: rel-2026-042
  authorization:
    actions:
      - deployment.create
    approvalId: apr-618
    maxLifetimeSeconds: 300
    renewableByDefault: false
  audit:
    changeId: chg-2048
    purpose: approved-release
~~~

Each constraint group addresses a specific risk category:

- **Workload:** prevents jobs in other projects or workflows from claiming the same privilege.
- **Target:** prevents a production token for one service from being used on another service.
- **Release:** prevents swapping the artifact after approval.
- **Actions:** prevents a deployment token from creating users, changing IAM, or reading all secrets.
- **Lifetime:** bounds how long the credential remains accepted.
- **Audit:** links business justification to technical action.

Not every target system supports binding artifact digests inside tokens. If the target only supports namespace-level scoping, the gateway or deployment service must verify the digest on every deployment request. A claim written into a token without any component enforcing it creates no real control.

Similarly, a token carrying a `runId` field does not by itself make the bearer that exact job. If it is a bearer token, anyone capturing it can use it within the scope accepted by the receiver. Binding to the sender requires additional platform-supported mechanisms, such as proof-of-possession keys or workload authentication channels, alongside proper key protection.

## 6. Issuing Tokens: What to Verify Before Signing?

### 6.1. Verifying Identity Evidence

The broker must apply verification rules tailored to the evidence type in use, rather than merely decoding a payload to read a project name. For signed evidence, checks typically include:

1. Issuer belongs to the trusted set and verification keys come from trusted configuration.
2. Signature is valid under permitted algorithms.
3. Audience matches the intended broker or receiving service.
4. Issued-at, not-before, and expiration times satisfy policy.
5. Subject and source claims match an allowed workload.
6. Claims required for authorization are actually present with defined semantics.

Do not fetch verification keys from an arbitrary address supplied by caller-controlled data. A token declaring its own issuer or supplying a key URL is insufficient to establish trust.

If using JWTs, distinguish signature verification from authorization. Being able to parse JWT JSON does not prove the token is valid; a valid signature also does not prove the request is authorized to change production.

### 6.2. Verifying Run Source and Approval

For production, policy may require a trusted workflow, protected branch, and risk-appropriate approval step. Do not check branch name alone:

- Pull requests from untrusted sources can run code different from the target branch.
- Workflows can check out or invoke scripts modified by the submitter.
- Unpinned dependencies or actions can change after a workflow is reviewed.
- Shared runners may retain leftover data or processes from prior jobs.
- The deployed artifact may differ from the built and tested artifact.

Approval should bind to immutable data or be re-verified: release ID, artifact digest, environment, and service. An overly broad approval to "allow pipeline execution" can be reused for other targets.

The broker must have a trusted source for approval status. Never accept a self-submitted `approved: true` field from the job as approval proof.

### 6.3. Granting Just-Enough Privilege

The deployment identity's role must be designed around actual actions. For example, a pipeline updating the `payment-api` image does not necessarily need to:

- Administer the cluster.
- Create identities or assign roles.
- Read secrets from other namespaces.
- Edit broker policies.
- Disable auditing.

If the deploy action can change service accounts, mount secrets, or run arbitrary images, escalation capability can exceed what the "deploy" permission name implies. Least privilege must evaluate the effective reach of modifiable resources, not merely the API name invoked.

When a system provides only broad roles, a deployment service accepting narrow declarative requests, checking policy, and acting on the job's behalf can be used. That service's broad credential remains a privileged asset requiring separate governance.

## 7. Designing Lifetimes Fit for the Work

### 7.1. Issuance Timing Affects Exposure

Tokens should be issued close to time of use. If a pipeline spends 20 minutes building, 10 minutes testing, and 2 minutes submitting a deployment request, issuing production tokens upfront leaves privileges exposed across steps that do not need them.

A sensible sequence is:

~~~text
Build → test → confirm artifact → approval
→ obtain job identity → request token → submit deployment
→ monitor outcome with scoped read access → close grant
~~~

If there is a long wait for approval, request the token after the wait. Do not solve queue expiration by issuing a token that lives all day.

### 7.2. TTL Is an Operation-Specific Decision

TTL must cover connection setup, request transmission, and policy-permitted retries. There is no single fixed value suitable for every environment.

Illustrative examples:

| Task | Potentially Suitable Privilege Approach |
|---|---|
| Submitting a rollout request taking seconds | Short token for deployment-create permission |
| Monitoring a rollout over several minutes | Handle or read-only token scoped to that deployment |
| Multi-step rollout with write actions | Each step requests privilege under one grant with overall cap |
| Task waiting for operator approval | Wait first, issue token after valid approval |
| Long-running privileged migration | Dedicated session design, timeouts, and risk-based stop controls |

The 300-second token example in this lesson is illustrative only. Real values must derive from measured operational durations, reissuance capability, and impact of credential misuse.

### 7.3. Do Not Confuse Token Expiration with Deployment Halting

Suppose the gateway receives a request at 09:00:10, the token expires at 09:05:00, and the rollout finishes at 09:08:00.

If the token is only used to accept the initial request, token expiration at 09:05 does not automatically stop the accepted rollout. This may be correct behavior for an asynchronous service.

Separately define:

- Deadline to submit or accept new actions.
- Lifetime of the overall deployment grant.
- Maximum duration an operation may run.
- Conditions permitting continuation of individual steps.
- Mechanisms to cancel or roll back an operation.

If the requirement is "once approval is revoked, no subsequent write step may execute," the orchestrator must re-check status before each impactful step. Checking the token only when receiving the first request does not meet that requirement.

### 7.4. Renewals Require an Overall Cap

A chain of 5-minute tokens can create continuous privileges lasting many hours if the job can renew infinitely. Therefore, distinguish single-token lifetime from the overall privilege window.

~~~text
New token expiry <= current time + max TTL per token
New token expiry <= grant end time
New token expiry <= approval deadline per policy
~~~

If target-side credentials have an independent lifecycle, the broker must bound that lifecycle to the grant or manage corresponding session closure. Allowing target credentials to outlive the initial identity evidence can be a valid protocol choice, yet requires explicit limits and audit.

Each reissuance must re-check the current job, approval, environment, and policy. Do not automatically raise TTL or skip checks simply because a deployment is partway through.

## 8. Token Contract and Verification at Point of Use

A conceptual payload might look like:

~~~json
{
  "iss": "trusted-deployment-broker",
  "sub": "ci:payments-service:run-8821:attempt-1",
  "aud": "production-deployment-gateway",
  "jti": "opaque-token-reference-73",
  "iat": 1800000000,
  "exp": 1800000300,
  "grant_id": "grant-73",
  "deployment_id": "dep-219",
  "environment": "production",
  "service": "payment-api",
  "actions": ["deployment.create"],
  "artifact_digest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
}
~~~

This is illustrative data, not a real token, and does not mandate JWT usage. With opaque tokens, similar attributes can reside server-side and be looked up via token introspection.

At the gateway, verify both token validity and alignment between token and request:

~~~text
Verify token and accepted token type
Check audience, timestamps, issuer, and scope
Check grant has not been closed or revoked per design
Match environment, service, digest, and action against request
Apply idempotency and required replay-protection policies
Log allow or deny event
Execute exact permitted action
~~~

If a request specifies `environment=production` while the token only permits `staging`, reject it. Never auto-select a stronger role, alter the token, or treat the environment in a URL as a reason to bypass scope.

When multiple components verify tokens, avoid divergent interpretations. For instance, if the broker treats `actions` as exact action names while the gateway treats them as prefixes, unintended APIs may be permitted.

Regarding time, servers must synchronize clocks and enforce a small defined tolerance. Tolerance should not be arbitrarily expanded to mask operational errors; at expiration boundaries, understand how tolerance affects the effective token acceptance window.

## 9. Replay Protection and Retry Design

### 9.1. Short TTL Does Not Make a Bearer Token Single-Use

A valid bearer token can be replayed. A `jti` or token ID field helps identification and auditing, yet by itself does not prevent replay.

To achieve single-use privilege, the receiver must track usage state and consume privilege atomically. In multi-replica environments, replicas must synchronize that state. If each replica keeps state only in local memory, a token can be accepted multiple times across different replicas.

Another option is not handing bearer tokens to the runner: the job sends a request to the broker, the broker executes the tightly scoped deployment and returns a deployment handle. Even then, requests must be authenticated, replay controlled, and broker credentials protected.

### 9.2. Retries Need to Know Whether the Prior Request Was Received

Common scenario:

1. Job sends create-deployment request.
2. Gateway receives it and starts execution.
3. Connection drops before the job receives a response.
4. Job resends the request.

If every request creates a new deployment, retries can create duplicate side effects. Single-use tokens without status-read support can also leave the job unable to tell whether the prior deployment occurred.

Thus, use an idempotency key bound to the deployment and request payload:

~~~text
Idempotency-Key: dep-219-create-v1

Request binding:
  project     = payments-service
  environment = production
  service     = payment-api
  digest      = sha256:aaaa...
  operation   = deployment.create
~~~

The gateway can return the already-created operation when receiving the same key and matching contents. If the same key arrives with a different digest or target, the gateway must reject it rather than treating it as a fresh request.

Recording idempotency keys and accepting side effects must be coordinated so two concurrent requests do not both execute. If the target system does not share a transaction with the gateway, the design must handle intermediate states and reconciliation; a separate key table alone does not guarantee exactly-once execution at the target.

### 9.3. Retry Is Not an Authorization Bypass

Idempotency resolves duplicate side effects, not re-authorization. Policy must clarify handling when the prior token has expired:

- The job may request a new token after re-evaluation to continue an unaccepted request.
- The job may use scoped read access to look up the outcome of an already-accepted operation.
- The job must not use an idempotency key as a password substitute for a token.
- Resubmitting altered contents must undergo a fresh authorization decision.

An idempotency key should not be the sole secret protecting access to deployment status.

## 10. Using Tokens in Pipelines While Minimizing Exposure

### 10.1. Keep Tokens Inside the Privileged Step

Place token retrieval and deployment submission within the smallest possible scope. Do not pass tokens across build artifacts, public outputs, caches, or multiple jobs without an assessed need.

Storage options carry distinct trade-offs:

| Token Holding Method | Risks to Consider |
|---|---|
| In process memory | Compromised process or memory dump can still expose it |
| Environment variable | Can be inherited by child processes or appear in diagnostics |
| Temp file with restricted permissions | Can persist on disk or snapshots if cleanup fails |
| Credential helper channel | Helper must be trusted and callers restricted |
| Broker holds token, job gets handle | Reduces places seeing token, yet broker becomes privileged component |

No option replaces workload isolation. Privileged runners, mounted administrative sockets, or allowing other jobs to read the same filesystem can defeat all of the above measures.

### 10.2. Avoid Placing Tokens in Commonly Logged Locations

Avoid placing tokens in URLs, query strings, artifact names, or command-line arguments whenever possible. Shell logs, HTTP logs, reverse proxies, and diagnostic dumps can capture these locations.

Even when CI features secret masking, do not rely on it completely. Tokens can be encoded, split, transformed, or logged by a system unaware of the value to mask.

For HTTP, credentials normally travel in headers designated for authentication. Clients and intermediaries must still be configured not to log those header values.

Never copy tokens into error reports. For troubleshooting, use grant ID, deployment ID, token reference, and error code for correlation.

### 10.3. Reduce Retention Time and Handle Cleanup

After submitting a deployment, if subsequent steps require only read permission, do not continue holding a write-privileged token.

Runner-side cleanup can close clients, delete temp files, and stop passing credentials to subsequent steps. However:

- Deleting files does not guarantee all copies in caches, snapshots, or storage disappear.
- Clearing variables does not guarantee erasing all copies in runtime memory.
- Killed jobs may not execute cleanup blocks.
- A compromised runner may have copied the token prior to cleanup.

Therefore, server-side expiration and grant closure are independent control layers. Never treat successful runner cleanup as proof a token was never exposed.

## 11. Example of a Controlled Deployment

Suppose the Payments team wants to deploy `payment-api` to production. The pipeline has built the artifact, verified checks, and obtained approval for a specific digest.

### 11.1. Privilege Grant Request

~~~http
POST /deployment-grants
Authorization: Bearer <CI_WORKLOAD_IDENTITY>
Content-Type: application/json

{
  "releaseId": "rel-2026-042",
  "environment": "production",
  "service": "payment-api",
  "artifactDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "approvalId": "apr-618",
  "requestedActions": ["deployment.create"],
  "requestedLifetimeSeconds": 300
}
~~~

The broker does not trust these fields simply because they appear in JSON. The broker verifies the job identity, looks up the release and approval via trusted sources, and takes the intersection of permissions allowed to the job, permissions allowed by approval, and permissions requested.

The granted lifetime may be shorter than requested. If a request exceeds allowed scope, handling must be clearly defined; never silently grant broader privileges just so the pipeline succeeds.

Hypothetical response:

~~~json
{
  "grantId": "grant-73",
  "token": "<REDACTED_DEPLOYMENT_TOKEN>",
  "expiresAt": "<server-issued-expiration>",
  "deploymentId": "dep-219",
  "allowedActions": ["deployment.create"]
}
~~~

The pipeline uses the server-issued expiration to manage token usage, rather than assuming it has a full 300 seconds left when starting calls.

### 11.2. Submitting Deployment Request

~~~http
POST /deployments/dep-219
Authorization: Bearer <DEPLOYMENT_TOKEN>
Idempotency-Key: dep-219-create-v1
Content-Type: application/json

{
  "environment": "production",
  "service": "payment-api",
  "artifactDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
}
~~~

The gateway checks the request against the grant. It does not let the pipeline change the digest post-approval or add configuration fields causing the workload to run under an administrative identity outside approved scope.

The gateway returns an operation ID. Afterward, the pipeline only monitors that operation using an appropriately scoped read credential or authenticated tracking mechanism.

### 11.3. Lifecycle Pseudocode

~~~text
release = load_verified_release_reference()
approval = resolve_approved_deployment(release)

identity = obtain_workload_identity(audience = trusted_broker)
grant = broker.issue(identity, release, approval)

try:
    operation = gateway.create_deployment(
        token = grant.token,
        deployment_id = grant.deployment_id,
        artifact_digest = release.digest,
        idempotency_key = stable_key_for_this_deployment
    )
    discard_write_token_when_no_longer_needed()

    result = observe_operation_with_scoped_read_access(operation.id)
    record_pipeline_result(operation.id, result)
finally:
    request_grant_closure_if_supported(grant.id)
    cleanup_local_credential_material()
~~~

This pseudocode describes responsibilities, not a specific SDK. The `finally` block merely increases cleanup likelihood on errors the process can still handle. The broker must still terminate grants automatically via overall timeout and state checks.

A subsequent deployment or fresh rerun must have an explicit attempt identifier and authorization decision. Never reuse leftover tokens from a prior run by default.

## 12. Revocation, Job Cancellation, and Incident Response

### 12.1. Revocation Effectiveness Depends on Enforcement Points

If the gateway checks grant status on every request, closing a grant can block subsequent requests once the new state takes effect. Latency still depends on caching, data replication, and check-endpoint availability.

If receivers verify only self-contained tokens and timestamps, issued tokens may remain accepted until expiration unless additional deny-lists or revocation mechanisms are supported by receivers. Changing state in the broker's database does not automatically propagate into revocation across every receiver.

Global signing-key rotation should not be used as routine revocation for a single job. That action has wide blast radius and still depends on how receivers refresh keys, caches, and verification policies.

### 12.2. Job Cancellation Requires Multi-Layer Handling

When a job is canceled or suspected of compromise, actions may include:

1. Prevent the broker from issuing new tokens for the affected run or attempt.
2. Close the grant and revoke credentials at the target if supported.
3. Block usage of already-issued tokens at enforcement points supporting revocation.
4. Inspect running operations and decide whether to continue, cancel, or roll back.
5. Isolate the runner and preserve evidence needed for investigation.
6. Verify whether privilege, configuration, or credential changes were introduced.

Do not automatically roll back in every incident solely because a token was exposed. Rollback is an action with its own impact and can disrupt systems; decisions must rest on actual state and defined response procedures.

### 12.3. Expired Tokens Do Not Erase Created Effects

While valid, a token may have been used to deploy another image, modify configurations, or create resources. Those effects can outlive the token.

Investigation must therefore examine actions and system state, not merely confirm that `exp` has passed. Reconcile running artifacts, privilege changes, and related operations.

This is also why routine deployment tokens should not hold permissions to create long-lived credentials or alter IAM. If a short-lived token can create persistent privileges, the benefit of expiration can be bypassed.

## 13. Audit: Storing Evidence to Connect the Entire Chain

A token-issuance success event is insufficient to prove a deployment was controlled. You must connect:

~~~text
Change / release
→ approval
→ verified workload identity
→ issued grant
→ accepted request
→ target operation
→ deployment outcome and grant closure
~~~

Useful fields include:

| Group | Example Data to Store |
|---|---|
| Request origin | Project ID, workflow ID/revision, run ID, attempt |
| Decision | Policy ID/version, decision ID, outcome, and reason |
| Approval | Approval ID, approved object, validity window |
| Scope | Environment, service, namespace, action, artifact digest |
| Privilege lifecycle | Grant ID, token reference, issued, expired, closed, or revoked times |
| Execution | Deployment ID, operation ID, idempotency key, target status |
| Failure investigation | Denial code, timestamp, enforcement point, and correlation ID |

Do not record raw token values, private keys, or full Authorization headers in audit logs. A non-privileged reference is far better than storing credentials for "easier debugging."

Evidence from the broker and gateway should be stored where the job lacks permission to edit or delete. Pipeline logs assist observability, yet should not be the sole evidence, especially when investigating a compromised runner.

Timestamps and IDs must be consistent enough to correlate events across systems. Retention, log read access, and protection of sensitive production metadata must also be defined.

## 14. Error Scenarios to Define Upfront

| Scenario | Handling Aligned with Least Privilege |
|---|---|
| Token expires before request is accepted | Request fresh token after re-checking conditions; do not auto-extend TTL |
| Response lost after gateway accepted request | Query operation by stable identifier and apply idempotency |
| Approval revoked between issuance and token use | Gateway checks status per design; reject new write steps if conditions fail |
| Broker cannot reach policy or approval | Do not issue speculatively; emit clear error for operational handling |
| Verification point cannot reach revocation status | Execute predefined risk-based policy, noting cache and latency impact |
| Job reruns on same commit | Identify permitted run/attempt and approval; do not reuse cached token from old attempt |
| Artifact in request differs from approved digest | Deny and log binding mismatch reason |
| Runner killed before cleanup | Rely on server-side expiration and lifecycle; check remaining credentials and operations |
| Target does not support short-lived credentials | Use gateway with managed underlying privileges or change auth mechanism, noting limits |
| Rollout outlasts TTL | Track accepted operation or authorize stepwise; do not equate TTL with rollout timeout |

For production, designs typically halt issuing new privileges when mandatory preconditions cannot be verified. Any emergency path must be a separately governed break-glass mechanism with an accountable owner and evidence; never embed long-lived administrative tokens as a hidden fallback.

Caching authorization decisions reduces dependencies and latency, yet increases revocation reaction time. Cache duration, cached decision scope, and scenarios forcing revalidation must be quantified.

## 15. Designs That Create a False Sense of Security

### "Just Lower the TTL and It's Enough"

TTL does not reduce scope. A token lasting 60 seconds that can create an admin user remains very dangerous. Restrict actions and block creation of privileges outlasting the token.

### "Put the Token in a Vault and Keep Everything Else the Same"

Vaults help protect and manage secrets, yet a long-lived deployment token fetched from a vault remains a long-lived credential once copied onto a runner.

If a vault or broker generates dynamic credentials and manages leases, verify how the target actually enforces expiration and revocation. Calling something a lease in one system does not guarantee all derived sessions or credentials terminate together.

### "OIDC Means No More Secrets or Token Risks"

Workload identity federation reduces distributing static secrets to CI. Identity evidence and issued temporary credentials still require protection; issuers, keys, and trust relationships remain sensitive assets.

A permissive trust configuration allowing any project or workflow can issue wrong privileges even when the authentication protocol works properly.

### "Having Approval Means Any Artifact Can Be Deployed"

Approval must bind to the exact object and deployment target. If an artifact is identified by a mutable tag, approval may no longer describe what actually deploys.

Digests enable immutable content references; they do not prove an artifact is safe or built by a trusted source. Provenance and artifact checks are additional conditions when policy requires them.

### "When the Token Expires, All Opened Sessions End Too"

A service may use a token to open sessions, create other credentials, or start operations. Those objects' lifecycles must be tracked. The input token's expiration is not automatically the expiration of every privilege derived from it.

### "A Deployment Handle Is Not a Token, So It Can Be Public"

If holding the handle alone lets someone view sensitive data or cancel deployments, the handle acts as a capability. It must be protected or paired with proper authentication and authorization.

## 16. Application to Direct Deployment and GitOps Models

In direct deployment, CI calls target or gateway APIs to modify the environment. Short-lived deployment tokens attach to that action and require target-side privilege limits.

In a GitOps model, CI might only update a declarative source, while an in-environment controller handles synchronization. Two privileges must be separated:

- CI's short-lived privilege to propose or update changes in the declarative repository.
- The controller's privilege to apply changes onto the environment.

Short-lived tokens for CI do not automatically make the controller's privileges short-lived. The controller remains a privileged workload needing its own identity, environment separation, resource constraints, and audit.

Furthermore, if CI can freely modify the source that the controller implicitly trusts, modifying that source can equate to impacting production. Thus, binding approvals, artifact digests, protected branches, and change contents still needs enforcement at appropriate boundaries.

Do not grant extra direct deployment permissions to CI merely to bypass a control step in a GitOps workflow. Clearly establish which system decides and executes production changes.

## 17. Design Exercise

A pipeline deploys two applications, `order-api` and `billing-api`. It uses a shared 90-day token to update both staging and production. Build jobs from pull requests run on reused runners. When deployment fails, the pipeline automatically retries the entire deployment step.

Redesign the access mechanism to meet these requirements:

1. Jobs from untrusted sources cannot obtain production privileges.
2. Approval permits only one service and one artifact digest.
3. Tokens are issued immediately prior to the step using them.
4. Deployment privileges exclude modifying IAM or reading unnecessary secrets.
5. Retries do not create two deployments for the same request.
6. Canceling a job blocks new privilege grants and has a procedure for in-flight operations.
7. Audits connect approval, run, grant, and deployment.

One sound approach uses the workload identity of trusted jobs to request separate grants per service and environment. The broker verifies approval and digest; the gateway enforces the same constraints upon receiving requests. Each deployment has a stable idempotency key and operation ID for tracking.

The build phase requires no deployment token. Jobs track operations using scoped read privileges. Grants have an overall cap without infinite renewal. Underlying credentials at the target, if still needed, must be managed separately rather than treating the risk as gone.

Self-check questions:

- Can a production token for `order-api` be used for `billing-api`? Which component rejects it?
- If a token is exposed during its final valid minute, what is the maximum action the holder can perform?
- If a job times out after the request is accepted, how is state determined without creating a new deployment?
- If approval is revoked, how long until all execution points stop accepting new write steps?
- If the token expires while a rollout is still running, who decides whether to continue?
- What evidence shows the running artifact is the exact approved artifact?

Answering these questions with concrete policies, checkpoints, and audit fields demonstrates a design that goes beyond merely setting a TTL value.

## 18. Key Takeaways

Short-lived deployment tokens place deployment privileges within a controlled time window. In PAM, their effectiveness depends on verifying the exact workload, granting exact scope, and enforcing privileges at execution time.

A complete design connects job identity, approval, environment, service, artifact, and action. It distinguishes token expiration from grant expiration, session lifecycle, and operation runtime; while also handling retries, revocation, and usage evidence.

Shorter-lived tokens reduce the duration over which credentials can be abused, yet do not undo already-executed impacts. Least privilege, runner isolation, deployment source control, and auditing together form a governable privileged deployment mechanism.
