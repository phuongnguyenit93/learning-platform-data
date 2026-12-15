# Defense in depth for authorization

## 1. Objective and starting scenario

An invoicing application has three components: a web UI, an API gateway, and an invoice service. User Lan is logged in, belongs to organization A, and may view invoices assigned to her. In the UI, Lan sees view buttons only for those invoices.

Suppose Lan replaces the ID in the URL path from her own invoice to an invoice belonging to organization B. The gateway sees a valid access token and forwards the request. The service runs `findById(id)` and returns the full record. The system has login, tokens, a gateway, and role-aware UI controls, yet data leaks anyway.

The flaw is that the components do not jointly protect the exact action on the exact resource. A valid token is only one input to a decision. The UI is not a trust boundary. The gateway usually lacks full ownership and invoice-state facts.

Defense in depth for authorization means designing multiple control layers with distinct responsibilities so a failure at any single point does not immediately open the entire path to resources. These layers prevent unauthorized access, limit blast radius, or aid detection and revocation during incidents.

After this lesson, learners should be able to:

- Distinguish identity checks, ingress capability checks, object-level permissions, and data-layer boundaries.
- Choose where each rule is enforced while recognizing paths that could bypass that point.
- Combine RBAC, ABAC, or ReBAC across protection layers without ad-hoc policy duplication.
- Explain system behavior when facts are missing, policy engines fail, rights are revoked, or jobs run asynchronously.
- Design Java authorization checks and layer-by-layer verification cases.

Scenarios, permission tables, and code examples below are hypothetical learning designs; they do not describe out-of-the-box configurations of a specific product.

## 2. Permission models and defense depth solve different questions

RBAC models role-bound rights. ABAC models attribute-based decisions. ReBAC models relationship-based rights. Defense in depth describes how decisions and boundaries are arranged across the system, even under bugs or a compromised component.

A system using ABAC can still check permissions solely at a gateway while letting internal services read any record. Conversely, a simple RBAC system can achieve strong defense in depth when services verify actions, queries enforce tenant bounds, and application DB accounts hold least-privilege grants.

For the invoicing scenario, split the questions as follows:

| Question | Example facts | Where it can be evaluated |
|---|---|---|
| Who is calling? | Authenticated user and workload identities | Auth layer at the request-receiving boundary |
| May the caller use this feature? | Scope `invoice:read` | Gateway and API-receiving service |
| Which tenant does the user belong to? | System-confirmed membership | Service or permission-attribute source |
| May they view this specific invoice? | Invoice tenant, assignee, tenant-wide read permission | Business policy in the service |
| May this data field be returned? | Rights to view sensitive payment fields | Response builder or scoped column query |
| If the app has a bug, what can the DB account do? | Table, schema, and row privileges | Database and workload configuration |

Mandatory controls along an execution path typically combine conjunctively:

```text
permitted to execute action
    = valid identity
      AND permitted function
      AND resource within permitted scope
      AND business conditions satisfied
      AND required obligations applied
```

This formula describes the lesson’s hypothetical design. It does not assert every policy engine combines all rules solely with `AND`: within a policy, valid alternative grant paths can combine with `OR`, and conflict resolution must be defined explicitly. What must be avoided is letting a later layer override a mandatory denial from an earlier layer.

## 3. Placing layers around resources and trust boundaries

### 3.1. A typical access path

```mermaid
flowchart TD
    U[Client and untrusted request data] --> G[Gateway: authenticate and check functional access]
    G --> S[Service: verified caller identity and valid context]
    J[Internal job or consumer] --> S
    S --> P[Policy: subject, action, resource, context]
    P --> Q[Repository: query within permitted scope]
    Q --> D[Database: least-privilege account and RLS if suitable]
    D --> O[Response: permitted fields only]
    S -. decision events .-> A[Audit, detection, and revocation]
```

The diagram shows internal jobs also passing through the controlled service layer. If a job calls a broadly privileged repository directly, that branch bypasses policy even when every HTTP request is protected.

A trustworthy control layer needs three properties:

1. Access to sufficiently trustworthy facts to decide its share of responsibility.
2. Coverage of all paths needing protection, or mechanisms closing bypass routes.
3. Deterministic behavior when facts are missing, errors occur, or decisions are invalid.

### 3.2. Independence matters more than check count

Suppose gateway, controller, and service all trust the same client-sent `X-Role: ADMIN` header. That gives three string comparisons resting on one flawed assumption: trusting caller-declared authorization claims. All three layers fail together.

A stronger design has the gateway validate tokens per trusted configuration, the service fetch memberships from governed stores, queries always scope by tenant, and DB accounts remain unable to grant themselves extra rights. Each layer blocks a different failure class.

Independence also has limits. RLS using a tenant context set by the same app process catches forgotten query predicates, yet cannot stop an attacker who compromised that process and alters the context variable. When assessing a layer, state explicitly whether it defends against coding errors, compromised user accounts, or full workload compromise.

### 3.3. Relationship to Zero Trust

NIST SP 800-207 states that network location or device ownership does not implicitly establish trust. Applying that principle here, calls from internal subnets still require appropriate identity and authorization decisions at the service. That is applying a principle, not a requirement to deploy a specific product suite. [Source: NIST SP 800-207](https://csrc.nist.gov/pubs/sp/800/207/final).

## 4. Assigning responsibilities to each layer

### 4.1. UI: reflects capabilities

The UI can hide unavailable features, explain missing permissions, and prevent futile actions. Still, the API must handle requests crafted outside the UI.

In the example, hiding the export button helps Lan understand her account capabilities. It does not prove `POST /invoice-exports` is secure. Real verification sends requests straight to the API using an account lacking export permission.

### 4.2. Gateway: filters requests failing common prerequisites

Gateways suit checking ingress routes, HTTP methods, tokens, and coarse functional rights. Services still must check target objects and business conditions. OWASP describes gateway checks and service-level checks as complementary; passing the gateway does not establish that downstream operations are authorized. [Source: OWASP Microservices Security](https://cheatsheetseries.owasp.org/cheatsheets/Microservices_Security_Cheat_Sheet.html).

One split in the example:

```text
Gateway:
    GET /invoices/{id} requires valid access token and scope invoice:read.

Service:
    user is active and belongs to selected tenant;
    invoice belongs to that tenant;
    user is assigned to the invoice or holds tenant-wide read permission.
```

If callers can reach the service directly from an untrusted network, gateway rules can be bypassed. Mitigations include blocking unintended direct ingress and having the service re-enforce rules needed for its resources. Both require clear ownership.

### 4.3. Service boundary: build provenance-backed context

Before business policies run, the service must know where every context field originates:

| Field | Appropriate source in example | Data never trusted as permission proof |
|---|---|---|
| `userId` | Verified identity mapped to internal ID | `userId` in request JSON |
| Active `tenantId` | Selected tenant confirmed against membership | Standalone tenant header |
| `scopes` | Access token verified per contract | Simply decoded token string |
| Invoice `ownerId` | Invoice record from datastore | `ownerId` sent by caller claiming access |
| `callerService` | Authenticated workload identity | Self-declared service name in header |
| Tenant-wide read permission | System-managed permission store | `isAdmin` field in body |

A path or header tenant can express selection intent, yet must bind to caller membership. Never grab the first value encountered and treat it as a trusted scope.

For JWT access tokens under RFC 9068, resource servers must validate against the profile—including token type, issuer, audience, signature, and expiration; a valid signature alone is insufficient. Separate access tokens from ID tokens. These rules protect identity inputs before application policies evaluate. [Source: RFC 9068, Section 4](https://www.rfc-editor.org/rfc/rfc9068.html#section-4).

### 4.4. Business layer: decide on real actions and resources

Business policies evaluate the question closest to access intent. For example, `invoice:read` permits requesting the read feature; policy still needs to know which specific invoice is read.

A decision may rely on:

- RBAC: accountant role holds invoice-read permission within tenant.
- ABAC: account is active and invoice sensitivity qualifies.
- ReBAC: user is assigned to manage the invoice.
- Business conditions: only adjustment-authorized roles edit issued invoices.

You do not need all three models at once. Pick representations fitting real authority relationships, then place enforcement where every protected operation passes through.

### 4.5. Repository and database: narrow data scope

`findByTenantAndId(tenantId, invoiceId)` expresses scope far more clearly than `findById(invoiceId)` in multi-tenant systems. It lowers the risk of loading a cross-tenant row before running intra-tenant checks.

Query scope may also need owner, relationship, or policy-permitted ID conditions. Filtering solely by tenant is insufficient when two users in the same tenant hold different permissions.

RLS is an optional reinforcement. In PostgreSQL, watch exceptions: `superuser` and `BYPASSRLS` roles bypass RLS; table owners typically bypass it too unless configured otherwise. RLS also does not cover operations like `TRUNCATE`. Testing with the real runtime account therefore matters far more than testing with an admin account. [Source: PostgreSQL Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html).

The service’s runtime DB account should hold only needed data privileges. Migration accounts may need schema modification rights, yet request-serving processes must never inherit those privileges.

### 4.6. Output: constrain both rows and fields

Permission to read an invoice does not automatically authorize viewing every related field. One screen may view total amount and status without viewing payout bank accounts or investigation notes.

Response layers should define explicit types matching returned fields. Avoid serializing raw entities hoping clients hide sensitive columns. On large queries, selecting columns early also keeps sensitive fields out of memory and intermediaries.

## 5. Unified policies, enforced wherever needed

Two helpful terms when structuring authorization:

- **PDP — Policy Decision Point:** component evaluating policies and returning decisions.
- **PEP — Policy Enforcement Point:** component applying decisions to allow, deny, or enforce obligations such as field masking.

A PDP can be an in-app library or a standalone service. PEPs can sit at APIs, business services, or data-access layers. Having a shared PDP does not guarantee every call path has a PEP.

Suppose both REST APIs and queue consumers call `InvoiceService.readInvoice`. Putting resource checks inside that service method lets both paths share policy. Putting checks solely in HTTP controllers leaves consumers an unguarded bypass.

When using multiple PEPs, delineate ownership:

| Component | Owned rules in example | Investigative data |
|---|---|---|
| Gateway | Token contract and route scopes | Route, accepted issuer, auth outcome |
| `InvoiceService` | Per-invoice permissions and business states | Action, resource ID, reason code, policy version |
| Repository | Scoped query contract | Query kind and tenant context |
| Database | Role privileges and RLS if enabled | Runtime role, active data policies |
| Response mapper | Disclosed field set | View type or field-masking obligations |

Avoid duplicating full role lists across gateway, controllers, services, and SQL while maintaining them manually. Copies drift when new permissions emerge or old ones are revoked.

You can share one policy and verification suite while keeping complementary bounds across layers: e.g., policy governs invoice access while the DB restricts tenant and privileges. Test false-positive denials too, since conflicts between layers cause operational outages.

## 6. Java example: checking feature, object, and output

### 6.1. Example rules

For `READ_INVOICE`, the hypothetical design requires:

1. Caller context constructed from trustworthy authentication.
2. User is active and tenant membership is active.
3. Caller holds scope `invoice:read`.
4. Invoice belongs to context tenant.
5. Caller is assigned to the invoice or holds tenant-wide read permission.
6. Return only the field-filtered `InvoiceView`.

Types and classes below illustrate Java 17+ logic. Store interfaces require application implementations; this is not a full framework setup. Validating tokens, loading permission facts within freshness bounds, and emitting audits are integration duties outside this snippet.

### 6.2. Policies never accept permission attributes from request bodies

```java
import java.math.BigDecimal;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;

record CallerContext(UUID userId, UUID tenantId, Set<String> scopes) {
    CallerContext {
        Objects.requireNonNull(userId);
        Objects.requireNonNull(tenantId);
        scopes = Set.copyOf(scopes);
    }
}

// Loaded from a governed permission source, never bound directly from client JSON.
record AccessFacts(
        boolean activeUser,
        boolean currentTenantMember,
        boolean readAllInvoices) {
}

record Invoice(
        UUID id,
        UUID tenantId,
        UUID ownerId,
        String status,
        BigDecimal total) {
}

enum Decision {
    PERMIT,
    ACCOUNT_DISABLED,
    TENANT_MEMBERSHIP_REQUIRED,
    MISSING_SCOPE,
    TENANT_MISMATCH,
    RESOURCE_ACCESS_DENIED
}

final class InvoicePolicy {
    Decision canRead(CallerContext caller, AccessFacts facts, Invoice invoice) {
        if (!facts.activeUser()) {
            return Decision.ACCOUNT_DISABLED;
        }
        if (!facts.currentTenantMember()) {
            return Decision.TENANT_MEMBERSHIP_REQUIRED;
        }
        if (!caller.scopes().contains("invoice:read")) {
            return Decision.MISSING_SCOPE;
        }
        if (!caller.tenantId().equals(invoice.tenantId())) {
            return Decision.TENANT_MISMATCH;
        }

        boolean owner = caller.userId().equals(invoice.ownerId());
        if (!owner && !facts.readAllInvoices()) {
            return Decision.RESOURCE_ACCESS_DENIED;
        }
        return Decision.PERMIT;
    }
}
```

`readAllInvoices` means permission to read all invoices **within the selected tenant**, never cross-tenant access. `AccessFacts` must be fetched using both `userId` and `tenantId`; querying solely by user and ignoring tenant breaks that semantic boundary.

`PERMIT` appears only after all mandatory conditions succeed. Internal `userId` must map cleanly within the identity issuer’s namespace; never assume matching `sub` strings across different issuers identify the same person.

### 6.3. Service keeps resource checks on the shared path

```java
interface InvoiceRepository {
    Optional<Invoice> findByTenantAndId(UUID tenantId, UUID invoiceId);
}

interface AccessFactsProvider {
    // Must load facts for the exact tenant and meet freshness contracts.
    // Must fail if mandatory facts cannot be retrieved.
    AccessFacts load(UUID userId, UUID tenantId);
}

record InvoiceView(UUID id, String status, BigDecimal total) {
}

final class ResourceUnavailableException extends RuntimeException {
}

final class InvoiceService {
    private final InvoiceRepository repository;
    private final AccessFactsProvider factsProvider;
    private final InvoicePolicy policy;

    InvoiceService(
            InvoiceRepository repository,
            AccessFactsProvider factsProvider,
            InvoicePolicy policy) {
        this.repository = repository;
        this.factsProvider = factsProvider;
        this.policy = policy;
    }

    InvoiceView readInvoice(CallerContext caller, UUID invoiceId) {
        Objects.requireNonNull(caller);
        Objects.requireNonNull(invoiceId);

        AccessFacts facts = Objects.requireNonNull(
                factsProvider.load(caller.userId(), caller.tenantId()));

        Invoice invoice = repository
                .findByTenantAndId(caller.tenantId(), invoiceId)
                .orElseThrow(ResourceUnavailableException::new);

        Decision decision = policy.canRead(caller, facts, invoice);
        if (decision != Decision.PERMIT) {
            // Reason code is recorded in internal audit upon integration.
            throw new ResourceUnavailableException();
        }

        return new InvoiceView(invoice.id(), invoice.status(), invoice.total());
    }
}
```

In this design, an outer layer can map `ResourceUnavailableException` to a response that avoids distinguishing non-existent resources from unauthorized ones. Choosing `403` vs. `404` follows the API contract and existence-hiding requirements; detailed reason codes stay restricted to authorized investigators.

This code layers multiple boundaries:

- Repository queries strictly inside the verified tenant.
- Policy re-verifies tenant, catching repository bugs that leak cross-tenant rows.
- Policy checks object permissions within that tenant.
- View emits only selected fields.

If `factsProvider` fails, the method aborts before returning data. Never add a `catch` block flipping failures to `readAllInvoices = true`. Error handling must emit appropriate service errors rather than turning infrastructure outages into new permissions.

This read example does not solve every consistency demand. Facts and invoices can mutate right after loading. If business rules require immediate revocation or sensitive writes, add consistency controls like the next section; placing two reads side by side does not create a shared snapshot.

## 7. Consistency: permissions must hold when actions happen

### 7.1. Time of check to time of use gap

A TOCTOU — time of check to time of use — flaw appears when checking state and updating later:

```text
t0: Read invoice; status is DRAFT and Lan is assignee.
t1: Policy permits editing draft.
t2: Another transaction issues the invoice or changes assignee.
t3: Stale request updates invoice by ID alone.
```

The `t1` decision does not guarantee `t3` remains valid. One option in this example combines optimistic concurrency with business predicates in the update statement:

```sql
UPDATE invoice
SET description = :description,
    version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :tenant_id
  AND owner_id = :user_id
  AND status = 'DRAFT'
  AND version = :expected_version;
```

This SQL illustrates only the assignee-edits-draft branch. Parameters bind via driver or data libraries, never string concatenation. If zero rows update, treat the operation as unexecuted; never retry blindly with a stripped-down statement.

`version` and these predicates guard attributes appearing in the statement itself. They do not lock memberships or policies in external services. For permissions living outside the database, define acceptable revocation windows, near-execution re-checks, or matching business protocols.

Pessimistic row locks inside transactions can work for some flows, provided they cover all state needing stability and obey consistent locking conventions. Wrapping code in a transaction alone does not solve race conditions across separate permission sources.

### 7.2. Permissions and cached outcomes have different freshness needs

The hypothetical design sets two targets:

- Standard invoice reads allow authorization facts up to 30 seconds old.
- Sensitive exports require checking grant status when execution starts, plus re-checking right before releasing output on long-running jobs.

These figures and checkpoints are illustrative choices, not universal defaults.

Cache keys for decisions must reflect all factors used by policies, such as:

```text
subject + tenant + action + resource
        + permission/relation version
        + policy version
        + influencing context attributes
```

Keying only by `resourceId` lets one person’s decision be reused for another. Keying only by role ignores tenant or ownership. If using versions for cache invalidation, ensure reliable version bumps; adding a version field to a key without updating it never revokes access.

An unexpired token also does not prove membership remains active. Align token lifetimes, server-side permission facts, and invalidation mechanics with each action’s revocation goals.

## 8. Internal calls, delegation, and asynchronous jobs

### 8.1. Keep requester and executing service separate

Suppose `report-service` asks `invoice-service` to read invoices on Lan’s behalf. At least two identities matter:

```text
Initiator: Lan.
Calling workload: report-service.
Action: read invoice for a specific report.
Scope: tenant A and permitted invoice set.
```

In this example’s delegation model, execution proceeds only if Lan holds data access, `report-service` is authorized to perform that function, and delegation scope is valid. Never take the union of both parties’ permissions, lest broad technical service privileges escalate the requester’s scope.

mTLS authenticates connected peers, yet never proves Lan may read the requested invoice. Similarly, signed assertions protect context integrity, yet receivers still must evaluate permissions under agreed semantics. [Source: OWASP Microservices Security](https://cheatsheetseries.owasp.org/cheatsheets/Microservices_Security_Cheat_Sheet.html).

To curb confused deputies, bind delegation context in the example to the exact target service, action, tenant, resource or scope, and expiration. Never forward an unconstrained user-identity header that internal services treat as administrative power.

For autonomous workloads lacking a delegating user, define policies explicitly for that workload. Never fabricate dummy users just to satisfy user-oriented API checks.

### 8.2. Queues widen the time gap

An export request is accepted at 09:00, yet the worker starts at 09:20. If Lan’s access was revoked at 09:10, permission at job creation does not automatically authorize exporting data at 09:20.

An illustrative design flow:

1. At job creation, verify export-request permission and record initiator identity plus intended scope.
2. Consumer verifies message provenance and its own workload identity.
3. At run time, reload required permission facts meeting freshness contracts.
4. Generate output strictly within authorized scope without widening via consumer privileges.
5. Before delivering output, verify release conditions and download rights per policy.
6. Persist outcomes and handle retries using defined idempotency mechanics.

Never treat `approved: true` inside a queue message as complete authorization proof. If business rules use durable grants letting jobs finish after creator revocation, issue and govern those grants explicitly: scope, lifetime, revocability, and who may mint them must all be clear.

Retries do not bypass permission checks either. Still, retries must respect already-completed business state so a succeeded operation does not repeat merely because response delivery failed.

## 9. Covering read and write paths commonly missed

Securing one detail API is insufficient when the same resource surfaces in search, exports, and admin tools.

| Access path | Potential flaw in example | Control to put in place |
|---|---|---|
| Read by ID | Swap ID to view another invoice | Object and tenant checks |
| Listings, search | Return out-of-scope invoices or sensitive totals | Filter by permissions prior to pagination and counting |
| Bulk update | One valid ID masks unauthorized IDs | Check each resource or use scope-safe queries |
| GraphQL or alternate resolvers | Secondary resolvers hit repository directly | Route through policy-enforced services and field controls |
| Export | Detail endpoint checks properly while export dumps whole table | Dedicated export policy and scoped queries |
| Object storage files | Guessing URL allows downloading documents | Object permissions and controlled download authorization |
| WebSockets or subscriptions | Access lost yet stream keeps pushing updates | Policy at subscribe time plus stream update/close controls |
| Admin consoles | Tenant admin roles interpreted as platform-wide admin | Separate permission types and administrative scopes |
| Support tools | Support staff hold standing read access across all tenants | Time-boxed permissions scoped to active support tickets |

For listings, filtering in memory after paging the full table corrupts pagination and omits count bounds. Push scope predicates into queries or use authorization-aware search. With multiple data sources, define clearly which source enforces filtering.

For bulk operations, choose upfront how partial denials behave—fail the whole batch or return per-item results per contract. Never report overall success while unauthorized items were mutated.

For presigned URLs, in bearer URL designs anyone holding an unexpired URL can download within URL constraints. Weigh object scope, lifetime, forwardability, and live re-check needs. Checking permissions when issuing a URL does not mean every subsequent download verifies current user permissions.

## 10. Behavior when a layer cannot decide

OWASP recommends default deny and checking permissions on every protected request. Across layered systems, that requires distinguishing explicit denials from missing-fact failures; neither should silently permit actions needing proof of authority. [Source: OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

| Situation | Behavior in hypothetical design | Unwarranted inference |
|---|---|---|
| Missing mandatory membership | Block operations needing membership | Tenant in URL proves membership |
| Policy engine timeout | Abort protected operation; return service error | Timeout equals `PERMIT` |
| Decision names different action or resource | Discard decision, block operation | Seeing the word `PERMIT` suffices |
| Cached permissions expired | Reload fresh facts or block per contract | Stale values always beat denying |
| Failed to build field-masked view | Never return raw entity | Relying on UI to hide sensitive fields suffices |
| Failed to set DB tenant context | Do not execute context-dependent queries | Fall back to default or global tenant |

If an architecture provides fallback execution when a central PDP goes down—such as locally synced signed policy bundles—that mode must be designed and tested upfront. Validity, staleness limits, supported actions, and halt conditions must be explicit. Never label a `catch -> allow` block an availability mechanism.

For public resources, express public access via explicit rules. Public access must never be a fallback triggered when user identification fails.

## 11. Auditing, detection, and permission lifecycle

Preventive layers can still suffer bugs, so preserve enough decision traces for investigation. Illustrative record:

```json
{
  "event": "authorization_decision",
  "requestId": "req-example-001",
  "subjectId": "user-lan",
  "callerWorkload": "invoice-api",
  "tenantId": "tenant-a",
  "action": "invoice.read",
  "resourceId": "invoice-example-017",
  "decision": "DENY",
  "reasonCode": "RESOURCE_ACCESS_DENIED",
  "policyVersion": "invoice-policy-example-v3",
  "enforcementPoint": "InvoiceService.readInvoice"
}
```

Example IDs are fictitious. Production implementations must govern audit read access, retention, and identification detail. Never log access tokens, credentials, or entire invoices just for tracing. Internal reason codes rarely belong verbatim in public responses.

Detection can watch patterns such as repeated cross-tenant invoice lookups, workloads suddenly calling unused actions, or spikes in exported row counts. Calibrate thresholds to the system; not every denial indicates an attack.

A complete permission lifecycle also requires:

- Revoking memberships when users leave or change responsibilities.
- Expiring temporary support and elevated privileges.
- Removing unused workload rights after service decompositions.
- Propagating changes to caches, tokens, and grants within committed SLAs.
- Reviewing administrative privileges and direct datastore access.

Audits aid detection and remediation; they cannot stop unauthorized reads inside an already-permitted request. For highly sensitive actions, business rules may require durable audit logs before or atomically with mutations—requiring patterns like transactional outbox and failure handling. Never assume every logging outage must halt all APIs, nor that every action may silently skip auditing.

## 12. Verifying each layer and resistance to bypasses

### 12.1. Verification matrix for the invoicing example

| Test case | Expected outcome | Layer to inspect |
|---|---|---|
| Lan views her assigned invoice in tenant A | Returns permitted view | Valid end-to-end path from API to output |
| Lan holds scope yet views another’s invoice in tenant A | Denied unless tenant-wide read applies | Object-level policy |
| Lan swaps ID to tenant B | Receives no tenant B data | Repository and tenant checks |
| Validly signed token with wrong audience | Rejected before business logic | Token validation at boundary |
| Client adds `X-Role: ADMIN` | Does not alter permissions | Context construction |
| Bypass UI and call export endpoint | Still checks export permission | Export API and service |
| Call service over permitted internal path in test env | Still enforces resource permissions | Service boundary |
| Permission facts fail to load | Does not return invoice | Provider and PEP error handling |
| Lan loses rights before export job runs | Job obeys defined execution policy | Consumer, caches, and grant lifecycle |
| Pooled connection switches from tenant A to B | Does not reuse tenant A context | DB context management |
| Read entity containing sensitive fields | Response holds only view fields | Mapper or column selection |

Do not inspect only HTTP status codes. Verify response bodies, database mutations, triggered side effects, and decision traces. An API returning `403` after mutating the record is still an authorization bug.

### 12.2. Intentionally disabling one layer in test environments

To verify depth works, inject controlled faults in test environments:

- Make a mocked repository return a cross-tenant invoice and verify policy still blocks it.
- Temporarily drop a gateway scope rule in a dedicated test config and verify the service still enforces prerequisites.
- Seed a decision cache with another subject and verify cross-user leaks are caught.
- Invoke the same use case from a queue consumer and verify no repository path bypasses the service.
- Simulate a PDP timeout and verify no default-allow branch runs.

Keep such tests strictly scoped with synthetic data. Never disable controls in production to prove multiple layers exist.

Do not expect every layer to catch every bug. Output mappers cannot fix an unauthorized write decision; audit tables cannot replace tenant query filters. Tie each test to the specific claim of the layer under test.

## 13. Patterns creating an illusion of depth while remaining weak

### 13.1. Simply counting checks

Calling the same function three times with the same tainted input produces the same wrong outcome three times. Examine how independent the layers’ trust sources, scopes, and assumptions truly are.

### 13.2. Relying on UUIDs or obscure paths as access control

Unpredictable IDs slow enumeration, yet users still receive IDs via links, history, or shared files. Policies must verify permissions once IDs are known.

### 13.3. Treating internal networks, CORS, WAF, or rate limits as object access control

Those controls serve distinct goals: limiting reachability, browser cross-origin behavior, or traffic volume. They cannot tell how Lan relates to a specific invoice. Enforce action and resource checks directly.

### 13.4. Granting broad admin roles to fix authorization errors

When a job lacks permission, giving all consumers superuser roles gets it running while inflating blast radius. Identify the exact actions and resource scope the job genuinely needs.

### 13.5. Assuming RLS proves the whole application is safe

RLS constrains database rows under policy, yet applications also have object storage, search indexes, caches, queues, and exports. Runtime DB context and role privileges must also be controlled. Never claim RLS protects an access path you have not verified.

### 13.6. Enforcing at controllers while exposing repositories everywhere

Controller checks protect existing HTTP routes. When adding schedulers, CLIs, or queue consumers, permissions must remain enforced along those business paths too. Architectural conventions and path-coverage tests keep depth intact as systems grow.

## 14. Guided design exercises

### Scenario 1: Gateway already checked `invoice:read`

A developer proposes removing service-level authorization checks to cut latency. Identify facts the gateway lacks and vulnerabilities that could arise.

**Hint:** The gateway may lack ownership, the record’s actual tenant, or live permission status. Distinguish repeated token-validation overhead from evaluating resource policies where domain facts live; never collapse both into stripping service controls.

### Scenario 2: Search results are safe yet total count leaks

An endpoint returns only the ten invoices Lan may view, yet `totalCount` counts all of organization B because another query omitted the tenant filter. What went wrong?

**Hint:** Response metadata is data requiring authorization too. Total-count queries must share the exact permission scope as result rows per contract. Verify rows, fields, and aggregates together.

### Scenario 3: RLS relies on pooled connection tenant context

A prior request set tenant A; the next request belongs to tenant B yet skips resetting context. Describe conditions making this leak and how to verify protection.

**Hint:** Examine context lifetime, cleanup on connection return, and behavior when tenant is unset. Scope context to transactions when supported by the DB while enforcing tenant bounds in app code too. Test using the actual runtime role, not admin credentials.

### Scenario 4: Permission revoked mid-export

A job finished reading part of the data when the creator lost access. Must it continue or halt immediately?

**Hint:** The answer depends on the business contract for freshness and job grants. Define check checkpoints, handling of partial files, download authorization, and retry behavior. Avoid promising instant revocation when architecture refreshes rights periodically.

### Scenario 5: Entire service process compromised

The system enforces Java policies and RLS using context set by the service itself. Do those two layers guarantee blocking all cross-tenant access?

**Hint:** Analyze privileges held by the compromised process: can it alter context variables, which DB credentials does it hold, and which stores can it connect to directly? Controls guarding against application bugs do not hold equally against full workload takeover. Threat models may demand stronger credential, datastore, or tenant isolation boundaries.

## 15. Self-assessing a layered authorization design

When reviewing a system diagram, pick a concrete action like exporting an invoice and trace the entire path to data. At each control point, answer:

1. Does it guard a function, object, data field, or technical privilege?
2. Where do authorization facts come from, who can mutate them, and how stale may they be?
3. Which call paths pass through it, and which paths could bypass it?
4. If it errors, lacks facts, or holds stale decisions, does the operation still proceed?
5. If another layer is misconfigured, what boundary does this layer still preserve?
6. Does verification cover both authorized and unauthorized actors?
7. When permissions change, which tokens, caches, jobs, files, and grants must update?

Depth in authorization must be backed by concrete controls on actual execution paths. Counting gateways, annotations, or security products never proves on its own that a user can execute only the right action on the right resource within their current permissions.
