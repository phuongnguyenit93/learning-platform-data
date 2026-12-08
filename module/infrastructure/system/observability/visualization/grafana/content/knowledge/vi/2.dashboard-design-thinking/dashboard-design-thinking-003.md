# Tổ chức luồng xem từ sức khỏe dịch vụ đến nguyên nhân khả dĩ

Một dashboard Grafana hữu ích khi xảy ra sự cố không chỉ cho biết hệ thống đang có vấn đề. Nó còn phải giúp người trực vận hành đi từ **triệu chứng quan sát được**, qua **phạm vi ảnh hưởng**, đến **những giả thuyết có bằng chứng để kiểm tra**. Luồng xem này thường bắt đầu bằng metrics tổng quan, tiếp tục bằng các biểu đồ chi tiết, logs và traces, rồi kết thúc ở bước đối chiếu với thay đổi hệ thống hoặc phụ thuộc liên quan.

Bài học thuộc chương **Tư duy dashboard** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Trong phạm vi module, Grafana là nơi truy vấn và trực quan hóa dữ liệu từ Prometheus, Loki, Tempo hoặc nguồn tương thích; người học dùng dashboards, Explore, panels, variables, transformations, liên kết giữa các tín hiệu, phân quyền và provisioning để hỗ trợ phân tích sự cố hệ thống.

Sau bài này, bạn có thể:

- Thiết kế một đường đọc dashboard bắt đầu từ sức khỏe dịch vụ và dẫn tới hành động điều tra tiếp theo.
- Chọn tín hiệu, cách phân nhóm, cửa sổ thời gian và loại panel theo câu hỏi vận hành cụ thể.
- Duy trì ngữ cảnh dịch vụ, môi trường và thời gian khi chuyển giữa dashboard, Explore, logs và traces.
- Đưa ra và kiểm chứng nguyên nhân **khả dĩ** bằng nhiều bằng chứng; tránh kết luận quan hệ nhân quả chỉ từ một đồ thị.
- Tự kiểm tra khả năng sử dụng dashboard bằng một kịch bản sự cố thực tế.

## 1. Bắt đầu bằng quyết định mà người xem cần đưa ra

Giả sử hệ thống có dịch vụ `checkout` xử lý thanh toán. Một cảnh báo cho biết tỷ lệ HTTP 5xx đang tăng. Người trực vận hành cần lần lượt trả lời:

1. **Dịch vụ có thực sự suy giảm?** Lỗi tăng tới mức nào, kéo dài bao lâu, có đi cùng tăng độ trễ hoặc giảm lưu lượng không?
2. **Ai và phần nào bị ảnh hưởng?** Chỉ môi trường production, một vùng, một endpoint hay hầu hết request?
3. **Bất thường bắt đầu từ đâu?** Có trùng với triển khai, thay đổi cấu hình, tăng tải hay suy giảm của dịch vụ phụ thuộc không?
4. **Dữ liệu chi tiết nói gì?** Log lỗi có chung thông điệp, trace chậm ở span nào, tài nguyên nào bão hòa?
5. **Giả thuyết nào nên kiểm tra trước?** Nếu nghi dịch vụ phụ thuộc quá chậm, dấu hiệu gì sẽ củng cố hoặc bác bỏ nghi vấn đó?

Nếu dashboard buộc người đọc tự tìm nhiều màn hình không có liên kết, họ mất thời gian tái tạo ngữ cảnh. Nếu trang đầu chứa mọi biểu đồ có thể có, tín hiệu quan trọng lại bị chìm. Vì vậy, hãy tổ chức dashboard theo **câu hỏi và bước ra quyết định**, không theo danh sách tất cả metrics hiện có.

### Từ triệu chứng đến giả thuyết

| Bước | Câu hỏi cần trả lời | Tín hiệu ưu tiên | Hành động tiếp theo |
| --- | --- | --- | --- |
| 1. Nhìn sức khỏe | Có suy giảm chất lượng phục vụ người dùng không? | Availability/error rate, latency, traffic; SLO nếu có | Chọn khoảng thời gian và dịch vụ cần điều tra |
| 2. Khoanh vùng | Suy giảm tập trung ở đâu? | Phân nhóm theo route, region, instance, phiên bản hoặc dependency | Mở dashboard chi tiết đúng phạm vi |
| 3. Tìm dấu vết | Những request bị ảnh hưởng có điểm chung gì? | Log có trường ngữ cảnh, trace chậm/lỗi, sự kiện deploy | Mở Explore hoặc trace tương ứng |
| 4. Kiểm chứng | Quan sát nào ủng hộ hoặc phản bác giả thuyết? | Tương quan theo thời gian, hành vi downstream, saturation, đối chứng | Kiểm tra thêm trước khi xác định nguyên nhân |
| 5. Xác nhận hồi phục | Tác động đã hết và không chuyển sang nơi khác? | Cùng SLI ở trước/sau, theo nhóm ảnh hưởng, cảnh báo | Ghi nhận kết quả và cải thiện dashboard |

Điểm mấu chốt: **nguyên nhân khả dĩ** là một giả thuyết được hỗ trợ bởi bằng chứng. Chẳng hạn, lỗi tăng ngay sau một lần deploy là tín hiệu cần kiểm tra, chưa đủ để kết luận deploy gây lỗi.

## 2. Thiết kế sơ đồ điều hướng trước khi tạo panels

Một cấu trúc hợp lý có ba tầng chính: **tổng quan dịch vụ → khoanh vùng → điều tra chi tiết**. Sau điều tra, người xem quay lại cùng tín hiệu sức khỏe để xác nhận dịch vụ phục hồi.

```mermaid
flowchart TD
    A["Service overview: sức khỏe, SLO, traffic, errors, latency"] --> B{"Sức khỏe có bất thường?"}
    B -->|Không| C["Theo dõi hoặc so sánh với baseline"]
    B -->|Có| D["Service drilldown: route, region, version, dependency"]
    D --> E{"Nhóm nào chịu ảnh hưởng?"}
    E --> F["Metrics chi tiết và sự kiện deploy"]
    E --> G["Explore Loki: logs theo thời gian và nhãn"]
    E --> H["Explore Tempo: traces và spans"]
    F --> I["Đối chiếu chứng cứ, lập giả thuyết"]
    G --> I
    H --> I
    I --> J["Kiểm tra giả thuyết và hành động xử lý"]
    J --> K["Quay lại SLI để xác nhận phục hồi"]
```

Sơ đồ này là **đường đọc**, không bắt buộc mỗi ô tương ứng một dashboard riêng. Với hệ thống nhỏ, một dashboard có các hàng theo thứ tự và data links sang Explore có thể đủ. Với nền tảng nhiều dịch vụ, trang tổng quan và dashboard chi tiết nên tách riêng để tránh tải quá nhiều truy vấn.

### Tầng A: trang sức khỏe dịch vụ

Trang đầu phục vụ người trực vận hành đang muốn trả lời nhanh *có gì bất thường*. Phần đầu trang nên hiển thị:

- Tên dịch vụ, môi trường, vùng và phạm vi thời gian đang chọn.
- Tình trạng SLO/SLI có liên quan đến trải nghiệm người dùng, nếu hệ thống đã định nghĩa SLO.
- **Traffic**: request mỗi giây hoặc lượng công việc xử lý.
- **Errors**: tỷ lệ lỗi và số request lỗi, không chỉ số đếm đơn lẻ.
- **Latency**: p50/p95/p99 nếu phù hợp và có đủ dữ liệu để ước lượng.
- Các mốc sự kiện như deploy, đổi cấu hình hoặc thời điểm alert bắt đầu, nếu nguồn sự kiện sẵn có.

Có thể dùng Stat cho số liệu hiện tại, Time series cho diễn biến, và một bảng nhỏ xếp hạng route/region có ảnh hưởng. Sắp xếp thị giác từ trên xuống: **tình trạng hiện tại → diễn biến theo thời gian → nhóm có vấn đề → đường dẫn đi sâu**.

### Tầng B: trang khoanh vùng

Trang này giải thích *vấn đề nằm ở đâu*. Chọn vài chiều phân tích có ý nghĩa:

| Chiều phân tích | Giúp phát hiện | Cần lưu ý |
| --- | --- | --- |
| `route` / operation | Một API hoặc nghiệp vụ bị ảnh hưởng | Dùng route chuẩn hóa như `/orders/:id`; tránh URL chứa ID riêng |
| `region` / zone | Sự cố giới hạn theo vùng | Đảm bảo cùng quy tắc đặt nhãn giữa các nguồn |
| `version` / deployment | Sự cố chỉ xảy ra ở bản phát hành mới | Version trùng thời gian chưa khẳng định quan hệ nhân quả |
| `instance` / pod | Một nhóm replica hoạt động bất thường | Giữ cardinality và số biểu đồ ở mức có thể đọc |
| Dependency / upstream | Suy giảm đi kèm request tới dịch vụ khác | Cần trace hoặc metric cho giao tiếp giữa dịch vụ |

Đặt một bảng có cột *nhóm, traffic, error rate, p95, mức thay đổi so với baseline* để người xem chọn nhóm cần mở sâu. Đừng chỉ sắp theo phần trăm lỗi: nhóm có 1 request lỗi trên tổng 1 request đạt 100% nhưng có thể ít tác động hơn một nhóm có hàng nghìn request lỗi.

### Tầng C: màn hình điều tra chi tiết

Tầng này phục vụ câu hỏi *tại sao có thể xảy ra*. Người xem cần đi tới đúng log, trace hoặc metric của nhóm đang bất thường. Dùng **Explore** khi cần thay đổi truy vấn linh hoạt, giữ dashboard gọn để tái sử dụng. Tại tầng này, biểu đồ resource saturation, queue length, retry, timeout, downstream latency hoặc lỗi ứng dụng được đưa vào tùy theo kiến trúc dịch vụ.

## 3. Giữ một ngữ cảnh xuyên suốt mọi bước

Ngay cả khi có dashboard tốt, điều tra vẫn đứt đoạn nếu bấm từ lỗi của `checkout/prod` sang log của `checkout/staging`, hoặc trace nằm ngoài khoảng thời gian sự cố.

### Những yếu tố phải được giữ nhất quán

| Ngữ cảnh | Cách dùng trong Grafana | Khi sai sẽ dẫn tới |
| --- | --- | --- |
| Dịch vụ | Variable `service` hoặc giá trị chọn từ panel | Mở nhầm tín hiệu dịch vụ khác |
| Môi trường | Variable `env`, tùy hệ thống có thể là `environment` | So sánh staging với production |
| Thời gian | Time picker, data links giữ khoảng thời gian hiện tại | Không thấy log/trace tương ứng với đỉnh lỗi |
| Phân đoạn | `region`, `route`, `version` khi cần | Mất nhóm đã được khoanh vùng |
| Định danh nguồn | UID data source và dashboard đích | Link hỏng sau thay đổi provisioning |
| Tương quan request | `trace_id`/`span_id` trong log và trace | Không truy ngược được request cụ thể |

Ưu tiên số ít variables có giá trị điều tra. Một tập thông dụng là `env`, `service`, `region`, thêm `route` ở dashboard drilldown. Variables có thể lấy giá trị từ label của Prometheus hoặc truy vấn nguồn dữ liệu; phải kiểm tra tên nhãn và quyền truy cập thực tế.

Nếu cho phép chọn nhiều giá trị hoặc chọn *All*, truy vấn Prometheus nên dùng bộ lọc regex, chẳng hạn:

```promql
{service=~"${service:regex}", env=~"${env:regex}"}
```

Đây là **đoạn selector minh họa**, phải đặt trong một truy vấn metric hoàn chỉnh. Dạng `=~` với định dạng `:regex` giúp Grafana escape các giá trị được chọn. Cần chú ý tùy chọn All, dữ liệu nhiều label và phạm vi truy vấn rộng có thể làm dashboard chậm.

Khi tạo **dashboard links**, **panel links** hoặc **data links**, bật các tùy chọn tương ứng để chuyển tiếp *current time range* và *template variable values*. Với data links từ một chuỗi cụ thể, có thể truyền nhãn của chính chuỗi đó để khoanh vùng chính xác hơn. Hãy bấm thử từng link sau khi lưu: cú pháp URL, nhãn và variable đích phải khớp với dashboard thực.

**Định nghĩa phạm vi thời gian:** người xem nên xác định *thời điểm bắt đầu bất thường*, chọn một cửa sổ có cả đoạn bình thường trước đó và đoạn bất thường sau đó, rồi giữ nguyên trong suốt các bước. Khi tìm log/trace, có thể thu hẹp quanh đỉnh lỗi nhưng vẫn cần giữ khả năng quay về cửa sổ gốc.

## 4. Dùng metrics để tìm đúng nơi cần điều tra

Các ví dụ bên dưới giả định Prometheus có metric **classic histogram** `http_server_requests_seconds`, tạo thành các series `_count` và `_bucket`, với labels `service`, `env`, `status`, `route`. Đây là **bộ tên minh họa**, không phải tên metric bắt buộc của Grafana hoặc OpenTelemetry. Trong dự án thực, hãy kiểm tra metric và label hiện có trước khi áp dụng; với native histogram hoặc tên metric khác, truy vấn phải điều chỉnh.

### Traffic: có bao nhiêu request được phục vụ?

```promql
sum(
  rate(
    http_server_requests_seconds_count{
      service=~"${service:regex}",
      env=~"${env:regex}"
    }[$__rate_interval]
  )
)
```

`rate()` đổi counter thành tốc độ tăng theo giây; `$__rate_interval` là biến khoảng lấy mẫu được Grafana hỗ trợ trong truy vấn Prometheus. So sánh traffic với error rate giúp tránh đọc nhầm: số lỗi tăng có thể do tổng request tăng; tỷ lệ lỗi tăng cho thấy suy giảm khác.

### Error rate: tỷ lệ request trả HTTP 5xx

```promql
sum(
  rate(
    http_server_requests_seconds_count{
      service=~"${service:regex}",
      env=~"${env:regex}",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum(
  rate(
    http_server_requests_seconds_count{
      service=~"${service:regex}",
      env=~"${env:regex}"
    }[$__rate_interval]
  )
)
```

Hiển thị kết quả dạng **Percent (0.0–1.0)** trong panel. Nếu metrics của bạn sử dụng nhãn `code` hoặc `http_response_status_code` thay vì `status`, hãy thay đúng tên. Khi mẫu số bằng 0, không diễn giải kết quả rỗng hoặc không xác định thành 0% lỗi. Với dịch vụ lưu lượng thấp, nên đặt số request cạnh tỷ lệ lỗi.

### Latency: p95 của dịch vụ

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_server_requests_seconds_bucket{
        service=~"${service:regex}",
        env=~"${env:regex}"
      }[$__rate_interval]
    )
  )
)
```

Với histogram chuẩn có đơn vị giây, đặt unit panel là **seconds**. `histogram_quantile()` trên tổng các bucket ước lượng p95 của toàn nhóm; không lấy trung bình p95 của từng pod vì trung bình các percentile thường không tương ứng percentile toàn hệ thống.

### Khoanh vùng: p95 theo route

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(
      http_server_requests_seconds_bucket{
        service=~"${service:regex}",
        env=~"${env:regex}"
      }[$__rate_interval]
    )
  )
)
```

Nếu toàn dịch vụ p95 tăng nhẹ nhưng route `POST /orders` tăng rất mạnh, bước hợp lý tiếp theo là xem lỗi, log và trace của route đó. Không dồn hàng trăm route lên một đồ thị; lọc Top N theo traffic hoặc mức ảnh hưởng, rồi mở dashboard/Explore để xem phần còn lại.

### Cách đặt panels để người xem nhận ra mối liên hệ

| Vị trí | Panel gợi ý | Vai trò trong luồng xem |
| --- | --- | --- |
| Hàng 1 | Stat: availability/SLO, error rate, p95, traffic | Trả lời dịch vụ có khỏe không |
| Hàng 2 | Time series: errors, traffic và latency theo cùng mốc thời gian | Nhìn lúc bắt đầu và hình dạng bất thường |
| Hàng 3 | Table: route/region/version với lỗi, latency, traffic | Chọn nhóm bị ảnh hưởng |
| Hàng 4 | Time series: saturation, queue, downstream, deploy annotations | Định hướng giả thuyết |
| Liên kết | Data link tới logs/traces/Explore | Chuyển từ mẫu hình sang bằng chứng request |

Đặt panel đơn vị rõ ràng, dùng ngưỡng có ý nghĩa với SLO hoặc baseline, và cùng màu với cùng loại tín hiệu. Ngưỡng đỏ không nên chỉ được chọn vì biểu đồ trông nổi bật; người xem cần biết tại sao mức đó đáng báo động.

## 5. Chuyển từ metrics sang logs và traces mà không mất ngữ cảnh

Metrics cho thấy **mẫu hình**, logs cho thấy **sự kiện chi tiết**, traces cho thấy **hành trình của một request qua các spans/dịch vụ**. Một tín hiệu có thể thiếu dữ liệu hoặc bị lấy mẫu; kết luận mạnh hơn khi các tín hiệu độc lập cùng hỗ trợ một giả thuyết.

### 5.1. Từ panel lỗi sang Explore với Loki

Giả sử log JSON của `checkout` được đưa vào Loki với các nhãn `service="checkout"` và `env="prod"`, và trường nội dung `status`. Truy vấn LogQL minh họa:

```logql
{service="checkout", env="prod"} | json | status >= 500
```

Truy vấn này chỉ áp dụng nếu logs thực sự có cấu trúc và nhãn tương ứng. Nếu mã lỗi nằm trong trường khác, log không phải JSON, hoặc label của Loki là `service_name`, cần đổi bộ lọc tương ứng. Không dùng mỗi phép tìm chuỗi `error` làm nguồn sự thật cho HTTP 5xx: nhiều lỗi không chứa đúng từ đó, và một số log `error` không tương đương request thất bại.

Thiết kế data link cho phép người xem:

1. Tại đỉnh lỗi trên biểu đồ, mở Explore với Loki và time range bao quanh đỉnh.
2. Giữ dịch vụ, môi trường và route nếu nhãn/log fields có sẵn.
3. Quan sát thông điệp lỗi lặp lại, mã HTTP, thao tác nghiệp vụ, upstream hoặc ID request.
4. Lấy `trace_id` từ log liên quan để mở trace; nếu không có, ghi nhận hạn chế tương quan.

Tránh đưa dữ liệu nhạy cảm (token, thông tin cá nhân, nội dung thanh toán) vào log hoặc đường dẫn chia sẻ. Labels Loki nên là các thuộc tính có cardinality vừa phải; thường không gắn mỗi `trace_id` thành label index vì số giá trị quá lớn. Trace ID có thể nằm trong nội dung log hoặc structured metadata tùy pipeline.

### 5.2. Từ log sang trace với Tempo

Để nhấp từ log sang trace, ứng dụng cần truyền cùng một định danh xuyên suốt request. Một cấu hình điển hình gồm:

- Ứng dụng/collector đưa `trace_id` và khi cần `span_id` vào bản ghi log.
- Loki data source được cấu hình **derived field/internal link** trích trace ID từ log và trỏ tới Tempo data source; định dạng và regex phải khớp dữ liệu thực.
- Tempo nhận trace từ quá trình instrument ứng dụng, có resource attribute xác định dịch vụ, môi trường và các thuộc tính liên quan.
- Người xem mở trace để xác định span chậm, span lỗi, thời gian chờ, retry và các dependency trong đường đi request.

Nếu tìm kiếm trace theo dịch vụ, một truy vấn **TraceQL** minh họa là:

```traceql
{ resource.service.name = "checkout" && status = error }
```

Truy vấn này tìm trace chứa span thỏa điều kiện; tên resource attribute và trạng thái span phải được instrument đúng. Với nhiều hệ thống, HTTP 5xx không tự động đồng nghĩa span được đánh dấu `error`. Nếu trace ID đã có trong log, mở trực tiếp theo ID thường chính xác hơn tìm kiếm rộng.

Khi đọc waterfall, chú ý **critical path** và phần chờ giữa spans: span nào có thời lượng lớn, parent hay child đang chờ ai, có retry hoặc gọi nối tiếp nào gây kéo dài thời gian không. Một span dài chứng minh thời gian nằm ở phần xử lý đó, nhưng chưa tự chứng minh lý do (CPU, database lock, mạng, queue, upstream) khiến nó dài.

### 5.3. Từ trace quay về metrics và logs

Ở cấu hình hỗ trợ, Tempo data source có thể được liên kết tới logs/metrics phù hợp để xem tín hiệu ở thời điểm của một span. Từ trace của `checkout` gọi `inventory`, ta có thể mở dashboard của `inventory` với cùng khoảng thời gian rồi kiểm tra error rate, latency, queue và saturation.

Grafana cũng có thể hiển thị **exemplars** trên biểu đồ Prometheus để nối một mẫu metric tới trace cụ thể, *nếu* pipeline metrics phát exemplar có trace ID và data sources được cấu hình liên kết. Không nên coi liên kết exemplar luôn tồn tại; việc thu thập, lưu trữ và lấy mẫu tùy hệ thống.

Điểm kiểm tra quan trọng là ánh xạ danh tính giữa các nguồn. Ví dụ, Prometheus dùng `service="checkout"`, Loki dùng `service_name="checkout"`, trong khi Tempo dùng `resource.service.name="checkout"`. Chúng không tự động là cùng một label; cần quy ước ánh xạ rõ ràng trong variables, links và instrumentation.

## 6. Kịch bản mẫu: từ lỗi checkout đến giả thuyết upstream timeout

Giả sử lúc 10:20, người trực nhận cảnh báo: tỷ lệ HTTP 5xx của `checkout` ở `prod` vượt ngưỡng. Dưới đây là một đường điều tra mẫu; số liệu được đặt để minh họa phương pháp, không phải kết quả đo của hệ thống thực.

**Bước 1 — Xác nhận triệu chứng.** Trên Service overview, chọn cửa sổ 10:00–10:45. Error rate tăng từ 0,2% lên 8% sau 10:17. p95 tăng từ 250 ms lên 2,4 s trong cùng thời gian, còn traffic gần như giữ nguyên. Như vậy, sự gia tăng lỗi không thể chỉ giải thích bằng tăng lưu lượng.

**Bước 2 — Khoanh vùng.** Mở bảng theo `route` và `region`. Phần lớn request lỗi thuộc `POST /orders` ở một region, trong khi `GET /health` ổn định. Đây là phạm vi cần mang theo sang bước sau; việc drilldown theo pod chỉ hữu ích nếu số liệu cho thấy ảnh hưởng tập trung ở pod.

**Bước 3 — Kiểm tra sự kiện.** Một annotation cho biết phiên bản `checkout` mới được triển khai khoảng 10:15. Đó là một **nghi vấn thay đổi**, chưa đủ kết luận. Kiểm tra version cũ/mới cùng thời gian, phân bố request và thay đổi cấu hình để đánh giá tiếp.

**Bước 4 — Tìm logs.** Mở Loki Explore từ panel 5xx, giữ khoảng thời gian và bộ lọc dịch vụ. Các log JSON liên quan `POST /orders` chứa nhiều thông báo `inventory request timeout` cùng trace ID. Điều này gợi ý lỗi có thể xuất hiện khi checkout gọi inventory.

**Bước 5 — Đọc traces.** Mở một trace lỗi tương ứng qua internal link. Trong waterfall, span gọi `inventory/reserve` chiếm phần lớn thời gian và kết thúc với timeout. Kiểm tra thêm nhiều trace tương tự để tránh diễn giải một request hiếm thành xu hướng chung; đồng thời đối chiếu metric p95 và timeout của dependency.

**Bước 6 — Kiểm chứng nguyên nhân khả dĩ.** Mở dashboard `inventory` ở cùng vùng và thời gian. Nếu queue và latency của inventory tăng trước các timeout, giả thuyết inventory bị nghẽn được củng cố. Nếu inventory vẫn bình thường nhưng chỉ bản checkout mới lỗi, cần ưu tiên kiểm tra timeout client, cách gọi API hoặc thay đổi cấu hình của checkout. Các phép kiểm tra này phân biệt **nơi thấy lỗi** với **nơi gây lỗi**.

**Bước 7 — Xác nhận sau xử lý.** Sau khi nhóm vận hành thực hiện biện pháp phù hợp, quay lại cùng dashboard, so sánh error rate, p95, traffic và các nhóm chịu ảnh hưởng. Theo dõi đủ lâu để thấy hiệu quả bền vững; kiểm tra thêm dependency và tỷ lệ retry để chắc rằng sự cố không bị che bởi cách xử lý khác.

Một bảng chứng cứ ngắn giúp quá trình thảo luận minh bạch:

| Quan sát | Điều có thể suy ra | Điều chưa thể kết luận |
| --- | --- | --- |
| HTTP 5xx và p95 cùng tăng | Chất lượng phục vụ đang suy giảm | Dịch vụ nào gây ra suy giảm |
| Lỗi tập trung ở `POST /orders` | Phạm vi liên quan tới đường xử lý đặt hàng | Mọi request route đó đều lỗi |
| Log xuất hiện `inventory request timeout` | Có request thất bại khi gọi inventory | Inventory là nguyên nhân gốc |
| Trace dành nhiều thời gian ở span inventory | Độ trễ nằm tại hoặc quanh lời gọi này | Lý do chính xác của sự chậm trễ |
| Queue inventory tăng trước timeout | Có bằng chứng ủng hộ nghẽn ở inventory | Không còn nguyên nhân đồng thời khác |
| Lỗi bắt đầu sau deploy | Thay đổi cần được kiểm tra | Deploy chắc chắn gây sự cố |

Trong báo cáo sự cố, có thể ghi: *“Khả năng cao checkout bị timeout khi gọi inventory; log và traces cho thấy lỗi tập trung ở đường gọi này, đồng thời queue của inventory tăng trước đó. Cần xác nhận nguyên nhân làm queue tăng.”* Cách diễn đạt này tách sự kiện đã quan sát khỏi nhận định cần kiểm chứng.

## 7. Chọn panel và phép biến đổi theo câu hỏi

Không có một loại panel giải quyết mọi câu hỏi. Việc chọn loại hiển thị nên xuất phát từ cách người dùng sẽ đọc nó:

| Câu hỏi | Loại panel / thao tác | Vì sao phù hợp |
| --- | --- | --- |
| Tình trạng hiện tại có vượt ngưỡng? | Stat, Gauge khi có miền giá trị có ý nghĩa | Đọc nhanh giá trị và ngưỡng |
| Sự cố bắt đầu lúc nào? | Time series, annotation | Nhìn xu hướng, tương quan thời gian |
| Nhóm nào chịu ảnh hưởng nhiều nhất? | Table với sắp xếp, link theo hàng | So sánh cả tỷ lệ lỗi và traffic |
| Phân bố latency có thay đổi? | Histogram/heatmap nếu buckets phù hợp | Nhìn phân bố thay vì một số trung bình |
| Request lỗi đi qua dịch vụ nào? | Traces/waterfall trong Tempo | Quan sát quan hệ spans và dependency |
| Log có cùng mẫu lỗi? | Logs trong Explore | Dò chi tiết và kiểm tra trường dữ liệu |

Grafana **transformations** như *Join by field*, *Organize fields*, *Filter data by values* hoặc *Reduce* hữu ích khi chuẩn bị bảng nhóm. Ví dụ, một bảng muốn đặt cạnh nhau tổng request, request lỗi và error rate theo `route` có thể cần sắp xếp và kết hợp các truy vấn theo nhãn chung.

Tuy nhiên, khi tính toán SLI quan trọng, ưu tiên công thức rõ nghĩa ở nguồn truy vấn. Một phép join với nhãn không khớp có thể làm mất dòng hoặc tạo giá trị sai, và transformation trong Grafana không tự biến các timestamp/thời lượng khác nhau thành dữ liệu so sánh được. Kiểm tra kỹ kết quả trên vài route đã biết trước khi dùng bảng để quyết định điều tra.

Đặc biệt chú ý:

- **Không che denominator:** 100% lỗi của 2 request và 10% lỗi của 100.000 request có mức ảnh hưởng khác nhau.
- **Không lạm dụng trung bình:** trung bình latency có thể che tail latency; percentile trên các nhóm cần tổng hợp bằng bucket đúng cách.
- **Không pha trộn thời gian:** hai panel khác step, resolution hay lookback có thể trông lệch nhau; timestamp từ các hệ thống cũng có thể có độ trễ ingest.
- **Không làm phình cardinality:** route theo URL động, user ID, request ID hoặc trace ID trong metric labels làm query tốn kém; chọn nhãn ổn định, có số lượng hữu hạn.
- **Không diễn giải “No data” thành khỏe:** nguồn mất dữ liệu, instrumentation sai hay dịch vụ không có traffic đều có thể tạo khoảng trống.

## 8. Tổ chức liên kết, quyền truy cập và provisioning

Một đường xem tốt chỉ vận hành được lâu dài nếu đường dẫn và cấu hình có thể duy trì qua thay đổi môi trường.

**Liên kết:** Đặt panel link cho bước điều tra tiếp theo ngay cạnh dữ liệu gây nghi vấn, với tên hành động cụ thể như *“Xem lỗi theo route”*, *“Mở logs quanh đỉnh lỗi”* hoặc *“Mở trace này”*. Giữ lựa chọn service/env/region và time range. Bảo đảm mỗi link mở đúng dashboard UID, variable name và data source. Với dữ liệu theo từng series, data link có thể lấy nhãn của điểm đang chọn thay vì chuyển toàn bộ dịch vụ.

**Explore và data sources:** Prometheus dùng cho metrics, Loki cho logs, Tempo cho traces theo cấu hình thực tế của hệ thống. Cấu hình Loki derived fields, Tempo trace-to-logs/trace-to-metrics hoặc exemplars khi cần liên kết hai chiều. Kiểm tra đồng bộ tên dịch vụ, trace propagation và quyền xem của người trực; chỉ cấu hình giao diện mà thiếu trace ID trong dữ liệu sẽ không tạo ra tương quan.

**Permissions:** Tổ chức dashboard theo folder/team, cấp quyền xem và sửa theo vai trò vận hành. Người có link cần được phép đọc dashboard và truy vấn data source tương ứng; kiểm soát truy cập dữ liệu giữa các nhóm/tenant ở chính nguồn dữ liệu và cơ chế phân quyền được hệ thống hỗ trợ. Chi tiết quyền data source hoặc RBAC có thể khác theo phiên bản và edition Grafana.

**Provisioning:** Với dashboard dùng chung, cân nhắc lưu JSON dashboard, cấu hình data source và UID ổn định dưới quản lý phiên bản, áp dụng qua provisioning hoặc quy trình phát hành phù hợp. Khi thay UID hoặc biến truy vấn, cần kiểm tra link sau khi triển khai. Việc provisioning có thể ghi đè thay đổi trực tiếp trên UI tùy cách quản lý: nhóm nên thống nhất nơi chỉnh sửa chính và quy trình review.

**Hiệu năng:** Trang tổng quan nên tải nhanh trong khoảng thời gian trực vận hành thường dùng. Giới hạn số panel nặng, độ rộng time range mặc định, số series, Top N và truy vấn logs/traces; điều tra chuyên sâu chuyển sang Explore. Giá trị hiệu năng cần đo trên chính data source và khối lượng dữ liệu thực tế, không chọn một giới hạn chung cho mọi hệ thống.

## 9. Các kiểu thiết kế dễ dẫn người xem đi sai

**Dashboard chỉ toàn CPU/RAM:** tài nguyên hữu ích khi điều tra, nhưng CPU thấp không nói rằng request thành công. Đặt SLI mà người dùng cảm nhận lên trước, rồi mới sang dấu hiệu tài nguyên để giải thích.

**Trang đầu có hàng chục đồ thị nhỏ:** người xem phải tự kết nối các biểu đồ và khó biết bắt đầu từ đâu. Gom theo câu hỏi, ưu tiên 4–6 tín hiệu cốt lõi rồi cung cấp lối drilldown.

**Mở Explore với truy vấn rỗng:** người trực phải tái nhập service, env, route và time range. Cấu hình data link mang theo thông tin có sẵn và kiểm tra trên một điểm dữ liệu thật.

**Nhầm tương quan thành nguyên nhân:** biểu đồ latency tăng cùng CPU không có nghĩa CPU là nguyên nhân. Kiểm tra thứ tự thời gian, nhóm đối chứng, dữ liệu chi tiết và các giải thích khác.

**Dùng logs/traces như bằng chứng đầy đủ cho mọi request:** logs có thể bị lọc hoặc đến muộn, traces có thể bị sampling. So sánh với metrics tổng quan và ghi rõ giới hạn quan sát.

**Không có đường quay lại:** sau khi xử lý, người trực khó xác nhận hết tác động nếu trang điều tra chỉ có traces. Gắn link về SLI ban đầu và lưu được ngữ cảnh thời gian/phạm vi.

## 10. Bài thực hành thiết kế và tiêu chí tự kiểm tra

Chọn một dịch vụ web bất kỳ mà môi trường học có thể truy vấn qua Grafana. Nếu chưa có dữ liệu thực, phác thảo bố cục và dùng dữ liệu giả định để kiểm tra đường đọc, đồng thời ghi rõ đó là ví dụ.

**Yêu cầu thiết kế:**

1. Tạo một trang tổng quan chứa traffic, error rate, latency và một chỉ báo sức khỏe/SLO phù hợp. Mỗi panel có đơn vị, mục đích và mô tả ngắn.
2. Tạo ít nhất một cách khoanh vùng (ví dụ theo route và region) với dữ liệu lỗi **và** traffic để đánh giá mức ảnh hưởng.
3. Tạo đường dẫn từ dấu hiệu bất thường sang bảng chi tiết hoặc Explore; giữ service, env và time range.
4. Nếu có Loki/Tempo, nối từ log sang trace bằng trace ID; nếu chưa có, mô tả phần instrumentation và cấu hình còn thiếu.
5. Thử một tình huống lỗi giả định, viết hai giả thuyết cạnh tranh và ghi rõ mỗi giả thuyết cần bằng chứng nào để xác nhận hoặc bác bỏ.
6. Di chuyển về trang đầu để kiểm tra tình trạng phục hồi và ghi nhận các panel/link khiến người điều tra gặp khó khăn.

**Tiêu chí đạt:** một người khác, không tham gia xây dashboard, có thể mở trang đầu và trong vài thao tác xác định *dịch vụ nào suy giảm, xảy ra từ lúc nào, ảnh hưởng nhóm nào, cần mở tín hiệu chi tiết nào tiếp theo và bằng chứng đang ủng hộ giả thuyết nào*. Liên kết phải hoạt động đúng ngữ cảnh; các trường hợp thiếu dữ liệu phải được nhận ra thay vì âm thầm diễn giải là bình thường.

### Ghi nhớ

Luồng xem từ sức khỏe dịch vụ đến nguyên nhân khả dĩ là một **chuỗi câu hỏi có bằng chứng và hành động tiếp theo**: metrics xác nhận và khoanh vùng triệu chứng; logs và traces giúp nhận diện đường thực thi liên quan; sự kiện thay đổi và metrics của dependency giúp kiểm chứng giả thuyết; cuối cùng, cùng SLI ban đầu cho biết sự cố đã thực sự hồi phục hay chưa. Giá trị lớn nhất của dashboard nằm ở việc người xem biết **đọc gì tiếp theo và vì sao**, ngay cả khi chưa thể kết luận nguyên nhân gốc.
