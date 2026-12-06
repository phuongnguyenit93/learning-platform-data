# Controlled Rollout When Changing Coercion Policies or Limits

Changing Jackson's type coercion policy or read limits can alter which requests are accepted, which are rejected, and how many resources a single payload can consume. A seemingly small configuration tweak—such as rejecting numeric strings sent to an `Integer` field or lowering the maximum string length—can impact many clients simultaneously. Applying changes directly to a shared mapper without inventorying contracts and monitoring traffic means failures surface only after production deployment.

A safe rollout treats Jackson configuration as part of the API contract. Before changing anything, identify which mappers are in use, which endpoints are affected, what real traffic looks like, and which clients still rely on legacy coercion. Then prepare compatibility tests, measure legacy input rates, roll out by traffic cohort, and keep a path to revert to the previous configuration if error rates or latencies cross thresholds.

For parser limits, enforce defense across multiple layers: body size at HTTP/gateway, token and nesting limits in Jackson, and element counts and invariants in DTOs/domains. No single limit protects the entire pipeline. Configuration must be managed centrally, remain immutable once the mapper begins serving, and be versioned so it can be compared across deployments.

## 1. Why Is Changing Coercion or Parser Limits Risky?

Jackson converts JSON tokens to Java types according to coercion rules. An application may currently accept flexible inputs such as:

```json
{
  "quantity": "12",
  "enabled": "true",
  "price": 19.0
}
```

If the new policy requires `quantity` to be a JSON number, `enabled` to be a JSON boolean, and `price` to be a strictly typed integer/decimal, previously succeeding requests may begin failing. That may be the right contract change, yet you must know which clients still send legacy formats.

Similarly, lowering a read limit from a very large value blocks abnormal payloads, yet can also reject legitimate requests containing long descriptions, large lists, or deeply nested JSON. Raising limits also carries risk: larger payloads increase allocations, parse times, and GC pressure.

Common impacts:

- Requests previously coerced successfully now return `400` errors.
- Requests with strings/numbers/arrays exceeding limits are rejected.
- Old and new clients send the same field using two different types.
- A shared mapper changes behavior across unrelated endpoints.
- The parser rejects requests before Bean Validation can inspect the DTO.
- Error rates, retry rates, or queue backlogs rise after rollout.
- New limits affect log ingestion, event consumers, or batch jobs even though the change targeted only HTTP APIs.

Therefore, never roll out parser policy changes as an internal compatibility-free refactor. They are observable behavioral changes for producers and consumers.

## 2. Identifying Current Policy Before Editing

Before editing mappers, determine the exact running configuration. Jackson draws settings from multiple sources:

- `ObjectMapper` instantiated directly in code.
- Spring Boot auto-configuration and application properties.
- `Jackson2ObjectMapperBuilder` customizers.
- Registered modules or mix-ins.
- `ObjectReader`/`ObjectWriter` with per-instance features.
- `JsonFactory` with `StreamReadConstraints` and parser features.
- Annotations on DTOs such as `JsonFormat`, `JsonSetter`, `JsonDeserialize`.
- Custom deserializers/coercion config by logical type or class.

Do not search only for `new ObjectMapper`. In Spring, controllers may receive mappers configured via message converters; another service may build its own mapper; Kafka consumers may use independent mappers.

### 2.1. Inventorying Mappers and Boundaries

Build an inventory per data-reading path:

| Boundary | Mapper/Factory | DTO or Schema | Consumer | Key Settings |
|---|---|---|---|---|
| Public REST API | Spring MVC converter | Request DTO | Mobile/web/partner | Coercion, unknown fields, body limit |
| Internal REST | Internal mapper | Command DTO | Other services | Strict types, version |
| Kafka consumer | JSON/CBOR mapper | Event DTO | Producer service | Schema/version, payload limit |
| Batch import | Dedicated mapper | Import record | File producer | Document size, collection count |
| Admin endpoint | API mapper/converter | Admin DTO | Operator | Strict parsing, audit |

Do not assume every boundary needs the exact same strictness. Public APIs may need compatibility during transitions; untrusted file imports may need tighter limits; event consumers need multi-schema-version support.

### 2.2. Confirming Which Mapper Spring Actually Uses

In Spring MVC, request bodies are read by the `HttpMessageConverter` matching `Content-Type`. Multiple converters and multiple `ObjectMapper`s may exist. For JSON endpoints, inspect the registered JSON converter and the mapper bound to it.

A custom mapper constructed inside a service does not necessarily affect `@RequestBody`. Conversely, modifying a global mapper can affect endpoints outside the intended scope.

In integration tests, verify through `MockMvc` or `WebTestClient` matching your stack. Unit tests instantiating a fresh mapper prove only that mapper, not the production mapper.

## 3. Coercion in Jackson

Coercion is converting a JSON token into a Java type different from the token's natural type—for instance, converting the string `"42"` to `Integer` `42`, or number `1` to `Boolean` under certain settings.

Coercion helps with legacy data, yet blurs contracts when producers send inconsistent types. When serving multiple clients, decide explicitly which coercions are allowed and which must be rejected.

### 3.1. Token Shapes to Watch

| JSON Token | Example | Target Types Potentially Affected |
|---|---|---|
| String | `"12"` | Integer, decimal, boolean, enum, date |
| Integer | `12` | String, enum ordinal, boolean depending on config |
| Float | `12.5` | Integer if float-to-int is permitted |
| Boolean | `true` | Certain scalar types if coercion is enabled |
| Null | `null` | Reference, primitive, or setter policy |
| Array | `[12]` | Single value as array / unwrap single value |
| Object | `{}` | POJO, map, or empty-object coercion |
| Empty string | `""` | Null/empty/default depending on target and config |

Do not enable or disable coercion globally based on a single example. Identify the specific logical types and input shapes you want to control.

### 3.2. Disabling Common Coercions

Jackson offers scoped features. For example, if integer fields must reject floating-point tokens:

```java
ObjectMapper mapper = JsonMapper.builder()
    .disable(DeserializationFeature.ACCEPT_FLOAT_AS_INT)
    .build();
```

If enums must reject numeric ordinals:

```java
ObjectMapper mapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_NUMBERS_FOR_ENUMS)
    .build();
```

If an API must not automatically wrap a scalar into an array, keep `ACCEPT_SINGLE_VALUE_AS_ARRAY` disabled. If a single-element array must not unwrap into a scalar, keep `UNWRAP_SINGLE_VALUE_ARRAYS` disabled.

Defaults and interactions for these features depend on version and configuration. Check your running Jackson version and test behavior with real inputs. Never rely on memory of another version's defaults.

### 3.3. `CoercionConfig` by Logical Type

Jackson 2.x provides `CoercionConfig` to define behavior per logical type and input shape. Illustrative example rejecting strings for integers:

```java
ObjectMapper mapper = JsonMapper.builder().build();

mapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(CoercionInputShape.String, CoercionAction.Fail);
```

You can set a separate policy for empty strings:

```java
mapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(CoercionInputShape.EmptyString, CoercionAction.Fail);
```

Common actions include:

| `CoercionAction` | Meaning |
|---|---|
| `Fail` | Reject that input shape |
| `TryConvert` | Attempt conversion via deserializer |
| `AsNull` | Interpret as `null` |
| `AsEmpty` | Use target type's empty value |

`CoercionInputShape` includes shapes like `String`, `Integer`, `Float`, `Boolean`, `Array`, `Object`, `Binary`, `EmptyString`, `EmptyArray`, and `EmptyObject`. Exact options depend on Jackson version.

`CoercionConfig` offers finer control than global features. Still, configuring by logical type affects many classes. If only one property needs a special rule, consider a custom deserializer or dedicated DTO type to avoid altering unrelated boundaries.

### 3.4. `CoercionConfig` by Class

You can configure specific Java types:

```java
mapper.coercionConfigFor(Quantity.class)
    .setCoercion(CoercionInputShape.String, CoercionAction.Fail);
```

This fits when a value object has a stricter contract than general scalars. Verify exact APIs against your Jackson version and deserializer types.

Do not use class-level coercion to replace domain validation. Coercion governs which input representations convert into objects; constructors/factories must still enforce value invariants after parsing.

### 3.5. Empty String and `null` Need Separate Policies

Empty strings, whitespace-only strings, and `null` are three distinct inputs. If an API treats empty strings as invalid while allowing `null` on certain fields, do not use a global setting that equates them.

Example:

```java
public record UpdateProfileRequest(
    @NotBlank String displayName,
    String optionalNote
) {}
```

`displayName` can be rejected by `@NotBlank` after binding; `optionalNote` may allow `null` or empty strings per contract. Enabling global coercion turning empty strings into `null` can alter behavior differently across those two fields.

Separate parsing policy from validation policy:

- Parsing: which tokens can convert into Java types?
- Validation: is the bound Java value valid?
- Domain: is that value valid in the current business state?

## 4. Controlling Coercion by Data Type

### 4.1. Integers and Decimals

Check:

- Is `"12"` accepted as `12`?
- Is `12.0` accepted into `Integer`?
- Is `12.7` rejected or truncated?
- Do out-of-range values produce clear errors?
- Are empty string and `null` handled distinctly?

For money, use `BigDecimal` and specify scale/precision. Avoid accepting floats and implicitly coercing them to integers or decimals. A parser policy change does not replace `@Digits`, `@DecimalMin`, `@DecimalMax`, or domain validation.

### 4.2. Booleans

Some legacy systems send `"true"`, `"false"`, `"1"`, or `"0"` as strings. If the new contract requires JSON boolean tokens, identify which legacy forms must remain supported during transition.

Never assume all string/number boolean forms are accepted identically by Jackson. Write tests for each token shape on the exact mapper.

### 4.3. Enums

When enums are read from strings, decide how to handle:

- Valid enum names.
- Unknown names.
- Empty strings.
- `null`.
- Numeric ordinals.
- Case variations.

Do not use ordinals as a long-term contract because constant order can change. If tolerant handling is needed for new enum values, consider an unknown sentinel or custom deserializer with clear rules. Test unknown values so errors do not silently collapse into dangerous default states.

### 4.4. Dates and Times

Changing date coercion or formats can cause old clients to send numeric timestamps while new clients send ISO-8601 strings. Use the Java Time module and explicit `JsonFormat`/formatters. Define timezone, offset, precision, and epoch units if numbers are accepted.

Do not roll out date/time format changes at the same time as scalar coercion changes without separate tests; if requests fail, pinpointing the cause becomes difficult.

### 4.5. Arrays and Collections

Policies like `ACCEPT_SINGLE_VALUE_AS_ARRAY` can allow:

```json
{"tags": "java"}
```

to convert into a one-element list, while the contract expects:

```json
{"tags": ["java"]}
```

Disabling this coercion rejects clients sending scalars. Test empty arrays, arrays with `null` elements, oversized arrays, and nested arrays.

### 4.6. Objects and Maps

An empty object `{}` may instantiate a POJO with default values or an empty map. An object token sent to a scalar field is normally a binding error, though custom deserializers can alter behavior. Test empty objects, deeply nested objects, maps with many entries, and oversized keys.

## 5. Jackson Read Limits

Jackson Core provides `StreamReadConstraints` to restrict certain input properties before databinding allocates objects. This API was introduced in Jackson Core 2.15; check module versions if using an older line.

Limits commonly needing attention:

- Maximum nesting depth.
- Maximum string length.
- Maximum number token length.

Newer versions may add additional constraint types. Configure only APIs available in your application's dependency version.

### 5.1. Configuring `StreamReadConstraints`

Example:

```java
StreamReadConstraints constraints = StreamReadConstraints.builder()
    .maxNestingDepth(100)
    .maxStringLength(1_000_000)
    .maxNumberLength(100)
    .build();

JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(constraints)
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
```

These numbers illustrate configuration syntax, not universal recommended values. Derive limits from the largest measured valid payload plus a reasonable safety margin, and set thresholds per boundary where requirements differ.

String length limits follow Jackson Core's token length definition, which does not always equal HTTP byte counts or user-perceived characters. Unicode, encoding, and compression make those numbers diverge.

### 5.2. Document Size Limits at Transport

`StreamReadConstraints` does not replace HTTP request body size limits. Enforce limits at:

- API gateways or reverse proxies.
- Servlet containers/servers.
- Multipart/upload handlers if applicable.
- Message brokers or consumer clients.
- The application layer before buffering the entire body if reading streams manually.

Gateway limits block oversized payloads early before they consume JVM resources. Still, enforce limits inside the application because not all traffic paths pass through the same gateway.

### 5.3. Collection Element Count Limits

A JSON array can contain huge numbers of small elements whose individual strings/numbers all stay within token limits:

```json
{"ids": [1, 2, 3, 4, 5]}
```

`StreamReadConstraints` does not replace domain-specific element count limits. Use:

- Bean Validation such as `@Size(max = ...)`.
- Constructors/factories checking size when invariants belong to the domain.
- Custom deserializers when you must abort reading early before allocating a huge collection.
- Request body limits to impose an overall ceiling.

Example:

```java
public record BulkLookupRequest(
    @NotEmpty
    @Size(max = 500)
    List<@NotNull Long> ids
) {}
```

Bean Validation runs after binding, so it does not prevent Jackson from building a huge list before the validator rejects it. For payloads with high-volume risk, combine body limits with custom streaming/count caps to bound allocation during parsing.

### 5.4. Nesting Limits and Recursive Structures

Deeply nested objects can stress stack, CPU, and memory:

```json
{"node":{"child":{"child":{"child":{}}}}}
```

`maxNestingDepth` at the parser caps depth before binding the entire object graph. Additionally, domain models may need their own depth cap if a field permits tree structures.

Do not set depth too low if valid formats have legitimate nesting; measure production payloads and test boundaries right below, at, and above the limit.

### 5.5. Number Length and Numeric Range Are Two Separate Checks

`maxNumberLength` bounds the length of a numeric token in JSON. It does not replace type-range or business checks:

- A short numeric token can still exceed the `Integer` range.
- A long decimal token may pass parser limits yet exceed permitted precision.
- A huge number may parse into `BigInteger` yet remain invalid for the domain.

Use parser limits to cap read cost; use type binding and validation/domain logic to verify values.

## 6. Multi-Layer Limits

A sound safety policy spans multiple layers:

| Layer | Example Limit | Goal |
|---|---|---|
| Gateway/proxy | Body bytes, timeout, rate limit | Block oversized requests before the JVM |
| HTTP server | Request size, connection/read timeout | Protect server resources |
| Jackson Core | Nesting, string length, number length | Block oversized tokens/pathological structures |
| Databinding | Coercion, unknown properties, duplicate detection | Protect type contracts |
| DTO validation | List size, text length, range | Validate requests after binding |
| Domain/service | Quotas, batch counts, business bounds | Protect business logic and state |
| Storage/queue | Record size, retention, batch limit | Avoid pushing oversized data into infrastructure |

Layers do not substitute for each other. For example, `@Size(max=500)` does not stop the parser from allocating a one-million-element list before validation runs. Conversely, body limits do not guarantee valid emails or in-range amounts.

### 6.1. Watch Decompression

If the gateway or application accepts compressed requests, compressed byte limits may appear small while decompressed bytes are huge. Control post-decompression size and compression ratios at the decompression layer. Never allow clients to send tiny payloads that expand into massive data before Jackson reads them.

### 6.2. Watch Streaming and Buffering

If a controller receives `@RequestBody SomeDto`, the converter reads the body and builds the object. If the application buffers the full body to log it and then parses again, memory cost doubles or worse. Avoid reading bodies multiple times unnecessarily.

For large file imports, consider a streaming parser processing records one by one instead of deserializing the whole file into one collection. Streaming also needs limits on record count, total bytes, duration, and per-record size.

## 7. Centralized Mapper Configuration Management

Mappers must be fully configured before being shared across threads. `ObjectMapper` is designed for reuse once configured; do not mutate coercion/features dynamically on an instance serving requests.

Create a factory/configuration class:

```java
public final class JsonMapperFactory {
    private JsonMapperFactory() {}

    public static ObjectMapper createPublicApiMapper() {
        StreamReadConstraints constraints =
            StreamReadConstraints.builder()
                .maxNestingDepth(80)
                .maxStringLength(500_000)
                .maxNumberLength(80)
                .build();

        JsonFactory factory = JsonFactory.builder()
            .streamReadConstraints(constraints)
            .build();

        return JsonMapper.builder(factory)
            .disable(DeserializationFeature.ACCEPT_FLOAT_AS_INT)
            .enable(DeserializationFeature.FAIL_ON_NUMBERS_FOR_ENUMS)
            .build();
    }
}
```

This is an illustrative profile. Adjust values to match your contracts and version. If a legacy partner requires a mapper with different coercion, build a separate profile and bind it to the corresponding converter/boundary.

### 7.1. Using `ObjectReader` for Specific Read Policies

`ObjectReader` is an immutable configuration view suited to a single read or specific use case:

```java
ObjectReader strictReader = mapper.readerFor(CreateOrderRequest.class)
    .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .without(DeserializationFeature.ACCEPT_FLOAT_AS_INT);
```

`ObjectReader` helps customize read behavior per target type without mutating the base mapper. However, not every coercion or constraint can be overridden through a reader if it belongs to `JsonFactory`/mapper configuration. For parser constraints, create dedicated factories/mappers per required profile.

### 7.2. Never Mutate Mappers After the Application Starts

Avoid toggling features on a shared mapper inside request handlers or while the mapper is shared. Mutating runtime configuration causes unpredictable behavior across concurrent requests. Build mapper/reader profiles before serving traffic; when policies change, roll out new configurations via versions/canaries.

### 7.3. Name Profiles by Contract

Names like `strictMapper` or `looseMapper` are too vague. Names tied to boundaries are clearer:

- `publicApiV1Reader`
- `partnerLegacyReader`
- `internalEventV2Reader`
- `bulkImportReader`

Describe profiles by contract rather than just a list of features. For example, `partnerLegacyReader` temporarily accepts numeric strings until the partner migrates; `publicApiV2Reader` requires JSON numbers.

## 8. Designing Compatible Changes

Before changing policies, classify each change:

| Change | Compatibility Impact |
|---|---|
| Rejecting string-to-integer coercion | Potentially breaking for clients sending numeric strings |
| Rejecting float-to-integer | Potentially breaking for clients sending `1.0` for integer fields |
| Rejecting unknown properties | Potentially breaking when clients add new fields |
| Lowering max string length | Potentially breaking for valid long payloads |
| Lowering max nesting depth | Potentially breaking for deep document trees |
| Lowering body size | Potentially breaking for large batch requests |
| Rejecting `null` for primitives/creators | Potentially breaking for clients sending explicit `null` |
| Lowering max collection size | Potentially breaking for batch clients |

Stricter changes are generally breaking for previously accepted inputs. Relaxing limits causes fewer client errors yet increases resource-consumption risk.

### 8.1. Expand-and-Contract

A practical rollout sequence:

1. Announce the new contract and upcoming thresholds.
2. Add telemetry measuring how many requests the new policy would reject.
3. Update clients/producers to send proper types and sizes.
4. Retain legacy reading support during transition if needed.
5. Roll out the strict reader to a small traffic cohort.
6. Monitor error and resource metrics.
7. Expand gradually to all traffic.
8. Remove the compatibility path after the announced deprecation window.

Not every change requires keeping two readers long-term. The goal is creating time to observe and update producers before rejecting legacy inputs.

### 8.2. Version Endpoints or Media Contracts When Semantics Change Significantly

If legacy coercion is part of a contract widely relied upon by clients, consider versioning the endpoint, media type/profile, or event schema rather than silently changing behavior on the same version.

For example:

- `/api/v1/orders` continues accepting legacy numeric strings during the support window.
- `/api/v2/orders` requires numeric tokens.
- Or use a dedicated request schema/event version if the system already supports versioning.

Do not create a new version solely for an unobservable internal change. Versioning should reflect contract changes consumers must handle.

## 9. Observing Before Enabling Strict Policies

To know which coercions are actually occurring, add intentional telemetry. Jackson does not provide an out-of-the-box dashboard of every coercion triggered. You can use:

- Standardized gateway/request logs.
- Custom deserializers or parser instrumentation on critical fields.
- Metrics from mapping errors when strict mode runs in canary.
- Bounded sampling on requests with sensitive data stripped.
- Client version/headers to group traffic by producer.

Never log raw values or bodies just to measure coercion. You can log token shape, allowlisted field path, endpoint, and client version without logging values.

### 9.1. Recommended Metrics

Useful metrics:

| Metric | Purpose |
|---|---|
| `request_body_unreadable_total` | Count parse/binding errors |
| `coercion_rejection_total` | Count inputs rejected by the new policy |
| `parser_constraint_violation_total` | Count payloads exceeding parser limits |
| `request_body_bytes` | Track request size distribution |
| `json_nesting_depth` | Track observed depth if instrumented |
| `collection_size` | Track batch/list sizes per endpoint |
| `validation_failure_total` | Count Bean Validation failures |
| `request_latency` | Detect slow parsing/validation |
| `allocation/GC metrics` | Monitor memory pressure |

Metric labels must have low cardinality. Use endpoint template, policy profile, client category, or failure category. Never use raw URLs containing IDs, field values, user IDs, or exception messages as labels.

### 9.2. Distinguishing Parser Failures from Validation Failures

Monitoring only aggregate HTTP `400`s hides whether coercion changes or parser limits caused failures. Separate:

- Jackson parse/binding errors.
- Parser constraint violations.
- Bean Validation violations.
- Spring parameter conversion errors.
- Domain/business rule failures.

This ensures you roll back the right change and avoids mistaking a spike in invalid business data from clients for a parser config regression.

### 9.3. Sampling and Privacy

If you need example payloads:

- Sample only a small percentage.
- Redact sensitive fields before saving.
- Enforce short retention.
- Restrict log access.
- Never log tokens/passwords/secrets.
- Do not push oversized bodies into the logging pipeline.

In many cases, token shape and field path suffice to see what type a client is sending; storing actual values is unnecessary.

## 10. Testing Before Rollout

A policy change should have multiple test layers.

### 10.1. Unit Tests for Coercion

For each critical type, test inputs:

```json
{"quantity": 12}
{"quantity": "12"}
{"quantity": 12.0}
{"quantity": 12.7}
{"quantity": null}
{"quantity": ""}
```

Assert which inputs are accepted, which are rejected, and the expected exception category. Test numeric range boundaries as well.

### 10.2. Boundary Tests for Parser Constraints

For `maxNestingDepth = N`, test:

- Payload with depth `N - 1`.
- Payload with depth `N`.
- Payload with depth `N + 1`.

Do the same for `maxStringLength` and `maxNumberLength`: test right below, at, and above the limit. Account accurately for how Jackson defines length and encoding; do not test only a short ASCII string and extrapolate behavior to Unicode.

Helper for generating nested JSON in tests:

```java
String nestedJson(int depth) {
    return "[".repeat(depth) + "0" + "]".repeat(depth);
}
```

Use this helper with a bounded mapper to verify the parser stops at the expected threshold. Keep depth modest so unit tests stay fast instead of building massive payloads.

### 10.3. HTTP Integration Tests

Use `MockMvc` to confirm:

- Proper `Content-Type` handling.
- Bodies are read by the production converter/mapper.
- Parser errors return the expected error response contract.
- Bean Validation errors remain distinct.
- Services are not invoked when bodies are rejected.
- Largest valid requests still succeed.

Testing `ObjectMapper` directly does not verify gateway/server body limits or confirm Spring converters use that mapper.

### 10.4. Compatibility Fixture Tests

Save representative JSON fixtures for active clients/versions:

- Payloads from old clients.
- Payloads from new clients.
- Missing optional fields.
- Explicit `null`s.
- Legacy numeric strings/floats/enums.
- Largest valid payloads.
- Deepest valid nested structures.
- Unknown fields if allowed by contract.

Fixtures must contain no secrets or real personal data. Use synthetic data matching shapes and sizes.

### 10.5. Consumer-Driven Contract Tests

When multiple producers/consumers exist, test contracts on both sides:

- Producers test the payloads they emit.
- Consumers test payloads from older producer versions.
- Compatibility tests confirm new consumers read legacy data.
- If a new strict policy rejects an input, test the error response and version contract.

Tests involving only new producers and new consumers miss issues affecting older clients still running in production.

## 11. Canary Rollout and Gradual Expansion

Once tests pass, roll out changes in phases:

1. **Stage 0 — Baseline.** Record request volume, parse/binding errors, p95/p99, body size, memory, and GC before changing anything.
2. **Stage 1 — Observe.** Enable metrics or shadow analysis to measure how many requests the new policy would reject. Do not log sensitive raw payloads.
3. **Stage 2 — Canary.** Enable the strict policy for a selected group of instances, tenants, or clients.
4. **Stage 3 — Expand.** Gradually widen traffic coverage while error rates and resource metrics stay stable.
5. **Stage 4 — Enforce.** Apply the new policy across the entire boundary and retire compatibility paths as planned.
6. **Stage 5 — Verify.** Confirm no producers still rely on legacy coercion; update documentation and config versions.

Choose canary cohorts thoughtfully. If legacy clients hit only a specific cluster or tenant, random instance-based splitting may not be representative. Use client ID/version or tenant cohorts when possible.

### 11.1. Shadow Parsing

In some situations, you can read the same payload under both old and new policies to measure differences before enforcement. This is shadow parsing:

1. Read the body once or keep a safe bounded byte buffer.
2. Parse with the current mapper to preserve production behavior.
3. Parse the copy with the candidate mapper.
4. Emit metrics when outcomes differ without invoking business logic twice.

Do not parse the body twice by reading an already-consumed `InputStream`. If shadow parsing buffers bodies, cap buffer sizes and evaluate memory cost. Never run custom deserializers with side effects twice; use pure mappers on the shadow path.

Shadow parsing does not replace canary enforcement. It measures differences across observed traffic, but does not guarantee every edge case was encountered.

### 11.2. Do Not Toggle Strictness with a Mutable Flag Inside a Mapper

A feature toggle can select between two pre-configured readers/mappers:

```java
ObjectReader legacyReader = legacyMapper.readerFor(CreateOrderRequest.class);
ObjectReader strictReader = strictMapper.readerFor(CreateOrderRequest.class);

ObjectReader selected = rolloutPolicy.useStrictReader(clientId)
    ? strictReader
    : legacyReader;

CreateOrderRequest request = selected.readValue(bodyBytes);
```

This is an architectural example. `rolloutPolicy` should make deterministic cohort decisions and be observable; never mutate the mapper during a request. With Spring MVC, per-request reader selection may require a dedicated converter or controlled body-reading abstraction. Do not swap global converters per request without understanding Spring's lifecycle.

## 12. Post-Deployment Monitoring

After each rollout stage, compare against baseline:

- `HttpMessageNotReadableException` rate by endpoint/client cohort.
- Parser constraint violation rate.
- Bean Validation error rate to check whether input mix shifted.
- p50/p95/p99 latency.
- Request body size distribution.
- CPU, allocation, heap, GC pauses.
- Retry rates and broker/queue backlogs.
- Success rate of valid requests from older clients.

Do not look solely at absolute error counts. When traffic rises or falls, use rates over total requests per cohort. Compare matching time windows and endpoint types when seasonality exists.

### 12.1. Rollout Halt Thresholds

Set thresholds before canarying:

- Error rate rises above baseline by an agreed margin.
- A key client/tenant sees a sharp spike in rejections.
- Largest valid requests begin failing.
- p95/p99 or CPU/GC exceeds SLOs.
- Consumer backlogs or retries climb continuously.

Exact thresholds depend on the service. Do not wait for a full outage to roll back; impacting one critical cohort can justify halting expansion.

## 13. Rollback and Forward Fix

Before rolling out, prepare a path back:

- Keep the previous configuration version ready.
- Be able to switch back to the tested legacy reader/mapper.
- Know whether reverting requires restarting instances or only changing deployment configuration.
- Have metrics confirming traffic returned to old behavior.
- Document whether rolling back disables critical security limits.

If a change was meant to block dangerous inputs, rolling back to an overly permissive policy can reopen the vulnerability. In that case, roll back coercion while keeping body/parser limits, or apply temporary allowlists for affected clients.

### 13.1. Distinguishing Code Rollback from Data Rollback

Changing parser policies rarely alters database schemas, yet may leave rejected or dead-lettered messages in queues. On rollback:

- Determine whether rejected messages should be replayed.
- Retain original payloads in the DLQ per retention/security policies.
- Never replay a permanently failing message infinitely.
- If clients already updated payloads to the new contract, confirm the legacy reader can still read them.

### 13.2. When Should You Forward-Fix?

If the new policy is sound yet a chosen limit was simply too low, raising the limit deliberately may be better than a full rollback. If new coercion rules exposed clients violating contracts, updating those clients may be more appropriate than loosening the policy for everyone. Base decisions on data, safety, and published contracts.

## 14. Changing Limits: Both Raising and Lowering Need Planning

### 14.1. Lowering Limits

Lowering limits is typically breaking for valid payloads larger than the new threshold. Workflow:

1. Measure real distributions and find valid p99/max values.
2. Identify which payloads exceed the new threshold and which clients emit them.
3. Notify producers or cap producer batch sizes.
4. Enable warning metrics before enforcement.
5. Lower in steps if possible.
6. Canary and monitor rejection rates.

### 14.2. Raising Limits

Raising limits lets the system accept more resource-intensive payloads. Before raising:

- Load test with the new maximum payload.
- Estimate memory per concurrent request.
- Check timeouts and backpressure.
- Confirm proxy/server limits are aligned.
- Check how many elements one body can generate.
- Consider streaming instead of raising buffers/limits.

Do not raise all limits at once. Changing one dimension at a time helps pinpoint causes if latency or memory shifts.

### 14.3. Setting Limits per Endpoint/Use Case

A metadata-upload endpoint may need long strings; a user-creation endpoint does not. A bulk API may allow lists of up to 500 elements; a single-item API needs one object.

If every endpoint shares a single global mapper, a shared limit may be too loose or too tight. Use dedicated converters/mappers per endpoint group, DTO-specific validation, and route-level transport limits. Ensure separate mappers still share a security baseline and do not introduce gaps through missing settings.

## 15. Environment-Consistent Configuration Management

Never let dev, staging, and production drift silently into different coercion/limit settings:

- Store configs in code or versioned configuration sources.
- Log a startup summary of policy profiles and limits without logging secrets.
- Expose config versions via build metadata or controlled diagnostic endpoints.
- Test production-like profiles in CI/staging.
- Do not allow operators to mutate mapper settings at runtime via admin endpoints.

If limits are configurable via environment variables, validate ranges at startup. Negative, null, or excessive values must fail startup clearly rather than falling back silently to defaults.

Properties example:

```yaml
app:
  json:
    policy-version: strict-v2
    max-nesting-depth: 80
    max-string-length: 500000
    max-number-length: 80
    max-request-bytes: 2000000
    max-bulk-items: 500
```

This illustrates config structure. Bind each value into validated configuration properties and use them to build factories/mappers at startup. `max-request-bytes` must be enforced by the server/gateway or body reader; it is not automatically enforced by `StreamReadConstraints`.

## 16. Spring Boot Configuration and Message Converters

In Spring Boot, mappers can be customized via `Jackson2ObjectMapperBuilderCustomizer` or `ObjectMapper` beans depending on the application. Avoid defining multiple beans of the same type without qualifiers and leaving injection ambiguous.

Customizer example:

```java
@Configuration
public class JacksonConfiguration {

    @Bean
    Jackson2ObjectMapperBuilderCustomizer strictJsonPolicy() {
        return builder -> builder.featuresToDisable(
            DeserializationFeature.ACCEPT_FLOAT_AS_INT
        );
    }
}
```

This customizer applies to mappers built by the builder; it does not automatically configure any `ObjectMapper` instantiated directly via constructor. For `StreamReadConstraints`, control the `JsonFactory` used by the mapper. Depending on Spring Boot/Jackson versions, a custom factory or explicit mapper bean may be required.

If the application registers a custom `MappingJackson2HttpMessageConverter`, check that it uses the intended mapper and that converter ordering is right. Integration tests should send real HTTP requests through MVC to verify.

## 17. Testing Rollout Profiles

Create tests for each policy profile:

```java
class JsonPolicyTest {
    private final ObjectMapper legacyMapper = createLegacyMapper();
    private final ObjectMapper strictMapper = createStrictMapper();

    @Test
    void legacyProfileAcceptsSupportedLegacyNumericString() throws Exception {
        LegacyRequest request = legacyMapper.readValue(
            "{\"quantity\":\"12\"}",
            LegacyRequest.class
        );

        assertEquals(12, request.quantity());
    }

    @Test
    void strictProfileRejectsNumericString() {
        assertThrows(JsonMappingException.class, () ->
            strictMapper.readValue(
                "{\"quantity\":\"12\"}",
                StrictRequest.class
            )
        );
    }
}
```

Two profiles do not necessarily require two separate DTOs; the example only illustrates separating contracts. If the same DTO is shared, test the exact class and mapper bound to each endpoint.

### 17.1. Testing Policy Versions

If config includes `policy-version`, write startup/config-binding tests confirming:

- Missing config selects an intentional default.
- Invalid policy names fail startup.
- Out-of-range limits fail startup.
- The mapper is built with the matching constraints.
- MVC converters use that mapper.

Do not just assert values on the properties object; write integration tests proving values reached the parser.

### 17.2. Regression Fixtures

Re-run the fixture corpus on every policy change. Maintain metadata per fixture:

| Fixture | Producer Version | Expected Profile | Expected Result |
|---|---|---|---|
| `order-v1-numeric-string.json` | client v1 | `legacy` | Accept |
| `order-v2-number.json` | client v2 | `strict` | Accept |
| `order-float-quantity.json` | client v2 | `strict` | Reject |
| `order-deep-nesting.json` | import v1 | `bounded` | Reject if over limit |
| `order-large-list.json` | bulk v2 | `bounded` | Accept under quota |

Fixtures must have controlled sizes and contain no real data. When behavior changes intentionally, update expected results and document the contract/version change.

## 18. Common Rollout Mistakes

| Symptom | Cause | Remediation |
|---|---|---|
| Many clients get `400` after deploy | Coercion disabled without checking legacy inputs | Use telemetry/cohorts, update producers, then canary strict policy. |
| One endpoint's behavior stays unchanged | MVC converter uses a different mapper | Check converters and test via HTTP integration tests. |
| Valid payloads get rejected | Chosen limit sits below real traffic distribution | Measure valid p99/max, raise limit deliberately, or split endpoint profiles. |
| Memory climbs after raising limits | Raised parser limits while ignoring concurrency/body size | Load test and bound body bytes, collection counts, and concurrency. |
| Huge lists get parsed before failing | Relied solely on `@Size` after binding | Add streaming/count limits and body caps. |
| Mapper behavior shifts mid-traffic | Mutated shared `ObjectMapper` at runtime | Build immutable mapper/reader profiles before startup. |
| Shadow parser repeats side effects | Impure custom deserializer ran twice | Shadow-parse only with pure mappers; never invoke business logic. |
| Error dashboard hides root causes | Counted only aggregate HTTP `400`s | Separate parse, bind, limit, Bean Validation, and conversion metrics. |
| Rollback reopens dangerous inputs | Reverted entire permissive configuration | Roll back by profile/feature while retaining required safety limits. |
| Consumer queues stall | Legacy messages fail under new policy | Use controlled DLQ/replay and keep schema/format versioning. |

## 19. Practical Implementation Workflow

1. Inventory every `ObjectMapper`, `JsonFactory`, `ObjectReader`, and Spring message converter.
2. Identify affected boundaries, producers, consumers, and DTOs.
3. Document current policies: coercion, unknown fields, nulls, parser constraints, and body limits.
4. Classify changes as breaking or non-breaking for previously accepted inputs.
5. Create representative fixtures for old/new clients and boundary payloads.
6. Write unit tests for coercion and parser limits below/at/above thresholds.
7. Write integration tests through production converters covering both error responses and service interactions.
8. Add low-cardinality metrics distinguishing parse, bind, limit, and validation.
9. If helpful, shadow-parse with pure mappers and bounded buffers to measure differences.
10. Update producers/clients before enforcement if the new policy rejects legacy inputs.
11. Create immutable mapper/reader profiles; never mutate mappers serving live traffic.
12. Canary by meaningful client/tenant/instance cohorts.
13. Compare error rates, latency, body sizes, CPU, memory, GC, and queue backlogs against baseline.
14. Expand in stages; halt or roll back if predefined thresholds are breached.
15. Keep DLQ/replay and config rollback ready for rejected messages/files.
16. Once rollout finishes, retire compatibility paths and update contracts/docs.

## 20. Pre-Enablement Checklist

| Question | Required Evidence |
|---|---|
| Which mapper actually reads requests? | Inventory and HTTP integration tests |
| Which clients rely on legacy coercion? | Metrics/cohorts or producer fixtures |
| Which inputs will be rejected? | Explicit tests per token shape |
| Will new limits block valid payloads? | Traffic distributions and boundary tests |
| Are transport body limits enforced? | Gateway/server configuration |
| Are element counts bounded? | DTO/domain/count enforcement |
| Are errors cleanly categorized? | Dedicated metrics and error codes |
| Can we roll back safely? | Tested config version / legacy profile |
| Is the shadow path side-effect-free? | Pure mapper and verified zero service calls |
| Are legacy consumers compatible? | Contract fixtures / consumer tests |

Rolling out coercion or parser-limit changes safely is a contract-management exercise, not just toggling a feature on `ObjectMapper`. Identify the exact affected mappers and consumers, measure real traffic, size limits around valid workloads, test every token shape and boundary, and roll out by cohort with prepared metrics and rollbacks. When mappers are configured immutably by profile, limits span multiple layers, and producers migrate via expand-and-contract, an application can tighten strictness and resilience against abnormal payloads without triggering unexpected outages.
