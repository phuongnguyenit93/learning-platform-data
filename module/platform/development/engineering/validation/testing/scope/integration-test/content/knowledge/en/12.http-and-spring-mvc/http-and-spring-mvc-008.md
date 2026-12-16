# Multipart Upload, Download, and Streaming Responses

## Learning Objectives

In Spring MVC integration testing, file-handling APIs must be verified from the HTTP contract through the controller and service down to real storage. Confirming the controller returns 200/201 is not enough: binary contents may be altered, filenames can introduce security flaws, database metadata can fall out of sync with stored files, or a download stream can fail mid-transfer after the response has started.

After this lesson, you will be able to:

- Distinguish `multipart/form-data` requests, `Resource`-based download responses, and `StreamingResponseBody` streaming responses.
- Use JUnit 5, Spring TestContext, and `MockMvc` to test upload → storage → download, including exact bytes, headers, status, and input errors.
- Test `StreamingResponseBody` via the asynchronous `asyncStarted()` and `asyncDispatch()` lifecycle.
- Pick the right test layer: `@WebMvcTest`, `@SpringBootTest + @AutoConfigureMockMvc`, or `@SpringBootTest(webEnvironment = RANDOM_PORT)`.
- Design fixtures, isolate files/databases, and manage transaction boundaries so the integration test suite stays reliable in CI.

The context of the **integration testing** module is verifying real interactions across APIs, services, databases, messaging, and dependent systems. The examples here focus on HTTP and Spring MVC; when an application uses a database, object storage, or event broker, wire those components into the test environment instead of mocking everything at the service layer.

## 1. HTTP contracts to test

Suppose a file-management application exposes three endpoints:

| Flow | Request | Success response | What to verify |
| --- | --- | --- | --- |
| Upload | `POST /api/files`, `Content-Type: multipart/form-data`, part `file` | `201 Created`, JSON with `id`, `Location` header | Part binds properly, bytes are persisted, metadata matches, URI points to the created resource |
| Download | `GET /api/files/{id}/download` | `200 OK`, `Content-Disposition: attachment`, binary body | Exact bytes, safe download filename, media type, and content length per contract |
| Streaming | `GET /api/files/{id}/stream` | `200 OK`, body written through output stream | Stream completes with no missing/extra bytes, async handling, and resource closing |

A valid multipart request conceptually looks like:

~~~http
POST /api/files HTTP/1.1
Content-Type: multipart/form-data; boundary=----test-boundary

------test-boundary
Content-Disposition: form-data; name="file"; filename="report.txt"
Content-Type: text/plain

Noi dung tep
------test-boundary--
~~~

`boundary` separates parts; each part can have its own headers and content. In real tests, let the HTTP client generate valid boundaries. Do not manually assemble multipart bodies via string concatenation unless you specifically need to test parser behavior at the raw HTTP layer.

Alongside the happy path, the contract must specify failure cases: missing part, empty file, oversized file, disallowed content type, nonexistent ID, unauthorized access, unavailable storage, and client mid-transfer disconnects. Exact error codes depend on API design; the examples below map missing/empty files to `400`, not found to `404`, and limit exceeded to `413`.

### Data flow across components

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant M as Spring MVC
    participant S as File service
    participant D as Metadata database
    participant F as File/Object storage
    C->>M: POST multipart file
    M->>S: MultipartFile + metadata
    S->>F: Write bytes
    S->>D: Save id, size, safe name
    S-->>M: id
    M-->>C: 201 + Location
    C->>M: GET /{id}/download
    M->>S: Look up metadata
    S->>D: Find id
    S-->>M: File metadata
    M->>F: Read contents
    F-->>M: Bytes/InputStream
    M-->>C: 200 + headers + body
~~~

When storage and the database are two independent resources, a database transaction does not automatically roll back an already-written file. Tests must catch cases where metadata was saved while the file is missing, or an orphan file remains after metadata persistence failed. If the system emits events after upload, verify post-commit events and duplicate handling per the application's contract.

## 2. Three ways to handle files in Spring MVC

### 2.1. Upload with `MultipartFile`

In Spring MVC, `@RequestPart("file") MultipartFile` binds a part named `file`; `@RequestParam("file") MultipartFile` is also commonly used for file parts. `MultipartFile` exposes `getInputStream()`, `getBytes()`, `getSize()`, `getOriginalFilename()`, and `getContentType()`.

Points to watch:

- `getOriginalFilename()` and `getContentType()` are client-supplied inputs, not trustworthy proof of real name or format. Names must be sanitized before use in filesystem paths or `Content-Disposition`; content format should be validated if required by business rules.
- For large files, prefer streaming over `getBytes()` to avoid loading the entire payload onto the application heap.
- `spring.servlet.multipart.max-file-size` and `spring.servlet.multipart.max-request-size` control upload limits in appropriately configured servlet environments.
- Multipart forms can contain additional metadata parts or text fields. Tests must distinguish part names, per-part content types, and how Spring binds each part.

### 2.2. Download with `Resource`

`ResponseEntity<Resource>` is well-suited for downloading existing files. Common implementations include `FileSystemResource`, `ByteArrayResource`, and `InputStreamResource`. For files on disk, `FileSystemResource` lets the message converter stream data from disk without the controller buffering everything into a `byte[]`.

Headers to consider:

| Header | Role | Testing notes |
| --- | --- | --- |
| `Content-Type` | Returned content media type | For unknown binary files, commonly `application/octet-stream` |
| `Content-Disposition` | Instructs browsers to download with filename | Verify `attachment` and sanitized download name; check Unicode filenames |
| `Content-Length` | Body size when known upfront | Compare with fixture size; do not assume when streaming unknown lengths |
| `ETag` / `Last-Modified` | Conditional downloads if supported by API | Only test `304 Not Modified` when a caching contract exists |
| `Accept-Ranges` / `Content-Range` | Partial downloads if supported by API | Do not assume every streaming endpoint supports `206 Partial Content` |

### 2.3. Streaming with `StreamingResponseBody`

`StreamingResponseBody` lets the application write directly to the response `OutputStream`, typically handled by Spring MVC via Servlet async support. It fits large datasets or data streamed progressively from file/object storage.

Important limitations of streaming:

- Calling `flush()` does not guarantee every write maps to one TCP packet, HTTP chunk, or client read; servlet containers and proxies may buffer.
- `Transfer-Encoding: chunked` is not mandatory across all protocols. HTTP/2 does not use HTTP/1.1's chunked framing.
- Once a stream starts writing the body, many errors occurring after the response commits cannot be replaced with a new status and JSON error body.
- Streaming runs on a different executor, so transaction/request contexts may differ from the initial controller thread. Look up metadata and enforce authorization before sending the response; open and close streams inside the callback.
- Under high concurrency, manage thread pools, timeouts, connection limits, and open resources. For server-sent events, consider `SseEmitter`/`ResponseBodyEmitter`; in WebFlux, response models and testing differ.

## 3. Baseline controller example for tests

The snippet below illustrates the endpoint contract. `FileStore` is the application's storage adapter; in integration tests, the real adapter implementation must be wired to a temporary directory, test database, or test container service. `require` is defined to throw `ResponseStatusException(404)` when an ID does not exist. `safeName` must be generated by the service from a validated filename—never pass raw client-supplied paths.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.UUID;

import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;

record StoredFile(UUID id, String safeName, long size, Path path) {}

interface FileStore {
    StoredFile save(MultipartFile file) throws IOException;
    StoredFile require(UUID id);
    InputStream open(UUID id) throws IOException;
}

@RestController
@RequestMapping("/api/files")
class FileController {
    private final FileStore store;

    FileController(FileStore store) {
        this.store = store;
    }

    record UploadResult(UUID id, long size) {}

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    ResponseEntity<UploadResult> upload(
            @RequestPart("file") MultipartFile file) throws IOException {
        if (file.isEmpty()) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "file is empty");
        }

        StoredFile saved = store.save(file);
        URI location = URI.create(
                "/api/files/" + saved.id() + "/download");

        return ResponseEntity.created(location)
                .body(new UploadResult(saved.id(), saved.size()));
    }

    @GetMapping("/{id}/download")
    ResponseEntity<Resource> download(@PathVariable UUID id) {
        StoredFile saved = store.require(id);

        return ResponseEntity.ok()
                .contentType(MediaType.APPLICATION_OCTET_STREAM)
                .contentLength(saved.size())
                .header(
                    HttpHeaders.CONTENT_DISPOSITION,
                    ContentDisposition.attachment()
                        .filename(saved.safeName(), StandardCharsets.UTF_8)
                        .build()
                        .toString())
                .body(new FileSystemResource(saved.path()));
    }

    @GetMapping("/{id}/stream")
    ResponseEntity<StreamingResponseBody> stream(@PathVariable UUID id) {
        store.require(id); // validate id/permissions before sending body

        StreamingResponseBody body = output -> {
            try (InputStream input = store.open(id)) {
                input.transferTo(output);
                output.flush();
            }
        };

        return ResponseEntity.ok()
                .contentType(MediaType.APPLICATION_OCTET_STREAM)
                .body(body);
    }
}
~~~

This code illustrates the controller and interface layer, not a standalone runnable application: an application needs its own `FileStore` implementation, security configuration, upload limits, and error handling. The controller uses `FileSystemResource` to download from disk; if storing in S3 or elsewhere, the adapter can return a suitable `Resource` or stream via `StreamingResponseBody`. Never pass user-supplied file paths directly into `FileSystemResource`.

## 4. Integration testing with JUnit 5 and MockMvc

### 4.1. Choosing the test level

| Configuration | What executes | Limitations to keep in mind |
| --- | --- | --- |
| `@WebMvcTest(FileController.class)` | MVC slice: routing, validation, serialization, advice, related filters | Usually mocks services/repositories; does not prove real DB or storage |
| `@SpringBootTest + @AutoConfigureMockMvc` | Full ApplicationContext, real controllers/services/adapters if configured | Opens no real HTTP socket; multipart is pre-built by MockMvc, skipping full container parser checks |
| `@SpringBootTest(webEnvironment = RANDOM_PORT)` | Embedded web server, real HTTP requests, MVC, application beans | Slower; test client must target the random port and isolate data |

For integration testing module goals, use `@SpringBootTest` to run the full application flow. `MockMvc` is effective for routing, binding, response bytes, downloads, and async dispatch; supplement with real HTTP tests for multipart size limits, socket behavior, and end-to-end streaming.

### 4.2. Upload → download: exact byte-by-byte comparison

The test example below assumes a real `FileStore` configured with isolated storage. Common test dependencies: `spring-boot-starter-test` (JUnit 5, MockMvc, AssertJ, Jackson, Hamcrest). Import Spring Security Test and supply CSRF/authentication if the app enables matching security policies.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

@SpringBootTest
@AutoConfigureMockMvc
class FileMvcIntegrationTest {
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper objectMapper;

    @Test
    void uploadAndDownload_preserveExactBytesAndHeaders() throws Exception {
        byte[] expected = "Nội dung UTF-8\nDòng 2\0"
                .getBytes(StandardCharsets.UTF_8);
        MockMultipartFile part = new MockMultipartFile(
                "file", "báo-cáo.txt", "text/plain", expected);

        MvcResult created = mvc.perform(multipart("/api/files").file(part))
                .andExpect(status().isCreated())
                .andExpect(header().exists(HttpHeaders.LOCATION))
                .andExpect(jsonPath("$.id").isNotEmpty())
                .andExpect(jsonPath("$.size").value(expected.length))
                .andReturn();

        String id = objectMapper.readTree(
                created.getResponse().getContentAsByteArray())
                .path("id").asText();
        String location = created.getResponse()
                .getHeader(HttpHeaders.LOCATION);

        assertThat(UUID.fromString(id)).isNotNull();
        assertThat(location).isEqualTo(
                "/api/files/" + id + "/download");

        mvc.perform(get(location))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(
                        "application/octet-stream"))
                .andExpect(header().string(
                        HttpHeaders.CONTENT_DISPOSITION,
                        containsString("attachment")))
                .andExpect(header().longValue(
                        HttpHeaders.CONTENT_LENGTH, expected.length))
                .andExpect(content().bytes(expected));
    }

    @Test
    void missingFilePart_returns400() throws Exception {
        mvc.perform(multipart("/api/files"))
                .andExpect(status().isBadRequest());
    }

    @Test
    void emptyFile_returns400() throws Exception {
        MockMultipartFile part = new MockMultipartFile(
                "file", "empty.txt", "text/plain", new byte[0]);

        mvc.perform(multipart("/api/files").file(part))
                .andExpect(status().isBadRequest());
    }

    @Test
    void unknownFileId_returns404() throws Exception {
        mvc.perform(get("/api/files/{id}/download",
                    UUID.randomUUID()))
                .andExpect(status().isNotFound());
    }
}
~~~

In the test above, `MockMultipartFile` creates a part named `file`; a different part name like `attachment` will not bind to `@RequestPart("file")`. The round-trip compares original and downloaded bytes, catching encoding bugs, truncated trailing bytes, extra junk bytes, or reading the wrong file. `Content-Disposition` should be verified more thoroughly by parsing the filename parameter when Unicode filenames matter; avoid raw full-header string matching since character encoding formats vary.

These assertions only verify the HTTP interface and read-back bytes. In apps with a database, query the real repository to check `id`, length, owner, checksum, upload status, and path/object key. In systems with an event broker, verify the right event and correlation ID after successful upload. Do not mock the repository and storage if the goal is cross-component integration.

### 4.3. Testing asynchronous `StreamingResponseBody`

With `MockMvc`, do not assert only the status on the initial request. Initially, Spring MVC returns control while the request is executing asynchronously; the test must call `asyncDispatch` to assert on the completed response.

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.asyncDispatch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.web.servlet.MvcResult;

@Test
void streaming_returnsAllBytesAfterAsyncDispatch() throws Exception {
    byte[] expected = "streaming payload\n"
            .getBytes(StandardCharsets.UTF_8);

    MvcResult created = mvc.perform(multipart("/api/files")
            .file(new MockMultipartFile(
                    "file", "stream.txt", "text/plain", expected)))
            .andExpect(status().isCreated())
            .andReturn();

    String id = objectMapper.readTree(
            created.getResponse().getContentAsByteArray())
            .path("id").asText();

    MvcResult pending = mvc.perform(
                    get("/api/files/{id}/stream", id))
            .andExpect(request().asyncStarted())
            .andReturn();

    mvc.perform(asyncDispatch(pending))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                    "application/octet-stream"))
            .andExpect(content().bytes(expected));
}
~~~

This test is **an additional method inside `FileMvcIntegrationTest` above**; `mvc` and `objectMapper` are fields declared on that class, and shared imports are merged in the real Java file.

Checking `asyncStarted()` confirms Spring uses async handling. `asyncDispatch(pending)` allows asserting status and body once the callback finishes. `MockMvc` buffers the body in memory for assertions; therefore this test **does not** prove TCP-level streaming, time-to-first-byte, or backpressure against slow clients.

## 5. Testing over real HTTP with `RANDOM_PORT`

The following problems require an embedded server and a real HTTP client:

1. Parser handling of boundaries, multipart part headers, `max-file-size`, and `max-request-size`.
2. Container behavior when uploads are interrupted, malformed, or exceed limits.
3. Clients reading streams via `InputStream` without loading the entire download into a byte array in the test client.
4. Timeouts, disconnects, and resource limits under concurrent requests, when required by the system.

Example testing streamed downloads with `java.net.http.HttpClient`:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.security.MessageDigest;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class StreamOverHttpIntegrationTest {
    @LocalServerPort int port;

    @Test
    void clientReadsStreamWithBoundedBuffer() throws Exception {
        // Pre-seed a file in test storage and obtain its real id and checksum.
        // May seed via HTTP multipart POST or a fixture service.
        String id = seedFileAndReturnId();
        byte[] expectedSha256 = seededFileSha256();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://localhost:" + port
                        + "/api/files/" + id + "/stream"))
                .GET()
                .build();

        HttpClient client = HttpClient.newHttpClient();
        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        assertThat(response.statusCode()).isEqualTo(200);

        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        long count = 0;
        try (InputStream body = response.body()) {
            byte[] buffer = new byte[8192];
            int n;
            while ((n = body.read(buffer)) != -1) {
                digest.update(buffer, 0, n);
                count += n;
            }
        }

        assertThat(count).isEqualTo(seededFileSize());
        assertThat(digest.digest()).containsExactly(expectedSha256);
    }

    // seedFileAndReturnId(), seededFileSha256(), seededFileSize():
    // application fixture helpers that must return data for the same file.
}
~~~

The last three helpers are **integration hooks to implement** in the project, not built-in Spring APIs. In real tests, use a single cohesive fixture holding `id`, `size`, and `sha256` instead of generating three independent values. `BodyHandlers.ofInputStream()` lets the test read chunks incrementally, though it still does not automatically prove the server flushed each chunk in real time.

### Testing upload limits

Example configuration for the test profile:

~~~yaml
spring:
  servlet:
    multipart:
      max-file-size: 1MB
      max-request-size: 2MB
~~~

Send a file larger than 1 MB via a real HTTP client to `POST /api/files`. If the API specifies `413 Payload Too Large`, configure handling for `MaxUploadSizeExceededException` (and container-blocked requests) to return `413` consistently. After the error, assert no completed metadata exists, no orphan file remains, and no "upload succeeded" event was emitted.

Do not rely solely on `MockMultipartFile` to claim servlet limits work: `MockMvcRequestBuilders.multipart` pre-builds the multipart request and bypasses embedded server socket multipart body parsing.

## 6. Testing error cases and security boundaries

A practical test suite should include:

| Case | Expectation | Observation point |
| --- | --- | --- |
| Missing `file` part | `400` | No record/file saved |
| Wrong part name or 0-byte file | Per contract, e.g., `400` | Controller/service validation |
| Oversized file | Per contract, e.g., `413` | Test over real HTTP, not only MockMvc |
| Unsupported media type | `415` or `400` per contract | Check allowed content types and inspect real content if needed |
| `../secret.txt`, backslashes, or Unicode names | Name sanitized or rejected | Prevent path traversal; no control chars in download headers |
| Random/deleted ID | `404` | No leakage of other files' details |
| Unauthenticated / wrong owner | `401`/`403` per config | No bytes or metadata leaked |
| Storage fails mid-write | Controlled error | Database/file/events remain consistent |
| Stream fails after sending bytes | Connection terminates / error logged | Do not assume JSON `500` can be sent after commit |
| Multiple uploads with same filename | Each file gets unique ID/object key | No accidental overwrite or order dependency |

For JSON metadata alongside a file in the same multipart request, use `MockPart` or build a real request with a `Content-Type: application/json` part; verify malformed JSON, missing fields, and validation. For security, `spring-security-test` allows `@WithMockUser` or `SecurityMockMvcRequestPostProcessors.csrf()` in MockMvc, while testing JWTs/sessions/cookies over the wire requires real HTTP tests.

If the controller supports `Range: bytes=...`, thoroughly test `206`, `Content-Range`, exact byte ranges, and `416` for invalid ranges. Do not expect `206` if the endpoint only streams sequentially without claiming range support. Likewise, `ETag`/`If-None-Match` only applies when conditional GET is implemented.

## 7. Fixtures, transactions, and data isolation

### Reliable file fixtures

- Use fixed byte arrays or binary fixtures with explicit SHA-256 checksums. Include files with `0x00` bytes, UTF-8 characters, CRLF, and multi-MB files to catch read/write bugs.
- Every test uses independent IDs and filenames; never depend on execution order or data generated by another test.
- Store files in an isolated temporary directory (e.g., `@TempDir` with a configured storage root property), and clean up both files and metadata afterward.
- Never call shared S3 services or development brokers; use LocalStack/MinIO, Testcontainers, or isolated test services when real adapters need verification.

Example providing a storage root property from a fixture with a per-class temporary directory:

~~~java
import java.nio.file.Path;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

class StorageTestFixture {
    @TempDir
    static Path testRoot;

    @DynamicPropertySource
    static void storageProperties(DynamicPropertyRegistry registry) {
        registry.add("app.files.root", () -> testRoot.toString());
    }
}
~~~

Place these annotations/fields **directly on the `@SpringBootTest` class being configured** (or an appropriately structured base class). `app.files.root` is an illustrative adapter property; replace it with your real configuration key. If sharing the `ApplicationContext` cache across classes, design keys/fixtures so classes never point to a deleted directory. For parallel tests, prefer per-test storage namespaces and explicit teardown.

### Databases and Testcontainers

If metadata is stored with JPA, run real PostgreSQL/MySQL via Testcontainers to verify constraints, transactions, and real queries. Example with Spring Boot `@ServiceConnection`:

~~~java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class FileWithDatabaseIT {
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    // @Autowired MockMvc, repository, and upload/download tests.
}
~~~

This example requires Testcontainers PostgreSQL/JUnit dependencies and `spring-boot-testcontainers` matching your Spring Boot version. Do not use `@MockBean` for repositories or storage when testing real data lifecycles.

### Commonly misunderstood transaction boundaries

`@Transactional` on a test method is not a reliable cleanup mechanism for all integration tests:

- With synchronous `MockMvc`, the test and controller may share a test-thread transaction, yet do not assume that holds for async flows.
- With `RANDOM_PORT`, the server handles requests on another thread: a test-opened transaction does not roll back server-request commits.
- `StreamingResponseBody` callbacks run after controller processing; accessing lazy JPA entities or closed `InputStream`s can fail during streaming.
- Database transactions do not roll back file/object storage writes or already-sent messages.

Therefore, prefer cleaning up via repository/SQL/`@Sql`, deleting fixture-owned storage keys, using dedicated test databases/schemas, and running each test with unique IDs. If events publish post-commit, use bounded conditional waits and consistent business assertions rather than fixed `Thread.sleep` pauses.

## 8. Stability in CI and verification strategy

CI should maintain a fast MockMvc layer for contracts/controllers/services and a real-HTTP group for parsers, upload limits, and streaming. When storage, databases, or brokers are key parts of the flow, add Testcontainers-based integration tests instead of relying on shared external environments.

Principles to reduce flakiness:

1. **Bounded timeouts:** apply timeouts in clients/tests and deadlines for eventual consistency; never wait indefinitely on streams or events.
2. **Deterministic data:** use fixed fixture bytes and checksums; avoid asserting specific generated UUIDs, unguaranteed write ordering, or absolute timestamps.
3. **Closed resources:** close `InputStream`s, response bodies, and file handles, and clean up objects/files after runs.
4. **Parallel isolation:** never share filenames, global directories, or colliding DB keys; keep tests independent of method ordering.
5. **Meaningful assertions:** verify status, headers, bytes/checksums, DB state, and side effects—not just `assertNotNull(response)`.
6. **Right layer per check:** use real HTTP for parsers/connections, MockMvc for MVC async dispatch, and Testcontainers for real DB/brokers.

A single test reading a 1 GB file into a `byte[]` risks OOM in CI and defeats the point of streaming. Use moderate fixtures in MockMvc, small buffers and checksums in real HTTP tests, and place heavy load or backpressure testing in dedicated performance/soak suites with explicit resource budgets.

## 9. Practice exercise

Assume an application stores metadata in PostgreSQL and bytes on a filesystem or object storage. Implement the following steps:

1. Create `POST /api/files`, `GET /api/files/{id}/download`, and `GET /api/files/{id}/stream`. Define status/header contracts and filename sanitization.
2. Write a MockMvc test uploading a UTF-8 file containing `0x00` bytes, reading it back via download, and asserting byte-for-byte equality alongside `Content-Length`, `Location`, and repository metadata.
3. Write a streaming test with `asyncStarted()` and `asyncDispatch()`; verify returned bytes and behavior when the ID does not exist.
4. Write a `RANDOM_PORT` test sending a real oversized multipart request, asserting the defined error code and zero orphan data.
5. Use Testcontainers for the database, isolated storage namespaces, and explicit cleanup; run repeatedly or in parallel to confirm order independence.

**Completion criteria:** valid requests create downloadable resources with identical bytes/checksums; failed requests leave no corrupted state; streaming tests cover async branches; multipart limits are verified against a real server; and the suite runs reliably in CI without shared external services.

## 10. Checklist before reviewing a file-handling integration test

| Question | Expected evidence |
| --- | --- |
| Are part names, content types, and bodies verified accurately? | `MockMultipartFile` or real HTTP multipart with explicit assertions |
| Is the file proved actually stored and downloadable? | Round-trip byte/checksum match and real metadata/storage query |
| Do downloads carry proper status, filename, and headers? | Assertions on `Content-Disposition`, `Content-Type`, and `Content-Length` when size is known |
| Does streaming test the async lifecycle properly? | `asyncStarted()`, `asyncDispatch()`, and body assertions in MockMvc |
| Are parser and file-size limits tested over real networking? | `RANDOM_PORT` + multipart HTTP client, asserting errors and cleanup |
| Are access permissions and malicious filenames tested? | `401/403` tests, path traversal and header injection checks |
| Are transactions, DB, files, and messages isolated? | Independent fixtures, teardown, Testcontainers, event assertions when needed |
| Are timing/TCP-chunk-dependent assertions avoided? | Buffered checksums, bounded timeouts, no assumed chunk boundaries |

**Remember:** upload tests verify **inbound data**, download tests verify **outbound data**, and streaming tests verify **response and resource lifecycles**. A solid integration suite connects all three to real service, database, and storage state, choosing real HTTP whenever the behavior under test lives in the servlet container or on the wire.
