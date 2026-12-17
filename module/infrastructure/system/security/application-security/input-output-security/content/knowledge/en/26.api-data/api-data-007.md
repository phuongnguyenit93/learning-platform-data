# Never treat responses from other services as unconditionally trusted

## Objective

In multi-service architectures, one service routinely calls another service's API to retrieve profiles, orders, permissions, payment statuses, or business data. Responses may arrive from internal services, external providers, API gateways, webhooks, or legacy systems. Being on the same network, inside the same organization, or called over HTTPS does not prove every returned field is accurate, complete, or safe to use.

Responses can fail schema compliance, reflect version drift, contain out-of-range values, be tampered with at a source account, be stale, or carry data forwarded from end users. If the receiving service passes those values directly into SQL, HTML, URLs, file paths, OS commands, or authorization decisions, a failure at one trust boundary can propagate across the entire system.

After this lesson, you will be able to:

- Identify trust boundaries when receiving data from other services.
- Distinguish authenticating the sending service from validating response contents.
- Validate status, content type, schema, types, ranges, and business invariants of incoming data.
- Enforce user/tenant authorization rather than trusting IDs or roles returned by another service.
- Keep untrusted data safe when passing it into HTML, SQL, URLs, file paths, logs, or shells.
- Handle error, oversized, malformed, stale, or inconsistent responses in a controlled manner.

## 1. Trust boundaries do not disappear between internal services

A trust boundary is the boundary where data crosses from one control domain into another responsible component. A service-to-service call still crosses this boundary because the receiving service does not fully control:

- The code, configuration, dependencies, and deployment permissions of the sending service.
- Data the sending service received from users, external vendors, or other databases.
- The API version and schema currently served by the sender.
- The correctness, freshness, and semantics of individual response fields.
- Gateways, proxies, queues, or translation layers sitting between the two services.

For instance, `OrderService` calls `CustomerService` to fetch a customer profile. Even if `CustomerService` is authenticated via mTLS, `displayName` can still contain customer-submitted markup, `creditLimit` can still be out of range, and `tenantId` must still be verified against the current request's tenant.

Never classify data as "trusted" solely because it originates from an internal IP address or a familiar service name. Define which purposes data may serve and validate it upon receipt before feeding it into business logic or output sinks.

## 2. Distinguishing source identity from content trustworthiness

At least three separate questions arise when receiving a response:

1. **Who sent the response?** Verify service identity via TLS/mTLS, service-to-service tokens, or workload identity mechanisms.
2. **Does the response conform to the contract?** Check status, content type, schema, data types, lengths, ranges, and business constraints.
3. **Is the current service permitted to use this data for the intended action?** Check authorization, tenant, owner, purpose, and business state.

Verifying source identity prevents connecting to rogue endpoints or unauthorized services. It does not prove the payload inside the response is accurate or appropriate. Likewise, successful JSON parsing only proves the body has valid JSON syntax; it does not prove fields have the right types, belong to the right tenant, or are safe for HTML.

| Control layer | Question | Example |
| --- | --- | --- |
| Transport/server identity | Did we connect to the intended service? | Valid TLS certificate or workload identity |
| Service authentication | Is the caller accepted by the target service? | OAuth client credentials, mTLS identity |
| Response validation | Does the body comply with the contract? | `amount` is a finite number, `status` is in the enum |
| Business validation | Does the data make business sense? | Total amount is non-negative and currency is supported |
| Authorization | Is access/mutation allowed on this resource? | `tenantId` matches the tenant from the verified identity |
| Output handling | Is data used safely at the next sink? | HTML encoding, SQL parameters, URL allowlists |

These layers complement one another. Never skip validation or authorization simply because the call used HTTPS or a valid token.

## 3. Verifying the response before parsing and using it

### 3.1. Check the HTTP status

Never assume every response carries success data. Explicitly define which status codes the API contract allows:

- Process success bodies only for published status codes, typically `2xx`.
- Handle `3xx` per redirect policy; never automatically follow redirects to arbitrary hosts.
- Distinguish authentication/authorization errors, validation errors, rate-limit errors, and transient failures.
- Do not parse an HTML error page as JSON just because the endpoint normally returns JSON.

Some HTTP clients do not throw exceptions on `4xx` or `5xx`. Callers must check `response.ok` or the equivalent status before consuming the body.

### 3.2. Check `Content-Type`

If the contract specifies JSON, verify the response carries an accepted JSON media type such as `application/json` or the API's specific JSON media type. Never rely on URL file extensions or client assumptions.

Do not feed `text/html` or `application/javascript` bodies into a JSON parser as valid responses. Conversely, never take JSON and drop it straight into `innerHTML`. `Content-Type` is a contract signal; data still needs schema validation after parsing.

### 3.3. Bound size and time

Enforce limits on:

- Connection timeout and overall response timeout.
- Header size and body size.
- Decompressed size if the client decompresses responses.
- Array element counts, object nesting depth, and string lengths.
- Redirect count, retry count, and total retry duration.

Oversized or deeply nested responses can exhaust CPU/memory even when JSON is valid. Reject responses exceeding limits before passing them into costly business logic.

## 4. Validating schemas, types, and ranges

### 4.1. Parsing is not validation

A JSON parser can return an arbitrary value—string, number, boolean, `null`, array, or nested object. The caller must verify structure matches the API contract before reading fields or invoking business logic.

Expected response example:

```json
{
  "customerId": "cus_123",
  "tenantId": "tenant_42",
  "status": "active",
  "creditLimit": 25000000,
  "currency": "VND"
}
```

The schema must clearly define:

- Required and optional fields.
- Exact data types, including monetary and timestamp representations.
- Maximum string lengths and maximum array lengths.
- Valid enums, patterns, and min/max bounds.
- Handling of `null`, missing fields, and unknown fields.
- Schema version and compatibility rules when the service evolves.

Never perform arbitrary type coercion. For example, never turn `"true"` into a boolean via truthiness checks, never accept `NaN` or infinity as valid numbers, and never stringify an arbitrary object via default coercion for use in business logic.

### 4.2. Checking cross-field invariants

Every individual field in a response can have the right type yet form an invalid combination. Examples:

- `status` is `paid`, yet `paidAt` is missing.
- `currency` is `VND`, yet the monetary figure is interpreted in another unit.
- `startDate` is after `endDate`.
- `tenantId` does not match the resource the caller is processing.
- `itemCount` does not match the actual number of elements in `items`.
- `totalAmount` does not match the line-item sum under rounding rules.

Define business invariants in the consuming service. Never rely exclusively on the source service having checked them previously, as contracts can shift or responses may reflect stale data.

### 4.3. Handling unknown fields

With extensible APIs, services may introduce new fields. Pick a clear policy:

- Ignore unknown fields if permitted by the contract and if ignoring them cannot alter security decisions.
- Reject unknown fields in sensitive messages or tightly closed schemas.
- Never automatically map every response field into internal models or databases.

In particular, never allow new fields such as `isAdmin`, `approved`, `role`, or `canAccessAll` to alter user privileges automatically unless the receiving service has explicit verification and authorization logic for them.

## 5. Response validation example at a service boundary

TypeScript pseudocode illustrating the key steps:

```typescript
async function getCustomerSummary(customerId: string, tenantId: string) {
  const response = await fetchCustomerService(customerId, {
    timeoutMs: 3000,
    maxResponseBytes: 256 * 1024,
    followRedirects: false
  });

  if (response.status !== 200) {
    throw new UpstreamResponseError("customer_service_unavailable");
  }

  if (!isJsonMediaType(response.contentType)) {
    throw new UpstreamResponseError("unexpected_upstream_content_type");
  }

  const raw: unknown = parseJson(response.body);
  const customer = CustomerSummarySchema.parse(raw);

  if (customer.customerId !== customerId) {
    throw new UpstreamResponseError("upstream_identity_mismatch");
  }

  if (customer.tenantId !== tenantId) {
    throw new AuthorizationError("customer_outside_tenant");
  }

  return mapToInternalCustomerSummary(customer);
}
```

This is pseudocode rather than a specific HTTP client or schema library API. The essential point is that the response starts as `unknown`; only after validating the schema and invariants is it converted into the internal type consumed by the rest of the application.

The `tenantId` argument must come from the current service's verified security context, never from the request body or by trusting upstream claims blindly. Checking tenant consistency in the response is an additional consistency guard; authorization still belongs to the service authoritative over the resource.

## 6. Verifying identity, permissions, and data provenance

### 6.1. Service-to-service authentication

When calling internal or external services, verify peer identity per deployment architecture:

- TLS with proper hostname and trust-store certificate validation.
- mTLS or workload identity when mutual authentication is needed.
- OAuth client credentials or service-to-service tokens with verified `audience`, `issuer`, `expiry`, and `scope`.
- Secrets and certificates managed, rotated, and excluded from logs.

Never disable certificate validation to "fix" connection errors. Never accept a token solely because its signature is valid; verify issuer, audience, expiry, scope, and caller identity.

### 6.2. Authorization in the receiving service

The receiving service must still decide which data the caller may access. A service authorized to call `CustomerService` is not automatically authorized to read every customer or every tenant.

Verify:

- Caller and service account identity.
- Permissions by resource, tenant, owner, and intended purpose.
- Token scopes or audiences.
- Current business state and current permissions, not solely stale cached permissions.
- Whether sensitive fields should even be returned to the caller.

Never use IDs, roles, or tenants supplied by requests, clients, or untrusted upstreams as the sole basis for authorization. Obtain identity from a verified security context and enforce permissions where data authority resides.

### 6.3. Never trust forwarded identity blindly

Headers like `X-User-Id`, `X-Roles`, `X-Tenant-Id`, or `X-Forwarded-User` may appear in gateway architectures, yet are trustworthy only if the gateway is authenticated, strips client-supplied headers, and overwrites values from a verified identity source. If backends can be reached directly or clients can inject headers, these headers are not proof of identity.

## 7. Upstream data remains untrusted at output sinks

Even after a response passes schema validation, strings and URLs can still hold end-user-controlled payloads. Structural validation does not replace output encoding.

| Downstream usage | Risk | Control |
| --- | --- | --- |
| HTML text | Stored/reflected XSS | Template auto-escaping or `textContent` |
| HTML attribute | Attribute injection or dangerous URLs | Attribute encoding; dedicated URL validation for `href`/`src` |
| JavaScript | Data becomes executable code | Avoid inline embedding; use JSON serializers/APIs and no `eval` |
| CSS | Style injection or resource loading | Fixed classes, enums, or type-checked values |
| SQL | SQL injection | Parameterized queries; allowlist identifiers |
| URL/redirect | Open redirect, dangerous schemes, SSRF | Parse URL, allowlist schemes/hosts, verify redirects |
| File path | Path traversal or file overwrite | Use server-generated storage keys; never concatenate paths from responses |
| Shell/process | Command injection | Never concatenate command strings; fixed executables with argument arrays |
| Log | Log injection or PII/secret leakage | Structured logging, length bounds, redaction, control-character handling |

For instance, `displayName` from `CustomerService` may satisfy a string schema yet contain `<` or quotes. When rendered in HTML, encode at the HTML sink. `avatarUrl` may be a valid string yet still require parsing and scheme/host allowlisting before insertion into `src`.

## 8. Avoiding mass assignment and trusting upstream privilege fields

Never automatically map an entire response onto an internal entity or model. Another service may introduce new fields or return attributes the receiving service should never permit updating.

Unsafe example:

```typescript
Object.assign(userRecord, upstreamResponse);
```

If the response includes `role`, `isAdmin`, `tenantId`, `balance`, or `approved`, bulk assignment can mutate sensitive state unintentionally.

Select permitted fields explicitly:

```typescript
const update = {
  displayName: validated.displayName,
  locale: validated.locale
};

await userRepository.updateProfile(currentUser.id, update);
```

Privilege fields, approval states, balances, or tenants must only be updated through dedicated workflows with authorization and auditing. Never let another service's response grant permissions or approve an action merely because it contains a boolean `true`.

## 9. Handling error, stale, and inconsistent responses

An upstream service may return errors, stale data, or partial responses. Classify failures so the system never turns an error into an allow decision.

| Scenario | Handling |
| --- | --- |
| Timeout or connection failure | Enforce finite timeouts; return controlled errors or safe fallbacks |
| `4xx` from upstream | Classify per contract; do not retry blindly |
| `5xx` or transient failure | Bounded retries with backoff and proper idempotency |
| Malformed JSON/schema body | Reject response, log error code, discard partial data |
| Oversized or deeply nested response | Abort reading/parsing upon exceeding limits |
| Stale timestamp/version | Reject or require refresh per freshness policy |
| Conflicting data between two services | Do not pick whichever favors permissions; fail safely and investigate |
| Service unavailable | Fail closed for security decisions; use only pre-evaluated fallbacks |

Never default to "allow when upstream fails" for authorization, payments, identity verification, or permission checks. If the product needs degraded modes, predefine which data may be used temporarily, maximum TTLs, and which actions must be blocked.

## 10. Retries, replays, and response freshness

Retries can trigger duplicate requests or yield stale responses. For state-changing operations, use idempotency keys or equivalent mechanisms to prevent duplicate execution. Do not auto-retry every method blindly; determine whether the operation is idempotent.

For responses informing sensitive decisions:

- Check timestamps, versions, or sequence numbers per contract.
- Define maximum TTLs for permission data, payment statuses, and catalog data.
- Do not rely on stale caches to authorize operations when live state verification is needed.
- If using message or webhook signatures, check timestamps/nonces to mitigate replay per protocol.
- Bind responses to the requested request or resource; never accept a response belonging to a different ID.

Digital signatures or MACs help verify message origin and integrity, yet do not prove data is fresh, business-valid, or authorized for the caller. Schema validation, freshness checks, and authorization remain mandatory.

## 11. Deserialization and dangerous data types

Do not use arbitrary object deserialization mechanisms from another service if the format can instantiate classes, invoke hooks, or trigger behavior during decoding. Prefer simple data formats such as JSON with explicit schemas and standard parsers.

Guidelines:

- Never enable polymorphic deserialization or arbitrary type metadata from inputs without strict class allowlists.
- Never deserialize Java native objects, .NET object graphs, or similar formats from untrusted sources.
- Bound nesting depth, node count, string sizes, and element counts.
- Parse timestamps, decimals, currency, and integers with exact rules; avoid precision loss or overflow.
- Reject `NaN`, infinity, out-of-range numbers, and unknown enums when they affect business decisions.

Even a valid JSON object can cause resource exhaustion or business bugs if overly deep, overly large, or carrying anomalous values.

## 12. Logging and observability at trust boundaries

Logs should support investigating anomalous responses without copying entire sensitive payloads. Record structured metadata:

- Verified identities of source and target services.
- Request/correlation ID, endpoint, and contract version.
- HTTP status, content type, latency, and response size.
- Specific validation error codes such as `invalid_schema`, `unexpected_enum`, or `tenant_mismatch`.
- Handling decision: accepted, rejected, quarantined, or fallback.

Never log access tokens, cookies, secrets, full PII, or unbounded raw bodies. If storing sample responses is needed for investigation, enforce access controls, retention limits, redaction, and size limits. Sanitize CR/LF and control characters so upstream data cannot forge log entries.

## 13. Complete response processing workflow example

```text
Call service using verified workload identity
                 |
                 v
Enforce timeouts, byte limits, and redirect policy
                 |
                 v
Verify HTTP status and Content-Type
                 |
                 v
Parse via standard JSON parser into untrusted data
                 |
                 v
Validate schema, types, ranges, cardinality, and version
                 |
                 v
Verify business invariants, owner, and tenant
                 |
                 v
Allowlist-map into internal model
                 |
                 v
Authorize against caller identity and resource
                 |
                 v
Encode/parameterize for the next output sink
                 |
                 v
Log redacted metadata and return result
```

If any mandatory step fails, the response must not proceed as valid data. Record the reason, apply a designed fallback, and avoid exposing internal details to the end client.

## 14. Testing responses from other services

Tests must simulate healthy services, failing services, and tampered data:

| Category | Test case | Expected outcome |
| --- | --- | --- |
| Service identity | Invalid certificate, token, issuer, or audience | Connection/response rejected per policy |
| HTTP status | `4xx`, `5xx`, out-of-policy redirect | Handled per contract; body not treated as success |
| Content type | HTML or JavaScript instead of JSON | Rejected before JSON schema parsing |
| Schema | Missing required field, wrong type, or unknown field | Rejected or ignored per published policy |
| Range/cardinality | Negative numbers, huge numbers, oversized arrays/strings | Rejected at limits |
| Business invariant | `paid` missing `paidAt`, mismatched tenant | Rejected or flagged for investigation |
| Identity binding | Response returns a different customer ID than requested | Mismatched response rejected |
| Mass assignment | Response adds `role`, `isAdmin`, or `tenantId` | Sensitive fields never auto-updated |
| Output sink | Strings with markup, unsafe URL schemes, or path traversal | Handled by HTML/URL/path policies |
| Resource exhaustion | Huge body, deep JSON, massive array | Read/parse aborted within bounds |
| Freshness/replay | Stale timestamp, repeated sequence, stale response | Rejected or re-verified |
| Resilience | Timeout, retry, and partial failure | Never fails open for security decisions |
| Logging | Body with tokens/PII or CR/LF | Redacted, bounded, and structured |

Use contract tests between providers and consumers to catch schema drift. Beyond provider tests, consumers need independent tests for invalid payloads because upstream services can have bugs or become compromised.

## 15. Implementation review checklist

- Is the source service authenticated via appropriate TLS/mTLS or workload identity?
- Are tokens verified for issuer, audience, expiry, and scope?
- Are responses checked for status, `Content-Type`, size, and timeout?
- Is JSON parsed into `unknown` and validated against an explicit schema?
- Are types, lengths, ranges, cardinality, enums, and cross-field invariants checked?
- Are IDs, owners, tenants, and states cross-checked against the verified security context?
- Are new or privileged fields prevented from auto-mapping into internal models?
- Are URLs, HTML, SQL, paths, shells, and logs handled appropriately at each sink?
- Do redirects, retries, replays, and stale data have clear policies?
- Are oversized, overly deep, or malformed responses rejected within resource budgets?
- Do fallbacks on upstream failures fail closed for security decisions?
- Do logs capture sufficient investigative metadata while masking secrets and PII?
- Do contract tests cover valid responses, schema violations, and tampered data?

Never treat responses from other services as unconditionally trusted. Verifying source identity is only the first step; the receiving service must validate contracts, types, ranges, business invariants, permissions, and downstream usage. When every trust boundary enforces explicit validation and each output sink applies context-appropriate handling, bugs or malicious data from one service are far less likely to escalate into system-wide vulnerabilities.
