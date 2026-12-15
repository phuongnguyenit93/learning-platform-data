# Header validation

## 1. Goal: controlling request-control data

HTTP headers can influence how a system determines destinations, selects parsers, authenticates, routes, rate-limits, and writes audit logs. Therefore, header validation is more than checking whether a string is empty.

In security requirements specifications, answer four questions:

1. Which headers govern which decisions?
2. What structure, size, and occurrence count must accepted values have?
3. Which component is authorized to supply each value?
4. Do the gateway, reverse proxy, and application interpret requests the same way?

This lesson uses a hypothetical Orders API system: clients pass through an edge gateway to a Java application. The API has authentication, per-tenant authorization, and centralized auditing. All size limits, internal header names, and requirement IDs here are illustrative choices for this system.

Never treat a header as trustworthy merely because its name starts with `X-`, contains `Internal`, or arrives behind a reverse proxy.

## 2. Three validation layers to separate clearly

| Layer | Responsibility | Example |
| --- | --- | --- |
| Protocol | Is the HTTP message parsed validly? | Field names, framing, pseudo-headers |
| API contract | Does the header meet the route's requirements? | Supported `Content-Type`, well-formed correlation ID |
| Trusted source | Does the sender have authority to assert that information? | Client IP set by trusted proxy, verified tenant |

A header can be syntactically valid yet violate the contract. A contract-compliant header can still come from an unauthorized source.

For example:

```http
X-Tenant-Id: tenant-example-a
```

This string may match a tenant ID format. It does not prove the caller belongs to that tenant. The API must still bind the value to verified identity and permissions.

Similarly, `X-Forwarded-For` containing a structurally valid IP address does not prove that address is the real connection source.

## 3. Rules on names, values, and occurrence counts

### 3.1. Header names and values follow different rules

Per [RFC 9110, Section 5.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-5.1), HTTP field names are case-insensitive. When writing policies, `Authorization`, `authorization`, and `AUTHORIZATION` must be recognized as the same name.

That does not permit lowercasing all values. Tokens, signed codes, or custom data can be case-sensitive. Name normalization and value interpretation must remain two separate operations.

In implementation, the protocol parser is responsible for checking field names per HTTP version. Applications should not accept an arbitrary byte block and hand-roll an HTTP parser by splitting strings on colons.

### 3.2. Do not apply one merging rule to every header

Some fields have list semantics; others have a single-value contract. "Take first value," "take last value," or "comma-join all values" cannot be applied across all fields.

In the Orders API, the illustrative policy selects:

| Header | API contract |
| --- | --- |
| `Authorization` | At most one value; protected routes require an appropriate credential |
| `Content-Type` | Single value for requests with bodies on order-entry routes |
| `X-Tenant-Id` | Single value if the route requires selecting a tenant |
| `X-Client-Request-Id` | Optional, yet if present must have a single value |
| `Accept` | Parse per content-negotiation semantics |
| `Cookie` | Handle via cookie parser and rules, do not merge arbitrarily |
| `Forwarded` | Interpret strictly per trusted proxy-chain contract |

The single-value rules here are product contracts. They are not a conclusion that every HTTP field may appear only once.

### 3.3. Evidence of duplicate values must remain observable

If a library has already folded two same-named lines into one value, business code reading a single string will not know the original input had duplicates.

Abstract example:

```text
Gateway checks the first Authorization.
Application uses the second Authorization.
=> Two layers can decide based on different credentials.
```

Therefore, requirements must place duplicate checks where needed information is still preserved. If a connector or gateway already merges fields, verify exact merge behavior and rejection cases rather than inspecting only a controller getter API.

This illustrates the risk of components interpreting HTTP requests differently, categorized under [CWE-444](https://cwe.mitre.org/data/definitions/444.html).

## 4. Malformed syntax, control characters, and "fixing" input

The Orders API policy requires the edge HTTP parser to reject protocol-violating input before forwarding to the application. For application headers with strict ASCII contracts, values containing control characters or line breaks are not accepted.

Never strip CR, LF, or unexpected characters to turn a bad value into a new one and continue processing. Two components may sanitize differently and produce divergent interpretations.

Also do not auto-URL-decode every header value. The string `%0d%0a` consists of visible characters until a component runs a decoding step. It does not automatically become CRLF in every HTTP parser. If the application has its own decoding step, specify and test it in the context of use.

Rules must state explicitly:

- Which parser is responsible for protocol syntax.
- Which legacy compatibility forms are accepted or rejected.
- Which normalization steps are genuinely permitted.
- Whether downstream components re-interpret the data.
- On rejection, whether the request is forwarded or causes side effects.

For HTTP/1.1, the example product chooses to reject legacy header line folding at the public edge. This is a strict deployment choice that must be verified against server settings, not left for a Java filter to patch up after the connector already parsed it.

## 5. Framing must be controlled before the business layer

### 5.1. `Content-Length` and `Transfer-Encoding`

Framing-related fields affect message boundaries. If proxy and backend determine boundaries differently, a header checker in the controller can already be too late.

RFC 9112 describes the order for determining message length, handling `Content-Length` and `Transfer-Encoding`, and error cases; see [RFC 9112, Sections 6.2–6.3](https://www.rfc-editor.org/rfc/rfc9112.html#section-6.3).

Orders API chooses the following policy for public HTTP/1.1 flows:

- Reject requests containing both `Content-Length` and `Transfer-Encoding`.
- Reject duplicate `Content-Length` or multi-value representations, even when values match.
- Reject syntactically invalid or conflicting length values.
- Never forward malformed-framing requests to the backend.
- Terminate the connection per protocol framing-error handling so leftover bytes cannot be treated as the next request.

Rejecting every duplicate `Content-Length` is stricter than certain cases RFCs allow normalizing. Specifications must state this is an edge policy and verify the edge inspects input before another layer merges it.

### 5.2. Do not mechanically apply HTTP/1.1 rules to HTTP/2

HTTP/2 uses pseudo-headers, its own field rules, and does not use `Transfer-Encoding` for framing like HTTP/1.1. HTTP/2 field names must be lowercase and connection-specific fields carry distinct restrictions; see [RFC 9113, Section 8.2](https://www.rfc-editor.org/rfc/rfc9113.html#section-8.2).

A deployment receiving HTTP/2 at the edge and sending HTTP/1.1 to the backend needs requirements for both sides:

```text
Client -- HTTP/2 --> Edge -- HTTP/1.1 --> Java application
```

The edge accepting a request valid under one version does not prove the converted request preserves consistent framing and authority.

Do not force every protocol-error scenario to return the same JSON response. Some errors are handled via stream errors or connection errors before the application layer can construct a response. What must be guaranteed is that the request does not execute and the response conforms to protocol.

## 6. Authority, `Host`, and server-generated URLs

Authority-related headers can affect routing, links in emails, redirects, or cache keys. The system must know which hosts are genuinely served and which source builds absolute URLs.

In the Orders API:

- The gateway routes only configured public authorities.
- The application never uses an arbitrary client `Host` as the base URL for sensitive links.
- Verification or account-reset links use a public base URL from authoritative configuration.
- Client `X-Forwarded-Host` must never override that configuration.
- Inconsistent authority across components must have explicit architectural rejection or mapping behavior.

Authority checks should parse host and port using the chosen mechanism. Never use checks like `contains("example.test")` to accept domains. A string containing a valid domain somewhere does not prove it is an authorized host.

If the product supports multiple custom domains, the allowlist need not be a hardcoded array. It can be a verified, tenant-managed mapping; yet permission to add mappings must also be controlled.

A critical criterion: altering the `Host` header on a request must never make server-generated sensitive links point to an arbitrary caller-chosen target.

## 7. `Forwarded` headers and proxy trust boundaries

### 7.1. Valid syntax is insufficient for trust

RFC 7239 notes that `Forwarded` can be modified by nodes along the path, including clients. You cannot rely solely on the presence of the field to trust its contents; see [RFC 7239, Section 8.1](https://www.rfc-editor.org/rfc/rfc7239.html#section-8.1).

Example of a self-declared public request:

```http
X-Forwarded-For: 192.0.2.17
X-Forwarded-Proto: https
X-Authenticated-User: operator-example
```

The address belongs to the documentation range. These lines are not proof the sender is a proxy or an administrator.

### 7.2. Contract of the example system

The Orders API chooses a simple trust chain:

1. The public edge identifies connection origin from its infrastructure.
2. The edge strips client-sent forwarding or internal-identity headers.
3. The edge regenerates approved metadata.
4. The edge-to-application hop is protected so only permitted peers can connect.
5. The application accepts that metadata only over channels where the proxy source is authenticated.

If multiple trusted proxies exist, specify how each hop appends or preserves data and how the boundary of the trusted portion is determined. Never take the first or last address from a list by default without knowing the deployment chain.

In particular, never use a self-declared client IP to bypass authentication, open admin endpoints, or select tenants. Even an accurately derived IP does not replace user identity and resource permissions.

### 7.3. Preventing bypass paths

If the application exposes a direct port reachable by clients outside the edge and still trusts `X-Authenticated-User`, a policy saying "the edge filtered headers" fails to protect the system.

Acceptance evidence must include actual network topology, connection controls, and behavior when trusted metadata is missing or arrives from an unauthorized peer.

## 8. Headers governing body processing and credentials

### 8.1. `Content-Type` and `Content-Encoding`

The order-entry route in the example accepts JSON only per published contract. The server must parse media types with a proper parser and select the matching body handler; never use substring checks like `contains("json")`.

Media type names have specific comparison rules and parameters described in [RFC 9110, Section 8.3.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.3.1). Never lowercase the whole header and assume every parameter value keeps the same meaning.

The product contract must record:

- Which requests with bodies require `Content-Type`.
- Which media types and parameters are supported.
- Behavior when missing, malformed, duplicated, or unsupported.
- Whether compressed bodies are permitted.
- Pre- and post-decompression body limits, if decompression is supported.

A valid `Content-Type` does not prove the body matches the schema. A small `Content-Length` also does not prove decompressed data is small.

### 8.2. `Authorization`

Protected routes must distinguish:

- Missing header.
- Duplicate header or invalid structure.
- Unsupported authentication scheme.
- Invalid or expired credential.
- Valid credential with insufficient permissions.

Bearer tokens travel in `Authorization` per [RFC 6750, Section 2.1](https://www.rfc-editor.org/rfc/rfc6750.html#section-2.1). Checking for a `Bearer` prefix does not replace verifying the token and evaluating permissions.

The illustrative policy never merges two credentials, never extracts an arbitrary portion from a comma-containing value, and never logs tokens in errors. An appropriate authentication parser handles scheme syntax; generic header validators do not auto-fix credentials.

### 8.3. `Origin` and browser-sent headers

`Origin` can inform policies for browser flows, yet it is not a signature of the sender. Non-browser HTTP clients can freely set many headers that ordinary browsers restrict.

Therefore, `Origin` or CORS requirements must bind to concrete browser scenarios. APIs still require authentication and authorization. With cookie-based mechanisms, the design team must also specify anti-request-forgery defenses matching that flow's contract.

If a policy compares origins, use structured origin parsing and approved mappings; never accept by finding a domain substring. Missing `Origin` or `null` values must have explicit decisions based on supported client types.

## 9. Limits on size, count, and read time

A requirement stating "16 KB header limit" lacks measurement rules and enforcement locations.

Orders API chooses an illustrative budget:

| Parameter | Example policy |
| --- | --- |
| Request header field count | Max 64, including duplicates |
| Individual field name | Max 128 octets |
| Single field value | Max 4,096 octets |
| Decompressed field section budget | Max 16,384 octets under defined measurement |
| `X-Client-Request-Id` | Max 64 ASCII characters per dedicated grammar |
| Header read duration | Bounded at connector/edge, configured per approved load |

For HTTP/2, field section measurement in the example sums decompressed name and value lengths plus 32 octets per field line, matching [RFC 9113, Section 6.5.2](https://www.rfc-editor.org/rfc/rfc9113.html#section-6.5.2). Pseudo-headers must be counted per connector contract rather than accidentally excluded from the budget.

For HTTP/1.1, configurations often count wire bytes differently. Implementers must align thresholds so no layer accepts input beyond the capacity of a downstream layer. Never assume two configurations both labeled "16 KB" measure the same thing.

Compressed size limits do not substitute for decompressed limits. Total size limits also do not replace field-count limits or slow-read timeouts. These are distinct resource dimensions.

When an HTTP response can be returned appropriately, `431` is the status code for oversized request headers, described in [RFC 6585, Section 5](https://www.rfc-editor.org/rfc/rfc6585.html#section-5). Do not echo the entire over-threshold value in the error response.

## 10. From threat model to requirement set

| ID | Orders API requirement | Risk controlled | Primary owner |
| --- | --- | --- | --- |
| HV-01 | Parser rejects protocol-invalid messages before forwarding to business logic | Conflicting interpretations across layers | Platform team |
| HV-02 | Check duplicates per field name and contract | Two layers consume different values | Gateway and API teams |
| HV-03 | Abnormal request framing blocked at edge | Desynchronization and unintended request parsing | Gateway team |
| HV-04 | Authorities used for routing belong to authoritative mappings | Misrouted traffic or wrong absolute URL targets | Platform and tenant teams |
| HV-05 | Trust forwarding metadata only from protected proxy chain | Spoofed IP, scheme, or internal identity | Network and identity teams |
| HV-06 | `Content-Type` and coding route only to supported parsers | Out-of-contract body interpretation | API team |
| HV-07 | Credentials are single-valued per policy and verified separately | Credential confusion and auth bypass | Identity team |
| HV-08 | Enforce size, count, and time limits at the right layers | Memory or connection exhaustion | Platform team |
| HV-09 | Correlation headers never become identity sources | Spoofed audits, misattributed events | Observability team |
| HV-10 | Errors omit credentials and do not echo dangerous input | Secret leaks and log injection | API and observability teams |
| HV-11 | Semantics stay consistent after HTTP version translation | Drift between HTTP/2 and HTTP/1.1 | Gateway team |
| HV-12 | Rejected headers produce no business side effects | Failing requests still execute partially | Service owner |

Requirements must include route scopes and exception behavior. For example, a public endpoint without `Authorization` does not invalidate HV-07; it must be properly classified as a route not requiring credentials.

Do not use a blanket allowlist to silently strip all unrecognized headers. Valid extension fields may need to be ignored or forwarded per protocol and contract. Conversely, fields influencing security decisions must have explicit handling rather than letting a downstream component interpret them outside reviewed policy.

## 11. Java example for a single-valued application header

The snippet below validates only `X-Client-Request-Id` on a list of fields already validly parsed by the connector. It is not an HTTP parser and does not replace framing, authority, or field-section-budget controls.

Example contract:

- Optional header.
- If present, at most one value after case-insensitive name matching.
- Value consists of 1–64 ASCII characters starting with a letter or digit; subsequent positions may include dot, underscore, or hyphen.
- Do not trim or alter the value to make it valid.
- The server always generates its own request ID; the client-supplied code is correlation data only.

```java
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.UUID;
import java.util.regex.Pattern;

public final class RequestHeaderPolicy {
    private static final String CLIENT_ID_HEADER =
            "X-Client-Request-Id";

    private static final Pattern CLIENT_ID_FORMAT =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,63}");

    public record Field(String name, String value) {
        public Field {
            Objects.requireNonNull(name, "name");
            Objects.requireNonNull(value, "value");
        }
    }

    public record Context(
            String serverRequestId,
            Optional<String> clientRequestId
    ) {
    }

    private RequestHeaderPolicy() {
    }

    public static Context validateAndCreateContext(
            List<Field> parsedFields
    ) {
        Objects.requireNonNull(parsedFields, "parsedFields");

        String clientId = null;
        int occurrences = 0;

        for (Field field : parsedFields) {
            Objects.requireNonNull(field, "field");

            if (!field.name().equalsIgnoreCase(CLIENT_ID_HEADER)) {
                continue;
            }

            occurrences++;
            if (occurrences > 1) {
                throw invalid("CLIENT_REQUEST_ID_DUPLICATE");
            }

            String value = field.value();
            if (value.length() > 64
                    || !CLIENT_ID_FORMAT.matcher(value).matches()) {
                throw invalid("CLIENT_REQUEST_ID_FORMAT");
            }
            clientId = value;
        }

        return new Context(
                UUID.randomUUID().toString(),
                Optional.ofNullable(clientId)
        );
    }

    private static IllegalArgumentException invalid(String code) {
        return new IllegalArgumentException(code);
    }
}
```

This example uses a `List` so occurrences sharing a name are not silently dropped. However, if the connector already comma-merged two lines before constructing the `List`, the code cannot recover the original input. That is why duplicate requirements must be verified across the entire path.

For this header, commas are outside the grammar, so comma-merged values are also rejected. That does not prove the same approach fits list fields like `Accept`.

Empty values, spaces, or newlines fail the grammar. Exceptions carry only fixed codes without concatenating raw invalid values into messages.

Generating a separate server request ID avoids using client-controlled strings as proof an internal event occurred. Even when well-formed, a client ID is never a user identity, tenant, or access permission.

## 12. A complete specification for duplicate headers

HV-02 for protected routes can be written as:

```yaml
id: HV-02
title: Credential header must be unambiguous
scope:
  route: Orders API protected routes
  entryPoints:
    - public gateway
    - application connector
field: Authorization
policy:
  nameComparison: case-insensitive
  maxOccurrences: 1
  duplicateBehavior: reject
  commaMergeBehavior: do-not-treat-as-multiple-credentials
requiredBehavior:
  - Do not pick first or last value to continue authentication
  - Do not forward ambiguous requests to business processing
  - Do not record credential values in responses or telemetry
evidence:
  - Two lines with identical name are rejected
  - Two lines with differing case yet same name are rejected
  - Outcome is consistent across gateway and application chain
owner: Gateway team and identity team
```

This is illustrative requirement content. Implementation depends on the chosen server, gateway, and authentication mechanism.

From this requirement, separate tasks can be created for edge configuration, connector setup, auth integration, and verification. Never close the requirement simply because a controller uses an annotation to read a header.

## 13. Designing cross-layer verification criteria

The table below is a verification plan, not a report of a deployment that has run and passed tests.

| ID | Scenario | Required outcome | Evidence |
| --- | --- | --- | --- |
| V-01 | Vary capitalization of a single-valued header name in HTTP/1.1 | Policy still recognizes the same name | Decisions at gateway and API |
| V-02 | Two `X-Client-Request-Id` headers with different casing | Reject duplicate | Error code; no side effects |
| V-03 | Client ID of 64 and 65 characters | 64 accepted if grammar matches; 65 blocked | Validator boundary cases |
| V-04 | Client ID containing comma or whitespace | Reject per contract | Safe response and audit |
| V-05 | `Authorization` appears twice | Reject, do not pick one credential | Traces across auth layers |
| V-06 | Well-formed `Content-Type` unsupported by route | Do not invoke an out-of-contract parser | Response per API contract |
| V-07 | HTTP/1.1 request with both CL and TE | Edge rejects per policy | Backend receives no business request |
| V-08 | Duplicate `Content-Length` equal or unequal | Edge rejects per example's strict policy | Observed before merging step |
| V-09 | Client injects `Forwarded` or `X-Authenticated-User` | Not trusted as internal metadata | Actual context at application |
| V-10 | Direct access to application bypassing allowed proxy flow | Spoofed metadata cannot enter business logic | Connection control evidence |
| V-11 | Replace authority with target outside mapping | Does not route or build links to wrong target | Routing and server-generated URLs |
| V-12 | Many small fields exceeding allowed count | Blocked per budget | Decision at connector |
| V-13 | Small compressed field section exceeding budget when decompressed | Blocked per published limit | Size under actual measurement |
| V-14 | Valid request via HTTP/2 then HTTP/1.1 | Target, credential, and body interpreted consistently | Filtered metadata on both sides |
| V-15 | Invalid header containing test credential or special chars | Does not echo or corrupt logs | Response, logs, and telemetry |
| V-16 | Request rejected before controller | Creates no orders or success events | Database and events before/after |

Framing and parser-discrepancy cases must run in an isolated environment using controlled test payloads. High-level client tools may auto-fix, merge, or refuse to emit malformed input; verify exactly what bytes were sent so a case that never reached the server is not mistaken for server-side blocking.

In HTTP/2, wire-casing tests must align with the scenario's objective. Do not infer from an API matching header names case-insensitively that HTTP/2 allows sending uppercase header names on the wire.

A single `4xx` response also does not prove the whole chain is safe. Determine which layer returned the error, which layers received the request, and whether leftover data or unintended effects occurred at the backend.

## 14. Errors, logging, and operations

A safe audit event may take the form:

```json
{
  "event": "request_rejected",
  "request_id": "server-example-092",
  "route_id": "orders.create",
  "layer": "gateway",
  "reason": "duplicate_sensitive_header",
  "header_name": "authorization",
  "policy_version": "header-policy-example-3"
}
```

There is no need to log `Authorization` to explain why the request was rejected. OWASP recommends omitting credentials such as access tokens from standard logs and controlling logged data; see [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

Operational requirements for the example system include:

- Count errors by layer, route, and reason code.
- Log header names in controlled form; never log secret values.
- Never dump full request headers when debug mode is enabled.
- APM or tracing collectors enforce the same data policy.
- Policy changes carry versions and owners.
- New discrepancies between gateway and backend after parser upgrades trigger re-verification.

When an application response cannot be built because the connector blocked the request, the system still needs appropriate operational evidence at that layer. Never loosen parsers merely so every error reaches controllers to return a uniform JSON body.

## 15. Conclusions to avoid

| Conclusion | What is missing in the requirement |
| --- | --- |
| "Header matches regex so it is trusted" | Authoritative source not established |
| "Gateway already authenticated so backend can read last value" | Two-layer semantic equivalence unproven |
| "Lowercase everything to normalize" | Values can be case-sensitive |
| "Just comma-join duplicate headers" | Each field has distinct semantics |
| "First `X-Forwarded-For` is the real IP" | Proxy chain and untrusted prefix unmodeled |
| "HTTPS is on so `Host` needs no checks" | Transport channel does not define app authority mapping |
| "Blocking in controller is enough" | Framing and parsers operate before controllers |
| "`Content-Type` is JSON so body is safe" | Schema, size, and data permissions unchecked |
| "16 KB limit is identical everywhere" | Measurement method, decompression, and field count unspecified |
| "Got 4xx so no side effects occurred" | Downstream layers and side effects unverified |

Good header validation keeps layers interpreting requests identically, controls data from each source accurately, and delivers measurable rejection behavior. Complete requirements bind header structure to security decisions, enforcement points, trust sources, and end-to-end evidence along the path to the application.
