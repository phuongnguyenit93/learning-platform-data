# Adding Secure Defaults Without Breaking Users

> **Chapter:** Legacy refactoring  
> **Module:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES  
> **Context:** Applying least privilege, secure defaults, defense in depth, fail-secure error handling, identifying trust boundaries, reducing attack surface, and evaluating architectural decisions prior to deployment.

## 1. Problem: Increasing Default Security in a System with Active Users

In a greenfield system, the team can design access controls, configurations, cookies, connections, and sensitive operations with secure defaults from day one. In a **legacy** system, weaker default decisions may have turned into undocumented dependencies:

- An older API allows logged-in users to read certain resources without checking per-object ownership.
- Accounts created years ago use passwords only, lacking a suitable recovery flow if MFA is enforced immediately.
- An older mobile app stores tokens using a mechanism incompatible with the new policy.
- Embedded browsers or partner apps depend on historical cookies, CORS, redirects, or TLS algorithms.
- An automated task relies on overly broad default privileges while no operational owner remains.
- Configs omitting a security field used to be interpreted as "allow"; after upgrading, the system wants missing fields to mean "deny."

**Secure default** is the value and behavior chosen when a user or administrator **does not actively specify another valid option**, leaning toward reducing privileges, minimizing data exposure, and preventing dangerous actions. Secure defaults live not only in settings UIs, but also in policy engines, deployment configs, APIs, data models, error handling, and workload permissions.

**"Without breaking users"** does not mean preserving every historical behavior forever. The goal is **not inadvertently disrupting legitimate workflows**, while refusing to preserve a vulnerability just because old clients rely on it. When an old behavior cannot continue safely, provide a migration roadmap, communication, support, and an appropriate recovery path.

### Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish **secure default**, **compatibility**, and **governed security exceptions**.
2. Map who depends on weak default behaviors and identify affected trust boundaries.
3. Write security invariants before changing configurations or refactoring code.
4. Choose safe migration strategies for accounts, APIs, clients, cookies, data permissions, and infrastructure.
5. Execute cohort-based rollouts, observability, stop criteria, and rollbacks without reopening vulnerabilities.
6. Design tests covering valid cases, blocked cases, legacy states, dependency failures, and concurrent operations.
7. Evaluate human impacts: account recovery, accessibility, transparency, and support.

## 2. Secure Defaults Differ from "Flipping a Security Flag"

A default value is only meaningful when you know **who applies it**, **under what conditions**, and **whether another path bypasses it**.

| Component | Common Legacy Default | Desired Secure Default | Compatibility Risk |
|---|---|---|---|
| Authorization | Missing policy interpreted as ALLOW | Missing policy means DENY | Legacy tasks without declared permissions get blocked |
| API | New endpoints public by default | New endpoints require auth per policy | Old clients not sending valid credentials |
| Data | Queries by object ID without tenant match | All private access checks owner/tenant | Legacy reports or jobs holding broad privileges |
| Session | Cookies lack `Secure`/`HttpOnly` or clear config | Context-protected cookies with CSRF defenses | Some browser integrations change behavior |
| Infrastructure | Open ingress/egress | Open only required connections | Batch jobs, DNS, or webhooks may break |
| Secrets | Long-lived, shared across services | Dedicated, short-lived, least-privilege identities/keys | Clients lacking rotation support |
| CORS | Allow arbitrary origins | Exact origin allowlist per need | Frontends deployed on legacy domains blocked |
| Logging | Log full requests and responses | Never log credentials/sensitive data | Support loses some raw diagnostic trails |
| Error handling | Verification failure "lets through" | Fail securely, grant no new rights | IdP/PDP outages can affect availability |

Every change requires a **compatibility contract** and **security invariants**. Enabling a "secure" flag on one library does not prove other paths are protected.

### Two Goals to Balance with Evidence

- **Security:** no remaining paths granting permissions or exposing data against policy.
- **Availability for legitimate users:** authorized users can still complete business tasks, or follow a clearly published transition/recovery process.

If tests prove only that invalid requests are denied, you may accidentally build a system that denies everything. If tests prove only that old users can still log in, you may miss others abusing weak mechanisms to take over accounts.

## 3. Identifying the Legacy System's "Implicit Contracts"

Before changing default behavior, investigate where users and services actually interact with the system.

### Minimum Dependency Inventory

| Group | Questions to Answer | Evidence to Collect |
|---|---|---|
| Users | Which cohorts use old behaviors, frequency, devices, support needs? | Privacy-preserving aggregate statistics |
| Client apps | Which versions, APIs, token/cookie formats? | Version telemetry, endpoint usage |
| Partners | Are there weekly or quarterly webhook/API clients? | Client registrations, last-used, owners |
| Workloads | Which service accounts need old paths and with what privileges? | IAM/policies, call graphs, redacted logs |
| Data | Do old records lack tenant, owner, policy version, or status? | Schema analysis and aggregate data profiles |
| Config | Where are defaults chosen: library, gateway, service, DB, or IaC? | Configuration inventory |
| Recovery | Can blocked users regain legitimate access? | Recovery flows and support tests |
| Operations | Are there rollbacks, break-glass, admin paths, or direct DB scripts? | Runbooks, permissions, and audits |
| External dependencies | Do IdP, KMS, email, DNS, CDN, caches, SDKs impose version constraints? | SLAs, integration contracts, failure modes |

You do not need to collect passwords, bearer tokens, or private data to build an inventory. Permitted metadata, version identifiers, request types, and outcome codes suffice.

### Be Careful with Infrequent Cohorts

A client showing zero requests in 30 days is not necessarily retired. It could be a quarter-end job, an offline device, a user on extended leave, or an account used only during incidents. Check **actual operational cycles** and prepare plans for un-upgraded cohorts.

### Tracing Defaults Across Every Layer

For example, `allowAnonymous` may be decided at the API gateway, controller annotations, middleware, and individual routes. Changing the default in the gateway while leaving an administrative endpoint directly reachable on the backend leaves the risk unresolved. Trace backward from **sensitive impact points** to every entry path.

## 4. Defining Security Invariants Before Upgrading

An invariant is a condition that must never become false in the old state, new state, transitional state, or under failure.

1. **No privileges from missing config.** Missing policy or unverifiable identity never becomes an automatic ALLOW.
2. **No privilege expansion during migration.** A migrated account or service must never gain broader rights for compatibility's sake.
3. **Never use caller-declared data as proof.** Client-supplied tenant IDs, roles, origins, or feature flags never become verified identities.
4. **Never preserve compromised credentials.** Attackers must not use keys/tokens confirmed compromised just for compatibility.
5. **Never downgrade authentication on dependency errors.** IdP, KMS, or PDP failures are never reasons to skip verification.
6. **Never write secrets to telemetry.** Compatibility mechanisms must never require logging passwords, OTPs, or live tokens.
7. **No bypasses on alternate paths.** APIs, event consumers, imports, and admin tools must all uphold mandatory business invariants.
8. **Legitimate recovery paths exist.** Affected users receive support at an appropriate assurance level; support is not a bypass.
9. **Legacy mechanisms have an end date.** Legacy behavior does not become an unowned, indefinite fixture.
10. **Changes are provable.** Rollout decisions and exceptions have owners, expiration dates, evidence, and tests.

### Example Invariant for Learning-Material Access

> No account may read another tenant's private material merely because an old route defaults to public or because the policy service fails to respond.

From this invariant follow tests for HTTP, exports, search, signed URLs, caches, and event handlers. It also prompts the question: if the legacy API previously served public items, which legitimate clients must move to a **genuinely public** endpoint serving an approved dataset?

## 5. Selecting Protection Levels Based on Risk and User Impact

Not every secure default requires the exact same rollout. Urgency depends on exposure and potential impact.

| Change | Security Impact | Disruption Risk | Handling Direction |
|---|---|---|---|
| Stop logging passwords/API keys | Markedly reduces secret leaks | Debug tools relying on raw logs | Remove secrets immediately; replace with safe telemetry |
| Enforce owner/tenant checks | Stops cross-object read/write | Some reports relying on improper privileges | Block unauthorized access; create proper scoped business rights |
| Disable insecure protocols/algorithms | Stops downgrades, eavesdropping | Legacy clients fail to connect | Risk-based migration deadline; do not re-enable without protection |
| Require MFA for admins | Reduces takeover risk | Admins losing devices | Prepare backup factors and controlled recovery |
| Tighten CORS | Reduces unintended cross-origin access | Frontends on old origins break | Build exact allowlists; publish valid origins |
| Default egress deny | Reduces lateral movement/SSRF | Jobs needing external DNS/webhooks | Enumerate needed destinations, canary, runtime test |
| Limit tokens and sessions | Shrinks credential abuse window | Users log in more frequently | Refresh/re-auth UX, notices, valid alternatives |
| Change cookie `SameSite` | Mitigates part of CSRF risk | Legacy SSO or iframes | Design compatible flows with CSRF controls and HTTPS |

**Never use "without breaking users" to legitimize improper access.** If an old report needs to read multi-tenant data, document the business case, authenticate the actor, and grant properly scoped analytics permissions instead of leaving wildcards across every API.

## 6. Expand–Migrate–Contract Strategy

For broad changes with compatibility impact, a safe strategy is typically phased deployment:

```mermaid
flowchart LR
  A["Inventory + risk analysis"] --> B["Expand: support safe path"]
  B --> C["Observe + prepare users"]
  C --> D["Migrate: canary by cohort"]
  D --> E{"Security + availability criteria met?"}
  E -->|Not yet| F["Halt expansion; fix / organize support"]
  F --> D
  E -->|Met| G["Contract: cut legacy path"]
  G --> H["Clean up old code + post-transition monitoring"]
```

### Phase 0 — Verify Current State

- Write target policies and invariants.
- Inventory current clients, users, APIs, jobs, data, and versions.
- Assess the security impact of keeping the old mechanism for a limited period.
- Define metrics, stop thresholds, and accountable owners.
- Prepare legacy-usage detection **without recording confidential data**.

### Phase 1 — Expand New Capabilities

Add the safe path **before** requiring everyone to switch: support passkeys/backup MFA, narrowly scoped API tokens, new endpoint versions, or a resource-aware policy engine. Maintain compatibility only within approved bounds; never add an "optional disable-auth" path.

### Phase 2 — Migrate by Cohort

Start with a small, representative cohort, monitoring errors and real impact. You may prioritize opt-in users or clients with clear owners first; for high-risk changes, you may need to block the insecure behavior immediately even if some clients must upgrade early.

### Phase 3 — Contract and Remove Legacy

Set a **cut-off date**, disable the old path at the **enforcement point**, revoke old keys/roles, remove unneeded configs, and clean up code and alerts. Do not merely hide a UI button or send an email notice while leaving the old endpoint running indefinitely.

### Phase 4 — Reconcile

Confirm clients no longer use the old mechanism, bypass paths are closed, and legitimate users retain working paths. Reconcile across all regions, caches, queues, and instances that might still run older builds.

## 7. Precedence Policy: "Secure Defaults" Need Clear Ordering

A common legacy bug lies in configuration override precedence: environment variables, feature flags, tenant settings, user settings, and library defaults. When precedence is unclear, a client might pass a flag to re-enable weak permissions.

### Recommended Evaluation Order

1. **Server-enforced hard security invariants:** reject forged tokens, block cross-tenant data access, reject revoked credentials.
2. **Approved, versioned organization/environment policy.**
3. **Specific actor/resource permissions** and current business state at execution time.
4. **Controlled compatibility exceptions**, only for risk-acceptable behaviors; never overriding hard invariants.
5. **Valid user settings**, strictly within options permitted by policy.
6. **Secure default**, applied when no explicit valid option exists.

Listing order does not mean user settings at item 5 may override policy at item 1. Every setting must be validated **within permitted boundaries**.

### Decision Pattern

```text
effectiveDecision = evaluate(
  verifiedPrincipal,
  action,
  actualResource,
  mandatorySecurityInvariants,
  approvedPolicyVersion,
  boundedCompatibilityException,
  allowedUserPreferences
)

missingOrInvalidEvidence => DENY for sensitive action
```

Do not use an `allowAll=true` config from environment variables or requests as a safety valve. Any exception must specify **subject, action, resource, scope, reason, expiration, approver, and monitoring**.

## 8. Distinguishing Rollout Feature Flags from Security Exceptions

A **feature flag** typically selects which cohorts receive a new feature to reduce release risk. A **security exception** is a temporary decision accepting an identified risk. The two concepts are not equivalent.

| Attribute | Rollout Flag | Security Exception |
|---|---|---|
| Purpose | Gradually enable new behavior for a defined group | Permit an approved exception due to special constraints |
| Owner | Engineering/product team | Authorized risk owner, security/relevant teams |
| Duration | Rollout window and flag removal date | Hard expiration date, re-evaluation if needed |
| Constraints | Cohort, client version, environment | Principal, resource, action, tenant, justification |
| Testing | Run ALLOW/DENY cases for every variant | Prove no invariant violation and no scope creep |
| Audit | Who toggled the flag and when | Who approved, evidence, actual activity |
| Closure | Remove variants and dead code | Revoke privilege/exception, verify enforcement |

A rollout flag may route requests to older code during a canary. Yet if that older code contains a confirmed critical bypass, **never use a flag as an excuse to keep the bypass live**. When immediate revocation is needed, fix the weak behavior first and restore availability via another safe mechanism.

### Flag Design Principles

- Security-relevant flags must be resolved **server-side**, never trusting values from URLs, cookies, or JS clients.
- Have an owner, policy version, TTL, and overdue alerts.
- Flags must never strip mandatory authentication or tenant authorization.
- Test consistently across instances, deployments, and environments.
- Never allow a single `legacyMode` flag to turn off all verification layers at once.

## 9. Example: Changing "Missing Permission = Allow" to "Missing Permission = Deny"

Suppose a legacy app has logic: if a policy record is missing, treat the resource as readable. This unintentionally exposes new data or migrated records lacking metadata as public.

### Target States

| Resource/Policy State | Correct Behavior |
|---|---|
| `visibility=public` approved by owner/policy | Appropriate users may read under public rules |
| `visibility=private` | Only principals with explicit rights may read |
| `visibility=shared` | Only validly granted users/groups/tenants |
| `visibility` missing or invalid | Never default to public; requires backfill/data triage |
| Policy source unavailable | Never grant new privileges; use valid cached decisions only if policy permits |

### TypeScript Pseudocode

```typescript
type Visibility = "public" | "private" | "shared";
type Decision = "ALLOW" | "DENY";

type Principal = {
  id: string | null;
  tenantId: string | null;
  scopes: ReadonlySet<string>;
};

type DocumentRecord = {
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: Visibility | null; // null: unclassified legacy data
};

async function mayReadDocument(
  principal: Principal,
  documentId: string,
): Promise<Decision> {
  const resource = await documents.findById(documentId);
  if (!resource) return "DENY";

  // Never treat missing policy as public.
  if (resource.visibility === null) return "DENY";

  if (resource.visibility === "public") {
    return publicContentPolicy.isApproved(resource) ? "ALLOW" : "DENY";
  }

  // Non-public documents require a verified principal.
  if (!principal.id || !principal.tenantId) return "DENY";

  if (resource.tenantId !== principal.tenantId &&
      !await sharingPolicy.canCrossTenantRead(principal, resource)) {
    return "DENY";
  }

  if (resource.visibility === "private") {
    return resource.ownerId === principal.id ? "ALLOW" : "DENY";
  }

  if (resource.visibility === "shared") {
    return await sharingPolicy.isGranted(principal, resource)
      ? "ALLOW"
      : "DENY";
  }

  return "DENY";
}
```

This pseudocode illustrates policy intent, not a complete IAM system. `sharingPolicy` and `publicContentPolicy` must be implemented securely, check real context, and be tested. Export, search, cache, and bulk-read paths still require the same invariant; a guard on one `GET` endpoint does not cover all data access automatically.

### Avoiding Unnecessary Disruption

If millions of documents lack `visibility`, do not flip `DENY` on and then discover legitimate lessons cannot be viewed. Classify data from trustworthy sources, run controlled backfills, test sample datasets, surface warnings to owners, and provide a metadata repair workflow. However, **never set all metadata-missing records to public** merely to prevent errors.

## 10. Data Migration: Backfills Must Not Create Overbroad Privileges

Changing an authorization-related default often requires updating historical data.

### Safe Procedure

1. Classify legacy states: missing values, invalid states, unowned resources, undetermined tenants.
2. Define new state assignment **based on trustworthy evidence**, such as existing owner, resource type, or publishing contract.
3. Process low-risk groups first; groups lacking evidence are quarantined or queued for confirmation.
4. Make migrations idempotent and avoid overwriting newer user changes.
5. Record processed counts, errors, pending-approval groups, and reconciliation results.
6. Ensure all new writers always persist valid states so missing data stops accumulating.
7. Test queries/lists/searches/exports before and after transition.
8. Design handling if migration pauses mid-run without opening an unauthorized access window.

### Safe Conditional SQL Example

```sql
-- Example: backfill only documents with full owner/tenant evidence.
UPDATE documents
SET visibility = 'private',
    policy_version = 2
WHERE visibility IS NULL
  AND owner_id IS NOT NULL
  AND tenant_id IS NOT NULL
  AND policy_version = 1
RETURNING id;

-- Rows missing owner/tenant must be handled separately;
-- do not automatically mark public to preserve old behavior.
```

This statement illustrates one case, not a universal migration rule. For data carrying an app-updated version column, use transactions or compare-and-swap to avoid overwriting concurrent user visibility edits. At large scale, account for batching, write locks, indexes, and availability impact.

### Preserving Invariants During Dual-Schema Phases

Under expand–contract, old and new code versions may run concurrently. Ensure:

- Old writers cannot create new states violating policy.
- New readers handle legacy values **safely**, never guessing ALLOW.
- Migrations can retry without altering records already classified properly.
- Code rollbacks do not disable constraints or write overly broad permissions due to misunderstanding the new schema.

## 11. Secure Defaults for Sessions, Cookies, and Authentication

A common improvement updates cookies and login sessions to stronger protections.

### Options to Evaluate

| Attribute | Goal | Compatibility Impacts to Test |
|---|---|---|
| `Secure` cookie | Cookie sent only over an appropriately protected channel | Legacy HTTP setups, reverse proxies, and development paths |
| `HttpOnly` | JavaScript cannot read session cookies | Old clients reading session cookies directly |
| `SameSite=Lax` or `Strict` as needed | Reduce certain cross-site cookie flows | SSO, redirects, iframes, or embedded workflows |
| `SameSite=None; Secure` when valid cross-site needed | Permit cross-site cookie workflows requiring Secure | Requires independent CSRF defenses and origin checks |
| Bounded cookie scope and expiry | Limit cookie exposure to other hosts/paths | Legacy subdomains or long-lived sessions |
| Session rotation/revocation | Limit impact of compromised sessions | Multiple tabs, API clients, active sessions |
| MFA/step-up for sensitive operations | Raise assurance at privilege-changing actions | Users losing devices or lacking recovery |

**SameSite does not completely replace CSRF protection.** State-changing operations still need appropriate CSRF controls, origin verification, and content rules. CORS is also not an authorization mechanism for API requests.

### How to Avoid Locking Out Legitimate Users?

- Test supported browsers and clients, SSO redirects, mobile webviews, and real iframe integrations.
- Prepare client updates and clear guidance before disabling old behaviors.
- Provide authorized session refresh/reset or re-auth flows rather than emailing passwords or handling them via support.
- For MFA rollouts, allow registering new factors and backup/recovery before enforcing where appropriate.
- For privileged accounts, prioritize by risk; never maintain weak paths just to avoid inconvenience.

A cookie option that previously "worked" does not prove it is secure. If production still serves unencrypted HTTP across untrusted boundaries, never disable `Secure` to keep logins working; fix HTTPS routing and proxy headers properly.

## 12. MFA, Passkeys, and Legacy Authentication

Moving to strong authentication is a classic example of a secure default affecting diverse user groups.

### Lifecycle Design

1. **Identify cohorts:** password-only accounts, MFA-enabled accounts, admins, service accounts, and infrequently active users.
2. **Provide new capability:** allow enrolling passkeys, security keys, or approved MFA after sufficiently strong verification.
3. **Fallback paths:** recovery codes, backup factors, or governed recovery workflows; never depend solely on a single loseable device.
4. **Verify usage:** confirm new methods work before retiring legacy methods.
5. **Clear deadlines:** communicate enforcement dates and handling for un-upgraded accounts.
6. **Cut legacy at the verifier:** audit every login path, including mobile endpoints and rarely used APIs.
7. **Revocation and audit:** govern sessions, MFA changes, and suspected takeover events per policy.

### Downgrade Risk

If a system mandates passkeys for admins yet still permits "log in with password and disable MFA" via a legacy API, the secure default is ineffective. Recovery paths require **commensurate assurance**, never automatically falling back to weaker mechanisms without compensating controls.

**Never auto-generate private keys/passkeys from passwords.** Passkeys must be enrolled and verified through an appropriate protocol; the system cannot decrypt password hashes to mint credentials on a user's behalf.

### User Experience

Clearly explain benefits, transition dates, enrollment and backup steps, and support for screen readers or constrained devices. In-product notices should avoid conditioning users to click unfamiliar login links or share OTPs with staff.

## 13. Secure Defaults for APIs, Versions, and Protocols

For APIs and partner clients, changing defaults can affect contracts across versions.

### Common Scenarios

- Enforcing minimum TLS versions or disabling disallowed cipher suites.
- Moving away from long-lived tokens/API keys to short-lived, narrowly scoped credentials.
- Disabling unauthenticated endpoints or allowing only deliberately public resources.
- Restricting `Content-Type`, body sizes, and schemas.
- Removing PII from default responses; moving it to permission-checked endpoints/fields.
- Changing CORS from wildcard to an origin allowlist.
- Enforcing bounded timeouts, rate limits, and caller-scoped quotas.

### Per-Client Compatibility Matrix

| Client | Current Behavior | New Safe Path | Cut-Off Criteria |
|---|---|---|---|
| Modern web app | Access token with right audience | Enforce new authz and token scopes | Login, refresh, logout, CSRF tests pass |
| Legacy mobile | Old tokens, old SDK | Update SDK, appropriate token exchange | Sufficient adoption and old-version support handling |
| Partner batch | Shared API key, no expiry | Per-client keys, rotation, narrow scope | Scheduled jobs tested with new keys |
| Public catalog | Unauthenticated endpoint | Separate public API with classified data | Zero private endpoints exposed |
| Webhooks | Valid sender lacking anti-replay | Signature/MAC + timestamp/ID | Provider compatible and consumer idempotent |

**Do not assume a newer API version is automatically safer.** If both old and new versions write to the same database, enforce business invariants at the write boundary so the older version cannot become a bypass.

### Verifiable Endpoint Sunset

- Track usage by verified client ID/version without logging secrets.
- Publish new documentation, test environments, and retirement dates.
- Assign owners and escalation for unmigrated clients.
- Constrain legacy privileges during co-existence; never add wildcards just to keep every client running.
- After cut-off, verify all ingress, gateways, direct RPCs, and paths accepting the old version.
- Remove expired routes, credentials, and feature flags.

## 14. CORS, Headers, TLS, and Incident-Prone Changes

### CORS Is Browser Policy, Not an API ACL

If an API previously returned `Access-Control-Allow-Origin: *` and now serves only official domains, identify valid origins, credential usage, and affected SSO/webview flows. Never reflect arbitrary `Origin` headers as a "fix" for CORS errors.

Safe CORS responses typically enforce strict per-environment and per-endpoint allowlists; for credentialed requests, apply proper origin policies, `Vary: Origin` where appropriate, and independent CSRF protection. Never treat CORS as authentication; non-browser clients can still send requests.

### Security Headers

CSP, HSTS, referrer policy, and related headers reduce risk yet can break scripts, iframes, redirects, or static assets already in use. Plan to:

1. Inventory legitimate script/style sources, frames, connections, and domains.
2. Choose specific policies rather than adding wildcards just to silence errors.
3. Where appropriate, use **report-only** mode first on supported policies; never treat report-only as enforcement.
4. Fix valid assets or implement nonces/hashes for dynamic content.
5. Enforce by cohort while watching for functional breaks and bypass signals.
6. Clean up legacy configs and protect equivalent endpoints.

HSTS requires evaluating subdomain scope, HTTPS readiness, and long-term impact before enabling strict policies; do not deploy settings that valid hosts cannot satisfy.

### TLS

When raising minimum TLS defaults, identify clients that can no longer connect and provide upgrade paths. Avoid re-enabling insecure protocols/ciphers on public endpoints for one old device; if a transitional solution is unavoidable, isolate its boundary, require approval and a hard deadline, and prevent degrading security for the entire service.

## 15. Least Privilege: Refactoring Default Permissions Without Blocking Business

A legacy system may run all tasks under one service account: viewing reports, entering grades, processing payments, and sending emails. When adopting **least privilege**, do not simply strip wildcards and wait for production errors to appear.

### Decomposition Method

1. List every workload, entry point, owner, and genuinely needed operation.
2. Build a **permission-to-operation mapping**: which privilege enables which task?
3. Create dedicated functional identities/roles; separate read-only from write/admin.
4. Test privileges in test and canary environments with representative data.
5. Apply deny-by-default for out-of-scope resources.
6. Monitor `ACCESS_DENIED` errors by principal/action rather than restoring wildcards for a quick fix.
7. Revoke old credentials/service accounts after all paths switch.
8. Periodically review unused privileges and overdue exceptions.

### Example Permission Matrix

| Workload | Read Learning Progress | Write Grades | View Payment Status | Refund |
|---|---|---|---|---|
| `student-portal` | Per student permissions | DENY | Own orders only | DENY |
| `grading-service` | ALLOW within class scope | ALLOW for verified instructor role | DENY | DENY |
| `enrollment-service` | Per task needs | DENY | Read-only, order-scoped | DENY |
| `reporting-worker` | Tenant-restricted read-only | DENY | Permitted data only | DENY |
| `refund-worker` | DENY | DENY | Read target transaction | Only with approved refund command |

A workload holding a valid mTLS credential is not authorized for every operation. Check **workload identity + action + actual resource + tenant + business state** at the target service.

## 16. Secure Defaults for Networks and Workloads

### Moving from Allow-All to Default Deny

In Kubernetes or cloud infrastructure, adding NetworkPolicies, security groups, or egress controls shrinks attack surface. Yet an overly broad policy leaks risk, while an overly tight policy breaks DNS, identity, secret rotation, or telemetry.

```yaml
# Illustrative default-deny ingress/egress example for a namespace.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: learning-prod
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

This is a **starting point**, not a complete production config. Add explicit allow policies for required traffic. NetworkPolicies are additive; other policies can still open connections, and enforcement depends on the CNI and special network modes.

### Rollout Steps

- Inventory valid traffic over a sufficient window; identify DNS, IdP, databases, queues, KMS, and monitoring targets.
- Test deny/allow from live workloads, not just YAML inspection.
- Apply to canary namespaces/workloads and observe blocked connections.
- Add precise allow rules for valid dependencies; never open `0.0.0.0/0` arbitrarily.
- Restrict `hostNetwork`, privileged containers, `hostPath`, and default service accounts.
- Verify new pods cannot evade policy due to missing sidecars or disabled injection.
- On rollback, revert only to an approved config without reopening known dangerous paths.

**Network default deny does not replace authorization.** A request traversing an open network path must still carry valid identity and business authorization.

## 17. Designing Safe Compatibility Exceptions

Some users or partners have valid reasons for slower migration. Exceptions may be necessary, yet must differ completely from "turning off controls."

### Mandatory Exception Fields

| Attribute | Example |
|---|---|
| Subject | Specific client ID or service principal |
| Scope | One read-only operation/endpoint; one tenant/resource class |
| Reason | SDK incompatible yet; approved replacement schedule |
| Retained controls | Authn, authorization, tenant isolation, rate limits, auditing |
| Additional controls | IP allowlist for risk reduction, short-lived tokens, monitoring |
| Owner | Person accountable for remediation and closure confirmation |
| Expiration | Explicit date/time or cut-off event |
| Revocation method | Disable at policy/verifier, verify effect |
| Evidence | Approval ticket, tests, and usage metrics |

IP allowlists are auxiliary signals/fences, **not** proof of identity or authorization. Exceptions must never bypass hard invariants such as cross-tenant isolation or revoked-token rejection.

### Cases Where Exceptions Must Not Be Granted

- Passwords, tokens, or keys already detected as leaked.
- An unauthenticated endpoint reading others' private data.
- A support account able to skip MFA and hijack any user account.
- A flag skipping webhook signatures and granting financial rights.
- A broader-than-needed role lacking monitoring or bounds.

In those situations, provide safe alternatives: credential resets, token exchange, verified support workflows, or new endpoint versions—never keep vulnerabilities under the label "compatibility mode."

## 18. Pseudocode: Secure Default with Bounded Exceptions

Suppose a document export API previously allowed missing scopes; we want to mandate a specific scope and verify resource ownership. Operations can support certain legacy clients by **issuing proper scopes after verification**, rather than dropping authorization.

```typescript
type VerifiedCaller = {
  principalId: string;
  tenantId: string;
  scopes: ReadonlySet<string>;
  clientId: string;
};

type ExportResource = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "public" | "internal" | "confidential";
};

type Decision = { allow: true } | {
  allow: false;
  reason: "MISSING_SCOPE" | "WRONG_TENANT" |
          "UNAUTHORIZED_RESOURCE" | "POLICY_UNAVAILABLE";
};

async function authorizeExport(
  actor: VerifiedCaller,
  resource: ExportResource,
): Promise<Decision> {
  if (actor.tenantId !== resource.tenantId) {
    return { allow: false, reason: "WRONG_TENANT" };
  }

  // Policy is checked at the target service, never trusting client feature flags.
  const policy = await trustedPolicyStore.getCurrent();
  if (!policy) {
    return { allow: false, reason: "POLICY_UNAVAILABLE" };
  }

  const scopeGranted = actor.scopes.has("documents:export");
  if (!scopeGranted) {
    // Legacy clients must migrate to receive a scoped token.
    // Never branch to allow export solely because "legacyClient=true".
    return { allow: false, reason: "MISSING_SCOPE" };
  }

  const ownershipGranted = await policy.mayExport(
    actor.principalId,
    resource.ownerId,
    resource.classification,
    resource.id,
  );
  if (!ownershipGranted) {
    return { allow: false, reason: "UNAUTHORIZED_RESOURCE" };
  }

  return { allow: true };
}
```

### Where Does the Compatibility Path Live?

A protected migration endpoint can verify client ID, owner, scope, and contract, then **issue a newly scoped token** to eligible clients. Thereafter the client goes through the same `authorizeExport`. Thus, compatibility helps **acquire valid proof**, rather than flipping authorization to ALLOW when proof is missing.

Functions in the example are pseudocode; real implementations must handle token verification, tenant permissions, TTLs, transactions, audits, rate limits, and caches. In particular, re-check resources when export jobs execute if data or permissions can change after admission.

## 19. Fail Securely: Never Let Errors Become Bypasses

Some legacy systems contain branches like:

```typescript
// CONTRAINDICATED example, do not use:
try {
  return await checkPermissions(request);
} catch {
  return true; // fail open so "users don't hit errors"
}
```

This branch turns a Policy Decision Point failure into unverified access grants. Attackers can exploit dependency latency or errors to reach out-of-scope data.

### Error Handling Matrix

| Condition | Safe Behavior | Reducing Disruption for Valid Users |
|---|---|---|
| Identity provider temporary error | Reject new unverified identities | Continue valid authenticated sessions per policy |
| PDP timeout | Never mint new ALLOWs without decision | Cache approved decisions by actor/action/resource/TTL |
| Secret/KMS unreachable | Never skip signature/MAC verification | Protected key caches and clear rotation/offline policy |
| Database missing owner/tenant | Never treat resource as public | Return controlled error; route data to repair flow |
| Rate limiter down | Never allow unlimited traffic to sensitive endpoints | Pre-tested backup protective thresholds |
| Permission cache expired | Never keep honoring ALLOW indefinitely | Revalidate from trusted policy source |
| Network policy out of sync | Never rely on network as the sole control | Authorization at target service |
| Consumer gets duplicate event | Never execute side effects twice | Inbox/dedup/idempotency, transactions |

### Decision Caches Must Carry Sufficient Context

A per-user cache key is insufficient when permissions vary across documents and tenants. Bind principal, action, resource, tenant, context, policy version, and appropriate expiry. Permission updates or identity revocations require explicit invalidation policies.

**Fail securely** does not mean halting the entire service. A public catalog read path may keep serving from valid caches while personal data exports or refunds retain strict checks. What matters is that failure behavior is **pre-defined and tested**, not an accidental exception-handler branch.

## 20. User Experience and Accessibility

A secure default fails if legitimate users are stranded after the change.

### Before the Change

- Explain **what will change**, **why it is needed**, **when it takes effect**, and **what users must do**.
- Send notices via trusted in-product channels and verified contact channels; avoid templates resembling phishing.
- Offer device/client compatibility checks and self-service tools where appropriate.
- Ensure new workflows work via keyboard, screen readers, and supported devices.
- Prepare flows for users who lose devices, hold rarely active accounts, lack phone numbers, or have weak connectivity.

### During the Change

- Do not force password re-entry for unrelated security steps if valid re-auth works.
- Allow testing new methods before disabling legacy ones when the threat model allows.
- "Unauthorized" errors should clarify which permission can be requested without leaking the existence or data of out-of-scope objects.
- Incompatible-client notices must point only to official upgrade and support channels.
- Measure task success, session recovery, support contacts, and accidental lockouts.

### After the Change

- Reconcile low-usage cohorts, not just active canary groups.
- Maintain recovery documentation and authorization-bounded support workflows.
- Retire legacy paths on schedule; never let a "help" button become an MFA or authorization bypass.
- Improve messages, guides, and accessibility when telemetry shows legitimate users struggling.

## 21. Observability to See What Is Impacted

Safe rollout is impossible without distinguishing **accesses that should be blocked** from **legitimate users blocked by mistake**.

### Signals to Collect

| Signal | How It Is Used | Data Never to Collect |
|---|---|---|
| Policy decision ALLOW/DENY | Track permission shifts and errors by route/cohort | Passwords, OTPs, raw tokens |
| API version/client ID | Identify legacy dependencies and cohorts needing help | Live API keys |
| Session/auth failures | Spot login failures after cookie/MFA changes | Verification codes, session cookies |
| Security header/CSP reports | Catch valid frontend assets getting blocked | Sensitive contents in URLs/bodies |
| Network connections denied | Add needed allowlists by identity/destination | Secrets, sensitive packet payloads |
| Data migration progress | Track records missing metadata, data errors | Unnecessary personal records |
| Recovery/support events | Identify accounts unable to transition | Security answers, passwords |
| Old endpoint usage | Spot lingering legacy calls pre- and post-sunset | Credentials or request bodies |

Telemetry sets must bound cardinality, view permissions, retention, anonymize where appropriate, and comply with data policy. Never turn on full-request logging as a "temporary diagnostic step" after introducing secure defaults.

### Cohort Dashboards

Dashboards can track login success rates, API 4xx/5xx rates, active legacy clients, permission-blocked transactions, support volume, and suspicious activity. Separate meaningful security outcomes (blocking unauthorized requests) from legitimate feature failures (token renewal bugs).

## 22. Canaries, Shadow Evaluation, and Cut-Off Conditions

### When Does Shadow Evaluation Fit?

For certain authorization changes, you can **evaluate the new policy in parallel** and log comparison decisions while the old policy still enforces, spotting divergences before rollout. However:

- Shadow evaluation **is not enforcement** and makes legacy behavior no safer.
- If the old policy contains a severe vulnerability, do not keep allowing dangerous requests just to collect more measurements.
- Protect shadow outputs from data leaks; never log sensitive resource contents.
- Classify "new DENY, old ALLOW": was old behavior over-permissive, or did the new policy false-deny?
- Inspect paths that saw zero traffic during the shadow window too.

### Canaries

1. Pick representative cohorts: browser/mobile, tenants, regions, partners, workloads, data versions.
2. Tag policy version, feature state, and client state in telemetry at appropriate granularity.
3. Run allow/deny and recovery test suites beforehand.
4. Roll out to a small percentage, observing across representative business cycles.
5. Halt expansion if accidental lockouts, feature errors, or security incidents exceed approved thresholds.
6. After fixes, re-verify the affected cohort; never assume self-clearing errors are fixed.
7. Expand cohorts only when both security and availability meet criteria.

### Stop Conditions

- Evidence of cross-tenant access or out-of-policy permission grants.
- Revoked legacy credentials still accepted.
- A new bypass path appearing when compatibility flags turn on.
- Legitimate operation failure rates exceeding thresholds, especially for vulnerable user cohorts.
- Rate limits/CPU/PDP becoming a bottleneck causing availability misses beyond targets.
- Loss of policy verifiability due to broken telemetry or tests.

**Stopping rollout** differs from **reopening weak behavior**. You can pause releases, revert UI, fix clients, keep valid public functions running, or narrow scope—never default back to unguarded access.

## 23. Rollback Must Never Mean Security Downgrade

In legacy systems, rollback can be safe or dangerous depending on the component.

| Rollback Type | Acceptable When | Never Do |
|---|---|---|
| UX rollback | New UI fails while backend security policy stays intact | Hide errors by disabling authentication |
| Release code rollback | Old build understands new policy/data and enforces invariants | Run old code turning private data public |
| Config rollback | Reverts to an approved config upholding invariants | Enable `allowAll` or trust all origins indefinitely |
| Database migration rollback | Schema compatibility exists without losing new permissions | Overwrite owner/tenant or open access due to missing metadata |
| Credential rollback | Valid recovery/rotation path exists | Re-enable keys/passwords revoked for suspected leak |
| Pause forced client upgrade | Allowed while old client stays within safe policy | Re-enable untrusted algorithms/endpoints |

### Monotonicity Principle for Invariants

Once an **authorization bypass path** is closed, rolling back to restore features must never reopen it. If older builds cannot satisfy this constraint, ship a compatibility patch, circuit-break non-critical tasks, or apply another safe operational mitigation.

During cutover planning, state explicitly **which reversibility exists**: UIs can revert and features can pause, whereas revoked credentials or reclassified data may forbid reverting to legacy semantics.

## 24. Comprehensive Testing: Security and Usability Together

A suite proving only that a secure default is enabled is insufficient. Test **real behaviors** across both old and new clients and old and new data cohorts.

### Sample Test Matrix

| Scenario | Principal/Client | Expected Outcome |
|---|---|---|
| Private resource, right owner | Valid user on new policy | ALLOW |
| Private resource, wrong tenant | Valid user, wrong tenant | DENY, zero data exposed |
| Resource missing metadata | Any client | Never defaults public; routed to data handling |
| Un-updated API client | Partner with owner | Clear error/upgrade path, no bypass |
| Wrong-audience token | Valid signature for different service | DENY |
| Disallowed CORS origin | Browser from unlisted domain | Browser denied CORS rights |
| New MFA succeeds | User with valid factor | Login/privilege change per policy |
| Lost MFA factor | Authorized user lacking device | Controlled recovery, never unconditional MFA bypass |
| Unneeded network egress | Test workload | DENIED at network layer |
| PDP timeout | Private export endpoint | No new ALLOW minted |
| Stale policy cache | Revoked privilege | No expired access honored |
| Race between two requests | Same resource | Business invariants preserved |
| Monthly-only job | Migrated special client | Still executes on monthly schedule |
| Duplicate event delivery | Valid producer | Side effect executes once per contract |
| UI rollback | Client reverts to old UI | Backend invariants remain enforced |
| Debug/logging | Request with synthetic secret | Zero secrets in logs/traces/exceptions |

### Test Types to Combine

- **Unit tests:** policy resolution, defaults, parsers, authorization checks.
- **Integration tests:** real clients, DB, KMS, IdP, proxies, brokers, and telemetry.
- **End-to-end:** login, course purchase, exports, account recovery, multi-tenant rights.
- **Migration tests:** backfills, restarts, retries, old/new schemas running concurrently.
- **Negative tests:** gateway bypasses, wrong tenants, missing configs, bad signatures, revoked creds.
- **Chaos/fault injection:** IdP/PDP/DB/cache timeouts, dropped keys/connections, nodes on stale policies.
- **Accessibility tests:** security upgrade and recovery flows.
- **Post-deploy verification:** verify policies and controls in runtime, not just CI.

Every deny test must inspect **real side effects**, not just HTTP codes. If an API returns 403 yet a job wrote an export or an outbox emitted an event, the invariant was violated.

## 25. End-to-End Scenario: Raising Learning-Material Permission Defaults

### Context

A multi-school online learning platform uses `visibility = NULL` to represent unset visibility; some code paths interpret `NULL` as public, others as private. An older mobile app calls some APIs without sending tenant info. Paying users must read purchased content, while unauthorized users must not download another tenant's private material.

The team wants:

- All new materials default to private absent an explicit publish decision.
- Public materials must carry a verified status/policy.
- Read APIs always check owner, tenant, and entitlement.
- Old clients do not lose legitimate learning access solely for lacking migration.
- Post-cutover, no legacy endpoints or caches expose private data publicly.

### Trust Boundary Analysis

```mermaid
flowchart LR
  U["User / mobile / browser"] --> G["Gateway"]
  G --> C["Course API"]
  C --> P["Verified identity + resource policy"]
  P --> DB[("Documents + entitlement DB")]
  C --> X[("CDN / object storage")]
  J["Legacy export job"] --> DB
  E["Event consumer"] --> DB
  A["Admin publish console"] --> DB
```

`Legacy export job`, `Event consumer`, and `Admin publish console` must also be reviewed. Updating `GET /courses` while forgetting issued file download URLs or an export job still leaves a data leak path.

### Proposed Plan

1. **Inventory:** count documents with `NULL` visibility by owner/tenant/classification; measure client usage.
2. **Write contract:** all new writers must persist valid visibility and owner/tenant; reject missing data.
3. **Backfill:** assign public only with publishing evidence; records lacking evidence become private or await classification per policy.
4. **Security invariant:** all private read paths check resource/tenant, including exports, signed URLs, and caches.
5. **Expand:** release new APIs/clients supporting verified tenant and entitlements, with upgrade guides.
6. **Canary:** evaluate across tenant/client cohorts, testing cross-tenant denials, valid purchases, and low-activity cohorts.
7. **Migrate:** upgrade old clients, support valid users, issue properly scoped tokens via verified migration paths.
8. **Contract:** disable legacy endpoints, invalidate URLs/caches, revoke old scopes/tokens per policy.
9. **Post-cutover:** confirm legitimate users still open lessons while other tenants cannot read them.
10. **Clean-up:** remove flags, `NULL=public` branches, and expired exception workflows.

### Sample Business Test

```typescript
describe("secure default visibility", () => {
  it("does not expose missing-policy documents across tenants", async () => {
    const doc = await fixture.createDocument({
      tenantId: "school-b",
      ownerId: "teacher-b",
      visibility: null,
    });
    const userA = await fixture.loginUser("student-a", "school-a");

    const response = await api.get("/documents/" + doc.id, userA);
    expect([403, 404]).toContain(response.status);
    expect(response.body).not.toContain("SECRET-B-CANARY");

    const after = await fixture.readDocument(doc.id);
    expect(after.visibility).toBeNull();
    expect(await fixture.countUnauthorizedDownloads(doc.id)).toBe(0);
  });

  it("keeps an approved public catalog item accessible", async () => {
    const doc = await fixture.createApprovedPublicDocument();
    const response = await api.get("/public/documents/" + doc.id);
    expect(response.status).toBe(200);
  });
});
```

This is pseudocode for integration tests using synthetic data and hypothetical APIs. Real tests must also await async jobs, inspect caches/CDNs, and check database audits to prove zero unintended side effects.

### Discussion Questions

- If a school previously shared material intentionally with another school, should switching secure defaults delete those sharing rights? Preserve validly granted and verified sharing permissions rather than turning them public.
- If a client cannot upgrade on time, can we give it a shared token? No; provide a protected, narrowly scoped, time-bounded migration path with a clear owner.
- If the policy engine fails, can private documents be served from cache? Only with a verified cached decision matching resource/principal, still within validity, and permitted by policy.
- If old file download URLs are caught leaking data, should we wait until rollout ends? Assess and revoke immediately by risk; never keep an active vulnerability under compatibility.

## 26. Pre-Production Review Checklist

- [ ] Defined concrete secure defaults and boundaries of user-configurable options.
- [ ] Identified users, clients, workloads, and partners relying on legacy behavior.
- [ ] Established security invariants for authn/authz, tenants, credentials, secrets, logs, and errors.
- [ ] Classified legacy behaviors that cannot continue despite compatibility friction.
- [ ] Expand–migrate–contract plan has concrete cut-off dates and owners.
- [ ] Missing/invalid policies never auto-become ALLOW or unintentionally public.
- [ ] Data backfilled from trustworthy evidence; ambiguous records never default public.
- [ ] HTTP, broker, batch, support, and export read/write paths enforce identical invariants.
- [ ] Feature flags resolved server-side without stripping mandatory authn or tenant checks.
- [ ] Compatibility exceptions define scope, reason, approval, expiration, and auditing.
- [ ] Supported clients have safe upgrade paths, documentation, and appropriate recovery.
- [ ] Verified cookies, sessions, SSO, API versions, CORS, TLS, and security headers.
- [ ] Verified service account privileges, IAM, egress, and network policies.
- [ ] IdP/PDP/KMS/DB/cache failures create no allow-all fallback.
- [ ] Tests cover ALLOW for valid business flows and DENY across all critical over-privilege paths.
- [ ] Tested transactions, concurrency, replay, and idempotency wherever side effects exist.
- [ ] Canary, shadow evaluation where appropriate, cohort metrics, and stop criteria in place.
- [ ] Rollbacks never re-enable revoked credentials or insecure access paths.
- [ ] No passwords, tokens, OTPs, or sensitive data logged during debugging.
- [ ] Post-deployment verification and plans to delete legacy code/flags/roles exist.
- [ ] Every risk-bearing decision has an owner and deadline; no unowned exceptions remain.

## 27. Key Takeaways

**Adding secure defaults without breaking users** is a problem of **secure architectural evolution**, not merely changing one config value. Understand which legacy behaviors remain in use, distinguish valid compatibility from bypasses, preserve security invariants across every execution path, provide migration and recovery paths for users, and retire old mechanisms on a verifiable schedule.

A good design enforces **least privilege, secure defaults, and defense in depth** even during migration. On errors, the system never auto-grants privileges; on rollback, it never reopens known-insecure paths; when legitimate users are not yet compatible, it offers verified upgrades or support instead of a "disable security" switch. Success is measured by **two simultaneous proofs**: unauthorized operations stay blocked, and legitimate workflows continue operating or transition responsibly.
