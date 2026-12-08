# Issuing Time-Limited File Download URLs from a Java Backend

A document management system typically stores files in **Alibaba Cloud Object Storage Service (OSS)**, while the Java application handles user authentication, document permission checks, and activity logging. When a user clicks **Download**, the backend does not necessarily need to read the entire file from OSS and relay it through Spring Boot. Instead, the backend can issue a **presigned URL** (a signed, expiring URL) dedicated to the download operation.

This lesson belongs to the **Service Integration in Java** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. On Alibaba Cloud, this is a classic integration pattern connecting Java/Spring Boot, RAM, OSS, and browsers/mobile apps. This design reduces backend load, improves scalability, and helps control data transfer costs; at the same time, it requires solid understanding of access permissions, validity windows, information security, and download tracking. Examples use **OSS SDK for Java V1** with **OSS V4 signatures**, explicitly noting what changes when using OSS SDK for Java V2.

## 1. Goals and expected outcomes

After this lesson, learners can:

1. Explain how a **GET presigned URL** works, the role of the Java backend, and how OSS verifies signatures without exposing AccessKeys to browsers.
2. Design a `GET /api/files/{id}/download-link` API that issues a URL only after authentication, tenant/ownership checks, and file status verification.
3. Use the Alibaba Cloud OSS Java SDK to generate signed `GET` URLs, configuring **OSS V4**, `RegionId`, endpoint, and expiration time.
4. Distinguish application-level permission to request a URL from the signing identity's `oss:GetObject` permission; manage RAM roles/STS safely.
5. Control TTL, prevent URL leaks, handle browser/mobile downloads, CORS, filenames, HTTP errors, and permission revocation.
6. Test functionality and security scenarios: BOLA/IDOR, unready files, shared URLs, expiration, invalid signatures, and multi-tenancy.

## 2. How time-limited download URLs work

### 2.1. Standard data flow

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant FE as Browser / Mobile
    participant BE as Java Backend
    participant DB as Permissions/File DB
    participant OSS as Alibaba Cloud OSS

    U->>FE: Click Download file
    FE->>BE: GET /api/files/{fileId}/download-link + access token
    BE->>BE: Verify token, extract userId/tenantId
    BE->>DB: Look up metadata + check permissions and READY status
    DB-->>BE: Server-side bucket/objectKey
    BE->>BE: Sign GET URL with backend credentials, short TTL
    BE-->>FE: JSON {url, expiresAt}, Cache-Control: no-store
    FE->>OSS: GET signed URL (without app access token)
    OSS->>OSS: Verify signature, expiry, permissions, object
    OSS-->>FE: 200 + file bytes; or 403/404
    FE-->>U: Save download
~~~

In this model:

- **Java Backend** enforces **business authorization**: who is allowed to obtain a link for which document.
- **OSS** checks the **signature, expiration, and cloud permissions** and streams the file directly to the client.
- **Database** stores `fileId`, tenant/owner, status, and `objectKey`; there is no need to persist signed URLs long-term.
- **The browser** never sees the AccessKey secret; it receives only a temporarily valid download URL. That URL is still a **bearer capability**: anyone holding a valid URL can use it within the signed scope and validity window.

The URL can be used **multiple times while valid**, provided other access conditions still hold. TTL only bounds how long OSS accepts new requests; it is **not** a one-time-use link mechanism.

### 2.2. What does a presigned URL typically contain?

Abbreviated illustrative example, **not a real URL**:

~~~text
https://example-private-documents.oss-cn-hangzhou.aliyuncs.com/
  tenants/tenant-a/reports/report-2026.pdf
  ?x-oss-date=20261129T020000Z
  &x-oss-expires=300
  &x-oss-signature-version=OSS4-HMAC-SHA256
  &x-oss-credential=EXAMPLE/.../cn-hangzhou/oss/aliyun_v4_request
  &x-oss-signature=REDACTED
~~~

V4 query parameters encode signing timestamp, validity window, credential scope, and signature. With temporary STS credentials, the URL also carries the corresponding security token parameter. The SDK computes and encodes these parameters; **never implement custom signing or edit the query string after signing**.

| Component | Source of truth | Meaning |
|---|---|---|
| `fileId` (app UUID or ID) | Sent by client, looked up in DB | Business identifier; not the object key |
| `tenantId`, `userId` | Backend-verified identity token | Internal authorization checks |
| `bucket` | Backend config or controlled metadata | Never let clients pick arbitrary buckets |
| `objectKey` | Database/backend | Object path in OSS; never derive directly from client-supplied `fileId` |
| `expiresAt` | Decided by backend | Expiration time for URL access (must consider STS/policy) |
| `x-oss-signature` and signing params | OSS Java SDK | Protects integrity of method, resource, and signing details |
| `downloadName` | Validated metadata | Display filename on save; must be sanitized before headers |

## 3. Choosing a download architecture

| Option | Traffic flows through | When appropriate | Main limitation |
|---|---|---|---|
| **Backend streaming proxy** | Client ↔ Java ↔ OSS | Must inspect bytes, apply watermarks/transforms in backend, or retain direct stream control | Consumes Java bandwidth/CPU/connections; requires backpressure and range tuning |
| **Backend returns JSON with presigned URL** | Client ↔ OSS | Standard downloads, large objects, high volume, frontend/mobile controls UX | Link is a bearer secret and can be shared before expiry |
| **Backend returns HTTP 302/303 redirect to signed URL** | Client ↔ OSS after redirect | Want a simple browser download endpoint | Must control caching, Referer, cookie/auth behavior, and Location logging |
| **CDN + appropriate signing mechanism** | Client ↔ CDN ↔ OSS | Heavy download traffic, wide geography, need egress/latency optimization | OSS signing and CDN auth differ; requires separate cache and access design |

This lesson uses **backend returns JSON with a signed URL** to clearly highlight authorization checks and expiration. For large downloads, the backend avoids buffering files in RAM while OSS serves bytes directly. Internet egress, requests, and CDN costs (if used) still belong in the design budget.

## 4. Preparation on Alibaba Cloud

### 4.1. Bucket and object

Assume these illustrative settings:

| Setting | Example | Notes |
|---|---|---|
| OSS Region | `cn-hangzhou` | Region must match the bucket |
| Public endpoint | `https://oss-cn-hangzhou.aliyuncs.com` | URLs returned to devices outside Alibaba Cloud need an endpoint reachable by them |
| Bucket | `example-private-documents` | **Private** bucket, public read disabled |
| Object key | `tenants/tenant-a/reports/report-2026.pdf` | Full key prefix, **without the bucket name** |
| Default TTL | **300 seconds (5 minutes)** | Application decision; balance sensitivity and UX |
| URL signing | **OSS Signature V4** | Recommended by Alibaba Cloud; max **7 days** for V4 presigned URLs |

On ECS/ACK/SAE, the backend can reach OSS via an internal endpoint for server-side operations. However, **URLs given to external Internet users must contain a hostname reachable by those users**. Never accidentally generate a URL with `oss-cn-hangzhou-internal.aliyuncs.com` and return it to an external browser outside the VPC.

If using a custom domain, configure CNAME/OSS client settings consistently so the signature, hostname, and access path align.

### 4.2. Minimum RAM permissions

The identity **signing the URL** (backend RAM role or credential provider) must hold **`oss:GetObject`** permission for the target object. Alibaba Cloud notes that signature generation happens locally in the client/SDK without calling OSS; **the actual download** is what enforces `GetObject`.

Recommendations:

1. Use a workload-attached **RAM role** or **STS temporary credentials**; avoid long-lived AccessKeys and never put AccessKeys in frontend code.
2. Allow `oss:GetObject` only on the required bucket/prefix; avoid `oss:*` unless strictly required.
3. Separate upload, delete, and list permissions from the identity used solely to sign download links.
4. If the backend shares one RAM role across multiple tenants, **RAM policies do not understand business tenants**. Backend tenant/owner verification is mandatory; consider per-tenant credentials/policies for stricter isolation.
5. If the bucket uses KMS encryption or additional policies, verify read/decrypt permissions per product documentation.

**Example policy scoped to a fixed tenant**—replace with real ARNs and test with RAM Policy Editor:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:GetObject"],
      "Resource": [
        "acs:oss:*:*:example-private-documents/tenants/tenant-a/*"
      ]
    }
  ]
}
~~~

This is **not** a verbatim policy for a multi-tenant backend: if `tenant-b` has its own prefix, roles/policies must match permitted resources. Check bucket policies, deny policies, resource groups/conditions, and STS lifetimes when access is denied.

### 4.3. Choosing the OSS Java SDK version

Alibaba Cloud offers several Java SDK lines; distinguish them carefully:

| Library | Maven coordinates | Presigned URL API |
|---|---|---|
| **OSS SDK for Java V1** (used in examples) | `com.aliyun.oss:aliyun-sdk-oss` | `OSS.generatePresignedUrl(...)`, `GeneratePresignedUrlRequest` |
| **OSS SDK for Java V2** | `com.aliyun:alibabacloud-oss-v2` | V2 presign API/models, distinct from V1; refer to SDK V2 repo samples |
| **Alibaba Cloud OpenAPI SDK V2.0** for ECS/RDS... | Generated client per product | Distinct from both OSS Java V1 and OSS Java V2 |

**Note:** `V2` in the new OSS SDK is **not synonymous** with `SDK V2.0` used across OpenAPI services like ECS. This lesson picks V1 because Alibaba Cloud docs provide direct examples for `generatePresignedUrl` and OSS V4. When migrating to OSS SDK Java V2, keep the backend design principles intact and swap only the client/presigning layer per the installed version; never mix `com.aliyun.oss.*` with `com.aliyun.sdk.service.oss2.*`.

## 5. Data design before writing the API

In the database, a file record may include:

| Column | Example | Role |
|---|---|---|
| `id` | App-generated UUID | Identifier exposed by the API |
| `tenant_id` | `tenant-a` | Data partitioning |
| `owner_id` | `user-17` | Owner or basis for ACL checks |
| `object_key` | `tenants/tenant-a/reports/abc.pdf` | Real OSS object key |
| `original_name` | `quarterly-report.pdf` | Display filename (validated) |
| `status` | `READY` | Never issue links while `UPLOADING`, `QUARANTINED`, or `DELETED` |
| `object_version_id` (if versioned) | OSS `VersionId` | Pins a specific approved version |
| `checksum`, `size_bytes` | Metadata | Integrity, quota, and UI support |

Avoid these patterns:

- `GET /download?key=tenants/other-tenant/private.pdf` signing `key` directly from the query string.
- Checking only whether the user is logged in, skipping permissions on the **specific `fileId`**.
- Treating a hard-to-guess object key as the entire security mechanism.
- Saving presigned URLs in the file table as permanent attributes; links expire and leak via backups/logs.
- Signing URLs right after upload before malware scanning, review, or `READY` state.

To prevent **Broken Object Level Authorization (BOLA/IDOR)**, the backend must verify caller permissions against the resource **after** fetching the record. APIs should avoid leaking whether another tenant's file exists; returning 404 consistently for both "not found" and "unauthorized" helps prevent enumeration.

## 6. Integrating OSS V4 into Spring Boot

The example below targets **Spring Boot 3 / Java 17** with **OSS SDK for Java V1**. It is an integration skeleton: connect `StoredFileRepository` to a real database and configure your system's authentication.

### 6.1. Maven dependencies

~~~xml
<!-- Place in pom.xml dependencies; choose tested versions -->
<dependency>
    <groupId>com.aliyun.oss</groupId>
    <artifactId>aliyun-sdk-oss</artifactId>
    <version>3.18.4</version>
</dependency>

<!-- Standard Spring Boot dependencies -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
~~~

`3.18.4` is an illustrative OSS SDK Java V1 version, not claimed to be the latest. Manage Spring Boot versions via the project BOM and check compatibility/security per your dependency policy.

### 6.2. Application configuration

~~~yaml
# application.yml (illustrative; replace with environment bucket and endpoint)
app:
  oss:
    region: cn-hangzhou
    endpoint: https://oss-cn-hangzhou.aliyuncs.com
    bucket: example-private-documents
~~~

Never put `accessKeyId`, `accessKeySecret`, or STS tokens into YAML/commits. In the local example, the SDK reads credentials from `OSS_ACCESS_KEY_ID` and `OSS_ACCESS_KEY_SECRET` environment variables. In production on Alibaba Cloud, use a **workload RAM role/STS credential provider** and confirm the V1 SDK provider matches the environment instead of keeping long-lived static keys.

**`OssProperties.java`:**

~~~java
package demo.files;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.oss")
public record OssProperties(
        String region,
        String endpoint,
        String bucket
) {}
~~~

**`OssClientConfig.java`:**

~~~java
package demo.files;

import com.aliyun.oss.ClientBuilderConfiguration;
import com.aliyun.oss.OSS;
import com.aliyun.oss.OSSClientBuilder;
import com.aliyun.oss.common.auth.CredentialsProviderFactory;
import com.aliyun.oss.common.comm.SignVersion;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(OssProperties.class)
public class OssClientConfig {

    @Bean(destroyMethod = "shutdown")
    public OSS ossClient(OssProperties settings) {
        ClientBuilderConfiguration clientConfig =
                new ClientBuilderConfiguration();
        clientConfig.setSignatureVersion(SignVersion.V4);

        // Local demo: read keys from env, never hardcode.
        // Production: replace with RAM role/STS CredentialsProvider.
        return OSSClientBuilder.create()
                .endpoint(settings.endpoint())
                .region(settings.region())
                .credentialsProvider(
                        CredentialsProviderFactory
                                .newEnvironmentVariableCredentialsProvider())
                .clientConfiguration(clientConfig)
                .build();
    }
}
~~~

`OSS` is a bean shared across requests and shut down by Spring. Never instantiate and shut down a client per URL generation, as that wastes resources and complicates connection lifecycles. Validate region and endpoint from environment configuration.

### 6.3. Metadata and access abstraction

**`StoredFile.java`:**

~~~java
package demo.files;

import java.util.UUID;

public record StoredFile(
        UUID id,
        String tenantId,
        String ownerId,
        String objectKey,
        String originalName,
        boolean ready
) {}
~~~

**`StoredFileRepository.java`:**

~~~java
package demo.files;

import java.util.Optional;
import java.util.UUID;

// Business-layer contract: requires a JPA/JDBC implementation...
public interface StoredFileRepository {
    Optional<StoredFile> findById(UUID id);
}
~~~

A real application should have a `DocumentAccessPolicy` or authorization service handling **owners, shared groups, admin roles, revocation status, and contextual conditions**. To keep the flow clear, this example permits only **the owner within the matching tenant** to download. The repository must be implemented by a Spring bean in a real project; this snippet cannot boot standalone without an implementation.

### 6.4. Service issuing GET URLs with 5-minute TTL

**`DownloadLink.java`:**

~~~java
package demo.files;

import java.time.Instant;

// Response DTO, excluding raw objectKey/credentials.
public record DownloadLink(String url, Instant expiresAt) {}
~~~

**`DownloadLinkService.java`:**

~~~java
package demo.files;

import com.aliyun.oss.HttpMethod;
import com.aliyun.oss.OSS;
import com.aliyun.oss.model.GeneratePresignedUrlRequest;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

import java.net.URL;
import java.time.Instant;
import java.util.Date;
import java.util.Objects;
import java.util.UUID;

@Service
public class DownloadLinkService {
    private static final long URL_TTL_SECONDS = 300L;

    private final StoredFileRepository files;
    private final OSS oss;
    private final OssProperties settings;

    public DownloadLinkService(
            StoredFileRepository files,
            OSS oss,
            OssProperties settings) {
        this.files = files;
        this.oss = oss;
        this.settings = settings;
    }

    public DownloadLink issue(
            UUID fileId,
            String callerTenantId,
            String callerUserId) {

        StoredFile file = files.findById(fileId)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND, "File not found"));

        // Demo policy: only the owner within the same tenant can download.
        // For shared files, replace with real system business permissions.
        if (!Objects.equals(file.tenantId(), callerTenantId)
                || !Objects.equals(file.ownerId(), callerUserId)) {
            throw new ResponseStatusException(
                    HttpStatus.NOT_FOUND, "File not found");
        }

        if (!file.ready()) {
            throw new ResponseStatusException(
                    HttpStatus.CONFLICT, "File is not ready");
        }

        // Defense-in-depth: DB key must belong to the tenant prefix.
        String prefix = "tenants/" + file.tenantId() + "/";
        String objectKey = file.objectKey();
        if (objectKey == null
                || !objectKey.startsWith(prefix)
                || objectKey.length() <= prefix.length()) {
            throw new IllegalStateException("Invalid object key");
        }

        Instant expiresAt = Instant.now().plusSeconds(URL_TTL_SECONDS);

        GeneratePresignedUrlRequest request =
                new GeneratePresignedUrlRequest(
                        settings.bucket(), objectKey, HttpMethod.GET);

        request.setExpiration(Date.from(expiresAt));

        // Optional: force browser download instead of inline preview.
        // Fixed name is safe for demo; real names need sanitization/encoding.
        request.getResponseHeaders()
                .setContentDisposition(
                        "attachment; filename=\"download.bin\"");

        URL signed = oss.generatePresignedUrl(request);
        return new DownloadLink(signed.toExternalForm(), expiresAt);
    }
}
~~~

The crux is that the client-supplied `fileId` is used only for **record lookup**, while `bucket` and `objectKey` come from the server after authorization. TTL is anchored to a single timestamp passed to the SDK. This generates a signed link for **HTTP GET**, never accidentally granting `PUT`, `DELETE`, or prefix-wide access.

**Because signing happens locally**, a successful `generatePresignedUrl(...)` call **does not prove** the object exists or that the recipient can definitely download it. If existence must be verified before issuing a URL, you can call `doesObjectExist`/`headObject` on OSS first, at the cost of extra latency and request charges; a race condition can still alter state between HEAD and GET. When file metadata is recorded after upload completes, the common pattern is issuing URLs only for `READY` records and handling 404 at the GET step.

## 7. Controller returning the URL after authentication

Assume the backend verifies a JWT from a trusted issuer and the token carries a `tenant_id` claim issued by the identity provider. Never accept tenant claims from query parameters or request bodies.

**`FileDownloadController.java`:**

~~~java
package demo.files;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

import java.util.UUID;

@RestController
@RequestMapping("/api/files")
public class FileDownloadController {

    private final DownloadLinkService links;

    public FileDownloadController(DownloadLinkService links) {
        this.links = links;
    }

    @GetMapping("/{fileId}/download-link")
    public ResponseEntity<DownloadLink> link(
            @PathVariable UUID fileId,
            @AuthenticationPrincipal Jwt jwt) {

        String tenantId = jwt.getClaimAsString("tenant_id");
        if (tenantId == null || tenantId.isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.FORBIDDEN, "Missing tenant information");
        }

        DownloadLink result =
                links.issue(fileId, tenantId, jwt.getSubject());

        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .header("Referrer-Policy", "no-referrer")
                .body(result);
    }
}
~~~

**`SecurityConfig.java`** — illustrative configuration for an OAuth 2 Resource Server authenticating all endpoints:

~~~java
package demo.files;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(a -> a.anyRequest().authenticated())
                .oauth2ResourceServer(o -> o.jwt(Customizer.withDefaults()))
                .build();
    }
}
~~~

Production also needs proper `issuer-uri` or `jwk-set-uri` settings, issuer/audience validation, and CORS/CSRF rules matching the frontend. If using sessions/cookies or an API Gateway instead of JWTs, adapt the authentication layer while preserving **`fileId` + tenant + business authorization** checks. Never trust an unverified/unsigned token's `tenant_id` claim.

### 7.1. API contract

~~~http
GET /api/files/35de9075-0c73-47cf-ac17-e0b2e156d956/download-link HTTP/1.1
Authorization: Bearer <application-access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Referrer-Policy: no-referrer

{
  "url": "https://example-private-documents.oss-cn-hangzhou.aliyuncs.com/tenants/tenant-a/reports/report-2026.pdf?x-oss-date=...&x-oss-expires=300&x-oss-signature=REDACTED",
  "expiresAt": "2026-11-29T02:05:00Z"
}
~~~

This is a **backend-defined response**, not a default OSS response format. In the example, `expiresAt` is a fixed timestamp for illustration; in production it comes from `Instant.now()`.

Recommended status code table:

| Backend HTTP | Situation | Meaning |
|---|---|---|
| 200 | Authenticated, authorized, file READY, signed successfully | Client receives link |
| 401 | Missing or invalid token | Re-authenticate/refresh session |
| 403 | Valid identity but missing required context or denied by app policy | Link refused |
| 404 | File does not exist **or outside caller's scope** | Prevents enumerating other tenants' IDs |
| 409 | File not READY, currently scanning/pending review | Display status, retry once ready |
| 429 | Link-issuance rate limit exceeded | Slow down request rate |
| 5xx | OSS config, provider, or backend error | Log correlationId, investigate, never leak credentials |

Never turn backend errors into messages exposing sensitive `objectKey`s, AccessKeys, STS tokens, full signed URLs, or stack traces.

## 8. How frontend/mobile clients consume the URL

The client simply calls **the backend using application authentication**, obtains the URL, and navigates the browser to the OSS URL. Never send the `Authorization: Bearer <app-token>` header to OSS.

~~~javascript
async function downloadFile(fileId, appAccessToken) {
  const response = await fetch(
    "/api/files/" + encodeURIComponent(fileId) + "/download-link",
    {
      method: "GET",
      headers: {
        "Authorization": "Bearer " + appAccessToken,
        "Accept": "application/json"
      },
      cache: "no-store"
    }
  );

  if (!response.ok) {
    throw new Error("Could not issue download link: " + response.status);
  }

  const link = await response.json();
  // Navigate to OSS; the browser handles download/Content-Disposition.
  window.location.assign(link.url);
}
~~~

To stay on the current page, create an `<a>` element in JavaScript, set `href` to the signed URL, and click it; display filename and download behavior depend on the OSS `Content-Disposition` header and browser behavior. In SPAs, **fetching the whole file into a Blob** consumes heavy memory on large files; prefer native browser downloads.

**CORS behaves differently depending on download method:**

- Navigating the browser directly to the OSS URL to download typically **does not require OSS CORS configuration for JavaScript**.
- Calling `fetch(url)` and reading the body/headers in JavaScript from another origin **does require** proper OSS CORS configuration: exact origin, `GET`/`HEAD` methods, allowed headers, and exposed headers to read `Content-Disposition`, `ETag`, etc.
- CORS **does not replace** authentication or RAM permissions; it is a browser enforcement rule. Native apps, `curl`, and anyone holding a signed URL are not restricted by browser CORS.

Mobile apps can use an HTTP client/`DownloadManager` to save to storage; handle error codes, range/resume if needed, and URL expiration while queued. When a URL nears expiry before starting a new request, call the backend endpoint for a fresh URL.

## 9. TTL, expiration, and URL security characteristics

### 9.1. How short should the TTL be?

For personal files, internal reports, or invoices, **5 minutes** is a practical operational baseline, not a universal rule.

| Content type | Reference TTL | Rationale |
|---|---|---|
| Sensitive documents, immediate download only | 30–120 seconds | Shrinks link exposure window; consider slow connections |
| Standard documents, browser download | 3–10 minutes | Balances UX and link reuse window |
| Large files or mobile clients with retries | 5–30 minutes, evaluated case-by-case | May need fresh links per retry/resume |
| Controlled public sharing | Custom policy design | Never default to multi-day links for private data |

OSS Signature V4 allows a maximum validity of **7 days**, yet **applications should choose much shorter TTLs** suited to the use case. With STS, link usability also depends on token lifetime, RAM permissions, and related policies; never assume a URL signed with a 1-hour TTL will work for the full hour if the temporary credential expires sooner.

### 9.2. What happens when a URL expires?

For **new** GET requests arriving after expiration, OSS rejects the expired signature. If a download session started legitimately before expiration, the behavior of an already-open connection depends on the service and network; do not promise "byte-exact cutoff at the exact expiration second". For multi-part/range downloads, resuming after expiry may require a new URL.

Commonly misunderstood limitations:

- **Not a one-time link:** someone else can reuse a leaked URL before it expires.
- **Does not auto-revoke on user logout:** OSS validates URLs independently of application sessions.
- **Does not auto-revoke when permissions are removed in DB:** revoking internal permissions stops **new** URLs, while previously issued URLs can remain valid.
- **No backend session check on OSS GET:** per-byte/per-request enforcement requires another model such as a proxy or controlled access gateway.
- **No byte/download-count quota:** TTL is a time limit, not a bandwidth or download-count limit.

### 9.3. Preventing URL leakage

A presigned URL is temporary access material and should be protected like a short-lived secret.

1. **HTTPS end-to-end:** both backend and OSS URLs must use HTTPS; avoid mixed content.
2. **Never log full signed URLs** in application logs, reverse proxies, APM, analytics, crash reports, browser error reports, or helpdesk tickets.
3. Link-issuing responses must carry `Cache-Control: no-store`; set `Referrer-Policy: no-referrer` on the download page and avoid embedding URLs on pages running untrusted scripts/analytics.
4. **Never send URLs via email/chat** unless intentional controlled sharing is required; recipients can forward them.
5. Avoid keeping URLs in the DOM long-term, `localStorage`, or browser history unnecessarily. On error, log `fileId`/`correlationId` instead of the full query signature.
6. Rate-limit the link-issuing endpoint per user/tenant/IP; cap how many links can be issued for one file in a short window if abuse is possible.
7. Never enable public caching on responses returning URLs; caching layers must never mix cache keys and hand one user's URL to another user.

**Note:** OSS, CDNs, and browsers maintain their own logs and caches. Setting `no-store` on the **backend** response does not automatically apply to cached copies of the **object payload**. Configure `Cache-Control` on the OSS object/CDN when caching payload content is sensitive.

## 10. Download headers: filename, preview, and MIME type

By default, browsers choose between downloading and previewing based on `Content-Type`, `Content-Disposition`, domain, and browser policies. In the example, the service uses:

~~~java
request.getResponseHeaders()
        .setContentDisposition("attachment; filename=\"download.bin\"");
~~~

When preserving real filenames, sanitize `originalName`. For ASCII names, whitelist alphanumeric characters, dots, underscores, and hyphens, falling back to a default if invalid. For Unicode, apply standard-compliant header encoding and test across browsers, SDKs, proxies, and OSS. **Never concatenate raw user-supplied filenames** into `Content-Disposition`, as control characters or quotes allow header injection.

The OSS SDK supports **response header overrides** for presigned URLs. Configure response overrides **on the request before signing**, rather than appending `&response-content-disposition=...` after generation. To preview PDFs/images, consider `inline` and appropriate MIME types while evaluating malicious-content risks—especially user-uploaded HTML/SVG.

Set accurate `Content-Type` metadata right at upload time. For untrusted files, preferring `attachment` over `inline` reduces the risk of browsers executing content on your organization's origin.

## 11. Advanced: versioning, changing objects, and revocation

### 11.1. Objects can be overwritten

If the same `objectKey` is overwritten while a link is valid, a GET URL specifying only the key may serve the **latest content** per OSS behavior. For approved invoices or legal records requiring immutability, use **non-reused keys** (such as UUIDs or content hashes) or **object versioning**.

When versioning is enabled and a link must pin a **specific version**, include `versionId` in the **signing request's query parameters** before generating the signature:

~~~java
import com.aliyun.oss.HttpMethod;
import com.aliyun.oss.model.GeneratePresignedUrlRequest;
import java.net.URL;
import java.util.Date;
import java.util.Map;

GeneratePresignedUrlRequest request =
        new GeneratePresignedUrlRequest(bucketName, objectKey, HttpMethod.GET);
request.setExpiration(new Date(System.currentTimeMillis() + 300_000L));
request.setQueryParameter(Map.of("versionId", trustedVersionId));

URL url = oss.generatePresignedUrl(request);
~~~

This supplemental snippet assumes an existing `OSS oss` client and backend variables. `trustedVersionId` must come from protected metadata; version access rights and retrieval behavior follow OSS documentation.

### 11.2. What if an issued URL must be invalidated?

There is no single application-level "revoke URL by `fileId`" button that instantly invalidates an unexpired OSS link. Countermeasures depend on the scenario:

- **Block new links:** mark the DB record `REVOKED`/`DELETED` and update sharing permissions.
- **Block actual OSS downloads:** delete/move the object, or adjust policies/credentials/access keys appropriately and verify impact. This affects the broader system and can break other legitimate links.
- **Shrink the risk window:** use short TTLs, narrow RAM scopes, per-object/version links, and strict cache controls.
- **Near-instant revocation requirement:** use a backend proxy or access layer that **authorizes every request**, accepting the added cost and latency.

When using a CDN, account for cache TTLs and separate invalidation/URL authentication mechanisms. OSS signature expiration **does not necessarily mean** CDN-cached copies vanish immediately if the CDN is configured to serve from cache.

## 12. Common errors and diagnostics

Distinguish **backend link-issuing errors** from **OSS GET errors**.

| Stage | Symptom | Possible cause | Resolution |
|---|---|---|---|
| Backend authN | HTTP 401/403 | JWT wrong issuer/audience, expired session, missing tenant claim | Fix auth; do not issue link |
| Backend authZ | HTTP 404/403 | Different tenant/owner, file revoked | Check ACLs, shares, DB query |
| Backend status check | HTTP 409 | File not READY, scanning/pending approval | Wait for workflow completion |
| Backend signing | Exception/config | Credential provider cannot find key, invalid region/endpoint | Check RAM role/provider and config, never log secrets |
| OSS GET | 403 `AccessDenied` | Signing identity lacks `oss:GetObject`, deny policy, STS restricted | Check RAM/bucket policy and object resource |
| OSS GET | 403 `SignatureDoesNotMatch` | URL modified, wrong endpoint/region/signature, encoding mismatch | Never append/edit query params; regenerate with V4 via SDK |
| OSS GET | 403 `RequestTimeTooSkewed` or time error | Clock skew too large, invalid timestamp | Sync NTP, check signing server clock |
| OSS GET | 403 expired URL | Past TTL, STS expired, or policy changed | Request fresh link after backend permission check |
| OSS GET | 404 `NoSuchKey` | Object deleted, wrong key/case, incomplete upload | Reconcile metadata with OSS state |
| OSS GET | Browser CORS error | Cross-origin JS `fetch` without matching OSS CORS | Configure CORS or switch to direct navigation download |
| OSS GET | Private/internal URL unreachable | Backend signed using VPC-only internal endpoint | Sign with reachable public/custom domain |
| Client previews instead of downloading | Browser renders inline | Wrong MIME type/`Content-Disposition` | Set response override before signing |

**Never assume every HTTP 403 means "link expired".** Inspect `Code`, `Message`, and `RequestId` in the OSS response. Log `RequestId` for troubleshooting, while **never logging the full URL**. `SignatureDoesNotMatch` is especially common when apps double-URL-encode keys, change the signed hostname, or append query parameters manually after generation.

### 12.1. Proper logging and auditing

When **issuing a link**, log a business event:

~~~json
{
  "event": "download_link_issued",
  "fileId": "35de9075-0c73-47cf-ac17-e0b2e156d956",
  "tenantId": "tenant-a",
  "userId": "user-17",
  "ttlSeconds": 300,
  "result": "ALLOWED",
  "correlationId": "trace-example-27"
}
~~~

This logs that a link was **issued**, **not proof** that the client downloaded the file. To audit actual downloads, use OSS access logging, CDN logs, or a reconciling download proxy. For highly sensitive files where proof of recipient read is mandatory, a simple signed GET URL may not satisfy business requirements.

Avoid high-cardinality `fileId` or `RequestId` values in aggregated metric labels. Track total links issued, denials, signing failures, GET error rates, egress bytes, p95 latency, and request counts by tenant/product within your observability budget.

## 13. Rate limiting, scalability, and cost

A large-scale Java service can issue thousands of signed URLs per minute because signing runs locally in the SDK without streaming file payloads. Still:

- **Rate-limit the link-issuing API**, as one account could request massive numbers of links to abuse read access or drive data egress.
- **Never cache signed URLs across users**: access conditions differ, and wrong cache keys leak links.
- **Skip `HEAD` object on every link request** when metadata is reliable and upload workflows maintain consistent status; `HEAD` adds latency and request charges.
- **Use proper connection pooling** whenever the backend calls OSS; keep a singleton client bean rather than creating one per request.
- **Monitor egress**: streaming directly from OSS saves Java resources, yet still incurs request, storage, Internet egress, and/or CDN charges.
- **Large files/poor networks**: consider Range support, resume, and refreshing links before new GETs when expired; avoid stretching TTL excessively just for a few slow connections.
- **Metadata lifecycle**: DB file deletion and object deletion should go through a retryable/reconcilable workflow to prevent orphan objects or broken links.

When adding a CDN, compare two designs directly: presigned OSS URLs to origin vs CDN-native signed URLs/cookies. Design origin protection so neither the CDN nor users can bypass download policies accidentally.

## 14. Defense in depth: design checklist

An API that simply returns 200 for any logged-in user is **not secure enough**. At minimum, enforce:

| Layer | Required check |
|---|---|
| Identity | JWT/session from a trusted issuer; verify signature, issuer, audience, expiry |
| Authorization | Verify `fileId` belongs to tenant, owner/shared ACL, and is not revoked |
| Data boundary | `bucket` and `objectKey` come solely from backend; prevent cross-tenant reads |
| Credentials | RAM role/STS, minimal `oss:GetObject` scope, no hardcoded secrets |
| Signature | OSS V4, GET only, right endpoint/region, short TTL, no post-sign URL edits |
| Browser | HTTPS, `no-store`, `Referrer-Policy`; understand CORS and download/preview risks |
| Storage | Private bucket, appropriate ACL/bucket policy, encryption as needed, object/version lifecycle |
| Monitoring | Audit link issuance, OSS access logs, alert on anomalous denials/throttling/egress |
| Revocation | Understand URLs remain valid until expiry; use proxy if instant revocation is required |
| Multi-tenancy | Test cross-tenant, cross-user, admin roles, and malformed object keys/paths |

Specifically, **never treat "key starts with `tenants/`" as the sole authorization check**. The prefix check in the example is purely **defense-in-depth** after checking permissions via the DB record and trusted identity.

## 15. Self-implementable test scenarios

You do not need multiple production accounts. Mock `StoredFileRepository` and `OSS` for unit tests, then run integration tests against a dedicated private bucket.

| Test | Input/scenario | Expected result |
|---|---|---|
| A | Missing or invalid token | HTTP 401; never hits repository/signer |
| B | Non-existent `fileId` | HTTP 404; never signs |
| C | `fileId` belongs to another tenant | HTTP 404; never signs, leaks no metadata |
| D | Right tenant, different owner | HTTP 404; never signs |
| E | File not READY/quarantined | HTTP 409; never signs |
| F | Metadata has invalid object key prefix | Internal data error; refuses to sign invalid key |
| G | Valid owner, tenant, and READY file | HTTP 200; GET URL with 300s TTL |
| H | Append query param to URL after signing | OSS rejects signature if signed fields are altered |
| I | Use URL after expiration | OSS rejects; client requests new URL after auth check |
| J | Cross-origin browser fetch | Succeeds when OSS CORS is properly configured |
| K | Backend signs with STS expiring before TTL | GET may be rejected early by OSS; align link/provider lifetimes |
| L | Share URL with unauthenticated user | Works until expiry if OSS conditions hold; documented risk to control |
| M | Filename contains CRLF/quotes | Filename sanitized; no header injection |
| N | Same-key object overwrite | Verify immutable key design or `versionId` prevents content swap |

### 15.1. Testing with curl and browsers

Call the backend with a valid account, grab `url`, and run:

~~~bash
# Assign signedUrl in your shell to the URL returned by the backend.
# Avoid pasting full URLs into shared log tools.
curl -L --fail --output downloaded.bin "$signedUrl"
~~~

This example targets shells supporting `$signedUrl` such as Bash. In PowerShell, assign the URL string from the backend to a PowerShell variable and run `Invoke-WebRequest -Uri $signedUrl -OutFile downloaded.bin`.

Next, request the same `fileId` with a different tenant account: the **backend** must reject it before issuing any URL. Also test an expired URL to distinguish backend link-issuance errors from OSS errors.

### 15.2. Unit tests for link-issuing logic

Use JUnit/Mockito to mock the repository and SDK, verifying:

1. `verifyNoInteractions(oss)` when the file is missing, wrong tenant/owner, or not READY.
2. For valid files, use `ArgumentCaptor<GeneratePresignedUrlRequest>` to verify bucket/key, `GET`, expiration, and response headers set before signing.
3. TTL stays within allowed limits, never exceeding policy.
4. Controller sets `Cache-Control: no-store` and exposes no sensitive metadata.
5. Real integration test using credentials scoped solely to `oss:GetObject` on a test bucket—never an admin account.

When mocking `OSS.generatePresignedUrl` with Mockito to return a dummy `URL`, unit tests do not verify cryptographic signatures. Signature verification requires controlled integration tests against real OSS.

## 16. Lab exercise: multi-tenant private invoice download portal

**Context:** a Java app manages invoices for multiple stores; PDFs are generated by a batch job, uploaded to a private bucket, and recorded with `tenantId`/`ownerId` metadata in a database. Store owners may download only their own store's invoices.

Implementation requirements:

1. Create a `files` metadata table (ID, tenant, owner, object key, display name, status).
2. Build `GET /api/files/{id}/download-link` with JWT authentication; return 404 on wrong tenant/owner, 409 if not READY.
3. Use OSS Java SDK configured with Signature V4, issuing only signed `GET` URLs with a 5-minute TTL.
4. Frontend opens the link directly without sending the app bearer token to OSS; browser saves the file with `Content-Disposition: attachment`.
5. Add link-issuance audit events, per-user rate limiting, and 401/403/404/409/5xx error metrics.
6. Test two tenants, a locked file, a deleted file, an expired URL, and a shared link.
7. Compare signed URL vs streaming proxy if the business requires instant link revocation upon permission loss.

**Completion criteria:** zero cross-tenant data leaks, bucket stays private, no hardcoded credentials, GET-only links with accurate TTL, controlled logs/audits, and clear handling of backend vs OSS errors.

## 17. Self-check questions

1. Why does successfully generating a signed URL not prove that the object exists?
2. What must the backend verify before signing a link for a client-supplied `fileId`?
3. How many times can a 5-minute signed URL be opened within 5 minutes, and why?
4. If a user's permission is revoked in the DB after receiving a URL 4 minutes ago, does that URL still work?
5. Why must you never append `response-content-disposition` to a URL after the SDK signs it?
6. When does a browser need OSS CORS, and when is direct navigation sufficient?
7. If STS expires in 2 minutes while the URL declares `x-oss-expires=600`, can you assume the URL works for all 10 minutes?
8. What are the differences among OSS SDK Java V1, OSS SDK Java V2, and Alibaba Cloud OpenAPI SDK V2.0?
9. Why can a non-versioned, reused object key serve unintended content after an overwrite?
10. What signals distinguish permission, signature, timeout, and missing-object errors?

## 18. Official references

- [Alibaba Cloud OSS — Download an object using a presigned URL (Java SDK V1)](https://www.alibabacloud.com/help/en/oss/developer-reference/download-using-a-presigned-url) — Java URL generation examples, V4 signing, GET, `versionId`, custom domains, `Content-Disposition`, and `oss:GetObject` permissions.
- [Alibaba Cloud OSS — Recommended V4 signatures in presigned URLs](https://www.alibabacloud.com/help/en/oss/developer-reference/add-signatures-to-urls) — signed URL mechanics and OSS Signature V4.
- [Alibaba Cloud OSS — Using presigned URLs to download or preview files](https://www.alibabacloud.com/help/en/oss/user-guide/how-to-obtain-the-url-of-a-single-object-or-the-urls-of-multiple-objects) — time-limited link mechanics and V4 parameters.
- [Alibaba Cloud OSS — Force download with Content-Disposition](https://www.alibabacloud.com/help/en/oss/how-to-make-sure-that-an-oss-object-is-downloaded-when-it-is-accessed-by-using-a-custom-domain-name) — forcing downloads via response overrides.
- [Alibaba Cloud OSS — Get started with OSS SDK for Java 2.0](https://www.alibabacloud.com/help/en/oss/developer-reference/oss-sdk-for-java-2-0/) — OSS Java V2 library and new client model.
- [Alibaba Cloud OSS SDK Java V2 — official repository](https://github.com/aliyun/alibabacloud-oss-java-sdk-v2) — APIs and samples for the new version; avoid mixing imports with SDK V1.
- [Alibaba Cloud OSS SDK Java V1 — official repository](https://github.com/aliyun/aliyun-oss-java-sdk) — `com.aliyun.oss:aliyun-sdk-oss` library.

**Key takeaway:** the backend **authorizes access against real file metadata**, the OSS SDK **signs a GET for a verified object with a short TTL**, the browser **downloads directly from OSS**, and the system must treat every signed URL as a temporary access capability that can be copied and reused until it expires.
