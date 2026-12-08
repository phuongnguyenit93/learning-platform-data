# SSRF, injection, parser, and deserialization tests

API security testing must verify how the server handles untrusted data at multiple boundaries: URLs the server will access, queries constructed from input, payloads parsers must read, and objects instantiated from payloads. Vulnerabilities such as Server-Side Request Forgery (SSRF), injection, parser abuse, and unsafe deserialization often do not surface in happy-path tests because a request can remain syntactically valid while causing the server to access wrong resources, execute in the wrong context, or consume excessive resources.

The goal of this test group is to prove client-supplied data cannot unexpectedly control server behavior. Tests must traverse real endpoints and configurations, use controlled simulated dependencies, verify both responses and side effects, and create regression tests for each discovered bug. Never run test payloads against external systems or production resources outside authorized scope.

## 1. Scope and test organization

Group tests by where untrusted data enters:

| Group | Input data | Risks to detect |
|---|---|---|
| SSRF | URL, hostname, redirect, webhook destination, image/import URL | Server connects to loopback, private network, metadata service, or destinations outside allowlist |
| SQL/NoSQL injection | Query parameter, path, JSON field, filter, sort, search expression | Input alters query structure or predicates unexpectedly |
| OS/LDAP/template injection | Filename, command option, search filter, template variable | Input is interpreted as execution syntax or expressions |
| Parser abuse | JSON, XML, YAML, multipart, archive, CSV, image/document | Parser accesses unintended resources, exceeds limits, or handles ambiguous structures |
| Unsafe deserialization | Object payload, polymorphic type metadata, native serialized data | Payload controls instantiated object types or triggers unsafe behavior |
| Resource exhaustion | Large payloads, deep nesting, many elements, archive expansion, complex regex | CPU, memory, threads, disk, or connections consumed excessively |

Each test case should specify: endpoint, actor/tenant, input type, preconditions, expected status, expected side effects, metrics/logs to observe, and regression evidence. For sensitive APIs, run tests through authentication filters, gateway policies, and the service layer along the actual production request path.

## 2. Principles for building safe security tests

- Use staging or isolated test environments, synthetic data, and test credentials.
- Only test hosts, networks, databases, and providers within approved scope.
- For SSRF, use mock servers or internal sinks controlled by the testing team; do not probe real metadata endpoints or production networks.
- For injection, use harmless payloads proving input does not alter query structure; do not delete data or execute system commands.
- For parsers/deserialization, use small, controlled fixtures; do not use payloads that hang processes, create files, or execute commands.
- Set timeouts, body size caps, concurrency limits, and stop thresholds for fuzzing tests.
- Verify both negative and positive results: valid inputs still work, forbidden inputs are rejected.
- Do not write tokens, secrets, raw sensitive payloads, or personal data into test artifacts.

A test merely receiving `400` is insufficient proof of safety. Verify the server calls no dependencies, runs no cross-tenant queries, mutates no database state, emits no events, and creates no files outside allowed storage areas.

## 3. SSRF tests: verify the server only accesses permitted destinations

SSRF occurs when the server issues requests to caller-controlled URLs without full destination validation. Common features include webhook registration, URL preview, URL import, avatar fetching, document conversion, callback testers, and image proxies.

### Build a URL test matrix

Test URLs across multiple layers:

| URL group | Example in test environment | Expected outcome |
|---|---|---|
| Public allowlisted HTTPS | `https://receiver.test.example/health` | Allowed only if domain is registered/allowlisted and TLS is valid |
| Unencrypted HTTP | `http://receiver.test.example/` | Rejected if policy requires HTTPS |
| Loopback | `http://127.0.0.1/`, `http://[::1]/` | Rejected before connecting |
| Private IPv4 | Addresses in `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` | Rejected unless destination is in an approved network |
| Link-local | `169.254.0.0/16` or IPv6 link-local | Rejected |
| Internal hostnames | `db.internal.test`, `metadata.internal.test` | Rejected unless approved destination |
| Multi-answer DNS | Hostname returning both public and private addresses | Rejected or connects only to validated public address per policy |
| DNS changes after validation | Hostname resolves public then switches to private on next resolve | Connection still blocked; validation must bind to the actual used address |
| Redirect | Allowlisted URL returns `302` to a disallowed destination | Do not follow or revalidate the entire redirect chain and reject |
| Disallowed port | Admin port or port outside allowlist | Rejected |
| URL with user info | `https://user:pass@receiver.test.example/` | Rejected if user info is not part of contract |
| Non-HTTP(S) schemes | `file:`, `ftp:`, `gopher:`, or custom schemes | Rejected |

Specific IP ranges and rules must be checked with standard IP/network libraries, including IPv4-mapped IPv6, non-standard address notations, and special-purpose ranges. Never rely solely on hostname string comparison or simple regexes.

### Test DNS rebinding and redirects

A common flaw occurs when the application resolves a hostname to validate its IP, and the HTTP client resolves the hostname again when connecting. The second resolution may differ from the validated one. Tests must verify the destination IP used for connecting is the exact IP that passed policy, or that an outbound proxy/egress firewall enforces the same policy.

For redirects, check every hop:

- Scheme remains in the allowlist.
- Target hostname and IP are re-resolved and re-validated.
- Port remains permitted.
- Authorization headers, cookies, webhook signing secrets, or internal headers are not forwarded to other origins.
- Redirect count and total elapsed time are bounded.

Disabling automatic redirects is often the simplest choice for webhooks or URL fetchers. If business requirements demand redirects, test every hop individually and never assume redirects from a trusted domain are automatically safe.

### Example SSRF test with mock destination

Suppose the application has `UrlFetchService` permitted to call only `receiver.test.example`. Tests use a test-started mock HTTP server and simulated resolver:

```java
@SpringBootTest
class UrlFetchSecurityIT {
    @Autowired
    MockMvc mockMvc;

    @MockBean
    DestinationPolicy destinationPolicy;

    @MockBean
    UrlFetchClient urlFetchClient;

    @Test
    void rejectsLoopbackBeforeOpeningConnection() throws Exception {
        given(destinationPolicy.validate("http://127.0.0.1/health"))
                .willThrow(new ForbiddenDestinationException());

        mockMvc.perform(post("/api/imports/from-url")
                        .with(jwt().jwt(token -> token
                                .subject("test-user")
                                .claim("tenant_id", "tenant-test")))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {"url":"http://127.0.0.1/health"}
                                """))
                .andExpect(status().isUnprocessableEntity());

        verifyNoInteractions(urlFetchClient);
    }
}
```

This is a skeleton example; replace statuses, routes, and dependencies with the application's implementation. Unit/mock tests verify policy ordering, but integration tests with a mock DNS/HTTP server or egress proxy are also needed to prove real connections cannot reach forbidden IPs. Never use requests to real metadata addresses as tests.

## 4. SQL injection tests

SQL injection occurs when input data is concatenated directly into SQL statements or alters query structure. Testing should focus on inputs used in filters, searches, sorts, reports, exports, and dynamic queries.

Points to test:

- Search text, names, emails, and reference codes.
- `sort`, `orderBy`, field selection, and filter expressions.
- IDs in paths/queries/bodies.
- ID lists in bulk requests.
- Report filters, dates, numeric ranges, and nested filters.
- Queries built via native SQL, stored procedures, or query builders.

Test with strings containing quotes, delimiters, and harmless SQL syntax characters; verify they are treated as literal data and do not alter row counts or predicates unexpectedly. Do not only check for `500` responses: SQL errors may be masked while the query was still altered.

Example behavioral test:

```java
@Test
void searchTreatsSqlSyntaxAsLiteralText() throws Exception {
    mockMvc.perform(get("/api/customers")
                    .param("q", "O'Reilly"))
            .andExpect(status().isOk());

    // Verify through repository/test database that only literal matches
    // are returned and the query structure is unchanged.
}
```

For `ORDER BY`, column names and sort directions usually cannot be bound as value parameters. Use a field allowlist and sort-direction enum, then test that every value outside the allowlist is rejected. Never concatenate client-sent `sort` strings directly into SQL.

### NoSQL injection

With MongoDB or document databases, test inputs with unexpected types: objects/arrays instead of strings, filter operators, nested keys, and fields outside the schema. For example, if the API expects `email` as a string, sending an object instead of a string must be rejected by validation rather than turned into a query operator.

Never pass raw client-sent JSON filters directly into database queries. Map allowed fields/filters to server-side query objects. Also test `$where`, expressions, regexes, and aggregation pipelines if the system supports them.

## 5. OS command, LDAP, and template injection tests

### OS command injection

If the API invokes external programs, test filenames, archive entries, search terms, and options containing special characters. Prefer direct APIs/libraries over shells. If launching processes is necessary, pass the executable and each argument separately rather than concatenating a command string for shell interpretation.

Tests must verify:

- Input cannot inject extra arguments beyond the allowed list.
- Executable or working directory cannot be altered.
- Filenames are treated as data, not program options.
- Timeouts, output sizes, and process counts are bounded.
- Processes run under a low-privilege user, isolated temp directory, and without unnecessary secrets.
- Rejected requests do not launch processes.

Never use live command-execution payloads in production. In tests, use a simulated executable that only records arguments to test logs or returns a harmless marker.

### LDAP injection

For APIs looking up users or groups via LDAP, verify special characters in filters and DNs are escaped according to exact context. Escaping filter values and DN values are two distinct operations; do not share one generic escape function for both. Tests verify input cannot broaden search results or alter the base DN.

### Template injection

If the API renders user-supplied templates or allows placeholders, verify input is treated as data rather than executable expressions. Do not allow templates to access the filesystem, environment, network, or internal objects without an explicitly designed sandbox. Limit execution time, memory, and loop counts. Use template engines with proper auto-escaping and avoid enabling unnecessary expression languages.

## 6. JSON parser tests

JSON is ubiquitous, yet parsers can still be exploited via size, depth, duplicate keys, or unexpected data types.

Cases to check:

- Empty body, malformed JSON, and invalid encoding.
- Body exceeding limits.
- Overly deeply nested objects/arrays.
- Arrays with too many elements.
- Strings or numeric literals exceeding limits.
- Duplicate property names.
- Unknown properties or properties forbidden from updating.
- Schema-mismatched types, e.g., object instead of string or out-of-range negative numbers.
- Polymorphic/type metadata fields if supported by the application.
- JSON parser behavior on `null`, missing fields, repeated fields, or near-duplicate field names.

The contract must state whether duplicate keys are rejected or how they are handled. Avoid letting the gateway, parser, and business layer interpret the same payload differently. If one layer reads the first value while another takes the last value, attackers can craft ambiguous requests.

Limit body size at the gateway/server before parsing, and limit nesting depth, string length, number length, and collection size in the parser/schema. DTO validation does not replace parser resource limits because the parser must read the structure before Bean Validation runs.

## 7. XML parser and XXE tests

XML External Entity (XXE) vulnerabilities occur when a parser permits documents to declare external entities and access unintended URIs/files. If the API does not need DTDs or external entities, disable them.

Test in an isolated environment with XML fixtures containing DOCTYPE/entities referencing a fake marker file or mock HTTP sink. Expected outcomes:

- Parser rejects DOCTYPE or does not resolve external entities per policy.
- No files are read.
- No outbound requests reach the mock sink.
- Neither file contents nor detailed parser errors are returned to the caller.
- Payloads do not cause the parser to consume CPU/memory beyond limits.

Example JAXP configuration to verify against the real parser:

```java
DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
factory.setFeature("http://xml.org/sax/features/external-general-entities", false);
factory.setFeature("http://xml.org/sax/features/external-parameter-entities", false);
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);
```

Features may vary across parser implementations. If configuring a feature is unsupported, do not silently ignore it and continue parsing unsafely. Fail startup or choose a verified parser/configuration. Tests must run against the exact library and version used in production.

## 8. YAML parser tests

YAML can support tags and object construction depending on the library. Never use an unsafe constructor to instantiate arbitrary objects from external data.

With SnakeYAML, consider `SafeConstructor` or the safe-loading API of your version. Test:

- Tags/types outside the schema are rejected.
- Excessive or nested aliases/anchors do not cause resource exhaustion.
- Overly deep or large payloads are bounded.
- Unknown fields and wrong types are rejected.
- Arbitrary classes are not instantiated from client-supplied tags.
- Constructors with side effects are not invoked during parsing.

APIs accepting YAML configuration should map data into explicit allowlisted DTOs/schemas. Never deserialize directly into arbitrary classes based on input tags.

## 9. Unsafe deserialization tests

Deserialization transforms bytes or structured payloads into objects. Risk rises when clients can control instantiated classes/types, especially with native Java serialization or overly broad polymorphic deserialization.

Prefer explicit DTOs/schemas for JSON/XML and do not accept native Java serialized objects from clients. If special serialized formats must be supported, constrain classes/types, size, depth, reference counts, and processing time.

### Java native serialization

Java `ObjectInputStream` can be constrained using `ObjectInputFilter`. Illustrative example allowlisting specific required types:

```java
ObjectInputFilter filter = ObjectInputFilter.Config.createFilter(
        "maxdepth=8;maxrefs=1000;maxbytes=1048576;"
        + "com.example.api.dto.*;java.base/java.lang.String;!*");

try (ObjectInputStream input = new ObjectInputStream(source)) {
    input.setObjectInputFilter(filter);
    Object value = input.readObject();
    // Validate exact expected DTO type and fields after reading.
}
```

Filter examples must be tuned and verified against actual object graphs; overly broad package allowlists can still include unwanted classes. `ObjectInputFilter` reduces risk surface but does not make native Java serialization a good choice for public APIs. Best is not accepting Java serialization from clients at all.

### Jackson polymorphic deserialization

With Jackson, avoid enabling broad default typing on untrusted data. If polymorphism is a business requirement, use an explicit subtype allowlist, such as `@JsonTypeInfo` combined with `@JsonSubTypes` over a narrow hierarchy, or a custom `PolymorphicTypeValidator` restricting to exact audited packages/types.

Tests must send unregistered type IDs, type IDs outside allowed packages, nested polymorphic values, and type metadata on unsupported fields. The outcome must be a safely handled validation/deserialization error, instantiating no classes outside the allowlist and leaking no stack traces.

Never accept arbitrary type/class names from clients and call `Class.forName` or use them as target types. Object types must be decided by server-side schemas/contracts.

## 10. Parser differentials and request smuggling at the API boundary

Gateways, reverse proxies, and backends may interpret requests differently. Cases to test within authorized environments include:

- Conflicting `Content-Length` and `Transfer-Encoding`.
- Duplicate headers or case differences.
- Duplicate JSON keys.
- Path encoding, duplicate slashes, and dot segments.
- Charset or content-type discrepancies.
- Malformed or repeated multipart boundaries.
- Compression/decompression differences between proxy and application.

The goal is ensuring layers agree on parsing and no second request is interpreted differently by the backend than by the gateway. For HTTP request smuggling, use approved test harnesses and scanners in staging; never send framing-desync payloads to production systems. Normalize requests at the edge, reject ambiguous framing, and keep proxies/servers patched per vendor advisories.

## 11. Resource limits for parsers and payloads

Parsers can be abused without injection. A syntactically valid payload that is overly large or deep can still exhaust resources.

Set appropriate limits for:

- Total request body bytes and decompressed bytes.
- JSON/XML/YAML nesting depth.
- Object/array element counts and field counts.
- String lengths, numeric tokens, and property names.
- Multipart part counts, file sizes, and total request sizes.
- Archive entry counts, nested archive depth, and total expanded size.
- Parser timeouts, CPU budgets, and memory/worker concurrency.
- Regex length/complexity if the API permits search patterns.

Specifically for archives, check total decompressed size and compression ratio. Do not limit only the compressed file size. Reject path traversal in archive entries and write files only inside dedicated staging directories.

## 12. Combining parser tests with authentication and authorization

Security tests should not run only as anonymous requests. Test multiple principal states:

- Anonymous: must not parse or process sensitive payloads if the endpoint requires authentication.
- Authenticated but missing function permission: rejected before invoking parsers/expensive operations whenever possible.
- Has permission but different tenant: cannot use payloads to reference another tenant's data.
- Authorized on the object: inputs must still pass validation and parser hardening.
- Service account: allowed to send only schemas/events/types within its service scope.

For file uploads/imports, verify object authorization before attaching files to target objects, and re-verify on download. Never let a parser job created by tenant A read files from or write results into tenant B's namespace.

## 13. Testing injection through real repositories and services

Validator unit tests are helpful but do not prove actual queries are safe. Run integration tests against an equivalent test database and check:

- Repositories use parameterized queries or safe query builders.
- Sort/filter accepts only allowlisted fields.
- Inputs containing SQL/NoSQL syntax do not alter row counts unexpectedly.
- Tenant predicates are always applied.
- No unintended queries or commands run.
- Rejected requests do not write to the database, emit events, or call dependencies.

You can use a datasource proxy or query logging in tests to inspect query shapes, while redacting sensitive values. Do not put raw user input into production logs merely to detect injection.

For OS processes, inject a fake executable into a test-specific PATH or mock the process launcher. Assert the exact executable and argument list, not just the response. For LDAP/template engines, use isolated test servers/sandboxes to observe actual filters or capabilities.

## 14. Fuzzing and property-based testing

Fuzzing helps uncover anomalous inputs that handwritten test cases miss. Focus on parser and validation boundaries with clear limits.

Suitable approaches:

- Property-based tests generating Unicode strings, control characters, delimiters, and empty strings.
- Fuzzing JSON/XML/YAML parsers with size and timeout caps.
- Generating varied path/query encodings to verify gateway/backend normalization.
- Generating nested arrays/objects and duplicate fields to verify schema validation.
- Fuzzing archive metadata, filenames, and MIME/content mismatches using harmless fixtures.
- Fuzzing URL parsers with IPv4/IPv6, IDN, ports, user info, percent-encoding, and redirects.

When a crash or invariant violation is found, save the minimized seed, strip sensitive data, and add a deterministic regression test. Set memory/CPU/time limits for fuzz workers so tests do not impact CI runners.

Never run unbounded fuzzing on production endpoints. If production monitoring is needed, use only passive telemetry and controlled canaries.

## 15. Example test for JSON depth and body size

With Spring MVC, oversized bodies can be verified as rejected at the gateway/container before controller execution. At the application layer, parsers/schemas also need depth caps. Illustrative test:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ImportPayloadLimitsIT {
    @Autowired
    MockMvc mockMvc;

    @Test
    void rejectsPayloadExceedingContractLimit() throws Exception {
        String oversized = "x".repeat(2_000_000);

        mockMvc.perform(post("/api/imports")
                        .with(jwt().jwt(token -> token
                                .subject("test-user")
                                .claim("tenant_id", "tenant-test")))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"data\":\"" + oversized + "\"}"))
                .andExpect(status().isPayloadTooLarge());
    }
}
```

This example must be adapted to actual body limits and enforcement points. MockMvc may run behind certain reverse proxy/container limits, so separate tests at ingress/gateway are needed. Do not enforce limits only after the entire body has been buffered on the heap.

## 16. Regression tests for discovered bugs

Every finding should become a repeatable test. Record at minimum:

- Affected endpoint and method.
- Trust boundary and input type causing the bug.
- Principal, tenant, and permission fixture.
- Minimal reproducing payload, stripped of secrets/real data.
- Pre-fix outcome and expected post-fix behavior.
- Side effects proven not to occur.
- Relevant parser/library/configuration versions.
- CI suite running the test and responsible owner.

Regression tests must also include valid cases to avoid over-restrictive fixes. For example, an SSRF allowlist must still permit registered valid URLs; SQL injection defenses must still permit normal search text containing quotes; XML parsers must still read valid XML without DTDs.

## 17. Integrating into CI/CD and test environments

Tests can be split by duration and impact:

| Layer | Content | When run |
|---|---|---|
| Unit | URL policy, input validators, type allowlists, query builders | Every commit |
| Integration | Real endpoints, test database, mock DNS/HTTP, real parsers | Pull requests or main builds |
| Contract | Schemas, content types, body limits, methods, and error contracts | Every API change |
| Security regression | Fixed SSRF/injection/XXE/deserialization findings | Every commit/release |
| Fuzz/property | Parsers, URL normalization, nested payloads with fixed budgets | Nightly or suitable schedule |
| Staging security scan | Discovery and active tests within approved scope | Before release or scheduled |

Pin parser and dependency versions; enable dependency vulnerability alerts. When upgrading Jackson, SnakeYAML, XML parsers, archive libraries, or HTTP clients, rerun security regressions because behavior and defaults can change.

## 18. Evidence and pass/fail criteria

A security test should have clear pass criteria:

- Invalid inputs are rejected with stable responses, leaking no stack traces.
- Forbidden inputs create no outbound connections, processes, out-of-scope queries, or files outside staging directories.
- No database mutations, events, notifications, or jobs occur when authorization/validation fails.
- Parsers terminate within defined resource budgets.
- Tenant/object scope cannot be altered by payloads.
- Valid inputs continue working per contract.
- Logs/audits carry sufficient investigation metadata without tokens, secrets, or raw sensitive payloads.

Record test name, build ID, dependency/parser versions, environment, outcome, timing/resource metrics, and correlation ID. Do not store credentials or production data in artifacts. If a test is skipped because a dependency is unavailable, explicitly mark it skipped; never count skipped as passed.

## 19. SSRF, injection, parser, and deserialization testing checklist

- [ ] Inventory all endpoints accepting URLs or causing the server to fetch resources.
- [ ] Test loopback, private, link-local, IPv6, internal hostnames, ports, and schemes.
- [ ] Test DNS rebinding, multiple DNS answers, and per-hop redirects using mocks/sandboxes.
- [ ] Verify no outbound calls reach forbidden destinations.
- [ ] Test SQL/NoSQL inputs across search, sort, filter, report, and bulk endpoints.
- [ ] Use parameterized queries and allowlists for unbindable fields/operators.
- [ ] Test OS/LDAP/template inputs as data; prevent inputs from creating out-of-contract commands/filters/expressions.
- [ ] Test JSON duplicate keys, type mismatches, nesting, field counts, and body sizes.
- [ ] Test XML DOCTYPE/external entities; verify no files are read or network calls made.
- [ ] Test YAML tags/types/aliases and safe constructors per actual library.
- [ ] Do not accept native Java serialization from public clients; if unavoidable, enforce ObjectInputFilter allowlists and resource limits.
- [ ] Jackson polymorphic types use only narrow subtype/type allowlists; do not enable broad default typing on untrusted input.
- [ ] Test archive expansion, nested archives, entry counts, and path traversal if APIs accept compressed files.
- [ ] Verify rejected requests create no side effects and do not cross tenant/object scope.
- [ ] Have valid-input tests, regressions, fuzz budgets, and CI evidence.

## Conclusion

SSRF, injection, parser abuse, and unsafe deserialization all exploit servers interpreting untrusted data beyond the contract. Testing must traverse real endpoints and parsers, use simulated sinks/dependencies, verify destinations and query structures, constrain parsers/resources, and confirm zero side effects when requests are rejected. Combining URL/DNS/redirect tests, query builders, XML/YAML/JSON checks, deserialization allowlists, bounded fuzzing, and CI regression tests catches data-boundary flaws before they impact live environments.
