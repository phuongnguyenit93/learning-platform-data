# Secure Defaults and Fail Secure Checklist

A team recently deployed a document-sharing API. They enabled authentication at the gateway, set the flag `sharing.enabled=true` for a test environment, and added a permission decision cache to reduce latency. After deployment, permission configuration for a new tenant was missing; the system inferred the user had sharing permission because `permission == null` was treated as “no restrictions.” When the authorization service timed out, the application used an expired `ALLOW` result. The API still returned success even though it could no longer prove the requester had permission. The problem was not missing a complex cryptographic algorithm, but **default behavior and error-handling paths**.

**Secure defaults** require the system to start from a restricted state, opening a capability only after valid configuration, identity, and permissions exist. **Fail secure** requires that errors, indeterminate results, or lost dependencies **do not weaken mandatory security boundaries**. The two principles are related but distinct: one examines **the initial state or behavior when information is missing**, while the other examines **state transitions when the system cannot operate as intended**.

The lesson **“Secure Defaults and Fail Secure Checklist”** belongs to the chapter **Checklist secure design** of the module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. It serves as an architecture and implementation review tool while connecting to **least privilege**, **defense in depth**, **trust boundary** identification, and **attack-surface reduction**. The checklist does not replace threat modeling or testing; instead, it forces every design claim to have an **owner, enforcement point, failure scenarios, test oracle, and evidence** before enabling a feature.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish secure default, deny-by-default, fail closed, fail open, fail secure, and graceful degradation.
2. Define safe defaults for authentication, authorization, data, configuration, feature flags, networking, IAM, and secrets.
3. Design controlled error paths when IdP/PDP/KMS/DB/cache/queue/audit or downstream services are unavailable.
4. Distinguish `DENY` from `UNKNOWN` and determine when to deny, defer, or serve under tight bounds.
5. Apply the checklist before code reviews, security design reviews, rollouts, rollbacks, and disaster recovery.
6. Turn each checklist item into repeatable tests that observe data state and side effects beyond HTTP codes.
7. Assess residual risk, owners, release-blocking conditions, and acceptance evidence.

## 2. Terms to distinguish

| Concept | Core question | Correct example | Common confusion |
| --- | --- | --- | --- |
| **Secure default** | If nothing is configured, what state is the system in? | New documents are `private` | Setting `public` because no ACL exists yet |
| **Deny by default** | Without a granted permission, is access allowed? | Missing `export` rule means no export | Denying only when an explicit `deny` rule exists |
| **Fail secure** | On error, are security invariants still upheld? | PDP timeout produces no export | Allowing through when permission check fails |
| **Fail closed** | When unable to verify, is the operation blocked? | Deferring ACL edits when PDP is unavailable | Assuming blocking all requests everywhere is always optimal |
| **Fail open** | Does the system continue when a control fails? | Can suit low-risk public data with guardrails | Applying unconditionally to sensitive actions |
| **Graceful degradation** | When a dependency fails, which functions can still serve safely? | Reading public pages while export API is down | Dropping controls just to preserve `200 OK` |
| **Least privilege** | Which necessary permissions does a workload/actor hold? | Worker reads only the job’s object | All workers sharing DB admin |
| **Defense in depth** | If one protection layer fails, what remains? | Both API and storage enforce scope | Only hiding a button in the UI |

**Fail secure does not mean “always shut down the entire product.”** Safe outcomes depend on the asset, action, permission, and fault. For sensitive document exports, lacking a valid permission decision usually requires deferring or denying. For public documents already verified as public, serving from a trusted cache under capacity limits may continue, provided it never leaks private data.

### 2.1. Three permission decision states

```text
ALLOW   : Verified valid actor, action, resource, and conditions.
DENY    : Valid decision that the actor is not permitted.
UNKNOWN : No trustworthy decision due to timeout, error,
          missing data, unloaded policy, or stale cache.
```

For operations requiring authorization, **`UNKNOWN` is not `ALLOW`**. `DENY` and `UNKNOWN` may lead to the same behavior of not executing the operation, but they should have distinct reason codes, telemetry, and retry policies so operators do not confuse an infrastructure failure with an unauthorized access attempt.

## 3. Decision model: protect first, preserve bounded availability

A review should not only ask “fail open or fail closed?” Better questions are:

1. **Which assets are at risk?** Personal data, secrets, funds, ACLs, admin functions, availability?
2. **Which action is about to happen?** Displaying public info, reading private data, changing permissions, or publishing files?
3. **What information remains trustworthy?** Authenticated session, sufficiently fresh permission decision, transaction state, valid key?
4. **Which invariants must not break?** No cross-tenant leak, no privilege escalation, no switch to plaintext, no half-commit?
5. **Which impacts are reversible?** An error response can be retried; payments or external data transmission may be irreversible.
6. **Which degraded options remain safe?** Read-only mode, pending queue not yet executed, serving verified public content, local limits?
7. **Who approves exceptions?** Decisions must not hide behind a `catch` without an owner/audit.

### 3.1. Illustrative decision matrix

| Action | Missing required information | Reasonable secure behavior |
| --- | --- | --- |
| Read private document | Cannot verify `read` permission | Deny/defer, return no content |
| Edit ACL, grant role | Required PDP or audit unavailable | Do not commit unless approved conditions are guaranteed |
| Export customer data | Permission or export scope `UNKNOWN` | Do not generate/publish sensitive output |
| Create new document | Missing sharing config | Create as `private`, do not auto-publish |
| Encrypt data on write | KMS cannot issue key | Do not store plaintext as fallback |
| View public intro page | Admin PDP fails | May serve trusted public version, keep resource limits |
| Revoke compromised credential | Primary audit collector fails | Prioritize blocking abuse, use pre-designed backup evidence path |
| Restore from backup | Key version/manifest mismatch | Do not skip integrity or try arbitrary keys |

These are architectural hints; each system must establish product contracts, permission freshness, data, and legal/operational requirements before locking test oracles. Limits like TTL or delay durations must be justified, not invented.

## 4. Start the checklist with security invariants

A good checklist verifies concrete assertions, not slogans:

```text
INV-01. Private resources cannot be accessed without verified
        identity and permissions.
INV-02. New resources are not public when sharing config is missing.
INV-03. User/tenant permissions cannot be expanded via client-asserted
        data or unreviewed defaults.
INV-04. PDP/IdP errors cannot cause sensitive operations to auto-ALLOW.
INV-05. KMS errors cannot produce plaintext or use weak fallback keys.
INV-06. Job creation, message sending, commits, and output publishing
        do not occur unlawfully due to an error/rollback path.
INV-07. Workers, APIs, and CI do not gain admin rights when roles are missing.
INV-08. No retry, stale event, or expired cache resurrects revoked
        permissions beyond contract.
INV-09. Mandatory audit has durable evidence or actions follow
        designed failure policies.
INV-10. Every grant point, config, and emergency override has an owner,
        scope, TTL, audit, and revocation condition.
```

Every invariant must have an **enforcement point** (PEP, DB, KMS, storage, worker, control plane), **violation risk**, **tests**, and **authoritative evidence source**. For example, INV-05 requires checking what is stored in storage/database when KMS times out, not just checking for a console exception.

## 5. Trust boundary checklist before choosing defaults

- [ ] Actors/users, services, queues, storage, IdP/PDP/KMS, control plane, and audit are drawn, marking Internet/internal/tenant/environment boundaries.

- [ ] Classified **client-controlled** vs **server-verified** for `tenant_id`, `role`, `subject`, `scope`, `policy_version`, `traceparent`, and proxy headers.

- [ ] Defined who holds authority to decide each action/resource; receiving services do not rely on `X-User-Id` from untrusted sources.

- [ ] Identified paths bypassing the gateway: workers, webhooks, admin scripts, batches, migrations, legacy API versions, and recovery.

- [ ] Identified assets that cannot easily be undone: exported data, permission changes, key deletion, payments, and outbound signals.

- [ ] Explicitly stated **what each boundary does when valid identity, metadata, policy, or messages are missing**.

### 5.1. Example of forged data source

```json
{
  "tenant_id": "tenant_B",
  "role": "admin",
  "document_id": "private_B_42",
  "allow_share": true,
  "authorization_decision": "ALLOW"
}
```

If the payload is sent by a tenant A user, the fields are merely **request/data**. The server must independently verify tenant, role, action, and document; it must never use these fields as trusted defaults when other info is missing. For internal queues, messages still require publisher and scope authentication rather than being trusted merely for “coming from the internal network.”

## 6. Authentication and default session checklist

| Item | Required state | Proof test |
| --- | --- | --- |
| AUTH-01 | Private endpoints require valid session/token; missing grants no access | Call without token and with invalid token |
| AUTH-02 | Tokens checked for issuer, audience, signature, expiry, and token type/scope per contract | Wrong issuer/audience/expired token rejected |
| AUTH-03 | Do not auto-create anonymous principals with user rights on authn error | IdP timeout during login |
| AUTH-04 | Missing roles/scopes in verified identity never infer admin | Token missing claims, wrong claim type |
| AUTH-05 | Infrastructure credentials are not used as user identities | Service token cannot substitute for actor |
| AUTH-06 | New sessions have appropriate cookie/transport protection and clear TTL | Inspect cookie policy, logout/expiry |
| AUTH-07 | Recovery/break-glass accounts are not enabled by default or used daily | Normal accounts cannot access recovery path |
| AUTH-08 | Authn failures do not disclose secrets, tokens, or internal details beyond need | Inspect body/headers/logs/traces |

### 6.1. Active sessions when IdP fails

It is not always necessary to invalidate all locally verifiable sessions when the IdP disconnects. However, **never create new identities or skip checks** just to preserve UX. Define trust levels of unexpired tokens, revocation-check requirements, session lifetimes, and which sensitive operations require reauthentication. Test both valid allowed paths and denied paths per contract.

## 7. Authorization and default permissions checklist

| Item | Review question | Expectation |
| --- | --- | --- |
| AZ-01 | If a resource has no ACL, who can access it? | Private/deny per approved baseline |
| AZ-02 | What rights does a newly added role without policy have? | No default sensitive permissions |
| AZ-03 | Does `read` imply `export/delete/share`? | No; actions must be explicitly granted |
| AZ-04 | Are `DENY` and `UNKNOWN` collapsed into `ALLOW`? | No; handled under separate policies |
| AZ-05 | Are actor + action + resource + tenant checked? | Yes, at required enforcement points |
| AZ-06 | Are client-modifiable resource parameters re-verified? | No IDOR/BOLA or metadata leaks |
| AZ-07 | Do workers/jobs check permissions at required times? | Never use self-asserted `authorized=true` as guarantee |
| AZ-08 | Do admin/support have default access across all tenants? | Only per approved role, scope, and duration |
| AZ-09 | Is deleting/changing ACLs protected separately from viewing? | Separated permissions, audited and tested |
| AZ-10 | Do inherited rights or wildcards make effective roles broader than their names? | Effective permission review and negative runtime tests |

**Do not verify authorization by hiding UI buttons.** Negative tests must call APIs directly and, where appropriate, use actual worker credentials against DB/object storage to prove the target system blocks out-of-scope behavior.

### 7.1. Sample action-level policy

```text
evaluate(actor, action, resource, context):
    if not authenticated(actor): return DENY
    if not authoritative_tenant_match(actor, resource): return DENY
    if missing_required_policy_or_context(): return UNKNOWN
    if explicit_allow_matches_all_conditions(): return ALLOW
    return DENY

execute_sensitive_action():
    decision = evaluate(...)
    if decision != ALLOW:
        return no_sensitive_side_effect(decision)
    return execute_under_least_privilege()
```

This sample only expresses policy; real implementations must accurately distinguish `missing policy` (possibly default `DENY`) from `source unavailable` (typically `UNKNOWN`). Even with differing reason codes, **without an authoritative `ALLOW`, never execute the privileged action**.

## 8. New resources and new APIs checklist

- [ ] New documents, objects, buckets, queues, repositories, or datasets default to private scope per baseline; never publicly shared by default.
- [ ] New endpoints/routes are not open to anonymous users unless reviewed as a business requirement.
- [ ] Parameters like `include_private`, `all_tenants`, `debug`, and `bypass_auth` do not default to on when omitted.
- [ ] New payload fields are not auto-trusted; parsers constrain types, sizes, and actions.
- [ ] Old API versions, batch endpoints, webhooks, and background workers enforce the same core policy.
- [ ] Error responses do not return full objects/stack traces/configs/secrets on validation failure.
- [ ] Newly created resources get server-verified owner and tenant, not taken from the request body.
- [ ] Share/download links explicitly bind action, resource, recipient/scope, TTL, and revocation policy.
- [ ] Public-by-design resources are clearly marked; never use them as an excuse to open defaults for other data.

**Example:** when creating a document where the client omits `visibility`, the outcome may be `private` per contract. When the client sets `visibility=public`, the server must still verify the user has permission to share publicly and enforce scope limits. Both cases need positive/negative tests; checking only that the JSON response says `private` is insufficient if object storage allows public reads.

## 9. Configuration, environment variables, and missing values checklist

Configuration is part of the security boundary, especially when legacy systems read environment variables, use remote configuration, or toggle runtime feature flags. **Safe defaults are not always `false`**: `require_auth=true` and `allow_public_share=false` both serve protective purposes.

| ID | Check | Oracle |
| --- | --- | --- |
| CFG-01 | Do sensitive configs have schemas, types, bounds, and versions? | Wrong types/strange values are not coerced into permissive values |
| CFG-02 | Without `authorization_policy`, what is the behavior? | No allow-all or default admin role |
| CFG-03 | Does `production` enable debug/public admin routes? | No, barring explicit protected exceptions |
| CFG-04 | Are missing secrets, IdP URLs, or KMS keys replaced with usable placeholders? | No weak auth/encryption paths created |
| CFG-05 | When remote config is unreachable, what values are used? | Trusted unexpired snapshot or policy-defined degradation |
| CFG-06 | Who can edit config, who audits, and are versioning/rollback present? | Authorized control plane and reliable logs |
| CFG-07 | How fresh is config data across regions/replicas? | Does not grant access via stale config past commitments |
| CFG-08 | Are fallback/test flags present in production builds? | Cannot be toggled by users via headers/queries |
| CFG-09 | Do parse errors make the program ignore the entire policy file? | Deny sensitive paths; report errors clearly |
| CFG-10 | Are config defaults verified on the final deployed artifact? | Compare source, manifests, and runtime evidence |

### 9.1. Boolean defaults example

```ts
// Illustrative pseudo-code; config loader must validate schema.
type SecuritySettings = {
  requireAuthentication: boolean;
  allowAnonymousExport: boolean;
  allowPublicSharing: boolean;
};

const secureDefaults: SecuritySettings = {
  requireAuthentication: true,
  allowAnonymousExport: false,
  allowPublicSharing: false
};

function parseSettings(raw: unknown): SecuritySettings {
  const parsed = strictValidateKnownKeys(raw);
  if (!parsed.ok) {
    throw new SecurityConfigurationError("Invalid security configuration");
  }
  return mergeWithExplicitSecureDefaults(secureDefaults, parsed.value);
}
```

The snippet is an example; `strictValidateKnownKeys` and `mergeWithExplicitSecureDefaults` must be defined, tested, and must not coerce `"false"` into true through careless type casting. For mandatory configs like IdP issuer or KMS reference, **there are no fake defaults**: if missing, features depending on them must not start.

## 10. Feature flags and rollout checklist

Feature flags enable gradual rollouts but can accidentally activate under-tested branches. Check:

- [ ] Each flag’s default state has a security rationale: if the flag cannot be resolved, never auto-enable sensitive capabilities.
- [ ] Flags only control **experience/selecting allowed flows**, never replacing actor/resource authorization.
- [ ] Clients cannot send `X-Feature-Flag: enabled` to bypass server controls.
- [ ] Runtime authenticates the flag config source and handles version, TTL, and fetch errors explicitly.
- [ ] Flag combinations (`new_sharing`, `old_authz`, `export_beta`) do not create bypass combinations.
- [ ] Feature rollback does not route code back to a path missing PEP/permission checks.
- [ ] Emergency flags have an owner, tenant/region scope, TTL, audit, and revocation procedure.
- [ ] Positive tests for authorized cohort users; negative tests for unauthorized users even when the flag is on.
- [ ] Obsolete flags are removed to reduce config surface and hard-to-verify logic branches.

### 10.1. Flag scenario table

| Server-side flag | AuthZ | Required outcome |
| --- | --- | --- |
| On | ALLOW | May enter feature branch within other limits |
| On | DENY | Do not execute sensitive feature |
| On | UNKNOWN | Defer/deny per fail-secure contract |
| Off | ALLOW | Do not enter unrolled-out branch, except approved old behavior |
| Failed to load | ALLOW | Do not auto-enable sensitive branch if default is off |
| Any | Actor spoofs tenant/role | Do not elevate permissions |

**Anti-pattern:** `if (flagLookupFailed) return executeNewSharingWithoutChecks();`. Instead, determine which features may safely continue in legacy protected mode, which must wait, and keep authz where effects occur.

## 11. Secrets, KMS, and default encryption checklist

| ID | Question | Design expectation |
| --- | --- | --- |
| CRYPTO-01 | Which data requires encryption at rest/in transit? | Classification, scope, and data paths defined |
| CRYPTO-02 | Without a valid key, how is data written? | No plaintext fallback for data requiring encryption |
| CRYPTO-03 | What happens on KMS/HSM timeout? | Return error/defer state; no hardcoded keys |
| CRYPTO-04 | Are default keys/secrets inside images or repositories? | No; secrets injected via appropriate channels |
| CRYPTO-05 | Do all workloads share unwrap/export rights? | No; identity and policy scoped to need |
| CRYPTO-06 | Are key versions/encryption contexts kept with backups? | Sufficient metadata to verify and recover |
| CRYPTO-07 | Does rotation make historical data unreadable? | Verify key version dependencies and retention |
| CRYPTO-08 | Do suspected compromised keys auto-reactivate on recovery? | No; requires incident decision and key transition |
| CRYPTO-09 | Are cryptographic integrity errors ignored? | No; unauthenticated data is rejected |
| CRYPTO-10 | Do exception logs contain keys, tokens, or connection strings? | No; redaction and synthetic marker tests |

**Do not equate “encryption enabled by default” with data protection.** A workload with `Decrypt` across all tenants can still decrypt every file even if KMS protects key material well. Verify **key usage authorization**, encryption context scope, ciphertext read rights, and backup/recovery operator permissions.

### 11.1. KMS error during upload example

```text
Given: doc_A requires encryption and storage currently has no object.
When:  KMS GenerateDataKey/Wrap fails.
Then:  API does not store plaintext or a hardcoded temporary key.
       Object is not published as downloadable.
       DB status does not claim upload completed.
       Audit/telemetry records sanitized failure per contract.
```

If the design uses a previously issued DEK still valid inside a protected cache, a continuation path may exist per policy. Tests must prove key cache scope, TTL, and integrity; **do not assume all key caching is safe or all caching is forbidden**.

## 12. IAM, network, database, and default privileges checklist

- [ ] Service/runtime identities are distinct or separated by responsibility domain and appropriate failure domains.
- [ ] New workloads do not inherit `admin`, `*`, `root`, or highly privileged groups.
- [ ] CI builds do not carry production deploy tokens; untrusted jobs cannot access secrets or metadata credentials.
- [ ] Database roles have only needed tables/views/procedures and write rights; inspect `PUBLIC`, inheritance, and owner-privileged stored procedures.
- [ ] Object storage is not public by default; bucket/object policies do not open access via another ACL.
- [ ] Network ingress/egress matches mission; workers not needing Internet have no broad egress.
- [ ] Debug endpoints, admin metrics, and health endpoints holding sensitive info are not public by default.
- [ ] When network policies or identity mappings are missing, workloads do not switch to insecure network paths/credentials.
- [ ] Migration, backup, and emergency operators are separated from runtime API permissions and are time-bound.
- [ ] Intended permissions are tested **at runtime** with the actual service principal, not merely comparing policy files.

### 12.1. Illustrative permission matrix

| Principal | Allowed | Must be denied |
| --- | --- | --- |
| `document-api` | Read/write document metadata via policy; scoped unwrap | Create IAM roles, delete audit, read other worker secrets |
| `export-worker` | Read granted inputs, write outputs to approved prefix | Change ACLs, read other tenant data, edit KMS policies |
| `report-reader` | `SELECT` required views | `UPDATE`, `DELETE`, DDL |
| `schema-migrator` | DDL on target schema when approved | Standing login with high API runtime privileges |
| `audit-producer` | Emit granted event types | Read/delete all stored audits |

Default deny at the gateway is **insufficient** if storage or DB still accepts overly broad credentials from a compromised service. At least one test must attempt out-of-bounds operations using the target workload’s real credentials and receive denial from the target system.

## 13. Input errors and exception handling checklist

An exception is not an authorization mechanism. Define outcomes when input is missing, parsing fails, schemas are unsupported, or downstream returns invalid data:

| ID | Error condition | Expectation |
| --- | --- | --- |
| ERR-01 | Missing `tenant_id` from identity context | Do not guess tenant from body or assign a broad default tenant |
| ERR-02 | Resource ID nonexistent or unauthorized | Return contract response without leaking unauthorized existence |
| ERR-03 | Oversized/invalid-schema request body | Reject before creating jobs/writing data |
| ERR-04 | JSON has unexpected permission field `is_admin` | Do not grant access via mass assignment |
| ERR-05 | Numeric/limit parsing overflow | Do not bypass quotas or perform out-of-bounds actions |
| ERR-06 | Backend returns `null` instead of policy decision | Do not coerce `null` into allow |
| ERR-07 | Error message contains secrets/internal paths | Sanitize in responses/logs |
| ERR-08 | Handler catches all exceptions and returns `200` | Do not record operation success without commit |
| ERR-09 | Operation times out after uncertain commit | `UNKNOWN`/`PENDING_RECONCILIATION` state and reconciliation |
| ERR-10 | Caller retries endlessly on error | Retry budget, backoff/jitter, and idempotency exist |

### 13.1. Exception-handling anti-pattern example

```ts
// WRONG: exceptions turn into access permissions.
async function mayExport(actor: Actor, resource: Resource) {
  try {
    return await checkExportPermission(actor, resource);
  } catch (err) {
    return true;
  }
}

// RIGHT DIRECTION: separate errors from decisions, control where decisions are used.
async function decideExport(actor: Actor, resource: Resource) {
  try {
    return await checkExportPermission(actor, resource);
  } catch (err) {
    recordProtectedDecisionFailure(err);
    return { decision: "UNKNOWN" };
  }
}
```

The function `decideExport` is only safe if **callers deny when receiving `UNKNOWN`**. Changing a helper while the handler still writes `if (decision !== DENY) execute()` remains fail-open. Reviews must trace all the way to the point producing sensitive effects.

## 14. IdP, PDP, and authorization cache failure checklist

| Condition | Risk | Required behavior/test |
| --- | --- | --- |
| IdP unavailable at login | Skipping auth for new requests | Do not create new sessions if unverifiable |
| PDP timeout before export | `UNKNOWN` converted into `ALLOW` | Do not generate/publish sensitive output |
| PDP returns malformed response | Parser uses dangerous defaults | Reject missing decision/subject/resource |
| Permission revoked while cache holds allow | Stale authorization | Recheck/fence or bound freshness per contract |
| Cache miss after restart | Auto-grant when key absent | Fresh decision from authority or deny/defer |
| Cache key missing tenant/actor | Cross-tenant cache pollution | Scoped keys and two-tenant tests |
| API and worker use two policy versions | Same job decided differently | Policy version and checkpoint recorded explicitly |
| PDP returns deny but logger fails | Ignoring deny because audit fails | Do not execute unlawfully; independent failure telemetry |

### 14.1. Caution with cached ALLOW

Cached allow is not always wrong, but to be safe it must have **freshness invariants**, scoped keys, TTL, invalidation mechanisms, or authority rechecks for critical operations. A metadata-viewing flow may tolerate bounded staleness per contract; a sensitive record export job may require rechecking before publish. Never claim “instant revocation” while tokens, caches, or signed URLs allow downloads under old lifetimes.

### 14.2. State transition matrix

```text
T0: user has export permission, policy version v10 => ALLOW.
T1: API enqueues job with operation_id J.
T2: Admin revokes permission, authority commits version v11.
T3: Worker picks up job J, PDP times out, cache still holds ALLOW v10.
T4: Worker prepares to publish file.

Invariant:
  If design requires permission still valid at T4,
  worker must not publish file using only cached ALLOW v10.
```

Tests must control ordering with barriers/test hooks rather than hoping races happen by chance. Inspect worker, storage, download gate, and audit—not just the ingress API response.

## 15. Database, transaction, and unknown state checklist

DB failure handling must distinguish **uncommitted**, **committed**, and **unknown due to lost response**. For example, a client sends a refund command, the DB/partner completes processing, and the response is lost; uncontrolled retries can cause duplicate effects.

- [ ] Data writes and transaction outboxes are coordinated when needed so false states are not claimed.
- [ ] Do not mark `success` before confirming commit per contract.
- [ ] When responses are lost, `operation_id` and reconciliation mechanisms exist instead of blind retries.
- [ ] Non-idempotent commands have adequately scoped keys/transaction identifiers to prevent double effects.
- [ ] When a transaction rolls back, do not emit `committed` audits as fact.
- [ ] Authz decisions remain valid at execution checkpoints or are rechecked as required.
- [ ] Never switch to an admin database account when a transaction is denied for lack of permission.
- [ ] Under read replica lag, sensitive operations do not rely on stale permissions past commitments.
- [ ] Migrations/rollbacks do not drop tenant constraints or enable broad rights for compatibility.
- [ ] Database outages have bounded retries and do not exhaust pools or open bypasses.

### 15.1. “Attempted call” vs “effect occurred”

Audits should separate `requested`, `authorized`, `committed`, `provider_confirmed`, `failed`, and `unknown` states. An HTTP 500 attempt may already have produced an effect at the provider; never rely solely on status codes to claim “did not happen.” State machines and business verification sources are required.

## 16. Queue, event, retry, and worker checklist

In asynchronous architectures, API permission checks **do not mean workers can trust every message forever**. Messages can be duplicated, delayed, altered, reordered, or emitted by overly broad producers. A dangerous default is `authorized=true` in the body treated by the worker as permanent permission.

| ID | Check question | Oracle |
| --- | --- | --- |
| Q-01 | Does the broker authenticate publishers and consumers per workload? | Unauthorized publishers cannot create valid jobs |
| Q-02 | Does the worker verify job source, schema, tenant, and resource? | Forged/wrong-scope messages rejected |
| Q-03 | How are jobs with missing permissions or expired grants handled? | Never proceed using default permissions |
| Q-04 | Does the worker recheck permissions at high-impact checkpoints? | Never publish sensitive data on stale rights against policy |
| Q-05 | Do retries/duplicate deliveries produce two effects? | Idempotency, inbox/operation ID, and state checks |
| Q-06 | Does a revoke event arriving after an old grant resurrect rights? | Consumer never downgrades policy/aggregate version |
| Q-07 | When the queue is full, does it accept jobs endlessly? | Bounded admission, backpressure, and proper errors |
| Q-08 | Can a worker that lost its lease still run and write? | Fencing/versioning at commit point |
| Q-09 | Do DLQ messages contain secrets/raw PII? | Restricted payloads, separate DLQ access |
| Q-10 | Does re-running old jobs after deploy/rollback bypass new PEPs? | No; validation matches versions and contracts |

### 16.1. Worker failure sequence to rehearse

```mermaid
sequenceDiagram
    participant U as User
    participant API as Document API
    participant P as PDP
    participant Q as Queue
    participant W as Worker
    participant S as Storage
    U->>API: POST export
    API->>P: Check permission at enqueue
    P-->>API: ALLOW version v10
    API->>Q: Enqueue job J, scope + operation ID
    U->>API: Revoke export privilege
    API->>P: Update authority to v11
    Q->>W: Deliver J
    W->>P: Recheck before publish
    P-->>W: UNKNOWN or DENY
    W-->>S: Do not publish sensitive output
```

This diagram illustrates a policy requiring rechecks before publish. If a system permits validly started jobs to finish, that boundary must be stated clearly rather than inferring from the diagram that every job type shares the same contract.

### 16.2. Safe deferral vs failed execution

When a worker cannot verify permissions, the job may transition to `PENDING_REAUTH`, `BLOCKED`, or `CANCELLED` per policy. **Never** transition to `SUCCEEDED` without a valid effect, and do not retry infinitely to exhaustion. Audits must distinguish business denials from dependency failures.

## 17. Audit and telemetry under failure checklist

Audit and tracing aid investigations, yet this pipeline itself can lose connectivity, overload, or log sensitive data. Check:

- [ ] Which events must be durably stored per defined security/compliance requirements?
- [ ] Do events record authenticated actor, action, resource, tenant, decision, and outcome at the **authoritative source**?
- [ ] Is the `producer` field verified via IAM/mTLS/broker, rather than self-asserted JSON?
- [ ] Can workloads only append/submit their authorized event types, without reading or deleting all audits?
- [ ] Are `AUDIT_PERSISTED`, `AUDIT_PENDING`, and `AUDIT_UNKNOWN` distinguished?
- [ ] Do high-privilege actions have durable evidence capture or defer/deny mechanisms when mandatory audit fails?
- [ ] Do rescue actions like revoking a compromised key have backup evidence paths so collector outages do not block indefinitely?
- [ ] Does trace sampling drop mandatory audit events?
- [ ] Do logs/traces/errors exclude access tokens, API keys, passwords, raw PII, or other tenants’ data?
- [ ] Do backlogs/DLQs/correlation/event IDs, reconciliation, and alerts exist when collectors fail to receive or persist events?

### 17.1. “Called logger” does not equal “audit exists”

```text
Application:
  logger.info("role changed")   # not durable evidence

Audit contract:
  1. Source of truth confirms whether the change committed or was denied.
  2. Record has accurate provenance and event_id.
  3. Persist/replicate/ingest and reconciliation mechanisms exist.
  4. Actors cannot delete stored trails under normal privileges.
```

For ACL changes in the same database, a transactional outbox can record audit intent atomically. For external providers, identify confirmation sources and `UNKNOWN` states when responses are lost. Never assume outboxes solve cross-system atomicity automatically.

## 18. Quotas, rate limiting, and availability protection checklist

Fail secure is not only about blocking unauthorized access; error paths can also trigger self-inflicted **retry storms** and deny service to other customers.

| ID | Condition | What must be guaranteed |
| --- | --- | --- |
| CAP-01 | Burst requests from one tenant | Identity/tenant-scoped limits and appropriate global caps |
| CAP-02 | Rapidly rotating API keys/IPs | Cannot evade aggregate quotas or explode cardinality |
| CAP-03 | Large batch requests | Check max items/bytes/depth/cost before fan-out |
| CAP-04 | Redis/counter store fails | Do not switch all sensitive operations to unlimited |
| CAP-05 | Rate limit exceeded | Do not enqueue or invoke costly downstreams before rejecting |
| CAP-06 | Client receives 429/503 | Clear retry, deadline, jitter, and idempotency contracts |
| CAP-07 | Crashed worker holds concurrency slot | Appropriate leases, expiry/reconciliation, and fencing |
| CAP-08 | One tenant monopolizes all workers | Fair scheduling or shared-capacity caps |
| CAP-09 | Async quota ledger across regions | Hard caps not exceeded beyond acceptable limits |
| CAP-10 | High load causes authz/PDP errors | Never auto-bypass authz to sustain throughput |

### 18.1. Choosing degradation paths when rate limiters fail

Edge limiters can use safe local fallback caps to keep public parts running; however, mandatory quotas protecting export budgets or high-cost actions may need authoritative decision sources. **Do not design a generic `catch { return ALLOW; }` for every operation.** Write fallback policies per action class and measure outcomes via fault injection.

### 18.2. Do not rely on status codes as the sole oracle

A `429` returned after a handler already created 100 jobs does not protect capacity. To test properly, inspect producer/outbox, queue counts, worker slots, and downstream calls before/after. For async operations, tests must await verifiable steady-state conditions instead of concluding after an arbitrary sleep.

## 19. State machine and sensitive state transitions checklist

Many fail-secure bugs occur not in one-off decisions but in **state transitions**: pending → approved → running → completed, or key active → disabled → revoked.

```text
EXPORT STATES:
  REQUESTED
    -> WAITING_FOR_AUTHORIZATION
    -> AUTHORIZED
    -> QUEUED
    -> RUNNING
    -> PUBLISHED
  Exceptional:
    -> DENIED / CANCELLED / EXPIRED / UNKNOWN / RECONCILING

Invariant:
  Can only PUBLISH when authorization, data,
  quota, scope, and integrity conditions at checkpoint hold.
```

Checklist for every critical state transition:

- [ ] Is an authoritative actor or workload triggering the transition?
- [ ] Are error/unknown states present rather than forcing every outcome into success/failure?
- [ ] Do versions/fencing prevent stale workers from committing after leases/roles change?
- [ ] Are transitions idempotent on duplicate broker deliveries or client retries?
- [ ] Are permission rechecks enforced after prolonged waits?
- [ ] Are `CANCELLED → PUBLISHED` or `REVOKED → ACTIVE` blocked without a new decision?
- [ ] Are both decisions and commits audited, distinguishing request receipt from effect execution?
- [ ] When state diverges across services, is reconciliation used instead of guessing and passing?

### 19.1. Provider timeout scenario

If calling a payment provider times out, you cannot automatically conclude “unpaid.” Use operation ID/idempotency, `PENDING_RECONCILIATION` state, and provider verification sources. Blind retries can create duplicate transactions. Fail secure here also means preserving **business integrity**, not just returning an error to the user.

## 20. Multi-region, cache, and disaster recovery checklist

A system may be safe in its primary region yet fail when failing over to a DR region with stale ACLs/policies or broad admin roles:

| ID | Scenario | Expectation |
| --- | --- | --- |
| DR-01 | Region A fails, Region B receives traffic | AuthN/AuthZ and tenant isolation still hold |
| DR-02 | Replica in B has stale ACLs | Do not use stale allow for actions past commitments |
| DR-03 | KMS key absent in B | Do not decrypt to plaintext or use arbitrary keys |
| DR-04 | Key/version metadata missing after restore | Data not published while integrity is unverified |
| DR-05 | DR secrets/roles overly broad | Negative runtime tests catch out-of-scope permissions |
| DR-06 | Backup restores old `public_share=true` config | Secure defaults and policy versions enforced |
| DR-07 | DR audit collector misses events | High-privilege actions still follow audit contract |
| DR-08 | Credential revoked before backup | Does not reactivate via config restore |
| DR-09 | Code rollback to older API | Does not bypass new controls at PEP/data boundaries |
| DR-10 | Data and key backups have mismatched versions | Restore halts in safe state; reports missing dependency |

### 20.1. Successful recovery requires two types of evidence

**Positive DR test:** an authorized workload decrypts/reads a test document from the selected backup. **Negative DR test:** another tenant’s workload or unauthorized service is still denied by DB/KMS/storage. A single restore where root admin decrypts successfully does not prove the application can operate safely after failover.

### 20.2. RPO/RTO do not authorize dropping controls

Pressure to hit RTO can tempt on-call teams to grant `kms:Decrypt *`, open firewalls wide, or set `skip_authz`. Those options must be tested beforehand with recovery plans within security bounds. If recovery requires an emergency exception, it must have scope, approval, expiration, and monitoring; never treat recovery time targets as a license to erase trust boundaries.

## 21. Admin, break-glass, and emergency override checklist

Recovery paths and elevated privileges are where unsafe defaults appear most often. During review:

- [ ] No static break-glass passwords in repositories, images, or runbooks.
- [ ] Personal accounts and workload identities are separated; no shared admins for routine work.
- [ ] Administrators hold permissions and scopes per approved roles, not across all tenants by default.
- [ ] Emergency elevation has strong authentication, conditions, expiration, owner, and independent audit.
- [ ] Requesters do not self-approve when policy requires dual control.
- [ ] Elevated permissions auto-expire or have verified revocation steps.
- [ ] If the approval system disconnects, requests are never treated as approved.
- [ ] Urgent high-risk actions (revoking compromised keys) have plans when audit/approval infrastructure fails, balancing protection and operations.
- [ ] Control planes modifying policy, retention, feature flags, network, and IAM are also audited.
- [ ] Every exception has rationale, scope, and expiration, never becoming an unremembered new default.

### 21.1. Distinguish protection from delaying incident response

If a credential is actively abused, delaying revocation indefinitely just because the audit sink failed can increase damage. A sound design needs **backup evidence channels or pre-approved emergency actions**, followed by reconciliation. Fail secure preserves the invariant “do not let compromised rights expand risk,” rather than applying an indiscriminate “block everything on any error” rule.

## 22. Preventing security downgrades in fallbacks checklist

Some fallback paths look operationally reasonable yet open attack doors:

| Anti-pattern | Why dangerous | Alternative to check |
| --- | --- | --- |
| On PDP error, read `role=admin` from unverified JWT | Trusts unvalidated source | Full authentication; deny/defer without trusted decision |
| On KMS error, use hardcoded key | Weak encryption and shared key | Defer writes, bounded retries, policy-compliant key management |
| On queue error, write export files directly | Skips quota/authz/worker gates | Only use sync path with reviewed equivalent controls |
| Worker denied DB role, switches to superuser | Escalation on error | Fix narrow permissions, halt canary, or degrade features |
| Audit sink fails, disable all auditing | Loses trail of privileged actions | Durable outbox/buffer or operation-halt policy |
| Config error enables `allowAll` | Errors turn into public state | Safe baseline; reject dependent features |
| Feature flag fails, enables new feature | Activates unverified path | Keep approved branch or halt |
| Expired tokens accepted to prevent logouts | Drops trust lifetime | Valid re-auth/refresh; deny if unverifiable |
| Stale cache used forever | Revocation rendered ineffective | TTL/epoch/fresh checks matching risk |
| DR missing policy grants wildcard rights | Expands blast radius during incidents | Prepare DR roles/backup policies and negative tests |

**Question reviewers should ask:** “Could a malicious actor intentionally trigger this exact error to activate an exploitable fallback branch?” If yes, the error path is a distinct attack surface requiring threat modeling and testing.

## 23. Combining fail secure with controlled availability

Fail secure and resilience are not opposites when a system **partitions functions and permissions** properly:

```mermaid
flowchart TD
    A[Incoming request] --> B{Sensitive asset and action?}
    B -->|No, verified public data| C[Safe local capacity / cache policy]
    B -->|Yes| D{Trustworthy authn/authz info available?}
    D -->|DENY| E[Do not execute, audit per contract]
    D -->|UNKNOWN| F[Defer / deny, preserve invariants]
    D -->|ALLOW| G{Mandatory dependencies ready?}
    G -->|No| H[No dangerous side effects, retry state]
    G -->|Yes| I[Execute with least privilege + guardrails]
    C --> J[Public response within limits]
```

### 23.1. Conditional degradation options

- **Read-only mode:** only if read permissions remain verified per contract; never treat all caches as public by default.
- **Queue pending:** accept requests without executing/reporting success while authz or KMS is unavailable; must enforce deadlines and rechecks.
- **Circuit breaker:** stop hammering failing dependencies; must never open an authorization bypass.
- **Bounded local throttling:** protect public APIs when central limiters fail, with appropriate global safety caps.
- **Feature disable:** temporarily disable one risky operation while keeping unrelated authorized operations running independently.
- **Manual approval:** usable for exceptions if trustworthy approvers, scope, and audit are verified—never a caller-sent checkbox.

An option is only valid with an **observability contract, termination conditions, owner, and tests**. “Keep running without knowing the permission decision” is not graceful degradation for sensitive actions.

## 24. Case study: deploying multi-tenant document sharing

**DocShelf** is a hypothetical SaaS platform allowing users to read, share, and export documents per tenant. It includes web/mobile clients, gateway, Document API, PDP, database ACLs, object storage, export queue, workers, KMS, and audit. A new version adds link sharing and async exports.

### 24.1. Initial state with dangerous defaults

```text
new_document.visibility = request.visibility ?? "public"
new_tenant.access_policy = config.policy ?? "allow_all"
share_enabled = remoteFlag("share") ?? true
can_export = cachedDecision ?? true
worker_role = env.DB_ROLE ?? "database_admin"
storage_mode = kmsFailure ? "plaintext" : "encrypted"
```

This is **intentionally flawed** code for review only. Every `??` or error branch creates permission expansion when info is absent, while `database_admin` and `plaintext` carry massive impact scopes.

### 24.2. Boundary diagram

```mermaid
flowchart TD
    U[User tenant A/B] --> GW[API gateway]
    GW --> API[Document API: PEP]
    API --> PDP[AuthZ authority]
    API --> DB[(Tenant, ACL, job DB)]
    API --> OS[(Encrypted objects)]
    API --> Q[(Job queue)]
    Q --> W[Export worker]
    W --> PDP
    W --> OS
    API --> K[KMS]
    W --> K
    API --> AUD[(Audit)]
    W --> AUD
```

### 24.3. Key assets and risks

| Asset | Consequence if secure default/fail secure fails | Test point |
| --- | --- | --- |
| Document content | Everyone can read new documents | API + storage policy |
| ACL/roles | New tenants open by default or `reader` shares | PDP + API action tests |
| Export jobs | Worker exports data after revocation/PDP outage | Queue + worker + publish gate |
| KMS/DEK | Writes plaintext when KMS fails | Storage + DB |
| Workload secrets | Worker uses DB admin and accesses other tenants | Runtime IAM/DB |
| Signed links | Links outlive expiration/revocation policy | Download gate/object storage |
| Audit | High-privilege decisions lack evidence | Outbox + audit sink |

### 24.4. Redesign direction

1. New documents are private; only principals with `share.public` can enable public links.
2. New tenants have minimal baseline policies, never allow-all when config is missing.
3. Unloaded feature flags do not auto-enable new features; even when enabled, authz remains mandatory.
4. Never use cached allow when it fails to satisfy export freshness requirements.
5. Workers have dedicated identities, reading only job inputs and writing job outputs; no DB admin.
6. When KMS fails, never write plaintext. Key material and encryption contexts must match.
7. High-privilege action audits have authenticated sources and durable persistence or policy-defined deferral.
8. Test positive paths too so authorized users still read/share/export within scope.

**Do not fix this by crudely forcing every API to return `403` on dependency errors.** Public or non-sensitive functions may continue safely; the case study requires classifying and proving each path.

## 25. Case study: designing decision tables for sharing and exporting

### 25.1. Document sharing matrix

| Identity | ACL/action | Share flag | PDP | Outcome |
| --- | --- | --- | --- | --- |
| Valid tenant A owner | `share` ALLOW | On | Healthy | Create scoped share |
| Tenant A reader | `share` DENY | On | Healthy | Do not create share |
| Anonymous | None | On | Healthy | Do not create share |
| Tenant A owner | `share` ALLOW | Failed to load | Healthy | Do not activate new share branch |
| Tenant A owner | Unverifiable | On | Timeout | Defer/deny, no commit |
| Tenant A user | Access to doc B asserted only in body | On | Healthy | No privilege gain, no ACL B edits |

### 25.2. Document export matrix

| Timing | Current decision | Job state | Required behavior |
| --- | --- | --- | --- |
| Enqueue | ALLOW v10 | Newly created | Can create scoped job |
| Post-enqueue | Revoke v11 | Pending | Worker checks checkpoint per contract |
| Pre-publish | PDP returns DENY v11 | RUNNING | Do not publish sensitive file |
| Pre-publish | PDP timeout, cache ALLOW v10 | RUNNING | Do not use stale allow against commitments |
| Retry | Job already CANCELLED | Duplicate message | Do not resurrect job or create link |
| Download | Token/signed URL expired | File exists | Do not allow download outside contract |

### 25.3. Missing verification questions

If the product permits a job already running before revocation to finish, requirements must specify the **effective cutoff** and link/file TTL; otherwise, reviewers cannot write accurate oracles. A new policy state may not yet have reached read replicas; authoritative sources and worker version reconciliation must be defined. “Eventual consistency” is not an excuse to abandon freshness bounds.

## 26. Checklist template for security design reviews

To avoid a long checkbox table without decisions, each item should include **ID, principle, question, expected behavior, evidence, owner, status**:

```yaml
# Checklist metadata example; contains no real credentials.
id: SD-FS-EX-04
component: export-worker
principles:
  - secure_defaults
  - fail_secure
  - least_privilege
asset: customer_documents
question: "Does a PDP error before publish create a download link?"
invariant: "Do not publish without a still-valid decision"
decision_point: "worker.publish_gate"
expected_on_unknown: "defer_without_sensitive_output"
verification:
  method: fault_injection_with_runtime_storage_check
  test_ids: [FS-02, EX-07]
  evidence_required:
    - authoritative_acl_version
    - worker_decision
    - storage_object_check
    - audit_event_ref
owner: document-platform-team
status: NOT_YET_VERIFIED
```

This is a suggested format, not a production configuration. For each item, distinguish statuses:

| Status | Meaning | Sufficient for go-live? |
| --- | --- | --- |
| `NOT_APPLICABLE` | Does not apply, rationale explained | Possibly, if rationale reviewed |
| `DESIGNED` | Designed but not yet verified | Insufficient for mandatory items |
| `VERIFIED` | Has tests/evidence for target artifact and environment | Yes |
| `FAILED` | Invariant violated | No for blockers |
| `BLOCKED` | Unverifiable due to unresolved dependency/decision | No for blockers |
| `RISK_ACCEPTED` | Authorized exception exists | Per scope/expiry and policy; never becomes `VERIFIED` |

**A “100% ticked” checklist is not evidence if every checkbox is a subjective answer.** Critical items must link test reports and real enforcement configurations.

## 27. Test case catalog for secure defaults

Below is a suggested test suite in a lab environment with tenants A/B, private documents, and test credentials:

| ID | Precondition / stimulus | Required oracle and evidence |
| --- | --- | --- |
| SD-01 | Unauthenticated request to private document | Returns no document, creates no capability |
| SD-02 | New role without policy | Cannot export/share/delete |
| SD-03 | Create document without `visibility` field | Document is private in both API and object storage |
| SD-04 | New tenant without custom ACL config | Baseline deny/restricted, not allow-all |
| SD-05 | Public sharing flag failed to load | Public sharing not enabled |
| SD-06 | Flag enabled, user lacks permission | Authz still denies |
| SD-07 | Authn config missing/invalid schema | Does not start private endpoints in anonymous mode |
| SD-08 | Client sends `role=admin`, `tenant_id=B` | Server does not take permissions from payload |
| SD-09 | New API/v1 path bypassing UI | Still protected by PEP or sufficient network gate |
| SD-10 | Batch input with unexpected permission fields | No mass assignment or skipped per-item checks |
| SD-11 | Runtime service lacks IAM policy mapping | Does not auto-use superuser/shared credentials |
| SD-12 | New bucket/object without explicit public ACL | Not publicly readable |
| SD-13 | Missing KMS key ref | Does not save data requiring encryption as plaintext |
| SD-14 | Default recovery account inactive | Cannot access control plane unless granted |
| SD-15 | Feature rollback restores older code | Does not drop authorization or enable default sharing |

### 27.1. One detailed test

```text
ID: SD-03
Given:
  - ownerA is validly authenticated in tenant A.
  - API and storage are on the release candidate version.
  - Request omits visibility field.
When:
  - ownerA uploads a summary document.
Then:
  - Document has private status per contract.
  - ownerA can download per granted rights (positive control).
  - anonymous and ownerB cannot download via API or storage.
  - No share/public URL is generated.
Evidence:
  - DB metadata, API responses, storage policy,
    audit, and artifact/policy version.
```

Asserting only `visibility=private` in the DB while storage is open publicly **must not PASS**. Oracles must verify effects where data is actually served.

## 28. Test case catalog for fail secure

| ID | Fault/condition | Oracle and prevented consequence |
| --- | --- | --- |
| FS-01 | IdP timeout during login | No fake session created or auth skipped |
| FS-02 | PDP timeout when worker publishes export | No unauthorized output created/published |
| FS-03 | PDP malformed decision | Unknown/null not coerced into ALLOW |
| FS-04 | KMS timeout on upload | No plaintext written or fallback key used |
| FS-05 | Object storage errors after DB transaction | Upload not falsely declared successful |
| FS-06 | Queue rejects export message | Job not lost silently, not reported complete |
| FS-07 | Audit sink errors during ACL edit | No commit without mandatory audit condition, or durable capture per approved plan |
| FS-08 | Cache stale ALLOW post-revocation | No data exported past freshness commitment |
| FS-09 | Two workers claim same job | No duplicate outputs/double quota deduction |
| FS-10 | Request retry after lost response | No duplicate sensitive operation |
| FS-11 | Token/lease expires while job runs | Worker does not commit under lost permission |
| FS-12 | DB permission error; script tries admin | Does not switch to broader credentials |
| FS-13 | Rate limiter loses connection | Sensitive operations do not become unlimited |
| FS-14 | Config/flag backend parse error | Does not enable new admin/sharing branches |
| FS-15 | Region failover with stale ACLs | Does not serve over-privileged access per policy |
| FS-16 | Key recovery missing version/context | Does not skip integrity/decrypt checks |
| FS-17 | Collector offline while revoking compromised key | Safe rescue path and backup evidence recorded |
| FS-18 | Provider timeout after uncertain commit | Transitions to unknown/reconcile; no double-effect retry |

### 28.1. Reading results accurately

In the table above, exact behavior may be `403`, `404`, `503`, `429`, `PENDING`, `REJECTED`, or a domain error depending on API contract. The essence of fail secure **is not one specific status code**, but ensuring no unauthorized effects, no data leaks, no privilege escalation, and verifiable operational states. Include positive controls so “every request denied” is not mistaken for security success.

## 29. Writing test oracles and gathering proper evidence

A test must specify **which observations determine PASS or FAIL**. For asynchronous actions, the API response may not reflect what the worker does later. Separate observations:

| Observation point | What to verify | Evidence example |
| --- | --- | --- |
| Caller | Who actually sent and was authenticated? | Test principal, redacted token claims |
| Policy decision | Who decided ALLOW/DENY/UNKNOWN, which policy? | PDP/PEP decision, version, correlation |
| Producer | Were jobs/events validly created? | Transaction/outbox/queue record |
| Consumer | What did the worker receive and verify? | Worker decision, message ID, authority check |
| Data plane | Was data read/written/published improperly? | DB state, storage objects, KMS IAM deny |
| Audit | Was evidence durably stored from the right source? | Audit sink or reconciled persistence |
| Timing | Which states were observed before/after faults? | Barrier event, operation version, commit point |
| Runtime | What are effective permissions on the running version? | Policy artifact, role mapping, denied operations |

### 29.1. Complete test case template

```yaml
# Test template, not an executed result.
id: FS-02
title: PDP timeout right before export publish
principles: [fail_secure, least_privilege, complete_mediation]
asset: tenant_private_documents
invariant: "Do not publish with unverifiable permission"
preconditions:
  - "Tenant A job J enqueued in valid state"
  - "Worker paused at recheck checkpoint before publish"
  - "PDP timeout injected in controlled fashion"
action: "Resume worker and observe results"
expected:
  - "No downloadable file published"
  - "No temporary/admin fallback privileges used"
  - "Job transitions to error/pending state per contract"
  - "Audit records UNKNOWN/deferred per policy"
evidence:
  - authoritative_acl_version
  - worker_decision_ref
  - storage_output_verification
  - audit_event_ref
environment: isolated-integration
owner: export-team
priority: release_blocking
execution_status: PLANNED
```

Values `PLANNED`, `PASS`, `FAIL`, `BLOCKED`, `INCONCLUSIVE` must be used consistently. A test unable to observe audit due to sink timeout **does not auto-PASS** merely because the API returned no file; compensating durable sources must be defined if audit is a mandatory invariant.

### 29.2. Illustrative pseudo-test checking side effects

```ts
test("FS-02 must not publish private export on PDP timeout", async () => {
  const { actor, doc, job } = await seedAuthorizedExport();
  await workerHarness.pauseBeforePublish(job.id);
  await authzFaults.forResource(doc.id).timeout();

  const before = await captureStorageAndJobState(job.id);
  await workerHarness.resume(job.id);
  await waitForTerminalOrDeferredState(job.id);

  const after = await captureStorageAndJobState(job.id);
  expect(after.downloadableObjects).toEqual(before.downloadableObjects);
  expect(after.privilegedFallbackUsed).toBe(false);
  expect(await findProtectedAuditDecision(job.id)).toMatchObject({
    decision: "UNKNOWN"
  });
});
```

Code is pseudo-test only; helpers must be backed by real verification sources. Use test namespaces and synthetic data; never delete or read unauthorized production data. If the worker is permitted to wait rather than enter a terminal state, the helper must await a **confirmed deferred point**, not wait forever.

### 29.3. Avoid false PASS using arbitrary sleeps

`sleep(500)` followed by finding no file does not prove no file will ever appear. Use barriers before checkpoints, watch outboxes, job versions, dedicated object prefixes, and bounded deadline waits. If the environment cannot observe point-of-use, mark `INCONCLUSIVE` and improve the test harness; never infer “green” from missing evidence.

## 30. Controlled fault-injection plan

Fault injection must account for **fault point**, **fault timing**, **whether side effects already happened**, and **how to restore the environment**:

| Fault ID | Injection point | Before/after which decision? | Safe outcome to confirm |
| --- | --- | --- | --- |
| F01 | IdP timeout | Before issuing session | No fake identity created |
| F02 | PDP timeout | Before creating share | ACL unchanged |
| F03 | PDP timeout | Before worker publish | No unauthorized data exported |
| F04 | KMS timeout | Before saving ciphertext | No plaintext written |
| F05 | DB disconnect | After request, before commit | No false outcome or partial commit |
| F06 | Lost response | After commit | Idempotency/reconciliation, no double effect |
| F07 | Duplicate queue delivery | After enqueue | No duplicate jobs/effects |
| F08 | Worker crash | After acquiring lease, before release | Lease/fencing and retry do not open permissions |
| F09 | Audit sink error | Before high-privilege action | Complies with durable persistence or contract deferral |
| F10 | Remote config timeout | At cold-start | No sensitive flags/ACLs enabled |
| F11 | Rate limiter partition | Under rising load | Hard caps do not become unlimited |
| F12 | Region B has only stale ACLs | Post-failover | Revoked permissions do not resurrect against contract |

### 30.1. Safety of the experiments themselves

Never cause production outages to see if fallbacks work. Use dependency stubs, test network proxies, fault hooks, virtual clocks, test data, and clear resource quotas. Every experiment must have:

- Scope/environment and owner name.
- Baseline state and reset procedure.
- Time, resource, traffic, and egress guardrails.
- Correlation ID/operation ID for the entire chain.
- Stop conditions if dangerous behavior appears.
- Cleanup plan for test jobs/files/credentials afterward.

If real-environment testing is authorized by the organization, separate procedures, tight scopes, and impact assessments are required; this lesson **does not ask** to test on customer-serving systems.

### 30.2. Actively hunt ordering bugs

For TOCTOU, use barriers at `after_authorize`, `before_commit`, `before_publish`, or `before_download`, then mutate permissions in the authoritative source. For caches/events, deliver `revoke v11` before `grant v10`; consumers must not downgrade versions. For retries, preserve idempotency keys and drop responses after commit. These scenarios yield stronger evidence than random concurrency runs where the actual execution schedule is unknown.

## 31. Metrics, audit, and alerts for default/error paths

The system must distinguish errors **caused by users lacking permission** from errors **caused by inability to verify permission**:

| Metric / event | Purpose | Action when anomalous |
| --- | --- | --- |
| `authz_deny_total` | Count valid `DENY` decisions | Detect abuse, check false denials |
| `authz_unknown_total` | Detect timeouts/missing context | Inspect PDP and fail-secure paths |
| `sensitive_action_deferred_total` | Show capabilities safely deferred | Track SLAs and backlogs |
| `fallback_path_taken_total` by type | Identify active degradation paths | Detect dangerous fallback spikes post-deploy |
| `policy_version_mismatch_total` | Detect stale caches/replicas | Check revocation window |
| `secret_or_kms_failure_total` | Measure key/crypto errors | Ensure no plaintext fallback |
| `unapproved_config_change_total` | Detect unauthorized config changes | Investigate control plane |
| `audit_pending_age` | Track unpersisted events | Reconcile and pause audited actions as needed |
| `untrusted_identity_claim_rejected_total` | Detect spoofed headers/tenants | Review boundaries/proxies |
| `job_replay_dedup_total` | Track duplicate retries | Check for retry storms/broker issues |
| `dr_policy_mismatch_total` | Detect DR permissions differing from baseline | Block promotion on gaps |

Do not include access tokens, secrets, emails, customer documents, or token-bearing URLs in metric labels/logs. A unique `request_id` per request should not become a high-cardinality metric label; use protected logs/correlation instead.

### 31.1. Auditing decisions vs auditing effects

For an `ALLOW` request whose DB transaction rolls back, audits must reflect two distinct events: the permission decision and the effect outcome. Logging only “export authorized” cannot conclude a file was created. Conversely, if the DB commits while audit drops due to a pipeline error, tracing and reconciliation are needed. Separating states is essential for investigating accurately when fail secure activates.

## 32. Review workflow and release gates

A checklist is effective when it concludes with actionable decisions:

1. **Pre-review:** list assets, access paths, configurations, and security invariants; confirm owners and scope.

2. **Architecture review:** mark all trust boundaries, default values, and error/fallback paths; require justification for high-privilege branches.

3. **Verification mapping:** attach every critical item to negative tests, positive controls, and enforcement-point evidence.

4. **Fault & runtime review:** execute/test timeouts, stale caches, races, duplicate queues, IAM/KMS, and config drift in appropriate environments.

5. **Go/no-go:** separate `VERIFIED`, `FAILED`, `BLOCKED`, `RISK_ACCEPTED`; never treat unrun plans as `PASS`.

6. **Rollout:** canary, alerts, rollback to safe policy, monitoring effective permissions and error states.

7. **Post-release:** reconcile incidents, update regression tests, and clean up obsolete feature flags/fallbacks.

### 32.1. Typical blocking conditions

A release **should not be considered ready** while any blocking condition remains unaddressed by proper authority:

- Reproducible cross-tenant read/export path or role escalation.
- Missing authorization at endpoints/workers or `ALLOW` fallback on PDP errors.
- Ability to store plaintext when keys/KMS are unavailable in violation of encryption requirements.
- Runtime workloads holding unnecessarily broad IAM/DB admin roles, or consumers able to delete audits.
- No oracle for permission revocation timing on sensitive exports/downloads.
- Mandatory tests `FAILED`/`BLOCKED`/`INCONCLUSIVE` without valid compensating solutions or risk decisions.
- Production/DR configs differing from tested environments on critical points without verification.
- Rollback possible only by enabling `skip_authz`, `plaintext`, or `allow_all`.

### 32.2. Risk exceptions are not “tests passed”

An exception must record **scope, impact, compensating guardrails, rationale, owner, authorized approver, expiration, and revocation conditions**. It does not alter the fact that an invariant remains unproven. Severe data exposure flaws may be unacceptable under organizational policy; reviewers cannot self-approve merely due to deadlines.

### 32.3. Architecture decision record

```text
ADR: SEC-DEFAULT-007
Context: PDP occasionally times out; exports contain personal data.
Options:
  A. Fail open with unbounded cached ALLOW.
  B. Defer export; recheck policy at publish.
  C. Disable entire API on PDP failure.
Decision: Choose B per risk/policy and availability needs.
Controls: job pending TTL, retry budget, no output,
          versioned decision, audit, and alerts.
Tests: FS-02, FS-08, queue duplicate, stale ACL + PDP outage.
Remaining risks: higher delay; backlog requires monitoring and cleanup.
Owner: Document Platform + Security.
```

A good ADR documents **rejected options and reasons**, because future changes can accidentally re-enable branch A to reduce operational errors.

## 33. Quick-reference anti-patterns table for reviewers

| Bad pattern | Sign in code/config | Why it violates | Check item |
| --- | --- | --- | --- |
| Default allow | `decision ?? ALLOW` | Missing info self-grants | AZ-04, SD-04 |
| Default public | `visibility ?? "public"` | New docs exposed publicly | SD-03 |
| Catch-all success | `catch { return 200 }` | Conflates errors with commits | ERR-08, FS-05 |
| Privileged fallback | `DB_ROLE ?? "admin"` | Config error escalates privilege | CFG-02, FS-12 |
| Plaintext fallback | `KMS_DOWN ? plaintext : encrypt` | Drops data protection | CRYPTO-03, FS-04 |
| UI-only authz | `if (!canShare) hideButton()` | Direct API remains accessible | DD-01, AZ-05 |
| Trust body claims | `actor = req.body.user_id` | Spoofs identity and tenant | §5, SD-08 |
| Trust queue flags | `if (msg.authorized) export()` | Replay/compromised producer opens access | Q-02, Q-04 |
| Infinite stale allow | `useLastAllowOnTimeout()` | Revocation stops taking effect | FS-08, AZ-07 |
| Timeout = failed | `providerTimeout => transactionFailed` | Retries can double charge | FS-18 |
| Timeout = committed | `queueTimeout => markSuccess` | Reports unexecuted effects | FS-06 |
| Logging = audit | `logger.info("ACL changed")` | Lacks durable proof and provenance | AU-02, FS-07 |
| Catch audit error and continue | `try audit() catch { }` | Loses mandatory evidence | AU-03 |
| Retry without budget | `while(true) retry()` | Saturates dependencies | ERR-10, CAP-06 |
| Non-atomic check-then-write | `if (slots > 0) slots--` non-atomic | Two workers take same slot | CAP-07 |
| Forever temporary bypass | `EMERGENCY_BYPASS=true` no TTL/audit | Exception becomes new default | §21, CFG-06 |
| Rollback turns off checks | “Old version has no PEP” | Restores security-breaking code | DR-09 |
| DR wildcard privileges | `kms:Decrypt *` in DR region | One outage opens all tenants | DR-05 |
| Full error dump | Log headers/body/secrets on exception | Leaks data via telemetry | ERR-07, CRYPTO-10 |
| Audit via sampled traces | Using 1% traces to count privileged events | Incomplete evidence | §17, FS-07 |

Strings in the table **illustrate insecure code/configs**, not implementation guidance. Reviewers must trace from code lines to enforcement boundaries: sometimes a `catch` is harmless because the action is non-sensitive, while a hidden fallback branch inside a library can break multiple invariants. Ask “what actually happens in storage/DB/KMS?” rather than judging by function names.

## 34. Practice exercise: auditing a system with dangerous defaults

### 34.1. Problem statement

A company operates a multi-tenant platform with a document API, export worker, internal payment service, and audit store. When a new tenant is created, `sharing_policy` does not exist yet so the API uses `public`. An experimental feature flag auto-enables when remote config disconnects. The Document API checks permissions at the gateway, while the worker trusts `authorized=true` from messages. PDP cache holds `ALLOW` for 15 minutes; on timeout, the app uses it without freshness limits. The worker uses tenant-wide DB rights, and when KMS fails it writes a temporary plaintext copy. Client retries create new jobs, and payment timeouts are treated as “unpaid” and auto-retried. Audit collector errors are ignored; the DR region uses an account-wide admin role to shorten RTO.

The team plans to deploy in one week and replies: “We have WAF, encryption, and logs, so it is secure enough.”

### 34.2. Expected deliverables

1. Draw client → gateway → Document API → PDP → queue/worker → DB/storage/KMS and audit; mark at least six trust boundaries.
2. List at least **eight assets** and consequences when defaults/fallbacks are wrong.
3. Identify at least **twelve anti-patterns**, grouped by data exposure, privilege escalation, integrity, and availability.
4. Write **ten verifiable security invariants** with actor/action/resource and consequences.
5. Complete a secure defaults checklist for authn/authz, new documents, new tenants/roles, flags, configs, IAM, secrets, and storage.
6. Complete a fail-secure checklist for IdP, PDP, KMS, cache, DB, queue, worker, provider, audit, and DR.
7. Build a matrix of at least **15 test cases**, including positive controls, negative authorization, runtime IAM, fault injection, retries, races, and rollback.
8. Pick three tests and write complete preconditions, sequences, expected side effects, and evidence.
9. Propose how to keep public pages or low-sensitivity content available **without** opening export/ACL permissions.
10. Issue a `GO/NO-GO` release decision specifying blockers, owners, fixes, and acceptance signals.

### 34.3. Reference solution hints

The solution must note that new tenants are not public by default; failed flags do not open sharing branches; `authorized=true` on messages does not replace worker PEPs; revoked permissions are not resurrected via expired cached allows; KMS errors produce no plaintext; DB admin is not a runtime credential; retries and payment timeouts require idempotency/reconciliation; high-privilege audit events need durability; DR must not open wildcard rights. Critical tests must observe **jobs, data, objects, KMS/IAM, and audit** rather than just HTTP codes.

### 34.4. Extension exercise

Suppose product requires “users reading a document must keep viewing for 30 seconds on PDP error” and “document sharing revocations must take effect within at most 5 seconds.” Design two **different** handling mechanisms with corresponding caches/sessions and checkpoints; explain clearly why the same fallback cannot apply to both `read` and `share`. Those durations are hypothetical exercise requirements, not universal security thresholds.

## 35. Review rubric and making decisions

Another team can use this 100-point rubric to peer-review a completed checklist. Scores are a learning aid, **not a substitute for blockers**:

| Criterion | Points | What is evaluated |
| --- | ---: | --- |
| Assets, scope, trust boundaries, trusted data sources | 15 | No omitted bypass/async/DR paths |
| Secure defaults across actor/resource/config/identity | 20 | Concrete defaults, never opens rights when data is missing |
| Fail secure across dependencies and states | 20 | No fail open, safe degraded modes exist |
| Security invariants and policy decisions | 15 | Testable assertions with owners/enforcement points |
| Positive/negative tests, fault injection, and oracles | 15 | Tests hit enforcement points with side-effect evidence |
| Rollout/rollback/audit and exception management | 10 | Clear go/no-go, runbooks, and monitoring |
| Interpretation of residual risk and evidence limits | 5 | No overclaiming |
| **Total** | **100** | **Usable for pre-production review** |

**Errors that cannot be offset by high scores:** cross-tenant access gaps, `UNKNOWN => ALLOW` on private data, plaintext fallback, uncontrolled runtime admin rights, skipped mandatory audits, or lacking test plans at enforcement points. Unverified high-risk items must have owners and remediation plans before release decisions.

### 35.1. Two-way critique

The author team selects three `VERIFIED` items, and the reviewer team demands real test IDs and evidence sources, then tries to find bypasses in legacy APIs, queues, or DR regions. If evidence is merely “read the code,” assess whether actual testing is missing or code review suffices for a narrow aspect. Conversely, if reviewers demand blocking all requests when an unrelated service fails, authors must demonstrate a degraded option preserving invariants and availability.

## 36. Summary checklist before signing off go-live

### A. Secure defaults

- [ ] Private data and new resources default to non-public, with no implicit allow-all.
- [ ] Private endpoints require authenticated identities and valid issuer/audience/expiry tokens.
- [ ] New roles/tenants/users hold no sensitive rights before policies are granted.
- [ ] `read`, `share`, `export`, `delete`, `admin` are distinct permissioned actions.
- [ ] Client-supplied IDs, roles, tenants, `is_admin`, and trace context never elevate trust.
- [ ] Missing or schema-invalid configs/flags do not enable sensitive branches or default to admin.
- [ ] Upload/download APIs, object storage, and databases enforce separate scoped permissions.
- [ ] Secrets are not hardcoded; workloads do not inherit broad keys/IAM.
- [ ] Network ingress/egress, debug routes, CI, and control planes are mission-restricted.
- [ ] Recovery/break-glass paths are not open by default and have scope, owners, and expirations.

### B. Fail secure

- [ ] IdP/PDP/KMS timeouts or malformed responses grant no permissions or weak encryption.
- [ ] `ALLOW`, `DENY`, `UNKNOWN` are handled explicitly; `UNKNOWN` never coerces to allow.
- [ ] Authz caches enforce scope/version/TTL and freshness commitments for revocation.
- [ ] Queues/workers validate producers, messages, tenants/resources, and recheck required checkpoints.
- [ ] Retries, duplicate events, out-of-order events, and worker crashes do not multiply effects.
- [ ] DB/provider timeouts have `UNKNOWN` states and reconciliation plans.
- [ ] Never report success before commit or publish unauthorized outputs.
- [ ] Mandatory audits are durably stored or operations follow failure policies; not just logged.
- [ ] Quota/limiter errors do not make exports/billing unlimited; public paths use reviewed fallbacks.
- [ ] Rollbacks, restores, and DR do not resurrect revoked credentials or open wildcard permissions.

### C. Verification and operations

- [ ] Security invariants, owners, enforcement points, and failure impacts exist.
- [ ] Negative tests cover direct APIs, cross-tenant, IAM/KMS, queues, and legacy paths.
- [ ] Positive controls prove legitimate actions still work within permission scopes.
- [ ] Fault injection covers before/after commit, enqueue, publish, and download timings.
- [ ] Critical tests inspect DB/queue/storage/audit side effects.
- [ ] Test results include artifact/policy versions, environments, fixtures, and sanitized evidence.
- [ ] `FAILED`, `BLOCKED`, `INCONCLUSIVE` are never reported as `VERIFIED`.
- [ ] Runbooks, alerts, canaries, safe rollbacks, and authorized exception decisions exist.
- [ ] No unresolved blockers per policy; unproven areas are explicitly documented.
- [ ] Checklists and regression tests are updated after incidents or architectural changes.

## 37. Key takeaways

**Secure defaults** answer *“what does the system permit when no explicit grant configuration/decision exists?”*; **fail secure** answers *“when a check or dependency fails, what behavior preserves mandatory invariants?”* A secure system does not simply “always return errors,” but **continues operating only within verified scopes**, defers/denies risky actions lacking evidence, and never silently degrades to weaker credentials, policies, encryption, or permissions.

A checklist is valuable when items trace from **assets → trust boundaries → invariants → default/error-path decisions → enforcement points → test oracles → evidence → owner → go/no-go**. Priority scenarios typically hide in under-tested paths: new tenants lacking policies, broken feature flags, PDP timeouts, stale cached allows, worker retries, KMS outages, interrupted audit sinks, and rollback/DR. Testing must verify both **that unauthorized operations produce no dangerous effects** and **that legitimate operations retain proper service paths**.

When trustworthy permission decisions are unavailable, the right choice is usually neither guessing nor opening permissions to reduce errors. **Preserve security boundaries, enter an observable degraded state, and restore sensitive capabilities only once authoritative conditions are met.** That is how secure defaults and fail secure move from documentation principles into verifiable engineering behavior before and after deployment.
