# Simple Log Service và kiến trúc thu thập log trên Alibaba Cloud

## 1. Bối cảnh và mục tiêu

Trong module `CLOUD_PROVIDERS_ALIBABA`, ứng dụng có thể chạy trên **Elastic Compute Service (ECS)**, **Container Service for Kubernetes (ACK)** hoặc serverless, kết nối cơ sở dữ liệu qua **VPC**, dùng **OSS** để lưu trữ và các dịch vụ sự kiện để xử lý bất đồng bộ. Mỗi thành phần đều phát sinh log. Nếu chúng chỉ nằm trên máy/Pod, khi instance bị thay thế, Pod restart hoặc hệ thống mở rộng, việc phân tích sự cố xuyên nhiều dịch vụ sẽ rất khó.

**Alibaba Cloud Simple Log Service (SLS)** giúp tiếp nhận, lưu trữ, tìm kiếm và phân tích log tập trung. Bài học thuộc chương **Quan sát hệ thống**, hướng tới thiết kế **kiến trúc thu thập log** có thể vận hành an toàn, mở rộng theo tải và kiểm soát chi phí.

Sau bài học, người học có thể:

1. Mô tả luồng dữ liệu từ ứng dụng đến SLS **Project/Logstore**, index, query, dashboard, alert và nơi lưu dài hạn.
2. Quyết định dùng **LoongCollector** trên ECS, **DaemonSet/sidecar** trên ACK hay API/SDK theo nhu cầu.
3. Chuẩn hóa JSON log, gắn `trace_id` và xử lý Java stack trace nhiều dòng.
4. Cấu hình thu thập log file trên ECS, stdout/stderr container trên ACK bằng **AliyunPipelineConfig CRD**.
5. Chọn index, retention, phân quyền, billing mode; xác minh log không bị mất khi node/Pod thay đổi.
6. Tạo truy vấn, dashboard, cảnh báo và runbook điều tra sự cố.

**Tình huống xuyên suốt:** một ứng dụng Spring Boot `checkout-api` trên ECS ở staging và trên ACK trong production. API gọi dịch vụ khác qua VPC và ghi đơn hàng vào cơ sở dữ liệu. Nhóm vận hành muốn tìm mọi log của một `trace_id`, đo tỷ lệ 5xx, phát hiện lỗi thu thập và giảm dữ liệu debug không cần thiết. Tên Project, Logstore, namespace và quota trong bài là **giá trị minh họa**; phải điều chỉnh theo region và môi trường thực tế.

## 2. Kiến trúc tổng thể

```mermaid
flowchart LR
    subgraph Sources["Nguồn phát log"]
      EC["ECS: file app/system logs"]
      AK["ACK: stdout, stderr, file"]
      SV["Alibaba Cloud services: access/audit"]
    end
    subgraph Agents["Lớp thu thập"]
      HC["LoongCollector trên ECS"]
      KC["LoongCollector DaemonSet/sidecar"]
      AP["Tích hợp dịch vụ hoặc SDK/API"]
    end
    subgraph SLS["Simple Log Service"]
      PR["Project"]
      LS["Logstore"]
      IX["Parse, filter, enrich, index"]
    end
    EC --> HC --> PR
    AK --> KC --> PR
    SV --> AP --> PR
    PR --> LS --> IX
    IX --> Q["Search, SQL, dashboard"]
    IX --> AL["Alert / on-call"]
    IX --> SH["Ship to OSS / downstream"]
```

Đường đi chính là **phát sự kiện → đọc nguồn → phân tích/lọc → gửi vào SLS → index/truy vấn hoặc chuyển tiếp**. Một dòng đã ghi qua `logger.info()` chưa có nghĩa là log đã tới được SLS. Cần giám sát từng chặng.

### 2.1. Các thành phần SLS

| Thành phần | Vai trò | Ý nghĩa thiết kế |
| --- | --- | --- |
| **Region** | Vị trí dịch vụ SLS và dữ liệu | Ưu tiên gần nguồn, cân nhắc network/cost và yêu cầu lưu trú dữ liệu |
| **Project** | Đơn vị quản lý và phân tách truy cập | Tách production/staging, quyền sở hữu hoặc dữ liệu nhạy cảm |
| **Logstore** | Đơn vị thu thập, lưu giữ và truy vấn log | Tách application/access/audit theo retention, index, loại dữ liệu |
| **Log** | Sự kiện có thời gian, nguồn, nội dung key-value và tags | Chuẩn hóa field trước khi ghi, không dựa vào message text tùy ý |
| **Shard** | Phân phối dữ liệu và throughput đọc/ghi | Theo dõi quota/traffic, tránh coi SLS có throughput vô hạn |
| **Index** | Cho tìm kiếm từ khóa, field và hỗ trợ SQL | Chỉ index dữ liệu cần điều tra; bật analytics cho field cần tính toán |
| **Collection configuration** | Khai báo source, processor và destination | Quản lý bằng cấu hình có review; với ACK có CRD |
| **Machine group** | Nhóm host được áp dụng rule | Gắn đúng ECS, đúng môi trường, tránh thu nguồn ngoài phạm vi |
| **Data shipping/consumer** | Đưa log sang OSS/MaxCompute hoặc pipeline khác | Retention và quyền ở nơi đích độc lập với SLS |

Một Project có thể chứa nhiều Logstore. Có thể đặt tên minh họa:

```text
Region: ap-southeast-1
Project: checkout-staging
  Logstore: app-log
  Logstore: access-log
Project: checkout-production
  Logstore: app-log
  Logstore: access-log
  Logstore: audit-log
```

Không cần một Logstore cho mỗi Pod: tên Pod thường xuyên thay đổi khi rolling update. Nhưng cũng không nên trộn audit, application và access log trong cùng Logstore nếu cần thời hạn lưu và quyền khác nhau. SLS không tự tổ chức dữ liệu thành thư mục `YYYY/MM/DD`; truy vấn dựa vào timestamp, Logstore và index.

## 3. Chọn phương án thu thập log

### 3.1. Theo nguồn dữ liệu

| Nguồn | Cách thu thập nên thử trước | Vấn đề phải kiểm tra |
| --- | --- | --- |
| ECS chạy Spring Boot ghi `/var/log/checkout/app.log` | LoongCollector theo dõi file tăng dần | Permission, logrotate, checkpoint và multiline |
| ECS chạy service viết stdout vào systemd journal | Tích hợp hỗ trợ hoặc chuyển ra file có kiểm soát | Cơ chế đọc journal và format thực tế |
| ACK container ghi stdout/stderr | LoongCollector DaemonSet | Container runtime, metadata Pod, selector namespace/label |
| ACK ghi file trong container | LoongCollector DaemonSet hoặc sidecar | Mount, path discovery, lifecycle và rotation |
| Pod serverless/isolated runtime | Sidecar nếu collector dạng node không hỗ trợ | CPU/memory của từng Pod và quyền volume |
| OSS, WAF, SLB, RDS hoặc dịch vụ Alibaba Cloud | Tích hợp xuất log của dịch vụ | Loại log, schema, quyền và region riêng |
| Ứng dụng đặc thù phát event không có file | SLS SDK/API | Batch, retry, timeout, credential và chi phí |
| File lịch sử cần nhập một lần | One-time import | Không nhầm với chế độ thu file mới phát sinh |

**LoongCollector** là thế hệ collector mới tiếp nối **Logtail**, thích hợp cho kịch bản được hỗ trợ. Một số nền tảng cũ vẫn cần Logtail. Tránh chạy hai agent thu cùng nguồn vào cùng Logstore vì có thể gây duplicate.

### 3.2. DaemonSet, sidecar và gửi trực tiếp

**DaemonSet** chạy collector trên mỗi Kubernetes node, đọc log của nhiều container; thường đơn giản hơn về vận hành khi có nhiều Pod. Collector cần đọc được dữ liệu container runtime và cấu hình host path hợp lệ. Đây là lựa chọn đầu tiên cho ACK nếu add-on hỗ trợ.

**Sidecar** đi cùng Pod, hữu ích khi workload đặc thù, môi trường serverless hoặc cần isolation/throughput riêng. Cần thêm tài nguyên mỗi replica, có thể làm Pod khởi động hoặc kết thúc phức tạp hơn.

**Direct SDK/API** cho phép ứng dụng gửi sự kiện chủ động; phù hợp nguồn không có stdout/file và nhu cầu định dạng đặc biệt. Nó đưa retry/buffer/credential vào ứng dụng, nên không phải lựa chọn mặc định cho mọi dòng log Java.

### 3.3. Thiết kế dữ liệu: log, metric, trace khác nhau

- **Log:** sự kiện chi tiết như `payment failed`, stack trace hoặc HTTP request.
- **Metric:** số đo định kỳ/aggregate như error rate, p95 latency, heap usage.
- **Trace:** chuỗi span thể hiện hành trình một request qua gateway, service và dependency.

Chúng bổ sung nhau. Nên ghi `trace_id` và `span_id` trong log để liên kết tới OpenTelemetry/ARMS hoặc hệ thống tracing tương đương; không coi việc có một dòng log là đã có distributed trace.

## 4. Chuẩn hóa log trong ứng dụng Java

### 4.1. Một JSON object cho mỗi sự kiện

Đối với microservice mới, ưu tiên một **JSON object trên một dòng** ra stdout/stderr:

```json
{
  "timestamp": "2026-11-29T06:20:00.000Z",
  "level": "ERROR",
  "service": "checkout-api",
  "environment": "production",
  "version": "1.4.2",
  "trace_id": "9d6f57e413ae4cef8b1d5d7ab9d27e4b",
  "span_id": "5dd7909770a8b184",
  "request_id": "req-0001",
  "route": "/api/orders",
  "status": 503,
  "duration_ms": 2184,
  "error_code": "PAYMENT_TIMEOUT",
  "message": "Upstream payment timed out"
}
```

Ví dụ chỉ minh họa schema; không chứa dữ liệu một hệ thống thật.

| Field | Ý nghĩa | Quy tắc |
| --- | --- | --- |
| `timestamp` | Thời điểm sự kiện tại application | UTC ISO-8601, đồng bộ đồng hồ |
| `level` | DEBUG/INFO/WARN/ERROR | Dùng nhất quán giữa service |
| `service`, `environment`, `version` | Phân loại workload/release | Không lấy tùy ý từ input người dùng |
| `trace_id`, `span_id` | Nối log với trace | Truyền W3C trace context qua các dịch vụ |
| `request_id` | Tìm một request qua nhiều hop | Không thay bằng định danh cá nhân |
| `route` | Group endpoint | Ưu tiên route template, tránh ID nhạy cảm trong URL |
| `status`, `duration_ms` | Tổng hợp lỗi và latency | Khai báo index dạng numeric nếu phân tích SQL |
| `error_code`, `message` | Chẩn đoán nghiệp vụ | Không chứa mật khẩu, API key, header Authorization |

**Không đưa** body nhạy cảm, cookies, access token, AccessKey, chuỗi kết nối DB, tài khoản thanh toán hoặc câu trả lời AI đầy đủ vào log mặc định. Mask ngay trong ứng dụng trước khi data rời tiến trình. Mask ở collector là lớp bảo vệ bổ sung, không thay thế quy tắc source-level.

### 4.2. Tạo correlation ID bằng SLF4J MDC

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;

// Ví dụ đồng bộ, cần thêm JSON encoder cho logger.
public final class CheckoutService {
    private static final Logger LOG =
            LoggerFactory.getLogger(CheckoutService.class);

    public void handle(String traceId, String safeOrderRef) {
        try (MDC.MDCCloseable ignored =
                     MDC.putCloseable("trace_id", traceId)) {
            LOG.info("checkout_started order_ref={}", safeOrderRef);
            // ... thao tác nghiệp vụ ...
            LOG.info("checkout_completed order_ref={}", safeOrderRef);
        }
    }
}
```

Code trên minh họa tạo trường MDC, **chưa tự làm console output thành JSON**. Cần chọn JSON encoder phù hợp Logback/Log4j2 và chỉ xuất các MDC key đã duyệt. Khi dùng Spring WebFlux, Reactor, CompletableFuture hoặc xử lý async, phải dùng **context propagation**, vì MDC kiểu thread-local có thể mất hoặc nhầm `trace_id` khi đổi thread.

### 4.3. Java exception nhiều dòng

Ứng dụng legacy có thể ghi:

```text
2026-11-29T06:20:00Z ERROR checkout-api Timeout while calling payment
java.net.SocketTimeoutException: Read timed out
    at com.example.PaymentClient.call(PaymentClient.java:91)
    at com.example.CheckoutService.pay(CheckoutService.java:55)
Caused by: java.io.IOException: upstream reset
    at com.example.HttpTransport.send(HttpTransport.java:20)
```

Nếu collector tách từng dòng thành từng sự kiện, khó truy cùng một exception. Hai chiến lược là:

1. Đổi ứng dụng sang JSON encoder một dòng, encode stack trace thành field `stack_trace` có escape chuẩn.
2. Với file text legacy, bật multiline parsing bằng regex nhận diện **đầu bản ghi**, ví dụ timestamp. Test với stack trace thực, log không có timestamp và giới hạn kích thước event để tránh gộp quá nhiều dòng.

Giờ của ứng dụng và giờ ingestion ở SLS cần phân biệt. Nếu VM sai timezone/clock, dữ liệu có thể có trong SLS nhưng nằm ngoài khoảng thời gian đang query.

## 5. Triển khai LoongCollector trên ECS

### 5.1. Chuẩn bị

1. Trên SLS Console, tạo **Project** ở region tương ứng ECS, sau đó tạo **Logstore** dùng cho log ứng dụng. Chọn Standard khi muốn phân tích SQL/dashboard.
2. Trong luồng **Data Collection**, chọn nguồn ECS/file và cài **LoongCollector** theo hướng dẫn phiên bản/OS trong vùng. Với Windows hoặc môi trường chưa hỗ trợ, xem tùy chọn Logtail tương ứng.
3. Cấu hình **Machine Group** tập hợp các instance cần đọc; gắn rule vào đúng group, đúng môi trường.
4. Chọn file path, ví dụ `/var/log/checkout/app.log`, continuous collection, encoding UTF-8 và parser JSON/multiline tùy định dạng.
5. Chọn đích Project/Logstore, enable index cần thiết, đặt retention có chủ đích.
6. Gửi một sự kiện thử mới và tìm trong SLS; đối chiếu timestamp, source và nội dung.
7. Bật giám sát trạng thái agent, lượng byte ingest, backlog, lỗi parse và lỗi upload.

LoongCollector trên ECS cần có quyền đọc file và thư mục, đủ CPU/RAM, đường truyền/DNS/TLS tới SLS endpoint. Nếu cùng region, ưu tiên endpoint nội mạng khi được hỗ trợ và phù hợp network. Không đưa AccessKey dài hạn vào script/mã nguồn; dùng cơ chế quyền/role được hỗ trợ và chính sách RAM tối thiểu.

### 5.2. Kiểm tra nguồn và log rotation

```bash
# Chạy dưới user được phép xem log trên ECS Linux.
ls -lh /var/log/checkout/
stat /var/log/checkout/app.log
tail -n 20 /var/log/checkout/app.log
df -h /var/log/checkout/
```

Continuous collection thông thường chỉ lấy phần dữ liệu **mới được ghi** sau khi cấu hình và agent theo dõi; cần one-time import nếu muốn lấy file lịch sử. Với `logrotate`, thử đổi tên file, nén, copytruncate và restart ứng dụng trong staging; kiểm tra collector vẫn đọc đủ dữ liệu, không tạo duplicate ngoài dự kiến. File bị rotate/xóa quá sớm có thể mất log nếu agent đang backlog.

### 5.3. Khoanh vùng sự cố trên ECS

```text
Ứng dụng ghi file? -> file path, quyền đọc, volume/rotation?
         |
Agent chạy? --------> Machine Group có nhận cấu hình?
         |
Parser đúng? --------> JSON/multiline/filter có bỏ log?
         |
Upload được? --------> network, TLS, region, quota?
         |
SLS nhận? -----------> Logstore, time range, index/query?
```

Phải phân biệt **đã nhận nhưng chưa query được** với **chưa ingest được**. Nếu index chưa bật hoặc loại field không đúng, sự kiện có thể tồn tại nhưng truy vấn SQL thất bại.

## 6. Thu stdout/stderr từ ACK

### 6.1. Cài và quản lý collector

Trên ACK:

1. Mở cluster, kiểm tra **Add-ons** và LoongCollector/Logtail đang có. Không cài cả hai agent cùng lúc trên cluster nếu chúng không được nhà cung cấp cho phép cùng vận hành.
2. Với cluster đã hỗ trợ, cài **LoongCollector**; kiểm tra DaemonSet và controller/operator trong `kube-system`.
3. Chuẩn bị Project/Logstore trong region và tài khoản phù hợp.
4. Chọn **một nơi sở hữu collection configuration**: SLS Console hoặc CRD. Với GitOps, chọn **AliyunPipelineConfig** được khuyến nghị thay cho CRD `AliyunLogConfig` đời cũ.
5. Giới hạn nguồn bằng Pod labels/namespace, tránh thu tất cả hệ thống vào một Logstore.
6. Test trên một deployment staging trước khi triển khai diện rộng.

Cấu hình do CRD quản lý phải sửa trên **chính CRD**; sửa từ SLS Console không được đồng bộ ngược và có thể không có hiệu lực. Do đó cần giữ YAML trong repository cấu hình được review.

### 6.2. Ví dụ CRD cho một ứng dụng

Ví dụ `ClusterAliyunPipelineConfig` dưới đây phản ánh cấu trúc được tài liệu SLS hướng dẫn ở thời điểm viết. **Kiểm tra phiên bản add-on và plugin** trước khi áp dụng trong production:

```yaml
apiVersion: telemetry.alibabacloud.com/v1alpha1
kind: ClusterAliyunPipelineConfig
metadata:
  name: checkout-stdout-prod
spec:
  project:
    name: checkout-production
  logstores:
    - name: app-log
  config:
    inputs:
      - Type: input_container_stdio
        ContainerFilters:
          K8sNamespaceRegex: "^learning$"
          IncludeK8sLabel:
            app: "^checkout-api$"
    processors: []
    flushers:
      - Type: flusher_sls
        Logstore: app-log
```

`input_container_stdio` là plugin stdout được nêu trong hướng dẫn filter container. Một số cấu hình cũ dùng `service_docker_stdout` với `Stdout: true`, `Stderr: true`. Phải căn cứ vào **schema của phiên bản đang cài** và generator/parameter reference tương ứng; không tự pha trộn tùy ý hai cấu hình.

Trên máy quản trị đã có `kubectl` kết nối ACK:

```bash
# Kiểm tra CRD trước khi apply.
kubectl get crd | grep -i aliyunpipelineconfig

# Sau khi review manifest và thay đúng Project/namespace:
kubectl apply -f checkout-stdout-prod.yaml
kubectl get clusteraliyunpipelineconfigs

# Tên agent có thể khác theo phiên bản add-on.
kubectl get pods -n kube-system | grep -i loongcollector

# Xác nhận các Pod có label nguồn cần thu.
kubectl get pods -n learning -l app=checkout-api -o wide
```

Điều kiện áp dụng: kubeconfig/RBAC hợp lệ, Project/Logstore tồn tại hoặc được CRD/collector tạo theo cơ chế được hỗ trợ, runtime Docker/containerd và quyền đọc log tương thích. Với tài khoản khác hoặc cross-region, tham khảo hướng dẫn riêng vì có các giới hạn.

**Chú ý:** đây là CRD **cluster-scoped** theo kind minh họa. Nó không phải resource `Deployment` hay `ConfigMap`, vì vậy không nhét các field này vào `spec.template.spec` của Pod.

### 6.3. Kiểm tra stdout thực tế

```bash
# Xem log một Pod cụ thể. Tên phải lấy từ lệnh get pods.
kubectl logs -n learning checkout-api-<pod-suffix> --since=5m

# Kiểm tra Pod bị restart hoặc crash:
kubectl describe pod -n learning checkout-api-<pod-suffix>
```

`kubectl logs` chứng minh container runtime còn giữ log, **không chứng minh** collector đã gửi sang SLS. Cần phát marker duy nhất (ví dụ `event_id=logtest-0007`), truy vấn SLS sau khi có ingestion và đối chiếu time/source.

Không tự giả định `kubectl logs deployment/...` đã đọc hết mọi replica. Khi so sánh toàn bộ Pod, chọn từng Pod và thời gian để tránh nhầm do load balancing hoặc rolling update.

### 6.4. File log trong container

Với file `/opt/app/log/app.log`, LoongCollector có plugin file `input_file` và `EnableContainerDiscovery` theo tài liệu. Đường dẫn host và path trong container có thể khác nhau; phải kiểm tra mount, container runtime, permission và đường dẫn được collector hỗ trợ. Nếu ứng dụng có thể đổi, thường nên ghi structured JSON ra stdout thay cho lưu file tạm trong image/container; file bị xóa khi Pod thay thế hoặc rotate nếu không có volume phù hợp.

## 7. Pipeline parse, filter, enrich và bảo vệ dữ liệu

```mermaid
flowchart LR
  A["Raw stdout / file"] --> B["Collector input"]
  B --> C["Parse JSON hoặc multiline"]
  C --> D["Filter, mask, enrich"]
  D --> E["Batch/buffer/retry"]
  E --> F["SLS Logstore"]
  F --> G["Index + SQL + dashboard"]
  F --> H["Transform / ship to OSS"]
```

| Bước | Công việc | Rủi ro khi cấu hình sai |
| --- | --- | --- |
| Parse | JSON, delimiter, regex, multiline | Mất cấu trúc hoặc gộp/split record |
| Filter | Bỏ health probe, DEBUG noise đã được duyệt | Bỏ mất dữ liệu dùng để điều tra |
| Mask | Xóa token, email/PII, URL query nhạy cảm | Dữ liệu mật đi vào SLS; khó hoàn tác |
| Enrich | Thêm service, cluster, namespace, Pod, region, version | Cardinality quá cao hoặc lộ env secret |
| Route | Chọn Logstore theo source/loại | Gửi nhầm prod sang staging hoặc audit vào app logs |
| Buffer/retry | Hấp thụ network lag ngắn | Queue đầy, mất log hoặc trùng khi retry |
| Index | Tạo khả năng search/analytics | Không thể tìm field, chi phí index tăng |

Phần mềm mới nên **lọc và mask dữ liệu nhạy cảm từ source**. Collector có thể bổ sung field và loại log noise nhưng không nên phải cứu dữ liệu nhạy cảm đã phát tán nhiều nơi. Khi enrichment, không xuất nguyên environment variables của container vào tags vì chúng có thể chứa credential.

Một dạng JSON log phù hợp query cần giữ field type nhất quán: `status` lúc là chuỗi "503", lúc là số 503 sẽ gây phân tích phức tạp. Cần schema version khi phát triển format.

### 7.1. Kết nối log với request trace

```text
Gateway  trace_id=abc...  status=504  route=/api/orders
Checkout trace_id=abc...  error_code=PAYMENT_TIMEOUT
Payment  trace_id=abc...  upstream_timeout=true
DB       trace_id=abc...  duration_ms=15
```

Dùng chung `trace_id` giúp lọc các sự kiện liên quan; nhưng cần hệ thống propagating W3C `traceparent`/context từ gateway đến service, database client và worker async. Log và trace có thể thiếu từng phần khi client/collector lỗi; không kết luận chỉ từ một nguồn.

## 8. Index và truy vấn SLS

### 8.1. Ingestion không đồng nghĩa khả năng query SQL

**Standard Logstore** hỗ trợ indexing và SQL analytics khi cấu hình phù hợp. **Query Logstore** được tối ưu cho tìm kiếm keyword và không hỗ trợ analytics như Standard; chọn theo nhu cầu. Các field muốn `GROUP BY`, `SUM`, `AVG` hoặc lọc dạng số phải có index/analytics và kiểu dữ liệu phù hợp.

| Field | Loại index gợi ý | Truy vấn thường dùng |
| --- | --- | --- |
| `service`, `environment`, `level` | text | Lọc, nhóm theo service/level |
| `trace_id`, `request_id` | text | Tìm một request cụ thể |
| `status` | long | Đếm 4xx/5xx, phân bố mã |
| `duration_ms` | long/double | p95 latency, AVG |
| `error_code` | text | Top lỗi nghiệp vụ |
| `message` | full-text khi thật cần | Tìm nội dung tự do/stack trace |

Index mới thường **không áp dụng ngược cho log cũ**; nếu muốn query lịch sử trước khi tạo index, cần tính năng reindex theo tài liệu. Bật full-text toàn bộ JSON chứa payload lớn làm tăng chi phí mà chưa chắc hữu ích.

### 8.2. Ví dụ tìm kiếm/SQL

Trong SLS Query & Analysis, chọn đúng Project, Logstore và **time range** trước khi chạy. Cú pháp chung là `<search> | <SQL>`.

**Tìm error của service:**

```text
service: checkout-api AND level: ERROR
```

**Tìm một trace:**

```text
trace_id: 9d6f57e413ae4cef8b1d5d7ab9d27e4b
```

**Đếm lỗi theo error code:**

```sql
level: ERROR | SELECT error_code, count(*) AS failures
GROUP BY error_code
ORDER BY failures DESC
LIMIT 10
```

**Phân bố status (giả định field status được index dạng số và analytics):**

```sql
* | SELECT status, count(*) AS requests
GROUP BY status
ORDER BY requests DESC
LIMIT 20
```

**Tỷ lệ 5xx:**

```sql
* | SELECT
  100.0 * sum(CASE WHEN status >= 500 AND status < 600
                   THEN 1 ELSE 0 END) / count(*) AS error_pct
```

Kết quả chỉ đúng nếu có đủ log của service, time range, không bị trùng đáng kể, không bị filter làm lệch mẫu và kiểu `status` có thể so sánh numeric. Với sample quá nhỏ, phần trăm lỗi dễ nhiễu; cần đặt ngưỡng về số request tối thiểu khi alert.

### 8.3. Dashboard và cảnh báo

Nên có dashboard thể hiện **requests, 5xx rate, error_code top-N, p95/p99 duration, log volume và ingestion lag**. Trong SLS có thể dùng search/SQL/dashboards và alert, đồng thời kết hợp CloudMonitor hoặc ARMS để xem metrics/traces.

Đừng chỉ cảnh báo `level=ERROR`: cần cảnh báo **pipeline ngừng gửi log** nữa. Nếu log mất, dashboard có thể hiện "0 errors" dù hệ thống đang hỏng.

Một chính sách minh họa: 5xx > 3% liên tục 10 phút **và** số request đủ lớn, có runbook, nhóm nhận và khoảng silence. Tên field/threshold cần thử từ dữ liệu thật, không sao chép ngưỡng mà không có baseline.

## 9. Độ tin cậy: checkpoint, buffer, retry và mất log

Thu thập tập trung là pipeline phân tán; phải xử lý nhiều điểm hỏng.

| Chặng | Nguyên nhân | Biểu hiện | Kiểm soát |
| --- | --- | --- | --- |
| Application | Chưa flush trước crash | Record chưa ra stdout/file | Logger async queue có giới hạn, flush khi shutdown |
| Container/node | Pod xóa, runtime logrotate | Bản ghi cũ bị mất trước khi đọc | Retention ở node, thử rolling update |
| Collector | CPU/memory thiếu, parse lỗi | Ingest lag hoặc drop | Capacity và metric agent, test config |
| Mạng/VPC | Sai region/endpoint, DNS/TLS, packet loss | Upload retry, backlog | Kiểm tra egress và buffer |
| SLS | Throughput/quota/shards không đáp ứng | Throttling, ingest thất bại | Theo dõi quota/traffic, đặt shard hợp lý |
| Query/index | Wrong time range hoặc thiếu field index | Không tìm thấy dù có raw record | Kiểm tra raw ingest và cấu hình index |
| Retention | Quá hạn lưu hoặc Logstore bị xóa | Dữ liệu không còn | Chính sách retention/backup và quyền xóa |

Không mặc định có bảo đảm **exactly-once** từ logger đến SLS. Retry, thay đổi file inode, checkpoint và mạng có thể sinh duplicate hoặc missing events ở tình huống nhất định. Với log quan trọng, gắn `event_id` nhất quán để phát hiện trùng/mất theo phép kiểm thử, thay vì đếm dòng không có định danh.

### 9.1. Heartbeat của pipeline

Giải pháp kiểm tra end-to-end:

1. Ứng dụng sinh một event `event_type=log_pipeline_heartbeat` theo cadence hợp lý, có `event_id` độc nhất, `service`, `environment` và `timestamp`.
2. Collector đưa event đến Logstore.
3. Truy vấn `event_id` và đối chiếu event timestamp với receive time để tính **ingestion lag** (khi có field phù hợp).
4. Cảnh báo nếu không có heartbeat khi service vẫn hoạt động hoặc lag vượt SLO.
5. Trong staging, ngắt egress collector trong thời gian ngắn có kiểm soát, sau đó xác minh số event được khôi phục, duplicate, backlog và disk.

Heartbeat cũng phát sinh storage/index cost; chọn cadence và số service phù hợp. Đừng log secret hay dữ liệu cá nhân trong marker.

### 9.2. Khi ACK scale hoặc rolling update

Pod mới được collector nhận qua metadata/filter nếu plugin hỗ trợ. Pod cũ bị xóa có thể mất log chưa được collector lấy. Do đó quy trình release cần test:

- Có record cuối trước SIGTERM và record đầu của Pod mới.
- Collector DaemonSet đủ resources khi số Pod tăng.
- Không hai collection config cùng đọc nguồn stdout do selector chồng lấn.
- Image digest, release/version và Pod được ghi để tương quan incident.

## 10. Phân quyền, bảo mật và quản trị

### 10.1. RAM, region, truyền và lưu

- **RAM/least privilege:** tách quyền tạo Project/Logstore, quản trị collector, gửi log, tìm kiếm và thay retention; chỉ dùng `AliyunLogFullAccess` cho người thực sự quản trị khi cần. Xem xét policy hẹp theo resource với vai trò của collector.
- **Network:** ưu tiên endpoint nội mạng khi khả thi, cấu hình DNS/TLS và Security Group/VPC phù hợp. Tránh bật inbound không cần thiết chỉ để giải quyết lỗi gửi log.
- **Encryption:** bảo vệ TLS khi truyền, cấu hình mã hóa lưu/KMS nếu cần; nếu shipping sang OSS, bucket private với chính sách lifecycle/permission riêng.
- **Secrets:** không gắn AccessKey vào log, cấu hình commit công khai hay pod annotation. Cấu hình secret/role phải theo cơ chế chính thức được hỗ trợ.
- **Sensitive data:** kiểm soát payload request, prompt AI, session token, headers, IP/PII, stack trace; dữ liệu đã ghi vào index/backup có thể khó xóa triệt để nếu không có quy trình.
- **Audit:** giám sát người truy cập dữ liệu và thay đổi rule; log điều tra production không mặc nhiên được phép chia sẻ cho mọi developer.

### 10.2. Chính sách retention

| Nhóm log | Gợi ý phạm vi để thử tính chi phí | Ghi chú |
| --- | --- | --- |
| Staging/debug | 3–7 ngày | Hạn chế bật DEBUG lâu dài |
| Application production | 14–30 ngày | Dựa trên thời gian điều tra sự cố và ngân sách |
| Access/security | 30–90 ngày | Cần kiểm soát PII/IP, quyền đọc |
| Audit nghiệp vụ | Theo quy định và phân loại dữ liệu | Store/role riêng; có thể archive sang OSS |

Đây là **số liệu minh họa**, không thay chính sách bảo mật/pháp lý. Shipping sang OSS/MaxCompute tạo **lifecycle lưu trữ độc lập**: xóa dữ liệu tại SLS không đồng nghĩa bản copy nơi khác đã bị xóa. Việc xóa Logstore làm mất toàn bộ log bên trong, không thể phục hồi trực tiếp.

## 11. Dự trù và tối ưu chi phí SLS

SLS hiện có các lựa chọn **Standard/Query Logstore** và **Pay-by-feature/Pay-by-ingested-data** với điều kiện/giới hạn khác nhau. Giá thực tế tùy region, storage tier, index, retention, usage, shipping và quota. Không dùng một công thức đơn giá cho mọi loại workload.

| Lựa chọn | Lợi ích | Lưu ý |
| --- | --- | --- |
| **Standard** | SQL analytics, dashboard và observability | Phù hợp cần thống kê/tổng hợp |
| **Query** | Tìm kiếm keyword với đặc tính chi phí khác | Không hỗ trợ đầy đủ SQL analytics |
| **Pay-by-feature** | Tính phí theo các thành phần tiêu thụ | Index/read-write/storage/shards và khả năng bổ sung |
| **Pay-by-ingested-data** | Tính phí theo raw ingest, gói một số chức năng và thời gian lưu cơ bản | Có thời hạn/quota, vượt ngưỡng tính riêng |
| **Ship to OSS** | Archive dữ liệu lâu dài, ít truy vấn | Chi phí shipping/storage và quyền OSS độc lập |

### 11.1. Ví dụ tính lượng log

Giả định `checkout-api` tạo **12 triệu event/ngày**, trung bình **1.200 bytes/event** sau serialization:

```text
daily_raw_bytes = 12,000,000 * 1,200 = 14,400,000,000 bytes
daily_raw_GB = 14.4 GB  (đơn vị thập phân)
30_day_raw_GB = 14.4 * 30 = 432 GB

Nếu giảm 30% noise tại nguồn:
daily_raw_GB_new = 14.4 * 0.70 = 10.08 GB
```

Lượng dữ liệu lưu thực tế, index, compression, tags và hóa đơn **không bằng 432 GB nhân một đơn giá cố định**. Cần xem số bytes ingest thực tế trên CloudLens/SLS console và báo cáo billing.

Ưu tiên giảm chi phí theo thứ tự: log đúng level → bỏ health-check noise đã được duyệt → tránh duplicate và log payload lớn → chọn index field → retention/tiering → xét billing mode. Không bỏ error/audit logs chỉ để giảm GB.

### 11.2. Những lỗi thiết kế gây tăng chi phí

1. Bật DEBUG mọi service trong production và quên tắt.
2. Log toàn bộ JSON request, response body hoặc stack trace lặp vô hạn.
3. Hai pipeline cùng thu stdout/file một nguồn.
4. Bật full-text và analytics trên field lớn không phục vụ truy vấn.
5. Để retention mặc định quá dài, không có lifecycle cho archive.
6. ACK tăng replicas nhưng collector throughput/quota/shards không theo kịp.
7. Chuyển log qua region ngoài nhu cầu, phát sinh network cost và độ trễ.

## 12. Runbook điều tra sự cố pipeline

| Triệu chứng | Nguyên nhân khả dĩ | Bước đầu |
| --- | --- | --- |
| ECS không có log mới | Agent offline, Machine Group không gắn, sai path/permission | Kiểm tra file mới, agent status, rule và source |
| ACK `kubectl logs` có nhưng SLS trống | CRD selector không match, addon lỗi, egress không thông | Kiểm tra CRD, Pod labels, collector/controller |
| Chỉ thấy log sau khi cài, không thấy file cũ | Continuous mode chỉ lấy incremental | Dùng one-time import nếu cần lịch sử |
| Stack trace thành hàng chục event | Không có multiline parser | JSON một dòng hoặc start-line regex |
| SQL báo field không hợp lệ | Chưa bật analytics hoặc dùng Query Logstore | Xem Logstore type và field index/type |
| Tìm `trace_id` không được | Không có field, MDC/context propagation lỗi, index sai | So sánh raw event và trace propagation |
| Dashboard báo 0 lỗi khi service vẫn lỗi | Collector bị ngừng hoặc query/time range sai | So sánh metric 5xx độc lập và log heartbeat |
| Log volume tăng bất thường | DEBUG, duplicate collection hoặc lỗi loop | Phân tách source, level, log lines/second |
| Ingest lag cao | Node disk/buffer đầy, thiếu tài nguyên, mạng/SLS quota | Metric collector, egress và ingestion |
| Mất log khi rollout | Pod/node cleanup trước khi collector đọc | Thử rolling update, kiểm tra rotation/retention |
| Lộ token trong log | App/collector chưa mask | Hạn chế quyền, xử lý sự cố dữ liệu, sửa tại nguồn |

**Ví dụ điều tra lỗi 503:** xác minh error-rate từ metric gateway, chọn time range ±5 phút trong access Logstore, tìm `route=/api/orders` và `status=503`, lấy `trace_id`, tìm qua Logstore ứng dụng/payment, so sánh stack trace và database/OSS metrics, đối chiếu `version`/Pod. Nếu thiếu log của một replica, kiểm tra pipeline trước khi kết luận replica đó không lỗi.

## 13. Bài tập thực hành và nghiệm thu

**Phần A — kiến trúc:** lập sơ đồ nguồn → collector → SLS, chia Project/Logstore cho staging, production, app/access/audit; gắn region, retention, RAM role và chi phí dự kiến.

**Phần B — ECS:** trên instance staging, chuẩn bị file `/var/log/checkout/app.log`, cài LoongCollector theo hướng dẫn chính thức, gắn Machine Group/rule, phát 10 sự kiện mới có `event_id`, kiểm tra SLS ingest và một exception multiline. Xoay vòng file và bảo đảm sự kiện mới vẫn đến.

**Phần C — ACK:** trên cluster có LoongCollector, tạo `ClusterAliyunPipelineConfig` giới hạn namespace và label của một service. Phát 20 sự kiện JSON, truy vấn theo `event_id` và `trace_id`, xác minh metadata Pod. Rolling update trong staging và đo số record trước/sau.

**Phần D — truy vấn/cảnh báo:** bật field indexes cho `service`, `level`, `trace_id`, `status`, `duration_ms`, `error_code`. Viết query tìm error, nhóm theo `error_code`, đếm HTTP 5xx; xây dashboard đơn giản và alert cho lỗi tăng/không có heartbeat.

**Phần E — vận hành:** tạm ngắt egress collector có kiểm soát trong staging, quan sát backlog/lag, số event khôi phục, duplicate/missing; kiểm tra quyền đọc SLS bằng role phù hợp và tính lại volume/cost sau khi bỏ log noise.

**Tiêu chí đạt:** chỉ ra được **event từ ứng dụng → collector → Logstore → index/query → dashboard/alert**, timestamp/trace ID đúng; biết trường hợp log bị thiếu hoặc trùng; bảo vệ API key và dữ liệu nhạy cảm; giải thích retention/billing/chi phí bằng số đo thay vì giả định. Nếu chưa có Alibaba Cloud account, hoàn thành thiết kế và thử với dữ liệu mô phỏng, không coi đó là kiểm chứng end-to-end trên SLS.

## Tài liệu tham khảo

- [SLS — Data model](https://www.alibabacloud.com/help/en/sls/developer-reference/data-model): Project, Logstore, Log, tags, region.
- [SLS — Manage Logstores](https://www.alibabacloud.com/help/en/sls/manage-a-logstore): Standard/Query, retention và billing.
- [SLS — Continuously collect text logs from hosts](https://www.alibabacloud.com/help/en/sls/host-text-log-collection-auto-install): LoongCollector ECS và machine group.
- [ACK — Log management overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/log-management-2/): Logtail/LoongCollector, DaemonSet/sidecar.
- [SLS — Collect Kubernetes container logs with CRD](https://www.alibabacloud.com/help/en/sls/collect-text-logs-of-self-built-k8s-clusters-deploy-logtail-in-daemonset-mode-2): AliyunPipelineConfig, stdout, file log và container filters.
- [SLS — Index-based query and analysis](https://www.alibabacloud.com/help/en/sls/query-and-analyze-logs-in-index-mode/): index và SQL.
- [SLS — Log management](https://www.alibabacloud.com/help/en/sls/log-management): retention, shipping và mất dữ liệu khi xóa Logstore.

*Bài được biên soạn theo tài liệu tham khảo cập nhật đến **29/11/2026**. Khả năng của collector, schema CRD, billing và giới hạn SLS có thể khác theo phiên bản/region; hãy kiểm tra tài liệu và console ứng với workload trước khi vận hành thật.*

