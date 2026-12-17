# Defining Input Contracts per Endpoint

Every endpoint that receives data from external sources needs a clear input contract: what data the endpoint accepts, in what format, what limits apply, who is allowed to send it, which cases the system will reject, and what purpose the data is used for. A contract is a technical agreement between client and server, as well as a security control. When contracts are only described generically or inferred from internal entities, endpoints easily accept excess data, unexpected types, out-of-range values, or fields that the caller has no permission to modify.

Defining an input contract per endpoint means designing and managing input rules at the specific operation level, rather than placing only a single shared validation set across the entire application. Endpoints for creating accounts, updating profiles, transferring funds, uploading files, searching, and receiving webhooks have different purposes and risks; therefore, they require different contracts. A shared standard is still necessary to ensure consistency, but each endpoint must explicitly declare the fields, limits, permissions, and error behaviors that apply to it.

An input contract is not just JSON Schema or OpenAPI. It encompasses the transport layer, parsing, schema validation, canonicalization, business validation, authentication and authorization, resource limits, error handling, logging, and the versioning process. These parts need to be described clearly enough so that developers, testers, operations teams, and integrators all understand the exact same behavior.

## 1. Why Define a Separate Contract for Each Endpoint?

An application may have multiple endpoints that accept JSON, but that does not mean they are permitted to accept the same data shape. For example:

| Endpoint | Data the client is allowed to send | Server-controlled data |
|---|---|---|
| `POST /accounts` | Display name, email, initial password | ID, tenant, default role, verification status, password hash |
| `PATCH /accounts/{id}/profile` | Display name and email per update policy | Owner, role, lock status, update timestamp |
| `POST /transfers` | Recipient account, amount, currency code, idempotency key | Initiator, allowed source account, transaction status, fees, and audit trail |
| `POST /documents` | Allowed metadata and file content within limits | Storage path, object ID, scan status, access permissions |
| `GET /search` | Keywords, allowlisted filters, bounded pagination | Tenant scope, view permissions, query limits, and default ordering |
| `POST /webhooks/provider-x` | Payload per the provider's schema | Verified webhook identity, mapped tenant, processing state, and replay protection key |

If every endpoint uses the same broad DTO or binds directly to an entity, a field that is valid in one operation can become an unintended write privilege in another. For instance, `role` may be an input field on an admin endpoint, but it must never be an input field on a standard profile update endpoint. Per-endpoint contracts help restrict permissions at the operation level and reduce mass assignment risks.

Clear contracts also reduce coupling to implementation details. Changes to entities, ORM mappings, or database structure should not automatically alter the public API. Clients need to rely on a stable contract, while the server can change internally without inadvertently exposing additional fields or altering parsing behavior.

## 2. Required Information Template in an Input Contract

Every endpoint capable of modifying state or processing untrusted data should have a minimum specification containing the following items:

1. **Purpose and side effects:** what operation the endpoint performs, which resources it creates or updates, and whether it emits events, sends notifications, or calls other systems.
2. **Identity and permissions:** allowed caller types, required permissions, tenant/resource scope, and the authoritative source determining the actor. Do not derive permissions from client-declared fields.
3. **Method and format:** HTTP method, path, content type, charset, encoding, compression rules, and required headers.
4. **Schema:** required/optional fields, types, value ranges, enums, formats, nested structures, unknown field policy, and the meaning of `null`.
5. **Resource limits:** body size, string length, element count, nesting depth, file count, file size, timeouts, pagination, and call rate.
6. **Canonicalization rules:** which fields are normalized, where normalization happens, and how the canonical representation is used for validation and comparison.
7. **Business rules:** relationships between fields, allowed states, reference checks, tenant checks, authorization, and idempotency.
8. **Error behavior:** HTTP status codes or error codes, returned error fields, retryability, handling of malformed requests, and guarantees against partial side effects.
9. **Logging and audit:** what data is logged, what data must be masked, correlation ID, security events, and retention period.
10. **Versioning and compatibility:** current version, change rules, support window for older clients, and contract owner.

These items need to be described proportionally to the risk level. An endpoint accepting a search query may require length limits, a filter allowlist, and rate limiting. A funds transfer endpoint additionally requires idempotency, balance checks, source account permissions, currency units, transaction limits, and auditing. Do not apply a minimal validation template to a sensitive endpoint just because it also accepts JSON.

## 3. Defining Data Types and Allowed Fields

The contract must clearly specify what each field means and who is allowed to provide its value. Avoid descriptions like "arbitrary object", "valid string", or "array of elements" without bounds. For each field, document:

- Name and business meaning; do not use the same name for two different meanings.
- Exact data type; do not implicitly accept both numbers and numeric strings if the contract only permits one form.
- Required vs. optional; distinguish between an omitted field and a field with a `null` value.
- Length, numeric range, element count, pattern, and allowed enum values.
- Whether it is canonicalized, and which normalization rules apply.
- Whether it is sensitive and whether it is permitted to appear in responses or logs.
- Authoritative source: client, authenticated principal, server, database, or trusted service.

For example, in a transfer request, the client can send `destinationAccountId`, `amountMinor`, and `currency`. `sourceAccountId` may be taken from the selected account, but actor authorization must still be checked; `initiatedBy`, `tenantId`, `status`, `fee`, and `approvedBy` must be determined by the server or domain per policy. Do not allow clients to send `status: "COMPLETED"` to bypass the processing workflow.

For nested objects, accept only the fields genuinely needed for the operation. If an order creation request needs a product and quantity, accept `productId` and `quantity`; load the product and price from an authoritative source. Do not accept an entire `Product` object and attach it to the entity. For lists, specify `minItems`, `maxItems`, uniqueness, whether order is meaningful, and how duplicate elements are handled.

The policy for undeclared fields must also be explicit. On sensitive endpoints, rejecting unknown properties helps detect clients sending malformed contracts and prevents unexpected field binding. If extensibility is required, create a dedicated `extensions` area with an allowlist of names, types, sizes, and counts. Do not open up the entire object just to avoid versioning the contract.

## 4. Describing Contracts with OpenAPI and Schemas

OpenAPI helps publish HTTP contracts in a machine-readable format, generate documentation, build clients, and run contract tests. With OpenAPI 3.1, request schemas can use semantics compatible with JSON Schema 2020-12. However, OpenAPI documentation is only useful when kept synchronized with the validator and actual server behavior.

Condensed example for a profile update endpoint:

```yaml
openapi: 3.1.0
info:
  title: Account API
  version: 1.0.0
paths:
  /accounts/{accountId}/profile:
    patch:
      operationId: updateAccountProfile
      summary: Update account profile
      parameters:
        - name: accountId
          in: path
          required: true
          schema:
            type: string
            format: uuid
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/UpdateProfileRequest'
      responses:
        '200':
          description: Profile updated
        '400':
          description: Request does not match contract
        '401':
          description: Unauthenticated
        '403':
          description: Not authorized to update account
        '404':
          description: Account not found within allowed scope
        '409':
          description: State or data version conflict
        '413':
          description: Request body exceeds limit
        '415':
          description: Unsupported Content-Type
components:
  schemas:
    UpdateProfileRequest:
      type: object
      additionalProperties: false
      minProperties: 1
      properties:
        displayName:
          type: string
          minLength: 1
          maxLength: 80
        email:
          type: string
          format: email
          maxLength: 254
```

This schema describes the fields the client is allowed to send and basic bounds. The contract also needs to specify PATCH semantics: omitted fields retain their current values; `null` is rejected in this example; a new email may require verification before becoming the active email. `format: email` does not prove that the address exists or that the sender owns it.

OpenAPI does not automatically enforce all controls. It does not prove the actor has permission for `accountId`, does not limit business logic CPU usage, does not automatically ensure body bytes are capped at ingress, and does not replace output encoding. These rules must be implemented in the corresponding middleware, validators, services, gateways, and operational systems. If using `format`, verify that the runtime validator actually enables format checking; do not assume all tools handle it identically.

## 5. Canonicalization, Validation, and Business Checks

An input contract must distinguish three steps:

- **Canonicalization:** converting representations into a defined canonical form, such as normalizing country codes to uppercase or handling Unicode according to identifier policy.
- **Schema validation:** checking structure, types, lengths, value ranges, enums, and data bounds.
- **Semantic/business validation:** verifying whether values are valid given the current system state and caller context, such as whether the account exists, belongs to the right tenant, and is permitted to transfer funds.

The order and location of execution must be clearly defined. Do not automatically trim, change case, percent-decode, or normalize Unicode for every field. These operations can alter IDs, signatures, passwords, or data meaning. For webhooks signed over the raw body, verify the signature against the exact bytes and provider procedure before parsing or transforming if the protocol requires it. After canonicalization, both the validator and the sink must use the same canonical representation.

A valid schema does not mean the request is authorized. A valid UUID `accountId` may belong to someone else; a `productId` may exist but not be sold in the current tenant; `amountMinor` may be within range yet exceed the user's limit. Authorization and business rules must be checked server-side after parsing, without trusting `ownerId`, `tenantId`, or `isAdmin` fields in the body.

Do not use a single generic sanitize function to make all input safe. The contract defines accepted data and permitted transformations. Output encoding must occur at the point of use according to HTML, JavaScript, URL, JSON, SQL, or shell context. A string accepted by the contract may still require encoding when rendered; its validity does not prove it is safe for every sink.

## 6. Specifying Content Types, Encoding, and Resource Limits

Every endpoint must declare accepted formats, such as `application/json` or `multipart/form-data`, supported charsets, and how malformed requests are handled. Do not silently guess encodings, replace invalid characters with replacement characters, or accept more formats than specified in the contract. For JSON, establish consistent handling for UTF-8, duplicate keys, trailing tokens, and `null`.

Body limits must be enforced before parsing at the reverse proxy/API gateway and within the application. Do not rely solely on `Content-Length`, as requests may be sent via streaming or chunked encoding. Readers must count actual bytes and abort when the limit is exceeded. If compression is allowed, cap both the compressed and decompressed sizes to prevent decompression bombs. Enforce body read timeouts, concurrent connection limits, and policies to reject overly slow requests.

Limits should match the endpoint type:

| Input type | Limits to declare |
|---|---|
| JSON object | Body bytes, nesting depth, string/number length, property count |
| Collection/batch | Element count, nesting levels, per-element size, and total processing cost |
| Search/filter | Keyword length, filter count, field/sort allowlist, maximum page size |
| File upload | File count, per-file/total size, expected content types, upload duration, and quota |
| Webhook/message | Payload size, schema version, processing timeout, retries, and DLQ |
| URL/query parameter | URL length, parameter count, repetition count, and duplicate parameter rules |

Do not set an excessively high limit just to avoid errors for a single client. Limits should be based on business needs, service capacity, and resource budgets; cases requiring large data processing should use dedicated upload/import flows, streaming, or asynchronous batching.

## 7. Specific Contracts for File Uploads and Binary Data

File upload endpoints need dedicated rules covering multipart fields, file counts, sizes, filenames, metadata, and behavior when a file is invalid. Client-sent `Content-Type` and file extensions are only hints; they do not prove the actual content type. The server must check signatures/magic bytes, parse formats using safe libraries, scan for malware per policy, and store files in a non-executable area.

Do not use client-supplied filenames as storage paths. Generate server-assigned object IDs or storage names; keep the original filename as controlled metadata if display is needed. Canonicalize and validate names upon display, prevent path traversal, control symlinks, and ensure files are downloaded with appropriate headers. Do not serve uploaded files directly from the same origin with script execution privileges unless strictly required.

The contract must also define asynchronous processing states: newly uploaded files may remain in a `PENDING_SCAN` state and must not be downloaded or shared until scanning completes. Do not accept `scanStatus: "CLEAN"` from the client. If an upload succeeds but scanning fails, the endpoint must describe the resulting state and retry/quarantine workflow, rather than automatically marking the file safe.

## 8. Authentication, Authorization, Idempotency, and Side Effects

Each contract must clearly state which identity and permissions the endpoint requires. Authentication proves who the caller is; authorization determines whether the caller can perform the action on the specific resource. Authorization checks must rely on the authenticated principal and resource data loaded from a trusted source, never on self-declared `userId`, `ownerId`, or `tenantId` fields in the body.

For operations creating transactions, payments, orders, or issuing commands, the contract should define an idempotency key: transmission location, format, uniqueness scope, retention window, and behavior when the same key is resubmitted with a different payload. The server must persist the result or idempotency marker consistently with side effects so retries do not create duplicate transactions. Do not treat an `Idempotency-Key` header as sufficient without storage and matching logic.

The contract must specify the processing order: transport limits, parsing, schema validation, protocol-level authentication/signature verification, authorization and business checks, idempotency, transaction execution, event emission, and acknowledgment. The exact ordering between signature verification and parsing depends on the protocol; however, no side effects may be created before required checks complete. On validation failure, do not partially persist data or emit events before returning the error.

## 9. Standardizing Errors and Safe Responses

Clients need to know why a request failed in order to fix the data or decide whether to retry. Contracts should standardize error structures, such as `code`, `message`, `requestId`, and a filtered list of field errors. Do not return stack traces, class names, SQL statements, internal paths, secret schemas, tokens, or raw payloads.

Example error response:

```json
{
  "code": "VALIDATION_FAILED",
  "message": "Request does not meet the input contract.",
  "requestId": "req_8a71c2",
  "fieldErrors": [
    {
      "field": "amountMinor",
      "rule": "minimum",
      "message": "Value must be greater than or equal to 1."
    }
  ]
}
```

Return only the field name and the violated rule as needed; do not reflect the entire attacker-supplied value back into the response. If an error message contains untrusted data, encode it according to the response context and prevent that string from controlling the JSON/HTML structure.

Error codes must help clients distinguish between scenarios:

- `400 Bad Request`: syntax or data does not meet the contract.
- `401 Unauthorized`: missing or invalid authentication credentials.
- `403 Forbidden`: caller is authenticated but lacks permission for the operation.
- `404 Not Found`: resource does not exist or policy avoids disclosing its existence.
- `409 Conflict`: state conflict, version conflict, or idempotency key reused with a different payload.
- `413 Content Too Large`: body exceeds limits.
- `415 Unsupported Media Type`: unsupported content type.
- `429 Too Many Requests`: rate limit exceeded; may include `Retry-After` per policy.

Validation/schema errors usually cannot be resolved by retrying with the same payload. Transient infrastructure errors can be retried with backoff. The contract must describe retry behavior and guarantee idempotency for operations with side effects.

## 10. Versioning and Contract Change Management

A contract needs an owner and a change process. A change can break clients even when server code compiles cleanly. Changes to types, field meanings, value ranges, required fields, unknown field policies, or error behavior can all be breaking changes.

Versioning management principles:

- Do not change the meaning of an existing field within the same version.
- Add optional fields only when compatibility policies allow it and older servers/clients can handle them.
- Adding required fields, changing types, or narrowing value ranges typically requires a new version or a controlled transition period.
- Do not silently accept both old and new types if they can cause divergent interpretations across components.
- Publish support windows, deprecation plans for older versions, usage observability mechanisms, and responsible owners.
- For messages/events, keep schema versions explicit and verify producer/consumer compatibility prior to release.

Do not use versioning to legitimize unbounded contract expansion. Every version still requires the same field allowlists, limits, and security rules. If extensions are needed, define a bounded extension area and validate extensions strictly according to their intended purpose.

## 11. Governance: Integrating Contracts into the Development Lifecycle

An input contract is only valuable when maintained alongside the code. Store OpenAPI/schemas in a version-controlled repository, tied to endpoint owners, and updated in the same pull request as the implementation. CI can verify:

- Schemas are valid and contain no unexpected external references.
- DTOs, validators, and OpenAPI do not drift across fields, types, required flags, enums, and bounds.
- New contracts remain compatible with supported versions or document breaking changes.
- Sensitive fields are not exposed on endpoints lacking appropriate permissions.
- Endpoints accepting bodies all declare content types, byte limits, timeouts, and error behavior.
- Contract tests verify valid inputs are accepted, invalid inputs are rejected, and no side effects occur on rejection.
- APIs have rate limits, auditing/logging, and owners assigned according to risk level.

Tests can be generated from OpenAPI or schemas, but do not rely solely on self-consistency checks of the documentation. Integration tests are needed to send real requests through ingress, framework binding, validation, and services. For sensitive endpoints, add tests for cross-tenant access, mass assignment, replay, duplicate requests, and side effects.

A sound review process requires contract authors to explain the purpose of new fields, data sources, write permissions, limits, compatibility impact, and where the data is consumed. Reviewers must inspect both request and response contracts because an endpoint can both accept untrusted data and inadvertently expose internal fields. For sensitive data, the security team or appropriate control owners must participate according to organizational procedures.

## 12. Logging, Auditing, and Data Management

Logs and audits are part of the operational contract. Record the request ID, authenticated actor, endpoint, outcome, error code, and fields required for investigation. Do not log full bodies by default. Passwords, tokens, cookies, session IDs, payment data, and personal information must be omitted or masked per policy.

Distinguish operational logs from audit trails. Operational logs serve diagnostics and may be sampled; audit trails record critical actions, actors, resources, timestamps, and outcomes per compliance requirements. Do not use arbitrary client values as high-cardinality metric labels. Encode CR/LF and control characters before writing line-oriented logs to prevent log injection. Define retention periods, access controls, encryption, and data deletion workflows.

If an endpoint receives personal or sensitive data, the contract must state the collection purpose, required fields, retention duration, and how user correction/deletion requests are handled per applicable policies. Do not collect fields that "might be useful later" without a valid purpose and basis.

## Input Contract Review Checklist

- [ ] The endpoint has a documented purpose, owner, allowed callers, and required permissions.
- [ ] Dedicated request DTO/schema containing only fields allowed for the operation.
- [ ] Clear rules for types, required/optional/null semantics, enums, value ranges, formats, and unknown fields.
- [ ] Content-Type, charset, encoding, and parse error handling are declared.
- [ ] Limits are enforced for body bytes, nesting depth, lengths, collections, files, timeouts, and call rates.
- [ ] Canonicalization has explicit rules; validation and sinks use the same canonical representation.
- [ ] Business checks, tenant isolation, resource permissions, and idempotency are enforced server-side.
- [ ] No direct binding to domain/entities or trusting client-supplied permission fields.
- [ ] Error responses do not leak internal details and distinguish retryable errors from client request errors.
- [ ] OpenAPI/schemas, implementation, and integration tests are kept in sync within CI.
- [ ] Versioning, ownership, breaking change reviews, and deprecation plans are in place.
- [ ] Logs/audits do not expose secrets and adhere to appropriate retention policies.

Per-endpoint input contracts turn data ingestion into an agreement that can be reviewed, tested, and governed. When each operation explicitly declares allowed data, limits, permissions, error behaviors, and side effects, development teams can evolve APIs safely, clients understand exact expectations, and input/output protections are consistently enforced from ingress through the domain to the sinks.
