# So sánh trạng thái trước và sau thời điểm bắt đầu sự cố

## Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định **thời điểm bắt đầu sự cố (T0)** theo tín hiệu người dùng và chỉ ra độ bất định khi phát hiện muộn, đồng hồ lệch hoặc dữ liệu quan sát bị trễ.
- Thiết kế phép so sánh **trước – trong – sau sự cố** với baseline, khoảng thời gian, đơn vị đo và nhóm người dùng hoặc dịch vụ tương đương.
- Kết hợp SLI nghiệp vụ, request rate, lỗi, độ trễ, saturation, logs, traces và lịch sử thay đổi để tìm **điểm phân kỳ** có thể kiểm chứng.
- Nhận diện những bẫy như biến động theo giờ, thay đổi lưu lượng, sampling, tỷ lệ lỗi thiếu mẫu, nhãn phiên bản sai và nhầm **tương quan thời gian** với **quan hệ nhân quả**.
- Biến kết quả so sánh thành quyết định chẩn đoán, giảm thiểu, thông báo trạng thái, xác nhận khôi phục và đầu vào cho postmortem không đổ lỗi, runbook và diễn tập ứng phó.

## 1. Mục đích của so sánh trước và sau sự cố

Một đồ thị báo p95 API là 4 giây chưa nói được đây là bất thường hay trạng thái vốn có của hệ thống. Nếu trước đó p95 ổn định ở 0,7 giây thì tăng lên 4 giây là tín hiệu mạnh; nếu cùng thao tác thường kéo dài 3–5 giây ở khung giờ này, phải phân tích thêm. Chẩn đoán hệ thống cần trả lời **điều gì đã thay đổi, thay đổi bắt đầu khi nào, và thay đổi nào có liên hệ với ảnh hưởng người dùng**.

Trong quản lý sự cố dịch vụ (DEVOPS_INCIDENT_MANAGEMENT), phép so sánh này phục vụ cả ba mục tiêu:

1. **Nhận diện tác động:** người dùng thất bại ở bước nào, bao nhiêu giao dịch, từ lúc nào?
2. **Khoanh vùng nguyên nhân khả dĩ:** metric, trace, log, cấu hình hoặc quan hệ phụ thuộc nào có thay đổi trước hay gần lúc triệu chứng xuất hiện?
3. **Đánh giá giảm thiểu:** sau hành động đã thống nhất, người dùng có hoàn thành lại hành trình không; các hàng đợi và trạng thái nghiệp vụ đã trở về bình thường chưa?

Ba mục tiêu không trùng nhau. Một chỉ số kỹ thuật trở về baseline là bằng chứng tốt về cải thiện, nhưng chưa đủ để khẳng định mọi giao dịch đã hoàn tất hay nguyên nhân gốc duy nhất được xác định.

> **Tư duy cốt lõi:** So sánh cùng một đại lượng, trong các nhóm và điều kiện có thể đối chiếu, qua những mốc thời gian rõ ràng. Dùng sự khác biệt để hình thành và kiểm tra giả thuyết; không tự động xem một thay đổi gần T0 là nguyên nhân.

## 2. Định nghĩa T0, mốc phát hiện và mốc thay đổi

### 2.1. Thời điểm bắt đầu sự cố không nhất thiết là lúc alert bắn

Trong một sự cố thật, thường có nhiều mốc:

| Ký hiệu | Ý nghĩa | Ví dụ giả định |
| --- | --- | --- |
| `T_change` | Thời điểm triển khai, đổi cấu hình, lưu lượng hoặc sự kiện liên quan | 10:55 thay đổi retry policy |
| `T0` | Thời điểm bắt đầu thấy **sai lệch ảnh hưởng người dùng** theo dữ liệu hiện có | Khoảng 11:02 checkout success giảm |
| `T_detect` | Thời điểm alert hoặc người trực phát hiện | 11:08 alert được ghi nhận |
| `T_ack` | Thời điểm đội phản hồi và mở điều phối | 11:10 |
| `T_mitigate` | Thời điểm biện pháp giảm thiểu bắt đầu có hiệu lực | 11:20 |
| `T_recover` | Thời điểm kết quả nghiệp vụ đã đáp ứng tiêu chí phục hồi | 11:33 |

Nếu nhìn alert lúc 11:08 rồi mặc định “sự cố bắt đầu lúc 11:08”, cửa sổ trước sự cố có thể vô tình chứa 6 phút lỗi. Sự kiện deploy lúc 10:55 cũng chỉ là **ứng viên cần điều tra**; nó không thay thế bằng chứng về `T0`.

Sự cố có thể khởi phát từ từ: tỷ lệ lỗi tăng từ 1% lên 3%, rồi 10%. Khi không có điểm gãy chính xác, hãy ghi một **khoảng ước tính** như “T0 trong [10:59, 11:03], theo completion SLI”; tránh dùng chính xác giả tạo đến từng giây.

### 2.2. Đồng bộ mốc thời gian và hiểu độ trễ telemetry

Các nguồn thường sử dụng hoặc hiển thị thời gian khác nhau:

- **Event time:** thời điểm sự kiện xảy ra tại client, service hoặc broker.
- **Ingest time:** thời điểm log/metric/trace được ghi nhận ở nền tảng quan sát.
- **Alert time:** thời điểm bộ phát hiện đủ điều kiện kích hoạt cảnh báo.
- **Deploy effective time:** thời điểm phần lớn hoặc nhóm cụ thể bắt đầu phục vụ phiên bản mới, có thể sau khi job triển khai đã khởi chạy.

Định nghĩa một múi giờ chung, thường là UTC trong timeline kỹ thuật, và hiển thị múi giờ địa phương khi truyền thông. Xem đồng hồ của các máy có đồng bộ hay không; ngay cả vài chục giây lệch cũng khiến suy luận “A xảy ra trước B” không vững khi thời gian sự kiện rất gần nhau.

Đối với hệ thống có log được gửi bất đồng bộ, việc log đến sau không có nghĩa tác vụ bắt đầu sau. Với metrics có cửa sổ cuộn, dữ liệu tại điểm 11:05 có thể phản ánh các request của nhiều phút trước đó. Ghi rõ **độ rộng cửa sổ**, **độ phân giải**, **sampling** và **độ trễ thu thập** khi xác lập T0.

### 2.3. Dựng timeline minh bạch

Dùng một bảng chung trên incident channel hoặc công cụ điều phối:

```text
10:55  Thay đổi policy retry ở nhóm checkout v3; chưa kết luận liên quan
11:02  Completion SLI bắt đầu lệch baseline trên web / region A
11:03  p95 checkout tăng rõ, error rate bắt đầu tăng
11:08  Alert được kích hoạt
11:10  IC xác nhận mức độ ảnh hưởng và phân công điều tra
11:16  Đối chiếu traces xác định outbound attempts/order tăng tại v3
11:20  Rollback policy ở region A
11:25  Attempts/order và lỗi HTTP giảm; còn giao dịch pending
11:33  Completion SLI phục hồi, backlog và giao dịch tồn được đối soát
```

**Đây là timeline giả định.** Trong thực tế, mỗi dòng nên có đường dẫn bằng chứng, người ghi, thời điểm cập nhật và trạng thái “đã xác minh / chưa xác minh”. Điều này giúp Incident Commander truyền thông đúng mức độ chắc chắn và hỗ trợ postmortem sau sự cố.

## 3. Chọn baseline và cửa sổ so sánh có ý nghĩa

### 3.1. Ba khoảng quan sát cần phân biệt

Không chỉ có “trước” và “sau” theo kiểu chụp hai ảnh đơn lẻ. Tùy sự cố, nên xem:

- **Trước sự cố (baseline):** khoảng vận hành bình thường, đủ gần T0 để phù hợp với cấu hình và lưu lượng, nhưng không chứa pha khởi phát lỗi.
- **Trong sự cố (incident window):** khoảng bắt đầu lệch SLI đến khi giảm thiểu có hiệu lực; có thể chia đoạn nếu tác động thay đổi.
- **Sau giảm thiểu (recovery window):** khoảng theo dõi đủ dài để xác nhận chỉ số kỹ thuật và hành trình người dùng hồi phục, gồm hàng đợi, retry và trạng thái cuối.

```mermaid
flowchart LR
  A[Baseline bình thường] --> B[T0: Bắt đầu lệch SLI]
  B --> C[Trong sự cố: tác động và chẩn đoán]
  C --> D[Giảm thiểu có hiệu lực]
  D --> E[Đang xác nhận phục hồi]
  E --> F[Khôi phục theo tiêu chí nghiệp vụ]
```

Nếu vừa triển khai canary hoặc rollout từng vùng, các cửa sổ còn phải được xác định **theo cohort**. T0 của region A có thể khác region B.

### 3.2. Thế nào là điều kiện “tương đương”?

Bảng sau cho thấy những đối chiếu dễ sai:

| Yếu tố | Cách so sánh phù hợp | Bẫy nếu bỏ qua |
| --- | --- | --- |
| Giờ trong ngày, ngày trong tuần | Cùng loại khung giờ, ngày có lưu lượng tương tự, cân nhắc mùa vụ | So giờ cao điểm với thấp điểm rồi kết luận tăng tải là lỗi |
| Route và hành trình | Cùng endpoint, phương thức, bước nghiệp vụ và định nghĩa thành công | Trộn login với checkout khiến latency không còn ý nghĩa |
| Khu vực và kênh | So cùng region, mobile/web, phương thức thanh toán hoặc nhóm bị ảnh hưởng | Mức lỗi nhóm nhỏ bị che bởi tổng thể |
| Phiên bản, cấu hình | Tách trước/sau rollout và version khi nhãn chính xác | Trộn nhóm canary với stable làm méo phân bố |
| Lưu lượng và kích thước request | Đối chiếu RPS, concurrency, payload, fan-out và tỉ trọng loại tác vụ | Tải tăng hợp lệ bị xem là regression |
| Sampling và telemetry | Cùng nguồn đo, sampling rate, đơn vị và cách tính | Thay instrumentation làm số liệu “nhảy” |
| Chất lượng dữ liệu | Tính đến ingest lag, số mẫu, đồng hồ và missing data | Kết luận từ cửa sổ chưa đủ dữ liệu |

Nếu baseline gần T0 bị ảnh hưởng bởi một đợt suy giảm âm thầm, có thể so thêm tuần trước **cùng khung giờ** hoặc với một cohort không chịu tác động. Nhưng baseline lịch sử cũng có giới hạn nếu sản phẩm, cấu hình hoặc cơ cấu khách hàng đã thay đổi.

**Baseline là tiêu chuẩn đối chiếu có điều kiện**, không phải một con số vĩnh viễn. Với dữ liệu ít, cần nói “chưa đủ bằng chứng” thay vì suy ngưỡng chính xác.

### 3.3. Không để tỷ lệ gộp che nhóm bị ảnh hưởng

Ví dụ giả định: trước sự cố, web chiếm 50% giao dịch với tỷ lệ hoàn thành 99%, mobile chiếm 50% với tỷ lệ 97%; tỷ lệ chung là 98%. Sau đó, web giảm xuống 80% thành công nhưng chỉ còn chiếm 5% giao dịch, trong khi mobile tăng lên 99% thành công và chiếm 95%; tỷ lệ chung vẫn xấp xỉ 98,05%. Tổng thể gần như không đổi, nhưng web đang gặp incident nghiêm trọng. Đây là ví dụ về **thay đổi cơ cấu mẫu** che khuất suy giảm của một nhóm; không thể dựa vào tỷ lệ tổng để kết luận mọi nhóm đều ổn.

Vì vậy, hãy xem **cả số tổng lẫn phân đoạn hữu ích**, không mở quá nhiều chiều nhãn gây cardinality cao hoặc lộ dữ liệu cá nhân. Chọn chiều có lý do kỹ thuật: region, version, route, kênh, payment method. Kiểm tra số lượng request/giao dịch trên từng nhóm để tránh diễn giải tỷ lệ từ mẫu quá nhỏ.

## 4. Những tín hiệu cần đối chiếu trên hai phía T0

### 4.1. Bắt đầu từ chỉ số kết quả người dùng

| Nhóm tín hiệu | Câu hỏi so sánh | Ví dụ |
| --- | --- | --- |
| **Tỷ lệ hoàn thành hành trình** | Người dùng thành công ít hơn bao nhiêu, nhóm nào giảm? | Checkout hoàn tất trong thời hạn nghiệp vụ |
| **Tỷ lệ lỗi** | Loại lỗi nào tăng? Có lỗi không phản ánh bằng 5xx? | HTTP 5xx, client timeout, thất bại nghiệp vụ |
| **Latency** | p50, p95, p99 thay đổi thế nào theo route/cohort? | p95 `POST /checkout` từ 0,8 lên 5,2 giây |
| **Throughput/concurrency** | RPS, số phiên đồng thời, request bỏ cuộc tăng/giảm? | Frontend request rate ổn định nhưng downstream attempt tăng |
| **Backlog và trạng thái cuối** | Giao dịch pending, queue depth, consumer lag, DLQ tăng? | API trả `202` nhưng đơn không xác nhận |

**HTTP 200/202 chưa đảm bảo nghiệp vụ thành công.** Một đơn hàng có thể được chấp nhận rồi thất bại trong consumer; hãy đo trạng thái cuối và độ trễ end-to-end nếu đó là kết quả người dùng mong đợi.

Phân biệt **số lượng tuyệt đối** với **tỷ lệ**: tỷ lệ lỗi 50% trên 2 request có độ tin cậy khác 5% trên 10.000 request. Cần xem mẫu số, lưu lượng và khoảng đo bên cạnh mọi tỷ lệ.

### 4.2. Phụ thuộc, saturation và yếu tố giới hạn

Đối chiếu cả upstream và downstream của bước lỗi:

- **Application:** request rate, lỗi phân loại, concurrency, queue/thread-pool, retry và timeout, thời gian chờ kết nối.
- **Database:** query latency theo nhóm thao tác, pool acquire time, active connections, lock wait, replication lag khi liên quan.
- **Cache:** hit/miss, eviction, TTL, latency, lượng yêu cầu đẩy xuống DB.
- **Broker/worker:** enqueue, consume thành công, retry/requeue, message age, DLQ, số consumer active.
- **Mạng/đối tác:** DNS/TLS/connect time, retransmission nếu có quan sát, latency và lỗi theo đường đi; phân biệt timeout cục bộ với lỗi trả về từ đối tác.
- **Tài nguyên:** CPU, memory, GC, I/O, resource limits, autoscaling và throttling.

Nếu checkout chậm sau T0, không có nghĩa `checkout-api` tự tạo ra độ trễ. Nó có thể chờ database, queue, một lời gọi mạng hoặc bị upstream retry tạo thêm tải. Tìm **điểm phân kỳ sớm nhất có bằng chứng** giữa request khỏe và lỗi.

### 4.3. So sánh traces và logs theo thời gian

Distributed traces có thể làm rõ trước T0 một request gọi inventory một lần, còn sau T0 một thao tác tương đương có ba client spans do retry. Nhưng lưu ý:

- Span cha có thể bao gồm các khoảng chờ; không cộng tất cả span con, đặc biệt khi có gọi song song.
- Sampling có thể bỏ qua request lỗi hoặc nhóm có traffic thấp; xem rate và sampling policy trước khi khái quát.
- Các request timeout trước khi ghi log thường không xuất hiện trong nguồn đo phía server.
- Cùng `trace_id` chỉ hữu ích khi context propagation đầy đủ; xử lý queue có thể dùng correlation ID riêng.
- Logs cần event time, service, version, instance, error type; phải che token, thông tin thanh toán và dữ liệu nhạy cảm.

Một log minh họa, với timestamp UTC:

```json
{
  "timestamp": "2026-11-30T04:03:12Z",
  "service": "checkout-api",
  "version": "v3",
  "region": "region-A",
  "operation": "inventory-reserve",
  "trace_id": "7c9ab1...",
  "attempt": 3,
  "outcome": "timeout",
  "duration_ms": 1200
}
```

Không nên kết luận retry gây toàn bộ sự cố chỉ từ một log. Đối chiếu attempt/request trên cả tập dữ liệu, timeline thay đổi, độ trễ downstream và những nhóm không áp dụng retry mới.

## 5. Phương pháp so sánh có thể lặp lại trong một incident

### Bước 1. Ghi câu hỏi cần quyết định và điểm mốc

Ví dụ: “Sau T0, checkout chậm vì lưu lượng người dùng tăng, do thay đổi retry hay do payment provider?” Đặt T0 tạm thời theo completion SLI và nêu độ bất định. Giữ riêng thời điểm deploy, alert, giảm thiểu.

### Bước 2. Chọn phép đo và cohort

Chọn tối thiểu một **SLI người dùng**, một metric tại điểm vào, một metric của phụ thuộc nghi ngờ và một nguồn sự kiện thay đổi. Xác định route, version, region, cửa sổ thời gian; đảm bảo số lượng mẫu đủ diễn giải.

### Bước 3. Chuẩn hóa và kiểm tra chất lượng dữ liệu

Kiểm tra đơn vị (giây/millisecond), kiểu metric (counter/gauge/histogram), labels, clock skew, scraping intervals, missing series, reset counter, sampling, ingest lag. Với Prometheus, **counter** thường cần `rate()` hoặc `increase()` trên cửa sổ hợp lý; không trừ trực tiếp số counter ở hai thời điểm vì counter có thể reset khi process restart.

### Bước 4. Đọc thay đổi theo nhiều tầng

Đi từ thành công nghiệp vụ → ranh giới API → lời gọi phụ thuộc → saturation / retry / queue → deploy và cấu hình. Trả lời riêng:

1. **Cái gì đổi?** Độ lớn và hướng thay đổi, nhóm bị tác động.
2. **Đổi từ khi nào?** T0 ước lượng và thứ tự sự kiện trong giới hạn telemetry.
3. **Đổi ở đâu?** Một route, vùng, version hay toàn hệ thống?
4. **Điều gì đổi cùng lúc nhưng chưa chắc liên quan?** Traffic, autoscaler, provider, cache, feature flag.
5. **Điều gì không đổi?** Nhóm đối chứng đủ giống nhau hoặc bước khác của hành trình.

### Bước 5. Viết giả thuyết và dấu hiệu bác bỏ

Ví dụ:

> **Giả thuyết H1:** Chính sách retry v3 khuếch đại số lần gọi inventory cho mỗi checkout sau T0, gây queueing và timeout. **Nếu đúng**, outbound attempts/checkout và p95 inventory tăng ở cohort v3, còn cohort stable không đổi đáng kể. **Bằng chứng làm yếu:** inbound checkout RPS tăng tương ứng; attempts/checkout giữ nguyên khi telemetry đáng tin, hoặc triệu chứng bắt đầu trước khi v3 nhận traffic.

Nếu chỉ thấy sự trùng thời điểm, giữ trạng thái “đang kiểm tra”. Nhiều nguyên nhân có thể cùng đúng: thay đổi timeout gây lỗi ban đầu, retry sau đó khuếch đại tải.

### Bước 6. Chọn kiểm tra an toàn và phối hợp giảm thiểu

Ưu tiên quan sát dashboard, traces, logs được lọc và config diff trước khi tạo tải hoặc thay đổi trạng thái. Với incident nghiêm trọng, Incident Commander có thể cho thực hiện rollback đã được đánh giá an toàn để giảm tác động **trong lúc** điều tra tiếp. Đảm bảo owner, guardrails, đường rollback và người ghi timeline cho mọi thay đổi production.

### Bước 7. So sánh sau giảm thiểu và xác nhận phục hồi

Lập lại cùng phép đo và cohort, theo dõi qua một khoảng đủ đại diện:

- SLI/SLO nghiệp vụ có phục hồi?
- Error rate, p95 và throughput ở nhóm chịu ảnh hưởng có về phạm vi chấp nhận?
- Outbound retry, queue lag, saturation có giảm theo dự đoán?
- Các giao dịch pending, giao dịch bị xử lý trùng hoặc trạng thái không xác định đã được xử lý?
- Có nhóm người dùng, khu vực hoặc phiên bản còn lỗi?

Không nên công bố “đã khôi phục hoàn toàn” chỉ dựa vào một đồ thị HTTP xanh.

## 6. Truy vấn PromQL minh họa cho phép so sánh

Các ví dụ sau giả định ứng dụng có Prometheus metrics với các tên và nhãn tương ứng; **phải chỉnh theo instrumentation thực tế**. Chúng giúp đọc các điểm thời gian trên dashboard, không tự động đưa ra kết luận nguyên nhân.

### 6.1. Tỷ lệ HTTP 5xx theo region và version

```promql
sum by (region, version) (
  rate(http_server_requests_total{
    service="checkout-api",
    route="/checkout",
    status_code=~"5.."
  }[5m])
)
/
clamp_min(
  sum by (region, version) (
    rate(http_server_requests_total{
      service="checkout-api",
      route="/checkout"
    }[5m])
  ),
  1e-6
)
```

Đọc cùng **RPS tuyệt đối** và số mẫu của từng version/region. Nếu series không tồn tại cho một nhóm, phép chia có thể không trả về chuỗi thay vì trả về 0; phân biệt **không có dữ liệu** với **không có lỗi**. Metric chỉ đo HTTP 5xx, không bao phủ mọi lỗi nghiệp vụ.

### 6.2. p95 độ trễ theo nhóm với classic histogram

```promql
histogram_quantile(
  0.95,
  sum by (le, region, version) (
    rate(http_server_duration_seconds_bucket{
      service="checkout-api",
      route="/checkout"
    }[5m])
  )
)
```

Kết quả ở đơn vị **giây** nếu tên metric đúng như giả định. Histogram cần đủ số lượng mẫu và bucket phù hợp. Không lấy trung bình của nhiều p95 để tính “p95 tổng”; muốn gộp phân bố cần tổng hợp bucket phù hợp rồi tính quantile. Có thể so p50 và p99 để hiểu độ lệch phân bố, nhưng luôn gắn với số lượng request.

### 6.3. Lời gọi outbound inventory trên mỗi checkout

```promql
sum by (region, version) (
  rate(http_client_requests_total{
    service="checkout-api",
    peer_service="inventory-service"
  }[5m])
)
/
clamp_min(
  sum by (region, version) (
    rate(http_server_requests_total{
      service="checkout-api",
      route="/checkout"
    }[5m])
  ),
  1e-6
)
```

Tỷ số này chỉ xấp xỉ **attempts mỗi checkout** khi mỗi checkout hợp lệ có một thao tác inventory logic. Nếu các luồng có fan-out hợp lệ, hoặc retry chạy bất đồng bộ, cần metric theo `logical_operation_id` hay một cách đo tương đương. Đảm bảo các nhãn và số mẫu còn khớp sau khi nhóm dữ liệu.

### 6.4. Lượng request trong một cửa sổ

```promql
sum by (region, version) (
  increase(http_server_requests_total{
    service="checkout-api", route="/checkout"
  }[10m])
)
```

`increase()` ước lượng mức tăng counter trong cửa sổ và có thể trả số thập phân do ngoại suy; không nên coi nó là bản kê giao dịch nghiệp vụ chính xác. Với cửa sổ nhiều request, metric rate/increase giúp so tương đối; với đối soát giao dịch, hãy dùng nguồn dữ liệu nghiệp vụ phù hợp.

## 7. Case study: một thay đổi retry và sự cố checkout

> **Toàn bộ thời điểm, tên hệ thống và số liệu trong phần này đều giả định** để minh họa quy trình so sánh.

### 7.1. Bối cảnh

Một dịch vụ web nhận checkout, gọi inventory và payment, sau đó ghi trạng thái order. Hành trình được coi là thành công khi giao dịch đạt trạng thái nghiệp vụ đã xác nhận, không chỉ khi HTTP phản hồi.

```mermaid
flowchart LR
  U[Người dùng checkout] --> A[checkout-api]
  A --> I[inventory-service]
  A --> P[payment-adapter]
  A --> D[(order-db)]
  A --> Q[[order-events]]
  Q --> W[order-worker xác nhận trạng thái]
```

Lúc **10:55**, phiên bản checkout v3 được rollout tại **region A**, đổi retry inventory từ tối đa 1 attempt thành 3 attempts cho một thao tác logic. Lúc **11:08**, alert báo tăng lỗi checkout, nhưng theo SLI nghiệp vụ, tỷ lệ hoàn tất đã giảm từ khoảng **11:02**. T0 được ghi là **11:01–11:03** (ước tính), không lấy thời điểm alert.

Đội so cùng route, region A, cùng nhóm phương thức thanh toán và cửa sổ gần nhau. Để tránh nhầm lẫn với thay đổi traffic, họ đồng thời xem nhóm stable đang phục vụ cùng loại request ở region B, nhưng ghi rõ phân bố người dùng giữa hai vùng có thể khác.

### 7.2. So sánh ba cửa sổ

| Chỉ số giả định | 10:40–10:50 (baseline) | 11:03–11:13 (incident) | 11:25–11:35 (sau giảm thiểu) |
| --- | ---: | ---: | ---: |
| Checkout inbound requests/phút, region A | 400 | 405 | 398 |
| HTTP 5xx checkout | 0,4% | 10,5% | 0,6% |
| Checkout p95 | 0,8 giây | 5,6 giây | 0,9 giây |
| Inventory attempts trên checkout logic | 1,0 | 2,6 | 1,0 |
| Inventory p95 | 0,20 giây | 1,65 giây | 0,24 giây |
| Checkout completion SLI | 99,1% | 85,0% | 98,9% |
| Đơn hàng pending quá ngưỡng nghiệp vụ | 7 | 260 | 12 |

Nhận định đầu tiên:

- **Tác động người dùng có thật:** completion SLI giảm, không chỉ HTTP 5xx tăng.
- **Inbound traffic gần như không đổi:** không có dấu hiệu rằng tăng traffic người dùng đơn thuần giải thích attempts tăng.
- **Điểm phân kỳ ở lời gọi inventory:** attempts trên thao tác logic tăng cùng latency inventory và checkout.
- **Sau giảm thiểu đã cải thiện:** mọi chỉ số trở gần baseline, nhưng còn đơn pending cần đối soát.

So bảng một mình không kết luận được v3 là nguyên nhân duy nhất. Cần xác minh điều kiện quan sát, thay đổi cấu hình có hiệu lực khi nào, và còn những yếu tố như autoscaling hoặc timeout ban đầu.

### 7.3. Dẫn chứng từ traces và thay đổi cấu hình

Nhóm chọn các request thành công và lỗi có route, version, region và điều kiện gần nhau. Trước T0, span inventory có một attempt. Sau T0, nhiều request v3 có 2–3 client spans tới inventory trước khi timeout; region B stable vẫn thường có một attempt. Metrics saturation của inventory tại region A tăng cùng queue depth, trong khi request rate từ người dùng ổn định.

Log phiên bản v3 và bản diff cấu hình xác nhận retry policy đã có hiệu lực trước khi completion SLI giảm. Các phát hiện làm giả thuyết **retry amplification** mạnh hơn vì phù hợp cả cơ chế, phạm vi, thứ tự thời gian và nguồn telemetry độc lập.

Đồng thời, nhóm ghi chú: cần điều tra vì sao inventory bắt đầu trả timeout ở một số request, liệu cấu hình timeout quá thấp hay có saturation có trước. Retry có thể là **yếu tố khuếch đại** chứ chưa chắc là **nguồn khởi phát**.

### 7.4. Giảm thiểu và so sau thay đổi

Vì tác động đang lớn, Incident Commander quyết định rollback retry policy theo runbook có sẵn lúc **11:20**. Người vận hành kiểm tra khả năng hoàn tác và tương thích với trạng thái giao dịch; thay đổi được ghi vào timeline. Nhóm khác tiếp tục giám sát completion SLI và các giao dịch pending.

Từ **11:25 đến 11:35**, attempts/checkout giảm về gần một, p95 và lỗi giảm, completion SLI gần baseline. Sự thay đổi **phù hợp với dự đoán** của giả thuyết retry amplification và cho thấy giảm thiểu có hiệu quả. Nhưng có thể còn yếu tố khác diễn ra cùng lúc, chẳng hạn traffic chuyển vùng hoặc autoscaling; đội cần xem timeline của chúng trước khi khẳng định liên hệ nhân quả.

Đội kiểm tra order-worker, backlog, các giao dịch đang chờ và idempotency để bảo đảm không xác nhận trùng hoặc thu tiền lặp. Nếu còn nhóm bị lỗi, incident chưa thể được coi là phục hồi hoàn toàn, dù HTTP dashboard đã ổn.

### 7.5. Cập nhật truyền thông có căn cứ

**Ví dụ cập nhật lúc 11:15:**

> Chúng tôi ghi nhận tỷ lệ hoàn tất checkout tại region A giảm từ khoảng 11:02; alert được kích hoạt lúc 11:08. Lượng checkout đầu vào không tăng đáng kể, trong khi số lần gọi inventory trên mỗi checkout cao hơn baseline. Đội đang kiểm tra ảnh hưởng của chính sách retry mới và chuẩn bị biện pháp giảm thiểu theo quy trình. Nguyên nhân gốc chưa được xác nhận.

**Ví dụ cập nhật lúc 11:36:**

> Sau rollback chính sách retry, tỷ lệ hoàn tất checkout và độ trễ đã trở gần mức trước sự cố; các lần gọi inventory lặp lại cũng giảm. Chúng tôi đang đối soát số đơn pending còn lại và theo dõi ổn định trước khi xác nhận khôi phục hoàn toàn. Kết quả hiện ủng hộ retry amplification là yếu tố góp phần đáng kể, còn điều kiện gây lỗi đầu tiên cần điều tra thêm.

Cách truyền thông này phân biệt **đã thấy gì**, **đã làm gì** và **còn chưa biết gì**, tránh chuyển giả thuyết thành kết luận công khai khi bằng chứng chưa đủ.

## 8. Những bẫy thường gặp khi so sánh theo thời gian

| Bẫy | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Dùng thời điểm alert làm T0 | Cửa sổ “trước” có thể đã chứa lỗi | Tìm lúc SLI đầu tiên lệch baseline, ghi độ bất định |
| Trộn thời gian sự kiện với ingest | Sắp xếp sai trước/sau, kết luận đảo chiều | Chuẩn hóa timezone, xem clock skew và ingest lag |
| So giờ cao điểm với thấp điểm | Lỗi giả do tải và cơ cấu request thay đổi | Đối chiếu cùng khung giờ/cohort, xem RPS và concurrency |
| Chỉ nhìn đồ thị tổng | Lỗi chỉ ảnh hưởng region/version nhỏ bị che | Phân đoạn có ý nghĩa và kiểm tra kích thước mẫu |
| Đọc p95 từ một cửa sổ rất ít request | Percentile không ổn định, dễ kết luận quá mức | Xem count, kích thước bucket, thời gian đo |
| Lấy trung bình các p95 | Sai về mặt thống kê, che tail latency | Gộp histogram đúng cách khi cần tính p95 tổng |
| Cho rằng “không có log” nghĩa là không lỗi | Logging pipeline có thể mất/trễ/sampled | Kiểm tra chất lượng nguồn và đối chiếu nguồn độc lập |
| Tin số counter thô qua restart | Số counter giảm như lỗi hệ thống | Dùng rate/increase thích hợp và xem reset |
| Quy nguyên nhân cho deploy gần nhất | Nhầm tương quan thời gian với nhân quả | Kiểm tra cohort, cơ chế, dự đoán và phản chứng |
| Cho rằng rollback xong là tìm được root cause | Bỏ sót yếu tố gây lỗi ban đầu hoặc thay đổi đồng thời | Ghi mức tin cậy và giữ công việc điều tra sau phục hồi |
| Chỉ xác nhận HTTP đã xanh | Bỏ sót backlog, thanh toán pending, lỗi bất đồng bộ | Xác minh hành trình người dùng và trạng thái nghiệp vụ cuối |

## 9. Gắn phép so sánh vào Incident Command và postmortem

Trong incident đang diễn ra, đội có thể phân trách nhiệm như sau:

| Vai trò | Trách nhiệm |
| --- | --- |
| **Incident Commander** | Dùng mức tác động và bằng chứng theo thời gian để phân cấp, phối hợp giảm thiểu, quyết định khi nào xác nhận phục hồi |
| **Investigator** | Xác lập T0 tạm thời, chọn cohort, so metrics/traces/logs, cập nhật giả thuyết và hạn chế của bằng chứng |
| **Remediation lead** | Kiểm tra thay đổi, quyền hạn, compatibility, rollback và guardrails; thông báo thời điểm hành động thực sự có hiệu lực |
| **Communications lead** | Cập nhật tác động, mốc bắt đầu, hành động, trạng thái và mức độ chắc chắn một cách nhất quán |
| **Scribe** | Lưu timeline có nguồn, bảng trước/trong/sau, các lần đánh giá lại T0 và quyết định |

Một đội nhỏ có thể kiêm nhiệm, nhưng nên có **một timeline được duy trì rõ ràng**, trong đó không xóa bản ghi chưa chính xác mà đánh dấu đã sửa và lý do. Việc dịch T0 từ 11:08 về 11:02 có thể làm thay đổi đánh giá mức độ ảnh hưởng và chất lượng cảnh báo.

Sau sự cố, dùng bảng trước/trong/sau để viết postmortem không đổ lỗi:

```text
Hành trình và tác động người dùng:
T0 ước lượng, cách xác lập và độ bất định:
Baseline và cửa sổ so sánh (kèm cohort và nguồn):
Điểm phân kỳ đầu tiên được chứng minh:
Thay đổi liên quan và cơ chế giả thuyết:
Bằng chứng ủng hộ / làm yếu từng giả thuyết:
Can thiệp giảm thiểu và guardrails:
Kết quả trước / trong / sau và kiểm tra nghiệp vụ:
Khoảng trống telemetry, timestamp hoặc sampling:
Điều kiện khởi phát và yếu tố khuếch đại (nếu xác minh được):
Cải tiến alert, dashboard, runbook và diễn tập; owner:
```

Mục tiêu là hiểu cơ chế, giới hạn quan sát và quyết định trong bối cảnh lúc đó. Tránh quy trách nhiệm cá nhân chỉ vì một deployment gần T0; hệ thống cần được thiết kế để phát hiện, giảm blast radius, rollback và phục hồi an toàn.

## 10. Checklist áp dụng trực tiếp

- [ ] Đã xác định **hành trình người dùng** và định nghĩa thành công nghiệp vụ.
- [ ] Đã ghi riêng **T0 (có độ bất định)**, alert, acknowledgement, thay đổi hệ thống, giảm thiểu và xác nhận khôi phục.
- [ ] Đã thống nhất múi giờ, event time và ingest time; biết clock skew và độ trễ telemetry nếu có.
- [ ] Đã chọn baseline, cửa sổ incident và cửa sổ recovery có logic phù hợp.
- [ ] Đã đối chiếu cùng route, region, kênh, version và loại tác vụ; kiểm tra traffic và số mẫu.
- [ ] Đã đo user SLI, error rate, latency, throughput và backlog/trạng thái cuối nếu liên quan.
- [ ] Đã kiểm tra dependencies, retry, queue, resource saturation và lịch sử thay đổi quanh T0.
- [ ] Đã dùng metrics, logs và traces để chỉ ra **điểm phân kỳ**, đồng thời ghi hạn chế của nguồn.
- [ ] Đã phát biểu giả thuyết có dự đoán/phản chứng; không coi trùng thời điểm là nguyên nhân.
- [ ] Đã phối hợp hành động giảm thiểu có owner, guardrails, quyền hạn và timeline; ưu tiên an toàn người dùng.
- [ ] Sau hành động, đã so cùng chỉ số/cohort và xác nhận **kết quả nghiệp vụ end-to-end**, backlog và dữ liệu tồn.
- [ ] Đã ghi bằng chứng và diễn giải vào postmortem không đổ lỗi, đề xuất cải tiến runbook và diễn tập.

## 11. Câu hỏi tự kiểm tra và bài thực hành

**Bài 1 — T0 hay alert?** Alert phát lúc 15:12, nhưng funnel thanh toán cho thấy thành công bắt đầu giảm từ 15:05. Một deploy diễn ra lúc 15:00. Mốc nào nên dùng làm T0? Có thể kết luận deploy gây lỗi chưa?

**Gợi ý:** T0 tạm thời khoảng 15:05, cần xem độ phân giải và độ trễ dữ liệu. Alert là T_detect, deploy là T_change. Để liên hệ deploy với lỗi cần chứng minh cohort, cơ chế và các dấu hiệu phù hợp, không dựa riêng vào thứ tự thời gian.

**Bài 2 — Baseline không tương đương.** Người trực so checkout p95 lúc 02:00 với 12:00 và kết luận hệ thống chậm gấp ba. Cần bổ sung gì?

**Gợi ý:** So cùng route, region/version, loại giao dịch và cùng loại khung giờ/tải; xem RPS, concurrency, số mẫu, phân bố và baseline lịch sử phù hợp. Độ trễ tăng theo tải không tự nó chứng minh lỗi phần mềm.

**Bài 3 — Lỗi bị che bởi tổng thể.** HTTP 5xx toàn hệ thống không đổi, nhưng 20% checkout tại region A lỗi. Vì sao cần xem cohort?

**Gợi ý:** Tổng thể có thể che ảnh hưởng cục bộ; cần tính tử số/mẫu số theo region, version và hành trình, bảo đảm tập phân đoạn đủ request. Một sự cố tác động nghiêm trọng đến một nhóm nhỏ vẫn cần được phân cấp theo thực tế.

**Bài 4 — Không có log trước T0.** Bạn thấy log lỗi đầu tiên sau T0 ba phút, liệu có thể kết luận request lỗi chỉ bắt đầu sau đó?

**Gợi ý:** Không. Phải kiểm tra sampling, ingest lag, logging level, thời gian sự kiện, dịch vụ phát log và các đường lỗi trước khi instrumentation. Dùng SLI, traces và metric từ nguồn độc lập.

**Bài 5 — HTTP đã phục hồi nhưng đơn vẫn treo.** Sau rollback, p95 và 5xx về baseline; hàng nghìn đơn ở `pending`. Có thể đóng incident?

**Gợi ý:** Chưa. Cần kiểm tra queue/worker, retry/idempotency, đối soát trạng thái cuối, khả năng xử lý trùng và tỷ lệ hoàn thành hành trình. Đặt mốc T_recover theo tiêu chí nghiệp vụ đã thống nhất.

---

**Ghi nhớ:** So sánh trước và sau thời điểm bắt đầu sự cố là cách xác định **thay đổi nào xảy ra thật**, **ở đâu**, **khi nào** và **mức ảnh hưởng đến người dùng**. Hãy đo đúng T0, chọn baseline và cohort tương đương, liên kết nhiều nguồn bằng chứng, cảnh giác với trùng thời điểm và kiểm tra lại sau giảm thiểu. Từ đó Incident Command ra quyết định trên dữ liệu, truyền thông thận trọng và cải tiến hệ thống qua postmortem không đổ lỗi.

