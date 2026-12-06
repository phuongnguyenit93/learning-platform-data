# Linting, Detecting Breaking Changes, and CI Verification

## 1. Why Does an OpenAPI Contract Need Quality Gates?

A REST API used by multiple clients can break even when the server compiles and runs cleanly: an endpoint changes status 201 to 200, a JSON field disappears, a pagination parameter is renamed, or an authentication scope is tightened without older clients knowing. Those changes **do not necessarily fail Java unit tests**. For partners and published SDKs, the HTTP contract matters just as much as source code.

The **OpenAPI Specification (OAS)** describes methods, URIs, parameters, media types, schemas, headers, statuses, and security schemes. Integrating OAS checks into **Continuous Integration (CI)** catches documentation errors and compatibility shifts early before merge/deploy. However, OpenAPI **cannot by itself prove** the API satisfies all REST constraints, authorizes accurately, or executes transactions idempotently.

After this lesson, learners can:

1. Distinguish **validation**, **linting**, **compatibility diffing**, and **contract/runtime testing**.
2. Classify request/response changes by backward compatibility for existing clients.
3. Design a CI pipeline with a trusted baseline, quality gates, reporting, and an exception process.
4. Connect OpenAPI to Java Spring controllers/DTOs, HTTP status codes, authentication/authorization, and consumer-driven tests.
5. Write tests that prevent schema bugs, status-code conflicts, and regressions in idempotency, pagination, and security.

**Running scenario:** OmniOrder exposes `POST /api/orders` to create orders, `GET /api/orders/{id}` to read an order, and `GET /api/orders` for pagination. A pull request updates both OpenAPI and the Spring controller. The team needs to know: *Is the document valid? Does the design follow conventions? Will it break running clients? Does runtime deliver what the spec promises?*

## 2. Four Verification Layers, Four Kinds of Findings

| Layer | Question | Tools/Techniques | What It Cannot Conclude |
|---|---|---|---|
| **Validate OAS** | Are YAML/JSON and OpenAPI structure valid? | Parsers, schema validation, `$ref` checks | Whether HTTP runtime works |
| **Lint OAS** | Does it follow organizational design and security conventions? | Rule engines, style guides, custom rules | Absence of breaking changes |
| **Diff compatibility** | Does the candidate break consumers of the released version? | Semantic OpenAPI diffs, consumer reviews | Absence of hidden behavioral changes |
| **Contract/runtime tests** | Does the live server return right schemas/statuses/headers/permissions? | MockMvc, integration, provider/consumer tests | Every REST constraint satisfied |

**Never substitute one layer for another.** A parseable YAML file can still omit 401 documentation. A lint-clean file can still delete a published endpoint. A diff reporting no breaking changes can still hide a GET silently mutating data. A passing contract suite can still miss cross-tenant leaks if negative tests are absent.

### 2.1. Recommended CI Flow

**Pull request → validate → lint → diff baseline → test runtime/security → review → publish versioned artifact.** Independent jobs can run in parallel, yet nothing should publish if mandatory gates fail; intentional breaking changes require migration plans and approval.

## 3. Document Validation: Valid Before "Correct"

OpenAPI is commonly written in YAML, yet **valid YAML does not equal valid OpenAPI**. Consider this excerpt:

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /api/orders/{orderId}:
    get:
      operationId: getOrder
      responses:
        '200':
          description: Order representation
~~~

Structurally, this might pass basic OAS parsing depending on remaining fields, yet it **omits the `orderId` path parameter** and has no payload schema. A good validator/linter flags missing or mismatched parameter declarations per OAS rules and style guides. If the real document contains a `$ref` to a missing component, validation must block it immediately.

Minimum checks:

- **YAML/JSON parsing:** indentation, brackets, scalar types, duplicate keys. Some YAML parsers silently accept duplicate keys and keep the last one, so configure policies rejecting duplicate keys.
- **OAS version:** know whether the file is 3.0.x or 3.1.x; JSON Schema and nullability syntax differ.
- **Required fields:** `openapi`, `info`, `paths` or document-appropriate sections, operation `responses`, and required path parameters.
- **References:** `$ref` targets valid objects, no tool-breaking cycles, no references to deleted components.
- **Types and syntax:** HTTP status response keys, media types, parameter locations, schema keywords/formats.
- **Uniqueness:** unique `operationId` when used for SDK generation; non-conflicting path templates.

**Practice:** run validators on bundled/resolved specs if downstream tools expect single files, while still validating source files. When resolving external `$ref`s, never let PRs arbitrarily fetch untrusted URLs or leak CI tokens.

### 3.1. Choosing Tools by Version

Ecosystems typically offer **Spectral** or equivalents for linting, **OpenAPI parsers/validators** for document checks, and **oasdiff/openapi-diff** for version comparisons. Exact names, CLI flags, and OAS 3.1 support vary by version; **pin dependency/tool versions in CI**, verify against tool docs, and test a concrete fixture before making it a gate.

**A passing linter does not prove a complete contract**: default rulesets often miss organization-specific rules for pagination, auth, or idempotency.

## 4. Linting: Turning Style Guides into Enforceable Rules

Linting helps teams maintain a consistent API design language. Common rule categories:

| Category | Example Rule | Suggested Severity |
|---|---|---|
| **Naming & docs** | Unique `operationId`; `summary`/`description` on operations | Error or warning based on impact |
| **URI & method** | Clear resource URIs; documented path params; no side-effecting GETs | Business review; lint catches obvious patterns |
| **Request/response** | Primary responses have schemas and media types; 204/304 declare no body | Error |
| **Error statuses** | Document 400/401/403/404/409/412/422 where an endpoint can emit them | Conditional rules by endpoint type |
| **Security** | Security schemes and per-operation permissions declared; no accidentally public private endpoints | Error + runtime security tests |
| **Pagination** | Collection GETs declare `limit`/`cursor` or clear policy | Error/warning per org standards |
| **Versioning** | Avoid ambiguous schema names; maintain changelog/deprecation policy | Warning/review |
| **Schema quality** | Define `required`, type/format, enums, examples, deprecated fields | Error for data bugs; warning for docs |

Do not force every operation to declare **all** 4xx statuses when an endpoint cannot produce them. Rules should be **context-aware**: private endpoints need auth docs; creation endpoints often need `201 + Location`; conditional GET/HEAD endpoints may publish 304 without forcing it everywhere.

### 4.1. Errors and Warnings Do Not Carry Equal Weight

One way to organize severities:

- **Error:** invalid spec; deleting required schemas; missing security on private endpoints; 204 response with a body; duplicate `operationId`.
- **Warning:** missing practical examples, unclear descriptions, non-standard naming that does not break contracts.
- **Information:** hints for consistency or SDK ergonomics.

Start with a small, **reliable** ruleset; high false-positive rates cause teams to ignore warnings. For legacy repos, establish a baseline of existing violations and block **new errors**, then pay down debt over time. Never turn severe security gaps into permanent baseline debt.

### 4.2. Illustrative Ruleset Example

Example rule config in a Spectral-style linter syntax (shown **inline** for reference, not saved as a separate file):

~~~yaml
extends:
  - spectral:oas
rules:
  operation-operationId: error
  operation-description: warn
  require-get-summary:
    description: GET operations should explain their purpose
    severity: warn
    given: $.paths[*].get
    then:
      field: summary
      function: truthy
~~~

**Limitation:** built-in rule names and JSONPath selectors can vary by installed Spectral/ruleset version; this snippet illustrates **configuration intent**. Test with your pinned version and fixtures before making it a gate. Never copy an unverified selector assuming it covers every operation, especially with path-item `$ref`s.

### 4.3. Semantic Rules Cannot Be Written as Simple Regexes

For instance, `GET /api/orders/{id}/cancel` likely has side effects; a linter might warn on the path name, yet cannot prove the server actually cancels orders. Conversely, `POST /api/reports/generate` can be a valid business operation. **REST is an architectural style**, while OpenAPI linting checks descriptions; use-case reviews and runtime tests remain essential.

For subtle bugs like "GET returns private data with `Cache-Control: public`", some headers are set at the gateway. Linters cannot inspect system-wide policies missing from the spec.

## 5. Breaking Changes Break Promises to Legacy Clients

For backward compatibility checks, adopt this perspective: **clients built against the published contract** continue sending old requests and parsing old responses. If the new version prevents those clients from working as before, the change is likely *breaking*.

Common practical rules:

- **Server input (requests):** widening what is accepted is usually more compatible; tightening conditions can break clients.
- **Server output (responses):** never remove what clients are entitled to expect; when adding new values/shapes, assess whether old clients handle them.
- **Behavior beyond schemas:** status codes, permissions, headers, pagination, idempotency, latency, and link availability are all part of the contract.

### 5.1. Request Change Matrix

| Request Change | Preliminary Assessment | Reason |
|---|---|---|
| Delete path or HTTP method | **Breaking** | Old clients can no longer call it |
| Rename path/query/header parameter | **Breaking** | Old requests stop matching |
| Add a **required** field/parameter | **Breaking** | Old clients do not send it |
| Change request field from integer to string | **Breaking** | Old payloads may be rejected |
| Raise `minimum`, lower `maximum`, restrict accepted enum | **Breaking** | Shrinks valid input domain |
| Change required field to optional | Usually compatible | Old requests remain valid |
| Add optional request field | Usually compatible | Old requests need no change |
| Add new request media type while keeping old one | Usually compatible | Does not reject old requests |
| Make previously optional `Idempotency-Key` header required | **Breaking** | Old clients omit the header |
| Tighten authentication/scopes | **Potentially breaking** | Existing tokens/permissions become insufficient |

### 5.2. Response Change Matrix

| Response Change | Preliminary Assessment | Reason |
|---|---|---|
| Remove a schema-promised field | **Breaking**, especially if required | Old clients depend on the field |
| Change data type from string to number | **Breaking** | Old deserializers/logic may fail |
| Allow `null` on a previously always-present field | **Potentially breaking** | Old clients may skip null checks |
| Add optional response field | Usually compatible | Tolerant clients ignore unknown fields |
| Add returned enum value | **Potentially breaking** | Exhaustive switches / closed-enum SDKs fail |
| Remove returned enum value | Usually parser-safe, needs review | Clients may have business logic tied to that value |
| Replace `201 + Location` with `200` without `Location` | **Breaking** | Clients depend on status/hypermedia |
| Drop `Content-Type` or switch media type | **Breaking** | Clients cannot parse body |
| Change JSON body to empty (`204`) | **Breaking** | Clients expect data |
| Add valid status `202` for same operation | **Potentially breaking** | Clients must handle pending state |
| Add secret field to response | **Do not evaluate compatibility alone** | Becomes a security vulnerability |

**"Usually compatible" does not mean guaranteed safe.** Generated SDKs can reject unknown fields, custom enum deserializers can fail on new values, and many consumers are not tolerant readers. Diff tools should emit *signals for review* rather than acting as the sole arbiter.

### 5.3. Minimal Example: Adding a Required Request Field

Published contract:

~~~yaml
CreateOrderRequest:
  type: object
  required: [customerId, items]
  properties:
    customerId:
      type: string
    items:
      type: array
      items:
        $ref: '#/components/schemas/OrderItem'
~~~

In a PR, someone adds:

~~~yaml
CreateOrderRequest:
  type: object
  required: [customerId, items, promotionCode]
  properties:
    customerId:
      type: string
    items:
      type: array
      items:
        $ref: '#/components/schemas/OrderItem'
    promotionCode:
      type: string
~~~

An old client still sends:

~~~http
POST /api/orders HTTP/1.1
Content-Type: application/json
Authorization: Bearer <test-token>

{"customerId":"cus-17","items":[{"sku":"BOOK-01","quantity":1}]}
~~~

If the new server rejects requests missing `promotionCode`, the API **broke compatibility**. Safer extensions make `promotionCode` **optional** with a defined business default, or roll out a new version with a migration plan.

### 5.4. Example: Changing a Response Enum

The old contract only returned **PENDING_PAYMENT**, **CONFIRMED**, **CANCELLED**. The new version adds **PAYMENT_REVIEW**. A client using a switch without a default branch can crash even though OAS only "added an enum value".

Recommended steps:

1. Check whether consumer SDKs/apps handle **unknown values**.
2. Consider offering compatibility states or versioning.
3. Update changelogs and consumer contract tests.
4. Ensure UIs never infer "unknown = payment succeeded".

Changing the meaning of an existing value—for example, `CONFIRMED` previously meant paid and now only means order received—does **not even show up in a schema diff**. Business review is mandatory.

## 6. Diffing Is More Than Comparing YAML Lines

Text diffs help during review, yet create noise when:

- Reordering properties or reformatting YAML.
- Extracting schemas into `components` with `$ref`.
- Renaming internal components without altering wire schemas.
- Splitting a large file into multiple files whose bundle yields the same contract.

**Semantic OpenAPI diffing** compares published surface behavior: paths/methods, parameters, media types, schemas, statuses, security, and constraints. Tools typically classify diffs as **breaking**, **non-breaking**, or **potentially breaking** depending on the ruleset.

However, results depend on tool versions, `$ref` resolution, JSON Schema semantics, and how tools interpret compositions like `oneOf`/`anyOf`/`allOf`. No single tool proves full compatibility in a distributed system.

### 6.1. Choosing the Real Published Baseline

Compare:

~~~text
base = contract currently serving production/partner clients
candidate = contract built from the pull request
~~~

Do not blindly pick "the YAML file on `main` today" if `main` has unreleased changes or multiple API versions are active concurrently. A reliable baseline should be an **immutable release/versioned artifact** with a clear checksum/tag and provenance. In CI, the baseline source must be authenticated so a PR cannot tamper with it to pass the gate.

If v1 and v2 run in parallel, diff candidate v1 against **released v1**, not v2.

### 6.2. Analyzing Results by Request/Response Direction

A diff report might state:

~~~text
BREAKING:
  POST /api/orders:
    requestBody.application/json:
      new required property: promotionCode

POTENTIALLY BREAKING:
  GET /api/orders/{id}:
    response.status enum value added: PAYMENT_REVIEW

NON-BREAKING:
  GET /api/orders/{id}:
    optional response property added: displayLabel
~~~

This is an **illustrative report format**, not guaranteed output from a specific CLI. PR reports should include **operation path, schema location, change kind, severity, baseline version, and migration path**.

### 6.3. Changes That Diffs Rarely Catch

| Actual Change | Why OAS Diff May Miss It | Evidence Needed |
|---|---|---|
| GET unexpectedly writes state or calls payment | OAS describes interfaces, not side effects | Integration tests, domain review |
| POST retry with same `Idempotency-Key` creates two orders | Header declaration stays identical | DB concurrency/failure-injection tests |
| GET list caps at 10 items instead of `limit=50` | Response schema stays unchanged | Pagination integration tests |
| Default query sort switches to another field | Not all semantics live in schemas | Consumer tests, changelog |
| Tenant A reads Tenant B's resource | OAS security declaration does not enforce ACLs | Authorization tests |
| Gateway CORS/cache policy changes | Usually absent from OAS source | Environment/infrastructure tests |
| Spike in 504s due to slow queries | Contract schema stays intact | Performance/SLO regressions |

Hence **diff gates + runtime contract tests + human review** form an essential combination. Never "edit the spec to match a production bug" without discussing impact and compatibility ownership.

## 7. Building an End-to-End CI Pipeline

### 7.1. Artifacts Needed

Suppose a project keeps a contract document for Orders API:

~~~text
contracts/orders-v1.yaml          # candidate from PR
contracts/baselines/orders-v1.yaml # released version, read-only in CI
contracts/ruleset.yaml            # approved lint ruleset
~~~

This is an **illustrative lesson file layout**, not a requirement to create or modify files outside this Markdown article. In practice, baselines come from an API registry or checksum-verified release artifact rather than a copy in the same PR branch that could be edited.

Quality steps:

1. **Build candidate:** if code-first, emit OpenAPI from a controlled build/run; if design-first, bundle source docs for verification.
2. **Validate:** verify structure and references; fail on parse/schema errors.
3. **Lint:** run pinned ruleset, compute severities, report locations.
4. **Diff:** compare against the baseline for the supported version; block unauthorized breaking changes.
5. **Build/test Java/Spring:** compile, run unit tests, MockMvc, DB/auth integration tests, and negative cases.
6. **Semantic review:** API owners/consumers review logic machines cannot check.
7. **Publish:** attach contract artifact to the same commit/build/release with a changelog.

Validate/lint/diff jobs can run in parallel with build/test to save CI time. Whenever any required job fails, the merge gate must fail **the entire quality gate**.

### 7.2. Reference CLI Commands

A pipeline using installed, **version-pinned** tools might look like:

~~~bash
# 1. Lint / check OAS rules
npx @stoplight/spectral-cli lint contracts/orders-v1.yaml \
  --ruleset contracts/ruleset.yaml

# 2. Detect breaking changes against released baseline
oasdiff breaking \
  contracts/baselines/orders-v1.yaml \
  contracts/orders-v1.yaml

# 3. Run Spring API execution tests
./gradlew test
~~~

**This is an illustrative command sequence**, not commands executed against the learner's repository. It assumes Spectral, `oasdiff`, and JDK/Gradle are installed and version-pinned with compatible rulesets; exact flags depend on tool versions. On non-Unix platforms, wrapper syntax and paths differ. In real pipelines, add a dedicated OAS validator if the linter does not cover all syntax and reference checks.

Never let **`npx` fetch an unpinned latest version** on every run; avoid CI passing yesterday and failing today on the exact same commit due to upstream tool updates. Ensure tools come from trusted, pinned sources and baselines never depend on untrusted PR edits.

### 7.3. Quality Gate Pseudocode

~~~text
candidate = buildOrLoadCandidateContract()
baseline  = fetchVerifiedPublishedContract(api="orders", major=1)

validate(candidate)          # parse, refs, OAS structure
lint(candidate, ruleset)     # conventions, policy

diff = compareSemantics(baseline, candidate)
if diff.containsBreakingChange():
    requireApprovedMigrationOrFail(diff)

runSpringContractTests(candidate)
runSecurityAndFailureTests()
publishOnlyAfterMergeAndReleaseApproval()
~~~

Step ordering may vary; what must hold is a **trusted baseline source** and **preventing a PR branch from overwriting the baseline to produce an empty diff**. Reports should also surface changes classified as non-breaking so consumers spot new enum or response values.

### 7.4. Gates for Legacy Repositories

For legacy APIs with existing warnings, block **structural errors and new lint errors**, use a controlled warning baseline, and burn down debt gradually; continue blocking breaking changes and fix critical auth/PII issues immediately. Every exception needs an owner and expiration date—never an indefinite waiver.

## 8. Java/Spring: Keeping Docs and Controllers Aligned

Suppose the published contract states **`POST /api/orders`** accepts `customerId` and `items` and returns `201 + Location`; GET requires authentication and returns only orders authorized for the caller.

Abbreviated implementation:

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import java.net.URI;
import java.util.List;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

record ItemInput(@NotBlank String sku, @Min(1) int quantity) {}
record CreateOrderInput(
        @NotBlank String customerId,
        @NotEmpty List<@Valid ItemInput> items) {}
record OrderView(String id, String status, long totalAmount) {}

interface OrdersUseCase {
    // Enforce authz, tenant constraints, and idempotency in service.
    OrderView create(
            Authentication caller, String key, CreateOrderInput input);
    OrderView readVisible(Authentication caller, String orderId);
}

@RestController
@RequestMapping("/api/orders")
class OrdersController {
    private final OrdersUseCase orders;

    OrdersController(OrdersUseCase orders) {
        this.orders = orders;
    }

    @PostMapping(consumes = "application/json",
                 produces = "application/json")
    ResponseEntity<OrderView> create(
            @RequestHeader("Idempotency-Key") String key,
            @Valid @RequestBody CreateOrderInput input,
            Authentication caller) {
        OrderView created = orders.create(caller, key, input);
        return ResponseEntity
                .created(URI.create("/api/orders/" + created.id()))
                .cacheControl(CacheControl.noStore())
                .body(created);
    }

    @GetMapping(path = "/{id}", produces = "application/json")
    ResponseEntity<OrderView> get(
            @PathVariable String id, Authentication caller) {
        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(orders.readVisible(caller, id));
    }
}
~~~

This is an **illustrative fragment** that will not run without `OrdersUseCase`, persistence, Spring Security configuration, exception handling, and tests. `@Valid` validates DTOs; it **does not guarantee** tenant permissions or idempotency. Spring defaults to 400 for certain validation errors; if OAS promises 422, configure appropriate exception mappings and test them.

### 8.1. How to Detect Drift

- **Design-first:** verify real controllers against the approved spec: every path/method, response status, `Content-Type`, error schema, header, and field type.
- **Code-first:** generate OpenAPI from controllers/annotations, diff against the baseline artifact, and review changes. Generators can miss error statuses or semantics handled by global advice or gateways.
- **Contract testing:** invoke real HTTP endpoints or MockMvc and assert responses. Never equate annotation metadata with runtime behavior.

Example developer mistake:

~~~java
// Violates contract if 201 + Location was published:
return ResponseEntity.ok(created);
~~~

The code compiles and business unit tests may stay green, yet clients expecting 201 or `Location` break. **Contract tests must catch this.**

### 8.2. MockMvc Tests for Status, Headers, and Body

JUnit MockMvc snippet assuming configured principal, mocked `OrdersUseCase`, and test data:

~~~java
mockMvc.perform(post("/api/orders")
        .with(jwt())
        .header("Idempotency-Key", "intent-001")
        .contentType("application/json")
        .content("""
            {"customerId":"cus-17",
             "items":[{"sku":"BOOK-01","quantity":2}]}
            """))
    .andExpect(status().isCreated())
    .andExpect(header().string(
        "Location", startsWith("/api/orders/")))
    .andExpect(jsonPath("$.id").exists())
    .andExpect(jsonPath("$.status").isString())
    .andExpect(jsonPath("$.totalAmount").isNumber());
~~~

Matchers and `jwt()` require static imports/setup from Spring Test, Spring Security Test, and Hamcrest. **Checking JSON with a few `jsonPath` assertions is not enough** when contracts have branches or complex optional/required fields: add schema-based tests or varied payload sizes.

If clients rely on POST retries after lost responses, integration tests must use **real DB transactions and unique keys** to prove a second order is never created. You cannot verify idempotency merely by seeing `Idempotency-Key` in OpenAPI.

### 8.3. HTTP Errors and Problem Details

When the contract specifies `application/problem+json` error responses, the server must actually return a matching structure, for example:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/idempotency-conflict",
  "title": "Idempotency key conflict",
  "status": 409,
  "detail": "This key has already been used for a different request",
  "code": "IDEMPOTENCY_KEY_REUSED"
}
~~~

The **`code`** field is an API-defined extension, not a mandatory Problem Details (RFC 9457) member. Tests must check status/MIME type, stable error codes, and verify messages never leak stack traces, payment details, or PII. Never turn all 4xx/5xx into HTTP 200 with `success=false` just to make frontend parsing easier.

## 9. Security and Quality Gates for Changes Invisible in Schemas

Suppose a PR leaves `GET /api/orders/{id}` and the `Order` schema untouched, yet drops the tenant filter in the repository. **Both linting and OpenAPI diff can pass green**, while Tenant A reads Tenant B's orders. Therefore CI must test runtime behavior:

- **401:** missing, invalid, or expired tokens are rejected.
- **403/404:** unauthorized reads/writes are blocked; prevent ID enumeration per policy.
- **Field security:** responses never leak PII, secrets, or internal notes outside caller permissions.
- **Caching:** private responses are never served to another user by shared caches.
- **Idempotency/rate limits:** retries do not duplicate transactions, and 429/503 responses obey the contract.

If a PR tightens scope from `orders.read` to `orders.admin`, review consumer impact and resource authorization accuracy. In OpenAPI, `securitySchemes` **do not create real security filters**; Spring/gateway tests are mandatory.

## 10. Handling Intentional Breaking Changes

When diffs report breaking changes, do not block all evolution forever. Require a **migration decision** documenting: affected endpoints/schemas, active consumers, rationale, compatibility plan (keeping old version/parallel run/adapters), deprecation and sunset dates where applicable, owner, and approvers.

Quality-gate exceptions must be **scoped and time-bound**—for example, allowing removal of a response field only on internal API v2 after all consumers have upgraded—never disabling global rules across all APIs. Store baselines and reports with each build for auditing.

In CI for PRs from untrusted sources, **never expose production secrets to lint/test jobs**, never let arbitrary `$ref`s make pipelines probe internal endpoints, pin tool/action dependencies, and restrict artifact write permissions.

## 11. Practice Exercises

**Exercise 1 — Classifying changes.** A new version adds request property `promotionCode` to `required`, changes response `totalAmount` from integer to string, and adds optional `displayLabel`. **Answer:** The first two are **breaking**; the last is **usually compatible** if clients tolerate extra fields.

**Exercise 2 — Is linting enough?** The OAS file is valid with unique `operationId`s, yet `GET /orders/{id}` returns another tenant's data. **Answer:** No. Test permissions at runtime/query level; declaring `bearerAuth` or passing a linter does not guarantee authorization.

**Exercise 3 — Picking the baseline.** Branch `main` already holds unreleased v2 API changes; production still runs v1. Which version should a PR targeting v1 diff against? **Answer:** The **released, still-supported v1** artifact, not `main`/v2.

**Exercise 4 — Enum changes.** Adding `PAYMENT_REVIEW` to response `status` passes the diff tool as non-breaking. Can we merge immediately? **Answer:** Check exhaustive switches/closed-enum SDKs in clients, add fallbacks and contract tests, and review business behavior.

**Exercise 5 — Drift in Spring.** OAS promises order creation returns `201 + Location`; the controller is changed to return `200` with no `Location`. **Answer:** Java builds may stay green, yet contract tests must fail; fix the implementation or discuss migration before altering the contract.

## 12. Checklist and Conclusion

- [ ] Candidate OAS parsed/validated for exact version, `$ref`, and parameters?
- [ ] Lint ruleset pinned, error/warning levels clear, with assigned owners?
- [ ] Diffed against the **published artifact** of the matching API version?
- [ ] Checked both requests and responses, statuses/headers/media types, security, and enums?
- [ ] Reviewed semantic changes outside OAS such as pagination, idempotency, and side effects?
- [ ] MockMvc/integration/consumer tests verify real HTTP and tenant permissions?
- [ ] Breaking changes have migration/versioning plans, notices, and approved exceptions?
- [ ] CI prevents PRs from modifying baselines, fetching untrusted `$ref`s, or exposing production secrets?
- [ ] Contract published alongside the exact verified build/release after gates pass?

**Conclusion:** **Validation** checks structure, **linting** enforces conventions, **semantic diffing** surfaces compatibility risks, and **contract/security tests** verify runtime. Combine CI, released baselines, and human review to evolve APIs safely; no tool replaces real HTTP testing.
