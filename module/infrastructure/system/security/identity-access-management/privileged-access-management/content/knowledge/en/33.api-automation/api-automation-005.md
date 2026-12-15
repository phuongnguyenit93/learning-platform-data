# Ephemeral API token

## 1. Why does PAM automation need short-lived tokens?

A deployment pipeline needs to call PAM to retrieve credentials for a service account. A maintenance job needs to open an administrative session for ten minutes. An incident response system needs to call an API to revoke privileges of a suspected compromised account. If these tasks share an administrative API key lasting many months, exposing the key in logs, environment variables, or job runners can turn a brief incident into prolonged access.

An **ephemeral API token** is a token issued for a specific need, with a short lifetime, designed to lose value once that need ends. In PAM, the token should bind to a verified automation identity, a job, a minimal permission set, and a clear intended audience. The token is not proof that every action of the job has been approved.

For example, job `deploy-orders-742` is permitted only to read one deployment secret for five minutes. This job's token must not create administrative accounts, edit PAM policies, read the entire vault, or be used against another API. After the job finishes, the organization can trace who authorized it, which workload received the token, where the token was used, and how the retrieved credential was handled.

Short-lived tokens are one part of privileged access control: identity inventory, least privilege, just-in-time access, vault credential management, monitoring, and evidence retention. They do not replace those controls by themselves.

After this lesson, learners will be able to:

- Distinguish token lifetime from approval duration, credential lease, and administrative session duration.
- Design token issuance requests by workload, job, scope, resource, and audience.
- Explain differences among expiration, revocation, renewal, re-issuance, and single use.
- Integrate tokens into automation without creating a new uncontrolled long-lived credential.
- Build audit flows and incident response for exposed or out-of-scope token usage.

## 2. Short-lived is a time attribute, not the entire security model

A bearer token can be used by whoever holds it, unless the system requires additional sender-binding proof. If a token is stolen while still valid, the holder can try to exercise its privileges. A short TTL reduces the usable window; it does not prevent unauthorized usage within that window.

Consider all of the following dimensions simultaneously:

| Control dimension | Design question | Example in PAM automation |
|---|---|---|
| Identity | Who or which workload may receive the token? | Deployment workload from a verified production environment |
| Permissions | Which actions does the token allow? | Only `credential:read`, no policy-modification rights |
| Resource | Which object does the permission apply to? | Only secret `orders-db/deploy` in the production vault |
| Audience | Which API is permitted to accept the token? | PAM credential API, not the identity administration API |
| Time | During which window is the token accepted? | Five minutes and never exceeding the JIT grant window |
| Context | Which job must the request belong to? | Job `deploy-orders-742`, production environment |
| Usage constraints | Is sender proof or usage count limit required? | Verified workload key or single-use redemption token |
| Revocation and evidence | How can acceptance stop and usage be traced? | Revoke grant, log token ID and API decisions |

Setting a 60-second TTL while allowing reads of every secret still creates a large blast radius. Conversely, a very narrow scope whose token can be renewed indefinitely effectively creates standing access.

### 2.1. Credential types commonly confused with each other

| Concept | Meaning | Inference to avoid |
|---|---|---|
| Static API key | Credential used to call an API, typically lasting until rotated or revoked | The word "key" indicates neither lifetime nor privilege level |
| Short-lived access token | Credential accepted by an API for a bounded period | Not implicitly single-use or instantly revocable |
| Single-use token | Token permitted to be redeemed successfully once via server-side state | Short TTL does not automatically create single-use semantics |
| Refresh credential | Credential usable to request new access tokens | Can live longer than access tokens and requires tight protection |
| Credential lease | Management period of a credential issued or loaned by a vault | Vault API token expiration does not guarantee the retrieved credential lost validity |
| JIT grant | Approved privilege with bounded time and scope | Tokens must not extend grants once grants expire |
| Privileged session | Active access session on a target system | Sessions may continue after session-opening tokens expire unless separately controlled |

"Ephemeral" must translate into verifiable requirements: maximum lifetime, issuer, scope, re-issuance conditions, termination method, and evidence to retain.

## 3. Trust model of the token issuance flow

A basic design has five components:

1. **Workload**: pipeline, runner, or automated service needing to perform work.
2. **Identity verifier**: checks workload proof, service identity, or accepted bootstrap mechanism.
3. **Token issuer and policy decision point**: cross-checks identity, job, privileges, and approvals to issue an appropriate token.
4. **PAM resource API**: receives the token and enforces controls on each request.
5. **Evidence system**: correlates issuance, usage, denial, revocation, and task outcome events.

```mermaid
sequenceDiagram
    participant W as Deployment workload
    participant I as Token issuer / policy
    participant P as PAM API
    participant V as Vault / target system
    participant A as Audit log
    W->>I: Workload proof + job-scoped request
    I->>I: Verify identity, grant, scope, and lifetime
    I-->>W: Short-lived, restricted-privilege token
    I->>A: Token issuance event, without token
    W->>P: Token + request to specific resource
    P->>P: Validate token and request authorization
    P->>V: Permitted operation
    V-->>P: Result / credential per separate policy
    P->>A: Decision and result, sensitive data masked
    P-->>W: Result
    W->>I: Job completion notice / revocation request
    I->>A: Revocation outcome and grant state
```

The diagram is a logical model, not a guarantee that every product exposes a matching endpoint. The token issuer, policy engine, and PAM API may be deployed in one system or multiple systems.

### 3.1. The bootstrap problem: what is presented to request the first token?

The workload must prove its identity before receiving a token. If a runner uses a fixed administrative API key to request short-lived tokens, that long-lived credential remains a critical risk point. Renaming the credential "bootstrap secret" does not reduce its privilege.

Design directions can include:

- Platform-issued workload identity verified by the token issuer.
- Managed machine or service identity with proof-of-possession mechanisms.
- Bootstrap certificates or credentials held in protected storage with restricted token-issuance scope and rotation cycles.

The goal is reducing long-lived secrets held directly by applications. The root of trust cannot be eliminated: keys, platform identities, and trust relationships between proof issuers and token issuers must be governed.

For example, checking only the string name `production` sent by the job itself is insufficient. The system must verify it against trustworthy identity proof, verified execution environment, and organizational policy. Similarly, a `job_id` in the request body serves business correlation but does not prove by itself that the caller owns that job.

### 3.2. Effective privilege must be the intersection of limits

A helpful mental model is:

```text
Effective privilege
  = baseline identity permissions
    ∩ permissions in valid grant/approval
    ∩ permissions requested and granted for the token
    ∩ resource policy at processing time
    ∩ contextual conditions still satisfied
```

This notation expresses constraints that must hold simultaneously, not an algorithm replacing real authorization. Never union permissions from sources while dropping their limiting conditions.

If a workload is only permitted to deploy the Orders application, a token request for Payroll system secrets must be denied. If the grant only allows reading credentials, the token must not add account-creation rights even if the caller passes that scope in the request.

## 4. Designing the token issuance contract

Token issuance requests need enough information for the server to decide, while clients must never unilaterally decide final privileges.

The example below is an **illustrative contract**, not a vendor standard API. Endpoint and field names must map to the actual implementation. Values in `<...>` are placeholders, not runnable credentials.

```http
POST /example/pam/token-requests HTTP/1.1
Host: pam.example.invalid
Content-Type: application/json
Authorization: Bearer <workload-proof-not-PAM-token>

{
  "audience": "pam-credential-api",
  "requested_actions": ["credential:read"],
  "resource": "vault/prod/orders-db/deploy",
  "requested_ttl_seconds": 300,
  "job_id": "deploy-orders-742",
  "grant_id": "grant-orders-219",
  "request_id": "token-request-742-01"
}
```

The server must verify identity and proof validity before trusting any field. `requested_actions` and `requested_ttl_seconds` are client requests; policy may reject or issue narrower, shorter limits. Clients must read and check the issued response rather than assuming the request was granted intact.

Example response:

```json
{
  "access_token": "<secret-token-for-illustration-only>",
  "token_type": "Bearer",
  "expires_in": 300,
  "token_id": "tok-742-a1",
  "granted_actions": ["credential:read"],
  "resource": "vault/prod/orders-db/deploy",
  "audience": "pam-credential-api"
}
```

Token issuance responses contain secrets. Use secure connections, apply no-cache directives per applicable protocol, and prevent proxies, APMs, debug logs, or request/response recorders from capturing this content. `token_id` is a tracing identifier, not a copy of the token.

### 4.1. Information to attach to the token or server state

| Information | Role |
|---|---|
| Issuer | Identifies the issuing source trusted by the API |
| Subject | Identity the token represents |
| Actor or delegation chain | Distinguishes acting workload from delegating user or service, when delegation exists |
| Audience | Limits target APIs permitted to accept the token |
| Actions or scopes | Operations the token is permitted to request |
| Resource boundary | Resources, vaults, accounts, or tenants in scope |
| Issued-at, not-before, expires-at | Timestamps to validate per token format |
| Token ID | Correlates events and supports revocation if available |
| Job and grant reference | Links token to job and approval decision |
| Sender binding | Key/certificate binding details if implementation supports it |

Not all information has to reside inside a self-contained token. For opaque tokens, the server can look them up via managed state. For self-contained tokens, avoid stuffing sensitive data or excessive internal details into payloads.

A signed token does not mean an encrypted payload. Never put passwords, private keys, or vault secrets into access token claims.

## 5. Choosing TTL by job and privilege window

TTL should derive from execution time needed, token issuance latency, safe re-issuance capability, and resource risk level. Do not pick one organization-wide number ignoring different workflows.

Internal examples:

| Task | Expected duration | Restriction direction |
|---|---|---|
| Read one secret to begin deployment | A few seconds | Token valid just enough for the read step, resource-scoped |
| Open an approved administrative session | Around one minute to establish | Short-lived session-opening token; session duration has separate policy |
| Run maintenance batch | Twenty minutes | Issue tokens per stage, re-check privileges when needed |
| Sensitive privilege modification | Short operation | Narrow-scoped token, explicit grant, possibly dual control |

The durations above only describe scenarios; measure and tune against the real system.

### 5.1. Do not exceed root privilege expiration

At issuance time, constraints can be pictured as:

```text
expires_at(token) <= min(
    issuance_time + max_TTL_per_policy,
    grant_end_time,
    permitted_job_end_time,
    other_delegation_limits_enforced_by_policy
)
```

Tokens do not necessarily always expire alongside the credential used to authenticate token issuance; that relationship depends on the delegation model. What is mandatory is clearly defining which bound governs granted privileges and never silently extending grants or delegation chains against policy.

For instance, a JIT grant ends at 10:20. A workload requests a 5-minute TTL token at 10:18. If the requested privilege must end with the grant, the token may only be issued until 10:20 or the request is denied. Issuing until 10:23 exceeds the permitted window.

### 5.2. Expiration and clock skew

The API must validate time per rules of the token format used. Once past an expiration timestamp, reject the token. If clock skew tolerance exists, treat tolerance as part of the effective acceptance window, configure it tightly, and monitor clocks across components.

Clients should request tokens close to usage time and proactively obtain fresh tokens an appropriate safety margin before expiration. Never arbitrarily add or subtract many minutes at every layer to "avoid errors," as cumulative tolerances make effective TTL much longer than designed.

`expires_in` helps clients schedule, while acceptance belongs to the server. A wrong client clock must never make an expired token valid.

## 6. APIs must validate and authorize on every request

Receiving a token does not mean the API can skip authorization. At minimum check:

1. Token has a supported format and was issued by a trusted source.
2. Token integrity or status is verified per chosen mechanism.
3. Token has reached its valid-from time and has not expired.
4. Audience matches the receiving API.
5. Identity, tenant, and token context match the accessed resource.
6. Requested action is within granted permissions and still allowed by policy.
7. Revocation, grant, sender-binding, or usage-count conditions are checked if required by the model.

For signed tokens, do not merely decode the payload and trust claims. Verify the signature using trusted keys and allowed algorithm configurations. For opaque tokens, lookups must go through a trusted component with bounded timeouts and caching.

```text
handle(request):
    token = extract_supported_token(request)
    identity_and_limits = verify_token(token)
    require_valid_time(identity_and_limits)
    require_expected_issuer_and_audience(identity_and_limits)
    require_active_grant_if_policy_requires(identity_and_limits)
    require_sender_proof_if_bound(identity_and_limits, request)

    resource = resolve_resource_in_trusted_tenant_context(request)
    require_allowed_action(identity_and_limits, request.action, resource)
    require_current_resource_policy(identity_and_limits.subject, resource)

    result = execute_with_required_concurrency_controls(request, resource)
    record_redacted_audit_event(identity_and_limits, request, result)
    return result
```

This is pseudocode illustrating control steps, not a token verification library to copy into production. Ordering and transaction boundaries must be designed per operation type. For sensitive changes, checking privileges too early and executing much later creates a gap if the grant is revoked in between.

### 6.1. Do not confuse scope with access to every object

Scope `credential:read` only describes an action category. The API must still verify which credentials the token may read. If a caller changes the path from Orders secret to Payroll secret and still reads it, the system has a resource authorization flaw even with a one-minute TTL.

Similarly, caller-sent `tenant_id` or `vault_id` must not bypass boundaries granted to the identity. Cross-check trusted identity and policy, while preventing aliases, equivalent paths, or alternate object identifiers from slipping past checks.

## 7. Self-contained vs. opaque tokens: impact on revocation

Two models can both use short TTLs while differing in how the system knows whether a token remains usable.

| Model | Typical verification method | Design consequences |
|---|---|---|
| Self-contained token, locally verified by API | Verify signature and claims with trusted data | Without checking revocation state, tokens may stay accepted until expiry |
| Opaque token with state lookup | API or gateway queries component holding token state | Can reflect revocation faster, but depends on lookup availability and cache |
| Hybrid model | Local verification plus state checks for selected actions | Must specify what each step checks, cache duration, and failure handling |

You cannot conclude "JWTs cannot be revoked" or "opaque tokens always revoke instantaneously." Self-contained tokens can incorporate revocation lists or grant checks; opaque tokens still face delays when state is cached or unsynchronized.

For example, the token issuer marks a revocation at 10:02, but the gateway caches allow decisions for 60 seconds. The token may still be accepted during that cache window depending on implementation. Measure acceptance stop times at enforcement points, not merely issuer database update timestamps.

### 7.1. Expiration, revocation, and disabling identity are three separate things

- **Token expiration**: token stops being accepted after its time limit.
- **Token or grant revocation**: system actively withdraws privileges before expiration, with effect depending on enforcement mechanism.
- **Disabling workload identity**: prevents the identity from requesting further tokens or exercising related privileges; already-issued tokens may require separate revocation measures.

If a workload is compromised, revoking one token while the workload can still request new tokens will not stop re-issuance. Identify and handle the issuance source as well.

### 7.2. Do not use signing key rotation as the default revocation mechanism

Rotating signing keys can impact many tokens and many APIs simultaneously. It suits key management and certain incidents, but should not be the sole method to revoke one specific job. Moreover, APIs caching old keys may not reflect changes immediately.

Distinguish scheduled key rotation, compromised-key response, and revoking a single workload's privileges. These events have different blast radii and coordination requirements.

## 8. Renewal, re-issuance, and long-running jobs

A twenty-minute job does not necessarily need a twenty-minute token TTL. Split the work into stages and issue tokens close to when each stage performs privileged operations.

```text
10:00  Job starts, workload and grant verified
10:01  T1 issued for credential read step, expires at 10:06
10:02  Read step finishes; T1 not saved into artifacts
10:08  Before next step, re-verify grant and policy
10:08  T2 issued with permissions for next step, if still allowed
10:20  Grant ends; reject token issuance past this window
```

Issuing T2 must not be automatic just because T1 was once valid. The system must verify the identity remains active, the job remains permitted to run, the grant remains valid, and current policy permits the requested privileges.

### 8.1. Limits of refresh credentials

If a client holds a three-month refresh credential and can continuously request admin tokens, five-minute access tokens have not eliminated long-lived privilege. Govern refresh credentials as privileged assets:

- Token-request capability must have its own scope and lifetime.
- Renewal must never extend a grant past approval.
- Absolute lifetime limits or appropriate re-authentication conditions are needed.
- On incident, revoke the re-issuance source and issued tokens per system capability.

If rotating refresh credentials on every use, design concurrency handling and reuse detection. Never assume rotating a refresh value on the client suffices to invalidate the old value on the server.

### 8.2. Multiple workers within one job

Avoid sharing one broad bearer token across all child processes. Each component should receive only the privileges needed for its part. If the platform supports issuing tokens for sub-steps or sub-tasks, ensure child tokens never hold broader privileges than the original delegation chain.

Clients must also coordinate when multiple threads notice a token nearing expiration. Simultaneous token requests can cause overload, leave too many active tokens, and hinder tracing. Coordinate issuance in one protected component, limit concurrency, or issue per task identity. Never trade away short TTLs by stretching them arbitrarily just to reduce token-fetch requests.

## 9. Single-use tokens and sender binding

### 9.1. Single-use tokens require state and atomic operations

A token described as single-use yet carrying only a `max_uses: 1` claim will not stop two API instances from accepting it concurrently. The server needs atomic state consumption or an equivalent guarantee ensuring only one redemption succeeds.

Example states:

```text
ISSUED -> REDEEMED
ISSUED -> EXPIRED
ISSUED -> REVOKED
```

Two concurrent requests must not both transition `ISSUED` to `REDEEMED`. However, **redeeming once does not mean the business operation ran once**. If the server already changed permissions on the target system but the response was lost, the client does not know whether the operation completed.

Therefore, distinguish single-use tokens from operation idempotency. Systems can use task identifiers, store outcomes, and provide status-query mechanisms. Never blindly mint a new token and repeat sensitive changes.

### 9.2. Sender-constrained tokens reduce stolen-token usability

In a sender-constrained model, holding the token alone is insufficient; the client must also prove possession of a bound key or connection identity. This works only when the API properly verifies the proof and binds it to the token.

Determine where secure connections terminate, how gateways forward proof, trustworthiness of internal headers, and how clients are prevented from spoofing headers. Putting a certificate identifier in a claim without verifying it at the API creates no binding.

If both the token and corresponding key are stolen from a compromised runner, protection depends on key-storage and execution mechanisms. Sender binding adds control; it does not replace runner isolation or privilege limits.

## 10. Keeping tokens safe in pipelines and services

### 10.1. Minimize places where tokens appear

Prefer provisioning tokens within the process or task scope needing them, holding them in memory only as long as needed, and ending usage scope when the step completes. When frameworks require passing credentials via environment variables or temporary files, restrict read permissions and lifetimes, and inspect how child processes and diagnostic tools access them.

Never store tokens in repositories, shared configs, images, build caches, artifacts, test results, or job outputs. Never pass bearer tokens in query strings because URLs are logged across many layers. Use API-supported credential-passing mechanisms over secure connections and configure redaction across all layers.

Tokens in memory are also not absolutely protected: crash dumps, debuggers, compromised processes, or observability tools can expose data. Minimizing lifetimes and restricting execution-environment access remain necessary.

### 10.2. Multi-layered log masking for tokens

CI system masking is a supporting layer, not a guarantee that every transformed variant of a token is masked. Avoid logging secrets in the first place:

- Disable shell tracing in token-handling steps.
- Do not log full requests/responses or authentication headers.
- Do not attach tokens to error messages, tickets, or telemetry data.
- Do not export tokens through cross-job outputs when unnecessary.
- Configure gateways, APMs, and log collectors to redact credentials at their respective layers.

For API results returning passwords or vault secrets, redaction rules must apply to those results as well. Protecting API tokens while logging returned credentials still defeats PAM goals.

### 10.3. Trusted runners and boundaries between tasks

If a runner receives both untrusted source code and production tokens, malicious code in a build step can read the token. Separate untrusted contexts from privileged steps, verify job origins, and keep tokens out of steps that do not need them.

Reused runners need mechanisms to wipe environments, temporary files, variables, and credential stores between jobs. Never assume an expired token means the environment holds no other sensitive data, especially credentials retrieved from a vault.

## 11. Errors, retries, and mid-flight failures

Automation must distinguish authentication failures, insufficient permissions, business errors, and infrastructure errors to avoid repeating dangerous actions.

| Situation | Handling direction |
|---|---|
| Token expired before sending request | Obtain fresh token if identity and grant remain valid |
| Token denied due to wrong audience or invalid proof | Stop, fix configuration; do not loop indefinitely |
| Identity not permitted to access resource | Stop and log denial decision; do not automatically request broader scope |
| Rate limited | Follow API retry guidance with backoff and attempt cap |
| Timeout after privilege-changing operation | Query status or use idempotency; do not assume unexecuted |
| Token issuer unavailable | Stop step needing fresh token; apply designed incident policy |
| Token status lookup system unavailable | Enforce defined failure rules; for sensitive privileged operations, do not skip checks |

Exact HTTP codes depend on the API contract. Do not see a single error code and automatically renew tokens; inspect the API-published error category and cap retries.

### 11.1. Do not fall back to shared admin credentials on error

A branch saying "if token issuance fails, use backup admin key" turns infrastructure failures into policy bypasses. If the organization needs break-glass access, it must be a dedicated governed flow: trigger conditions, accountable person, minimal permissions, lifetime, monitoring, and post-use reconciliation.

The existence of an emergency flow does not authorize a pipeline to pick it just to finish a deployment.

### 11.2. Cancelled jobs or vanished runners

Client cleanup blocks may not execute when a runner loses power, is forcibly killed, or is compromised. Therefore:

- Tokens need TTLs independent of whether clients signal completion.
- Grants and job states need server-side expiration or reconciliation.
- Privileged sessions and downstream credentials need their own lifetimes or revocation mechanisms.
- When a job-completion API exists, record outcomes and handle failed notifications.

Do not describe "best effort" cleanup as proof that all privileges were withdrawn.

## 12. Token expiration does not revoke all downstream effects

This is critical when combining ephemeral tokens with vaults, rotation, and session monitoring.

### 12.1. Vault-reading token and retrieved credentials

Suppose token T expires after five minutes. In the first minute, T retrieves a long-lived administrative account's password. T expiring does not automatically change that password. If the password was copied, anyone holding it can keep using it under target system rules.

Depending on product and resource type, organizations may apply dynamic leased credentials, check-out/check-in, post-use rotation, or access mechanisms that never return secrets to callers. Verify actual capabilities and target outcomes rather than inferring from token TTL.

### 12.2. Session-opening token and active sessions

A token used to open a session may expire while an SSH, RDP, or long-lived API session persists. Determine whether sessions have maximum duration, idle timeout, privilege re-checks, and disconnection upon grant revocation.

If tokens are checked only at session setup, never promise token expiration terminates sessions. Logs must correlate token, grant, and session IDs to coordinate revocation or investigation.

### 12.3. Changes outliving the token

A token living 60 seconds with permission to create accounts, add SSH keys, or assign standing roles can establish long-lived access paths. TTL limits only the window to send initial requests, not the persistence of changes those requests caused.

For such actions, restrict standing-change permissions, control approvals, and record before/after states. If temporary access is required, permissions on the target system themselves need termination mechanisms and revocation evidence.

## 13. Audit evidence and monitoring

Audit aims to reconstruct the decision chain without storing credentials. A useful event chain includes:

```text
Workload identity
    -> token issuance request
    -> grant/policy decision
    -> token_id
    -> API request and resource
    -> execution outcome
    -> credential lease or session_id, if any
    -> job completion / revocation / expiration
```

Each event should include trustworthy timestamps, correlation IDs, actor identifiers, actions, protected resource references, outcomes, and appropriate reason codes. For delegated privileges, distinguish approver, delegating identity, and executing workload.

Example credential-redacted event:

```json
{
  "event_type": "pam_api_access_decision",
  "correlation_id": "corr-deploy-742",
  "token_id": "tok-742-a1",
  "workload_id": "orders-deployer-prod",
  "job_id": "deploy-orders-742",
  "grant_id": "grant-orders-219",
  "action": "credential:read",
  "resource_ref": "orders-db-deploy-prod",
  "decision": "allow",
  "policy_version": "policy-orders-17",
  "result": "success"
}
```

Never store access tokens, refresh credentials, or returned secrets in events. Token IDs and resource references remain internal data requiring access control, retention policies, and integrity protection. For opaque tokens, use dedicated audit identifiers rather than raw token values as correlation IDs.

### 13.1. Metrics and anomaly signals

- Tokens issued for resources or environments rarely used by the workload.
- One job requesting abnormally many tokens or repeatedly hitting scope denials.
- Tokens attempted with wrong audience, wrong resource, or after grant expiration.
- Latency from revocation to last API acceptance exceeding defined targets.
- Privileged sessions or credential leases remaining active after job completion.
- Tokens or credentials detected in logs and artifacts by appropriate scanners.

Increased token issuance can stem from workload growth, retry bugs, or suspicious activity; check context before concluding. Measurements must rely on data at decision and enforcement points, not merely "revoked" record counts from the issuer.

## 14. Practical scenario: deploying Orders via PAM

### 14.1. Requirements

Operations wants the Orders deployment pipeline to read credentials for updating the production database. The approved change window is 10:00–10:20. The pipeline must not read other apps' secrets, create accounts, or alter PAM policies.

Proposed design:

1. Workload `orders-deployer-prod` proves identity via mechanisms accepted by the platform and PAM.
2. Server cross-checks workload, environment, job, and the change window's grant.
3. Token grants read access only to `vault/prod/orders-db/deploy`, audience is the PAM credential API, max TTL five minutes and never exceeding the grant window.
4. Pipeline receives the token only in the step calling PAM, without passing it through artifacts or logs.
5. API verifies action, resource, time, and policy state conditions.
6. Retrieved credentials are managed via lease or appropriate rotation; this step has separate evidence.
7. When the job ends or is cancelled, the system closes job privileges and handles tokens and downstream resources per designed capabilities.

### 14.2. Normal progression

At 10:03, the pipeline receives token T1 expiring at 10:08. At 10:04, the API permits reading the Orders credential and logs `token_id`, `job_id`, `grant_id`, decision, and outcome. The pipeline uses the credential for the approved operation.

At 10:07, the job completes. The system logs completion, revokes or marks tokens/grants per policy, and completes downstream credential handling. Completion status must reflect actual execution step outcomes; T1 expiring at 10:08 is not enough to prove the password was rotated.

### 14.3. Token exposure at 10:05

Responders must determine:

- Which token leaked, and to which workload and grant was it issued?
- Is the token sender-constrained or merely a bearer token?
- Which APIs accept the token and how long does revocation state take to propagate?
- Was the token used to retrieve credentials, open sessions, or alter privileges?
- Can the workload still request new tokens?

Actions may include revoking tokens/grants, disabling compromised re-issuance sources, disconnecting related sessions, and rotating exposed credentials per procedure. Preserve before/after evidence without copying tokens into tickets.

If APIs verify self-contained tokens locally without revocation state, acknowledge that the token may remain accepted until expiration within its granted scope. Additional controls must then act on APIs, resources, identities, or sessions per real capabilities; never report "completely locked" merely because the issuer accepted a revoke command.

## 15. Common design flaws

| Flaw | Why it misses the goal | Adjustment |
|---|---|---|
| Short-lived token with system-wide admin scope | Shrinks time while leaving huge blast radius | Scope actions and resources to the job |
| Fetching tokens with a shared admin key in CI | Long-lived privilege source stays exposed and hard to attribute | Use workload identities or governed, narrowly scoped bootstrap |
| Trusting caller-asserted `job_id`, `tenant`, or environment | Callers can spoof context to request privileges | Cross-check against trusted identity and data sources |
| Verifying signature only, skipping audience and resources | Token can be misused on wrong API or across boundaries | Check full audience and authorization |
| Calling short-TTL tokens single-use | Token can be replayed multiple times within TTL | Design atomic redemption state if single-use is needed |
| Auto-renewing without re-checking grant | Temporary access becomes prolonged access | Re-evaluate and enforce absolute lifetime bounds |
| Allowing unbounded cache during status-check errors | Revoked tokens may remain accepted too long | Define cache limits, fail-closed rules, and revocation targets |
| Logging tokens to troubleshoot incidents | Creates extra credential copies and expands incident scope | Use token IDs and correlation IDs stripped of secrets |
| Treating token expiry as revoking passwords and sessions | Downstream privileges have separate lifecycles | Manage leases, rotation, sessions, and verify outcomes |
| Retrying privilege-changing operations after every timeout | May repeat changes or leave state unclear | Use idempotency and query business state |

## 16. Design exercises and self-check criteria

### Exercise 1: Blocking tokens from exceeding the JIT window

A grant ends at 14:30. A job requests a five-minute token at 14:29. Determine the token lifetime, how the client handles receiving only one minute, and conditions for the job to request further access.

Hint: the token must not extend the grant to 14:34. If the task needs more time, a valid grant extension decision is required; the client cannot solve it by changing `requested_ttl_seconds`.

### Exercise 2: Revocation in a cached system

An API caches token status results for a configured period. A token is revoked at the issuer, but an API instance still holds a warm cache. Describe the possible acceptance window, what must be measured, and policy when the status-lookup component loses connectivity.

Hint: distinguish revocation command recording time, state arrival at components, and timestamp of the last actually permitted request. Never set an "instantaneous" target if the architecture cannot satisfy it.

### Exercise 3: Token expired yet account still exists

A two-minute token creates an administrative account with no expiration date. Explain why this is not yet temporary access and propose API restrictions, approvals, account lifetimes, and revocation evidence.

Hint: the lifetime to submit an account-creation request differs from the lifetime of the created account. Control both the initial action and persistent state afterward.

### Pre-deployment verification checks

- Valid tokens perform only permitted actions on permitted resources.
- Tokens are denied when audience mismatches, tenant mismatches, scope is exceeded, or content is tampered with.
- Expired tokens, not-yet-valid tokens, and expired grants follow time policy accurately.
- Workloads cannot self-assert another job or environment to obtain broader privileges.
- Re-issuance is denied when grants end or identities are disabled per design.
- Revocation behavior is measured across API instances, including cache lag and disconnect cases.
- Single-use tokens, if used, cannot be redeemed twice by concurrent requests.
- Timeouts and retries do not cause unintended duplicate privilege changes.
- Tokens and returned credentials never appear in logs, artifacts, debug outputs, or build caches.
- Cancelled jobs still trigger server-side expiration/reconciliation, and downstream credentials or sessions are handled separately.

An implementation meets its goal when it can prove the chain: **right identity, right job, right privilege, right resource, right time, and evidence of privilege termination**. Short TTLs shrink the risk window; the full control chain determines whether PAM automation preserves least privilege in practice.
