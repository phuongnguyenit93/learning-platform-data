# Request Smuggling Defense

## 1. Request smuggling is a request-boundary bug

HTTP request smuggling arises when components in an HTTP chain disagree on how to determine request boundaries. A chunk of data that an upstream layer treats as a body can be interpreted by a downstream layer as another request or data belonging to the next request.

The core issue is not a keyword string inside a body, but discrepancies between parsers, protocol conversions, and connection state.

A typical system:

```text
Client → CDN → reverse proxy → gateway → application server
```

If one component checks permissions or routes based on interpretation A, while a downstream component executes based on interpretation B, security controls can be bypassed.

In security requirements design, the objective is:

> Every accepted message must have a single defined boundary, one consistent interpretation across hops, and no framing error may affect other requests.

### 1.1. Why connection reuse spreads the impact

To reduce connection overhead, proxies frequently reuse backend connections across multiple requests. Leftover data on a connection can affect other requests if parsers have lost synchronization.

Consequences can include:

- A request not passing through full edge controls.
- Requests routed unexpectedly.
- Responses bound to the wrong request.
- Data or caches impacted across user boundaries.
- Service disruption due to connections entering an inconsistent state.

The hop-desynchronization model and impact of reused backend connections are explained in [PortSwigger's research guide](https://portswigger.net/web-security/request-smuggling).

Not every 400 error or timeout is request smuggling. Evidence regarding interpretation or boundary state is needed, rather than concluding from a single isolated symptom.

### 1.2. Scope of the lesson

This lesson focuses on defense and requirement specification:

- HTTP/1.1 framing.
- Conflicting or ambiguous headers.
- HTTP/2 and boundaries when converting to HTTP/1.1.
- Incomplete request bodies.
- Connection pools and error handling.
- Verification using harmless data in controlled environments.

There is no need to build a new HTTP parser or rely on exploit payloads to specify clear defensive requirements.

## 2. Concepts that must be distinguished

### 2.1. Framing and business content

Framing defines where a message begins and ends. Only afterward does the application interpret JSON, forms, files, or business data.

A valid JSON body does not prove valid HTTP framing. Conversely, a properly framed request can still contain invalid JSON.

| Layer | Question |
|---|---|
| Transport | Which bytes are transmitted over the connection? |
| HTTP framing | Which bytes belong to headers/body of each request? |
| HTTP semantics | What do the method, target, and metadata mean? |
| Application | Are JSON, permissions, and business actions valid? |

Checking JSON in controllers is usually too late to resolve discrepancies between proxies and HTTP connectors.

### 2.2. Content-Length

`Content-Length` expresses length in octets, not character count of a string. Calculating Unicode characters and using that as a byte count can produce a value mismatching the bytes on the wire.

RFC 9110 also specifies handling duplicate values and requires not forwarding invalid `Content-Length`, with an exception described for identical decimal values. See [RFC 9110 §8.6](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.6).

If the application builds outbound requests, let a maintained HTTP client handle framing rather than manually concatenating start-lines, headers, and bodies into a byte stream.

### 2.3. Transfer-Encoding and Content-Encoding

`Transfer-Encoding` relates to how messages are transferred over one HTTP hop. `Content-Encoding` describes representation content encoding, such as data compression.

The two headers do not substitute for one another. Decompressing a business body does not mean framing was handled properly.

For HTTP/1.1, `chunked` is a framing mechanism. Rules on body length and precedence are defined in [RFC 9112 §6.3](https://www.rfc-editor.org/rfc/rfc9112.html#section-6.3).

A defensive requirement may choose a supported transfer-coding set narrower than what the protocol can express, provided that choice is explicit and suits required clients.

### 2.4. The TE header is not Transfer-Encoding

Similar-looking names do not share the same role. Do not use logic like "strip anything containing TE" as a security parser.

Handling rules must rely on exact field names, HTTP versions, and field semantics. Ambiguous string filtering can miss what needs blocking or break valid requests.

## 3. Threat model per hop

### 3.1. Inventory the actual processing chain

A diagram must specify:

| Hop | Inbound/outbound protocol | Parsing component | State of concern |
|---|---|---|---|
| Client → edge | HTTP/1.1 or HTTP/2 | Edge HTTP stack | Headers, framing, timeouts |
| Edge → gateway | Per actual config | Proxy and gateway | Rewrites, protocol translation |
| Gateway → origin | Potentially HTTP/1.1 | Application connector | Pool, body, and responses |
| Origin → downstream services | Internal HTTP client | Downstream client and server | Reconstructed requests |

Include CDNs, WAFs, or sidecars if they participate in parsing or rewriting requests. The label "just a proxy" does not eliminate a trust boundary.

### 3.2. Points where interpretations can diverge

Categories of discrepancies to evaluate:

- One layer accepts a header another considers invalid.
- One layer keeps one duplicate value while another keeps a different value.
- One layer decodes a body yet still forwards old metadata.
- One layer skips body based on method while another reads per framing.
- One layer returns an early error yet reuses a connection holding unprocessed data.
- An adapter serializes field values into HTTP/1.1 bytes improperly.
- An origin call path bypasses edge controls.

This list is a way to locate boundaries, not an exhaustive set of payloads.

### 3.3. HTTPS does not resolve parser disagreements

TLS protects data between two connection endpoints. Both ends can still interpret the same bytes two different ways after decryption.

Thus, HTTPS requirements and anti-request-smuggling requirements are distinct controls. Encrypting every hop does not make a lenient parser consistent with a downstream parser.

## 4. Choosing an explicit HTTP/1.1 handling policy

This section proposes a defensive policy for a hypothetical public API. Product decisions must be distinguished from everything RFCs permit.

### 4.1. Do not accept two conflicting framing mechanisms

Metadata-only example, not a complete exploit request:

```text
Content-Length: <a value>
Transfer-Encoding: chunked
```

RFC 9112 describes precedence and handling when both fields appear. That does not mean every system must accept that form. The policy of the hypothetical API in this lesson is rejecting at the first HTTP/1.1 boundary, never forwarding to business logic, and terminating the connection per error rules.

The rationale is reducing the number of interpretations to keep consistent across the chain. Never let the edge choose `Content-Length` while the origin chooses `Transfer-Encoding` or vice versa.

If the system must support another compatibility path, consistent parsing, message reconstruction, and connection management must be designed across the whole chain; never merely delete one header and keep all remaining bytes untouched.

### 4.2. Duplicate Content-Length

A conservative policy may reject:

- Multiple `Content-Length` fields.
- A single field containing a list of multiple values.
- Invalid values or values exceeding supported numeric bounds.

This is a hardening decision of the hypothetical product. Do not claim all identical duplicate values are always forbidden by RFC; RFC 9110 includes cases permitting rejection or collapsing to a single value.

If choosing to normalize identical duplicates instead of rejecting, ensure:

1. All values were read and validated.
2. No value was lost when converting headers into a map.
3. Downstream output has only one valid representation.
4. The body is processed strictly according to that representation.
5. No hop restores removed raw data.

A `getHeader` call returning one value may be insufficient to prove no duplicates exist.

### 4.3. Field syntax and whitespace

Policy must define handling for:

- Invalid field names.
- Whitespace in disallowed positions.
- Obsolete line folding outside contract.
- Control characters in names or values.
- Unsupported line endings.
- Lines that cannot be interpreted consistently.

For a public API with modern clients, strict syntax and rejecting out-of-contract forms can be chosen rather than trying to fix for compatibility.

There is no blanket rule that "stripping all whitespace" is safe. Whitespace can be valid data in other fields; an HTTP parser understanding positions and grammar is required.

### 4.4. Methods must not arbitrarily decide to skip bodies

A middleware layer may assume GET uses no body and ignore all bytes after headers. Another layer still reads them per framing.

Requirements must unify body handling per method and forbid reusing connections when declared bodies have not been safely consumed.

If the API does not support bodies on a method, reject per policy; never silently treat remaining data as the next request just because that method typically carries no content.

### 4.5. Do not use "repair" as default

A lenient proxy might receive malformed data, fix part of it, and forward. Risk arises if the repair fails to cover the full boundary or hides conflicting signals.

Design principle:

```text
Validate input per policy
    → build a defined request model
    → serialize cleanly for the next hop
```

Not:

```text
Forward raw bytes
    → strip a few suspicious fields
    → hope the next parser agrees
```

## 5. Reconstructing requests and metadata per hop

### 5.1. One parsed request, one serialization

If a proxy decodes chunked encoding or modifies the body, outbound metadata must be regenerated from actual content and transfer method.

For example:

- Fully buffered body: the HTTP stack can emit exact `Content-Length` matching transmitted bytes.
- Streaming body: the stack uses a supported framing mechanism and manages completion.
- HTTP version translation: the adapter creates valid structures for the target version.

Never retain an old `Content-Length` after altering body byte counts.

### 5.2. Do not forward hop-by-hop metadata as end-to-end data

Proxies must handle single-hop fields per protocol semantics. A field must not pass through verbatim just because it exists in a request header map.

In particular, `Connection` and related fields are not a name list clients may use to disable downstream security controls.

Systems should have dedicated policies for authentication and forwarding metadata: external clients must not spoof internal identity simply by setting a header with a gateway-like name.

### 5.3. Authority, Host, and routing

Target discrepancies can combine with framing mismatches. Establish one validated authority used consistently for routing, policy, and requests sent to origin.

Prevent:

- WAF inspecting one `Host` while the gateway uses another value.
- Protocol translation picking a wrong authority.
- Duplicate fields being handled under different rules per hop.
- Invalid requests being routed first and only rejected at another layer.

This control does not replace framing, yet prevents one request from having multiple target interpretations.

### 5.4. Trailers are not a place to alter permissions

If trailers are supported, define which fields are allowed and how they reach the application.

Never allow trailers to overwrite routing, authentication, or framing data already used to process the request. Content known only upon body completion must not silently reverse control decisions made earlier.

If the product has no need for trailers, a narrower contract with explicit rejection behavior can be applied.

## 6. HTTP/2 and translation to HTTP/1.1

### 6.1. Frames do not eliminate validation requirements

HTTP/2 represents requests via streams and frames rather than the same text stream form as HTTP/1.1. Even so, fields and content lengths still have validity rules.

RFC 9113 defines malformed messages and error handling, including cases where content-length mismatches content. See [RFC 9113 §8.1.1](https://www.rfc-editor.org/rfc/rfc9113.html#section-8.1.1).

Do not use "clients connect over HTTP/2" as sole proof the entire system has no protocol disagreements.

### 6.2. Downgrade boundaries

Example:

```text
HTTP/2 client → edge → HTTP/1.1 origin
```

The edge must translate the stream model into an HTTP/1.1 request. If unvalidated fields contain data unsuitable for target syntax, translation can produce a message with altered meaning.

Requirements must specify:

- Field names/values validated before serialization.
- Pseudo-headers valid per version and role.
- Authority determined consistently.
- Connection-specific metadata not mistranslated across versions.
- How body framing sent to backend is constructed.
- How failed streams that already sent partial data upstream are handled.

### 6.3. Content-length mismatch and late-detected errors

A length discrepancy may only be known when the stream ends. Thus, promising "all errors are detected before any byte reaches origin" is unrealistic for every streaming model.

Separate:

| Error type | When detectable | Result to guarantee |
|---|---|---|
| Header or pseudo-header error | Before forwarding body | Create no business request from invalid metadata |
| Length error on completion | After part or all of body | Never treat incomplete content as a valid request |
| Error during streaming | During transmission | Abort related processing path and never reuse broken state |
| Error on downstream HTTP/1.1 connection | Per connector state | Let no leftover bytes affect other requests |

RFC 9113 also notes incremental processors may have done partial work before identifying errors. Consequently, applications with irreversible actions need proper completion boundaries rather than committing just because the start of a body arrived.

### 6.4. Do not apply HTTP/1.1 connection-close rules to every HTTP/2 error

HTTP/2 has stream errors and connection errors. Handling must match error type and protocol stack, rather than always closing every stream or always keeping the whole connection.

Yet if a failed stream was forwarded onto an HTTP/1.1 connection whose remaining boundary cannot be trusted, the connector must destroy that upstream connection. Resetting the client-side stream does not clean bytes off a separate connection.

Requirements on field validity and connection-specific fields sit in [RFC 9113 §8.2](https://www.rfc-editor.org/rfc/rfc9113.html#section-8.2).

## 7. Connection pools are part of the security boundary

### 7.1. Returning an error is insufficient

A server can return 400 while still keeping a desynchronized connection in the pool. Subsequent requests can be affected even though the prior request was logged as rejected.

Both must be specified:

1. Invalid requests are not processed as valid.
2. Related connections or streams are not reused outside safe conditions.

For HTTP/1.1 with untrusted framing, actually closing the connection and evicting it from the pool is a vital control. Merely attaching a header or writing a log does not replace changing connector state.

### 7.2. States requiring pool eviction

A conservative policy may destroy HTTP/1.1 upstream connections when:

- Request or response framing errors occur.
- Body is truncated by EOF or timeout.
- Boundaries cannot be determined with certainty after errors.
- Client cancels request while body remains unconsumed safely.
- Connector detects leftover bytes outside valid states.
- Protocol switches to tunnel or upgrade while the pool still treats it as normal HTTP.

Not every client cancellation necessarily forces destroying every upstream connection. What is needed is completion state proven by the HTTP stack; when unproven, do not reuse speculatively.

### 7.3. Java illustration for reuse decisions

The Java 17+ example describes a conservative policy for upstream HTTP/1.1 connections. It is not an HTTP parser or connection pool implementation.

```java
public final class Http1ReusePolicy {
    public record ExchangeState(
            boolean requestFramingValid,
            boolean requestBodyComplete,
            boolean responseComplete,
            boolean parserError,
            boolean bodyTimeout,
            boolean protocolChanged,
            boolean unreadUnexpectedBytes
    ) {
    }

    private Http1ReusePolicy() {
    }

    public static boolean mayReuse(ExchangeState state) {
        if (state == null) {
            return false;
        }

        return state.requestFramingValid()
                && state.requestBodyComplete()
                && state.responseComplete()
                && !state.parserError()
                && !state.bodyTimeout()
                && !state.protocolChanged()
                && !state.unreadUnexpectedBytes();
    }
}
```

Flags must come from an authoritative connector, not request bodies or client-declared headers.

Returning false is only meaningful if the pool actually closes and stops handing out that connection. Never use this example to replace HTTP library state management with a few booleans in a controller.

### 7.4. Pipelining and multiplexing need separate contracts

A system may disable upstream HTTP/1.1 pipelining to reduce state to manage. This is an additional choice, not a substitute for a correct parser.

Similarly, avoid the slogan "turning off keep-alive fixes it". It can reduce certain cross-request impacts yet does not prove one request cannot be split or misinterpreted.

All connection optimizations must preserve the invariant: data and responses of one request must never be attributed to another request.

## 8. Incomplete bodies, limits, and side effects

### 8.1. Timeout is not a substitute delimiter

If a body is shorter than framed length and the connection stops sending, silence must not be treated as a valid end marker so the received portion is processed as the full request.

Deadlines and limits are needed to free resources while marking messages incomplete. Afterward, the connector handles the connection per protocol state.

### 8.2. Resource limits must accompany parsers

Limits typically needing definition:

- Start-line size.
- Total header size and count.
- Length of each field.
- Accepted body bytes.
- Size and resources allocated to trailers.
- Timeouts for receiving headers and bodies.
- Memory or buffer capacity.
- Concurrent requests or streams.

Differing limits across hops can cause one layer to keep transmitting after the next layer halted. Test error reporting, cancellation, and connection cleanup in those situations.

Do not raise timeouts or buffers indefinitely just to hide a parser compatibility issue.

### 8.3. Streaming has commit boundaries

If the application receives uploads as streams, it may write into a bounded temporary area while receiving data. Yet publishing files or creating side effects must rely on contract completion criteria.

For example:

```text
Receive stream into staging area
    → confirm HTTP body completed
    → perform required content checks
    → commit metadata and publish artifact
```

If a stream fails, temporary data must have a cleanup mechanism. An error response is insufficient if incomplete artifacts were already exposed to others.

### 8.4. Retries must not alter rejection decisions

Requests rejected for invalid framing must not be auto-repaired by a proxy and retried to another backend with a more lenient parser.

When retrying a valid operation due to network errors, a policy on body replay and side effects is needed. That is a separate requirement, never letting retry paths become validation-bypass paths.

## 9. Do not assign responsibility to the wrong layer

### 9.1. WAFs do not replace HTTP parsers

A WAF can detect suspicious patterns yet still relies on how requests are parsed at its position. If the backend interprets differently, WAF content inspection may not see the exact request the origin executes.

Requirements should place framing controls in HTTP stacks and proxy boundaries, combining WAFs as an appropriate additional layer.

### 9.2. Servlet filters often do not see all raw bytes

By the time a request reaches a Java application filter, the connector may have already:

- Parsed start-line and headers.
- Merged or removed certain values.
- Handled transfer coding.
- Created the body stream for the application.

Therefore, a filter checking `getHeader` is insufficient to prove no framing ambiguity existed at prior hops.

Do not attempt to re-read sockets or build custom parsers in controllers to compensate for a non-compliant connector. Configure or upgrade components at the right layer.

### 9.3. Authentication at edge still requires protection at services

If the origin trusts an identity attached by a gateway in headers, network boundaries and mechanisms preventing clients from spoofing that metadata are required.

Framing protection reduces the likelihood of uncontrolled requests appearing downstream, yet services still need proper authentication and authorization contracts. Do not let the whole system rely on guessing "every request the origin sees must have passed the edge".

## 10. Turning threat models into concrete requirements

### 10.1. Vague statement

> The system must block request smuggling.

This statement fails to specify which parsers, which protocols, which hops, and what outcomes pass.

### 10.2. Public framing requirement

> Public HTTP/1.1 ingress must reject requests carrying both `Content-Length` and `Transfer-Encoding` per product policy. Requests with duplicate or invalid `Content-Length` are handled per the same published policy. Headers are rejected before creating business requests; connections must not be reused when message boundaries are no longer trustworthy.

If the product chooses to normalize identical duplicates, replace the corresponding sentence with explicit algorithms and conditions rather than letting each hop pick randomly.

### 10.3. Protocol translation requirement

> All HTTP/2-to-HTTP/1.1 translations must use a maintained adapter that validates fields and pseudo-headers before serialization. The adapter emits one single valid framing for the body, never passing conflicting metadata or invalid characters verbatim into target syntax.

### 10.4. Late-detected error requirement

> When incomplete bodies or framing errors are detected during streaming, the system aborts related processing, never treats the body as complete, and never reuses the upstream HTTP/1.1 connection unless remaining boundaries are proven safe. Side effects are committed only at designed completion boundaries.

This requirement is more realistic than promising all body errors are known before any byte traverses the proxy.

### 10.5. Consistency requirement

> Supported combinations of edge, gateway, connector, and protocol versions must share a common verification suite. Changes to parsers, rewrites, buffering, or pooling require re-evaluating invariants on request count, target, body, and response binding.

### 10.6. Traceability template

```text
ID: HTTP-FRAME-01
Assets:
    request integrity, caller identity, and responses
Risk:
    hops interpret message boundaries differently
Scope:
    ingress, gateway, and origin connectors
Rules:
    one valid framing per request
    reject ambiguity per policy
    never reuse untrusted state
Enforcement points:
    HTTP parsers and protocol adapters
Evidence:
    metadata, body markers, and pool state across test hops
Owners:
    edge, platform, and application teams per boundary
```

## 11. Risk, control, and evidence matrix

| Risk | Control | Acceptance evidence |
|---|---|---|
| CL and TE prioritized differently | Reject combination per ingress policy | Zero corresponding business requests at origin |
| Duplicate CL chosen differently | Unified duplicate policy | No info lost before validation |
| Fields contain invalid data | Strict parser at boundary | Not serialized into new fields or requests |
| Body changes while metadata stays stale | Regenerate framing from actual data | Upstream receives exact body and single framing |
| H2 downgraded to H1 improperly | Adapter validation and serialization | Requests per stream never split or merged |
| Body truncated mid-stream | Incomplete handling and proper state abort | Never committed as complete body |
| Failed connection returns to pool | Actual eviction | Subsequent requests never use desynced state |
| Error returns 400 yet still processes | Block business logic and side effects | Zero out-of-policy operations triggered |
| Origin has bypass paths | Restrict inbound sources | Designed ingress boundaries cannot be skipped |
| Retry to lenient backend | Preserve rejection decision | Invalid requests never become accepted requests |

## 12. Designing safe verification

Scenarios in this section are criteria for implementing tests, not test results already run for a specific system.

### 12.1. Isolated environment and harmless data

Testing connection state can impact subsequent requests. Therefore, a controlled test environment, dedicated backend, and non-sensitive marker data are needed.

Never use connections or caches shared with real users to prove a synchronization issue. The goal is observing invariants without creating out-of-scope impact.

A test endpoint can be used to record:

- Test-system-issued Correlation ID.
- Count of received requests.
- Parsed method and target.
- Byte count or digest of body markers.
- Upstream connection ID within test log scope.
- Corresponding response markers.

No real credentials or user content are needed in test data.

### 12.2. Separate valid and invalid request groups

The valid group may include:

- Bodyless requests per contract.
- Requests with valid `Content-Length`.
- Valid chunked requests if supported.
- Multiple valid sequential requests.
- Valid HTTP/2 streams and supported translation paths.
- Completed streaming uploads.

The invalid or out-of-policy group includes:

- Conflicting framing metadata.
- Prohibited duplicate length values.
- Invalid or out-of-range length numbers.
- Out-of-contract field syntax.
- Body shorter than declared or incomplete chunked streams.
- HTTP/2 content-length mismatches.
- Fields unsuitable when translating to HTTP/1.1.
- Timeouts or cancellations mid-body.

Do not test only the blocked group. A policy rejecting all uploads reduces some risks yet fails functionality if the product requires valid uploads.

### 12.3. Observe at both ingress and origin

For early-detected header errors:

```text
Ingress: rejects with exact cause
Origin: zero business requests created
Pool: zero desynchronized connections handed out again
```

For late-detected body errors:

```text
Ingress/connector: marks incomplete or malformed
Origin: never commits content as complete request
Upstream: aborts or handles in safe state
Next request: never attributed failed request's body, target, or response
```

This distinction must be documented so a streaming architecture is not misjudged simply because the origin saw partial data before the error was known.

### 12.4. Test real connection reuse

If the test environment opens a new backend connection per request while production uses pooling, results may miss the state needing protection.

Verification suites should include:

- Valid request before a failed request.
- Valid request after a failed request.
- Multiple frontend connections traversing the test pool.
- Timeout and cancellation paths.
- Completed or incomplete responses per scenario.
- Confirming evicted connections are actually never reissued.

Passing condition: every valid request retains accurate target, body, and response, with zero unexpected requests spawned.

### 12.5. Do not conclude from a single timeout

Timeouts can stem from rate limits, network errors, buffering, or another defense mechanism. They neither prove smuggling nor prove system safety on their own.

Evidence must tie transmitted data to parse results and states across relevant hops. If only status codes or latencies exist, state the limits of the conclusion.

### 12.6. Tools may auto-fix requests

An HTTP client or test proxy may auto-compute `Content-Length`, switch protocols, or normalize fields before sending.

When verifying framing, know which bytes actually reach ingress. If the tool stripped the error case, results do not prove the server handled it properly.

This does not mean writing raw socket tools manually. Suitable tools in authorized environments can be used while preserving required wire evidence per data policy.

## 13. Operations and change management

### 13.1. Track causes instead of just generic error counts

Useful event categories:

- Framing conflict.
- Rejected duplicate length.
- Header syntax error.
- Incomplete body or timeout.
- Protocol conversion failure.
- Connection evicted from pool.
- Abnormal request/response counts between proxy and origin.

Logs should include correlation IDs and hop info without logging full raw bodies or credentials. Untrusted data also needs formatting resistant to log injection.

### 13.2. Keep configurations and versions traceable

Maintain visibility into the running combination:

- Edge/proxy products and versions.
- Application connectors.
- Per-hop protocols.
- Strict parsing configurations.
- Buffering, timeouts, and body limits.
- Pooling, pipelining, and retries.
- Rewrites and header forwarding.

A parser patch at one hop can shift behavior relative to remaining hops. Change management must cover the combination, not just "upgraded component A".

### 13.3. Changes requiring re-verification

- Adding CDNs, gateways, service meshes, or WAFs.
- Enabling HTTP/2 or changing upstream protocols.
- Changing chunking or buffering behavior.
- Adding streaming uploads.
- Swapping connectors or internal HTTP clients.
- Enabling pooling or raising reuse levels.
- Changing header, body, and timeout limits.
- Adding authority, path, or auth-metadata rewrites.

Not every UI tweak warrants a full framing re-evaluation. Verification scope should tie to changes able to affect message boundaries or network paths.

### 13.4. Incident handling

When desynchronization is suspected, preserve appropriate evidence and reduce reuse of corrupted state. Related features can be temporarily tuned within defined bounds, yet temporary mitigations do not replace fixing parsers or adapters.

Remediation conclusions must rely on re-verified invariants: not merely that timeouts stopped, but that requests, bodies, and responses are no longer mis-parsed across hops.

## 14. Mistakes to avoid

### 14.1. Blocking only one CL/TE pattern

Ambiguity can involve multiple states and translation steps. One signature does not prove parsers align.

### 14.2. Stripping a field and forwarding raw bytes

Without fully determining bodies and boundaries, editing metadata can create a different message downstream. Parse cleanly and re-serialize under a unified model.

### 14.3. Returning an error while still reusing

Error decisions must reach connection pools and adapters. An untrusted connection must never be retained just to save setup overhead.

### 14.4. Trusting client-side HTTP/2 is enough

Know the protocol to origin, translation logic, and validation. A protocol label at one hop does not describe the whole system.

### 14.5. Writing custom parsers in the application

Ad-hoc parsers via line splits or regex rarely capture full HTTP state machines. Use maintained components and fix at the right layer instead of creating another competing interpretation.

### 14.6. Making infeasible promises for streaming

Never promise all body errors are blocked before the first byte hits origin. Categorize detection timing, specify aborts, commit boundaries, and evict broken connections.

## 15. Key takeaways

Request smuggling defense protects unified message boundaries across HTTP hops. It requires strict parsers, explicit policies on ambiguous metadata, and accurate protocol translation.

A complete requirement also covers incomplete bodies, connection pools, timeouts, retries, and side effects. Error status codes are insufficient if corrupted requests or state continue being reused.

Acceptance evidence must show valid requests retain intended meaning, out-of-policy requests are handled cleanly, and errors never alter targets, bodies, or responses of other requests. These invariants turn a protocol risk into an implementable and testable security requirement.
