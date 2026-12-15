# API schema validation

## Objectives

API schema validation is the process of verifying whether requests and responses conform to the data contract published by an API. A schema defines structure, data types, required fields, bounds, formats, and relationships among fields. When the server strictly enforces schema validation, invalid data is blocked early, reducing risks of parser bugs, injection, mass assignment, unintended processing, and response data leakage.

Schema validation is one layer of API controls. It must work alongside authentication, authorization, business validation, resource limits, and safe error handling. A schema-valid request may still be unauthorized for the caller or invalid under current business state. Conversely, a schema-valid response does not prove a user receives only data they are authorized to view.

After completing this lesson, learners can:

- Design clear schemas for requests, responses, and API versions.
- Apply checks for types, fields, formats, bounds, and nested structures.
- Implement validation at the right boundaries and handle errors consistently.
- Prevent mass assignment, excess data, and parser inconsistencies.
- Test schemas using valid, invalid, boundary, and compatibility checks.

## 1. Role of schema validation

APIs receive data from clients, partners, internal services, and automated jobs. Never assume callers always send the right structure or follow documentation. Clients may be outdated, tampered with, or send unexpected fields. An integration may send null values, different data types, or overly deep objects. If an application validates only in the UI, callers can bypass the UI and send requests directly.

Schema validation creates an enforceable contract between producer and consumer. It clarifies:

- Which fields are accepted and which are required.
- Data types, formats, lengths, value ranges, and element counts.
- Nested objects, array structures, and valid variants.
- Schema versions and compatibility rules when the API evolves.
- Permitted response structures for each operation.

Place validation on the server or a trusted layer close to the server. Client-side validation helps user experience but is not a security boundary. API gateways can enforce general conditions, yet application logic must still validate data before using it.

## 2. Distinguishing schema, business logic, and access control

Three validation layers answer different questions:

| Layer | Question | Example |
|---|---|---|
| Schema validation | Does data match structure and value domains? | `quantity` is a positive integer within bounds |
| Business validation | Is data valid in the current business state? | Product is in stock and order is not locked |
| Authorization | Is the caller allowed to perform this action on this resource? | User may edit only profiles within their tenant |

Never substitute one layer for another. A schema can require `accountId` but cannot prove the caller owns that account. Business validation can check order state yet still needs type and size checks before running logic. Authorization must be enforced per operation and object involved.

## 3. Designing schemas by least privilege

Each operation should have dedicated schemas for requests and responses. Accept only fields needed for business logic; avoid accepting a broad object and passing it straight into models or databases. Sensitive fields such as `role`, `ownerId`, `tenantId`, `isAdmin`, `priceOverride`, or internal states must be server-controlled and never accepted from callers without explicit justification and policy.

A good schema specifies:

- **Type:** string, integer, number, boolean, object, array, or protocol-specific type.
- **Required:** mandatory fields and handling when absent.
- **Nullability:** whether a field may accept `null`; distinguish from an omitted field.
- **Length/range:** string lengths, numeric ranges, and element count limits.
- **Format:** email, date-time, UUID, or defined business formats.
- **Pattern:** character patterns only when truly needed; avoid overly complex expressions causing high CPU usage.
- **Object shape:** allowed properties, nested objects, and unknown-field handling.
- **Array shape:** element types, item counts, uniqueness, and nesting limits.
- **Enum/constant:** valid value sets for states or data types.
- **Composition:** rules for variants such as `oneOf`, `anyOf`, or `allOf` when needed.

Limits must reflect actual requirements. A notes field may need greater length than an identifier; a batch array needs item-count caps; a nested object needs depth limits. Never leave strings, arrays, file metadata, or caller-controlled objects unbounded.

## 4. Request schema example

JSON Schema example illustrating a shipping address creation request:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["recipient", "postalCode", "countryCode"],
  "properties": {
    "recipient": {
      "type": "string",
      "minLength": 1,
      "maxLength": 120
    },
    "postalCode": {
      "type": "string",
      "minLength": 2,
      "maxLength": 16
    },
    "countryCode": {
      "type": "string",
      "pattern": "^[A-Z]{2}$"
    },
    "deliveryNote": {
      "type": "string",
      "maxLength": 500
    }
  }
}
```

This example accepts only declared fields and bounds lengths. In real systems, also check country-specific rules, Unicode normalization, and business constraints. Do not treat a two-character regex as sufficient proof that a country code exists or is supported.

With OpenAPI, define schemas per operation and response code. Ensure the contract drives reviews, client generation, tests, and runtime validation. With protobuf or gRPC, define messages and compatibility rules; remember that certain business constraints require extra validators beyond basic protocol types.

## 5. Unknown fields and mass assignment

Fields absent from a schema can be handled in one of three ways: rejected, ignored, or preserved. For APIs receiving security-impacting data, rejecting unknown fields catches out-of-contract clients early and reduces risk of unexpected fields binding to models. If backward compatibility requires ignoring new fields, ensure the binder never maps those fields to sensitive properties automatically.

Mass assignment occurs when an application binds all request properties directly onto an internal object without filtering. Callers can inject control fields such as owner, role, status, price, or internal flags. Prevent this by using dedicated DTOs/input models, writable-field allowlists, and explicit mapping to domain models. Never rely on the UI not displaying those fields.

Inspect nested fields and arrays of objects. Sensitive fields can be sent inside child objects, array elements, or polymorphic variants. Rules like `additionalProperties: false` must be applied at every relevant nested object; setting it only at the root does not automatically lock down child objects.

## 6. Consistent data type and parser handling

Different parsers may interpret data differently. Explicitly define handling for:

- Duplicate keys in JSON or form encoding.
- Integers, floats, oversized numbers, and currency precision.
- Unicode strings, null bytes, whitespace, and normalization.
- `null`, missing fields, and empty strings.
- Content-Type, charset, encoding, and empty bodies.
- Nested arrays, deeply nested objects, and recursive schema references.
- Timestamps, timezones, date formats, and unrecognized enum values.

Avoid silent coercions from strings to numbers or floats to integers if that alters meaning. For currency, use fixed-point decimal representations or defined smallest units rather than uncontrolled floating point. Reject payloads exceeding depth, size, or parse-time limits.

If an API supports JSON, XML, multipart, or multiple content types, each parser needs an explicit policy. Never let gateways and applications parse the same request into two different structures. Reject unsupported Content-Types and validate charsets per contract.

## 7. Response validation and preventing data exposure

Response schemas verify returned data structures and catch unexpected fields. Design separate response DTOs per role or operation. Never serialize database entities directly if entities hold internal fields, secrets, tokens, admin flags, or data outside the caller's permissions.

Define response schemas for both success and error states. Errors should have stable codes and messages that avoid leaking stack traces, queries, internal paths, or secrets. Validate responses in tests or runtime as needed; for sensitive data, add field-filtering policies and role/tenant checks.

Response validation is especially valuable at service-to-service boundaries. If a service begins returning an extra field, a consumer might inadvertently store or forward sensitive data. Contract tests catch such changes before release.

## 8. Placing validation at the right layers

An architecture typically has multiple layers:

| Layer | Appropriate responsibility | Limitations |
|---|---|---|
| API gateway | Content-Type, body size, general schemas, and rate limits | Does not replace business validation inside services |
| Application boundary | Validate requests before using data | Must align with gateway schemas and parsers |
| Domain layer | Invariants and business rules | Should not receive unnormalized input |
| Service-to-service client | Validate request/response contracts | Requires versioning and upstream error handling |
| CI/contract tests | Detect drift and compatibility before release | Does not prove all runtime requests are valid |

Perform validation early before writing data, calling downstreams, or triggering side effects. For streaming or large uploads, validate headers and limits first, then validate chunks via appropriate mechanisms. Do not buffer entire bodies in memory when sizes can be large; use streaming parsers and resource bounds.

## 9. Validation error responses

When a request is invalid, return consistent status codes and error formats. Use HTTP 400 for malformed syntax or schema failures; 415 for unsupported media types; 413 for oversized bodies; and 422 when syntax is valid but content fails processing rules per API design. Pick a consistent convention and document it in the contract.

Error messages should indicate the violated field or rule sufficiently to help callers fix requests. Avoid returning stack traces, file paths, internal class names, database queries, or secret values. Do not echo back full payloads if they may contain sensitive information. Internal logs need correlation IDs and appropriate detail under access control.

## 10. Schema versioning and changes

Schema changes can break consumers or expand the attack surface. Classify changes:

- **Usually compatible:** adding optional response fields in a controlled manner, if consumers tolerate unknown fields.
- **Potentially breaking:** changing types, renaming, removing fields, altering semantics, changing enums, or tightening validation.
- **Security-impacting:** adding control fields, expanding response data, altering authorization context, or permitting broader objects.

Do not assume adding fields is always safe. On requests, adding fields can open mass assignment paths if binders auto-map properties. On responses, adding fields can leak data or cause consumers to persist sensitive attributes. Use versioning, contract tests, and deprecation plans; monitor consumers before retiring older schemas.

Manage schemas as source code: review changes, inspect diffs, tag versions, and store evidence. If using a schema registry, control publish permissions and compatibility rules. Block releases when new schemas violate policies or break critical consumers.

## 11. Schema testing plan

Testing includes valid, invalid, and boundary inputs. Suggested matrix:

| ID | Scenario | Expected result |
|---|---|---|
| S01 | Valid request with all required fields | Processed per business logic |
| S02 | Missing required field | Rejected with clear validation error |
| S03 | Wrong data type | Rejected; no silent coercion altering meaning |
| S04 | Undeclared field | Rejected or ignored per defined policy; not bound to model |
| S05 | String exceeding maxLength | Rejected before storage or processing |
| S06 | Number outside min/max | Rejected |
| S07 | Null value when schema forbids it | Rejected |
| S08 | Deeply nested object or oversized array | Blocked by resource limits |
| S09 | Unsupported Content-Type | Returns appropriate media type error |
| S10 | Sensitive fields like role/owner sent by client | Not bound to model or allowed to alter permissions |
| S11 | Response contains out-of-schema field | Test catches it; sensitive field is not emitted |
| S12 | New schema alters type or enum | Contract test flags incompatibility |

Supplement with property-based testing or bounded fuzzing to generate diverse inputs around schemas. Set bounds on duration, size, and test counts; run in test environments. Add regression tests for every bug discovered.

## 12. Example: user profile update API

An API accepts a profile update object with `displayName`, `phone`, and `notificationPreference`. An older version bound the entire JSON directly onto the user entity. During review, the team discovered the entity also contained `role`, `tenantId`, and `accountStatus`.

The team created a request DTO containing only the three permitted fields, enforced length limits and an enum for notification preference, rejected unknown fields, and verified object access permissions by tenant. The domain layer validated the phone number per business rules. The response DTO returned only display name, permitted phone number, and preference status. Contract tests confirmed callers could not modify role or tenant, even when sending them inside nested objects.

Post-deployment, the team monitored validation logs, response schemas, and legacy clients. Whenever clients need new fields, changes are released under versioning with data permission reviews prior to expanding the contract.

## 13. Common mistakes

- **Validating only on the client:** direct requests bypass checks. Validate on the server before processing.
- **Overly broad schemas:** objects accept any property, increasing mass assignment risk. Use allowlists and dedicated DTOs.
- **Checking only types:** omits length, range, enum, depth, and element counts. Enforce resource bounds.
- **Confusing schema with authorization:** well-formed data can still target unauthorized objects. Enforce permissions separately.
- **Not validating responses:** services can accidentally return internal fields. Use response DTOs and contract tests.
- **Inconsistent parsers:** gateways and applications interpret payloads differently. Standardize parsers and content types.
- **Leaving additionalProperties overly permissive:** unknown fields can enter models. Reject or ignore per explicit policy.
- **Changing schemas without versioning:** older consumers break or behavior shifts silently. Use compatibility checks and deprecation.
- **Verbose error messages:** can disclose internal structure. Use stable messages and controlled internal logs.

## 14. API schema validation checklist

- [ ] Dedicated request and response schemas exist for every operation.
- [ ] Types, required status, nullability, formats, enums, and bounds are specified.
- [ ] Objects are closed or permitted fields are allowlisted per policy.
- [ ] Dedicated DTOs are used and mass assignment of sensitive fields is prevented.
- [ ] Body size, array length, object depth, and parse time are bounded.
- [ ] Parsers, Content-Type, and type-coercion rules are consistent.
- [ ] Server-side validation runs before side effects.
- [ ] Business rules and authorization are enforced separately from schemas.
- [ ] Responses are verified not to contain out-of-permission or out-of-contract fields.
- [ ] Versioning, compatibility tests, and deprecation plans are in place.
- [ ] Tests cover valid data, wrong types, boundaries, unknown fields, and sensitive fields.
- [ ] Schema versions, test results, owners, and release evidence are stored.

## Conclusion

API schema validation creates an enforceable data contract and reduces risks from invalid requests, unexpected fields, inconsistent parsers, and excess response data. Good design relies on minimal schemas, explicit bounds, separated DTOs, server-side checks, response contracts, and controlled versioning. Combining schemas with business validation, authorization, and compatibility testing helps APIs maintain safe behavior as systems evolve.
