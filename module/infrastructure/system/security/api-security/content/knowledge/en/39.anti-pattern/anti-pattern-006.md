# Trusting Internal Inputs or Third-Party Responses by Default

## 1. Why do "internal" and "from a partner" not equal trustworthy?

An API commonly receives data from many sources: browsers, mobile apps, internal services, message queues, batch jobs, webhooks, partner systems, and SaaS providers. A dangerous anti-pattern is assigning trust purely based on network location or the name of the sending system:

- Requests arriving from a private network are treated as valid.
- Headers forwarded by an API gateway or another service are treated as verified identities.
- Messages in an internal queue are treated as schema-compliant events belonging to the right tenant.
- Responses from payment, identity, shipping, or data providers are treated as accurate business data.
- JSON/XML returned by a partner is parsed and passed directly to databases, workflows, or downstream service calls.

These assumptions create an overly broad trust boundary. An internal service can be compromised, routing can be misconfigured, workload identities can be over-privileged, and messages can be spoofed or replayed. A partner can experience bugs, suffer breaches, return stale data, break schemas, or be abused to inject malicious payloads into your system.

In API security, all data crossing a process, network, queue, storage, or organizational boundary must have its origin established, be authenticated when required, pass schema and semantic validation, have resource limits enforced, and only then be used for business decisions. "Internal" and "third-party" describe provenance; they are not the outcome of an authorization decision.

## 2. Distinguishing authenticity, integrity, validity, and authorization

Data can originate from the right system yet still be invalid or unauthorized for use in the current context.

| Property | Question to answer | Example |
|---|---|---|
| Provenance | Where did the data come from and through which hops? | Was the event emitted by `billing-service` or a client spoofing that service? |
| Authenticity | Is there proof the caller/source is a verified identity? | mTLS or an access token with the expected issuer/audience. |
| Integrity | Was the data altered in transit or at rest? | Valid TLS, signature, or MAC per contract. |
| Freshness | Is the data still fresh, unexpired, and un-replayed? | `issuedAt`, sequence/version, nonce, or event ID. |
| Schema validity | Does the data match the expected structure and value domain? | `amount` is positive, `currency` is in the allowlist. |
| Semantic validity | Does the data make sense against current business state? | Payment belongs to the right order and amount matches the invoice. |
| Authorization | Is this principal allowed to perform this action on this object/tenant? | `shipping-service` may update assigned shipments, not issue refunds. |
| Resource safety | Are reading/parsing/processing within bounds? | Response is under the byte limit and parser depth limit. |

TLS authenticates the endpoint and protects data in transit according to the configured trust store; it does not prove a response is business-valid. A valid signature proves the data was signed by the corresponding key and unaltered under that signing scheme; it also does not prove an event is fresh, belongs to the right tenant, or is authorized to perform an action.

Treat these properties as distinct checks. A response should only be used once all checks required for the use case pass.

## 3. Threat model for internal inputs

"Internal" can mean traffic from a VPC, Kubernetes cluster, service mesh, private DNS, VPN, or message broker. These environments still carry risks:

- A compromised service can call another service using a valid workload identity beyond its original intent.
- SSRF in one service can pivot into internal endpoints or metadata services.
- A legacy route, internal ingress, or management port can be accidentally exposed.
- Headers such as `X-User-ID`, `X-Tenant-ID`, `X-Authenticated-User`, or `X-Forwarded-For` can be sent by callers if proxies fail to strip/overwrite them.
- Service-to-service tokens can have overly broad audiences, long lifetimes, or excessive scopes.
- Message queues can receive events from wrong producers, replayed stale events, or duplicate deliveries to consumers.
- Data read from databases, caches, file imports, or batch jobs may have been written by an untrusted source in an earlier step.
- Shared service accounts destroy the ability to attribute which workload actually made a request.

Therefore, network segmentation reduces attack surface, not the need to prove identity or authorization. Each service should have its own identity, least privilege, and authorization at data boundaries.

## 4. Threat model for third-party responses

Partner responses can be faulty or malicious even when requests go over HTTPS to the exact expected hostname:

- Schema changes, missing fields, mismatched types, or out-of-range values.
- Responses containing IDs, tenants, amounts, currencies, or statuses that do not match the original request.
- Payloads containing HTML/JavaScript, URLs, filenames, XML entities, or strings passed into SQL/shells/templates.
- Redirects pointing to another hostname, private IP, loopback, link-local, or cloud metadata endpoint.
- DNS records changing between validation time and connection time (DNS rebinding).
- Oversized bodies, deeply nested JSON, XML entity expansion, archive bombs, or compressed responses expanding hugely.
- Stale, duplicate, replayed, or out-of-order responses rolling back business state.
- Provider timeouts after completing side effects, causing retries to duplicate operations.
- API keys or bearer tokens leaked to redirect hosts or exposed in logs/error messages.
- Compromised partners or over-privileged integration accounts.

A `200 OK` response only states that the HTTP exchange succeeded at the protocol level; it does not mean the inner data can be trusted or written directly into domain models.

## 5. Establishing trust boundaries and data source inventory

For each source, document identity, transport, schema, permissions, and error handling.

| Source | Proof of origin | Mandatory checks before use |
|---|---|---|
| Browser/mobile client | User authentication, session, or access token. | DTO validation, object/tenant/property authorization, size/rate limits. |
| Internal service | Workload identity, mTLS, OAuth client credentials, or service mesh identity. | Token issuer/audience/expiry/scope, schema, tenant/object authorization, and request budgets. |
| Message queue | Broker ACL, producer identity, topic/consumer policy. | Schema version, event ID, signature if required by contract, freshness, idempotency, and tenant binding. |
| Third-party REST API | TLS hostname validation, dedicated credentials, response signature if available. | Status/content type, body limits, schema, semantic checks, timeouts, redirect/SSRF policies. |
| Webhook | Signature/MAC per provider contract and timestamp. | Raw-body signature, replay window, event ID, schema, tenant binding, idempotency. |
| File/import/batch | Upload identity, source metadata, and storage provenance. | File type/content checks, parser limits, schema, row-level authorization, and quarantine. |
| Database/cache | Service/database identity and access privileges. | Data ownership, migration/version, tenant scope, integrity, and freshness. |

Do not classify solely by system name. One integration can carry both authenticated metadata and end-user-controlled data; know exactly which fields originate from whom. For instance, `partnerAccountId` may be authenticated by the provider while `displayName` inside the payload remains content entered by the provider's customer.

## 6. Authenticating service-to-service properly

Never use private IPs, `.internal` DNS suffixes, Kubernetes namespaces, or a header named `X-Internal-Request: true` as proof of authentication.

Common options:

- **mTLS/workload identity:** verify client certificates or identities issued by the service mesh/platform; map SAN/workload identities to specific services.
- **OAuth 2.0 client credentials:** services obtain short-lived access tokens with the exact resource server audience and minimal scopes.
- **Signed requests:** used when protocols/integrations require signatures, timestamps, and replay protection.
- **Broker identity/ACLs:** restrict which producers can publish to which topics and which consumers can subscribe to which queues.

When verifying JWTs from another service, validate signatures using trusted issuer keys, allowlisted algorithms, `iss`, `aud`, `exp`, `nbf`, and token type per contract. Never merely Base64-decode and trust claims. Never accept generic audiences like `internal` if tokens can be reused across unrelated services.

Policy example:

```text
Caller workload: shipping-service
Resource server: orders-api
Token audience: orders-api
Allowed scope: shipment:read shipment:status:update
Denied scope: order:refund order:admin
Token lifetime: short-lived
```

Every workload should have a distinct identity. Avoid sharing one service account across all microservices; if one service is compromised, shared credentials widen the blast radius and hinder investigations.

## 7. Service identity does not automatically equal user identity

When `gateway-service` calls `orders-api`, the target service needs to know which gateway made the call. If the gateway is acting on behalf of Alice, distinguish:

- **Actor/workload:** which service actually sent the request?
- **Subject/end user:** which user initiated the action?
- **Delegation:** is the service permitted to act on that user's behalf, for which audience/resources?
- **Tenant context:** which tenant do the user and resource belong to per verified mapping?

Never trust `X-User-ID` or `X-Tenant-ID` set by a calling service unless those headers are bound to authenticated workload/delegation context. Use token delegation or signed/verified context propagation with an appropriate audience and lifetime. Record both actor and subject in audit logs.

Even when service identity is valid, the API must still check permissions on specific objects. `shipping-service` can update the status of assigned shipments, yet must not access full customer profiles or process refunds simply because it runs inside the private network.

## 8. Validate internal inputs as data crossing a trust boundary

Apply the same validation principles to internal APIs and public APIs, tailored to each contract's schema:

- Use allowlisted request DTOs; never bind requests directly to JPA/domain entities.
- Validate required fields, types, lengths, numeric ranges, enums, formats, and nested collections.
- Limit body bytes, header sizes, list/batch counts, JSON depth, and processing cost.
- Verify relationships between object IDs, owners, tenants, and caller identity.
- Never accept tenant/owner/role/permission from input when those values must be determined server-side.
- Check business state and transitions in the service/domain layer.
- Use parameterized SQL, safe template/output encoding, and allowlists for commands/paths per context.
- Canonicalize/normalize data once per contract; avoid differing normalization layers altering meaning.

Internal callers are not exempt from validation just because "our team wrote them." Services can have bugs, stale versions, or bad upstream data. Consistent validation contains fault propagation across services.

## 9. Do not trust internal headers without verifying the proxy

Headers like `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Authenticated-User`, `X-Client-ID`, `X-Tenant-ID`, and `X-Internal-Role` are typically injected by proxies or gateways. They are trustworthy only when the transport path and header-emitting hop are authenticated.

Gateways/reverse proxies must:

1. Strip or overwrite same-named headers sent by external callers.
2. Populate values from verified authentication context rather than copying blindly from the request.
3. Forward only to upstreams authenticated via network policy/mTLS.
4. Ensure backends trust headers only from specific proxies/workloads in trust config.
5. Reject or ignore identity headers arriving over untrusted paths.

If a backend can be called directly, never assume gateway-added headers are always present or unforgeable. Protect origin access and authenticate service-to-service calls at the backend.

## 10. Verify third-party responses before use

A partner response should pass through these steps:

1. Connect to configured/allowlisted endpoints, verifying TLS certificates and hostnames.
2. Use dedicated integration credentials, send appropriate audiences/scopes, and never forward credentials to other hosts.
3. Check HTTP status, content type, content encoding, and required response headers.
4. Enforce timeouts, response byte limits, connection limits, and redirect policies.
5. Parse safely against the defined schema/version.
6. Validate every field, collection size, nesting depth, and value domain.
7. Check semantics against the original request and current domain state.
8. Verify freshness, sequence/version, signature, or event identity per contract.
9. Map only permitted fields into domain commands/models; keep provenance if persisted.
10. Record structured errors without logging secrets or full sensitive payloads.

Never update domain entities by deserializing a response directly and calling `repository.save(entity)`. Map through an adapter/anti-corruption layer with provider-specific schemas and policies.

## 11. Check semantics, not just schema

A response can conform to JSON schema while violating business truth. Examples:

- A payment provider returns `status=PAID`, yet `paymentId` does not belong to the order being processed.
- `amount` differs from the invoice or `currency` violates the contract.
- An identity provider returns a valid user ID, yet the tenant mapping does not belong to the current organization.
- A shipping provider returns `delivered=true` for a canceled shipment or mismatched ID.
- An inventory service returns a negative quantity or a version older than persisted state.
- A partner returns a callback/redirect URL pointing to a disallowed host.

Enforce invariants at the service/domain boundary:

| Field/condition | Verification |
|---|---|
| Object identity | IDs in the response must match the request or stored mapping. |
| Tenant/account | Account/tenant must be bound to the authenticated integration. |
| Amount/currency | Values and units must match the transaction/invoice per contract. |
| Status transition | Apply only valid transitions; unknown statuses must never map to success. |
| Version/sequence | Stale events must not overwrite newer state. |
| Timestamp/expiry | Data falls within freshness window; handle clock skew explicitly. |
| Relationship | Child/resource must belong to the requested parent and tenant. |
| Quantity/limit | Counts and values fall within business bounds. |

Never automatically map unknown values into favorable defaults like `APPROVED`, `ACTIVE`, `PAID`, `isAdmin=true`, or `risk=0`. For unrecognized states, reject/quarantine and trigger deliberate reconciliation handling.

## 12. Protect outbound requests from SSRF and redirect abuse

Third-party responses often fetch from configured URLs or URLs found inside payloads. If callers control URLs, or services follow redirects unrestrictedly, integrations can become SSRF proxies.

Principles:

- Use operator-configured fixed base URLs for each integration; never build hostnames from user input.
- Allow only necessary schemes, typically HTTPS; reject `file:`, `ftp:`, `gopher:`, and unsupported schemes.
- Allowlist hostnames and ports per integration; never permit arbitrary URLs merely because syntax is valid.
- Disable automatic redirects or validate each redirect target before following; never leak Authorization/API keys to other hosts.
- Block loopback, link-local, private, multicast, reserved, and metadata IPs across both IPv4 and IPv6 when public destinations are expected.
- Mitigate DNS rebinding: check resolved A/AAAA records at connection time rather than validating one IP and letting the resolver switch to another; consider egress proxies enforcing DNS/destination controls.
- Apply egress firewalls so services connect only to necessary dependencies.
- Never treat internal-suffix hostnames or HTTPS URLs as inherently safe.

If an integration must reach a private partner endpoint, register that endpoint in an infrastructure allowlist with explicit owner, port, certificate, and route; never open the entire private address space.

## 13. Limit response sizes, timeouts, and parsing resources

Provider responses can be oversized or hang indefinitely. Enforce:

- Connection timeouts, response/read timeouts, and overall deadlines.
- Maximum response bytes, even when `Content-Length` is absent or untrusted.
- Maximum header size and header count.
- Compressed bytes and expanded/decompressed bytes.
- JSON nesting depth, string length, number length, array/map counts, and parser token limits where supported.
- XML DTD/external entities, entity expansion, and external schema resolution.
- Archive entry counts, extracted sizes, paths, and recursion depth if responses carry files/archives.
- Retry counts, concurrency, queue backlogs, and downstream calls.

Do not rely solely on `Content-Length`: chunked/streaming responses may omit it. Codecs/stream readers must abort when actual bytes exceed limits. For legitimately large responses, use streaming parsers with bounded chunk processing rather than buffering entire payloads on the heap.

## 14. Parse and deserialize partner data safely

### JSON

- Use concrete DTOs/schemas bounding fields and collections.
- Avoid polymorphic deserialization driven by payload-controlled type/class names.
- Never enable Jackson default typing for untrusted data without a safe subtype allowlist.
- Define unknown-field policy explicitly: reject if the contract mandates strict versioning, or ignore while never binding to domain fields outside allowlists.
- Check trailing tokens, duplicate keys, and parser limits per library/version.
- Never call `toString()` or log full response objects that may contain PII/secrets.

### XML

- Disable DTDs and external entities (XXE).
- Disallow loading arbitrary external schemas/resources during parsing.
- Limit entity expansion, document size, depth, and parsing duration.

### HTML, Markdown, and rich text

- Never render responses directly via `innerHTML` or unescaped templates.
- Encode per output context; if HTML rich text is required, sanitize using a maintained allowlist parser.
- Consider serving untrusted content from an isolated origin with cookie isolation and Content Security Policy.

### Files, archives, and binaries

- Never trust filenames, extensions, or MIME types declared by providers.
- Inspect signatures/content, sizes, and checksums; quarantine/scan per use case.
- Limit decompression ratios, entry counts, and extraction paths.
- Never write files into webroots or paths derived from response filenames.

## 15. Using responses in SQL, shells, templates, and URLs

Even after schema validation, fields remain untrusted data when entering another output context:

- **SQL:** use parameterized queries/ORM bindings; never concatenate SQL strings from responses.
- **Shell/processes:** avoid shell interpolation; use process APIs with argument arrays and allowlisted commands/arguments.
- **HTML/templates:** output-encode or sanitize per context; never assume a JSON string is safe HTML.
- **URLs/redirects:** parse URIs and check scheme/host/port/path against allowlists; never redirect browsers to arbitrary partner URLs.
- **Filesystem:** use server-generated storage keys; never use filenames/paths dictated by responses.
- **Logs:** use structured logging, length limits, and redaction; never log tokens, cookies, signatures, or full payloads.
- **Authorization:** never use `role`, `tenantId`, or `isAdmin` fields from partner responses as internal permissions without dedicated trust mappings and policies.

Validation checks data against a contract; encoding/safe APIs protect the target execution context. A string can be valid as a display name yet unsafe when interpolated into HTML, SQL, or a shell.

## 16. Webhooks and messages: verifying origin, freshness, and idempotency

Inbound webhooks and message queues are separate trust boundaries. For webhooks:

- Verify signatures over the raw body strictly per the provider contract.
- Check timestamps/replay windows and support key rotation.
- Bind the provider account/integration to the receiving endpoint.
- Use stable event IDs and durable deduplication to prevent duplicate delivery processing.
- Validate schema and semantic relationships before updating domain state.
- Acknowledge only after the event is durably persisted or processed synchronously without error.

For message queues:

- Broker ACLs govern which workloads may publish/consume topics.
- Consumers verify event type/version, producer context, and tenant binding.
- Check event ID, sequence/version, freshness, and idempotency.
- Never trust actor/tenant in payloads unless bound to an authenticated producer.
- Route malformed or unprocessable events to a DLQ/quarantine; never skip validation just to keep queues draining.

A message sitting inside an internal broker can still carry data created by an untrusted upstream. Broker authentication alone does not verify every field inside the payload.

## 17. Failure handling: never turn errors into permissions or default states

When internal dependencies or third-party providers fail, fallbacks must preserve security invariants.

- If authentication/authorization services cannot verify identity, never default to allow.
- If tenant mapping is missing, never assign a default tenant or the first tenant.
- If a provider returns an unknown status, never map it to `SUCCESS`/`APPROVED`.
- If a response omits mandatory amount/currency/identity, never fill in favorable transaction values.
- If signature verification fails, never admit the event to normal processing.
- If a side-effecting call times out, inspect status or use an idempotency key before retrying.
- If data is suspicious, quarantine it and require reconciliation/manual review per procedure.

Use circuit breakers, retries with exponential backoff/jitter, timeouts, bulkheads, and queues to protect availability. Retry only transient errors per contract; never retry validation, signature, or authorization errors indefinitely. In degraded mode, allow only pre-approved safe operations such as cache reads with freshness policies; never widen write privileges.

## 18. Spring WebClient example calling a partner API with limits

The example below illustrates a fixed base URL, disabled automatic redirects, response timeouts, and codec memory limits. The endpoint never takes URLs from user input:

```java
@Configuration
public class PartnerClientConfig {
    @Bean
    WebClient partnerWebClient(WebClient.Builder builder) {
        HttpClient httpClient = HttpClient.create()
            .followRedirect(false)
            .responseTimeout(Duration.ofSeconds(3));

        return builder
            .baseUrl("https://api.partner.example")
            .clientConnector(new ReactorClientHttpConnector(httpClient))
            .codecs(codecs -> codecs.defaultCodecs()
                .maxInMemorySize(256 * 1024))
            .build();
    }
}
```

`maxInMemorySize` caps buffered codec payloads where applicable; it does not replace egress firewalls, overall timeouts, or streaming-path limits. Test with your exact connector/codec and Spring/Reactor Netty version.

Response DTOs must constrain fields and values:

```java
public record PartnerQuote(
    @NotBlank @Size(max = 64) String quoteId,
    @NotNull @Positive @Digits(integer = 10, fraction = 2)
        BigDecimal amount,
    @NotBlank @Pattern(regexp = "USD|EUR") String currency,
    @NotNull Instant expiresAt
) {}
```

After parsing, run Bean Validation and verify relationships with the request/domain:

```java
private PartnerQuote validatePartnerQuote(
        PartnerQuote quote,
        String expectedQuoteId,
        String expectedCurrency) {

    Set<ConstraintViolation<PartnerQuote>> violations =
        validator.validate(quote);
    if (!violations.isEmpty()) {
        throw new InvalidPartnerResponseException();
    }

    if (!quote.quoteId().equals(expectedQuoteId)
            || !quote.currency().equals(expectedCurrency)
            || !quote.expiresAt().isAfter(Instant.now())) {
        throw new InvalidPartnerResponseException();
    }
    return quote;
}
```

Invoke the client with an overall deadline:

```java
Mono<PartnerQuote> getQuote(String quoteId, String currency) {
    return partnerWebClient.get()
        .uri("/v1/quotes/{id}", quoteId)
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .bodyToMono(PartnerQuote.class)
        .switchIfEmpty(Mono.error(new InvalidPartnerResponseException()))
        .timeout(Duration.ofSeconds(4))
        .map(quote -> validatePartnerQuote(quote, quoteId, currency));
}
```

This is a condensed example; inject `WebClient` and Jakarta `Validator`, handle HTTP statuses/errors per contract, verify client TLS defaults, cap response headers, and configure codec mappers with proper unknown-field policies. For integrations requiring strict JSON schemas, configure a dedicated `ObjectMapper`/codec to reject unknown fields and trailing tokens; never enable polymorphic default typing for untrusted responses. Replace `Instant.now()` in production code with an injectable, testable `Clock`.

Never log raw responses or exception bodies from providers. Log only provider ID, request/correlation ID, response status, normalized error code, and safe fingerprints.

## 19. Testing internal inputs and third-party responses

Tests must cover both valid identities sending malformed payloads and schema-valid payloads containing semantic mismatches.

| Test case | Simulated input/response | Expected result |
|---|---|---|
| Internal caller identity | Request from workload lacking valid cert/token. | Rejected before business handler. |
| Wrong audience | Valid service token with audience for another service. | Rejected by resource server. |
| Spoofed identity header | Client sends forged `X-Authenticated-User`/`X-Tenant-ID`. | Proxy strips/overwrites; backend ignores forged values. |
| Overprivileged service | Read-scoped service attempts refund/admin action. | Authorization denial. |
| Invalid internal schema | Service sends wrong type, missing required field, or oversized batch. | Validation/limit rejects with no side effects. |
| Cross-tenant input | Tenant A token sends tenant B resource/tenant. | Rejected by object/tenant authorization. |
| Queue replay/duplicate | Replay old event ID or deliver identical event twice. | Replay/freshness policy and idempotency block duplicate processing. |
| Partner TLS failure | Expired cert/hostname mismatch in test environment. | Request fails; never disable TLS verification to proceed. |
| Partner redirect | Provider returns redirect to another host or private IP. | Redirect not followed or target validated and rejected. |
| SSRF/DNS rebinding | Host resolves from public IP to private/metadata IP in test harness. | Egress policy blocks; no connection to forbidden address. |
| Oversized response | Large `Content-Length`, chunked body, or compression bomb. | Reader/codec aborts at limit without exhausting memory. |
| Malformed JSON/XML | Unknown fields, wrong types, deep nesting, XXE, or trailing tokens. | Parsing/validation fails safely without resolving external entities. |
| Semantic mismatch | Quote ID, tenant, amount, currency, or status mismatches request. | Quarantined/failed; domain state unchanged. |
| Stale/out-of-order event | Older version arrives after newer version. | Does not roll back newer state. |
| Unsafe content | HTML/filename/URL contains malicious payload. | Encoded/sanitized/allowlisted per output context; not executed. |
| Timeout after side effect | Provider processed action but response timed out. | Status check/idempotency runs before retry. |
| Log redaction | Response contains token/PII or test secret. | Absent from logs, traces, and error responses. |

Beyond status codes, assert database state, outbox tables, queues, emails, payment sandboxes, and downstream call counts. For rejected requests, verify zero partial updates. Use mock servers/testcontainers to simulate redirects, chunked streams, malformed payloads, and timeouts rather than relying on production providers to trigger failure modes.

## 20. Monitoring and recording provenance

When data arrives from services or providers, retain enough metadata for investigation without copying entire payloads:

- Verified source/workload/provider ID.
- Integration/config version and logical endpoint name.
- Request ID, trace ID, provider request/event ID.
- Schema version, event type, and content type.
- Validation result, semantic decision, and policy ID.
- Received/issued/expiry timestamps and sequence/version if present.
- Response status, duration, byte count, and retry count.
- Quarantine reason or normalized error code.

Monitor rates of schema mismatches, unknown statuses, invalid signatures, wrong audiences, rejected redirects, SSRF egress denials, oversized responses, timeouts, retries, DLQ arrivals, and semantic mismatches. Alert when a provider unexpectedly changes schema, a service calls out-of-scope endpoints, or a tenant receives mismatched data.

Never log access tokens, API keys, client secrets, private keys, cookies, full signatures, or raw sensitive bodies. If payload retention is needed for debugging, use an isolated quarantine store with encryption, access controls, retention limits, and redaction.

## 21. Anti-patterns and alternatives

| Anti-pattern | Risk | Alternative |
|---|---|---|
| Trusting requests because they come from a private IP | Compromised workloads or misroutes can still call. | Workload identity, mTLS/tokens, and authorization. |
| Sharing one service account | Large blast radius, poor attribution. | Distinct identity and least-privilege scopes per workload. |
| Trusting caller-sent `X-User-ID`/`X-Tenant-ID` | Principal spoofing or cross-tenant access. | Proxy strip/overwrite, signed delegation, and tenant mapping. |
| Skipping backend authz because gateway authenticated | Direct paths or route drift bypass gateway. | Backend verifies identity/delegation and object policies. |
| Parsing JWTs without verification | Forged claims can be trusted. | Verify signature, issuer, audience, timestamps, and token type. |
| Trusting provider JSON because of HTTPS | Data can break schema, be stale, or come from compromised provider. | Schema + semantic validation and provenance. |
| Deserializing responses directly into entities | Mass assignment and out-of-contract fields. | External DTOs/adapters mapping allowlisted fields. |
| Following all redirects | Credential leaks or SSRF to private endpoints. | Disable redirects or validate each target; egress controls. |
| No response size limits | Memory/CPU exhaustion and parser abuse. | Byte, depth, count, timeout, and decompression limits. |
| Mapping unknown statuses to success | Workflows can falsely approve/settle. | Fail closed/quarantine unknown states. |
| Infinite retries after timeouts | Duplicate payments/actions and retry storms. | Idempotency, retry budgets, backoff, and reconciliation. |
| Logging full partner payloads | PII/secret exposure and excessive retention. | Structured metadata, redaction, and controlled quarantine. |

## 22. Checklist before trusting data from external sources

- [ ] Are exact source, owner, data provenance, and intermediate hops identified?
- [ ] Do internal callers have distinct workload identities, mTLS/tokens, and proper scopes/audiences?
- [ ] Do gateways/proxies strip or overwrite client-sent identity/forwarded headers?
- [ ] Are service identities and end-user delegations clearly distinguished?
- [ ] Is authorization enforced by action, object, tenant, and property?
- [ ] Do internal inputs enforce DTO/schema validation, semantic validation, and resource limits?
- [ ] Are third-party TLS hostnames/certificates verified with verification never disabled?
- [ ] Are URLs/redirects allowlisted and do egress policies block SSRF to private/metadata endpoints?
- [ ] Do responses enforce timeouts, byte limits, header limits, parser depth limits, and decompression limits?
- [ ] Are JSON/XML/files parsed safely without unsafe polymorphic deserialization or XXE?
- [ ] Do IDs, tenants, amounts, currencies, statuses, versions, and timestamps match business rules?
- [ ] Are unknown/missing values prevented from defaulting to allow/success/privileged values?
- [ ] Do webhooks/messages enforce signatures or producer authentication, replay protection, and idempotency when required?
- [ ] Are retry, circuit breaker, quarantine, and reconciliation policies explicitly defined?
- [ ] Do logs keep source/request/schema/decision metadata without secrets or raw sensitive payloads?
- [ ] Do tests cover spoofed identities, wrong audiences, cross-tenant inputs, malformed/oversized responses, redirects, timeouts, and semantic mismatches?

Both internal inputs and third-party responses are data crossing trust boundaries. Verify origin and identity, check both schema and semantics, enforce authorization across objects, tenants, and properties, bound resource usage, and handle failures without opening permissions or confirming business actions by default. A trusted service can still emit bad data; a legitimate provider can still return unsafe responses. Consume external data only after checks matched to the risk of the endpoint and business flow have succeeded.
