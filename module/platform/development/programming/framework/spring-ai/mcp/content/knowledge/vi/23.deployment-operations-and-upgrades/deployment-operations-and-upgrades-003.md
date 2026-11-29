# Thiết lập health check và readiness phù hợp từng transport

## 1. Vì sao một MCP Server “còn chạy” vẫn có thể chưa sẵn sàng?

Trong module **SPRING_AI_MCP**, Spring AI giúp ứng dụng xây **MCP Server và Client** để AI truy cập công cụ (tools), tài nguyên (resources) và prompt qua hợp đồng thống nhất. Ứng dụng có thể kết nối MCP Server bằng **STDIO**, **Streamable HTTP** hoặc các transport tương thích khác; sau đó dùng **ChatClient** để thực thi lời gọi công cụ theo lựa chọn của mô hình.

Khi đưa hệ thống vào môi trường triển khai, một câu hỏi quan trọng là: **làm sao biết tiến trình đang sống, endpoint chấp nhận kết nối và capability thực sự đủ điều kiện phục vụ người dùng?**

Ví dụ:

- JVM Spring Boot chạy và trả `HTTP 200` ở endpoint health nhưng **MCP Client chưa initialize xong**, nên `tools/call` chưa thể hoạt động.
- MCP Server qua Streamable HTTP phục vụ được `/actuator/health` nhưng proxy cấu hình sai đường dẫn `/mcp`, trả `404` cho mọi lời gọi.
- MCP Server chạy qua STDIO có process PID hợp lệ nhưng **stdout bị lẫn log**, khiến Host không parse được JSON-RPC.
- Một MCP Host kết nối ba server: đơn hàng là bắt buộc, thời tiết là tùy chọn. Nếu server thời tiết lỗi, toàn bộ Host có nên `NOT_READY` không?
- Kubernetes tự restart Pod mỗi khi database chậm vì lập trình viên đưa kết nối database vào **liveness check**, dẫn tới vòng lặp khởi động thay vì phục hồi.
- MCP Server mới lên ở trạng thái Ready nhưng SSE stream hiện tại bị cắt khi rolling update vì không có chính sách drain/session resumption.

Những trường hợp này cho thấy **tiến trình sống**, **sẵn sàng nhận lưu lượng** và **đã xử lý đúng yêu cầu MCP** là những tín hiệu khác nhau. Thiết kế probe phải phù hợp **vai trò của tiến trình**, **transport**, **phụ thuộc bắt buộc/tùy chọn** và **mức độ rủi ro nghiệp vụ**.

Bài học thuộc chương **Triển khai, vận hành và nâng cấp**; nội dung tập trung vào **“Thiết lập health check và readiness phù hợp từng transport”** với Spring Boot Actuator, Kubernetes, MCP HTTP/STDIO, giám sát, kiểm thử và xử lý lỗi thực tế.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **startup**, **liveness**, **readiness** và bài test chức năng MCP.
2. Chọn probe phù hợp cho **Streamable HTTP**, **STDIO** và hệ thống sử dụng legacy HTTP+SSE.
3. Cấu hình Spring Boot Actuator và Kubernetes probes mà không biến dependency tạm lỗi thành vòng lặp restart.
4. Xác định khi nào MCP Host phải đánh dấu `NOT_READY` vì server bắt buộc chưa kết nối.
5. Đo sức khỏe MCP qua handshake, capability discovery và tool read-only mà không gây side effect.
6. Xây custom readiness indicator an toàn về latency, quyền truy cập và tính nhất quán.
7. Phân biệt lỗi authentication, TLS, network, session và nghiệp vụ khi xử lý probe thất bại.
8. Thiết kế shutdown/drain, rolling update và bài test xác minh readiness phản ánh đúng khả năng phục vụ.

## 2. Bốn câu hỏi sức khỏe cần tách biệt

### 2.1. Startup: ứng dụng đã hoàn thành khởi tạo chưa?

**Startup probe** trả lời: ứng dụng có vượt qua giai đoạn khởi động đủ để bắt đầu các probe bình thường không? Với JVM/Spring Boot có thể cần thời gian load class, warm model client, chuẩn bị connection pool hoặc khởi tạo MCP transport.

Ở Kubernetes, `startupProbe` giúp tránh dùng `livenessProbe` quá sớm khi ứng dụng còn khởi động. Khi `startupProbe` được cấu hình và chưa thành công, liveness/readiness probes chưa bắt đầu theo chính sách Kubernetes; nếu startup không thành công trong ngưỡng cho phép, container có thể bị restart.

**Không dùng startup probe làm bằng chứng MCP tool nghiệp vụ đã thực thi.** Nó chỉ bảo vệ quá trình khởi tạo trong giới hạn thời gian đã đặt.

### 2.2. Liveness: tiến trình có cần được restart không?

**Liveness** trả lời: tiến trình còn khả năng tiếp tục hoạt động, hay đã mắc kẹt ở trạng thái mà **restart có thể phục hồi**?

Liveness nên rất nhẹ, không thường xuyên phụ thuộc vào:

- Database của công ty khác.
- MCP Server ở network bên ngoài.
- Model provider.
- Một tác vụ AI chạy lâu.
- API thanh toán hoặc vector store.

Nếu liveness đòi database luôn trả lời trong 200 ms, một đợt network chập chờn có thể khiến Kubernetes **restart liên tục một ứng dụng còn khỏe**. Đó là sự cố vận hành do probe tạo ra, không phải cơ chế tự phục hồi hiệu quả.

Một `liveness=UP` **không** chứng minh tool hoạt động, người dùng đã được xác thực hay ChatClient có thể lấy câu trả lời.

### 2.3. Readiness: có nên gửi yêu cầu mới đến phiên bản này?

**Readiness** trả lời: instance hiện tại có đủ khả năng **phục vụ lưu lượng mà nó được kỳ vọng nhận** không?

Với MCP Server HTTP, các điều kiện có thể gồm:

- Ứng dụng đã hoàn tất startup.
- HTTP listener/route chính phục vụ request.
- Hạ tầng hoặc database **bắt buộc** để thực thi core tools có thể sử dụng ở mức được định nghĩa.
- Service không đang drain để shutdown.
- Những thay đổi schema/config quan trọng đã sẵn sàng.

Với MCP Host, readiness còn có thể phụ thuộc vào **các MCP Server bắt buộc**, nhưng không nhất thiết vào những server tùy chọn mà hệ thống có thể bỏ qua hoặc báo degrade.

Khi readiness thất bại, Kubernetes thường **loại Pod khỏi tập endpoints nhận Service traffic**, chứ không tự restart nó chỉ vì `readinessProbe` fail. Ứng dụng vẫn có thể hoàn tất công việc đang chạy và tự phục hồi.

### 2.4. Functional health: MCP có thực sự xử lý giao thức và capability?

**Kiểm thử chức năng MCP** quan sát các bước như:

1. Thiết lập kết nối/auth/transport phù hợp.
2. `initialize` và thỏa thuận phiên bản/capabilities.
3. `tools/list` hoặc capability discovery tương ứng.
4. `tools/call` với một **tool kiểm tra chỉ đọc được thiết kế riêng**, nếu có.
5. Validate `CallToolResult`, `isError`, schema và quyền.
6. Với Client/Host, thử vòng ChatClient khi cần nhưng không dùng model thật làm liveness.

Một probe chỉ kiểm `TCP connect` không xác minh đầy đủ MCP. Nhưng đưa mọi bước E2E, nhất là gọi LLM thật, vào Kubernetes readiness endpoint mỗi vài giây cũng không phù hợp do độ trễ, chi phí và nguy cơ gây quá tải.

### 2.5. Bảng tổng hợp

| Tín hiệu | Câu hỏi | Cần nhanh, ổn định? | Phản ứng điển hình |
|---|---|---|---|
| Startup | Quá trình khởi động đã đạt mốc tối thiểu? | Có, nhưng ngưỡng dài hơn liveness | Chờ; restart nếu quá ngưỡng |
| Liveness | Restart có giúp xử lý tình trạng tiến trình? | **Rất cần** | Restart instance nếu thất bại lặp |
| Readiness | Có nên gửi request mới đến instance này? | **Có**, chính sách rõ ràng | Rút instance khỏi routing |
| MCP synthetic check | Transport/capability có hoạt động thật? | Có giới hạn tần suất | Cảnh báo, degrade, cập nhật readiness snapshot |
| ChatClient E2E với model thật | Model chọn tool và tổng hợp đúng? | Thường tốn token/không deterministic | Smoke/regression theo lịch, **không dùng làm probe tần suất cao** |

## 3. Cách chọn probe theo từng transport MCP

### 3.1. Bản đồ vận hành

```mermaid
flowchart TD
    D{Ứng dụng sử dụng MCP transport nào?}
    D -->|Streamable HTTP| H[MCP Server có HTTP listener]
    D -->|STDIO| S[Host quản lý MCP Server process con]
    D -->|Legacy HTTP + SSE| L[Có thể có SSE GET + POST message routes]
    H --> H1[Actuator startup/liveness/readiness]
    H1 --> H2[Background initialize/discovery/functional checks]
    S --> S1[Process/Pipe/EOF và handshake]
    S1 --> S2[Timeout và restart có kiểm soát]
    L --> L1[HTTP Actuator + kiểm cả route GET và POST thực tế]
    L1 --> L2[Kiểm streaming và kết nối]
```

Transport quyết định **điểm kiểm tra**, không thay đổi nguyên tắc quản lý quyền: mọi probe đụng tới dữ liệu nhạy cảm cần xác thực, scope và chính sách không gây side effect.

### 3.2. Streamable HTTP Server

MCP qua Streamable HTTP thường dùng endpoint HTTP như `/mcp`; client gửi JSON-RPC qua POST, và có thể sử dụng response JSON hoặc SSE. Tùy version và capability, GET/DELETE có thể tham gia việc nhận sự kiện hoặc quản lý phiên.

Một thiết kế hợp lý:

- Spring Boot Actuator cung cấp `/actuator/health/liveness` và `/actuator/health/readiness`.
- Probes phục vụ Kubernetes **không gọi trực tiếp `GET /mcp` rồi đòi `200`**; endpoint có thể yêu cầu session/auth hoặc không hỗ trợ GET như cách probe mong đợi.
- Một **synthetic MCP client** riêng kiểm `initialize`, discovery và một tool chỉ đọc, với tần suất/budget thấp.
- Nếu HTTP listener chạy sau reverse proxy, một bài kiểm tra từ **bên ngoài ingress** xác minh TLS, hostname, route và các headers/proxy streaming thực tế.
- Readiness có thể kết hợp tình trạng các dependency **thật sự bắt buộc**, nhưng không biến mỗi cuộc gọi readiness thành một MCP session mới.

### 3.3. MCP Server chạy qua STDIO

Với STDIO, MCP Host thường khởi chạy process con và giao tiếp bằng stdin/stdout. Process thuần STDIO **không có HTTP endpoint bắt buộc**; Kubernetes/Docker `HTTP GET /health` không tự xuất hiện chỉ vì Spring Boot/Java đang chạy.

Các tín hiệu phù hợp:

- Host quản lý PID/process lifecycle; phát hiện process exit, EOF, broken pipe.
- Kiểm tra khởi động và `initialize` hoàn tất trong timeout.
- Có thể kiểm tra `ping`/capability theo **SDK và protocol được hỗ trợ**, không gửi các lời gọi tạo tác dụng phụ.
- Khi cần, giám sát tiến trình bằng supervisor/sidecar hoặc trạng thái kết nối do Host tổng hợp.
- stdout phải dành riêng cho frame JSON-RPC; log/chẩn đoán sang stderr.
- Host giữ connection state và đánh dấu `DEGRADED`/`NOT_READY` nếu một MCP Server bắt buộc mất kết nối.

Một STDIO process còn PID nhưng stdout đã hỏng **không phải trạng thái sẵn sàng**. Ngược lại, không nên tạo HTTP server phụ ở process STDIO chỉ để “có health” nếu nó không phục vụ nhu cầu thực: có thêm cổng, cấu hình bảo mật và nguồn lỗi mới.

### 3.4. MCP HTTP+SSE đời trước

Một số triển khai cũ tách **SSE endpoint** và **HTTP POST message endpoint**, khác với Streamable HTTP mới.

Nếu hệ thống dùng transport này:

1. Xác nhận URL của cả luồng SSE và POST.
2. Kiểm tra reverse proxy buffering, idle timeout và kết nối dài.
3. Không coi mở SSE connection thành công là đủ nếu POST endpoint sai.
4. Kiểm tra request routing, auth và session ownership.
5. Không dùng hợp đồng của Streamable HTTP để kết luận legacy SSE chắc chắn hỗ trợ `Last-Event-ID` hay resumption.

Cần tránh nhầm hai transport chỉ vì cả hai có chữ “SSE”. Các tính năng và header chính xác phải theo phiên bản MCP Java SDK/transport của dự án.

### 3.5. So sánh một trang

| Thành phần | HTTP Streamable | STDIO | Legacy HTTP+SSE |
|---|---|---|---|
| Bề mặt health mặc định | Có thể cung cấp Actuator web | **Không có HTTP mặc định** nếu ứng dụng non-web | Có thể cung cấp Actuator web |
| Kiểm startup | JVM + HTTP listener | Process start + initialize | JVM + SSE/POST routes |
| Kiểm readiness | Actuator + dependency snapshot | Host đánh giá process + handshake | Actuator + cả hai đường HTTP |
| Thử protocol | `initialize`, `tools/list`, ping khi hỗ trợ | JSON-RPC qua pipes, initialize | Đúng SSE/POST flow |
| Ngắt kết nối | HTTP/SSE timeout, proxy close | EOF, broken pipe, process exit | SSE reconnect/POST errors |
| Liveness | Probe nhẹ trong process | Process supervision | Probe nhẹ trong process |
| Không nên làm | GET `/mcp` đơn giản để thay full probe | In log ra stdout | Chỉ check SSE GET bỏ quên POST |

## 4. Định nghĩa readiness dựa trên mục đích phục vụ

### 4.1. Một dependency lỗi có luôn làm Not Ready?

Không. Hãy hỏi: “Nếu dependency này hỏng, **instance có còn phục vụ được traffic cốt lõi theo hợp đồng không?**”

Ví dụ một MCP Host nối ba server:

| MCP Server | Công dụng | Mức quan trọng | Khi server lỗi |
|---|---|---|---|
| `orders-mcp` | Tra cứu trạng thái đơn, nghiệp vụ chính | **Bắt buộc** | Host không đáp ứng lời hứa chính → có thể Not Ready |
| `knowledge-mcp` | Chính sách hỗ trợ | Bắt buộc nếu mọi câu trả lời cần dẫn nguồn; nếu không có thể tùy chọn | Phụ thuộc hợp đồng sản phẩm |
| `weather-mcp` | Dự báo thời tiết bổ sung | **Tùy chọn** | Ghi Degraded, có thể giữ Ready |
| Model provider | Sinh câu trả lời AI | Bắt buộc nếu không có fallback hợp lệ | Có thể Not Ready hoặc chuyển fallback có kiểm soát |
| Audit storage | Ghi vết bắt buộc cho tool ghi | Bắt buộc đối với tác vụ ghi | Không nhận tool ghi; read-only có thể vẫn hoạt động |

Không có bảng policy mặc định nào của Spring AI tự biết các quy tắc nghiệp vụ này. **Nhóm phát triển phải định nghĩa mức dịch vụ tối thiểu** và quyết định điều kiện readiness tương ứng.

### 4.2. Trạng thái phục vụ theo mức độ

Một mô hình nội bộ:

```text
SERVING
  - core capabilities usable
  - required dependencies healthy

DEGRADED
  - core remains usable
  - optional capabilities disabled or unavailable

NOT_READY
  - core cannot serve new requests safely

STARTING
  - still initializing / handshaking

DRAINING
  - refuse new work; finish or reconcile in-flight operations
```

`SERVING` và `DEGRADED` có thể cùng ánh xạ HTTP readiness **UP**, nếu hợp đồng core service vẫn đạt. `NOT_READY`/`DRAINING` ánh xạ readiness **OUT_OF_SERVICE**. Phân loại nội bộ cần có timestamp/freshness và không chỉ dựa vào một lần network check.

### 4.3. Tránh hai kiểu sai phổ biến

**Sai dương (false positive):** readiness UP vì web server trả 200, nhưng MCP route bị sai, database bắt buộc chưa migrate hoặc MCP client chưa handshake.

**Sai âm (false negative):** readiness DOWN vì một server tùy chọn/LLM provider tạm lỗi, trong khi instance vẫn có thể phục vụ phần cốt lõi. Hậu quả là hệ thống tự rút toàn bộ Pod khỏi routing và tạo sự cố lớn hơn.

Thiết kế tốt giữ probe **nhanh, có bằng chứng và đúng phạm vi**, còn health/functional tests chuyên sâu chạy định kỳ ngoài tuyến request.

### 4.4. Fail closed cho bảo mật, không fail open vì probe

Nếu backend không thể xác minh quyền truy cập để gọi tool ghi, **không cho phép thao tác** chỉ vì health báo UP. Ngược lại, không cấp bearer token/admin credential rộng cho mọi health request chỉ để “probe chạy xanh”.

Readiness là quyết định **routing**, không phải authentication hoặc object authorization. Một request đã được routing vào instance Ready vẫn phải kiểm quyền riêng.

## 5. Spring Boot Actuator: liveness và readiness trên HTTP

### 5.1. Dependency cần thiết

Với Spring Boot ứng dụng MCP HTTP, thêm Actuator theo bộ dependency/BOM đang sử dụng:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

Spring Boot Actuator cung cấp health endpoint và cơ chế application availability. Trong các phiên bản Boot hỗ trợ probes, có thể kích hoạt group liveness/readiness khi không chạy trực tiếp trong Kubernetes.

**Không mặc định** việc thêm Actuator làm mọi MCP tool tự trở thành health indicator. Spring AI/MCP Java SDK có thể có observation/metrics tùy phiên bản, nhưng health status cần phản ánh những phụ thuộc đã được thiết kế và kiểm thử.

### 5.2. Cấu hình HTTP probes trong cùng application port

Ví dụ cho MCP Server HTTP trên cổng 8080:

```yaml
server:
  address: 0.0.0.0
  port: 8080

management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
```

Trong một container, `0.0.0.0` có thể cần thiết để Service/ingress kết nối tới Pod. Không có nghĩa là nên mở cổng trực tiếp ra Internet: dùng internal Service, NetworkPolicy, firewall, ingress/auth và TLS theo kiến trúc.

Với cấu hình phù hợp, các đường dẫn thường là:

- `GET /actuator/health/liveness`
- `GET /actuator/health/readiness`

Tùy Spring Boot/version và environment, endpoint health tổng hợp có thể chứa các indicators khác nhau. **Đừng dựa vào `GET /actuator/health` như một phép đo duy nhất cho cả liveness và readiness.** Hãy kiểm tra chính group của ứng dụng đang chạy.

### 5.3. Vì sao nên probe cùng cổng phục vụ traffic?

Nếu Actuator ở **management port khác application port**, management health có thể UP trong khi cổng ứng dụng không còn nhận connection. Khi đó readiness giả xanh.

Spring Boot ở những phiên bản hỗ trợ có lựa chọn đưa probe paths phụ lên application port:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
```

Khi được hỗ trợ, có thể dùng `/livez` và `/readyz` trên **main server port**, giảm nguy cơ chỉ quản lý port còn sống. Cần xác nhận chính xác mapping trên Spring Boot version đang dùng. Nếu main và management cùng port, có thể dùng trực tiếp `/actuator/health/liveness` và `/actuator/health/readiness`.

**Cảnh báo:** các đường dẫn health không xác thực công việc nghiệp vụ; chúng là đường truy cập phục vụ probe. Đừng mở mọi actuator endpoint, `env`, `heapdump` hay metrics nhạy cảm ra Internet vì muốn Kubernetes kiểm tra readiness.

### 5.4. Status và mã HTTP

Ở cấu hình mặc định phổ biến:

| Health status | Ý nghĩa | HTTP status thường gặp |
|---|---|---|
| `UP` | Đáp ứng tiêu chí health group | 200 |
| `DOWN` | Thất bại tiêu chí health | 503 |
| `OUT_OF_SERVICE` | Chưa sẵn sàng nhận traffic | 503 |
| `UNKNOWN` | Không có đủ thông tin/indicator | Tùy mapping; không suy 200/503 nếu có cấu hình riêng |

Spring Boot cho phép tùy chỉnh `StatusAggregator` và `HttpCodeStatusMapper`. Vì vậy **test cả HTTP code và nội dung status**; không suy từ tên `UNKNOWN` rằng đã có một mapping HTTP cụ thể. Nếu dùng liveness/readiness groups, status của thành phần và group có thể khác health tổng hợp.

### 5.5. Những đường không nên đưa vào liveness

Đừng cấu hình `management.endpoint.health.group.liveness.include: db,redis,mcpClient,modelProvider` nếu các thành phần này có thể lỗi tạm thời trong khi JVM vẫn sống. Một connection chậm hoặc outage tạm nên ảnh hưởng **readiness/degraded/alerts**, không kích hoạt restart storm.

Đối với readiness, chỉ chọn dependency **bắt buộc với khả năng phục vụ core workload**, và nên đo bằng trạng thái đã được cập nhật trong background thay vì network check trực tiếp mỗi lần kubelet gọi health.

## 6. Custom readiness khi Spring AI MCP Host cần server bắt buộc

### 6.1. Vì sao không gọi MCP network trực tiếp trong HealthIndicator?

Giả sử Host chỉ phục vụ câu hỏi đơn hàng khi kết nối `orders-mcp` khả dụng. Một triển khai ngây thơ:

```java
// PHẢN VÍ DỤ — đừng gọi remote MCP trên mỗi health request.
@Override
public Health health() {
    var response = mcpClient.listTools(); // Có thể block hoặc timeout.
    return response != null
            ? Health.up().build()
            : Health.down().build();
}
```

Nếu mỗi Pod nhận readiness probe 5 giây một lần, nhiều replicas sẽ liên tục `initialize`/`tools/list` hoặc dùng một connection chung không đúng cách. Những cuộc gọi ấy có thể cần auth, timeout, tạo session, chiếm thread hoặc làm lỗi readiness khi chỉ có một sự cố mạng ngắn.

Thực hành tốt hơn là **thăm dò từ background worker có giới hạn**, lưu **trạng thái mới nhất cùng thời điểm**, rồi để `HealthIndicator` đọc snapshot **không gọi mạng**. Cũng không nên mặc định rằng MCP ping hỗ trợ ở mọi client/server SDK; hãy chọn probe đúng capability/version.

### 6.2. Lưu snapshot độc lập với request

Đoạn Java 17 và Spring Boot dưới đây tạo một kho trạng thái nhỏ ở process Host:

```java
package dev.example.mcphost;

import java.time.Instant;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.stereotype.Component;

@Component
public class McpProbeState {

    public record Snapshot(
            boolean usable,
            Instant checkedAt,
            String failureCategory
    ) {}

    private final AtomicReference<Snapshot> current =
            new AtomicReference<>(
                    new Snapshot(false, Instant.EPOCH, "not_checked"));

    public Snapshot read() {
        return current.get();
    }

    public void success(Instant at) {
        current.set(new Snapshot(true, at, "none"));
    }

    public void failure(Instant at, String category) {
        current.set(new Snapshot(false, at, category));
    }
}
```

`AtomicReference` tránh việc một request đọc đồng thời các field chưa nhất quán. Tại startup, trạng thái mặc định **chưa sẵn sàng** vì chưa có bằng chứng về MCP Server bắt buộc.

`failureCategory` là mã phân loại đã được chuẩn hóa như `timeout`, `auth`, `transport` hoặc `protocol`, **không** phải raw exception chứa bearer token, URL nội bộ nhạy cảm hoặc stack trace.

### 6.3. Thăm dò định kỳ từ một adapter có timeout

Không gắn trực tiếp ví dụ vào API `McpSyncClient.ping()` hoặc `listTools()` chưa kiểm chứng của bản SDK. Thay vào đó, ứng dụng định nghĩa một ranh giới nhỏ:

```java
package dev.example.mcphost;

public interface McpConnectivityProbe {

    // Implementation phải có timeout và credential tối thiểu.
    // Chọn initialize/ping/listTools tùy transport + SDK thực.
    // Throw nếu kết nối/capability bắt buộc không khả dụng.
    void verifyConnectionAndCapabilities();
}
```

Một scheduler cập nhật trạng thái:

```java
package dev.example.mcphost;

import java.time.Clock;
import java.time.Instant;

import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class McpProbeScheduler {

    private final McpConnectivityProbe probe;
    private final McpProbeState state;
    private final Clock clock;

    public McpProbeScheduler(
            McpConnectivityProbe probe,
            McpProbeState state,
            Clock clock) {
        this.probe = probe;
        this.state = state;
        this.clock = clock;
    }

    @Scheduled(
        fixedDelayString = "${app.mcp.probe.interval-ms:15000}",
        initialDelayString = "${app.mcp.probe.initial-delay-ms:1000}")
    public void verify() {
        Instant checkedAt = clock.instant();

        try {
            // Method này phải kết thúc trong deadline được cấu hình
            // ở implementation; @Scheduled không tự enforce timeout.
            probe.verifyConnectionAndCapabilities();
            state.success(clock.instant());
        } catch (Exception ex) {
            // Ghi exception an toàn ở nơi observability được phép.
            state.failure(checkedAt, "connection_or_protocol");
        }
    }
}
```

Một cấu hình nền:

```java
package dev.example.mcphost;

import java.time.Clock;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;

@Configuration
@EnableScheduling
public class McpProbeConfiguration {

    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }
}
```

**Các điểm phải hoàn thiện khi vận hành:**

1. `McpConnectivityProbe` phải được implement cho transport và MCP SDK **đang chạy thật**, với authentication và bounded connect/read timeouts. Đây là interface **của ứng dụng**, không phải API MCP SDK được cung cấp sẵn.
2. Nếu probe **block vô hạn**, `@Scheduled(fixedDelay)` không tự hủy nó. Dùng deadline ở HTTP client/transport, timeout, concurrency budget và cancellation phù hợp.
3. Khi probe fail một lần, sample chuyển trạng thái xuống ngay. Sản phẩm có thể dùng **consecutive failures**, hysteresis và recovery thresholds để tránh readiness flapping; chính sách phải được test, không che lỗi dài hạn.
4. Nếu `verifyConnectionAndCapabilities()` được thiết kế để tái `initialize` một client đang sử dụng, có thể gây side effects về session hoặc race. Tốt hơn dùng phương thức health/check được SDK hỗ trợ hoặc connection riêng với quota, nếu kiến trúc cho phép.
5. Không dùng tài khoản admin hoặc gọi tool ghi để test health; nếu cần client identity, cấp credential thử nghiệm tối thiểu.
6. Với nhiều Pods, scheduler chạy trên mỗi instance trừ khi chủ đích dùng một probe tập trung. Cần cân nhắc tải lên MCP Server, jitter và rate limit.

### 6.4. HealthIndicator chỉ đọc trạng thái có tuổi thọ giới hạn

```java
package dev.example.mcphost;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;

@Component("ordersMcpHealthIndicator")
public class OrdersMcpHealthIndicator
        implements HealthIndicator {

    private static final Duration MAX_AGE =
            Duration.ofSeconds(45);

    private final McpProbeState state;
    private final Clock clock;

    public OrdersMcpHealthIndicator(
            McpProbeState state,
            Clock clock) {
        this.state = state;
        this.clock = clock;
    }

    @Override
    public Health health() {
        McpProbeState.Snapshot snapshot = state.read();
        Instant now = clock.instant();

        if (snapshot.checkedAt().equals(Instant.EPOCH)) {
            return Health.down()
                    .withDetail("reason", "not_checked")
                    .build();
        }

        Duration age = Duration.between(
                snapshot.checkedAt(), now);

        if (!snapshot.usable()
                || age.isNegative()
                || age.compareTo(MAX_AGE) > 0) {
            return Health.down()
                    .withDetail("reason", "unavailable_or_stale")
                    .build();
        }

        return Health.up().build();
    }
}
```

Indicator này có ID `ordersMcp` trong cấu hình naming của Spring Boot thông thường vì bean `ordersMcpHealthIndicator` có suffix `HealthIndicator`. Khi sử dụng tên bean/id khác hoặc phiên bản Boot khác, kiểm tra endpoint thật trước khi cấu hình health group.

**Không lưu snapshot quá lâu:** nếu scheduler bị chết nhưng trạng thái cuối cùng là `UP`, một snapshot không có thời hạn sẽ luôn làm readiness xanh giả. `MAX_AGE` phải lớn hơn khoảng chạy thường gặp cộng biên độ timeout/jitter, nhưng không dài đến mức che outage.

Đối với probe dùng `Clock`, unit test có thể tiêm clock cố định để kiểm stale snapshot mà không ngủ thật.

### 6.5. Chỉ đưa indicator vào readiness khi nó thật sự bắt buộc

Ví dụ application readiness group:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,ordersMcp
```

`readinessState` phản ánh lifecycle availability của Spring Boot; `ordersMcp` phản ánh readiness của dependency theo ví dụ. **Không** thêm `ordersMcp` vào `liveness`.

Nếu `weather-mcp` là tùy chọn, hãy tạo metric/status quan sát riêng nhưng **không đưa vào readiness group bắt buộc**. Nếu cấu hình `readiness.include` thay cho danh sách mặc định, nhớ giữ `readinessState` và mọi indicator core thực sự cần thiết.

Với một hệ thống nhiều server mà tất cả đều bắt buộc, có thể tạo composite policy thay vì đưa từng indicator vào readiness; nó cần có logic rõ ràng: `ALL_REQUIRED_UP` hoặc một ngưỡng đã được thiết kế. Không dùng một nhóm “ít nhất một kết nối sống” nếu thao tác cốt lõi cần nhiều server đồng thời.

### 6.6. Không đồng nhất trạng thái kết nối với quyền dùng tool

MCP Client có thể `initialize` thành công nhưng token không có quyền gọi `orders_get_status` cho người dùng hiện tại, hoặc backend từ chối truy cập object. **Readiness UP không thay authorization**. Host cần phân biệt:

- MCP Server và catalog khả dụng.
- Actor đã được xác thực.
- Tool được allowlist cho actor.
- Quyền trên tenant/object ở backend.
- `CallToolResult` thành công và dữ liệu đúng hợp đồng.

Readiness chỉ quyết định khả năng **tiếp nhận công việc mới theo mức dịch vụ đã định nghĩa**, không phải cấp quyền truy cập dữ liệu.

## 7. Probe chức năng MCP HTTP mà không gây tác dụng phụ

### 7.1. Ba cấp độ, không dùng lẫn nhau

| Cấp | Thực hiện | Bắt được | Giới hạn |
|---|---|---|---|
| **Tầng cổng** | TCP/TLS/HTTP listener | Port đóng, TLS/hostname sai | Không chứng minh MCP |
| **Tầng giao thức** | MCP initialize, ping hoặc discovery theo SDK | JSON-RPC/transport không khớp, không có catalog | Không chứng minh nghiệp vụ |
| **Tầng capability** | Gọi **tool đọc** kiểm thử trong sandbox/identity hạn chế | Tool callback/backend có hoạt động | Có thể chậm, tạo tải và yêu cầu credential |

Chọn cấp cao hơn cho **synthetic check định kỳ**, không nhất thiết cho Kubernetes liveness/readiness request trực tiếp. Liveness luôn là tín hiệu **quyết định restart**, không phải bài test end-to-end.

### 7.2. Vì sao `curl /mcp` không đủ?

Ví dụ câu lệnh:

```bash
curl -v http://127.0.0.1:8080/mcp
```

Nếu endpoint chỉ xử lý POST hoặc đòi MCP session/auth, HTTP `405`, `400` hoặc `401` có thể là phản hồi bình thường. Ngược lại, HTTP `200` từ một reverse proxy default page cũng **không chứng minh** MCP Server đã sẵn sàng.

Đối với MCP, cần dùng **MCP Client đúng transport và protocol version**, gọi `initialize`, kiểm capability và `tools/list` hoặc `ping` khi cả hai bên hỗ trợ. Không tự phát một JSON-RPC request thiếu handshake rồi kết luận server lỗi.

### 7.3. Các phương thức MCP cần kiểm đúng capability

Một bài synthetic test nên xác minh:

1. **Kết nối và TLS:** trust chain, hostname, endpoint/routing.
2. **Authorization:** token đúng resource server/audience; probe credential có quyền tối thiểu.
3. **Initialize:** phiên bản/capabilities được thỏa thuận.
4. **List hoặc ping:** kiểm catalog, độ trễ và thông tin tool phù hợp.
5. **Read-only tool** nếu cần: kết quả `CallToolResult.isError` không báo lỗi, output đúng schema.
6. **Cleanup:** đóng session/transport đúng quy trình, không để kết nối SSE/HTTP chờ vĩnh viễn.

`ping` là một giao thức request được MCP mô tả, nhưng **khả năng gọi và API cụ thể** phải theo version SDK/client/server; không giả định có phương thức Java cố định tên `ping()` ở mọi phiên bản.

### 7.4. Tránh probe làm thay đổi dữ liệu

**Không dùng** `create_order`, `issue_refund`, `cancel_order` hoặc `orders_apply_change` để “xem server sống không”. Ngay cả khi gửi thông số giả, một lỗi routing/config có thể tạo tác dụng thật.

Tool chuyên dụng cho kiểm tra nên:

- Chỉ đọc, không gây nghiệp vụ ghi.
- Dùng dữ liệu giả và không chứa PII.
- Có scope rõ và quota thấp.
- Kết quả ổn định với schema được duyệt.
- Có deadline ngắn và không retry vô hạn.
- Không làm lộ danh mục tool hoặc dữ liệu ngoài quyền.

Có thể không cần tool synthetic riêng nếu `initialize`/`tools/list` là bằng chứng đủ cho mục tiêu quan sát. **Đừng thêm capability vào sản phẩm chỉ để probe nếu không cần thiết.**

### 7.5. Kiểm tra từ đúng điểm nhìn

- Probe **trong Pod**: thấy ứng dụng và cổng ở trong container.
- Probe **trong namespace/cluster**: thấy Service, DNS, NetworkPolicy.
- Probe **từ ingress**: kiểm TLS termination, proxy route, hostname và timeout.
- Probe **từ MCP Host**: thấy credential, transport/session và khả năng thực sự gọi server.
- Probe **end-to-end có model thật**: đánh giá cả lựa chọn tool/synthesis, chỉ chạy theo lịch riêng.

Một liveness check trong Pod không thể phát hiện sai đường dẫn ở load balancer public. Một ingress check có thể đi qua proxy bình thường nhưng không chứng minh các tool được phân quyền đúng cho từng actor.

## 8. Kubernetes startup, liveness và readiness cho HTTP MCP

### 8.1. Deployment YAML minh họa

Ví dụ ứng dụng Spring Boot chạy cùng cổng 8080 với Actuator health endpoints và MCP route:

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
      terminationGracePeriodSeconds: 60
      containers:
        - name: orders-mcp
          image: example.invalid/orders-mcp:1.0.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 24
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 3
            timeoutSeconds: 2
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 3
            successThreshold: 1
            timeoutSeconds: 2
---
apiVersion: v1
kind: Service
metadata:
  name: orders-mcp
spec:
  type: ClusterIP
  selector:
    app: orders-mcp
  ports:
    - name: http
      port: 8080
      targetPort: http
```

Tên image `example.invalid` là **placeholder**, không phải image có thể pull. Đây là manifest mô tả probes, **chưa bao gồm** resource requests/limits, service account, NetworkPolicy, PodSecurity, auth/TLS, secrets, config maps, rollout policy và observability đầy đủ.

Các ngưỡng `5`, `10`, `24`, `3` chỉ là ví dụ. `startupProbe` bên trên có cửa sổ thất bại khoảng 120 giây theo chu kỳ/threshold; thời gian thật phụ thuộc cách kubelet chạy probe. Điều chỉnh theo startup time, GC, load và SLO thực tế, không sao chép mù quáng.

### 8.2. Điều gì xảy ra khi readiness thất bại?

Trong triển khai thông thường:

```mermaid
sequenceDiagram
    autonumber
    participant K as Kubelet
    participant P as Pod MCP Server
    participant E as Service Endpoints
    participant C as MCP Client
    K->>P: GET /actuator/health/readiness
    P-->>K: 503 OUT_OF_SERVICE
    K->>E: Pod NotReady / không nhận traffic mới
    C->>E: Kết nối mới tới Service
    E-->>C: Route sang Pod Ready khác nếu có
    Note over P: Pod không bị restart chỉ vì readiness fail
    P->>P: Tự phục hồi dependency
    K->>P: GET /actuator/health/readiness
    P-->>K: 200 UP
    K->>E: Pod Ready trở lại
```

Các kết nối **đã tồn tại** có thể vẫn cần chính sách drain/close riêng. Readiness fail không tự rollback tool calls đang chạy hoặc đóng mọi SSE stream ngay lập tức.

### 8.3. Tránh restart storm

Đừng đưa database/remote MCP dependency vào `liveness` rồi để Kubernetes restart tất cả replicas khi dependency chung lỗi. Khi upstream phục hồi, đợt khởi động đồng thời có thể gây thêm tải.

Sử dụng readiness, timeout, circuit breaker, connection backoff và alerts. Chỉ restart khi tiến trình bị kẹt hoặc mắc một lỗi **nội tại** mà restart thật sự có cơ hội giải quyết.

### 8.4. Kiểm tra endpoint chính và management port

Nếu Actuator được cấu hình trên cổng quản lý riêng:

```yaml
management:
  server:
    port: 9090
```

Kubelet gọi cổng `9090` có thể thấy health xanh dù cổng chính `8080` không phục vụ được. Cân nhắc dùng Spring Boot health additional paths trên main port hoặc một TCP/HTTP route check riêng, tùy rủi ro. **Không** tự coi HTTP management `UP` là bằng chứng mọi MCP route hoạt động.

Với cùng cổng 8080, các health endpoints phải được cấu hình security sao cho **kubelet có quyền gọi**, nhưng chỉ cho phép truy cập từ mạng vận hành. Không mở toàn bộ Actuator cho client bên ngoài.

### 8.5. Readiness khi chạy nhiều replicas và MCP session

Một MCP Server có thể giữ **session state, SSE event history hoặc connection affinity** trong RAM. Với nhiều replicas, request tiếp theo có thể đến một Pod khác, khiến client mất session hoặc resume không thành công.

Cần xác nhận:

- Transport được sử dụng có stateful session hay không.
- Session ID và dữ liệu resumption được lưu ở đâu.
- Load balancer có sticky routing khi bắt buộc không.
- Nếu không sticky, có shared/distributed session/event store được SDK hỗ trợ không.
- Khi rolling update, client reconnect có cần initialize/session mới và khôi phục operation status không.
- Tool ghi có idempotency/operation ledger để không bị nhân đôi khi response mất.

**Không giả định Spring AI MCP Server starter tự hỗ trợ multi-replica session replication**. Readiness UP của hai Pods không chứng minh client có thể chuyển phiên qua lại an toàn.

## 9. STDIO MCP Server: host-side supervision thay vì HTTP health

### 9.1. Vòng đời process do Host quản lý

```mermaid
stateDiagram-v2
    [*] --> STOPPED
    STOPPED --> STARTING: Host launch process
    STARTING --> INITIALIZING: stdin/stdout đã kết nối
    INITIALIZING --> READY: MCP initialize success
    INITIALIZING --> FAILED: timeout / protocol error
    READY --> DEGRADED: ping/list lỗi theo policy
    READY --> FAILED: EOF / process exit / broken pipe
    DEGRADED --> READY: kiểm tra lại thành công
    DEGRADED --> FAILED: connection lost
    FAILED --> BACKOFF: quyết định restart có giới hạn
    BACKOFF --> STARTING: retry được phép
    READY --> STOPPED: shutdown bình thường
```

Trong STDIO, một sự cố `broken pipe` sau khi đã gửi **tool ghi** cần xử lý **UNKNOWN outcome**; restart process không bảo đảm lệnh chưa chạy. Host phải giữ operation ID/idempotency key và đối soát bằng service/ledger bền khi có thể.

### 9.2. Cấu hình ứng dụng non-web

Nếu triển khai **chỉ STDIO**, ví dụ Spring Boot có thể cấu hình:

```yaml
spring:
  main:
    web-application-type: none
    banner-mode: "off"
```

Đây là một lựa chọn mẫu khi starter STDIO hoạt động ở non-web mode; kiểm tra Spring AI/MCP SDK version thực tế. Không thêm server web chỉ vì muốn dùng Actuator HTTP.

### 9.3. Không làm bẩn stdout của JSON-RPC

Spring Boot/JVM logging hoặc `System.out.println` có thể gây lỗi nếu xuất vào cùng stdout dành cho STDIO MCP messages. Một cấu hình Logback **minh họa** ghi log sang stderr:

```xml
<configuration>
    <appender name="STDERR"
              class="ch.qos.logback.core.ConsoleAppender">
        <target>System.err</target>
        <encoder>
            <pattern>%d{HH:mm:ss.SSS} %-5level %logger - %msg%n</pattern>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="STDERR"/>
    </root>
</configuration>
```

Ví dụ này giả định ứng dụng dùng Logback. Nó không tự ngăn library/đoạn code khác gọi `System.out.print`; cần kiểm thử stdout chỉ chứa frame JSON-RPC. **Đừng** trả log/stack trace trực tiếp vào MCP response nếu nội dung nhạy cảm.

### 9.4. Health của STDIO là gì?

Từ góc nhìn Host:

| Tín hiệu | Có nghĩa | Không chứng minh |
|---|---|---|
| PID còn sống | Process chưa exit | JSON-RPC đúng, tool chạy được |
| stdin/stdout pipes mở | Kênh OS tồn tại | Parser không bị log làm bẩn |
| `initialize` thành công | Hai bên thương lượng MCP được | Tool nghiệp vụ/ACL hoạt động |
| `tools/list` thành công | Catalog truy cập được | Tool call luôn thành công |
| `ping` khi hỗ trợ | Kênh có phản hồi giao thức | Database hoặc backend luôn sẵn sàng |
| Tool đọc synthetic thành công | Một capability được thử hoạt động | Mọi tool và mọi user đều có quyền |

Host có thể tổng hợp những tín hiệu này thành readiness của **chính Host**, nếu đó là phụ thuộc bắt buộc. Không dùng PID của process con làm tín hiệu liveness của Host trừ khi chính Host không thể hoạt động và restart được thiết kế thực sự phục hồi trạng thái.

### 9.5. Restart process con với backoff

Khi process con chết:

1. Đóng pipes, đánh dấu connection unavailable và cập nhật readiness snapshot.
2. Phân loại các tool calls đang chạy: read-only có thể retry có giới hạn; tool ghi có thể UNKNOWN.
3. Kiểm tra nguyên nhân: path JAR sai, thiếu Java runtime, permission denied, stdout contamination, crash, resource exhaustion.
4. Restart theo bounded exponential backoff và jitter, tránh vòng lặp spawn liên tục.
5. Sau khi process khởi động lại, initialize và khám phá capabilities.
6. Chỉ đưa connection trở lại usable khi kiểm chứng đạt điều kiện.
7. Với tool ghi bị mất response, đối soát operation status thay vì gửi lại mù quáng.

**Không** tự tạo HTTP probe ở mỗi process STDIO rồi cố dùng Kubernetes restart container để quản lý hàng trăm child processes: Host/launcher là chủ quản hợp lý hơn cho vòng đời từng connection.

## 10. Bảo mật endpoint health và các synthetic probes

### 10.1. Health endpoint và MCP endpoint là hai bề mặt khác nhau

Không mở `/mcp` dưới quyền anonymous chỉ vì Kubernetes cần `/health`. Endpoint health có thể cho kubelet truy cập hạn chế, nhưng `tools/list`, `tools/call` và `resources/read` vẫn cần auth/authorization theo hợp đồng.

Ngược lại, không nhất thiết dùng cùng credential của người dùng cuối để gọi `/actuator/health/readiness`. Có thể dùng đường quản lý nội bộ, network policy hoặc cơ chế xác thực hạ tầng. Hạn chế nội dung trả ra, không lộ cấu trúc database, tool catalog riêng tư hoặc secrets.

### 10.2. Tránh lộ chi tiết sức khỏe

Ví dụ Spring Boot:

```yaml
management:
  endpoint:
    health:
      show-details: never
      show-components: never
```

Dùng `show-details: never` hoặc policy tương đương để public probe không chứa `reason` chi tiết, endpoint URLs, exception messages hoặc tenant identifiers. Những thông tin chẩn đoán cần có trong **logs/metrics được phân quyền**, không trong response health mà client bên ngoài có thể gọi.

Một trạng thái `UP`/`DOWN` public cũng có thể cung cấp tín hiệu vận hành cho kẻ tấn công; vì vậy giới hạn truy cập mạng là cần thiết. Health endpoint không nên vô tình lộ qua một ingress dùng chung.

### 10.3. Synthetic MCP Client cần identity hạn chế

Nếu synthetic probe gọi MCP Server qua HTTP:

- Credential phải có **audience** dành đúng server, scope tối thiểu.
- Không dùng token admin của toàn hệ thống.
- Không dùng dữ liệu tenant thật để kiểm tra.
- Không đưa bearer token vào query string, log, metric label hoặc response.
- Nếu TLS dùng mTLS hoặc CA nội bộ, xác minh certificate và hostname; **không tắt verify** để probe xanh.
- Giới hạn request rate, số phiên và duration.
- Tách credential/probe data với người dùng thật để không làm nhiễu audit.

### 10.4. Origin và probe không nên phá chính sách trình duyệt

Một MCP Server HTTP có thể kiểm tra `Origin` để phòng ngừa request không mong muốn từ browser/DNS rebinding. Probe máy-máy thường **không có Origin**, và cách xử lý thiếu Origin phụ thuộc policy. Không gửi một `Origin` giả để qua filter rồi coi đó là authentication. Probe phải dùng kênh đã xác thực và policy dành cho non-browser clients.

Một trình duyệt độc hại có thể tự gửi request tới localhost trong một số mô hình tấn công; health endpoint không được mở thêm đường gọi tool không cần auth.

### 10.5. Khi tool result là lỗi

Một MCP synthetic call có thể nhận JSON-RPC `result` với `CallToolResult.isError=true`, hoặc nhận JSON-RPC `error`/transport exception. Cần phân biệt:

- `isError=true`: tool execution error.
- `error` ở JSON-RPC envelope: protocol/request error.
- HTTP 401/403: auth/permission issue.
- Timeout/EOF: chưa có response hoàn chỉnh.
- Business `NOT_AVAILABLE`: có thể là kết quả hợp lệ cho đối tượng không có quyền, không phải liveness failure.

Đừng biến mọi `isError=true` thành “JVM chết”, rồi kích hoạt liveness restart. Probe chức năng trả lỗi phải được diễn giải theo điều kiện capability readiness và mức ảnh hưởng nghiệp vụ.

## 11. Readiness khi rolling update, shutdown và nâng cấp

### 11.1. Startup không chỉ là port đã mở

Một ứng dụng MCP Server có thể mở HTTP listener trước khi:

- Database migration hoặc schema migration kết thúc.
- MCP callbacks và transport initialization hoàn tất.
- Trust store/authentication configuration có hiệu lực.
- Các dependency cốt lõi được kiểm tra thành công.
- Các công việc warm-up được phân loại thành **bắt buộc** và **tùy chọn**.

Với Spring Boot, trạng thái application availability có thể phản ánh quá trình **chưa nhận traffic → sẵn sàng nhận traffic**. Đừng tự đặt readiness thành UP từ một timer cố định nếu chưa hoàn thành các điều kiện cần.

Nếu một dependency không sẵn trong lúc khởi động, lựa chọn vận hành có thể là:

1. **Fail startup** nếu cấu hình không hợp lệ và ứng dụng không thể phục vụ.
2. **Khởi động NotReady** nếu có thể kết nối lại mà không cần restart.
3. **Ready nhưng Degraded** nếu dependency tùy chọn và core workload vẫn hoạt động.

Policy phải được thử trong lỗi thực tế, không suy từ tên dependency.

### 11.2. Graceful shutdown trong Spring Boot

Với Spring Boot HTTP, cấu hình tham khảo:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 40s
```

Khi shutdown, ứng dụng cần ngừng nhận **new work** và có cơ hội hoàn tất những request đang xử lý trong thời hạn. Nhưng graceful HTTP shutdown **không tự bảo đảm** mọi tool, SSE stream, background task hay hành động gửi đến hệ thống ngoài đã kết thúc và client đã nhận phản hồi.

```mermaid
sequenceDiagram
    autonumber
    participant K as Kubernetes
    participant S as MCP Server
    participant C as MCP Client
    participant B as Backend
    K->>S: SIGTERM
    S->>S: Đánh dấu DRAINING và NotReady
    S->>C: Đóng/chuyển kết nối theo transport policy
    C->>C: Ghi nhận trạng thái response và operation key
    S->>B: Hoàn tất hoặc dừng công việc an toàn
    B-->>S: Kết quả/commit nếu có
    S->>S: Đóng listener và resources
```

Một request đã bắt đầu có thể bị cắt khi Pod bị tắt. Với **tool ghi**, không được suy “response mất nghĩa là rollback”. Cần lưu operation ID, idempotency key và đối soát sau reconnect.

### 11.3. Khi nào đánh dấu DRAINING?

Ứng dụng có thể giảm readiness khi:

- Nhận tín hiệu shutdown/maintenance từ control plane đáng tin.
- Chuẩn bị nâng cấp transport/protocol không tương thích.
- Load shedding có chủ đích khiến instance không nên nhận request mới.
- Thay đổi hạ tầng hoặc phiên bản yêu cầu chuyển request sang phiên bản khác.

Việc Pod bị rút khỏi Service endpoints có độ trễ. Trong khoảng ấy, một request mới vẫn có thể đến: server phải từ chối an toàn hoặc xử lý theo hợp đồng, không âm thầm khởi tạo side effect khi không còn khả năng hoàn tất/đối soát.

### 11.4. SSE stream và MCP session qua nhiều replicas

Với Streamable HTTP dùng SSE, rolling update có thể ngắt kết nối dài. Cần xác minh:

- Transport có stateful MCP session hay không.
- Session ID, event IDs và replay state được lưu ở đâu.
- Load balancer có cần sticky routing không.
- Nếu request sang Pod khác, có shared session/event store tương thích SDK không.
- Client có hỗ trợ resume theo protocol/version không.
- Nếu không resume được, client cần initialize lại, tra `operation status` và tránh gọi trùng tool ghi.

**Không giả định** Spring AI MCP Server starter tự lưu session phân tán hoặc hỗ trợ `Last-Event-ID` trên mọi bản. Một Pod Ready không chứng minh chuyển phiên giữa hai Pods là an toàn.

### 11.5. Nâng cấp catalog, SDK và transport

Bản release mới có thể đổi `tools/list` name/schema, đường dẫn MCP, `CallToolResult` serialization, `structuredContent`, cách xác thực hoặc session lifecycle. Readiness xanh **không chứng minh** các MCP Clients cũ vẫn tương thích.

Trước rollout:

1. Chạy MCP contract tests giữa các phiên bản client/server cần hỗ trợ.
2. Kiểm `initialize` và capability negotiation.
3. Kiểm `tools/list`, `tools/call`, `isError`, schema và tool permission.
4. Chạy synthetic probe qua ingress, không chỉ trong Pod.
5. Canary release và theo dõi error/latency/session disconnect.
6. Xác nhận đường rollback và cách đối soát in-flight writes.

Một canary có readiness UP nhưng lỗi `tools/call` tăng vẫn có thể phải rollback. **Health là một trong nhiều tín hiệu**, không phải release gate duy nhất.

## 12. Runbook sự cố health/readiness theo transport

### 12.1. Ma trận điều tra

| Triệu chứng | Nguyên nhân có thể | Kiểm tra | Hành động |
|---|---|---|---|
| Liveness 503 | JVM/app stuck, status mapper sai | Logs, CPU/GC, endpoint | Restart chỉ theo policy |
| Liveness UP, readiness DOWN | Required dependency lỗi, startup/drain | Readiness indicators/snapshot | Khôi phục dependency |
| Health UP, `/mcp` 404 | Sai endpoint/route ingress | Path/proxy/MCP Client | Sửa route, chạy contract test |
| Health UP, MCP 401/403 | Token/audience/scope sai | Auth và identity provider | Sửa credential, không `permitAll` |
| TLS từ ngoài fail | Cert, hostname, CA tại ingress | External synthetic | Sửa TLS chain |
| MCP initialize fail | SDK/protocol/transport mismatch | Version, handshake | Kiểm compatibility |
| `tools/list` lỗi | Discovery/callback/auth | MCP logs, SDK contract | Sửa catalog/quyền |
| `tools/call` trả `isError=true` | Business service hoặc tool handler | Error taxonomy | Kiểm business path |
| SSE đóng thường xuyên | Proxy buffering/timeout, overload | Ingress/session logs | Kiểm timeout/streaming |
| STDIO PID sống nhưng không phản hồi | Deadlock/stdout contamination | Pipes, stderr, initialize | Sửa process/protocol |
| STDIO chết liên tục | Command/JRE/permission/OOM | Exit code, stderr | Bounded restart/backoff |
| Readiness flapping | Probe quá nhạy, transient errors | History, timeout, freshness | Tuning/hysteresis có kiểm chứng |
| Mọi Pod NotReady | Dependency chung hỏng | Cluster + backend | Tránh restart storm |
| Client bị cắt sau tool ghi | Side effect có thể đã commit | Ledger/provider status | Đối soát, không retry mù |
| Chỉ management port còn khỏe | Main port hỏng | Main-port probe | Dùng additional paths/route phù hợp |
| Sessions mất trên rolling update | State local, sticky sai | Session affinity/SDK | Test resume/distributed state |

### 12.2. Không chữa sai tầng

HTTP `503` của readiness nghĩa instance **không nên nhận traffic mới** theo policy. Nó không chứng minh tool ghi đã fail. JSON-RPC `error` khác `CallToolResult.isError=true`; timeout sau khi gửi còn có thể là **UNKNOWN outcome**, không có result để kết luận.

Trước khi quyết định restart, scale hoặc retry, xác định:

1. Sự cố ở process, network, proxy, MCP transport, authorization hay backend?
2. Một instance, một named connection, một tool hay tất cả?
3. Dependency lỗi là bắt buộc hay tùy chọn?
4. Có tool ghi đang in-flight và chưa đối soát không?
5. Hành động khôi phục nào có thể gây side effect lặp?

### 12.3. Dữ liệu quan sát tối thiểu

Một log **minh họa**:

```text
event=mcp.health.probe
connection=orders-mcp
transport=streamable-http
status=down
reason=handshake_timeout
duration_ms=1900
instance=host-pod-2
trace_id=health-82f
```

Không ghi bearer tokens, secrets, raw tool arguments chứa PII hoặc stack trace nhạy cảm vào log/Actuator response công khai. Tránh dùng tenant/user/order IDs làm metric labels có cardinality cao. Thông tin chẩn đoán cần phân quyền và retention.

### 12.4. Khi chỉ model provider lỗi

Một MCP Server có thể khỏe trong khi ChatClient không gọi model provider được. Liveness của MCP Server **không cần chuyển DOWN**. Readiness của Host phụ thuộc sản phẩm: nếu trả lời AI là chức năng bắt buộc và không có fallback hợp lệ, có thể NotReady; nếu vẫn có kênh tra cứu trực tiếp, có thể Degraded.

Không dùng việc provider 429/rate limit để tự restart các MCP Servers không có lỗi. Xử lý quota, backoff và cảnh báo đúng lớp.

## 13. Kiểm thử Java: readiness indicator, snapshot và transport

### 13.1. Unit tests với Clock cố định

Ví dụ JUnit 5 cho `OrdersMcpHealthIndicator` và `McpProbeState` ở mục 6:

```java
package dev.example.mcphost;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.Test;
import org.springframework.boot.actuate.health.Status;

class OrdersMcpHealthIndicatorTest {

    private static final Instant NOW =
            Instant.parse("2026-11-28T10:00:00Z");

    private static Clock at(Instant instant) {
        return Clock.fixed(instant, ZoneOffset.UTC);
    }

    @Test
    void noCheckIsDown() {
        McpProbeState state = new McpProbeState();
        var indicator =
                new OrdersMcpHealthIndicator(state, at(NOW));

        assertEquals(
                Status.DOWN, indicator.health().getStatus());
    }

    @Test
    void freshSuccessIsUp() {
        McpProbeState state = new McpProbeState();
        state.success(NOW.minusSeconds(5));
        var indicator =
                new OrdersMcpHealthIndicator(state, at(NOW));

        assertEquals(
                Status.UP, indicator.health().getStatus());
    }

    @Test
    void staleSuccessIsDown() {
        McpProbeState state = new McpProbeState();
        state.success(NOW.minusSeconds(60));
        var indicator =
                new OrdersMcpHealthIndicator(state, at(NOW));

        assertEquals(
                Status.DOWN, indicator.health().getStatus());
    }

    @Test
    void latestFailureOverridesSuccess() {
        McpProbeState state = new McpProbeState();
        state.success(NOW.minusSeconds(10));
        state.failure(NOW, "timeout");
        var indicator =
                new OrdersMcpHealthIndicator(state, at(NOW));

        assertEquals(
                Status.DOWN, indicator.health().getStatus());
    }
}
```

Đây là **unit tests của health rule**, không phải bằng chứng MCP Client đã initialize hoặc gọi `tools/list`. Khi kiểm định `McpConnectivityProbe`, dùng MCP Server test/SDK thật để phát hiện khác biệt transport.

### 13.2. Integration test HTTP Actuator

Với Spring Boot Web/Actuator/Spring Test cùng cấu hình security phù hợp, có thể minh họa:

```java
package dev.example.mcphost;

import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import java.time.Instant;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(properties = {
    "management.endpoint.health.probes.enabled=true",
    "management.endpoint.health.group.readiness.include="
        + "readinessState,ordersMcp"
})
@AutoConfigureMockMvc
class ActuatorReadinessIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Autowired
    McpProbeState state;

    @Test
    void requiredMcpFailureMakesReadinessDown()
            throws Exception {
        state.failure(
                Instant.now(), "simulated_timeout");

        mvc.perform(get("/actuator/health/readiness"))
                .andExpect(status().isServiceUnavailable());
    }
}
```

**Điều kiện để chạy:** dự án cần Spring Boot web test context, Actuator, bean readiness indicator, chính sách security cho phép health path, và trạng thái `readinessState` phù hợp. `MockMvc` không chứng minh network listener/TLS/ingress hoạt động; bổ sung RANDOM_PORT/in-container HTTP test. Nếu test dùng chung application context, reset snapshot để không làm kết quả phụ thuộc thứ tự test.

### 13.3. Kịch bản test cho Streamable HTTP

1. Start Spring Boot MCP Server theo transport thực, kiểm Actuator liveness/readiness.
2. MCP Client gọi initialize và `tools/list` trên đúng URL/auth.
3. Ngắt backend bắt buộc: readiness giảm theo policy, liveness vẫn UP.
4. Khôi phục backend: snapshot mới cho readiness tăng lại.
5. Đổi sai MCP path tại proxy: Pod health có thể vẫn UP nhưng external synthetic phải báo lỗi.
6. Đổi sai CA/hostname: synthetic TLS fail, không tắt certificate verification.
7. Gọi tool đọc test, validate `CallToolResult` và schema.
8. Tắt server theo graceful shutdown, kiểm kết nối SSE và kết quả đang chạy.
9. Với nhiều replicas, thử reconnect/session trong rolling update.

### 13.4. Kịch bản test cho STDIO

1. Host launch process Java qua STDIO và hoàn thành initialize.
2. Trước initialize, connection chưa Ready.
3. Tiêm một dòng log vào stdout **chỉ trong fixture test**; xác minh parser/Host phát hiện lỗi.
4. Chuyển log sang stderr, kiểm stdout chỉ mang JSON-RPC.
5. Kill child process trong lab, quan sát EOF và trạng thái unavailable.
6. Host restart theo bounded backoff, không tạo vòng lặp spawn vô hạn.
7. Sau restart, initialize lại và update connection readiness.
8. Nếu request tool ghi đã gửi trước crash, host đánh UNKNOWN, tra status, không retry mù quáng.

### 13.5. Ma trận fault-injection

| ID | Tình huống | Liveness | Readiness hoặc phản ứng |
|---|---|---|---|
| H01 | JVM sống, HTTP MCP route sai | UP | External synthetic phát hiện |
| H02 | Required DB tạm lỗi | UP | DOWN nếu core không phục vụ |
| H03 | Optional MCP Server lỗi | UP | UP/DEGRADED theo policy |
| H04 | Required MCP chưa initialize | UP | DOWN |
| H05 | Chỉ management port khỏe | Có thể UP giả | Test main port |
| H06 | STDIO child chết | Host có thể UP | DOWN nếu child bắt buộc |
| H07 | STDIO stdout bị log làm bẩn | Host UP | DOWN nếu không còn giao thức |
| H08 | SSE đóng ở rolling update | Tùy shutdown | Drain/reconnect/đối soát |
| H09 | Ingress TLS hết hạn | Pod UP | External synthetic báo lỗi |
| H10 | Probe token hết hạn | App UP | Kiểm auth, không nới quyền |
| H11 | Model provider rate limited | Host UP | Tùy core SLA/fallback |
| H12 | Tool ghi commit rồi timeout | Server có thể UP | UNKNOWN/operation status |
| H13 | Health scheduler treo | UP | DOWN khi snapshot stale |
| H14 | Chập chờn network một lần | UP | Hysteresis theo policy |
| H15 | Session local với hai replicas | UP | Cần test sticky/shared state |

Kết quả trên là **kỳ vọng thiết kế**, không phải số liệu đã đo. Với mỗi case, ghi trạng thái Pod, transport log, thời gian khôi phục và tác động đến công việc đang chạy.

## 14. Metrics, SLI/SLO và tải do health probes tạo ra

### 14.1. Các metric hữu ích khi vận hành

| Metric đề xuất | Mục tiêu |
|---|---|
| `mcp_connection_usable` | Số named connections bắt buộc đang sử dụng được |
| `mcp_probe_success_total` / `mcp_probe_failure_total` | Tỷ lệ synthetic checks |
| `mcp_probe_duration_seconds` | Độ trễ initialize/ping/discovery |
| `mcp_initialize_failures_total` | Lỗi handshake/capability |
| `mcp_tool_call_total` | Lưu lượng tool calls |
| `mcp_tool_errors_total` | Lỗi thực thi tool |
| `mcp_transport_disconnect_total` | HTTP/SSE/STDIO disconnect |
| `mcp_tool_call_duration_seconds` | Latency theo tên/nhóm tool |
| `mcp_inflight_operations` | Tác vụ đang chạy |
| `mcp_unknown_outcome_total` | Lệnh ghi chưa đối soát sau mất response |
| `mcp_readiness_flaps_total` | Mức độ readiness chập chờn |
| `mcp_session_active` | Số sessions hoạt động nếu server có session |

Các tên trên là **metric do ứng dụng có thể định nghĩa**, không phải danh sách metric mặc định luôn tồn tại trong Spring AI/MCP SDK. Có thể dùng Micrometer/Actuator/observability stack tương ứng, nhưng phải xác minh tên và cấu trúc observation của phiên bản đang dùng.

### 14.2. SLI không đồng nghĩa với readiness

**Readiness** là một tín hiệu tại thời điểm check. **SLI** đo trải nghiệm, chẳng hạn tỷ lệ `tools/call` hoàn tất đúng thời hạn với kết quả nghiệp vụ hợp lệ. Một server Ready vẫn có thể có tỷ lệ `CallToolResult.isError=true` cao; ngược lại, một readiness probe có false negative trong ngắn hạn chưa nói rõ tác động toàn hệ thống.

Khi thiết kế SLI, xác định rõ:

- Thành công ở mức JSON-RPC, CallToolResult hay business outcome?
- Lỗi nào do client input/auth, lỗi nào do server/backend?
- Tool đọc và tool ghi có cùng SLA không?
- Số mẫu có đủ để báo P95/P99 có ý nghĩa không?
- Có phân nhóm theo MCP connection/transport mà không lộ dữ liệu nhạy cảm không?

### 14.3. Tránh metric labels có cardinality cao

Không đưa raw `userId`, `tenantId`, `orderId`, JSON-RPC request ID hay raw tool arguments vào metric labels. Có thể dùng transport, tên tool trong danh mục giới hạn, lỗi phân loại, deployment version.

Audit chuyên sâu nên nằm ở kho có access control và retention. Không cho health response hiển thị chi tiết tool result hoặc danh tính người dùng chỉ để dễ debug.

### 14.4. Probe không được tự gây quá tải

Health endpoint nên đọc trạng thái nội bộ và trả nhanh. Synthetic check có thể gọi mạng nhưng phải:

- Có connect/read timeout và tổng deadline.
- Tần suất phù hợp, jitter và backoff khi lỗi.
- Hạn chế số kết nối/sessions đồng thời.
- Không liên tục `initialize` một session mới không đóng.
- Dùng credential/test data hạn chế.
- Không gọi tool có tác dụng phụ.
- Không retry vô hạn khi service đang quá tải.

Nếu một trăm Pods đều gọi `tools/list` mỗi giây, probe có thể trở thành **nguyên nhân của outage**. Kiểm tra mức tải thật và chọn phương án snapshot per-instance hoặc monitoring tập trung có quota.

## 15. Bài thực hành: thiết kế readiness cho HTTP và STDIO

### 15.1. Môi trường lab

Tạo môi trường thử nghiệm:

- **Orders MCP Server:** Spring Boot + Streamable HTTP + Actuator, tool đọc `get_order_status` với dữ liệu giả.
- **MCP Host:** Spring Boot + MCP Client + `ChatClient`, có Orders MCP Server là dependency bắt buộc.
- **Optional MCP Server:** một server weather/knowledge chỉ đọc, có thể bật/tắt để kiểm degraded.
- **STDIO MCP Server:** tiến trình test để kiểm initialize, stdout/stderr và process crash.
- **Kubernetes test cluster** nếu sẵn có, hoặc HTTP integration tests trên cổng chạy thật.

Chọn phiên bản Java, Spring Boot, Spring AI và MCP Java SDK tương thích. Không dùng production secrets, dữ liệu khách hàng thật hoặc tool ghi có tác dụng bên ngoài.

### 15.2. Các bước thực hiện

1. Thêm `spring-boot-starter-actuator` và bật probes trên MCP HTTP Server.
2. Xác nhận endpoint liveness/readiness thực tế của phiên bản Boot đang dùng.
3. Tạo hai named connections: một **required**, một **optional**.
4. Viết `McpProbeState`, `McpConnectivityProbe` và `OrdersMcpHealthIndicator` theo mẫu.
5. Dùng scheduler có deadline cho probe, tránh gọi mạng trực tiếp trong health endpoint.
6. Đưa `ordersMcp` vào readiness group, **không** đưa vào liveness.
7. Chạy unit tests trước first probe, after success, after failure và stale snapshot.
8. Chạy MCP Client synthetic thực tế với initialize/`tools/list` và tool chỉ đọc.
9. Ngắt Orders MCP Server: Host giảm readiness; liveness của Host vẫn xanh nếu process khỏe.
10. Khôi phục Orders MCP Server: Host tự tăng readiness khi snapshot mới xác nhận.
11. Tắt optional server: Host vẫn Ready nếu core service theo policy còn hoạt động.
12. Đổi sai path `/mcp` tại proxy: external synthetic phải bắt lỗi dù Actuator UP.
13. Thử TLS certificate sai hostname/CA: client từ chối, không tắt verify.
14. Cấu hình startup/liveness/readiness probes trong manifest test và quan sát Pod endpoints/restarts.
15. Khởi động STDIO process: xác nhận Host không đánh Ready trước handshake.
16. Mô phỏng stdout bị log làm bẩn: protocol test fail, rồi sửa logging sang stderr.
17. Kill STDIO process trong sandbox: Host phát hiện EOF, bounded restart và initialize lại.
18. Kiểm tra graceful shutdown/rolling update có thể làm SSE ngắt; client đối soát tool ghi nếu response mất.
19. Kiểm tra health endpoints không lộ secrets và MCP endpoint không mở quyền anonymous.
20. Ghi lại thời gian khởi động, trạng thái probes, số lần restart, lỗi transport và thời gian khôi phục.

### 15.3. Tiêu chí đạt

| Tiêu chí | Bằng chứng |
|---|---|
| Startup/liveness/readiness tách biệt | Có chính sách và endpoint đúng mục đích |
| Liveness không phụ thuộc remote MCP | Dependency outage không tạo restart storm |
| Readiness phản ánh core service | Required MCP down → NotReady theo policy |
| Optional outage không kéo sập core | Chế độ Degraded nhưng vẫn Ready khi hợp lệ |
| Main port được kiểm tra | Probe không chỉ nhìn management listener |
| Protocol được thử riêng | Initialize/discovery bằng MCP Client thật |
| STDIO health đúng mô hình | Process/pipes/handshake, không yêu cầu HTTP bắt buộc |
| stdout sạch | Không lẫn log vào frame JSON-RPC |
| Probe có giới hạn | Timeout/cadence/backoff và credential tối thiểu |
| TLS/auth không bị bypass | Synthetic check an toàn, MCP tools vẫn kiểm quyền |
| Graceful shutdown có đối soát | In-flight operations không được coi thất bại mù quáng |
| Kiểm thử lỗi có bằng chứng | Fault injection, metrics và runbook rõ |
| Nội dung health hạn chế | Không lộ endpoint nội bộ, secret hoặc PII |

## 16. Những nhầm lẫn phổ biến

- **“PID còn sống nghĩa là MCP Server sẵn sàng.”** Sai: STDIO pipes hoặc giao thức có thể lỗi.
- **“`GET /mcp` không trả 200 thì process chết.”** Sai: có thể yêu cầu POST/session/auth hoặc không hỗ trợ GET.
- **“Actuator health UP chứng minh mọi tool thành công.”** Sai: cần kiểm tra MCP protocol/capability riêng.
- **“Liveness và readiness là một.”** Sai: một bên dùng quyết định restart, bên kia quyết định routing.
- **“Database tạm lỗi phải làm liveness DOWN.”** Không mặc định; có thể gây restart storm.
- **“Readiness DOWN sẽ làm Pod bị restart.”** Không phải cơ chế chính; Pod bị rút khỏi traffic mới.
- **“Server tùy chọn mất là Host phải NotReady.”** Không đúng nếu core workload vẫn phục vụ.
- **“Readiness UP thay cho xác thực người dùng.”** Sai: quyền tool/object phải kiểm độc lập.
- **“STDIO bắt buộc phải thêm HTTP health endpoint.”** Sai: Host có thể quản lý process/protocol.
- **“Log trên stdout STDIO không ảnh hưởng.”** Sai: có thể hỏng JSON-RPC stream.
- **“Management port khỏe chứng minh main port khỏe.”** Không nếu hai listener riêng.
- **“Kubernetes probe nên gọi LLM thật mỗi vài giây.”** Sai: chi phí, độ trễ và biến thiên cao.
- **“Mỗi readiness request nên initialize một MCP session mới.”** Dễ gây quá tải/session leak.
- **“Ping thành công chứng minh database luôn sẵn.”** Sai: ping chỉ đo một lớp.
- **“Mọi transport dùng SSE hỗ trợ resumability giống nhau.”** Sai: phụ thuộc SDK/version.
- **“Response mất trong rolling update nghĩa là lệnh ghi chưa chạy.”** Sai: cần đối soát.
- **“Hai replicas Ready đồng nghĩa session tự chuyển Pod được.”** Không chắc: cần affinity/store.
- **“Probe dùng admin token thì chính xác hơn.”** Sai: tăng rủi ro quyền, có thể che lỗi ACL.
- **“Health nên in stack trace để dễ sửa.”** Sai: thông tin chẩn đoán cần phân quyền.
- **“Chỉ kiểm readiness một lần sau deploy là đủ.”** Sai: cần test lỗi và hồi phục.

## 17. Tổng kết

Với **Spring AI MCP**, lựa chọn health/readiness cần đi theo **transport và trách nhiệm thực tế**:

1. **Streamable HTTP:** dùng Actuator startup/liveness/readiness nhanh và synthetic MCP Client để kiểm giao thức, TLS, route và capability.
2. **STDIO:** Host giám sát process, pipes, initialize, timeout và restart có giới hạn; stdout dành cho JSON-RPC.
3. **HTTP+SSE cũ:** kiểm đúng đường SSE và POST, không suy diễn capability của Streamable HTTP.

Readiness chỉ nên phụ thuộc vào những thành phần **bắt buộc để phục vụ core workload**; liveness không nên phụ thuộc vào những dịch vụ ở ngoài tiến trình có thể lỗi tạm thời. Khi rolling update, phải kiểm session/reconnect, graceful shutdown và đối soát những công việc ghi chưa có kết quả cuối.

Điều quan trọng nhất là phân biệt **process health**, **transport connectivity**, **MCP protocol readiness**, **tool execution**, **business outcome** và **ChatClient/model behavior**. Khi các tầng này được đo và kiểm thử đúng, probe giúp hệ thống tự phục hồi thay vì tạo thêm sự cố.
