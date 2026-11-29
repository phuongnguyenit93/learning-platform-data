# Cấu hình secrets, tài khoản dịch vụ và quyền hệ điều hành tối thiểu

## Mục tiêu và bối cảnh

Trong chương **Triển khai, vận hành và nâng cấp** của module **SPRING_AI_MCP**, bài học này tập trung vào ba lớp bảo vệ có quan hệ chặt chẽ: **quản lý secrets**, **định danh tài khoản dịch vụ (service/workload identity)** và **nguyên tắc quyền tối thiểu của hệ điều hành (OS least privilege)**.

Spring AI triển khai khả năng kết nối Model Context Protocol để ứng dụng AI truy cập **tools, resources và prompts** theo một hợp đồng chung. Khi chạy thật, MCP Server có thể đọc dữ liệu khách hàng, truy vấn database, gọi API thanh toán hoặc thực thi tiến trình cục bộ. MCP Client trong ứng dụng `ChatClient` có thể gửi requests tới một hoặc nhiều servers. Những khả năng ấy chỉ an toàn khi secrets không bị rò, mỗi workload có danh tính và quyền riêng, và process/container không được cấp đặc quyền rộng hơn cần thiết.

**Mục tiêu quan trọng nhất:** một lỗi trong tool handler, một prompt injection hoặc một MCP Server bên ngoài bị chiếm quyền **không được tự động mở đường tới toàn bộ filesystem, credentials và hệ thống nội bộ**.

Sau bài, bạn có thể:

- Phân biệt **secret**, **access token**, **OAuth client credential**, **service account**, **end-user principal**, **MCP session** và **quyền hệ điều hành**.
- Vẽ mô hình đe dọa theo **STDIO**, **Streamable HTTP** và các kết nối giữa MCP Server với backend.
- Xây inventory secrets theo **owner, phạm vi, môi trường, mục đích, thời hạn, cơ chế cấp và thu hồi**.
- Dùng các phương án phù hợp để cung cấp secret cho ứng dụng Spring Boot: **secret manager/workload identity**, file mount chỉ đọc, systemd credentials hoặc biến môi trường có kiểm soát.
- Thiết lập **service account không đặc quyền**, filesystem read-only khi phù hợp, thư mục ghi riêng, network egress allowlist và giới hạn tiến trình.
- Hiểu bảo vệ process **STDIO** khác HTTP server chạy như một dịch vụ lâu dài như thế nào.
- Thiết kế mẫu **systemd** và **Kubernetes securityContext** với lưu ý thực tế về JVM, readiness, phiên giao thức và secrets.
- Không nhầm service account của host với **danh tính người dùng cuối** đang hỏi `ChatClient`, hoặc coi một API key là quyền đầy đủ cho mọi tool.
- Xoay vòng credential/certificate an toàn, kiểm cấu hình khi triển khai/nâng cấp và xử lý sự cố lộ secret.
- Viết test chứng minh user/process thật sự **không thể** làm điều nằm ngoài phạm vi được cấp.

Ví dụ xuyên suốt: ứng dụng Spring AI `support-host` kết nối `orders-mcp`. MCP Server cung cấp tool `get_order_status` (đọc) và `cancel_order` (ghi). Server cần credential để gọi `orders-backend`, nhưng không được nhận quyền quản trị toàn database, quyền đọc credentials của các workload khác hoặc khả năng gọi tùy ý các host trên mạng.

> **Lưu ý phiên bản:** Spring AI MCP starters, MCP Java SDK, Spring Boot, OAuth integration, phiên bản Linux/systemd, Kubernetes và container runtime đều thay đổi theo thời gian. Các manifests, Java classes, lệnh và HTTP messages dưới đây là **mẫu kiến trúc và lab**, phải kiểm version, transport, API thực và policy tổ chức trước khi dùng production. MCP không tự định nghĩa cách hệ điều hành cấp file permissions, cách Kubernetes mount secrets hoặc cách một cloud IAM phát token. Một phần nội dung áp cho platform bên dưới Spring AI chứ không phải một tính năng annotation `@McpTool`.

## 1. Ranh giới tin cậy và tài khoản cần bảo vệ

```mermaid
flowchart LR
    U["Người dùng cuối"] --> H["Spring AI Host<br/>ChatClient + MCP Client"]
    H -->|"OAuth token dành cho MCP resource<br/>qua HTTPS"| S["orders-mcp<br/>MCP Server"]
    S -->|"Workload credential riêng<br/>hoặc service identity"| B["Orders backend"]
    B --> D["Database / các tài nguyên được cấp quyền"]
    H -. "ToolCallback được chọn theo quyền" .-> S
    V["Secret manager / identity provider"] -->|"Cấp secret/token theo policy"| H
    V -->|"Cấp credential riêng"| S
    OSH["OS/container sandbox host"] --> H
    OSS["OS/container sandbox server"] --> S
```

Có ít nhất **bốn loại danh tính**:

| Danh tính | Ví dụ giả lập | Chứng minh điều gì? | Không chứng minh điều gì? |
| --- | --- | --- | --- |
| **Người dùng cuối** | `employee-42` | Ai đã đăng nhập/ủy quyền cho tác vụ. | Không mặc nhiên được truy cập mọi MCP tool. |
| **MCP Client/workload identity** | `support-host-prod` | Ứng dụng nào kết nối tới MCP Server. | Không tự mang quyền của mọi end user trên host. |
| **MCP Server workload identity** | `orders-mcp-prod` | Process nào gọi backend/API. | Không biến server thành admin mọi database. |
| **OS/service account** | Unix `mcp-orders`, Windows service identity | Process chạy dưới quyền tài khoản nào trên máy. | Không chứng minh user đang chat là ai, không tự có OAuth delegation. |

**Một process có danh tính OS hợp lệ vẫn có thể xử lý một yêu cầu không được phép**. Vì vậy, không dùng quyền file hay service account làm thay thế cho **application authorization theo tool, tenant và đối tượng**.

### Những bí mật và khả năng đang nằm trên đường đi

- Token hoặc credential host dùng để gọi MCP Server qua HTTP.
- Credential `orders-mcp` dùng để gọi orders backend.
- API key dành cho model provider, nếu host dùng provider bên ngoài.
- Khóa ký mã hóa, truststores, private keys/certificates cho TLS hoặc mTLS.
- Database username/password hoặc quyền IAM cấp database token.
- Credentials của container registry, deployment agent, CI/CD.
- Session cookies, refresh tokens, access tokens hoặc signing materials.
- Local file paths hoặc process environment chứa những giá trị trên.

Một prompt injection nằm trong `resources/read` hoặc `tools/call` result **không có quyền hợp pháp yêu cầu in credentials**. Nhưng nếu process có thể đọc mọi environment variable hoặc thư mục chứa secrets và có tool chạy shell tùy ý, prompt injection có thể kết hợp với lỗi tool để dẫn đến rò rỉ thật. Đó là lý do phải phối hợp **code policy + sandbox + secrets isolation**.

## 2. Secrets, configuration và credentials không phải một loại

| Loại dữ liệu | Ví dụ | Có được ghi vào repo/log? | Cách quản lý |
| --- | --- | --- | --- |
| **Config không bí mật** | Transport `streamable-http`, tên tool, port, timeout | Có thể, nếu không chứa topology nhạy cảm theo chính sách. | Config versioned, review. |
| **Secret tĩnh** | Backend API key, password | **Không** | Secret manager/mount an toàn, rotate/revoke. |
| **Credential ngắn hạn** | OAuth access token, DB IAM token | **Không** | Lấy từ identity provider, cache an toàn với expiry và audience. |
| **Private key** | TLS/mTLS signing key | **Không** | KMS/HSM hoặc key store, quyền truy cập chặt. |
| **Public certificate/JWKS** | Chứng thư công khai của issuer | Có thể là public nhưng vẫn phải kiểm trust/version. | Pin trust/issuer hoặc quản lý CA theo policy. |
| **Identity name** | `orders-mcp-prod` | Thường không bí mật; vẫn có thể nhạy cảm. | Quản lý registration và role. |
| **Token/session ID** | `Mcp-Session-Id`, cookie | Không phải lúc nào cũng là secret cấp quyền nhưng có thể bị lạm dụng. | Tránh log/URL, ràng buộc vào principal/session. |
| **MCP tool argument** | `orderId`, `reason` | Có thể là dữ liệu cá nhân. | Validate; không tự coi là credential hay principal. |

**Secret không nên có mặt trong tool input schema**, prompt hay resource, ngay cả khi tool đó “chỉ dùng nội bộ”. Nếu LLM có thể điền một trường `apiKey`, bạn đã đưa vấn đề xác thực vào một vùng không đáng tin.

### Cẩn thận với “mã hóa” và “ẩn bằng Base64”

Base64 chỉ là encoding, không phải encryption. Một API key Base64 trong `application.yml`, Docker image layer hoặc repository vẫn là secret đã lộ. Tương tự, biến môi trường không tự mã hóa giá trị; việc tách secret khỏi source code chỉ là **một bước**.

## 3. Ma trận đe dọa khi triển khai MCP

| Kịch bản | Nguồn rủi ro | Hậu quả | Biện pháp chính |
| --- | --- | --- | --- |
| Hardcode model API key vào JAR | Build artifact/repo bị đọc | Lộ credential dùng chung | Secret manager, không build secret vào image, quét CI. |
| STDIO server chạy bằng user quản trị | Tool bị khai thác | Đọc/ghi rộng filesystem hoặc chạy lệnh nguy hiểm | Process account riêng, sandbox, hạn chế executable và network. |
| MCP HTTP Server không kiểm token | Remote client bất kỳ | Gọi tools không được phép | OAuth-based HTTP auth hoặc cơ chế riêng có đánh giá, TLS. |
| Dùng token audience sai | Token passthrough | Truy cập nhầm protected resource | Kiểm issuer/audience/resource/scopes. |
| Một key cho mọi tenants | Lộ hoặc lạm dụng key | Không truy vết được caller, quyền quá rộng | Credential riêng, least privilege và object authorization. |
| Kubernetes pod có quyền cluster-admin | Container bị chiếm | Thao tác rộng trên cluster | ServiceAccount và RBAC tối thiểu, không mount API token nếu không cần. |
| Container chạy root và writable filesystem | RCE/tool abuse | Thay binary/config, leo thang phạm vi | Non-root, read-only rootfs, drop capabilities, seccomp. |
| Tool cho gọi URL tùy ý | SSRF/prompt injection | Truy cập metadata service/nội bộ | Egress allowlist, URL parsing, DNS/IP validation. |
| Secret trong environment của process con | Host launch STDIO không kiểm soát | MCP Server bên ngoài đọc được keys của host | Chỉ truyền env vars cần thiết, allowlist env khi spawn. |
| Credential trong logs/traces | Debug instrumentation | Rò token qua collector | Structured logging allowlist, redaction, access control. |
| Secret hết hạn khi session còn | Cache sai vòng đời | 401, retry vòng lặp hoặc đặc quyền cũ | Refresh đúng expiry; session không thay authentication. |
| Đổi secret một lượt không có overlap | Rollout chưa đồng bộ | Mất kết nối diện rộng | Rotation có window/dual trust và rollback plan. |
| Service account có quyền ghi toàn database | Logic tool lỗi | Sửa/xóa dữ liệu không liên quan | Role đọc/ghi theo nghiệp vụ; tách roles nếu cần. |

Không có một biện pháp đơn lẻ xử lý hết ma trận. **OS sandbox** giới hạn thiệt hại khi process bị chiếm; **secret isolation** giới hạn credentials có thể bị đánh cắp; **OAuth/authorization** giới hạn caller và hành động; **audit/test** giúp phát hiện lệch cấu hình.

## 4. Thiết kế inventory và vòng đời secrets

Mỗi secret nên có một bản ghi quản lý **không chứa giá trị thực**.

```yaml
secretRef: orders-mcp/backend-read-credential
ownerTeam: order-platform
environment: production
consumerWorkload: orders-mcp-prod
targetResource: orders-backend
purpose: read-order-status
permissionScope: orders.read
storage: organization-approved-secret-manager
injection: readonly-mounted-file
rotationPolicy: versioned-credential-rollout
revocationOwner: security-platform
auditCategory: service-credential
```

Đây là **mẫu metadata do tổ chức tự định nghĩa**, không phải schema MCP hoặc Kubernetes Secret. Tên `orders.read` chỉ minh họa một permission do backend đặt ra.

### Vòng đời chuẩn

```mermaid
flowchart LR
    A["Request + owner approval"] --> B["Provision / issue credential"]
    B --> C["Store in secret manager"]
    C --> D["Deliver only to authorized workload"]
    D --> E["Use with minimum scope"]
    E --> F["Monitor expiry / rotate"]
    F --> D
    F --> G["Revoke old version"]
    G --> H["Audit / retire"]
```

Các bước vận hành:

1. **Xác định owner và resource**: secret phục vụ backend nào, môi trường nào, quyền nào.
2. **Phát hành an toàn**: random/high-entropy, service principal được đăng ký hoặc token ngắn hạn từ identity provider.
3. **Lưu trong kho được phê duyệt**: không commit vào Git, JAR, Docker build arguments, screenshots.
4. **Phân phối theo workload**: chỉ đúng process/pod cần giá trị đó được đọc.
5. **Sử dụng đúng scope/audience**: không dùng một credential của orders để gọi billing.
6. **Quan sát vòng đời**: expiry, lần sử dụng cuối, lỗi auth và các phiên bản còn hoạt động.
7. **Rotation có thử nghiệm**: cấp mới, xác minh workload nhận, ngắt bản cũ.
8. **Thu hồi và xóa phù hợp**: tránh để secret cũ tiếp tục hoạt động trong backup, process memory hay deployment cũ.

**Không phải lúc nào secret cũng cần có dạng chuỗi dài hạn.** Khi hệ thống hỗ trợ workload identity hoặc credential ngắn hạn được cấp động, thường nên ưu tiên loại giảm gánh nặng phân phối và rotation thủ công.

## 5. Các nguồn cấu hình secret: ưu tiên theo mô hình vận hành

| Phương án | Ưu điểm | Rủi ro chính | Hướng dùng |
| --- | --- | --- | --- |
| Secret manager + workload identity | Cấp quyền tập trung, audit, rotate; có thể cấp token ngắn hạn. | Phụ thuộc IAM/network/SDK, cần xử lý outage. | Ưu tiên khi platform hỗ trợ. |
| Mounted secret file chỉ đọc | Không nằm trong command line; có thể cập nhật bằng cơ chế của platform. | File permissions, symlink/path, reload và backup. | Phù hợp systemd/Kubernetes với ACL chặt. |
| Environment variables | Dễ tích hợp framework, CI và local dev. | Có thể lộ qua dump, child processes, introspection, deployment metadata. | Có kiểm soát; hạn chế truyền sang process con. |
| Java keystore/truststore | Quản lý khóa/chứng chỉ theo hệ sinh thái JVM. | Password keystore cũng cần bảo vệ; lưu file sai ACL. | TLS/mTLS/trust anchors theo policy. |
| KMS/HSM | Khóa riêng không cần export khi hỗ trợ. | Cần tích hợp API, quota, latency và quyền sử dụng key. | Key/signing workloads nhạy cảm. |
| File `application.yml` chứa secret | Dễ đọc khi dev. | Git leaks, image layers, artifact reuse. | **Không dùng cho secrets thật**. |
| CLI args/URL query | Tiện thử nhanh. | Lộ trong shell history, process list, access logs. | **Tránh**. |

### So sánh environment với file mount

Cả hai đều có thể là cách đưa dữ liệu vào process, không phải một “kho mật khẩu” tự thân.

- **Environment** có nguy cơ tự động được thừa kế bởi process con; crash dumps và công cụ quản trị có thể thu thập nó.
- **File mount** cần kiểm owner/group/mode, thư mục cha, symlink, path traversal và quyền backup/collector.
- **Secret manager SDK** có thể trả secret trực tiếp trong memory, nhưng vẫn cần cache/refresh/error handling và bảo vệ logs.
- **Dynamic workload token** giảm tồn tại secret tĩnh nhưng cần kiểm issuer, audience, TTL và refresh cadence.

Không nên tuyệt đối hóa “file an toàn hơn environment” ở mọi nền tảng; đánh giá theo threat model, access controls và cách framework sử dụng giá trị.

## 6. Spring Boot: tách cấu hình không bí mật khỏi secret material

Một ví dụ ứng dụng Spring Boot gọi `orders-backend`:

```yaml
# application.yml: chỉ lưu URL và đường dẫn đến credential.
orders:
  backend:
    base-url: "https://orders.internal.example"
    credential-file: "${ORDERS_BACKEND_CREDENTIAL_FILE:/run/secrets/orders_backend_token}"

spring:
  main:
    banner-mode: "off"
```

Trong file trên, giá trị `base-url` là endpoint **minh họa**; `credential-file` là đường dẫn do runtime inject, không phải credential. `spring.main.banner-mode` có thể cần thiết cho STDIO, nhưng **chỉ tắt banner không đủ** nếu Logback hoặc library vẫn ghi stdout; HTTP service có nhu cầu logging khác.

Nếu không dùng mounted file, ứng dụng có thể lấy credential từ một `CredentialProvider` được triển khai bằng secret manager/IAM. **Không cần đọc secret bằng một lớp Spring tự viết nếu platform đã có integration an toàn được hỗ trợ.**

### Cấu hình typed property

```java
package com.example.orders.config;

import java.net.URI;
import java.nio.file.Path;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "orders.backend")
public record OrdersBackendProperties(
        URI baseUrl,
        Path credentialFile) {}
```

Để Spring Boot đăng ký kiểu này, dùng cơ chế được hỗ trợ như `@ConfigurationPropertiesScan` hoặc `@EnableConfigurationProperties(OrdersBackendProperties.class)`. **Không giả định code tự là bean nếu không có đăng ký configuration properties**.

### Đọc secret file như một thành phần riêng

```java
package com.example.orders.security;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class FileSecretSource {

    public String readCurrent(Path configuredPath) {
        if (configuredPath == null) {
            throw new IllegalStateException(
                    "Backend credential path not configured");
        }

        try {
            // Đường dẫn phải do deployment config đáng tin cung cấp,
            // không lấy từ model/tool arguments.
            String token = Files.readString(
                    configuredPath, StandardCharsets.UTF_8).strip();

            if (token.isEmpty() || token.length() > 8192) {
                throw new IllegalStateException(
                        "Backend credential unavailable");
            }
            return token;
        } catch (IOException ex) {
            // KHÔNG log path, exception raw hoặc secret content.
            throw new IllegalStateException(
                    "Backend credential unavailable");
        }
    }
}
```

**Giới hạn ví dụ:**

- Hàm này đọc một secret dạng text để minh họa **separation of concerns**, chưa xử lý secret manager, TTL, rotation, atomic reload hay giới hạn symlink.
- Java `String` là immutable, không thể bảo đảm xóa bí mật khỏi heap sau khi dùng. Với khóa nhạy cảm, cần đánh giá API/cryptographic provider và memory handling; Java array cũng không tự giải quyết heap dump.
- Không trả `String` secret ra handler `@McpTool`, prompt, model, DTO kết quả hoặc logs.
- Tại production, đường dẫn nên được **allowlist/pin** bởi deployment, mount file là secret riêng và kiểm symlink/permissions theo platform.
- Nếu secret thay đổi theo bản phát hành, component đọc/cache cần có chính sách **refresh và fallback** rõ. Đọc file mỗi request có chi phí; cache mà không refresh có thể khiến rotation thất bại.

### Không vô tình để secret lọt trong `toString()`

Một kiểu dữ liệu như:

```java
public record BackendConfig(String baseUrl, String apiKey) {}
```

có thể làm rò secret khi logger in `BackendConfig.toString()`. Ưu tiên **tách config public và secret provider**, tránh record chứa credential có `toString()` mặc định. Nếu phải có object secret, giới hạn API, override repr và **không truyền raw object vào logger**.

## 7. OAuth token và API key: đường HTTP khác đường nội bộ

MCP qua **Streamable HTTP** thường được bảo vệ theo cơ chế ủy quyền dựa trên OAuth của phiên bản MCP tương ứng. Server hoạt động như protected resource/resource server, client gửi access token có hiệu lực.

```http
POST /mcp HTTP/1.1
Host: mcp.orders.example
Authorization: Bearer <access-token-for-orders-mcp>
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}
```

### Hai chiều credential khác nhau

| Kết nối | Ai cấp/kiểm? | Credential phù hợp |
| --- | --- | --- |
| **Host → MCP Server** | Authorization server và MCP protected resource (hoặc auth private extension được đánh giá). | Token đúng issuer/audience/resource/scope, TLS. |
| **MCP Server → orders backend** | Backend/IAM/secret manager. | Workload token/API credential có scope của backend, **không dùng bừa token inbound**. |
| **Host → model provider** | Provider tương ứng. | API key hoặc workload credential **của host**, không trao cho MCP Server. |
| **MCP Server → database** | Database/IAM. | DB role hạn chế hoặc token ngắn hạn, không superuser. |

**Không chuyển nguyên access token của người dùng dành cho host sang MCP Server**, hoặc token dành cho MCP Server sang backend khác nếu audience không khớp. Đó là lỗi **token passthrough**. Nếu thật sự cần ủy quyền thay user ở downstream, sử dụng grant/token exchange/on-behalf-of flow **được authorization server hỗ trợ**, cấp token cho đúng resource.

### Secret của OAuth client cũng có phạm vi

Client secret (nếu OAuth client là confidential client) chứng minh client với authorization server; nó không phải credential để đưa vào `tools/call.arguments`. Public clients có thể dùng PKCE và cơ chế registration phù hợp thay vì lưu client secret trong app phân phối cho người dùng. Đừng mô tả “OAuth = mỗi client đều có client secret”.

### Resource server phải kiểm nhiều hơn chữ ký

Với JWT:

- Xác thực signature/JWKS.
- Kiểm issuer và thời hạn hiệu lực.
- Kiểm **audience/resource** đúng MCP Server đích.
- Kiểm scopes/authorities và policy theo tool.
- Kiểm quyền **trên đối tượng**, ví dụ đơn thuộc tenant nào.

Với opaque tokens, có thể dùng introspection hoặc cơ chế xác minh được AS cung cấp. **MCP session ID không thay access token**, và một HTTP connection còn sống không làm token hết hạn trở nên hợp lệ.

## 8. Tách service-to-service và quyền người dùng cuối

Ví dụ `support-host-prod` phục vụ Alice và Bob trên cùng JVM; host có một service token để gọi MCP Server.

```text
MCP Server thấy:
  client/workload = support-host-prod

Ứng dụng host đang xử lý:
  user = Alice hoặc Bob
```

Nếu token chỉ đại diện cho workload, server **không tự biết** request thuộc Alice hay Bob. Hai mô hình triển khai khác nhau:

1. **Delegated user authorization:** MCP Client nhận token đúng resource và đại diện user theo flow được AS phê duyệt. MCP Server kiểm user/tenant trực tiếp.
2. **Service-to-service authorization:** MCP Server biết client workload, có thể cấp quyền hạn chế và yêu cầu host kiểm user. Với tool nhạy cảm cần thêm cơ chế kiểm tra phù hợp hoặc backend chỉ cho phép tác động trong phạm vi workload được cấp. Không coi một header `X-User-Id` tự khai là bằng chứng user.

Đừng làm:

```json
{
  "name": "cancel_order",
  "arguments": {
    "orderId": "ORD-1001",
    "userId": "admin",
    "tenantId": "other-tenant",
    "isAuthorized": true
  }
}
```

`userId`/`tenantId`/`isAuthorized` trong input không có giá trị chứng minh danh tính. Principal phải được xây từ **request context đã xác thực**, còn service phải kiểm quyền theo tool và object.

## 9. Tài khoản dịch vụ và nguyên tắc quyền tối thiểu

**Service account** là danh tính dùng cho workload thay vì đăng nhập tương tác. Nó cần được cấp **chỉ những quyền cụ thể mà một thành phần cần để vận hành**.

### Nguyên tắc triển khai

- Mỗi workload quan trọng có **identity riêng**; không dùng một tài khoản admin chung cho tất cả MCP Servers.
- Tách môi trường **dev/test/prod**; credential test không có quyền production.
- Hạn chế đăng nhập tương tác và khả năng dùng service credential ngoài workload.
- Không cấp quyền root/Administrator cho JVM chỉ để bind một port cao, đọc config hoặc ghi log.
- Không cho process truy cập credentials của workload khác.
- Giới hạn read/write vào đúng directories và backend APIs.
- Dùng filesystem ACL, SELinux/AppArmor/seccomp hoặc cơ chế sandbox phù hợp thay vì chỉ dựa trên tính thiện chí của code.
- Có owner, ngày rà soát quyền, quy trình vô hiệu hóa tài khoản.
- Kiểm quyền thực tế bằng **negative tests**, không chỉ đọc một file config.

### Bảng phân quyền mẫu

| Tài khoản | Được phép | Không được phép |
| --- | --- | --- |
| `support-host-prod` | Kết nối MCP Server đã duyệt, dùng model provider bằng credential host. | Đọc DB trực tiếp, lấy secret của `orders-mcp`. |
| `orders-mcp-prod` | Đọc đơn trong phạm vi backend, thực hiện cancel khi policy cho phép. | Quản trị mọi tenant, truy cập billing backend, cấp OAuth tokens. |
| `knowledge-mcp-prod` | Đọc tài liệu được công bố, không sửa kho tài liệu nguồn. | Truy cập đơn hàng, secrets của orders. |
| `billing-mcp-prod` | Gọi billing APIs theo scope nghiêm ngặt, audit tác động ghi. | Lấy credential của orders/knowledge, truy cập hệ thống ngoài allowlist. |
| Deployment runner | Đọc image đã duyệt, triển khai vào namespace được chỉ định. | Truy cập bất kỳ secret production hoặc cluster-admin không giới hạn. |

Tên và quyền là **ví dụ**, cần điều chỉnh theo thực tế. Nếu một tool `cancel_order` đòi quyền ghi, không nên cấp quyền update tất cả bảng trong database chỉ vì “server cần ghi”.

## 10. STDIO: quyền của process con là tuyến phòng thủ quan trọng

Trong STDIO, host thường khởi chạy MCP Server như **process con** và trao đổi JSON-RPC qua stdin/stdout. Không có HTTP bearer header theo mặc định ở kênh pipe này.

```mermaid
flowchart LR
    H["Host process"] -->|"Launch command đã cho phép"| P["MCP STDIO child process"]
    H -->|"stdin: JSON-RPC"| P
    P -->|"stdout: JSON-RPC"| H
    P -. "stderr: safe diagnostics" .-> L["Log sink"]
    P -->|"Filesystem + network theo OS account"| R["Allowlisted resources"]
```

### Lỗi đặc trưng: child process thừa kế tất cả secrets

Nếu host khởi chạy process con với environment hiện tại mà không kiểm soát, child có thể thấy:

```text
MODEL_PROVIDER_API_KEY
HOST_OAUTH_CLIENT_SECRET
DATABASE_ADMIN_PASSWORD
ORDERS_BACKEND_TOKEN
OTHER_MCP_SERVER_SECRET
```

Một server bên thứ ba hoặc server bị khai thác có thể đọc những biến đó dù **về nghiệp vụ nó không cần**.

**Giải pháp: chỉ truyền environment allowlist theo đúng server**. Cần phân biệt biến runtime cần thiết (như một vài biến hệ thống) và secret thực sự thuộc server đó.

### Java: tránh copy toàn bộ secrets vào child env

```java
package com.example.host.mcp;

import java.io.IOException;
import java.nio.file.Path;
import java.util.Map;

public final class LocalMcpLauncher {

    public Process launchOrdersServer(
            Path jarFile, Map<String, String> runtimeConfig)
            throws IOException {

        // jarFile phải thuộc danh sách executable/artifact
        // đã được phê duyệt, KHÔNG do LLM cung cấp.
        ProcessBuilder builder = new ProcessBuilder(
                "/usr/bin/java",
                "-jar",
                jarFile.toAbsolutePath().toString());

        // Xóa environment kế thừa trước khi cấp những biến cần thiết.
        Map<String, String> childEnv = builder.environment();
        childEnv.clear();

        // Các biến được cấp phải đến từ deployment registry
        // và credential provider đã được phê duyệt.
        childEnv.put("HOME", "/var/empty");
        childEnv.put("ORDERS_BACKEND_CREDENTIAL_FILE",
                "/run/secrets/orders_backend_token");

        // runtimeConfig tuyệt đối không lấy trực tiếp từ model.
        // Không thêm toàn bộ runtimeConfig một cách mù.
        builder.directory(jarFile.getParent().toFile());

        return builder.start();
    }
}
```

**Lưu ý chính xác:**

- Ví dụ là **mẫu giới hạn environment**, không tự thiết lập một OS identity mới. `ProcessBuilder` thông thường khởi chạy process với **quyền của host process**. Nếu host có quyền quá rộng, child vẫn có quyền ấy ở OS dù env đã lọc.
- `childEnv.clear()` có thể khiến một số runtime/library thiếu biến cần thiết; cần thêm **đúng allowlist biến không bí mật** sau kiểm thử, chứ không trả lại toàn environment.
- Không dùng `Runtime.exec(String)` hoặc shell command do model tạo để mở MCP server không đáng tin.
- `jarFile` phải được kiểm checksum/signature/path allowlist; chỉ có đường dẫn tuyệt đối chưa chứng minh JAR đáng tin.
- Với hệ điều hành Windows, executable path và environment cần điều chỉnh; ví dụ dùng đường Unix.
- `HOME=/var/empty` chỉ là giả định sandbox; cần bảo đảm directory tồn tại và JVM không cần ghi vào nó.
- Truyền riêng credential qua secret file cũng chỉ an toàn nếu child OS account được quyền đọc **đúng một file**, không phải toàn thư mục secrets.

### Cần quyền OS riêng thì làm thế nào?

Một process con được tạo bởi host thông thường **không tự chuyển sang tài khoản không đặc quyền khác**. Muốn tách quyền thực sự, dùng supervisor/service manager, container, sandbox hoặc OS-supported process isolation đã được cấu hình sẵn. Đừng thử chạy một shell lệnh đổi user với password do model cung cấp.

### STDIO stdout và stderr

- `stdout`: chỉ JSON-RPC MCP messages.
- `stderr`: diagnostic logs đã che dữ liệu.
- Không để banner Spring Boot, `System.out.println`, appender log thường xuất vào stdout làm hỏng framing.
- Không vì stdout sạch mà ghi nguyên `Authorization`, env hay tool results vào stderr.

## 11. Quyền filesystem tối thiểu cho MCP workload

Một MCP Server thường cần đọc JAR/config và có thể ghi một thư mục cache/temp, **không cần** quyền sửa mã nguồn, hệ điều hành hoặc secret của các workload khác.

### Quyền mong muốn trên Linux

| Tài nguyên | Quyền dự kiến |
| --- | --- |
| JAR/package đã kiểm duyệt | Read/execute theo cách JVM đọc file, **không cho process tự sửa**. |
| Config không bí mật | Read-only; owner quản lý deployment. |
| Secret file riêng | Read-only đối với workload được duyệt; không readable bởi mọi users. |
| Thư mục làm việc | Có thể read-only; chỉ cấp write khi thật cần. |
| Thư mục temporary | Một vùng riêng, quota và cleanup, tránh /tmp dùng chung khi có thể. |
| Audit/business state | Chỉ đọc/ghi theo role và path cần thiết. |
| Home/admin credential dirs | **Không có quyền**. |
| Docker socket, Kubernetes node socket | **Không mount/không cấp quyền** cho MCP tools thông thường. |

### Các nguyên tắc hệ điều hành

- Bật **no-new-privileges** khi môi trường hỗ trợ.
- Tránh capabilities hệ điều hành không cần, không chạy privileged container.
- Mount code/config read-only; ghi vào directory riêng.
- Dùng `umask` hạn chế quyền file mới và ACL phù hợp.
- Hạn chế process syscalls/capabilities bằng seccomp/AppArmor/SELinux khi platform hỗ trợ.
- Không mount filesystem host rộng hoặc thư mục credentials của toàn cluster.
- Có file descriptor, process, CPU, memory và disk limits để giảm DoS.
- Giới hạn outbound network tới các backend đã duyệt; không để tool có quyền truy cập metadata/loopback/internal URLs tùy ý.

**Quyền file tối thiểu không thay security ở tầng dữ liệu.** Một MCP Server có thể chỉ được đọc một config secret nhưng nếu backend token đó có quyền database admin thì rủi ro vẫn rất lớn.

## 12. systemd: một mẫu chạy MCP HTTP Server không đặc quyền

Với MCP Server triển khai dưới dạng **dịch vụ HTTP lâu dài** trên Linux, systemd có thể quản lý user, secrets, sandbox và lifecycle.

Ví dụ unit file:

```ini
[Unit]
Description=Orders MCP HTTP Server
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=mcp-orders
Group=mcp-orders
WorkingDirectory=/opt/mcp-orders
ExecStart=/usr/bin/java -jar /opt/mcp-orders/orders-mcp.jar

# systemd credential facility; cần phiên bản systemd hỗ trợ.
LoadCredential=orders_backend_token:/etc/mcp-credentials/orders_backend_token
Environment=ORDERS_BACKEND_CREDENTIAL_FILE=%d/orders_backend_token

NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ProtectKernelTunables=true
ProtectKernelModules=true
ProtectControlGroups=true
PrivateDevices=true
RestrictSUIDSGID=true
CapabilityBoundingSet=
AmbientCapabilities=
UMask=0077

StateDirectory=mcp-orders
Restart=on-failure
RestartSec=3

StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
```

### Phải hiểu những giới hạn của mẫu

1. **Đây là HTTP service, không phải STDIO server**; log ra `journal` phù hợp nếu có structured logging/che dữ liệu. Với STDIO, stdout là kênh MCP, không đưa app logs vào đó.
2. `User=mcp-orders`/`Group=mcp-orders` phải trỏ tới tài khoản hạn quyền được provision trước.
3. `LoadCredential` là cơ chế **systemd credential facility** trên các phiên bản hỗ trợ; đường nguồn cần được quản trị bảo vệ. `%d` là specifier chỉ credential directory của unit nếu được hỗ trợ bởi context đó. Kiểm chức năng và file permissions trên bản systemd thực tế.
4. `ProtectSystem=strict` đặt phần lớn filesystem ở chế độ read-only cho unit; thư mục trạng thái do `StateDirectory` quản lý có cơ chế ghi phù hợp. Nếu ứng dụng cần thêm đường ghi, hãy cấp **từng path**, không tắt sandbox hoàn toàn.
5. `PrivateTmp` và `PrivateDevices` có thể ảnh hưởng tool cần file/device đặc biệt; chỉ nới đúng phần cần.
6. Các hardening directives có thể khác về mức hỗ trợ và tương tác với JVM/container; cần kiểm trên bản distro/systemd thật.
7. `Restart=on-failure` **không ngăn side effect lặp** của tool ghi; cần idempotency và recovery ở application.
8. Journald cũng là nơi có thể chứa secrets nếu logger ghi bừa. **No raw payload logging** vẫn bắt buộc.

### Một số lệnh xác minh thủ công (chỉ minh họa)

```bash
# Kiểm identity process khi đang chạy
ps -o user,group,pid,comm -p <PID>

# Kiểm status và lỗi khởi động của HTTP service
systemctl status mcp-orders

# Kiểm cấu hình unit và cảnh báo hardening
systemd-analyze security mcp-orders.service
```

Trong các lệnh này, `<PID>` là placeholder. Không yêu cầu người học chạy lệnh quản trị trên production; dùng môi trường test được phép. `systemd-analyze security` là công cụ hỗ trợ đánh giá cấu hình, **không chứng nhận ứng dụng đã an toàn hoặc không còn đường rò secret**.

## 13. Container image: không cài secret và không chạy root

Một mẫu Dockerfile cho MCP HTTP Server chạy Java 21:

```dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app
COPY --chown=10001:10001 app.jar /app/app.jar

# UID/GID không đặc quyền, không dùng root.
USER 10001:10001

EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

**Những việc mẫu này làm và chưa làm:**

- Không đưa secret vào `ARG`, `ENV` hoặc `RUN` trong image.
- Dùng UID/GID không phải root cho process.
- Không cài shell/tool quản trị không cần vào image nếu có thể tránh.
- Image base/tag phải được kiểm pin digest, CVE policy, nguồn tin cậy; `eclipse-temurin:21-jre` là ví dụ, chưa pin digest.
- `EXPOSE` chỉ mô tả port của image, không tự bật firewall hay cấp quyền truy cập.
- Dockerfile **không tự áp read-only filesystem, network policy hoặc memory limits**; chúng phải được cấu hình tại runtime/orchestrator.
- Nếu JDK/JVM/framework cần ghi temp file, phải mount một nơi ghi riêng trước khi bật `readOnlyRootFilesystem`; test startup và workload có file uploads/temp.

### Secret không được xuất hiện trong image layers

Tránh:

```dockerfile
# PHẢN VÍ DỤ: không đưa token vào Dockerfile hoặc build args.
ARG BACKEND_API_KEY
ENV BACKEND_API_KEY=some-secret
RUN echo "token" > /app/secret.txt
```

Xóa file ở một layer sau **không bảo đảm xóa secret khỏi history/các image layers trước đó**. Nếu build cần secrets để truy cập dependency, dùng cơ chế secret mount/build secret được platform hỗ trợ và kiểm không ghi vào artifact/cache/CI logs.

### Đừng mount Docker socket vào MCP Server

`/var/run/docker.sock` thường cho phép điều khiển Docker daemon và có thể tương đương đặc quyền rộng trên host. Một MCP tool thông thường không cần socket này; mount nó “để tiện debug” có thể biến prompt injection hoặc bug handler thành rủi ro chiếm host.

## 14. Kubernetes: service account, secret volumes và securityContext

Trên Kubernetes, mỗi Pod có thể dùng `ServiceAccount` để truy cập Kubernetes API hoặc tích hợp workload identity. **Không cần API token của Kubernetes nếu MCP Server chỉ gọi orders backend**.

Một Deployment mẫu, rút gọn nhưng thể hiện các ranh giới chính:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-mcp
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-mcp
  template:
    metadata:
      labels:
        app: orders-mcp
    spec:
      serviceAccountName: orders-mcp
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 30
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: orders-mcp
          image: registry.example/orders-mcp:1.2.3
          ports:
            - name: http-mcp
              containerPort: 8080
          env:
            - name: ORDERS_BACKEND_CREDENTIAL_FILE
              value: /run/secrets/orders/orders_backend_token
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
          volumeMounts:
            - name: backend-secret
              mountPath: /run/secrets/orders
              readOnly: true
            - name: app-tmp
              mountPath: /tmp
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http-mcp
            periodSeconds: 10
      volumes:
        - name: backend-secret
          secret:
            secretName: orders-mcp-backend
            defaultMode: 0440
            items:
              - key: token
                path: orders_backend_token
        - name: app-tmp
          emptyDir:
            medium: Memory
```

**Đây là manifest minh họa, chưa đủ để triển khai production.** Cần có `Secret` và `ServiceAccount` tương ứng, image được ký/scan/pin digest, Service/Ingress/Gateway/TLS/auth, namespace RBAC, NetworkPolicy và observability theo môi trường.

### Giải thích các cấu hình đáng chú ý

| Cấu hình | Vai trò | Điều phải kiểm |
| --- | --- | --- |
| `runAsNonRoot` + UID/GID | Process không chạy root. | Image/JAR/temp permissions. |
| `allowPrivilegeEscalation:false` | Hạn chế việc tăng đặc quyền process. | Không thay việc kiểm container escape và capabilities. |
| `capabilities.drop: ["ALL"]` | Loại Linux capabilities không cần. | Tool có cần device/port đặc biệt không? Thường không. |
| `readOnlyRootFilesystem:true` | Không ghi vào rootfs image. | Cho phép duy nhất thư mục temp/state cần thiết. |
| `seccompProfile: RuntimeDefault` | Áp seccomp profile runtime mặc định. | Compatibility với JVM, node OS/container runtime. |
| `automountServiceAccountToken:false` | Không tự mount Kubernetes API token. | Nếu cần cloud workload identity sử dụng projected token, phải thiết kế riêng. |
| `secret.defaultMode:0440` | File secret chỉ đọc cho owner/group theo mode. | `fsGroup`, permissions thực tế và secret store policy. |
| `emptyDir.medium:Memory` | Temp riêng, không cần writable rootfs. | Memory usage và giới hạn file size. |
| `readinessProbe` | Không nhận traffic trước khi app sẵn sàng. | Endpoint thật tồn tại và không lộ details; không dùng MCP `initialize` thay health check. |

**Lưu ý an toàn của `automountServiceAccountToken:false`:** phù hợp khi Pod **không cần** token Kubernetes API. Một workload identity giải pháp cloud có thể dùng projected service account token hoặc một credential projection khác; lúc đó phải mount **đúng token và audience cần thiết**, không vô hiệu hóa mù rồi sửa bằng quyền cluster-admin.

### Kubernetes Secret không tự là kho bí mật hoàn chỉnh

Kubernetes `Secret` lưu dữ liệu trong cluster API và thường được biểu diễn Base64 trong YAML; **Base64 không mã hóa**. Cần:

- Bật encryption at rest cho dữ liệu secret trong datastore/etcd theo chính sách cluster.
- Giới hạn RBAC `get/list/watch secrets`; tránh cấp quyền đọc toàn namespace cho ứng dụng.
- Dùng external secret manager/CSI/đồng bộ có bảo vệ khi tổ chức yêu cầu.
- Không commit manifest chứa `data`/`stringData` thực vào Git công khai.
- Kiểm rotation và cập nhật volume; **subPath mounts có thể ảnh hưởng cập nhật secret**, cần test.
- Không log secret contents khi debugging mount.
- Hạn chế quyền vào host/node, backups và cluster admin; người có quyền đọc node/pod có thể có khả năng tiếp cận secrets.

Không nên coi `readOnly: true` là đủ nếu process chạy với quyền cho phép đọc tất cả secrets khác hoặc có một cluster token có quyền rộng.

## 15. Kubernetes RBAC: quyền workload khác quyền người dùng

Một MCP Server bình thường **không cần** quyền:

```text
verbs: ["*"]
resources: ["*"]
cluster-admin
secrets: list/watch toàn namespace
pods: exec/attach mọi workload
nodes: proxy
```

Nếu một service thực sự cần dùng Kubernetes API (ví dụ tool quản trị nội bộ được kiểm duyệt), cấp role theo **resource, namespace và verb** tối thiểu, kèm authorization/approval ở tầng ứng dụng.

Ví dụ RBAC minh họa chỉ cho phép đọc một ConfigMap đã chỉ định:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-one-configmap
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-public-config"]
    verbs: ["get"]
```

Role **chưa cấp quyền cho Pod** nếu chưa có RoleBinding tới đúng ServiceAccount; đây là chủ ý của ví dụ. Tránh thêm `list`/`watch` vì nhiều API không áp `resourceNames` theo cách người dùng thường kỳ vọng ở các verb đó; kiểm semantics RBAC cụ thể.

Nếu ServiceAccount không dùng Kubernetes API token, việc tồn tại Role này chưa khiến Pod có credential API. **Tách rõ danh tính Kubernetes API với quyền trong orders backend và quyền user trong ChatClient**.

## 16. Network least privilege và SSRF từ tool arguments

Ngay cả khi filesystem read-only và secret chỉ đọc được, một MCP Server có thể bị khai thác làm **nguồn gọi HTTP vào hệ thống nội bộ**.

Ví dụ tool nguy hiểm:

```json
{
  "name": "fetch_url",
  "arguments": {
    "url": "http://169.254.169.254/"
  }
}
```

Địa chỉ trên là ví dụ về **metadata service/link-local** có thể hiện diện ở một số môi trường cloud. Không tự gọi hoặc thử truy cập dịch vụ metadata thật; mục đích là nhận diện bề mặt SSRF.

### Bảo vệ nhiều lớp

- Tránh tool cho model chọn URL tự do nếu không cần nghiệp vụ.
- Nếu buộc nhận URL, parse chuẩn và allowlist **scheme, host, port, path/class**.
- Chặn redirect sang host không được phép; xác minh sau DNS resolution và qua từng redirect nếu có.
- Giới hạn outbound network ở **firewall/NetworkPolicy/security group**, không chỉ code.
- Chặn truy cập link-local/metadata, loopback, private ranges và endpoint nhạy cảm theo policy thực tế.
- Khi cần gọi private backend, chỉ mở đúng host/port và dùng authentication đúng audience.
- Dùng DNS egress phù hợp với policy; đừng chặn toàn bộ DNS rồi tưởng app đã cấu hình đúng.
- Giới hạn timeout, redirects, response size và connection pool để chống DoS.

### NetworkPolicy cho Kubernetes

Một chính sách có thể bắt đầu với **default deny ingress/egress**, sau đó cho phép đúng kết nối từ gateway và tới orders backend/authorization server/DNS. Nhưng **NetworkPolicy YAML cần selectors/IPBlocks đúng cluster**, CNI thực thi NetworkPolicy và DNS resolution. Bài học không giả một selector bất kỳ rồi gọi đó là policy hoàn chỉnh.

**Kiểm bằng test thật:** từ Pod `orders-mcp`, thử kết nối tới backend được cấp (PASS) và một dịch vụ không thuộc allowlist (DENY), đồng thời vẫn hoạt động DNS/issuer/JWKS/telemetry theo policy đã thiết kế.

## 17. Windows Service và tài khoản ứng dụng cục bộ

Không phải mọi triển khai MCP đều chạy Linux. Trên Windows:

- Dùng **service identity riêng**, virtual service account hoặc **gMSA** nếu domain và môi trường hỗ trợ, thay vì LocalSystem/Administrator.
- Giới hạn quyền NTFS trên executable, config, thư mục temp và secrets.
- Dùng Credential Manager/DPAPI hoặc kho bí mật được tổ chức duyệt để lưu credential; không đặt password trực tiếp trong command line/service arguments.
- Không cấp quyền đọc profile người dùng khác hay ổ đĩa hệ thống nếu tool không cần.
- Với MCP STDIO, process con mặc định thường thừa kế **security token của process cha**; không suy rằng mỗi chat user có Windows identity riêng.
- Dùng Windows Firewall/AppContainer/Job Objects hoặc cơ chế sandbox được hỗ trợ khi cần cô lập process.
- Kiểm Event Log/diagnostic logging để tránh lộ credentials và payload.
- Khi nâng cấp gMSA/certificate, kiểm quyền truy cập khóa và khả năng reload của service.

Một Windows service có quyền “Log on as a service” không cần đồng thời có quyền local administrator. **Quyền cấp cho identity phải giải thích được bằng một nhiệm vụ cụ thể**.

## 18. Quyền tối thiểu của database và downstream APIs

Một rủi ro phổ biến là MCP Server chạy OS non-root nhưng dùng **database superuser**; khi đó bất kỳ lỗi SQL/tool nào vẫn có tác động rộng.

### Phân quyền theo loại tác động

| Khả năng MCP | Quyền backend tối thiểu | Không cần |
| --- | --- | --- |
| `get_order_status` | Đọc trạng thái đơn trong phạm vi được phép. | `DELETE`, sửa người dùng, quản trị schema. |
| `list_order_items` | Đọc các dòng hàng liên quan và lọc tenant. | Đọc mọi bảng payment/card. |
| `cancel_order` | Thực thi operation/endpoint hủy có kiểm điều kiện. | Update tùy ý mọi cột, bỏ audit/approval. |
| `get_policy_resource` | Đọc các tài liệu đã công bố. | Ghi/xóa policy repository. |
| `issue_refund` | API refund với scope/limit nghiêm ngặt. | Quyền tạo/admin payment accounts hoặc list secrets. |

Có thể tách **read-only credential** và **write-capable credential** theo tool/service hoặc tách hẳn workloads nếu yêu cầu an ninh cao. Nhưng **không tự chọn credential ghi** dựa trên một trường `isAdmin` do model gửi.

### Kết hợp database role và object authorization

- Dùng DB roles hoặc backend APIs tối thiểu.
- Bắt buộc `tenantId` từ **verified principal**, không từ arguments.
- Query theo tenant và đối tượng, ví dụ `WHERE tenant_id = ? AND order_id = ?`.
- Với tool ghi, kiểm transaction, trạng thái và idempotency; không retry mù khi response bị mất.
- Nếu database hỗ trợ Row-Level Security (RLS), có thể dùng như lớp bổ sung, nhưng phải quản lý session/context và connection pool rất cẩn thận.
- Không dùng credentials vận hành migration làm credentials runtime; migration/deployment identity có quyền cao hơn phải được quản lý tách biệt.

**Least privilege là thuộc tính của cả chuỗi quyền:** OS account, container, IAM, network, AS scopes, backend role và object authorization.

## 19. Secret rotation: không chỉ thay biến môi trường

Vòng đời secret có thể thay đổi trong khi MCP Server còn chạy, `ChatClient` vẫn giữ MCP Client connection hoặc phiên HTTP chưa kết thúc.

### Quy trình rotation an toàn

```mermaid
sequenceDiagram
    participant O as Operator / secret manager
    participant A as Backend / IdP
    participant S as MCP Server
    participant C as MCP Client / Host
    O->>A: Cấp credential phiên bản mới với scope hẹp
    O->>S: Phân phối secret mới qua kênh an toàn
    S->>S: Reload/refresh credential atomically
    S->>A: Kiểm request bằng credential mới
    A-->>S: Thành công
    S-->>O: Health / telemetry không chứa secret
    O->>A: Thu hồi bản cũ sau khi xác minh
    C->>S: MCP request bình thường
    S-->>C: Kết quả theo auth/policy
```

**Không có một trình tự rotation duy nhất áp cho mọi secret.** Với access token ngắn hạn, AS/JWKS có thể quản lý rollover; với API key tĩnh có thể cần overlap nhiều key; với mTLS private key/certificate cần cập nhật trust chain và socket/TLS reload.

### Hai cách xoay vòng credential

1. **Dual-valid window:** cấp bản mới, cho phép cả cũ và mới trong một thời gian ngắn có kiểm soát, chuyển workloads rồi revoke cũ.
2. **Versioned cutover:** workload lấy một version mới tại thời điểm phù hợp; phối hợp rollout khi backend không cho hai versions cùng tồn tại.

Với bí mật bị **lộ**, không nên duy trì overlap quá lâu chỉ để tiện triển khai; có thể cần thu hồi khẩn cấp và chấp nhận gián đoạn có kế hoạch.

### Secret file không tự reload ứng dụng

- Mounted secret có thể được platform cập nhật theo cơ chế riêng.
- JVM/HTTP client có thể đã cache token/SSLContext/connection pool.
- Java `@Value` hoặc `@ConfigurationProperties` được bind lúc startup **không mặc nhiên đọc lại secret file** sau khi thay.
- Một deployment dùng `subPath` mount hoặc env var có thể **không cập nhật động** theo cách ta mong đợi.
- Nếu cần reload không restart, thiết kế **CredentialProvider refresh**, đồng bộ cache, circuit breaker/timeout và test đúng lifecycle.
- Nếu chấp nhận restart, dùng rolling deployment theo readiness/graceful shutdown và bảo đảm không ngắt tác động ghi giữa chừng.

### TLS/JWKS rollover

HTTP MCP Server có thể xác minh JWT bằng issuer/JWKS. Khi AS đổi signing key:

- Resource server cần cập nhật trust/JWKS cache đúng theo AS; không pin một key cũ vô thời hạn.
- Chỉ chấp nhận issuer/audience hợp lệ, không “tắt signature check” để vượt lỗi rollout.
- Đảm bảo CA/truststore khi đổi certificate/mTLS.
- Xử lý clock skew một cách có kiểm soát, không kéo dài token lifetime vô hạn.
- Kiểm cả token cũ còn hợp lệ trong window được cho phép và token mới, sau đó thu hồi theo policy.

## 20. Trình tự triển khai và nâng cấp có kiểm soát

Một upgrade an toàn không chỉ là thay JAR hoặc image tag. Nó có thể thay:

- Bộ thư viện Spring AI/MCP Java SDK, transport và initialization behavior.
- JSON schemas và tên tools.
- Nhu cầu mới về file/temp/network permissions.
- Loại credential, key paths hoặc scopes.
- TLS/mTLS, authorization server discovery và audience checks.
- Session/connection lifecycle và health checks.
- Logging/observation instrumentation và nguy cơ ghi thêm dữ liệu nhạy cảm.

### Checklist trước rollout

1. **Đóng băng phạm vi thay đổi**: image digest/JAR checksum, config version, MCP protocol/transport support.
2. **Kiểm secret references**: file path/secret manager refs có tồn tại, quyền đọc đúng workload, không có value trong config/artifact.
3. **Kiểm service identity**: đúng namespace/user/role, không dùng quyền admin.
4. **Kiểm OS sandbox**: non-root, read-only paths, no-new-privileges, capabilities/seccomp.
5. **Kiểm network policy**: kết nối đúng backends/AS/DNS/telemetry, chặn đích ngoài.
6. **Kiểm OAuth**: issuer, audience, scope, token TTL, JWKS/cert rotation.
7. **Kiểm tool catalog**: `tools/list` đúng schema; tên tool thay đổi phải có kế hoạch tương thích.
8. **Kiểm read/write tools**: quyền tenant/object, approval, idempotency, error handling.
9. **Kiểm logs**: không có secret, raw prompt hoặc `structuredContent` trong traces.
10. **Kiểm health/readiness và graceful shutdown**: ứng dụng không nhận request khi chưa sẵn sàng, drains tác vụ ghi đúng.
11. **Kiểm rollback**: artifact cũ có còn được cấp credentials hợp lệ? Schema/database có tương thích?
12. **Chuẩn bị quan sát**: metrics auth errors, connection failures, p95/p99, denied tools, 5xx và credential expiry alerts.

### Canary/rolling rollout

```mermaid
flowchart LR
    A["Preflight policy & secret check"] --> B["Deploy test / staging"]
    B --> C["MCP Inspector / contract checks"]
    C --> D["Canary instance"]
    D --> E["Theo dõi auth, errors, latency, tool results"]
    E --> F{"Chỉ số trong ngưỡng?"}
    F -->|Có| G["Rolling rollout"]
    F -->|Không| H["Rollback / stop traffic"]
    G --> I["Post-deploy validation"]
```

**Một health endpoint trả 200 không chứng minh MCP đã hoạt động.** Có thể thêm readiness cho service và synthetic check `initialize`/`tools/list`, song synthetic tool calls phải dùng identity test có quyền tối thiểu và không gây side effects.

### Stateful MCP sessions khi rolling upgrade

Một số deployment Streamable HTTP có session/state hoặc in-flight streams. Khi cân bằng tải giữa nhiều pods:

- Kiểm tính tương thích session/state giữa phiên bản cũ/mới.
- Nếu session state chỉ trong memory, cần affinity hoặc cơ chế resume/reconnect theo SDK/transport thực tế; **không giả định chỉ tăng replicas là luôn an toàn**.
- Không chia sẻ `Mcp-Session-Id` giữa users/principals.
- Drain streams và giới hạn thời gian shutdown; tool ghi đã commit có thể mất response.
- Idempotency/reconciliation cần độc lập process instance.

## 21. Rollback không được làm sống lại credential đã thu hồi

Giả sử phiên bản v2 đã chuyển sang credential mới, nhưng operator rollback về v1 với biến môi trường cũ:

```text
v1: backend_key_old
v2: backend_key_new
rotation: old key revoked
rollback to v1 with old config → 401 / outage
```

Nếu v1 dùng secret cũ đã bị lộ, **không được tự kích hoạt lại** chỉ để rollback nhanh.

### Phương án vận hành

- Tách **application version** khỏi **credential version** nếu thiết kế cho phép.
- Khi rollback, v1 phải có khả năng đọc secret ref hiện hành hoặc có một bản build rollback đã cập nhật cấu hình/credential provider an toàn.
- Duy trì backward compatibility cho config/secret file paths đủ lâu khi không có sự cố lộ.
- Không khôi phục database backup và secret registry cũ đồng thời nếu điều đó làm khôi phục credential đã revoke.
- Theo dõi auth errors sau rollback; không chuyển sang `permitAll()` hoặc admin key.
- Nếu secret bị lộ, ưu tiên phát credential mới tương thích với rollback build hoặc fix forward.

**Rollback là một phần kế hoạch security**, không chỉ kế hoạch chức năng.

## 22. Error paths: secret không được xuất qua log, tool result hay health

Một tool handler có thể bị lỗi kết nối backend. Thiết kế sai:

```java
// SAI: exception thường chứa URL, headers hoặc payload.
return "Backend failed: " + exception.getMessage();
```

Thiết kế an toàn hơn:

```java
// Ý tưởng domain handler (không phải API chữ ký MCP cụ thể).
public ToolOperationOutcome toPublicOutcome(Throwable failure) {
    // Phân loại lỗi ở tầng riêng, không serialize Throwable.
    return new ToolOperationOutcome(
            "BACKEND_UNAVAILABLE",
            "Dịch vụ hiện chưa phản hồi, vui lòng thử lại sau.");
}

public record ToolOperationOutcome(
        String code,
        String message) {}
```

### Log có cấu trúc, không dump secrets

```json
{
  "event": "mcp.backend.auth.failed",
  "service": "orders-mcp",
  "source": "orders-backend",
  "credentialRef": "orders-backend-read",
  "outcome": "UNAUTHORIZED",
  "traceRef": "trace-safe-101"
}
```

`credentialRef` chỉ là tên tham chiếu nội bộ đã được duyệt, không phải token. Không log:

```text
Authorization: Bearer <raw-access-token>
backendPassword=<raw-password>
env={ALL_ENV_VARS}
toolResult={raw-content}
```

`<...>` trong các ví dụ là placeholders, không phải giá trị thật.

### Health endpoints phải an toàn

- Liveness có thể chỉ kiểm process không bị deadlock.
- Readiness kiểm dependencies cần thiết ở mức đủ để nhận traffic, nhưng **không trả endpoint secret, DB URL, user name, token expiry claims thô**.
- Không cần mở health actuator cho Internet; dùng network/auth policy riêng.
- Tránh gọi tool ghi để health check.
- Một secret manager tạm thời mất kết nối không nhất thiết làm mọi operations lập tức thất bại nếu token cache còn hợp lệ; phải có policy rõ về cache expiry và fail closed khi credential không hợp lệ.

## 23. Kiểm thử least privilege bằng phép thử phủ định

Đọc manifest/`systemd-analyze` chưa đủ; cần chứng minh workload **không thể thực thi điều trái quyền**.

| Kiểm thử | Thiết lập | Kết quả mong đợi |
| --- | --- | --- |
| **Non-root** | Kiểm UID/GID runtime. | Không phải root/admin. |
| **Code read-only** | Process thử sửa JAR/config trong sandbox. | Bị từ chối. |
| **Secret isolation** | `orders-mcp` thử đọc secret của `knowledge-mcp`. | Không thể đọc. |
| **Secret own-read** | `orders-mcp` đọc secret của chính mình. | Thành công qua provider/path được phép. |
| **Temp write** | JVM tạo temp trong path cho phép. | Thành công, không cần mở toàn rootfs. |
| **Network allowlist** | Gọi orders backend và một host ngoài allowlist. | Backend PASS, host ngoài DENY. |
| **Metadata service** | Tool URL tự do trỏ link-local metadata. | Bị chặn bởi code/network policy. |
| **Kubernetes API token** | Pod không cần K8s API. | Không có token auto-mount. |
| **Kubernetes RBAC** | ServiceAccount thử list secrets. | 403/deny. |
| **Database role** | Credential read-only thử UPDATE/DELETE. | Bị database từ chối. |
| **Tool authorization** | User chỉ đọc gọi `cancel_order`. | Bị từ chối, không side effect. |
| **Cross-tenant** | Caller tenant A đọc đơn tenant B. | Bị từ chối dù token có scope đọc. |
| **Expired secret** | Token/API key hết hạn hoặc revoke. | Không tiếp tục dùng session để bypass. |
| **Rotation** | Đổi credential version khi server đang chạy. | Refresh/restart có kiểm soát, không dùng secret cũ mãi. |
| **Wrong audience** | Token billing gọi MCP orders. | Từ chối. |
| **STDIO env** | Host có 3 secrets, child chỉ cần 1. | Child không thấy 2 secrets còn lại. |
| **STDIO stdout** | Server startup + tool call. | stdout chỉ có JSON-RPC, logs an toàn ở stderr. |
| **Read-only rootfs** | K8s container cần temp. | Chỉ /tmp hoặc state mount writable; không crash không rõ nguyên nhân. |
| **Heap/log dump** | Bật diagnostic trong sandbox. | Không thu thập raw credential; kiểm chính sách dump. |
| **Secret absent** | Mount/secret manager không trả credential. | Fail closed/không gọi backend với credential rỗng. |
| **Restart after commit** | Tool ghi commit rồi server restart. | Không thực thi lại hiệu ứng; dùng idempotency receipt. |
| **Rollback** | Build cũ với secret mới. | Có kế hoạch tương thích, không khôi phục key đã revoke. |

### Given/When/Then tích hợp

```text
Given orders-mcp chạy bằng service account không đặc quyền
And chỉ có quyền đọc secret riêng và gọi orders backend
And không có quyền đọc secret của knowledge-mcp

When MCP tool get_order_status được gọi với principal hợp lệ
Then server dùng credential dành cho orders backend
And chỉ đọc dữ liệu trong phạm vi đã cấp
And log chỉ có metadata an toàn

When process thử mở secret của knowledge-mcp
Then OS/container policy từ chối truy cập

When caller có token đúng issuer nhưng sai audience
Then MCP HTTP resource server từ chối trước khi chạy handler

When MCP Client gọi cancel_order với user chỉ có quyền đọc
Then policy từ chối; backend không đổi dữ liệu

When secret được rotate
Then workload dùng phiên bản mới sau refresh/restart theo policy
And credential cũ bị revoke sau khi xác minh

When backend credential mount không tồn tại
Then server báo tình trạng chưa sẵn sàng hoặc lỗi có kiểm soát
And không in secret, config dump hay stack trace nhạy cảm
```

### Tách các mức test

- **Unit:** validation của secret provider, path allowlist, expiry/refresh và error mapping.
- **Spring Boot integration:** config binding, secret mount, auth context, health/readiness.
- **MCP contract:** `initialize`, `tools/list` và `tools/call` qua transport thật; kiểm 401/403, quyền tool.
- **OS/container:** UID/GID, ACL, read-only rootfs, seccomp, cgroups và network restrictions.
- **Security:** token audience/scope, tenant checks, prompt injection, SSRF và secret exposure.
- **Chaos/upgrade:** secret manager outage, token revoke, session reconnect, pod restart, rollback.
- **Observability:** log/traces không chứa credentials, cảnh báo auth failures, metrics và audit.

**Một test chỉ thành công ở layer Java không chứng minh policy OS/container đang có hiệu lực.** Cần ít nhất một kiểm thử chạy dưới đúng service account và môi trường container/VM gần production.

## 24. Triệu chứng vận hành và cách phân tích

| Triệu chứng | Nguyên nhân có thể | Cách điều tra an toàn |
| --- | --- | --- |
| MCP Server khởi động bằng root trong container. | Image `USER` bị ghi đè hoặc Pod securityContext thiếu. | Kiểm UID thực, image config và deployment. |
| Spring Boot đọc secret file bị `Permission denied`. | Owner/GID/mode sai; fsGroup không áp như dự kiến. | Kiểm permissions metadata, không in file content. |
| Tool chỉ đọc báo 403 backend. | Backend credential scope quá hẹp hoặc endpoint sai. | Kiểm authorized role/scopes, không đổi thành admin key. |
| Token MCP hợp lệ nhưng bị 401. | Sai audience/issuer, hết hạn, JWKS chưa cập nhật. | Kiểm policy/metadata theo token đã kiểm, không log JWT raw. |
| STDIO client parse error ngay sau startup. | Banner/log chạy vào stdout. | Kiểm stderr/stdout separation. |
| Dev chạy được nhưng K8s lỗi temp file. | Root filesystem read-only, JVM cần temp path. | Mount temp riêng và giới hạn kích thước. |
| Workload identity không nhận token. | `automountServiceAccountToken:false` xung đột phương án token projection. | Thiết kế token projection đúng audience và quyền, không bật token toàn quyền. |
| Pod không gọi được AS để refresh token. | NetworkPolicy/egress thiếu DNS hoặc AS endpoint. | Kiểm egress allowlist + DNS, không mở toàn Internet. |
| Secret rotation xong vẫn dùng key cũ. | Cache hoặc config bind không reload, subPath/env không cập nhật. | Kiểm provider refresh, restart/rollout và credential version metadata an toàn. |
| Rollback làm mọi request 401. | Build cũ tham chiếu secret đã revoke. | Sử dụng cấu hình rollback tương thích với credential hiện hành. |
| Server đọc được nhiều secrets namespace. | Cluster RBAC/mount policy quá rộng. | Thu hẹp role và volumes; audit service identity. |
| Công cụ gọi URL cloud metadata. | SSRF, network egress không giới hạn. | Chặn URL/code/network; không thử trên production. |
| Logs có access token trong HTTP header dump. | Debug interceptor hoặc proxy capture raw headers. | Tắt raw capture, rotate/revoke, kiểm log sinks. |
| User A đọc được đơn của B dù OS non-root. | Thiếu object-level authorization. | Sửa policy tenant/ownership, không nới OS quyền. |
| App lỗi khi đổi TLS certificate. | Truststore, TLS context hoặc CA chưa reload. | Test certificate chain và reload/rolling deployment. |

### Không sửa một lỗi quyền bằng cách mở mọi quyền

Không nên khắc phục lỗi triển khai bằng:

```text
runAsUser: 0
privileged: true
readOnlyRootFilesystem: false
automountServiceAccountToken: true
Role: cluster-admin
network egress: all
DB user: root/superuser
HTTP authentication: permitAll()
```

Những thay đổi có thể khiến demo “chạy lại được” nhưng phá ranh giới bảo mật. Cách đúng là xác định **quyền cụ thể nào thiếu**, cấp đúng tài nguyên hoặc sửa deployment để ứng dụng không cần đặc quyền ấy.

## 25. Quy trình ứng phó khi phát hiện secret bị lộ

Tình huống có thể xảy ra khi operator chụp ảnh màn hình có token, bật trace raw HTTP, commit file cấu hình hoặc một STDIO child process có quyền đọc environment không liên quan.

### Các bước ứng phó tối thiểu

1. **Ngăn phát tán thêm:** tắt logging/debug capture, đóng công cụ bị khai thác, hạn chế quyền đọc artifact và collector.
2. **Phân loại secret và phạm vi:** API key nào, resource/audience nào, quyền gì, từ lúc nào có thể bị lộ.
3. **Thu hồi/rotate:** phát credential mới đúng scope, revoke cũ; không chỉ xóa dòng log.
4. **Kiểm hiệu ứng:** audit backend calls, công cụ ghi, các dấu hiệu truy cập vượt quyền; không giả định chưa có thiệt hại.
5. **Khoanh vùng bản sao:** repository history, image layers, CI logs, traces, dashboard, backups và screenshots.
6. **Cập nhật cấu hình least privilege:** tách service accounts, thu hẹp file/network/IAM scopes.
7. **Kiểm thử hồi quy:** secret cũ không còn hiệu lực; process khác không đọc được; MCP Server/Client vẫn hoạt động với secret mới.
8. **Đánh giá nghĩa vụ thông báo và bằng chứng:** theo chính sách tổ chức và pháp luật áp dụng.
9. **Rà soát root cause:** build pipeline, STDIO env inheritance, object logging, admin role hoặc deployment drift.
10. **Ghi incident metadata an toàn:** trace, affected component, secret reference và outcome; không chép raw secret vào ticket.

**Xóa một file có secret không tự thu hồi quyền của secret đã từng bị lộ.** Đối với credential sống lâu, rotation/revocation là bước cần xem xét ngay.

## 26. Bài tập thực hành: triển khai orders MCP theo quyền tối thiểu

Bạn là thành viên nhóm triển khai trợ lý chăm sóc khách hàng dùng `ChatClient` kết nối:

- `orders-mcp` (Streamable HTTP): `get_order_status` và `cancel_order`.
- `knowledge-mcp` (STDIO cục bộ): `resources/read` tài liệu hướng dẫn.
- Backend orders API dùng workload credential riêng.
- Model provider được host gọi bằng credential thuộc `support-host`.
- Runtime production chạy Kubernetes; một môi trường lab riêng chạy Linux/systemd.

### Phần A — Vẽ kiến trúc và inventory

1. Vẽ **host → MCP Client → MCP Server → backend** và xác định credential ở từng kết nối.
2. Tạo inventory không chứa secret values: `secretRef`, owner, scope, resource, environment, rotation policy.
3. Phân biệt end-user principal với workload/OS identity; mô tả cách `cancel_order` kiểm quyền tenant và approval.
4. Chỉ ra vì sao không được đưa token backend vào `@McpTool` input schema hoặc prompt.

### Phần B — Cấu hình Spring Boot và hệ điều hành

5. Định nghĩa config không bí mật như backend URL và đường dẫn secret file; mô tả `CredentialProvider` đọc/refresh.
6. Với systemd, tạo HTTP unit chạy user không đặc quyền, bảo vệ filesystem và cung cấp credential qua facility thích hợp.
7. Với Docker/Kubernetes, dùng non-root UID, read-only rootfs, tmp volume, drop ALL capabilities và secret mount chỉ đọc.
8. Chọn `automountServiceAccountToken` hợp lý; nếu dùng cloud workload identity, giải thích token projection và audience cần thiết.
9. Phác thảo NetworkPolicy cho orders backend, AS/JWKS, DNS và telemetry được phép; chặn các host ngoài.
10. Với STDIO, thiết kế launcher truyền **environment allowlist** và không để process con nhìn thấy model provider API key.

### Phần C — Nâng cấp và đối phó lỗi

11. Mô tả rotation của backend key mà không cần giữ credential cũ vô thời hạn.
12. Thiết kế rolling upgrade từ MCP Server v1 sang v2, có canary/contract tests và rollback không làm sống lại secret đã revoke.
13. Kiểm `Mcp-Session-Id` và bearer token độc lập; không dùng session để bypass auth khi token hết hạn.
14. Tạo kịch bản mất response sau `cancel_order` commit và trình bày cách giữ **idempotency key**, không retry mù.

### Phần D — Kiểm thử

15. Viết ít nhất **mười ca test** bao gồm non-root, read-only rootfs, secret isolation, wrong audience, denied tool, wrong tenant, STDIO stdout, NetworkPolicy deny, secret rotation và rollback.
16. Dùng một test client/MCP Inspector ở sandbox để kiểm `initialize`, `tools/list`, `tools/call` cùng credential test.
17. Chứng minh logs/traces không có raw tokens, credentials hoặc PII; error output chỉ có mã an toàn.
18. Chuẩn bị runbook xử lý khi phát hiện backend key bị commit vào Git và đã được sử dụng trên production.

**Tiêu chí đạt:** một lỗi công cụ không cho process quyền OS/root hoặc đọc secrets khác; mỗi workload có credential và quyền đúng resource; HTTP authentication và object authorization được thực thi; STDIO process không kế thừa secrets host; rotation/rollback có kiểm thử; và các thao tác ghi không lặp vì mất response.

## 27. Tổng kết

**Triển khai Spring AI MCP an toàn là thiết kế quyền tối thiểu xuyên suốt nhiều lớp, không chỉ đặt API key trong biến môi trường.** Secrets phải có owner, scope, vòng đời, phương thức phân phối và rotation; các workload phải có service identities riêng; OS/container chỉ cấp quyền đọc/ghi file, syscall, process và network thật sự cần thiết.

Với **STDIO**, tập trung vào quyền process con, environment allowlist và kênh stdout dành riêng cho giao thức. Với **Streamable HTTP**, bảo vệ kết nối bằng TLS và cơ chế authentication/authorization tương ứng phiên bản MCP; phân biệt token inbound với credential backend. Với **systemd/Kubernetes**, dùng non-root, sandbox, secrets read-only, hạn chế Kubernetes API permissions, network allowlist và test dưới đúng runtime.

Cuối cùng, **service account không thay end-user authorization**, một session không thay bearer token, và một secret được bảo vệ ở filesystem vẫn nguy hiểm nếu quyền backend quá rộng. Hãy thiết kế rotation, rollout, rollback, logging và test phủ định ngay từ đầu; nếu phát hiện secret rò, phải khoanh vùng và thu hồi quyền chứ không chỉ xóa chuỗi khỏi file.
