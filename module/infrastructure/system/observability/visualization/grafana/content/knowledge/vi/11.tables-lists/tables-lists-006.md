# Chọn cột ngang hoặc dọc theo số nhóm và độ dài tên

## Mục tiêu bài học

Một dashboard Grafana cần trả lời: “Trong 15 phút qua, **endpoint nào tạo nhiều HTTP 5xx nhất**?”. Nếu chỉ có bốn endpoint với tên ngắn như `/login` hoặc `/health`, biểu đồ cột **dọc** dễ đọc và tiết kiệm diện tích. Nhưng khi danh sách tăng lên 15 endpoint, trong đó có tên `/api/v2/orders/{orderId}/confirm-payment`, các nhãn dưới cột sẽ va chạm, bị cắt hoặc phải xoay khó đọc. Cùng một bộ dữ liệu, chuyển sang cột **ngang** thường giúp đặt tên danh mục cạnh từng thanh và so sánh thứ hạng nhanh hơn.

Đó là bài toán chọn **hướng của biểu đồ cột** (*horizontal versus vertical bar chart*) theo **số lượng nhóm** và **độ dài nhãn**. Quyết định này không chỉ liên quan thẩm mỹ: nó ảnh hưởng việc người trực ca có đọc được tên dịch vụ, route, pod, region hoặc loại lỗi hay không.

Bài thuộc chương **Bảng và danh mục**, trong module thiết kế dashboard Grafana truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sẽ dùng **Bar chart**, khi thích hợp dùng **Table**, **Explore**, **transformations**, **variables** và liên kết sang logs/traces để điều tra sự cố.

Sau bài này, bạn có thể:

1. Phân biệt **biểu đồ cột dọc** (categories trên trục X), **biểu đồ cột ngang** (categories trên trục Y), cùng khác biệt với **Time series** và **Bar gauge**.
2. Chọn hướng cột dựa trên **số nhóm, độ dài tên, mục đích so sánh, kích thước panel** và tính ổn định khi dashboard được lọc.
3. Chuẩn bị một bảng dữ liệu “**một dòng cho một nhóm**” với nhãn danh mục rõ ràng và một hoặc nhiều giá trị số cùng ý nghĩa.
4. Tổng hợp và sắp xếp dữ liệu bằng **SQL, PromQL hoặc LogQL**, đặt **Top N** có chủ đích, không gây sai lệch khi bỏ nhóm nhỏ.
5. Cấu hình Bar chart trong Grafana: **Orientation, category/value fields, sorting, width, show values, units, thresholds, tooltip** theo khả năng phiên bản.
6. Nhận diện tình huống nên dùng **Table, Bar gauge, Time series, phân trang hoặc drill-down**, thay vì cố nhồi hàng chục cột vào một panel.

> **Nguyên tắc cốt lõi:** Nhãn danh mục cần được **đọc chính xác** trước khi người dùng kết luận thanh nào lớn nhất. Hướng cột là cách bố trí cho dữ liệu; nó không làm thay đổi công thức, đơn vị hoặc độ tin cậy của phép đo.

---

## 1. Dữ liệu danh mục khác dữ liệu chuỗi thời gian

Giả sử hệ thống `checkout-api` có bảng thống kê lỗi HTTP 5xx trong 15 phút:

| Route (nhóm) | HTTP 5xx (requests) |
| --- | ---: |
| `/health` | 2 |
| `/login` | 18 |
| `/checkout` | 46 |
| `/payment` | 70 |

Đây là một bảng có **chiều danh mục** (`route`) và **đại lượng số** (`error_requests`). Mỗi dòng nói về một nhóm; các thanh dùng để so sánh **độ lớn giữa nhóm**.

Nếu dữ liệu thay thành:

| Thời điểm | HTTP 5xx/s |
| --- | ---: |
| 10:00 | 0,2 |
| 10:01 | 0,5 |
| 10:02 | 1,7 |
| 10:03 | 0,4 |

thì câu hỏi là **lỗi diễn biến theo thời gian ra sao?**. Thông thường nên dùng **Time series** (đường hoặc cột theo thời gian) thay vì biến từng timestamp thành một danh mục rời rạc.

### Ba cấu trúc cần nhận ra

| Cấu trúc | Trục danh mục/thời gian | Trục giá trị | Câu hỏi chính |
| --- | --- | --- | --- |
| **Vertical Bar chart** | Danh mục nằm ngang (trục X) | Số đo trên trục Y | Các nhóm tên ngắn khác nhau thế nào? |
| **Horizontal Bar chart** | Danh mục nằm dọc (trục Y) | Số đo trên trục X | Nhóm nào đứng đầu khi có nhiều nhãn dài? |
| **Time series bar style** | Thời gian liên tục trên trục X | Số đo trên trục Y | Các khoảng thời gian thay đổi thế nào? |

**Không nhầm hướng cột với loại dữ liệu.** Chuyển Bar chart từ Vertical sang Horizontal chỉ xoay cách đặt axes; phép đếm số request theo route vẫn là phép đếm đó.

### Hình dung một bộ dữ liệu ở hai hướng

Cột dọc (tên ngắn, bốn nhóm):

```text
HTTP 5xx (requests)
70 |                   █
60 |                   █
50 |                   █
40 |           █       █
30 |           █       █
20 |           █       █
10 |    █      █       █
 0 +---------------------------
     health login  checkout payment
```

Cột ngang (tên có thể dài hơn):

```text
HTTP 5xx (requests)
  /payment   | ███████████████████████ 70
  /checkout  | ███████████████         46
  /login     | ██████                  18
  /health    | █                        2
```

Hai hình chỉ minh họa bố cục, không phải biểu đồ Grafana có tỷ lệ pixel chính xác. Với cột ngang, **tên dài có thêm chiều ngang để đọc**, vì mỗi danh mục nằm trên một dòng.

---

## 2. Tiêu chí chọn ngang hay dọc

### 2.1. Khi nào chọn cột dọc?

**Vertical** thường thuận tiện khi:

- Có **ít nhóm**, ví dụ 3–6 nhóm (mốc gợi ý, không phải giới hạn của Grafana).
- Nhãn **ngắn, quen thuộc, ít thay đổi**: `prod`, `staging`, `dev`; `2xx`, `4xx`, `5xx`; `us`, `eu`, `apac`.
- Cần so sánh **một số nhóm theo thứ tự tự nhiên**: các bước pipeline có trình tự, cấp độ `P0–P3`, tháng/quý nếu đang dùng category chart.
- Panel có **đủ chiều rộng** và chiều cao không lớn; cột dọc dễ quét từ trái sang phải.
- Có nhiều series **cùng đơn vị** cần đặt cạnh nhau theo một số nhóm nhỏ.

Ví dụ: tỷ lệ lỗi cho ba môi trường sau khi chuẩn hóa cùng cách tính.

### 2.2. Khi nào chọn cột ngang?

**Horizontal** thường thuận tiện khi:

- Có **nhiều hơn vài nhóm**, như 8–15 service/route (mốc tham khảo cần thử với kích thước panel).
- Tên nhóm **dài**, có cấu trúc đường dẫn hoặc tên resource: `payments-service-europe-production`.
- Muốn đọc một **bảng xếp hạng Top N**: endpoint gây nhiều lỗi, vùng có queue depth cao nhất, các job sử dụng nhiều CPU nhất.
- Danh mục cần **sắp theo số đo giảm dần** để nhìn thứ hạng rõ ràng.
- Panel có thể được tăng chiều cao, mỗi thanh ứng với **một dòng tên**.
- Cần giữ tên không bị xoay, đè lên nhau hoặc rút gọn đến mức khó nhận dạng.

Ví dụ: Top 10 routes theo HTTP 5xx requests/s trong 5 phút.

### 2.3. Khi nào không nên dùng cả hai?

Khi có **hàng chục đến hàng trăm nhóm**, lựa chọn ngang/dọc thường không còn là vấn đề chính: **mật độ thông tin quá cao**.

Nếu cần xem 80 pod, mỗi pod có trạng thái, error rate, owner, node và timestamp, một **Table** có sorting/filtering và data links sẽ phù hợp hơn. Nếu chỉ cần “10 pod đứng đầu”, hãy lọc Top 10 và dùng cột ngang. Nếu các nhóm có ý nghĩa theo **thời gian liên tục**, hãy cân nhắc Time series. Nếu cần so sánh một tập nhỏ nhiều chỉ số độc lập, Bar gauge hoặc Stat cũng có thể phù hợp tùy câu hỏi.

### Ma trận lựa chọn nhanh

| Số nhóm | Độ dài nhãn | Lựa chọn khởi đầu | Điều cần kiểm tra |
| --- | --- | --- | --- |
| 2–5 | Ngắn (ví dụ `P0`, `P1`) | **Dọc** | Có thể nhận dạng từng cột ngay không? |
| 2–5 | Dài (`production-eu-west-1`) | **Ngang** hoặc dọc nếu xoay nhãn vẫn rõ | Không cắt tên môi trường |
| 6–12 | Ngắn | Dọc **hoặc** ngang tùy chiều rộng | Nhãn có chồng nhau và thanh đủ rộng không? |
| 6–12 | Dài | **Ngang** | Chiều cao có đủ cho mọi hàng không? |
| 13–20 | Dài hoặc thay đổi thường xuyên | **Ngang + Top N** hoặc Table | Có mất nhóm quan trọng khi lọc Top N không? |
| Trên 20–30 | Bất kỳ | **Table, phân nhóm, drill-down**; dùng bar cho subset | Khả năng đọc, hiệu năng và chi phí query |

Những con số là **quy tắc thiết kế thực nghiệm**, không phải ngưỡng kỹ thuật cứng của Grafana. Dashboard 1.920px và màn hình laptop 1.280px có sức chứa khác nhau. Luôn kiểm tra ở kích thước người dùng thực sự sử dụng.

---

## 3. Tên nhóm dài gây vấn đề gì ở cột dọc?

Giả sử các route gồm:

- `/api/v2/orders/{orderId}/confirm-payment`
- `/api/v2/customers/{customerId}/saved-methods`
- `/api/v2/checkout/validate-discount-code`
- `/api/v2/inventory/reserve-order-items`

Với cột dọc, các nhãn nằm ở đáy mỗi thanh. Khi chiều rộng panel không đủ:

1. **Chồng nhãn:** Tên đè lên nhau; khó biết thanh nào tương ứng route nào.
2. **Cắt nhãn:** Chỉ còn `/api/v2/ord...`, trong khi nhiều route cùng tiền tố.
3. **Xoay nhãn:** Có thể tránh chồng nhưng phải đọc dọc/chéo, làm tăng thời gian tìm nhóm.
4. **Chiếm khoảng trống:** Phải để nhiều không gian cho trục X; diện tích biểu đồ số nhỏ lại.
5. **Sai nhận dạng:** Người xem nhầm `/orders/.../submit` với `/orders/.../confirm` hoặc nhầm môi trường.

Chuyển sang **cột ngang** đặt tên ở mép trái và chiều dài thanh theo trục X. Tên thường dễ đọc hơn, nhưng nếu chúng quá dài, vẫn phải xử lý **rút gọn có chủ đích, tooltip hoặc drill-down**.

### Rút gọn tên: đúng và sai

| Nhãn gốc | Nhãn rút gọn | Đánh giá |
| --- | --- | --- |
| `/api/v2/orders/{orderId}/confirm-payment` | `orders/confirm-payment` | Hợp lý nếu không trùng nhãn khác |
| `/api/v2/orders/{orderId}/cancel-payment` | `orders/cancel-payment` | Giữ phần phân biệt |
| `/api/v2/orders/{orderId}/confirm-payment` | `orders/...` | **Nguy hiểm** nếu nhiều route đều thành `orders/...` |
| `payments-prod-eu-west-1` | `payments · eu-west-1` | Có thể tốt nếu environment đã thể hiện rõ ở dashboard |
| `payments-prod-eu-west-1` | `payments` | **Dễ nhầm** khi có nhiều region/env |

**Không dùng label tùy ý thay thế identity của nhóm.** Nếu rút gọn tên, nên bảo toàn định danh thật trong dữ liệu, tooltip, data link hoặc drill-down. Nếu dùng route để điều tra request, hãy giữ **route template** đã chuẩn hóa, không dùng đường dẫn thực chứa mã đơn hàng hay dữ liệu cá nhân.

---

## 4. Chuẩn bị dữ liệu cho Grafana Bar chart

Một **Bar chart theo danh mục** cần dữ liệu có **trường xác định nhóm** và **ít nhất một trường giá trị số**. Cách chuẩn bị dễ hiểu là một bảng:

| service | error_requests | success_requests |
| --- | ---: | ---: |
| checkout-api | 140 | 8.600 |
| payment-api | 260 | 3.900 |
| catalog-api | 15 | 12.400 |
| identity-api | 40 | 9.300 |

Khi chọn `service` làm tên danh mục và `error_requests` làm trường số, Grafana có thể vẽ một thanh cho mỗi service.

### 4.1. Dữ liệu dạng bảng “một nhóm một dòng”

**Ưu điểm:**

- Dễ xác định category và value fields.
- Dễ áp dụng sorting, tính Top N và kiểm tra các nhóm bị thiếu.
- Dễ xem raw data trong **Inspect → Data**.
- Dễ thêm các cột metadata cho Table hoặc link, nhưng không bắt buộc vẽ tất cả cột.

**Lưu ý:** Với các phiên bản/plugin nhất định, Bar chart làm việc tốt nhất khi có **một data frame** chứa trường nhãn và trường số. Nếu nhiều truy vấn tạo nhiều frames độc lập, hãy dùng **transformation/join/grouping** có chủ đích để tạo dạng bảng trước khi vẽ. Không nên kỳ vọng Grafana tự ghép đúng dữ liệu chỉ dựa trên tên cột trùng nhau.

### 4.2. Dữ liệu dạng dài và dạng rộng

**Dạng dài (long):**

| service | status_class | requests |
| --- | --- | ---: |
| checkout-api | 2xx | 8.600 |
| checkout-api | 5xx | 140 |
| payment-api | 2xx | 3.900 |
| payment-api | 5xx | 260 |

**Dạng rộng (wide):**

| service | requests_2xx | requests_5xx |
| --- | ---: | ---: |
| checkout-api | 8.600 | 140 |
| payment-api | 3.900 | 260 |

Dạng rộng thuận tiện khi muốn có **hai numeric fields (2xx, 5xx)** trên mỗi category, nhưng cần chú ý thứ tự, legend và sự tương phản độ lớn. Dạng dài phù hợp phân tích theo hai chiều; có thể cần pivot/grouping transformation (tùy Grafana version) để tạo cấu trúc phù hợp cho Bar chart.

**Không tự cộng hai trường số nếu chúng đo khác đơn vị.** Ví dụ `request_rate` (requests/s) và `p95_latency` (ms) không nên đặt thành hai thanh chung một trục giá trị và gọi là so sánh cùng loại.

### 4.3. Làm rõ ý nghĩa của mỗi thanh

Mỗi thanh phải trả lời được:

- **Đại lượng là gì?** Số request lỗi, tỷ lệ lỗi, p95 latency, queue depth?
- **Đơn vị là gì?** Requests, requests/s, %, seconds, bytes?
- **Phạm vi là gì?** Trong 15 phút, theo từng region, trên môi trường nào?
- **Nhóm được tạo bằng trường nào?** `route`, `service`, `pod` hay `error_code`?
- **Giá trị là ảnh chụp hiện tại hay thống kê trong khoảng?** Instant, rate 5m, increase 15m, max của cả giờ?

Một nhãn như **“Top endpoints”** thiếu định nghĩa. Tốt hơn: **“Top 10 routes theo HTTP 5xx requests/s — prod, cửa sổ 5 phút”**.

---

## 5. Tạo cột dọc trong Grafana

Ví dụ đơn giản: muốn so sánh bốn trạng thái HTTP response class theo số request trong 15 phút:

| status_class | requests |
| --- | ---: |
| 2xx | 28.000 |
| 3xx | 1.100 |
| 4xx | 2.400 |
| 5xx | 210 |

Vì có bốn nhãn ngắn, **cột dọc** là điểm xuất phát hợp lý.

### Quy trình thao tác

1. Mở dashboard và chọn **Add visualization** hoặc **Edit panel**.
2. Chọn data source có thể trả **category + numeric value**.
3. Dùng truy vấn nhóm theo `status_class`; nếu data source trả time series, cân nhắc **Instant query** hoặc transformation rút gọn theo khoảng phù hợp.
4. Chọn visualization **Bar chart**.
5. Trong phần tùy chọn Bar chart, chọn **Orientation → Vertical** (hoặc lựa chọn tương đương theo phiên bản).
6. Xác nhận trường category là `status_class` và trường numeric là `requests`. Tùy phiên bản, Grafana có thể tự chọn category field hoặc cho cấu hình **X Axis field**.
7. Chọn **Unit** là requests/count; hiển thị giá trị trên thanh nếu chúng không gây rối.
8. Kiểm tra trục bắt đầu từ **0** cho số đếm không âm, tiêu đề và tooltip thể hiện đúng số.
9. Xem panel ở kích thước thực; nếu tên bị đè hoặc cột quá sít, điều chỉnh layout hoặc chuyển ngang.

Đối với **Bar chart**, tên control và vị trí có thể khác theo phiên bản, chẳng hạn **Orientation**, **Bar width**, **Group width**, **Show values**, **Stacking**, **Tooltip mode**, **Legend**. Điều quan trọng là xem preview và data frames, không ghi nhớ một vị trí menu duy nhất.

### Tại sao không tự động dùng stacking?

Nếu mỗi nhóm chỉ có một số, stacking không có ý nghĩa. Nếu mỗi nhóm có 2xx/4xx/5xx, stacked bar giúp xem tổng request và cấu phần; tuy nhiên, thanh 5xx nhỏ có thể khó nhìn khi 2xx quá lớn. Với mục tiêu **“nhóm nào nhiều lỗi nhất?”**, một thanh riêng cho `requests_5xx` thường rõ hơn một segment 5xx rất nhỏ trong tổng 30.000 request.

---

## 6. Tạo cột ngang: xếp hạng routes có tên dài

Giả định bảng nghiệp vụ/telemetry có dữ liệu:

| route | error_requests |
| --- | ---: |
| `/api/v2/orders/confirm-payment` | 420 |
| `/api/v2/customers/saved-methods` | 195 |
| `/api/v2/checkout/validate-discount-code` | 160 |
| `/api/v2/inventory/reserve-order-items` | 88 |
| `/api/v2/session/refresh` | 32 |
| `/health` | 3 |

Nếu vẽ cột dọc trong một panel nửa màn hình, route names dễ chồng nhau. **Cột ngang** thường thuận tiện:

1. Chọn **Bar chart → Orientation: Horizontal**.
2. Đặt **category field** là `route`, **numeric field** là `error_requests`.
3. Sắp xếp **giảm dần theo giá trị lỗi**, kiểm tra thứ tự thanh trên màn hình (trong một số layout, thứ tự hiển thị trên–dưới có thể khác thứ tự bản ghi).
4. Mở rộng chiều cao panel sao cho mỗi nhãn và mỗi thanh đủ chỗ.
5. Đặt đơn vị count/requests, bật hiện số nếu không che nhau.
6. Nếu tên dài quá, dùng nhãn đã chuẩn hóa/rút gọn **không trùng**, kèm tooltip hoặc link để xem định danh đầy đủ.
7. Với nhiều nhóm, đặt **Top N** rồi cho phép người dùng mở Table để thấy danh sách đầy đủ.

### Vì sao sắp xếp quan trọng?

Nếu các nhóm đang ở thứ tự chữ cái, người trực ca phải quét toàn bộ thanh mới biết route gây lỗi nhiều nhất. Với câu hỏi “Top routes”, **sắp giảm dần theo số lỗi** thường giúp thấy mức đóng góp ngay.

Nhưng có những danh mục **có thứ tự ngữ nghĩa**: severity `P0, P1, P2, P3`, các bước nghiệp vụ `created → validated → paid → shipped`. Khi đó **giữ thứ tự tự nhiên** thay vì sắp theo giá trị có thể làm rõ quy trình hơn. Không có quy tắc bắt buộc phải sort descending cho mọi biểu đồ.

### Đừng nhầm Top N với toàn bộ dữ liệu

Nếu panel chỉ hiển thị Top 10, đó là **10 nhóm nổi bật theo tiêu chí**; không phải 100% traffic. Ghi rõ “Top 10” trong tiêu đề và giải thích điều kiện lọc.

Nếu cần thêm nhóm **Other**, phải tính chính xác tổng phần còn lại dựa trên **cùng time range, filter, đơn vị** với Top N; tránh cộng lặp hoặc biến “Other” thành một series theo công thức khác.

---

## 7. Ví dụ SQL: chuyển bảng sự kiện thành danh mục

Giả sử một PostgreSQL reporting database có bảng `incident_events`:

| Cột | Ý nghĩa |
| --- | --- |
| `occurred_at` | Timestamp sự kiện |
| `service` | Tên dịch vụ |
| `route_template` | Route đã chuẩn hóa, không chứa request ID |
| `severity` | `info`, `warning`, `error` |
| `environment` | Môi trường |

Câu hỏi: **10 routes có số sự kiện error cao nhất trong dashboard time range, trên production**.

```sql
SELECT
  route_template AS route,
  COUNT(*) AS error_events
FROM incident_events
WHERE $__timeFilter(occurred_at)
  AND environment = 'prod'
  AND severity = 'error'
GROUP BY route_template
ORDER BY error_events DESC, route_template ASC
LIMIT 10;
```

Kết quả gồm hai cột **route (text)** và **error_events (number)**, đủ cho Bar chart. Chọn **Horizontal** khi route names dài.

### Đọc đúng kết quả

- `COUNT(*)` là **số bản ghi sự kiện** khớp điều kiện, không mặc nhiên là số request lỗi: một request có thể tạo nhiều events.
- `$__timeFilter(occurred_at)` đặt phạm vi theo time picker của Grafana.
- `ORDER BY error_events DESC` xác định nhóm có count cao hơn trước; khi hiển thị cần kiểm tra thứ tự trên panel.
- `LIMIT 10` giảm số nhóm nhưng **bỏ phần còn lại** khỏi biểu đồ.
- Truy vấn theo **PostgreSQL**; syntax `LIMIT` và macro khác nhau theo DBMS và plugin SQL.

Nếu query SQL chạy trực tiếp trên transaction DB, cần cân nhắc tải, index `occurred_at` và `environment`, read replica/reporting table, refresh interval và quyền **read-only**.

### Thêm phần trăm theo nhóm

Nếu cần hỏi “route nào có **tỷ lệ request lỗi** cao nhất?”, chỉ đếm events error là chưa đủ. Cần **mẫu số** tổng requests của cùng route và cùng time range. Một route có 10 lỗi/10 requests (100%) không thể so với route có 100 lỗi/100.000 requests (0,1%) chỉ qua số lỗi tuyệt đối.

Hãy chọn chỉ số:

- **Số lỗi** để ưu tiên nhóm gây nhiều sự kiện cần xử lý.
- **Tỷ lệ lỗi** để thấy chất lượng theo route, đi kèm mẫu số lưu lượng.
- **Error-budget burn/ảnh hưởng nghiệp vụ** nếu mục tiêu là đánh giá tác động theo SLO.

Tránh xếp hạng ratio cao nhất khi traffic cực thấp mà không ghi rõ số request và ngưỡng tối thiểu.

---

## 8. Ví dụ Prometheus: nhóm theo route và lấy Top N

Giả sử hệ thống xuất counter `http_requests_total` với labels `job`, `route`, `status`. Muốn xếp hạng **Top 10 route theo HTTP 5xx requests/s trong cửa sổ nhìn lùi 5 phút**:

```promql
topk(
  10,
  sum by (route) (
    rate(
      http_requests_total{
        job="checkout-api",
        status=~"5.."
      }[5m]
    )
  )
)
```

- `rate(counter[5m])` trả **requests/second**.
- `sum by (route)` tổng hợp các instances/status 5xx trên từng route, **nếu** các labels phù hợp với mục tiêu.
- `topk(10, ...)` chọn những route có giá trị cao nhất tại **thời điểm đánh giá**.
- `route` nên là nhãn route template chuẩn hóa (ví dụ `/orders/{id}`), **không** là URL đầy đủ chứa IDs ngẫu nhiên: nếu không, cardinality rất cao và biểu đồ không còn ý nghĩa.

### Chọn chế độ truy vấn để có bảng xếp hạng

Với Bar chart category xếp hạng **hiện tại**, thường dễ bắt đầu từ:

1. Chọn **Prometheus data source**.
2. Chọn **Instant query** tại thời điểm dashboard cần đánh giá nếu query editor hỗ trợ.
3. Chọn **Format: Table** hoặc dùng transformation phù hợp để tạo các trường **route** và **Value**.
4. Vào **Inspect → Data** kiểm tra kết quả thật sự có **một nhãn route và một numeric value cho mỗi nhóm**.
5. Chọn visualization **Bar chart**, Orientation **Horizontal**.
6. Nếu data source trả nhiều frames thay vì một bảng category/value, dùng **Labels to fields, Series to rows, Reduce, Organize fields** hoặc cách chuyển đổi thích hợp theo phiên bản; không giả định mọi plugin đều trả cùng dạng table.
7. Sắp xếp descending theo Value trong query/transformation và kiểm tra màn hình.
8. Đặt Unit theo **requests/s**, không phải requests.

**Lưu ý về `topk`:** Khi dùng range query, nhóm lọt Top 10 có thể thay đổi tại các thời điểm khác nhau. Nếu mục tiêu là một bảng xếp hạng tại một mốc, **Instant** thường đơn giản hơn. Nếu mục tiêu là xu hướng theo từng route, hãy dùng **Time series** và quản lý số series/cardinality thay vì vẽ category bar cho từng timestamp.

### Biến thể: tổng request 5xx trong 15 phút

```promql
topk(
  10,
  sum by (route) (
    increase(
      http_requests_total{
        job="checkout-api",
        status=~"5.."
      }[15m]
    )
  )
)
```

Đơn vị bây giờ là **requests tăng trong 15 phút** (ước lượng do Prometheus extrapolation và xử lý counter reset), không còn requests/s. Với query này, tên panel nên là **“Top 10 routes — HTTP 5xx over trailing 15m”**; không giữ nhãn **requests/s** từ ví dụ trước.

Một thanh có giá trị `42.7` từ `increase` có thể hợp lệ theo cơ chế ước lượng, dù đếm request là đại lượng nguyên ở thế giới thực. Nếu cần số nguyên để báo cáo nghiệp vụ, phải xác định phương pháp đếm phù hợp.

---

## 9. Ví dụ Loki: nhiều loại lỗi theo danh mục

Loki có thể chuyển logs thành **metric query** theo thời gian. Giả sử logs có indexed label `service` và environment `prod`.

Câu hỏi: **Dịch vụ nào có nhiều dòng log chứa “timeout” nhất trong 15 phút?**

```logql
topk(
  10,
  sum by (service) (
    count_over_time(
      {environment="prod"} |= "timeout" [15m]
    )
  )
)
```

Nếu Grafana/Loki query thực hiện ở chế độ **Instant**, kết quả có thể dùng tạo bảng ranking:

| service | timeout_logs |
| --- | ---: |
| payment-api | 240 |
| checkout-api | 155 |
| identity-api | 28 |
| catalog-api | 6 |

Nhãn service dài → ưu tiên **cột ngang**. Nếu chỉ có bốn tên ngắn → cột dọc cũng có thể tốt.

**Không đồng nhất**:

- `count_over_time`: số **dòng log** trong cửa sổ.
- `rate(log stream...)`: có thể biểu diễn tốc độ logs/s nếu truy vấn phù hợp.
- `http_requests_total`: counter request, không phải log count.
- `traces`: spans/trace IDs, không đồng nghĩa số dòng log.

Dữ liệu Loki có thể thiếu do sampling, dropped logs, sai labels, ingestion delay hoặc retention. Khi không thấy service trong Top 10, chưa chứng minh service không có lỗi: có thể service đứng thứ 11, chưa ingest hoặc selector sai.

### Khi nguồn là Tempo

Truy vấn một trace bằng **TraceQL** thường trả thông tin traces/spans, **không tự là bảng một dòng trên mỗi service và một số liệu để vẽ bar**. Nếu muốn xếp hạng số requests lỗi hoặc span latency theo service, cần metric đã được tạo từ traces (span metrics, metrics-generator hoặc pipeline OTel tương đương) và lưu vào backend metrics như Prometheus/Mimir, hoặc xử lý dữ liệu qua nguồn phân tích thích hợp.

Khi thanh biểu đồ chỉ ra service đáng nghi, có thể **drill-down sang Explore/Tempo** bằng trace ID hoặc truy vấn tương ứng, nếu hệ thống đã cấu hình correlation ID và links. Bar chart không tự tìm nguyên nhân.

---

## 10. Số nhóm tăng theo thời gian: thiết kế để không vỡ bố cục

Một dashboard đang có 5 routes ở staging nhưng có 50 routes ở production. Nếu hard-code giả định “luôn 5 nhóm”, giao diện production có thể không đọc được.

### Quy trình chọn hướng dựa trên dữ liệu thực

1. **Đếm số nhóm sau khi lọc:** Ví dụ `service=checkout-api`, `environment=prod`, time range 15 phút.
2. **Đo độ dài và kiểu tên:** Nhãn ngắn đồng nhất hay đường dẫn dài/có suffix ngẫu nhiên?
3. **Xác định câu hỏi:** So sánh tất cả, xem Top N hay giữ thứ tự nghiệp vụ?
4. **Chọn hướng:** Ít và ngắn → dọc; nhiều hoặc dài → ngang.
5. **Kiểm tra diện tích:** Panel đang cao/rộng bao nhiêu, người trực ca dùng desktop hay laptop?
6. **Áp dụng Top N hoặc Table:** Khi số nhóm vượt khả năng đọc.
7. **Thử với trường hợp xấu nhất** đã biết, không chỉ dữ liệu “đẹp” của development.
8. **Kiểm tra lại** sau khi thay variable/time range vì số nhóm có thể thay đổi nhiều.

### Một quy tắc thực hành không phụ thuộc phiên bản

Thay vì đặt ngưỡng cứng “từ 7 nhóm bắt buộc cột ngang”, hãy hỏi:

- Mỗi **nhãn** có còn đọc được mà không cần đoán không?
- Mỗi **thanh** có phân biệt được với thanh bên cạnh không?
- Người xem có tìm được **nhóm lớn nhất trong vài giây** không?
- Khi panel thu nhỏ còn một nửa chiều rộng, bố cục vẫn dùng được không?

Nếu một trong những điều đó thất bại, đổi orientation hoặc đổi loại visualization.

### Vì sao Top N không phải giải pháp hoàn hảo?

Top N là **lựa chọn dữ liệu**, không chỉ bố cục. Nó làm mất các nhóm đứng dưới giới hạn:

- Để điều tra **nguyên nhân phổ biến nhất**, Top 10 có thể đủ.
- Để kiểm tra **mọi service có lỗi**, Top 10 có thể bỏ sót service quan trọng.
- Với **số nhóm lớn**, cần cho người dùng Table đầy đủ, tìm kiếm/filters hoặc thay đổi N bằng variable được kiểm soát.
- Nếu nhiều nhóm bị cắt, có thể dùng “Other” như một tổng gộp với công thức nhất quán, nhưng vẫn cần khả năng drill-down.

Không gọi biểu đồ Top 10 là “Total errors by all routes” nếu nó không hiển thị toàn bộ các routes.

---

## 11. Sắp xếp, nhãn và giá trị: ba điều làm chart đáng tin

### 11.1. Sorting làm rõ mục tiêu

Đối với **ranking**, hãy sắp **theo giá trị giảm dần**. Nếu query có `ORDER BY` hay `topk`, kiểm tra **Bar chart có giữ thứ tự đó hay không**, vì transformations hoặc orientation có thể thay thứ tự trình bày.

Đối với **quy trình/taxonomy**, giữ thứ tự logic:

| Danh mục | Thứ tự nên giữ |
| --- | --- |
| HTTP status class | 2xx → 3xx → 4xx → 5xx |
| Severity | P0 → P1 → P2 → P3 |
| Môi trường | dev → staging → prod, nếu câu hỏi theo lifecycle |
| Bước checkout | cart → validation → payment → confirmation |

Đối với tên service không có thứ tự logic, sort theo giá trị hoặc theo alphabet tùy câu hỏi. **Đừng để thứ tự ngẫu nhiên của database** quyết định câu chuyện hiển thị.

### 11.2. Nhãn không được gây trùng danh mục

Nếu rút `/api/v1/orders/confirm` và `/api/v2/orders/confirm` thành cùng `orders/confirm`, người dùng không còn phân biệt phiên bản. Có thể:

- Giữ `v1`/`v2` khi đó là chiều điều tra.
- Dùng tên rút gọn nhưng thêm một suffix phân biệt rõ.
- Dùng title/variable thể hiện version nếu tất cả nhóm đều cùng một version.
- Giữ **raw route** trong data frame và data link, tránh mất định danh khi click.

Nếu kết quả có nhiều nhãn giống nhau do biến đổi, biểu đồ có thể xuất hiện nhiều thanh trùng tên hoặc bị gộp không đúng mục đích. Kiểm tra **một nhóm tương ứng một khóa rõ ràng**.

### 11.3. Unit, decimals và baseline

Đặt **Unit** theo giá trị query:

| Query | Giá trị | Unit / nhãn đề xuất |
| --- | --- | --- |
| `count(*)` SQL | Số bản ghi | count/events |
| `rate(http_requests_total[5m])` | requests/second | requests/s |
| `increase(http_requests_total[15m])` | requests tăng trong 15m | requests over 15m |
| `error_requests/total_requests` | Fraction 0–1 | Percent (0.0–1.0) |
| `100 * error_requests/total_requests` | Number 0–100 | Percent (0–100) |
| `histogram_quantile(...)` của histogram seconds | seconds | seconds, có thể hiển thị thành ms |
| `process_resident_memory_bytes` | bytes | bytes (SI hoặc IEC phù hợp) |

Với **giá trị không âm**, bắt đầu trục số từ **0** thường giúp so sánh chiều dài/chiều cao thanh trung thực. Cắt baseline ở 95 khi so các giá trị 96 và 100 có thể phóng đại chênh lệch. Với dữ liệu delta có âm/dương, trục phải bao phủ cả hai phía 0 để thấy hướng khác biệt.

**Unit là cách trình bày theo đơn vị số đã có**; không gắn `ms` cho giá trị tính bằng `seconds` rồi kỳ vọng Grafana tự sửa phép tính. Cẩn trọng ngưỡng (thresholds) sử dụng giá trị **theo số raw sau query/transformation**.

---

## 12. Nhiều numeric fields trên một danh mục: nhóm hay chồng cột?

Giả sử muốn so sánh request 4xx và 5xx của từng service:

| service | requests_4xx | requests_5xx |
| --- | ---: | ---: |
| checkout-api | 160 | 90 |
| payment-api | 130 | 140 |
| catalog-api | 240 | 10 |

Cùng một đơn vị **requests**, có thể chọn:

1. **Grouped bars** (hai thanh cạnh nhau): Hữu ích khi muốn so trực tiếp 4xx với 5xx trên từng service.
2. **Stacked bars** (hai phần chồng): Hữu ích khi muốn xem tổng 4xx+5xx và thành phần đóng góp.

Chọn theo câu hỏi, không chỉ vì stacked chart trông gọn hơn.

**Rủi ro của stacking:**

- Thanh 5xx nhỏ có thể khó nhìn nếu 4xx quá lớn.
- Khi mục tiêu là tìm service có **5xx nhiều nhất**, việc đọc segment 5xx trong stacked bars kém rõ hơn một biểu đồ chỉ 5xx.
- **Stacking không có nghĩa** với hai trường khác đơn vị như latency ms và error count.
- Khi có nhiều numeric fields, legend và color meanings cần nhất quán giữa dashboards.

Trong Grafana Bar chart, các lựa chọn như **Stacking**, **Group width**, **Bar width**, **Show values** có thể hỗ trợ điều chỉnh mật độ. Không nên tăng group width đến mức thanh và nhãn bị chồng. Hãy kiểm tra ở kích thước panel nhỏ nhất dự kiến.

---

## 13. Bar chart, Bar gauge, Table hay Time series?

Các visualization có tên gần nhau nhưng phục vụ mục đích khác nhau.

| Visualization | Điểm mạnh | Khi ưu tiên | Khi tránh |
| --- | --- | --- | --- |
| **Bar chart** | Một category có thể có một hoặc nhiều numeric values; tùy chỉnh ngang/dọc | So sánh giá trị giữa danh mục | Quá nhiều nhóm không thể đọc |
| **Bar gauge** | Hiển thị giá trị rút gọn qua thanh và ngưỡng | Danh sách nhỏ các KPIs/gauges theo field | Cần phân tích cấu trúc category/series phức tạp |
| **Table** | Nhiều cột, sort/filter/links, xem số chính xác | Hàng chục–hàng trăm nhóm, cần metadata | Muốn thấy xếp hạng bằng chiều dài thanh ngay |
| **Time series** | Trục thời gian, xu hướng, tương quan theo mốc | Khi nhóm thay đổi theo thời gian, cần thấy spike | Chỉ muốn ranking tại một mốc, nhãn nhóm dài |
| **Stat** | Một số nổi bật cho một KPI | Trả lời “giá trị đại diện là bao nhiêu?” | Muốn so sánh 15 danh mục với nhau |

**Bar gauge** cũng có thể hỗ trợ hướng ngang/dọc tùy phiên bản, nhưng một **Bar chart có category field** là lựa chọn trực tiếp cho dữ liệu “route | error_requests” khi mục tiêu là so sánh nhóm. Với lượng nhóm lớn và nhiều metadata, **Table + data links** thường hữu ích hơn.

### Kết hợp bar chart với Table

Một dashboard thực tế có thể dùng:

- **Top 10 horizontal Bar chart** để quét nhanh route gây nhiều lỗi.
- **Table** đầy đủ bên dưới, có cột `route`, `errors`, `requests`, `error_ratio`, `owner`.
- **Time series** chi tiết cho route được chọn bằng variable.
- **Loki/Tempo Explore link** để phân tích dòng lỗi và traces.

Đây là cách tránh nhồi toàn bộ thông tin vào một biểu đồ.

---

## 14. Hướng cột, thresholds và sự hiểu sai khi điều tra

Một thanh dài không tự có nghĩa là “xấu”:

- `request_rate` cao có thể là traffic tốt, nhưng cũng có thể vượt capacity.
- `error_count` cao có thể do traffic rất lớn; cần so `error_ratio` và tác động.
- `p95_latency` cao thường đáng chú ý nếu so với SLO.
- `queue_depth` cao có thể nghiêm trọng khi backlog không được xử lý.

**Thresholds** trong panel là một công cụ biểu diễn trực quan. Nó không tự đồng nghĩa với **Grafana Alerting** rule. Nếu chart hiển thị thanh màu đỏ ở 5% error rate, cần biết ngưỡng lấy từ đâu, cửa sổ tính toán nào và có dữ liệu đầy đủ không.

### Trục âm/dương

Nếu so sánh **delta latency sau triển khai**:

| service | delta_latency_ms |
| --- | ---: |
| checkout-api | +120 |
| payment-api | -35 |
| catalog-api | +5 |

Thanh cần phản ánh **cả phía âm và dương** quanh 0. Hard Min=0 có thể che thanh -35, làm người xem không thấy service đã cải thiện. Cả Bar chart ngang và dọc đều có thể biểu diễn giá trị signed khi kiểu dữ liệu/trục phù hợp; kiểm tra cấu hình axes và raw values.

### Nhãn dài không phải nguyên nhân duy nhất để chọn ngang

Ngoài độ dài, hãy xem người xem đang làm gì:

- Nếu cần **đọc thứ hạng**, ngang thường dễ.
- Nếu muốn xem **phân nhóm trạng thái có thứ tự cố định**, dọc có thể rõ.
- Nếu muốn so **hai số trong cùng category**, thử grouped bars và kiểm tra độ rộng.
- Nếu có **20 tên ngắn**, dọc vẫn có thể quá chật; ngang hoặc Table tốt hơn.
- Nếu có **ba tên dài**, ngang vẫn đáng cân nhắc dù số nhóm ít.

---

## 15. Khắc phục sự cố khi biểu đồ không đúng

| Hiện tượng | Nguyên nhân có thể | Hành động kiểm tra |
| --- | --- | --- |
| Bar chart không có thanh | Query không trả numeric field hoặc response rỗng | Mở **Inspect → Data**, xem category/value types |
| Nhãn toàn số hoặc timestamp không mong muốn | Grafana đang chọn nhầm field category | Kiểm tra trường category/X Axis và transformations |
| Có nhiều thanh cho cùng service | Nguồn chưa aggregate theo service hoặc labels chưa gộp đúng | Kiểm tra `GROUP BY`/`sum by` và keys |
| Các tên dài chồng nhau | Chọn Vertical khi nhãn dài và panel hẹp | Đổi **Horizontal**, tăng chiều cao, rút nhãn có kiểm soát |
| Cột ngang quá sít | Quá nhiều nhóm hoặc panel quá thấp | Top N, tăng chiều cao hoặc chuyển Table |
| Top 10 không đúng thứ tự | Data/order/transform đổi, orientation đảo cách hiển thị | Kiểm tra sort thực trên panel và raw table |
| Giá trị tỷ lệ là 0,05% thay vì 5% | Query trả fraction 0,05 nhưng Unit chọn Percent 0–100 | Chọn Percent 0.0–1.0 hoặc nhân 100 trong query |
| Requests/s bị gọi là requests | Dùng `rate` nhưng quên đơn vị | Đặt unit/range đúng hoặc đổi sang `increase` |
| Bar chart lớn nhưng tổng lỗi nhỏ | Phạm vi/filters khác nhau hoặc Top N bỏ sót | Đối chiếu cùng time range, labels, numerator/denominator |
| Query trả nhiều frames, chart vẽ sai | Frames chưa được pivot/join/reduce đúng | Chuẩn hóa về một bảng category + numeric fields |
| Cột biến mất khi đổi environment | Nhóm không tồn tại trong nguồn hoặc query trở về no data | Kiểm tra variables, source/tenant, labels và retention |
| Thứ tự nhóm thay đổi theo refresh | Ranking Top N thay đổi theo dữ liệu mới | Đây có thể là hành vi đúng; dùng absolute time để tái hiện |

### Dùng Explore và Query inspector để xác minh

Khi nghi ngờ chart sai:

1. Chốt **dashboard time range, environment, service, region** và dữ liệu nguồn.
2. Mở **Query inspector** để xem query đã nội suy, request/response, error, time range và row/frame counts.
3. Mở **Inspect → Data** để xem bảng raw **category/value** có đúng tên nhóm và số đo không.
4. So sánh **sắp xếp ở nguồn** với thứ tự hiển thị sau transformations.
5. Tạm chuyển Orientation Vertical ↔ Horizontal; nếu dữ liệu không đổi mà nhãn dễ đọc hơn, vấn đề thuộc **bố cục**.
6. Nếu raw data rỗng, điều tra query, ingestion, labels, time range; đổi hướng cột không tạo thêm mẫu.
7. Kiểm tra cả UI trên laptop và màn hình trực ca nếu dashboard được nhiều nhóm dùng.

**Không coi tooltip là bằng chứng đầy đủ** nếu tên đã bị cắt/nhóm bị lọc. Raw results vẫn là nguồn ưu tiên để xác nhận giá trị.

---

## 16. Tình huống thực hành: dashboard Top lỗi theo endpoint

### Bối cảnh

Đội on-call cần tìm endpoint nào gây nhiều 5xx khi `checkout-api` bị chậm. Ứng dụng có **18 route templates**, trong đó khoảng 10 tên dài hơn 25 ký tự. Dữ liệu metrics có nhãn `route` chuẩn hóa và status code. Dashboard đang sử dụng **Prometheus**, kèm Loki cho logs và Tempo cho traces.

Yêu cầu:

- Bảng xếp hạng **Top 10 routes theo tốc độ lỗi** trong cửa sổ 5 phút.
- Khi click/đi theo link, có thể xem **diễn biến theo thời gian** và tìm log/trace tương ứng.
- Tên route phải được đọc chính xác trên panel rộng khoảng nửa dashboard.

### Phần A — Chuẩn bị query

Trong **Explore/Prometheus**, chạy:

```promql
topk(
  10,
  sum by (route) (
    rate(
      http_requests_total{
        job="checkout-api",status=~"5.."
      }[5m]
    )
  )
)
```

Chọn Instant/Format Table nếu khả năng plugin cho phép, xác nhận có **route label và numeric Value**. Nếu query sử dụng template variable `environment`, bảo đảm selector đã lọc đúng môi trường trong request.

Kiểm tra có bao nhiêu routes không có dữ liệu và vì sao: không phát sinh lỗi, không có traffic, labels khác, ingestion chậm hoặc bị loại khỏi Top N đều là những khả năng khác nhau.

### Phần B — Thử cột dọc

1. Tạo Bar chart với category `route`, value `HTTP 5xx requests/s`.
2. Chọn **Orientation: Vertical**.
3. Chụp/ghi nhận vấn đề đọc tên: đè nhãn, xoay, cắt tiền tố hoặc cột quá sát.
4. Đo **thời gian người khác cần** để nhận ra route đứng đầu và route đứng thứ 3. Không chỉ đánh giá chủ quan “trông đẹp”.

### Phần C — Chuyển cột ngang

1. Đổi **Orientation: Horizontal** mà **không đổi query**.
2. Giữ sorting theo số lỗi giảm dần; xác nhận nhóm đứng đầu có giá trị lớn nhất và vị trí hiển thị dễ quét.
3. Tăng chiều cao panel hoặc giảm Top N nếu thiếu hàng, nhưng ghi rõ N trong title.
4. Đặt Unit = requests/s; bật label/value nếu còn chỗ.
5. Kiểm tra long labels có còn bị cắt không. Nếu rút ngắn, giữ phần phân biệt và cung cấp cách xem tên đầy đủ.
6. So sánh khả năng đọc với cột dọc bằng cùng dữ liệu và cùng thiết bị.

**Kỳ vọng:** Cột ngang giúp đọc route dài tốt hơn và thấy thứ hạng nhanh, nhưng nếu có hàng trăm routes vẫn phải dùng Top N hoặc Table.

### Phần D — Thêm Table và drill-down

1. Tạo **Table** có danh sách đầy đủ routes với tốc độ 5xx, tổng request rate và tỷ lệ lỗi nếu có dữ liệu chính xác.
2. Thêm filter/sort để tìm route đứng dưới Top 10.
3. Chọn route và mở **Time series** về lỗi theo thời gian.
4. Từ khoảng spike, tìm logs Loki và trace Tempo nếu có correlation ID.
5. Ghi kết luận ở mức bằng chứng: “Route X có 5xx/s cao nhất trong cửa sổ”, chưa đủ để nói X là nguyên nhân gốc.

### Phần E — Kiểm tra tình huống biên

- **3 nhóm ngắn:** Vertical có thể rõ hơn? Không đặt mặc định ngang chỉ vì ví dụ Top 10.
- **15 nhóm dài:** Horizontal còn đủ chỗ không? Có cần chuyển Table?
- **Top N biến động:** Khi refresh thứ hạng đổi, có phải ingestion chậm hay đơn giản metric thay đổi?
- **Low traffic:** Route có ratio 100% nhưng chỉ 1 request; nên hiển thị mẫu số như thế nào?
- **Dữ liệu không có:** Không tự diễn giải “không xuất hiện trong Top 10” thành “không lỗi”.

### Tiêu chí hoàn thành

- Nhận diện đúng **category field** và **numeric value**.
- Trình bày được vì sao cột ngang phù hợp với routes dài trong bài.
- Biết khi nào cột dọc hữu ích hơn.
- Bar chart có tên, unit, time window, N và sorting rõ ràng.
- Có **Table** hoặc lối drill-down khi số nhóm quá lớn.
- Không dùng dữ liệu đã bị cắt/đặt nhãn sai để suy luận nguyên nhân sự cố.

---

## 17. Câu hỏi tự kiểm tra và đáp án

### Câu 1 — Chọn hướng

Dashboard có 4 trạng thái `2xx, 3xx, 4xx, 5xx` và cần so sánh count trong 15 phút. Bạn chọn cột ngang hay dọc làm điểm khởi đầu? Vì sao?

### Câu 2 — Nhãn dài

Bạn có 12 routes, mỗi tên dài từ 35–60 ký tự. Cột dọc bị đè nhãn. Hãy nêu ít nhất ba phương án xử lý, và phương án nào thường phù hợp nhất nếu vẫn cần xem xếp hạng bằng thanh.

### Câu 3 — Nhiều nhóm

Bạn phải hiển thị 120 pod cùng node, namespace, owner và error count. Có nên ép vào một horizontal Bar chart 120 thanh không? Nên thiết kế thế nào?

### Câu 4 — Đơn vị PromQL

Truy vấn `topk(10, sum by(route)(rate(http_requests_total[5m])))` trả 3,5 cho một route. Đơn vị là gì? Nếu dùng `increase(...[5m])` thay `rate` thì đổi đơn vị thế nào?

### Câu 5 — Top N và mẫu số

Route A có 10 lỗi trong 10 requests. Route B có 100 lỗi trong 100.000 requests. Route nào đứng đầu theo **số lỗi**, route nào theo **tỷ lệ lỗi**? Vì sao chỉ một biểu đồ Top N lỗi tuyệt đối có thể chưa đủ?

### Câu 6 — Trục giá trị

Một nhóm có `delta_latency_ms = -40`. Người biên soạn đặt hard Min=0. Điều gì xảy ra với thanh âm, và cần kiểm tra gì?

### Câu 7 — Sorting

Biểu đồ có số lỗi cao nhất là 260 nhưng thanh này nằm cuối danh sách. Có phải query sai? Hãy nêu các khả năng ở tầng trình bày.

### Câu 8 — Nhiều trường số

Một bảng có `service`, `error_ratio` (%) và `p95_latency` (ms). Có nên vẽ hai giá trị thành grouped bars trên cùng trục không? Vì sao?

### Câu 9 — Loki và Tempo

Một horizontal Bar chart từ LogQL xếp hạng số dòng `timeout` theo service. Có thể kết luận service đứng đầu là nơi tạo nhiều **request lỗi nhất** và là nguyên nhân gốc không?

### Câu 10 — Đọc dữ liệu

Bar chart trống sau khi đổi sang Horizontal. Query inspector vẫn trả về 10 rows gồm `route` và `Value`. Bạn nên kiểm tra gì trước khi thay data source?

### Đáp án tham khảo

1. **Cột dọc** thường hợp lý: chỉ bốn nhóm, tên rất ngắn và có thứ tự status class quen thuộc. Vẫn cần xem chiều rộng panel thực.
2. **Chuyển cột ngang**, tăng chiều cao, giới hạn Top N hoặc chuyển Table, chuẩn hóa/rút gọn tên không gây trùng, dùng tooltip/data links. Với ranking 12 routes dài, ngang thường là lựa chọn đầu tiên.
3. **Không nên** nhồi 120 thanh. Dùng **Table có sort/filter**, cho phép drill-down theo namespace/node/owner; có thể có thêm horizontal Bar chart **Top 10 hoặc Top 15** để quét nhanh.
4. `rate` trả **requests/s**. `increase` trả **requests tăng trong 5 phút** (ước lượng từ counter samples), không phải requests/s.
5. Theo số lỗi, **B** cao hơn (100 > 10). Theo tỷ lệ, **A** cao hơn (100% so với 0,1%). Cần kết hợp số lỗi, tỷ lệ và lưu lượng để đánh giá ảnh hưởng.
6. Thanh -40 có thể bị cắt khỏi vùng vẽ. Kiểm tra raw value, trục bao gồm cả âm và dương, và định nghĩa delta.
7. Không nhất thiết. Query/transform có thể giữ thứ tự chữ cái, sort theo giá trị tăng dần hoặc orientation khiến thứ tự top/bottom nhìn khác. Kiểm tra **Inspect → Data**, sort và cấu hình category.
8. **Không nên dùng một trục chung** vì % và ms khác đơn vị. Tách hai panels, hoặc dùng cách bố trí có axes/units rõ nếu thực sự cần và được visualization hỗ trợ.
9. **Không.** Count logs là số dòng, có thể nhiều logs trên một request, sampling/ingestion khác nhau. Cần đối chiếu request metrics, traces và dữ liệu deployment/dependency trước khi kết luận.
10. Kiểm tra chọn đúng category/value fields, kiểu numeric, transformations và data frame; hướng cột chỉ đổi bố cục, không thể tự xóa 10 raw rows.

---

## 18. Checklist thiết kế biểu đồ cột danh mục

- [ ] Câu hỏi thực sự là **so sánh danh mục**, không phải diễn biến theo thời gian.
- [ ] Có trường category rõ, ổn định và ít trùng; numeric fields có đơn vị chính xác.
- [ ] **Ít nhóm + nhãn ngắn**: đã thử Vertical ở kích thước thật.
- [ ] **Nhiều nhóm/nhãn dài**: đã thử Horizontal, xem tên có đủ đọc không.
- [ ] Không mặc định một ngưỡng số nhóm áp dụng cho mọi màn hình.
- [ ] Với ranking, đã sắp giảm theo giá trị và kiểm tra thứ tự hiển thị.
- [ ] Với danh mục có thứ tự logic, không sort theo magnitude một cách vô thức.
- [ ] Nếu dùng **Top N**, title thể hiện N và có lối xem các nhóm còn lại.
- [ ] Không mất định danh khi rút tên route/service; không đưa request IDs/PII vào labels.
- [ ] Các cột cùng trục đo **cùng đại lượng/đơn vị** hoặc giải thích rõ.
- [ ] Trục số bắt đầu từ 0 khi phù hợp; dữ liệu signed được thể hiện đầy đủ.
- [ ] Grouped/stacked bars phản ánh đúng mục đích so sánh.
- [ ] Đã xem raw dữ liệu trong Explore/Query inspector và kiểm tra phép tổng hợp.
- [ ] Panel có đủ title, unit, time range, environment/service và định nghĩa đo.
- [ ] Có lối drill-down đến **Time series, Table, Loki, Tempo** khi cần.
- [ ] Đã thử dashboard trên thiết bị, theme và độ rộng thực tế.
- [ ] Kiểm tra lại khi variables làm số nhóm hoặc độ dài tên thay đổi.

## 19. Tổng kết và tài liệu đọc thêm

**Cột dọc** phù hợp khi có **ít danh mục, nhãn ngắn hoặc thứ tự tự nhiên dễ quét từ trái sang phải**. **Cột ngang** thường phù hợp hơn cho **bảng xếp hạng nhiều nhóm hoặc nhãn dài** vì người xem đọc tên trên từng dòng. Khi số nhóm lớn đến mức không thể đọc, giải pháp là **lọc Top N, phân nhóm, Table hoặc drill-down**, không chỉ xoay cột.

Trong Grafana, một biểu đồ cột tốt phải bắt đầu từ **truy vấn và schema dữ liệu đúng**, sau đó mới chọn hướng, sorting, đơn vị, thresholds và cách thể hiện. Kết hợp kết quả ranking với Time series và tín hiệu Loki/Tempo giúp chuyển từ “route nào nhiều lỗi” sang “lỗi diễn ra khi nào và có bằng chứng gì về nguyên nhân”.

Tài liệu tham khảo chính thức (kiểm tra giao diện theo phiên bản đang dùng):

- [Grafana — Bar chart visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/bar-chart/)
- [Grafana — Table visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/table/)
- [Grafana — Bar gauge visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/bar-gauge/)
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
