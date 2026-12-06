# API Contract Changes Between Providers and Consumers

An API is a contract between a provider and one or more consumers. A provider may be a backend service, while consumers can be web applications, mobile apps, integration partners, workers, or another internal service. The contract describes how consumers send requests, how the provider processes them, and the shape and meaning of the responses. When one side alters the contract without accounting for the other, a seemingly minor release can cause requests to fail or cause consumers to misinterpret data.

**API compatibility** is the ability of a provider and its consumers to continue communicating accurately under the contract across supported versions. In **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, evaluating API compatibility is a vital step before rollout, because a new provider version and multiple old consumer versions may coexist for a long time. This is especially common with mobile apps, partner integrations, and independently released microservices.

## 1. What Does an API Contract Include?

An API contract is broader than a list of endpoints. It describes both structure and behavior that consumers may rely on:

- **Address and method:** hostname, path, HTTP method, API version, and routing behavior.
- **Request:** path parameters, query parameters, headers, body, data types, required fields, default values, and validation bounds.
- **Response:** HTTP status, headers, body structure, fields that may be absent, data types, and rules for representing empty values.
- **Business semantics:** field meanings, units of measurement, statuses, processing order, consistency, and operation side effects.
- **Errors:** error codes, status codes, error response structure, retry conditions, and how consumers should react.
- **Authentication and authorization:** authentication mechanisms, token audience, scopes, roles, and access conditions.
- **Operational behavior:** timeouts, rate limits, pagination, payload limits, idempotency, and version support duration.

A change that keeps the JSON schema identical can still break the contract if semantics change. For example, an `amount` field previously represented VND, but the new version interprets it as thousands of VND; the data type remains numeric, yet the business result is off by a factor of one thousand.

## 2. Backward Compatibility and Forward Compatibility

Both compatibility directions must be examined when providers and consumers are not upgraded simultaneously.

**Backward compatibility** in an API context usually means a new provider still serves old consumers. The provider continues accepting requests under the previous contract and returning responses old consumers can understand.

**Forward compatibility** often describes the ability of a new consumer to work with an old provider, or the ability of an old component to process data created by a new version within the defined contract bounds. In practice, terminology can vary across tools and standards; therefore, project documentation should clearly specify which compatibility direction is being verified.

For instance, if a provider adds an optional response field, a new consumer must handle the case where an old provider does not yet send that field. If a new provider adds an optional request field, the provider must continue processing requests from old consumers that omit the new field.

| Change | New provider with old consumer | New consumer with old provider |
|---|---|---|
| Add optional response field | Safe if old consumer ignores unknown fields | New consumer must accept responses missing the field and have a sensible default |
| Add optional request field | New provider must handle requests lacking that field | New consumer must not assume old provider understands or enforces the new field |
| Remove response field | May break old consumers reading the field | New consumer may have no issue if it has stopped depending on that field |
| Add enum value | Old consumer may fail if handling enums as a closed list | New consumer needs to handle both old and new values |
| Change field meaning | May cause old consumers to misinterpret even with unchanged schema | New consumer may fail to work with old data |

Do not assume adding a field is always compatible. Some clients use strict parsers, generated models, or exhaustive switch logic and will reject unknown fields or enum values. You must verify how actual consumers handle extended data.

## 3. Request Changes: What Can Break Consumers?

Providers typically validate requests against schemas and business rules. The following changes can prevent old consumers from sending valid requests:

**Adding a required field:** old consumers do not know about the new field and cannot send it. If the field is necessary, use a transition period with a default, or create a new API version when a value cannot be safely inferred.

**Renaming or removing a field:** clients still send the old name, while the new provider no longer reads it. Both old and new names can be supported during a deprecation period while tracking usage of the old name.

**Changing a data type:** converting `customer_id` from a number to a string can break generated clients, validation, and comparisons on the consumer side.

**Narrowing valid values:** consumers send a value that was previously valid, yet the new provider rejects it. Examples include tightened length limits, numeric ranges, or enum lists.

**Changing defaults:** a consumer omits an optional field relying on the old default; changing the default on the provider can alter behavior without raising a schema error.

**Changing validation rules:** turning an optional field into a required one, changing date-time formats, or altering normalization can cause old requests to be rejected.

When new information is needed, prefer designing an optional field with a safe default, maintaining handling for old requests, and only making it required after confirming all supported consumers send that field.

## 4. Response Changes: Do Not Assume Consumers Only Read Necessary Fields

Consumers may depend on more response details than the provider anticipates. Several high-risk changes include:

- Removing or renaming a field currently used by a consumer.
- Changing the type, format, or unit of a field.
- Changing a field from always present to optional or `null`.
- Changing nested structures or the location of a field.
- Changing status codes, headers, or error representations.
- Adding an enum value that consumers do not know how to handle.
- Changing the ordering or stability of lists if consumers rely on that behavior.

Adding response fields is generally considered additive, but it is safe only when consumers accept unknown fields. For clients generated from schemas, check deserializer settings and unknown-field handling.

Missing-data cases must also be described clearly. `null`, an omitted field, and an empty string can carry different meanings. If a provider switches from returning `"middle_name": null` to omitting the field altogether, consumers may misinterpret it or fail to distinguish unknown data from non-existent data.

## 5. API Semantics, Errors, and Operational Behavior

A contract specifies not only what shape data takes, but also what an operation means.

### HTTP Statuses and Error Contracts

Consumers may use status codes to decide whether to display an error, retry, prompt for login, or halt an operation. Changing from `401` to `403`, from `404` to `200` with an empty body, or from a synchronous error to `202 Accepted` can alter client logic.

Error responses should have a stable structure, such as a machine-readable error code, a user-safe message, and a correlation ID for lookup. Do not require consumers to parse free-form message strings to decide on actions. New error codes can be added, but consumers need a default handler branch for unknown codes.

### Timeouts, Retries, and Idempotency

If a provider increases processing time or alters timeout behavior, consumers may time out before the provider completes. Retrying a write request after losing the response can create duplicate side effects if the provider already committed.

For retryable operations, the contract must specify the idempotency key, key retention duration, uniqueness scope, and how results are returned when the same key is resubmitted. Not every method or endpoint is automatically idempotent simply because a client uses a familiar HTTP method.

### Pagination, Sorting, and Filtering

Changing default page size, sort order, cursor handling, or filter limits can cause consumers to miss or duplicate data. If pagination relies on offsets over a continuously changing dataset, consumers must understand consistency limitations. With cursor pagination, cursor structure should be treated as opaque so the provider can change it internally without forcing consumers to parse it.

### Rate Limits and Quotas

Changing rate limit thresholds or quota response headers can affect API call rates. If the provider starts returning `429` more frequently, consumers need to understand `Retry-After` or appropriate backoff. Limit changes should be announced, and synchronized retries that cause overload should be avoided.

## 6. Authentication and Authorization Changes

An API contract also covers authentication mechanisms and required permissions. The following changes can break integrations:

- Changing token issuer, audience, or verification algorithm.
- Adding a required scope or revoking an old scope.
- Changing claims used to identify tenants or users.
- Changing token lifetimes, refresh mechanisms, or certificate trust.
- Moving an endpoint from a public to a private network or requiring mutual TLS.

When changing authentication mechanisms, providers should support a transition period if risk allows: issue new scopes, update consumers, measure usage of old credentials, and only then revoke them. Old credentials should not be kept indefinitely solely for compatibility; a deprecation deadline and controlled revocation plan are needed.

Contract checks must verify both valid requests and unauthorized requests. Authorization changes affect not just connection success, but also data boundaries: consumers must not access out-of-scope tenants or resources.

## 7. Managing API Versions

There are several ways to express versions:

**Version in URL:** for example, `/api/v1/orders` and `/api/v2/orders`. Easy to observe in logs, documentation, and routing, though it can create multiple endpoints to maintain.

**Version in header:** consumers send a header specifying the version or media type. This keeps URLs stable but requires good tooling and documentation for diagnostics.

**Version by content (media type):** using `Accept` or `Content-Type` to distinguish representations. Suitable when versions differ primarily in representation, though provider and gateway handling must be aligned.

**Not creating a new version for every change:** genuinely compatible extensions can be released within the same API version, provided the contract permits consumers to ignore additions and old behavior is preserved.

Versioning should reflect meaningful contract changes, not merely service build numbers. One API version can span many provider releases. Maintain a support matrix documenting which provider releases support which API versions and for how long.

No single versioning rule fits every organization. What matters is that consumers know which contract they are calling, providers can maintain the necessary contracts, and teams can determine when a version is allowed to retire.

## 8. Deprecation and Retiring Old APIs

When an endpoint or field is no longer recommended, the provider should deprecate it before deletion. Deprecation is an announcement that an old contract will stop being supported on a published schedule; it does not mean the endpoint is turned off immediately.

A deprecation process may include:

1. Identify the contract portion being retired and the reason.
2. Publish the replacement version, migration guide, and expected timeline.
3. Mark the old endpoint/field as deprecated in documentation and schemas.
4. Track which consumers still call the endpoint or send old fields using telemetry.
5. Contact known consumer owners and assist with migration.
6. Confirm no valid traffic depends on the old contract or that an approved exception exists.
7. Retire support on schedule, monitor errors, and keep a recovery option if needed.

Deprecation windows must factor in consumer release cycles. Web apps can update quickly, whereas installed mobile apps on devices may persist for months. External partners may require their own testing and approval timelines. Do not delete an endpoint just because a new client version has shipped.

## 9. Contract Testing Between Providers and Consumers

Provider unit tests do not prove real consumers remain compatible. Contracts must be tested from both sides.

**Schema validation:** checks that actual requests and responses match OpenAPI, JSON Schema, or published contract definitions. This catches type mismatches, missing fields, and unexpected schema changes.

**Provider contract verification:** the provider runs consumer-published expectations to confirm the new version still fulfills the contracts of supported consumers.

**Consumer-driven contract testing:** each consumer describes the requests it sends and the responses it needs. These contracts are stored and verified against the provider in the pipeline. This tells the provider what behaviors consumers actually rely on rather than relying on assumptions.

**Integration testing:** tests real communication between components, including authentication, timeouts, error handling, pagination, and key business flows.

**Cross-version compatibility testing:** runs old consumers against the new provider and new consumers against the old provider across combinations that will coexist during rollout or the support window.

**Negative testing:** verifies that malformed requests, insufficient permissions, rate-limit breaches, or unknown values are handled under a stable contract without leaking sensitive data.

Contract tests must be tied to consumer identities and contract versions. A provider may serve multiple consumers with differing requirements; testing only one representative client misses low-volume integrations that remain supported.

## 10. Safe Deployment Order for API Changes

When providers and consumers release independently, the order of change determines whether both sides can operate together during the transition period.

For a new request field, the provider should usually be deployed first, accepting both old and new requests. Consumers then begin sending the new field. Once all necessary consumers are confirmed migrated, the provider can consider requiring that field in a new API version or subsequent contract phase.

For a new response field, the provider can add the field in a way old consumers ignore. New consumers are deployed to read the new field while keeping a fallback when an old provider does not yet send it. Remove the old field only after all supported consumers have migrated.

```mermaid
flowchart TD
    A[Document new API contract] --> B[Deploy provider accepting old and new forms]
    B --> C[Run contract verification]
    C --> D[Deploy consumers using new form]
    D --> E[Observe old and new consumer traffic]
    E --> F{Any supported consumer uses old form?}
    F -- Yes --> G[Keep compatibility and continue migration]
    G --> E
    F -- No --> H[Deprecate old form]
    H --> I[Remove old form in a planned version]
```

For breaking changes, a new endpoint or API version can be created so both contracts coexist in parallel. The provider must maintain the old version while consumers transition, and only retire support per the deprecation schedule.

## 11. Example: Adding a Delivery Status Field to the Orders API

Suppose provider `orders-api` currently returns:

```json
{
  "order_id": "ord_123",
  "status": "processing"
}
```

The new version wants to add `delivery_status` to separate delivery status from order processing status. The change can proceed in these steps:

1. The provider adds `delivery_status` as an optional field while continuing to return `status` with its old meaning.
2. Old consumers keep reading `status` and ignore the new field if their parser allows.
3. New consumers read `delivery_status`; if the provider does not yet send it, the consumer uses a clearly defined fallback or displays an undetermined state.
4. Contract tests verify the new provider satisfies old consumers and new consumers handle responses from the old provider.
5. Telemetry records which consumers/versions still use `status` and tracks error rates by client.
6. After supported consumers have migrated and the deprecation period ends, the provider announces a plan to remove `status` in an appropriate API version or release.

If the provider directly changes the meaning of `status` from order processing status to delivery status, old consumers may display incorrect information even though the JSON remains valid. Therefore, keeping the old field with its old semantics during the transition is safer than reusing the field name for a different meaning.

## 12. Common Mistakes When Changing API Contracts

**Checking only the schema and ignoring semantics:** data types stay unchanged while units, meanings, or defaults change. Contract tests and business-logic tests are needed.

**Adding required fields without a transition period:** old consumers cannot construct valid requests. Add optional/default first or create a new API version.

**Assuming every consumer ignores unfamiliar fields:** strict parsers or generated clients may reject new responses. Test against real clients.

**Adding an enum without a default branch:** old consumers may crash upon encountering a new value. Consumers must handle unknown values safely.

**Deleting an endpoint immediately after a new client releases:** un-updated old devices and partners still call the old API. Use telemetry and a deprecation window.

**Silently changing error codes or status codes:** consumer retry, login, or business logic may break. Document and test the error contract explicitly.

**Overlooking authentication scopes:** clients connect successfully yet are denied authorization or risk over-privileged access. Test both valid and invalid permissions.

**Not testing coexisting version combinations:** the new provider and old consumer pass in isolation yet fail when running together. Define a support matrix and test the actual combinations.

## 13. Pre-Release Checklist for API Changes

Before deploying a provider or consumer, confirm:

- Identified the provider, all key consumers, and versions still supported.
- Documented changes to requests, responses, status codes, errors, auth, and business semantics.
- Classified changes as compatible or breaking across both required directions.
- New fields have safe defaults/fallbacks; old fields remain intact while consumers still use them.
- Consumers handle unknown fields, unknown enums, and missing-field responses per contract.
- Timeouts, retries, idempotency, pagination, and rate limits have not changed unexpectedly.
- Contract tests and integration tests cover old consumers, new consumers, and the new provider.
- Provider/consumer deployment ordering supports the coexistence phase.
- Versioning, deprecation notices, migration guides, and support timelines have been published.
- Telemetry can identify consumers/versions still using the old contract without exposing sensitive data.
- There is a plan to halt rollout or recover if compatibility errors emerge.

Safe API contract changes require the provider to understand what consumers depend on and consumers to understand what the provider commits to. When changes are clearly classified, tested across realistic version combinations, rolled out in a compatible order, and deprecated with clear timelines, teams can release independently while maintaining stable communication across services and applications.
