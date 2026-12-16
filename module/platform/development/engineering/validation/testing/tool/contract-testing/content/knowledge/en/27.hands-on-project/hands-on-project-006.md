# Rolling Out Compatible Changes Across Deployment Phases

## Lesson Objectives

In a multi-service system, providers and consumers are usually deployed at different times. A contract change is safe only when all versions that can coexist within the rollout window can still communicate with one another. If a provider stops returning a field needed by an old consumer, or a new consumer begins requiring a field before the provider supplies it, a portion of traffic can fail even though each service builds cleanly on its own.

This lesson guides rolling out contract changes in phases, commonly called **expand-and-contract** or **parallel change**. We expand compatibility first, deploy consumers and providers in a controlled order, switch traffic or enable new behavior once backed by evidence, and only then remove the legacy contract.

Running example: Checkout calls Pricing to fetch prices. Pricing currently returns `sku`, `priceMinor`, and `currency`. The team wants to add `discountMinor` so Checkout can display the discount amount. Old Checkout is still running and does not know about the new field; new Checkout will read it.

The **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** module practices contract testing automation in Java/Spring using Pact, Pact Broker, and Spring Cloud Contract—from consumer interactions to provider verification, stub generation, data isolation, version management, and CI/CD.

After this lesson, you will be able to:

- Plan contract changes when providers and consumers do not deploy simultaneously.
- Identify all consumer versions still deployed or supported.
- Classify additive changes, breaking changes, and changes requiring multi-step migrations.
- Design expand, migrate, switch, and contract phases.
- Write consumer code tolerant of both old and new providers during transition.
- Roll out providers using dual-read/dual-write patterns where required.
- Use Pact Broker, provider verification, and `can-i-deploy` to safeguard rollouts.
- Combine Spring Cloud Contract generated tests/stubs with integration testing.
- Handle database migrations, message schemas, and feature flags under the same principles.
- Define stop conditions, rollbacks, and when legacy contracts may safely be deleted.

## 1. Why Phase Rollouts?

In a monolithic application, teams can often update server and client within a single release. With microservices, providers and consumers are independent deployments. For some window of time, multiple versions coexist:

- Checkout 4.1 is running on some instances.
- Checkout 4.2 has started rolling out.
- Pricing 3.7 is serving traffic.
- Pricing 3.8 is rolling out gradually.
- An older batch consumer still calls Pricing on a schedule.
- Another worker may only upgrade during a maintenance window.

If Pricing stops returning a field needed by Checkout 4.1 before every Checkout instance has upgraded, requests can fail or display corrupt data. If Checkout 4.2 starts requiring a new field before Pricing 3.8 provides it, the new consumer can fail immediately upon deployment.

A compatible change must consider both forward and backward directions:

- Can the new provider serve old consumers?
- Can the new consumer work with the old provider?
- During rollout, can the old provider and new consumer coexist?
- If one side rolls back, are the two versions still compatible?

### 1.1. Pre-Deployment Compatibility Matrix

Example of Checkout consuming Pricing:

| Consumer | Provider | Situation | Expectation |
| --- | --- | --- | --- |
| Checkout 4.1 | Pricing 3.7 | Before rollout | PASS |
| Checkout 4.2 | Pricing 3.7 | New consumer goes first | PASS if new field is optional/fallback |
| Checkout 4.1 | Pricing 3.8 | New provider goes first | PASS if old fields stay and new field is additive |
| Checkout 4.2 | Pricing 3.8 | After rollout | PASS |
| Checkout 4.1 | Pricing 3.9 with old field removed | Old consumer still running | FAIL if still depending on old field |

Do not test only the final version pair. Transitional pairs are usually where failures emerge.

### 1.2. Safe Rollout Rules

A phased compatible change typically follows these rules:

1. Expand the provider to support both old and new contracts.
2. Deploy consumers capable of reading both old and new data.
3. Switch consumers to use the new data once the provider is ready.
4. Track consumer versions still using the old contract.
5. Remove legacy behavior only after no supported consumer depends on it.

If you need to change a type or semantics, add a new field rather than changing the old field's meaning in place. For instance, do not change `price` from string to number under the same property name if old consumers deserialize it as `String`.

## 2. Classify the Change Before Writing Code

Not every change needs the same procedure. The first step is classifying impact.

| Change type | Example | Common risk |
| --- | --- | --- |
| Add optional response field | Add `discountMinor` | Strict consumers may reject unknown fields |
| Add required request field | Require `region` | Old consumers not sending the field will fail |
| Change type | `priceMinor` integer to string | Deserialization and legacy logic may fail |
| Change semantics | `null` from "unknown" to "not applicable" | Consumers misinterpret despite unchanged schema |
| Rename field | `customerId` to `buyerId` | Old consumers cannot find the field |
| Remove field | Drop `legacyPrice` | Old consumers still reading it will fail |
| Change message destination | `orders.created.v1` to `orders.created.v2` | Consumers may miss events |
| Change database representation | Convert `amount` to minor units | Old and new code may read/write differently |

### 2.1. Additive Is Not Always Safe

Adding a field to a response is usually compatible if consumers ignore unknown fields. However, it can break consumers if:

- Consumer JSON Schema sets `additionalProperties: false`.
- Jackson is configured to reject unknown properties.
- Consumer uses a strict decoder or schema registry policy disallowing new fields.
- A signature/hash is computed over the entire JSON representation.
- Consumer maps the payload to an internal model with strict validation.

Therefore, "just adding a field" is a hypothesis to verify, not a default conclusion.

### 2.2. Request Changes Are Usually More Sensitive

If a consumer sends requests to a provider and the provider begins requiring a new field, old consumers cannot automatically know to send it.

The safe pattern is usually:

- The provider first accepts both old and new requests.
- Consumers start sending the new field.
- The provider validates and uses the new field when present.
- Once all supported consumers send the new field, the provider may consider making it required.
- Remove legacy compatibility only after confirming no traffic relies on it.

### 2.3. Type or Meaning Changes Require a New Field

For example, `price` is currently string `"199000"` and the team wants integer `priceMinor: 199000`.

Do not change `price`'s type in place. Add `priceMinor`, preserve `price` during transition, and have new consumers read the new field with a controlled fallback.

Changing the semantics of `null` works the same way. If `null` previously meant "not yet calculated" and later means "not applicable", create an explicit field or status rather than silently changing meaning.

## 3. Practice Project: Adding discountMinor to Pricing API

### 3.1. Current Contract

Pricing returns:

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND"
}
~~~

Checkout 4.1 uses these three fields to display price. There is no discount field yet.

### 3.2. Target Contract

Pricing wants to add `discountMinor`:

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND",
  "discountMinor": 10000
}
~~~

Meaning:

- `priceMinor` is the list price in the smallest currency unit.
- `discountMinor` is the discount amount, which can be `0`.
- Payable price is computed as `priceMinor - discountMinor` if business rules specify so.
- If discount information is unavailable, the team must decide what missing, `null`, or `0` means.

In this example, `discountMinor` is optional during the initial phase; when present, it is a non-negative integer. New consumers must handle missing fields per agreed policy. Do not automatically treat `null`, missing, and `0` as identical if business rules distinguish them.

### 3.3. Stakeholders

| Component | Role | Change |
| --- | --- | --- |
| Pricing API | Provider | Add field while keeping old response working |
| Checkout | Consumer | Read new field with fallback |
| Pact Broker | Contract registry | Store Pact versions and verification results |
| Spring Cloud Contract | Provider-owned contract/test generation | Can generate provider tests and stub artifacts |
| CI/CD | Release gates | Verify compatibility before deployment |
| Monitoring | Runtime evidence | Track versions, parse errors, and adoption |

## 4. Phase 0 — Survey Consumers and Define Safety Conditions

Do not start by editing the provider immediately. First identify everyone using the contract.

Build an inventory:

- Consumer applications calling Pricing.
- Consumer versions currently deployed in each environment.
- Consumer versions already released and still supported.
- Batch jobs, scheduled jobs, mobile/backend gateways, or integration partners.
- Active development branches with new Pacts.
- Consumers with strict JSON parsing or schema validation.
- Clients not yet managed via Pact Broker.

Example:

| Consumer | Version | Environment | Depends on old response? | Owner |
| --- | --- | --- | --- | --- |
| `checkout-web` | `4.1.2` | Production | Yes | Checkout team |
| `checkout-web` | `4.2.0` | Staging | Adding discount | Checkout team |
| `order-reconciliation` | `2.6.1` | Production | Uses only `priceMinor` | Finance platform |
| `mobile-bff` | `3.4.0` | Production | Has strict schema | Mobile platform |

Do not ask only "which Pacts are published?" An un-published consumer or a legacy job outside the Broker may still be calling the provider. Supplement with deployment inventory, access logs, ownership registries, and runtime telemetry.

### 4.1. Define Current and Target Contracts

Write both JSON examples and state their semantics explicitly.

**Old Contract**

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND"
}
~~~

**Expanded Contract**

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND",
  "discountMinor": 10000
}
~~~

Answer these questions upfront:

- Can `discountMinor` be omitted?
- Is `null` allowed?
- Does `0` differ from missing?
- Does the field always appear once Pricing has computed it?
- Do old consumers reject unknown fields?
- How will new Checkout fall back when an old provider does not yet send the field?
- Are extra currency/rounding rules needed for discounts?

These answers are prerequisites for writing accurate Pact/SCC contracts.

## 5. Phase 1 — Prepare the Consumer to Read Both Old and New Responses

Deploy Checkout before Pricing begins depending on the new field.

Consumer code should:

- Read `priceMinor` and `currency` as today.
- Read `discountMinor` if sent by the provider.
- Have an explicit fallback when the field is absent.
- Not fail when the old provider has not yet emitted the field.
- Not confuse `null` with zero if semantics differ.

Example DTO:

~~~java
public record PriceResponse(
    String sku,
    long priceMinor,
    String currency,
    Long discountMinor
) {}
~~~

Use `Long` instead of primitive `long` if the field can be missing/null after deserialization. Note, however, that this DTO still cannot distinguish an absent field from an explicit `null`. If those two states differ in meaning, use a custom deserializer or presence-aware model.

Price calculation example:

~~~java
public Money payablePrice(PriceResponse response) {
    long discount = response.discountMinor() == null
        ? 0L
        : response.discountMinor();

    if (discount < 0 || discount > response.priceMinor()) {
        throw new InvalidPricingResponseException();
    }

    return new Money(
        response.priceMinor() - discount,
        response.currency()
    );
}
~~~

This illustrates a policy where `null`/missing is treated as no discount. If business logic must distinguish "not calculated" from "zero discount", represent them distinctly instead of using this fallback.

### 5.1. Consumer Contracts Must Test Both Old and New Providers

In Pact, Checkout can maintain an interaction depending only on legacy fields to ensure baseline behavior stays intact. When new Checkout adds the discount feature, add a dedicated interaction for the response with `discountMinor`.

Expected payload example:

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND",
  "discountMinor": 10000
}
~~~

Consumer tests should verify:

- List price is read accurately.
- The discount field maps properly.
- Missing/null is handled per policy.
- Discount is non-negative and does not exceed list price if that is an invariant the consumer protects.

Avoid overly broad matchers just to make the Pact pass. Matchers must reflect what Checkout genuinely requires.

### 5.2. Deploy Consumer Behind a Feature Flag

You can deploy Checkout 4.2 with new code while keeping the discount UI off. A feature flag separates two actions:

1. Deploying code capable of reading the new field.
2. Enabling usage of the field once the provider is ready.

Flags do not replace contract tests. The consumer must still handle old provider responses safely even when the flag is off, since the new code may run on other requests or the flag might be toggled accidentally.

### 5.3. Verify the New Consumer Against the Old Provider

Before deploying Pricing, run Checkout 4.2 against Pricing 3.7's stub or a fixture lacking `discountMinor`.

The objective is proving the new consumer still works with the old provider during rollout. This is the most critical version pair if the consumer deploys first.

## 6. Phase 2 — Expand the Provider While Preserving the Old Contract

Once new Checkout can read both old and new responses, Pricing can expand.

The new provider:

- Continues returning `sku`, `priceMinor`, and `currency`.
- Adds `discountMinor` when valid data exists.
- Does not change the type or semantics of old fields.
- Does not require consumers to send new fields if request contracts haven't changed.
- Does not delete old fields in the same release.

Response DTO example:

~~~java
public record PriceResponse(
    String sku,
    long priceMinor,
    String currency,
    Long discountMinor
) {}
~~~

Controller:

~~~java
@GetMapping("/api/prices/{sku}")
PriceResponse getPrice(@PathVariable String sku) {
    PricingResult result = pricingService.getPrice(sku);

    return new PriceResponse(
        result.sku(),
        result.priceMinor(),
        result.currency(),
        result.discountMinor()
    );
}
~~~

This is an abbreviated example; mapping must use your application's actual domain result and null policy.

### 6.1. Keep the Old Response Working

Provider 3.8 can return the new field, while old fields must remain unchanged in:

- Field names.
- JSON types.
- Semantics.
- Required/optional behavior.
- Currency and unit conventions.
- Error behavior relied upon by old consumers.

If the provider uses `@JsonInclude(NON_NULL)`, null fields may be omitted from JSON. That works if `discountMinor` is designed as optional; if the contract requires the field to always appear with `null`, configure the serializer and test the wire response accordingly.

### 6.2. Provider Verification

Run provider verification on Pricing 3.8 against all relevant consumer Pacts:

- Checkout 4.1 still needs the old response.
- Checkout 4.2 has the new interaction.
- `order-reconciliation` 2.6.1 still uses old fields.
- `mobile-bff` 3.4.0 has a strict schema that must be confirmed.

If a strict-schema consumer rejects the new field, handle that consumer before emitting the field broadly. A feature flag can limit emission during transition, provided both response states are verified.

### 6.3. Contract Testing with Spring Cloud Contract

If Pricing uses Spring Cloud Contract, provider-owned contracts can describe the expanded response and generated tests verify the implementation.

Illustrative Groovy DSL example:

~~~groovy
Contract.make {
    request {
        method GET()
        urlPath('/api/prices/sku-42')
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "sku-42",
            priceMinor: 199000,
            currency: "VND",
            discountMinor: 10000
        )
    }
}
~~~

Exact syntax depends on Spring Cloud Contract version and DSL. After generating provider tests, confirm they exercise controller/service wiring and serialize JSON properly. Do not test only the domain DTO before serialization.

Generated stub artifacts can be used by consumers to test clients. Tie stub versions to provider builds/commits so Checkout knows the exact contract artifact used.

## 7. Phase 3 — Deploy Provider and Consumer in Controlled Order

There are two common rollout orders. Choose based on the compatibility matrix.

### 7.1. Consumer-First When New Consumer Tolerates Old Response

In the `discountMinor` example, new Checkout already falls back if the field is absent. You can:

1. Deploy Checkout 4.2.
2. Confirm Checkout 4.2 works with Pricing 3.7.
3. Deploy Pricing 3.8 with the additive field.
4. Verify Checkout 4.2 reads the new field.
5. Enable the discount display feature flag.

This is convenient because the new consumer tolerates the old provider, and the new provider preserves the old response.

### 7.2. Provider-First When New Consumer Needs the Expanded Capability

If the provider must expose a new endpoint or field before the consumer can use it:

1. Deploy the provider supporting both old and new contracts.
2. Keep the new behavior disabled or optional.
3. Verify old consumers still PASS.
4. Deploy the new consumer.
5. Enable new behavior once the consumer is ready.

Provider-first is safe only if the new provider does not break old consumers.

### 7.3. Do Not Deploy Both Sides Assuming an Atomic Transaction

In practice, rolling deployments, autoscaling, retries, and multiple environments mean providers and consumers do not switch versions simultaneously. Never design a migration around the assumption that "both services will deploy within the same few minutes."

A safer assumption is that every version capable of coexisting within the rollout window must be compatible.

## 8. Phase 4 — Monitor Adoption and Enable New Behavior

After deploying new code, confirm runtime traffic actually uses the intended version.

Monitor:

- Share of requests handled by the new Checkout version.
- Provider version serving requests.
- Rate of responses containing `discountMinor`.
- Rate of null/missing/zero values.
- JSON deserialization or validation errors.
- Discount calculation errors.
- Consumer errors broken down by version.
- Feature flag exposure and rollback events.

Structured log example:

~~~json
{
  "service": "checkout",
  "consumerVersion": "4.2.0",
  "providerVersion": "3.8.1",
  "sku": "sku-42",
  "discountFieldState": "present",
  "discountMinor": 10000,
  "correlationId": "corr-42"
}
~~~

Do not log sensitive data or full payloads unnecessarily. Record just enough metadata to identify versions and field presence.

### 8.1. Gradual Flag Rollout

Enable the feature progressively for:

1. Internal test accounts.
2. A small canary traffic slice.
3. A subset of users or tenants.
4. All traffic once metrics stabilize.

Each step needs proceed and stop conditions. For example, if parse failure rates exceed a threshold or payable prices are wrong, turn off the flag and investigate before expanding.

### 8.2. Feature Flags Do Not Replace Compatibility

A flag can hide UI behavior without protecting consumer parsers from new responses. A provider might emit the new field for all traffic even before Checkout displays it. Hence you must still verify older consumer versions accept additive responses prior to release.

## 9. Phase 5 — Remove Legacy Contracts Only with Evidence

Once all supported consumers have migrated to `discountMinor`, the team might want to remove old fields or alter semantics. In this example we do not need to delete `priceMinor`, yet in real migrations the contract phase is a distinct step.

Prerequisites before removal:

- No deployed consumer version depends on the old field/endpoint.
- No released consumer version within the support window requires provider protection.
- Batch jobs, scheduled jobs, and integration partners have upgraded.
- Consumer version selectors and deployment records reflect reality.
- Provider verification no longer needs legacy Pacts per agreed policy.
- Runtime telemetry shows zero legacy traffic over an adequate observation window.
- A rollback or forward-migration plan exists if an overlooked consumer surfaces.
- Consumer owners confirm completion.

Never use "latest consumer version passed" as proof that all old consumers are gone. An older version may still be running in production.

### 9.1. Deprecation Before Removal

A typical roadmap includes:

1. Mark the old field/endpoint deprecated in documentation.
2. Emit warnings in logs/metrics when the legacy path is still called.
3. Announce migration deadlines and owners.
4. Deploy new consumers and confirm adoption.
5. Wait until the support window closes or confirm all deployed versions migrated.
6. Remove the field/endpoint in a separate release.
7. Run compatibility checks and monitor post-deployment errors.

Deprecation annotations or response headers do not guarantee consumers notice them. Coordinate through ownership and release processes.

## 10. Using Pact Broker to Guard Each Phase

Pact Broker stores consumer Pact versions, provider verification results, branch metadata, and deployment/release records. Together these answer whether a candidate version is compatible with relevant versions in an environment.

### 10.1. Consumer Pipeline

A typical Checkout pipeline:

1. Run consumer tests.
2. Generate Pact interactions for required behavior.
3. Publish Pact tied to an immutable consumer version.
4. Publish branch metadata.
5. Run `can-i-deploy` when preparing to deploy.
6. Deploy if the compatibility gate PASSES.
7. Record deployment after successful deployment.

Pacts must reflect the exact consumer code built. Never publish Pacts from different source than the artifact to be deployed.

### 10.2. Provider Pipeline

Pricing pipeline:

1. Build an immutable provider version.
2. Select consumer versions using appropriate selectors.
3. Run provider verification.
4. Publish verification results to the Broker.
5. Run `can-i-deploy` for the provider version if release policy requires it.
6. Deploy the provider.
7. Record deployment after successful rollout.

Provider verification proves the implementation satisfies selected interactions. It does not automatically validate consumer versions across all environments if selectors exclude them.

### 10.3. Consumer Version Selectors

During rollout, selectors should at minimum protect consumer versions currently deployed or released and still supported. Do not select only the latest branch if older versions remain in production.

Groups to consider:

- Versions deployed in production.
- Versions deployed in staging if that environment serves as a gate.
- Released versions still within the support window.
- Latest version on active development branches per policy.
- Newly published versions for early provider feedback.

Exact selectors depend on the organization and Pact Broker / provider verifier versions.

### 10.4. Pending and WIP Do Not Replace Production Gates

WIP Pacts help providers discover new Pacts from consumer branches early. Pending Pacts can keep a Pact not yet successfully verified on a provider branch from blocking the provider build when the feature is enabled.

However:

- A pending failure is still a failure.
- WIP selection does not prove compatibility.
- Never remove deployed consumers from selectors to turn a build green.
- Never use pending to bypass `can-i-deploy`.
- Never write deployment records before deployment succeeds.

During migration, WIP helps test new contracts before consumer release; `can-i-deploy` still guards the target environment at rollout.

## 11. Using Spring Cloud Contract for Provider-Owned Contracts

Spring Cloud Contract can serve as the provider-side contract source, generating provider tests and stub mappings. Across a multi-phase rollout:

- Keep old contracts while the provider must still serve old consumers.
- Add new contracts for new behavior.
- Run generated provider tests against the implementation.
- Publish versioned stub artifacts.
- Consumers use exact stub versions to test clients.
- Retire old contracts only when support policy permits.

For example, Pricing can keep a contract for the old response and add one with `discountMinor`. Clarify whether two contracts describe two valid behaviors or one expanded behavior; avoid conflicting contracts for the same endpoint.

### 11.1. Consumers Using Stubs During Transition

Checkout 4.2 should test at least:

- Old stub without `discountMinor`.
- New stub with `discountMinor`.
- Null/missing behavior if permitted by contract.
- Wrong type or invalid amount handled properly.

Stub Runner fetches stub artifacts by coordinates/version. Pin versions in CI for reproducibility; never rely on mutable snapshots as final release evidence.

### 11.2. Do Not Confuse Stubs with Provider Verification

Consumer tests with stubs prove the client works against the contract artifact. They do not prove the real Pricing implementation actually emits the field. Generated provider tests/verification must run against real Pricing in the provider pipeline.

## 12. Database Migrations Also Need Expand-and-Contract

Contract changes often accompany persistence changes. If Pricing needs to store discounts, do not deploy code requiring a new column before the database schema has that column.

Old schema example:

~~~sql
CREATE TABLE product_price (
    sku VARCHAR(64) PRIMARY KEY,
    price_minor BIGINT NOT NULL,
    currency CHAR(3) NOT NULL
);
~~~

To store discounts, expand with:

~~~sql
ALTER TABLE product_price
ADD COLUMN discount_minor BIGINT NULL;
~~~

This is the expand step. Making the new column nullable lets old code keep inserting if the database lacks new constraints. Still inspect defaults, triggers, ORM mappings, and real write paths.

### 12.1. Safe Database Sequence

1. **Expand schema:** add new columns/tables/indexes so old code keeps running.
2. **Deploy compatible code:** new code can read both old and new data.
3. **Dual-write or backfill:** write new data while maintaining old data if migration needs it.
4. **Switch reads:** move read logic to the new representation once data is ready.
5. **Stop old writes:** once no old code depends on the legacy write path.
6. **Contract schema:** drop old columns/tables in a separate release after confirming no consumers remain.

Do not combine `DROP COLUMN` with the first release of new code. If code rolls back after the old column is dropped, the old version may fail to start or fail queries.

### 12.2. Dual-Write Needs Consistent Error Handling

When writing both old and new columns:

- Update both values in the same transaction if in the same database.
- Define a source-of-truth rule when one write succeeds and the other fails.
- Add metrics to detect divergence.
- Ensure backfills are idempotent with checkpoints.
- Prevent old code from overwriting new data with stale values.

Dual-write is not automatically safe merely because two SQL statements live inside one method.

## 13. Message Contracts Also Need Phased Rollouts

Suppose Checkout emits `OrderCreated` and Inventory consumes it. The team wants to add `promotionCode`:

1. Consumer Inventory must first tolerate events missing the field.
2. Consumer deploys parsers and logic reading the new field if present.
3. Provider Checkout adds the optional field to events.
4. Provider verification and consumer contract tests verify both old and new events.
5. Once all consumers needing the field are deployed, the provider may rely on it.
6. Do not rename or drop old fields until all supported consumers have migrated.

### 13.1. Event Versioning

If a change cannot be additive-compatible, use a new event version or destination:

~~~text
orders.created.v1
orders.created.v2
~~~

During migration, the provider may publish both v1 and v2. Consumers migrate gradually to v2; v1 stops only once all subscriptions/consumers have left v1.

Prevent dual-publish from causing duplicate business processing. Use event identity/correlation and idempotency to distinguish the same business event emitted under two schema versions.

## 14. Rollback and Forward Recovery

A safe migration defines rollback paths before deployment.

### 14.1. Consumer Rollback

If Checkout 4.2 has a defect:

- It can roll back to 4.1 if Pricing preserves the old contract.
- If Pricing added the new field without removing old fields, Checkout 4.1 still works.
- If Pricing changed an old field's type or deleted it, rolling back the consumer may fail.

This is why providers must not drop old fields during the expand phase.

### 14.2. Provider Rollback

If Pricing 3.8 has a defect:

- It can roll back to 3.7 if Checkout 4.2 still falls back when the new field is absent.
- If Checkout 4.2 requires `discountMinor`, rolling back the provider breaks the consumer.
- Thus new consumers must tolerate the old provider until the rollback window closes.

### 14.3. Feature Flags and Kill Switches

Flags can disable new behavior without rolling back binaries. However, flags cannot restore a field deleted from an API or a column dropped from a database.

Use flags for business behavior; use expand-and-contract to preserve schema and wire contract compatibility.

### 14.4. Forward Recovery

Sometimes rollback is no longer safe—for instance, new data was written that old code cannot understand. Forward fixes are needed:

- Patch the provider to continue serving both old and new contracts.
- Restore compatible fields/columns.
- Temporarily disable feature flags.
- Deploy consumer parser fixes.
- Re-run contract verification.
- Resume rollout only when the compatibility matrix PASSES.

Never delete Pact verification failures or deployment records to make history look clean.

## 15. Rollout Stop Conditions

A rollout should halt if any of these signals appear:

- `can-i-deploy` FAILS for the target version.
- Provider verification fails against a deployed consumer version.
- New consumer fails against the old provider.
- New provider causes deserialization failures in old consumers.
- Request/message error rate exceeds threshold.
- Business calculation values are wrong, e.g., discount exceeds price.
- New field is missing/null beyond expected rates.
- Database dual-write divergence increases.
- Consumer version inventory is incomplete.
- Provider branch/version that published verification cannot be identified.
- Rollback path is no longer viable.

Stop conditions must be defined before rollout so the team does not push forward merely because most instances have already updated.

## 16. Phased Rollout Workflow

~~~mermaid
flowchart TD
  A["Contract change proposed"] --> B["Inventory consumers and versions"]
  B --> C["Write compatibility matrix + pact/schema"]
  C --> D["Deploy consumer with fallback"]
  D --> E{"New consumer works with old provider?"}
  E -- "No" --> X["Stop; fix consumer"]
  E -- "Yes" --> F["Expand provider, keep old contract"]
  F --> G["Provider verification + can-i-deploy"]
  G --> H{"Gates PASS?"}
  H -- "No" --> X
  H -- "Yes" --> I["Deploy provider via canary/rolling"]
  I --> J["Monitor errors and adoption"]
  J --> K{"Stable and sufficient coverage?"}
  K -- "No" --> R["Disable flag / safe rollback"]
  K -- "Yes" --> L["Enable new behavior"]
  L --> M["Confirm all supported consumers migrated"]
  M --> N{"No dependency on old contract?"}
  N -- "No" --> O["Keep old contract and continue monitoring"]
  N -- "Yes" --> P["Deprecate then contract in separate release"]
~~~

Each stage should have corresponding deployment records, version identity, and telemetry.

## 17. Detailed Rollout Matrix Example

| Stage | Checkout | Pricing | Maintained contracts | Gate to proceed |
| --- | --- | --- | --- | --- |
| 0. Baseline | 4.1 | 3.7 | Old | Inventory and Pact relationships complete |
| 1. Consumer ready | 4.2 fallback | 3.7 | Old | Checkout 4.2 passes with old stub |
| 2. Provider expand | 4.1/4.2 | 3.8 dual behavior | Old + new | Provider verification and consumer tests PASS |
| 3. Canary | 4.1/4.2 | 3.8 | Old + new | Metrics stable, zero parse failures |
| 4. Enable | 4.2 uses discount | 3.8 | Old + new | Adoption and business metrics PASS |
| 5. Retire old | New versions | 3.9 | New | No supported consumers using old contract |
| 6. Contract | New versions | 4.0 | New | Rollback window and deprecation policy complete |

You do not have to bump major/minor numbers exactly as illustrated. What matters is that version/build identities reflect real artifacts and every stage has an explicit gate.

## 18. Commands and CI Evidence to Retain

A Pact pipeline might have steps similar to:

~~~bash
# Consumer: run tests and publish pact for the built version
./mvnw test

# Provider: verify selected consumer pacts
./mvnw verify

# Before deploying the exact version to an environment
pact-broker can-i-deploy \
  --pacticipant pricing-service \
  --version "$PROVIDER_VERSION" \
  --to-environment production
~~~

These commands illustrate order, not a complete setup for every project. Pass Broker URL/credentials and provider version/branch per your integration. Never run `can-i-deploy` with a version different from the artifact about to be deployed.

A typical deployment flow:

1. Build artifact and record commit SHA.
2. Publish Pact/verification results.
3. Run compatibility gate.
4. Deploy artifact of the exact version.
5. Wait for deployment success.
6. Record deployment in Broker.
7. Monitor health and roll back if needed.

Never record a deployment before rollout actually completes. A deployment record is evidence that an environment runs that version, not a preparatory step.

### 18.1. Evidence to Retain

| Evidence | Used to answer |
| --- | --- |
| Consumer pact version + branch | What behavior did the consumer request? |
| Provider verification result | Which provider version passed that Pact? |
| Provider version + branch | Which source/build did verification run on? |
| `can-i-deploy` result | Was the version compatible with the target environment at check time? |
| Deployment record | Which version was actually deployed? |
| Runtime metrics | Is traffic still using old versions/behavior? |
| Migration log/checkpoint | How far along are database backfill or dual-write? |

## 19. Common Pitfalls During Phased Rollouts

| Symptom | Cause | Resolution |
| --- | --- | --- |
| New consumer fails with old provider | Consumer required new field too early | Add fallback or deploy expanded provider first |
| Old consumer fails with new provider | Provider changed type/dropped field or consumer rejects unknown fields | Keep old field; check parser strictness |
| Pact passes but production fails | Selectors omit deployed consumer or runtime config differs | Check deployment inventory and `can-i-deploy` |
| Provider build green but release gate fails | Allowed pending failure didn't block build; environment compatibility still fails | Inspect verification details and keep `can-i-deploy` |
| New provider has field but consumer doesn't see it | Serialization omits nulls or flag off | Check wire JSON and feature configuration |
| New field always null | Backfill/data source not ready | Check migration and data quality |
| Consumer rollback breaks requests | Provider already removed old contract | Restore compatibility path or forward fix |
| Provider rollback breaks new consumer | New consumer lacks fallback | Keep consumer backward-compatible during rollback window |
| Legacy consumer lacks Pact | Inventory relied solely on Broker | Supplement with access logs, deployment inventory, and owner review |
| `can-i-deploy` PASSES but rollout fails | Gate is a point-in-time snapshot; runtime/environment may differ | Monitor runtime, keep rollback ready, verify exact version |
| Dual-write data skew | Non-atomic writes or backfill race | Transactions, reconciliation, and idempotent backfill |
| Old contract removed too early | Relied on `latest` instead of deployed versions | Verify all supported/deployed consumers |
| WIP Pact treated as release approval | Confused early selection with compatibility gate | Keep selectors and `can-i-deploy` for releases |

## 20. Hands-on Exercise

You own the Pricing provider and Checkout consumer. Pricing response currently has `sku`, `priceMinor`, and `currency`. The team wants to add `discountMinor` while preparing database changes to store discounts.

### Part A — Planning

1. List all consumers calling Pricing, including APIs, batches, and workers.
2. Record deployed/released versions and support windows.
3. Determine whether any consumer rejects unknown JSON fields.
4. Write the old contract and expanded contract.
5. Define missing/null/zero semantics for `discountMinor`.
6. Create a compatibility matrix for old/new consumers and old/new providers.
7. Define stop conditions and rollback paths.

### Part B — Consumer-First Implementation

8. Add a nullable/optional field to the Checkout DTO.
9. Implement fallback per business policy.
10. Add a Pact interaction for the old response.
11. Add a Pact interaction for the new response.
12. Test missing, null, zero, negative, and discount exceeding price.
13. Run Checkout 4.2 against Pricing 3.7's stub artifact.
14. Deploy new Checkout with the feature flag disabled.

### Part C — Expanding the Provider

15. Add nullable `discount_minor` column via expand migration.
16. Deploy Pricing code capable of reading both old and new data.
17. Add the response field while preserving existing fields.
18. Generate/run Spring Cloud Contract provider tests.
19. Run Pact provider verification for supported consumer versions.
20. Publish verification results with accurate provider version/branch.
21. Run `can-i-deploy` before deploying the provider.
22. Deploy canary and inspect real responses.

### Part D — Enabling and Completing Migration

23. Monitor rate of responses with the new field and consumer error rate.
24. Enable feature flag across traffic cohorts.
25. Verify business totals and rounding.
26. Backfill discount data if needed.
27. Confirm dual-write shows no divergence.
28. Migrate all supported consumers to the new field.
29. Confirm no deployed versions depend on the old contract.
30. Deprecate and remove legacy paths only in a separate release.
31. Re-run compatibility gates and save deployment records.

**Passing criteria:** compatibility matrix exists; new consumer works with old provider; new provider serves old consumers; Pact/SCC verification results are tied to versions/branches; `can-i-deploy` runs before rollout; rollback path remains safe; legacy contracts are removed only after adoption evidence.

## 21. Pre-Phase Rollout Checklist

### Contract and Ownership

- [ ] Provider and all relevant consumers are identified.
- [ ] Deployed/released versions, batch jobs, and integrations are inventoried.
- [ ] Change is classified as additive, breaking, or semantic.
- [ ] Missing, null, zero, and default semantics are documented.
- [ ] Compatibility matrix covers version pairs coexisting during rollout.
- [ ] Migration owners and deadlines are agreed.

### Consumer

- [ ] New consumer reads old responses.
- [ ] New consumer reads new responses.
- [ ] Unknown fields are handled per policy.
- [ ] Pact interactions reflect actually needed behavior.
- [ ] Fallbacks do not mask invalid data or business errors.
- [ ] Feature flags have kill switches and telemetry.

### Provider

- [ ] New provider still satisfies the old contract.
- [ ] New field has explicit type, requiredness, and nullability.
- [ ] Generated provider tests or Pact verification run against real implementation.
- [ ] Stub artifacts are versioned and traceable.
- [ ] Provider branch/version metadata are accurate.
- [ ] Old fields are not deleted in the same release as expansion.

### CI/CD and Deployment

- [ ] Consumer version selectors cover deployed/released versions needing protection.
- [ ] WIP/Pending are not used in place of release compatibility gates.
- [ ] `can-i-deploy` runs for the exact artifact version and environment.
- [ ] Deployment records are written only after successful deployment.
- [ ] Runtime metrics track consumer/provider versions and contract errors.
- [ ] Rollback/forward recovery plan is tested.

### Contract Phase

- [ ] No deployed consumer depends on legacy behavior.
- [ ] Support windows and external integrations are confirmed.
- [ ] Deprecation was announced with telemetry in place.
- [ ] Database/message/API legacy path migrations are complete.
- [ ] Removal occurs in a separate release.
- [ ] Compatibility gates and runtime monitoring remain active after removal.

## Summary

**Compatible changes must be rolled out in an order where all coexisting versions can still communicate.** Inventory consumers first, expand the provider to preserve old contracts, deploy consumers with fallbacks, and enable new behavior once verification and runtime evidence confirm safety. Pact Broker manages Pact versions, provider verification, and deployment relationships; Spring Cloud Contract generates provider tests and stubs; `can-i-deploy` guards rollout decisions per environment. Apply the same expand, migrate, switch, then contract sequence to databases and messaging. Remove legacy contracts only after proving all supported consumers have migrated and the rollback window has closed.
