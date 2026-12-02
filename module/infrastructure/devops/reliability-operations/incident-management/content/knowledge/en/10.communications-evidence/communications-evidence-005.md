# Lưu truy vấn, biểu đồ, log và dấu vết liên quan đến triệu chứng

Khi một dịch vụ sản xuất xuất hiện lỗi, đội ứng phó có thể nhìn thấy hàng chục biểu đồ, hàng nghìn dòng log và các distributed trace khác nhau. Câu “HTTP 5xx tăng” chưa đủ để người nhận ca tiếp tục điều tra: tăng ở dịch vụ, route, vùng, phiên bản nào; trong cửa sổ thời gian nào; metric đo theo công thức nào; truy vấn và kết quả có còn mở lại được không? Một ảnh chụp mất trục hoặc liên kết dashboard để mặc định “Last 1 hour” có thể trở thành vô dụng vài giờ sau, dù lúc gửi nó trông rất thuyết phục.

Bài thuộc chương **Thông tin và bằng chứng** của mô-đun **DEVOPS_INCIDENT_MANAGEMENT**. Mô-đun hướng tới năng lực phát hiện, phân cấp ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu và xác nhận khôi phục; kết hợp truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Lưu lại **truy vấn, biểu đồ, log và trace có thể tái kiểm chứng** là cách nối quyết định trong sự cố với dữ kiện quan sát được, giúp người nhận ca tin tưởng thông tin và người hậu kiểm có thể tái dựng diễn biến.

> **Nguyên tắc:** Một mục bằng chứng tốt luôn có **nguồn gốc + truy vấn/bộ lọc + cửa sổ thời gian UTC cố định + phương pháp đo/đơn vị + thời điểm thu thập + giới hạn diễn giải + quyền truy cập**. Bằng chứng giúp kiểm tra phát biểu; một tương quan hoặc một trace lỗi đơn lẻ chưa tự chứng minh nguyên nhân gốc.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt dữ liệu gốc, truy vấn tái lập, kết quả tổng hợp, ảnh chụp biểu đồ, trích đoạn log và distributed trace.
2. Tạo **evidence manifest** dùng mã bằng chứng nhất quán, mô tả triệu chứng, thời điểm, nguồn, phương pháp đo và người phụ trách.
3. Ghi chính xác một truy vấn metric với time range, label/filter, aggregation, step, numerator/denominator và baseline.
4. Lưu biểu đồ có trục, đơn vị, legend, timezone và chú thích thay đổi hệ thống để tránh diễn giải sai.
5. Chọn log và trace đại diện, giữ correlation ID và sampling policy nhưng không làm lộ dữ liệu nhạy cảm.
6. Đối chiếu metric–log–trace–deployment–synthetic để kiểm chứng triệu chứng và hiệu quả giảm thiểu.
7. Bảo toàn bằng chứng khi nguồn thay đổi hoặc hết retention, đồng thời bàn giao được cho ca trực và postmortem không đổ lỗi.

## 2. “Lưu bằng chứng” thực chất là lưu những gì?

Trong sự cố, bằng chứng là thông tin có nguồn cụ thể giúp kiểm tra một nhận định như “checkout đang trả lỗi”, “rollback đã hoàn tất”, “một request timeout tại dependency” hay “luồng thanh toán đã phục hồi”. Bằng chứng quan sát không nhất thiết đồng nghĩa nguyên nhân đã được xác nhận.

| Nguồn | Trả lời câu hỏi chính | Thông tin cần lưu |
| --- | --- | --- |
| **Metric/query** | Lỗi, latency, throughput, saturation thay đổi thế nào? | Metric, công thức, labels, cửa sổ UTC, step/aggregation, đơn vị và mẫu số |
| **Dashboard/chart** | Xu hướng trước/trong/sau sự cố ra sao? | Panel link, query, khoảng hiển thị, trục, legend, timezone, snapshot |
| **Log** | Request/job nào báo lỗi gì, ở đâu? | Truy vấn, event time, error type, service/version, correlation ID, sample/limit |
| **Distributed trace** | Request đi qua thành phần nào, span nào lỗi/chậm? | Trace ID, span, start/duration, service, attributes liên quan, sampling |
| **Alert** | Điều kiện cảnh báo kích hoạt và được giao khi nào? | Rule/alert ID, trigger window, triggered/sent/acknowledged timestamps |
| **Deployment/change** | Bản nào được triển khai, cấu hình nào thay đổi? | Change ID, version, rollout scope, started/completed at và audit link |
| **Synthetic/business check** | Người dùng có hoàn tất hành trình chính không? | Test run ID, vùng, assertions, kết quả, thời điểm và mẫu giao dịch |
| **Customer report** | Người dùng gặp triệu chứng gì? | Ticket ID, người xác nhận, phạm vi/thời gian; link có phân quyền |
| **Decision/action** | Ai quyết định và thực hiện thao tác nào? | Decision/action ID, owner, thời điểm, kết quả trước/sau |

Ví dụ, một dashboard 5xx có thể xác nhận lỗi HTTP tăng ở một route; một trace xác nhận một request cụ thể timeout ở bước gọi thanh toán. Không nên suy “mọi lỗi đều do provider” chỉ từ trace đó. Cũng không nên suy “19% người dùng thất bại” từ metric “19% request trả 5xx”, vì một người có thể gửi nhiều request hoặc bị retry.

### 2.1. Bốn lớp cần quản lý riêng

1. **Nguồn gốc (*source of record*):** metric trong monitoring backend, log trong log store, trace trong tracing backend, job trong deploy system. Đây là dữ liệu có phương thức truy cập và retention riêng.
2. **Truy vấn tái lập:** cú pháp hoặc URL chứa bộ lọc, giá trị các biến panel, cửa sổ thời gian tuyệt đối, đơn vị, bước lấy mẫu.
3. **Snapshot/export được phép lưu:** ảnh hoặc tập kết quả đã ghi rõ thời gian tạo, phạm vi và cách xử lý dữ liệu nhạy cảm; hữu ích khi nguồn hết TTL hoặc dashboard được chỉnh sửa.
4. **Evidence manifest tại tài liệu sự cố:** chỉ mục có mã `E01`, `E02`… dẫn đến nguồn và snapshot, gắn với timeline, decision log và action tracker.

Tài liệu sự cố trung tâm đóng vai trò **chỉ mục điều phối**, không thay thế hệ thống lưu log/trace. Nếu bằng chứng nhạy cảm, giữ bản gốc ở kho đúng quyền và chỉ lưu tham chiếu an toàn trong tài liệu.

### 2.2. Ba thời điểm dễ bị nhầm

- **Event time:** lúc request lỗi, alert condition xảy ra hoặc deployment hoàn tất.
- **Captured at:** lúc kỹ sư thực sự chạy truy vấn, xem trace hoặc chụp ảnh.
- **Recorded at:** lúc Scribe thêm bằng chứng vào incident document.

Log của một request phát sinh 14:04 UTC có thể được tìm thấy lúc 14:12 và được ghi vào tài liệu lúc 14:14. Cả ba mốc đều hợp lệ. Đừng ghi “14:12 request bắt đầu lỗi” chỉ vì lúc đó mới thấy log. Dùng ngày giờ với offset, ưu tiên ISO 8601 UTC như `2026-10-14T14:04:13Z`.

## 3. Vì sao chỉ giữ URL hoặc screenshot là chưa đủ?

Giả sử On-call SRE gửi “checkout lỗi 20%” kèm URL dashboard đang mặc định `Last 1 hour`. Sau ba giờ, người nhận ca mở link và thấy một đoạn thời gian hoàn toàn khác, vì biểu đồ chỉ luôn hiển thị một giờ gần nhất. Một số dashboard còn lấy region từ session người xem, thay đổi múi giờ theo trình duyệt hoặc thay đổi query khi phiên bản panel được cập nhật.

Những rủi ro khác:

- Query có biến như `$service`, `$region` nhưng không giữ giá trị đã dùng lúc chụp.
- Khung giờ bị chuyển từ UTC sang local time; sự cố qua nửa đêm hoặc DST bị đọc sai.
- Dashboard tự giảm độ phân giải khi xem thời gian dài, khiến spike ngắn bị biến mất.
- Retention xóa log/trace hoặc bucket metric chi tiết trước postmortem.
- Panel thay đổi nguồn dữ liệu, công thức hoặc aggregation sau sự cố.
- Signed URL/token hết hạn; link có quyền của người gửi nhưng ca sau không mở được.
- Ảnh bị cắt mất trục Y, đơn vị, legend, timestamp hoặc bộ lọc.

Bản ghi tốt hơn:

> **E04 — Tỷ lệ HTTP 5xx checkout vùng Singapore:** cửa sổ `2026-10-14T14:08:00Z` đến `2026-10-14T14:13:00Z`; scope `env=prod, service=checkout-api, region=sg, route=/checkout`; truy vấn Q01 tính 5xx/total request bằng counter increase trong 5 phút; số liệu minh họa khoảng 19% trên 25.000 request. Captured lúc `14:13:30Z`. Giữ query đầy đủ, permalink thời gian tuyệt đối, snapshot S01 có trục và legend. Chưa biết tỷ lệ người dùng riêng biệt thất bại và chưa biết nguyên nhân gốc.

Mốc và số liệu trong ví dụ là **giả định phục vụ học**, không phải dữ liệu sản xuất.

## 4. Thiết kế Evidence ID và manifest có thể kiểm tra

Một mục bằng chứng nên có các trường sau:

| Trường | Nội dung ghi | Ví dụ |
| --- | --- | --- |
| `incident_id`, `evidence_id` | Định danh duy nhất, ổn định | `INC-20261014-031 / E04` |
| `type` | Metric, chart, log, trace, alert, deploy, synthetic… | `METRIC_QUERY` |
| `question` | Câu hỏi cần được kiểm tra | “Checkout 5xx vùng sg tăng bao nhiêu?” |
| `finding` | Điều nguồn thực sự hiển thị | “5xx khoảng 19% request trong 5 phút” |
| `scope` | Env, service, route, region, version, tenant nếu phù hợp | `prod/checkout-api/sg//checkout` |
| `event_window_utc` | Khoảng thời gian sự kiện | 14:08–14:13 UTC ngày 14/10/2026 |
| `captured_at_utc` | Lúc chạy truy vấn/chụp | `2026-10-14T14:13:30Z` |
| `recorded_at_utc` | Lúc nhập manifest | `2026-10-14T14:14:15Z` |
| `source_ref` | Nguồn dữ liệu, link/query ID | Dashboard với range cố định + Q01 |
| `query_and_filters` | Cú pháp nguyên vẹn, biến panel đã resolve | PromQL, labels và time range |
| `measurement` | Unit, aggregation, sample, denominator, step | %, 4.750/25.000 request, 5 phút |
| `confidence_limits` | Độ tin cậy và giới hạn | “Metric xác nhận trong scope; không đo unique users” |
| `owner` | Người lưu/xác minh | On-call SRE |
| `storage_and_access` | Nơi lưu, quyền, retention | Observability backend, snapshot nội bộ |
| `related_ids` | Tham chiếu timeline, hypothesis, decision/action | `T07, H01, D02, A03` |

Một số hệ thống cung cấp trường `source_recorded_at` hoặc `ingested_at`. Nếu dữ liệu có độ trễ, giữ thêm hai mốc này để tránh xếp sai thứ tự. Thời điểm “event time” từ metric bucket chỉ có độ phân giải theo cửa sổ, không thể coi chính xác tới mili giây.

### 4.1. Khi không có dữ liệu chính xác

Một báo cáo từ Support có thể được ghi:

> “E07 — Support báo có người dùng checkout thất bại trong khoảng 14:05–14:12 UTC. Phạm vi và thời điểm chính xác chưa được đối chiếu transaction logs. Trạng thái: `REPORTED`; owner Payments SME; ticket T-114 nằm trong hệ thống có phân quyền, hẹn cập nhật lúc 14:30 UTC.”

Giữ `REPORTED` khác `CONFIRMED_BY_TELEMETRY`. Khi đối chiếu xong, lưu dòng cập nhật/đính chính và căn cứ; không tự điền con số hay thời điểm do người trực nhớ lại.

## 5. Quy trình thu thập từ triệu chứng tới hậu kiểm

~~~mermaid
flowchart TD
    A["Phát hiện triệu chứng, mở Incident ID"] --> B["Xác định service, scope, cửa sổ UTC"]
    B --> C["Lưu query và nguồn metric, log, trace, alert, deploy"]
    C --> D["Gắn Evidence ID, captured_at, owner, quyền"]
    D --> E["Điều tra và chọn biện pháp giảm thiểu"]
    E --> F["Đo trước, trong, sau bằng cùng cách đo"]
    F --> G["Đối chiếu telemetry và trải nghiệm người dùng"]
    G --> H{"Đủ căn cứ xác nhận phục hồi?"}
    H -- "Chưa" --> I["Ghi điều chưa biết, thu thêm bằng chứng"]
    I --> F
    H -- "Có" --> J["IC xác nhận trạng thái, truyền thông và bàn giao"]
    J --> K["Bảo toàn gói bằng chứng cho postmortem"]
~~~

### 5.1. Ngay khi sự cố được khai báo

Scribe và các owner cần ghi **scope** và **thời gian UTC** đang điều tra. Nên lưu baseline trước sự cố, hiện trạng trong sự cố, rule alert, thay đổi deployment gần đây, các log lỗi điển hình và một số trace tương quan; đồng thời ghi nguồn nào **chưa có**.

Khi lỗi đang ảnh hưởng nghiêm trọng, việc cứu hệ thống không phải dừng lại để chụp toàn bộ log. IC có thể phân công Scribe/SME thu thập song song hoặc bổ sung hồi cứu có mốc rõ ràng. Tránh để thao tác giảm thiểu làm mất những dấu vết vốn dễ biến mất trước khi có ai lưu.

### 5.2. Trước và sau quyết định giảm thiểu

Với rollback, failover, chuyển traffic hoặc thay rate limit:

1. Ghi quyết định, người chốt, action owner, `started_at` và `completed_at` tách biệt.
2. Giữ **cùng query, bộ lọc, aggregation và đơn vị** trước/sau; nếu scope thay đổi thì nêu rõ.
3. Đo SLI, độ trễ, throughput/số request, synthetic và hàng đợi tồn đọng.
4. Theo dõi đủ cửa sổ ổn định theo SLO/runbook; không coi job hoàn tất là dịch vụ đã khôi phục.
5. Ghi phiên bản query nếu buộc phải sửa công thức; không bí mật thay cả hai phía so sánh.
6. Dẫn Evidence ID tới decision/action để người nhận ca hiểu vì sao đội đổi hướng.

Nếu hành động không giúp giảm lỗi, ghi lại cả bằng chứng **không ủng hộ** giả thuyết ban đầu. Không xóa nó để câu chuyện “đúng” hơn.

### 5.3. Khi kết thúc hoặc bàn giao

Kiểm tra link còn mở được với quyền của người nhận, nêu nguồn sắp hết retention, lưu bản snapshot/export **được phép** vào kho phù hợp, và cập nhật owner cho các việc còn mở. Ghi rõ bằng chứng đã mất hoặc chưa thể xác nhận, không dùng trí nhớ để thay dữ liệu gốc. Postmortem sẽ dựa trên manifest cùng timeline, decision log và thông tin nhận biết tại từng thời điểm.

## 6. Lưu truy vấn metric sao cho thực sự tái lập

### 6.1. Ví dụ PromQL: tỷ lệ 5xx của checkout

Giả sử ứng dụng xuất counter `http_requests_total` có labels `service`, `env`, `region`, `route`, `status`. Truy vấn mẫu tính phần trăm phản hồi 5xx trên tất cả phản hồi của route checkout trong cửa sổ 5 phút:

~~~promql
100 *
sum(
  increase(
    http_requests_total{
      service="checkout-api",
      env="prod",
      region="sg",
      route="/checkout",
      status=~"5.."
    }[5m]
  )
)
/
sum(
  increase(
    http_requests_total{
      service="checkout-api",
      env="prod",
      region="sg",
      route="/checkout"
    }[5m]
  )
)
~~~

Đối với Q01, ghi thời điểm đánh giá `2026-10-14T14:13:00Z`; query nhìn cửa sổ 14:08–14:13 UTC. Trong dữ liệu giả định, khoảng **4.750 phản hồi lỗi / 25.000 request = 19%**. Truy vấn PromQL thực tế có thể trả ước lượng khác đôi chút tùy scrape interval, counter reset và các mẫu sẵn có; đừng làm tròn số rồi nói đó là dữ liệu chính xác tuyệt đối.

Phải lưu các chú thích:

- Metric/labels chỉ là ví dụ; tên thực tế tùy instrumentation.
- Tỷ lệ **HTTP request** không phải tỷ lệ **người dùng hoặc giao dịch thanh toán** thất bại.
- Retry có thể làm một giao dịch tạo nhiều request.
- Nếu denominator bằng 0 hoặc metric thiếu dữ liệu, tỷ lệ không xác định; không tự ép thành “0% lỗi”.
- Nếu status labels ghi `5xx` theo dạng khác, phải sửa expression cho đúng.
- Time range của dashboard và evaluation timestamp có thể khác: cùng query `[5m]` chạy ở thời điểm khác sẽ trả cửa sổ khác.

### 6.2. Ví dụ đo độ trễ p95

Với **classic histogram** có bucket tính bằng giây:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout-api",
        env="prod",
        region="sg",
        route="/checkout"
      }[5m]
    )
  )
)
~~~

Kết quả có đơn vị **giây**. Ghi rõ đây là p95 ước tính từ histogram buckets, không phải thời gian mọi request đều trải qua; nếu hệ thống dùng native histogram hoặc tên metric khác, cú pháp sẽ thay đổi. Giữ cùng scope và khoảng thời gian khi so sánh trước/sau rollback.

### 6.3. Baseline, trong sự cố, sau giảm thiểu

| Cửa sổ ví dụ UTC | Mục đích | Cần so sánh thêm |
| --- | --- | --- |
| 13:45–13:55 | Mức bình thường trước khi lỗi tăng | Request count, traffic pattern, route/region |
| 14:08–14:13 | Mức lỗi ngay trước quyết định | 5xx numerator/denominator, p95, business success |
| 14:24–14:34 | Mức lỗi và độ ổn định sau giảm thiểu | Cùng query, synthetic, queue/backlog |

Khi failover chuyển lưu lượng từ vùng sg sang jp, việc 5xx ở sg giảm có thể chỉ nghĩa lưu lượng đã rời sg. Phải kiểm tra **vùng đích, tổng request, tỷ lệ giao dịch thành công** và rủi ro mới. Tỷ lệ lỗi nhỏ trên mẫu vài request có độ tin cậy thực dụng khác tỷ lệ lỗi nhỏ trên hàng chục nghìn request.

### 6.4. Lưu query và link song song

- **Permalink có absolute time range:** tiện mở nhanh nếu hệ thống còn dữ liệu và link không chứa token nhạy cảm.
- **Cú pháp truy vấn được lưu:** giúp tái dựng khi panel hoặc datasource được sửa; ghi time range, datasource, label filters, step/interval, aggregation và các biến đã resolve.
- **Snapshot có chú thích:** giữ kết quả hiển thị ở một thời điểm, hỗ trợ postmortem khi retention đã xóa dữ liệu chi tiết.

Một link động “Last 1 hour” đơn lẻ không đủ; một screenshot mất trục cũng không đủ. Nên lưu cả query lẫn snapshot khi dữ liệu quan trọng và chính sách cho phép.

## 7. Biểu đồ: chụp đúng ngữ cảnh, tránh đánh lừa thị giác

Ảnh biểu đồ cần cho người khác biết nó đo gì mà không phải hỏi người chụp:

| Thành phần | Phải thể hiện |
| --- | --- |
| Tiêu đề | Metric và phạm vi: “HTTP 5xx / total request, checkout, prod, sg” |
| Trục thời gian | Ngày, từ/đến tuyệt đối, múi giờ UTC hoặc offset rõ ràng |
| Trục giá trị | %, requests/s, ms, seconds, items… và thang Y |
| Legend | Service, route, region, version, nhóm traffic |
| Bộ lọc | Datasource, biến panel, aggregation, query version |
| Độ phân giải | Step, bucket, smoothing/downsampling |
| Mốc sự kiện | Deploy, rollback, failover có nguồn và timestamp |
| Metadata | Captured_at, người chụp, link nguồn và snapshot ID |

Các lỗi dễ gặp:

- Trục Y bắt đầu 18% thay vì 0%, khiến biến động 18–21% nhìn như gấp đôi.
- Biểu đồ tổng hợp che sự cố ở một route hoặc một vùng nhỏ.
- Downsampling làm mất spike dưới một phút.
- Chỉ số về 0 vì traffic giảm gần bằng 0, nhưng lại được kết luận “hệ thống khỏe”.
- Annotation “rollback 14:18” được hiểu thành bằng chứng rollback **gây** hồi phục.
- Cùng màu line nhưng dashboard tự đổi legend hoặc biến region theo session.

Một biểu đồ tốt nên kèm **số request, tỷ lệ lỗi và latency**, phân đoạn theo phạm vi cần thiết. Nếu có nghi ngờ dữ liệu bị thiếu, ghi **NO DATA/đang xác minh** thay vì vẽ nối hoặc thay bằng số 0 mà không giải thích.

## 8. Lưu log: truy vấn, phân bố lỗi và ví dụ đại diện

Log cho biết error code, exception, retry, instance, phiên bản, correlation ID. Nhưng log dễ rất lớn và có thể chứa token, cookie, request body, email, số điện thoại, dữ liệu tài chính hoặc thông tin khách hàng. Do vậy, cần **truy vấn có thể tái lập** và kho có quyền phù hợp, không dán nguyên khối log lên tài liệu chia sẻ rộng.

### 8.1. Mẫu truy vấn log có phạm vi

Một cú pháp SQL minh họa (cần chỉnh cho đúng backend thực tế):

~~~sql
SELECT
  event_time_utc,
  service,
  region,
  route,
  status_code,
  error_type,
  trace_id
FROM application_logs
WHERE event_time_utc >= TIMESTAMP '2026-10-14 14:04:00+00:00'
  AND event_time_utc <  TIMESTAMP '2026-10-14 14:25:00+00:00'
  AND service = 'checkout-api'
  AND region = 'sg'
  AND route = '/checkout'
  AND status_code >= 500
ORDER BY event_time_utc ASC
LIMIT 200;
~~~

Khi lưu mục log, ghi nguồn/table/index, timestamp được lọc là **event time** hay **ingestion time**, timezone, scope, error type, cách sort, giới hạn trả về, tổng số match và sampling. `LIMIT 200` chỉ lấy 200 bản ghi đầu theo thứ tự, không phải mẫu ngẫu nhiên đại diện cho mọi lỗi. Nếu phải lấy một mẫu, ghi cách chọn và lý do.

### 8.2. Chọn log giúp trả lời một câu hỏi

Thay vì lưu hàng chục nghìn dòng, hãy:

1. Xem phân bố lỗi theo `error_type`, status code, service/version/instance.
2. Chọn một số lỗi tiêu biểu cho **từng cụm triệu chứng**.
3. Chọn thêm request **thành công cùng cửa sổ** để so sánh.
4. Dùng request/trace/correlation ID để mở lại đường đi của request trong tracing.
5. Ghi nguồn và giới hạn mẫu để tránh suy một trường hợp riêng thành tỷ lệ của toàn incident.

Ví dụ bảng so sánh:

| Góc nhìn | Trước giảm thiểu | Sau giảm thiểu | Cần kiểm tra |
| --- | --- | --- | --- |
| Error type | Timeout từ payment dependency | Timeout còn hay giảm? | Có chuyển sang lỗi khác không? |
| Service/version | Gateway v4.8.2 | Gateway v4.8.1 | Bản cũ đã chạy trên mọi instance mục tiêu chưa? |
| Retry count | Retry trên request lỗi | Retry sau thay đổi | Có retry storm hoặc giao dịch trùng không? |
| Correlation ID | Request lỗi E05 | Request thành công/không thành công E06 | Có thể mở trace tương ứng? |

### 8.3. Không thấy log chưa có nghĩa không có lỗi

Truy vấn không trả kết quả có thể do log level thấp, collector bị nghẽn, index sai, time range sai, sampling/drop log, retention đã xóa dữ liệu, hoặc request lỗi trước khi tới ứng dụng. Kiểm tra collector health, metric, edge logs, tracing và thời gian ingest trước khi kết luận “service không có lỗi”. Lưu khoảng trống quan sát với owner kiểm tra.

### 8.4. Bảo vệ dữ liệu nhạy cảm trong log

Không đưa token, cookie, password, private key, request/response body chứa PII hoặc dữ liệu thanh toán vào incident document rộng quyền. Với dữ liệu cần giữ phục vụ điều tra, dùng kho có access control, redaction/masking và retention phù hợp. Không tự coi một mã định danh khách hàng đã được băm là hoàn toàn vô danh nếu vẫn có khả năng liên kết lại với cá nhân.


## 9. Lưu distributed trace và liên kết triệu chứng

**Distributed tracing** giúp theo một request qua gateway, ứng dụng, service phụ thuộc và các tác vụ đồng bộ hoặc bất đồng bộ. Một trace thường có nhiều span với mốc bắt đầu, duration, trạng thái và thuộc tính ngữ cảnh. Nó rất hữu ích khi cần biết request mất thời gian ở đâu hoặc bước nào báo lỗi.

### 9.1. Những trường cần giữ cho một trace

| Trường | Mục đích |
| --- | --- |
| `trace_id` | Định danh đường đi của một request qua các span |
| `span_id` / parent-child | Xác định span lỗi và quan hệ gọi giữa các thành phần |
| Service, operation | Tên dịch vụ và bước thực thi |
| Start/end/duration | Đo vị trí chậm, đối chiếu trình tự và clock skew |
| Span status, error | Biết thành phần nào trả mã lỗi, timeout hoặc exception |
| Environment, region, version | So sánh request theo môi trường/cấu hình |
| Sampling policy | Biết khả năng trace bị thiếu hoặc mẫu lệch về lỗi |
| Correlation/request ID | Tìm log tương ứng, nối telemetry từ nhiều nguồn |
| Link/tracing backend | Mở trace, xem đầy đủ span khi còn retention |

Nếu một span gọi bên ngoài không xuất hiện, điều đó có thể do propagation lỗi, instrumentation chưa đầy đủ, sampling hoặc phía phụ thuộc không cung cấp trace; **không tự kết luận lời gọi ấy không xảy ra**.

### 9.2. Trace minh họa

~~~text
trace_id: 7f2c...ab91     (ID đã rút gọn, chỉ minh họa)
time:     2026-10-14T14:10:12.000Z
route:    POST /checkout
region:   sg
version:  checkout-api v4.8.2

gateway.receive          0 - 860 ms   OK
  checkout.validate     12 -  38 ms   OK
  inventory.reserve     45 - 110 ms   OK
  payments.authorize   120 - 842 ms   ERROR (timeout)
gateway.respond        842 - 860 ms   HTTP 503
~~~

Kết luận **đủ căn cứ trong phạm vi trace** là: “Request mẫu trả 503 sau khi span `payments.authorize` timeout”. Chưa thể kết luận nhà cung cấp thanh toán bị lỗi gốc. Timeout còn có thể xuất phát từ DNS, mạng, pool kết nối phía client, retry, giới hạn tài nguyên hoặc cấu hình timeout.

### 9.3. Chọn mẫu trace có chủ đích

Để giảm thiên kiến chọn mẫu, nên giữ:

- Vài trace lỗi **cùng loại** để kiểm tra tính lặp lại.
- Trace lỗi **khác loại** nếu tỷ lệ lỗi có nhiều cụm.
- Trace **thành công cùng cửa sổ** để so sánh đường đi.
- Trace **trước và sau** giảm thiểu trong cùng route/vùng nếu dữ liệu cho phép.
- Trace **độ trễ cao** nhưng vẫn thành công để phân biệt chậm với lỗi.
- Chính sách sampling của tracing backend, phần trăm sample nếu biết, và giới hạn khả năng đại diện.

Nếu hệ thống dùng tail-based sampling ưu tiên request lỗi, tỷ lệ trace lỗi không tương đương tỷ lệ request lỗi trong thực tế. Không lấy “80% trace bị lỗi” để báo “80% người dùng bị ảnh hưởng” nếu không có thiết kế đo thích hợp.

### 9.4. Kết nối biểu đồ tới trace và log

Một luồng điều tra có thể là:

> E04 metric cho thấy 5xx của `/checkout` tăng ở `region=sg` → chọn trace lỗi trong khoảng 14:08–14:13 UTC → xem span `payments.authorize` timeout → tra log theo `trace_id` để biết mã lỗi và version → so sánh trace thành công cùng điều kiện → đối chiếu release job và metric theo version.

Mỗi bước bổ sung ngữ cảnh cho bước trước. Nếu trace và log mâu thuẫn về thời gian, kiểm tra **clock skew**, timezone, event vs ingestion time và sự đầy đủ của instrumentation. Không “sửa” timestamp để hợp giả thuyết nếu chưa có bằng chứng đo độ lệch.

## 10. Đối chiếu nhiều nguồn mà không biến suy đoán thành nguyên nhân

Khi ứng phó, cần tách ba câu hỏi:

1. **Triệu chứng có thật không và đang nặng đến đâu?** Metric, synthetic và báo cáo người dùng giúp đo tác động.
2. **Triệu chứng biểu hiện thế nào trong hệ thống?** Log, trace, alert, saturation metrics giúp chỉ ra bước lỗi, phân bố và cơ chế có thể.
3. **Vì sao xảy ra?** Cần kết nối bằng chứng nhân quả, kiểm tra giả thuyết thay thế và hiểu những yếu tố góp phần.

| Phát biểu | Bằng chứng có thể hỗ trợ | Giới hạn phải giữ |
| --- | --- | --- |
| “5xx tăng trong checkout” | Metric counter với công thức và time range; log theo mã lỗi | Chỉ đúng phạm vi request/route/vùng đo được |
| “Một số request timeout ở payment call” | Trace và log có correlation ID | Không có nghĩa tất cả request hoặc provider đều lỗi |
| “Lỗi xuất hiện sau deploy” | Event time của release + dữ liệu lỗi được chuẩn hóa UTC | Thứ tự thời gian không tự chứng minh nhân quả |
| “Rollback hoàn tất” | Deployment job, version trên instance mục tiêu | Không đồng nghĩa dịch vụ phục hồi |
| “Biện pháp giảm lỗi” | SLI và business success trước/sau cùng scope, synthetic | Cần xem thay đổi đồng thời như traffic, failover, autoscaling |
| “Đã khôi phục theo runbook” | 5xx, latency, throughput, synthetic, backlog và người xác nhận | Không tự động kết luận nguyên nhân gốc đã biết |

### 10.1. Giữ bằng chứng phản bác

Giả sử IC chọn rollback vì lỗi tăng sau deploy. Đến lúc job rollback xong, 5xx vẫn cao. Đây là một bằng chứng làm yếu giả thuyết “chỉ phiên bản mới gây ra lỗi”. Cần giữ link metric cùng cửa sổ sau rollback và update hypothesis log. Không nên xóa kết quả không thuận lợi để hậu kiểm trông như mọi quyết định đều theo một đường thẳng.

Một cách ghi:

> “E09 — Sau rollback về v4.8.1, trong cửa sổ 14:18–14:22 UTC, tỷ lệ 5xx vẫn ở mức cao theo query Q01. Trạng thái: xác nhận trong scope quan sát; chưa đủ kết luận rollback không liên quan mọi cơ chế. H01 chuyển từ OPEN sang WEAKENED. Owner: Technical Lead.”

Nếu kết quả sau đó cải thiện, vẫn cần kiểm tra dependency, tải, các thay đổi cùng thời điểm và phạm vi đã chuyển lưu lượng.

### 10.2. Cách ghi phát biểu có trách nhiệm

**Không nên:**

> “Bằng chứng rõ ràng provider P làm sập checkout; deploy gần thời điểm sự cố.”

**Nên:**

> “Metric E04 xác nhận 5xx checkout vùng sg tăng ở cửa sổ 14:08–14:13 UTC. Trace E05 của một request lỗi ghi nhận timeout trên span gọi provider P. Release job E01 cho thấy bản v4.8.2 đã được triển khai lúc 14:02 UTC. Đội đang kiểm tra H01 (thay đổi version), H02 (đường gọi dependency) và H03 (saturation), chưa xác nhận nguyên nhân gốc.”

Kiểu viết này đủ rõ để IC phân công kiểm tra và đưa ra quyết định giảm tác động, đồng thời không biến tương quan thành kết luận.

## 11. Tình huống xuyên suốt: bộ bằng chứng cho checkout 5xx

Tình huống sau **hoàn toàn giả định để học**. Checkout API chạy ở Singapore gặp lỗi tăng trong ngày 14/10/2026. Đội mở `INC-20261014-031`, chỉ định Incident Commander, Scribe, On-call SRE và Payments SME.

### 11.1. Timeline có liên kết Evidence ID

| Event time UTC | Sự kiện/quan sát | Bằng chứng cần lưu | Điều không được tự suy ra |
| --- | --- | --- | --- |
| 14:02 | Gateway v4.8.2 được deploy hoàn tất | **E01**: job ID, version, instance/region scope | Deploy là root cause |
| Khoảng 14:05 | Metric ghi nhận 5xx bắt đầu tăng | **E02**: query chart theo bucket phút, time range | Thời điểm ảnh hưởng chính xác đến giây |
| 14:08 | Alert condition kích hoạt | **E03**: alert ID, rule, trigger/sent timestamp | Alert time = impact start |
| 14:10 | IC khai báo SEV-2 tạm thời | **D01**, timeline và E02 | Severity thể hiện độ chắc chắn về nguyên nhân |
| 14:13 | 5xx của checkout khoảng 19% trong 5 phút | **E04**: Q01, ~4.750/25.000 request, snapshot S01 | 19% khách hàng duy nhất bị ảnh hưởng |
| 14:14 | SME mở trace mẫu có timeout | **E05**: trace ID/span, sampling, log correlation | Provider P chắc chắn lỗi từ phía họ |
| 14:16 | Tra log theo route và version | **E06**: query, số match, mẫu đại diện | Đã điều tra tất cả lỗi |
| 14:18 | Rollback từ v4.8.2 hoàn tất | **E07**: deploy job và target version | Dịch vụ đã phục hồi |
| 14:24 | Metric bắt đầu trở về ngưỡng mục tiêu | **E08**: query cùng scope với E04 | Đã ổn định hoàn toàn |
| 14:34 | Duy trì ngưỡng kiểm tra 10 phút, synthetic checkout thành công | **E09**: metric, test run, backlog | Root cause được xác nhận |
| 14:37 | IC chốt kết thúc ứng phó chủ động | **D03** với E08–E09 | Mọi follow-up đã xong |

Trong thực tế, event time của trace E05 có thể là 14:10:12 nhưng trace chỉ được SME **tìm thấy lúc 14:14**. Lưu hai trường riêng để hậu kiểm không tưởng đội đã biết thông tin đó ngay từ 14:10.

### 11.2. Ba cửa sổ chỉ số có thể đối chiếu

| Cửa sổ UTC | Chỉ số minh họa | Cách hiểu đúng |
| --- | --- | --- |
| 13:45–13:55 | 5xx khoảng 0,5%, traffic bình thường | Baseline có phạm vi tương đương |
| 14:08–14:13 | 5xx khoảng 19% trên 25.000 request | Đã xác nhận triệu chứng request lỗi cao |
| 14:24–14:34 | 5xx khoảng 0,8%; synthetic xanh, traffic còn đủ | Chỉ số phục hồi theo điều kiện giả định; kiểm tra backlog trước khi chốt |

Các tỷ lệ này **không phải SLO chung**. Khi áp dụng, dùng ngưỡng/runbook của tổ chức và ghi số mẫu thật. Thời điểm hoàn tất rollback 14:18 không được thay thế thời điểm bắt đầu vùng ổn định 14:24 hay mốc IC xác nhận 14:37.

### 11.3. Bản ghi E04 theo dạng YAML

Mẫu có thể đặt ngay trong tài liệu sự cố hoặc xuất từ nền tảng quản lý incident. Các chuỗi như `SOURCE_LINK` là placeholder cần điền bằng giá trị đã được kiểm tra trong hệ thống thực.

~~~yaml
incident_id: INC-20261014-031
evidence_id: E04
type: METRIC_QUERY
question: "Ty le HTTP 5xx checkout truoc khi giam thieu?"
finding: "5xx xap xi 19% HTTP request trong cua so 5 phut"
scope:
  env: prod
  service: checkout-api
  region: sg
  route: /checkout
event_window_utc:
  from: "2026-10-14T14:08:00Z"
  to_exclusive: "2026-10-14T14:13:00Z"
evaluated_at_utc: "2026-10-14T14:13:00Z"
captured_at_utc: "2026-10-14T14:13:30Z"
recorded_at_utc: "2026-10-14T14:14:15Z"
source:
  system: "Internal metrics backend"
  query_id: Q01
  query_text_ref: "PromQL o muc 6.1"
  dashboard_permalink: SOURCE_LINK_WITH_ABSOLUTE_RANGE
snapshot:
  id: S01
  location: INTERNAL_ACCESS_CONTROLLED_STORAGE
measurement:
  numerator: "Xap xi 4750 HTTP responses 5xx"
  denominator: "Xap xi 25000 total HTTP responses"
  unit: percent
  aggregation: "increase(counter[5m])"
confidence: CONFIRMED_IN_SOURCE
limitations:
  - "Tinh tren request, khong do unique users"
  - "Scrape interval/counter reset co the lam so dem xap xi"
  - "Chua chung minh nguyen nhan"
owner_role: On-call SRE
related:
  timeline_ids: [T06]
  decision_ids: [D02]
  hypothesis_ids: [H01, H02]
access: INTERNAL_ONLY
~~~

Bản ghi này cố tình tách **nội dung truy vấn** (Q01), **snapshot** (S01) và **dòng bằng chứng** (E04). Nếu panel mất dữ liệu do retention, snapshot và query vẫn giúp giải thích số đo đã sử dụng, với điều kiện snapshot được lưu có quyền phù hợp.

### 11.4. Bảng đối chiếu chứng cứ

| ID | Khẳng định được hỗ trợ | Điều chưa đủ chứng minh |
| --- | --- | --- |
| E01 | Job deploy đã áp dụng version theo phạm vi báo cáo | Version mới gây lỗi |
| E04 | 5xx của request checkout ở sg tăng trong cửa sổ đã đo | 19% người dùng thất bại, mọi vùng đều lỗi |
| E05 | Trace mẫu timeout ở `payments.authorize` | Lỗi phía provider P là root cause |
| E06 | Log được truy vấn cho nhóm lỗi trong thời gian xác định | Không có loại lỗi khác, mẫu đại diện toàn bộ |
| E07 | Rollback triển khai hoàn tất | Người dùng khôi phục ngay |
| E08/E09 | Chỉ số và synthetic đáp ứng tiêu chí mô phỏng | Toàn bộ hệ quả tồn đọng đã xử lý nếu chưa đối soát |

Khi chuyển từ `MITIGATING` sang `MONITORING` hoặc `RESOLVED`, IC cần xem **E08/E09 và các phép kiểm tra nghiệp vụ**, không chỉ E07. Các câu hỏi root cause tiếp tục được xử lý trong postmortem với bằng chứng còn hạn chế.

## 12. Mẫu evidence manifest để dùng lại

Mẫu Markdown ngắn cho một mục chứng cứ:

~~~markdown
### E<NN> — <triệu chứng / câu hỏi>
- **Loại:** METRIC / CHART / LOG / TRACE / ALERT / DEPLOY / SYNTHETIC
- **Tình trạng:** CONFIRMED_IN_SOURCE / REPORTED / PROVISIONAL / DISPUTED
- **Nguồn gốc:** <backend + project/index + link đã kiểm tra>
- **Query nguyên văn:** <PromQL, SQL, LogQL hoặc query ID/version>
- **Filter/scope:** <env, service, route, region, version, tags>
- **Event window (UTC):** <YYYY-MM-DDTHH:mm:ssZ → ...>
- **Captured at (UTC):** <thời gian chạy query/chụp>
- **Recorded at (UTC):** <thời gian bổ sung vào incident document>
- **Kết quả:** <giá trị có unit + numerator/denominator + step>
- **Snapshot/export:** <link kho nội bộ được phân quyền nếu có>
- **Giới hạn:** <sampling, mất dữ liệu, clock skew, chưa rõ nhân quả>
- **Owner:** <người xác minh, thời hạn kiểm tra còn lại>
- **Tham chiếu:** <T01, H02, D01, A03>
~~~

Không cần đòi mọi trường trước khi điều phối khẩn cấp. Phút đầu có thể tạo một mục với câu hỏi, nguồn, time window và owner; hoàn thiện sampling, snapshot và các giới hạn khi đã có dữ liệu. Tuy nhiên, **không tự tạo link, số đo, owner hay mốc thời gian** chỉ để lấp biểu mẫu.

### 12.1. Bảng tóm tắt cho IC và người nhận ca

| ID | Nguồn | Câu hỏi | Kết quả đã kiểm tra | Người phụ trách |
| --- | --- | --- | --- | --- |
| E04 | Dashboard + PromQL Q01 | 5xx bao nhiêu? | ~19% request trong 14:08–14:13 UTC | SRE |
| E05 | Distributed trace | Request lỗi ở bước nào? | Một trace timeout tại payment span | Payments SME |
| E06 | Log store | Timeout có lặp trên nhiều instance? | Đang thống kê, chưa kết luận | Technical Lead |
| E07 | Deployment history | Rollback xong chưa? | Hoàn tất 14:18 UTC | Gateway Lead |
| E09 | Metric + synthetic | Đã ổn định chưa? | Đạt tiêu chí ví dụ tới 14:34 UTC | Verification Owner |

Bảng tóm tắt giữ ít chữ để IC đọc nhanh, nhưng mọi kết luận phải trỏ tới mục chi tiết. Nếu E06 chưa có kết quả, ghi **đang kiểm tra**; không biến nó thành “đa số instance bị lỗi” từ cảm giác người xem log.

## 13. Quyền truy cập, retention và tính toàn vẹn

Gói bằng chứng có giá trị khi người cần xem **thực sự mở được**, nhưng lưu càng nhiều không đồng nghĩa càng an toàn. Phân quyền, thời hạn giữ và cách redaction phải tuân thủ chính sách của tổ chức và phạm vi dữ liệu.

### 13.1. Những thông tin cần bảo vệ

Không đưa các nội dung sau vào trang chia sẻ rộng:

- Token, API key, mật khẩu, session cookie, private key, connection string chứa secret.
- Raw request/response chứa email, số điện thoại, địa chỉ, thông tin thẻ/thanh toán hoặc dữ liệu cá nhân.
- Link query chứa credential ở URL, signed URL có quyền rộng hoặc hết hạn mà không có biện pháp thay thế.
- Trace attributes chứa thông tin khách hàng chưa được rà soát.
- Danh sách người dùng/giao dịch bị ảnh hưởng khi có thể dùng thống kê tổng hợp và link phân quyền.

Nếu bằng chứng nhạy cảm thật sự cần cho điều tra, lưu ở kho có quyền và audit trail thích hợp; chỉ để metadata hoặc link có kiểm soát trong manifest. Khi tạo bản redacted, nêu rõ bản nào đã xử lý và phần nào bị loại; không tuyên bố đã ẩn danh hoàn toàn nếu vẫn có cách tái định danh.

### 13.2. Những điều làm mất khả năng tái kiểm chứng

| Rủi ro | Cách xử lý |
| --- | --- |
| Logs/traces hết thời hạn lưu nóng | Xác định TTL; trích/export phần cần thiết **khi được phép**, ghi rõ phạm vi và thời điểm |
| Metrics bị downsampling | Lưu step, bucket, aggregation và snapshot nếu cần độ phân giải ban đầu |
| Dashboard/query được sửa | Lưu query nguyên văn và version; giữ ảnh kèm filter |
| Link phụ thuộc phiên đăng nhập | Kiểm tra link với quyền của người nhận ca; không chia sẻ tài khoản |
| Signed URL hết hạn | Giữ mã evidence và vị trí lưu có phân quyền, tạo lại link theo quy trình |
| Export bị chỉnh trong khi làm sạch PII | Ghi bản raw/bản redacted, người tạo, thời gian và phương pháp |
| Cần kiểm tra file không bị thay đổi | Lưu version/checksum/audit nếu quy trình yêu cầu; không tự nhận bảo đảm pháp lý |
| Chính sách retention khác giữa hệ thống | Ghi từng nguồn giữ được tới khi nào, không tự mở rộng lưu dữ liệu nhạy cảm |

Giữ toàn bộ log một cách vô hạn có thể tăng rủi ro bảo mật và chi phí; manifest tốt giúp lưu **đủ phần có giá trị** và tìm lại nguồn gốc, trong giới hạn retention hợp lệ. Với yêu cầu chứng cứ đặc biệt của bộ phận bảo mật/pháp lý, thực hiện theo quy trình chuyên trách; một screenshot tự nó không tạo thành chuỗi bảo toàn chứng cứ có kiểm soát hoàn chỉnh.

## 14. Phân vai và cách bàn giao gói bằng chứng

| Vai trò | Trách nhiệm với dữ kiện |
| --- | --- |
| **Incident Commander (IC)** | Xác định câu hỏi quan trọng, tiêu chí kiểm chứng, yêu cầu nguồn đủ tin cậy trước khi chốt trạng thái/truyền thông |
| **Scribe** | Gắn Evidence ID, event/captured/recorded times, owner, link, giả định và giới hạn; nối với timeline/decision log |
| **On-call SRE / Observability Owner** | Giữ query/dashboard, xác nhận scope, aggregation, số mẫu, time range, ingestion delay và retention |
| **Technical Lead / SME** | Điều tra log/trace, correlation ID, kiểm tra các giả thuyết cạnh tranh và bằng chứng phản bác |
| **Action Owner** | Ghi release/job/change ID, mốc thao tác và bằng chứng hiệu quả trước/sau |
| **Verification Owner** | Đối chiếu SLI, synthetic, business success, backlog để xác nhận phục hồi |
| **Communications Lead** | Dùng dữ kiện được xác nhận phù hợp đối tượng nhận; lưu nội dung và mốc gửi chính thức |
| **Security/Privacy/Data Owner khi cần** | Xác nhận phân quyền, redaction, retention hoặc xử lý bằng chứng nhạy cảm |

Có thể kiêm nhiều vai trò trong sự cố nhỏ, nhưng mỗi bằng chứng quan trọng vẫn nên có **một owner đầu mối**. Người bàn giao cần chỉ ra mục nào đã kiểm tra, mục nào chỉ mới reported, nguồn nào có nguy cơ hết hạn và việc còn thiếu thuộc về ai.

Một gói bàn giao đủ dùng:

1. Incident ID và link tài liệu chuẩn.
2. Trạng thái/tác động hiện tại với **bằng chứng mới nhất** và thời gian UTC.
3. Ba đến năm Evidence ID chính: metric triệu chứng, một log/trace quan trọng, bằng chứng thao tác và kiểm chứng phục hồi.
4. Bảng giả thuyết còn mở và bằng chứng phản bác; owner, thời gian báo lại.
5. Cảnh báo về quyền truy cập, retention, dữ liệu bị thiếu hoặc clock skew.
6. Kênh liên lạc, mốc cập nhật tiếp theo và người xác nhận.

Khi Communications Lead cần viết thông báo, nên trích **kết quả và phạm vi đã được IC xác nhận**, ví dụ: “Hệ thống checkout đang ghi nhận tỷ lệ lỗi tăng tại một khu vực; nhóm triển khai giảm thiểu và tiếp tục theo dõi.” Tránh công bố nguyên nhân chỉ vì một dashboard có annotation “deploy trước lỗi”.

## 15. Những lỗi thường gặp

| Biểu hiện | Hậu quả | Cách sửa |
| --- | --- | --- |
| Gửi link “Last 1 hour” | Ca sau thấy cửa sổ khác | Dùng absolute range và lưu query |
| Chụp biểu đồ mất trục, đơn vị, legend | Không xác định được số đo | Chụp kèm context và metadata |
| Query đổi aggregation trước/sau | So sánh sai mức tác động | Giữ query version, công thức và scope |
| Có tỷ lệ lỗi nhưng thiếu mẫu số | Nhầm traffic thấp là phục hồi | Ghi numerator/denominator và RPS |
| Một trace lỗi đại diện toàn sự cố | Kết luận cơ chế quá sớm | Chọn mẫu lỗi/thành công, ghi sampling |
| Log giới hạn `LIMIT 100` được coi là toàn bộ | Bỏ sót các loại lỗi khác | Ghi tổng match, sampling, cách lấy mẫu |
| Không thấy log nên nói “không có lỗi” | Bỏ qua mất telemetry | Kiểm tra collector, ingest, index và nguồn khác |
| Screenshot chứa token/PII | Rò rỉ dữ liệu | Redact và dùng kho phân quyền |
| Không giữ event/captured/recorded time | Dựng sai timeline | Ghi rõ từng mốc |
| Không liên kết release/job | Không biết bản nào được áp dụng | Lưu change ID, version, phạm vi |
| 5xx giảm sau failover | Có thể traffic bị chuyển đi hoặc drop | Đo cả nguồn/đích, request count, business success |
| Xóa bằng chứng trái giả thuyết | Postmortem thiên lệch | Giữ cả dữ kiện hỗ trợ và phản bác |
| Link hết quyền hoặc TTL đã xóa trace | Không thể kiểm chứng hậu kiểm | Kiểm tra quyền, retention, snapshot hợp lệ |
| Đóng incident vì job rollback complete | Người dùng có thể vẫn lỗi | Đối chiếu synthetic, latency, SLI và tồn đọng |

## 16. Bài tập thực hành: lập gói bằng chứng cho lỗi đăng nhập

### 16.1. Dữ kiện giả định

Trong sự cố `auth-service` ngày 14/10/2026, nhóm nhận:

~~~text
09:00 UTC | Deploy bot: config auth-service cfg-17 applied.
09:04 UTC | Dashboard: 5xx /login in region=sg increased.
09:07 UTC | Alert engine: 5xx alert fired.
09:09 UTC | IC: declared incident and assigned SRE + Auth SME.
09:11 UTC | Auth SME: "Some log lines show upstream timeout."
09:13 UTC | SRE: "I captured a screenshot using Last 15m."
09:15 UTC | IC: considering rollback cfg-17.
09:19 UTC | Auth Owner: rollback completed.
09:22 UTC | SRE: 5xx still elevated in the following window.
~~~

### 16.2. Nhiệm vụ

1. Tạo ít nhất sáu mục E01–E06: deployment, metric, alert, log, trace và synthetic/business check; có ID, scope, owner và nguồn.
2. Chỉ ra vì sao screenshot `Last 15m` không đủ để tái kiểm chứng; bổ sung absolute range, query, timezone, đơn vị và thời điểm chụp.
3. Nêu ít nhất hai thông tin cần có để phân biệt **request lỗi** với **người dùng không đăng nhập được**.
4. Xác định điều nào chỉ là giả thuyết: “cfg-17 gây lỗi”, “upstream bị hỏng”. Đề xuất kiểm tra có thể bác bỏ.
5. Ghi bằng chứng hiệu quả rollback ở mốc 09:22. Có được xác nhận `RESOLVED` chỉ vì job hoàn tất lúc 09:19 không?
6. Nêu những dữ liệu cần giữ nếu log store chỉ lưu được 24 giờ, tuân thủ quyền và retention của tổ chức.

### 16.3. Đáp án gợi ý

| ID | Nguồn | Mục đích | Lưu ý |
| --- | --- | --- | --- |
| E01 | Deploy system | Ghi cfg-17, phạm vi, 09:00 UTC | Chỉ chứng minh thay đổi xảy ra |
| E02 | Metrics/dashboard | Đo 5xx `/login` sg, baseline/trong/sau, mẫu số | Đề không cho tỷ lệ, ghi CHƯA XÁC NHẬN |
| E03 | Alert | Rule và triggered_at 09:07 UTC | Alert time không tự động là impact start |
| E04 | Logs | Timeout/error type theo route/version/time range | Chọn mẫu, ghi total match và giới hạn |
| E05 | Tracing | Span upstream timeout; so với request thành công | Cần trace ID, sampling, correlation |
| E06 | Synthetic/business | Login success rate và test luồng đăng nhập | Kiểm tra theo vùng, mốc và quyền |
| E07 | Deploy rollback | Job cfg-17 → cfg-16, completed 09:19 UTC | Job hoàn tất khác khôi phục |
| E08 | Metric sau rollback | 5xx vẫn cao ở cửa sổ sau thao tác | Là dữ kiện phản bác giả thuyết “rollback sẽ chữa ngay” |

Một mục E02 chưa đủ dữ liệu phải ghi đúng sự thật:

~~~yaml
incident_id: INC-EXERCISE-AUTH
evidence_id: E02
type: METRIC_QUERY
scope:
  service: auth-service
  region: sg
  route: /login
event_window_utc:
  from: CHUA_XAC_NHAN
  to: CHUA_XAC_NHAN
captured_at_utc: "2026-10-14T09:13:00Z"
query: CAN_BO_SUNG_CU_PHAP_CHINH_XAC
filter: CAN_XAC_NHAN_ENV_VERSION_STATUS
value: CHUA_XAC_NHAN
numerator: CHUA_XAC_NHAN
denominator: CHUA_XAC_NHAN
source_ref: CAN_THAY_LAST_15M_BANG_ABSOLUTE_RANGE
snapshot_ref: CAN_LUU_SNAPSHOT_DUOC_PHAN_QUYEN
confidence: PROVISIONAL
limitations:
  - "Last 15m thay doi theo thoi diem mo link"
  - "Khong co query, sample count va time range co dinh"
owner_role: On-call SRE
next_action: "Lay query, range, don vi va volume request"
~~~

Trong dữ kiện bài tập **không có số 5xx chính xác**, nên không được tự tạo tỷ lệ hoặc URL. `Captured_at=09:13` chỉ là lúc chụp, không phải lúc ảnh hưởng bắt đầu. Theo E08, rollback hoàn tất nhưng lỗi vẫn cao; IC cần kiểm tra và điều phối tiếp, chưa đủ căn cứ tuyên bố phục hồi.

### 16.4. Tự đánh giá

Một bài thực hành đạt yêu cầu khi người nhận ca có thể:

- Mở lại metric và xác định **cùng** cửa sổ, scope, đơn vị và mẫu số.
- Đối chiếu log/trace bằng correlation ID, hiểu sampling và giới hạn nguồn.
- Phân biệt deploy, alert, quyết định, thao tác và kết quả kiểm chứng.
- Biết bằng chứng nào mới là reported, evidence nào đã confirmed, ai bổ sung.
- Không khẳng định root cause hoặc phục hồi nếu phép đo chưa đủ.
- Tìm được kho dữ liệu có phân quyền và biết phần bằng chứng nào sắp hết hạn.

## 17. Checklist áp dụng ngay trong một incident

Trước khi coi một gói bằng chứng là hoàn chỉnh, kiểm tra:

- **Định danh:** Incident ID, Evidence ID, câu hỏi/triệu chứng, loại nguồn và owner đã rõ?
- **Thời gian:** event window có ngày và UTC/offset, captured_at và recorded_at được tách?
- **Phạm vi:** environment, service, region, route, version/tenant và labels có được giữ?
- **Truy vấn:** cú pháp, datasource, biến panel, time range tuyệt đối, step và aggregation có đủ để chạy lại?
- **Phép đo:** tỷ lệ có numerator/denominator, đơn vị, độ phân giải, traffic và điều kiện no-data?
- **Biểu đồ:** trục, legend, time range, timezone, link nguồn và chú thích thay đổi còn nguyên?
- **Log:** query, error type, sample size, total match, giới hạn sampling và correlation IDs có được nêu?
- **Trace:** trace/span ID, version, lỗi/duration, sampling và link tới log/metric có thể mở lại?
- **Trước/sau:** so cùng phép đo, có kiểm tra throughput và hành trình người dùng thay vì chỉ job status?
- **Độ bất định:** giả thuyết, dữ kiện phản bác, ingest delay, clock skew và chỗ thiếu telemetry được ghi?
- **An toàn:** không làm lộ secrets/PII; export và link có quyền truy cập/retention phù hợp?
- **Bàn giao:** người đến sau mở được nguồn, biết việc chưa xong và mốc cập nhật kế tiếp?
- **Hậu kiểm:** timeline, decision log, recovery checks và postmortem đều tham chiếu cùng Evidence ID?

**Ghi nhớ:** **Có ảnh biểu đồ không đồng nghĩa có bằng chứng tái kiểm chứng.** Cần lưu cách đo, phạm vi, thời gian, dữ liệu nguồn, giới hạn và quyền truy cập. Khi mỗi truy vấn, biểu đồ, log và trace đều gắn được với một triệu chứng cụ thể và người chịu trách nhiệm, Incident Command có thể đưa ra quyết định dựa trên dữ kiện, xác nhận khôi phục có cơ sở, truyền thông trung thực và rút kinh nghiệm qua postmortem không đổ lỗi cũng như các buổi cải tiến runbook, diễn tập ứng phó.
