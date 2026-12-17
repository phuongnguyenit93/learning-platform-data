# Versioning contracts and validation rules

An API contract describes request/response shapes, data types, field semantics, validation rules, possible error responses, and compatibility commitments between producer and consumer. When an API changes, a new field, a new length limit, or a new enum rule can impact clients running older versions. If validation is changed only in code without managing contract versions, the same request might be accepted in one environment and rejected in another, or a client might send data under outdated assumptions.

Within SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, this lesson belongs to the **API Data** chapter and focuses on versioning contracts alongside validation rules. The goal is to keep data contracts explicit per version, distinguish compatible changes from breaking changes, select versions explicitly, maintain validation appropriate for the requested version, and test both legacy and new consumers. Versioning is not a way to skip validation: every version must still enforce safety rules, authorization, and resource limits.

## 1. What does an API contract include?

A contract is more than an endpoint name or JSON schema. It is the complete agreement between client and server:

- Supported paths, HTTP methods, query/path parameters, and headers.
- Request body: required, optional, and nullable fields, data types, formats, and limits.
- Response body: fields, types, semantics, nullability, and possible states.
- Validation rules: value domains, lengths, precision, enums, patterns, and cross-field relationships.
- Canonicalization rules: trimming, Unicode normalization, case handling, date/time, URLs, and numeric representations.
- Authorization rules: which fields clients are permitted to send, view, or modify by actor/resource.
- Error contract: error codes, error structure, how invalid fields are indicated, and retry behavior.
- Operational semantics: pagination, ordering, idempotency, rate limits, timeouts, and payload limits.
- Compatibility commitments, deprecation, and support windows.

For example, a `quantity` field might be an integer from 1 to 100. If a later version allows up to 500, this change may broaden valid behavior. If a later version restricts it to 50, a client sending 75 will fail even though the JSON still matches the basic schema. Both are contract changes and must be governed, published, and tested.

## 2. Why version both contracts and validation rules?

If you only version endpoints while sharing a single validation rule that mutates over time, legacy clients may silently receive new behavior. Conversely, if schemas are versioned yet business validation uses a single global rule, the older contract version is no longer honored accurately.

Versioning should cover at least:

1. **Wire contract:** request/response shapes and how versions are selected.
2. **Validation schema:** fields, types, required/optional, nullable, ranges, lengths, and enums.
3. **Business rules:** business constraints affecting whether a request is accepted.
4. **Serialization behavior:** field names, date/time formatting, numbers, enums, and null representation.
5. **Error behavior:** error codes and validation response structure.

Not every internal change requires bumping the API major version. However, any change that causes previously valid client requests to fail, alters response semantics, or causes clients to misinterpret data must be treated as a contract change.

## 3. Classifying compatible vs. breaking changes

Classifying changes before deployment helps decide whether a new version, migration, or deprecation is needed:

| Change | Compatibility likelihood | Rationale and handling |
|---|---|---|
| Adding an optional response field | Usually compatible with clients ignoring unknown fields | Check whether clients use strict parsers or generated models. |
| Adding an optional request field | Compatible if the older server ignores unknown fields per contract | If the older server rejects unknown fields, this can be a breaking change. |
| Adding an enum value in response | Can break clients using exhaustive switches | Announce in advance and verify consumers handle unknown values. |
| Adding an enum value in request | Usually requires server support before clients send it | Do not send new values to servers that do not recognize them yet. |
| Changing an optional field to required | Breaking change | Legacy clients may omit the field. |
| Changing nullable to non-nullable | Breaking change | Legacy clients may send `null` or rely on `null` responses. |
| Changing field type or format | Breaking change | Client parsers and logic may interpret it differently. |
| Reducing max length, max value, or precision | Potential breaking change | Previously valid requests may be rejected. |
| Changing defaults or absent-field semantics | Potential breaking change | The same payload may produce different outcomes. |
| Changing error codes or error shape | Potential breaking change | Clients may depend on specific codes and structures. |
| Changing canonicalization | Potential breaking change or security-sensitive | Normalized values may change, impacting lookups and signatures. |
| Tightening validation | Often carries breaking risk | Measure live data, classify, and version if legacy clients are affected. |

Compatibility depends on actual consumers. An ostensibly "additive" change can still break clients if they use exhaustive generated enums, reject unknown properties, or perform byte-for-byte response comparisons. Never rely on the label "non-breaking" to skip consumer contract tests.

## 4. Choosing an API versioning strategy

There are multiple ways to carry version information in a request. Pick one consistent, observable approach supported by your gateway and documentation.

| Version selection mechanism | Example | Pros | Considerations |
|---|---|---|---|
| URI path | `/api/v1/orders` | Easy to observe, cache, and route explicitly. | Can multiply routes; requires a client migration plan. |
| Custom/version header | `API-Version: 2` | Stable URLs; decouples version from resource paths. | Caches must vary on the header; logs and gateways must record version. |
| Media type parameter | `Accept: application/vnd.example.order+json;version=2` | Ties version to representation. | Content negotiation configuration is more complex. |
| Query parameter | `?api-version=2` | Easy to test and integrate on some platforms. | Version appears in URLs/logs/cache keys; precedence must be defined. |

Do not allow clients to send multiple version sources simultaneously without a precedence rule. If the URI path specifies `v1` while a header specifies `v2`, the server must reject it or apply a published precedence rule; never let the gateway and application pick different versions.

Version must be resolved before parsing against a specific schema. Record the resolved version in the request context so every middleware, validator, handler, and serializer uses the exact same value. Never let one layer validate against `v1` while the handler processes as `v2`.

### 4.1. API route versioning example

~~~text
GET /api/v1/orders/{orderId}
GET /api/v2/orders/{orderId}
~~~

Both routes can share a core domain service while maintaining separate contract adapters:

~~~text
HTTP v1 request -> v1 schema validation -> v1 adapter ----+
                                                          +-> domain service
HTTP v2 request -> v2 schema validation -> v2 adapter ----+
                                                          |
HTTP response <- v1 response mapper <--------------------+
HTTP response <- v2 response mapper <--------------------+
~~~

Do not duplicate all business logic simply because API versions differ. Separate the adapter, validation, and serialization layers by contract; the domain service should use a stable internal model. However, do not force two contracts into a single validator when rules genuinely differ. Adapters must translate explicitly without losing data semantics.

## 5. Versioning validation schemas

Each API version should have a clearly defined, immutable schema for that version. For instance, `v1` allows `description` up to 200 characters, whereas `v2` allows up to 500. Do not edit the `v1` schema to use the new limit if you committed to keeping `v1` behaving as before.

Illustrative JSON Schema example:

~~~json
{
  "$id": "https://schemas.example.com/orders/create-v1.json",
  "type": "object",
  "additionalProperties": false,
  "required": ["productId", "quantity"],
  "properties": {
    "productId": {
      "type": "string",
      "minLength": 1,
      "maxLength": 64
    },
    "quantity": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100
    },
    "description": {
      "type": "string",
      "maxLength": 200
    }
  }
}
~~~

This schema illustrates the `v1` request. A `v2` schema may relax `description` or `quantity` limits based on product decisions, yet must have its own identifier/version. Never silently mutate a published schema at the same URL or version without change management.

### 5.1. Required, optional, `null`, and defaults

These states must be defined independently:

- **Missing:** the client omits the property.
- **Null:** the client sends the property with JSON value `null`.
- **Empty:** the client sends an empty value, such as an empty string or empty array.
- **Default:** the server applies a default value per contract when defined conditions occur.

Do not automatically treat missing, `null`, and empty as equivalent. One version may define missing as applying a default while rejecting `null`; another version may accept `null` to clear a value. Changing these semantics requires compatibility evaluation and a new version/rule when warranted.

### 5.2. Unknown fields and forward compatibility

Schemas may reject unknown fields via `additionalProperties: false` or ignore them per contract. Both options carry trade-offs:

- Rejecting unknown fields catches typos, reduces mass assignment, and keeps request contracts tight.
- Ignoring unknown fields lets newer clients send additional fields to older servers without failing requests, yet is safe only if the server never inadvertently binds or merges those fields into internal models.

Never use "ignore unknown fields" as an excuse to skip mass assignment controls. Parse into a DTO with an explicit field allowlist, map only permitted fields, and never bind JSON directly into entities or configuration objects. If a new field alters permissions or behavior, the supporting server version must be deployed before clients send that field.

## 6. Versioning business validation rules

JSON Schema checks structure and some constraints, yet many rules live in the business layer:

- Whether an order status transition is permitted from the current state.
- Whether the end date is after the start date.
- Whether total item count fits within the tenant quota.
- Whether the actor is authorized to modify a field in the current state.
- Whether an identifier belongs to the resource and tenant being processed.
- Whether a monetary amount uses the right currency, precision, and product range.

If a business rule changes across API versions, pass the version explicitly into the adapter/domain policy or translate it into a command with distinct semantics. Never use a global feature flag that silently alters how `v1` validates active requests.

Not every business rule should be frozen by API version. Legal mandates, access controls, or data-protection policies may need immediate enforcement across all versions for security or compliance. In such cases, document the rule as a system-wide policy that may reject older requests; API versioning must never be used to bypass authorization or safety controls.

### 6.1. Classifying rules by scope

| Rule category | Example | Management approach |
|---|---|---|
| Contract rule | Required fields, types, enums, `maxLength` | Tied to the schema/API version. |
| Business rule | Order state transitions, plan-tier limits | Versioned if API semantics change; keep domain invariants explicit. |
| Security invariant | Actor authorization, tenant isolation, anti-mass-assignment | Enforced across all versions; clients cannot choose to bypass. |
| Resource limit | Body bytes, array counts, depth, timeouts | Configurable per endpoint/version, bounded by a safe hard ceiling. |
| Serialization rule | Date formats, decimal precision, `null` output | Tied to the response contract version. |
| Compatibility adapter | Mapping legacy fields to the new model | Round-trip tested and maintained throughout the support window. |

## 7. Never let versioning become a validation bypass

An older version must never be permitted to accept dangerous data. Every version must still:

- Reject malformed JSON, invalid encodings, and payloads exceeding resource budgets.
- Validate types, ranges, and field allowlists per contract version.
- Enforce authorization, tenant isolation, and object-level access control.
- Use parameterized queries, safe output encoding, and context-appropriate API sinks.
- Enforce appropriate limits on uploads, paths, headers, strings, and collections.
- Prevent clients from choosing an older version to bypass system-wide security rules.

If an older validation rule contains a security vulnerability, fix every affected version. This may be a breaking change for clients currently sending previously accepted data; handle it as a security fix with clear communication and migration/mitigation guidance. Never leave a vulnerability open solely to preserve backward compatibility.

Never let the version be selected from a client-supplied header that the gateway neither verifies nor logs. Version selection determines the schema/adapter, never the actor's identity or privileges.

## 8. OpenAPI and schema registries

OpenAPI documents HTTP contracts: paths, methods, parameters, request bodies, responses, status codes, and schemas. Each version should have clear documentation or operation groupings, such as dedicated tags/server versions or separate spec files. Schemas must describe `required`, `nullable`, enums, formats, lengths, ranges, and error responses consistently with the runtime validator.

Principles:

- Maintain a single source of truth or automated generation pipeline so OpenAPI and runtime validation do not drift.
- Pin schema and validator versions in builds.
- Never silently edit a schema published under the same version.
- Document semantics of missing/`null`/defaults and unknown fields.
- Document error responses, including validation and authorization failures.
- Run compatibility checkers in CI to detect breaking changes.
- Retain schema change history and approvers.

A schema registry can help manage versioned schemas and run automated compatibility checks. However, registry compatibility modes do not replace business/security rule reviews. A schema can be type-compatible while widening privileges or altering semantics in unsafe ways.

## 9. Release process for a new contract version

A controlled release process can include:

1. **Propose the change:** describe current fields/rules, new behavior, rationale, and impacted consumers.
2. **Classify compatibility:** additive, behavioral change, or breaking; inspect both requests and responses.
3. **Design the version:** decide whether to update the current version or introduce a new one per API policy.
4. **Update schemas and docs:** OpenAPI, JSON Schema, examples, error contracts, and migration guides.
5. **Deploy the server first:** routes, adapters, and validators for the new version must be ready before clients send new requests.
6. **Contract testing:** test legacy clients, new clients, consumers/providers, and the gateway.
7. **Canary or per-tenant rollout:** monitor validation errors, latency, payload distributions, and behavior.
8. **Announce deprecation:** specify end-of-support dates, upgrade instructions, and migration assistance.
9. **Retire the old version:** only after measuring usage, confirming consumer migration, and satisfying support policy.

Never deploy new clients before the server/gateway supports the corresponding version if clients can send new fields or enum values. Never remove `v1` simply because `v2` launched; maintain a published support and deprecation plan.

## 10. Deprecation and sunset

Deprecation announces that an API version or field will stop being supported in the future. It does not mean the endpoint is turned off immediately. Policy should specify:

- Which version or operation is deprecated.
- Reason and impact.
- Replacement version.
- Concrete migration guide.
- Expected end-of-service (sunset) date.
- Support channels and exception request procedures if permitted by the product.

Standard response headers such as `Deprecation` and `Sunset` can be used when supported by infrastructure and clients, alongside updates to documentation and developer portals. Never announce a sunset date only in release notes without communicating through the API or committed channels.

Track usage by version, verified tenant/client ID, and operation. Never log tokens or personal data to identify consumers. Usage telemetry should reveal which clients still rely on `v1` and their traffic volume prior to retirement.

## 11. Versioning responses and serialization

Response contracts must also stay stable. Serialization changes can impact clients even when the request schema is unchanged:

- Absent fields vs. fields with `null` values.
- Numbers returned as JSON numbers vs. strings.
- Timestamp timezone, precision, and format.
- Added or renamed enum values.
- Expanded nested objects.
- Consistent error response structures and codes.
- Pagination token compatibility across versions.

Use dedicated per-version response mappers when preserving older representations. Domain models should never be forced to adopt the field names or formatting of one specific API version. Mappers must avoid leaking internal fields newly added to domain objects.

When adding response fields, clients should ideally ignore unknown fields if the contract permits. Yet the server must still ensure internal properties, secrets, or role-restricted fields are never serialized. Response allowlisting is the defense against data exposure.

## 12. Contract tests and validation regression

Tests must verify that the server enforces each version's contract accurately, not merely that schema files parse cleanly:

| Test category | Test cases | Expected outcome |
|---|---|---|
| Version selection | Valid version, missing version, unsupported version | Selects the right schema/adapter or returns a clear error. |
| Conflict | URI indicates `v1` while header indicates `v2` | Rejected or resolved via published precedence; all layers agree. |
| Required/optional | Missing required field and missing optional field | Behavior matches the version's schema. |
| Missing/`null`/empty | Absent property, `null`, empty string, empty array | Not collapsed into one state if the contract distinguishes them. |
| Range/length | Just below, equal to, and exceeding max/min | Boundaries enforced per version. |
| Enum evolution | Old value, new value, and unknown value | Requests/responses handled per contract; no authorization bypass. |
| Unknown fields | Undeclared fields or internal fields | Rejected or ignored per contract; no mass assignment. |
| Business rules | Field relationships, state transitions, and tenant quotas | Appropriate rules enforced; security invariants intact. |
| Serialization | `null`, defaults, timestamps, decimals, and enum output | Version-accurate response; no internal field leakage. |
| Error contract | Validation, authorization, not found, and conflict | Accurate error codes/shapes with no internal details leaked. |
| Backward compatibility | Legacy client request/response suite against new server | No unintended breaking changes. |
| Forward compatibility | New client communicating with supported server version | Unknown fields/values handled per contract. |
| Security regression | SQL-like input, oversized payload, unauthorized fields | Security controls enforced on every version. |
| Deprecation | Requests to a version nearing sunset | Headers/docs and telemetry accurately reflect status. |

Use consumer-driven contract tests for key consumers, provider verification in CI, and schema compatibility checks on pull requests. Keep representative request/response fixtures for each version; never maintain only a "latest" suite while neglecting still-supported versions.

## 13. Observability and validation error handling

Log the resolved version, endpoint, validation failure category, sanitized field path, and processing outcome. Never log full request bodies, tokens, or sensitive data. Limit field name/value lengths in logs and prevent log injection.

Monitor:

- Request volume by API version and consumer.
- Validation error rates by rule/schema version.
- Frequently missing or out-of-bounds fields.
- Unknown enums/fields and version negotiation errors.
- Latency and resource usage per version.
- Consumers still calling deprecated versions.

When validation fails, return a stable error code and identify the field/path per contract. Never return stack traces, internal schemas, SQL, or system internals. When a security rule rejects a request, do not leak details that help attackers probe configuration or permissions.

Never automatically relax validation merely because error rates rise after a deployment. First identify which clients are affected, whether the data is genuinely contract-valid, and whether the issue stems from rollout sequencing, mapping bugs, or client defects. If the contract must change, follow the versioning workflow instead of adding silent exceptions.

## 14. Common design pitfalls

| Pitfall | Consequence | Mitigation |
|---|---|---|
| Editing `v1` schema in place | Legacy clients receive new behavior without a version boundary. | Keep schemas immutable or release a new version per policy. |
| Versioning routes while sharing a new global validator | `v1` requests get evaluated against `v2` rules. | Bind validators and adapters to the resolved version. |
| Versioning requests while ignoring responses | Legacy clients fail to parse new representations. | Manage request and response contracts together. |
| Assuming all additive changes are safe | Strict clients can fail on new fields or enums. | Test real consumers and document unknown-field behavior. |
| Letting old versions skip security fixes | Creates a bypass by selecting a legacy version. | Enforce security invariants across all versions. |
| Conflating missing, `null`, and empty | Update semantics and defaults drift unintentionally. | Define each state separately in schemas and business logic. |
| Allowing unknown fields and binding to entities | Mass assignment and out-of-contract field updates. | Use allowlist DTOs and explicit mapping. |
| Letting clients supply conflicting versions across places | Gateway and app may validate against different schemas. | Single canonical version source; reject conflicts. |
| Not tracking legacy consumers | Unknown when an older version can safely retire. | Per-version/client telemetry and a deprecation plan. |
| Treating schema compatibility as a security review | Schemas may be type-compatible yet have unsafe business/security semantics. | Review validation, authorization, and resource limits separately. |

## 15. Design and review checklist

1. Does the contract specify requests, responses, errors, nullability, defaults, and validation limits?
2. Are changes classified as compatible or breaking based on real consumers?
3. Is the version resolved from a single unambiguous source, with URI/header/media-type conflicts handled?
4. Are schemas and validators bound to the same version throughout the entire pipeline?
5. Do missing, `null`, empty, and default have distinct, documented, and tested semantics?
6. Do unknown fields and enums have explicit policies, and do DTOs prevent mass assignment?
7. Does business validation separate contract rules from system-wide security invariants enforced on every version?
8. Do all versions preserve authorization, tenant isolation, output handling, and resource limits?
9. Are OpenAPI/JSON Schema, runtime validators, and generated clients kept synchronized in CI?
10. Do response mappers avoid leaking internal fields or altering representations out of contract?
11. Do deprecation and sunset plans include announcements, telemetry, and migration guides?
12. Do contract tests cover legacy/new consumers, boundary validation, version conflicts, and security regressions?

Versioning API contracts and validation rules enables controlled server evolution without destabilizing clients. Resolve versions explicitly, maintain matching schemas and adapters, define missing/`null`/defaults precisely, classify breaking changes, and test both legacy and new consumers. Every version must still uphold authorization, tenant isolation, output security, and resource limits; backward compatibility is never a valid reason to keep an unsafe code path alive.
