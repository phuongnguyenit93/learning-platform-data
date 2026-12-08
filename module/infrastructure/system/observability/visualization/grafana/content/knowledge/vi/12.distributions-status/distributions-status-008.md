# Ánh xạ mã số hoặc chuỗi thành trạng thái có ý nghĩa

## Mục tiêu bài học

Một panel Grafana đang hiển thị giá trị **`2`** bên cạnh tên `payment-worker`. Người trực ca không biết `2` nghĩa là **đang xử lý**, **hoàn tất** hay **thất bại**. Một bảng khác hiển thị `ERROR`, `FAILED_PAYMENT` và `timeout` với ba kiểu chữ/màu khác nhau, dù đội vận hành muốn chúng được phân loại nhất quán.

**Value mappings (ánh xạ giá trị)** trong Grafana giúp biến giá trị số hoặc chuỗi thô thành **nhãn trạng thái dễ hiểu**, và trong những visualization hỗ trợ, gán màu phù hợp. Ví dụ, một mã `2` có thể hiện thành **“Hoàn tất”**, `3` thành **“Thất bại”**; một chuỗi `DEGRADED` có thể hiện thành **“Suy giảm”**.

Bài thuộc chương **Phân bố và trạng thái**, trong module Grafana thiết kế dashboard truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng panels, Explore, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Ở đây, trọng tâm là cách **dịch đúng ngữ nghĩa trạng thái** mà không sửa hoặc che khuất dữ liệu gốc.

Sau bài, bạn có thể:

1. Xác định **hợp đồng ngữ nghĩa** cho mã số hoặc chuỗi trước khi tạo mapping.
2. Phân biệt **Value, Range, Regex, Special mappings**, chọn kiểu phù hợp với dữ liệu.
3. Cấu hình nhãn/màu trạng thái trong **Stat, Table, State timeline, Status history** và các panel được hỗ trợ.
4. Giữ rõ sự khác nhau giữa **giá trị `0`, giá trị `1`, null, chuỗi rỗng và không có series**.
5. Phân biệt **value mapping** với **đổi giá trị bằng query/transformation**, **thresholds** và **alert rules**.
6. Thiết kế mapping cho Prometheus metrics, Loki log fields và các trường SQL; kiểm tra bằng **Query inspector** và **Explore**.
7. Tránh các lỗi thường gặp như mapping sai kiểu số/chuỗi, mất định danh, gộp nhiều nguyên nhân vào một trạng thái hoặc tô màu không có cơ sở.

> **Nguyên tắc chính:** Chỉ đổi chữ từ `2` thành “OK” khi có **bằng chứng rằng `2` thật sự là OK** trong schema của nguồn. Value mapping làm dữ liệu **dễ đọc hơn**, nhưng không tự xác minh được ý nghĩa của mã trạng thái.

---

## 1. Từ dữ liệu gốc đến trạng thái người vận hành hiểu được

### 1.1. Ví dụ hợp đồng trạng thái của một worker

Giả sử ứng dụng định nghĩa metric `payment_worker_state_code`:

| Giá trị gốc | Ý nghĩa do ứng dụng quy định | Nhãn hiển thị đề xuất | Màu gợi ý |
| ---: | --- | --- | --- |
| `0` | Đang chờ nhận công việc | Chờ xử lý | Xanh dương/trung tính |
| `1` | Đang thực hiện công việc | Đang xử lý | Xanh dương |
| `2` | Đã xử lý thành công lần cuối | Hoàn tất | Xanh lá |
| `3` | Xử lý thất bại | Thất bại | Đỏ |
| `9` | Không xác định được trạng thái | Không xác định | Xám hoặc cảnh báo |
| `null` | Có field nhưng không có giá trị | Thiếu giá trị | Xám |
| Không có series | Query không trả về đối tượng worker | Không có dữ liệu | Cần xử lý riêng |

Đây chỉ là **schema minh họa**. Một ứng dụng khác hoàn toàn có thể quy định `0=SUCCESS`, `1=FAILURE`. Không có quy ước toàn cầu rằng **0 luôn tốt** hoặc **1 luôn xấu**.

Cấu hình Value mappings chỉ đáng tin khi:

- Trường nguồn được xác định rõ: `state_code`, `status`, `severity` hay `up`.
- Mỗi mã có mô tả chính thức từ ứng dụng/exporter, database schema hoặc tài liệu tích hợp.
- Có phương án cho mã mới, mã không hợp lệ, null và data source không trả kết quả.
- Màu phản ánh **mức độ vận hành** chứ không chỉ sở thích thẩm mỹ.
- Người dùng vẫn có cách xem **raw value** và nguyên nhân phía sau.

### 1.2. Bốn lớp cần giữ riêng

```mermaid
flowchart LR
  A["Nguồn dữ liệu<br/>state_code = 3"] --> B["Query / data frame<br/>Value = 3"]
  B --> C["Value mapping<br/>3 → Thất bại"]
  C --> D["Panel hiển thị<br/>Thất bại, màu đỏ"]
  B -.-> E["Explore / Inspect<br/>giá trị gốc 3"]
  B -.-> F["Alert rule / expression<br/>đánh giá điều kiện riêng"]
```

- **Nguồn:** Quy định mã và ý nghĩa ban đầu.
- **Query/transformation:** Chọn field, có thể tính hoặc thay đổi giá trị.
- **Value mapping:** Chủ yếu định dạng **nhãn và màu hiển thị** cho một giá trị.
- **Visualization:** Chọn cách biểu diễn: số lớn, ô màu, bảng hay dải trạng thái theo thời gian.

**Value mapping không phải là phép chuẩn hóa dữ liệu tại backend.** Việc một panel hiển thị “Thất bại” không có nghĩa Prometheus đã đổi metric `3` thành chuỗi, Loki đã đổi log, hoặc alert evaluator sẽ so sánh với chữ “Thất bại”.

### 1.3. Giá trị thô, trạng thái và mức độ nghiêm trọng khác nhau

| Khái niệm | Ví dụ | Điều cần phân biệt |
| --- | --- | --- |
| **Mã trạng thái** | `3` từ `payment_worker_state_code` | Phụ thuộc contract của ứng dụng |
| **Nhãn trạng thái** | “Thất bại” | Văn bản giúp con người đọc |
| **Mức độ vận hành** | Critical | Một quyết định chính sách, có thể thay đổi theo môi trường |
| **Màu hiển thị** | Đỏ | Dấu hiệu trực quan, không thay thế alert |
| **Điều kiện alert** | Worker thất bại liên tục trên 5 phút | Phép tính/điều kiện được đánh giá độc lập |
| **Nguyên nhân** | Timeout gọi payments database | Cần logs/traces, không suy ra từ mã 3 |

Ngay cả khi cùng nhãn “Thất bại”, hai worker có thể thất bại do **hai nguyên nhân khác nhau**. Nếu mọi mã lỗi đều bị chuyển thành cùng một chữ, cần giữ mã chi tiết ở field hoặc link khác để điều tra.

---

## 2. Bốn kiểu Value mappings thường gặp trong Grafana

Trong các phiên bản Grafana hỗ trợ, có các kiểu ánh xạ chính **Value**, **Range**, **Regex** và **Special**. Giao diện, tên nút và tập điều kiện Special có thể thay đổi theo phiên bản/visualization.

| Kiểu mapping | Cách khớp | Ví dụ | Khi nên dùng |
| --- | --- | --- | --- |
| **Value** | Giá trị cụ thể | `0 → Chờ`, `1 → Đang chạy`, `2 → Xong` | Tập mã rời rạc, enum, boolean |
| **Range** | Giá trị số nằm trong một dải | `200–299 → Thành công` | Nhóm mã số theo khoảng hoặc phân cấp |
| **Regex** | Giá trị **chuỗi** khớp biểu thức chính quy | `^FAILED_.* → Thất bại` | Nhiều chuỗi theo pattern ổn định |
| **Special** | Trường hợp đặc biệt theo UI, ví dụ Null/NaN/boolean | `Null → Thiếu giá trị` | Hiển thị tình huống thiếu/không hợp lệ |

### 2.1. Value: mã rời rạc

Ví dụ cấu hình:

| Raw value | Display text | Color |
| --- | --- | --- |
| `0` | Chờ | Xám |
| `1` | Đang chạy | Xanh dương |
| `2` | Thành công | Xanh lá |
| `3` | Thất bại | Đỏ |

Ưu điểm là **rõ ràng và ít mơ hồ**. Với một tập enum nhỏ, Value mapping thường dễ bảo trì hơn Regex hoặc các range lớn.

**Cẩn thận kiểu field:** Field số `2` và field chuỗi `"2"` không nên được mặc định xem là giống nhau trong mọi plugin và phép biến đổi. Nếu mapping không áp dụng, xem **field type** trong Inspector, kiểm tra quá trình parse hoặc Convert field type.

### 2.2. Range: nhóm số theo dải

Ví dụ với **HTTP status code dạng số**:

| Raw code | Nhóm muốn hiển thị |
| ---: | --- |
| `200` | 2xx — Thành công |
| `204` | 2xx — Thành công |
| `302` | 3xx — Chuyển hướng |
| `404` | 4xx — Lỗi phía client |
| `503` | 5xx — Lỗi phía server |

Có thể dùng Range mapping tương ứng **200–299**, **300–399**, **400–499**, **500–599**.

**Lưu ý về biên:** Khi cấu hình range, kiểm tra cách UI và phiên bản xử lý điều kiện ở đầu/cuối khoảng. Tránh tạo hai dải chồng nhau có ý nghĩa khác; thử chính xác các mốc `299`, `300`, `399`, `400` trước khi công bố.

Đặc biệt, mã HTTP không phải mọi số đều hợp lệ. Giá trị `700` hoặc âm nên được **nhận diện là bất thường/không xác định**, thay vì gộp tùy tiện vào “5xx”.

### 2.3. Regex: gom các trạng thái chuỗi theo mẫu

Giả định một hệ thống ghi:

```text
QUEUED
RUNNING
FAILED_TIMEOUT
FAILED_AUTH
FAILED_RATE_LIMIT
SUCCEEDED
```

Có thể tạo các Value mappings riêng cho `QUEUED`, `RUNNING`, `SUCCEEDED`, đồng thời dùng Regex cho chuỗi dạng `FAILED_*`:

```regex
^FAILED_.*
```

Regex mapping đặt display text là **“Thất bại”**, màu đỏ. Đây là cú pháp regex minh họa; khả năng dùng flags/captures trong trường mapping phụ thuộc phiên bản Grafana và kiểu field.

**Vì sao cần chặt chẽ?**

- Pattern quá rộng như `FAIL` có thể khớp những chuỗi không mong muốn hoặc bỏ sót `Failed` do khác chữ hoa/thường.
- `^FAILED_.*` bắt đầu từ đầu chuỗi nên ít bắt nhầm hơn `FAILED` không ràng buộc.
- Một trạng thái mới như `FAILED_RECOVERED` có thể bị gom thành “Thất bại” dù có nghĩa “đã khắc phục” nếu hợp đồng đặt tên kém.
- Regex trên **numeric field** thường không phải công cụ thích hợp; nên chọn Value/Range hoặc đổi field thành chuỗi một cách có chủ đích.

Nếu schema trạng thái ổn định và có ít mã, **Value mappings tường minh** an toàn hơn regex khái quát.

### 2.4. Special: Null, NaN và các giá trị đặc biệt

Một số field có thể chứa **null**, **NaN**, **boolean** hoặc chuỗi rỗng; các phiên bản Grafana cung cấp các lựa chọn Special phù hợp tùy chức năng.

Ví dụ:

| Trường hợp | Nhãn gợi ý | Điều không được suy diễn |
| --- | --- | --- |
| Numeric field có `null` | Thiếu giá trị | Không có nghĩa worker thành công |
| Numeric result có `NaN` | Giá trị không hợp lệ | Không có nghĩa kết quả bằng 0 |
| Boolean `true` | Bật | Chỉ đúng nếu field thật sự định nghĩa true là bật |
| Boolean `false` | Tắt | Không mặc nhiên là failure |
| Chuỗi rỗng `""` | Chưa khai báo | Không giống `null` trong mọi pipeline |

**Quan trọng:** Một mapping `Null → “Không có dữ liệu”` chỉ áp dụng khi **field/record tồn tại và có giá trị null** trong ngữ cảnh visualization hỗ trợ. Nếu truy vấn không trả **bất kỳ series hay frame nào**, panel có thể hiển thị trạng thái **No data** của riêng nó. Không có gì bảo đảm Special mapping sẽ tự tạo một hàng hoặc một timeline cho đối tượng không tồn tại.

---

## 3. Thiết kế “hợp đồng trạng thái” trước khi thao tác UI

Một mapping bền vững phải trả lời được các câu hỏi:

1. **Ai tạo mã?** Ứng dụng, exporter, database, collector hay một phép tính query?
2. **Mã gắn với đối tượng nào?** Service, pod, payment job, connection, HTTP request hay một deploy?
3. **Trạng thái có loại trừ lẫn nhau không?** Một worker tại một thời điểm có thể chỉ có một state, nhưng một service có thể đồng thời “degraded” và “deploying”.
4. **Trạng thái có tính thời gian không?** `RUNNING` ở 10:00 có thể khác `SUCCEEDED` ở 10:03; một lần query Instant chỉ thấy thời điểm được đánh giá.
5. **Có dữ liệu không?** `UNKNOWN` là một mã do ứng dụng ghi; `No data` là việc nguồn không trả dữ liệu; đây là hai điều khác nhau.
6. **Màu có mang hàm ý hành động không?** “Đang chạy” là bình thường với worker nhưng có thể bất thường nếu job đáng lẽ đã kết thúc.
7. **Có phiên bản schema không?** Mã `2` trong exporter v1 có thể không tương đương v2.

### Mẫu tài liệu trạng thái

| Field | Type | Raw | Display | Ý nghĩa | Mức ưu tiên |
| --- | --- | --- | --- | --- | --- |
| `worker_state_code` | number | 0 | Chờ | Hàng đợi chưa nhận job | Trung tính |
| `worker_state_code` | number | 1 | Đang xử lý | Đã nhận job | Thông tin |
| `worker_state_code` | number | 2 | Hoàn tất | Công việc trước đã thành công | Tích cực |
| `worker_state_code` | number | 3 | Thất bại | Job trước gặp lỗi | Cảnh báo |
| `worker_state_code` | number | 9 | Không xác định | Ứng dụng không phân loại được | Cần kiểm tra |

Mã trạng thái chỉ đủ hiểu khi đi với **field name**, đối tượng, timestamp và nguồn dữ liệu. Một dashboard có cùng mã `1` từ hai fields độc lập **không nên dùng chung mapping nếu định nghĩa khác nhau**.

### Một sơ đồ trạng thái để phát hiện mapping vô lý

```mermaid
stateDiagram-v2
  [*] --> Cho
  Cho --> DangXuLy: Nhận job
  DangXuLy --> HoanTat: Thành công
  DangXuLy --> ThatBai: Có lỗi
  ThatBai --> Cho: Retry
  HoanTat --> Cho: Job tiếp theo
  Cho --> KhongXacDinh: Mất khả năng xác định
  DangXuLy --> KhongXacDinh: Lỗi telemetry
```

Sơ đồ chỉ minh họa logic. Khi điều tra thực tế, cần biết các transitions hợp lệ. Ví dụ hiển thị `Hoàn tất → Đang xử lý` có thể bình thường với worker liên tục nhận job, nhưng bất thường với một **job ID duy nhất** đã kết thúc. Mapping không tự kiểm tra tính hợp lệ của transition.

---

## 4. Cấu hình Value mappings trên một panel Grafana

Tùy phiên bản, người học thường đi từ **Edit panel** đến vùng cấu hình **Field → Value mappings** (hoặc phần cấu hình giá trị tương ứng). Đừng nhầm với **Thresholds** hoặc **Standard options → Unit**.

### Các bước với một field số

Giả sử Grafana đã nhận field số `state_code`:

1. Mở dashboard và **Edit** panel cần cấu hình.
2. Xác nhận **data source và query** thực sự trả field `state_code` dưới dạng number.
3. Chọn visualization **Stat** hoặc **Table**, tùy muốn xem một trạng thái hay danh sách nhiều đối tượng.
4. Trong phần **Value mappings**, chọn **Add value mapping**.
5. Chọn kiểu **Value**, nhập mã raw, display text và màu nếu visualization hỗ trợ.
6. Tạo mapping cho từng mã: `0`, `1`, `2`, `3`, `9`.
7. Nếu muốn thể hiện null, tạo **Special** mapping đúng điều kiện UI đang hỗ trợ; không mặc định mã không tồn tại là null.
8. Đặt **Unit**, **Decimals**, **Value options/Calculation** và **Color mode** cho phù hợp với loại panel.
9. Kiểm tra preview khi thay đổi dữ liệu và lưu panel.
10. Quay lại dashboard ở time range thật, mở **Inspect → Data / Query inspector** để so giá trị raw với nhãn được hiển thị.

### Quy trình kiểm tra trước/sau mapping

| Kiểm tra | Trước mapping | Sau mapping |
| --- | --- | --- |
| Raw field trong inspector | `state_code=3` | Vẫn có thể thấy `state_code=3` |
| Stat display | `3` | “Thất bại” |
| Màu hiển thị | Theo cấu hình mặc định | Đỏ nếu mapping/color mode được panel áp dụng |
| Giá trị trong Prometheus/SQL | `3` | **Không đổi** |
| Điều kiện alert đang so raw value | So `3` | Vẫn phải so số/biểu thức đúng tại evaluator |
| Nội dung log/trace gốc | Không đổi | Không đổi |

Các tùy chọn như **Text mode**, **Color mode**, **cell display mode** hoặc kiểu bảng có thể quyết định mapping xuất hiện thành chữ, màu text hay màu nền. Không phải mọi visualization đều thể hiện màu mapping giống nhau.

### Khi có nhiều fields trên cùng panel

Ví dụ một Table gồm:

- `service`: text.
- `state_code`: number.
- `cpu_cores`: number.
- `latency_ms`: number.

Mapping `0 → Chờ` chỉ nên gắn vào **`state_code`**. Nếu áp mapping `0` chung cho toàn panel, các field numeric khác khi bằng 0 cũng có thể bị đổi thành “Chờ”, làm bảng sai nghĩa.

Giải pháp là **Field overrides**:

1. Chọn field theo tên hoặc matcher thích hợp, ví dụ `Fields with name = state_code`.
2. Trong override, cấu hình **Value mappings** chỉ cho field đó.
3. Xác minh tên field không bị thay đổi bởi alias/transformations; nếu đổi, override có thể không còn khớp.
4. Đặt Unit/Decimals/Cell type riêng cho `cpu_cores` và `latency_ms`.
5. Kiểm tra cả các rows bằng 0, vì đó là lỗi mapping áp sai dễ phát hiện nhất.

---

## 5. Ví dụ Prometheus: `up` thành trạng thái scrape có nghĩa

### 5.1. Bản chất của metric `up`

Prometheus tạo metric `up` cho targets trong cơ chế scrape:

- `up = 1` thường nghĩa là **lần scrape thành công**.
- `up = 0` thường nghĩa là **lần scrape thất bại**.
- **Không có `up` series** cho một target có thể xảy ra nếu target không còn được discovery, metric không có trong range/lookback, query sai label hoặc backend không còn dữ liệu.

Vì vậy, đặt nhãn **“Ứng dụng khỏe mạnh”** cho `up=1` là quá mạnh. Nó chỉ chứng minh **Prometheus scrape thành công**, không chứng minh HTTP request xử lý tốt, không có 5xx hoặc dependency ổn định.

Truy vấn minh họa:

```promql
up{job="checkout-api"}
```

Nếu kết quả gồm các instances:

| instance | Raw up | Nhãn nên hiển thị |
| --- | ---: | --- |
| `10.0.1.10:9090` | 1 | Scrape OK |
| `10.0.1.11:9090` | 0 | Scrape thất bại |
| `10.0.1.12:9090` | *(không có series)* | Không có dữ liệu trong tập kết quả |

### 5.2. Tạo Stat/Table

- Với **một instance**: Stat panel có thể hiển thị **Scrape OK** hoặc **Scrape thất bại**, nếu Reduction chọn điểm thích hợp.
- Với **nhiều instances**: dùng **Table**, một trường định danh instance và field numeric up, hoặc nhiều Stat cards được kiểm soát.
- Mapping kiểu Value: `1 → “Scrape OK”` (xanh lá), `0 → “Scrape thất bại”` (đỏ).
- Dùng **Last** hoặc **Last (not null)** có kiểm tra thời điểm mẫu; giá trị cũ không đồng nghĩa trạng thái mới nhất còn hợp lệ.
- Không trộn **missing series** với `up=0`: một target đã biến mất khỏi service discovery có thể không xuất hiện trong bảng, chứ không tự thành hàng “Scrape thất bại”.

### 5.3. Khi cần phân biệt mất metric với scrape thất bại

Một quy trình điều tra:

1. Mở **Explore** hoặc **Query inspector**, xem raw series và label `instance`.
2. Kiểm tra `up` có giá trị `0` hay query không trả series.
3. Xem target health, scrape interval, config service discovery và data source.
4. Nếu cần phát hiện **target hoàn toàn biến mất**, thiết kế query/alert theo tập target được mong đợi, ví dụ dùng telemetry inventory hoặc toán tử absent trong PromQL trong bối cảnh phù hợp.
5. Không sử dụng biểu thức mặc định ép **mọi No data thành 0** nếu chưa hiểu ý nghĩa, vì nó có thể che sự cố mất telemetry.

PromQL có `absent()` và `absent_over_time()` để phục vụ một số kiểu kiểm tra thiếu series. Nhưng chúng không tự dựng lại danh sách mọi targets lẽ ra phải tồn tại nếu không có nguồn inventory đáng tin; thiết kế alert cần gắn đúng phạm vi labels và danh sách mong đợi.

---

## 6. Ví dụ metric trạng thái tùy biến: từ mã số đến lịch sử

Giả sử ứng dụng xuất gauge:

```text
payment_worker_state_code{worker="worker-01",env="prod"} 1
payment_worker_state_code{worker="worker-02",env="prod"} 3
payment_worker_state_code{worker="worker-03",env="prod"} 2
```

Giả định mã có ý nghĩa trong bảng ở mục 1. Trong Grafana:

- **Stat**: Có thể thấy trạng thái mới nhất của một worker.
- **Table**: Hiển thị nhiều workers theo hàng, kèm trạng thái và các cột liên quan.
- **State timeline**: Xem worker chuyển giữa các trạng thái theo thời gian.
- **Status history**: Xem các quan sát trạng thái rời rạc theo từng thời điểm.

### Query trạng thái cho từng worker

```promql
payment_worker_state_code{env="prod"}
```

Để vẽ timeline, chọn **Range query** để có các mẫu theo thời gian và giữ **worker identity** từ labels. Với bảng trạng thái hiện tại, chế độ **Instant** có thể phù hợp hơn, tùy visualization.

### Vì sao không được lấy trung bình mã enum?

Giả sử worker có chuỗi trạng thái `0, 1, 2, 3`. Trung bình bằng **1,5**. Nhưng `1,5` **không phải** một trạng thái hợp lệ. Nếu Grafana chọn Calculation **Mean** trên chuỗi, Stat có thể hiện `1.5` và không khớp bất kỳ Value mapping nào.

Với mã enum rời rạc:

- **Last/Last (not null)** phù hợp nếu mục tiêu là trạng thái gần nhất và dữ liệu mới.
- **Max** thường **không có ý nghĩa vận hành** vì mã số lớn hơn không nhất thiết nặng hơn.
- **Mean/Sum** của mã enum thường sai nghĩa.
- Muốn số worker đang thất bại, hãy tính **count theo trạng thái**, thay vì cộng các mã.

Ví dụ số workers có trạng thái thất bại, giả sử có một series cho mỗi worker:

```promql
sum(
  payment_worker_state_code{env="prod"} == bool 3
)
```

Kết quả là **số workers** có code 3 trong các series hiện diện, không phải một mã trạng thái để mapping. Nếu một worker biến mất khỏi dữ liệu, biểu thức không mặc nhiên tính worker đó là healthy. Đặt Unit và cách kiểm tra inventory phù hợp.

### Nhãn trạng thái và label định danh khác nhau

Nếu query trả nhiều workers, một mapping `3 → Thất bại` có thể làm **giá trị** dễ đọc, nhưng phải giữ được **worker ID/instance**. Không thay tên worker bằng “Thất bại”, vì người trực ca sẽ không biết đối tượng nào cần xử lý.

---

## 7. HTTP status: mã số, chuỗi và label của metric

HTTP status là ví dụ dễ gặp vì cùng một khái niệm xuất hiện trong nhiều kiểu dữ liệu.

| Nguồn | Dạng lưu trữ | Cách tiếp cận |
| --- | --- | --- |
| SQL row | `status_code = 503` dưới dạng number | Value/Range mapping trên field số |
| JSON log | `"status": "503"` là string | Parse thành number hoặc Regex/Value mapping chuỗi |
| Prometheus counter | `http_requests_total{status="503"}` với sample là tổng counter | **Status nằm trong label**, sample không phải status code |
| Trace span attribute | Thuộc tính status/error theo schema tracing | Kiểm tra field type/attribute khi trích xuất vào bảng |

### 7.1. Đừng áp Range 500–599 lên counter Prometheus

Giả sử Prometheus trả:

```text
http_requests_total{job="checkout-api",status="503"} 8200
```

Ở đây:

- `status="503"` là **label dạng chuỗi**.
- `8200` là **giá trị counter**, nghĩa là số requests tích lũy.
- Range mapping `500–599` lên **field numeric của counter** không phân loại HTTP 5xx. Nó có thể tô nhầm khi counter tình cờ đi qua giá trị 500.

Muốn thống kê HTTP 5xx, dùng query lọc label:

```promql
sum(
  rate(
    http_requests_total{
      job="checkout-api",
      status=~"5.."
    }[5m]
  )
)
```

Kết quả là **requests/s của mã 5xx**, không phải mã 503. Panel có thể đặt tên `HTTP 5xx request rate`; không nên map kết quả số này thành “Server error” chỉ vì nó thuộc một tập lỗi.

### 7.2. SQL status code dạng số

Một bảng SQL có các dòng:

| time | request_id | status_code |
| --- | --- | ---: |
| 10:00:01 | req-a | 200 |
| 10:00:05 | req-b | 404 |
| 10:00:08 | req-c | 503 |

Có thể dùng Range mappings cho field `status_code`:

- `200–299` → **2xx · Thành công**
- `300–399` → **3xx · Chuyển hướng**
- `400–499` → **4xx · Lỗi client**
- `500–599` → **5xx · Lỗi server**

Trong **Table**, ngoài cột nhóm trạng thái, nên giữ **status_code raw** ở một field khác hoặc có cách xem giá trị gốc. Vì `401` và `404` đều là 4xx nhưng có hướng xử lý khác nhau; `500` và `503` cũng khác.

### 7.3. Khi có chuỗi `"503"`

Nếu field JSON log có kiểu string:

- Có thể dùng Value mapping chuỗi chính xác `"503"`.
- Có thể dùng Regex có neo, ví dụ `^5[0-9][0-9]$`, để nhóm các chuỗi 500–599.
- Hoặc dùng transformation/query parse thành số, rồi dùng Range mapping số.

Chọn cách nào phụ thuộc **schema và mục tiêu tái sử dụng**. Nếu cần tính toán số học/đếm theo HTTP classes, chuẩn hóa kiểu và nhóm trạng thái **trước hoặc trong query** thường dễ kiểm tra hơn là chỉ ánh xạ chữ ở UI.

---

## 8. Logs Loki: từ chuỗi kỹ thuật đến trạng thái dễ đọc

Giả sử ứng dụng gửi log JSON:

```json
{
  "time": "2026-12-08T10:03:20+07:00",
  "service": "checkout-api",
  "payment_state": "FAILED_TIMEOUT",
  "severity": "ERROR",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Loki/LogQL có thể parse JSON:

```logql
{service="checkout-api"} | json
```

Tùy đường ingest và chế độ hiển thị, kết quả có thể chứa nội dung log, các fields đã trích xuất hoặc labels. Để dùng **Value mapping trên field `payment_state`**, phải bảo đảm panel thực sự có **một field string riêng** trong data frame hoặc Table; không phải cứ viết `| json` thì mọi visualization sẽ tự chuyển các keys thành cột theo mong muốn.

Một quy trình thực hành:

1. Mở **Explore → Loki**, chạy query trong time range có dữ liệu.
2. Kiểm tra raw log và các trường sau JSON parsing, đặc biệt `payment_state` có tồn tại không.
3. Nếu cần đưa ra **Table**, dùng query format và **Extract fields**/transformations phù hợp với cấu trúc dữ liệu và phiên bản.
4. Kiểm tra kiểu field: string hay number.
5. Tạo **Value mappings** cho `QUEUED`, `RUNNING`, `SUCCEEDED`; thêm Regex cho các chuỗi bắt đầu bằng `FAILED_` nếu schema cho phép.
6. Dùng **Field overrides** để mapping chỉ áp dụng lên `payment_state`, không áp lên `severity` hay `trace_id`.
7. Giữ `trace_id` nguyên vẹn và tạo data link sang Tempo khi hệ thống có correlation/tracing.
8. Kiểm tra trường hợp khác chữ hoa/thường, có khoảng trắng, giá trị không biết và dữ liệu đến muộn.

### Không biến mapping thành việc xóa thông tin điều tra

Nếu cả `FAILED_TIMEOUT` và `FAILED_AUTH` được hiển thị thành “Thất bại”, người trực ca thấy trạng thái tổng quát, nhưng cần vẫn có cách biết **timeout** hay **authentication error**.

Hai cách tốt:

- Một cột **Trạng thái hiển thị** có mapping và một cột **Mã gốc** để drill-down.
- Một panel tổng hợp theo nhóm lỗi, link sang **Table logs** giữ mã chi tiết và trace ID.

**Value mapping không đếm phân bố các nguyên nhân.** Nếu muốn “số dòng `FAILED_TIMEOUT` theo service”, phải dùng phép đếm trong LogQL/SQL hoặc transformations phù hợp, không phải chỉ gắn nhãn “Thất bại” lên từng dòng.

---

## 9. SQL: khi nào dùng Value mappings, khi nào dùng CASE?

### 9.1. Giữ code raw và map ở panel

Giả sử bảng PostgreSQL `payment_job_events` có:

- `occurred_at`: timestamp sự kiện.
- `job_id`: định danh job.
- `state_code`: enum số 0/1/2/3/9.

Query:

```sql
SELECT
  $__time(occurred_at),
  job_id,
  state_code
FROM payment_job_events
WHERE $__timeFilter(occurred_at)
ORDER BY occurred_at, job_id;
```

Với Table, kết quả có các fields `Time`, `job_id` và `state_code`. Áp mapping riêng cho `state_code`. Cách này tốt khi **muốn giữ code gốc** và việc hiển thị chỉ phục vụ một dashboard.

Với State timeline/Status history, cần kiểm tra data frame có **đúng các series/fields theo từng job**; có thể phải chuyển đổi dữ liệu từ bảng “Time, job_id, state_code” sang cấu trúc chuỗi phù hợp. Chỉ đổi mapping không tự pivot dữ liệu hoặc sinh time series cho từng job.

### 9.2. Chuẩn hóa bằng SQL CASE

Nếu nhiều dashboard và công cụ khác nhau cùng cần nhãn trạng thái, có thể tạo thêm field text ở query:

```sql
SELECT
  $__time(occurred_at),
  job_id,
  state_code,
  CASE state_code
    WHEN 0 THEN 'QUEUED'
    WHEN 1 THEN 'RUNNING'
    WHEN 2 THEN 'SUCCEEDED'
    WHEN 3 THEN 'FAILED'
    WHEN 9 THEN 'UNKNOWN'
    ELSE 'UNRECOGNIZED'
  END AS state_name
FROM payment_job_events
WHERE $__timeFilter(occurred_at)
ORDER BY occurred_at, job_id;
```

Ưu điểm:

- Query trả **cả raw code và normalized name**, giúp đối chiếu.
- Nhiều panel dùng cùng ngữ nghĩa nếu query/view được quản lý tập trung.
- Có thể lọc/group theo `state_name` ở lớp SQL hoặc downstream theo đúng yêu cầu.

Nhược điểm:

- Logic mapping nằm ở query; nếu nhiều query copy/paste khác nhau, dễ không đồng nhất.
- Thay đổi schema cần cập nhật CASE/view; nên quản lý bằng version control.
- Label `UNKNOWN` cần phân biệt rõ với **NULL/missing row**.

### So sánh quyết định

| Tiêu chí | Grafana Value mapping | SQL CASE / nguồn chuẩn hóa |
| --- | --- | --- |
| Mục đích chính | Chữ và màu trong panel | Tạo field/ngữ nghĩa dữ liệu mới |
| Có đổi raw value ở backend? | Không | Query trả field mới; bản ghi gốc vẫn có thể giữ nguyên |
| Có thể dùng trực tiếp trong WHERE/GROUP BY của SQL? | Không | Có, theo query/view phù hợp |
| Có áp dụng khi export data? | Tùy dạng export và formatted/raw | Field query đã trả có sẵn |
| Phạm vi quản lý | Dashboard/panel hoặc override | Query/view/schema chung |
| Rủi ro | Áp nhầm field hoặc chỉ đẹp ở một panel | Phân tán logic nếu copy CASE nhiều nơi |

**Chọn một nguồn sự thật ngữ nghĩa**. Mã trạng thái cần được định nghĩa ở nơi đáng tin (ứng dụng/schema), rồi trình bày nhất quán tại query hoặc Grafana.

---

## 10. State timeline và Status history: dùng mapping để đọc tiến trình

Một tập trạng thái có timestamp có thể được biểu diễn theo hai góc nhìn.

### 10.1. State timeline

**State timeline** thích hợp khi muốn thấy **một trạng thái duy trì trong khoảng thời gian**. Ví dụ worker chuyển:

```text
worker-01
10:00 ├── CHỜ ──┤ 10:02 ├── ĐANG XỬ LÝ ──┤ 10:05 ├── HOÀN TẤT ──┤
worker-02
10:00 ├── CHỜ ──┤ 10:01 ├── ĐANG XỬ LÝ ────────┤ 10:06 ├── THẤT BẠI ──┤
```

Có thể dùng Value mappings cho mã 0/1/2/3 để dải có chữ và màu dễ đọc.

**Nhưng cần đặc biệt thận trọng:** Khi backend chỉ cung cấp các mẫu rời rạc, việc một màu được kéo dài từ 10:02 đến 10:05 thường thể hiện **cách visualization suy ra trạng thái giữa hai timestamps**, không nhất thiết chứng minh trạng thái đó liên tục được đo từng mili giây.

Đối với sự kiện có **start/end rõ ràng**, ưu tiên dữ liệu biểu diễn khoảng thời gian thật; nếu chỉ có samples, ghi rõ cadence, trạng thái chưa biết và các khoảng mất dữ liệu.

### 10.2. Status history

**Status history** dùng để xem **các mẫu trạng thái rời rạc** theo những lần quan sát/đánh giá, thường thích hợp khi mỗi khoảng hoặc mỗi mẫu cần được đọc riêng.

Cùng query và mapping có thể có cách biểu diễn khác:

- State timeline nhấn mạnh **thời lượng của trạng thái**.
- Status history nhấn mạnh **lịch sử các mẫu/trạng thái theo các khoảng quan sát**.

Tùy phiên bản Grafana, các tùy chọn liên quan có thể gồm hiển thị giá trị, row height, merge equal values hoặc cách nối gaps. Không mặc định một setting hiển thị khoảng trống như một khoảng trạng thái thật.

### 10.3. Khi State timeline không phải lựa chọn tốt

Không nên tạo timeline từ field không thực sự là state:

- `http_requests_total` là **counter tăng dần**, không phải enum trạng thái.
- `p95_latency_seconds` là **đại lượng liên tục**; muốn chia vùng bình thường/cảnh báo phải định nghĩa thresholds/query mới.
- Một log “payment failed” là **một event**, không nhất thiết là trạng thái duy trì của job.
- Đơn vị `0/1` của metric có thể là **độ thành công của scrape**, không phải “ứng dụng healthy/unhealthy” toàn diện.

Nếu cần trạng thái suy diễn từ metric liên tục, hãy viết rõ **công thức phân loại**, kiểm tra biên và noise trước, rồi mới map các mã thành chữ.

---

## 11. Biến một số liên tục thành mức trạng thái: mapping khác thresholds

Giả sử error ratio được tính từ HTTP requests với Prometheus:

```promql
sum(rate(http_requests_total{
  service="checkout-api",
  status=~"5.."
}[5m]))
/
clamp_min(
  sum(rate(http_requests_total{
    service="checkout-api"
  }[5m])),
  1e-9
)
```

Kết quả là **fraction**, ví dụ `0.032` tương đương **3,2%**. Đội vận hành định nghĩa tạm:

- Dưới **2%**: Bình thường.
- Từ **2%** đến dưới **5%**: Cần theo dõi.
- Từ **5%** trở lên: Nghiêm trọng.

Đây là **chính sách minh họa**, không phải chuẩn SLO chung.

### 11.1. Range mapping trên ratio

Nếu giữ raw ratio `0–1`, các dải phải được đặt ở thang **0.02** và **0.05**, không phải 2 và 5.

| Raw ratio | Nhãn mong muốn | Color |
| ---: | --- | --- |
| `0.01` | Bình thường | Xanh lá |
| `0.032` | Cần theo dõi | Vàng/cam |
| `0.09` | Nghiêm trọng | Đỏ |

Cẩn thận các ranh giới chính xác ở `0.02` và `0.05`. Nếu phạm vi Range mapping trong UI gây nhập nhằng về dấu bằng, sử dụng logic phân loại rõ bằng query/transformation, hoặc thử đầy đủ các điểm biên trước khi dùng trong production.

### 11.2. Thresholds có vai trò khác

**Thresholds** đánh dấu ranh giới để tô màu hoặc hiển thị mức giá trị. **Value mappings** cho phép hiển thị tên trạng thái thay cho giá trị tương ứng.

| Nhu cầu | Công cụ thường phù hợp |
| --- | --- |
| Giữ số `3.2%` nhưng tô màu theo 2%/5% | Thresholds + Unit |
| Hiển thị chữ “Cần theo dõi” thay vì `0.032` | Range mapping phù hợp |
| Vẽ thời gian hệ thống chuyển Normal/Warning/Critical | Query phân loại ra state code rồi State timeline |
| Gửi cảnh báo khi tỷ lệ lỗi duy trì trên ngưỡng | Alert rule có biểu thức, cửa sổ, thời gian pending và No Data policy |
| Tính tỷ lệ lỗi gộp theo 30 phút | Query metric logic thích hợp, không chỉ mapping UI |

Màu từ mapping và thresholds có thể cùng tham gia vào cách visualization tô màu, tùy cấu hình field/color mode. **Không đoán một quy tắc ưu tiên cứng cho mọi panel**; hãy kiểm tra màu thực tế sau khi thiết lập, nhất là khi dùng overrides.

### 11.3. Phân loại trong PromQL khi cần state code thật

Giả định metric recording rule `checkout_error_ratio5m` đã được tính đúng cho từng service và giữ nguyên series khi có data. Có thể tạo mã nhị phân cảnh báo:

```promql
checkout_error_ratio5m{service="checkout-api"} > bool 0.05
```

Trong PromQL, so sánh với `bool` tạo giá trị **1 khi điều kiện đúng**, **0 khi điều kiện sai**, cho các series có mặt và hợp lệ trong phép tính; series không tồn tại **không tự xuất hiện như mã 0**.

Có thể map:

- `0 → Trong ngưỡng`.
- `1 → Vượt 5%`.

Điều này là **phân loại được tính bằng query**, khác với value mapping hiển thị. Nhưng alerting thực sự còn cần độ dài vi phạm, độ tin cậy mẫu số, tính ổn định và No Data handling; một panel màu đỏ không thay được alert rule.

---

## 12. Phân bố trạng thái: mapping không tự đếm số đối tượng

Chương **Phân bố và trạng thái** thường cần trả lời cả hai câu hỏi:

- “Worker A hiện đang ở **trạng thái gì**?”
- “Trong 50 workers, có **bao nhiêu** worker đang thất bại/chờ/chạy?”

Value mapping trả lời tốt câu thứ nhất; câu thứ hai cần một **phép tổng hợp dữ liệu**.

Ví dụ giả định mỗi worker có gauge `payment_worker_state_code`, và code 3 là thất bại:

```promql
sum(
  payment_worker_state_code{env="prod"} == bool 3
)
```

Kết quả là **số workers thất bại trong tập series đang hiện diện**. Đặt Unit = count; không map `3 → Thất bại` lên giá trị này, vì giá trị `3` lúc này có thể nghĩa là **ba workers** chứ không còn là **mã 3**.

### Bảng phân bố minh họa

| Trạng thái | Số workers |
| --- | ---: |
| Chờ | 7 |
| Đang xử lý | 24 |
| Hoàn tất | 16 |
| Thất bại | 3 |
| Tổng | 50 |

Nếu muốn vẽ **Pie chart** hoặc **Bar chart**, bảng trên cần được hình thành bằng query/aggregation với số workers cho từng state. Ánh xạ mã số giúp đặt nhãn có ý nghĩa, nhưng không thay phép đếm.

**Một bẫy khác:** Nếu chỉ còn 45 series do mất telemetry của 5 workers, phép đếm theo các state có mặt sẽ có tổng **45**, không phải 50. Dashboard nên hiển thị inventory/expected workers hoặc tín hiệu freshness nếu cần phát hiện đối tượng bị mất khỏi giám sát.

### Giá trị Unknown phải có nghĩa rõ

Có hai câu chuyện khác nhau:

- **Ứng dụng phát mã 9 = Unknown:** Đây là một quan sát hợp lệ cho thấy ứng dụng không phân loại được trạng thái.
- **Không có một hàng/mẫu nào:** Chưa có quan sát về đối tượng, có thể do truy vấn, ingestion, permission, sampling, retention hoặc đối tượng không tồn tại.

Nếu gộp cả hai vào một ô “Unknown” mà không có phân biệt, người trực ca không biết nên điều tra logic ứng dụng hay pipeline quan sát.

---

## 13. Thiết kế ngữ nghĩa, màu sắc và khả năng tiếp cận

### 13.1. Màu không đồng nhất với tốt/xấu trong mọi hệ thống

Ví dụ:

| Trạng thái | Gợi ý màu | Vì sao |
| --- | --- | --- |
| Chờ | Xám/xanh dương | Bình thường nếu thời gian chờ ngắn |
| Đang xử lý | Xanh dương | Thông tin, không tự là thành công |
| Hoàn tất | Xanh lá | Đã hoàn thành theo contract |
| Thất bại | Đỏ | Cần chú ý hoặc can thiệp |
| Không xác định | Xám/cam | Thiếu chắc chắn, cần xem nguyên nhân |

Không nhất thiết phải tô **mọi trạng thái thành đỏ/xanh**. Nếu một job ở trạng thái “Chờ” suốt 3 giờ, đây có thể là vấn đề **thời lượng chờ**, không phải vấn đề bản thân mã 0. Màu nên được thiết kế theo ngữ nghĩa và SLA, không chỉ theo mã.

### 13.2. Không dựa duy nhất vào màu

- Thể hiện **nhãn chữ** bên cạnh màu hoặc cung cấp legend.
- Kiểm tra **tương phản** ở dark/light mode.
- Không dùng hai sắc độ khó phân biệt làm dấu hiệu duy nhất cho “Cảnh báo” và “Nghiêm trọng”.
- Giữ thứ tự trạng thái/legend nhất quán giữa các panels.
- Nếu người xem xuất CSV hoặc chụp màn hình đen trắng, nhãn vẫn phải đủ nghĩa.
- Không để màu của mapping ghi đè thông tin đơn vị hoặc che giá trị raw cần kiểm tra.

### 13.3. Tên ngắn nhưng không mất ý nghĩa

Trong Stat panel hẹp, dùng:

- “Chờ”
- “Đang xử lý”
- “Hoàn tất”
- “Thất bại”
- “Không xác định”

Nhưng phần mô tả nên nêu **đối tượng và tiêu chí**: ví dụ “Trạng thái job thanh toán gần nhất theo `payment_worker_state_code`, cập nhật qua Prometheus”.

Tên `OK` có thể quá mơ hồ: OK về scrape, readiness, business request, queue hay health của toàn service?

---

## 14. Dữ liệu vắng mặt, data freshness và trạng thái cũ

Một Stat panel có thể hiện “Hoàn tất” vì **Last (not null)** lấy mẫu cuối cách đây 15 phút. Nếu worker đã mất kết nối, đó không còn là trạng thái có thể coi là hiện tại.

### Bốn trường hợp thường bị lẫn

| Trường hợp | Raw data có thể trông như | Rủi ro khi map |
| --- | --- | --- |
| Gửi code `2` mới | Giá trị 2, timestamp hiện tại | “Hoàn tất” đúng theo contract |
| Code `2` cũ | Last valid value = 2, timestamp cũ | “Hoàn tất” gây hiểu lầm là hiện tại |
| Code `9` mới | Giá trị 9, timestamp mới | “Không xác định” là trạng thái do ứng dụng gửi |
| Mất series hoàn toàn | Không có dữ liệu | Mapping 9/Null không tự tạo trạng thái mới |

### Cách kiểm tra freshness

Với một gauge Prometheus đang hiện diện:

```promql
time() - timestamp(payment_worker_state_code{env="prod"})
```

Kết quả là **số giây từ timestamp mẫu hiện được PromQL chọn tới thời điểm đánh giá**. Đây không phải phép đo đầy đủ độ trễ ingestion của mọi nguồn; khi series biến mất khỏi lookback, query có thể trả rỗng.

Cần thêm:

- Theo dõi scrape health/receiver backlog.
- So sánh số workers có mẫu với số workers dự kiến.
- Đặt refresh interval phù hợp với scrape cadence.
- Khi cần, dùng trạng thái No Data riêng trong alert policy.
- Với Loki/SQL, phân biệt **event time** và **ingestion time** trước khi coi bản ghi là trạng thái mới nhất.

**Không ép `No data` thành mã 0 chỉ để có panel màu xanh.** Điều đó có thể biến sự cố mất telemetry thành một trạng thái vận hành bình thường giả.

---

## 15. Liên kết metrics, logs và traces khi trạng thái báo lỗi

Giả sử Table hiển thị:

| Worker | State | Last updated | Trace ID |
| --- | --- | --- | --- |
| `payment-worker-01` | Thất bại | 10:03:20 | `4bf92f3577b34da6a3ce929d0e0e4736` |
| `payment-worker-02` | Hoàn tất | 10:03:25 | — |

Người trực ca cần tiếp tục:

1. **Metric:** Xác nhận `payment_worker_state_code=3` và thời điểm xuất hiện trong Time series/State timeline.
2. **Log:** Truy vấn Loki theo worker/job ID và time range quanh 10:03, đọc **mã lỗi gốc** như `FAILED_TIMEOUT`.
3. **Trace:** Nếu log có trace ID đã được propagate, mở Tempo để xem các spans, thời gian chờ và dependency liên quan.
4. **Bằng chứng khác:** Kiểm tra retries, deploy events, queue depth, database errors và sự kiện từ hệ thống thanh toán.
5. **Kết luận:** Ghi rõ mapping chỉ cho biết **trạng thái**. Nguyên nhân cần được chứng minh bằng tín hiệu bổ sung.

Value mapping chỉ giúp người vận hành nhìn “Thất bại” nhanh hơn; nó **không tạo trace ID** và **không liên kết tự động các nguồn**. Data links, correlations và variables cần được thiết lập riêng, đúng tenant/permission và time range.

Nếu các log có nhiều mã `FAILED_*`, Table có thể vừa hiển thị nhóm “Thất bại” vừa giữ cột raw code để người điều tra không mất lý do cụ thể.

---

## 16. Field overrides, transformations và thứ tự xử lý

Một cấu hình trông đúng trong panel nhưng sai khi đổi data source có thể do field không còn cùng kiểu hoặc tên.

### 16.1. Transformations có thể đổi field trước khi mapping hiển thị

Ví dụ query SQL trả:

| job_id | state_code |
| --- | ---: |
| job-a | 2 |
| job-b | 3 |

Sau một bước **Organize fields** đổi tên `state_code` thành `Status`, override chọn theo **tên cũ** có thể không còn áp dụng. Nếu một transformation **Convert field type** chuyển số thành chuỗi, Value/Range mappings cũng cần được kiểm tra lại.

Một cách debug:

1. Trong **Inspect → Data**, xem các fields và types thực tế.
2. Xác định transformation nào đang lọc, đổi tên, join hay convert field.
3. Tạm tắt transformation cần kiểm tra để so sánh.
4. Kiểm tra **Field overrides** đang áp vào đúng field sau các thay đổi.
5. Kiểm tra mapping qua vài giá trị mẫu và trường hợp null.
6. Quay lại dashboard và xác nhận ở kích thước/time range thực.

### 16.2. Value mapping không phải thao tác tạo field mới

- **Mapping:** `3` được trình bày thành “Thất bại”.
- **Transformation:** Có thể tạo field `state_label` mới bằng phép tính/logic phù hợp, nếu tính năng hỗ trợ.
- **SQL CASE:** Trả hẳn field `state_name='FAILED'`.
- **PromQL boolean comparison:** Tạo series giá trị 0/1 theo biểu thức.
- **Alert rule:** Đánh giá điều kiện có thể khác cách panel tô màu.

Nếu nhiều nhóm cần dùng nhãn trạng thái cho **lọc, nhóm, tổng hợp hoặc API downstream**, nên chuẩn hóa dữ liệu ở tầng query/schema thay vì chỉ dựa vào display mapping.

### 16.3. Về quyền và provisioning

- Chỉ người có quyền phù hợp mới được chỉnh/sửa/lưu dashboard.
- Value mapping không phải biện pháp phân quyền; ẩn raw code trong Table không thay quyền đọc dữ liệu nguồn.
- Khi dùng dashboard JSON provisioning, quản lý các mappings/overrides bằng version control cùng query, field names và schema.
- Nếu thay đổi contract mã trạng thái, cập nhật mapping **đồng bộ** và xem lại alert rules/queries liên quan.
- Không đưa log/trace chứa PII, token hoặc secrets vào screenshot/ticket chỉ để minh họa mapping.

---

## 17. Tình huống thực hành: dashboard worker thanh toán hiển thị sai trạng thái

### Bối cảnh

Đội vận hành có ba nguồn:

- **Prometheus:** Gauge `payment_worker_state_code{worker,env}`, mã 0/1/2/3/9.
- **Loki:** JSON logs có `payment_state` và `failure_reason`.
- **Tempo:** Traces được liên kết bằng trace ID nếu request đã được instrument.

Một dashboard có ba vấn đề:

1. Stat panel hiển thị `2` thay vì “Hoàn tất”.
2. Table hiển thị `cpu_cores = 0` thành “Chờ” do mapping `0 → Chờ` áp dụng lên **mọi numeric fields**.
3. Worker `worker-03` biến mất khỏi Prometheus nhưng một panel khác vẫn hiện “Hoàn tất” do lấy **Last (not null)** từ mẫu cũ.

### Phần A — Xác định contract

Xác nhận bằng tài liệu instrumentation/schema:

| Code | Ý nghĩa |
| ---: | --- |
| 0 | Chờ |
| 1 | Đang xử lý |
| 2 | Hoàn tất |
| 3 | Thất bại |
| 9 | Không xác định |

Đừng đổi mapping trước khi biết chắc ý nghĩa và phiên bản code. Kiểm tra query thật trong Explore:

```promql
payment_worker_state_code{env="prod"}
```

Ghi lại worker labels, raw values và timestamps cuối. Dùng time range tuyệt đối nếu cần tái hiện cùng sự cố.

### Phần B — Sửa Stat

1. Chọn Stat panel cho một worker cụ thể.
2. Dùng query và Reduction phù hợp, ví dụ **Last (not null)** khi đã có kiểm tra freshness.
3. Trong Value mappings, tạo mã 0/1/2/3/9 với text/màu đã thống nhất.
4. Đặt title “Payment worker state — worker-01”.
5. Kiểm tra raw `2` hiển thị “Hoàn tất”.
6. Khi không có dữ liệu mới, hiển thị tình trạng freshness/No Data phù hợp thay vì mặc định là “Hoàn tất”.

### Phần C — Sửa Table

1. Mở **Inspect → Data**, xác nhận có `worker`, `state_code`, `cpu_cores`.
2. Gỡ mapping áp dụng chung toàn bộ numeric fields.
3. Tạo **override chỉ cho `state_code`**, áp các Value mappings.
4. Giữ `cpu_cores` là số với Unit phù hợp (cores) để `0` vẫn là 0 cores.
5. Thử rows có code 0, 2, 3 và các CPU values 0, 0.5, 2.
6. Kiểm tra cell màu chữ/nền trên theme và kích thước bảng thực.

### Phần D — Điều tra worker bị thiếu

1. So sánh workers có `up`/state metric với danh sách workers dự kiến.
2. Kiểm tra scrape errors, service discovery, thời điểm mẫu cuối và backend.
3. Không map sự vắng mặt của `worker-03` thành trạng thái 0 hoặc “Hoàn tất”.
4. Kiểm tra Loki logs để biết worker dừng, network lỗi hay collector hỏng.
5. Nếu có trace liên quan, mở Tempo để xem bước thất bại, không dùng mapping như bằng chứng nguyên nhân.

### Phần E — Sử dụng State timeline

1. Chuyển query state code sang **Range** để lấy chuỗi lịch sử theo worker.
2. Chuẩn bị data frames/series per worker, kiểm tra time fields.
3. Chọn State timeline và áp mapping code → nhãn/màu.
4. Kiểm tra trạng thái trong khoảng mất mẫu; tránh kết luận worker duy trì một state nếu source có data gap.
5. Ghi rõ cadence, time range, state code contract và giới hạn của mô hình.

### Tiêu chí hoàn thành

- Code 2 được hiển thị đúng thành “Hoàn tất” **chỉ ở field trạng thái**.
- `cpu_cores=0` vẫn là numeric 0.
- Query không trả data được phân biệt với state code 9.
- Timeline không biến mất mẫu thành một trạng thái chắc chắn.
- Có link/đường điều tra raw metric, logs và traces.
- Mapping và overrides lưu trong dashboard/provisioning theo quy trình nhóm.

---

## 18. Những lỗi dễ mắc và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `2` không chuyển thành “Hoàn tất” | Mapping đặt trên field khác; field type là string, mapping number; override sai tên | Xem Inspect Data, type và matcher |
| Chuỗi `FAILED_TIMEOUT` vẫn hiển thị thô | Regex không khớp chữ hoa/thường/tiền tố | Thử mẫu thật, dùng pattern có neo hoặc Value mapping |
| `Null → Không có dữ liệu` không có tác dụng | Query **không trả frame/series**, không phải field null | Xử lý No data và expected inventory riêng |
| `cpu_cores = 0` bị biến thành “Chờ” | Mapping áp dụng chung mọi numeric fields | Chuyển mapping vào Field override cho state code |
| Màu đỏ nhưng text vẫn là 3 | Chỉ đặt thresholds; chưa có Value mapping hoặc Color mode khác | Kiểm tra mapping text và color settings |
| Stat hiện `1.5`, không map được | Dùng Mean trên enum 0/1/2/3 | Chọn Last/logic đúng, không lấy trung bình enum |
| Worker biến mất mà vẫn hiện “Hoàn tất” | Lấy Last (not null) từ mẫu cũ | Kiểm tra sample age và xử lý staleness |
| HTTP counter 503 bị map thành 5xx | Áp mapping lên sample counter thay vì label status | Query/transform theo status đúng trường |
| Mọi mã 5xx được coi là một nguyên nhân | Range/Regex gộp quá rộng | Giữ raw code và drill-down |
| Có mã 4 mới nhưng panel hiện `4` | Mapping chưa cập nhật khi ứng dụng thêm enum | Duy trì versioned state contract và fallback |
| Timeline có màu liên tục qua khoảng thiếu | Visualization nối/gán trạng thái giữa samples | Kiểm tra sampling, gaps và data model |
| Màu khác giữa Stat và Table | Color mode, cell display, thresholds hoặc overrides khác | Kiểm tra cấu hình theo visualization cụ thể |
| Alert không kích hoạt dù panel đỏ | Panel mapping/thresholds không đồng nghĩa alert rule | Kiểm tra rule expression, evaluation window, No Data |
| Mapping trông đúng nhưng Pie chart đếm sai | Chỉ đổi nhãn, không aggregate group counts | Tính phân bố bằng query/transformation trước |
| Mất trace ID khi group state | Transformation đã gộp/xóa field định danh | Giữ raw data hoặc link đến bảng chi tiết |

### Trình tự điều tra bằng Query inspector

1. Chốt **service, environment, data source UID, time range và query refId**.
2. Xem **request thực tế**: query, filter, labels, macro/variables.
3. Xem **response/Data**: có frames/rows không, field tên gì, type number hay string, có null không.
4. Xem **transformations**: đổi type, alias, reduce, join, filter.
5. Kiểm tra **Value mappings và Field overrides** có áp dụng đúng field không.
6. Kiểm tra **Stat Calculation / Table cell type / State timeline formatting**.
7. Đối chiếu **raw code với contract**, rồi thử nhiều giá trị có chủ đích.
8. Xem freshness và No Data trước khi kết luận hệ thống đang ở trạng thái tốt/xấu.

---

## 19. Bài tập tự kiểm tra

### Bài 1 — Mapping enum

Một ứng dụng quy định `state_code=0` là *Succeeded*, `1` là *Running*, `2` là *Failed*. Người vận hành dùng mapping từ một dashboard khác: `0 → Chờ`, `1 → Chạy`, `2 → Hoàn tất`.

**Câu hỏi:** Vì sao cách dùng lại mapping này nguy hiểm? Cần làm gì trước khi sửa panel?

### Bài 2 — Value hay Range?

Một field `http_status_code` là **number**, có các giá trị 200, 201, 302, 404, 503. Bạn cần hiển thị nhóm 2xx/3xx/4xx/5xx. Chọn kiểu mapping nào? Cần kiểm tra điều gì ở các ranh giới?

### Bài 3 — Regex chuỗi

Một field string trả `FAILED_TIMEOUT`, `FAILED_AUTH`, `RUNNING`, `SUCCESS`. Viết một Regex mapping chỉ khớp các chuỗi bắt đầu bằng `FAILED_`. Vì sao không nên dùng regex quá rộng như `FAIL`?

### Bài 4 — Missing và zero

Prometheus `up{job="checkout-api"}` có hai instances: A trả `1`, B trả `0`. Instance C vốn được kỳ vọng nhưng không có series.

**Câu hỏi:** Ba trạng thái cần phân biệt là gì? Có nên map C thành `up=0` ngay không?

### Bài 5 — Mean của mã trạng thái

Worker có các trạng thái `0, 1, 2, 3`. Stat đang đặt Calculation `Mean` và hiển thị `1.5`.

**Câu hỏi:** `1.5` có phải một trạng thái hợp lệ không? Nên chọn Reduction nào để thấy state gần nhất?

### Bài 6 — Field overrides

Table có `state_code = 0` và `cpu_cores = 0`. Cả hai bị hiển thị là “Chờ”.

**Câu hỏi:** Cần sửa đâu? Tại sao không nên tạo mapping chung mọi numeric fields?

### Bài 7 — Tỷ lệ lỗi

Query PromQL trả error ratio `0.06`, tức 6%. Nhóm vận hành muốn hiển thị **Nghiêm trọng** nếu tỷ lệ từ 5% trở lên.

**Câu hỏi:** Nếu dùng Range mapping/thresholds trên raw field, mốc cần tương ứng số bao nhiêu? Có thể suy ra alert đang firing hay không?

### Bài 8 — Đếm phân bố

Có các mã trạng thái của 5 workers: `0, 3, 3, 2, 1`. Muốn hiển thị biểu đồ phân bố theo trạng thái.

**Câu hỏi:** Chỉ Value mapping `3 → Thất bại` có đủ để tạo cột “Thất bại = 2” không? Cần bước gì?

### Bài 9 — Logs và nguyên nhân

Loki có hai trường `payment_state=FAILED_TIMEOUT` và `payment_state=FAILED_AUTH`. Grafana map cả hai thành “Thất bại”.

**Câu hỏi:** Thiết kế thêm gì để người trực ca biết nguyên nhân cụ thể?

### Bài 10 — State timeline

Bạn chỉ có một mẫu `RUNNING` lúc 10:00 và một mẫu `SUCCEEDED` lúc 10:10, nhưng pipeline mất kết nối 10:02–10:09.

**Câu hỏi:** Có được kết luận job luôn ở RUNNING trong cả mười phút không?

### Đáp án gợi ý

1. **Không được tái sử dụng theo mã số mà bỏ qua nguồn.** Giá trị `0` của nguồn này là Succeeded, không phải Chờ; `2` là Failed, không phải Hoàn tất. Phải đối chiếu schema/contract, version và đối tượng trước khi tạo mapping riêng.
2. **Range mapping** cho numeric groups; thử các mốc như 299/300/399/400/499/500 và xử lý mã ngoài miền hợp lệ. Nếu dữ liệu là string, cần đổi kiểu có chủ đích hoặc dùng Regex phù hợp.
3. Regex `^FAILED_.*`. Pattern `FAIL` có thể khớp nhầm trạng thái chứa cụm chữ này hoặc bỏ sót dạng chữ hoa/thường khác; cần kiểm tra schema thực và ngoại lệ.
4. A: **scrape OK**; B: **scrape thất bại**; C: **không có dữ liệu/series**. Không ép C thành 0 nếu chưa có logic xác định target kỳ vọng và nguồn bị mất.
5. **Không.** Mean của enum không tạo trạng thái hợp lệ. Dùng **Last** hoặc **Last (not null)** với kiểm tra freshness, hoặc phép tính state thực sự được định nghĩa.
6. Mapping đang áp quá rộng. Dùng **Field override chỉ cho `state_code`**; giữ `cpu_cores` là số. Hai field có số 0 nhưng ý nghĩa khác nhau.
7. Mốc raw là **0.05** nếu field giữ ratio 0–1. Panel hiển thị Nghiêm trọng **không tự chứng minh** alert rule đã kích hoạt; phải xem rule query, evaluation và thời gian vi phạm.
8. **Không đủ.** Cần **đếm/group theo state** bằng query hoặc transformations. Phân bố đúng: state 0 = 1, state 1 = 1, state 2 = 1, state 3 = 2.
9. Giữ **raw state/failure_reason** ở cột/tooltip/drill-down, thêm link logs/traces và trace ID khi có. Nhóm “Thất bại” chỉ là tóm tắt.
10. **Không chắc chắn.** Khoảng thiếu telemetry có thể chứa trạng thái khác; State timeline có thể kéo dài một màu theo cách diễn giải mẫu. Cần kiểm tra event timestamps, collector gaps và dữ liệu nguồn.

---

## 20. Checklist trước khi công bố dashboard trạng thái

- [ ] Đã xác minh **nguồn và contract** của từng mã trạng thái.
- [ ] Không giả định `0=OK` hoặc `1=FAIL` cho mọi ứng dụng.
- [ ] Biết field là **number, string, boolean hay null** trước khi chọn mapping.
- [ ] Chọn đúng **Value, Range, Regex hoặc Special** theo đặc điểm dữ liệu.
- [ ] Đã thử các **mã hợp lệ, mã không biết, biên range, null, No Data và dữ liệu cũ**.
- [ ] Mapping được áp dụng **đúng field** qua overrides, không đổi nhầm CPU/latency/counters.
- [ ] Màu và text đủ ý nghĩa, không dựa vào màu làm tín hiệu duy nhất.
- [ ] Không lấy Mean/Sum của **mã enum** để suy ra một trạng thái.
- [ ] Phân biệt **label của Prometheus** với **numeric sample** khi map HTTP status.
- [ ] Khi có State timeline/Status history, đã kiểm tra **time range, gaps, identity và độ mới**.
- [ ] Khi cần phân bố trạng thái, đã tạo **count/aggregation đúng**, không chỉ đổi nhãn.
- [ ] Giá trị raw vẫn có cách kiểm tra qua Explore/Inspect hoặc field chi tiết.
- [ ] Thresholds và alert rules được xác minh độc lập với mapping hiển thị.
- [ ] Logs và traces giữ mã lỗi/trace ID để phân tích nguyên nhân.
- [ ] Mapping/overrides được version-control nếu dashboard được provision.
- [ ] Đã kiểm tra dashboard ở nhiều environments/variables và trong giao diện thực tế.

## 21. Tổng kết và tài liệu tham khảo

**Value mappings biến mã số hoặc chuỗi thành nhãn trạng thái con người hiểu được, nhưng không biến đổi bản chất phép đo.** Dùng **Value** cho enum rời rạc, **Range** cho dải số, **Regex** cho mẫu chuỗi và **Special** cho các trường hợp đặc biệt. Trong Stat/Table/State timeline/Status history, mapping giúp đọc trạng thái nhanh hơn khi đi kèm đúng field type, nguồn, timestamp và danh tính đối tượng.

Điểm quan trọng nhất để tránh dashboard gây hiểu lầm là **phân biệt mã trạng thái với dữ liệu không có**, **màu hiển thị với điều kiện cảnh báo**, và **nhóm trạng thái với nguyên nhân sự cố**. Khi cần xác minh, mở Explore/Query inspector để xem raw values; khi cần tìm nguyên nhân, liên kết sang logs Loki và traces Tempo theo đúng ngữ cảnh.

Tài liệu chính thức để tra cứu theo phiên bản Grafana:

- [Grafana — Configure value mappings](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-value-mappings/)
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/)
- [Grafana — Configure thresholds](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-thresholds/)
- [Grafana — Stat visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/stat/)
- [Grafana — Table visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/table/)
- [Grafana — State timeline visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/state-timeline/)
- [Grafana — Status history visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/status-history/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
