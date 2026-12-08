# Giới hạn số dòng và chọn cách làm mới hoặc theo dõi trực tiếp

## Mục tiêu bài học

Một người trực ca mở Explore để điều tra lỗi của `checkout-api`. Loki trả về rất nhiều log lines trong 30 phút, nhưng giao diện chỉ hiện một phần. Người dùng tăng **Line limit** từ 1.000 lên 10.000, bật refresh mỗi 5 giây và vẫn không chắc mình đang xem đủ dữ liệu. Sau đó, họ bật **Live tail** và thấy log mới chạy liên tục, nhưng những dòng đã xảy ra trước khi bắt đầu theo dõi không xuất hiện.

Ba thao tác trên giải quyết ba vấn đề khác nhau:

- **Giới hạn số dòng (Line limit/Max lines):** giới hạn số log entries được trả hoặc hiển thị trong một lần truy vấn.
- **Làm mới (Refresh):** chạy lại truy vấn theo time range hiện tại để cập nhật kết quả.
- **Theo dõi trực tiếp (Live tail):** nhận các log entries mới được ingest trong thời gian thực hoặc gần thời gian thực, khi data source và Grafana hỗ trợ.

Chúng không thay thế cho nhau. Tăng line limit không kéo dài retention; refresh nhanh không bảo đảm query nhẹ; Live tail không tự tải lại toàn bộ lịch sử.

Bài thuộc chương **Hiển thị log** của module `OBSERVABILITY_VISUALIZATION_GRAFANA`. Module hướng dẫn thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs, traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích; người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Sau bài học, bạn có thể:

1. Phân biệt **line limit, time range, query direction, refresh interval, retention và ingestion**.
2. Giải thích vì sao query có thể trả ít dòng hơn số log thực tế tồn tại trong khoảng thời gian.
3. Chọn hướng sắp xếp **backward/newest first** hoặc **forward/oldest first** theo mục tiêu điều tra.
4. Dùng Line limit hợp lý trong Grafana Explore và Logs panel, theo khả năng của Grafana version/data source.
5. Phân biệt **refresh thủ công, dashboard auto-refresh và Live tail**.
6. Dùng Live tail để theo dõi log mới, biết giới hạn khi bắt đầu muộn, pause/resume và chuyển lại truy vấn lịch sử.
7. Tối ưu LogQL bằng label selectors và line filters trước các parser đắt hơn.
8. Đánh giá tác động của time range, số dòng, kích thước log line, số streams và cardinality đến hiệu năng.
9. Chẩn đoán query bị giới hạn ở Grafana, Loki/backend, proxy hoặc quyền tenant.
10. Thiết kế dashboard logs dễ đọc, có freshness, filter đúng và đường drill-down sang metrics/traces.

> **Nguyên tắc:** Hãy xác định mình cần **bao nhiêu lịch sử**, **bao nhiêu dòng trong một lần trả về**, hay **những log mới đang đến**. Chọn đúng cơ chế trước khi tăng giới hạn hoặc giảm thời gian refresh.

---

## 1. Bốn khái niệm cần tách biệt

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Time range** | Tìm log trong khoảng thời gian nào? | Last 15 minutes |
| **Line limit** | Một lần query trả tối đa bao nhiêu log entries? | 2.000 lines |
| **Direction/order** | Ưu tiên log cũ trước hay log mới trước? | Backward/newest first |
| **Refresh** | Khi nào chạy lại query theo phạm vi đã chọn? | Mỗi 30 giây |
| **Live tail** | Có thể nhận log mới ngay khi chúng được ingest không? | Stream log mới trong Explore |
| **Retention** | Backend còn lưu log lịch sử trong bao lâu? | 14 ngày |
| **Ingestion** | Log được thu thập và ghi vào backend thế nào? | Agent → Loki |
| **Query timeout/limits** | Backend/proxy cho phép query chạy và trả dữ liệu tới mức nào? | Timeout hoặc max entries per query |

### 1.1. Ví dụ

Một query Loki trong dashboard có:

```text
Time range:  Last 1 hour
Line limit:  2,000
Direction:   Backward
Refresh:     Every 30 seconds
```

Nghĩa là Grafana yêu cầu dữ liệu trong một giờ, giới hạn kết quả của query ở mức cấu hình, ưu tiên các log mới hơn và chạy lại truy vấn theo chu kỳ refresh. Điều đó **không có nghĩa** Loki chỉ lưu 2.000 dòng, cũng không có nghĩa query tự theo dõi stream liên tục.

Nếu có 50.000 log lines trong một giờ, người dùng không thể kết luận 48.000 dòng còn lại không tồn tại chỉ vì giao diện hiện 2.000 dòng.

### 1.2. Sơ đồ luồng truy vấn lịch sử và Live tail

```mermaid
flowchart TD
  A["Ứng dụng / Agent / Collector"] --> B["Loki ingest và lưu trữ"]
  B --> C["Query range<br/>time range + LogQL + direction + limit"]
  C --> D["Grafana Explore / Logs panel"]
  D --> E["Người dùng xem, lọc, mở log details"]
  B --> F["Live tail endpoint / stream"]
  F --> G["Grafana Explore Live tail"]
  G --> H["Log mới được đẩy tới giao diện"]
  I["Dashboard refresh"] --> C
  J["Line limit"] --> C
  K["Retention"] --> B
```

**Refresh** đi lại đường query range; **Live tail** dùng đường streaming khi được hỗ trợ. Cả hai vẫn phụ thuộc việc log được ingest và người dùng có quyền truy cập.

---

## 2. Line limit giới hạn điều gì?

Trong Grafana, query editor của một số data sources có tùy chọn **Line limit**, **Max lines** hoặc cách đặt giới hạn tương đương. Với Loki, query range API cũng có tham số limit cho số entries trả về. Tên và vị trí tùy chọn có thể thay đổi theo Grafana version/plugin.

Line limit là **giới hạn kết quả của truy vấn**, không phải:

- Giới hạn số log được ứng dụng ghi.
- Giới hạn số dòng Agent thu thập.
- Giới hạn retention.
- Bộ lọc theo severity hoặc service.
- Cam kết rằng query chỉ phải đọc đúng số dòng giới hạn.
- Cách bảo đảm không bỏ sót logs trong cả time range.

### 2.1. Line limit có thể làm kết quả bị cắt

Giả sử một service có 30.000 log entries trong 10 phút, query dùng limit 1.000. Giao diện chỉ hiển thị tối đa số entries được phép trả về trong request đó, theo direction và backend semantics.

Người dùng có thể thấy một dấu hiệu limit/truncation tùy giao diện, nhưng **không nên phụ thuộc duy nhất vào thông báo UI**. Hãy kiểm tra query options/request và thử một cửa sổ nhỏ hơn.

### 2.2. Limit thấp không tự tối ưu việc quét dữ liệu

Nếu query:

```logql
{environment="prod"} |= "timeout"
```

phải tìm trong rất nhiều streams và khoảng thời gian dài, giảm limit có thể giảm payload trả về và lượng dữ liệu render, nhưng **không bảo đảm giảm tương ứng chi phí scan/index/backend**. Chi phí còn phụ thuộc selectors, index, chunks, filters, parallelism và cấu hình Loki.

Muốn giảm chi phí thật sự:

1. Chọn label selectors cụ thể.
2. Thu hẹp time range.
3. Dùng line filters để loại nội dung sớm khi phù hợp.
4. Chỉ parse JSON/regex khi cần.
5. Tránh truy vấn quá nhiều streams không liên quan.
6. Đo bằng Query inspector và backend metrics.

### 2.3. Limit quá cao cũng có chi phí

Tăng line limit từ 1.000 lên 100.000 có thể:

- Tăng response payload/network.
- Tăng bộ nhớ trình duyệt.
- Làm giao diện render chậm.
- Làm thao tác lọc, expand log details và scroll khó hơn.
- Tăng áp lực query backend.
- Vẫn không bao phủ toàn bộ dữ liệu nếu server/proxy có giới hạn thấp hơn.

Chọn limit theo **mục tiêu và khả năng hiển thị**, không theo suy nghĩ “càng cao càng đầy đủ”.

### 2.4. Nhiều tầng có thể giới hạn kết quả

Một query có thể bị ràng buộc bởi:

- Line limit trong Grafana query editor.
- Giới hạn tối đa theo tenant/data source.
- Giới hạn entries per query ở Loki.
- Query frontend/querier limits.
- Reverse proxy/API gateway.
- Giới hạn thời gian thực thi hoặc response size.
- Cơ chế pagination/streaming nếu phiên bản và API hỗ trợ.

Giới hạn nào áp dụng trước phụ thuộc đường đi request. **Tăng limit ở Grafana không vượt được server limit**; sửa server limit cũng không nên làm nếu query chưa được tối ưu và tài nguyên chưa được đánh giá.

---

## 3. Line limit, số dòng và số log streams

Loki tổ chức logs thành **streams**, thường được định danh bởi tập labels. Một query có thể chọn nhiều streams và hợp nhất entries theo timestamp/direction.

Ví dụ:

```text
{environment="prod", service="checkout-api"}
  ├── pod=checkout-7d9a
  ├── pod=checkout-9f2c
  └── pod=checkout-a13e
```

Ba pods có thể tạo hàng nghìn entries trong cùng khoảng. Line limit áp dụng theo cơ chế query/backend, không nên hiểu là mỗi pod được cấp một quota cố định bằng nhau.

### 3.1. Không nhầm stream count với line count

- **Stream:** một chuỗi log có cùng label set.
- **Entry/line:** một bản ghi log trong stream.
- **Log line text:** nội dung dòng.
- **Structured metadata/parsed fields:** metadata hoặc trường được trích xuất từ nội dung.

Một query chọn 100 streams không có nghĩa nó chỉ trả 100 lines. Mỗi stream có thể chứa nhiều entries.

### 3.2. Label cardinality có thể làm query nặng

Không nên tạo Loki index labels từ mọi giá trị duy nhất như `request_id`, `trace_id` hoặc URL path chứa ID. Cardinality cao có thể làm index và stream count tăng mạnh.

Thông thường, labels phù hợp là các dimensions có tập giá trị giới hạn như:

```text
environment
cluster
namespace
service
container
region
level (nếu được chuẩn hóa)
```

Các định danh có cardinality cao có thể phù hợp hơn với **structured metadata** hoặc nội dung log, tùy kiến trúc Loki và phiên bản. Khi cần tìm trace ID, parse/lookup trong query thay vì mặc định biến mọi trace ID thành index label.

### 3.3. Selector cụ thể trước khi lọc text

Query rộng:

```logql
{} |= "timeout"
```

Query có selector:

```logql
{environment="prod", service="checkout-api"} |= "timeout"
```

Nếu label names/values tồn tại đúng như ví dụ, selector thứ hai thường thu hẹp streams ngay từ index. Không sao chép label names giả định; hãy xem labels thật trong Explore.

---

## 4. Chọn backward hay forward

Với Loki range queries, direction quyết định thứ tự ưu tiên log entries:

- **Backward:** ưu tiên các entries mới hơn trước (newest first).
- **Forward:** ưu tiên các entries cũ hơn trước (oldest first).

Tên hiển thị trong Grafana có thể là **Backward/Forward**, **Descending/Ascending** hoặc **Sort order** tùy giao diện và version. Xác minh lựa chọn trong query editor/Logs panel.

### 4.1. Khi nên dùng Backward

Phù hợp khi:

- Điều tra lỗi vừa xảy ra.
- Muốn thấy ngay các log mới nhất.
- Đang xem Last 15 minutes.
- Muốn biết hiện tại service đang ghi gì.
- Line limit có khả năng cắt kết quả và ưu tiên dữ liệu mới.

Ví dụ: một alert vừa firing, cần xem 500 dòng gần nhất của checkout-api.

### 4.2. Khi nên dùng Forward

Phù hợp khi:

- Dựng lại chuỗi sự kiện theo trình tự thời gian.
- Điều tra một deployment từ trước tới sau.
- Đọc log một giao dịch theo timeline.
- Xem lỗi đầu tiên rồi các retry/recovery tiếp theo.
- Dùng absolute time range lịch sử và muốn bắt đầu từ mốc sớm.

Ví dụ: chọn 13:55–14:15 và đọc deployment, startup, health checks, lỗi đầu tiên, rollback theo thứ tự.

### 4.3. Direction và sort trong giao diện

Có thể có khác biệt giữa:

- Direction gửi tới data source.
- Thứ tự kết quả query.
- Cách Logs panel sắp xếp/hiển thị entries.

Nếu đổi Forward mà UI vẫn có vẻ mới nhất ở trên, kiểm tra sort order ở panel, query options và data frame. Không kết luận backend bỏ qua direction chỉ từ vị trí scroll.

### 4.4. Limit kết hợp với direction

Khi kết quả vượt limit, direction quyết định **phần nào của cửa sổ được ưu tiên** theo semantics backend. Ví dụ backward có thể ưu tiên entries mới hơn; forward có thể ưu tiên entries cũ hơn.

Do đó cùng query/time range/limit nhưng đổi direction có thể hiển thị hai tập entries khác nhau. Đây là hành vi cần dự đoán khi điều tra.

### 4.5. Không dùng direction để thay đổi time range

Backward không có nghĩa “chỉ lấy 5 phút gần nhất”; forward không có nghĩa “tìm từ ngày đầu retention”. Cả hai vẫn nằm trong time range đã chọn.

---

## 5. Chọn time range trước khi tăng limit

### 5.1. Thu hẹp theo mục tiêu

| Mục tiêu | Time range gợi ý ban đầu | Cách đọc |
| --- | --- | --- |
| Kiểm tra lỗi vừa xảy ra | Last 5–15 minutes | Backward, line limit vừa phải |
| Điều tra spike theo alert | Khoảng trước/sau thời điểm alert | Forward để dựng timeline |
| Theo dõi deployment | Từ trước deploy đến sau deploy | Forward, filter service/version |
| So sánh nhiều lần lỗi | Last 6–24 hours hoặc khoảng tuyệt đối | Chia nhỏ theo event |
| Kiểm tra sự cố lịch sử | Absolute range trong retention | Giới hạn query theo service/labels |
| Theo dõi log mới | Live tail | Stream entries mới, không thay lịch sử |

Các khoảng thời gian chỉ là điểm bắt đầu. Dùng time range phù hợp với độ trễ của hệ thống và retention.

### 5.2. Relative và absolute time range

**Relative range** như Last 15 minutes tự trượt theo thời điểm hiện tại. Khi dashboard refresh, cửa sổ cũng dịch chuyển về phía trước.

**Absolute range** như 13:55–14:15 ngày 8/12/2026 giữ nguyên hai mốc. Khi refresh, query được chạy lại cùng khoảng; dữ liệu ingest muộn có thể xuất hiện, nhưng cửa sổ không tự trượt.

### 5.3. Timezone và event timestamp

Một log có timestamp:

```text
2026-12-08T06:58:00Z
```

có thể hiển thị 13:58 tại UTC+07. Nếu người trực chọn absolute range theo giờ địa phương nhưng nhập nhầm UTC, query có thể trống hoặc lệch bảy giờ.

Kiểm tra:

- Timestamp gốc của log.
- Timezone dashboard/user.
- Time picker đang biểu diễn instant nào.
- Loki entry timestamp có phải event time hay ingest time.
- Collector có parse timestamp đúng không.

### 5.4. Retention khác time picker

Nếu Loki chỉ lưu dữ liệu 14 ngày, chọn Last 30 days không thể khôi phục log đã hết retention. Line limit lớn hơn cũng không giúp.

Phải kiểm tra retention ở backend/object storage và policy của tenant. Không suy luận retention từ việc dashboard chỉ trả 1.000 dòng.

---

## 6. Làm mới thủ công và tự động trong dashboard

### 6.1. Refresh thủ công

Khi nhấn **Refresh** trên dashboard, Grafana chạy lại các queries theo time range và variables hiện tại. Đây là cách phù hợp khi:

- Chỉ cần cập nhật sau khi thay filters.
- Không cần polling liên tục.
- Đang kiểm tra một khoảng lịch sử cố định.
- Muốn kiểm soát query load trong điều tra.

### 6.2. Dashboard auto-refresh

Dashboard có thể được cấu hình refresh interval, ví dụ:

```text
5s, 10s, 30s, 1m, 5m
```

Các lựa chọn khả dụng phụ thuộc Grafana configuration và dashboard settings. Một chu kỳ quá ngắn có thể tạo nhiều truy vấn đồng thời, đặc biệt khi dashboard có nhiều panels và time range dài.

Ví dụ dashboard có 12 panels, refresh mỗi 5 giây. Nếu mỗi panel gửi một hoặc nhiều queries, backend có thể nhận một lượng request lặp lớn. Tính tổng tải phải dựa trên số query thực, số người dùng, caching và query concurrency, không chỉ nhìn một panel.

### 6.3. Refresh interval không phải ingest latency

Ứng dụng ghi log lúc 14:00, collector gửi 14:00:03, Loki ingest 14:00:05, dashboard refresh 14:00:10. Log có thể xuất hiện sau lần refresh kế tiếp.

Nếu collector gửi trễ 2 phút, refresh mỗi 5 giây không làm log đến sớm hơn. Cần đo pipeline:

```text
event creation
  → collector read
  → network/batch
  → Loki ingest
  → query visibility
  → Grafana refresh
```

### 6.4. Refresh với absolute time range

Một dashboard đang xem 13:00–13:30 absolute. Nhấn refresh sẽ chạy lại cùng range. Nếu muốn xem log mới lúc 14:00, phải đổi time range hoặc dùng relative range phù hợp.

### 6.5. Refresh với variables

Khi người dùng đổi `service` hoặc `environment`, query có thể chạy lại theo variable mới tùy refresh behavior của dashboard. Nếu biến phụ thuộc biến khác, hãy kiểm tra thứ tự cập nhật và query options để tránh thấy kết quả cũ trong một khoảng chuyển tiếp.

### 6.6. Không nên auto-refresh mọi dashboard liên tục

- Dashboard lịch sử/management có thể không cần refresh mỗi vài giây.
- Dashboard on-call có thể cần cập nhật thường xuyên hơn.
- Dashboard logs nhiều volume có thể cần refresh chậm hơn và query hẹp hơn.
- Dashboard có nhiều queries nặng nên dùng refresh hợp lý, tránh tạo burst.

---

## 7. Live tail trong Grafana Explore

**Live tail** là chế độ theo dõi các log entries mới được data source đẩy tới giao diện gần thời gian thực, khi plugin/backend hỗ trợ. Với Loki, Grafana Explore có thể cung cấp trải nghiệm Live tail.

### 7.1. Live tail dùng khi nào?

- Theo dõi startup sau deployment.
- Quan sát một lỗi vừa tái hiện.
- Theo dõi log mới khi thay đổi cấu hình.
- Xác nhận một service đang phát log.
- Xem quá trình rollback hoặc recovery.
- Debug một luồng request mới với selector hẹp.

Live tail hữu ích khi muốn xem **những gì đang đến**, không cần liên tục chạy lại một query range rộng.

### 7.2. Bắt đầu Live tail

Quy trình tổng quát, tên nút có thể thay đổi theo Grafana version:

1. Mở **Explore**.
2. Chọn Loki data source hoặc nguồn có hỗ trợ live streaming.
3. Nhập LogQL selector đủ hẹp.
4. Chạy query lịch sử trước nếu cần xác nhận selector.
5. Chọn chế độ **Live** hoặc nút Live tail trong Explore.
6. Quan sát các entries mới được ingest.
7. Pause khi cần đọc/đối chiếu.
8. Resume nếu muốn tiếp tục theo dõi.
9. Dừng Live tail khi kết thúc để giải phóng kết nối/tài nguyên.
10. Chuyển về query range để xem lại lịch sử hoặc tìm mốc trước khi bắt đầu live.

### 7.3. Live tail không phải query lịch sử

Nếu bạn bật Live lúc 14:05, các entries đã ingest lúc 14:00 **không tự xuất hiện** chỉ vì chúng nằm trong cùng service. Muốn xem quá khứ:

- Chạy query range với time picker.
- Chọn absolute range.
- Điều chỉnh direction/line limit.
- Sau đó mới bật Live để quan sát phần tiếp theo.

### 7.4. Live tail không bảo đảm không mất log

Khả năng quan sát live phụ thuộc:

- Collector có đọc log không?
- Pipeline có drop/filter/rate-limit không?
- Loki có nhận entry không?
- Tenant/permissions có đúng không?
- Live endpoint/WebSocket có kết nối không?
- Network/proxy có chặn streaming không?
- Backend có giới hạn tail clients hoặc throughput không?

Không thấy dòng mới trong Live tail không chứng minh ứng dụng không ghi log. Kiểm tra collector và query lịch sử độc lập.

### 7.5. Pause và Resume

Pause Live tail giúp giữ giao diện ở trạng thái dễ đọc và kiểm tra một đoạn log đã nhận. Hành vi buffer khi pause phụ thuộc phiên bản/cách triển khai; **không giả định mọi entries phát sinh trong lúc pause sẽ được giữ lại vô hạn**.

Nếu cần bảo đảm không bỏ lỡ đoạn thời gian, ghi lại time range và chạy query lịch sử sau đó. Live tail không thay thế kho lưu trữ.

### 7.6. Live tail và line limit

Line limit trong query range và khả năng streaming của Live tail là hai cơ chế khác nhau. Không mặc định giới hạn query range áp dụng giống hệt lên buffer live, hoặc live stream không có bất kỳ giới hạn nào. Xem cấu hình/version và hành vi UI thực tế.

### 7.7. Live tail thường phù hợp với Explore

Logs panel trên dashboard chủ yếu hiển thị kết quả query theo dashboard refresh/time range. Live tail thường được cung cấp trong **Explore**; không mặc định mọi Logs panel có thể chuyển sang streaming chỉ bằng cách đặt refresh interval nhỏ.

---

## 8. Tối ưu LogQL trước khi tăng giới hạn

### 8.1. Bắt đầu bằng label selectors

Ví dụ rộng:

```logql
{environment="prod"}
```

Ví dụ hẹp hơn:

```logql
{environment="prod", service="checkout-api", region="ap-southeast-1"}
```

Dùng đúng labels đã tồn tại trong stream. Selector cụ thể thường giúp Loki chọn streams từ index hiệu quả hơn.

### 8.2. Dùng line filter trước parser khi có thể

```logql
{environment="prod", service="checkout-api"}
|= "timeout"
| json
| status_code >= 500
```

Ý nghĩa:

1. Chọn streams theo labels.
2. Lọc text chứa `timeout`.
3. Parse JSON cho các dòng còn lại.
4. Lọc status code theo giá trị số.

Line filter có thể giúp giảm số dòng cần parser. Nhưng hiệu năng thực tế vẫn phụ thuộc chunk/stream layout và query plan.

### 8.3. Tránh parse mọi dòng khi không cần

Query:

```logql
{service="checkout-api"}
| json
```

có thể parse nhiều fields trên mọi dòng trong phạm vi. Nếu mục tiêu chỉ tìm text `"connection reset"`, có thể dùng line filter trước hoặc chỉ parse khi cần field.

### 8.4. Dùng regex có chủ đích

```logql
{service="checkout-api"} |~ "(?i)timeout|deadline exceeded"
```

Regex linh hoạt nhưng có thể tốn hơn line filter đơn giản. Dùng `|=` cho substring literal khi phù hợp; dùng regex khi cần pattern thực sự.

### 8.5. Đừng biến mọi field thành index label

Không thêm `trace_id`, `request_id` hoặc `user_id` vào stream labels chỉ để query nhanh. Cardinality cao có thể làm Loki khó vận hành. Cân nhắc structured metadata, parser hoặc trace correlation theo mô hình đã được hỗ trợ.

### 8.6. Lọc đúng tenant/environment

Một query có selector:

```logql
{service="checkout-api"}
```

có thể trả cả staging và prod nếu labels cho phép. Thêm environment khi cần:

```logql
{environment="prod", service="checkout-api"}
```

Line limit không thay filter scope. Không dùng một kết quả bị cắt để kết luận không có logs từ môi trường khác.

---

## 9. Chọn limit theo nhiệm vụ điều tra

Không có một line limit tối ưu cho mọi tình huống. Bắt đầu từ một giới hạn vừa phải, sau đó điều chỉnh time range/selector trước khi tăng mạnh số dòng.

| Nhiệm vụ | Cách bắt đầu | Direction | Ghi chú |
| --- | --- | --- | --- |
| Xem lỗi mới nhất | Time range ngắn, limit vừa phải | Backward | Ưu tiên lỗi mới |
| Dựng timeline deploy | Absolute range, filter service | Forward | Đọc theo thứ tự sự kiện |
| Kiểm tra một request | Selector hẹp, trace/request context | Theo mục tiêu | Có thể chỉ vài dòng |
| Tìm lỗi hiếm trong ngày | Chia time range thành các đoạn | Forward hoặc backward | Không tăng limit vô hạn |
| Xem volume log tổng quát | Dùng metrics/count query | Không áp dụng như đọc từng dòng | Đếm logs thay vì tải mọi lines |
| Theo dõi lỗi vừa tái hiện | Explore Live tail | Stream mới | Chạy query lịch sử sau đó nếu cần |
| So sánh trước/sau release | Hai absolute windows | Forward | Cùng filter và timezone |

### 9.1. Nếu chạm limit

1. Ghi nhận line limit hiện tại.
2. Xác nhận direction.
3. Thu hẹp time range.
4. Thu hẹp label selectors.
5. Dùng line filters.
6. Chạy query theo từng khoảng nhỏ.
7. Chỉ tăng limit nếu tác vụ thực sự cần nhiều entries và backend/browser chịu được.
8. Kiểm tra server/tenant limits nếu số trả về vẫn bị chặn.
9. Dùng metric/count queries để định lượng volume thay vì tải toàn bộ text.

### 9.2. Nếu cần biết tổng số log entries

Đọc số dòng hiển thị không phải cách tin cậy để tính tổng số logs nếu query bị giới hạn. Với Loki, có thể dùng LogQL metric queries phù hợp, ví dụ `count_over_time`, rồi tổng hợp theo labels.

Ví dụ đếm số log lines chứa timeout trong 5 phút:

```logql
sum by (service) (
  count_over_time(
    {environment="prod"} |= "timeout" [5m]
  )
)
```

Đây là **số log entries khớp** trong cửa sổ, không nhất thiết là số requests timeout. Một request có thể ghi nhiều log lines, logs có thể sampling/drop và ingest có thể đến trễ.

### 9.3. Chia nhỏ time range có thể tốt hơn

Nếu 24 giờ có hàng triệu entries, query 15 phút từng phần có thể:

- Dễ xác định đoạn xảy ra spike.
- Giảm response size mỗi lần.
- Giúp kiểm tra theo timeline.
- Hạn chế render quá nhiều dòng.

Đổi lại, cần ghi lại các khoảng đã kiểm tra để không bỏ sót đoạn giữa.

---

## 10. Logs panel và Explore có vai trò khác nhau

### 10.1. Explore để điều tra tương tác

Explore phù hợp với:

- Thử LogQL.
- Đổi labels/time range.
- Mở Live tail.
- So sánh queries.
- Xem log details.
- Đi từ log sang trace/metrics khi có liên kết.

### 10.2. Logs panel để cung cấp góc nhìn dashboard

Logs panel phù hợp để:

- Hiển thị log gần đây của service.
- Làm panel hỗ trợ cho metrics.
- Tạo góc nhìn theo environment/region variables.
- Cung cấp context trong dashboard on-call.
- Đặt data links/runbook links.

### 10.3. Query options có thể khác nhau

Một Logs panel có thể kế thừa dashboard time range/refresh, còn Explore có query editor và các tùy chọn riêng. Tên Line limit/Direction, nơi đặt và hành vi thay đổi theo data source/version.

Khi cần chẩn đoán:

- Xem query editor của chính datasource.
- Xem panel JSON/config nếu cần.
- Dùng Query inspector để kiểm tra request parameters.
- So với query trong Explore bằng cùng time range/variables.

### 10.4. Không nên biến dashboard thành terminal log

Một dashboard overview không cần hiển thị 50.000 log lines. Hãy dùng:

- Stat/Time series để tóm tắt volume/error trends.
- Một Logs panel giới hạn hợp lý cho ví dụ gần nhất.
- Link sang Explore để điều tra sâu.
- Dashboard variables để giữ service/environment context.

Người xem cần nhận ra **xu hướng và đường đi tới bằng chứng**, không phải đọc một luồng văn bản dài trong một trang tổng quan.
 

---

## 11. Dashboard refresh: lựa chọn chu kỳ phù hợp

### 11.1. Theo dõi on-call

Một dashboard on-call có thể dùng relative range và refresh 15–30 giây nếu dữ liệu cần cập nhật gần thời gian thực và backend chịu tải. Đây là ví dụ, không phải mặc định áp dụng cho mọi hệ thống.

### 11.2. Điều tra lịch sử

Khi xem một sự cố đã xảy ra:

- Dùng absolute range.
- Tắt auto-refresh nếu không cần.
- Chọn forward để dựng timeline.
- Giới hạn logs.
- Lưu link dashboard với time range phù hợp.

Auto-refresh liên tục trên absolute range có thể chỉ lặp lại cùng một query và tạo tải mà không đem lại thông tin mới đáng kể.

### 11.3. Nhiều panels cùng refresh

Dashboard có 8 panels, mỗi panel 2 queries, 20 người xem, refresh 10 giây. Tải có thể cao hơn rất nhiều so với một query đơn lẻ. Cần kiểm tra:

- Query count thực tế.
- Query caching.
- Concurrent users.
- Backend limits.
- Dashboard variables gây query fan-out.
- Các panels có cần cùng refresh cadence không.

### 11.4. Auto-refresh và query timeout

Nếu query mất 20 giây nhưng dashboard refresh mỗi 5 giây, có thể tạo requests chồng lấn hoặc query pressure tùy frontend/backend. Chọn refresh interval lớn hơn thời gian xử lý phù hợp và theo dõi concurrency.

### 11.5. Refresh không phải polling từng log line

Mỗi lần refresh có thể truy vấn lại cả time range. Nếu time range là Last 1 hour, Grafana có thể yêu cầu lại một giờ dữ liệu, không chỉ lấy delta từ lần trước. Caching/query frontend có thể tối ưu nhưng không nên giả định đó là streaming incremental.

---

## 12. Live tail: vận hành và giới hạn

### 12.1. Theo dõi một service cụ thể

Bắt đầu với selector hẹp:

```logql
{environment="prod", service="checkout-api"}
```

Sau khi thấy entries mới, thêm filter:

```logql
{environment="prod", service="checkout-api"} |= "timeout"
```

Không mở live tail cho toàn bộ tenant khi chỉ cần theo dõi một service, trừ khi có lý do và backend capacity phù hợp.

### 12.2. Theo dõi sau deployment

Một trình tự thực tế:

1. Chọn service và environment.
2. Chạy query lịch sử 5–10 phút trước deploy.
3. Ghi lại mốc deploy.
4. Bật Live tail trước hoặc trong rollout.
5. Quan sát startup, readiness, errors và retries.
6. Pause khi thấy pattern cần phân tích.
7. Chạy query range quanh mốc sự kiện để lấy đầy đủ context.
8. Mở metrics và traces tương ứng.
9. Tắt Live khi hoàn tất.

Live tail giúp thấy phản hồi mới, nhưng query lịch sử mới là cách đối chiếu sự kiện đã xảy ra trước lúc stream được mở.

### 12.3. Pause không phải bookmark

Pause không nên được coi là cơ chế lưu trữ lâu dài. Ghi lại:

- Time range.
- Query text.
- Service/environment.
- Timestamp của event.
- Trace/request ID nếu được phép.
- Dashboard/Explore link.

Sau đó chạy query range để tái lập dữ liệu.

### 12.4. Live tail không thay alerting

Live tail cần có người mở Explore và theo dõi. Nếu không ai mở, không có nghĩa Grafana tự phát cảnh báo. Alert rules/notifications là hệ thống riêng; Live tail phục vụ quan sát trực tiếp.

### 12.5. Quyền và khả năng hỗ trợ

Một user có thể xem dashboard nhưng không có quyền query datasource hoặc live tail. Nếu Live không hoạt động, kiểm tra:

- Datasource access.
- Tenant scope.
- Backend tail support.
- WebSocket/proxy.
- Network policy.
- Server limits.
- Grafana/datasource version.

Không khắc phục bằng cách mở rộng quyền tenant hoặc bỏ authentication khi chưa có phê duyệt.

---

## 13. Độ trễ ingestion và log timestamp

### 13.1. Event time và ingest time

Một ứng dụng ghi event lúc 14:00:00 nhưng agent batch gửi 14:00:30, Loki nhận 14:00:32. Một query range lúc 14:00:10 chưa thể thấy entry đó dù time range đã bao gồm 14:00.

### 13.2. Refresh quá nhanh không sửa được pipeline chậm

Nếu ingestion lag 30 giây, refresh mỗi 2 giây có thể chỉ lặp query và trả cùng dữ liệu. Đo:

```text
event_time → collector timestamp → send time → Loki ingest/visibility → Grafana query
```

### 13.3. Timestamp sai có thể khiến log ngoài cửa sổ

Collector có thể parse timestamp theo timezone sai hoặc dùng ingest time thay event time. Khi đó query theo time range thực tế sẽ không trả log ở vị trí người vận hành mong đợi.

Kiểm tra:

- Parser timestamp.
- Timezone/offset.
- Timestamp unit.
- Clock synchronization.
- Out-of-order entries.
- Loki acceptance/rejection policies theo version/config.

### 13.4. Logs đến muộn trong absolute range

Nếu query absolute 13:55–14:15 và một log event time 14:00 ingest lúc 14:20, lần refresh tiếp theo cùng absolute range có thể làm entry xuất hiện nếu backend chấp nhận và index/query visibility đã sẵn sàng. Cửa sổ không trượt, nhưng kết quả thay đổi vì dữ liệu đến muộn.

---

## 14. Tối ưu trải nghiệm đọc logs

### 14.1. Tránh quá nhiều text trong một panel

Logs panel nên có:

- Query hẹp theo service/environment.
- Time range vừa đủ.
- Line limit phục vụ tình huống.
- Sort direction có chủ đích.
- Wrap/prettify JSON khi cần.
- Các field quan trọng như timestamp, level, service.
- Data links sang trace hoặc runbook.

### 14.2. Chọn nội dung có cấu trúc

Ví dụ JSON:

```json
{
  "timestamp": "2026-12-08T07:00:02Z",
  "level": "error",
  "service": "checkout-api",
  "environment": "prod",
  "message": "payment timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Structured fields giúp lọc và mở details. Nhưng không phải mọi field đều cần làm Loki index label.

### 14.3. Chọn log level

- DEBUG: chi tiết phát triển, có thể rất lớn.
- INFO: luồng vận hành bình thường.
- WARN: tình huống bất thường cần quan sát.
- ERROR: thao tác/thành phần thất bại.
- FATAL/CRITICAL: nếu hệ thống có quy ước, cần chuẩn hóa rõ.

Không giả định mọi ứng dụng dùng cùng cách viết `level`, hoặc tất cả logs có trường severity.

### 14.4. Dedupe và grouping

Một số visualization có thể cung cấp deduplication hoặc grouping tương tự. Dedupe giúp giảm dòng lặp trong giao diện, nhưng **không làm biến mất log gốc khỏi Loki** và không thay thế thống kê số lần xảy ra.

Nếu cần đo số lần lỗi, dùng query/count phù hợp; không đếm số dòng còn lại sau dedup UI.

### 14.5. Expand log details

Khi mở một log entry, có thể xem labels, parsed fields hoặc metadata tùy datasource. Dùng details để tìm `trace_id`, `request_id` hoặc exception fields, rồi mở liên kết tương ứng nếu quyền cho phép.

---

## 15. Query inspector và kiểm tra limit thực tế

Khi giao diện trả ít dòng, đừng tăng limit ngay. Kiểm tra request.

### 15.1. Những thông tin nên kiểm tra

- Data source UID/tenant.
- Query text sau variable interpolation.
- Start/end timestamp.
- Direction.
- Limit.
- Query type/range.
- Response count.
- Status/errors.
- Query duration.
- Có dấu hiệu truncation/limit không?
- Backend/proxy có response cap không?

### 15.2. Phân biệt ba kết quả

**A. Query trả đúng số dòng dưới limit**

Có thể khoảng đó thực sự có ít entries phù hợp.

**B. Query trả đúng mức limit**

Có khả năng kết quả bị giới hạn; cần chia time range/selector để kiểm tra còn entries không.

**C. Query lỗi hoặc timeout**

Không phải kết quả rỗng. Xử lý backend/query/permission trước khi kết luận không có log.

### 15.3. Kiểm tra bằng time range nhỏ

Chia một khoảng 1 giờ thành bốn khoảng 15 phút và chạy cùng selector. Nếu mỗi đoạn trả dưới limit, có thể ghép timeline để xem hết kết quả trong điều kiện giới hạn.

Cần tránh gap/overlap ở ranh giới time buckets; timestamp có độ phân giải và query semantics riêng. Dùng các khoảng liền nhau có điểm đầu/cuối rõ, kiểm tra entries ở ranh giới để không bỏ hoặc đếm trùng.

### 15.4. So count với lines

Dùng metric query để biết số log entries khớp, rồi query raw lines để đọc nội dung. Nếu count cho 20.000 mà UI hiện 1.000, đây là dấu hiệu khác nhau giữa **tổng volume** và **số lines được trả/hiển thị**. Kiểm tra cùng selector/time window và chú ý count có thể bị ảnh hưởng bởi ingest delay hoặc query evaluation semantics.

---

## 16. Bảo mật, quyền và thông tin nhạy cảm

Logs có thể chứa:

- Email, IP, customer IDs.
- Request/response payloads.
- Session identifiers hoặc access tokens.
- Internal hostnames và service topology.
- Stack traces có secrets.
- Trace IDs có khả năng liên kết với dữ liệu nhạy cảm.

Line limit thấp không thay thế kiểm soát truy cập. Một user có quyền query logs vẫn có thể xem dữ liệu nhạy cảm trong số dòng được trả.

Thực hành tốt:

1. Áp dụng redaction ở nguồn/pipeline.
2. Phân quyền datasource/tenant/folder phù hợp.
3. Không truyền raw log lines hoặc secrets trong URL data links.
4. Giới hạn Live tail cho người có nhu cầu và quyền hợp lệ.
5. Không lưu token trong dashboard variables.
6. Kiểm tra audit logs nếu nền tảng hỗ trợ.
7. Dùng selectors giới hạn đúng môi trường/tenant.
8. Không chia sẻ Explore links chứa thông tin nhạy cảm ra ngoài tổ chức.

---

## 17. Quy trình thực hành A — Xem lỗi mới nhất với Line limit

**Mục tiêu:** Dùng line limit và backward direction để tìm log gần hiện tại.

**Chuẩn bị:** Loki datasource test, logs có labels service/environment, quyền Explore.

**Thực hiện:**

1. Mở Explore và chọn Loki.
2. Chọn Last 15 minutes.
3. Nhập selector hẹp theo service prod.
4. Chạy query và ghi số entries.
5. Đặt Line limit vừa phải, ví dụ 500.
6. Chọn Backward/newest first nếu UI hỗ trợ.
7. Thêm line filter `|= "timeout"`.
8. Kiểm tra response count và query duration.
9. Tăng/giảm limit có chủ đích, quan sát payload/UI.
10. Không suy luận số log tổng từ số dòng hiển thị.

**Tiêu chí đạt:** Giải thích được vai trò time range, limit và direction độc lập.

---

## 18. Quy trình thực hành B — Dựng timeline lịch sử với Forward

**Mục tiêu:** Đọc chuỗi sự kiện trước và sau deployment.

**Thực hiện:**

1. Chọn absolute range từ 5 phút trước deploy tới 10 phút sau.
2. Filter environment/service/version.
3. Chọn Forward/oldest first nếu query editor hỗ trợ.
4. Đặt line limit đủ cho đoạn đang kiểm tra.
5. Đọc startup, readiness, lỗi, retries và rollback theo thời gian.
6. Nếu chạm limit, chia time range thành các đoạn nhỏ.
7. Ghi timestamp và event IDs ở ranh giới.
8. Đối chiếu annotations và metrics.

**Tiêu chí đạt:** Không dùng backward rồi nhầm thứ tự timeline; không bỏ khoảng thời gian khi chia query.

---

## 19. Quy trình thực hành C — Dashboard auto-refresh

**Mục tiêu:** Chọn refresh interval phù hợp với logs panel.

**Thực hiện:**

1. Tạo dashboard thử nghiệm với một Logs panel.
2. Dùng relative time range.
3. Chọn query selector hẹp.
4. Thử manual refresh.
5. Bật auto-refresh ở chu kỳ phù hợp, ví dụ 30 giây.
6. Quan sát logs mới và cách relative range trượt.
7. Chuyển sang absolute range; refresh và quan sát cửa sổ không trượt.
8. Tắt refresh khi điều tra lịch sử.
9. Mở Query inspector để xem số requests/query duration.
10. Thử nhiều panels hoặc nhiều người xem trong staging nếu cần đánh giá tải.

**Tiêu chí đạt:** Phân biệt dashboard polling với Live tail và hiểu ảnh hưởng query load.

---

## 20. Quy trình thực hành D — Live tail sau deployment

**Mục tiêu:** Quan sát log mới khi service khởi động/rollout.

**Thực hiện:**

1. Mở Explore và chọn Loki.
2. Dùng selector theo service/environment.
3. Xác nhận query lịch sử trả đúng streams.
4. Bật Live tail.
5. Quan sát log mới trong một khoảng có kiểm soát.
6. Pause để đọc một lỗi.
7. Ghi timestamp và trace ID nếu có.
8. Resume để xem tiếp.
9. Dừng Live tail.
10. Chạy query range lịch sử để xác nhận logs trong khoảng đã theo dõi.
11. Đối chiếu metrics/Tempo trace.

**Tiêu chí đạt:** Nêu được Live tail chỉ theo dõi entries mới, không tự hồi tố logs đã ingest trước khi bắt đầu.

---

## 21. Quy trình thực hành E — Chẩn đoán query bị giới hạn

**Mục tiêu:** Tìm nguyên nhân kết quả thiếu mà không tăng limit mù quáng.

**Thực hiện:**

1. Ghi query text, time range, direction và limit.
2. Xem Query inspector/request/response.
3. Kiểm tra response có chạm limit không.
4. Thu hẹp selector service/environment.
5. Thêm line filter trước parser.
6. Chia time range.
7. So với count query.
8. Nếu vẫn bị chặn, kiểm tra tenant/backend/proxy limits với admin có trách nhiệm.
9. Chọn limit mới sau khi đánh giá response size và backend capacity.
10. Ghi lại cách tái lập kết quả.

**Tiêu chí đạt:** Phân biệt limit UI, limit server, timeout và không có log khớp.
 

---

## 22. Case study 1 — Không thấy log cũ dù biết đã xảy ra lỗi

### Bối cảnh

Một service ghi 40.000 log entries trong 15 phút. Explore chỉ hiện 1.000 dòng mới nhất.

### Nguyên nhân khả dĩ

- Line limit 1.000.
- Direction Backward ưu tiên entries mới hơn.
- Selector rộng.
- Backend/tenant có max entries per query.
- Query range quá dài và response bị giới hạn.

### Cách xử lý

1. Kiểm tra limit/direction trong query editor và Query inspector.
2. Chia time range thành các khoảng nhỏ.
3. Dùng selector service/environment cụ thể.
4. Lọc lỗi bằng line filter.
5. Nếu cần toàn bộ logs, đánh giá backend/API limit và quy trình export được phép.
6. Không kết luận các dòng cũ đã bị xóa khỏi retention.

---

## 23. Case study 2 — Tăng limit làm dashboard chậm

### Bối cảnh

Người dùng tăng Line limit từ 1.000 lên 100.000 để “xem đủ log”. Dashboard có 8 panels và refresh mỗi 5 giây.

### Triệu chứng

- Response payload tăng.
- Browser render chậm.
- Backend query concurrency tăng.
- Người dùng khó đọc và scroll.
- Dashboard có thể timeout.

### Cải tiến

- Quay về limit hợp lý.
- Thu hẹp time range.
- Filter service/level trước.
- Dùng count/time series panel để xem volume.
- Dùng Explore khi cần điều tra nhiều lines.
- Chọn refresh cadence phù hợp.
- Đo lại Query inspector/backend metrics.

**Bài học:** Giới hạn quá cao có thể làm giảm chất lượng điều tra thay vì tăng độ đầy đủ hữu ích.

---

## 24. Case study 3 — Refresh mỗi giây nhưng logs vẫn đến muộn

### Bối cảnh

Dashboard refresh mỗi giây nhưng logs xuất hiện chậm khoảng 45 giây.

### Nguyên nhân

Collector batch, network và Loki ingest tạo độ trễ. Refresh chỉ chạy lại query, không ép collector gửi dữ liệu ngay.

### Điều tra

1. So event timestamp với timestamp entry.
2. Kiểm tra collector batch/queue/retry.
3. Kiểm tra ingest visibility.
4. Đo query duration.
5. So thời điểm log xuất hiện trên query range và Live tail.

### Bài học

**Refresh frequency không bằng ingestion latency.**

---

## 25. Case study 4 — Live tail trống dù query lịch sử có log

### Bối cảnh

Explore query range thấy logs trong 10 phút qua, nhưng Live tail không có dòng mới.

### Khả năng

- Không có log mới được tạo.
- Collector chưa gửi entries mới.
- Live endpoint/WebSocket bị chặn.
- Datasource/plugin không hỗ trợ hoặc cấu hình live tail không đúng.
- Query selector quá hẹp.
- Tenant/permissions khác nhau.
- Service đang ghi logs sang stream labels khác.

### Cách xử lý

- Chạy lại selector ở query range.
- Xác nhận service thực sự phát log mới.
- Xem collector và Loki ingestion.
- Kiểm tra kết nối live streaming/proxy.
- Kiểm tra labels và quyền.
- Không nới quyền hoặc bỏ authentication để thử nhanh.

---

## 26. Case study 5 — Log mới xuất hiện trước, lịch sử bị thiếu do Forward/Backward

### Bối cảnh

Có 20.000 log entries trong một giờ, limit 2.000. Người điều tra muốn tìm lỗi đầu tiên nhưng đang dùng Backward.

### Nguyên nhân

Backward ưu tiên entries mới hơn theo query semantics, vì vậy phần entries đầu tiên trong timeline có thể không nằm trong response giới hạn.

### Sửa

- Dùng Forward để ưu tiên entries cũ hơn trong cửa sổ khi cần tìm lỗi đầu.
- Hoặc chia nhỏ time range.
- So với query count.
- Ghi lại khoảng đã đọc để không bỏ sót.

---

## 27. Case study 6 — Refresh dashboard không cập nhật vì absolute range

### Bối cảnh

Dashboard đang xem khoảng 13:00–13:30 cố định. Người dùng bật refresh 10 giây nhưng mong thấy log 14:00.

### Nguyên nhân

Absolute range không tự trượt theo thời gian. Refresh chạy lại cùng khoảng cũ.

### Sửa

- Chuyển sang relative range như Last 15 minutes nếu muốn cửa sổ trượt.
- Hoặc đặt absolute range mới.
- Dùng Live tail nếu mục tiêu là quan sát entries mới.
- Phân biệt query history và streaming.

---

## 28. Case study 7 — Count query lớn hơn số dòng trong panel

### Bối cảnh

Metric query `count_over_time` cho thấy 15.000 entries khớp, nhưng Logs panel chỉ hiện 1.000.

### Giải thích

Count query tổng hợp số entries trong cửa sổ, còn Logs panel bị giới hạn số lines trả/hiển thị. Hai kết quả không mâu thuẫn nếu cùng selector/time window và count semantics.

### Cần xác minh

- Selector/time range có giống nhau?
- Count query có cùng parser/filters?
- Query range có bị line limit?
- Logs có đến muộn hoặc out-of-order?
- Có dedup ở visualization không?

Không dùng số dòng còn lại sau UI dedup làm tổng log count.

---

## 29. Case study 8 — Một log có trace ID nhưng query quá rộng

### Bối cảnh

Người dùng tìm một trace ID trong toàn tenant, tăng line limit lên rất cao và chạy regex trên nhiều streams.

### Rủi ro

Query tốn kém, trả nhiều dữ liệu không liên quan, lộ thông tin vượt phạm vi cần thiết.

### Cải tiến

- Giới hạn service/environment/time range.
- Dùng structured metadata/parser phù hợp.
- Tìm trace ID trong khoảng hẹp.
- Giữ trace ID ở dạng string, không tạo index label cardinality cao một cách tùy tiện.
- Mở Tempo từ row có ID khi có quyền.

---

## 30. Câu hỏi tự kiểm tra

### Câu 1 — Line limit

Line limit 1.000 có nghĩa Loki chỉ lưu 1.000 log entries không?

### Câu 2 — Time range

Time range Last 1 hour và Line limit 2.000 khác nhau thế nào?

### Câu 3 — Backward

Backward thường ưu tiên entries nào?

### Câu 4 — Forward

Khi dựng timeline từ deploy tới rollback, direction nào thường dễ đọc hơn?

### Câu 5 — Limit chạm trần

Query trả đúng mức limit. Có thể kết luận chỉ có đúng số log đó trong khoảng không?

### Câu 6 — Retention

Tăng line limit có khôi phục logs đã hết retention không?

### Câu 7 — Server limit

Tăng Line limit ở Grafana nhưng số entries không tăng. Những tầng nào có thể giới hạn?

### Câu 8 — Refresh

Dashboard refresh mỗi 5 giây có nghĩa collector gửi log mỗi 5 giây không?

### Câu 9 — Relative range

Dashboard Last 15 minutes auto-refresh. Cửa sổ có trượt theo hiện tại không?

### Câu 10 — Absolute range

Dashboard absolute 13:00–13:30 auto-refresh. Cửa sổ có tự thành 13:30–14:00 không?

### Câu 11 — Live tail

Bật Live tail lúc 14:05 có tự tải lại log đã ingest lúc 14:00 không?

### Câu 12 — Pause

Pause Live tail có nên được coi là lưu trữ đầy đủ mọi log trong lúc pause không?

### Câu 13 — Live vs refresh

Khác biệt chính giữa Live tail và dashboard auto-refresh là gì?

### Câu 14 — Explore

Vì sao Live tail thường được dùng ở Explore thay vì giả định mọi Logs panel có tính năng này?

### Câu 15 — Query filter

Tại sao nên dùng label selectors cụ thể trước parser JSON?

### Câu 16 — Line filter

Khi chỉ tìm substring literal `timeout`, nên cân nhắc `|=` hay regex phức tạp?

### Câu 17 — Cardinality

Vì sao không nên biến mọi trace_id/request_id thành Loki index labels?

### Câu 18 — Count

`count_over_time` đếm log entries có đồng nghĩa đếm HTTP requests không?

### Câu 19 — Dedup UI

Logs panel deduplicate các dòng giống nhau. Tổng số log gốc trong Loki có giảm không?

### Câu 20 — Ingestion lag

Refresh liên tục nhưng logs đến trễ 30 giây. Nên kiểm tra phần nào của pipeline?

### Câu 21 — Query error

Query timeout có tương đương không có log nào khớp không?

### Câu 22 — Logs panel

Dashboard overview có nên hiển thị 100.000 log lines không?

### Câu 23 — Direction và limit

Cùng query/time range/limit nhưng đổi backward sang forward có thể trả tập entries khác nhau không?

### Câu 24 — Timezone

Log có timestamp `2026-12-08T06:58:00Z` hiển thị 13:58 UTC+07. Đây có phải hai thời điểm khác nhau không?

### Câu 25 — Selector

Query `{service="checkout-api"}` có chắc chỉ lấy production không?

### Câu 26 — Query inspector

Khi kết quả thiếu, cần xem những tham số nào trong request?

### Câu 27 — Relative và absolute

Khi nào nên dùng absolute range thay relative range?

### Câu 28 — Live tail trống

Query range có logs nhưng Live tail trống. Có thể do nguyên nhân nào?

### Câu 29 — Backend limit

Có nên tăng server max entries per query ngay khi panel chạm limit không?

### Câu 30 — Bảo mật

Line limit thấp có thay thế redaction và quyền truy cập logs không?

---

## 31. Đáp án tham khảo

1. Không. Đây là giới hạn entries trả/hiển thị của query; retention là chính sách lưu trữ riêng.
2. Time range xác định khoảng thời gian tìm kiếm; line limit giới hạn số entries trả trong một query.
3. Entries mới hơn (newest first) trong query range.
4. Forward/oldest first để dựng timeline theo thời gian tăng dần.
5. Không. Có thể còn entries nhưng bị giới hạn; chia nhỏ time range và kiểm tra request/response.
6. Không. Retention đã xóa dữ liệu thì tăng line limit không khôi phục được.
7. Grafana query option, tenant/data source limits, Loki querier/query frontend, proxy/API gateway và timeout/response limits.
8. Không. Refresh chỉ chạy lại query; ingestion cadence/latency phụ thuộc collector và backend.
9. Có. Relative range dịch theo thời điểm refresh.
10. Không. Absolute range giữ nguyên hai mốc.
11. Không. Live tail nhận log mới; cần query range để xem lịch sử trước 14:05.
12. Không. Buffer/pause behavior tùy phiên bản; chạy query lịch sử để tái lập khoảng cần thiết.
13. Auto-refresh lặp query range; Live tail nhận entries mới qua streaming khi được hỗ trợ.
14. Explore cung cấp workflow query/streaming tương tác; không phải mọi Logs panel/datasource có cùng khả năng Live tail.
15. Selector giúp thu hẹp streams từ index trước khi parser xử lý nội dung, thường giảm dữ liệu phải xét.
16. `|=` cho substring literal khi phù hợp; regex chỉ dùng khi cần pattern.
17. Cardinality cao làm tăng số streams/index và chi phí vận hành.
18. Không. Một request có thể ghi nhiều lines; logs có thể sample/drop.
19. Không. Dedup UI chỉ thay cách hiển thị, không xóa entries trong Loki.
20. Collector, batching, queue/retry, network, Loki ingest/visibility và timestamp parsing.
21. Không. Timeout là query error; không thể kết luận tập kết quả rỗng.
22. Thường không. Dùng summary panels và link Explore cho điều tra sâu.
23. Có. Direction quyết định phần nào được ưu tiên khi kết quả vượt limit.
24. Không. Đó là cùng một instant ở hai timezone.
25. Không. Cần thêm environment selector nếu stream có cả prod/staging.
26. Query sau interpolation, start/end, direction, limit, datasource/tenant, response count, status/error, duration.
27. Khi tái lập sự cố, so sánh trước/sau event hoặc kiểm tra một khoảng lịch sử cố định.
28. Không có log mới, collector chưa gửi, selector sai, WebSocket/proxy, permissions hoặc datasource không hỗ trợ live.
29. Không. Tối ưu query và xác định giới hạn tầng nào trước; chỉ đổi server config sau khi đánh giá capacity.
30. Không. Redaction, authentication, authorization và tenant isolation vẫn cần độc lập.

---

## 32. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Chỉ thấy log mới | Backward + line limit | Đổi Forward hoặc chia time range |
| Thiếu log cũ | Kết quả chạm limit | Xem request limit, chia nhỏ time |
| Tăng limit nhưng vẫn không thêm | Server/tenant/proxy cap | Query inspector, backend limits |
| Không có log lịch sử | Time range sai hoặc retention hết | Kiểm tra absolute range và retention |
| Dashboard không thấy log mới | Absolute range cố định | Chuyển relative hoặc đổi range |
| Refresh nhiều nhưng không cập nhật | Ingestion lag hoặc query range cố định | Đo pipeline và time picker |
| Logs panel chậm | Query rộng/limit cao/refresh quá nhanh | Selector hẹp, giảm lines, đo query |
| Browser ngốn RAM | Response payload lớn | Giảm line limit, dùng Explore theo đoạn |
| Live tail không có entries | Không có ingest mới hoặc stream lỗi | Query range, collector, WebSocket |
| Live tail bắt đầu muộn | Chỉ nhận entries mới | Chạy query lịch sử |
| Pause rồi thiếu logs | Buffer không bảo đảm đầy đủ | Query range theo timestamps |
| Sai thứ tự log | Direction/sort order khác nhau | Kiểm tra query options và panel sorting |
| Count lớn hơn lines | Line limit hoặc dedup UI | So count query và raw response |
| Query timeout | Scan rộng, backend quá tải | Thu hẹp selector/time, tối ưu pipeline |
| Chỉ staging xuất hiện | Selector thiếu environment | Thêm environment label |
| Không thấy log của một pod | Labels thay đổi hoặc target/ingestion mất | Xem streams và collector |
| Parser JSON chậm | Parse quá nhiều dòng | Line filter trước parser |
| Tìm trace ID quá nặng | Query rộng, cardinality cao | Thu hẹp service/time; dùng metadata/parser |
| Log xuất hiện lệch giờ | Timestamp/timezone sai | So event time và Loki entry time |
| Không truy vấn được datasource | Permission/tenant/UID | Kiểm tra access và datasource |
| Dòng dài bị cắt | Giới hạn line size/response/rendering | Kiểm tra backend, proxy và UI |
| Auto-refresh gây tải | Nhiều panels/users, interval ngắn | Điều chỉnh cadence và query count |

---

## 33. Checklist trước khi đưa Logs panel vào vận hành

### Query và phạm vi

- [ ] Đã chọn đúng Loki/data source và tenant.
- [ ] Label selectors giới hạn environment/service/namespace phù hợp.
- [ ] LogQL có line filters trước parser khi phù hợp.
- [ ] Không parse JSON/regex rộng không cần thiết.
- [ ] Đã xác định query trả log lines hay metric aggregation.
- [ ] Không nhầm log line count với request count.

### Line limit và direction

- [ ] Đã biết Line limit/Max lines đang áp dụng.
- [ ] Hiểu limit của Grafana có thể khác server/tenant limits.
- [ ] Đã chọn Backward cho logs mới hoặc Forward cho timeline khi cần.
- [ ] Khi chạm limit, đã thu hẹp time range/selectors trước khi tăng mạnh.
- [ ] Không suy ra tổng log volume từ số dòng hiển thị.
- [ ] Đã kiểm tra response count/limit bằng Query inspector.
- [ ] Đã xem xét response size và browser rendering.

### Time và freshness

- [ ] Relative/absolute time range được chọn theo mục tiêu.
- [ ] Timezone và timestamp source được xác minh.
- [ ] Ingestion lag được hiểu và đo khi cần.
- [ ] Retention được kiểm tra ở backend.
- [ ] Auto-refresh interval không quá ngắn so với query cost.
- [ ] Dashboard absolute range không bị nhầm là cửa sổ tự trượt.
- [ ] Stale data/query errors không bị coi là No logs.

### Live tail

- [ ] Data source/version có hỗ trợ Live tail.
- [ ] Query selector hẹp và đúng tenant.
- [ ] Người dùng biết Live tail chỉ nhận entries mới.
- [ ] Pause/resume không được coi là lưu trữ đầy đủ.
- [ ] Đã dừng Live tail khi không cần theo dõi.
- [ ] Có cách query range để tái lập lịch sử.
- [ ] WebSocket/proxy/permissions được kiểm tra nếu Live không chạy.

### Dashboard và vận hành

- [ ] Logs panel hiển thị lượng dữ liệu phù hợp với mục đích.
- [ ] Có link sang Explore cho điều tra sâu.
- [ ] Có thể mở log details/trace IDs theo quyền.
- [ ] Dedup UI không bị dùng để đếm số lỗi.
- [ ] Không đưa secrets/PII vào links hoặc dashboard variables.
- [ ] Query performance đã được đo với nhiều panels/users nếu cần.
- [ ] Dashboard refresh và alerting được hiểu là hai cơ chế khác nhau.

---

## 34. Tổng kết và tài liệu tham khảo

Để **giới hạn số dòng và chọn cách làm mới hoặc theo dõi trực tiếp**, hãy quyết định theo mục tiêu:

- **Line limit** điều khiển số entries được trả/hiển thị trong một lần query. Khi chạm limit, chia time range và thu hẹp selector trước khi tăng mạnh.
- **Direction** quyết định ưu tiên log cũ hay mới trong kết quả. Backward hữu ích cho lỗi mới; Forward hữu ích để dựng timeline lịch sử.
- **Dashboard refresh** chạy lại query theo time range hiện tại. Relative range trượt theo thời gian; absolute range giữ nguyên.
- **Live tail** nhận log mới được ingest qua streaming khi hỗ trợ. Nó không tự tải lại logs lịch sử trước thời điểm bắt đầu.
- **Retention, ingestion và query limits** là các cơ chế riêng. Không tăng line limit để giải quyết log đã hết retention, ingestion chậm hoặc query timeout.
- **Explore** là nơi thích hợp để thử LogQL và theo dõi Live tail; **Logs panel** đưa một góc nhìn logs có kiểm soát vào dashboard.

Một quy trình điều tra hiệu quả là:

**Chọn time range → giới hạn selector → chọn direction → đặt line limit → kiểm tra kết quả/query inspector → refresh hoặc Live tail đúng mục tiêu → mở logs/traces liên quan.**

Tài liệu chính thức để đối chiếu theo Grafana/Loki version đang triển khai:

- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/)
- [Grafana — Logs visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/logs/)
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/)
- [Grafana — Loki query editor](https://grafana.com/docs/grafana/latest/datasources/loki/query-editor/)
- [Grafana — Live tail in Explore](https://grafana.com/docs/grafana/latest/explore/logs-integration/)
- [Grafana — Dashboard time range controls](https://grafana.com/docs/grafana/latest/dashboards/use-dashboards/)
- [Grafana — Dashboard refresh](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/view-dashboard/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Loki — Query API](https://grafana.com/docs/loki/latest/api/)
- [Grafana Loki — Limits configuration](https://grafana.com/docs/loki/latest/configure/)
- [Grafana Loki — Labels and cardinality](https://grafana.com/docs/loki/latest/get-started/labels/)
- [Grafana — Data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)



