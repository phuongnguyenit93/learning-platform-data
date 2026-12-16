# Reviewing Contracts Alongside Consumer and Provider Code Changes

An integration change is only safe when **the contract, consumer code, and provider code describe compatible behavior together**. Reviewing each pull request in isolation can leave gaps: the consumer starts sending a new field before the provider supports it; the provider changes a response enum that older consumers cannot handle; or matchers in a Pact are loosened to turn a build green even though production behavior changed.

In Java/Spring systems using **Pact, Pact Broker, and Spring Cloud Contract**, contract review must accompany reviewing code that builds requests, handles responses, and implements endpoints/messages. Reviewers must trace the path from consumer needs, through the contract artifact, to the provider implementation and verification result. A valid Pact file or passing generated test suite is only part of the evidence; they must bind to the exact code versions being proposed.

This lesson belongs to the **Operations and Governance** chapter in the Java/Spring contract testing practice module. It explains how to organize cross-repository change reviews, evaluate pre- and post-deploy compatibility, inspect Pact interactions and SCC contracts, manage approvals, and use CI/Broker evidence for release decisions.

After this lesson, you will be able to:

- Identify where an API change impacts the consumer, provider, and contract.
- Review consumer code alongside the Pact generated from that very code.
- Review provider code, provider states, and verification results against relevant Pacts.
- Distinguish compatible changes, breaking changes, and changes requiring multi-step rollouts.
- Evaluate matchers, fixtures, and contract scope to avoid overly loose or overly strict contracts.
- Coordinate reviews across multiple repositories while preserving traceability to the same change.
- Set CI gates and retain compatibility evidence prior to deployment.

## 1. Why Review Contracts Together with Code Changes?

An HTTP API or message API is the boundary between two independently developed and deployed applications. The consumer owns how it invokes and consumes data; the provider owns how it executes and emits data. The contract records the interaction surface agreed upon by both sides.

Reviewing only consumer code may show the new client calling the right method without knowing whether the provider supports that request. Reviewing only provider code may show the new endpoint returning the expected DTO without knowing whether older consumers can deserialize the response.

~~~mermaid
flowchart LR
  C["Consumer code<br/>request + response handling"] --> PC["Consumer contract<br/>Pact interaction"]
  PC --> B["Pact Broker"]
  B --> V["Provider verification"]
  P["Provider code<br/>controller + service + serializer"] --> V
  V --> R["Verification result"]
  R --> D["Compatibility / deploy decision"]
~~~

Reviews must answer four sequential questions:

1. **Need:** which interaction does the consumer actually require?
2. **Specification:** does the contract accurately capture the request, response, metadata, and state?
3. **Implementation:** does provider code satisfy that interaction?
4. **Deployment:** will co-existing consumer/provider versions be compatible?

If any link lacks evidence, overall integration safety cannot be inferred from a single passing PR.

## 2. Determine Review Scope Before Inspecting the Diff

Before reviewing code, identify which boundaries the change touches:

| Boundary | Example | Artifacts to inspect |
|---|---|---|
| Consumer HTTP request | Path, method, query, header, request body | Consumer client/service, Pact request |
| Provider HTTP response | Status, Content-Type, body, error | Controller, DTO, serializer, Pact verification |
| Consumer message handling | Event type, headers, payload | Message handler, Pact message interaction or SCC stub |
| Provider message publishing | Destination, headers, serialized body | Publisher, SCC messaging contract or Pact message provider |
| Security | Token, scope, authorization error | Client auth config, provider security config, contract interactions |
| Version/deployment | Branch, commit, environment | Pact Broker metadata, verification result, deployment record |

Not every change in a repository requires modifying a contract. Internal refactoring that does not alter interactions may leave the Pact untouched. However, reviewers must have a concrete reason to conclude the boundary is unchanged, rather than assuming so simply because the contract diff is empty.

### 2.1. Creating a change map

A brief change map helps repositories review the same intent:

~~~text
Change: order response exposes currency

Consumer:
  - starts reading response.currency
  - displays currency beside totalCents
  - adds a Pact interaction expectation

Provider:
  - maps Order.currency to response
  - keeps field optional for older clients
  - verifies existing and updated consumer pacts

Contract:
  - response includes currency as a string
  - existing required fields remain unchanged

Rollout:
  - provider first
  - consumer after provider compatibility evidence
~~~

The change map should link PRs, issues, or release records across teams. It does not replace code review; it tells reviewers which parts to cross-check.

## 3. Clarify Who Reviews Which Part

A contract change typically requires at least three perspectives:

| Reviewer | Primary responsibility |
|---|---|
| Consumer owner | Actual request, response fields used, error handling, and Pact expectations |
| Provider owner | Endpoint/message behavior, data mapping, state setup, serialization, and backward compatibility |
| Integration/API owner | Shared semantics, versioning, rollout order, consumer inventory, and release policy |

In small teams, one person may wear multiple hats. For shared APIs, there should be at least one reviewer understanding provider behavior and one representing consumer impact.

Reviewers should not approve business semantics they do not understand. If a change alters field meaning, enums, or state transitions, the business owner must confirm before merging.

### 3.1. Contract owner is not synonymous with provider owner

Pact typically follows a consumer-driven model: the consumer creates a Pact expressing its needs. The provider owner should not directly edit a consumer Pact to make verification pass without consumer agreement. Conversely, the consumer owner should not loosen matchers or remove interactions just to turn the provider build green without understanding the impact.

With Spring Cloud Contract, the provider usually manages the source contract. Consumers still need to review stub behavior and confirm the contract meets integration needs. File ownership does not replace two-sided responsibility.

## 4. Reviewing Consumer Changes Alongside Pact Interactions

A consumer PR should be examined as a triad: API-calling code, response-handling code, and the Pact generated by consumer tests.

Example of a consumer starting to use the `currency` field:

~~~java
public OrderSummary toSummary(OrderResponse response) {
    return new OrderSummary(
        response.getOrderId(),
        response.getTotalCents(),
        response.getCurrency()
    );
}
~~~

Corresponding Pact interaction:

~~~java
@Pact(consumer = "checkout-service", provider = "order-service")
RequestResponsePact paidOrderWithCurrency(PactDslWithProvider builder) {
    return builder
        .given("order ORD-42 is paid")
        .uponReceiving("a request for a paid order with currency")
            .path("/v1/orders/ORD-42")
            .method("GET")
            .headers("Accept", "application/json")
        .willRespondWith()
            .status(200)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringValue("orderId", "ORD-42")
                .stringValue("status", "PAID")
                .integerType("totalCents", 125000)
                .stringType("currency", "VND"))
        .toPact();
}
~~~

This example uses illustrative Pact JVM DSL; annotations and method signatures must match the pinned version.

Reviewers must verify:

- Does the consumer code actually read the new field?
- Does the consumer test invoke the production client/service?
- Does the Pact request match the path, method, headers, and body of real code?
- Does the Pact response contain all fields the consumer uses?
- Do matchers allow reasonable variation?
- Does the provider state describe a preparable business condition?
- Is the Pact published with the right consumer version and branch?

### 4.1. Contracts should not copy the entire response if unused

If the consumer only reads `orderId`, `status`, and `currency`, the Pact does not need to lock unused internal fields like `auditCreatedAt`, `debugInfo`, or extraneous metadata. Overly detailed contracts hinder the provider from making compatible implementation changes.

However, never remove meaningful fields merely to widen matchers. If the consumer branches on `status`, expectations must remain strict enough for the relevant enum/value.

### 4.2. Matchers must reflect how the consumer uses data

| Field | Consumer behavior | Matcher review |
|---|---|---|
| `orderId` | Used as identifier | String/type or exact per state |
| `status` | Selects PAID/CANCELLED flow | Exact enum/value as needed |
| `totalCents` | Displayed and summed | Number type, appropriate range/semantics |
| `currency` | Money formatting | Exact if consumer only supports specific currencies |
| `createdAt` | Display timestamp | Format/date-time if value varies |
| `traceId` | Logging only | Type/pattern, not a fixed exact ID |

Do not use type matchers everywhere when the consumer requires specific values. Do not exact-match timestamps or random UUIDs if the consumer does not depend on those exact values.

## 5. Reviewing Provider Changes Alongside Verification

A provider PR must cross-check implementation code against all supported contract interactions, not merely the new Pact from one consumer.

Example response DTO:

~~~java
public record OrderResponse(
    String orderId,
    String status,
    Long totalCents,
    String currency
) {}
~~~

Mapping:

~~~java
public OrderResponse toResponse(Order order) {
    return new OrderResponse(
        order.id(),
        order.status().name(),
        order.totalCents(),
        order.currencyCode()
    );
}
~~~

Reviewers should trace each field's path:

1. Data source in the domain/entity.
2. Mapping to the response/message DTO.
3. Serialization and HTTP/message headers.
4. Status code or destination.
5. Error handling when data is missing or state is invalid.

Provider verification must run against the Pact versions selected by policy. Verifying only the latest Pact from the main branch can miss older deployed consumer versions.

### 5.1. Review error paths alongside the happy path

An endpoint change often affects multiple responses:

- `200` when data is found.
- `400` on invalid request.
- `401`/`403` when authentication/authorization fails.
- `404` when the resource does not exist.
- `409` on state conflict.
- `5xx` on infrastructure or unexpected errors.

Reviewers must verify the provider does not accidentally alter error mappings, `Content-Type`, or body schemas. If the consumer parses Problem Details, a `404` with the right status but unparseable body is still breaking behavior.

### 5.2. Provider states must prepare data, not fake results

With Pact, `given` and `@State` must prepare database/fixtures so the provider runs real logic. State handlers should not return fake responses directly on the provider's behalf. With SCC, generated provider tests must run through the controller/service/serializer per the configured target.

If provider tests merely mock the service to return the expected DTO, tests may miss mapping or persistence bugs introduced by the change.

## 6. Reviewing Spring Cloud Contract Source and Generated Artifacts

SCC usually stores contract sources as Groovy or YAML. The plugin generates provider tests and stubs. When reviewing changes:

- Review the source contract as the behavior-defining document.
- Review the base test class/state setup if fixtures or boundaries change.
- Confirm generated tests are produced and executed.
- Confirm stub artifacts reflect the contract source.
- Do not edit generated output manually if the plugin overwrites it; modify the source or generator configuration appropriately.

Example contract:

~~~groovy
Contract.make {
    description 'Return a paid order with currency'

    request {
        method GET()
        url('/v1/orders/ORD-42')
        headers {
            accept(applicationJson())
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: 'ORD-42',
            status: 'PAID',
            totalCents: 125000,
            currency: 'VND'
        )
    }
}
~~~

Reviewers must confirm the contract aligns with the provider implementation and consumer needs. If a contract change alters the stub without running generated provider tests, the pipeline may fail to actually protect the provider.

### 6.1. Pact and SCC do not share the same ownership model

| Aspect | Pact | Spring Cloud Contract |
|---|---|---|
| Contract source | Consumer tests generate Pact | Provider usually manages Groovy/YAML |
| Consumer behavior | Pact consumer test | Consumer test with Stub Runner/WireMock |
| Provider behavior | Provider verification replays Pact | Generated provider tests |
| Artifact | Pact Broker | Stubs JAR/repository per workflow |
| Review focus | Consumer need + provider compatibility | Provider contract source + consumer stub usage |

If using both together, avoid creating two divergent sources for the same interaction without synchronization rules. Document which artifact is the source of consumer interactions and which is the provider-owned contract.

## 7. Classifying Changes Before Approval

Rollouts cannot be decided simply by looking at diff line counts. Classify by impact on the wire contract and consumer behavior.

| Change type | Example | Typical impact |
|---|---|---|
| Internal | Repository refactor, class rename | No contract change if behavior stays identical |
| Additive response | Add optional field | Usually compatible, though strict deserializers may fail |
| Additive endpoint | Add new path | Usually does not affect older consumers |
| Request relaxation | Provider accepts additional values/fields | Usually compatible |
| Request tightening | Optional field becomes required | Can break older consumers |
| Response removal | Remove field used by consumer | Breaking |
| Type change | Integer to string | Breaking or requires migration |
| Enum expansion | Add enum value | Can break older generated clients |
| Status/error change | `404` to `200` or changed error body | Can break consumer logic |
| Semantic change | `PAID` takes on a different meaning | Can break despite unchanged schema |
| Message routing change | Change topic/destination/header | Breaking for consumer bindings |

A change is backward-compatible only when old and new participants can coexist during the planned rollout window—not solely based on a schema diff.

## 8. Using Expand-and-Contract for Multi-Step Changes

When consumers and providers deploy independently, a breaking change often requires a multi-step rollout.

~~~mermaid
flowchart TD
  A["Step 1: Provider accepts both customerCode and customerId"] --> B["Step 2: Deploy compatible provider"]
  B --> C["Step 3: Consumer switches to customerId"]
  C --> D["Step 4: Verify new and old consumer versions"]
  D --> E["Step 5: Confirm no consumer still uses customerCode"]
  E --> F["Step 6: Provider removes customerCode"]
~~~

Each step's review must verify:

- The new provider still serves older consumers.
- The new consumer only sends fields the provider already supports.
- Verification covers deployed versions.
- Broker deployment records are updated accurately.
- Old fields are removed only after older consumers leave environments and policy permits.

Do not merge a provider change that removes a field before older consumers have a clear upgrade path.

### 8.1. Adding a response field

When adding `currency`:

1. Provider adds the field as optional while keeping the legacy response valid.
2. Provider contract tests verify the new field alongside old fields.
3. Deploy the provider.
4. Consumer begins reading the field after the provider supports it.
5. New consumer Pact is published.
6. Provider verification checks both the new Pact and older Pacts.
7. Making the field required later requires separate policy/versioning; never change it silently.

### 8.2. Adding an enum value

Adding `REFUNDED` to `status` can break generated clients using strict enums. Before the provider emits the new value:

- Check consumer client unknown-enum behavior.
- Update consumer handling for safe fallback if needed.
- Publish the Pact interaction for the new flow.
- Verify deployed older consumer versions can tolerate the value.
- Emit the new enum only once compatibility evidence is sufficient.

## 9. Reviewing Multiple Repositories Together

Consumers and providers usually have independent PRs. Use a shared change identifier to link them:

~~~text
Integration change: ORDER-CURRENCY-2026

Consumer PR:
  checkout-service#184
  - uses response.currency
  - adds Pact interaction

Provider PR:
  order-service#392
  - maps currency to response
  - adds provider test coverage

Contract evidence:
  consumer version: <commit-sha>
  pacticipant: checkout-service
  provider verification: <provider-commit-sha>
  result: PASS

Rollout:
  provider -> consumer
~~~

The change identifier should appear in PRs, issues, or release records. Reviewers of each PR must link the counterpart PR and verify dependency status. Simultaneous merging is not required if the rollout is backward-compatible; however, never deploy the consumer before the provider if the consumer requires the new field.

### 9.1. Review order and merge order differ

The consumer PR can merge first if the new code path is inactive or remains compatible with the older provider. The provider PR can merge first if the provider change is additive and compatible with older consumers.

What matters is **deploy order**, not just merge order. Feature flags, dual-read/dual-write, or compatibility adapters enable early merging with later activation.

### 9.2. If the counterpart PR is not ready yet

A PR can be reviewed with draft contracts and mock tests, but provider compatibility must not be declared proven. Clearly note missing evidence, expected versions, and pre-deploy conditions. Release gates must wait for actual verification.

## 10. Inspecting Pact Broker Evidence During Reviews

A consumer Pact passing against a mock server does not prove the provider satisfies it. Provider reviewers must check verification results for the right version pairs.

Check:

- Consumer participant/version/branch matches the PR commit.
- Pact content is published after consumer tests.
- Provider participant/version/branch matches the build under review.
- Selectors retrieved necessary production/deployed Pacts.
- Both new and existing interactions are replayed.
- Pending Pact policy is not masking failures.
- Verification results are successfully published to the Broker.
- `can-i-deploy` targets the right environment before deployment.

Versions should be immutable, usually tied to a commit SHA. Do not use a branch name as a version, as multiple builds on the same branch will overwrite artifact identity.

### 10.1. The verification matrix must cover both dimensions

A provider version might pass against a new consumer Pact yet fail against an older consumer. Reviewers must check the set of consumer versions relevant to environments, not just a single result row.

Conversely, a new consumer might pass against provider `main` while production runs an older provider release. Compatibility must be checked for the exact version pairs expected to coexist.

### 10.2. Do not interpret missing results as a pass

If selectors select no Pacts or the Broker returns no artifacts, the job might run zero interactions. CI should report the count of resolved Pacts/interactions and fail or warn on zero outside approved exceptions.

## 11. Reviewing Spring Cloud Contract Verification and Stubs

With SCC, provider reviewers must verify generated provider tests run against the real implementation and stub artifacts are built from the latest contract source.

Specific checklist:

- Contract files reside in the plugin-recognized source directory.
- Request matchers do not skip critical paths/headers/body fields.
- Response status, headers, and body match behavior.
- Provider base class prepares isolated state.
- Generated tests compile and execute.
- Test reports reflect the expected contract count.
- Stubs JAR has the correct version/provenance.
- Consumer Stub Runner resolves the correct stubs artifact version.
- No stale generated mappings or mutable artifacts are used in releases.

If contracts are fetched from a Git repository or Maven artifact, reviewers must know the resolved revision/version. A contract source on a local branch does not guarantee CI uses the same content.

## 12. Reviewing Request, Response, and Message Semantics

Schemas do not capture all semantics. Reviewers must ask what the consumer actually depends on.

### 12.1. HTTP request

Check method and path, path/query parameters and encoding, required headers and content negotiation, request body types along with required/nullable fields, authentication/authorization context, idempotency keys, correlation IDs, or version headers if present.

### 12.2. HTTP response

Check status codes per state, `Content-Type`, required headers, body fields/types/enums/null/missing behavior, error schemas for 4xx/5xx, and pagination/sorting/cache/ETag if the consumer relies on them.

### 12.3. Messaging

Check destination/topic/queue, event type and schema version headers, key/partition/ordering semantics if needed, body serialization/content type, retry/duplicate delivery/idempotency semantics, and labels in SCC stub workflows if the consumer triggers messages by label.

Renaming a header or destination can break a consumer even if the JSON body is unchanged.

## 13. Reviewing Matchers and Fixtures to Prevent Masked Regressions

Matchers govern contract sensitivity. Overly broad matchers let breaking changes slip through; overly narrow matchers block compatible changes.

| Case | Appropriate matcher |
|---|---|
| Enum used by consumer to branch flows | Exact value or supported value set |
| Provider-generated ID | Type/format matcher |
| Timestamp | Date-time format/type |
| Money amount | Number type; add business assertions if needed |
| Unused optional metadata | May omit assertions |
| Header used for routing | Exact value |
| Error status | Exact status |
| Dynamic trace ID | Pattern/type, not exact fixture |

Fixtures must represent a specific business state, use synthetic data, be independently recreatable, contain no secrets/PII, avoid staging/production database dependencies, and avoid sharing a single state where multiple interactions overwrite each other.

If a reviewer sees a matcher changed from exact to type, ask why. It may rightly remove volatility, or it may mask the provider altering a business value.

## 14. Reviewing Error Paths and Security Alongside Code Changes

A PR adding only a happy-path Pact interaction can miss error conditions the consumer relies on.

For instance, the provider changes an exception handler:

- `404` changes from Problem Details to an empty body.
- `401` and `403` get merged.
- `409` changes to `400`.
- Error `Content-Type` is no longer `application/problem+json`.

Consumers may inspect statuses/error codes to decide whether to retry, prompt login, or display messages. Reviews should check Pact interactions or SCC contracts for meaningful error paths.

For security, verify tokens/authorization headers are passed properly, the provider checks issuer/audience/scope per policy, unauthorized users receive the proper status/error, real tokens are kept out of Pact fixtures and logs, and error responses do not leak stack traces or sensitive data.

## 15. PR Template for Contract-Related Changes

A concise PR template can ask authors to record:

~~~markdown
## Integration change
- Consumer:
- Provider:
- Related PRs / issue:
- Contract artifact:

## Behavior change
- Request/message changes:
- Response/message changes:
- Error/security changes:
- Consumer fields actually used:

## Compatibility
- Existing consumer versions affected:
- Existing provider versions affected:
- Breaking or backward-compatible:
- Expand/contract rollout steps:

## Evidence
- Consumer tests:
- Pact published version / branch:
- Provider verification version:
- Selected pact versions:
- SCC generated test count (if applicable):
- can-i-deploy target/result:

## Rollout and rollback
- Deploy order:
- Feature flag / compatibility fallback:
- Rollback behavior:
~~~

Authors do not need to paste full CI logs into the PR. They should provide links/artifacts and versions so reviewers can verify the actual evidence.

## 16. CI Gates for Review and Release

Pipelines should separate stages clearly:

~~~mermaid
flowchart TD
  A["Consumer PR"] --> B["Consumer tests + Pact"]
  B --> C["Publish pact with immutable version"]
  D["Provider PR"] --> E["Compile + unit tests"]
  E --> F["Provider contract verification"]
  C --> F
  F --> G["Publish verification result"]
  G --> H["Review compatibility matrix"]
  H --> I["can-i-deploy target environment"]
  I --> J["Deploy"]
  J --> K["Record deployment"]
~~~

Key gates:

1. Consumer tests must run against the real production client or message handler.
2. Pact artifacts must be published with accurate versions/branches.
3. Provider verification must resolve Pacts per selector policy.
4. Verification must execute interactions, not merely compile.
5. Results must be published to the Broker or SCC reports retained.
6. Deployment gates must check the target environment.
7. After deployment, deployment records must be updated.

Do not allow releases based solely on passing consumer mock tests or provider unit tests when changes have cross-service impact.

## 17. Merge, Deploy, and Rollback Decisions

These three decisions are related but not synonymous:

- **Merge:** code is reviewed and PR checks pass.
- **Deploy:** participant versions can coexist per compatibility evidence.
- **Rollback:** reverting to an earlier version remains compatible with currently running participant versions.

For example, a provider adding an optional field can merge and deploy before the consumer. The new consumer starts using the field once the new provider is live. However, rolling the provider back to the old version after the new consumer relies on that field can break the consumer. Maintain a compatibility window or consumer fallback.

### 17.1. Phased compatibility matrix

| Phase | Provider | Consumer | Expectation |
|---|---|---|---|
| Initial | v1 | v1 | Compatible |
| Provider expanded | v2 supports v1 + new field | v1 | Compatible |
| Consumer upgraded | v2 | v2 uses new field | Compatible |
| Post-migration | v3 may drop legacy field | v2 | Safe only if consumer v1 left environments |
| Rollback consideration | v1 | v2 | Potentially incompatible |

Reviews must examine intermediate and rollback states, not only the final state.

## 18. Anti-Patterns in Contract Review

| Anti-pattern | Risk | Better review practice |
|---|---|---|
| Reviewing only the Pact file | Unknown whether real code uses the interaction | Cross-check production client/handler |
| Provider editing consumer Pact | Consumer expectations altered without consent | Have consumer owner update |
| Loosening all matchers to type | Masks wrong business enums/values | Match per semantics |
| Verifying only main branch | Misses deployed consumer releases | Use deployed/environment selectors |
| Using mutable versions | Artifacts cannot be traced | Immutable commit SHA/build ID |
| Mocking provider in provider verification | Real implementation goes untested | Run real provider target |
| Generated SCC tests not running | False green from zero tests | Check test counts/reports |
| Treating merge as deploy | Ignores rollout compatibility | Separate gate per target environment |
| Omitting error interactions | 4xx/5xx regressions go undetected | Review error paths |
| Contracts containing production data | Data leaks and non-reproducible tests | Synthetic fixtures |

## 19. End-to-End Review Example: Adding Currency to Order Response

Suppose the consumer wants to display the total amount alongside currency. Related changes:

**Consumer PR**
- Generated client/DTO receives the `currency` field.
- UI/service reads `currency`.
- Pact interaction adds expectation for `currency` as string.
- Consumer version is published with commit SHA.

**Provider PR**
- Response DTO adds `currency`.
- Mapper retrieves `currency` from order domain.
- Provider test includes state for a VND order.
- Provider verification runs new Pact and Pacts of deployed consumer versions.
- Provider version/branch is published accurately.

**Review decisions**
1. Confirm provider exposes optional field before consumer deploys.
2. Confirm serializer outputs JSON string with the right field name.
3. Confirm old consumer ignores the new field.
4. Confirm new consumer handles supported currencies.
5. Confirm Pact Broker holds verification results for the right pair.
6. Confirm `can-i-deploy` to production.
7. Deploy provider first, consumer second.
8. Preserve rollback path if new consumer reverts or encounters older provider.

If the provider only adds the field to the Java DTO while the serializer names it `currencyCode`, contract verification must fail. If Pact matchers omit the field or the client skips the production serializer, the bug can slip through.

## 20. Checklist for Reviewing Contracts Alongside Consumer/Provider Code

### Change scope and ownership
- [ ] PRs/issues link consumer and provider changes.
- [ ] Consumer/provider owners reviewed their respective responsibilities.
- [ ] Business semantics of fields/statuses/events are confirmed.
- [ ] Change map clearly lists affected contract artifacts.

### Consumer
- [ ] Production client/handler is used in tests.
- [ ] Pact request reflects actual method/path/headers/body.
- [ ] Pact response reflects data the consumer actually uses.
- [ ] Matchers are strict enough for business fields and flexible for dynamic data.
- [ ] Provider states have clear names and fixtures.
- [ ] Pact version/branch binds to the correct commit.

### Provider
- [ ] Controller/service/publisher and serializer satisfy the contract.
- [ ] Happy path and error paths are considered.
- [ ] Provider states prepare real data within test boundaries.
- [ ] Verification runs against relevant Pact versions, including deployed consumers.
- [ ] Provider version/branch and verification results are accurate.
- [ ] No zero-interaction/zero-generated-test false greens.

### Compatibility and rollout
- [ ] Changes are classified as compatible or breaking.
- [ ] Old consumers and old providers are accounted for in the rollout window.
- [ ] Expand-and-contract is applied when necessary.
- [ ] Deploy order and feature flags/fallbacks are clear.
- [ ] Rollback paths do not create incompatible version pairs.
- [ ] Pact Broker `can-i-deploy` or equivalent gate targets the right environment.

### Evidence and governance
- [ ] Pact/SCC artifacts carry immutable versions and provenance.
- [ ] CI stores test reports, selected Pact lists, and verification results.
- [ ] Deployment/undeployment records reflect runtime reality.
- [ ] Contract changes are reviewed as part of code changes.
- [ ] Fixtures/logs contain no secrets or production data.
- [ ] Exception/risk-acceptance decisions have owners and expirations.

## 21. Version-Specific Reference Documentation

- [Pact — Consumer testing](https://docs.pact.io/implementation_guides/jvm/consumer)
- [Pact JVM — Provider verification](https://docs.pact.io/implementation_guides/jvm/provider)
- [Pact Broker — Consumer version selectors](https://docs.pact.io/pact_broker/advanced_topics/consumer_version_selectors)
- [Pact Broker — Can I deploy?](https://docs.pact.io/pact_broker/can_i_deploy)
- [Pact Broker — Recording deployments](https://docs.pact.io/pact_broker/recording_deployments_and_releases)
- [Spring Cloud Contract — Producer side](https://docs.spring.io/spring-cloud-contract/reference/producer.html)
- [Spring Cloud Contract — Contract DSL](https://docs.spring.io/spring-cloud-contract/reference/project-features-contract.html)
- [Spring Cloud Contract — Stub Runner](https://docs.spring.io/spring-cloud-contract/reference/project-features-stubrunner.html)

Pact JVM annotations, Broker selectors, SCC DSL, generated test lifecycles, and plugin configurations vary across releases. Cross-reference documentation for the exact version pinned by your project; during reviews, prioritize actual verification logs and artifacts over code samples alone.

---

**Conclusion:** Contract review is meaningful when reviewers cross-check consumer code, contract sources/artifacts, provider implementations, and verification evidence together. Consumer owners confirm needs and Pact interactions; provider owners confirm implementations, state setups, and provider verification; integration owners confirm the compatibility matrix and rollout. With immutable versions, selectors covering deployed consumers, semantics-driven matchers, and CI retaining full evidence, Java/Spring teams can ship cross-service changes with controlled integration risk.
