# Phân biệt mất tín hiệu với dịch vụ đang hoạt động bình thường

> **Chương:** Phát hiện sự cố  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Mục tiêu thực hành:** Khi biểu đồ phẳng, không có request, alert im lặng hoặc dữ liệu mất hoàn toàn, xác định đó là **nhàn rỗi hợp lệ**, **mất khả năng quan sát**, **không còn người dùng đến được dịch vụ**, hay **dịch vụ đang suy giảm**. Kết quả xác minh phải hỗ trợ phân cấp tác động, Incident Command, điều tra, giảm thiểu, truyền thông, phục hồi và cải tiến runbook.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **giá trị 0**, **counter không tăng**, **không có traffic**, **không có chuỗi dữ liệu**, **mẫu đã cũ** và **hệ thống khỏe** — những khái niệm rất dễ bị đồng nhất nhầm.
2. Xác định **khi nào có lý do để mong đợi tín hiệu** dựa trên lịch nghiệp vụ, inventory dịch vụ, heartbeat, nguồn phát sự kiện và hợp đồng SLI.
3. Thiết kế phép kiểm tra phối hợp giữa **liveness của đường đo**, **tính mới của telemetry**, **mức hoạt động kỳ vọng** và **kết quả hành trình người dùng**.
4. Sử dụng PromQL có ý thức về `up`, `absent_over_time`, `increase`, `rate`, `timestamp`, dữ liệu ít và vector không tồn tại; tránh biến query rỗng thành “0 lỗi”.
5. Triage nhanh những trường hợp phản ánh người dùng không trùng với trạng thái dashboard; phân cấp incident theo tác động và rủi ro chứ không chỉ theo việc thiếu metric.
6. Xây dựng quy tắc cảnh báo, runbook và diễn tập cho tình huống dịch vụ ít lưu lượng, nguồn sự kiện hợp lệ nhàn rỗi, exporter ngừng gửi, client không tới được server và đường thông báo lỗi.
7. Xác nhận khôi phục **riêng** cho chức năng dịch vụ, khả năng quan sát và hậu quả tồn đọng.

## 2. Câu hỏi gốc: không thấy hoạt động có nghĩa là gì?

Một bảng điều khiển hiển thị số request mỗi giây bằng 0, không có dòng log lỗi mới và đường biểu diễn CPU gần như nằm ngang. Có ít nhất năm cách giải thích:

1. **Dịch vụ đang nhàn rỗi hợp lệ:** không có người dùng hoặc công việc đến hạn; process và telemetry vẫn hoạt động bình thường.
2. **Người dùng không tới được dịch vụ:** lỗi DNS, CDN, TLS, thiết bị hoặc frontend làm request không đi tới điểm đặt metric.
3. **Đường ghi nhận bị hỏng:** exporter, collector, scrape, ingestion, query hoặc dashboard không còn dữ liệu, trong khi service vẫn có thể xử lý request.
4. **Dịch vụ ngừng hoạt động:** process lỗi, network partition hoặc dependency khiến request không đến hoặc không được hoàn tất.
5. **Điểm đo không còn đại diện:** deploy đổi tên metric, label, sampling, route hoặc thuật toán phân loại sự kiện khiến đúng tín hiệu quan trọng bị bỏ sót.

Không thể chọn một khả năng chỉ từ một đường đồ thị phẳng. Cần kiểm chứng **nguồn dữ liệu còn sống không**, **lẽ ra có hoạt động không**, **luồng người dùng có hoàn tất không** và **đường cảnh báo có truyền được không**.

### 2.1. Sáu trạng thái dễ bị nhầm lẫn

| Hiện tượng | Phát biểu đúng | Điều chưa thể kết luận |
| --- | --- | --- |
| Giá trị gauge bằng `0`, mẫu cập nhật đều | Tại những thời điểm quan sát, đại lượng được instrument có giá trị 0 | Dịch vụ khỏe; hành trình người dùng thành công |
| Counter vẫn ở `42`, exporter vẫn scrape đều | Không có increment được quan sát trong khoảng đó | Không có người dùng, không có lỗi hoặc code path instrument hoạt động |
| `rate(counter[5m]) = 0` với mẫu hợp lệ | Counter không tăng trong cửa sổ hoặc ước lượng tốc độ bằng 0 | Không có traffic ở toàn hệ thống, không có giao dịch bị mất |
| Không có chuỗi cho bộ lọc | Query không tìm được dữ liệu phù hợp | Giá trị bằng 0 hay đối tượng thực sự không tồn tại |
| Có chuỗi nhưng timestamp/heartbeat quá cũ | Nguồn hoặc đường truyền tín hiệu có khả năng ngừng cập nhật | Bản thân dịch vụ chắc chắn đã chết |
| Synthetic end-to-end thành công trong khi traffic thực bằng 0 | Luồng thử nghiệm hoạt động tại các điều kiện đã kiểm tra | Tất cả vùng, phiên bản và tenant đang khỏe |

**Nguyên tắc:** chỉ được dùng “0” làm kết quả khi biết rõ **đã đo thứ gì, tại thời điểm nào, trên tập đối tượng nào**. “Không có bằng chứng lỗi” khác “có bằng chứng không lỗi”.

### 2.2. Bốn câu hỏi dùng trong ca trực

1. **Expected:** Có lý do để mong đợi dữ liệu hoặc hoạt động lúc này không?
2. **Observed:** Thực tế đo được 0, đứng yên, biến mất hay thất bại?
3. **Measurement health:** Đường thu thập và cảnh báo có đủ mới, đủ bao phủ không?
4. **User impact:** Có bằng chứng độc lập rằng người dùng vẫn truy cập và hoàn tất việc quan trọng?

Đây là khung tư duy xuyên suốt bài học. Nếu chưa có bằng chứng, đánh dấu **chưa xác định (UNKNOWN)** và gán người chịu trách nhiệm xác minh; đừng tự động tô xanh.

## 3. Phân biệt không có sự kiện với không có telemetry

### 3.1. Hoạt động nghiệp vụ có thể hợp lệ bằng 0

Ví dụ dịch vụ xuất hóa đơn chạy **một lần lúc 02:00**, xử lý xong đến 02:20 rồi nhàn rỗi cả ngày. Tại 14:00:

- `invoices_processed_total` không tăng trong 5 phút là **bình thường**.
- `up` của exporter vẫn bằng 1 và có mẫu mới.
- Heartbeat của scheduler vẫn cập nhật.
- Bản chạy 02:00 đã có kết quả đối soát hợp lệ trước deadline.
- Synthetic đọc một hóa đơn thử đã chốt vẫn thành công.

Nếu đặt cảnh báo “`rate(invoices_processed_total[5m]) == 0` thì page”, đội trực sẽ bị báo động giả gần như cả ngày.

### 3.2. Metric đứng yên vì exporter không còn cập nhật

Trái lại, một exporter có thể trả lại cùng nội dung cũ qua HTTP sau khi worker bị kẹt; Prometheus vẫn scrape thành công. Khi đó:

- `up == 1` nếu endpoint scrape vẫn trả lời thành công.
- Counter vẫn giữ nguyên vì worker không thực hiện thao tác.
- Nếu exporter có gauge “last successful business operation”, giá trị cũ không nói riêng vì worker hỏng hay vì không có công việc.
- Nếu có **heartbeat được cập nhật độc lập bởi vòng lặp khỏe đúng nghĩa**, nó có thể cho thấy một thành phần ngừng tiến triển.
- Nếu heartbeat chỉ được cập nhật bởi HTTP exporter thread, nó **chỉ chứng minh exporter thread còn chạy**, không chứng minh consumer còn xử lý.

Hợp đồng heartbeat phải nêu rõ **thành phần nào làm nó tăng** và điều gì được chứng minh. “Có heartbeat” không đồng nghĩa mọi chức năng bên trong đã khỏe.

### 3.3. Mất chuỗi không có nghĩa counter bằng 0

Một counter Prometheus có thể được tạo **chỉ khi một nhánh code chạy lần đầu**. Nếu chưa từng có error, series `errors_total{type="timeout"}` có thể hoàn toàn không tồn tại. Đây là hành vi instrument có thể xảy ra mà không nhất thiết là outage.

Ngược lại, khi series vốn thường xuất hiện nhưng đột nhiên biến mất sau deploy, có thể do đổi label/metric, mất scrape hay exporter bị xóa khỏi discovery.

Để phân biệt phải biết:

- Series **nào phải luôn tồn tại** nhờ được khởi tạo trước (ví dụ counter kết quả có label `result="good|bad"`).
- Những series **chỉ xuất hiện theo sự kiện** (ví dụ từng loại lỗi hiếm).
- Tập target và cohort được kỳ vọng.
- Trạng thái `up`, heartbeat và nguồn thay thế.
- Lịch deploy hoặc thay đổi schema/nhãn ngay trước lúc mất tín hiệu.

Một dashboard dùng `or vector(0)` hoặc phép điền giá trị 0 có thể **che hoàn toàn** việc chuỗi bị mất. Việc fill-zero chỉ phù hợp khi semantics đã được xác minh là “thiếu series nghĩa là không có sự kiện”, và luôn phải đi kèm kiểm tra telemetry health riêng.

## 4. Hợp đồng “tín hiệu kỳ vọng” là điều kiện tiên quyết

Không thể phân biệt nhàn rỗi bình thường với mất tín hiệu nếu không biết điều gì **đáng lẽ phải xảy ra**.

### 4.1. Bốn hợp đồng cần tách biệt

| Hợp đồng | Câu hỏi cụ thể | Ví dụ |
| --- | --- | --- |
| **Inventory** | Service, exporter, worker, vùng, probe nào phải tồn tại? | Mỗi region của checkout phải có 4 worker target |
| **Measurement** | Tín hiệu nào phải xuất hiện và cập nhật theo nhịp nào? | Scrape mỗi 30 giây, heartbeat collector mỗi 60 giây |
| **Workload** | Khi nào có yêu cầu hoặc công việc hợp lệ để xử lý? | Batch 02:00 hằng ngày; webhook có thể không phát sinh nhiều giờ |
| **User outcome** | Nếu có công việc, khi nào phải có kết quả tốt? | 99,9% job đủ điều kiện được xác nhận trước deadline 5 phút |

Một rule “mất tín hiệu” chỉ có thể kiểm chứng đúng nếu biết **đối tượng kỳ vọng** và **nhịp thời gian kỳ vọng**. Còn một rule “không xử lý được job” cần thêm **nguồn xác nhận đã có job đến hạn**.

### 4.2. Lịch làm việc và khoảng nhàn rỗi hợp lệ

Hệ thống có thể thuộc một trong những loại:

- **Liên tục có traffic đáng kể:** frontend công khai, API lớn; mất traffic đột ngột so với baseline là tín hiệu quan trọng.
- **Có tính chu kỳ:** cron, ETL, batch cuối ngày; chỉ kỳ vọng hoạt động trong khoảng đã định.
- **Theo yêu cầu và lưu lượng thấp:** báo cáo hiếm, tích hợp đối tác ít dùng; khoảng 0 request có thể kéo dài.
- **Theo sự kiện:** consumer xử lý khi broker có message; không có message mới có thể hoàn toàn bình thường.
- **Nhận sự kiện từ nhà cung cấp:** partner push webhook không cố định; không có webhook không tự chứng minh hệ mình hỏng.

Hãy ghi lịch ở **múi giờ và calendar cụ thể**, tính ngày nghỉ, kỳ bảo trì, tháng ngắn, giờ cao điểm và điều kiện nguồn phát hiện có hoạt động. Không dùng “giờ làm việc” để miễn trừ cảnh báo cho một chức năng thiết yếu phục vụ 24/7 nếu thực tế vẫn có người sử dụng.

### 4.3. Ví dụ hợp đồng cho webhook consumer

| Thành phần | Kỳ vọng | Cách đo |
| --- | --- | --- |
| Worker target | 2 worker cho provider B tại production region-a | Inventory và service discovery |
| Exporter | Scrape mới mỗi 30 giây | `up`, scrape duration, expected target count |
| Process heartbeat | Mỗi 60 giây cập nhật timestamp | Gauge heartbeat do vòng lặp được định nghĩa rõ |
| Input | Không có nhịp cố định; có thể 0 sự kiện hợp lệ | Counter sự kiện nguồn hoặc broker offset, không alert `rate=0` đơn lẻ |
| Output | Mỗi sự kiện đã nhận phải có kết quả cuối trong 3 phút | Domain outcome, pending age, DLQ, đối soát |
| Probe | Mỗi 5 phút chạy giao dịch thử không gây side effect thật | Synthetic E2E, xác nhận output và idempotency |
| Notification | Watchdog ngoài kiểm chứng đường alert theo lịch | Receiver ngoài và kênh trực dự phòng |

Nếu upstream báo đã gửi 200 callback còn phía consumer ghi nhận 0, đó là **khoảng chênh kỳ vọng–quan sát** rất khác so với upstream không hề gửi callback.

## 5. Trạng thái quan sát không nên chỉ có xanh và đỏ

Một trạng thái vận hành hữu ích có thể gồm:

| Trạng thái | Điều kiện tiêu biểu | Cách xử lý |
| --- | --- | --- |
| **HEALTHY_ACTIVE** | Có thao tác đủ điều kiện, telemetry tin cậy, SLI kết quả đạt | Theo dõi bình thường |
| **HEALTHY_IDLE** | Không có thao tác đến hạn, nguồn và telemetry vẫn khỏe, synthetic phù hợp thành công | Theo dõi bình thường; không page chỉ vì lưu lượng 0 |
| **DEGRADED** | Có bằng chứng kết quả người dùng không đạt hoặc rủi ro nghiêm trọng | Triage và kích hoạt incident theo policy |
| **OBSERVABILITY_DEGRADED** | Thiếu hoặc cũ telemetry, kiểm chứng độc lập chưa thấy tác động | Sửa hệ đo, duy trì kiểm chứng thay thế, đánh giá rủi ro |
| **UNKNOWN** | Không đủ bằng chứng phân biệt nhàn rỗi/lỗi hoặc không có nguồn độc lập | Giao owner, hạn xác minh, có thể nâng mức nếu rủi ro cao |
| **NOT_APPLICABLE** | Theo lịch hiện không có đối tượng hay cửa sổ SLI được yêu cầu đánh giá | Không ghi lỗi/đạt tùy tiện; báo rõ điều kiện loại trừ |

Một doanh nghiệp không nhất thiết hiển thị đúng sáu tên trạng thái; điều quan trọng là **không ép UNKNOWN và NOT_APPLICABLE thành HEALTHY**.

### 5.1. Sơ đồ quyết định

```mermaid
flowchart TD
    A[Không thấy request, event hoặc metric mới] --> B{Nguồn đo có còn mới và đủ inventory?}
    B -- Không --> C[OBSERVABILITY_DEGRADED / UNKNOWN]
    C --> D[Kiểm chứng synthetic, RUM, nguồn nghiệp vụ và support]
    D --> E{Có tác động hoặc nguy cơ đáng kể?}
    E -- Có --> F[DEGRADED: escalate theo tác động]
    E -- Chưa rõ --> G[Owner kiểm tra telemetry, deadline và nguồn độc lập]
    B -- Có --> H{Có công việc hợp lệ đã đến hạn?}
    H -- Không --> I[Kiểm tra source heartbeat, lịch và probe]
    I --> J{Bằng chứng nhàn rỗi hợp lệ?}
    J -- Có --> K[HEALTHY_IDLE]
    J -- Chưa rõ --> G
    H -- Có --> L{Kết quả nghiệp vụ đạt đúng hạn?}
    L -- Có --> M[HEALTHY_ACTIVE]
    L -- Không --> F
    G --> B
```

Sơ đồ là công cụ triage, không phải chứng minh logic tuyệt đối. Với **giao dịch tài chính sai, mất dữ liệu hoặc sai quyền truy cập**, cần escalation chuyên biệt ngay khi có dấu hiệu đáng tin, không chờ mọi nhánh kiểm tra hoàn tất.

## 6. Sự khác biệt giữa “dịch vụ không nhận traffic” và “không còn người dùng”

Đây là một điểm mù lớn: khi kết nối từ thiết bị tới server bị hỏng, **server không thể đếm những request chưa từng tới nó**.

### 6.1. Ví dụ

Một app di động mới có lỗi cấu hình DNS. Một số người dùng không thể tải màn hình đăng nhập, nên **không có request tới identity API**. Tỷ lệ HTTP 5xx tại identity API có thể thấp hơn trước, CPU giảm, throughput giảm. Nếu chỉ nhìn server, hệ thống trông nhẹ tải.

Nguồn có thể giúp phân biệt:

- **RUM/client telemetry**, nếu app còn gửi được lỗi qua đường độc lập.
- **Synthetic từ mạng/vùng ngoài** thực hiện hành trình từ DNS/TLS đến kết quả cuối.
- **CDN, edge, gateway**, số phiên mở app và số lần bắt đầu hành trình.
- **Support/đối tác**, phản ánh người dùng không truy cập được.
- **Số kết quả nghiệp vụ**, ví dụ phiên đăng nhập hợp lệ hoặc đơn hàng hoàn thành, so với nhu cầu kỳ vọng.

Một synthetic chạy trong data center có thể bỏ qua chính điểm hỏng của người dùng. Cần đặt điểm kiểm thử theo **đường đi thực**, không chỉ gọi HTTP nội bộ.

### 6.2. Cẩn trọng với baseline traffic

Một hệ thống có traffic giảm 40% so với cùng giờ hôm qua. Có thể vì:

- Sự cố người dùng không truy cập được.
- Nhu cầu thật giảm do cuối tuần, lễ hoặc sự kiện sản phẩm.
- Chiến dịch kết thúc hoặc feature đã được tắt theo kế hoạch.
- Một cohort/nhà cung cấp bị ảnh hưởng, các cohort khác vẫn bình thường.
- Instrumentation thay đổi sau deploy.
- Đồng hồ, bộ lọc hoặc ingestion làm số đo bị sai.

**Traffic anomaly** nên mở đường **điều tra nguyên nhân và tác động**, không tự kết luận outage. Đối chiếu cùng ngày trong tuần, giờ địa phương, cohort, funnel conversion, trạng thái probe và telemetry health. Với hành trình quan trọng, sự sụt đột ngột dù số 5xx bằng 0 vẫn đáng xem xét nhanh.

## 7. Hiểu Prometheus: `up`, chuỗi vắng và mẫu cũ

### 7.1. `up` cho biết gì?

Trong Prometheus, metric `up` do phía Prometheus tạo cho target scrape:

- `up = 1`: lần scrape mục tiêu thành công theo tiêu chí scrape.
- `up = 0`: mục tiêu vẫn được biết trong cấu hình/discovery nhưng scrape thất bại.
- **Không tồn tại chuỗi `up` cho target kỳ vọng**: có thể target đã biến mất khỏi discovery, bị đổi selector/nhãn hoặc hệ lưu trữ/quy tắc truy vấn không còn dữ liệu.

`up = 1` **không chứng minh** API người dùng, consumer, database hay kết quả nghiệp vụ đều hoạt động. Nó cũng không chứng minh mọi metric cần thiết còn được phát đúng: exporter có thể trả HTTP 200 nhưng bỏ một metric quan trọng.

### 7.2. `absent_over_time` hoạt động ra sao?

Hàm `absent_over_time(v[10m])` trả tín hiệu khi **không có mẫu nào** khớp bộ lọc trong toàn bộ cửa sổ. Nó không tự biết danh sách target nào đáng lẽ phải tồn tại và không phát hiện thiếu 1 trong 10 target nếu 9 target còn dữ liệu.

```promql
# Có target vẫn được khám phá nhưng scrape thất bại:
up{job="checkout-worker"} == 0
```

```promql
# Trong 10 phút không có bất kỳ chuỗi up nào khớp cả job/vùng này:
absent_over_time(
  up{job="checkout-worker", region="region-c"}[10m]
)
```

Hai cảnh báo giải quyết hai tình huống khác nhau. Nếu còn 2 target trong khi phải có 4, cả `up==0` và `absent_over_time` có thể không báo vì 2 target đang trả lời bình thường. Do đó cần **inventory kỳ vọng** và phép so sánh số target, có đường theo dõi inventory mất dữ liệu riêng.

### 7.3. Số target thực và số target kỳ vọng

Nếu có gauge `expected_scrape_targets{job="checkout-worker",region="region-c"} 4` được phát từ một nguồn cấu hình/inventory đủ tin cậy, có thể so với số chuỗi `up` trong từng nhóm.

```promql
# Số target thực còn được biết trong discovery, kể cả up=0.
count by (job, region) (
  up{job="checkout-worker"}
)
```

Truy vấn `count` đơn lẻ có thể **không trả chuỗi** nếu cả vùng đã biến mất. Khi thiết kế rule so sánh, cần bảo toàn phía **expected inventory** để thiếu toàn bộ nhóm vẫn hiện ra. Ví dụ minh họa:

```promql
(
  expected_scrape_targets{job="checkout-worker"}
  -
  on (job, region)
  (
    count by (job, region) (
      up{job="checkout-worker"}
    )
    or on (job, region)
    (0 * expected_scrape_targets{job="checkout-worker"})
  )
) > 0
```

Ở đây vế `or` đưa số target thực về 0 **chỉ tại những nhóm có inventory kỳ vọng nhưng không có dữ liệu `up`**. Tuy vậy, nếu **chính nguồn inventory cũng mất** thì rule không đủ thông tin; cần watchdog riêng cho inventory và giám sát backend/query. Phải kiểm tra tính khớp nhãn, service discovery, các replica và hành vi cấu hình rule trước khi đưa vào sản xuất. Không dùng inventory được sinh hoàn toàn từ chính target đang mất: điều đó có thể khiến số expected cũng giảm theo và che lỗi.

### 7.4. Counter không tăng không phải metric mất

Giả sử `webhook_messages_processed_total` được khởi tạo và scrape liên tục:

```promql
# Số message được xử lý trong 15 phút.
sum by (provider, region) (
  increase(webhook_messages_processed_total[15m])
)
```

Kết quả 0 chỉ nói **counter không ghi thêm message** trong cửa sổ; có thể do upstream không gửi, consumer không đọc, event bị drop, mã instrument lỗi hoặc toàn bộ công việc đã được xử lý từ trước. Để phân biệt, cần số sự kiện **nguồn đã phát**, broker lag và heartbeat/đầu ra nghiệp vụ.

Ngoài ra `increase` là phép ngoại suy từ mẫu counter để ước lượng mức tăng, nên đôi khi có giá trị không nguyên khi cửa sổ không khớp kỳ scrape. Không nên ép giá trị thành số message tuyệt đối chính xác cho mục đích đối soát tài chính; dùng nguồn domain events/ledger cho kết quả nghiệp vụ chuẩn.

### 7.5. Timestamp cũ và staleness

Trong PromQL, `timestamp(metric)` trả timestamp của mẫu được chọn. Với chuỗi được cập nhật liên tục, khoảng cách `time()-timestamp(metric)` thường nhỏ. Nhưng trong Prometheus, cơ chế **lookback và stale markers** có thể làm chuỗi cũ **biến mất khỏi instant query**; lúc đó phép trừ không trả tuổi lớn mà **không trả chuỗi**.

```promql
# Minh họa: nếu một chuỗi còn được instant selector chọn,
# xem tuổi của timestamp mẫu được chọn.
time() - timestamp(
  telemetry_heartbeat_timestamp_seconds{
    service="checkout-worker"
  }
)
```

Phải kết hợp kiểm tra `absent_over_time`, `up`, inventory và heartbeat theo hợp đồng thay vì tin vào một truy vấn timestamp duy nhất.

### 7.6. Heartbeat hoạt động độc lập với traffic

Giả sử gauge sau đây lưu **Unix timestamp lúc thành phần được kiểm tra hoàn tất vòng lặp heartbeat**:

```promql
# Cảnh báo khi heartbeat cập nhật lần cuối quá 5 phút.
(
  time() -
  component_heartbeat_timestamp_seconds{
    component="checkout-consumer"
  }
) > 300
```

Nếu process chết và series biến mất, biểu thức có thể không trả chuỗi; cần thêm:

```promql
absent_over_time(
  component_heartbeat_timestamp_seconds{
    component="checkout-consumer",region="region-c"
  }[10m]
)
```

Cảnh báo heartbeat phải biết **nhịp kỳ vọng**, **thành phần phát** và **giới hạn sai lệch đồng hồ**. Nếu heartbeat được cập nhật bởi exporter sidecar dù consumer treo, nó không chứng minh consumer khỏe; phải thêm consumer loop progress hoặc synthetic/domain outcome.

## 8. Không có mẫu SLI khác với SLI đạt 100%

Với SLI kiểu tỷ lệ:

\[
\text{SLI}=\frac{\text{số thao tác hợp lệ đạt tiêu chí}}{\text{tổng thao tác hợp lệ}}
\]

Nếu mẫu số bằng 0, biểu thức **không có tỷ lệ thành công có ý nghĩa** cho cửa sổ đó. Không được báo 100% theo phép tính `0/0` hoặc tự điền giá trị 0 lỗi.

### 8.1. Một ví dụ dễ nhầm

| Cửa sổ | Good | Bad | Kết quả hợp lý |
| --- | ---: | ---: | --- |
| 10:00–10:05 | 200 | 0 | SLI 100% với 200 thao tác hợp lệ |
| 10:05–10:10 | 0 | 0 | Không có thao tác; SLI tỷ lệ sự kiện **không xác định cho cửa sổ đó** |
| 10:10–10:15 | 0 | 20 | SLI 0% nếu 20 thao tác đủ điều kiện đã kết luận thất bại |
| 10:15–10:20 | Không đo được | Không đo được | **UNKNOWN**, không phải SLI 100% hay 0% |

Trong hệ thống SLO theo cửa sổ cuộn 30 ngày, khoảng 5 phút không có thao tác **không thêm sự kiện tốt hay xấu** vào tử/mẫu; điều này khác với SLO đo theo phút khả dụng, nơi từng phút có thể có trạng thái đo riêng theo hợp đồng. Cách quy đổi và báo cáo phải dựa vào đúng định nghĩa SLO.

### 8.2. Khi lưu lượng thấp

Ví dụ một API chỉ có 3 yêu cầu hợp lệ mỗi ngày và 1 yêu cầu không đạt: tỷ lệ lỗi 33,3% là số liệu có thật trong tập nhỏ, nhưng **không tự chứng minh outage diện rộng**. Cần xét:

- Giá trị và nguy cơ của thao tác đó: có thể là thanh toán, phục hồi dữ liệu, đổi quyền.
- Số request, cohort, thời điểm, khả năng lặp lại.
- Synthetic ngoài vào, nguồn đối tác hoặc đối soát domain.
- Cửa sổ quan sát phù hợp và điều kiện deadline.
- Cảnh báo theo **sự kiện quan trọng** thay vì chỉ theo tỷ lệ.

Không dùng yêu cầu “phải có 100 request” để tự động bỏ qua một giao dịch sai không thể đảo ngược. Điều kiện số mẫu phải phục vụ việc **giảm nhiễu thống kê**, không triệt tiêu tuyến escalation rủi ro cao.

## 9. Phát hiện nguồn không gửi và đích không nhận trong pipeline sự kiện

Một dịch vụ bất đồng bộ cần so sánh ít nhất **đầu vào kỳ vọng**, **đầu vào ghi nhận**, **tiến độ xử lý** và **đầu ra nghiệp vụ**.

```mermaid
flowchart LR
    A[Nhà cung cấp / producer] -->|Events| B[Broker]
    B --> C[Consumer]
    C --> D[Domain state / read model]
    A --> E[Đối soát nguồn phát]
    B --> F[Broker offsets / queue age]
    C --> G[Heartbeat / worker progress]
    D --> H[Completion / correctness / freshness]
    E --> I[Đối chiếu]
    F --> I
    G --> I
    H --> I
    I --> J[Healthy idle / Missing signal / Impact / Unknown]
```

### 9.1. Các trạng thái có thể xảy ra

| Producer | Broker | Consumer | Đầu ra nghiệp vụ | Diễn giải cần xác minh |
| --- | --- | --- | --- | --- |
| Không có sự kiện mới **hợp lệ** | Không có message | Consumer khỏe, heartbeat mới | Không có job đến hạn | Có thể là **nhàn rỗi hợp lệ** |
| Producer xác nhận đã gửi | Broker không có event | Consumer nhàn rỗi | Không có output | Mất sự kiện trên đường ingest hoặc xác nhận sai từ producer |
| Broker có message đến hạn | Consumer không tiến triển | Job tồn/queue age tăng | Không có output | Consumer bị kẹt hoặc không nhận assignment |
| Broker đã tiêu thụ hết | Consumer báo xử lý xong | Kết quả thiếu/sai | Đầu ra không đạt | Ack nhầm, drop, sai logic hoặc write lỗi |
| Telemetry consumer biến mất | Chưa biết | Chưa biết | Synthetic/domain outcome chưa kiểm tra | **UNKNOWN** cho tới khi có kiểm chứng |
| Producer không gửi | Traffic người dùng cũng giảm | Telemetry khác bình thường | Hành trình bị chặn ở client | Có thể là sự cố trước ranh giới backend |

### 9.2. Bộ chỉ số cần theo dõi

- `producer_events_accepted_total` hoặc bằng chứng upstream có ý nghĩa nghiệp vụ.
- Broker message count, partition offset, lag và tuổi message đang chờ.
- Consumer processed/failed count, heartbeat và last-progress timestamp.
- DLQ, retry count và age của công việc chưa có kết quả cuối.
- SLI **completion within deadline** cho mỗi thao tác logic.
- Sự khác biệt giữa **số sự kiện nguồn đã đến hạn** và **số kết quả đích đã được xác nhận**, dùng cùng cutoff/cohort.
- Chất lượng telemetry: expected consumer targets, scrape/collector/ingest.

Không lấy `producer_count(10m) - consumer_count(10m)` làm số event thất lạc tuyệt đối nếu processing có độ trễ qua cửa sổ, retry hoặc dữ liệu đến muộn. Đối soát chính xác nên theo **operation ID, partition/offset, cutoff hoặc watermark thống nhất**.

## 10. Tín hiệu im lặng ở lịch batch: kiểm tra theo deadline

### 10.1. Ví dụ cron ban đêm

Một báo cáo chạy 01:00–01:30 mỗi ngày. Trong ca trực buổi chiều, metric `batch_jobs_completed_total` không đổi là bình thường. Nhưng đến 01:40 mà **không có bản báo cáo hợp lệ cho kỳ ngày hôm đó**, đó có thể là sự cố dù CPU và HTTP đều bình thường.

Cần theo dõi:

- `expected_run_at`: kỳ chạy dự kiến, theo múi giờ/calendar được định nghĩa.
- `run_started_at`: scheduler thực sự bắt đầu.
- `run_completed_at`: job kết thúc xử lý.
- `result_published_at`: báo cáo đã được công bố.
- `source_cutoff` và số bản ghi expected/observed.
- `business_deadline`: thời điểm người dùng cần kết quả đầy đủ, đúng.

Một job báo `SUCCESS` chỉ chứng minh code kết thúc theo tiêu chí của job; để xác nhận báo cáo đúng cần **completeness, freshness và correctness**.

### 10.2. Trường hợp không có kỳ chạy hợp lệ

Nếu lịch báo cáo là “mỗi ngày làm việc lúc 01:00”, ngày nghỉ có thể không có run. Không nên page chỉ vì hôm đó không xuất bản, **nếu hợp đồng đã quy định không có kỳ chạy**. Ngược lại, đừng suy “hôm nay là ngày nghỉ” khi yêu cầu báo cáo hoặc chức năng vẫn phục vụ 24/7.

Lịch kỳ vọng nên là dữ liệu được quản lý, có kiểm thử cho ngày cuối tháng, chuyển múi giờ và các thay đổi lịch. Kỳ chạy bị bỏ qua phải có lý do và owner, không dùng silence vô hạn.

## 11. Synthetic, heartbeat và bằng chứng độc lập

### 11.1. Heartbeat không thay thế synthetic

Heartbeat cho biết một **thành phần hoặc vòng lặp** đang gửi tín hiệu đúng nhịp. Nó không nhất thiết chứng minh:

- API có thể truy cập từ mạng của người dùng.
- Authentication thực sự hoạt động với tài khoản hợp lệ.
- Callback từ đối tác nhận và xử lý đúng.
- Queue không có thông điệp bị ack nhầm.
- Báo cáo đã được xuất bản đúng và đủ mới.

Synthetic end-to-end có thể đi qua DNS/TLS, giao diện, API và trạng thái cuối để kiểm tra một hành trình hoàn chỉnh. Nhưng synthetic cũng có giới hạn: tài khoản test hết hạn, fixture lỗi, một vùng đo không đại diện mọi nơi và kiểm tra giả có thể gây side effect nếu không được thiết kế an toàn.

### 11.2. Các nguồn đối chứng và điều chúng chứng minh

| Phép đối chứng | Hữu ích khi nào? | Điều cần cảnh giác |
| --- | --- | --- |
| Probe ngoài vùng/cloud chính | Khi traffic backend đột ngột mất, DNS/CDN nghi ngờ | Cùng DNS hoặc credential có thể là lỗi chung |
| RUM/client error | Khi frontend/app phiên bản mới không tới server | Client crash trước telemetry, ad blocker, sampling |
| Ledger/domain events | Khi API trả 202 hoặc metrics service mất | Độ trễ, cutoff, nguồn có thẩm quyền và đối soát |
| Support/partner | Khi người dùng thực gặp lỗi nhưng dashboard xanh | Ticket trùng, độ trễ báo, thiên lệch người gửi |
| Telemetry canary qua ingestion | Khi exporter/backend/query nghi ngờ | Canary thành công không chứng minh mọi cohort đủ |
| Watchdog thông báo ngoài băng | Khi rule hoặc đường paging im lặng | Watchdog có thể vẫn chạy khi riêng exporter của dịch vụ hỏng |

**Độc lập** phải được hiểu theo failure domain: mạng, vùng, nhà cung cấp, credential, IAM, DNS, cluster và dữ liệu nguồn. Hai dashboard cùng đọc một Prometheus không phải hai phép xác minh độc lập.

### 11.3. Dead-man's switch cho đường cảnh báo

Nếu alert router/người trực không nhận heartbeat định kỳ, một receiver bên ngoài có thể báo rằng **đường cảnh báo chính đã mất khả năng giao thông báo**. Đây là kiểm tra hữu ích vì quy tắc “Prometheus down” chạy trong chính Prometheus có thể không chạy khi Prometheus thật sự hỏng.

Tuy nhiên, watchdog định kỳ có thể tiếp tục gửi khi chỉ một nhóm exporter bị chết. Vì thế cần cả:

1. **Canary toàn tuyến** từ nguồn phát → collector/ingest → query → rule → router → receiver, và
2. **Kiểm tra completeness của nguồn telemetry** theo inventory/cohort, và
3. **Kiểm tra chức năng người dùng thực** bằng synthetic hoặc kết quả nghiệp vụ.

Không dùng một watchdog duy nhất để kết luận toàn bộ observability vẫn khỏe.

## 12. Thiết kế cảnh báo không nhầm “không có tín hiệu” với “bình thường”

Một cấu trúc thực tế là **ba lớp cảnh báo độc lập về ý nghĩa**:

| Lớp | Ví dụ trigger | Đường xử lý |
| --- | --- | --- |
| **Chất lượng dịch vụ** | Checkout không hoàn tất đúng hạn, synthetic fail, data correctness sai | Đánh giá tác động; page/Incident Command nếu nghiêm trọng |
| **Chất lượng telemetry** | Mất expected target, heartbeat cũ, collector drop, không có dữ liệu theo contract | Khôi phục quan sát; dùng nguồn ngoài băng, có thể incident monitoring |
| **Sự kiện kỳ vọng không xảy ra** | Batch quá deadline, producer xác nhận gửi nhưng đích không thấy, traffic rơi bất thường | Điều tra theo lịch và nguồn nghiệp vụ; escalate nếu có tác động |

### 12.1. Ví dụ tổ hợp điều kiện

```text
CASE 1 — Idle hợp lệ
  source_events_due = 0
  telemetry_fresh = true
  expected_targets_present = true
  synthetic_or_business_check = pass
  => HEALTHY_IDLE (không page vì processed_rate = 0)

CASE 2 — Mất telemetry
  telemetry_fresh = false OR expected_targets_present = false
  service_impact = not_yet_verified
  => OBSERVABILITY_DEGRADED / UNKNOWN
     mở kiểm chứng ngoài băng, có owner và hạn xác minh

CASE 3 — Có công việc mà không có output
  source_events_due > 0
  deadline_passed = true
  completed_operations = 0 OR completion_below_objective
  => DEGRADED; đánh giá tác động và severity

CASE 4 — Không còn người dùng tới được API
  server_request_rate = 0
  expected_user_activity = significant
  external_synthetic = fail OR verified_user_reports = present
  => nghi ngờ DEGRADED, không coi request_rate=0 là healthy

CASE 5 — Mất dữ liệu và có bằng chứng người dùng lỗi
  telemetry_fresh = false
  independent_business_check = fail
  => xử lý song song incident dịch vụ và monitoring
```

Đây là logic minh họa, không phải cú pháp alert rule. Khi thiếu một nguồn, kết quả tổng hợp nên **UNKNOWN** thay vì tự thay dữ liệu chưa có bằng `false`.

### 12.2. Ngưỡng phải phù hợp rủi ro

- **Không có traffic bình thường** không nhất thiết page, nhưng **không có telemetry trên dịch vụ quan trọng** có thể khiến đội không phát hiện outage sau đó.
- **Một sự kiện nghiêm trọng** như sai số dư, thanh toán trùng hoặc sai quyền truy cập có thể cần escalation ngay, bất kể lượng traffic thấp.
- **Tốc độ tiêu hao error budget (burn rate)** chỉ đo được khi SLI có tử/mẫu đáng tin; không tính error rate trên mẫu số 0 như một giá trị thực.
- **Cảnh báo dự báo capacity** có thể cần xử lý trước khi SLI bị ảnh hưởng, nhưng nên định tuyến khác cảnh báo có tác động người dùng.
- **Silence và maintenance window** phải có phạm vi, thời hạn và owner; không để một sự kiện mất dữ liệu thật bị im lặng vô hạn.

## 13. Triage thực tế trong 10 phút đầu

> 10 phút chỉ là khung luyện tập để hỗ trợ hành động có thứ tự; thời hạn thực tế phụ thuộc chính sách incident của đơn vị. Những dấu hiệu tổn thất cao cần xử lý theo tuyến khẩn ngay.

```mermaid
flowchart TD
    A[Không có tín hiệu / biểu đồ phẳng / traffic 0] --> B[Ghi lúc thấy mẫu cuối và phạm vi nguồn]
    B --> C{Những target / heartbeat kỳ vọng còn hoạt động?}
    C -- Không --> D[Mất quan sát: kiểm tra collector, scrape, ingest, query]
    C -- Có --> E{Có công việc đã đến hạn hoặc nhu cầu người dùng kỳ vọng?}
    E -- Không --> F[Kiểm chứng lịch, upstream idle và probe]
    F --> G{Đủ bằng chứng nhàn rỗi hợp lệ?}
    G -- Có --> H[Healthy idle; duy trì monitoring]
    G -- Chưa --> I[Unknown; owner kiểm chứng]
    E -- Có --> J[Kiểm tra result cuối, timeout, backlog, SLI]
    J --> K{Kết quả đã đạt?}
    K -- Không --> L[Incident theo tác động/rủi ro]
    K -- Có --> M[Healthy active / hoạt động bình thường]
    D --> N[Synthetic / RUM / đối soát nguồn độc lập]
    N --> O{Đã thấy tác động người dùng?}
    O -- Có --> L
    O -- Chưa rõ --> I
```

### 13.1. Checklist có thể thực hiện ngay

1. **Cụ thể hóa hiện tượng:** metric nào không tăng/mất, từ mấy giờ, ở region/service nào?
2. **Kiểm tra hiện trạng đo:** `up`, expected inventory, scrape, collector, timestamp mẫu, heartbeat, query và quyền truy cập.
3. **Hỏi upstream có việc không:** source events, broker offsets, lịch batch, user journey started, traffic edge/CDN.
4. **Kiểm tra kết quả cuối:** hoàn tất đúng hạn, tính đúng đắn, độ mới dữ liệu, số yêu cầu tồn, DLQ.
5. **Đối chiếu độc lập:** synthetic ngoài vào, RUM, support/đối tác, domain reconciliation.
6. **Phân loại:** idle hợp lệ, monitoring degraded, service degraded hay unknown; ghi điều chắc chắn và giả thuyết.
7. **Quyết định vận hành:** severity dựa trên tác động/rủi ro; có owner và thời điểm đánh giá lại.
8. **Thực hiện biện pháp an toàn:** khôi phục collector, rollback thay đổi, giảm rollout, bảo vệ giao dịch khỏi retry trùng tùy nguyên nhân đã được đánh giá.
9. **Cập nhật timeline:** thời điểm mất tín hiệu, bắt đầu tác động, xác minh, mitigation, visibility restored.
10. **Xác nhận phục hồi hai mặt:** service và telemetry, chưa kể backlog/tác động tồn.

Không yêu cầu phải có hai nguồn đỏ trước khi hành động với nghi ngờ lỗi dữ liệu hoặc thanh toán; một bằng chứng độc lập đủ đáng tin có thể đã đủ để cần điều phối.

## 14. Ma trận quyết định và phân cấp incident

| Tình huống | Tác động user đã xác minh? | Monitoring đáng tin? | Hướng quyết định |
| --- | --- | --- | --- |
| API ít traffic trong đêm, exporter và synthetic khỏe | Không thấy ảnh hưởng; công việc chưa đến hạn | Có | Nhàn rỗi hợp lệ; không page chỉ vì zero traffic |
| Exporter vùng quan trọng biến mất, synthetic vẫn pass | Chưa xác minh suy giảm dịch vụ | Không đầy đủ | Điều tra incident về observability theo policy; duy trì kiểm chứng ngoài |
| Traffic ở gateway giảm 90%, probe ngoài fail, ticket cùng triệu chứng | Có dấu hiệu mạnh hoặc đã xác minh | Có thể đủ ở edge, thiếu ở backend | Escalate sự cố dịch vụ; xem DNS/CDN/TLS/client |
| Source có 100 event đến hạn, consumer processed 0 | Có nguy cơ chậm/thiếu kết quả | Có đủ để đối chiếu | Triage backlog và impact; mở incident nếu vượt deadline/rủi ro |
| Business outcome sai, exporter vẫn khỏe | Có | Có thể khỏe về telemetry nhưng metric đo sai thứ | Incident theo correctness; sửa SLI/instrumentation |
| Không có sample, không có probe ngoài, không thể liên hệ đối tác | Chưa xác định | Không | UNKNOWN; kích hoạt phương án kiểm chứng dự phòng, nâng mức theo mức rủi ro |
| Synthetic fail chỉ ở một vị trí, các đường khác bình thường | Chưa chắc | Có nhiều nguồn | Kiểm tra fixture/mạng vùng đó; không khẳng định outage toàn phần |

Severity thuộc chính sách tổ chức và cần xét **chức năng thiết yếu, số người/thao tác, độ dài, khả năng lan rộng, hậu quả khó đảo ngược và workaround**. Không dùng “0 request” hay “mất metric” làm severity cố định, cũng không coi SLI đẹp từ dữ liệu không đầy đủ là chứng minh an toàn.

## 15. Phối hợp Incident Command khi thiếu khả năng quan sát

Nếu monitoring mất trong lúc dịch vụ có nguy cơ suy giảm, Incident Commander nên giao **hai luồng điều tra song song**:

| Vai trò | Trách nhiệm |
| --- | --- |
| **Initial on-call** | Tiếp nhận tín hiệu, kiểm tra contract kỳ vọng, phân loại tạm trạng thái, triệu tập owner phù hợp |
| **Service owner / investigator** | Đo ảnh hưởng user bằng nguồn còn lại, xem dependency, logs, traces, dữ liệu nghiệp vụ, triển khai giảm thiểu |
| **Observability owner** | Khôi phục exporter/collector/ingest/query/rule/notification; xác minh inventory, completeness và freshness |
| **Incident Commander** | Quyết định mức độ, ưu tiên, phụ thuộc và nhịp cập nhật; ngăn việc chỉ sửa dashboard mà quên hậu quả user |
| **Support / partner liaison** | Thu phản ánh, gộp trùng, xác minh sự kiện upstream và hướng dẫn khách hàng |
| **Communications lead** | Nêu rõ điều biết, chưa biết và khi nào cập nhật; không khẳng định dịch vụ khỏe do dashboard không đỏ |

Trong tổ chức nhỏ, một người có thể giữ nhiều vai trò, nhưng **owner của nguồn kiểm chứng độc lập và owner của luồng monitoring** vẫn cần được ghi rõ.

### 15.1. Truyền thông khi số liệu không đầy đủ

Một thông báo đúng không nên nói “dịch vụ hoạt động bình thường” nếu cả vùng đang mất telemetry và chưa có kiểm chứng. Có thể dùng:

```text
Chúng tôi ghi nhận số liệu giám sát của chức năng checkout tại
region-c không cập nhật từ khoảng 10:10 UTC. Hiện chưa đủ dữ liệu
để kết luận chất lượng dịch vụ trong toàn bộ thời gian bị ảnh hưởng.

Nhóm vận hành đang kiểm tra bằng giao dịch thử từ bên ngoài và
đối soát kết quả nghiệp vụ. Chúng tôi cũng đang khôi phục đường
thu thập số liệu và xác minh các đơn hàng chưa có trạng thái cuối.

Bản cập nhật tiếp theo: [thời điểm, múi giờ].
```

Khi gửi thông điệp cho người dùng, chỉ nêu khía cạnh monitoring nếu nó có liên quan tới sự thật có thể công bố; ưu tiên **triệu chứng, phạm vi, workaround an toàn và mốc cập nhật**. Không đưa tokens, thông tin giao dịch nhạy cảm hay dữ liệu nhận dạng lên kênh chung.

## 16. Case study A: im lặng là bình thường — consumer webhook ít lưu lượng

### 16.1. Bối cảnh giả định

Một hệ thống nhận webhook của đối tác để cập nhật tiến độ đơn hàng. Đối tác chỉ gửi sự kiện khi có đơn thay đổi, thường im lặng 30–60 phút vào ban đêm. Đội trực ban đầu đặt rule “`rate(webhook_processed_total[5m]) == 0` thì page”.

Bộ dữ liệu giả định:

| Mốc | Quan sát | Diễn giải |
| --- | --- | --- |
| **23:50** | Consumer xử lý 8 sự kiện cuối, broker trống, status đúng | Đầu ra bình thường |
| **00:00** | Không có webhook mới, rate xử lý 5 phút bằng 0 | Chưa phải bằng chứng lỗi |
| **00:05** | Alert rate=0 firing | Rule bỏ qua lịch/nhu cầu đầu vào |
| **00:08** | `up=1` cho cả hai worker; heartbeat mới 30 giây | Telemetry và thành phần tương ứng đang hoạt động |
| **00:10** | Đối tác xác nhận không có sự kiện mới trong khoảng; broker không có backlog | Bằng chứng nhàn rỗi hợp lệ |
| **00:15** | Synthetic thử luồng nhận–xử lý–đọc trạng thái bằng fixture an toàn thành công | Kiểm tra khả năng hoạt động thực |
| **00:20** | On-call phân loại HEALTHY_IDLE, sửa điều kiện cảnh báo | Không có incident dịch vụ |

### 16.2. Bài học

Chỉ số `rate=0` **không sai**; cách dùng nó để page đã sai vì không xét có công việc đầu vào. Thay vì rule trên:

- Cảnh báo khi **source/broker có sự kiện đã đến hạn nhưng outcome chưa hoàn tất**.
- Cảnh báo khi heartbeat, expected targets hoặc synthetic không đạt.
- Theo dõi source idle dựa trên lịch/điều kiện nghiệp vụ; không suy mặc định là outage.
- Nếu không thể xác minh upstream, ghi UNKNOWN và tạo bước kiểm tra, không đưa ra kết luận chắc chắn.
- Dùng số message tồn và age theo deadline để phát hiện consumer kẹt dù rate có thể bằng 0.

Postmortem nhẹ cho báo động giả có thể rà soát ngưỡng, ownership và sự thiếu vắng hợp đồng tín hiệu kỳ vọng; không đổ lỗi người đặt rule khi dữ liệu về lịch workload chưa được định nghĩa.

## 17. Case study B: mất telemetry che một sự cố checkout thật

### 17.1. Bối cảnh giả định

Dịch vụ checkout có gateway, API, queue và consumer xử lý kết quả thanh toán. Sau deploy, target consumer của `region-c` bị xóa khỏi service discovery; trong khi đó callback provider B không hoàn tất đúng hạn. Dashboard HTTP 5xx từ API vẫn bình thường. Những con số bên dưới là **dữ liệu học tập giả định**.

| Mốc | Dữ kiện | Phán đoán phù hợp |
| --- | --- | --- |
| **09:00** | Expected worker targets tại region-c là 4; source và target metrics mới | Baseline |
| **09:06** | Thay đổi discovery/consumer được triển khai | Mốc cần điều tra |
| **09:08** | Chỉ còn 2 target xuất hiện trong discovery, cả hai `up=1`; 2 target bị mất | `up=0` không báo, inventory mismatch mới phát hiện |
| **09:10** | Metric completion của một nhóm request không còn đủ mẫu; dashboard giữ giá trị xanh cũ | Đánh dấu monitoring degraded/unknown |
| **09:12** | API vẫn trả 202, synthetic checkout qua provider B fail 3/4 lần | Có khả năng tác động thật, cần kiểm chứng |
| **09:16** | Đối soát domain thấy 120/4.000 giao dịch hợp lệ quá hạn (3%) | Đã có bằng chứng nghiệp vụ về tác động |
| **09:19** | Support báo nhiều đơn pending, một số báo khách hàng đã bị trừ tiền | Bổ sung tín hiệu, cần ngăn retry không an toàn |
| **09:22** | IC mở incident, giao owner dịch vụ và owner observability | Hai luồng xử lý song song |
| **09:30** | Khôi phục discovery và telemetry đủ 4 target, chạy canary ingest/query | Quan sát phục hồi, nhưng dịch vụ chưa chắc phục hồi |
| **09:42** | Callback được xử lý lại an toàn, SLI theo provider tăng, synthetic pass | Lỗi mới giảm, tiếp tục đối soát |
| **10:05** | Giao dịch pending đã được đối soát, không phát hiện tác động tồn chưa có owner trong phạm vi kiểm tra | Xác nhận recovery và truyền thông |

### 17.2. Đường suy luận cần thiết

1. **`up=1` của 2 target** không phản ánh việc còn 2 target khác đã biến mất. Expected inventory mới làm lộ sự thiếu hụt.
2. **Metric completion không có đủ mẫu** không phải 100% thành công. Dashboard phải có trạng thái UNKNOWN/không đủ dữ liệu.
3. **HTTP 202** đo nhận yêu cầu, không chứng minh đơn hàng hoàn tất; synthetic/domain outcome mới cho biết tác động.
4. **Synthetic fail** cần kiểm tra fixture và vùng; đối soát độc lập củng cố kết luận tác động.
5. **Khôi phục telemetry** không tự giải quyết giao dịch pending. IC duy trì luồng giảm thiểu và đối soát.
6. **Số giao dịch bị lỗi và mức rủi ro thanh toán trùng** quyết định escalation, không phải “mất 50% worker target” đơn độc.

### 17.3. Cải tiến sau sự cố

- Bổ sung nguồn expected target độc lập khỏi service discovery thực tế, kiểm tra thiếu target theo region.
- Đặt indicator no-data/telemetry freshness trên dashboard thay vì giữ số xanh cuối.
- Thiết kế domain SLI cho kết quả cuối checkout theo provider, số mẫu và deadline.
- Thêm synthetic E2E và đường đối soát khi metric chính mất.
- Kiểm thử config discovery/collector trong canary trước rollout và đặt điều kiện tạm dừng nếu mất khả năng quan sát.
- Diễn tập đồng thời **sự cố người dùng + sự cố monitoring** với hai owner, runbook và người điều phối.

## 18. Xác nhận khôi phục: tách ba mốc thời gian

Một incident có thể có:

1. **Telemetry restored:** exporter/collector/query/rule/notification đã hoạt động và có dữ liệu mới đủ tin cậy.
2. **Service impact ended:** hành trình người dùng trở về mức chất lượng chấp nhận, được kiểm tra từ phía người dùng.
3. **Residual effects cleared:** backlog, DLQ, dữ liệu cũ, giao dịch pending hoặc trạng thái không nhất quán được xử lý hoàn tất hoặc giao owner theo chính sách.

Ví dụ telemetry phục hồi 09:30, SLI checkout phục hồi 09:42, còn đối soát xong 10:05. Không dùng một timestamp “resolved” cho cả ba vì sẽ gây nhầm thời gian mất khả năng quan sát với thời gian người dùng chịu tác động.

### 18.1. Checklist kiểm chứng sau sửa

| Đối tượng | Bằng chứng cần có |
| --- | --- |
| **Nguồn/target** | Số target bằng expected inventory; không mất vùng/nhóm quan trọng |
| **Telemetry freshness** | Mẫu mới đến đúng nhịp; heartbeat có semantics rõ; không có khoảng mù mới |
| **Ingestion và query** | Collector/remote write không drop/reject bất thường, backend query được dữ liệu đủ |
| **Rule và paging** | Rule được đánh giá, canary đi đến receiver, có kiểm tra notification tới người trực phù hợp |
| **User journey** | Synthetic từ điểm ảnh hưởng pass; SLI theo cohort và kết quả nghiệp vụ đạt |
| **Dữ liệu tồn** | Queue, job chờ, callback và giao dịch sai được xử lý/đối soát |
| **Lịch sử mất mẫu** | Ghi rõ khoảng không đo được, nguồn thay thế, giới hạn ước lượng và phương án báo cáo SLO |
| **Truyền thông** | Support/đối tác nhận trạng thái cập nhật; người dùng được thông báo về tác động tồn nếu có |

Không tự điền các phút mất telemetry thành “0 lỗi” trong báo cáo SLO. Nếu có thể dựng lại kết quả từ domain events, phải mô tả sự khác biệt về nguồn, đơn vị, cutoff và độ bao phủ. Nếu không thể xác định, ghi rõ khoảng **UNKNOWN** theo quy tắc báo cáo của tổ chức.

## 19. Bài thực hành: ba khoảng im lặng khác nhau

### 19.1. Đề bài

Một nền tảng có ba nhóm dịch vụ. Tất cả số liệu là **giả định**:

| Nhóm | Tín hiệu trong 30 phút | Nguồn kỳ vọng | Quan sát độc lập |
| --- | --- | --- | --- |
| **A — Cron báo cáo** | `reports_completed_total` không tăng | Chạy 02:00 mỗi ngày; hiện 14:00 | Báo cáo sáng đã xuất bản đúng, đối soát đạt, scheduler heartbeat mới |
| **B — Consumer thanh toán** | `processed_rate=0`, `up=1`, broker có 250 message quá deadline | Mọi callback phải xử lý trong 3 phút | Synthetic checkout fail, người dùng có đơn pending |
| **C — API công khai** | Query RPS không trả chuỗi cho region-c; `up` của region-c cũng vắng | Có 3 target kỳ vọng ở region-c | Synthetic từ region-c fail, region khác pass; collector vừa đổi config |

**Yêu cầu:**

1. Phân loại A, B, C thành nhàn rỗi hợp lệ, suy giảm dịch vụ, suy giảm giám sát hoặc UNKNOWN; nêu phần còn cần xác minh.
2. Vì sao `up=1` của B chưa đủ kết luận consumer hoạt động đúng?
3. Vì sao không nên dùng `up=0` đơn lẻ cho C?
4. Thiết kế hai cảnh báo có thể hành động cho B và C, trong đó một alert so sánh workload kỳ vọng–thực tế, một alert giám sát inventory/telemetry.
5. Đề xuất hai nguồn kiểm chứng độc lập, lối phân cấp severity và trách nhiệm của Incident Commander.
6. Viết tiêu chí phục hồi cho B và C, gồm cả telemetry và kết quả người dùng.
7. Chọn ba action item postmortem và một kịch bản diễn tập.

### 19.2. Gợi ý lời giải

**Nhóm A:** *HEALTHY_IDLE* với bằng chứng đủ mạnh: hiện không có kỳ chạy đến hạn, scheduler và telemetry còn khỏe, báo cáo sáng đúng và đầy đủ. Không page chỉ vì counter không tăng.

**Nhóm B:** *DEGRADED*. Broker có 250 message quá deadline và synthetic checkout fail; có tác động người dùng. `up=1` chỉ nói exporter scrape thành công, không bảo đảm consumer xử lý message. Triage kiểm tra assignment, worker progress, DLQ, log/traces, retry/idempotency và domain outcome. Mức severity xét chức năng thanh toán, giao dịch pending, rủi ro tính phí trùng và quy mô ảnh hưởng; cần escalation theo policy.

**Nhóm C:** *OBSERVABILITY_DEGRADED* và có dấu hiệu *DEGRADED* của dịch vụ tại region-c. Khi target biến mất khỏi discovery, `up=0` không phát sinh; expected inventory và absent/check no-data sẽ chỉ ra điểm mù. Synthetic ngoài vào fail là tín hiệu tác động, cần đối chiếu network/CDN/RUM/support. Có thể phải xử lý song song sự cố vùng và telemetry.

**Cảnh báo B:**

```text
source_messages_due > 0
AND oldest_pending_age > deadline
AND completed_operations_below_expected
=> Cảnh báo tác động user; kèm provider/region, số message, runbook.
```

**Cảnh báo C:**

```text
expected_target_count{region="region-c"} = 3
AND discovered_target_count{region="region-c"} < 3
=> Cảnh báo mất một phần nguồn đo.
Nếu mọi chuỗi expected đều mất: phải có inventory/watchdog độc lập.
```

**Kiểm chứng:** synthetic E2E từ ngoài vùng và domain reconciliation; RUM/client reports, partner callback logs hoặc nguồn CDN độc lập cũng có ích nếu không chia sẻ điểm lỗi. Các truy vấn chỉ đo process health không thay thế kết quả cuối.

**Incident Command:** IC phân owner khôi phục dịch vụ B/C, owner sửa telemetry C, người theo dõi impact, đầu mối hỗ trợ và nhịp cập nhật. Không tuyên bố thành công khi mới khôi phục collector trong khi giao dịch tồn vẫn chưa được xử lý.

**Recovery:** B phải xử lý message quá hạn theo idempotency, xác minh trạng thái giao dịch cuối, synthetic pass và không còn callback pending không rõ trách nhiệm. C cần đủ target/heartbeat, collector ingest/query, synthetic vùng bị ảnh hưởng pass, route ngoài vào hoạt động; ghi rõ mốc phục hồi và khoảng dữ liệu bị thiếu.

**Action items:** bổ sung expected-target inventory, contract SLI cho outcome bất đồng bộ, synthetic theo vùng và test pipeline telemetry; diễn tập tình huống “consumer treo nhưng `up=1`” và “target vùng biến mất khỏi discovery”.

## 20. Runbook ngắn: biểu đồ phẳng, không có sự kiện hay mất mẫu

```text
TRIGGER
- Counter đứng yên / traffic giảm về 0 / SLI không có mẫu
- Target, exporter, heartbeat hoặc metric kỳ vọng biến mất
- Dashboard xanh nhưng synthetic/support/partner báo lỗi
- Batch không có kết quả đúng thời hạn

NORMALIZE
1. Ghi metric, label, cohort, cửa sổ, thời điểm mẫu cuối.
2. Phân biệt 0 hợp lệ, series vắng, heartbeat cũ, mẫu số 0.
3. Xác định inventory, nhịp scrape, lịch workload, deadline.
4. Kiểm tra recent deploy, label/metric rename, rule/silence.

CORROBORATE
5. Target có trong discovery? up=1, up=0 hay up absent?
6. Collector/ingestion/query/rule có hoạt động và còn mẫu mới?
7. Upstream có sự kiện/khách hàng/công việc đã đến hạn?
8. Broker offset, queue age, domain outcome, DLQ thế nào?
9. Synthetic bên ngoài, RUM, support/partner cho thấy gì?

DECIDE
10. Healthy idle khi có bằng chứng lịch/nguồn/telemetry và outcome.
11. Monitoring degraded/unknown khi thiếu khả năng quan sát.
12. Service degraded khi có tác động người dùng hoặc rủi ro đáng kể.
13. Giao owner, severity theo policy, Incident Command khi cần.

MITIGATE
14. Khôi phục collection/discovery/rule/pager và giám sát tạm.
15. Giảm thiểu vấn đề service riêng: rollback, failover, xử lý queue
    có kiểm soát và không retry thanh toán mù quáng.
16. Cập nhật triệu chứng, phạm vi chắc chắn và thời điểm kiểm tra lại.

RECOVER & IMPROVE
17. Kiểm chứng inventory, heartbeat, freshness, canary notification.
18. Kiểm chứng hành trình người dùng, correctness và backlog.
19. Ghi riêng visibility restored / service recovered / residual clear.
20. Postmortem không đổ lỗi, sửa runbook và diễn tập no-traffic vs no-data.
```

## 21. Checklist áp dụng tại đơn vị

- [ ] Mọi SLI trọng yếu có định nghĩa `good`/`bad`, đơn vị, mẫu số và cách xử lý không có thao tác.
- [ ] Có inventory kỳ vọng của target, collector, vùng, synthetic và nguồn dữ liệu.
- [ ] Có hợp đồng nhịp heartbeat và biết rõ thành phần nào thực sự cập nhật heartbeat.
- [ ] Đã phân biệt **counter không tăng** với **mẫu không được scrape**.
- [ ] Có kiểm tra `up=0` và trường hợp **target biến mất khỏi discovery**.
- [ ] Dashboard không tô xanh khi query rỗng hoặc timestamp quá cũ; trạng thái UNKNOWN hiển thị rõ.
- [ ] Batch/cron có deadline theo lịch nghiệp vụ, không page vì idle hợp lệ.
- [ ] Consumer có phép đối soát sự kiện nguồn đã đến hạn và kết quả cuối, không chỉ queue depth/rate.
- [ ] Synthetic/RUM đủ phát hiện lỗi trước khi request tới backend.
- [ ] Có lối kiểm chứng ngoài băng và watchdog cho đường alert, nhận diện failure domain dùng chung.
- [ ] Có tuyến escalation đặc biệt cho mất dữ liệu, thanh toán trùng, sai quyền và hậu quả không thể đảo ngược.
- [ ] Alert chứa số mẫu, cohort, mốc thời gian, chủ thể chịu trách nhiệm, dashboard và runbook.
- [ ] Runbook có nhánh **idle hợp lệ**, **monitoring degraded**, **service degraded** và **unknown**.
- [ ] Incident Commander có người xử lý tác động người dùng và người phục hồi observability khi cả hai cùng lỗi.
- [ ] Tiêu chí khôi phục tách telemetry mới, user journey đạt và xử lý hậu quả tồn đọng.
- [ ] Postmortem và diễn tập kiểm chứng cả “không có nguồn việc” lẫn “nguồn có việc nhưng đích mất tín hiệu”.

## 22. Ghi nhớ

**Mất tín hiệu, không có hoạt động và dịch vụ hoạt động bình thường là ba khẳng định khác nhau.** `0` chỉ là một giá trị khi phép đo còn đáng tin; counter đứng yên không đồng nghĩa exporter hỏng; series vắng không đồng nghĩa 0 lỗi; và không có request phía server không có nghĩa người dùng vẫn vào được hệ thống. Muốn kết luận đúng, phải biết **đối tượng và hoạt động kỳ vọng**, kiểm tra **presence/freshness/completeness** của telemetry, xác nhận hành trình người dùng bằng nguồn thích hợp và đối chiếu kết quả nghiệp vụ. Nếu bằng chứng chưa đủ, hãy ghi **UNKNOWN**, có owner và mốc xác minh thay vì tự động cho trạng thái xanh. Đây là nền tảng để phát hiện sự cố đáng tin, phân cấp tác động đúng, tổ chức Incident Command kịp thời, truyền thông trung thực và chỉ đóng incident khi cả dịch vụ, hệ đo và những hậu quả còn tồn đều được xử lý.
