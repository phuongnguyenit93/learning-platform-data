# Protocol fuzzing: testing protocol variants to detect parser discrepancies and injection risks

> **Chapter:** Fuzzing  
> **Lesson:** Protocol fuzzing  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — studying injection vulnerabilities when untrusted data is interpreted as queries, commands, or executable syntax; covering SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-aware defenses.

## Learning objectives

After this lesson, learners will be able to:

1. Explain **protocol fuzzing** and distinguish it from fuzzing a string-processing function, fuzzing business APIs, or load testing.
2. Build a **protocol model** covering transport framing, grammar, encoding, state machines, authentication, and inter-layer boundaries.
3. Construct valid, near-valid, and intentionally malformed corpora with explicit **size/depth/time bounds**.
4. Choose suitable mutation-based, generation-based, grammar-aware, stateful, coverage-guided, and differential fuzzing approaches.
5. Write **test oracles** for parse consistency, fail-closed behavior, zero cross-tenant access, zero data leaks, and zero unauthorized side effects.
6. Discover parser differentials across gateways, proxies, frameworks, services, and downstream interpreters without mounting real attacks.
7. Test HTTP/1.1–HTTP/2–HTTP/3, URL/form encoding, JSON, XML, multipart, WebSocket, gRPC/Protobuf, and GraphQL boundaries defensively.
8. Understand how a protocol-valid message can carry a dangerous **value** if the service feeds that value into SQL, shells, LDAP, XPath, templates, or HTML.
9. Build Python/Hypothesis harnesses, Go fuzz tests, and integration assertions in authorized environments.
10. Establish seed management, sanitizers, crash triage, minimization, coverage, CI, telemetry, and safe stopping criteria.

## 1. What is protocol fuzzing?

**Protocol fuzzing** is the technique of automatically generating or mutating messages, message sequences, or exchange states of a protocol to observe how a system handles normal, malformed, and boundary cases. The protocol may be:

- HTTP requests/responses, including paths, queries, headers, bodies, and framing.
- JSON/XML in REST, SOAP, and webhooks.
- WebSocket handshakes and data frames.
- gRPC/Protocol Buffers.
- A binary application protocol with headers, lengths, checksums, and payloads.
- A stateful protocol such as `HELLO → AUTH → ACTION → CLOSE`.
- Protocols between API gateways, services, queue consumers, and data stores.

The goal is not merely finding crashes. Tests can uncover:

- Parsers accepting out-of-contract data.
- Validators and consumers **interpreting two different representations**.
- Apps returning invalid responses.
- Abnormal resource consumption spikes.
- Errors causing the system to fall back to less secure handling.
- Authorization bypassed after decoder/state-machine desynchronization.
- Request-input data routed into an unintended query/execution language.

**Protocol fuzzing is a weakness-discovery technique**, not a replacement for injection-prevention controls at sinks.

## 2. Why does protocol fuzzing relate to Injection Prevention?

A service may follow this flow:

```text
Network bytes
    |
    v
Transport/parser -> JSON/XML/query/headers
    |
    v
Schema validator + normalization
    |
    v
Business authorization
    |
    v
SQL/NoSQL/LDAP/XPath/CLI/template/HTML sink
```

If one parser leaves a character escaped, while a downstream component decodes further and treats it as a delimiter or syntax, validation may have run on **a different representation** than the one reaching the sink.

Examples:

- Gateway sees a single path segment; downstream router interprets multiple segments.
- JSON validator treats a field as a string, yet the service passes a raw object into a NoSQL query.
- Multipart parser interprets a filename differently from the storage adapter.
- WebSocket reconnect allows message processing in an inconsistent state before auth finishes.
- An XML document is parsed with differing policies at ingest vs worker.
- Query text serializes safely into JSON yet later enters `innerHTML`.

**Fuzzing exposes discrepancies and fault paths**, whereas secure design relies on strict parsing, typed schemas, data/code separation, authorization, and output encoding.

## 3. A protocol is a contract, not just a bag of bytes

To make fuzzing valuable, document upfront:

| Component | Examples | What to verify |
|---|---|---|
| Transport | TCP, TLS, HTTP/2 streams | Framing, ordering, timeouts |
| Grammar | Request line, headers, JSON objects | Valid/invalid syntax |
| Encoding | UTF-8, percent, Base64, gzip | Single authoritative decode |
| Message schema | `userId`, `filter`, `action` | Types, unknown fields, limits |
| State machine | Unauthenticated → authenticated | Legal transitions |
| Identity | Tokens, certificates, sessions | Verification, expiry, binding |
| Authorization | Principal × action × resource | Deny unless Permit |
| Consumer | SQL, XML/XPath, CLI, templates | Values remain data |
| Response | HTTP status, JSON, frames | Complete, redacted, bounded |
| Observability | Trace/event IDs | Safe logs, bounded labels |

A byte sequence may be syntactically valid yet invalid for the current state. A message may be state-valid yet unauthorized. A message may cause zero crashes yet trigger a **cross-tenant read**.

Oracles must therefore verify both **meaning and consequences**.

## 4. Comparing forms of fuzzing

| Method | Test generation approach | Strengths | Limitations |
|---|---|---|---|
| Mutation-based | Flip bits/bytes/fields in seeds | Easy to start, finds parser bugs | Many meaningless samples |
| Generation-based | Generate from grammar/schema | Reaches deep processing branches | Grammars may be incomplete |
| Grammar-aware mutation | Mutate while preserving key structure | Effective for JSON/HTTP/Protobuf | Needs an accurate model |
| Stateful/model-based | Generate valid/invalid message sequences | Catches auth, reconnect, retry bugs | Complex harnesses |
| Coverage-guided | Prioritizes inputs opening new branches | Uncovers crashes/edge paths | Coverage does not measure all security |
| Differential | Feeds identical input to two parsers | Finds parser disagreements | Differing outputs are sometimes legitimate |
| Metamorphic | Mutates inputs with expected output relations | Checks invariants without full output oracles | Must define relations accurately |
| Property-based | Generates data to verify invariants | Maintainable regressions | Does not replace network stack fuzzing |

In practice, combine them: grammar-aware generators produce valid HTTP requests, stateful drivers execute multi-step flows, coverage-guided search uncovers rare parser states, and differential tests compare edge vs router interpretations.

## 5. A concrete threat model

Consider an API:

```text
POST /api/documents/search
Content-Type: application/json

{"tenant":"A","query":"report","sort":"created_newest"}
```

Low-trust inputs:

- HTTP wire encoding/framing.
- Header/query parameters.
- JSON body, including nested objects.
- Client-selected `sort`.
- Unverified tokens/sessions.
- Replayed webhook/queue messages.

Controls to test:

1. Header/body size caps.
2. Single parser contract across HTTP + JSON.
3. Strict JSON schema; `query` is a string, `sort` belongs to an enum.
4. `tenant` comes from the verified principal, **never trusted from body**.
5. SQL values are bound; dynamic `ORDER BY` uses a server-owned allowlist.
6. Query results scoped strictly to tenant.
7. Output uses JSON serializer, never raw HTML.
8. Fail closed on parser, authz, or query builder errors.
9. Bounded retries/requests.
10. Structured errors, zero raw SQL or stack traces.

A testcase only needs to deviate in one structural aspect to expose defects; customer data is unnecessary.

## 6. Test harness architecture

```mermaid
flowchart TD
  A[Seed corpus + protocol model] --> B[Generator / mutator]
  B --> C[Bounded sender or direct parser call]
  C --> D[Sandbox target: parser + service]
  D --> E[Response/status/frames]
  D --> F[Security event/DB query counter]
  D --> G[Resource metrics]
  E --> H[Oracles]
  F --> H
  G --> H
  H --> I{Invariant violated?}
  I -- No --> J[Keep coverage or next sample]
  I -- Yes --> K[Minimize + redact + reproduce]
  K --> L[Regression test / fix]
```

Separate the **input generator** from **effect instrumentation**. An HTTP 403 can return after the handler already enqueued a job. Asserting status alone is insufficient; verify DB/queue/file/tool side effects.

Run test targets on local loopback or isolated staging environments using synthetic data and zero production credentials.

## 7. Before fuzzing: scope and authorization

An unbreakable rule: run protocol fuzzing strictly against **targets you own or have explicit authorization to test**.

Safe configuration:

- Prefer direct parser tests or in-memory services.
- Sandbox/container/VM with dummy DB.
- Block egress by default, especially cloud metadata/internal networks.
- Execute no real transactions and send no emails/SMS to real people.
- Test data free of production PII/secrets.
- Cap sample counts, request rates, concurrency, file sizes, and duration.
- Disable auto-following redirects outside scope.
- Monitor CPU/RAM/disk and stop upon hitting budgets.
- Test TLS/cert policies separately; never disable verification in production code just to make fuzzing easier.
- Enforce fixture cleanup/reseeding and separate auditing.

**A public internet-facing endpoint is never implicitly authorized for protocol fuzzing simply because it is reachable.**

## 8. Finding the first parser and the last parser

A request crosses many layers:

```text
Client
   → CDN/WAF
   → load balancer/reverse proxy
   → application router
   → body parser
   → schema validator
   → database/CLI/template
```

Document:

- Which layer performs percent decoding?
- Which layer normalizes paths, Unicode, IDNA?
- Which layer resolves duplicate headers/query parameters?
- Which layer handles content compression, chunking, and body limits?
- Which parser distinguishes JSON numbers/strings/null?
- Do workers re-decode already-parsed data?
- Where does output encoding execute?

**Watch closely for "validate value A, consume value B".** A fuzz case accepted at the edge and rejected by the app is completely valid if specified by contract; test oracles must define expectations per layer.

## 9. Controlling validity levels

Divide the corpus into four groups:

1. **Valid:** conforms to wire grammar, schema, and policy.
2. **Syntactically valid yet semantically invalid:** valid JSON where `sort` falls outside the enum or resource belongs to the wrong tenant.
3. **Near-valid:** missing delimiter, mismatched length field, invalid UTF-8, duplicate headers.
4. **Malformed/adversarial:** unparseable structures or over-budget inputs.

Match ratios to your objective:

- Fuzzing parser robustness requires more near-valid/malformed cases.
- Fuzzing authorization needs enough valid messages to reach deep service logic.
- Fuzzing downstream injection needs "syntax-looking" values **inside valid messages**.
- Stateful fuzzing needs valid sequences to clear auth/handshakes before mutating sequences under control.

If 99% of samples fail at the first byte, business-logic coverage stays negligible.

## 10. Controlled seed corpus

A strong seed corpus should include:

- Minimal valid request.
- Complete request with optional fields.
- Valid Vietnamese UTF-8/emoji.
- Empty arrays/objects/strings per schema.
- Multipart with valid boundaries.
- A valid WebSocket handshake and JSON message.
- A valid Protobuf message.
- An XML document without DTD.
- A state sequence covering handshake/auth/action/close.
- A valid response to test client parsers.

Never copy real requests holding cookies/session tokens into corpora. If deriving from production samples, **sanitize, shrink, strip secrets, and verify zero PII remains**.

Seed metadata should record `format`, `version`, `expected_stage`, and `authorization_context`; avoid putting raw IPs/user IDs into testcase filenames.

## 11. Seed evolution and corpus diversity

Fuzzers can retain samples triggering new branches or violating invariants. Yet larger corpora do not automatically yield better coverage.

Factors:

- Protocol versions and supported features.
- Parser state transitions.
- Message field types.
- Boundary lengths.
- Multiple encodings.
- Error branches.
- Auth vs unauthenticated states.
- Valid vs malformed ratios.
- Worker/resource budgets.
- Past regression triggers.

Typically **deduplicate** by coverage/fingerprint and maintain a **minimal regression corpus** inside the suite's own repository (this lesson creates no new test files). Review all retained inputs for secrets.

## 12. Layer-specific mutation operators

Do not flip bytes randomly alone. Pick grammar-aware operators:

| Layer | Safe mutations inside sandbox |
|---|---|
| Byte | Truncate, duplicate, replace a few bytes |
| Charset | Invalid UTF-8, combining characters, BOM |
| Framing | Declared length mismatching actual bytes |
| Header | Case variants, duplicate fields, whitespace |
| Path/query | Percent escapes, plus/space, duplicate keys |
| JSON | Type swaps, nested arrays, unknown fields |
| XML | Namespaces, attributes, depth, malformed tags |
| Multipart | Boundary mismatches, filename metadata |
| State | Missing AUTH, out-of-order messages, retries |
| Response | Missing fields, truncated JSON, unexpected statuses |
| Compression | Compressed/uncompressed size mismatches |
| Authorization | Cross-tenant resource IDs, expired token fixtures |

Every operator needs **stopping conditions and bounds**. Never construct unbounded "zip bombs"; use tiny compressed fixtures, cap decoded bytes, and verify rejection.

## 13. High-value boundary values

For a field capped at `max_bytes=4096`, probe:

```text
0, 1, 4095, 4096, 4097 bytes
```

For max 100 items:

```text
0, 1, 99, 100, 101 items
```

For typed integer fields:

```text
minimum, minimum-1, maximum, maximum+1
```

For Unicode:

- Single code point occupying multiple UTF-8 bytes.
- NFC/NFD equivalents when protocol/identity policies apply.
- NUL/control characters in strings.
- U+2028/U+2029 in JSON/JS embedding when HTML sinks exist.
- Unpaired surrogates in formats permitting escape notation that downstream layers may reject.
- Byte order marks where formats allow or forbid them.

**Every limit needs explicit units**: wire bytes, decoded bytes, code points, JSON depth, records, CPU time, or network frames.

## 14. Fuzzing is not sending as many bytes as possible

Resource exhaustion slows down fuzzing without adding signal.

Example local CI budget:

- 300–2,000 generated cases depending on target.
- 4 KiB raw input per case for simple parsers.
- Max JSON depth 8.
- Max 100 records/frames per testcase.
- 100–500 ms timeout per iteration when appropriate for the target.
- Concurrency of 1–4 workers and memory caps.
- Egress disabled.
- Total CI runtime matching release requirements.

These figures are **illustrative parameters**, not universal standards. For complex parsers, measure limits against baseline fixtures. Crucially, you do not need to push 10 GiB of traffic to prove a 1 MiB input cap works.

## 15. Test oracles: crashes are not the only outcome

Include at least these oracles:

| Oracle | Invariant |
|---|---|
| Robustness | Malformed inputs do not crash processes outside policy |
| Strictness | Grammar/schema-invalid inputs reject without re-interpretation |
| Equivalence | Representations defined as equivalent yield identical results |
| Isolation | Zero out-of-scope principal/tenant data access or actions |
| Data/code separation | Inputs do not alter SQL/CLI/XPath/template query structures |
| Resource budgets | CPU/RAM/latency/outputs/requests stay within limits |
| Confidentiality | Errors/logs/responses leak no secrets |
| State validity | Illegal transitions trigger no privileged actions |
| Recovery | Failing testcases do not poison subsequent test state |

A bug can return a valid HTTP 200 yet execute an unauthorized action. Tests therefore inspect DB mock query counts, captured `argv`, policy evaluation outcomes, and response DTO fields.

## 16. Positive and negative tests must go together

A parser always returning `400` passes every negative test while breaking the application. Conversely, a parser always returning `200` passes positive tests while accepting invalid inputs.

Test pairs:

```text
Valid JSON, permitted user, valid resource -> expected success
Wrong JSON type -> 400/422, no sink
Valid JSON, wrong tenant -> 403/404, no unauthorized data
Malformed body -> 400, no side effect
Allowed special text -> preserved verbatim as data
Illegal state transition -> denied, no action
```

**Never equate security passes solely with "no crash" or "returns 4xx"**. Verify correctness on legitimate traffic too.

## 17. HTTP/1.1: message framing is a security boundary

HTTP/1.1 defines request lines, headers, bodies, and message-boundary rules. A proxy and upstream server disagreeing on **framing** can cause request desynchronization.

When fuzzing an authorized HTTP/1.1 stack:

- Start line and method grammar.
- Header field names/values and control characters.
- `Content-Length` value type/range/duplication.
- `Transfer-Encoding` combinations/unsupported codings.
- Connection close semantics.
- Oversized headers and bodies.
- Pipeline/keep-alive boundaries.
- Proxy normalization/rewriting.

**The test objective** is verifying ambiguous inputs are handled consistently or rejected—not constructing request-smuggling exploits against external systems.

## 18. CRLF and header parser differentials

CR/LF carry structural meaning in HTTP/1.x header lines. Safe header APIs must reject invalid control characters.

Safe tests:

- Field names containing characters outside token grammar.
- Header values containing CR/LF constructed via server APIs.
- Duplicated security-critical headers.
- Mixed-case header names.
- Excessive header counts/sizes.
- Header values with non-wire-grammar Unicode.
- Upstream response headers built by the app from filenames/user text.

Assertions:

- Zero **new headers spawned by input values**.
- Zero response splitting.
- User-defined headers cannot override trusted auth headers.
- Control chars logged with structured escaping.
- Responses carry zero raw exception messages.

When testing malformed raw HTTP bytes, use only local proxy/server fixtures, since many HTTP clients normalize or reject inputs before sending.

## 19. Content-Length and Transfer-Encoding: do not ignore ambiguity

In HTTP/1.1, framing semantics can diverge between hops when messages carry conflicting length metadata. Conceptual illustration:

```text
Front-end thinks body ends at offset X
Back-end thinks body ends at offset Y
                     |
                     v
          Two layers disagree on request boundary
```

A **defensive differential test** can:

1. Build a corpus of conflicting-framing messages inside an isolated test network.
2. Run real proxy and backend versions.
3. Observe per-hop parser outcomes via instrumentation.
4. Assert no trailing bytes are consumed as an unintended second request.
5. Reject ambiguity at the edge rather than forwarding non-standard forms.
6. Never test against production request queues or unowned hosts.

Concrete wire exploit strings are unnecessary to grasp the principle. Configurations must align with HTTP RFCs and real server/library behavior. **Never substitute a regex header rule for a verified HTTP parser.**

## 20. Proxy vs application: differential oracle

Build an internal harness:

```text
Generated raw request
       |
       +--> Parser A (gateway model)
       |
       +--> Parser B (application model)
       |
       v
Compare:
  normalized method/path/query/headers/body boundary
```

When A and B disagree:

- Both might legitimately follow different specs; document standards/implementations.
- If B accepts inputs A intended to deny yet the proxy forwarded, risk exists.
- If A authorizes access on a different path than B consumes, authorization mismatch exists.
- If B receives a different body than A saw, schema validation may not cover real data.
- If differences stem from harmless canonicalization, do not label as vulnerabilities without impact.

**Turn differential findings into security invariants**, such as "the same request must never resolve two different resource IDs between authz and handler".

## 21. HTTP/2: pseudo-headers and stream semantics

HTTP/2 uses binary frames, pseudo-headers, and stream multiplexing instead of HTTP/1.1 text lines.

Test:

- Required/allowed pseudo-headers and ordering per message type.
- Lowercase header names and HTTP/2 field validity.
- Forbidden connection-specific fields.
- Header list sizes and compressed headers (HPACK).
- Stream lifecycles: open/half-closed/closed/reset.
- Flow-control window bounds.
- Content-length consistency with DATA frames where applicable.
- Trailers and context.
- H2 → H1 proxy translation, especially framing/headers.
- GOAWAY/reset/error handling.

Never treat HTTP/2 pseudo-headers like raw HTTP/1 request lines and re-parse them manually. H2→H1 translation requires an explicit boundary contract and defensive regression tests after proxy upgrades.

## 22. HTTP/3 and QUIC: richer state does not alter authz

HTTP/3 uses QUIC and QPACK, differing from HTTP/2 in transport/header compression, yet must still preserve:

- Pseudo-header semantics.
- Stream resets and cancellation.
- Header compression state.
- Request framing and body limits.
- Connection migration/retransmission without duplicate business side effects.
- Consistent H3 → H2/H1 gateway translation.
- Anti-replay/idempotency for 0-RTT actions when supported.
- Authentication/authorization bound to each request/resource, not just connections.
- Bounded streams/CPU/memory.
- Structured errors and logging privacy.

QUIC/H3 fuzzing typically needs specialized harnesses/libraries and sandboxes; this lesson focuses on **testable invariants**, not crafting complex packets against live networks.

## 23. HTTP queries: percent encoding, `+`, and duplicate keys

In URL queries, discrepancies include:

- `%2F` becoming slash after percent decoding.
- `%25` becoming percent, risking aliases if decoded again.
- `+` treated as space in form-urlencoded contexts.
- Repeated keys like `role=user&role=admin` becoming first/last/array depending on parser.
- Invalid percent sequences or UTF-8 replacement.
- Distinct wire key names merging post-decode.
- Query ordering/caching/signature canonicalization.

Test oracles:

1. Parser enforces exact grammar.
2. No re-decoding after authorization.
3. Security-critical scalar keys reject duplicates or follow documented semantics.
4. Gateway/cache/app share the **exact same canonical interpretation**.
5. Encoded separators cannot turn into unintended path structures.
6. Logs never record raw URLs containing tokens.
7. Query `tenant` never acts as verified identity.

**URL component decoding differs from HTML entity decoding and JSON parsing**; never apply a blanket "decode everything" routine for security.

## 24. JSON protocol fuzzing: syntax, schema, and types

JSON defines standard syntax, yet business contracts define fields, types, and permissions.

A valid seed:

```json
{"documentId":"DOC-42","sort":"created_newest","limit":20}
```

High-value mutations:

- Missing `}`, missing commas, or unclosed strings.
- Duplicate object keys.
- `documentId` as number, null, array, or object.
- `limit` as negative, huge, fractional, or string.
- Nested objects deeper than policy.
- Very long arrays bounded inside the harness.
- Unicode combining marks and escaped control characters.
- Unknown properties.
- JSON strings containing SQL/XPath/template-like syntax.
- Trailing garbage after a JSON document.

Assertions:

1. Invalid grammar → reject, never fall back to `eval` or unsafe parsers.
2. Well-formed JSON failing schema → reject before DB/tool sinks.
3. Valid types on wrong-tenant resource → authz deny.
4. Valid special text preserved as values, never query structure.
5. Size/depth limits trigger before large allocations.
6. Error messages never reflect raw bodies or secrets.

**Parse success proves only valid JSON grammar, not authorization, field allowlists, or interpreter safety.**

## 25. Duplicate JSON keys and parser disagreements

JSON text with duplicate keys:

```json
{"role":"viewer","role":"admin"}
```

Some parsers keep the last value, some keep the first, and some reject when configured. If a gateway inspects the first key while the backend reads the last, a **semantic differential** arises.

Options:

- Security-sensitive request contracts reject duplicate names at the raw JSON decoding stage.
- Schema validators receiving post-decode objects **cannot see** duplicate keys already collapsed by the parser.
- Using `object_pairs_hook` (Python) or streaming parser event APIs lets you reject duplicates during decode.
- Enforce consistent policies across gateway/app and test for discrepancies.
- Never trust client-supplied `role`/`tenant` as verified identity even when parsers agree.

Fuzz tests should assert **exact** "reject duplicate" behavior if chosen by contract, rather than accepting random 200/400 mixes.

## 26. JSON numbers, Unicode, and canonicalization

Cases prone to mismatches:

- Numeric IDs with leading zeros represented as **strings**.
- Large integers exceeding JavaScript safe-integer precision.
- Exponents like `1e3` vs `1000` for numeric values.
- `-0` vs `0` for business identities.
- Non-finite values (outside standard JSON grammar).
- Escaped surrogate pairs and invalid lone surrogates per parser policy.
- Distinct Unicode NFC/NFD/casefold identities.
- Duplicate keys emerging post-Unicode-normalization if policy normalizes field names.

Test oracles:

- String IDs must never auto-coerce to numbers.
- Prices/amounts needing decimal precision require typed decimal contracts.
- Unicode normalization applies consistently before create/lookup/authz.
- Reject invalid encodings per protocol rather than silent replacement creating identity collisions.
- Never HTML-encode text prior to JSON parsing as a "security step".
- When outputting into HTML scripts, JSON encoding requires **HTML-script-safe escaping** matching the sink.

## 27. XML/SOAP: dedicated grammar and parser security

XML fuzzing should test:

- Malformed opening/closing tags.
- Namespace prefixes and default namespaces.
- Duplicate attributes/invalid values.
- Unicode/encoding declaration mismatches.
- Unsupported DTDs/DOCTYPEs.
- Entity-reference handling.
- Unbounded nesting or element counts.
- Unexpected text/node types.
- SOAP envelope/body namespace mismatches.
- XInclude/XSLT/external resolver capabilities if enabled in the pipeline.

Security invariants:

1. DTD/external entity access blocked when unneeded by policy.
2. Parsers enforce byte/depth/node/entity bounds.
3. Schema validation enforces explicit rules.
4. XPath queries use variables or typed traversal; never concatenate user text into expressions.
5. XML data never becomes template/HTML source.
6. SOAP authentication and operation actions properly verified.
7. XML parsers and XSLT engines have separate policies; never assume secure XML parsing implies secure XSLT.

**XXE, XPath injection, and XML resource exhaustion are three related yet distinct risks.**

## 28. LDAP and query protocols: typed data vs query expressions

An LDAP-backed app might read JSON inputs and build an LDAP filter. Fuzzing only the HTTP boundary fails if the app does:

```text
HTTP parsed username
       |
       v
String concatenation into LDAP filter
       |
       v
Directory query changes semantics
```

Tests:

- Strings containing `*`, `(`, `)`, `\`, and NUL when business-permitted.
- Missing/invalid username types.
- Unicode/charset transformations.
- Unknown search attribute names.
- Query result counts, exact IDs, and tenant/group scoping.
- LDAP filter construction via grammar-safe builder/escaping APIs.
- Fail-closed behavior on filter builder/directory service errors.

Never substitute JSON escaping for LDAP filter escaping. For dynamic search attributes, use a server-owned allowlist. **A successful LDAP query does not mean the caller may read every returned entry.**

## 29. Multipart/form-data: boundaries and filenames are two surfaces

A multipart request contains boundaries, part headers, and per-part bytes.

Useful mutations:

- Missing or header-mismatching boundaries.
- Truncated terminating delimiters.
- Malformed or repeated part headers.
- Duplicate security-relevant form fields.
- Parts missing `Content-Disposition` per contract.
- Part filenames containing quotes, slashes, backslashes, or Unicode.
- Parts exceeding byte limits.
- Declared MIME types mismatching actual content.
- Multiple files when the endpoint accepts one.
- Reordered parts if the app depends on order.

Assertions:

- Parsers never accept incomplete uploads as trusted files.
- Original filenames stay **metadata**, never deciding filesystem paths.
- Storage keys are server-generated, independent of raw filenames.
- Resource ID/tenant ownership validated and authorized.
- Self-declared MIME/extensions never treated as proof files are safe to execute.
- Oversized/unsupported parts rejected before expensive parsing.
- Temporary files cleaned up on parser errors.
- File contents never logged.

**Multipart framing fuzzing and file/path traversal testing should be paired across the real workflow**, not just testing parse success.

## 30. Content-Encoding and decompression budgets

HTTP requests may use server-supported compression per policy. Risk arises when validators measure **wire bytes** while downstream layers receive **far larger decoded bytes**.

Tests:

- Small valid compressed payloads.
- Corrupted compressed streams.
- Declared vs actual encoding mismatches.
- Tiny compressed bytes → decoded bytes exceeding policy (use small fixtures near threshold, never real zip bombs).
- Truncated streams.
- Unsupported encodings.
- Multiple encodings if permitted by contract, in defined order.
- Decoder timeouts/cancellation.

Assertions:

1. Cap **both compressed and decompressed bytes**.
2. Never auto-fall back to raw parsing on decompression failure.
3. Never let a compressed body produce an overly deep object graph.
4. Return HTTP 413/415/400 per convention.
5. Zero DB/tool/file side effects on decode failures.
6. Metrics record finite size classes/reason codes.

**Input limits are insufficient if expansion at the next layer goes unbounded.**

## 31. WebSocket: handshake and frame validation

WebSocket begins with an HTTP handshake and exchanges frames over stateful connections.

Fuzz in a sandbox:

- Handshakes missing/invalidating required headers.
- Unsupported subprotocols.
- Truncated frames or invalid lengths.
- Client/server masking rules.
- Fragmentation/continuation rules.
- Control-frame size/fragmentation constraints.
- Invalid UTF-8 in text messages.
- Binary vs text message confusion.
- Ping/pong/close sequences.
- Repeated reconnects and expired sessions.
- Oversized messages post-reassembly.

In particular, a valid JSON message may arrive **before authentication**. Stateful fuzzing must prove the server rejects privileged actions if handshake/session verification is incomplete.

**An established transport connection does not authorize the sender to issue every message type.**

## 32. Stateful WebSocket fuzzing

Model:

```text
DISCONNECTED
   |
   v
CONNECTED_UNAUTH
   | AUTH valid
   v
AUTHENTICATED
   | SUBSCRIBE authorized resource
   v
SUBSCRIBED
   | LOGOUT / EXPIRED
   v
RESTRICTED / CLOSED
```

Testcase sequence:

1. `ACTION` immediately after connect → reject.
2. Invalid `AUTH` → never transitions to AUTHENTICATED.
3. Valid `AUTH` → establishes scoped session.
4. `SUBSCRIBE` to another tenant's resource → deny.
5. `LOGOUT` then `ACTION` → reject.
6. Reconnect with stale token → enforce expiry policy.
7. Fragmented/truncated message → never executes partial actions.
8. Repeat same command → idempotent or reject duplicate per contract.
9. Concurrent messages → zero privilege state races.

Oracles must track **business impact**: no private channel subscriptions, DB writes, or tool calls when sequences are unauthorized.

## 33. gRPC/Protocol Buffers: typed framing does not guarantee safe inputs

gRPC typically layers HTTP/2 with Protobuf framing. Tests must check:

- Message length prefixes/truncation.
- Protobuf wire-type mismatches.
- Unknown fields and compatibility behavior.
- Missing fields/default values.
- Huge repeated fields.
- Nested messages/depth limits.
- Invalid enum values.
- Unary vs streaming calls.
- Deadlines/cancellation.
- Metadata headers/authentication.
- Compression and decoded-byte limits.

Security invariants:

- Missing/unknown fields never turn into privileged defaults.
- No authorization bypass via a new unpermitted gRPC method.
- Streaming consumers validate every message/sequence.
- Typed Protobuf values still require domain validation and resource authz.
- Client-controlled fields never turn into SQL identifiers/operators/CLI options.
- Retries never duplicate transactions unintendedly.

**Fuzzing Protobuf bytes and fuzzing typed message values are two separate layers**; use both when services face untrusted clients.

## 34. GraphQL: parsing, complexity, and authorization

GraphQL embeds its own grammar inside HTTP JSON. A request can be valid JSON yet invalid GraphQL syntax, or valid in both while triggering costly queries.

Fuzz:

- GraphQL document parse errors.
- Operation name/variables mismatches.
- Unknown fields/arguments.
- Nested selection depth/breadth.
- Alias repetition and fragments.
- Nullable/required variables.
- Int/Float/string coercion.
- Pagination limits.
- Field-level authorization.
- Batch/multi-operation behavior per server contract.

Do not assert only HTTP 200/400: GraphQL frequently returns `errors` inside bodies with varying HTTP statuses depending on implementation.

Crucial checks:

- Resolvers must bind DB values, never concatenating GraphQL variables into SQL.
- Query complexity/depth/cost limits.
- Authorization on every field/resource, not just root queries.
- Aliases and batching cannot multiply privileged actions outside policy.
- Errors never return secrets/stack traces.

## 35. Authentication tokens and session protocols

Fuzz cases can vary token headers or stateful sequences:

- Missing token.
- Malformed/truncated token.
- Unknown issuer/audience.
- Expired token fixture.
- Invalid signature (test keys).
- Valid token from tenant B used to access resource A.
- Cache/mTLS identity mismatch.
- Reusing old token after logout/reconnect.
- Rate-limit/auth service timeouts.

**Never put real secret credentials into corpora.** Use test-only keypairs/session fixtures.

Invariants:

1. No identity → no protected action.
2. Invalid signature → no protected action.
3. Indeterminate policy → fail closed.
4. Wrong resource scope → deny.
5. Auth failure never falls back to reading `userId` from body/query.
6. Timeouts never let middleware call downstream handlers.
7. Logs contain no raw bearer tokens.

## 36. Authorization oracle: outcomes must bind to resources

A parser can pass all tests while the service still suffers BOLA/IDOR.

Fixture:

```text
Tenant A owns DOC-A1
Tenant B owns DOC-B1

Principal A:
  GET DOC-A1 → allow
  GET DOC-B1 → deny
Principal B:
  GET DOC-B1 → allow
  GET DOC-A1 → deny
```

When fuzzing ID encoding, query duplication, URL path segments, or JSON variants, assert:

- Actions operate on the **authorized canonical document ID**.
- No path/tenant aliases resolve a different resource.
- Responses omit out-of-scope metadata.
- DB access/query scopes verified.
- Cache keys never mix tenants.
- Events/jobs never enqueue upon denial.
- Error mapping (403/404) matches policy without leaking existence.

**Never trust a `tenantId` body variable as an identity source.**

## 37. Stateful fuzzing: business workflows as protocols

Beyond WebSockets, HTTP workflows are stateful too:

```text
CREATE_DRAFT → SUBMIT → APPROVE → EXECUTE → CLOSE
```

Security questions:

- Can `EXECUTE` run before `APPROVE`?
- Can records be approved across tenants?
- Does retrying `EXECUTE` duplicate side effects?
- Can tokens be used prior to login completion?
- Can resource IDs change between validation and use?
- Can a closed draft be submitted?
- On backend timeouts, does the client learn the outcome is unknown?
- Can multiple connections share mutable session state?

Stateful fuzzers generate **action sequences**, not isolated messages. Oracles can model expected state and inspect DB/queues after each step.

## 38. State machines: specifying valid and invalid transitions

An internal application supports actions:

| State | Event | Expected |
|---|---|---|
| New | Submit valid | Submitted |
| New | Execute | Reject |
| Submitted | Approve by authorized actor | Approved |
| Submitted | Approve by untrusted actor | Reject |
| Approved | Execute once | Executed |
| Approved | Execute duplicate | Idempotent/no extra effect |
| Executed | Submit | Reject |
| Any | Invalid/oversized message | Reject, state unchanged |

In test harnesses, maintain an **independent state model** separate from the target implementation. Reading state straight from the API under test risks mirroring the target's own bugs.

## 39. Replay, retries, and idempotency

A protocol-valid request can still be dangerous if replayed after succeeding.

Fuzz:

- Sending the same idempotency key twice.
- Altering body while reusing key.
- Keeping body while switching principal/tenant.
- Retrying after simulated timeout.
- Retrying after commit yet before response.
- Parallel duplicate requests.
- Token expiry between retries.

Expected:

- Non-idempotent actions never execute twice.
- Idempotency keys scoped to principal/action/resource.
- Tenant A's operation outcome never served to tenant B.
- When commit status is unknown, provide status/reconciliation paths.
- Side effects spanning beyond SQL transactions protected via outbox/compensation.
- DoS budgets against replay storms.

**A fuzzer sending repeated requests does not mean services should blindly execute every retry.**

## 40. Races and message ordering

Some bugs appear only when:

- Two AUTH messages race.
- Logout and a privileged action run concurrently.
- Permission is revoked between authorization and execution.
- Multiple WebSocket messages write state simultaneously.
- Streaming requests cancel mid-worker-processing.
- Duplicate upload chunks arrive out of order.
- Gateway retries after upstream timeout.

How to test:

1. Bounded concurrency tests.
2. Instrument transaction IDs and stage barriers.
3. Never rely on wall-clock `sleep` as the sole oracle.
4. Assert DB state and committed side-effect counts.
5. Re-run across multiple seeds and preserve reproducibility.
6. Enforce per-resource locks/version checks where required by policy.
7. When exact outcomes cannot be proven, record `unknown` instead of assuming "blocked".

Race bugs are not automatically injection, yet they can cause **interpretation/authz to run on different state than sink execution**.

## 41. Differential fuzzing: designing clean comparisons

To compare two implementations A/B, normalize **what you actually intend to compare**:

```text
Input bytes
  ├── Parser A → result A
  └── Parser B → result B

Compare:
  accepted/rejected
  method
  canonical path segments
  query key/value mapping
  header boundary
  body bytes consumed
  error class
```

Never diff raw response text when A/B emit differing timestamps, ordering, or random request IDs. Capture **typed normalized observations**.

A mismatch could mean:

- Differing spec versions.
- Valid differing parser policies.
- Security-relevant bug.
- Instrumentation bug.
- Invalid input outside any shared contract.

**Escalate only when proving the disagreement crosses a security boundary**, e.g., the policy layer authorizes resource X while the sink acts on Y.

## 42. Metamorphic testing: verifying without knowing exact outputs

A **metamorphic relation** specifies how output should relate under an input transformation.

Valid examples when contract permits:

- Reordering JSON object properties leaves meaning unchanged.
- Converting characters into equivalent JSON escapes leaves data values unchanged.
- Changing percent-encoding hex case leaves decoded bytes unchanged.
- Changing header field-name casing in case-insensitive protocols leaves semantics unchanged.
- Changing XML namespace prefixes while preserving namespace URIs leaves selected nodes unchanged.
- Adding an unknown property **must reject** under strict schemas; no "unchanged outcome" relation applies there.
- Changing tenant ID **must alter authorization outcome** if the resource belongs elsewhere.

**Metamorphic tests hold strictly within equivalences defined by the protocol/business policy**; never force arbitrary inputs to "normalize" into equivalence.

## 43. Grammar-based generation vs unguided byte mutation

A JSON parser may need a grammar-aware generator to reach nested type bugs:

```text
valid UTF-8
  -> complete JSON document
  -> nested object schema
  -> authz scope
  -> query builder
```

Flipping raw bytes causes 99% of inputs to fail at UTF-8/JSON parsing without ever touching the query builder.

Strategy:

1. Generate valid messages per schema.
2. Mutate one property or type at a time.
3. Preserve authenticated test actor context.
4. Enforce size/resource budgets.
5. Capture code coverage/behavior.
6. Target mutations at boundary fields.
7. Verify error paths never fall back to overly broad behavior.
8. Retain both valid and invalid corpora for regressions.

This applies equally to HTTP/2 frames, Protobuf messages, and multipart parts.

## 44. Downstream interpreter safety: structural verification

Protocol fuzzers protect Injection Prevention when oracles measure sinks:

| Sink | Useful observations | Invariant |
|---|---|---|
| SQL | Query template ID, binds, DB row IDs | Input never alters SQL structure |
| NoSQL | Server-owned operator tree | Clients cannot control operators |
| Shell/CLI | Executable path + argv | No shell evaluation, bounded flags |
| LDAP/XPath | Fixed expression + bound variables | Text never becomes grammar |
| Template | Template source ID + context | Text never compiled as source |
| HTML/DOM | DOM tree/encoder state | Text never becomes active markup |
| URL fetch | Parsed origin/IP/redirect target | Egress reaches approved destinations only |
| HTTP headers | Structured header API output | Zero CRLF splitting |
| Log/CSV | Structured records/formula policy | Data alters neither log rows nor formulas |

Fuzzers should log **operation schemas**, never raw secrets. Use mocks/instrumented adapters to verify query templates remain constant across all accepted values.

## 45. Valid data can contain syntax from another language

Usernames or document titles can legitimately contain:

```text
O'Reilly
2 < 3
select from notes
{{ sample }}
a/b
C++
```

These can simply be **valid prose** under the business contract. Expected test behavior:

- SQL queries use bound parameters.
- XPath/LDAP use grammar-proper variable binding/escaping.
- Templates pass text as data without compiling.
- HTML uses text nodes/encoding.
- Filenames act as metadata, not arbitrary paths.
- JSON serializers preserve strings.
- CSV exports prevent values from acting as spreadsheet formulas per policy.

**Do not measure security by counting stripped "dangerous" characters.** True injection prevention keeps text in its data role.

## 46. Parser-failure fallbacks must fail closed

A dangerous anti-pattern:

```text
Strict parser rejects input
      |
      v
Compatibility fallback decodes differently
      |
      v
Unvalidated data enters sink
```

Intentionally trigger main-parser rejections and assert:

- Zero fallbacks to unsafe YAML/Pickle/`eval`.
- Zero SQL retries via string concatenation if binding fails.
- Zero dropped tenant predicates if query building fails.
- Failed HTML sanitizers never fall back to raw HTML rendering.
- Authz timeouts never default to Permit.
- Partial files with parse failures are never committed/uploaded.
- Tool calls never execute when policy engines are unavailable.
- HTTP statuses reflect errors per contract, while tests check **side effects too**.

## 47. Coverage-guided fuzzing: reading signals accurately

Coverage-guided fuzzers optimize for code paths/edges hit. Yet **high coverage does not automatically mean high security coverage**.

Examples:

- A 100-line error-parsing branch matters less than a single branch allowing cross-tenant reads.
- 100% line coverage can still miss duplicate-header semantics.
- Fuzzers may skip authz altogether if seeds send only anonymous requests.
- App-only coverage instrumentation misses proxy network parser stacks.
- Success paths might fail to check which actual resource was selected.

Track in parallel:

1. Component code/edge coverage.
2. Protocol-state coverage.
3. Schema field/type/boundary coverage.
4. Security-gate execution counts.
5. Exact resource/side-effect invariants.
6. Known-bug regression coverage.
7. Corpus stability and reproducibility.

## 48. Picking the right fuzz target level

Targets include:

- **Pure parser:** a function `ParseMessage([]byte)` — fast execution, easy coverage and sanitizers.
- **Codec pair:** serialize→parse round-trips.
- **Request pipeline:** HTTP router + schema + authz with mocks.
- **Proxy/backend pair:** differential parsing on local networks.
- **Stateful service:** multi-call sequences with fake databases.
- **Worker:** queue message decoders + job processors.
- **Response parser:** client SDKs handling malformed server replies.

Start with **pure parsers** to catch bugs fast, then run integration-level fuzzing for multi-layer security invariants. Do not run every fuzz engine against full production deployments on every commit.

## 49. Corpus minimization and reproducible seeds

When a bug is discovered:

1. Record seed/PRNG version/tool version.
2. Save redacted minimal input.
3. Pin parser/gateway/framework config versions.
4. Isolate repeatable testcases on local targets.
5. Strip extraneous fields/frames while keeping the invariant failing.
6. Distinguish non-deterministic concurrency from deterministic parser bugs.
7. Write a regression test with expected outcomes.
8. Fix code and verify the bug is gone.
9. Retain corpus in CI.
10. Keep session tokens/PII out of crash artifacts.

**A flaky crash on a production network is far weaker proof than a minimal, isolated, repeatable testcase.**

## 50. Building a tiny synthetic protocol for practice

To practice fuzzing safely, build an in-memory **toy protocol**:

```text
MSG <length-as-decimal>\n<payload-bytes>
```

Rules:

1. Mandatory prefix `MSG `.
2. Length in ASCII digits, no plus/minus signs.
3. Accepts single `0` or integers without leading zeros.
4. Header terminated by LF byte.
5. Payload matches declared byte length exactly.
6. Total payload does not exceed 256 bytes.
7. Zero trailing bytes after payload.
8. Header does not exceed 16 bytes.
9. Parser never interprets payload as SQL/HTML/queries.
10. One packet contains strictly **one frame**.

Example:

```text
MSG 5
hello
```

That is **5 payload bytes**. Accented UTF-8 strings take more bytes than displayed characters. This toy protocol **does not model HTTP framing**; it exists purely for practicing fuzzing without sending malformed network traffic.

## 51. Python: strict bounded-input parser

Self-contained implementation:

```python
class FrameError(ValueError):
    pass

MAX_PAYLOAD = 256
MAX_HEADER = 16

def parse_frame(raw: bytes) -> bytes:
    if not isinstance(raw, bytes):
        raise FrameError("Frame must be bytes")

    if len(raw) > MAX_HEADER + MAX_PAYLOAD:
        raise FrameError("Frame is too large")

    position = raw.find(b"\n")
    if position < 0 or position > MAX_HEADER:
        raise FrameError("Invalid frame header")

    header = raw[:position]
    if not header.startswith(b"MSG "):
        raise FrameError("Invalid prefix")

    digits = header[4:]
    if not digits or not digits.isdigit():
        raise FrameError("Invalid length field")

    # bytes.isdigit() on ASCII byte values here excludes
    # Unicode decimal digits; each byte must be 0x30..0x39.
    if len(digits) > 1 and digits.startswith(b"0"):
        raise FrameError("Non-canonical length")

    length = int(digits)
    if length > MAX_PAYLOAD:
        raise FrameError("Payload limit exceeded")

    payload = raw[position + 1:]
    if len(payload) != length:
        raise FrameError("Declared length mismatch")

    return payload

def encode_frame(payload: bytes) -> bytes:
    if not isinstance(payload, bytes):
        raise FrameError("Payload must be bytes")
    if len(payload) > MAX_PAYLOAD:
        raise FrameError("Payload limit exceeded")
    return b"MSG " + str(len(payload)).encode("ascii") + \
           b"\n" + payload
```

Characteristics:

- Rejects malformed framing rather than auto-fixing length fields.
- Never parses two frames in one call.
- Payload bytes may contain LF/NUL; treated as data since length sets the boundary.
- Enforces `MAX_PAYLOAD` to prevent large allocations.
- Never calls `decode` on payloads; a **subsequent layer** determines payload format.
- Zero file/network/DB side effects.
- Real stream transports require incremental reading and a dedicated state machine; this receives **one complete frame**.

## 52. Python pytest: unit tests for the frame parser

```python
import pytest

def test_valid_empty_and_text_payload():
    assert parse_frame(b"MSG 0\n") == b""
    assert parse_frame(b"MSG 5\nhello") == b"hello"

@pytest.mark.parametrize("raw", [
    b"",
    b"MSG 1",              # Missing LF
    b"MSG -1\nx",         # Negative length
    b"MSG 01\nx",         # Leading zero
    b"MSG 1\n",           # Missing byte
    b"MSG 1\nxy",         # Extra byte
    b"BAD 1\nx",          # Wrong prefix
    b"MSG 999\n" + b"a",  # Oversized declaration
    b"MSG one\nx",        # Non-numeric length
    b"MSG 1\nx\n"         # Trailing content
])
def test_invalid_frames_fail_closed(raw):
    with pytest.raises(FrameError):
        parse_frame(raw)

def test_unicode_length_is_bytes():
    payload = "đ".encode("utf-8")
    assert len(payload) > 1
    assert parse_frame(encode_frame(payload)) == payload
```

These tests verify **framing**, not JSON/SQL injection. Yet strict framing ensures downstream layers receive the **exact payload** validated upstream.

## 53. Hypothesis: property-based tests for the parser

Using `hypothesis` in Python:

```python
from hypothesis import given, settings, strategies as st

@settings(max_examples=300, deadline=None)
@given(st.binary(min_size=0, max_size=MAX_PAYLOAD))
def test_frame_round_trip(payload):
    frame = encode_frame(payload)

    assert parse_frame(frame) == payload
    assert encode_frame(parse_frame(frame)) == frame

@settings(max_examples=500, deadline=None)
@given(st.binary(min_size=0, max_size=512))
def test_arbitrary_frame_does_not_escape_error_contract(raw):
    try:
        payload = parse_frame(raw)
    except FrameError:
        return

    assert isinstance(payload, bytes)
    assert len(payload) <= MAX_PAYLOAD
```

Why both?

- Round-trip verifies encoder/decoder alignment on valid payloads.
- Random raw bytes check the parser never raises unhandled exceptions like `IndexError`/`OverflowError` within bounded sizes.
- Catching `except Exception` and ignoring it masks coding bugs and renders properties meaningless.
- `deadline=None` does not replace performance tests; enforce dedicated budgets.
- Hypothesis shrinks failing inputs into readable reproductions.
- Does not guarantee catching all race/binary parser bugs; add coverage/fault tests separately.

## 54. Metamorphic test with length mutation

Another property:

> If a valid frame declares length N, changing only the length to N+1 without adding payload bytes must be rejected.

Example:

```python
def test_length_disagreement_is_rejected():
    raw = encode_frame(b"abc")
    assert raw == b"MSG 3\nabc"

    invalid = raw.replace(b"MSG 3\n", b"MSG 4\n", 1)

    with pytest.raises(FrameError):
        parse_frame(invalid)
```

Similarly:

- Append one byte after payload → reject trailing garbage.
- Drop one payload byte → reject truncation.
- Alter prefix → reject.
- Add leading zero → reject per canonical grammar.
- Alter LF inside payload → remains data if length matches.
- Mutate any payload byte keeping length → parser still accepts if no payload-layer validation runs.

These relations form **oracles for framing semantics**. Do not impose "every byte mutation must reject"; valid binary payloads can hold arbitrary bytes.

## 55. JSON inside a toy frame: multi-layer parser

Suppose the frame's payload must be a UTF-8 JSON object:

```text
Wire bytes
    |
    v
parse_frame -> bytes payload
    |
    v
Strict UTF-8 decode
    |
    v
JSON parser with duplicate-key policy
    |
    v
Typed schema validator
    |
    v
Authorized action builder
```

Example decoder rejecting duplicate keys:

```python
import json

def reject_duplicate_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result

def parse_json_payload(frame: bytes):
    payload = parse_frame(frame)

    try:
        text = payload.decode("utf-8", errors="strict")
        obj = json.loads(
            text,
            object_pairs_hook=reject_duplicate_pairs
        )
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise FrameError("Invalid JSON payload") from exc
    except ValueError as exc:
        raise FrameError("Invalid JSON object keys") from exc

    if not isinstance(obj, dict):
        raise FrameError("JSON object required")

    if set(obj.keys()) != {"documentId", "query"}:
        raise FrameError("Unexpected JSON fields")

    if not isinstance(obj["documentId"], str):
        raise FrameError("Invalid documentId type")
    if not isinstance(obj["query"], str):
        raise FrameError("Invalid query type")

    return obj
```

Add real **domain validation** (ID pattern/length, query length, Unicode, authorization) before any DB/sink call. Python's JSON parser accepts non-finite constants by default even though they fall outside standard JSON; if strict RFC JSON is required, configure `parse_constant` to reject (next section).

**Schema validation runs after parsing, yet raw byte caps and strict UTF-8 checks must never be skipped.**

## 56. Python JSON strict non-finite numbers and nesting limits

In Python, `json.loads` accepts `NaN` and `Infinity` by default as extensions. To reject:

```python
def reject_constant(token):
    raise ValueError("Non-standard JSON number")

obj = json.loads(
    text,
    object_pairs_hook=reject_duplicate_pairs,
    parse_constant=reject_constant
)
```

Keep in mind:

- `parse_constant` covers NaN/Infinity/-Infinity extensions; it does not validate numeric ranges.
- Length/depth/node budgets remain required in parsers/downstream schemas (not just raw byte caps).
- `{"limit": 999999999}` is syntactically valid yet violates business range.
- A 64-bit number can exceed JavaScript safe-integer precision on clients.
- If signatures need canonical JSON, use **protocol-specific canonicalization**, not arbitrary key sorting.
- Never parse a JSON string value a second time into an object/SQL syntax unless explicitly required by the field contract.

## 57. Testing the JSON payload security gate with a side-effect spy

Oriented integration test:

```python
from unittest.mock import Mock
import pytest

def handle_frame(frame, repo, principal):
    obj = parse_json_payload(frame)

    # A real app would validate ID grammar, query length
    # and principal/resource authorization here.
    if principal is None or not principal.can_search:
        raise PermissionError("Not authorized")

    return repo.search(
        document_id=obj["documentId"],
        query_text=obj["query"],
        tenant_id=principal.tenant_id
    )

def test_invalid_frame_never_calls_repo():
    repo = Mock()
    principal = Mock(can_search=True, tenant_id="A")

    with pytest.raises(FrameError):
        handle_frame(b"MSG 4\nx", repo, principal)

    repo.search.assert_not_called()
```

**Important:** `handle_frame` is a skeleton testing execution order, **not a complete application security implementation**. Resource authorization must verify `documentId` belongs to the tenant and complies with search policies, not just `can_search`. Repositories must use parameterized queries/typed DSLs.

Add tests for:

- Valid frame + non-JSON payload → zero repo calls.
- Duplicate keys → zero repo calls.
- Wrong field types → zero repo calls.
- Unauthorized principal → zero repo calls.
- Wrong-tenant document ID → zero scoped results.
- Valid request with special text → query builder still uses binds.

## 58. Go fuzzing: target for a pure parser

Go supports fuzz testing in `testing`. When the project provides `ParseFrame` and `EncodeFrame`:

```go
package protocol

import (
    "bytes"
    "testing"
)

func FuzzParseFrame(f *testing.F) {
    f.Add([]byte("MSG 0\n"))
    f.Add([]byte("MSG 5\nhello"))
    f.Add([]byte("MSG 3\nab"))

    f.Fuzz(func(t *testing.T, raw []byte) {
        if len(raw) > 1024 {
            t.Skip()
        }

        payload, err := ParseFrame(raw)
        if err != nil {
            return
        }

        if len(payload) > 256 {
            t.Fatal("accepted oversized payload")
        }

        encoded := EncodeFrame(payload)
        roundTrip, err := ParseFrame(encoded)
        if err != nil {
            t.Fatalf("encoded frame rejected: %v", err)
        }

        if !bytes.Equal(payload, roundTrip) {
            t.Fatal("round-trip mismatch")
        }
    })
}
```

`ParseFrame`/`EncodeFrame` here are **functions supplied by the Go project**; this code is a fuzz-test skeleton to hook onto a real parser implementation. If `EncodeFrame` returns `([]byte, error)` in the real API, check the error accordingly.

Practices:

- Seed both valid and near-valid inputs.
- Assert invariants, not just panic detection.
- Enforce input caps.
- Keep PII out of crash corpora.
- Make zero production network/DB calls inside fuzz targets.
- Add integration tests beyond pure parsers.

## 59. JavaScript: decoder/encoder contracts and property tests

For a custom Node.js parser, use `node:test` and straightforward assertions:

```javascript
const test = require("node:test");
const assert = require("node:assert/strict");

function makeFrame(payload) {
  if (!Buffer.isBuffer(payload) || payload.length > 256) {
    throw new Error("Invalid payload");
  }

  const header = Buffer.from(
    "MSG " + payload.length + "\n",
    "ascii"
  );

  return Buffer.concat([header, payload]);
}

test("frame length is byte length", () => {
  const payload = Buffer.from("Tiếng Việt", "utf8");
  const frame = makeFrame(payload);

  assert.ok(frame.includes(Buffer.from("\n")));
  assert.ok(payload.length > "Tiếng Việt".length);
  assert.ok(frame.subarray(frame.indexOf(10) + 1)
    .equals(payload));
});

test("oversized payload rejected", () => {
  assert.throws(
    () => makeFrame(Buffer.alloc(257)),
    /Invalid payload/
  );
});
```

This unit-tests the encoder without fuzzing a decoder yet. To fuzz, pair a runtime-compatible property-based library or bounded corpus loop against your real parser.

Avoid letting test corpora make unauthorized network connections. JavaScript `String.length` counts UTF-16 code units, not bytes; for wire lengths use `Buffer.byteLength` or `Buffer.length`.

## 60. Stateful testing with a reference model

A stateful harness can operate like this:

```text
referenceState = UNAUTHENTICATED

for event in generatedSequence:
    expected = model.transition(referenceState, event)
    observed = sandboxService.send(event)

    assert observed.allowed == expected.allowed
    assert observed.resourceScope == expected.resourceScope
    assert sideEffects == expected.sideEffects

    referenceState = expected.nextState
```

Key invariants:

- Before valid AUTH: all protected actions rejected.
- After LOGOUT: session retains no permissions.
- Wrong tenant: zero resource access.
- After malformed frame: protocol state never flips to AUTHENTICATED.
- Duplicate EXECUTE: zero duplicate business outcomes.
- Retry post-timeout: zero unsafe replays.
- Out-of-order messages: rejected per contract with zero state mutation.

This is pseudocode, not a complete fuzzer; real implementations must use fake principals/DBs and deterministic clocks wherever possible.

## 61. Differential harness: normalize observations before comparing

Example observation object:

```json
{
  "parser": "gateway-vX",
  "accepted": true,
  "method": "POST",
  "routeId": "documents.search",
  "queryKeys": ["sort", "limit"],
  "bodyLength": 84,
  "authDecision": "not_evaluated"
}
```

On the backend:

```json
{
  "parser": "backend-vY",
  "accepted": true,
  "method": "POST",
  "routeId": "documents.search",
  "queryKeys": ["sort", "limit"],
  "bodyLength": 84,
  "authDecision": "permit"
}
```

Do not compare `authDecision` when the gateway hasn't run policy evaluation; compare **shared semantics** such as method, canonical route, query key interpretation, and body framing, then test authz at the corresponding layer.

If an early layer rejects, downstream layers may emit **no observation**, which is expected behavior. Harnesses must separate "not reached" from "reached and timed out".

## 62. Crash triage: minimize samples and find root causes

A fuzzer reporting "crash" lacks actionable detail. Workflow:

1. Verify the testcase runs on the exact artifact/build version.
2. Re-run isolated locally with the identical seed.
3. Check for PII/secrets in inputs; redact before sharing.
4. Classify: panic/crash, memory violation, timeout, mismatch, unauthorized side effect.
5. Minimize the input while preserving the failing invariant.
6. Inspect code paths and parser/state transitions.
7. Separate target OOM caused by harness settings from OOM on inputs that should be rejected.
8. Use ASan/UBSan or native tools where suitable; never assume they catch business authz bugs.
9. Add a small regression test.
10. Verify the fix introduces no fail-open fallback.

Document **reproducibility, security impact, and scope**. A process crash can be an availability risk, while an unauthorized data read is severe even without crashing.

## 63. Observability: structured events instead of raw request dumps

Internal event example:

```json
{
  "eventType": "protocol.fuzz.rejected",
  "testRunId": "run-local-42",
  "protocol": "toy-frame",
  "parserStage": "framing",
  "reasonCode": "DECLARED_LENGTH_MISMATCH",
  "inputBytesBucket": "0-256",
  "result": "rejected",
  "resourceAction": "none"
}
```

Use strictly server-owned/bounded values for metric labels: `protocol`, `stage`, `reasonCode`. Never use:

- Raw URLs/queries.
- User tokens/emails/IPs.
- User-supplied filenames.
- Raw SQL/LDAP/XPath expressions.
- Per-request IDs as metric time-series labels.
- Full header/body payloads.
- Raw exception messages.

When evidence is needed, store minimized corpora under access controls and retention policies; scan test corpora for secrets too. Raw malformed bytes can cause log forging unless properly serialized.

## 64. Distinguishing expected rejections from security bugs

A rejected testcase is not automatically a finding.

| Outcome | Interpretation |
|---|---|
| 400 on malformed JSON | Usually correct |
| 422 on wrong field type | Usually correct per schema policy |
| 403/404 on wrong tenant | Correct if zero side effects |
| 503 when PDP unavailable | Security-safe fail-closed, though an availability incident |
| 500 on parser crash | Likely a robustness bug |
| 200 returning another tenant's node | Security failure |
| 200 where DB query used raw input as SQL source | Injection risk even if nothing leaked yet |
| 204 while unauthorized job still enqueued | Security failure |
| 500 followed by retry under admin role | Fail-open recovery bug |
| High latency without 5xx | Resource exhaustion signal |

**The deciding factor is semantics and consequences**, not just response codes.

## 65. Do not turn fuzzing into a harmful attack against systems

Technical limits to enforce:

- Allowlist target hosts and loopback networks.
- Isolate test tenants/accounts/keys from production.
- Cap packets/requests, bytes, concurrency, and run duration.
- Forbid real external callbacks or file reads.
- Never place real API keys/cookies in seeds.
- Block egress and restrict DNS.
- Use dummy email/SMS/payment providers.
- Enforce CPU/memory/disk quotas.
- Bound log and crash artifact sizes.
- Clean up files/DB state safely.
- Monitor for resource exhaustion with auto-stop.
- Require explicit approval for wider scopes.

A validation bug test does not need millions of requests to be meaningful. **Testing for injection grants zero permission to run arbitrary attacks against out-of-scope targets.**

## 66. Case study: gateway and backend interpret URLs differently

### Context

An app exposes `/api/public/documents/{id}` and `/api/private/documents/{id}`. The gateway checks permissions on parsed URLs; after an upgrade, the backend router interprets percent encoding and dot segments differently.

### Safe fuzzing model

1. Build valid seed URLs for synthetic public/private resource IDs.
2. Mutate one factor at a time: percent encoding, separators, casing, dot segments.
3. Send strictly through local gateway/backend sandboxes.
4. Record the canonical route and resource ID at **each hop**.
5. Assert that if two hops disagree on the resource, the request rejects before protected sinks.
6. Verify the service **always authorizes the resolved resource**, not just raw URL prefixes.
7. Save minimized and redacted failing inputs in the regression corpus.

### What can be concluded

If the gateway maps a request to resource X while the backend selects Y, that is a **parser differential requiring review**. To conclude security impact, demonstrate the discrepancy bypasses an access-control boundary or alters the consumed resource. A benign policy mismatch is not automatically an exploit.

**Lesson:** Good fuzzing asks not merely whether two parsers differ, but **which object was authorized and which object actually reached the sink**.

## 67. Case study: duplicate JSON keys skew interpretation

A request body in the corpus:

```json
{"documentId":"DOC-A1","documentId":"DOC-B1","query":"report"}
```

A gateway might reject duplicate keys while a downstream JSON parser keeps the last value if the two layers lack a unified contract.

Tests must:

- Catch raw duplicate keys **before** decoders merge them into an object.
- Reject duplicate critical scalar fields per contract.
- Assert zero DB queries/file lookups when rejected.
- Verify non-duplicate bodies still succeed.
- Verify `documentId` remains authorized against the verified principal even when parsed.
- Never use user-supplied `tenant` as an identity source.
- Align parser/config versions across edge and backend.

**Duplicate-key policies differ from XPath/SQL query binding**, yet the two can compound: a parser accepts the wrong object and the query builder embeds raw fields as syntax.

## 68. Case study: WebSocket reconnect before authentication completes

A WebSocket service allows subscribing to document notifications. If the state machine treats an open connection as authenticated, sending `SUBSCRIBE` before `AUTH` can cause leaks.

Stateful fuzz sequences:

```text
CONNECT → SUBSCRIBE
CONNECT → AUTH invalid → SUBSCRIBE
CONNECT → AUTH valid A → SUBSCRIBE document B
CONNECT → AUTH valid A → LOGOUT → SUBSCRIBE
CONNECT → AUTH pending → SUBSCRIBE
CONNECT → AUTH valid A → RECONNECT stale token
```

Expected invariants:

- No verified identity → no protected subscription.
- Invalid/expired token → no protected subscription.
- Tenant A never receives tenant B's data.
- Authz timeout resolves to Indeterminate, never Permit.
- Logout/close revokes capabilities per policy.
- Zero background fan-out to unauthorized connections.
- Retries/duplicate subscribes never duplicate side effects.

**What is fuzzed here is valid or invalid state transitions**, without needing payloads containing special syntax.

## 69. Case study: multipart filename used as storage key

A file upload API parses multipart cleanly, yet downstream code uses `originalFilename` as the storage file path.

The defect sits at the **trust boundary from metadata to filesystem path**. Tests:

1. Valid multipart upload with a dummy text file succeeds.
2. Wrong/truncated boundaries reject and clean up temp files.
3. Filenames with slashes/backslashes/quotes/Unicode remain **strictly metadata**.
4. Server generates storage keys/IDs independently of filenames.
5. Zero files written outside the test storage namespace.
6. Uploads/downloads check tenant/resource permissions.
7. HTTP `Content-Disposition` uses structured header serialization.
8. Size/multipart part count/decoded-byte budgets enforced.

A parser accepting special characters in filenames is not necessarily a bug; **treating metadata as a privileged path name** is the flaw to eliminate.

## 70. Case study: GraphQL returns 200 on invalid data

A GraphQL handler can return HTTP 200 with body:

```json
{
  "data": null,
  "errors": [{"message":"Validation failed"}]
}
```

If fuzz oracles check only HTTP status, business failures slip by unnoticed. For GraphQL:

- Parse and classify `errors` vs `data`.
- Verify field-level authorization on every resolver.
- Cap query complexity/depth/aliases/batching.
- Verify valid variables stay **bound DB values**, never raw SQL/NoSQL structures.
- Never leak private fields in partial results.
- Redact exceptions and stack traces from error extensions.
- Track per-operation logical outcomes.

**Protocol-aware oracles must understand user-observed result layers**, not just HTTP transport status.

## 71. Exercise: hypothetical differential results table

| Corpus group | Cases | Gateway accept | Backend accept | Mismatches to inspect |
|---|---:|---:|---:|---:|
| Canonical paths | 100 | 100 | 100 | 0 |
| Percent variants | 100 | 90 | 85 | 5 |
| Duplicate query keys | 100 | 0 | 20 | 20 |
| Invalid UTF-8 | 100 | 0 | 0 | 0 |
| Oversized header | 100 | 0 | 0 | 0 |

Numbers in this table are **fabricated for illustration**, not test outputs from any real product.

Questions to answer:

1. Why do the 20 mismatches on duplicate query keys merit immediate review?
2. Did the backend actually receive requests rejected by the gateway, or were those two independent parser functions?
3. Do repeated keys affect actions/resources/tenants?
4. If one parser accepts and the other rejects due to differing policies, is that automatically a vulnerability?
5. Can you calculate "exploit likelihood" by dividing total mismatches by corpus size?

Guidance: **never** treat mismatch ratios as exploit probabilities. Investigation must verify **protocols, routing paths, permissions, and side effects**; mismatches are merely signals.

## 72. CI/CD: test depth by stage

A plan:

```text
Pull request
  -> deterministic regression tests
  -> quick bounded parser fuzz
  -> business/security invariants

Nightly in isolated staging
  -> longer coverage-guided runs
  -> stateful and differential protocol fuzzing
  -> minimization + triage

Release candidate
  -> proxy/router/codec version compatibility
  -> authn/authz and resource-scope regressions
  -> sign-off for protocol changes
```

Setup:

- Reproducible seeds, pinned compiler/runtime/parser versions.
- Zero production tokens/PII.
- Time/CPU/RAM/disk/request caps.
- Blocked egress and fake payment/email/storage providers.
- Never silently ignore failing tests.
- Retention/access policies on test results and crash artifacts.
- CI gates on confirmed invariants; separate category for infra flakiness.
- Re-run when upgrading frameworks/proxies/JSON/XML parsers.
- Retain previously failing regression cases.

## 73. Layered testing matrix

| Layer | Positive | Negative or boundary | Oracle |
|---|---|---|---|
| Framing | Canonical headers/body | Truncated, length mismatch | Exact bytes or reject |
| Encoding | Valid UTF-8 | Malformed bytes | Strict parse |
| URL | Canonical ID | Encoded separators/double-encode | Same authorized resource |
| HTTP headers | Valid tokens | CRLF, duplicate critical fields | No splitting/spoofing |
| JSON | Typed DTO | Duplicate keys, wrong types/depth | Strict schema, no sink |
| XML | Valid no-DTD document | DTD, malformed, over-depth | Zero external resolution |
| Multipart | Valid one-part upload | Boundary and filename variants | No arbitrary paths |
| WebSocket | AUTH then ACTION | ACTION before AUTH | Zero unauthorized effects |
| gRPC | Valid Protobuf | Unknown enum/invalid wire field | Controlled error |
| GraphQL | Scoped query | Deep aliases, field auth failure | Bounded cost/no leaks |
| Database | Bound values | Query builder failure | No raw-query fallback |
| Output | Encoded JSON/HTML | Special text/control values | Data remains data |
| Replay | Valid single operation | Duplicate/out of order | Zero duplicate side effects |
| Telemetry | Bounded error codes | Raw control/secret inputs | Zero log/metric injection |

**Not all valid testcases should be rejected.** The goal is an explicit contract for every variant.

## 74. Metrics for fuzz campaigns

Track separately:

- Protocol state transitions covered.
- Unique parser branches/edges.
- Valid cases reaching business paths.
- Security-gate decision coverage.
- Reproducible crashes and invariant violations.
- Quality of failing-case minimization.
- Time-to-reproduce/triage.
- Confirmed cross-tenant, wrong-resource, or wrong-sink side effects.
- False positives caused by harnesses/tooling.
- CPU/RAM/bytes and test runtime budgets.
- New regression cases added.
- Classified differential findings.

Never treat sent request counts, HTTP 500 counts, or mismatch counts as sole security quality metrics. A single wrong-resource read deserves higher priority than thousands of harmless rejections.

## 75. Common misconceptions

### "Fuzzing only finds crashes"

No. It uncovers parser mismatches, fail-open bugs, state bugs, authorization leaks, and DoS.

### "100% malformed inputs rejected means safe"

No. Positive tests, business-layer correctness, and authz oracles are still needed.

### "HTTP 200 cannot be injection"

False. A syntactically valid altered SQL/XPath expression can return 200 with out-of-scope data.

### "Protobuf/typed JSON eliminates injection"

False. Typed values can still be concatenated into SQL/LDAP/XPath/CLI/templates downstream.

### "Different parser output proves an exploit"

No. You must verify the discrepancy crosses a security boundary.

### "Edge WAF fuzzed means backend needs no checks"

No. Backends have their own domain policies, parsers, and sinks; workers may bypass the edge entirely.

### "Bigger corpora are always better"

No. Focus on coverage, oracles, bounds, and reproducibility.

### "Fuzz targets can use production API keys as seeds"

No. Use test keys/data, block egress, and control artifacts.

### "Normalized input needs no output encoding"

No. SQL/NoSQL/HTML/headers/CSV have distinct grammars.

### "HTTP timeout guarantees operation did not commit"

No. Test idempotency, reconciliation, and side effects explicitly.

## 76. Code review process

1. Identify protocol versions, transports, framing, codecs, and parser libraries.
2. List entrypoints: HTTP, WebSocket, gRPC, SOAP, queues, files.
3. Map dataflows from raw inputs to validators/authz/interpreters.
4. Define valid message schemas and state machines.
5. Document decode/canonicalization owners per layer.
6. Verify resource/tenant identities come from trusted principals.
7. Locate API sinks: SQL/NoSQL/LDAP/XPath/CLI/template/HTML/header.
8. Review valid/near-valid/malformed corpus distributions.
9. Review mutation operators and field boundaries.
10. Review oracles: exact resource IDs, query structures, zero side effects.
11. Review authn/authz coverage and missing/expired session cases.
12. Review multi-hop/differential comparison semantics.
13. Review size/depth/CPU/RAM/network quotas.
14. Review network egress, dummy dependencies, and cleanup.
15. Review logging/privacy/corpus retention.
16. Review crash triage/minimization.
17. Review test determinism, false positives, and infrastructure failures.
18. Review coverage across parser states and security guards.
19. Review CI nightly/PR budgets and release gating.
20. Review upgrade processes, ownership, and incident remediation.

## 77. Implementation checklist

- [ ] Fuzz only owned or explicitly authorized targets.
- [ ] Documented protocol grammar/framing/state semantics exist.
- [ ] Valid, near-valid, and invalid corpus seeds exist.
- [ ] Size/depth/time/CPU/memory/request limits enforced.
- [ ] Zero production credentials/PII stored in corpora.
- [ ] Both byte fuzzing and grammar-aware typed message fuzzing used where suitable.
- [ ] HTTP framing, header controls/duplicates, and URL encoding tested.
- [ ] JSON duplicate keys, numeric/UTF-8, and type confusion tests exist.
- [ ] XML DTD/XXE/XPath binding tested if pipelines use XML.
- [ ] Multipart boundary/filename/storage-key tests exist when uploads are supported.
- [ ] WebSocket/gRPC/GraphQL message/state/cost tests exist where used.
- [ ] Authn/authz always check actions and actual resources, not just session presence.
- [ ] Tenant/resource ID oracles verify exact accessed objects.
- [ ] Missing/invalid policies never open permissions.
- [ ] SQL/NoSQL/LDAP/XPath values separated from syntax.
- [ ] OS executables/argv never shell-concatenated from raw requests.
- [ ] Template inputs never become template source.
- [ ] Context-matched output encoding applied even when bodies parse cleanly.
- [ ] Zero cross-tenant data leaks/side effects after 4xx/5xx.
- [ ] Assertions cover retries/idempotency/cancellation.
- [ ] Differential tests compare typed normalized interpretations.
- [ ] Metamorphic relations follow contracts.
- [ ] Parser errors never fall back unsafely.
- [ ] Network egress and real external side effects blocked.
- [ ] Artifacts include redaction, retention, and reproducible seeds.
- [ ] Crash/invariant failures minimized and kept as regression tests.
- [ ] PR smoke fuzzing and deeper isolated CI runs configured.
- [ ] Regressions re-run on proxy/parser/framework upgrades.
- [ ] Metrics/log labels bounded, free of raw inputs/secrets.
- [ ] Findings distinguish mismatches, potential bugs, and confirmed impact.

## 78. Mapping to injection classes

| Class | High-value fuzzing targets | Defenses to verify |
|---|---|---|
| SQL injection | Typed JSON strings, query keys, URL parameters | Prepared statements, identifier allowlists |
| NoSQL injection | Nested JSON/operator-shaped objects | Typed DSLs, server-owned operator keys |
| OS command/argument | Filenames, flags, CLI operand types | Fixed executables/argv, operand policies |
| LDAP/XPath injection | Special-value strings inside valid protocols | Grammar-appropriate query binding/escaping |
| SSTI/template | Input text traversing multiple parsers | Trusted template sources, data binding |
| XSS/HTML | Text flowing from JSON/XML into DOM | Contextual output encoding, safe DOM APIs |
| SSRF/URL injection | URL/IDNA/redirect/proxy differences | Origin/IP/redirect policies, egress |
| CRLF/header injection | Framing/header control chars | Structured header APIs and parsers |
| CSV formula injection | Export values | Spreadsheet formula-safe policies |
| XXE/deserialization | XML DTDs/deeply nested messages | Strict parsers/resource limits |
| Regex ReDoS | Validator grammars and boundary lengths | Safe regexes/engines, bounded inputs |
| Prompt injection | Tool-call messages and untrusted content | Tool authorization, instruction/data separation |
| BOLA/IDOR | Resource ID aliases, wrong tenants, replays | Per-resource authorization |
| Resource DoS | Compression/framing/state exhaustion | Quotas, backpressure, deadlines |

## 79. Summary

**Protocol fuzzing** systematically tests how applications receive, decode, and consume messages across multiple representations and states. It is especially effective when requests traverse **multiple parsers**, or when parsed fields enter downstream interpreters.

Six principles:

1. **Understand the protocol before fuzzing:** framing, grammar, encoding, state, authentication, and consumers.
2. **Combine valid and invalid cases:** sending only garbage keeps fuzzers away from business/security boundaries.
3. **Test the right invariants:** resource IDs, authorization, side effects, query structure, budgets, and privacy—not status codes alone.
4. **Pick suitable techniques:** grammar/stateful/differential/metamorphic/property-based/coverage-guided based on risk.
5. **Keep data out of syntax:** parameterize, use typed query DSLs, safe DOM, structured headers, fixed `argv`, and context-aware encoding.
6. **Run in bounded sandboxes and retain regressions:** reproducible seeds, minimal fixtures, egress controls, bounded resources, and CI gates.

```text
Protocol contract → bounded corpus → generator/mutator
    → isolated parser/service → structural and security oracles
    → minimize → fix → regression tests
```

The objective of protocol fuzzing is not to fire as many error-inducing requests as possible, but to **prove untrusted data and states cannot cause the system to misread message boundaries, access wrong resources, bypass permissions, or turn data into unintended commands and syntax**.
