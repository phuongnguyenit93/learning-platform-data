# Deny by Default

## 1. Where must an unpermitted request stop?

A document management system has APIs for reading, editing, and exporting documents. The development team defined who can read and who can edit. A few months later, a data-export API is added without a corresponding authorization policy. Logged-in users call this new API.

If the system allows access because it finds no prohibition rule, the new feature becomes an unintended access path. If the system requires a valid allow rule before executing, the request is blocked until export permissions are explicitly designed.

**Deny by default** is the principle of denying access by default: within the scope of protected resources, a request is executed only when a valid allow basis exists, applying to the exact subject, action, resource, and current conditions.

The absence of a matching allow permission does not mean permitted. Logging in successfully also does not grant permission for every resource.

OWASP recommends denying by default and configuring this behavior explicitly rather than relying entirely on library defaults. It is part of authorization design, not merely a checkbox in a settings screen. [OWASP Authorization Cheat Sheet — Deny by Default](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html#deny-by-default).

Within IAM, this principle applies to users, administrative accounts, and workload identities. A service authenticated by certificate or access token must still be authorized for the specific operation it requests.

## 2. How does deny by default relate to other principles?

| Concept | Core question | Example in document system |
| --- | --- | --- |
| Authentication | Who is the subject and is the identity proof valid? | Valid token representing user An |
| Authorization | May the subject do this to this resource? | Can An edit document D-42 or only read it? |
| Deny by default | When no allow permission is established, what does the system do? | No rule for `document:export` means block export |
| Least privilege | How broad should granted permissions be? | Grant read only for documents of the needed department |
| Fail closed | When the control mechanism fails, does the system open access? | Cannot reach policy service means do not execute protected operation |
| Explicit deny | What case does a specific prohibition rule handle? | Suspended accounts cannot edit documents |

Least privilege guides the scope of granted permissions. Deny by default determines the outcome for cases not granted permissions. A system with deny by default can still violate least privilege if allow rules are overly broad, such as granting `document:*` to every employee.

Fail closed covers behavior when controls encounter errors. A system might deny by default when no rule matches, yet open access when the policy service times out. Then only the happy path obeys deny by default; the error path breaks the protection boundary.

Explicit deny is a specific prohibition rule, whereas default deny is the outcome when no allow basis exists. These two concepts must be kept distinct when reading logs and designing algorithms that combine multiple policies.

## 3. Decision model: subject, action, resource, context

An authorization request can be represented by the tuple:

```text
authorize(subject, action, resource, context)
```

Where:

- `subject`: verified identity and relevant attributes, such as tenant, account state, and granted permissions.
- `action`: specific business action, such as `document:read`, `document:update`, `document:export`.
- `resource`: target resource and system-managed attributes, such as owning tenant, owner, and document state.
- `context`: necessary evaluation conditions, such as timestamp, authentication level, or session details if required by policy.

In this lesson's example, a request executes when it simultaneously satisfies:

```text
Valid identity
AND mandatory constraints all satisfied
AND a matching allow rule exists
AND no overriding deny decision applies under the chosen policy model
AND the evaluation result can be trusted at execution time
```

This is a design model for the example, not a single policy-combining algorithm used by every IAM product. Each system must define its evaluation order and conflict resolution explicitly.

### 3.1. Do not turn client data into authority proof

Suppose a request sends:

```json
{
  "documentId": "D-42",
  "tenantId": "T-A",
  "ownerId": "an",
  "isAdmin": true
}
```

The client may be selecting a document, but cannot prove it is the document owner or an administrator. The server must obtain identity from verified authentication; tenant, owner, and resource state must come from authoritative sources.

If an application lets users pick the tenant to work in, the server must still verify the user has a valid relationship with that tenant. An `X-Tenant-Id` header by itself is merely request input.

Without a trustworthy tenant, do not infer access to all tenants. Failure to load a permission list must not be treated as an unrestricted list.

### 3.2. Distinguishing evaluation outcomes

A useful instructional model has four states:

| Result | Meaning | Behavior at enforcement point |
| --- | --- | --- |
| `PERMIT` | Appropriate permission established | May proceed within the exact evaluated scope |
| `DENY` | Condition or rule prohibits | Block operation |
| `NOT_APPLICABLE` | No rule applies to grant access | Block operation by default |
| `INDETERMINATE` | Missing data or cannot evaluate reliably | Block operation and distinguish operational error |

Not every policy engine uses these four names. What must hold is the contract between decision point and enforcement point: only a valid permit outcome opens the path to execute the operation.

```text
Execute protected operation only when decision == PERMIT
```

A condition like `decision != DENY` can accidentally let `NOT_APPLICABLE`, `INDETERMINATE`, or `null` pass through. Keeping rejection reasons distinct remains important: lacking permissions and infrastructure failures both block the operation, yet require different responses, alerts, and remediation.

## 4. Policy example for a multi-tenant application

Suppose a document application has the following permissions:

- `document:read:own`: read one's own documents within the verified tenant.
- `document:read:tenant`: read documents within the verified tenant.
- `document:update:own`: edit one's own draft documents within that tenant.

Every request must pass the active-account constraint and subject tenant matching resource tenant. This lesson has not granted delete or export permissions.

| Subject and resource | Action | Outcome | Basis |
| --- | --- | --- | --- |
| An has `read:own`, owns D-42 in T-A | Read D-42 | Allow | Matches own-document read rule |
| Binh has `read:own`, does not own D-42 in T-A | Read D-42 | Deny | No permission to read others' documents |
| Chi has `read:tenant`, belongs to T-A | Read An's D-42 in T-A | Allow | Tenant-wide read permission applies |
| Chi has `read:tenant`, belongs to T-A | Read D-99 in T-B | Deny | Violates tenant boundary |
| An has `update:own`, owns draft D-42 | Edit D-42 | Allow | Matches owner, permission, and state |
| An has `update:own`, owns approved D-42 | Edit D-42 | Deny | Draft-edit rule does not apply |
| An holds all three permissions above | Export document | Deny | No rule exists yet for `document:export` |
| An is suspended | Read own document | Deny | Active-account constraint fails |
| Cannot determine resource tenant | Read document | Do not execute | Missing attribute required to decide |

Read permission does not implicitly include edit or export. A management job title also does not imply cross-tenant access unless the system has an explicit, strictly enforced policy permitting it.

When cross-tenant support functionality is needed, design a dedicated permission with usage conditions, tenant scope, duration, and audit trails. Never place an `isAdmin -> true` branch ahead of all system constraints.

## 5. Place enforcement gates before operation effects

Two components are commonly separated in responsibility:

- **Policy Decision Point — PDP**: evaluates policies and produces a decision.
- **Policy Enforcement Point — PEP**: blocks or allows continuation at the execution boundary.

A PDP returning `DENY` has no effect if the PEP still calls the data-export function. A PEP checking properly is also insufficient if another call path bypasses it.

```mermaid
flowchart TD
    A[Receive request] --> B[Verify identity or public policy]
    B --> C[Fetch attributes from authoritative sources]
    C --> D[Evaluate policy for exact action and resource]
    D --> E{Valid PERMIT decision?}
    E -->|Yes| F[Execute within checked scope]
    E -->|No| G[Stop before returning data or causing effects]
    F --> H[Record appropriate trace]
    G --> H
```

In the diagram, reading minimal metadata for evaluation can happen before the decision. That does not permit returning document content, sending emails, issuing download URLs, or persisting business changes before permission exists.

A dangerous ordering is:

```text
1. Generate export file containing sensitive data.
2. Upload file to an accessible bucket.
3. Check whether caller has export permission.
4. Return error if unauthorized.
```

Returning an error at the final step does not un-expose leaked data. The proper order establishes authorization before creating or publishing sensitive output. For long-running jobs, also define when permissions are re-checked and check download permissions for the output.

## 6. Java example: open permissions only on explicit branches

The example below uses Java 17 syntax, framework-independent. It illustrates the document read/edit policy from the prior section; it does not implement token verification, HTTP, database, caching, or auditing.

`Subject` must be built from verified identity. `Document` must be metadata fetched by the server from an authoritative source. In real applications, `Subject`'s permission set should be an immutable snapshot, such as copied via `Set.copyOf` after validating data.

```java
import java.util.Set;

public final class DenyByDefaultDemo {
    enum Decision {
        PERMIT, DENY, NOT_APPLICABLE, INDETERMINATE
    }

    enum State {
        DRAFT, APPROVED
    }

    record Subject(
            String id,
            String tenantId,
            boolean active,
            Set<String> permissions) {
    }

    record Document(
            String id,
            String tenantId,
            String ownerId,
            State state) {
    }

    private static boolean missing(String value) {
        return value == null || value.isBlank();
    }

    static Decision evaluate(Subject subject,
                             String action,
                             Document document) {
        if (subject == null || document == null || missing(action)) {
            return Decision.INDETERMINATE;
        }

        if (missing(subject.id())
                || missing(subject.tenantId())
                || subject.permissions() == null
                || missing(document.id())
                || missing(document.tenantId())
                || missing(document.ownerId())
                || document.state() == null) {
            return Decision.INDETERMINATE;
        }

        // Mandatory constraints precede allow rules.
        if (!subject.active()) {
            return Decision.DENY;
        }
        if (!subject.tenantId().equals(document.tenantId())) {
            return Decision.DENY;
        }

        boolean owner = subject.id().equals(document.ownerId());
        Set<String> permissions = subject.permissions();

        return switch (action) {
            case "document:read" -> {
                boolean canReadTenant =
                        permissions.contains("document:read:tenant");
                boolean canReadOwn = owner
                        && permissions.contains("document:read:own");
                yield canReadTenant || canReadOwn
                        ? Decision.PERMIT : Decision.DENY;
            }
            case "document:update" -> {
                boolean canUpdate = owner
                        && document.state() == State.DRAFT
                        && permissions.contains("document:update:own");
                yield canUpdate ? Decision.PERMIT : Decision.DENY;
            }
            default -> Decision.NOT_APPLICABLE;
        };
    }

    static void requirePermit(Decision decision) {
        if (decision != Decision.PERMIT) {
            throw new SecurityException(
                    "Protected operation is not permitted");
        }
    }

    public static void main(String[] args) {
        Subject an = new Subject(
                "an", "T-A", true,
                Set.of("document:read:own", "document:update:own"));

        Document ownDraft = new Document(
                "D-42", "T-A", "an", State.DRAFT);
        Document otherTenant = new Document(
                "D-99", "T-B", "an", State.DRAFT);

        System.out.println(evaluate(an, "document:read", ownDraft));
        System.out.println(evaluate(an, "document:export", ownDraft));
        System.out.println(evaluate(an, "document:read", otherTenant));
        System.out.println(evaluate(an, "document:read", null));

        requirePermit(evaluate(an, "document:update", ownDraft));
        System.out.println("Authorized update may now begin");
    }
}
```

Expected output:

```text
PERMIT
NOT_APPLICABLE
DENY
INDETERMINATE
Authorized update may now begin
```

There are three details to observe. The `default` branch does not grant permission for new actions. Tenant constraints are checked before `PERMIT` branches. `requirePermit` blocks every value other than `PERMIT`, including `null`.

In the example, `SecurityException` merely represents halting execution. An HTTP application should have a layer mapping decisions and errors to appropriate responses; do not assume all such exceptions must return the same status code.

### 6.1. Variants that easily open unintended access

```java
// Dangerous: unknown actions are permitted by default.
return switch (action) {
    case "document:delete" -> hasDeletePermission;
    default -> true;
};
```

The snippet above controls only delete actions. A new action such as `document:export-all` is permitted immediately upon appearing.

```java
// Dangerous: indeterminate results can also pass through.
if (decision != Decision.DENY) {
    performProtectedOperation();
}
```

The condition matching the example's contract checks strictly for `PERMIT` before calling the operation. If a policy returns obligations such as field masking or row limits, the PEP must also enforce those obligations; an allow flag must not drop accompanying constraints.

## 7. Default deny must exist on every access surface

### 7.1. Routes and HTTP methods

A blocklist or list of protected URLs can miss new endpoints. Instead, design a route classifier with explicitly declared public routes, protected routes with policies, and everything else blocked.

```text
GET   /public/help                 -> public policy
GET   /documents/{id}              -> document:read on target document
PATCH /documents/{id}              -> document:update on target document
POST  /documents/{id}/export       -> no policy yet: do not execute
All other routes                   -> must not open access implicitly
```

This is a policy-description example, not configuration to copy directly into a framework. Non-existent routes can still return `404`; the security meaning is that they must not fall into a sensitive handler that defaults to allow.

Route rules must consider HTTP methods as well. Permission for `GET /documents/{id}` does not automatically apply to `PATCH`, `DELETE`, or a bulk API. Broad wildcards like `/api/** -> authenticated` can establish login requirements yet are insufficient to decide business permissions.

Public resources are intentionally allowed cases. A public help page need not force login. However, opening `/public/help` must not allow every path sharing a similar prefix to access internal data.

### 7.2. Specific resources and list results

Permission to call an endpoint does not replace per-object permissions. If An calls `/documents/D-99`, the server must verify D-99 actually lies within An's permitted scope. Hard-to-guess IDs only reduce resource discovery; they do not grant permission to someone who knows the ID.

For list APIs, authorization scope must also enter the query. Counting total records, summing amounts, or generating statistics across the whole tenant before filtering returned rows can still leak information through aggregate numbers.

For instance, if policy lets An read only her own documents in T-A, the query must apply both tenant and owner conditions before pagination or totaling. If An has tenant-wide read permission, the owner condition can be relaxed per that exact rule; the tenant condition remains in this model.

### 7.3. Files, download URLs, and cached data

An API with sound permission checks can still expose documents if the storage bucket allows public access. Direct download paths, previews, thumbnails, attachments, and export outputs all belong in the access-control design.

For pre-signed URLs, issuing the URL must rely on valid permissions and restrict resource, operation, and expiration. Anyone holding the URL can use it per the bearer semantics implemented by the storage service. Revoking permissions in the application does not necessarily invalidate already-issued URLs immediately; account for this limitation when choosing lifetimes or server-proxied downloads.

Response caches must also isolate objects and permission scopes properly. A document authorized for An must not become a shared cached response served to Binh merely because both requests share the same path.

### 7.4. Background jobs and workload identities

An export request may pass through HTTP, a queue, a background worker, and a storage store. Explicitly identify which identity acts at each leg and who is allowed to retrieve results.

If the worker uses a technical account with read access to the entire database, that technical privilege does not prove the export requester may read all data. The job must carry a sufficiently trustworthy delegation context, or the worker must re-query permitted scope from an authoritative source.

For long-running jobs, the design must state whether permissions are fixed at intake or re-evaluated at execution. Sensitive tasks may need re-checks when starting execution and when releasing output. Never let this choice depend accidentally on queue wait time.

## 8. Policy errors, caches, and fail-open risks

### 8.1. Timeouts are not allow decisions

Consider this pseudocode:

```text
try:
    decision = policyService.evaluate(request)
catch Timeout:
    decision = PERMIT
```

When the policy service fails, the system shifts from authorization to broad allowance. The error-handling path itself opened access.

For protected operations, proper handling halts execution when no trustworthy decision exists, preserves the error reason, and returns an appropriate service response. A circuit breaker helps avoid repeatedly calling a failing dependency; it does not create new access rights.

Not every component must block on a remote policy service. A system can use downloaded policies for local evaluation. What must be controlled is whether the policy is authenticated, still valid, has complete data, and meets permission-revocation requirements.

### 8.2. Permit caches must be clearly scoped

Suppose the system caches `An may read D-42`. If the cache key contains only `subjectId`, a request to read D-99 could mistakenly use D-42's result.

Depending on policy, cache keys and validity conditions may need to bind:

- Effective subject and tenant.
- Evaluated action and resource or resource scope.
- Policy version, permission version, or relevant attributes.
- Context affecting the decision, such as step-up authentication requirements.
- Expiration and invalidation mechanisms when permissions or resources change.

Short TTLs still create a window where stale rights remain active. If business rules require immediate revocation, a mechanism beyond TTL alone is required.

An expired cache entry is not a valid permit under a contract requiring fresh data. Continuing to use that entry when a dependency fails is a choice that extends stale permissions and must be explicitly designed; do not treat it as full deny by default.

### 8.3. Missing data is not a neutral value

The following conversions can silently open permissions:

```text
Missing tenantId      -> omit tenant filter from query.
Failed to load grants -> treat as unrestricted special account.
Unknown action        -> treat as document:read.
Missing ownerId       -> every member is an owner.
Missing policy        -> use a generic allow policy.
```

Define which data is mandatory for each decision. When mandatory data is missing, halt the operation and log the reason; never substitute a value that escalates permissions.

### 8.4. Checked accurately, then executed against changed data

An is allowed to edit D-42 while it is a draft. After the permission check, another transaction approves the document. If the edit proceeds without checking for changes, permission was checked for a different state than the state being updated.

This is the time-of-check to time-of-use gap. Depending on the storage model, use transactions, appropriate locks, or conditional updates checking tenant, owner, state, and record version. If conditions no longer hold, the operation must fail or be re-evaluated.

Default deny does not automatically solve concurrency. An allow decision is meaningful only while the actual operation remains within the permitted conditions.

## 9. Default deny and multi-policy combining algorithms

Suppose one policy grants tenant read, one policy forbids suspended accounts, and one grants operational support access. Define how multiple applicable policies combine.

One model may require all mandatory constraints to pass, followed by at least one matching allow rule. Another model uses deny-overrides or ordered evaluation. Never infer combining behavior solely from the label “default deny.”

In particular, deny by default does not automatically mean explicit deny always beats allow in every IAM technology. Read the evaluation contract of the chosen product and test that exact configuration.

With Open Policy Agent, Rego supports declaring `default allow := false`; when no rule of that name defines a value, the default is used. This is a concrete mechanism to express a deny baseline. It does not by itself handle remote service failures or adapter bugs outside OPA. [OPA Policy Language — Default Keyword](https://www.openpolicyagent.org/docs/policy-language/#default-keyword).

Accordingly, a complete design must verify both sides: the policy has the right default, and the integrating application accepts only valid permit outcomes. For example, a JSON response missing the `allow` field must not default to `true` in a deserializer.

## 10. Caller responses and operational traces

### 10.1. Blocking an operation does not mean always returning the same HTTP status

For HTTP APIs, distinguish situations per protocol semantics:

- `401`: lacks valid authentication credentials; response must include an appropriate `WWW-Authenticate` challenge.
- `403`: server understood the request yet refuses to fulfill it.
- `404`: may be used when the server intentionally hides the existence of a forbidden resource.

These semantics are described in [RFC 9110, Sections 15.5.2–15.5.5](https://www.rfc-editor.org/rfc/rfc9110.html#name-401-unauthorized).

When a temporary authorization dependency outage prevents handling the request, the application can design a `503` response matching service unavailability. Distinguish this failure from an established lack-of-permission decision. [RFC 9110 — 503 Service Unavailable](https://www.rfc-editor.org/rfc/rfc9110.html#name-503-service-unavailable).

Error responses must not leak document contents or unnecessary internal details. If `404` is chosen to hide resources, check list endpoints, statistics, error messages, and related access paths as well; changing only one status code does not create consistent hiding.

### 10.2. Keep enough reasoning for investigation

A decision record might take the form:

```json
{
  "event": "authorization_decision",
  "requestId": "req-2058",
  "subjectId": "an",
  "tenantId": "T-A",
  "action": "document:export",
  "resourceId": "D-42",
  "decision": "NOT_APPLICABLE",
  "enforcement": "BLOCKED",
  "reasonCode": "NO_APPLICABLE_ALLOW",
  "policyVersion": "documents-v7"
}
```

This is an illustrative schema. Real systems must specify which fields may be logged according to data classification and log-read permissions. Do not log raw access tokens, passwords, or document contents in decision logs.

Two fluctuations worth monitoring are spikes in `NO_APPLICABLE_ALLOW` after adding features and spikes in `INDETERMINATE` from dependency errors. The first may indicate missing policy; the second may indicate operational issues. Never fix either by adding a rule allowing everyone.

## 11. Designing tests for default deny

Testing only that valid users can read documents does not prove default deny. Unauthorized cases and cases lacking sufficient basis to decide are essential.

| Test scenario | Outcome to observe |
| --- | --- |
| Owner with `read:own`, matching tenant | Reads the exact document |
| Another user with `read:own` only | Receives no document content |
| Has read permission but calls update action | Does not update data |
| Has read permission in T-A but accesses T-B | Reads no T-B data |
| Newly undeclared action | Blocked by default |
| New endpoint without policy | Does not open access automatically |
| Missing tenant or mandatory attribute | Protected operation does not execute |
| Policy service times out or returns malformed result | Sensitive handler does not run |
| Decision is `null` or indeterminate | Not treated as allow |
| Suspended account still holding old grants | Blocked by account constraint |
| Direct API call bypassing UI | Authorization outcome still enforced |
| Direct read of file or export output | No access path outside designed policy |
| Cache holds permit for another resource | Not reused out of scope |
| Resource changes state after check step | Does not execute update violating conditions |

Negative tests must observe side effects as well. An API returning an error yet still writing data, publishing messages, or creating sensitive files is a failure. For read operations, verify bodies, headers, and secondary download paths contain no out-of-scope data.

Verification can split into policy-function unit tests, integration tests through enforcement gates, and surface-coverage tests. Automatically enumerating routes to detect unclassified routes is helpful, though it only detects missing declarations; it does not prove authorization rules match business logic.

For bulk APIs, choose an explicit contract: reject the whole request if any item is invalid, or execute only permitted items and report per-item results per design. In both cases, an unauthorized item must produce no effect merely because it sits next to a valid item.

## 12. Adopting in an active production system

Migrating to deny by default may uncover previously undocumented access paths. Rollouts must help operators spot missing policies while maintaining protection goals.

A practical roadmap includes:

1. Inventory resources, actions, identities, and enforcement points, including internal APIs, background jobs, and file downloads.
2. Author allow cases matching business needs; define tenant, owner, and state constraints.
3. Choose policy combining, default outcome, and adapter error handling.
4. Add tests for permitted paths, denied paths, unruled paths, and dependency failures.
5. Deploy with observability, controlled blast radius, and accurate rollback plans.
6. Fix verified missing rules, then maintain reviews alongside account and feature lifecycles.

If using an audit-only mode logging projected decisions, that phase is not yet enforcing default deny. Protected resources must remain controlled by existing mechanisms; projected logs do not replace enforcement gates.

Do not fix outages with a `permit all` rule at the end of a rule list. If an operational exception is needed, make it a scoped allow permission with usage conditions and an expiration time. Emergency access also needs explicit policy rather than a path bypassing the entire authorization system.

## 13. Case study exercise

An invoicing application experiences three incidents:

1. Developers add `POST /invoices/bulk-export` requiring only that the caller is logged in.
2. When the permission service stops responding, the application uses `allow = true` to avoid disruption.
3. A user allowed to read invoice A receives a download URL that can access other invoices by changing the ID in the path.

Identify the required allow conditions, enforcement locations, and behavior when data is insufficient.

### Analysis hints

In the first incident, login establishes identity only. Bulk export requires a separate authorization action plus the scope of invoices the caller may export. If policy is not yet defined, the endpoint must not open access automatically. Checking read permission on a single invoice in the list also does not authorize exporting the remaining invoices.

In the second incident, a dependency error was turned into a new permission. The enforcement point must stop before reading or publishing export data, distinguish operational errors from lack of permission, and return an appropriate response. A still-valid local policy can be an architectural option if designed in advance; `allow = true` in a timeout branch is not a valid policy.

In the third incident, API controls do not cover the download path. Determine whether the URL is a server-proxied access path or a scoped delegated URL enforced by the storage service. Download rights must bind to the exact resource and granted conditions; never rely on the user knowing an initial ID.

In all three incidents, the design question to answer is: **where does the specific allow basis live, what scope does it cover, and what blocks the operation when that basis does not exist or is no longer trustworthy?**

## 14. References

- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny-by-default recommendations and key authorization design considerations.
- [Open Policy Agent — Policy Language, Default Keyword](https://www.openpolicyagent.org/docs/policy-language/#default-keyword): how to declare default values and the meaning of undefined outcomes in Rego.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): HTTP response semantics for authentication, access denial, or service unavailability.
