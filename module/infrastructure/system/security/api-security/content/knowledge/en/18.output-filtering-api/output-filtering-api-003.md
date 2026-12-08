# Mask secrets, tokens, internal IDs, and debug data

An API can authenticate and authorize properly yet still leak information through responses. An endpoint returning an entire entity can accidentally send password hashes, API keys, access tokens, refresh tokens, internal IDs, stack traces, SQL queries, or debug data that the client does not need. This information can help attackers compromise credentials, probe system structure, correlate data across tenants, or discover further exploitation paths.

Output filtering is the control of data leaving the API according to the response contract and the caller's permissions. The safe approach is to clearly define which fields are permitted to appear, which fields need partial masking, and which fields must never be returned. Masking is appropriate only when the recipient genuinely needs part of a value; for authentication secrets, they must usually be removed completely.

## 1. Why do responses need to be filtered?

Request validation and authorization control incoming data along with permitted actions. Output filtering controls outgoing data after processing. It is a distinct layer because entities or domain objects typically contain more information than the response a client needs.

For example, an integration record might contain:

```json
{
  "id": "db-row-882193",
  "clientId": "partner-reporting",
  "apiKey": "ak_live_...secret...",
  "refreshToken": "eyJ...",
  "webhookSecret": "whsec_...",
  "createdByInternalUserId": "usr-internal-771",
  "lastError": "SQL connection failed at db-prod-03",
  "debugContext": {
    "sql": "select * from integrations where id = 882193",
    "stackTrace": "com.example..."
  }
}
```

An integration administration screen might only need the client name, status, creation timestamp, and the last few characters of the key for operators to identify it. Returning the entire object exposes a great deal of unnecessary data.

Common risks include:

- Secrets or tokens appearing in responses, even on endpoints intended only to inspect metadata.
- Internal IDs revealing database structure or allowing records to be correlated across APIs.
- Debug fields exposing hostnames, paths, library versions, SQL queries, stack traces, or internal configuration.
- Error responses returning raw exception messages from libraries or external systems.
- Nested objects, bulk responses, exports, or GraphQL fields exposing properties that the primary endpoint hid.
- An entity change adding a new field that the serializer automatically includes in responses.

## 2. Classify fields before designing responses

You cannot decide whether to mask or omit a field without knowing what it means, who needs to use it, and the consequences if exposed. Classify data by sensitivity level and intended use.

| Category | Examples | Default handling |
|---|---|---|
| Public | Product name, public category code | Can be returned per the API contract |
| Internal | Internal ID, workflow code, service name | Return only if the client needs it and holds appropriate permissions |
| Personal data | Email, phone number, address | Return only the necessary portion based on purpose and permissions |
| Authentication secrets | Password, API key, private key, client secret | Do not return again after issuance; do not mask in a way that leaves usable data |
| Tokens/credentials | Access token, refresh token, session cookie | Do not return via metadata endpoints; issue only in dedicated authentication flows |
| Sensitive operational data | Internal host, stack trace, SQL, filesystem path | Do not include in production responses |
| Debug data | Internal feature flag, request context, environment variable | Use only in controlled debug environments and channels |

A field can belong to multiple categories. For example, email is both personal data and potentially a login identifier. Policies must consider the endpoint's purpose, the caller, and the environment rather than relying solely on the field name.

### 2.1. Distinguish secrets from identification hints

Secrets used to prove credential ownership must be kept confidential. After creating an API key or webhook secret, systems typically display the full value only once. Subsequent reads should return metadata and an identifying prefix/suffix, such as `ak_live_...7f3a`, if that genuinely helps administrators pick the right key.

Masking does not make a secret safe to return if the remaining portion is still usable, or if the value is exposed elsewhere. For access tokens, refresh tokens, passwords, private keys, and client secrets, the default is not to serialize them into responses. When a credential needs to be reissued, use a dedicated issuance/rotation flow and display the new secret only once.

### 2.2. Internal IDs are not always secrets

Internal IDs such as auto-incrementing numeric keys, primary keys, or service identifiers are not always secrets. However, returning them unnecessarily can expose implementation details, aid enumeration, or enable data correlation across APIs.

Distinguish between:

- Public IDs designed in the API contract, such as UUIDs or public resource IDs.
- Internal IDs used for databases, message brokers, or operational systems.
- IDs of other principals, other tenants, or internal systems that the caller has no right to know.

If clients need to reference a resource, provide a dedicated public ID and verify authorization on every use. Do not treat hard-to-guess UUIDs as an access control measure. If the client does not need an internal ID, remove it from the response instead of merely changing its format.

## 3. Prefer allowlist-based response DTOs

Do not return JPA entities, ORM models, or domain objects directly from controllers. Entities can contain secret fields, nested relationships, audit metadata, and fields added in the future. Automatic serializers can put them into JSON unintentionally.

Create a dedicated response DTO containing exactly the fields the endpoint is permitted to return:

```java
public record IntegrationSummaryResponse(
        String publicId,
        String displayName,
        String status,
        Instant createdAt,
        String keyHint) {}
```

The mapper explicitly selects fields:

```java
public IntegrationSummaryResponse toSummary(Integration integration) {
    return new IntegrationSummaryResponse(
            integration.getPublicId(),
            integration.getDisplayName(),
            integration.getStatus().name(),
            integration.getCreatedAt(),
            maskKeyHint(integration.getKeyPrefix(), integration.getKeySuffix())
    );
}
```

`IntegrationSummaryResponse` has no `apiKey`, `refreshToken`, `webhookSecret`, `databaseId`, or `debugContext` attributes, so the mapper cannot accidentally return them through this response.

### 3.1. Give each use case an appropriate response model

You do not have to use a single DTO for every role and every endpoint. Response models can be defined per use case:

| Use case | Permitted fields |
|---|---|
| Integration list | Public ID, name, status, creation date |
| Integration details | Non-secret configuration fields, key hint, last used timestamp |
| Create API key | One-time new secret, key ID, and secure storage guidance |
| Inspect API key | Key ID, prefix/suffix, status, creation/expiration dates; no secret |
| Internal incident investigation | Error code, correlation ID, and operational data filtered under privileged permissions |

If an endpoint needs different responses depending on permissions, use an explicit mapper/policy or separate DTOs. Avoid serializing an entire entity and then using numerous annotations or implicit conditions to hide individual fields that reviewers find hard to audit.

### 3.2. Do not rely on field-hiding annotations as the sole defense

Annotations like `@JsonIgnore`, `@JsonView`, or custom serializers can be useful, yet you must understand their scope and actual serialization paths. Another endpoint, a nested object, an export job, or a different serialization library may not apply the same rules.

An allowlist DTO provides a clearer boundary. If you still use annotations, test actual responses across every endpoint and ensure sensitive fields do not appear when objects are serialized through another path.

## 4. Handle secrets, tokens, and credentials

### 4.1. Do not return stored secrets

For system-issued API keys, the server should store a digest or HMAC to verify requests and does not need to store the plaintext secret. When creating a key, the response can display the new secret exactly once:

```json
{
  "keyId": "key_7f3a91c2",
  "secret": "ak_live_...one-time-value...",
  "createdAt": "2026-11-18T10:00:00Z"
}
```

Endpoints such as `GET /api/keys/{id}` or key lists return only metadata:

```json
{
  "keyId": "key_7f3a91c2",
  "keyHint": "ak_live_...91c2",
  "status": "ACTIVE",
  "createdAt": "2026-11-18T10:00:00Z",
  "lastUsedAt": "2026-11-18T10:15:00Z"
}
```

If a user loses a secret, provide a rotate/revoke operation to issue a new key. Do not create an endpoint to read secrets back from the database merely for support convenience.

### 4.2. Tokens appear only in intentional issuance flows

Access tokens and refresh tokens may need to be returned by a token endpoint under OAuth/OIDC or a designed authentication flow. That does not mean tokens are permitted to appear in:

- User profile or session metadata endpoints.
- API key management or integration configuration endpoints.
- Error responses, audit events, or debug endpoints.
- Responses of endpoints proxying user data.
- Headers or bodies of APIs unrelated to token issuance.

Token endpoints must control caching, TLS transport, lifetimes, scopes, and how clients store credentials per the protocol. Do not apply a "never return tokens" rule mechanically; distinguish dedicated credential-issuance endpoints from ordinary data endpoints.

### 4.3. Mask only when the remaining portion cannot be used as a credential

A key hint like `sk_live_...A91C` can help distinguish keys in an admin interface. Do not show only the first few characters if the prefix is identical across all keys; nor show enough entropy to guess or recover the secret. For tokens, do not return a partial token if that portion still creates correlation risks or exposes unnecessary data.

Do not use masking in place of access control. Anyone without permission to view key metadata should also not be able to view the key hint, status, or last used timestamp if those details are sensitive.

## 5. Mask personal data according to purpose

Not all sensitive data needs to be removed completely. Some workflows need to display a truncated form so users can confirm the right account or contact detail.

For example:

| Original data | Permitted response in an appropriate use case |
|---|---|
| `an.nguyen@example.com` | `a***@example.com` |
| `0901234567` | `******4567` |
| Government ID number | Display only the last 3–4 characters if regulations allow |
| Bank account number | Display only a trailing portion per business standards |
| Home address | Display only the portion needed for delivery purposes |

Masking must be defined according to data type, organizational policy, and purpose. Do not apply one generic masking function to emails, phone numbers, account numbers, and IDs because each type has a different structure.

Example phone number masking function:

```java
public String maskPhone(String value) {
    if (value == null || value.length() < 4) {
        return null;
    }
    return "*".repeat(value.length() - 4) + value.substring(value.length() - 4);
}
```

This is only a simple example for normalized strings. In real applications, handle country codes, whitespace, separators, and display formatting. Do not mask data at the database layer if business logic still needs the full value for processing; construct the appropriate projection/response at the data export boundary.

## 6. Strip internal IDs and unnecessary metadata

A response usually does not need to return all internal database keys, IDs from other services, or message broker references. Design public resource IDs and return only identifiers needed by the client.

For example, a response should not contain:

```json
{
  "id": 882193,
  "databaseShard": "orders-db-shard-07",
  "tenantInternalPk": 1402,
  "kafkaPartition": 12,
  "consumerGroup": "payment-worker-prod"
}
```

A public response may only need:

```json
{
  "orderId": "ord_01J8YQ7K3F5M",
  "status": "PAID"
}
```

Public IDs must still be protected with object-level authorization. Hard-to-guess IDs only reduce enumeration likelihood; they do not prove the caller is authorized to access the resource.

You do not necessarily have to replace every numeric ID with a UUID. Choose public identifiers based on API needs, compatibility, indexing, and enumeration risk. What matters is not letting internal database keys become an unintended API contract and not relying on ID unpredictability for authorization.

## 7. Remove debug data and infrastructure details

Debug data is useful in development environments, yet it can help attackers understand internal structure. Production responses should not return:

- Stack traces, exception classes, and source line numbers.
- SQL queries, table names, column names, or internal query parameters.
- Hostnames, private IPs, ports, service discovery names, and filesystem paths.
- Environment variables, secret manager paths, or secret names.
- Unnecessary class names, package names, framework versions, or dependency versions.
- Internal request headers, trace baggage, or upstream service information.
- Internal feature flags, debug modes, detailed timings, or profiling data.

### 7.1. Stable error responses

Do not return `exception.getMessage()` or stack traces directly to clients. Use stable error codes and messages aligned with the API contract:

```java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(Exception.class)
    ResponseEntity<ProblemDetail> handleUnexpected(Exception exception) {
        String correlationId = UUID.randomUUID().toString();

        // Log the full exception to a controlled internal logging system.
        log.error("Unexpected API error, correlationId={}",
                correlationId, exception);

        ProblemDetail problem = ProblemDetail.forStatus(
                HttpStatus.INTERNAL_SERVER_ERROR);
        problem.setTitle("Internal server error");
        problem.setDetail("The request could not be completed.");
        problem.setProperty("code", "INTERNAL_ERROR");
        problem.setProperty("correlationId", correlationId);

        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
                .body(problem);
    }
}
```

The example above must be integrated with your actual logging policy. Do not log request headers containing tokens or sensitive bodies alongside the exception. Correlation IDs should be random identifiers that do not contain user IDs, tenant IDs, or inferable internal information.

### 7.2. Distinguish expected errors from unexpected errors

Validation, authentication, authorization, conflict, or rate-limit errors should carry appropriate codes and statuses. Unexpected errors return a generic message while investigation details remain in controlled internal logs.

| Error type | Common response | Data to avoid |
|---|---|---|
| Validation | `400` with error field/code | Stack traces, secret payloads, internal parser messages |
| Authentication | `401` | Signing key details, token parsing internals, or valid credentials |
| Authorization | `403` or `404` per policy | Internal roles, policy expressions, out-of-scope resources |
| Conflict | `409` | Database constraint details or SQL |
| Rate limit | `429` | Counters of other clients, Redis store structure |
| Unexpected error | `500` | Exception message, stack trace, hostname, filesystem path |

Do not use a `500` response for every business error. Conversely, do not turn every exception into a detailed response just to make debugging easier for clients.

## 8. Filter nested objects, collections, and bulk responses

Output filtering must be applied recursively and consistently to nested objects. A safe parent DTO can still contain a nested entity with secret fields.

Example:

```json
{
  "orderId": "ord_01J8YQ7K3F5M",
  "customer": {
    "displayName": "An Nguyen",
    "email": "an.nguyen@example.com",
    "passwordHash": "$2a$..."
  },
  "payment": {
    "status": "PAID",
    "providerTransactionId": "internal-txn-778",
    "providerAccessToken": "eyJ..."
  }
}
```

The endpoint may need the customer's name and payment status, not the password hash or provider token. Create dedicated nested DTOs instead of embedding `Customer` or `Payment` entities.

For collections and bulk APIs:

- Apply the same response schema to every element.
- Check permissions on each resource if results can span multiple tenants or owners.
- Do not let an error on one element cause an exception that returns raw objects or debug context for the entire batch.
- Limit element counts and response sizes to avoid resource abuse.
- Check CSV, Excel, PDF exports and file downloads; output filtering does not apply solely to JSON.

With GraphQL, clients can choose which fields to fetch. Resolvers must enforce permissions per field and per object; a field not appearing in the UI does not prevent clients from querying it directly. With gRPC or message APIs, protobuf/schema definitions must likewise avoid internal fields not meant for consumers.

## 9. Output filtering must be paired with authorization

Response filtering and authorization answer two different questions:

- Authorization: is the caller allowed to access this resource or perform this action?
- Output filtering: within the data permitted to be accessed, which fields are returned?

Do not use masking to allow an unauthorized caller to access a resource. If a user is not permitted to view a profile, returning a masked email like `a***@example.com` can still confirm the profile exists or leak information. First decide whether the caller may read the resource; only then apply field-level policies.

Example policy:

```java
public CustomerView toView(Customer customer, Actor actor) {
    authorization.requireCanReadCustomer(actor, customer);

    boolean canReadFullEmail = authorization.canReadProperty(
            actor, customer, "email");

    return new CustomerView(
            customer.getPublicId(),
            customer.getDisplayName(),
            canReadFullEmail
                    ? customer.getEmail()
                    : maskEmail(customer.getEmail())
    );
}
```

This example is only illustrative. If the caller is not allowed to read the email in any form, omit the field instead of masking it. Also consider that read permissions can vary by purpose, ownership relationship, tenant, or verification status.

## 10. Control caching and response headers

Even when the body is filtered, caches or headers can leak data. Responses containing personal data, account details, or content dependent on caller permissions require appropriate cache configuration.

Points to consider:

- Use `Cache-Control: no-store` for responses containing tokens, credentials, or sensitive authentication data when aligned with the protocol.
- Do not let shared caches store private responses and serve them to other callers.
- If caching user-dependent data is allowed, cache keys and `Vary` must reflect the proper context; do not key only by URL when content varies by principal.
- Do not place tokens, session IDs, or secrets into `ETag`, URLs, or custom response headers.
- Inspect headers such as `Server`, `X-Powered-By`, internal trace headers, and upstream metadata; remove details that do not need to be published.
- For file exports, check metadata in filenames, document properties, hidden sheets, comments, and embedded data.

Not every response needs `no-store`; public data can be cached to improve performance. Cache policies should be based on data classification and how callers are identified.

## 11. Logs and telemetry are also a form of output

Output filtering does not stop at HTTP responses. Data written to logs, traces, metrics, audit events, exception trackers, or session replay tools also leaves the application boundary.

Do not record:

- `Authorization`, `Cookie`, access tokens, refresh tokens, or API keys.
- Passwords, private keys, client secrets, or webhook secrets.
- Full request/response bodies when they contain personal or payment data.
- Stack traces or SQL into logs readable by end users or external systems.
- Query strings containing credentials or sensitive data.

Minimal metadata such as method, route template, status code, duration, correlation ID, key ID, or appropriately classified client ID can be recorded. For audit events, record the actor, action, resource reference, and outcome; there is no need to copy secrets or full sensitive field values.

### 11.1. Redaction across layers

Apply redaction at the logger/application, API gateway, reverse proxy, APM, and log storage system. Masking only in the application logger while the gateway logs the full `Authorization` header still leaks credentials.

Redaction rules should be tested using a searchable dummy value. Send a request with a fixture token, then verify that the value does not appear in logs, traces, error reports, or telemetry. Never use real tokens to test redaction.

## 12. Testing output filtering

Tests must verify both fields that are permitted to appear and fields that must never appear. Checking JSON responses against a schema or field assertions is more reliable than simply searching for a string in the response.

| Scenario | Outcomes to verify |
|---|---|
| List API keys | Only key ID/hint and metadata are present; no secret |
| View created API key details | Cannot read back the original secret |
| Create new API key | Secret appears only in the one-time creation response per contract |
| View session metadata | No access token, refresh token, or cookie |
| User lacks permission to read sensitive field | Field is omitted or masked per policy |
| User lacks permission to read resource | Resource is denied/hidden; masked fields are not leaked |
| Response with nested customer/payment | No password hash or provider token in child objects |
| Bulk response or export | Every element and column adheres to the allowlist |
| Unexpected exception | Response has no stack trace, SQL, or internal hostname |
| Validation error | Returns only permitted error codes/fields |
| Cached private response | Another caller does not receive the previous user's response |
| Response headers | No tokens, internal hosts, or out-of-contract debug headers |
| Logging and tracing | Fixture tokens and secrets do not appear in telemetry |
| Adding new field to entity | Field does not automatically appear in response DTOs |
| GraphQL fields or gRPC messages | Sensitive fields are protected in the appropriate resolvers/schemas |

Use snapshot or schema contract tests for public responses, yet never store snapshots containing real data. Use dummy fixtures and assertions prohibiting fields such as `password`, `passwordHash`, `accessToken`, `refreshToken`, `apiKey`, `clientSecret`, `privateKey`, `stackTrace`, `sql`, and internal debug fields.

### 12.1. Example test ensuring responses contain no secrets

```java
@Test
void integrationSummaryDoesNotExposeSecrets() throws Exception {
    mockMvc.perform(get("/api/integrations/{id}", integrationId)
            .with(user("operator").authorities(
                    () -> "integrations:read")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.publicId").exists())
        .andExpect(jsonPath("$.keyHint").exists())
        .andExpect(jsonPath("$.apiKey").doesNotExist())
        .andExpect(jsonPath("$.refreshToken").doesNotExist())
        .andExpect(jsonPath("$.debugContext").doesNotExist());
}
```

This is a MockMvc example; adapt principals, authorities, and fixtures to your application. Add tests for nested fields, error responses, exports, and log redaction.

## 13. Common implementation mistakes

**Returning entities directly from controllers.** Entity changes can automatically cause new fields to appear in responses. Use allowlist DTOs and explicit mappers.

**Relying solely on `@JsonIgnore` and assuming all serialization paths are safe.** Another exporter or serializer may ignore the annotation. Test contracts across every endpoint and format.

**Masking tokens instead of removing them.** A partial token may still be sensitive information or enable correlation. Credentials that do not need to be displayed again must not be put in responses.

**Returning internal IDs because they are "not secrets".** IDs can aid enumeration or unnecessary data correlation. Expose only public IDs per contract and always check authorization.

**Returning raw exception messages to help clients debug.** Exceptions can contain SQL, hostnames, file paths, or secrets. Use stable error codes and correlation IDs.

**Filtering only top-level objects.** Nested entities, bulk exports, or GraphQL resolvers can expose child fields. Use nested DTOs and test recursively.

**Hiding data in the UI while the API still returns everything.** Clients can call the API directly. Filtering must run on the server before serializing the response.

**Forgetting logs, traces, and caches.** Credentials might not appear in responses yet still get written to APM or shared caches. Redaction and cache policies must cover the entire data path.

## 14. Output filtering design checklist

Before releasing an endpoint, confirm:

- [ ] Data has been classified by sensitivity level and intended use.
- [ ] Responses use allowlist DTOs/projections, without directly serializing entities.
- [ ] Secrets, passwords, private keys, API keys, and client secrets do not appear outside intentional issuance flows.
- [ ] Access tokens, refresh tokens, and session cookies appear only in dedicated authentication endpoints.
- [ ] Key hints or masked data are returned only when there is a business need and the caller has permission.
- [ ] Internal IDs are replaced with public IDs where appropriate; unpredictable IDs are not relied upon for authorization.
- [ ] Stack traces, SQL, hostnames, filesystem paths, and debug context do not appear in production responses.
- [ ] Nested objects, collections, bulk responses, exports, and GraphQL/gRPC are controlled.
- [ ] Field-level authorization is checked after verifying the caller has permission to read the resource.
- [ ] Error responses carry stable codes and correlation IDs without leaking internal details.
- [ ] `Cache-Control`, `ETag`, and response headers do not leak data or credentials.
- [ ] Logs, traces, metrics, and APM redact credentials and sensitive data.
- [ ] Tests verify permitted fields are present and prohibited fields are absent.
- [ ] Adding a new field to an entity does not automatically alter the public response contract.

## 15. Design principle

Treat every piece of data leaving the API as an output that must be controlled, whether it is in JSON, headers, file exports, errors, logs, or traces. Identify which fields the client genuinely needs; create allowlist DTOs; remove credentials completely; mask personal data only when the use case requires partial identification; and do not expose internal metadata or debug context outside controlled operational purposes.

Output filtering must go hand in hand with authorization at both the resource and property levels. Do not return data merely because the caller knows an ID, do not use masking as a substitute for access control, and do not rely on the UI to hide fields. **A safe response is one that contains only the data the caller is authorized to know and genuinely needs for the feature being used.**
