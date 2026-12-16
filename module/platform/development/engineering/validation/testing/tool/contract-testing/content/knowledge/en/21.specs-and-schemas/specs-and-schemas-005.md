# Checking OpenAPI Changes for Potential Compatibility Breaks

## 1. Why Check OpenAPI Diffs Before Releasing?

OpenAPI describes an HTTP API through paths, operations, parameters, request bodies, responses, schemas, headers, and security requirements. When a provider modifies its OpenAPI file, the change can directly affect integrating consumers: clients may no longer reach the endpoint, requests may be rejected, responses may fail deserialization, or auto-generated client code may fail to compile.

A pull request might change only a few lines of YAML yet introduce a breaking change. For example:

- Removing `GET /products/{id}`.
- Changing parameter `id` from `path` to `query`.
- Adding a required request field that older consumers do not send.
- Removing a response field that consumers read.
- Changing the type of `available` from `boolean` to `string`.
- Removing a `404` response that consumers handle.
- Changing a security scheme so older requests are no longer authenticated.

Conversely, not every OpenAPI change is breaking. Adding an independent operation or adding an optional response field is often compatible with many consumers, though it still depends on client deserialization, generators, and unknown-field policies.

**Checking OpenAPI compatibility means comparing the new specification against a released baseline, classifying changes by consumer impact, and requiring appropriate evidence before deployment.** Do not rely solely on viewing a text diff or concluding compatibility just because the YAML parses cleanly.

In the `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` module, OpenAPI diffing complements Pact, Pact Broker, and Spring Cloud Contract:

- OpenAPI describes the API surface and data structures.
- Diff tools detect structural/semantic changes with breaking potential.
- Consumer contract tests confirm which interactions consumers actually use.
- Provider verification confirms the Spring application emits conforming responses.
- Pact Broker or an equivalent release workflow reconciles active versions before deployment.

After this lesson, you will be able to:

1. Choose the right OpenAPI baseline for comparison.
2. Identify breaking changes in paths, methods, parameters, requests, responses, schemas, enums, and security.
3. Distinguish structural changes from real-world compatibility impacts.
4. Use static diffs alongside consumer/provider contract tests.
5. Integrate breaking-change checks into pull requests and CI/CD.
6. Plan migrations when an API must make an incompatible change.

## 2. The Baseline Must Represent the API Consumers Use

A diff is only meaningful when both sides being compared are right:

- **Baseline:** the OpenAPI of the released API version or the version chosen as the compatibility anchor.
- **Candidate:** the OpenAPI produced from the commit under review, ready for release.

For example:

| Version | Identifier | Meaning |
|---|---|---|
| Baseline | `product-provider` release `v1.8.0` | Specification already released to consumers |
| Candidate | Commit `a81c4e2` | Specification after the change under review |
| Running consumer | `checkout-service@c-204` | Application that may still call the `v1.8.0` API |
| New consumer | `checkout-service@c-219` | Build updated to use the new changes |

Do not compare a candidate against an OpenAPI file from an arbitrary development branch if that branch already contains unreleased changes. Do not use `latest` as a baseline because its contents can shift between CI runs.

### Choosing a Baseline by Release Policy

An organization may select one of these anchors:

- The most recent officially released OpenAPI version.
- The version currently running in production.
- The version pinned by a specific consumer in its dependencies/client generation.
- The set of still-supported versions if the provider maintains multiple API major versions.

If API versions `v1` and `v2` coexist, compare a `v1` candidate against the `v1` baseline rather than accidentally diffing against `v2` and overlooking older consumers.

### Storing Immutable Baselines

OpenAPI specifications can be stored via Git tags, release artifacts, or a spec registry. What matters:

1. Clear version or commit identifier.
2. Baseline contents are never overwritten.
3. CI knows which baseline the candidate is compared against.
4. Test reports record both identifiers.
5. Diffs can be re-run during incident investigations.

A diff that omits the baseline commit/version is hard to explain weeks later, especially when multiple releases occur in parallel.

## 3. Reading OpenAPI as a Structured Contract

Condensed OpenAPI 3 example:

```yaml
openapi: 3.0.3
info:
  title: Product API
  version: 1.8.0
paths:
  /products/{id}:
    get:
      operationId: getProduct
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Product found
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Product'
        '404':
          description: Product not found
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ApiError'
components:
  schemas:
    Product:
      type: object
      required: [id, name, available]
      properties:
        id:
          type: string
        name:
          type: string
        available:
          type: boolean
    ApiError:
      type: object
      required: [code]
      properties:
        code:
          type: string
        message:
          type: string
```

An OpenAPI contract is more than a list of fields. All of the following can affect consumers:

- Paths and HTTP methods.
- Path/query/header/cookie parameters.
- Required/optional, nullable, and default settings.
- Request bodies and content types.
- Response statuses, headers, and bodies.
- Schema types, formats, enums, ranges, patterns, and composition.
- Security schemes and security requirements.
- Server URLs, operation IDs, tags, and metadata used by client generators.

A good diff tool understands OpenAPI structure and `$ref` references rather than merely diffing YAML lines. Still, the tool requires policies and consumer context to classify every change accurately.

## 4. Breaking Changes in Paths, Methods, and Parameters

### Removing a Path or Operation

Baseline has:

```yaml
paths:
  /products/{id}:
    get:
      operationId: getProduct
```

Candidate removes the path or the `get` operation. Consumers calling the endpoint will receive `404`/`405` or fail to generate clients from the new spec.

This is typically a breaking change for any consumer already using that operation.

### Changing the HTTP Method

Changing `GET` to `POST` makes older requests incompatible. Even if the response body remains identical, consumers sending `GET` will no longer be handled as before.

### Changing Parameter Location

Baseline:

```yaml
parameters:
  - name: id
    in: path
    required: true
    schema:
      type: string
```

Candidate changes `in: path` to `in: query` or renames the parameter. Older consumers still construct `/products/sku-42`, while the new provider expects `/products?id=sku-42`.

### Adding a Required Parameter

Adding a query or header parameter with `required: true` can cause older requests lacking that information to be rejected. This is a potentially breaking change even though the operation still exists.

Adding an optional parameter is usually lower risk, yet you must still verify that the server handles older requests as before.

### Changing Parameter Type or Constraints

For example:

- `id` changed from `string` to `integer`.
- `pageSize` previously had `maximum: 100` and candidate lowers it to `20`.
- Product code pattern no longer accepts valid legacy IDs.
- Parameter changed from optional to required.

Changes that narrow the set of accepted requests can break consumers.

## 5. Breaking Changes in Request Bodies

The request body is data sent by the consumer to the provider. The following changes often carry breaking risk:

| Change | Impact |
|---|---|
| Adding a new property to `required` | Older consumers not sending it will be rejected |
| Removing a property consumers send that provider no longer accepts | Older requests may fail or lose data |
| Changing property type | Serialization/deserialization is no longer compatible |
| Narrowing an enum | Consumers may send previously valid values now rejected |
| Increasing `minLength`, `minimum`, or adding `pattern` | Previous valid request values may become invalid |
| Changing content type | Clients sending old media types may get `415` |
| Making request body `required` | Older requests without a body are rejected |

Baseline example for creating an order:

```yaml
CreateOrderRequest:
  type: object
  required: [productId, quantity]
  properties:
    productId:
      type: string
    quantity:
      type: integer
      minimum: 1
    note:
      type: string
```

Candidate makes `currency` required:

```yaml
CreateOrderRequest:
  type: object
  required: [productId, quantity, currency]
  properties:
    productId:
      type: string
    quantity:
      type: integer
      minimum: 1
    currency:
      type: string
      enum: [VND, USD]
    note:
      type: string
```

Older consumers only send `productId` and `quantity`; their requests no longer satisfy the new schema. Adding an optional field with a server-side default is usually a safer extension, if business rules permit.

### Adding Required vs. Adding Optional Are Not the Same

In JSON Schema/OpenAPI, a property listed under `properties` is not automatically mandatory. Only the `required` array specifies which properties must be present.

For consumer-generated requests, adding a required property is generally breaking. Adding an optional property can be compatible if the provider accepts older requests and server logic applies a sensible default.

Do not rely solely on diffing the `required` lines; verify how the provider actually handles older payloads using consumer/provider tests.

## 6. Breaking Changes in Response Bodies

The response is data sent by the provider to the consumer. Consumers typically read only part of a schema, yet removing or altering a field by the provider can break clients.

| Change | Consumer risk |
|---|---|
| Removing a published property | Clients reading that field may see null/missing or fail |
| Changing type | JSON mappers/client models may fail deserialization |
| Renaming a property | Clients cannot find the old key |
| Changing a required field to optional | Consumers may stop receiving a field assumed always present |
| Narrowing an enum | Consumers may encounter undocumented values or stop seeing old ones |
| Narrowing numeric/string constraints | Previously valid values may disappear |
| Removing a response status | Consumers lose an outcome their logic handles |
| Changing content type | Client parsers may fail to process the response |

Baseline example:

```yaml
Product:
  type: object
  required: [id, name, available]
  properties:
    id:
      type: string
    name:
      type: string
    available:
      type: boolean
```

Candidate removes `available` or changes it to:

```yaml
available:
  type: string
  enum: ["YES", "NO"]
```

Consumers reading a boolean will no longer be compatible. A transition period can introduce a new `availabilityStatus` field while retaining the old field until consumers have migrated.

### Is Adding a Response Field Always Safe?

No. Adding an optional property is generally compatible with clients that ignore unknown fields. However, some client generators or JSON mappers configured strictly may reject unknown properties. With enums, adding a new value can also break consumers using exhaustive switches or strict enum deserializers.

Therefore, treat static diff classification as an investigation signal; check how consumers actually parse responses and their unknown-field/unknown-enum policies.

## 7. Enums, Unions, Nullability, and Composition

### Enums

Baseline:

```yaml
status:
  type: string
  enum: [PENDING, CONFIRMED, CANCELLED]
```

Narrowing an enum by removing `CANCELLED` can prevent consumers from sending/receiving previously valid values. Adding `REFUNDED` poses risks for consumers not supporting the new value.

For response enums, adding values is generally treated as potentially breaking for clients using exhaustive handling. For request enums, the provider must consider whether accepting extra values has business or security impacts.

### Nullable and Optional Are Two Distinct Concepts

- Optional: the property may be absent.
- Nullable: the property may be present with JSON value `null` (per the active dialect/schema).

Changing from optional to required can force consumers to send the field. Changing from nullable to non-null can invalidate older payloads containing `null`.

OpenAPI 3.0 commonly uses `nullable: true`; OpenAPI 3.1 relies on JSON Schema dialects where unions with `null` are expressed differently. Do not copy syntax between 3.0 and 3.1 without checking the `openapi` version and toolchain.

### `allOf`, `oneOf`, and `anyOf`

Schema composition changes can affect client generators and validators:

- `allOf`: data must satisfy all combined schemas.
- `oneOf`: must match exactly one branch per validator semantics.
- `anyOf`: may match one or more branches.
- `discriminator`: assists subtype selection in certain polymorphic models.

Adding a branch to `oneOf` can cause a payload that previously matched one branch to match multiple branches or cause generated clients to alter deserialization. Never classify composition changes solely by added/removed line counts; use validators and representative test payloads.

## 8. Response Statuses, Headers, and Security Are Also Contracts

### Removing Published Status Codes

Consumers may handle statuses individually:

- `200`: successful result.
- `201`: resource created.
- `202`: request accepted for asynchronous processing.
- `204`: success with no body.
- `400`: invalid request.
- `401`/`403`: authentication/authorization.
- `404`: not found.
- `409`: conflict.

If the provider drops `404` from OpenAPI or starts returning `200` with an error body, consumers may branch incorrectly. Static diffs detect removed responses; provider verification and integration tests verify runtime status.

### Headers

Removing or changing the semantics of headers such as `ETag`, `Location`, `Retry-After`, `Content-Type`, or correlation headers can impact consumers. Undocumented internal headers are not necessarily API breaking changes; committed headers relied upon by consumers are.

### Security

Changing `securitySchemes` or adding mandatory security requirements can cause older requests to receive `401`/`403`. Inspect:

- Scheme (Bearer, API key, OAuth2, mutual TLS).
- Required scopes/roles per operation.
- Global security vs. operation-level overrides.
- Credential location (header/query/cookie).

Changing a security policy may be a valid security improvement, yet it still requires consumer coordination. Do not overlook it just because request/response schemas remained unchanged.

## 9. `operationId` and Changes Affecting Generated Clients

`operationId` is commonly used as the method name in auto-generated client code. Changing `getProduct` to `findProduct` may not alter HTTP wire behavior, yet regenerated clients can change method signatures/names and break consumer compilation.

Similarly:

- Changing tags can change API class groupings.
- Changing schema/component names can change generated model names.
- Changing server URLs can alter default endpoints.
- Changing parameter names can change generated client method parameters.

Therefore, distinguish:

1. **Wire compatibility:** do requests/responses still work over the network?
2. **Source compatibility:** does consumer code using generated clients still compile?
3. **Behavioral compatibility:** do consumers still receive the expected semantics and outcomes?

A change can be non-breaking at the wire level yet breaking at the generated-client source level. If consumers pin generated clients, add compile tests or inspect client artifact diffs.

## 10. Using an OpenAPI Diff Tool to Detect Structural Changes

OpenAPI diff tools read two specifications and analyze changes across paths, operations, parameters, schemas, responses, and security. Some tools offer a mode reporting only breaking changes; others provide detailed reports with severity levels.

Common example tools:

- `oasdiff`: compares OpenAPI documents and detects breaking changes based on rulesets.
- `openapi-diff`: produces change reports between two OpenAPI specifications.
- OpenAPI Generator: generates client/server code; compiling generated clients can supplement source compatibility checks.

Exact commands and flags depend on the tool version. Illustrative command using `oasdiff`:

```bash
oasdiff breaking openapi-baseline.yaml openapi-candidate.yaml
```

Before adding to a pipeline, pin the tool version and verify syntax against that version. Never let CI pull a `latest` release that alters rule behavior between runs.

### Reading Diff Reports

A useful report should highlight:

- Operations added or removed.
- Parameters whose required/type/location/constraints changed.
- Request/response schemas that changed.
- Properties/enums added, removed, or changed in type.
- Response codes/content types/headers that changed.
- Security requirements that changed.
- Severity (`breaking`/`potentially breaking`/`non-breaking`) per ruleset.

Do not treat every warning with identical weight. An internal operation unused by consumers may not have immediate impact, though it still warrants review. Adding an optional response property may be classified as non-breaking by a tool yet still require checking strict clients.

### Validate Specifications Before Diffing

Diff tools require two parseable documents. Pipelines should validate OpenAPI syntax/schema first, then diff. If the candidate is invalid, stop with a validation error; never interpret a skipped diff as "no breaking changes".

## 11. Static Diffs Do Not Replace Contract Testing

An OpenAPI diff examines changes within specifications. It does not prove the Spring application actually implements the spec, nor does it know which fields every real consumer uses.

| Mechanism | Question answered | Limitations |
|---|---|---|
| OpenAPI validation | Is the spec file valid? | Does not prove runtime implementation |
| OpenAPI diff | Does candidate have risky structural/semantic changes? | Rulesets do not know all consumer behavior |
| Consumer Pact test | Which interactions does the consumer actually need? | Covers only interactions tested by consumers |
| Provider verification | Does the provider build satisfy selected contracts? | Covers only verified contracts/versions |
| Spring Cloud Contract | Do provider/stubs match managed DSL? | Covers only described behavior executed against target |
| Consumer generated-client compile | Does source still compile against regenerated client? | Does not replace wire/runtime tests |

A solid pipeline layers these checks:

```mermaid
flowchart TD
    A[OpenAPI baseline + candidate] --> B[Validate candidate]
    B --> C[Semantic OpenAPI diff]
    C --> D{Breaking or risky change?}
    D -->|Yes| E[Review / migration plan]
    D -->|No| F[Run consumer and provider contracts]
    E --> F
    F --> G[Compile client and integration checks]
    G --> H[Compatibility gate]
    H --> I[Deploy exact tested artifact]
```

OpenAPI diffs screen changes early. Pact/SCC supply evidence at the boundaries consumers actually use. The two layers reinforce rather than compete with each other.

## 12. End-to-End Example: A PR Modifying the Product API

Baseline `v1.8.0`:

```yaml
paths:
  /products/{id}:
    get:
      operationId: getProduct
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Product found
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Product'
        '404':
          description: Product missing
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ApiError'
```

Candidate PR:

1. Changes `available` to a string `stockState`.
2. Removes the `404` response.
3. Renames `operationId` to `findProduct`.

Assessment:

| Change | Wire impact | Source/client impact | Initial decision |
|---|---|---|---|
| `available` → `stockState` | Breaking for consumers reading old field | Model/method accessors may change | Block until migrated |
| Remove `404` response | Breaking for consumers branching on `404` | Generated response models/handlers may change | Block until replacement exists |
| `getProduct` → `findProduct` | Wire HTTP may remain unchanged | Generated client method name may change | Check client source compatibility |

A safer migration plan:

1. Keep `available` and add an optional `stockState`.
2. Keep `404` and the error schema during the transition period.
3. Either retain the old `operationId` or manage generated client versions with an explicit plan.
4. Add new contracts for consumers adopting `stockState`.
5. Provider verifies both old and new contracts.
6. Consumers migrate and release version by version.
7. Remove old fields/statuses only after no supported consumer depends on them.

## 13. Which Changes Can Be Compatible? Consider Data Direction

A useful rule of thumb considers who sends and who receives:

- For **requests**, the consumer sends data and the provider reads it.
- For **responses**, the provider sends data and the consumer reads it.

| Change | Request (consumer → provider) | Response (provider → consumer) |
|---|---|---|
| Add optional property | Often compatible if old/new providers accept it | Often compatible if consumers ignore unknown fields |
| Add required property | Usually breaking for older consumers | May be non-breaking if provider always emits it; still review semantics |
| Remove property | Compatible if provider no longer needs it; breaking if logic expects it | Usually breaking if consumers read the field |
| Change type | Usually breaking | Usually breaking |
| Add enum value | Provider can accept more, though review business rules | Potentially breaking for strict consumer enums |
| Remove enum value | May cause provider to reject old requests | May drop outcomes consumers handle |
| Tighten constraint | Usually breaking for previously valid requests | May prevent older responses from being emitted |
| Relax constraint | Structurally compatible often, but check validation/security | May allow new data consumers do not yet understand |

These are guiding principles, not universal theorems for every generator or serializer. For instance, a strict consumer can fail when a response adds a property; a provider can reject unknown request fields. Verify actual configurations and consumer interactions.

## 14. Expand–Migrate–Contract Strategy When Diffs Reveal Breaking Changes

When a change is truly necessary, avoid changing the provider and forcing every consumer to upgrade simultaneously.

### Expand

- Add new fields/paths/versions while preserving old behavior.
- Do not change old field semantics in the same step.
- Update OpenAPI to describe both new and old representations if the API requires it.
- Add new consumer contracts while keeping older contracts valid.
- Provider verification must remain green for all supported consumer versions.

### Migrate

- Consumers gradually switch to the new fields/operations.
- Pin client/stub/spec versions explicitly.
- Monitor usage of legacy endpoints/fields.
- Check deployed/released consumers, including mobile apps or external partners outside the workspace.
- Do not treat the latest consumer branch as representative of all clients.

### Contract

- Confirm no supported consumer still relies on the legacy API.
- Mark `deprecated` in OpenAPI prior to removal per policy.
- Remove legacy paths/fields in a major version or agreed release milestone.
- Run diffs against the appropriate baseline and run provider/consumer contract verification.

`deprecated: true` signals intent to API users and tooling; it does not make an operation disappear or stop clients from calling it. Communicate, set timelines, and verify usage data before deleting.

## 15. Integrating into CI/CD and Pull Requests

A pipeline can be organized as:

```text
1. Checkout candidate commit
2. Resolve pinned OpenAPI baseline
3. Validate candidate OpenAPI
4. Run semantic breaking-change diff
5. Publish diff report to pull request
6. Run consumer/provider contract tests
7. Compile generated client if project publishes one
8. Check active consumer versions / compatibility evidence
9. Package immutable artifact
10. Deploy only after required gates pass
```

Example pipeline logic:

```bash
set -euo pipefail

openapi-validator openapi-candidate.yaml
oasdiff breaking openapi-baseline.yaml openapi-candidate.yaml

./gradlew test contractTest
```

Command names here are illustrative; replace validators, diff tools, and Gradle tasks with your repository's actual tools and pinned versions. Do not treat this snippet as an executed script.

### Policy for Handling Results

| Outcome | CI action |
|---|---|
| Invalid OpenAPI | Fail pipeline; fix specification |
| Breaking change | Block merge/release or require policy approval/migration plan |
| Potentially breaking | Review consumer usage, generated clients, and contract tests |
| Non-breaking | Proceed to consumer/provider verification |
| Diff tool fails / baseline unreachable | Fail closed or report unknown status; never auto-treat as PASS |
| Contract verification FAIL | Block release for the affected participant/version |
| Zero tests executed | Never accept as verification PASS |

A breaking change may be approved when paired with a new major version, a new versioned endpoint, or a complete migration. What matters is that the decision is deliberate, reviewed, and never silently shipped as compatible.

### Recording Evidence

CI reports should record:

- Baseline OpenAPI version/commit.
- Candidate commit.
- Diff tool and version.
- List of breaking/potentially breaking changes.
- Consumer/provider contract test results.
- Generated client version if applicable.
- Provider artifact version/digest.
- Approval/migration reference if an exception was granted.

This lets teams trace which changes were approved and what evidence supported a release decision if a consumer later breaks.

## 16. Limits of Automated Diffing

Static diffing does not fully know:

- Which consumers actually call which operations.
- Whether consumers enable strict unknown-property handling.
- Whether a gateway rewrites headers/statuses/bodies.
- Whether runtime validation matches OpenAPI.
- Whether a schema change alters business semantics while preserving the same type.
- HTTP/message traffic from unregistered clients.

For example, changing the description of `available` from "can be ordered" to "at least one unit in the primary warehouse" leaves the JSON schema untouched yet alters business semantics. Diff tools may report no breaking changes. Content review and consumer tests are required.

Conversely, a diff tool may warn about a generated client naming change even when the wire protocol is unchanged. If consumers do not use that generated client, actual risk may differ.

**Never replace engineering review with a raw diff score.** Tools assist detection; API owners and consumers are responsible for compatibility decisions.

## 17. Common Pitfalls When Checking OpenAPI Changes

| Symptom | Possible cause | Remediation |
|---|---|---|
| Diff reports no changes despite differing candidate | Wrong baseline or tool failed to follow `$ref` as expected | Verify input paths/versions and resolved references |
| CI always reports breaking | Baseline is an unreleased branch or ruleset is too strict | Pin release baseline and review rules |
| Diff is green yet consumer breaks | Semantic/runtime change undetectable from schema | Run Pact/SCC and consumer integration tests |
| Adding response field breaks old clients | Consumer has strict unknown-property policy | Check mappers/generators and client rollout |
| OpenAPI valid yet runtime returns different schema | Spec and implementation drifted | Provider verification/HTTP tests |
| Changing `operationId` breaks client build | Generated method/model names changed | Compile generated client and manage source compatibility |
| Adding required request field | Older consumers omit field | Keep optional/default or migrate consumers |
| Adding enum value crashes consumer | Strict enum deserializer/exhaustive switch | Unknown-value handling and version/migration |
| Diff fails to run because baseline unreachable | Registry/network/auth failure | Report unknown status; do not skip gate |
| Testing only `latest` consumer | Misses deployed/released consumers | Use environment inventory/version evidence |

## 18. Practice Exercise: Classifying OpenAPI Changes

Create baseline `product-api-v1.yaml` with:

- `GET /products/{id}` returning `200` `Product` and `404` `ApiError`.
- `Product` having required fields `id`, `name`, `available`.
- `available` as `boolean`.
- `id` as a required `string` path parameter.

Create sequential candidates:

1. Add optional response field `description`.
2. Remove response field `available`.
3. Change `available` from boolean to string enum.
4. Add request property `currency` to `required`.
5. Remove `404` response.
6. Change path parameter `id` to query parameter.
7. Add enum value `BACKORDER`.
8. Rename `operationId` from `getProduct` to `findProduct`.
9. Change security requirement from public to mandatory Bearer token.
10. Mark the old operation `deprecated: true` and add a new operation.

For each candidate:

- Run a validator to verify OpenAPI validity.
- Run a semantic diff against the pinned baseline.
- Classify wire compatibility and generated-client source compatibility.
- Identify potentially affected consumers.
- Write or update Pact/SCC contracts for affected interactions.
- If breaking, design an Expand–Migrate–Contract plan.

### Result Matrix to Record

| Change | Diff tool | Wire risk | Source/client risk | Consumer evidence |
|---|---|---|---|---|
| Add optional response field | Record output | Usually low, depends on strict parser | Likely low | Test consumer parser |
| Remove `available` | Record output | High | High | Pact/SCC interaction |
| Change boolean to string | Record output | High | High | Deserialization test |
| Add required request field | Record output | High | High | Consumer request contract |
| Remove 404 | Record output | High | Generated response handling may change | Error-path test |
| Path → query | Record output | High | High | HTTP client test |
| Add enum value | Record output | Potentially breaking | Can be high | Unknown enum test |
| Change `operationId` | Record output | May not change | Can be high | Generated client compile |
| Add Bearer requirement | Record output | High if clients send no token | Security config/client impact | 401/403 contract |
| Deprecate and add new path | Record output | Often compatible while keeping old path | May require migration | Test both operations |

Do not mark PASS merely because the diff command exits `0`. Record exact baseline/candidate, ruleset, and actual consumer evidence. Even a breaking change may be approved if paired with a new version and controlled migration.

## 19. Checklist Before Merging or Releasing

- [ ] Candidate OpenAPI is valid and resolves all references.
- [ ] Baseline is a released/policy-chosen version, not an arbitrary mutable file.
- [ ] Diff tool/version is pinned and reports are saved.
- [ ] Paths, methods, parameters, and required flags were reviewed.
- [ ] Request/response schemas, enums, nullability, and constraints were evaluated.
- [ ] Response statuses, headers, content types, and security requirements were checked.
- [ ] `operationId`, tags, and component names were checked if clients are generated.
- [ ] Potentially breaking changes were checked against actual consumer behavior.
- [ ] Pact/SCC provider/consumer verification ran on exact versions.
- [ ] Diff tool failures or empty test tasks are never treated as PASS.
- [ ] Breaking changes have explicit versioning/migration/approval.
- [ ] The deployed artifact is the exact artifact tested.

## 20. Self-Assessment

You understand the topic when you can answer:

1. Why must the OpenAPI baseline be anchored to an immutable release/commit?
2. How does adding an optional request property differ from adding a required property?
3. Why can adding an enum value to a response still break consumers?
4. Is renaming `operationId` breaking at the wire level or source level?
5. Why does an OpenAPI diff not prove the provider runtime conforms to the spec?
6. What evidence do Pact and Spring Cloud Contract add to static diffs?
7. When should you apply Expand–Migrate–Contract instead of blocking every change?
8. If the diff tool fails to fetch the baseline, why can you not treat the result as non-breaking?

**Key takeaway:** checking OpenAPI compatibility starts with the right released baseline, understanding changes by request/response direction, and distinguishing wire compatibility from generated-client compatibility. Semantic diffing surfaces risks early; Pact, Pact Broker, and Spring Cloud Contract verify actual interactions; and versioning alongside CI/CD keeps release decisions grounded in evidence for the exact consumer and provider versions.
