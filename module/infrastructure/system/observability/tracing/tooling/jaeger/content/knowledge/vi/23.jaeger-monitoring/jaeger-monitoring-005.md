# Độ trễ, lưu lượng, lỗi truy vấn và trải nghiệm mở trace

Jaeger không chỉ cần được giám sát ở khả năng nhận và lưu span. Người dùng còn cần tìm trace nhanh, mở được waterfall đầy đủ và truy vấn metadata ổn định khi xảy ra sự cố. Một backend vẫn có thể nhận trace bình thường nhưng trải nghiệm điều tra bị suy giảm vì Query service chậm, storage quá tải, index chưa sẵn sàng, gateway timeout hoặc giao diện không tải được API.

Để giám sát Jaeger v2, cần theo dõi ít nhất bốn tín hiệu của Query/UI: **độ trễ (latency), lưu lượng (traffic), lỗi (errors) và mức bão hòa (saturation)**. Sau đó kết hợp các tín hiệu này với thời gian mở trace từ góc nhìn người dùng, tình trạng storage và dữ liệu trace canary. Mục tiêu là phát hiện sự cố trước khi người trực phải chờ quá lâu hoặc không thể mở trace trong lúc điều tra.

## 1. Phân biệt hai loại tín hiệu quan sát

Có hai nhóm metric thường bị nhầm lẫn:

1. **Metric của Jaeger Query/UI:** đo request đến Query API, thời gian Search, lỗi HTTP, số request đang xử lý, tài nguyên tiến trình và thời gian truy vấn storage. Nhóm này phản ánh sức khỏe của chính hệ thống Jaeger.
2. **Service-level metrics từ trace (SPM/RED):** mô tả request rate, error rate và duration của các ứng dụng được instrument, được suy ra từ span hoặc metrics pipeline. Nhóm này phản ánh sức khỏe của các service đang được quan sát.

Ví dụ, biểu đồ Error rate của service `checkout` trong Jaeger Monitor không phải tỷ lệ lỗi của Query API. Query API có thể đang trả HTTP 200 trong khi checkout có nhiều lỗi; ngược lại, checkout khỏe nhưng Jaeger Search vẫn có thể timeout. Dashboard cần đặt hai nhóm tín hiệu cạnh nhau nhưng phải đặt tên rõ ràng.

| Nhóm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| Jaeger Query health | Người dùng có tìm và mở trace được không? | Search p95, HTTP 5xx, request rate, Query CPU, storage latency |
| Traced service RED | Các ứng dụng đang được theo dõi có hoạt động tốt không? | Checkout request rate, error rate và duration |
| Ingestion health | Trace có được nhận và ghi đầy đủ không? | Receiver accepted/refused spans, exporter failures, Kafka lag |
| User experience | Người trực có mở được trace trong thời gian chấp nhận được không? | Thời gian từ click link đến khi waterfall hiển thị |

Không dùng một metric thay cho tất cả. Cần liên kết các tín hiệu qua thời gian, service, environment, Query instance và trace ID thử nghiệm.

## 2. Xác định SLI cho Query service

Service Level Indicator (SLI) là chỉ số đo trải nghiệm thực tế. Với Jaeger Query, nên định nghĩa SLI theo các thao tác mà người dùng thực hiện:

- Liệt kê service và operation.
- Tìm trace theo service, thời gian, tag hoặc duration.
- Mở trace theo Trace ID.
- Tải đầy đủ span và các chi tiết cần thiết cho waterfall.
- Truy vấn dependency hoặc màn hình monitor nếu hệ thống sử dụng.

Một bộ SLI cơ bản:

| SLI | Cách đo | Ví dụ mục tiêu ban đầu |
|---|---|---|
| Search availability | Tỷ lệ request Search hợp lệ hoàn tất thành công | 99,9% trong cửa sổ 30 ngày |
| Search latency | p95/p99 thời gian phản hồi cho truy vấn có giới hạn | p95 dưới 2 giây |
| Trace detail availability | Tỷ lệ request mở trace ID hợp lệ trả dữ liệu hoặc trạng thái không tìm thấy hợp lệ | 99,9% |
| Trace open latency | Thời gian từ khi yêu cầu mở trace đến khi UI hiển thị waterfall usable | p95 dưới 3 giây |
| Query error rate | Tỷ lệ lỗi 5xx và lỗi backend trên tổng request | Dưới 0,1% |

Các con số trên chỉ là ví dụ để bắt đầu thảo luận SLO. Hãy đo baseline theo kích thước trace, số span, storage, network và nhu cầu on-call rồi chọn mục tiêu phù hợp. Không gộp lỗi 4xx do input không hợp lệ hoặc quyền truy cập với lỗi 5xx của hệ thống; phân loại riêng để SLI phản ánh đúng trách nhiệm của dịch vụ.

## 3. Đo lưu lượng truy vấn

Traffic cho biết Query đang nhận bao nhiêu request và loại request nào tạo tải. Tổng request/giây có thể ổn định trong khi Search tăng đột biến hoặc trace detail trả payload lớn hơn nhiều.

Nên tách traffic theo route hoặc nhóm thao tác:

- Search traces (`/api/traces`).
- Lấy trace theo ID (`/api/traces/{traceID}`).
- Liệt kê services và operations.
- Dependency query.
- UI document và static assets.
- Monitor/SPM endpoint nếu được bật.

Theo dõi cả request rate, concurrency và response bytes. Search thường tạo tải backend khác với việc lấy một trace đã biết ID. Một dashboard chỉ có tổng request/giây có thể bỏ qua tình huống một script Search time range rộng chiếm phần lớn tài nguyên.

Không dùng Trace ID, user ID, raw query string hoặc URL chứa ID động làm metric label. Các giá trị này có cardinality rất cao và có thể làm Prometheus tốn bộ nhớ. Dùng route template như `/api/traces/{traceID}`, method, status class, instance và environment. Nếu cần điều tra một Trace ID cụ thể, dùng structured logs hoặc trace/log correlation thay vì label metric.

## 4. Đo latency bằng histogram và percentile

Latency nên được đo bằng histogram để tính quantile trên toàn bộ replica. Trung bình (average) có thể che giấu đuôi phân phối: phần lớn request nhanh nhưng một nhóm Search chậm vài chục giây vẫn làm người trực không thể sử dụng.

Các percentile thường dùng:

- **p50:** trải nghiệm của request ở giữa phân phối.
- **p90/p95:** thể hiện phần lớn request và hữu ích cho SLO.
- **p99:** phát hiện tail latency, đặc biệt khi storage hoặc một replica không ổn định.

Nên có histogram riêng hoặc route dimension phù hợp cho Search và trace detail. Nếu gộp mọi route, request `/api/services` nhanh có thể kéo percentile tổng xuống trong khi Search vẫn chậm.

Ví dụ PromQL dưới đây giả định metric HTTP server đã được xuất thành histogram Prometheus tên `http_server_request_duration_seconds`. Tên metric và label thực tế phụ thuộc telemetry provider, Prometheus exporter và phiên bản Jaeger/Collector; hãy kiểm tra `/metrics` trước khi dùng:

```promql
# Request rate trong 5 phút
  sum by (http_route) (
    rate(http_server_request_duration_seconds_count{service_name="jaeger-query"}[5m])
  )

# p95 latency theo route
  histogram_quantile(
    0.95,
    sum by (le, http_route) (
      rate(http_server_request_duration_seconds_bucket{service_name="jaeger-query"}[5m])
    )
  )

# p99 latency theo route
  histogram_quantile(
    0.99,
    sum by (le, http_route) (
      rate(http_server_request_duration_seconds_bucket{service_name="jaeger-query"}[5m])
    )
  )
```

Đây là ví dụ minh họa theo dạng metric histogram phổ biến. Nếu hệ thống dùng tên khác như metric do instrumentation Jaeger expose, hãy thay bằng tên thật và map đúng label route/service. Không copy nguyên PromQL khi metric chưa tồn tại.

## 5. Đo lỗi và phân biệt lỗi người dùng với lỗi hệ thống

Tỷ lệ lỗi nên được chia theo HTTP status và nguyên nhân backend:

| Nhóm | Ví dụ | Cách diễn giải |
|---|---|---|
| 2xx | Search trả kết quả hoặc danh sách rỗng hợp lệ | Request hoàn tất ở tầng HTTP; cần xem payload để hiểu kết quả |
| 3xx | Redirect đến login hoặc canonical host | Có thể là hành vi bình thường của gateway/UI |
| 4xx | Query parameter sai, thiếu quyền, không xác thực, route không tồn tại | Thường do client, policy hoặc routing; không mặc định là lỗi Query |
| 429 | Rate limit/quota | Hệ thống đang bảo vệ tài nguyên hoặc client gửi quá nhiều |
| 5xx | Query lỗi, gateway upstream lỗi, storage unavailable | Tín hiệu lỗi dịch vụ cần điều tra |
| Timeout | Client, gateway hoặc backend hết deadline | Phải xác định lớp tạo timeout |

Ví dụ tính tỷ lệ 5xx, giả sử histogram có label `http_response_status_code`:

```promql
  sum(rate(http_server_request_duration_seconds_count{
    service_name="jaeger-query",
    http_response_status_code=~"5.."
  }[5m]))
  /
  sum(rate(http_server_request_duration_seconds_count{
    service_name="jaeger-query"
  }[5m]))
```

Label status có thể được đặt tên khác hoặc biểu diễn dưới dạng `status_code`; hãy xác minh metric thực tế. Nếu gateway trả 401/403 trước khi request đến Query, metric của Query sẽ không nhìn thấy các request đó. Vì vậy, cần lấy access/error metrics từ gateway cùng với metrics Query để phân biệt auth failure, route failure và lỗi backend.

Một response HTTP 200 với danh sách trace rỗng không nhất thiết là lỗi hệ thống. Có thể filter sai, time range không có dữ liệu, trace hết retention hoặc sampling không giữ lại span. Nếu muốn đo “tìm thấy trace canary”, cần synthetic check kiểm tra nội dung thay vì chỉ kiểm tra status 200.

## 6. Cấu hình telemetry metrics cho Jaeger v2

Jaeger v2 sử dụng nền tảng OpenTelemetry Collector. Cấu hình telemetry của service có thể bật metric level và pull reader để Prometheus scrape. Cấu trúc cụ thể cần khớp với Jaeger v2 release đang chạy:

```yaml
service:
  telemetry:
    logs:
      level: info
    metrics:
      level: detailed
      readers:
        - pull:
            exporter:
              prometheus:
                host: 0.0.0.0
                port: 8888
```

Trong ví dụ, metrics endpoint lắng nghe port `8888` trên Pod. Không expose port này công khai. Tạo Service nội bộ riêng hoặc scrape trực tiếp Pod qua Prometheus Operator, tùy cách quản lý monitoring của cluster. Metric level `detailed` có thể tạo nhiều metric hơn và tăng overhead; hãy đánh giá cardinality và tài nguyên trước khi bật ở quy mô lớn.

Ví dụ ServiceMonitor cho Prometheus Operator:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: jaeger-query
  namespace: observability
spec:
  selector:
    matchLabels:
      app: jaeger-query
  namespaceSelector:
    matchNames: [observability]
  endpoints:
    - port: metrics
      path: /metrics
      interval: 30s
```

Service được chọn cần có port tên `metrics` trỏ đến `8888`. Label selector, namespace và CRD phải khớp Prometheus Operator đang cài. Jaeger v2 có thể chạy chung nhiều component trong một process; metric endpoint có thể chứa telemetry của nhiều thành phần, không chỉ Query. Dùng labels/resource attributes có sẵn để lọc đúng component; không suy luận rằng mọi metric trong endpoint đều là Query metrics.

## 7. Theo dõi mức bão hòa của Query và storage

Latency thường tăng trước khi lỗi xuất hiện. Cần theo dõi saturation để phát hiện nguyên nhân:

- CPU utilization và throttling của Query Pod.
- Memory working set, heap/GC nếu runtime expose, OOMKilled và restart.
- Số request đang xử lý, goroutine/thread hoặc connection pool nếu có metric.
- Network throughput và lỗi kết nối đến storage.
- Storage search latency, rejected request, thread pool queue, heap/disk và shard health.
- Số lượng Query replica Ready và phân bố request giữa replica.

Nếu Query CPU thấp nhưng Search chậm, storage hoặc network có thể là nút nghẽn. Nếu một replica chậm hơn hẳn, kiểm tra Pod/node riêng, connection pool và cấu hình không đồng nhất. Nếu latency tăng cùng CPU throttling, xem lại CPU limit và concurrency. Nếu latency tăng cùng storage rejection/queue, mở rộng Query có thể không giải quyết được gốc vấn đề.

## 8. Theo dõi Search latency và trace detail riêng biệt

Search và trace detail có profile tải khác nhau:

| Thao tác | Tác động thường gặp | Điều cần quan sát |
|---|---|---|
| Search theo service + time range ngắn | Truy vấn index theo thời gian và service | p95, số hit, storage search latency |
| Search time range rộng | Có thể đọc nhiều index/segment | p95/p99, timeout, CPU/heap storage, request size |
| Filter tag có cardinality cao | Có thể làm query tốn kém tùy mapping/index | Latency theo loại filter, storage query cost |
| Lấy trace theo ID | Đọc các span thuộc một trace | Response bytes, số span, p95/p99 trace detail |
| Dependency query | Aggregation hoặc đọc dữ liệu dependency | Time range, query latency và cache behavior nếu có |

Search latency cao có thể do storage index, query fan-out, filter không phù hợp, quá nhiều index, time range lớn hoặc concurrency. Trace detail chậm có thể do trace rất lớn, nhiều event/attributes hoặc payload response lớn. Không gộp hai thao tác vào cùng một SLO nếu chúng có yêu cầu trải nghiệm khác nhau.

## 9. Đo trải nghiệm mở trace từ góc nhìn người dùng

Người trực quan tâm đến thời gian từ lúc bấm một trace link đến khi thấy waterfall có thể đọc được. Đó là một hành trình gồm nhiều bước:

```text
Click deep link
     |
     v
DNS + TLS + gateway authentication
     |
     v
Tải HTML / JavaScript / CSS
     |
     v
Gọi Query API lấy trace detail
     |
     v
Query đọc storage và serialize response
     |
     v
Browser parse span, dựng waterfall
     |
     v
Người dùng có thể điều tra
```

Đo riêng các mốc:

1. **Navigation time:** thời gian từ click đến khi trang bắt đầu tải.
2. **UI ready:** thời điểm JavaScript và giao diện cơ bản sẵn sàng.
3. **Trace API latency:** thời gian request lấy trace hoàn tất.
4. **Render time:** thời gian browser parse dữ liệu và dựng waterfall.
5. **Usable time:** thời điểm trace hiển thị đủ thông tin để người trực bắt đầu điều tra.

API có thể trả nhanh nhưng browser vẫn chậm nếu trace chứa hàng chục nghìn span hoặc nhiều event/attributes. Ngược lại, trang UI có thể tải nhanh nhưng Query API timeout. Vì vậy, chỉ đo server latency chưa đủ để đại diện trải nghiệm mở trace.

## 10. Synthetic monitoring bằng trace canary

Một cách ổn định để kiểm tra toàn bộ đường đi là tạo trace canary định kỳ. Một workload thử nghiệm gửi trace có service/operation và attribute nhận diện riêng vào Jaeger, sau đó kiểm tra trace có thể tìm và mở được.

Quy trình canary:

1. Tạo một trace với service name như `jaeger-canary` và operation ổn định.
2. Gửi span qua cùng OTLP endpoint mà workload thực tế sử dụng.
3. Ghi lại Trace ID và thời điểm gửi.
4. Chờ trong khoảng ingest/indexing delay được chấp nhận.
5. Gọi Query API bằng credential canary để tìm trace theo ID hoặc filter xác định.
6. Xác nhận response có đủ span dự kiến và trace ID khớp.
7. Đo thời gian từ gửi đến khi trace tìm thấy và từ request đến response.
8. Phát cảnh báo nếu trace không xuất hiện trong deadline hoặc API lỗi liên tục.

Canary nên dùng payload nhỏ, dữ liệu giả và không chứa thông tin người dùng. Đặt sampling policy để bảo đảm trace canary không bị loại bỏ; nếu không, một lần không tìm thấy có thể phản ánh sampling thay vì lỗi storage. Nếu có nhiều cluster/tenant, chạy canary riêng cho từng đường ingest và Query quan trọng.

Canary chỉ chứng minh đường đi của trace thử nghiệm tại thời điểm kiểm tra. Nó không đảm bảo mọi service, mọi kích thước trace hoặc mọi tenant đều khỏe. Kết hợp canary với metrics tổng hợp và kiểm tra một số trace có kích thước lớn trong staging.

## 11. Thiết kế dashboard theo bốn góc nhìn

Một dashboard vận hành nên có bốn hàng:

### Hàng 1 — RED của Query

- Request rate theo route.
- Search p50/p95/p99.
- Trace detail p50/p95/p99.
- 4xx, 5xx, timeout và rate-limit ratio.

### Hàng 2 — Trải nghiệm người dùng

- Synthetic trace lookup success.
- Thời gian canary từ ingest đến Search visibility.
- Thời gian mở trace tổng thể nếu có browser/RUM measurement.
- Số span và response bytes của trace canary.

### Hàng 3 — Saturation và dependency

- Query CPU, memory, throttling, restart và replica Ready.
- Storage search/write latency, rejection, queue, disk/heap và shard health.
- Gateway upstream latency, 502/504 và authentication failures.
- Network errors và connection pool saturation.

### Hàng 4 — Ingestion và dữ liệu

- Receiver accepted/refused spans.
- Exporter sent/failed spans và queue utilization.
- Kafka producer/consumer rate và lag nếu có Kafka.
- Trace canary missing/late và thời gian index visibility.

Đặt dashboard theo environment và cluster. Cho phép drill-down từ Query p99 sang route, Query replica, gateway request ID và storage backend. Tránh dashboard chỉ có CPU/RAM; tài nguyên có thể bình thường trong khi trải nghiệm Search đã suy giảm.

## 12. Cảnh báo theo SLO và triệu chứng người dùng

Không nên cảnh báo chỉ vì một request Search chậm. Dùng cửa sổ thời gian và tỷ lệ lỗi đủ lớn để giảm noise, đồng thời có alert nhanh cho outage hoàn toàn.

Các cảnh báo gợi ý:

| Alert | Điều kiện ví dụ | Ý nghĩa |
|---|---|---|
| Query error ratio high | 5xx vượt ngưỡng trong 5–10 phút và có đủ request volume | Query/gateway/storage đang lỗi |
| Search p95 high | p95 vượt SLO liên tục trong 10 phút | Search chậm với phần lớn người dùng |
| Trace detail p99 high | p99 tăng mạnh so với baseline | Một số trace hoặc storage lookup rất chậm |
| Canary missing | Trace canary không tìm thấy trong deadline | Ingestion, indexing hoặc Query path có vấn đề |
| Query replicas unavailable | Không đủ replica Ready | Khả năng phục vụ suy giảm |
| Storage rejection/queue | Rejected request hoặc queue vượt ngưỡng | Backend là nút nghẽn hoặc không khỏe |
| Gateway 502/504 | Upstream errors tăng | Query không sẵn sàng hoặc quá chậm |

Với SLO, có thể dùng error budget burn rate để cảnh báo khi tỷ lệ lỗi hoặc latency violation tiêu thụ ngân sách nhanh. Kết hợp alert nhanh cho sự cố nghiêm trọng với alert chậm hơn cho xu hướng suy giảm. Mọi alert nên có runbook, dashboard link và hướng xác định lớp gây lỗi.

## 13. Tránh cardinality và dữ liệu nhạy cảm trong metric

Không đưa các giá trị sau vào label metric:

- Trace ID hoặc span ID.
- User ID, email, session ID hoặc request ID.
- URL đầy đủ có path parameter động hoặc query string.
- Exception message hoặc SQL statement.
- Attribute tùy ý do client gửi.

Các giá trị này có cardinality cao, có thể làm Prometheus tốn bộ nhớ và có thể chứa dữ liệu nhạy cảm. Dùng route template, status class, service/operation đã chuẩn hóa, instance và environment. Chi tiết từng request nên nằm trong logs/traces với access policy riêng.

Nếu cần phân loại Search query, tạo nhóm hữu hạn như `search_by_service`, `search_by_trace_id` hoặc `dependency_query`; không gắn nguyên query string vào label. Với metric từ OTel Collector, kiểm tra resource attributes và processor transform để tránh biến attribute động thành label không kiểm soát.

## 14. Chẩn đoán các tình huống thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
|---|---|---|
| Request rate bình thường nhưng Search p95 tăng | Storage search chậm, query time range rộng hoặc filter tốn kém | Tách route, kiểm tra storage latency/index và request parameters |
| Query p95 tốt nhưng người dùng nói mở trace chậm | Browser render, payload lớn, asset hoặc gateway auth chậm | Đo navigation, API, response bytes và render time |
| 5xx tăng cùng storage rejection | Backend quá tải hoặc hết tài nguyên | Kiểm tra shard/heap/disk/queue và exporter/query logs |
| Gateway 504 nhưng Query không ghi lỗi | Gateway timeout trước khi Query hoàn tất hoặc log thiếu correlation | Đối chiếu request ID, upstream timing và Query latency |
| Canary ingest thành công nhưng không tìm thấy | Sampling, exporter failure, Kafka lag hoặc indexing delay | Kiểm tra canary policy, accepted/sent metrics, queue và storage |
| Chỉ một Query replica chậm | Node CPU throttling, Pod resource hoặc cấu hình khác nhau | So sánh per-instance metrics và placement |
| Trace detail p99 tăng theo số span | Trace quá lớn, serialize/transfer/render nặng | Kiểm tra span count, response bytes và browser render |
| 401/403 tăng nhưng Query 5xx không đổi | Authentication/authorization ở gateway | Xem gateway metrics và policy logs |
| Metrics endpoint mất dữ liệu | Scrape config, ServiceMonitor selector hoặc network policy | Kiểm tra target health, endpoint và scrape errors |

## 15. Quy trình điều tra khi Jaeger chậm

1. Xác định thao tác bị chậm: Search, mở trace theo ID, dependency hay tải UI.
2. Xác định phạm vi: mọi user, một môi trường, một tenant, một Query replica hay một loại trace.
3. Xem request rate, p95/p99 và error ratio theo route.
4. Kiểm tra gateway authentication, upstream latency, 502/504 và request ID.
5. Kiểm tra Query CPU, memory, throttling, restart, concurrency và replica readiness.
6. Kiểm tra storage latency, rejection, queue, disk/heap, shard/index health.
7. So sánh Search time range/filter với request bình thường; kiểm tra payload và span count nếu mở trace chậm.
8. Kiểm tra ingestion metrics, Kafka lag hoặc exporter queue nếu trace thiếu/mới chưa xuất hiện.
9. Chạy hoặc xem kết quả canary để xác định đường đi OTLP → storage → Query.
10. Ghi lại thay đổi, thời điểm và request/trace ID trước khi điều chỉnh cấu hình.

Không tăng Query replica ngay khi Search chậm nếu storage đã là bottleneck. Không tăng timeout để che lỗi 5xx hoặc backend rejection. Chọn biện pháp theo lớp gây ra triệu chứng: tối ưu query, tăng năng lực storage, điều chỉnh resource, sửa gateway route hoặc khôi phục ingestion.

## 16. Bài thực hành: dashboard RED và trace-open canary

Thực hiện trong môi trường staging:

1. Bật telemetry metrics cho Jaeger v2 và cấu hình Prometheus scrape nội bộ.
2. Xác minh metric endpoint, metric names và labels thực tế bằng `/metrics`.
3. Tạo dashboard traffic theo route, Search/trace detail latency p50/p95/p99 và HTTP error ratio.
4. Thêm Query CPU/memory/restart, gateway upstream latency và storage health.
5. Tạo workload `jaeger-canary` gửi một trace nhỏ qua OTLP định kỳ.
6. Viết check gọi Query API để xác nhận Trace ID canary có thể tìm và đủ span.
7. Ghi thời gian gửi, thời gian tìm thấy và thời gian API response; tính ingest-to-visible latency.
8. Mở deep link canary trên browser và đo thời gian đến khi waterfall usable.
9. Trong staging, tạo tải Search có kiểm soát và quan sát p95/p99, error ratio, CPU và storage latency.
10. Mô phỏng storage chậm hoặc Query replica không Ready theo kịch bản thử nghiệm; xác nhận alert và runbook chỉ ra đúng lớp.
11. Xóa dữ liệu canary theo retention policy nếu cần và kiểm tra dashboard không tạo cardinality cao.

Kết quả đạt yêu cầu khi dashboard phân biệt Query health với service SPM, thể hiện traffic/latency/errors/saturation, canary phát hiện được trace không xuất hiện và người học giải thích được khác biệt giữa API latency và thời gian người dùng mở được waterfall.

## 17. Checklist production

- [ ] Có SLI riêng cho Search, trace detail và trải nghiệm mở trace.
- [ ] Dashboard phân biệt Query metrics với service-level RED/SPM.
- [ ] Có traffic theo route và environment.
- [ ] Có histogram để tính p50/p95/p99, không chỉ average.
- [ ] 4xx, 5xx, 429 và timeout được phân loại riêng.
- [ ] Có Query CPU, memory, throttling, restart và replica readiness.
- [ ] Có storage latency, rejection, queue, disk/heap và index/shard health.
- [ ] Có gateway upstream latency và auth error metrics.
- [ ] Có synthetic canary đi qua OTLP, storage và Query.
- [ ] Đo ingest-to-visible latency và trace-open user experience.
- [ ] Metric labels không chứa Trace ID, user ID, raw URL hoặc dữ liệu nhạy cảm.
- [ ] Metric names/labels đã được xác minh từ endpoint thực tế của release.
- [ ] Alert có SLO threshold, đủ request volume, runbook và dashboard link.
- [ ] Đã thử Search chậm, storage outage, Query replica unavailable và trace lớn trong staging.

Giám sát Jaeger cần phản ánh cả sức khỏe của Query service lẫn khả năng điều tra thực tế. Theo dõi traffic, latency theo percentile, lỗi theo lớp và saturation để phát hiện Query hoặc storage đang suy giảm. Bổ sung trace canary và phép đo thời gian mở waterfall để xác nhận người dùng thực sự tìm thấy trace, thay vì chỉ dựa vào HTTP 200 hoặc metric ingestion. Khi dashboard phân biệt rõ Query RED, service SPM, ingestion và user experience, đội vận hành có thể xác định đúng lớp gây chậm và xử lý trước khi việc điều tra sự cố bị đình trệ.

## Tài liệu tham khảo

- [Jaeger v2 - Monitoring and telemetry](https://www.jaegertracing.io/docs/2.23/operations/monitoring/)
- [Jaeger v2 - Service Performance Monitoring](https://www.jaegertracing.io/docs/2.23/architecture/spm/)
- [OpenTelemetry Collector - Internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)
- [Prometheus - Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus - Alerting](https://prometheus.io/docs/practices/alerting/)
