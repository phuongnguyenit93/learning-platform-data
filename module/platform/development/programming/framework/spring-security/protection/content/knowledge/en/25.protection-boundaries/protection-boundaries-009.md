# Data Parsers, Deserialization, and Third-Party Dependencies

## Learning Objectives

In the **SPRING_SECURITY_HTTP_PROTECTION** module, Spring Security provides HTTP and browser protections such as CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection. However, a request can pass authentication, CSRF, and the firewall and still cause incidents when the application **parses JSON, XML, YAML, or multipart payloads**, converts data into Java objects, or invokes a vulnerable library.

This lesson belongs to the **Protection Boundaries** chapter. Its goal is to distinguish clearly what belongs to Spring Security from what belongs to parsers/serializers and libraries, as well as how to test the intersections between these layers. Upon completion, you will be able to:

- Diagram the chain of trust boundaries from client, proxy, HTTP firewall, Spring Security, and parsers to business logic.
- Distinguish **access control** from **structural, size, and semantic data controls**.
- Recognize unsafe deserialization, XML external entities (XXE), dangerous YAML tags, JSON polymorphism, mass assignment, and parser differentials.
- Design endpoints using DTOs, Bean Validation, memory limits, and explicit format selection.
- Manage direct and transitive dependencies, track security patches, and write appropriate negative test suites.

Examples primarily use **Spring Boot 3.x, Spring Security 6.x, Spring MVC/Servlet, and Jackson 2.15+**. The end of the lesson highlights the corresponding patterns and differences when using **Spring WebFlux/Reactive**.

## 1. Trust Boundaries Running Across a Request

Consider an endpoint `POST /api/documents` that lets members create documents in a workspace. Clients send JSON, possibly carrying session cookies, bearer tokens, and CSRF tokens depending on the authentication model.

```mermaid
flowchart TD
    A[Browser, mobile app, or API client] --> B[Reverse proxy / load balancer]
    B --> C[HTTP container and HTTP firewall]
    C --> D[Spring Security filters: authentication, CSRF, authorization]
    D --> E[Spring MVC / WebFlux: routing and message converters]
    E --> F[JSON, XML, YAML, multipart parser]
    F --> G[DTO + validation + data limits]
    G --> H[Object-level authorization and business logic]
    H --> I[Database / file / internal network / libraries]
```

Each layer answers its own security question:

| Layer | Question to Answer | Scope Limitations |
| --- | --- | --- |
| Proxy and HTTP server | Is the request valid in framing, size, path, and TLS? | Does not understand business object permissions |
| HTTP firewall | Do method, URL path, and request match anomalous patterns to block? | Does not parse JSON/XML inside the body |
| Spring Security | Is the client authenticated, are CSRF/CORS satisfied, and is the endpoint authorized? | Does not guarantee objects are deserialized safely |
| Parser / message converter | What format is the body, is syntax valid, and is it within resource caps? | Valid JSON can still contain unauthorized requests |
| DTO and Bean Validation | Are required fields, ID formats, lengths, and collection sizes valid? | Does not replace workspace/resource authorization checks |
| Business layer | Is the current user allowed to act on this specific resource? | Cannot fix parser/library bugs located in earlier layers |
| Third-party dependencies | Are parser, codec, upload, template, and DB driver versions updated and used safely? | BOMs/SBOMs cannot stop exploitation if configuration or usage is unsafe |

For instance, account `alice` is authorized to call the document creation endpoint yet is only a member of `workspace-a`. A request containing `"workspaceId": "workspace-b"` can be **completely valid JSON**, pass the HTTP firewall, and authenticate cleanly. The application must still reject it at the object-level authorization layer.

Conversely, a deeply nested JSON request can exhaust CPU or memory right inside the parser **before the controller ever checks workspace permissions**. That requires both payload limits at the proxy/codec and structural limits in the parser.

## 2. Classifying Risks by Input Type

| Input or Scenario | Typical Risk | Control Strategy |
| --- | --- | --- |
| Deeply nested JSON or huge strings | Resource exhaustion, high memory/CPU during parsing | Cap HTTP body size, max nesting depth, max string length, timeouts |
| JSON with extra fields like `role`/`isAdmin` | Mass assignment, mutating disallowed properties | Use DTOs containing only permitted fields; explicit mapping |
| JSON with duplicate keys | Two components interpret data differently; values overwritten | Enable duplicate detection when protocols require uniqueness |
| Polymorphic JSON accepting client class names | Unexpected object instantiation, gadget chains, dangerous behavior | Avoid deserializing arbitrary class names; use fixed type allowlists |
| XML with DTDs / external entities | XXE, local file reads, internal network access, entity expansion | Disable DTDs and external entities; block external access |
| YAML with custom tags or unbounded aliases | Unintended class instantiation, alias expansion | Safe loader, cap aliases/size/depth, or reject untrusted internet YAML |
| Java native serialized objects | Deserialization gadgets, unexpected execution paths | Never read Java serialization streams from clients; filters are secondary only |
| Uploaded files / archives | Zip bombs, path traversal, spoofed MIME content | Cap file/expanded sizes, normalize and contain paths, process in isolation |
| User-supplied URL/hostname fields | SSRF if server makes outbound requests | Destination allowlist, verify resolved DNS/IPs, restrict egress |
| Headers/paths parsed differently by proxy and app | HTTP request smuggling, route/firewall bypass | Align parsing and normalization rules; reject ambiguous requests |
| Outdated transitive libraries | Parsers/codecs carrying CVEs or unsafe defaults | BOM, dependency inventory, SCA, SBOM, tested upgrades |

**Do not equate "input validation" with "sanitization."** Validate data structure and bounds first; when using data in HTML, SQL, shell commands, or file paths, apply the protection specific to the **target sink**. For example, allowing quotes in a search query does not mean stripping quotes; SQL queries need parameter binding.

## 3. JSON: Converting Bodies into Objects Safely

### 3.1 Use Dedicated DTOs Instead of Deserializing Entities Directly

A common mistake is using a JPA entity or administrative domain model directly as a `@RequestBody` parameter. Adding fields like `role`, `ownerId`, or `approved` to the model later can silently expose those fields on old endpoints.

A safer design defines DTOs containing only permitted fields while resolving permissions server-side:

```java
import java.util.List;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

record CreateDocumentRequest(
        @NotBlank @Size(max = 120) String title,
        @NotBlank @Pattern(regexp = "[a-z0-9-]{1,40}") String workspaceId,
        @NotNull @Size(max = 20) List<@NotBlank @Size(max = 60) String> labels
) {}

record DocumentResult(String id, String workspaceId) {}

interface WorkspacePermissionService {
    boolean canCreate(String username, String workspaceId);
}

interface DocumentService {
    DocumentResult create(String owner, CreateDocumentRequest request);
}

@RestController
@RequestMapping("/api/documents")
class DocumentController {
    private final WorkspacePermissionService permissions;
    private final DocumentService documents;

    DocumentController(WorkspacePermissionService permissions,
                       DocumentService documents) {
        this.permissions = permissions;
        this.documents = documents;
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE,
                 produces = MediaType.APPLICATION_JSON_VALUE)
    @ResponseStatus(HttpStatus.CREATED)
    DocumentResult create(@Valid @RequestBody CreateDocumentRequest request,
                          Authentication authentication) {
        String username = authentication.getName();

        // Permissions are queried from server data; never trust owner/role from JSON.
        if (!permissions.canCreate(username, request.workspaceId())) {
            throw new AccessDeniedException("Workspace is not writable");
        }
        return documents.create(username, request);
    }
}
```

In this example, `title`, `workspaceId`, and `labels` are the only accepted inputs. The server takes the caller from `Authentication` rather than trusting a client-sent `owner`. The service uses the checked `workspaceId` to persist the record without silently switching to another workspace.

**Note:** `@Valid` enforces only declared constraints when a Bean Validation provider is active, typically via `spring-boot-starter-validation`. `@Valid` does not check workspace membership, does not eliminate Jackson polymorphism bugs, and does not cap total HTTP request bytes. `@Pattern` on IDs is not a standalone defense for file paths or queries; target sinks must still handle data safely.

To let Spring Security control endpoint access, pair the controller with the policy below for **cookie/session-authenticated** apps with CSRF enabled:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class DocumentHttpSecurityConfig {

    @Bean
    SecurityFilterChain documentsSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(HttpMethod.POST, "/api/documents")
                    .hasAuthority("ROLE_EDITOR")
                .anyRequest().authenticated());
        // CSRF remains enabled by default for POST with session/cookie auth.
        return http.build();
    }
}
```

Here, a user must hold `ROLE_EDITOR` to pass the filter and reach the endpoint. Even so, **an editor of Workspace A cannot write to Workspace B** when `WorkspacePermissionService` returns `false`. For purely stateless bearer-token APIs, CSRF policies may differ; analyze how browsers automatically send credentials before altering settings.

### 3.2 Bound Structural Limits and Parser Behavior

Limiting request sizes at the **reverse proxy/gateway** drops huge payloads early. Simultaneously, parsers must cap nesting depth, string lengths, and number lengths; a tiny payload by byte count can still stress parsers through deep nesting.

With Jackson 2.15+, configure `StreamReadConstraints` on Spring Boot's managed `ObjectMapper`. The snippet below shows a **Spring Boot Jackson customizer** preserving Boot's mapper setup:

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.StreamReadConstraints;
import org.springframework.boot.autoconfigure.jackson.Jackson2ObjectMapperBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class JsonParserLimitsConfig {

    @Bean
    Jackson2ObjectMapperBuilderCustomizer jsonParserLimits() {
        return builder -> builder.postConfigurer(mapper -> {
            mapper.getFactory().setStreamReadConstraints(
                StreamReadConstraints.builder()
                    .maxNestingDepth(64)
                    .maxStringLength(64_000)
                    .maxNumberLength(128)
                    .build());

            // Enable if your protocol forbids duplicate keys.
            mapper.getFactory().enable(
                JsonParser.Feature.STRICT_DUPLICATE_DETECTION);
        });
    }
}
```

These are **illustrative starting values for testing**: apps handling long text or legitimately deeper structures must adjust them to match their real data contracts. This customizer applies to mappers built by that builder; check whether your app creates standalone `ObjectMapper` instances, custom converters, or parsers outside Spring MVC.

Policy for undeclared fields must also be chosen explicitly:

- **Fail on unknown properties:** reject requests carrying fields absent from the DTO; ideal for strict API contracts to catch bad payloads early.
- **Ignore unknown properties:** let newer clients send extra fields ignored by older servers; convenient for compatibility, provided you verify sensitive fields **never** reach entities via other mapping paths.

Do not flip `FAIL_ON_UNKNOWN_PROPERTIES` globally without testing open-contract APIs. Either way, never let input populate privilege, approval-status, or ownership fields outside the DTO.

### 3.3 Avoid Polymorphic Deserialization by Client-Chosen Class Names

If a client sends payloads like the following, the design asks the server to interpret `"@class"` from untrusted input as a Java class name to instantiate:

```json
{
  "@class": "example.internal.SomeJavaType",
  "payload": {}
}
```

An application enabling Jackson default typing or `@JsonTypeInfo(use = JsonTypeInfo.Id.CLASS)` on untrusted data can instantiate unintended types and—depending on classpath and configuration—trigger dangerous gadget chains. **Never treat client-supplied class names as an implicit allowlist.**

To support multiple command variants, use a constrained business discriminator such as `"kind": "rename"` or `"kind": "archive"` mapped to **predefined DTOs**:

```java
record CommandEnvelope(String kind,
                       com.fasterxml.jackson.databind.JsonNode payload) {}

Object parseCommand(CommandEnvelope envelope,
                    com.fasterxml.jackson.databind.ObjectMapper mapper)
        throws com.fasterxml.jackson.core.JsonProcessingException {

    // Fixed mapping; never call Class.forName(envelope.kind()).
    return switch (envelope.kind()) {
        case "rename" -> mapper.treeToValue(
            envelope.payload(), RenameCommand.class);
        case "archive" -> mapper.treeToValue(
            envelope.payload(), ArchiveCommand.class);
        default -> throw new IllegalArgumentException("Unsupported command");
    };
}
```

`RenameCommand` and `ArchiveCommand` are application-defined DTOs with their own validation. This snippet illustrates **dispatching** and should connect to an error handler returning 400 for invalid `kind`; it is not a complete REST endpoint on its own. Even with `@JsonTypeInfo(use = Id.NAME)`, register only approved subtypes and avoid fallback mechanisms resolving arbitrary class names.

## 4. XML, YAML, Java Serialization, and File Uploads

### 4.1 XML: Disable DTDs and External Resource Access

When an XML parser allows external entities, client-supplied XML can force the server to read local files, probe internal networks, or trigger entity expansion. For XML **not requiring DTDs**, configure JAXP to fail closed:

```java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

Document parseTrustedShapeXml(InputStream boundedInput) throws Exception {
    DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();

    factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
    factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl", true);
    factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
    factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
    factory.setXIncludeAware(false);
    factory.setExpandEntityReferences(false);

    return factory.newDocumentBuilder().parse(boundedInput);
}
```

`boundedInput` must be a byte- and resource-bounded stream per policy; disabling DTDs does not allow arbitrarily huge XML files. If a parser/provider lacks a required security feature, **fail closed** at startup, log the configuration error, and swap or harden the parser—never swallow the exception and fall back to unsafe defaults.

If the application does not need XML input, do not register XML converters "just in case"; enforce `consumes = MediaType.APPLICATION_JSON_VALUE` and return `415 Unsupported Media Type` for other types. Adding an XML library onto the classpath accidentally can register new message converters—re-test endpoints whenever dependencies change.

### 4.2 YAML, Java Serialization, and Binders

YAML suits ops-controlled config files, yet accepting raw YAML from the internet warrants strict caution. Loaders supporting custom tags, aliases, or tag-driven Java type instantiation can create unintended objects or exhaust resources. If external YAML parsing is unavoidable, use a **safe constructor/loader** capping aliases, depth, and total input size per your SnakeYAML version's APIs.

Likewise, avoid reading Java serialization streams from clients with `ObjectInputStream.readObject()`. Serialized payloads can invoke methods and build object graphs during deserialization before business validation runs. If maintaining legacy Java serialization protocols, use `ObjectInputFilter` with strict class allowlists and depth/reference/byte caps as an interim mitigation while migrating to DTO-based schemas.

**Data binding / mass assignment:** property binders for forms, queries, or JSON must target dedicated input models. Never bind directly to objects holding `isAdmin`, `accountBalance`, `ownerId`, `tenantId`, or approval status. When updating entities, map permitted fields explicitly and source privileges from the authenticated session or database.

### 4.3 Multipart, Archives, and Binary Payloads

`multipart/form-data` requests carry client-supplied filenames, content types, and bodies—all three are untrusted:

- Cap **per-file size**, **total request size**, **part/file count**, processing time, and temp storage. In Spring Boot Servlet, `spring.servlet.multipart.max-file-size` and `spring.servlet.multipart.max-request-size` help, while gateway limits remain essential.
- Never concatenate `MultipartFile.getOriginalFilename()` into filesystem paths; sanitize display names, generate server-side storage keys, and verify canonical paths stay within permitted folders.
- Verify file types by inspecting actual content/signatures; client headers do not prove valid content.
- For ZIP/TAR or compressed formats, cap total expanded bytes, entry count, nesting depth, compression ratio, and time; reject path traversal, symlinks, and absolute paths inside archives.
- Whenever third-party libraries parse images, PDFs, or Office files, treat them as **a new parser boundary**, isolating heavy processing in resource- and privilege-constrained workers where appropriate.

Example Spring Boot Servlet upload limits:

```properties
spring.servlet.multipart.max-file-size=5MB
spring.servlet.multipart.max-request-size=6MB
```

These two properties **do not bound total bytes for JSON requests** and do not stop zip bombs after extraction. Distinguish limits per layer.

## 5. HTTP Firewall and Parser Differentials: Maintain One Shared Request Interpretation

Spring Security's HTTP firewall (such as `StrictHttpFirewall` on Servlet) guards the HTTP layer by rejecting anomalous URLs, disallowed methods, and ambiguous path sequences. It does not inspect individual JSON fields, YAML aliases, XML external entities, or parser libraries carrying CVEs.

A specific risk class arises when **reverse proxies, Servlet containers, and applications parse requests differently**:

- Proxies and backends disagree on `Content-Length` vs. `Transfer-Encoding` framing, enabling request smuggling.
- One layer normalizes `%2F`, `%2E`, semicolons, or double slashes before routing while another leaves them raw, causing security policies to inspect a different URL than the handler runs.
- Gateways permit a content type or method that downstream converters handle unexpectedly.
- One system picks the first duplicate header/key while another picks the last.

Mitigations:

1. Run supported versions of proxies, HTTP servers, and Spring Framework/Security, keeping HTTP framing patches current.
2. Enforce **one consistent canonicalization policy** for paths and hosts across layers; reject ambiguous requests rather than guessing.
3. Proxy and app routing must evaluate the same method, scheme/host, and path; block client-spoofed `Forwarded`/`X-Forwarded-*` headers from the internet.
4. Keep the HTTP firewall strict; relax a rule only after proving an endpoint requires it and adding bypass tests.
5. Test behind a real HTTP server/proxy, since `MockMvc` unit tests do not replicate proxy parsers, HTTP/1.1 framing, or HTTP/2 translation.

Passing `StrictHttpFirewall` means only that **current firewall rules** did not reject the request; it does not prove the entire request is safe.

## 6. Direct and Transitive Dependencies Are Part of the Protection Boundary

Adding `spring-boot-starter-web` or `spring-boot-starter-webflux` pulls in many parsing and HTTP libraries. A dependency your code never imports directly can still live on the runtime classpath and be invoked by auto-configuration or another library.

Recommended governance loop:

| Step | Action | Expected Output |
| --- | --- | --- |
| Inventory | List direct and transitive dependencies with resolved versions | Runtime, test, and plugin dependency trees |
| Version alignment | Use compatible Spring Boot BOM/parent; document intentional overrides | No accidental mismatch of Spring/Jackson versions |
| Detection | Scan CVEs/advisories via SBOMs, dependency scanners, vendor feeds | List of components to triage |
| Impact analysis | Identify active parsers, controllable inputs, and enabled features | App-specific exploitability beyond raw CVSS scores |
| Remediation | Upgrade to patched versions, remove unused deps, or limit exposure | PR with behavior and compatibility tests |
| Maintenance | Monitor advisories, automate SBOMs/scans, assign SLAs and owners | Update cadence and audit evidence |

Common Maven inventory commands:

```bash
# View all resolved dependencies.
./mvnw dependency:tree

# Narrow down to relevant parser/serialization groups.
./mvnw dependency:tree -Dincludes=com.fasterxml.jackson.core,org.yaml:snakeyaml

# If configured with the OWASP Dependency-Check plugin:
./mvnw dependency-check:check
```

These commands illustrate **operational workflows** rather than commands executed inside this article. Vulnerability plugins require configuring advisory sources and versions in your build. In Gradle, use equivalent dependency resolution and scanning tools; never assume `pom.xml` alone reflects the entire runtime classpath.

Generate **SBOMs** (such as CycloneDX) from real builds, archive them with releases, and query them whenever new CVEs emerge. Cover direct dependencies, transitives, container packages, and JDK runtimes. Remember CVE scans are only inputs: an alert does not automatically mean exploitability, and a "clean scan" does not guarantee your deserialization config is safe.

### 6.1 When Dependency Upgrades Expand Input Attack Surface

Suppose a team adds an XML library for report generation. Suddenly Spring MVC auto-detects an XML converter and starts accepting `application/xml` requests on endpoints with permissive mappings—quietly changing **which formats endpoints accept**.

After dependency changes, do more than run old unit tests:

- Inspect the active `HttpMessageConverter` or codec list.
- Audit endpoint `consumes` declarations for accepted and rejected media types.
- Re-run XXE, field-validation, size-limit, and error-response tests.
- Diff transitive versions against your BOM and remove unneeded overrides.

Similarly, upgrading Jackson can alter parser limits, duplicate-key handling, registered modules, or polymorphic typing behavior. Never assume "bumping the version is enough" if dangerous deserialization features remain enabled.

## 7. Multi-Layer Testing and Observable Guarantees

Include two test categories:

- **Negative:** malformed, oversized, or unauthorized inputs are rejected with the right status **and zero side effects** (no DB writes, no files created, no outbound calls).
- **Positive:** valid, authenticated, authorized requests still succeed; tightened limits do not break normal flows.

For the Section 3 endpoint with session-based auth, CSRF enabled, and `ROLE_EDITOR`, `@SpringBootTest` + `MockMvc` exercises the real filter chain and converters:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.security.test.context.support.WithMockUser;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class DocumentInputBoundaryIT {

    @Autowired MockMvc mvc;

    @Test
    @WithMockUser(username = "alice", authorities = "ROLE_EDITOR")
    void postWithoutCsrfIsForbidden() throws Exception {
        mvc.perform(post("/api/documents")
                .contentType("application/json")
                .content("{\"title\":\"x\",\"workspaceId\":\"workspace-a\",\"labels\":[]}"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "alice", authorities = "ROLE_EDITOR")
    void malformedJsonIsBadRequest() throws Exception {
        mvc.perform(post("/api/documents")
                .with(csrf())
                .contentType("application/json")
                .content("{\"title\":"))
            .andExpect(status().isBadRequest());
    }

    @Test
    @WithMockUser(username = "alice", authorities = "ROLE_EDITOR")
    void unsupportedContentTypeIsRejected() throws Exception {
        mvc.perform(post("/api/documents")
                .with(csrf())
                .contentType("text/plain")
                .content("not-json"))
            .andExpect(status().isUnsupportedMediaType());
    }

    @Test
    @WithMockUser(username = "alice", authorities = "ROLE_EDITOR")
    void invalidDtoIsBadRequest() throws Exception {
        mvc.perform(post("/api/documents")
                .with(csrf())
                .contentType("application/json")
                .content("{\"title\":\"\",\"workspaceId\":\"x!\",\"labels\":[]}"))
            .andExpect(status().isBadRequest());
    }
}
```

These tests assume the real endpoint, validator, security chain, and service fixtures are wired. Add **workspace permission tests** backed by a DB or explicit stub: `alice` can write to `workspace-a` but not `workspace-b`, asserting **no record was created** for `workspace-b` on rejection.

When applying the Jackson limits from Section 3, also test the registered mapper directly:

```java
import com.fasterxml.jackson.core.exc.StreamConstraintsException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.assertj.core.api.Assertions.assertThatThrownBy;

@SpringBootTest
class JacksonDepthLimitTest {

    @Autowired ObjectMapper mapper;

    @Test
    void rejectExcessiveJsonNesting() {
        String deeplyNested = "[".repeat(70) + "0" + "]".repeat(70);
        assertThatThrownBy(() -> mapper.readTree(deeplyNested))
            .isInstanceOf(StreamConstraintsException.class);
    }
}
```

If schemas forbid duplicate keys, add a test sending the same field name twice and confirm `STRICT_DUPLICATE_DETECTION` rejects it. For multipart requests or parsers outside MVC, test at the actual parsing point rather than assuming JSON endpoint tests cover the whole app.

### 7.1 Protection Test Matrix

| ID | Scenario | Expected Result and Evidence |
| --- | --- | --- |
| P01 | Unauthenticated client calls protected endpoint | Rejected or redirected to login per config; handler never runs |
| P02 | Authorized user omits CSRF on session-based request | Returns 403; no document created |
| P03 | Sends `text/plain` to JSON-only endpoint | Returns 415; business service not invoked |
| P04 | Malformed JSON syntax | Returns 400; nothing written to DB |
| P05 | Valid JSON violating `@NotBlank`/`@Size` | Returns 400; response hides stack traces |
| P06 | JSON exceeding depth/string/byte limits | Blocked at parser/proxy; resources stay bounded; no side effects |
| P07 | JSON with duplicate field names | Rejected when duplicate detection is enabled |
| P08 | JSON with off-contract fields like `role=ADMIN` | Privileges unchanged; rejected if strict unknown-field policy is active |
| P09 | Editor of Workspace A targets Workspace B | Rejected by object authorization; no record created in B |
| P10 | XML containing DTD/external entities | Rejected if XML unsupported or DTDs disabled; no file/network access |
| P11 | Java serialization stream or YAML custom tag | Never deserialized into arbitrary objects via HTTP endpoints |
| P12 | Multipart/archive with path traversal or huge decompressed payload | Blocked before writing outside allowed path or exceeding budget |
| P13 | Ambiguous path/header across proxy and app | Rejected consistently; proxy routing and handler match |
| P14 | Critical advisory in a transitive dependency | CI/ops has inventory, exposure assessment, and patched rollout |
| P15 | Small valid JSON with right permissions and CSRF | Succeeds; record created in the right workspace |

**Do not hardcode every failure as 403.** `400` typically signals invalid data; `401/403` signal authentication/authorization; `413` signals payload size limits at the enforcing layer; `415` signals unsupported media types. Exact outcomes depend on filter chains, exception handlers, and proxies—test against your app's contract. Any `500` leaking stack traces on untrusted input needs safer error handling.

### 7.2 Comparing Servlet and Reactive in Testing

| Concern | Spring MVC / Servlet | Spring WebFlux / Reactive |
| --- | --- | --- |
| Spring Security filters | `SecurityFilterChain`, `HttpSecurity`, Servlet filters | `SecurityWebFilterChain`, `ServerHttpSecurity`, `WebFilter` |
| Body parsing | `HttpMessageConverter`, Jackson converters | `HttpMessageReader` / codecs, `Jackson2JsonDecoder` |
| HTTP firewall | Servlet `StrictHttpFirewall` | Do not copy Servlet firewall; align route/proxy/HTTP server normalization |
| Oversized request bodies | Proxy/container, multipart limits, JSON parser constraints | Proxy/server, codec buffer limits, decoder/parser constraints |
| Parser libraries | Jackson/XML/YAML/file parsers on classpath | Similar, with asynchronous pipelines and distinct buffer lifecycles |
| Common tests | `MockMvc` + live-server integration | `WebTestClient` + live-server integration |

In WebFlux, `spring.codec.max-in-memory-size=256KB` caps buffering in **certain aggregating decoders**, yet does not replace total ingress payload caps or bound all streaming/upload paths. Complex requests still need backpressure, element limits, cumulative memory caps, and timeouts along the real execution path.

On both Servlet and Reactive, tests behind a real proxy and HTTP server catch parsing discrepancies between infrastructure and framework. In-process `MockMvc` or `WebTestClient` runs do not fully emulate HTTP/1.1 framing, HTTP/2, or gateway normalization.

## 8. Deployment Troubleshooting

Symptoms often mistakenly blamed on Spring Security:

| Symptom | Most Likely Cause | Evidence to Collect |
| --- | --- | --- |
| `403` on session-based POST | Missing/invalid CSRF or endpoint authorization | CSRF config, user authorities, redacted filter trace |
| `415` after dependency upgrade | `consumes` mismatch or changed converters/media types | Request media type, active converter list, dependency diff |
| `400` after Jackson upgrade | Stricter JSON limits, unknown fields, duplicate keys | Normalized exception class; minimal reproducer payload |
| `413` at ingress while local passes | Gateway payload limit differs from server | Request byte size and proxy config |
| `500` on malformed XML/YAML | Unhardened parser or missing error mapping | Parser exception class without dumping full payloads to logs |
| Login works, yet one route bypasses ACL | Matcher/path normalization mismatch across layers | Proxy-forwarded URL vs. path observed by Spring MVC |
| CPU/RAM spikes parsing documents | Deeply nested input, archive expansion, parser overload | Size, duration, entry-count, and memory metrics |
| CVE reported in transitive dependency | Vulnerable library reachable on active code path | Dependency tree/SBOM, advisory, call sites, parser config |

Logs should record **error codes, parser types, content types, sizes, normalized routes, trace IDs**, and durations. Never dump request bodies, cookies, tokens, session IDs, or sensitive document contents into logs. For large failing payloads, retain only minimal redacted fixtures inside controlled test environments.

## 9. Scenario Exercise

A document management API already enforces HTTPS, HSTS, CSRF, and `StrictHttpFirewall`. After adding a document-import feature, the system accepts JSON and XML, and operations observes four incidents:

1. A crafted XML file causes the server to attempt connections to an internal service.
2. A JSON payload containing `"ownerId"` assigns documents to another user.
3. CPU spikes sharply on a syntactically valid yet deeply nested payload.
4. A dependency scanner flags a vulnerability in a transitively pulled XML library.

Identify the **crossed boundary** in each incident and design a remediation plan.

Suggested solutions:

- Incident 1: harden the XML parser to disable DTDs/external entities, restrict network egress, and verify which endpoints truly need XML.
- Incident 2: bind inputs to DTOs without `ownerId`, resolving owner/permissions from the authenticated principal and server data.
- Incident 3: enforce request limits at the proxy plus depth/length constraints in the parser, set processing budgets, and add positive control tests.
- Incident 4: inspect the dependency tree/SBOM, trace reachable parser call sites, upgrade to a patched version, and re-run JSON/XML/upload tests.

All four incidents occur in the same request pipeline yet require **four distinct fixes**. Adding more HTTP security headers will not fix an XML parser or an object-ownership mapping bug.

## 10. Checklist to Complete a Data-Processing Boundary

1. **Input contract:** Each endpoint clearly defines methods, `consumes`, DTO schemas, validation, and user-editable fields.
2. **Limits:** Budgets cover request bytes, nesting depth, string lengths, collection counts, multipart sizes, and expanded archive bytes.
3. **Deserialization:** Never deserialize arbitrary client-supplied Java class names or enable default typing on untrusted input; disable XML external entities and unsafe YAML tags.
4. **Permissions:** Enforce authentication/CSRF in Spring Security, and object-level authorization after parsing and before side effects.
5. **Infrastructure:** Proxy, server, firewall, and routing agree on parsing/normalization rules and reject ambiguous requests.
6. **Dependencies:** Maintain transitive inventories, BOM alignment, parser updates, and release SBOM/advisory tracking.
7. **Testing:** Include negative and positive tests across parsers, filter chains, business logic, and infrastructure verifying zero side effects on failure.
8. **Observability:** Emit layer-accurate errors without stack traces or sensitive data, backed by metrics for investigation.

## References

- [Spring Security — HTTP firewall (Servlet)](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html): scope and configuration of the HTTP firewall.
- [Spring Security — CSRF protection](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): CSRF for session/cookie clients.
- [Spring Framework — @RequestBody and Bean Validation](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/requestbody.html): message conversion and input validation.
- [Jackson Core — StreamReadConstraints](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-core/latest/com/fasterxml/jackson/core/StreamReadConstraints.html): JSON read constraints.
- [OWASP — Deserialization of untrusted data](https://owasp.org/www-community/vulnerabilities/Deserialization_of_untrusted_data): risks of deserializing untrusted input.
- [Oracle — Java serialization filtering](https://docs.oracle.com/en/java/javase/17/core/serialization-filtering1.html): `ObjectInputFilter` and serialization limits.
- [Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): inspecting resolved dependencies.
- [CycloneDX — Software Bill of Materials](https://cyclonedx.org/capabilities/sbom/): SBOMs for software component governance.
