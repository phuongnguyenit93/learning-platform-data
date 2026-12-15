# API versioning

## 1. API versions are part of the attack surface

API versioning lets a system evolve its communication contract while managing clients that have not yet migrated. In security requirements design, a version is not merely a `v1` or `v2` segment in a URL. Every contract still actively served can be a path to the system's data, permissions, and sensitive operations.

Suppose a learning platform adds ownership checks in API v2 while leaving v1 running on old logic. A client denied on v2 can fall back to v1. A "deprecated" label in documentation does not block that request; the endpoint remains part of the system needing protection.

OWASP API9:2023 highlights risks from old versions or still-active unpatched endpoints, alongside missing inventories and retirement plans. Running multiple versions also expands the surface requiring management. [OWASP API Security: Improper Inventory Management](https://api-security.owasp.org/editions/2023/en/0xa9-improper-inventory-management/).

This lesson's goal is turning the need to "support multiple versions" into verifiable decisions: which contracts are served, how contracts are selected, which security controls apply, who owns migration, and what evidence confirms an old version stopped processing business logic.

Timestamps, routes, and thresholds in examples are illustrative policies. They do not describe actual deployment configurations of the learning module.

## 2. Distinguish contract version from deployment version

| Concept | Question answered | Example |
| --- | --- | --- |
| API contract version | Which communication structure and semantics must clients follow? | `/api/v1/courses`, `/api/v2/courses` |
| Service build or release | Which software artifact is handling requests? | Build `course-service-2026.11.27.3` |
| Storage schema | Under which migration is data organized? | Database migration `M042` |
| Security configuration revision | Which policy/routing set is enforced? | Policy revision `course-access-17` |
| SDK version | Which client library is distributed? | An SDK can call one or multiple API contracts |

A new build can continue serving both v1 and v2. Conversely, two hosts serving the same `/v1` path can still run different builds and security configs. Thus, an inventory listing only "API v1" is insufficient to locate old open paths.

Do not use database or SDK versions as proof an endpoint received a security upgrade. Evidence must link to actual routes/hosts, running builds, active policies, and corresponding test suites.

API versions are also not trust labels. A request selecting v2 must still be authenticated and authorized. Clients may choose among supported contracts, not use versions to select a weaker set of checks.

## 3. Preserve security invariants across contracts

A platform might change response shapes between v1 and v2:

```json
{
  "id": "course-17",
  "title": "Java Fundamentals",
  "teacherName": "Lan"
}
```

```json
{
  "courseId": "course-17",
  "title": "Java Fundamentals",
  "instructor": {
    "displayName": "Lan"
  }
}
```

Structural differences can be handled by per-contract adapters. Yet the following invariants must not be lost when requests use v1:

| Invariant | Meaning for every active contract |
| --- | --- |
| Tenant scope | Users in tenant A cannot read or edit private data of tenant B |
| Object permission | Only authorized users view unpublished materials or edit courses |
| Field permission | Responses never expose internal fields just because an older contract serialized a broad entity |
| Operation permission | Learners cannot invoke administrative actions through old routes |
| Input domain | Inputs cannot expand write rights or resources beyond finalized policy |
| Token verification | All adapters enforce exact issuer, audience, validity, and endpoint token policy |

Contracts may use different scopes or credential types if intentionally designed. However, differences must be documented in policy and proven not to create privilege escalation paths. Never use a "v1 compatibility" label to skip mandatory security checks.

A fix preventing data exposure might stop old clients from receiving a field they previously saw. Classify that as fixing disclosure rights, not preserving flawed behavior as a compatibility commitment. Product and security teams must decide how to fix, migrate, or retire affected paths within agreed risk-remediation timelines.

## 4. Select versions via an explicit contract

### 4.1. Common selection styles

| Selection method | Example | Points to specify |
| --- | --- | --- |
| Path | `/api/v2/courses` | Gateway and backend must map to the exact same contract |
| Custom header | `Api-Version: 2` | How missing, duplicate, or unsupported values are handled |
| Media type | `Accept: application/vnd.example.course+json;version=2` | Negotiation rules and cache variation |
| Query parameter | `?api-version=2` | Uniform parsing, log identification, and caching |

No single choice automatically makes an API more secure across all architectures. Pick what operations can configure, observe, and verify consistently. Headers/media types in the table are application contract examples, not a mandatory HTTP versioning mechanism.

In this lesson's scenario, the system picks path as the sole version source. If a client simultaneously sends `Api-Version` or query `api-version`, the request is rejected per contract to avoid dual interpretations. Products can pick another rule, provided they publish precedence and test conflicting cases.

### 4.2. Never guess or silently downgrade versions

Upon receiving `/api/v9/courses` when only v1 and v2 are supported, the server must not silently invoke v1. When version is missing, use a clearly published default route or return a contract error. Never treat "latest" as a stable contract, because a deployment can change its meaning.

SDKs should also not silently fall back to v1 when v2 returns authorization or validation errors. Such fallback can turn control differences between versions into a downgrade path. If a migration fallback is truly needed, bound it by error type, operation, and duration under a dedicated policy.

### 4.3. Gateway and backend must not resolve different versions

Factors to check include path rewrites, URL decoding, trailing slashes, case sensitivity, duplicate headers, and route aliases. Not every odd input must be accepted; what must be guaranteed is that checking and processing layers agree on the final contract or both reject ambiguous requests.

If the gateway attaches internal metadata like `Resolved-Api-Contract`, strip any header with the same name from external requests and authenticate metadata provenance on the internal channel. Never trust a header clients can set themselves and use it to skip version resolution.

The resolved contract identifier should stay in the server's request context, be used by adapters, and appear in telemetry. Do not let each layer re-parse raw headers/paths and make a different decision.

### 4.4. Header-based versioning must address caching

When representations vary by `Accept` or another request header, cache policies must distinguish variants properly; `Vary` declares which request headers influence response selection. `Vary` does not replace authorization or allow shared caches to store private data. [RFC 9110: Vary](https://www.rfc-editor.org/rfc/rfc9110.html#name-vary).

In a personal profile example, shared caching may be disallowed altogether. For public catalogs, cache keys need to distinguish contract and all variation dimensions actually used. Checking contract selection in the backend while overlooking CDNs can still serve wrong schemas or data to clients.

## 5. Lifecycles must separate announcement from enforcement

A sample lifecycle:

```text
Draft / Preview
→ Supported
→ Deprecated
→ Retired
→ Removed
```

| State | Meaning in sample policy | Required gates |
| --- | --- | --- |
| Draft / Preview | Contract under trial for identified clients | Owner, data and network scope, baseline controls |
| Supported | Served under official commitments | Bug fixes, security checks, consumer tracking |
| Deprecated | Still served, with a migration plan | Deprecation date, migration guide, sunset, owner |
| Retired | No business processing for old contract | Block dispatch on every path reaching the service |
| Removed | Old routes/code/resources cleaned per plan | Evidence of zero exposure without losing needed investigation records |

"Deprecated" does not mean "safe to skip security patches." As long as an endpoint handles business logic or real data, it still needs controls commensurate with that risk.

"Retired" may retain a route returning a fixed error contract to guide client migration. "Removed" may delete the route altogether. Both states must be distinguished in inventories and test criteria, rather than treating doc deletion as access-surface removal.

Preview versions also need protection. A trial host connected to real data or reachable by real services cannot rely on "unpublished URLs" as access control.

## 6. Inventories must show where contracts run

A sample inventory entry can include the fields below; this is illustrative content, not a file to create:

```yaml
contract: courses-v1
owner: course-platform-team
environment: production
audience: authenticated-learning-clients
publicRoute: /api/v1/courses
backendAdapter: course-v1-adapter
status: DEPRECATED
deprecatedAt: '2026-11-01T00:00:00Z'
sunsetAt: '2027-09-30T00:00:00Z'
replacement: courses-v2
dataClassification: tenant-scoped-learning-data
securityPolicy: course-access-policy
migrationOwner: client-integration-team
```

In production, link this entry to real hosts, gateway routes, deployments, and policy revisions. The same contract can appear across multiple deployment regions or partner hosts; every exposure must be reconciled.

Do not treat OpenAPI docs alone as an operational inventory. A route removed from documentation can still exist on reverse proxies, load balancers, legacy hosts, or internal services with unexpected ingress. Reconcile inventories against deployment sources and appropriate traffic telemetry.

Operations also needs to know which consumers still use v1. Use authenticated app identifiers and declared SDK versions per contract, rather than treating client-sent `User-Agent` headers as proof of identity. Unidentified consumers must appear as a gap to investigate rather than being assumed nonexistent.

## 7. Java example: resolve and enforce lifecycle gate once

The Java 17 example below illustrates a path-only policy for v1 and v2. A `Clock` is injected so time-based rules are verifiable at boundaries. The code does not implement authentication, authorization, or HTTP routing; those parts remain mandatory in any application using this policy.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Map;
import java.util.Objects;

public final class ApiVersionPolicy {
    public enum Contract { V1, V2 }

    public record SupportWindow(Instant deprecatedAt, Instant sunsetAt) {
        public SupportWindow {
            if (sunsetAt != null && deprecatedAt == null) {
                throw new IllegalArgumentException("Sunset needs a deprecation date");
            }
            if (sunsetAt != null && sunsetAt.isBefore(deprecatedAt)) {
                throw new IllegalArgumentException("Sunset precedes deprecation");
            }
        }
    }

    public record Decision(
            Contract contract,
            boolean deprecated,
            Instant deprecatedAt,
            Instant sunsetAt
    ) {}

    public static final class Rejected extends RuntimeException {
        private final int status;
        private final String code;

        public Rejected(int status, String code) {
            super(code);
            this.status = status;
            this.code = code;
        }

        public int status() { return status; }
        public String code() { return code; }
    }

    private final Clock clock;
    private final Map<Contract, SupportWindow> windows;

    public ApiVersionPolicy(Clock clock, Map<Contract, SupportWindow> windows) {
        this.clock = Objects.requireNonNull(clock);
        this.windows = Map.copyOf(windows);
    }

    public Decision resolve(
            String pathVersion,
            boolean hasAlternativeVersionSelector
    ) {
        if (hasAlternativeVersionSelector) {
            throw new Rejected(400, "AMBIGUOUS_API_VERSION");
        }
        if (pathVersion == null) {
            throw new Rejected(400, "API_VERSION_REQUIRED");
        }

        Contract contract = switch (pathVersion) {
            case "v1" -> Contract.V1;
            case "v2" -> Contract.V2;
            default -> throw new Rejected(404, "API_VERSION_UNSUPPORTED");
        };

        SupportWindow window = windows.get(contract);
        if (window == null) {
            throw new Rejected(404, "API_VERSION_UNSUPPORTED");
        }

        Instant now = clock.instant();
        if (window.sunsetAt() != null && !now.isBefore(window.sunsetAt())) {
            throw new Rejected(410, "API_VERSION_RETIRED");
        }

        boolean deprecated = window.deprecatedAt() != null
                && !now.isBefore(window.deprecatedAt());
        return new Decision(
                contract, deprecated, window.deprecatedAt(), window.sunsetAt()
        );
    }

    public static ApiVersionPolicy example(Clock clock) {
        return new ApiVersionPolicy(clock, Map.of(
                Contract.V1, new SupportWindow(
                        Instant.parse("2026-11-01T00:00:00Z"),
                        Instant.parse("2027-09-30T00:00:00Z")
                ),
                Contract.V2, new SupportWindow(null, null)
        ));
    }
}
```

`pathVersion` is a token extracted by the router after finalized canonicalization rules, not a client-assignable context string. `hasAlternativeVersionSelector` must be computed accurately from contract-forbidden selectors; never take a client-declared boolean.

In the example, unsupported versions return `404` and retired versions return `410`. This is the scenario's error policy. `410 Gone` indicates the resource is no longer available and the condition is likely permanent; not every API must announce stopped routes identically. [RFC 9110: 410 Gone](https://www.rfc-editor.org/rfc/rfc9110.html#name-410-gone).

The returned decision determines only whether the contract can be dispatched. Requests must still pass authentication, authorization, and operation validation. Adapters v1 and v2 should delegate to the same domain commands/policies for shared invariants, then construct response DTOs per contract.

System clocks in deployment must stay synchronized; a timestamp in code does not automatically ensure every node stops simultaneously. Sample registries also cannot discover legacy host endpoints by themselves: inventories, routing, and real exposure checks are needed to complete retirement requirements.

## 8. Announce deprecation and sunset accurately

A v1 contract response in the example might advertise:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Deprecation: @1793491200
Sunset: Thu, 30 Sep 2027 00:00:00 GMT
Link: </docs/api/courses-v1-migration>; rel="deprecation"; type="text/html"
```

`Deprecation` per RFC 9745 uses a Structured Field Date, formatted as `@` followed by epoch seconds. It states when the resource was or will be deprecated. A `deprecation` link relation can point to explanatory docs. The deprecation notice itself does not change resource behavior. [RFC 9745: Deprecation response header](https://www.rfc-editor.org/rfc/rfc9745.html).

`Sunset` uses an HTTP-date and indicates when the resource is expected to become unresponsive. It provides planning info for clients, not an automatic service shutoff switch. The sunset timestamp must not precede the deprecation timestamp per the relationship specified in RFC 9745. [RFC 8594: Sunset](https://www.rfc-editor.org/rfc/rfc8594.html), [RFC 9745: Sunset](https://www.rfc-editor.org/rfc/rfc9745.html#section-4).

In the example, deprecation starts at `2026-11-01T00:00:00Z` and retirement is set for `2027-09-30T00:00:00Z`. Note that the two headers use two different time formats; do not put an HTTP-date string in `Deprecation` just because `Sunset` uses that format.

The API team must define notice scope. Does a header on one endpoint apply to the entire contract or only the accessed resource? If the policy spans all of v1, migration guides and inventories must state that, and related routes should publish consistent metadata.

Do not embed tokens, API keys, or personal identifiers in migration doc URLs. If documentation is restricted to authenticated partners, doc access has its own access controls; header URLs are not credential-delivery channels.

Post-sunset, the API can return a fixed error contract:

```http
HTTP/1.1 410 Gone
Content-Type: application/json
Cache-Control: no-store

{
  "code": "API_VERSION_RETIRED",
  "migrationGuide": "/docs/api/courses-v1-migration"
}
```

The cache policy in the example prevents unexpected caching of retirement responses during transition. Real policies should align with recovery behavior and disclosure rules; never rely on one error response assuming all caches behave as operations intends.

## 9. Migration must preserve permissions and business semantics

### 9.1. Change maps must go beyond field names

A useful migration guide covers routes, schemas, error codes, pagination methods, idempotency, and relevant permission rules. Simply instructing clients to change `/v1` to `/v2` falls short if resource selection or field semantics changed.

Example:

| Item | v1 | v2 | What to verify during migration |
| --- | --- | --- | --- |
| Course ID | `id` | `courseId` | Preserve exact identity without unintended resource swaps |
| Instructor | `teacherName` | `instructor.displayName` | Do not expose private email through the new nested object |
| Pagination | Page index | Cursor | Cursors must not bypass tenant or granted filter boundaries |
| Updates | Legacy payload | Explicit command fields | Do not loosen write permissions via compatibility adapters |
| Validation errors | Legacy shape | Stable error codes | Clients do not retry infinitely or fall back to old version |

If v1 previously permitted editing a field the client truly lacked permission for, migration must not mimic that flaw inside a v2 adapter for "compatibility." Separate security defect remediation from helping clients adapt data structures.

### 9.2. Trial routing must not trigger duplicate side effects

Responses of two adapters can be compared in test environments or via safe shadowing mechanisms. However, never duplicate live write requests solely to see whether v1 and v2 match. Enrolling in a course, issuing a certificate, or sending an email can cause side effects that JSON diffs cannot undo.

If migration genuinely requires dual write paths, designs must specify idempotency, execution authority, transactions, and reconciliation. API contract versions do not automatically create a deduplication namespace; clients retrying the same intent across two contracts must be handled per business rules.

For sensitive data reads, shadow traffic is still a data flow. Never mirror production traffic carrying learner data to a preview host merely because that host serves v2.

### 9.3. Never silently redirect write requests across contracts

A redirect neither converts a v1 payload into a v2 command nor resolves permission differences. Clients handle redirects, retries, and credentials differently. For retired write operations, an explicit error contract paired with a migration guide is far easier to control than automatic redirects without compatibility guarantees.

If a product decides to maintain a compatibility adapter, that adapter needs an owner, expiration date, and dedicated security tests in the inventory. Never dismiss it as "just a proxy" to evade accountability for the old contract.

## 10. Retirement needs technical gates and operational evidence

A v1 retirement plan must define at least four workstreams: consumers notified, routes blocked, backend paths no longer serving the old contract, and legacy resources cleaned within scope. None of these can be inferred solely from calendar dates in documentation.

### 10.1. Before shutoff

- Confirm the inventory of v1 hosts, routes, aliases, gateways, and adapters.
- Verify the replacement serves proper permissions and business logic for migrating consumers.
- Finalize handling for unmigrated consumers, including owners and assessed risk.
- Roll out gate configuration to nodes ahead of the deadline; monitor revisions and system clocks.
- Finalize policy for in-flight requests and already-accepted jobs prior to sunset.

The lesson's sample policy stops dispatching new v1 requests from sunset onward. Requests accepted before that instant may finish under finalized timeouts and business policies. That differs from aborting every transaction at an exact instant; if the latter is needed, design explicitly to avoid half-finished states.

### 10.2. At and after shutoff

Do not check only the primary URL. Verify all inventoried paths to the v1 contract: legacy hosts, aliases, internal routes reachable from out-of-policy sources, other deployment regions, and direct backend paths if architecture permits testing.

A gateway-only gate is insufficient if the backend still exposes uncontrolled ingress. Conversely, a backend returning proper errors while an old gateway still serves a different build leaves retirement incomplete.

After blocking business execution, continue monitoring rejected v1 requests to catch overlooked consumers or retry storms. Non-zero v1 traffic does not automatically mean the gate failed; distinguish gate-blocked requests from requests still dispatching into old handlers.

### 10.3. Rollbacks must not accidentally resurrect old endpoints

Rolling back an application build can bring back old routers or adapters. Therefore, lifecycle revisions and retirement gates must be preserved or verified as a precondition before serving traffic on a rolled-back build.

If restoring v1 is a deliberate business decision, re-evaluate controls, owners, timelines, and consumers rather than treating it as an acceptable side effect of build rollback. An existing backup deployment does not mean it is authorized to serve traffic.

Do not delete business data solely because a contract retired. API lifecycles, data retention periods, audits, and database migrations are separate decisions. Route/code cleanup must stay strictly within the approved scope of the plan.

## 11. Observe which contracts are actually served

Useful telemetry distinguishes at least the version requested by the client, the contract resolved by the server, and the gate outcome. Logging only raw URLs can miss bad path rewrites; logging only the final contract hinders tracing where ambiguous requests came from.

A data-minimized sample event:

```json
{
  "event": "API_CONTRACT_REJECTED",
  "requestedContract": "v1",
  "resolvedContract": "courses-v1",
  "reasonCode": "RETIRED",
  "policyRevision": "course-contract-policy-4",
  "consumerRef": "authenticated-client-reference",
  "correlationId": "request-correlation-reference"
}
```

Never log Authorization headers, API keys, or bodies carrying learner data just to measure version usage. Consumer identifiers must obey system data policies. If a client is unauthenticated, record unidentified status rather than trusting a self-declared client-name header.

Metrics should use a finite set of registered contract labels. Never use arbitrary client-sent version strings as unbounded labels; group unsupported values under `unsupported` and store bounded details in appropriate investigation channels.

Explainable metrics include: requests served per contract, requests blocked as retired, consumers still calling deprecated contracts, revision skew across nodes, and unexpected dispatches to retired handlers. Every alert needs an owner and corresponding operational action.

## 12. Verifiable security requirement set

| ID | Sample requirement | Acceptance evidence |
| --- | --- | --- |
| SR-VER-01 | Every deployed contract/host/route has an inventory entry, owner, audience, and lifecycle state before taking traffic | Reconcile inventory against route and deployment sources |
| SR-VER-02 | Version resolves once per published contract; missing, unsupported, and conflicting inputs have defined behavior | Missing/unknown/duplicate/conflicting selector cases over real HTTP paths |
| SR-VER-03 | No fallback to another contract upon authentication, authorization, or validation failures | Inspect gateway, adapters, and SDKs on those errors |
| SR-VER-04 | Every active contract preserves finalized tenant, object, field, and operation invariants | Security test matrix executed per contract |
| SR-VER-05 | Each deprecated contract has a replacement or end-of-life plan, migration owner, and dates | Lifecycle records and consumer mappings |
| SR-VER-06 | Deprecation/sunset metadata uses valid syntax consistent with the lifecycle registry | Header readback across every in-scope route |
| SR-VER-07 | From sunset onward, new requests for retired contracts do not dispatch into business handlers | Boundary-time tests and trace/handler evidence |
| SR-VER-08 | Retirement gates apply across all inventoried exposures, not only the primary hostname | Verify routes/hosts/regions/aliases per catalog |
| SR-VER-09 | Caches do not return wrong-contract representations or share data violating policy | Header/path variation tests and user isolation tests |
| SR-VER-10 | Deployment rollbacks do not automatically reopen retired contracts | Rollback drills and revision/gate verification |
| SR-VER-11 | Migrations do not duplicate side effects or widen permissions via compatibility adapters | Write/retry/idempotency tests and domain command checks |
| SR-VER-12 | Telemetry captures resolved contract, lifecycle decision, and revision without logging credentials | Inspect events and metric label cardinality limits |

In simple scenarios, you might cap active contracts for one API group at a maximum of two simultaneously in supported/deprecated states. This is a sample governance limit highlighting support cost, not a universal safety threshold. Supporting more contracts requires matching capacity, owners, and execution plans.

Patching SLA requirements must link to organizational risk policy and cover every active contract. Never write an SLA solely for the newest version while leaving old paths exposed to real data unpatched.

## 13. Designing test criteria

This section describes how to verify a product implementation; it does not claim the tests below were run within this lesson.

### 13.1. Resolution and lifecycle

| Case | Input/condition | Expectation per example |
| --- | --- | --- |
| V1 | Path `v1`, before deprecation | Resolves v1 if registered; applies all business controls |
| V2 | Path `v1`, from deprecation before sunset | Still served per policy, accurate migration metadata |
| V3 | Path `v1`, at exact sunset instant | Returns retired error; v1 handler not invoked |
| V4 | Path `v1`, after sunset | Remains blocked; no fallback to v2 |
| V5 | Path `v9` | Unsupported per error contract; no version guessing |
| V6 | Missing version | `API_VERSION_REQUIRED` behavior per example |
| V7 | Path present plus header/query selector | Rejected per path-only policy |
| V8 | Internal metadata source spoofed by client | Neither alters contract nor bypasses gate |
| V9 | Build rollback after retirement | Gate continues blocking new v1 requests |
| V10 | Legacy host/alias from inventory | Zero business-serving v1 paths remain outside policy |

To test V2–V4 in unit tests, inject `Clock.fixed` before, at, and after sunset rather than shifting production system clocks. In integration tests, use controlled environments and time configs while observing actual handler invocation counts.

V3 must verify equality at the boundary. Using only "after sunset" comparisons causes requests arriving at the exact boundary instant to behave differently from the published contract. Beyond logic tests, operations must monitor clock/config drift across nodes in real distributed systems.

### 13.2. Invariant matrix across v1 and v2

Prepare two tenants with learner, instructor, and admin accounts in respective scopes. For each active contract, verify:

- An actor cannot read or modify private courses of another tenant.
- Unauthorized users cannot view unpublished materials.
- Responses never output instructor-only fields outside contract and granted permissions.
- Write endpoints accept no extra sensitive fields from a broader legacy DTO.
- Credentials with wrong issuer, audience, or expiration are never accepted out of policy by a legacy adapter.
- Errors on the new contract never cause the SDK to silently switch to the old contract.

Versions do not need to return identical JSON. Shared criteria are correct permissions and business state; version-specific criteria are schemas and contract semantics. Never merge both criteria into a verbatim JSON diff check.

### 13.3. Gateways, caches, and deployments

Tests calling the service directly miss gateway path rewrites and caching. Send requests through actual client paths and confirm the server's resolved contract matches the edge selection.

When versioning via headers, interleave requests for both contracts to detect caches serving wrong representations. For private data, also verify user partitioning per cache policy. Simultaneously confirm the selected version never bypasses auth middleware or quotas.

For retirement, a `410` from the main URL is necessary yet insufficient evidence. Reconcile every exposure and confirm zero v1 handler executions occur for new requests post-deadline. If metrics show continued v1 traffic, separate gate-blocked requests from requests actually dispatched.

### 13.4. Migration and in-flight requests

Test a request accepted right before sunset and a request arriving at sunset. Outcomes must match the finalized in-flight policy rather than assuming whatever running node processes happen to do.

For asynchronous tasks, distinguish API contracts used to receive requests from queue event/command schemas. Event schemas do not automatically retire with an HTTP route; maintain policies for already-accepted work and appropriate business permission checks at execution time.

## 14. Decisions that easily leave old paths uncontrolled

**Removing v1 only from OpenAPI.** Documentation is not a router. Endpoints may still run behind legacy hosts or adapters.

**Fixing controls only in v2.** If the same data remains reachable via v1 with weaker checks, the risk surface stays open.

**Calling every change "backward-compatible."** Adding a response field can leak data; adding a request field can widen write access. Syntactic compatibility does not capture security impact.

**Setting Sunset headers without a gate.** Headers announce plans; routing/lifecycle gates actually stop dispatch past the deadline.

**Assuming official client upgrades mean zero v1 users.** Partner consumers, old mobile apps, and scheduled jobs upgrade on different timelines. Track identified usage and plan for unidentified callers.

**Using `/latest` as a fixed version.** Clients can receive a new contract after a deployment without changing requests. If such a route exists, publish clear commitments and never skip compatibility checks.

**Letting rollbacks restore all old routes.** Software rollbacks must preserve retired states or go through an intentional reopening decision.

**Treating preview environments as security exemptions.** If connected to real data or systems, apply corresponding controls and record the exposure in inventory.

## 15. Applied exercise

A platform runs API v1 on its primary host, a legacy mobile host, and a partner adapter. API v2 restructures courses, adds field-level checks, and is slated to replace v1. Currently, only the primary host carries deprecation notices.

Design a plan producing these outputs:

1. An inventory linking contracts, hosts, routes, consumers, owners, and policy revisions across all three exposures.
2. A security invariant matrix upheld across every active path during transition.
3. Version selection rules, missing/conflicting behavior, and mechanisms blocking out-of-policy fallback.
4. Deprecation/sunset milestones with syntactically valid headers and notice scope.
5. Retirement gates, in-flight request policy, and evidence v1 handlers receive zero new requests.
6. One rollback case, one cache case, and one write-migration case proving neither reopened permissions nor duplicate side effects.

Outputs must prove which contracts remain served, where, and under which controls. Safe API versioning means governing the entire lifecycle of those access paths, from launch until business processing stops completely.
