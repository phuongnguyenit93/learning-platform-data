# Machine-to-machine access in PAM

## Lesson objectives

Machine-to-machine access (M2M) is access performed by software, a service, or a workload to another system without human interaction on each call. In Privileged Access Management (PAM), the core question is not just "which machine is allowed to connect," but:

> Which workload is acting, what is it permitted to do on which resource, how long does that privilege last, and what evidence exists to trace it back?

After this lesson, you will be able to:

- Distinguish workload identity, service account, credential, and privileged authorization.
- Design M2M authentication and authorization flows compatible with PAM APIs.
- Choose between brokered access and issuing credentials to workloads.
- Apply least privilege, JIT, validity lifetimes, and revocation in automation.
- Handle retries, caching, rotation, policy-check failures, and compromise scenarios.
- Build evidence linking an automation run to operations on target systems.

This lesson belongs to the **API and automation** chapter of the PAM module. The primary scope is automated workloads needing to administer systems or retrieve sensitive credentials: deployment pipelines, operational jobs, backup systems, management agents, and infrastructure orchestration services.

## 1. M2M does not imply administrative privilege

A service reading a product catalog through a public API is also M2M, though not necessarily in PAM scope. PAM becomes critical when a workload can perform high-impact actions, such as:

- Deploying or changing production configurations.
- Executing database migrations.
- Modifying firewall rules or network device configurations.
- Retrieving administrative credentials from a vault.
- Creating, modifying, or revoking privileges of other principals.
- Reading sensitive backup data or restoring systems.

Access is evaluated by **action and resource**, not by whether the principal is human or machine. A job running for one minute with cluster-wide admin privileges can still cause severe damage.

### Running example

The operations team has a `billing-deploy-prod` pipeline that deploys the billing application. Each run needs to update one deployment in the `billing-prod` namespace.

Actual requirements:

- Only the controlled production pipeline may request privileges.
- Only runs linked to an approved change may deploy.
- Permitted only to update deployment `billing-api`.
- Must not read all secrets, open an administrative shell, or modify its own policies.
- Privileges exist only during the deployment window.
- Events on the target system must trace back to the workload, run, and associated change.

If the pipeline holds a shared administrative password, that design exceeds actual needs, even if the password is stored in a vault.

## 2. Four concepts to keep separate

| Concept | Meaning | Example |
| --- | --- | --- |
| Workload identity | Software principal recognized by a trusted system | Production pipeline of the billing service |
| Service account | Technical account a workload may use on a system | Account permitted only to run migrations for billing |
| Credential | Evidence to authenticate or use an account | Certificate, access token, password |
| Authorization | Decision allowing an action on a resource | Permitted to update a specific deployment |

One workload may map to multiple service accounts across different systems. Conversely, multiple workloads might accidentally share one service account, losing the ability to distinguish who caused an action.

**A service account name does not prove a workload's identity.** Any process that obtains that account's credential can act under that account name.

Also distinguish:

- **Authentication:** is the proof valid, from the right issuer, for the right audience, and still unexpired?
- **Authorization:** is the authenticated identity allowed to perform this specific action under current circumstances?
- **Accountability:** after an action occurs, can it be reliably bound to an identity and run using trustworthy evidence?

A valid token signature solves only part of authentication. It does not automatically grant permission to deploy to production.

## 3. Two privilege layers in an M2M request

A PAM flow typically has at least two control layers:

1. **Permission to call PAM:** is the workload allowed to request a lease, execute an operation via a broker, or use a credential profile?
2. **Permission at the target resource:** what does the credential or connection provided by PAM actually allow?

Granting narrow PAM API permissions while returning a system-wide admin password still produces very broad effective privileges.

Conversely, a narrowly privileged target account is insufficient if every workload in the organization can retrieve its credential.

Effective privilege can be thought of as:

```text
Trusted identity
        +
PAM policy decision
        +
How PAM issues or enforces privilege
        +
Target system permissions and controls
        =
Actual operational capability
```

Layers must align. Sending `requested_action: deploy` in a request does not turn an omnipotent admin credential into a deploy-only credential.

## 4. Reference architecture

```mermaid
sequenceDiagram
    participant W as Workload
    participant I as Trusted identity source
    participant P as PAM and policy engine
    participant T as Target resource
    participant A as Audit system

    W->>I: Request identity evidence
    I-->>W: Workload assertion or credential
    W->>P: Request access with run context
    P->>P: Verify identity, policy, and scope
    P->>A: Log decision and lease
    P-->>W: Short-lived privilege or broker handle
    W->>T: Operate with bounded privilege
    T->>A: Log action on resource
    W->>P: Complete or request revocation
    P->>A: Log revocation outcome
```

The diagram shows a **direct privilege issuance** flow at the step where the workload calls the target resource. With a broker, the workload sends requests to the broker; the broker then connects to and operates on the target.

Components play distinct roles:

- Identity source confirms which workload is running.
- PAM evaluates privileges and manages credentials or sessions.
- Target system enforces permissions it understands.
- Audit system holds evidence of decisions and actions.

Do not treat one log source as sufficient to replace all layers. A log saying "PAM issued a lease" does not prove deployment succeeded; a log saying "deployment updated" does not explain why privilege was granted.

## 5. Workload authentication: avoiding the bootstrap secret loop

### 5.1. The secret-to-get-a-secret problem

A common design:

```text
Pipeline holds long-lived API key
    → uses API key to call vault
    → retrieves administrative password
    → logs into target system
```

The vault may protect passwords well, yet the bootstrap API key remains a privileged credential needing control. Putting an API key into an environment variable does not remove it from the threat model.

If an attacker steals the key, they may not need to breach the vault; they simply use the exact API the pipeline is authorized to call.

### 5.2. Runtime-bound identity

When infrastructure supports it, workloads can receive identity proof from the runtime platform or a managed identity issuer. PAM trusts only pre-configured issuers, trust anchors, and attributes.

Evidence may carry information such as:

- Workload subject.
- Environment (`production` or `staging`).
- Registered project, repository, or service.
- Intended recipient of the proof, typically expressed as audience.
- Issuance and expiration timestamps.
- Execution origin attributes actually verified by the platform.

Distinguish **issuer-verified attributes** from **client-asserted data**. An `X-Environment: production` header or `approved: true` field in a request does not equal trustworthy verification.

A short-lived assertion reduces abuse duration, but if a compromised workload can still obtain fresh assertions, an attacker can keep requesting privileges. Control both issuance and usage points.

### 5.3. Common authentication approaches

| Approach | Strengths | Conditions and limits to understand |
| --- | --- | --- |
| Static bootstrap credential | Easy integration with legacy systems | Must be protected, isolated, rotated, and have clear revocation |
| Workload certificate and mTLS | Authenticates connection endpoint via private key matching certificate | Requires issuance, expiration, trust chain, and identity binding management |
| Workload assertion exchanged for access | Can bind to platform and run | Must check issuer, audience, lifetime, and trusted attributes |
| Short-lived access token | Convenient for APIs, can restrict scope | Stolen bearer tokens can still be used within validity scope |
| Broker executing on workload's behalf | Can avoid sending target credentials to workload | Broker must validate every operation and be protected commensurately |

mTLS does not automatically solve authorization. A client with a valid certificate is not guaranteed permission to retrieve production credentials. If an application still uses an independent bearer token, do not assume that token only works over the mTLS connection that issued it.

For OAuth using client credentials, the access token typically represents the software client, not an interactive user. Client authentication and privilege-restriction policies still must be designed; the grant name does not replace PAM controls.

## 6. Identity design and trust mapping

### 6.1. Separating along privilege boundaries

A pragmatic rule is creating separate identities whenever meaningful differences exist in privileges, environment, or lifecycle:

- Production differs from staging.
- Deploy pipelines differ from report-reading jobs.
- Billing service differs from inventory service.
- Migration jobs differ from backup jobs.
- Routine operational workloads differ from break-glass workloads.

It is unnecessary to create a manual account for every transient process. Keep logical identities stable and attach a short-lived run identifier to each execution.

Avoid lumping everything into `automation-admin` because "machines run all of them."

### 6.2. Mapping must live on the trusted side

Conceptual mapping example:

```yaml
# Design illustration, not runnable product configuration.
trusted_workload:
  issuer: ci-identity.example.invalid
  subject: project-billing/pipeline-deploy
  environment: production

pam_binding:
  role: billing-prod-deployer
  credential_profile: billing-prod-deployment
  allowed_target: cluster-prod/namespace-billing-prod/deployment-billing-api
```

The client may suggest using `credential_profile`, but the server must compute or verify the binding against the authenticated identity. Never let the client swap the target account name to escape the binding.

Attributes require trustworthy sources. If the issuer does not attest branch or approval status, do not pretend they are verified. The system may need to fetch supplementary evidence from an authorized source and handle unavailability explicitly.

### 6.3. Owner and identity lifecycle

Every privileged identity needs:

- Accountable business owner.
- Person or team operating the integration.
- Intended purpose and allowed resources.
- Link to the active workload.
- Review date and retirement conditions.
- Revocation procedure when the repository, pipeline, or service is deleted.

An identity whose legitimate workload no longer exists yet still holds credential access is a residual access path.

## 7. Authorization must bind to action, resource, and context

A good M2M request describes what the workload intends to do, rather than merely asking "give me the secret."

Example request:

```http
POST /illustrative/pam/access-requests
Authorization: Bearer <WORKLOAD_ACCESS_TOKEN>
Content-Type: application/json
Idempotency-Key: <UNIQUE_REQUEST_ID>

{
  "action": "deployment.update",
  "target": "prod/billing/billing-api",
  "requested_duration_seconds": 300,
  "run_id": "run-2026-042",
  "change_ref": "change-1842"
}
```

The endpoint and fields above illustrate an API contract. A real product may use different names and mechanisms.

In this example:

- The token must be meant for PAM, not an arbitrary token accepted from another API.
- `action`, `target`, and duration are all requests requiring validation.
- `run_id` aids tracing, though by itself it does not prove the workload is running that exact execution.
- `change_ref` must be cross-checked against a relevant change, right environment, and right time window if it is an authorization condition.
- The idempotency key helps handle repeated requests per server contract, not as an authorization mechanism.

### Illustrative policy

```yaml
# Pseudopolicy for design discussion, not product syntax.
policy: billing-prod-deployment
match:
  workload: project-billing/pipeline-deploy
  environment: production
  action: deployment.update
  target: prod/billing/billing-api
require:
  identity_evidence: trusted-and-valid
  change_reference: verified-for-this-target
  workload_enabled: true
grant:
  maximum_duration_seconds: 300
  target_permissions: update-only-this-deployment
  credential_delivery: broker-or-restricted-short-lived-credential
deny:
  - self-modify-policy
  - read-unrelated-secrets
  - create-privileged-principal
  - interactive-admin-session
```

The final decision also depends on actual enforcement capability. If the target resource does not support `update-only-this-deployment`, change the integration mechanism or explicitly document the broader permission; never slap a narrow role name inside PAM and claim least privilege is achieved.

### Common authorization mistakes

- Checking only that the workload is logged in.
- Allowing wildcards across the entire vault or all of production.
- Trusting a client-supplied `role: admin` field.
- Granting policy-modification rights to the very workload governed by the policy.
- Using one token across multiple unnecessary audiences.
- Approving once yet allowing perpetual privilege retrieval.
- Granting access to a shared runner without distinguishing jobs and projects.
- Letting a "test connection" or "validate credential" API become an uncontrolled privilege retrieval or usage path.

## 8. Two privilege delivery models

### 8.1. Issuing credentials to the workload

PAM provides a credential or reference that the workload uses directly against the target system.

Advantages:

- Compatible with many existing tools and protocols.
- Workload can call the target without routing every operation through PAM.
- Can use ephemeral accounts or short-lived credentials when the target supports them.

Trade-offs:

- Credential enters the workload's execution boundary.
- Compromised processes, libraries, plugins, or build steps can steal the credential.
- Logs, temporary files, crash dumps, and artifacts must be controlled.
- Revoking a lease in PAM may not revoke access at the target.

If a workload receives a long-lived account's password, a "5-minute lease" is only meaningful if the system actually disables, rotates, or terminates usability afterward per the designed mechanism.

### 8.2. Broker or execution proxy

The workload sends requests to a broker; the broker holds target credentials and performs permitted operations.

Advantages:

- Can keep target credentials outside the workload.
- Provides a central point to inspect actions.
- Can record commands or changes with workload context.
- Can stop accepting new requests when privileges expire.

Trade-offs:

- Broker becomes a sensitive component and potential bottleneck.
- Availability and privilege separation of the broker itself must be ensured.
- Must prevent using the broker as an "overly privileged deputy."
- Open sessions, backend connections, and asynchronous tasks need separate revocation rules.

A broker that accepts arbitrary client-supplied URLs and attaches admin credentials to requests is a dangerous design. The broker must restrict destinations, protocols, and actions, and handle redirects or secondary targets per appropriate policy.

### 8.3. Choosing by enforcement need

| Criterion | Issue credential | Broker |
| --- | --- | --- |
| Target credential appears in workload | Possible | Avoidable |
| Per-operation control | Primarily relies on target permissions | Enforceable at both broker and target |
| Fit for legacy systems | Often easier to integrate | May require adapters |
| Active session revocation | Depends on target and protocol | Depends on both broker and backend sessions |
| Attribution across shared accounts | Requires supplementary evidence | Can keep central context; still correlate target logs |

Neither model guarantees safety on its own. Prove where privilege limits are enforced and what revocation actually affects.

## 9. Lifecycle of one automated privileged access event

### Step 1 — Register workload

Owner registers purpose, environment, resources, and required actions. Credential retrieval privileges are reviewed alongside target resource privileges.

A workload does not self-create a production binding just by sending a request with a valid project name.

### Step 2 — Obtain identity evidence

The workload receives an assertion, certificate, or managed bootstrap credential. This evidence must be scoped to the right recipient and never logged.

PAM checks conditions matching the authentication mechanism: issuer, validity time, trust chain or signature, audience, and policy-relevant attributes.

### Step 3 — Request task-scoped access

The workload submits action, resource, duration, and necessary context. PAM determines identity from authentication proof, not self-asserted usernames.

If change approval applies, the decision must bind to the request scope. A staging change must never retrieve production credentials.

### Step 4 — Issue bounded privilege

The outcome may be:

- A short-lived credential restricted at the target.
- A temporary account with defined permissions.
- A lease governing use of an existing credential.
- A handle to call a broker for a specific operation.

The word "lease" does not explain how privileges are enforced. The design must clarify whether the credential can continue working after the lease expires.

### Step 5 — Execute and observe

The workload uses privileges solely for the approved task. PAM or the broker logs decisions, while the target system logs actual actions.

If the task runs longer than expected, the workload does not switch to a broader credential on its own. It requests an extension or fresh authorization under defined policy.

### Step 6 — Finish and revoke

Upon completion, the workload requests privilege release if supported by the contract. Simultaneously, the system still requires server-side expiration or cleanup so it never depends on clients successfully running cleanup blocks.

Runners can be killed abruptly. If privileges are revoked only by a final pipeline step, privileges can persist unexpectedly.

### Step 7 — Reconcile evidence

Reconcile issuance state, operation outcome, and revocation outcome. A successful "close lease" request at the orchestration layer does not prove the backend session terminated.

Anomalies must have an accountable owner, for example:

- Lease expired yet temporary account was not deleted.
- Rotation requested yet target has not accepted the new credential.
- No target event corresponding to the privilege grant.
- Target activity observed after privilege should have expired.

## 10. TTL, JIT, and revocation must have real meaning

### 10.1. Multiple lifetimes exist in one flow

Do not collapse everything into a single TTL value. Simultaneously, there may exist:

| Object | What does the lifetime control? |
| --- | --- |
| Workload assertion | Period identity proof is accepted |
| PAM API token | Period workload can use the token to call PAM |
| PAM lease | Period usage rights are managed by PAM |
| Target credential | Period target still accepts the credential |
| Target session | Period connection or session stays active |

Example:

```text
T+00 min: PAM issues target credential, 5-minute lease
T+02 min: workload opens connection to database
T+05 min: lease expires
T+06 min: existing connection can still run queries
```

If the database only checks credentials at login and does not drop old connections on TTL, privileges remain usable over the existing session.

Therefore, desired lifetimes must translate into concrete controls: session limits, broker connection closure, target session termination, or an equivalent tested mechanism.

You cannot claim "immediate revocation" simply because access tokens are short-lived.

### 10.2. JIT for workloads

JIT means issuing privileges when needed and within a limited window. It does not force a human to click approve on every API call.

A sound model may be:

- Pre-approved policies for routine operational tasks.
- Each run must still prove right identity and conditions.
- Privileges issued per required resource and duration.
- High-risk tasks require additional approval bound to the specific change.

JIT reduces standing privileges, but cannot fix a policy that lets a workload always request admin access across an entire environment.

### 10.3. Do not simulate MFA with human credentials

Automation should not be solved by letting pipelines hold personal passwords, backup codes, or material used to generate human authentication codes.

M2M requires workload authentication mechanisms. When human judgment applies, it belongs in change or access approval flows, clearly recorded and never turned into sharing personal accounts.

### 10.4. Layered revocation

An incident response action may require:

1. Blocking the identity from requesting new privileges.
2. Halting or revoking issuance of new proof.
3. Invalidating tokens or leases per system capabilities.
4. Revoking or rotating credentials at the target.
5. Terminating active sessions and running tasks where appropriate.
6. Verifying via fresh requests and pre-existing sessions.

Stopping at step 1 does not complete the remaining steps. For self-contained tokens verified offline, revocation decisions may not reach verifiers immediately without supplementary mechanisms.

## 11. Retries, timeouts, and idempotency in automation

Network failures can occur after PAM issues privileges but before the client receives the response. Uncontrolled retries can create multiple credentials or duplicate target tasks.

### 11.1. Distinguish request types

- Reading status is usually easier to retry than creating privileges or executing changes.
- Credential issuance requests may create new accounts or leases.
- Broker requests running migrations may cause changes that cannot be arbitrarily repeated.
- Revocation requests require tracking results, especially when cleanup runs asynchronously.

Never assume "it's all HTTP, so just retry."

### 11.2. Scoped idempotency

An issuance design supporting idempotency must specify:

- Keys bound to an authenticated principal and one business request.
- Same key with different content must be detected.
- Retention scope and validity lifetime are defined.
- Result creation and key recording prevent duplicates under concurrent requests.
- Clients have a way to check status when outcomes are unclear.

Do not reuse the same key across runs. Never allow another workload to fetch results merely by knowing the key.

Idempotency at the PAM API does not make target actions idempotent. Migrations and deployments still need corresponding operation contracts or outcome checks.

### 11.3. Error handling rules

| Situation | Appropriate handling |
| --- | --- |
| Identity proof expired | Obtain fresh proof via valid mechanism, bounded attempts |
| Permission denied | Stop action; log sanitized reason; do not escalate scope to retry |
| Rate limited | Bounded backoff following API guidance if present |
| Timeout after privilege request | Query by request ID or use idempotency per contract |
| Target rejects credential | Check state and rotation; never fall back to shared admin credentials |
| Condition verification system unavailable | Apply designed failure mode; do not drop privileged conditions |
| Mandatory audit fails to write | Handle per approved policy with limits and incident evidence |

"Fail closed" here means never issuing new privileges when mandatory conditions cannot be verified. It does not mean all existing sessions automatically end, nor does it replace availability planning.

If the organization has an emergency mechanism, design it separately with dedicated identity, scope, lifetime, and evidence. A line saying "if PAM fails, use backup root password" inside a pipeline is an uncontrolled access path.

### 11.4. Pseudocode for handling privileges

```text
identity = obtain_workload_identity()
request = build_request_for_one_action_and_target()

grant = pam.request_access(identity, request, unique_request_key)

if grant.result != ALLOWED:
    stop_without_privileged_action()

try:
    verify_grant_matches_expected_action_target_and_expiry(grant)
    result = execute_bounded_operation(grant)
    record_sanitized_result(result)
finally:
    request_release_if_supported(grant.id)
    record_release_state_without_secret_material()
```

This describes flow logic, not a runnable library. The `finally` block helps clean up while the process stays alive; server-side expiration and reconciliation remain essential.

## 12. Caching and rotation: reducing load without residual privilege

### 12.1. Credential caching is a security decision

Caching reduces latency, yet extends where credentials reside. If caching is needed:

- Store only within the matching workload and authorization context.
- Expire before or exactly when the credential should no longer be used.
- Never share caches between production and staging.
- Never return a prior run's credential to a new run when privileges are run-bound.
- Never bake caches into images, artifacts, shared volumes, or unintended backups.
- Limit concurrency so multiple threads do not issue duplicate fresh credentials simultaneously.

Cache keys must include privilege-distinguishing factors such as identity, audience, environment, resource, action, and credential profile. If policy binds to run or change, those bindings must also be preserved accurately.

A cache key containing only the secret name can cause different workloads to use the wrong privileges.

### 12.2. Do not renew indefinitely

Clients must know when credentials expire and renew only per policy. Renewal must re-evaluate required conditions, especially if:

- Workload was disabled.
- Change was closed or approval revoked.
- Environment is frozen.
- Credential profile or target permissions changed.

Auto-refreshing every minute without a task end time turns JIT privileges into standing access.

### 12.3. Synchronized rotation with consumers

For legacy long-lived credentials, rotation must cover consumers switching to the new credential.

Questions to answer:

- Is the new credential activated at the target before or after publishing to consumers?
- Is there a valid overlap window, and how long does it last?
- Do old connections stay active after rotation?
- Do workloads detect stale caches and update safely?
- When updates fail, what state is recorded?
- Who handles cases where the old credential may have leaked?

Never log "rotation succeeded" just because the vault saved a new value. Verify target and consumer states per the integration contract.

If rotation stems from suspected compromise, keeping the old credential for fallback may preserve an attacker's access path. Decisions must reflect rotation reason and risk severity, not merely keeping pipelines running.

## 13. Protecting credentials in automation environments

A short-lived credential remains sensitive while valid. Limiting TTL does not replace protecting where it is used.

### Common credential exposure points

- Printing full requests or responses during debugging.
- Shell tracing showing arguments containing tokens.
- Putting secrets on the command line where monitoring tools collect them.
- Creating temporary files with overly broad read permissions.
- Packaging configuration files containing credentials into artifacts.
- Passing environment variables to plugins, subprocesses, or tasks that do not need them.
- Saving crash dumps or error reports containing sensitive memory regions.
- Running builds from untrusted sources on runners with production privileges.

Environment variables are not an isolated secret vault separate from the process. If a process or tool allowed to read the environment is compromised, the credential can be stolen.

### Design measures

- Inject credentials only into the step needing them and for the needed duration.
- Use credential-passing interfaces that avoid exposure via logs or arguments when supported by tools.
- Restrict file permissions if temporary files are unavoidable and clean up via platform mechanisms.
- Keep untrusted code execution outside runners or boundaries holding production privileges.
- Review permissions of plugins, actions, images, and libraries loaded into privileged jobs.
- Use log masking as a supporting layer; never treat string masking as a leak guarantee.
- Restrict network egress as needed to limit sending credentials to arbitrary destinations.
- Design credentials with narrow enough privileges and lifetimes to limit damage if stolen.

When troubleshooting errors, log request IDs, error codes, and sanitized metadata. Never log tokens, private keys, or full credential-issuance responses.

## 14. Audit: linking identity, decision, and action

### 14.1. What should evidence answer?

A review should be able to answer:

1. Which workload requested access?
2. On what source was identity verified?
3. Which policy and version allowed or denied it?
4. What privileges were granted, on which resource, and for how long?
5. Which run and change were associated?
6. What actions actually occurred on the target?
7. How were privileges and sessions revoked?

Client-submitted run IDs are only one piece of data. To serve as strong evidence, they must bind to a verified identity or trustworthy recording source.

### 14.2. Example sanitized event

```json
{
  "event_type": "pam.access.granted",
  "request_id": "req-742",
  "workload_identity": "project-billing/pipeline-deploy",
  "identity_issuer": "ci-identity.example.invalid",
  "environment": "production",
  "run_id": "run-2026-042",
  "change_ref": "change-1842",
  "policy_id": "billing-prod-deployment",
  "policy_version": "v7",
  "action": "deployment.update",
  "target": "prod/billing/billing-api",
  "grant_id": "grant-913",
  "duration_seconds": 300,
  "decision": "allow"
}
```

The event contains no access token, raw assertion, or target credential. IDs only illustrate evidence structure.

For target system logs, an appropriate correlation mechanism is needed:

- Distinct target identities per workload or run where possible.
- Session or transaction IDs recorded by both sides.
- Deployment metadata established from trusted sources.
- Broker-stored mappings between requests and backend sessions.

If all actions appear under a single `shared-admin` account with no trustworthy mapping, do not claim per-workload accountability is achieved.

### 14.3. Operational quality of audit

Pay attention to:

- Time synchronization and timestamp conventions.
- Completeness of allow, deny, renew, and revoke events.
- Read authorization for logs and protection against unauthorized modification.
- Monitoring failures in transporting or storing events.
- Queryability by workload, target, and grant ID.
- Retention period per organizational data policy.

Client-only logs are insufficient because a compromised workload can suppress or alter logs. Evidence at PAM, the broker, and the target enables cross-verification.

### 14.4. Anomaly detection signals

Useful signals:

- Workload requesting access to a resource never used before.
- Sharp spike in leases or denied requests.
- Requesting privileges without a valid run.
- Renewals exceeding normal task duration.
- Credentials used from locations outside expected boundaries.
- Target account continuing activity after revocation was requested.
- Mapping or policy changes right before a major privilege issuance.

Each signal needs appropriate thresholds and context. A single IP address is rarely enough to identify a workload, especially when many jobs share NAT or proxies.

## 15. Risks to test

| Risk | Example | Control to prove |
| --- | --- | --- |
| Identity spoofing | Client claims to be production pipeline | Mapping based on proof from trusted source |
| Wrong audience usage | Token for another API presented to PAM | Token audience validation |
| Cross-environment escalation | Staging retrieves production credentials | Environment binding in policy and credential profile |
| Broker abuse | Swapping target so broker uses privileges elsewhere | Server-side target and action restrictions |
| Self-escalation | Workload modifies policy then grants itself access | Separate policy administration from runtime privileges |
| Credential leakage | Build plugin exfiltrates token | Isolate privileged steps, restrict secrets and egress |
| Incomplete revocation | Lease closes yet backend session keeps running | Test new credentials, new connections, and old sessions |
| Lost attribution | Multiple workloads share target account | Distinct identities or reliable session mappings |
| Residual privileges | Project deleted yet PAM bindings remain | Lifecycle synchronization and owner reviews |
| Duplicate actions | Timeout causes job to run migration twice | Idempotency contract and target outcome checks |

Accepting unexpired proof does not prevent replay on its own. Protection depends on mechanism: bearer tokens can be reused if stolen; designs must mitigate risk via lifetimes, audience restrictions, channel protection, and appropriate bindings or detection.

Do not add a `nonce` field and claim replay is solved. The verifier needs the validation contract and state required for that field to carry security meaning.

## 16. Scenario: pipeline compromised during deployment

### Context

A pipeline was granted 5 minutes to update the billing deployment. A component inside the job is suspected of exfiltrating credentials. At discovery time, the workload is still running and has an open connection to the target system.

### Analysis

At least three possibilities must be addressed:

- Current credential was stolen and used outside the job.
- Workload can still request new credentials.
- Already-open sessions retain privileges even if new credentials are disabled.

Rotating only the target password may not stop the workload from requesting a fresh password. Disabling only the workload identity may not terminate the existing session.

### Response approach

1. Isolate or stop the runner per incident response procedures to halt execution of suspected code.
2. Block the workload identity from requesting new privileges and address issuance of new proof.
3. Identify associated leases, tokens, temporary accounts, and sessions.
4. Revoke or rotate target credentials while handling active sessions per target capabilities.
5. Preserve necessary logs and metadata, avoiding raw secrets in incident records.
6. Inspect actual target changes and expand investigation scope per evidence.
7. Restore the workload only after fixing the compromise source and re-verifying policies.

### How to prove containment

Test separately:

- Old workload cannot request new privileges.
- Old credential cannot open new connections.
- Old session cannot continue operating out of intended bounds.
- No fallback path using another admin credential remains.
- Logs show decisions and actual results, including failed steps.

If a test fails, document remaining privileges and active mitigations. Never mark revocation complete based on a single PAM API response.

## 17. Design exercise: M2M for deployment

This exercise uses a simulated environment or test resources. No production credentials are needed.

### Problem statement

Design access for `billing-deploy-prod` with requirements:

- Updates only the billing deployment.
- Each privilege grant lasts at most 5 minutes.
- Verified change reference required.
- Separates staging and production.
- Prevents the workload from modifying policies or granting privileges to other workloads.
- Produces evidence of privilege grant, operation, and revocation.

### Part A — Privilege mapping

Create a table describing:

| Component | Needs to define |
| --- | --- |
| Workload | Logical identity, owner, and evidence source |
| PAM | Permitted actions, profile, and constraints |
| Target | Actual enforceable permissions |
| Credential | Issuance method, lifetime, and storage locations |
| Session | How opened, closed, and terminated when needed |
| Audit | Correlation ID and trusted log sources |

Specify where each limit is enforced. If a limit exists only in documentation without system checks, mark it as unmet.

### Part B — Describing the happy path

Write the sequence of steps from obtaining identity proof to closing privileges. Point out the events logged at each boundary.

If using a broker, specify how the workload sends actions and how the broker verifies targets. If issuing credentials directly, specify how credentials are restricted at the target and how they expire.

### Part C — Negative tests

| Test | Expected outcome |
| --- | --- |
| Staging workload requests production | Denied |
| Token with audience other than PAM | Authentication denied |
| Right workload switches to a different deployment | Authorization denied |
| Change reference does not match target | No privilege granted |
| Requested duration exceeds policy | Denied or capped per published contract |
| Workload tries to edit its own policy | Denied |
| Resend same request after timeout | No extra privilege created beyond idempotency contract |
| Same idempotency key with altered payload | Conflict detected |
| Expired credential used to open new connection | Target denies per design |
| Session opened before privilege expires | Outcome matches committed session management mechanism |
| Mandatory condition-checking system fails | Does not drop conditions to grant access |
| Job killed before cleanup step | Server-side expiration and reconciliation still handle privilege |

If the system has revocation propagation delay, measure and document it. Completion criteria must use verified behavior, not hopes that "it will probably expire."

### Part D — Handover evidence

Exercise deliverables include:

- Identity and authorization flow diagram.
- Illustrative policy with specific resources.
- Mapping of PAM privileges to target permissions.
- Lifetime table for each type of proof, credential, and session.
- Positive, negative, and revocation test results.
- Sanitized log examples correlatable to a single run.
- Owner, retirement procedure, and incident response approach.

This is design and technical evidence for M2M access; it does not replace a full professional review of a production system.

## 18. Self-check

**1. Is a valid workload token enough to retrieve production credentials?**

No. PAM still needs to check bindings, actions, resources, and mandatory conditions. The target system must also enforce corresponding permissions.

**2. Once a vault stores secrets, do we still need to worry about bootstrap credentials?**

Yes. Bootstrap credentials can be the key to retrieving other secrets. Their identity, scope, protection, rotation, and revocation must all be managed.

**3. Does a 5-minute lease guarantee privileges stop after 5 minutes?**

Only when mechanisms across PAM, target credentials, and sessions actually produce that behavior. Both new connections and already-open sessions must be tested.

**4. Should one automation identity be shared across all environments?**

Sharing expands blast radius and hinders attribution. Split along meaningful privilege and lifecycle boundaries.

**5. Why shouldn't M2M use an employee's administrative account?**

It blurs human and workload identities, complicates authorization, revocation, and accountability, and can make automation depend on personal credential lifecycles.

**6. Does a broker eliminate all credential risks?**

A broker can keep target credentials outside the workload, but still needs caller authentication, action restrictions, backend privilege protection, audit logging, and session management.

## 19. Key principle to remember

Good M2M design in PAM must connect **trustworthy workload identity → scoped authorization decision → real enforcement at target → action evidence → verified revocation**.

Short-lived credentials, vaults, JIT, and brokers are tools to achieve that control chain. Design quality shows in the privileges a workload can actually exercise and the ability to explain, bound, and end those privileges in every run.
