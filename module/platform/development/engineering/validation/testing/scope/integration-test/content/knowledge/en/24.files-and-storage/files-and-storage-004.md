# Integrating Object Storage with Isolated Buckets or Prefixes

## 1. Goal and Context

In the **Files and Storage** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module, we learn to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation must work together to produce a stable CI test suite.

A document management system lets customers upload PDF contracts, images, and reports. Metadata may live in PostgreSQL while file bytes live on Amazon S3 or an **S3-compatible object storage** service. The questions we must test go beyond "was the upload method called?" to:

- Were the bytes actually sent to **which bucket** and **which object key**, and can they be read back intact?
- Were metadata such as `Content-Type`, size, user metadata, or checksums written and read accurately?
- Do two tenants, two test suites, or two environments accidentally share the same data region?
- Does listing by prefix expose another tenant's objects or mix in leftover data from a previous run?
- When an object is missing, permissions are lacking, or the endpoint errors, how does the adapter map the business response?
- When storing the object succeeds yet writing the DB fails (or vice versa), what cleans up the orphan object?
- Does a test using MinIO root credentials actually prove production IAM policies?

**Lesson goal:** organize isolated buckets/prefixes for integration tests; stand up local object storage with Testcontainers; keep the real AWS SDK S3 client and adapter; verify `put/get/head/list/delete` with JUnit; integrate Spring TestContext; and design negative cases, isolation, transactions, and security in CI.

> **Principle:** Mocking `StorageGateway` only proves the service calls an interface. To verify object storage truly persists bytes and metadata, keep the **real adapter + SDK + S3 protocol**, swapping only the external cloud provider for a controllable object storage instance.

## 2. Object Storage Is Not a Folder on Disk

An object in S3-style storage is primarily identified by **bucket** and **key**. An object holds bytes alongside metadata; some setups also attach a version ID when versioning is enabled.

```text
Endpoint: http://localhost:<dynamic-port>
Bucket:   it-documents-9d35...
Key:      runs/run-42/tenants/T-17/files/F-99
Body:     <PDF bytes>
Type:     application/pdf
Metadata: uploaded-by=test-service
```

In the key `runs/run-42/tenants/T-17/files/F-99`, slashes `/` are generally just **characters in the key string**. What S3 consoles display as "folders" comes mostly from **prefix/delimiter** grouping, not POSIX directories offering `mkdir`, atomic renames, or directory locks.

### 2.1. Core Concepts

| Component | Role | Integration Test Pitfalls |
| --- | --- | --- |
| Endpoint | Address where SDK sends S3 requests | Tests accidentally hit real AWS instead of localhost. |
| Region | Region configured for request signing | Region mismatches endpoint or bucket policy. |
| Credentials | Authenticate API calls | Using production credentials in CI or assuming root keys represent IAM. |
| Bucket | Top-level resource namespace; policies/lifecycle/versioning usually live here | Tests mistakenly create or delete a shared bucket. |
| Object key | Unique object name inside a bucket, may include `/` | Concatenating raw user input causes prefix confusion or cross-tenant access. |
| Prefix | Leading key substring used for organization/listing | Prefixes are not themselves a security boundary. |
| User metadata | Key/value pairs attached to an object | Not DB metadata that commits transactionally with PostgreSQL. |
| ETag/checksum | Storage/provider-level integrity info | ETag is **not always MD5**, especially with multipart/SSE. |
| Version ID | Version identifier when versioning is enabled | Delete markers/versioning can alter GET/LIST results. |
| Presigned URL | Signed capability URL with expiry for a specific operation | URL is sensitive; never log or leak to another tenant. |

### 2.2. What You Can and Cannot Infer from a Successful `putObject`

Once `S3Client.putObject` returns successfully, the adapter has proof the provider/storage server **accepted the operation under its protocol and policies**. That alone does not prove:

- PostgreSQL metadata has committed.
- A CDN/cache sees the new content.
- Antivirus/scan/thumbnail pipelines have finished processing.
- The object is accessible or blocked across tenants.
- Production lifecycle, replication, backup, or encryption are configured properly.
- The object will remain readable forever regardless of retention/cleanup/quotas.

Modern AWS S3 provides strong consistency guarantees for PUT/GET/LIST across common operations, yet **you must not assume every S3-compatible implementation or every CDN/cache/replication component shares identical behavior**. A test should specify the exact service and consistency layer under test instead of blindly sprinkling `Thread.sleep` after every PUT.

## 3. Two Isolation Models: Dedicated Buckets vs. Dedicated Prefixes

```mermaid
flowchart TB
    T["Test suite / Application"] --> C["Real S3Client"]
    C --> B1[("Dedicated bucket: it-suite-A")]
    C --> B2[("Dedicated bucket: it-suite-B")]
    C --> B3[("Shared bucket: it-shared")]
    B3 --> P1["prefix runs/run-A/..."]
    B3 --> P2["prefix runs/run-B/..."]
    P1 --> TA["tenant-1 objects"]
    P1 --> TB["tenant-2 objects"]
```

### 3.1. Dedicated Bucket per Suite or Test Class

Example:

```text
it-documents-ci-a8d9a
it-documents-ci-b712c
```

Pros: clear resource boundary, easy to attach distinct policies/retention, safe to delete the whole bucket on teardown. Cons: creating many buckets incurs overhead/quotas; on AWS bucket names must follow naming rules and be globally/namespace-unique; buckets are not meant to be spun up infinitely per test method.

Usually sensible: **one bucket per suite, class, or CI run**, with distinct prefixes underneath per test case. With ephemeral MinIO Testcontainers, one dedicated bucket per class also cleanly avoids colliding with other projects' data.

### 3.2. Shared Bucket with Dedicated Prefixes per Run or Tenant

Example:

```text
Bucket: it-documents

runs/run-a1/tenants/tenant-a/files/<UUID>
runs/run-a1/tenants/tenant-b/files/<UUID>
runs/run-b7/tenants/tenant-a/files/<UUID>
```

Pros: fewer bucket creations, easy parallel isolation via unique keys, matches production deployments using a single bucket. Cons: all objects live in the **same bucket**; permissions/lifecycle/quotas demand careful configuration; an unbounded list/delete command can wipe another scope's region.

**Prefixes must include proper delimiters.** Filtering by `tenants/a` can match `tenants/abc`; `tenants/a/` prevents that prefix collision. Better still, construct keys from validated UUIDs or server IDs rather than raw filenames or tenant IDs from requests.

### 3.3. Security Distinction: Prefixes Do Not Enforce Access Control

`getObject(bucket, key)` using MinIO root credentials can read **any key** in the bucket regardless of prefix. Therefore:

- Key naming provides **logical separation** and prevents accidental collisions.
- IAM/bucket policies or application authorization enforce **access control**.
- On Amazon S3, `s3:GetObject`/`PutObject` policies must scope object-resource ARNs by prefix; `s3:prefix` conditions apply mainly to `ListBucket`, so a list condition never proves `GetObject` is restricted.
- Without server-side bucket policies in local tests, a test using root credentials **cannot conclude production IAM is secure**.

| Goal | Appropriate Test Level |
| --- | --- |
| Verify adapter targets right bucket/prefix | S3-compatible server integration test. |
| Verify tenant A cannot read tenant B's key **via app** | API/service authorization + real storage adapter. |
| Verify tenant A's IAM role cannot read tenant B's object | Test with restricted credentials + bucket/IAM policies or AWS test account. |
| Verify AWS bucket policies, SSE-KMS, Object Lock | Cloud-specific integration/policy-as-code checks; MinIO cannot prove all AWS behaviors. |

## 4. Choosing the Right Test Boundary

| Layer | Kept Real | Replaced | What You Can Claim |
| --- | --- | --- | --- |
| Unit service | Service logic | `ObjectStorageGateway` via Mockito | Use case intends to call storage; no real object bytes. |
| Client component test | Key builder/SDK adapter | Mock HTTP protocol or custom S3 client mock | Request construction; no object server needed. |
| Object storage integration test | Storage adapter + AWS SDK v2 + HTTP S3 | Real AWS via MinIO/Testcontainers | PUT/GET/HEAD/LIST/DELETE, bytes, keys, metadata against local S3-compatible endpoint. |
| Full API/storage test | Controller, auth, service, DB/S3 adapters | Cloud storage via MinIO | Real HTTP upload/download, auth, DB metadata, and object storage interaction. |
| Cloud integration/contract | IAM, bucket config, AWS S3, KMS/region | Production resources via test environment | AWS-specific policies/behavior in a test account. |

**MinIO is an S3-compatible implementation**, not a 1:1 AWS clone. Features such as SSE-KMS, bucket-owner-enforced ACLs, cross-region replication, versioned delete semantics, advanced IAM condition keys, or presigned URLs behind proxies need dedicated tests when the system relies on them.

A test suite should have many fast MinIO cases and fewer targeted cloud/contract cases in a controlled sandbox. Never hit production AWS just to verify simple JSON metadata.

## 5. Illustrative Business Contract

A file service provides:

```text
upload(tenantId, fileId, bytes, contentType)
    -> stores object at <namespace>/tenants/<tenantId>/files/<fileId>

download(tenantId, fileId)
    -> returns exact uploaded bytes or not-found error

head(tenantId, fileId)
    -> verifies Content-Type, size, user metadata

listKeys(tenantId)
    -> only keys under that tenant's prefix within namespace

delete(tenantId, fileId)
    -> deletes object belonging to the right tenant/prefix
```

IDs are application-issued/validated `UUID`s. Never use raw `originalFilename` to form keys. Original filenames may contain `../`, unusual Unicode, `/` characters, whitespace, or sensitive text; keep validated filenames strictly in **business metadata**, never turning them into storage access paths.

### 5.1. Key Conventions and Safety Principles

Example:

```text
namespace = it/run-df41/
tenantId  = 35b03b39-1f23-4db1-a641-7cfc14fb950c
fileId    = 3eaed2e4-ae17-4c81-a806-cf3a5397331e

key = it/run-df41/tenants/35b03b39-1f23-4db1-a641-7cfc14fb950c/
      files/3eaed2e4-ae17-4c81-a806-cf3a5397331e
```

In practice the key is **a single contiguous string**; the line break above is for readability. Bucket and key names must adhere to the object store's naming rules. Pattern:

- Namespace comes from trusted application/test-harness configuration.
- Tenant ID is a UUID, never accepted arbitrarily from HTTP query params.
- File ID is a unique UUID preventing cross-test collisions.
- Never infer file types solely from extensions; `Content-Type` may be spoofed by clients and requires policy-driven validation/scanning.
- Never allow unauthorized user input to control bucket, root prefix, or endpoint.

## 6. Configuring AWS SDK for Java v2 for Object Storage

Examples use `software.amazon.awssdk:s3` (AWS SDK for Java v2) with synchronous `S3Client`. The adapter sends real requests to an S3-compatible endpoint.

### 6.1. Spring Bean Configuration Separating Endpoint, Bucket, and Credentials

```java
import java.net.URI;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

import software.amazon.awssdk.auth.credentials.AwsBasicCredentials;
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.s3.S3Client;

@Configuration(proxyBeanMethods = false)
public class ObjectStorageConfiguration {

    @Bean(destroyMethod = "close")
    S3Client s3Client(Environment env) {
        return S3Client.builder()
                .endpointOverride(URI.create(env.getRequiredProperty(
                        "storage.endpoint")))
                .region(Region.of(env.getRequiredProperty(
                        "storage.region")))
                .credentialsProvider(
                        StaticCredentialsProvider.create(
                                AwsBasicCredentials.create(
                                        env.getRequiredProperty(
                                                "storage.access-key"),
                                        env.getRequiredProperty(
                                                "storage.secret-key"))))
                .forcePathStyle(true)
                .build();
    }

    @Bean
    ObjectStorageGateway objectStorageGateway(
            S3Client s3,
            Environment env) {
        return new ObjectStorageGateway(
                s3,
                env.getRequiredProperty("storage.bucket"),
                env.getRequiredProperty("storage.namespace"));
    }
}
```

**Why `forcePathStyle(true)`?** With virtual-hosted-style hostnames, the SDK builds URLs like `bucket.example.test`. Against MinIO Testcontainers at `http://localhost:<port>`, path-style `/bucket/key` lets the SDK target the endpoint without wildcard DNS or TLS certificates for bucket subdomains. On real AWS, addressing style depends on region, endpoint, and policy; never infer from test config that every production endpoint needs `forcePathStyle`.

`StaticCredentialsProvider` here serves **test fixtures**. In AWS production, prefer least-privilege IAM roles, workload identity, or the default credential chain instead of hardcoding permanent access keys in source. Tests should prove test endpoints and synthetic keys are injected rather than silently inheriting a developer's local AWS profile.

### 6.2. Storage Gateway Building Keys from Trusted Identifiers

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;

import software.amazon.awssdk.core.ResponseBytes;
import software.amazon.awssdk.core.sync.RequestBody;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.DeleteObjectRequest;
import software.amazon.awssdk.services.s3.model.GetObjectRequest;
import software.amazon.awssdk.services.s3.model.GetObjectResponse;
import software.amazon.awssdk.services.s3.model.HeadObjectRequest;
import software.amazon.awssdk.services.s3.model.ListObjectsV2Request;
import software.amazon.awssdk.services.s3.model.ListObjectsV2Response;
import software.amazon.awssdk.services.s3.model.PutObjectRequest;

public final class ObjectStorageGateway {

    private final S3Client s3;
    private final String bucket;
    private final String root;

    public ObjectStorageGateway(
            S3Client s3, String bucket, String namespace) {
        this.s3 = Objects.requireNonNull(s3);
        if (bucket == null || bucket.isBlank()) {
            throw new IllegalArgumentException("bucket required");
        }
        if (namespace == null || namespace.isBlank()
                || namespace.startsWith("/")
                || namespace.contains("..")
                || namespace.contains("//")) {
            throw new IllegalArgumentException(
                    "unsafe namespace");
        }
        this.bucket = bucket;
        this.root = namespace.endsWith("/")
                ? namespace : namespace + "/";
    }

    private String tenantPrefix(UUID tenantId) {
        Objects.requireNonNull(tenantId);
        return root + "tenants/" + tenantId + "/";
    }

    public String key(UUID tenantId, UUID fileId) {
        Objects.requireNonNull(fileId);
        return tenantPrefix(tenantId) + "files/" + fileId;
    }

    public void upload(
            UUID tenantId, UUID fileId,
            byte[] bytes, String contentType) {
        Objects.requireNonNull(bytes);
        if (bytes.length == 0 || bytes.length > 2_000_000) {
            throw new IllegalArgumentException(
                    "file size outside demo limit");
        }
        if (contentType == null || contentType.isBlank()) {
            throw new IllegalArgumentException(
                    "content type required");
        }

        String objectKey = key(tenantId, fileId);
        PutObjectRequest put = PutObjectRequest.builder()
                .bucket(bucket)
                .key(objectKey)
                .contentType(contentType)
                .metadata(Map.of(
                        "tenant-id", tenantId.toString()))
                .build();

        s3.putObject(put, RequestBody.fromBytes(bytes));
    }

    public byte[] download(UUID tenantId, UUID fileId) {
        ResponseBytes<GetObjectResponse> response =
                s3.getObjectAsBytes(
                        GetObjectRequest.builder()
                                .bucket(bucket)
                                .key(key(tenantId, fileId))
                                .build());
        return response.asByteArray();
    }

    public void delete(UUID tenantId, UUID fileId) {
        s3.deleteObject(DeleteObjectRequest.builder()
                .bucket(bucket)
                .key(key(tenantId, fileId))
                .build());
    }

    public List<String> listKeys(UUID tenantId) {
        List<String> result = new ArrayList<>();
        String continuation = null;
        do {
            var request = ListObjectsV2Request.builder()
                    .bucket(bucket)
                    .prefix(tenantPrefix(tenantId));
            if (continuation != null) {
                request.continuationToken(continuation);
            }
            ListObjectsV2Response page =
                    s3.listObjectsV2(request.build());
            page.contents().forEach(object ->
                    result.add(object.key()));
            continuation = page.nextContinuationToken();
        } while (continuation != null);
        return result;
    }
}
```

This is an **illustrative adapter with a simple size limit**, not a full production upload system. Large files need streaming/multipart and API upload limits, checksum/virus scanning, content sniffing, retry policies, timeouts, and memory control. `getObjectAsBytes` loads the entire object into RAM; never use it for gigabyte videos or files.

Key takeaways of the adapter:

1. **Bucket** is injected from configuration, never taken directly from requests.
2. **Key** is built from trusted namespace, tenant ID, and file ID (UUIDs).
3. `upload` sends real bytes via AWS SDK along with `Content-Type` and user metadata.
4. `download` retrieves real bytes from storage rather than stubbed mock values.
5. `listKeys` uses a **trailing-slash prefix** and continuation tokens so later pages are never dropped.
6. `delete` builds keys strictly within the tenant namespace the caller is authorized to mutate.

**Authorization boundary:** `ObjectStorageGateway` here is a persistence adapter; it does not check whether the caller belongs to the passed `tenantId`. The API/service must derive `tenantId` from the authenticated principal or verify permission before calling it. If users can supply an arbitrary `tenantId` to an unchecked method, key naming **will not block** cross-tenant access.

### 6.3. What to Verify with HEAD

`HEAD` fetches object metadata without downloading the body. AWS SDK:

```java
var head = s3.headObject(HeadObjectRequest.builder()
        .bucket(bucket)
        .key(gateway.key(tenantId, fileId))
        .build());

assertThat(head.contentType())
        .isEqualTo("application/pdf");
assertThat(head.contentLength())
        .isEqualTo(pdfBytes.length);
assertThat(head.metadata())
        .containsEntry("tenant-id", tenantId.toString());
```

This snippet assumes `s3` and `gateway` are real test clients/beans and `pdfBytes` is a fixture. **Do not treat a successful HEAD as proof that bytes are intact:** to verify content integrity, download and compare byte arrays or checksums per contract.

Never assume `eTag` equals the file's MD5. With multipart uploads, SSE, and certain implementations, ETag may not be MD5; for strong integrity, use dedicated checksum fields or compute SHA-256 on **read-back bytes** and compare against expected values per contract.

## 7. Standing Up MinIO with Testcontainers and Spring TestContext

Setup goal: each test suite owns a local object storage instance, a dedicated bucket, and a UUID-scoped namespace; Spring constructs the real `S3Client` with the container's endpoint and credentials **before** initializing the adapter.

### 7.1. Required Dependencies

The examples below require project-compatible library versions:

| Component | Dependency / Capability | Role |
| --- | --- | --- |
| AWS SDK for Java v2 | `software.amazon.awssdk:s3` | HTTP S3 client, request/response, signing. |
| Spring Framework Test / JUnit 5 | `spring-test`, `spring-junit-jupiter`, and JUnit Jupiter | Spring TestContext / `@DynamicPropertySource`. |
| Testcontainers | Core and JUnit Jupiter integration | Starts MinIO inside Docker. |
| AssertJ | `assertj-core` or via test starter | Assertions for bytes/metadata/errors. |
| MinIO image | Pinned/CI-approved `minio/minio` tag | S3-compatible test server. |

If Spring Boot manages versions via a BOM/starter, use compatible coordinates; never mix random versions of Testcontainers, AWS SDK, and Docker images and blame startup failures on the storage adapter.

**Note:** MinIO may change image distribution, tags, or health endpoints across releases; examples use an illustrative tag **confirmed by the team to exist in CI's image registry/mirror**. In real builds, pin tested digests/tags instead of `latest` so environments never shift unexpectedly.

### 7.2. Test Harness: Container, Bucket, and Dynamic Properties

```java
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.UUID;

import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import software.amazon.awssdk.auth.credentials.AwsBasicCredentials;
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.CreateBucketRequest;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Testcontainers
@SpringJUnitConfig(classes = ObjectStorageConfiguration.class)
class ObjectStorageIntegrationTest {

    private static final String ACCESS = "local-minio-user";
    private static final String SECRET = "local-minio-password-123";

    private static final String BUCKET =
            "it-documents-" + UUID.randomUUID();

    private static final String NAMESPACE =
            "runs/" + UUID.randomUUID() + "/";

    @Container
    static final GenericContainer<?> minio =
            new GenericContainer<>(
                    DockerImageName.parse(
                        "minio/minio:RELEASE.2024-06-13T22-53-53Z"))
                    .withEnv("MINIO_ROOT_USER", ACCESS)
                    .withEnv("MINIO_ROOT_PASSWORD", SECRET)
                    .withCommand("server", "/data")
                    .withExposedPorts(9000)
                    .waitingFor(Wait.forHttp(
                            "/minio/health/ready").forPort(9000));

    static String endpoint() {
        return "http://" + minio.getHost() + ":"
                + minio.getMappedPort(9000);
    }

    static S3Client bootstrapClient() {
        return S3Client.builder()
                .endpointOverride(URI.create(endpoint()))
                .region(Region.US_EAST_1)
                .credentialsProvider(
                        StaticCredentialsProvider.create(
                                AwsBasicCredentials.create(
                                        ACCESS, SECRET)))
                .forcePathStyle(true)
                .build();
    }

    @DynamicPropertySource
    static void storageProperties(DynamicPropertyRegistry registry) {
        registry.add("storage.endpoint",
                ObjectStorageIntegrationTest::endpoint);
        registry.add("storage.region", () -> "us-east-1");
        registry.add("storage.access-key", () -> ACCESS);
        registry.add("storage.secret-key", () -> SECRET);
        registry.add("storage.bucket", () -> BUCKET);
        registry.add("storage.namespace", () -> NAMESPACE);
    }

    @BeforeAll
    static void createBucket() {
        // Static @Container is started by the Testcontainers extension
        // before JUnit @BeforeAll creates the bucket.
        try (S3Client setup = bootstrapClient()) {
            setup.createBucket(CreateBucketRequest.builder()
                    .bucket(BUCKET)
                    .build());
        }
    }

    @Autowired S3Client s3;
    @Autowired ObjectStorageGateway storage;

    // @Test methods from Sections 8 through 10 go here.
}
```

**Why not hardcode the port?** `getMappedPort(9000)` retrieves the dynamic host port allocated by Docker/Testcontainers so concurrent CI jobs do not fight over `localhost:9000`. `minio.getHost()` is not always `localhost` in specialized Docker setups; use the Testcontainers helper.

**Why a random bucket?** Valid bucket names use lowercase letters, digits, hyphens, and a UUID, avoiding collisions with other suites. On real AWS, bucket naming and ownership have global/account rules; here we are testing against an isolated MinIO instance.

**Why a random namespace if the bucket is already random?** Because this lesson also verifies **dedicated prefixes**, matching how production often shares one bucket. For test isolation, bucket + namespace + tenant UUID/file UUID establish crisp separation layers.

**Testcontainers and Spring lifecycle note:** static `@Container` belongs to the Testcontainers JUnit extension lifecycle; `@DynamicPropertySource` registers suppliers resolved when the context builds client beans; `@BeforeAll` creates the bucket before test methods invoke the adapter. When customizing lifecycles or reusing cached Spring contexts across classes, make sure endpoints never point at a stopped container. Use dedicated contexts or `@DirtiesContext` intentionally if needed.

`@SpringJUnitConfig` here loads only the storage Spring configuration, **not the entire Spring Boot application**. It tests client wiring and real S3 I/O with minimal dependencies. To test HTTP controllers, security, and DB metadata, use `@SpringBootTest` in a broader integration test.

### 7.3. Real Server, Real Client, No Mocked Adapter

In this harness:

- `S3Client` is the real AWS SDK implementation.
- `ObjectStorageGateway` is the real bean containing key/bucket/metadata logic.
- MinIO is an object storage server running in a container over the S3 protocol.
- `@DynamicPropertySource` ensures calls target the local endpoint.
- Object bytes and metadata live in the suite's independent storage instance.

Never use `@MockitoBean S3Client` or `@MockBean ObjectStorageGateway` and claim you tested object upload/download; both remove the exact boundary under test.

## 8. Testing Upload → Download: Byte-Level Integrity and Metadata

The first test must not merely assert `storage.upload(...)` does not throw. You must **read back from the object store** and compare bytes.

### 8.1. Binary Fixture Including Non-UTF-8 Bytes

```java
@Test
void uploadsBinaryObjectAndReadsBackExactly() {
    UUID tenantId = UUID.randomUUID();
    UUID fileId = UUID.randomUUID();

    // Binary bytes; the test does not assume files are text.
    byte[] content = new byte[]{
            0x25, 0x50, 0x44, 0x46, 0x00,
            (byte) 0xFF, (byte) 0x80, 0x01, 0x7F
    };

    storage.upload(
            tenantId, fileId,
            content, "application/pdf");

    byte[] downloaded =
            storage.download(tenantId, fileId);
    assertThat(downloaded).containsExactly(content);

    String expectedKey = NAMESPACE
            + "tenants/" + tenantId
            + "/files/" + fileId;

    assertThat(storage.key(tenantId, fileId))
            .isEqualTo(expectedKey);

    var head = s3.headObject(builder -> builder
            .bucket(BUCKET)
            .key(expectedKey));

    assertThat(head.contentLength())
            .isEqualTo(content.length);
    assertThat(head.contentType())
            .isEqualTo("application/pdf");
    assertThat(head.metadata())
            .containsEntry("tenant-id", tenantId.toString());
}
```

Conclusions we can draw:

1. The Java adapter constructs the bucket and key under the configured namespace.
2. AWS SDK transmits bytes to real MinIO over HTTP S3.
3. The object can be read back **byte-for-byte**, including `0xFF`/`0x80`.
4. `Content-Type`, `Content-Length`, and user metadata were accepted and returned by the object server.

The sequence `0x25 0x50 0x44 0x46` resembles a PDF header, yet **is not a valid PDF file**. This fixture verifies byte integrity only; if the system parses or scans PDFs, use a real valid PDF fixture in those tests.

**Note:** if the adapter compresses or encrypts data before storing, testing wire bytes requires calling direct SDK `getObject`/`getObjectAsBytes`; `storage.download` may decompress/decrypt and therefore prove only the business round-trip. Since the illustrative adapter applies no transformation, comparing input and download verifies stored object bytes.

### 8.2. Verifying Checksum Independently of ETag

When binary integrity matters, compute SHA-256 on both the original and read-back bytes:

```java
import java.security.MessageDigest;

byte[] before = MessageDigest
        .getInstance("SHA-256")
        .digest(content);
byte[] after = MessageDigest
        .getInstance("SHA-256")
        .digest(storage.download(tenantId, fileId));

assertThat(after).containsExactly(before);
```

This snippet requires the test method to declare `throws Exception` or handle `NoSuchAlgorithmException`. Exact byte comparison remains the strongest direct assertion for small test files. SHA-256 shines when verifying streaming/large files by digest without holding two copies in RAM.

Never simply compare `ETag` to MD5; AWS S3 multipart uploads and/or encryption can make ETag differ from MD5. When using checksum APIs such as `ChecksumSHA256`, understand the exact checksum header and SDK behavior for your provider/version before asserting.

### 8.3. Integrity Also Covers Size

Tests should catch bugs such as:

- Truncated bodies from incomplete `InputStream` reads.
- Converting bytes to `String` and re-encoding, corrupting binary data.
- Wrong `Content-Length` causing the server to read too few bytes.
- Calling `getObjectAsBytes` on large files and exhausting RAM.
- Files overwritten due to file ID/key collisions.

For large files, stream via `InputStream`/`FileChannel`, `RequestBody.fromInputStream` with exact content length, or S3 multipart/transfer manager; close streams in `try-with-resources` and test failure/cleanup paths. Never copy a 1 KB `byte[]` test pattern directly onto multi-GB video uploads.

## 9. Testing LIST by Prefix: No Tenant Leakage and No Dropped Keys

### 9.1. Two Tenants in the Same Bucket

```java
@Test
void listingOneTenantNeverIncludesOtherTenantKeys() {
    UUID tenantA = UUID.randomUUID();
    UUID tenantB = UUID.randomUUID();

    UUID a1 = UUID.randomUUID();
    UUID a2 = UUID.randomUUID();
    UUID b1 = UUID.randomUUID();

    byte[] file = "fixture".getBytes(
            StandardCharsets.UTF_8);
    storage.upload(tenantA, a1, file, "text/plain");
    storage.upload(tenantA, a2, file, "text/plain");
    storage.upload(tenantB, b1, file, "text/plain");

    assertThat(storage.listKeys(tenantA))
            .containsExactlyInAnyOrder(
                    storage.key(tenantA, a1),
                    storage.key(tenantA, a2));

    assertThat(storage.listKeys(tenantB))
            .containsExactly(storage.key(tenantB, b1));
}
```

Because `tenantA`/`tenantB` use fresh UUIDs per method, the test cannot pass due to leftover objects from another suite. Bucket and namespace can be shared across the **class**, while the prefix isolates each tenant cleanly.

**What this does not yet prove:** real IAM permissions blocking tenant A from calling S3 `GetObject` directly on tenant B's key. In this test, root credentials remain authorized; this assertion proves `listKeys` applies the right prefix, not storage-level access control.

### 9.2. Do Not Confuse One Page of `ListObjectsV2` with a Complete Listing

Object storage paginates LIST results. A single `listObjectsV2` call does not guarantee returning every object in a bucket or prefix. The adapter in Section 6 loops over `nextContinuationToken` until all pages are consumed.

To actively test pagination, create **more objects than a single provider page returns** or provide an adapter option/harness with a small `maxKeys` and assert all keys are collected. For example, test an adapter variant configured with page size = 2:

```text
Given: prefix contains 5 objects
List page 1: 2 keys, continuation token A
List page 2: 2 keys, continuation token B
List page 3: 1 key, no continuation
Then: returned keys = 5 unique keys; none missing or duplicated
```

If you create only three objects by default, MinIO/AWS S3 will return all three in one page, leaving pagination **untested**. Never hardcode the assumption "one list response = all objects" in production code.

### 9.3. Prefix Collisions and Delimiters

A filter:

```text
prefix = tenants/team-1
```

can match:

```text
tenants/team-1/files/abc
tenants/team-10/files/xyz
```

If your convention scopes tenants by path segment, use:

```text
prefix = tenants/team-1/
```

In our illustrative adapter, tenant IDs are UUIDs and `tenantPrefix(...)` always ends with `/`. That lowers key-collision risk, yet **does not replace** service-level tenant authentication and authorization.

### 9.4. Dedicated Namespace per CI Run

Even when sharing a bucket:

```text
runs/ci-109/classes/StorageIT/...
runs/ci-110/classes/StorageIT/...
```

tests can still list within their run-specific prefix. However, keep cleanup lifecycles clear, especially in cloud sandboxes: a `LIST` under `runs/` must never be used to wipe data across multiple active pipelines.

## 10. Testing DELETE, NOT FOUND, and Idempotency

### 10.1. Deleting the Right Object Within a Namespace

```java
@Test
void deletingOneFileDoesNotDeleteAnotherTenantFile() {
    UUID tenantA = UUID.randomUUID();
    UUID tenantB = UUID.randomUUID();
    UUID a = UUID.randomUUID();
    UUID b = UUID.randomUUID();
    byte[] content = "binary-data".getBytes(
            StandardCharsets.UTF_8);

    storage.upload(tenantA, a, content, "application/octet-stream");
    storage.upload(tenantB, b, content, "application/octet-stream");

    storage.delete(tenantA, a);

    assertThat(storage.listKeys(tenantA)).isEmpty();
    assertThat(storage.download(tenantB, b))
            .containsExactly(content);
}
```

What to guard against: deleting one of tenant A's files must not wipe the bucket, shared prefix, or tenant B's object. Standard `DeleteObject` by key in S3 is idempotent in its end state (removing the current object); when **versioning** is enabled, delete may insert a delete marker while older versions remain, requiring dedicated retention/versioning tests.

### 10.2. Nonexistent Objects

```java
import software.amazon.awssdk.services.s3.model.S3Exception;

@Test
void downloadingMissingFileIsNotSilentlySuccessful() {
    UUID tenant = UUID.randomUUID();
    UUID unknownFile = UUID.randomUUID();

    assertThatThrownBy(() ->
            storage.download(tenant, unknownFile))
            .isInstanceOf(S3Exception.class)
            .satisfies(error -> {
                S3Exception s3Error = (S3Exception) error;
                assertThat(s3Error.statusCode()).isEqualTo(404);
            });
}
```

At the lowest adapter layer, the SDK may throw `NoSuchKeyException` (a subclass of `S3Exception`) or a 404 `S3Exception` depending on operation/provider. The API/service layer should map missing files per contract, typically `404 Not Found`. **Never equate every object-storage `403` with `404` without an explicit security policy and clear conditions**, as `403` may indicate misconfigured IAM or bucket policies.

### 10.3. Repeated Deletion and Verifying Final State

```java
storage.delete(tenantId, fileId);
storage.delete(tenantId, fileId);

assertThat(storage.listKeys(tenantId))
        .doesNotContain(storage.key(tenantId, fileId));
```

This test applies to unversioned buckets per the fixture setup. On versioned buckets, verify delete markers, `versionId`, deleting a specific version, and retention/object lock in dedicated tests. A delete request does not necessarily destroy every byte across all versions.

### 10.4. HEAD 404 Does Not Always Reveal the Root Cause

A `HEAD` request may fail without a detailed response body. Depending on permissions, a missing object may surface as `403` instead of `404` (for instance when the principal lacks `ListBucket` on AWS). With MinIO root tests, you typically see `404` for missing objects; **never infer AWS IAM 403/404 behavior solely from MinIO root**. Run negative permission tests with restricted principals.

## 11. Tenant Separation: Test API Behavior and Storage Policies Separately

A common security mistake is sharing one bucket with tenant-prefixed keys and assuming data is protected. In reality there are **two boundaries**:

```mermaid
flowchart LR
    USER["Authenticated caller"] --> AUTH["API: verify tenant / file permission"]
    AUTH --> STORE["StorageGateway: build namespaced key"]
    STORE --> SDK["AWS SDK S3Client"]
    SDK --> MINIO[("MinIO / S3 bucket")]
    IAM["Bucket/IAM policy"] -.-> SDK
```

1. **Application authorization:** is the caller allowed to access that tenant's file? Usually checks authenticated subject, tenant membership, document ownership, and state (e.g., unscanned files cannot be downloaded yet).
2. **Storage authorization:** what may the application's storage credentials do on the bucket/key? Should follow least privilege and block cross-tenant access where supported by the storage identity model.

### 11.1. Never Trust a Tenant ID from the Request

Example download service method:

```java
import java.util.UUID;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.Authentication;

public byte[] downloadForUser(
        Authentication caller,
        UUID requestedTenantId,
        UUID fileId) {

    if (!tenantAccessPolicy.canRead(
            caller, requestedTenantId, fileId)) {
        throw new AccessDeniedException(
                "Not allowed to read this file");
    }

    return storage.download(requestedTenantId, fileId);
}
```

This snippet assumes `tenantAccessPolicy` and `storage` are real injected dependencies where the policy queries appropriate tenant/ownership records. It is an **illustrative authorization-boundary snippet**, not a complete standalone class. Never trust `requestedTenantId` without verifying caller authorization.

When tokens carry a verified tenant claim, services should derive the tenant from the security context rather than trusting arbitrary headers or path variables. Always test valid tokens attempting to read a `fileId` owned by another tenant.

### 11.2. Application-Layer Authorization Matrix

| Caller | File | Desired API Result | What to Verify |
| --- | --- | --- | --- |
| User A, tenant A, read permission | File A | HTTP 200 + bytes | Exact content and owner/tenant. |
| User A, tenant A, no read permission | File A | 403 or 404 per contract | No leaked bytes or sensitive metadata. |
| User A, tenant A | File B owned by tenant B | 403 or 404 per contract | Never queries tenant B's key. |
| Unauthenticated user | File A | 401 on Bearer API | No presigned URL issued, no download. |
| User with upload but not delete permission | File A | 403 on DELETE | File remains intact after request. |
| User A requests listing | Bucket holds files A and B | Sees only file A | Authorization applied before listing. |

When testing **API-level authorization**, keep Spring Security filters, services, and persistence in scope. `@WithMockUser` simulates identity; to verify real JWT signatures, send signed Bearer tokens through the real security filter and decoder. Do not elevate upload/download test results into proof of the entire authentication flow if the security context itself was mocked.

**Prevent leaks via error messages:** an API may return `404` instead of `403` for unauthorized resources to prevent existence probing. Enforce and test that rule consistently while preserving real internal IAM errors in secured logs.

### 11.3. IAM/Policy Tests Cannot Rely Solely on MinIO Root Credentials

The tests in Section 9 run as `MINIO_ROOT_USER`, which has full access across the MinIO instance. That proves **key/prefix construction logic**, not that tenant A is blocked from reading prefix B directly.

When storage-layer policy verification is required:

- Create **restricted principals/credentials** in local MinIO (if its policy engine supports the required features) or an AWS sandbox account.
- Grant `ListBucket` scoped to the right prefix and `GetObject`/`PutObject`/`DeleteObject` scoped to the object-resource prefix.
- Assert principal A can read object A yet cannot `GetObject` object B; verify via raw SDK calls, not only through a service that blocks earlier.
- Verify provider-accurate `403`/denied responses rather than collapsing denials into missing objects.
- On AWS, test IAM roles, bucket policies, KMS key policies, SCPs, and ACLs/object ownership if used; a syntactically valid policy can still be overridden by an explicit deny elsewhere.

**Accurate conclusion:** "Our application integration test does not list tenant B's keys" is different from "IAM role A is blocked by the storage backend from reading tenant B's keys." Both are valuable, and neither replaces the other.

## 12. Persisting Objects and PostgreSQL Metadata: No Automatic Atomic Transaction

Many systems store metadata in a `documents` table:

```sql
CREATE TABLE documents (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    bucket_name VARCHAR(255) NOT NULL,
    object_key TEXT NOT NULL,
    content_type VARCHAR(200) NOT NULL,
    size_bytes BIGINT NOT NULL,
    status VARCHAR(30) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (bucket_name, object_key)
);
```

Object bytes reside in S3/MinIO; PostgreSQL tracks business linkage. These two systems do not share a transaction manager by default.

### 12.1. Why `@Transactional` Does Not Cover S3

```mermaid
sequenceDiagram
    participant API as Upload service
    participant PG as PostgreSQL
    participant S3 as Object storage
    API->>PG: BEGIN
    API->>S3: PUT object
    S3-->>API: 200/accepted
    API->>PG: INSERT documents
    Note over API,PG: DB insert fails/rolls back
    PG-->>API: ROLLBACK
    Note over S3: Object already stored, does not roll back
```

`@Transactional` on a Spring service manages the configured JDBC/JPA transaction; **it does not enlist an S3 object PUT into the PostgreSQL transaction**. If S3 PUT succeeds and the DB insert fails, the object becomes an orphan. If DB metadata commits first and S3 PUT fails, the document row points to a nonexistent object.

Therefore, tests must specify **intermediate states and compensation/recovery policies**, rather than checking only happy-path row and object creation.

### 12.2. The PENDING → AVAILABLE / FAILED State Model

One strategy:

```text
1. In a separate DB transaction: INSERT document status=PENDING.
2. PUT object to S3 at the designated key.
3. In a separate DB transaction: mark AVAILABLE, storing size/contentType/checksum.
4. If PUT fails: mark FAILED / allow retry.
5. If PUT succeeds yet DB update fails:
   retry marking AVAILABLE or enqueue reconciliation/compensation.
6. Return download links/files only when document status=AVAILABLE.
```

```mermaid
stateDiagram-v2
    [*] --> PENDING: metadata committed
    PENDING --> AVAILABLE: PUT succeeded + metadata verified
    PENDING --> FAILED: unrecoverable PUT failure
    PENDING --> RETRYING: transient storage error
    RETRYING --> AVAILABLE: retry succeeded
    RETRYING --> FAILED: retry policy exhausted
    AVAILABLE --> DELETING: delete requested
    DELETING --> DELETED: object deleted + metadata finalized
    DELETING --> RETRYING_DELETE: transient delete error
    RETRYING_DELETE --> DELETED: retry succeeded
```

**Note:** `PENDING`/`RETRYING` may be valid transient states; if immediate completion is not guaranteed, the API can return `202` with a job ID instead of promising the file is already ready. Another pattern uploads the object first, then commits metadata and runs orphan cleanup; choose based on business semantics and risk ordering.

### 12.3. Integration Tests Must Cover Failure Paths

| Fault Injection | Possible Post-Operation State | Required Assertions |
| --- | --- | --- |
| S3 PUT fails before storing object | DB row PENDING/FAILED per policy | Never falsely AVAILABLE; clear retry/timeout handling. |
| S3 PUT succeeds, DB update/commit fails | Object exists, DB not AVAILABLE | Compensation/reconciliation handles it; never serve links for uncommitted metadata. |
| DB metadata commits, S3 DELETE fails | Row may be DELETING, object remains | Bounded cleanup retries; never deletes another tenant's object. |
| S3 DELETE succeeds, DB update fails | Object gone, row still DELETING | Idempotent retry or reconciliation eventually reaches DELETED. |
| Duplicate upload request with same file ID | Risk of overwrite/extra version | Idempotency key, conditional create, or duplicate rejection per contract. |
| Antivirus scan fails | Object bytes exist yet no link served | PENDING/QUARANTINED/REJECTED per policy; never serve unsafe files. |

Mocking `when(storage.upload(...))` to inject failures checks service choreography, yet **does not test real objects or metadata**. Deeper integration tests combine PostgreSQL Testcontainers and MinIO, inject DB constraint errors or controlled S3 faults, and inspect both stores.

### 12.4. Testing Terminal State with Bounded Waiting

When reconciliation or cleanup runs asynchronously, never write:

```java
Thread.sleep(5000);
assertThat(documentRepository.findById(id).get().status())
        .isEqualTo("AVAILABLE");
```

Use Awaitility with **explicit predicates**:

```java
await("document " + fileId + " available")
        .atMost(Duration.ofSeconds(20))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() -> {
            DocumentRow row =
                    documentRepository.findById(fileId)
                            .orElseThrow();
            assertThat(row.status())
                    .isEqualTo("AVAILABLE");
            assertThat(row.tenantId())
                    .isEqualTo(tenantId);
            assertThat(storage.download(tenantId, fileId))
                    .containsExactly(expectedBytes);
        });
```

This assumes `DocumentRow`/`documentRepository` exist in the real codebase and Awaitility assertions are imported. **Never invoke `upload` inside the polling callback**, since Awaitility re-runs it repeatedly. Fatal DB/schema/IAM misconfigurations should not be retried blindly; distinguish "state still converging" from setup errors to fail fast and diagnose cleanly.

For synchronous PUT/GET operations on MinIO without replication or caching, **do not sprinkle arbitrary `await` calls after every PUT**: if the storage API guarantees read-after-write, assert immediately. `await` makes sense only when **genuinely asynchronous steps** exist, such as scan jobs, thumbnailing, DB reconciliation, or CDN/cache propagation.

### 12.5. Avoid Test Transactions That Hide Commit Bugs

If a JUnit method is annotated with `@Transactional`, the test transaction rolls back at the end of the method, yet a successful object `PUT` **does not roll back with it**. Such tests leave orphan objects behind while rolling back the DB, polluting subsequent tests.

When testing commit workflows alongside object storage:

- Do not wrap the whole test in an outer transaction when you need to observe committed metadata.
- Invoke service beans through Spring proxies so `@Transactional` methods take effect.
- Use isolated file/tenant/run IDs.
- Track and clean up created objects even when assertions fail.
- Inspect state from an independent DB connection/transaction rather than reading uncommitted rows.

## 13. Overwrites, Versioning, and Key Contention

Object storage normally permits `PUT` to an existing key. If an application derives keys from `originalFilename` or non-unique business IDs, two requests can accidentally **overwrite bytes**.

### 13.1. Key Uniqueness and Idempotency

Options include:

- Server-generated UUID file IDs so every upload creates a distinct object.
- Business idempotency keys identifying one logical upload; retries with the same key enforce checksum/content policies to prevent mutating contents.
- Conditional creates via request headers such as `If-None-Match: *` when supported by provider/SDK for that operation, rejecting overwrites if the key already exists.
- Bucket versioning to preserve history alongside current-version selection and retention logic.

Never assume UUIDs alone solve everything: if a client retries an upload with a **new UUID**, it can create two objects for one business operation. The business layer needs idempotency records or stable request-to-fileId mappings.

### 13.2. Testing Overwrites per Contract

```text
Given: object key K contains bytes A.
When:  Upload bytes B to the same key K.
Then:
  If contract allows overwrite: GET current K returns B; metadata matches B.
  If contract forbids overwrite: second request is rejected,
                                 GET K still returns A.
  If versioning is enabled: verify versionId, current version, and
                            version access/rollback per policy.
```

Inspecting only the second PUT response is insufficient: follow up with GET/HEAD and, with versioning, inspect version listings/delete markers when required by the contract. Conditional HTTP/policy behavior can differ between MinIO and AWS, so test against the cloud target when relying on specific conditional semantics.

### 13.3. Do Not Use ETag as an Undefined Business Version

ETag varies across upload paths, multipart uploads, and encryption. For optimistic concurrency, explicitly define version/checksum/conditional headers at the proper layer and test them. Nor does a `version` column in PostgreSQL sync atomically with S3 version IDs; record, reconcile, and handle failures between both systems.

## 14. Presigned URLs: A Different Permission and Time Boundary

For large files, applications can return presigned URLs so browsers upload directly to object storage without proxying all bytes through the API:

```mermaid
sequenceDiagram
    participant U as Browser / Caller
    participant API as File API
    participant AUTH as Authorization service
    participant S3 as S3 / MinIO
    U->>API: POST request-upload(file metadata)
    API->>AUTH: Verify tenant/file permission
    AUTH-->>API: Allowed + scoped object key
    API-->>U: Presigned PUT URL (short-lived)
    U->>S3: PUT bytes using URL
    S3-->>U: Response
    U->>API: Complete upload(fileId)
    API->>S3: HEAD/Get checksum/validate
    API-->>U: AVAILABLE or PENDING_SCAN
```

**A presigned URL is a bearer capability**: anyone holding the unexpired URL can execute the signed method/key/headers. Never log it, never send it to another tenant, and never mistake "no Authorization header required" for uncontrolled public access. Permission to issue the URL must be verified **before signing**.

### 14.1. What to Test

| Test Case | Must Prove |
| --- | --- |
| Authorized caller requests presigned GET | URL uses right bucket/key, GET method, bounded TTL, and valid signature; downloads exact bytes. |
| Unauthorized caller | API rejects before signing URL; leaks no key/URL of another tenant. |
| Presigned PUT | Client uploads directly via URL with signed content headers; object holds exact bytes/type after PUT. |
| Tampering with signed key/method/headers | Storage rejects signature or invalid request per provider; verify S3-compatible behavior. |
| Expired URL | Provider rejects past expiry per clock policy; avoid long sleeps on every PR. |
| Complete-upload callback | API verifies object actually exists with valid size/checksum/owner before marking AVAILABLE. |
| Downloading unscanned file | Download link is denied/deferred per policy. |

### 14.2. Example Using `S3Presigner`

```java
import java.net.URI;
import java.time.Duration;

import software.amazon.awssdk.auth.credentials.AwsBasicCredentials;
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.s3.S3Configuration;
import software.amazon.awssdk.services.s3.presigner.S3Presigner;

try (S3Presigner presigner = S3Presigner.builder()
        .endpointOverride(URI.create(endpoint()))
        .region(Region.US_EAST_1)
        .credentialsProvider(
                StaticCredentialsProvider.create(
                        AwsBasicCredentials.create(
                                ACCESS, SECRET)))
        .serviceConfiguration(S3Configuration.builder()
                .pathStyleAccessEnabled(true)
                .build())
        .build()) {

    var presigned = presigner.presignGetObject(request ->
            request.signatureDuration(Duration.ofMinutes(5))
                    .getObjectRequest(get -> get
                            .bucket(BUCKET)
                            .key(storage.key(tenantId, fileId))));

    URI uri = presigned.url().toURI();
    // Use an HTTP client without AWS credentials to GET the URI.
    // Assert status 200 and bytes matching the fixture.
}
```

This snippet assumes execution inside a test class providing `endpoint()`/`ACCESS`/`SECRET`/`BUCKET`/`storage` with AWS SDK v2. Across remote Docker networks, URLs must embed the host/port reachable by the **browser or HTTP test client**; signatures bind canonical host and headers, so never rewrite the hostname manually after signing.

To truly verify a presigned URL, execute HTTP GET/PUT **without AWS credentials** using a plain HTTP client such as Java `HttpClient` and check status/body. Simply asserting `presigner.presignGetObject(...)` returns a non-null URL does not prove the provider accepts the signature.

Expiry and signature tampering may require dedicated tests with controlled clocks against real providers. Never make every PR run `Thread.sleep(5 minutes)` waiting for a URL to expire; keep one stable short-TTL test or scheduled sandbox contract check.

### 14.3. Presigned URLs Are Not the Final Step of Upload

After a presigned PUT, the application **must not blindly trust** a browser's "upload finished" callback. Verify the real object (HEAD/checksum/size/content type), link it to an authorized upload session, guard against replays, run scanning, and only then mark `AVAILABLE`. Integration tests should intentionally send the callback **without an uploaded object** and assert the system refuses to report fake success.

## 15. Large Uploads: Streaming, Multipart, Checksums, and Resource Cleanup

`RequestBody.fromBytes`/`getObjectAsBytes` suit only small fixtures. For systems storing videos, hundred-MB reports, or backups, HTTP bodies require streaming or multipart uploads.

### 15.1. Multipart Upload Is a Stateful Workflow

A typical S3 multipart workflow:

```mermaid
flowchart TD
    S["CreateMultipartUpload(bucket, key)"] --> U["UploadPart #1..#N"]
    U --> C{"All parts succeeded?"}
    C -->|Yes| M["CompleteMultipartUpload"]
    C -->|No or canceled| A["AbortMultipartUpload"]
    M --> V["HEAD/GET verify object + checksum/length"]
    A --> X["Cleanup unfinished parts / diagnose"]
```

Unlike a single small PUT, multipart introduces `uploadId`, part numbers, part ETags/checksums, and finalization. On S3, multipart parts typically enforce a **5 MiB minimum size for every non-final part** alongside service limits on part counts and total object size. Verify against your provider/SDK; transfer-manager libraries may automate many of these steps.

### 15.2. What Should a Multipart Test Suite Cover?

| Case | What to Verify |
| --- | --- |
| Successful multipart | Upload all parts, complete, GET object matches total bytes, metadata, and checksum. |
| Single part failure | Retry per policy or abort; never mark file AVAILABLE before completion. |
| Complete failure | Object is not considered complete; job reconciles or aborts per policy. |
| User cancel | Abort targets the right uploadId/bucket/key and never deletes other objects. |
| Timeout during complete | Outcome may be uncertain; HEAD/list parts/reconcile before unsafe retry. |
| File exceeding limit | API/adapter rejects before loading into RAM; never exhausts CI memory. |
| Duplicate/retry upload | No duplicate business files or accidental overwrites. |

With Testcontainers, run a compact multipart integration test with just enough bytes to cross the multipart threshold. You do not need multi-GB files on every PR for basic contract verification; heavy volume tests belong in dedicated performance pipelines.

### 15.3. Streaming Must Close Resources

Reading an object as a stream:

```java
import java.io.InputStream;
import java.security.MessageDigest;
import software.amazon.awssdk.services.s3.model.GetObjectRequest;

try (InputStream in = s3.getObject(GetObjectRequest.builder()
        .bucket(BUCKET)
        .key(objectKey)
        .build())) {

    MessageDigest sha256 =
            MessageDigest.getInstance("SHA-256");
    byte[] buffer = new byte[8192];
    int count;
    while ((count = in.read(buffer)) != -1) {
        sha256.update(buffer, 0, count);
    }

    assertThat(sha256.digest())
            .containsExactly(expectedDigest);
}
```

This snippet assumes `expectedDigest` is the fixture's SHA-256, the test method declares `throws Exception`, and `objectKey` was safely constructed. `try-with-resources` closes the response stream to release HTTP connection/response resources even when assertions fail.

**Note:** chunked stream reading avoids buffering whole files in RAM, yet tests must also verify **size** and handle truncated streams rather than letting an unexpected empty digest pass. If the server applies content encoding or encryption, clarify whether the digest covers raw stored bytes or application bytes.

## 16. Object Metadata, Tagging, Content Type, and Data Protection

### 16.1. User Metadata Is Not an Authorization Source

In our adapter, we write:

```text
x-amz-meta-tenant-id: <tenant-UUID>
```

This metadata helps with diagnostics and data reconciliation, yet **does not** by itself prove the caller is allowed to read the object. Metadata can be set by uploading clients or altered on copy/rewrite. Authorization decisions must rest on authenticated identity, controlled DB metadata, and policies rather than trusting a user-metadata field alone.

### 16.2. Client-Sent Content-Type Can Be Wrong

A request named `invoice.pdf` with `Content-Type: application/pdf` can still carry an executable or non-PDF payload. When serving downloads:

- Validate size, whitelisted extensions, and **file signatures/magic bytes** where appropriate.
- Scan for malware and transition from `PENDING_SCAN` to `AVAILABLE` only after passing.
- Set safe `Content-Disposition` headers for downloads, handling Unicode and CRLF injection.
- Set `X-Content-Type-Options: nosniff` and appropriate headers when serving over HTTP so browsers do not sniff and execute unwanted content.
- Never publish objects publicly solely because the client declared a benign MIME type.

Tests should cover mismatched bytes vs. declared file type, scanner rejections, special characters in filenames, and denying presigned GET URLs for unscanned files.

### 16.3. Object Tags Differ from User Metadata

Some systems use **object tagging** for retention, classification, or billing; that is a separate API from `PutObjectRequest.metadata(...)` user metadata. If business logic depends on tags, tests must call `PutObjectTagging`/`GetObjectTagging` or tag on PUT per contract instead of only asserting `headObject.metadata()`.

Likewise, do not assume metadata can be updated "in place" like SQL; in S3 many metadata fields change via copy/rewrite operations. Tests must exercise the exact metadata-mutation API used in production.

### 16.4. Encryption and Public Access Policies

Configurations may include:

- Server-side encryption: S3-managed (SSE-S3) or KMS-managed (SSE-KMS).
- Bucket default encryption.
- Bucket Public Access Block / ownership / policies.
- Enforced TLS on cloud endpoints.
- Object Lock / retention / legal holds.
- Versioning, replication, and lifecycle expiration.

Local MinIO may support certain features while **failing to fully emulate AWS IAM, KMS, and account-level policies**. Compliance requirements like "every object must use SSE-KMS with key X and remain non-public" require IaC/policy validation plus cloud sandbox or AWS-specific integration tests; a localhost HTTP `putObject` test cannot prove production compliance.

## 17. Storage Errors, Retries, and Fault Injection

Object storage is a networked service; failures can stem from application inputs, credentials, policies, bucket state, or network issues.

### 17.1. Error Matrix and How to Read It

| Symptom / Status | Causes to Check | Desired Test / Handling |
| --- | --- | --- |
| `NoSuchBucket` / 404 | Bucket missing, wrong name, bad config | Fail setup loudly; never auto-create production buckets unconditionally. |
| `NoSuchKey` / 404 | Object truly missing | Map to domain not-found; never return an empty file silently. |
| `AccessDenied` / 403 | IAM/policy/KMS/ACL or visibility | Do not retry indefinitely; preserve redacted failure context. |
| `InvalidAccessKeyId` / signature error | Wrong credentials/region/endpoint/clock/signing | Verify config and credential source; never log secrets. |
| `PreconditionFailed` / 412 | Conditional write/concurrency policy | Preserve existing object; surface conflict per contract. |
| `SlowDown` / 503 | Rate limiting/load/throttling | Bounded retry with backoff/jitter; measure request counts. |
| Transient `5xx` | Storage unavailable/overloaded | Retry idempotent operations per policy; never infinitely. |
| Connect/read timeout | Network/transport; PUT outcome may be uncertain | HEAD/checksum or idempotent retry/reconcile. |
| Size over limit | Request/app validation | Reject early; never buffer oversized payloads. |
| Abandoned multipart | Crash/cancel/complete failure | Abort/lifecycle cleanup; never mark AVAILABLE. |

In AWS SDK for Java v2, many HTTP errors surface as `S3Exception` or subclasses, while client/transport errors surface as `SdkClientException`. Never catch broad `Exception` and return HTTP 404; that hides config, permission, and network bugs. Define clear domain exceptions and status mappings.

### 17.2. S3 Client Timeouts Differ from JUnit Deadlines

A JUnit `@Timeout(20)` bounds total test duration; it does not configure connection, attempt, or retry timeouts on the AWS SDK S3 client. To protect production:

- Configure HTTP client, SDK per-attempt, and total API call timeouts.
- Set bounded retry policies with backoff/jitter and explicit retryable error types.
- Clean up threads, connection pools, and streams when requests cancel.
- Track attempt counts; one logical upload must never accidentally spawn multiple document metadata IDs.

To test retries with MinIO, place a **fault-injection proxy** in front of the endpoint or use an S3 protocol stub for failure scenarios. Avoid randomly killing containers, since timing varies and tests become hard to reproduce. When testing SDK retry behavior specifically, HTTP proxy/stub tests are often more deterministic than happy-path PUT/GET tests.

### 17.3. A PUT Timeout Does Not Prove the Object Was Not Written

```mermaid
sequenceDiagram
    participant A as Application
    participant S as S3-compatible server
    A->>S: PUT bucket/key body bytes
    S->>S: Store object successfully
    Note over S,A: Response lost
    A-->>A: Read timeout / unknown outcome
    A->>S: HEAD key / GET checksum per policy
    S-->>A: Object exists + metadata
    A-->>A: Reconcile / retry safely
```

If a request times out **after** the provider persists the object, retrying with a **new** key creates duplicate objects. Retrying the same key with altered content risks unintended overwrites. Therefore, uploads need stable identities/keys and checksums alongside reconciliation before creating new business file records.

### 17.4. Do Not Confuse Object State with File Workflow State

A successful PUT does not mean the file is approved, scanned, or indexed. If scanning is asynchronous and users may download only when `AVAILABLE`, integration tests should:

1. PUT a real object to the test bucket.
2. Verify DB metadata is `PENDING_SCAN`.
3. Let the scanner/test worker process the real flow (the scanning engine itself may be stubbed).
4. Await `AVAILABLE` with a finite deadline.
5. Verify download works once permitted.
6. For unsafe files, verify the scanner rejects them and no URL/bytes are served.

Wait on **business state**, not just `headObject` returning 200. If the scanner fails unrecoverably, fail fast or surface failure evidence instead of increasing sleep timers.

## 18. Data Isolation and Safe Cleanup in CI

### 18.1. One Test Class, One Container, One Bucket, Many Random IDs

The harness in Section 7 uses:

```text
MinIO container: one per class
Bucket:          it-documents-<random-UUID>
Namespace:       runs/<random-UUID>/
Tenant ID:       random UUID for every test case
File ID:         random UUID for every uploaded object
```

With an isolated ephemeral container, Testcontainers teardown stops and removes container resources per environment configuration. Objects are not expected to survive across suites. Still, avoid logging secrets and verify tests never hit cloud AWS when dynamic properties are not applied.

### 18.2. When Using a Shared Cloud Sandbox

A cloud sandbox bucket is a **persistent resource**. You cannot assume objects vanish automatically after a run. Choose a unique prefix per pipeline/run, for instance:

```text
it/runs/build-5824-87df/tenant-<UUID>/file-<UUID>
```

and enforce a cleanup policy:

- Delete only objects under the **run-owned prefix**.
- Check an endpoint/bucket allowlist and a test-environment flag before cleaning up.
- Never run `DeleteBucket` against a shared bucket.
- With pagination, collect all keys or process small batches carefully; never mutate a changing page stream without understanding continuation semantics.
- With versioning enabled, deleting the current object may leave a **delete marker**; clean up versions via lifecycle or explicit version deletion per policy.
- Add lifecycle TTL rules on test prefixes/buckets to sweep artifacts from killed jobs.
- Maintain audit logs and bucket policies ensuring CI principals **lack permission** to delete production prefixes.

### 18.3. Example Cleanup of a Test-Owned Tenant Prefix

```java
// Use only for a fresh tenantId created inside this exact test run.
// The adapter's listKeys() paginates across all pages.
for (String objectKey : storage.listKeys(tenantId)) {
    s3.deleteObject(builder -> builder
            .bucket(BUCKET)
            .key(objectKey));
}

assertThat(storage.listKeys(tenantId)).isEmpty();
```

This snippet assumes an **unversioned MinIO test bucket**. Against an AWS versioned sandbox bucket, cleanup must handle version IDs, delete markers, retention, and object lock. Never run production cleanup with unrestricted credentials and user-supplied prefixes.

### 18.4. Teardown When Assertions Fail

When tests create persistent cloud resources, use `try/finally` or a JUnit `@AfterEach`/extension cleanup hook to delete recorded keys even if assertions fail. However:

- If cleanup fails, log and flag the failure for investigation—never `catch(Exception ignored)`.
- Never delete an object while an async consumer still needs to read it; stop or await workflow completion before teardown.
- Never `TRUNCATE` shared metadata tables while parallel tests run.
- With external side effects like webhooks or scanning, respect job completion before cleaning up.

### 18.5. Spring Context Caching and Stale Container Endpoints

If class A starts a MinIO container and stops it, while class B reuses a cached Spring context holding class A's `S3Client` bean, calls will hit connection refused on the stale port. Align container and context lifecycles, share a long-lived container cleanly, or use `@DirtiesContext(AFTER_CLASS)` when necessary to prevent stale cache reuse. Avoid putting `@DirtiesContext` on every test method, as rebuilding Spring contexts slows down suites dramatically.

### 18.6. Parallel CI and Simulated Local Filesystems

An integration test calling `Files.write` to a local temp directory helps verify a local adapter, yet **does not** prove S3 protocol handling or bucket isolation. Never swap MinIO tests for temp folders and call the result object-storage integration. Conversely, do not spin up Docker just to unit-test a pure Java filename normalizer; place tests at the right level.

## 19. Evidence When Storage Tests Fail

A good test report tells you **which bucket/key, which operation, which status, and what bytes were read** without leaking secrets.

```text
Test:           ObjectStorageIntegrationTest.uploadsBinaryObjectAndReadsBackExactly
Operation:      PutObject + GetObject + HeadObject
S3 endpoint:    localhost:<dynamic-port> (MinIO Testcontainers)
Bucket:         it-documents-<run-id>
Namespace:      runs/<run-id>/
Object key:     runs/<run-id>/tenants/<tenant-id>/files/<file-id>
Expected size:  9 bytes
Actual size:    <value from HEAD/GET>
Expected type:  application/pdf
Actual type:    <value from HEAD>
SDK error:      <status/category/request-id if present>
CI context:     <build-id, Java/AWS SDK/Testcontainers/MinIO versions>
```

This is a diagnostic template, **not output from an actual CI run**. For production data, keys, file IDs, and tenant IDs may also be sensitive and should be hashed or masked per logging policy. Never print:

- Access keys, secret keys, or AWS session tokens.
- Presigned URLs containing query signatures.
- Raw requests containing `Authorization` headers.
- Customer file bodies or internal documents.
- SSE-C encryption keys or KMS key material.

### 19.1. Symptom → Investigation Matrix

| Symptom | Primary Hypothesis | Evidence to Check |
| --- | --- | --- |
| Test hits real AWS | Dynamic endpoint/config/profile not applied | Print redacted effective config; check MinIO port. |
| Cannot connect to MinIO | Container not ready, wrong host/mapped port | Container startup/health logs, endpoint host/port. |
| Signature mismatch | Region/credentials/host/path-style/clock mismatch | Sanitized SDK request metadata, signer config. |
| PUT succeeds yet GET returns 404 | Wrong bucket/key, namespace, cleanup/overwrite, version/delete marker | Print masked key, HEAD/LIST matching bucket/prefix. |
| HEAD Content-Type differs | Wrong converter/default type | `PutObjectRequest` contentType vs. HEAD. |
| Downloaded bytes differ | Wrong body encode/decode, truncation/transformation | Raw bytes/digest/length from object. |
| LIST misses keys | Wrong prefix, unhandled pagination, permissions/consistency | Page tokens, prefix keys, request counts. |
| LIST mixes tenants | Missing delimiter on prefix, buggy key builder | Request prefix, tenant IDs, generated keys. |
| DELETE removes tenant B's object | Buggy key/bucket construction or overly broad cleanup | Raw delete target, bucket/prefix, fixture B. |
| 403 while object exists | Policy/IAM/KMS/ACL or auth issue | Permission tests with restricted principal, not root. |
| Cloud tests slow/flaky | Shared bucket, rate limits, versioning, cleanup, or network | SDK retry attempts/status, resource ownership, quotas. |
| DB rolled back while S3 keeps object | No shared transaction | Failure injection, orphan cleanup/reconciler. |
| Presigned URL fails | Different endpoint host/port/path-style or signed headers | Method/host/canonical headers, expiry time, SDK signer. |
| Fails only in full suite | Context cache stale endpoint, colliding IDs, cleanup race | Context lifecycle, parallelism, per-run object prefix. |

**Never fix a connection failure by disabling TLS certificate validation on a production client.** Localhost MinIO may use HTTP within its known test boundary; live AWS endpoints must retain full HTTPS/TLS verification. Separate network config from storage logic before changing retry policies.

## 20. Anti-Patterns That Create False Greens or Data Risk

1. **Mocking `ObjectStorageGateway` and claiming S3 PUT/GET works.** No real object bytes or metadata are verified.
2. **Replacing MinIO with a local temp folder and calling it an S3 integration test.** Fails to test signing, buckets/keys, HEAD, LIST, or S3 error semantics.
3. **Hardcoding a production AWS endpoint/bucket in tests.** Risks writing test junk into production.
4. **Failing to namespace by run/tenant.** LIST/DELETE operations leak across tests.
5. **Treating prefixes as IAM boundaries.** Root credentials still read across prefixes.
6. **Taking bucket or key directly from unchecked HTTP requests.** Allows accessing unintended data regions.
7. **Concatenating `originalFilename` into object keys.** Invites collisions, Unicode/path confusion, and filename leaks.
8. **Asserting only that PUT did not throw.** Proves neither intact GET bytes nor accurate metadata.
9. **Assuming ETag equals MD5 everywhere.** Multipart uploads and encryption break that assumption.
10. **Reading one LIST page and assuming all keys were returned.** Drops objects once prefixes grow.
11. **Using a `ListBucket` condition to assume `GetObject` is restricted.** IAM operations and resource ARNs differ.
12. **Assuming `@Transactional` rolls back S3 PUTs.** PostgreSQL and S3 do not share a distributed transaction by default.
13. **Allowing downloads before scan/metadata reaches READY.** Stored bytes do not imply safe or publishable content.
14. **Retrying uploads with a new file ID after a timeout.** Creates duplicate objects if the first PUT succeeded.
15. **Using `Thread.sleep` instead of observing async workflows.** Produces flaky tests and hides real bugs.
16. **Calling `getObjectAsBytes` on huge files.** Risks OOM and connection-pool exhaustion.
17. **Failing to abort failed multipart uploads.** Leaves dangling parts and wastes storage.
18. **Logging full presigned URLs, secrets, or bodies.** Leaks object access capabilities.
19. **Using MinIO root tests to claim production SSE-KMS/AWS policies work.** Providers and credential models are not equivalent.
20. **Deleting shared buckets or user-provided prefixes on teardown.** Destroys other pipelines' data.
21. **Ignoring object versioning and delete markers.** Delete success does not mean all versions are gone.
22. **Ignoring executed test counts in CI.** A green build with 0 storage integration tests proves nothing.

## 21. Scenario-Based Practical Exercises

### Scenario A — Two Tests Share a Bucket and the Name `report.pdf`

Test A uploads bytes A under `reports/report.pdf`; Test B uploads bytes B under the same key. Running in parallel, one test downloads the other's content.

**Guidance:** isolate file IDs and namespaces; use `runs/<run-id>/tenants/<tenant-id>/files/<file-id>` instead of original filenames. Assert exact keys and byte integrity. If business logic needs the original filename unchanged, store it in DB metadata while keeping the object key isolated.

### Scenario B — Prefix `tenant-1` Exposes `tenant-10` Files

An adapter calls `ListObjectsV2` with prefix `tenants/tenant-1`, and keys under `tenants/tenant-10/files/...` also come back.

**Guidance:** include segment delimiters (`tenants/tenant-1/`), validate IDs, and add an intentional prefix-collision test. Also verify API-layer authorization, because fixing prefixes still does not create IAM isolation.

### Scenario C — Upload Succeeds Yet Bytes Are Corrupted

A service converts `byte[]` to a UTF-8 `String` and re-encodes before PUT. Files containing `0xFF` are altered, yet mocked storage tests stay green.

**Guidance:** use real MinIO, upload non-text binary fixtures, GET them back, and assert `containsExactly` against the original byte array. Avoid String conversions; for large files, use streaming digest/length assertions.

### Scenario D — List Misses the 1,001st Object

The SDK returns the first page and the adapter ignores continuation tokens. Tests pass because they only upload 3 files.

**Guidance:** create more objects than one page or configure a tiny `maxKeys` in tests; assert every key is collected with no duplicates. Never "fix" this by setting a huge `maxKeys` and silently assuming no limit exists.

### Scenario E — Tenant A Knows Tenant B's `fileId`

The API accepts `tenantId` from a query param and calls `storage.download(tenantId, fileId)`; because the MinIO root client can read every key, A receives B's bytes.

**Guidance:** validate authenticated tenant/ownership in the service before calling the gateway. Test token/principal A reading B via the API returns `403`/`404` with zero leaked bytes. Add separate IAM policy tests with restricted principals when storage itself must enforce boundaries.

### Scenario F — PostgreSQL Rolls Back While S3 Keeps the Object

The service calls PUT first, then metadata INSERT hits a unique constraint. Spring rolls back the DB transaction; storage does not roll back.

**Guidance:** track `PENDING`/`FAILED` states or cleanup jobs, verify orphan detection and reconciliation, and observe both DB and MinIO in tests. Never assume a rolled-back DB row means all external side effects vanished.

### Scenario G — Presigned Upload Callback Lies About Completion

A browser calls `completeUpload(fileId)` without ever PUTting bytes. The app marks the file `AVAILABLE` and issues download URLs.

**Guidance:** the complete handler must HEAD/verify size, checksum, and ownership in the object store; if missing, stay `PENDING`/`FAILED` per policy. Test calling complete with no object and assert `AVAILABLE` is never returned.

### Scenario H — Presigned GET URL Works on Server Yet Fails in Browser

The backend signs a URL for internal host `minio:9000` which external browsers cannot resolve, or a proxy rewrites `Host`, breaking the signature.

**Guidance:** the presigner must target the public hostname/port the real client calls; test with a credential-free HTTP client executing GET against the signed URL. Never rewrite the hostname **after signing** if `Host` is part of the canonical signature.

### Scenario I — 403 Mapped to 404 Hides Permission Misconfiguration

The SDK receives `403` due to a broken IAM policy, yet the service catches all `S3Exception` errors and returns "file not found."

**Guidance:** distinguish missing-object `404` from permission-denied `403` at the storage boundary; even if the API deliberately returns `404` publicly to avoid enumeration, internal logs and metrics (with secrets redacted) must record the real security/permission error category. Never retry permission errors forever.

### Scenario J — DELETE Succeeds While Old Object Versions Remain

A cloud bucket has versioning enabled; the app calls `DeleteObject` without `versionId`, sees `404` on subsequent GET, and assumes the data is permanently erased.

**Guidance:** understand delete markers, version history, and retention. When compliance demands permanent erasure, build workflows managing versions, retention, KMS, and legal holds. Tests on an unversioned MinIO bucket do not prove versioned cloud deletion behavior.

### Scenario K — Retrying PUT Leaks Secrets in CI

When the SDK hits `503`, a team turns on full HTTP wire logging, printing presigned URLs or credentials.

**Guidance:** configure bounded retry/backoff and log redacted request IDs, statuses, and attempt metadata. Never print raw `Authorization` headers or presigned URLs. Test `503`/`SlowDown` via a controlled fault proxy rather than hammering a production cloud bucket.

### Scenario L — Test A's Cleanup Deletes Test B's Data

Teardown calls `DeleteBucket` or lists the overly broad prefix `runs/` in a shared sandbox while Test B is still running.

**Guidance:** give every run an immutable prefix, delete only exact created keys, and validate allowlisted endpoints/buckets before deleting. Configure TTL/lifecycle rules for stale test runs. Teardown is never an excuse for unrestricted admin credentials.

### Capstone Exercise: Building an Evidence-Backed Storage Test Suite

Design a suite for a document service:

1. **Environment:** MinIO Testcontainers on a dynamic port, Spring TestContext injecting synthetic endpoints/credentials, dedicated bucket and namespace.
2. **Upload/download:** write binary fixtures via the real S3 SDK, GET exact bytes back, verify `Content-Type`, `Content-Length`, and user metadata.
3. **Prefix isolation:** create two tenants, each with its own files; verify LIST returns only keys under that tenant's prefix with zero cross-tenant leakage.
4. **Pagination:** create enough objects (or configure small page sizes) so LIST spans at least two pages; assert no missed or duplicated keys.
5. **Delete:** deleting file A leaves file B intact; missing keys map accurately; verify repeated deletes per contract.
6. **Key validation:** original filenames with `../`, slashes, and Unicode cannot escape or control the adapter's bucket/prefix.
7. **Security:** tenant A reading B via the API is denied even when A knows `fileId`; distinguish API authorization from IAM restricted-principal tests.
8. **Transactional workflow:** persist PostgreSQL metadata and MinIO objects; test both happy path and failure after PUT before DB commit; verify compensation/reconciliation.
9. **Presigned URL:** API signs URLs only after checking permissions; a credential-free HTTP client successfully PUTs/GETs via the URL; complete callback without an object is rejected.
10. **Large files:** run streaming/multipart tests in the appropriate suite; verify abort, partial failure, checksums, and zero connection leaks.
11. **Provider-specific:** add an AWS sandbox test with limited IAM + encryption/policies whenever architecture relies on those features.
12. **CI:** data isolation, owned cleanup, redacted logs, and explicit documentation of every test's scope.

For each case, write **Given – When – Then** specifying bucket, namespace, object key, fixture bytes, real vs. fake dependencies, expected status, transaction boundaries, cleanup approach, and **what remains unproved**. Never claim a single MinIO PUT/GET test covers all cloud bucket policies and failure modes.

## 22. Pre-CI Checklist for Object Storage Integration Tests

- [ ] Clearly defined test scope: adapter + SDK + MinIO, API/service/DB, or cloud-specific IAM/bucket policies.
- [ ] Bucket and namespace belong to a **dedicated test run**; no production buckets or credentials.
- [ ] S3 endpoint uses mapped host/port from Testcontainers, never hardcoded `localhost:9000`.
- [ ] Spring TestContext supplies endpoint/bucket/credentials **before** constructing the `S3Client` bean.
- [ ] Client adapter is real; never mock `S3Client` when testing S3 protocol I/O.
- [ ] Object keys are constructed from validated IDs; raw user filenames never control bucket or prefix.
- [ ] All LIST/DELETE calls are bounded by exact delimiter-terminated prefixes and resource ownership.
- [ ] Upload tests verify **read-back bytes**, `Content-Type`, `Content-Length`, and metadata, not merely absence of exceptions.
- [ ] Binary fixtures include non-text/non-UTF-8 bytes verified byte-for-byte or by digest.
- [ ] ETag is never assumed to be MD5; checksum scheme is explicitly defined.
- [ ] LIST handles pagination/continuation tokens, tested across multiple pages where applicable.
- [ ] Two-tenant tests prove prefix isolation without mislabeling it as IAM verification.
- [ ] API/service checks tenant ownership before GET/LIST/DELETE or issuing presigned URLs.
- [ ] Policy tests, where needed, use restricted principals verifying real `GetObject`/`ListBucket`/`PutObject` permissions.
- [ ] Negative cases cover missing object/bucket, access denied, invalid content type/size, and storage timeouts per risk.
- [ ] DELETE leaves other tenants' objects intact; behavior differences between versioned and unversioned buckets are understood.
- [ ] Large files use streaming/multipart/abort logic with properly closed resource streams.
- [ ] User-uploaded files undergo validation/scanning before public/download access if required by policy.
- [ ] Presigned URL tests verify caller authorization, signed method/key/headers/TTL, and real HTTP requests.
- [ ] Presigned URLs, API keys, session tokens, and sensitive document bytes never appear in CI logs.
- [ ] PostgreSQL and S3 transaction boundaries are clearly documented; `@Transactional` is never treated as distributed rollback.
- [ ] Failure/compensation/reconciliation tests cover orphan objects and metadata pointing to missing objects.
- [ ] Async workflows avoid blind `Thread.sleep`; await terminal states with finite deadlines.
- [ ] Containers, buckets, prefixes, and file IDs are isolated; tests are order-independent.
- [ ] Teardown deletes only run-owned objects; shared cloud sandboxes enforce TTL/lifecycle guards.
- [ ] Context caching never retains stopped container endpoints or another class's credentials.
- [ ] IAM, SSE-KMS, Object Lock, retention, replication, and versioning are tested on providers supporting them.
- [ ] CI reports executed storage integration test counts; failures print masked operation/bucket-key, status/request ID, and reproducible context.
- [ ] Test conclusions explicitly state **what is proved and what is not proved**, never equating local MinIO with production AWS.

## Conclusion

Reliable object storage integration means more than calling `putObject` and seeing success. You must verify **exact buckets and keys**, data separation via namespaces/prefixes, **intact byte read-backs**, metadata, listing/pagination, scoped deletion, and failure paths. With **AWS SDK for Java v2 + MinIO Testcontainers + JUnit 5 + Spring TestContext**, you keep the real adapter and S3 protocol while isolating tests in dedicated buckets or prefixes for repeatable CI runs.

Still, **prefixes do not create access control**: application authorization and IAM/bucket policies are two separate boundaries that must be tested independently. PostgreSQL transactions do not roll back S3 PUTs, so upload/download workflows require states like PENDING/AVAILABLE, idempotency, compensation, and reconciliation. For presigned URLs, multipart uploads, encryption, versioning, retention, or cloud-specific IAM features, add targeted tests against an appropriate provider. A strong test suite does not merely pass—it proves **which object, belonging to whom, stored where, readable/deletable under what conditions, and backed by which exact evidence**.
