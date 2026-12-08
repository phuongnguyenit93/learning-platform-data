# Đối chiếu kết quả sau ghép với dữ liệu nguồn để tránh mất hoặc đếm trùng

## Mục tiêu bài học

Một dashboard Grafana được dùng để đánh giá sức khỏe của ba dịch vụ `checkout-api`, `payment-api` và `catalog-api`. Query A trả số HTTP requests/giây, Query B trả số HTTP 5xx/giây, Query C trả nhóm phụ trách dịch vụ từ SQL. Sau khi thêm transformation **Join by field**, bảng nhìn rất đẹp: một hàng/service, màu sắc và phần trăm lỗi đầy đủ. Tuy nhiên, `catalog-api` đã biến mất vì không có hàng tương ứng trong Query B. Trong một lần chỉnh sửa khác, cùng một service xuất hiện ở nhiều pods và status codes, khiến phép ghép tạo thêm nhiều hàng; tổng requests trên Table tăng gấp ba dù lưu lượng thực tế không đổi.

Đây là hai dạng lỗi đối lập:

- **Mất dữ liệu sau ghép:** Các khóa hoặc điểm dữ liệu tồn tại ở nguồn nhưng không còn trong output, thường do Inner join, filter, transform hay timestamps không khớp.
- **Đếm trùng sau ghép:** Các bản ghi bị nhân qua quan hệ 1:N hoặc N:M; phép SUM/COUNT trên output không còn đại diện cho số liệu gốc.

Nguy hiểm nhất là bảng **không báo lỗi**. Các giá trị đều có vẻ hợp lý, nhưng có thể làm đội vận hành bỏ sót dịch vụ mất telemetry, tính sai error ratio hoặc hướng điều tra sang service khác.

Bài thuộc chương **Ghép và tính toán**, trong module `OBSERVABILITY_VISUALIZATION_GRAFANA` về thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Sau bài học, bạn có thể:

1. Xác định **đơn vị quan sát (grain)**, **khóa ghép**, kiểu dữ liệu và thời điểm tương ứng của mỗi kết quả nguồn.
2. Đối chiếu **số hàng, tập khóa, giá trị theo từng khóa và tổng số hợp lệ** trước/sau Merge hoặc Join.
3. Nhận ra lỗi do **Inner/Outer join**, khóa không duy nhất, nhân hàng N:M, lọc ngầm, null và schema thay đổi.
4. Xây dựng **các bất biến kiểm chứng** (invariants) và tiêu chí pass/fail phù hợp từng loại phép ghép, không dùng một phép SUM cho mọi tình huống.
5. Phân biệt **mất hàng vì phép ghép** với **nguồn vốn không có series**, **No data**, **giá trị 0** và **dữ liệu cũ**.
6. Kiểm tra ghép chuỗi thời gian theo **timestamp, step, range window, timezone và độ trễ ingestion**.
7. Tính và kiểm tra **error ratio** mà không ghép nhầm numerator/denominator, không cộng sai p95 hoặc nhân log events.
8. Dùng **Explore, Query inspector, Inspect → Data** và chuỗi transformations để tìm điểm sai đầu tiên.
9. Thực hành với Prometheus, Loki, SQL, Tempo; biết khi nào nên kiểm chứng ở backend hoặc dùng data links thay cho một phép join khó bảo đảm.
10. Tạo kiểm thử hồi quy và checklist cho dashboard được quản lý qua provisioning.

> **Nguyên tắc:** **Đừng tin bảng sau ghép chỉ vì nó hiển thị thành công.** Trước hết kiểm tra liệu mỗi đối tượng nguồn có được giữ đúng, mỗi dòng kết quả có nguồn gốc hợp lệ, và mỗi phép tính còn giữ nguyên ý nghĩa hay không.

---

## 1. Xác định chính xác mình đang so sánh cái gì

Không thể kiểm chứng việc mất hay đếm trùng nếu chưa hiểu một hàng hoặc một điểm dữ liệu đại diện cho **một thực thể gì**.

### 1.1. Grain: mức chi tiết của dữ liệu

Các kiểu dữ liệu hay gặp:

| Nguồn/kết quả | Grain | Khóa ứng viên |
| --- | --- | --- |
| SQL inventory | Một hàng cho mỗi service ở một environment | `(environment,service)` |
| Prometheus Instant sau `sum by(service)` | Một giá trị/series/service tại thời điểm đánh giá | `service` + evaluation time |
| Prometheus Range query theo service | Nhiều mẫu/time/service | `(service,Time)` |
| HTTP metrics theo region | Một mẫu/region/service/time | `(service,region,Time)` |
| SQL request log | Một hàng cho mỗi request attempt | `request_attempt_id` |
| Loki log lines | Một dòng/event ở một stream | Log event identity, nếu có |
| Tempo spans | Một hàng cho mỗi span nếu đã trích thành bảng | `(trace_id,span_id)` |
| Traces | Một trace gồm nhiều spans | `trace_id`, nhưng không tự có một row/trace |

**Không được ghép dữ liệu khác grain rồi coi chúng có cùng số hàng.** Ví dụ tổng requests của cả service không phải requests của từng region; một trace không phải một span; một log line không phải một HTTP request.

### 1.2. Bốn lớp cần đối chiếu

1. **Nguồn:** Data source thực sự trả gì? Query nào, time range nào, labels và types nào?
2. **Chuẩn hóa:** Có Convert field type, Labels to fields, Reduce, Group by, Rename hay Filter trước join không?
3. **Phép ghép:** Join by field, Merge series/tables, Join by labels hay Concatenate fields hoạt động trên keys/frames nào?
4. **Hậu xử lý:** Có Add field from calculation, Filter, Organize, Value mappings, Display name hoặc reduce sau ghép không?

Một mất mát ở lớp 2 **không phải lỗi của Join**. Một phép tính sai ở lớp 4 **không chứng minh dữ liệu trước join sai**. Phải tìm **bước đầu tiên** nơi kết quả lệch khỏi hợp đồng dữ liệu.

### 1.3. Bất biến là gì?

**Bất biến kiểm chứng** là điều kiện được kỳ vọng **giữ đúng** khi biến đổi dữ liệu theo một định nghĩa rõ ràng.

Ví dụ nếu A có đúng một hàng/`service`, B cũng có đúng một hàng/`service`, bạn thực hiện Inner join trên `service`:

- Tập khóa output phải là **giao** của tập khóa A và B.
- Mỗi khóa trong giao phải xuất hiện **đúng một lần**.
- Giá trị số ở mỗi output row phải **đúng với giá trị tương ứng ở nguồn**.
- Số hàng output phải bằng **số khóa chung**, không phải tổng số hàng A+B.

Nếu bạn muốn giữ mọi service trong inventory, **Inner join không thể thỏa bất biến giữ mọi khóa** khi metric B thiếu service. Cần đổi loại join hoặc thay thiết kế.

### 1.4. Không có một bất biến tổng duy nhất cho mọi phép ghép

Đối với một phép join 1:1 giữ nguyên mọi khóa A, tổng một trường additive của A **có thể** được bảo toàn. Nhưng:

- Inner join cố ý loại unmatched keys nên tổng giảm là **đúng theo logic join**, dù có thể **sai mục tiêu vận hành**.
- Một phép join 1:N có thể lặp thuộc tính của phía một; SUM thuộc tính ấy sau join **không còn hợp lệ**.
- Percent, average, p95/p99, latency histogram và unique counts **không được cộng thẳng** như số requests.
- Time series dùng `rate` và query range có samples lặp qua các cửa sổ; tổng tất cả points không phải số requests trong khoảng.

Bất biến phải được viết **theo grain và loại đại lượng**, trước khi chọn phép join.

---

## 2. Ví dụ xuyên suốt: bảng ba dịch vụ

Chúng ta dùng hai bảng snapshot tại cùng evaluation time, đều đã tổng hợp một hàng/service trong môi trường production.

**Query A — HTTP requests mỗi giây**

| service | request_rate |
| --- | ---: |
| checkout-api | 120 |
| payment-api | 80 |
| catalog-api | 30 |

**Query B — HTTP 5xx requests mỗi giây**

| service | error_rate |
| --- | ---: |
| payment-api | 8 |
| checkout-api | 3 |
| legacy-api | 1 |

Mục tiêu là một Table giúp xác định lỗi, nhưng dữ liệu có hai khóa không khớp:

- `catalog-api` chỉ có ở A.
- `legacy-api` chỉ có ở B.

### 2.1. Các kiểm tra nguồn

- Số hàng A = **3**, số khóa A = **3**.
- Tổng request_rate A = **120 + 80 + 30 = 230 req/s**.
- Số hàng B = **3**, số khóa B = **3**.
- Tổng error_rate B = **8 + 3 + 1 = 12 req/s**.
- Giao khóa = **checkout-api, payment-api** (2).
- Chỉ A = **catalog-api** (1).
- Chỉ B = **legacy-api** (1).
- Hợp khóa = **4 services**.

### 2.2. Inner join theo service

| service | request_rate | error_rate |
| --- | ---: | ---: |
| checkout-api | 120 | 3 |
| payment-api | 80 | 8 |

Số hàng **2**, đúng với giao khóa. Nhưng tổng trong bảng:

- `SUM(request_rate) = 200 req/s`, **khác 230** từ A.
- `SUM(error_rate) = 11 req/s`, **khác 12** từ B.

Không kết luận ngay “Grafana làm mất 30 req/s và 1 req/s do bug”. Đây là **hệ quả dự kiến của Inner join**: khóa không khớp bị loại. Câu hỏi vận hành là: **Có chấp nhận bỏ catalog-api và legacy-api khỏi dashboard không?**

Nếu dashboard được thiết kế để kiểm tra đầy đủ telemetry, câu trả lời thường là **không**.

### 2.3. Outer join tabular theo service

Một phép Outer tương đương giữ hợp các khóa sẽ có ý nghĩa như:

| service | request_rate | error_rate |
| --- | ---: | ---: |
| checkout-api | 120 | 3 |
| payment-api | 80 | 8 |
| catalog-api | 30 | null |
| legacy-api | null | 1 |

Ở đây:

- Tổng các giá trị **không null** của A vẫn là **230**, B vẫn là **12**, **nếu** các khóa duy nhất và không có nhân hàng.
- `error_rate = null` cho catalog-api là **thiếu giá trị khớp** từ B, không mặc định là 0.
- `request_rate = null` cho legacy-api không cho phép tính error ratio.

**Lưu ý:** Tùy phiên bản và kiểu data frame, Grafana Join by field có thể cung cấp **Outer (tabular)** hoặc các mode khác. Không giả định UI hỗ trợ đúng mọi biến thể SQL Join; xác minh output thực.

### 2.4. Tỷ lệ lỗi chỉ tính khi hai số đo hợp lệ

| service | Công thức | Kết quả |
| --- | --- | --- |
| checkout-api | `3 / 120` | **0.025 = 2.5%** |
| payment-api | `8 / 80` | **0.1 = 10%** |
| catalog-api | `null / 30` | **Không xác định**, không tự là 0% |
| legacy-api | `1 / null` | **Không xác định**, không tự là 100% |

Nếu Query B thiếu series cho catalog-api vì counter 5xx chưa được khởi tạo, cần xác minh telemetry contract. Nếu Query B lỗi do mất scrape, việc điền 0 sẽ che đúng sự cố cần phát hiện.

---

## 3. Các kiểu phép ghép và bất biến kiểm tra

| Phép toán | Ý nghĩa thường dùng | Bất biến cần kiểm tra |
| --- | --- | --- |
| **Inner join theo key** | Chỉ keys ở cả hai bên | Output keys = giao; không có cặp sai key |
| **Outer join tabular** | Giữ unmatched keys theo mode hỗ trợ | Output keys theo đúng tập hợp dự kiến; null cho phần thiếu |
| **Merge series/tables** | Hợp nhất các rows/fields có trường chung | Các shared fields thực sự định danh cùng hàng; không gộp sai |
| **Join by labels** | Dùng label metadata của series làm khóa/gốc Table | Labels còn đủ, cùng grain và không trùng ngoài dự kiến |
| **Concatenate fields** | Đưa fields từ các frames vào cùng output | Không coi row index là join key nếu chưa có bảo đảm |
| **Reduce → Join** | Rút gọn series rồi ghép snapshot | Mỗi giá trị rút gọn có window, freshness, key rõ |
| **Join tại SQL/backend** | Khóa/điều kiện/kiểu join rõ ở query | Kiểm tra constraints, cardinality, null policy |

Không cần dùng mọi transformation trong một panel. **Độ đơn giản có thể kiểm chứng** tốt hơn một chuỗi nhiều thao tác khó giải thích.

### 3.1. Inner join không nhất thiết là “mất dữ liệu sai”

Nếu mục tiêu là “chỉ hiển thị các dịch vụ có **đủ cả số request và số lỗi**”, Inner join loại những dịch vụ không có ở một bên là đúng thiết kế. Nhưng title/description phải nêu giới hạn, ví dụ:

> “Services with both metrics present; xem panel telemetry coverage để phát hiện missing series.”

Nếu mục tiêu là “liệt kê **mọi service production**”, Inner join trên hai tập metrics không đáp ứng mục tiêu. Sự khác biệt giữa **đúng toán học** và **đúng câu hỏi nghiệp vụ** là điều cần dạy.

### 3.2. Concatenate fields không chứng minh hai hàng tương ứng

Hai bảng có 3 rows không đồng nghĩa cùng hàng #1 là cùng service. Nếu Concatenate được chọn chỉ vì muốn có thêm cột, kết quả có thể ghép vị trí không có quan hệ ngữ nghĩa. Test **đảo thứ tự** ở một nguồn sẽ phát hiện nhiều trường hợp nối sai.

### 3.3. Merge khác Join by field

Merge series/tables có thể dùng các trường chung để kết hợp dữ liệu. Nếu A/B cùng có field `Value` nhưng một bên là requests/s và một bên là errors/s, việc tên giống nhau không phải bằng chứng nên ghép. Đặt alias rõ và so các trường chung trước khi Merge.

### 3.4. Không coi SQL JOIN semantics là bảo đảm của mọi Grafana transform

Grafana có nhiều loại data frame/transformations và cách xử lý duplicates/null có thể khác các câu lệnh SQL. Ví dụ ngoài SQL, một frame có labels hoặc nhiều numeric fields. Vì thế, **ví dụ SQL** nên được dùng để giải thích cardinality, nhưng **kết quả transformation trong bản Grafana đang chạy** phải được xác nhận bằng Inspect/preview.

---

## 4. Kiểm tra đầu vào trước khi ghép

Một phép ghép không thể được xác nhận nếu không ghi nhận tối thiểu thông tin đầu vào.

### 4.1. Bản kiểm kê cho từng query

| Thông tin | Query A | Query B |
| --- | --- | --- |
| Data source | Prometheus | Prometheus hoặc nguồn khác |
| Query refId | A | B |
| Trả về dạng gì | Range/Instant/Table? | Range/Instant/Table? |
| Grain | `(service,evaluation_time)` | `(service,evaluation_time)` |
| Khóa | `service` | `service` |
| Rows/series | 3 | 3 |
| Duplicates trên key | 0 | 0 |
| Tập keys | checkout, payment, catalog | payment, checkout, legacy |
| Field số | request_rate | error_rate |
| Unit | requests/s | errors/s |
| Timestamp/độ mới | Thời điểm đánh giá | Thời điểm đánh giá |
| Missing policy | Kiểm tra scrape | Kiểm tra metric lỗi |
| Lỗi query | Không | Không |

Nếu A là **Instant** còn B là **Range**, bảng này chưa đủ tiêu chuẩn một snapshot so sánh. Nếu A có region còn B đã sum toàn service, keys không thực sự cùng grain.

### 4.2. Khóa phải ổn định, không phải field tiện nhìn

Các ứng viên:

- `service` — đủ khi mỗi service có một hàng trong một môi trường đã cố định.
- `(environment,service)` — cần khi có production và staging.
- `(service,region)` — cần khi hai vùng cho cùng service có số đo khác nhau.
- `(service,instance,Time)` — có thể cần cho chuỗi theo instance.
- `trace_id` — định danh trace; **không tự định danh một span hay log event**.

Không join theo `Display name` được format cho người xem nếu tên có thể trùng hoặc thay đổi theo variables. Nên giữ khóa kỹ thuật cho đến khi ghép xong.

### 4.3. Type đúng và giá trị khóa đúng

Một khóa `service_id` ở A là `"00123"` (String), B là `123` (Number). Tự đổi A sang Number làm mất số 0 đầu. Đừng “chữa” mismatch bằng Convert field type nếu thực chất đó là một ID mà `00123` khác `123`.

Tương tự:

- `checkout-api` khác `Checkout-API` nếu so khớp phân biệt hoa/thường.
- `checkout-api` khác `checkout-api ` có dấu cách cuối.
- Timestamp String có timezone chưa rõ không đủ để join với Time UTC.

Chỉ chuẩn hóa khi biết **hợp đồng định danh** của nguồn.

### 4.4. Uniqueness của key trước khi join

Nếu mục tiêu một hàng/service, cần kiểm tra:

\[
\text{count rows} = \text{count distinct services}
\]

Điều kiện này phải đúng **ở mỗi phía**, hoặc có giải thích rõ vì sao phía đó 1:N. Đừng dùng một Group by/Reduce tùy ý để làm duplicate biến mất nếu những hàng đó là các regions hoặc time buckets khác nhau.

---

## 5. Quan hệ một-một, một-nhiều, nhiều-nhiều

### 5.1. Ví dụ nhân hàng vì khóa không duy nhất

Query A — Requests/s theo pod:

| service | pod | request_rate |
| --- | --- | ---: |
| checkout-api | pod-a | 40 |
| checkout-api | pod-b | 60 |

Tổng requests/s thực theo A = **100**.

Query B — Errors/s theo HTTP status:

| service | status | error_rate |
| --- | --- | ---: |
| checkout-api | 500 | 1 |
| checkout-api | 502 | 2 |
| checkout-api | 503 | 3 |

Tổng errors/s thực theo B = **6**.

Nếu thực hiện phép join kiểu SQL theo `service` khi cả hai có nhiều hàng cùng khóa, số cặp có thể là:

\[
2 \times 3 = 6 \text{ rows}
\]

Bảng sau ghép có thể mang 6 kết hợp:

| pod | status | request_rate | error_rate |
| --- | --- | ---: | ---: |
| pod-a | 500 | 40 | 1 |
| pod-a | 502 | 40 | 2 |
| pod-a | 503 | 40 | 3 |
| pod-b | 500 | 60 | 1 |
| pod-b | 502 | 60 | 2 |
| pod-b | 503 | 60 | 3 |

Khi đó:

- `SUM(request_rate) = 40×3 + 60×3 = 300`, **gấp ba** nguồn A.
- `SUM(error_rate) = (1+2+3)×2 = 12`, **gấp hai** nguồn B.

Giá trị thật vẫn là **100 req/s** và **6 err/s**. Tính ratio từ tổng đã nhân là `12/300 = 4%`, **khác ratio đúng `6/100 = 6%`**. Đây là ví dụ quan trọng vì phép chia **không tự sửa được lỗi nhân bản**; hai vế có thể bị nhân với hệ số khác nhau.

**Lưu ý về Grafana:** Các transformations có thể xử lý duplicates khác mô hình SQL này. Bảng là minh họa cơ chế N:M cần đề phòng; **không khẳng định mọi phiên bản Join by field chắc chắn tạo đúng sáu hàng**. Phải quan sát kết quả thực.

### 5.2. Ba cách giải quyết

**Cách 1 — Tổng hợp về grain chung trước join**

- A: `sum by(service)` → 100 requests/s.
- B: `sum by(service)` → 6 errors/s.
- Join 1:1 theo service.
- Ratio = 6%.

**Cách 2 — Join trên khóa đầy đủ nếu có dữ liệu tương ứng**

Nếu cả A/B đều theo `(service,pod)`, join trên đủ hai thành phần, không chỉ service. Nhưng nếu B theo `status` chứ không có pod, **không thể tự suy ra errors của từng pod**.

**Cách 3 — Giữ ở các panels riêng**

Khi cần thấy request rate theo pod và error breakdown theo status, hãy vẽ hai panels. Không ép một bảng mỗi hàng là pod×status nếu không có nguồn dữ liệu thực sự ghi nhận quan hệ đó.

### 5.3. Một-một cũng phải kiểm thử

Không phải dữ liệu “thường chỉ một hàng/service” là bảo đảm unique. Query có thể phát sinh nhiều hàng khi:

- Thêm biến `region=All`.
- Một deployment tạo thêm pod.
- Một metric sinh thêm label `status`.
- SQL group by thêm `environment`.
- Một duplicate ETL/batch tạo hai rows có cùng khóa.

Bài kiểm tra uniqueness phải chạy **trên những lựa chọn variables dự kiến**, không chỉ một screenshot.

### 5.4. Nguy cơ từ tính tổng một thuộc tính phía 1

Giả sử bảng inventory có `service,monthly_budget` một hàng/service, còn log summary có năm rows/service theo ngày. Join inventory với log summary có thể **lặp monthly_budget năm lần**. `SUM(monthly_budget)` trên output sẽ sai ngay cả khi phép join phù hợp cho việc hiển thị ngân sách bên cạnh từng ngày.

Bất biến cần ghi rõ: **Monthly budget là thuộc tính của service, không được SUM theo các hàng ngày sau join**. Có thể hiển thị `MAX(budget)` ở cấp service khi contract bảo đảm không đổi, hoặc tổng hợp lại đúng grain; không làm thế theo cảm giác.

---

## 6. Tập khóa: tìm những gì đã biến mất

So sánh tổng không đủ. Hai sai sót có thể triệt tiêu nhau, khiến tổng sau ghép bằng tổng nguồn dù những service cụ thể đã bị tráo.

### 6.1. Các tập khóa quan trọng

Gọi:

- \(K_A\): tập khóa từ A.
- \(K_B\): tập khóa từ B.
- \(K_O\): tập khóa trong output.

Ta cần xác định:

- **Giao:** \(K_A \cap K_B\).
- **Hợp:** \(K_A \cup K_B\).
- **Chỉ A:** \(K_A \setminus K_B\).
- **Chỉ B:** \(K_B \setminus K_A\).

Với ví dụ `checkout, payment, catalog` và `payment, checkout, legacy`:

| Tập | Kết quả |
| --- | --- |
| `A∩B` | checkout, payment |
| `A∪B` | checkout, payment, catalog, legacy |
| `A\B` | catalog |
| `B\A` | legacy |

### 6.2. Bảng test theo join mode

| Mục tiêu | Tập khóa output mong muốn |
| --- | --- |
| Chỉ dữ liệu đủ hai nguồn (Inner) | `K_A ∩ K_B` |
| Mọi khóa có từ ít nhất một nguồn (Outer/full tương đương) | `K_A ∪ K_B` |
| Giữ mọi service từ inventory A (Left semantics) | `K_A` |
| Kiểm tra dữ liệu chỉ có ở metric B nhưng chưa vào inventory | `K_B \ K_A` |

Grafana Join by field không nhất thiết cung cấp trực tiếp mọi mode SQL; nếu mục tiêu yêu cầu **exact Left semantics**, hãy cân nhắc SQL/backend hoặc phương án kiểm thử rõ.

### 6.3. Có thể kiểm tra bằng SQL ở nguồn

Giả sử A/B là hai bảng snapshot đã có khóa service duy nhất.

```sql
SELECT a.service
FROM request_snapshot AS a
LEFT JOIN error_snapshot AS b
  ON a.service = b.service
WHERE b.service IS NULL;
```

Kết quả là khóa **chỉ ở A** trong bối cảnh đơn giản với khóa B không null. Nếu muốn kiểm tra đủ hai phía và biết nguồn có null keys, cần xử lý null/uniqueness theo hợp đồng; không coi truy vấn này là phép kiểm chứng tổng quát cho mọi schema.

### 6.4. Không dùng COUNT(*) để thay set comparison

Có thể:

- Nguồn A có 3 services.
- Output cũng có 3 rows.
- Nhưng mất catalog-api, đồng thời payment-api bị lặp hai lần.

**Số hàng bằng nhau nhưng tập khóa sai.** Vì vậy luôn kết hợp **row count + distinct-key count + key-set difference + per-key value comparison**.

---

## 7. Kiểm tra tổng: khi nào bảo toàn và khi nào không

### 7.1. Với đại lượng cộng được (additive)

Ví dụ số requests trong các buckets không chồng lấn, đã tổng hợp đúng grain:

\[
\text{Total requests}_{A}
= \sum_{k \in K_A} \text{requests}(k)
\]

Nếu phép ghép nhằm giữ đúng một hàng cho mỗi key của A, tổng request field sau join **phải bằng** tổng A (trong phạm vi đã xác định và sau loại trừ null theo chính sách).

Nhưng nếu dùng Inner join và B thiếu catalog, tổng giảm 30 là **đúng theo mode** và cần giải thích, không nhất thiết bug.

### 7.2. Tổng trước/sau chỉ hữu ích khi có cùng phạm vi

Đừng so:

- A là `requests/s` ở thời điểm 10:00.
- Output có 60 mẫu/minute rồi SUM dọc toàn time range.
- Hoặc A count trong 15 phút, B rate tính trên 5 phút.

Tổng của **rate samples qua thời gian** không trực tiếp là số requests; phải có phép tích phân/`increase` phù hợp và hiểu cách nội suy counter. Phạm vi, time range, interval và unit phải giống nhau trước khi đối chiếu.

### 7.3. Không cộng p95 hoặc trung bình đơn giản

Giả sử hai regions:

- Region A: 100 requests, p95 = 200 ms.
- Region B: 10.000 requests, p95 = 900 ms.

Không được tính **p95 toàn service = (200 + 900)/2 = 550 ms**. Quantiles không kết hợp tuyến tính như số counts. Cần histogram/quantile sketches có phương pháp aggregate đúng, hoặc raw distributions nếu hệ thống lưu.

Tương tự, không lấy Mean của hai averages nếu mỗi nhóm có số mẫu khác nhau. Muốn average toàn tập cần **tổng và count**, sau đó chia:

\[
\text{mean}=\frac{\sum_i \text{sum}_i}{\sum_i \text{count}_i}
\]

Việc ghép bảng phải giữ loại aggregate và trọng số.

### 7.4. Distinct counts không cộng đơn giản

Một user hoặc trace có thể xuất hiện ở nhiều shards/regions. `COUNT(DISTINCT user_id)` theo region không thể cộng thẳng để có global unique users nếu có user trải nhiều regions.

Kiểm tra phải dùng đúng nguồn distinct/global hoặc phương pháp sketch được thiết kế; một phép Merge không tự loại duplicate entity toàn cục.

### 7.5. Tolerance khi so số thực

Prometheus `rate`, SQL floating point và transformations có thể khác nhau chút ít vì rounding/step/ước lượng.

Thay vì yêu cầu tuyệt đối `A===B`, có thể định nghĩa:

\[
|A-B| \le \epsilon_{\text{abs}}+\epsilon_{\text{rel}}\cdot \max(|A|,|B|)
\]

Ví dụ chọn tolerance theo yêu cầu nghiệp vụ và độ chính xác công cụ; không dùng tolerance lớn đến mức che lỗi nhân hai/ba lần. **Sai khác 100% do join duplicates không phải “lỗi làm tròn”.**

---

## 8. Kiểm tra thời gian: ghép điểm cùng giờ chưa chắc cùng quan sát

### 8.1. Time key phải là instant thật

Hai chuỗi:

```text
2026-12-08T03:10:05Z
2026-12-08T10:10:05+07:00
```

biểu diễn cùng instant. Nếu một cột Time bị parse như chuỗi thiếu timezone hoặc epoch sai scale, join theo Time có thể mất cặp dù sự kiện nguồn cùng thời điểm.

Cần kiểm tra:

1. Timestamp type **Time** hay String?
2. Timezone/offset gốc?
3. Epoch seconds, milliseconds, microseconds hay nanoseconds?
4. Độ chính xác timestamps?
5. Có dùng bucket rounding/truncation không?

### 8.2. Step lệch 30 giây làm Inner join rỗng

Query A:

| Time | requests/s |
| --- | ---: |
| 10:00:00 | 120 |
| 10:01:00 | 130 |
| 10:02:00 | 125 |

Query B:

| Time | errors/s |
| --- | ---: |
| 10:00:30 | 3 |
| 10:01:30 | 4 |
| 10:02:30 | 2 |

Nếu join bằng **equality của Time**, các timestamps không trùng. Inner join có thể trả **0 rows**. Outer join có thể giữ sáu thời điểm, mỗi hàng có một field null.

Không coi `10:00:00` và `10:00:30` là cùng một điểm chỉ vì “cách nhau ít”. Cần định nghĩa resampling/bucket và ý nghĩa phép đo.

### 8.3. Rate window khác nhau cũng gây sai

`rate(http_requests_total[5m])` và `rate(http_requests_total[1m])` cùng đánh giá lúc 10:00 có thể khác giá trị vì đo trên cửa sổ khác nhau. Join theo Time chỉ chứng minh **evaluation timestamps bằng nhau**, không chứng minh **measurement windows bằng nhau**.

Khi tính ratio, ưu tiên:

- Cùng query step/evaluation time.
- Cùng range window.
- Cùng filters/labels.
- Mẫu số/mẫu tử từ cùng population.

### 8.4. Dữ liệu đến muộn

Loki log event có timestamp 10:00 nhưng được ingest lúc 10:03. Query Prometheus tại 10:01 và query Loki tại 10:05 có thể thấy dữ liệu khác nhau. Một snapshot được refresh khác thời điểm có thể thay số hàng.

Vì vậy:

- Đối chiếu bằng **absolute time range** khi tái hiện incident.
- Ghi thời điểm query, refresh, backend ingestion lag và source retention.
- Không kết luận mất dữ liệu do Join khi thực tế một nguồn chưa hoàn tất ingestion.
- Nếu cần số liệu đã ổn định, có thể dùng time offset/delay theo chính sách, nhưng phải ghi rõ dashboard đang nhìn về quá khứ.

### 8.5. Instant query và mẫu gần nhất

Một Prometheus Instant query ở 10:00 thường đánh giá biểu thức tại thời điểm đó và có thể sử dụng mẫu trước đó trong lookback phù hợp. Hai series xuất hiện ở cùng evaluation timestamp **không nhất thiết đã được scrape cùng mili giây**.

Khi so snapshot, kiểm tra telemetry freshness hoặc last-sample timestamp nếu quyết định vận hành phụ thuộc độ mới. Join không tự phát hiện dữ liệu một bên stale.

### 8.6. Không fill null thành zero chỉ để đường liên tục

Sau Outer join, nếu errors/s thiếu tại 10:01, việc điền 0 có thể khiến ratio giảm giả. `null` là **không có giá trị ghép được**, không phải một quan sát rằng lỗi = 0. Nếu có interpolation hoặc fill policy, mô tả giả định và kiểm chứng rằng dữ liệu có thể suy diễn hợp lệ.

---

## 9. Nguồn dữ liệu và các phép kiểm chứng đặc thù

### 9.1. Prometheus: vector labels quan trọng hơn thứ tự series

Prometheus trả các samples và labels. Ví dụ metric requests và errors theo service:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    service=~"checkout-api|payment-api|catalog-api"
  }[$__rate_interval])
)
```

Errors:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5..",
    service=~"checkout-api|payment-api|catalog-api"
  }[$__rate_interval])
)
```

Đối chiếu:

- Hai kết quả có cùng tập labels `service` không?
- Có series bị thiếu chỉ ở vế errors không?
- Có còn labels `status`, `instance` hoặc `region` ngoài ý muốn không?
- Query A/B dùng cùng `$__rate_interval` và time range không?
- Một series có bị transformation/legend ẩn sau khi query không?
- Một service `up` hoặc scrape health có đang mất không?

### 9.2. Tính ở PromQL nếu muốn tránh join ở UI

Nếu cả hai số liệu cùng nguồn và cùng labels, ratio có thể được tính trực tiếp:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[$__rate_interval])
)
/
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[$__rate_interval])
)
```

Biểu thức trên dựa vào **vector matching theo labels của kết quả**. Hai vế sau aggregation đều theo service. Nhưng vẫn phải kiểm tra:

- Service thiếu series error có thể **không xuất hiện**, không tự ra 0%.
- Denominator bằng 0 không tạo ratio có ý nghĩa.
- Hai vế phải cùng population, cùng filter environment.
- `sum by(service)` bỏ region; nếu muốn per-region, dùng `sum by(service,region)` ở cả hai bên.
- Hệ thống phải có metric và scrape health hợp lệ.

Tính ở PromQL giảm nhu cầu Join UI, **không loại bỏ trách nhiệm QA kết quả**.

### 9.3. Loki: một log line không phải một request

Một LogQL query:

```logql
sum by (service) (
  count_over_time(
    {environment="prod"} |= "timeout" [5m]
  )
)
```

trả **số dòng log khớp filter** trong cửa sổ 5 phút. Nếu một request tạo ba log lines, ba log lines không phải ba requests. Nếu logs bị sampling, một số requests không xuất hiện.

Không ghép count logs với count HTTP requests rồi gọi ratio là “timeout request rate” khi chưa có 1:1 mapping. Nếu mục tiêu chỉ so tương quan, đặt hai series/panels cùng time range và ghi khác biệt đơn vị.

### 9.4. Tempo: trace chứa nhiều spans

Một trace có thể có 20 spans và một log event tương ứng. Join log rows với bảng spans chỉ theo `trace_id` có thể nhân một log thành 20 rows. `COUNT(log_rows)` sau join sẽ tăng, dù log source không đổi.

Nếu mục tiêu là **mở trace để điều tra**, dùng **Data link** từ log row sang Tempo với trace ID nguyên vẹn thường rõ hơn. Nếu muốn thống kê traces, phải xác định **một hàng/trace**, root span, duration hoặc metrics-generator semantics trước khi join.

### 9.5. SQL: kiểm thử khóa và sums ở backend

SQL rất phù hợp để kiểm tra:

- `COUNT(*)` trước/sau.
- `COUNT(DISTINCT key)`.
- `GROUP BY key HAVING COUNT(*) > 1`.
- `LEFT JOIN ... WHERE other.key IS NULL`.
- `SUM(metric)` theo đúng grain.
- Composite join theo nhiều keys.

Nếu dashboard kết hợp Prometheus và SQL, có thể không có một backend duy nhất để kiểm thử mọi thứ. Khi đó, tạo các **bộ dữ liệu nhỏ có kết quả biết trước** trong Grafana, đồng thời đối chiếu mỗi nguồn độc lập ở nơi có quyền.

---

## 10. SQL minh họa: phát hiện unmatched và duplicate keys

Dưới đây là ví dụ PostgreSQL **tự chứa**, dùng `VALUES` tạo dữ liệu giả định để thấy logic kiểm chứng. Nó không đọc hay sửa database production.

### 10.1. Nguồn A/B và full key audit

```sql
WITH
requests(service, request_rate) AS (
  VALUES
    ('checkout-api', 120.0),
    ('payment-api',  80.0),
    ('catalog-api',  30.0)
),
errors(service, error_rate) AS (
  VALUES
    ('payment-api',  8.0),
    ('checkout-api', 3.0),
    ('legacy-api',   1.0)
)
SELECT
  COALESCE(r.service, e.service) AS service,
  r.request_rate,
  e.error_rate,
  CASE
    WHEN r.service IS NULL THEN 'ONLY_ERRORS'
    WHEN e.service IS NULL THEN 'ONLY_REQUESTS'
    ELSE 'MATCHED'
  END AS match_status
FROM requests AS r
FULL OUTER JOIN errors AS e
  ON r.service = e.service
ORDER BY service;
```

Kỳ vọng:

| service | request_rate | error_rate | match_status |
| --- | ---: | ---: | --- |
| catalog-api | 30 | null | ONLY_REQUESTS |
| checkout-api | 120 | 3 | MATCHED |
| legacy-api | null | 1 | ONLY_ERRORS |
| payment-api | 80 | 8 | MATCHED |

**Mục đích:** Không chỉ thấy bảng joined; còn thấy **khóa nào thiếu bên nào**. Chỉ khi các keys duy nhất và join đúng, sums mới nên được kiểm chứng theo trường.

### 10.2. Kiểm tra khóa không duy nhất

```sql
WITH errors(service, status, error_rate) AS (
  VALUES
    ('checkout-api', 500, 1.0),
    ('checkout-api', 502, 2.0),
    ('checkout-api', 503, 3.0),
    ('payment-api',  500, 1.0)
)
SELECT
  service,
  COUNT(*) AS rows_per_service,
  SUM(error_rate) AS error_rate_total
FROM errors
GROUP BY service
HAVING COUNT(*) > 1
ORDER BY rows_per_service DESC;
```

`checkout-api` có **3 rows** theo status. Nếu muốn ghép một hàng/service, B phải **tổng hợp theo service** trước, hoặc phép ghép phải có khóa gồm status phù hợp với A.

### 10.3. Đối chiếu tổng trước/sau

```sql
WITH
requests(service, request_rate) AS (
  VALUES
    ('checkout-api', 120.0),
    ('payment-api',   80.0),
    ('catalog-api',   30.0)
),
errors(service, error_rate) AS (
  VALUES
    ('payment-api', 8.0),
    ('checkout-api', 3.0),
    ('legacy-api', 1.0)
),
joined AS (
  SELECT
    COALESCE(r.service, e.service) AS service,
    r.request_rate,
    e.error_rate
  FROM requests AS r
  FULL OUTER JOIN errors AS e
    ON r.service = e.service
)
SELECT
  (SELECT COUNT(*) FROM requests) AS rows_a,
  (SELECT SUM(request_rate) FROM requests) AS sum_a,
  (SELECT COUNT(*) FROM errors) AS rows_b,
  (SELECT SUM(error_rate) FROM errors) AS sum_b,
  (SELECT COUNT(*) FROM joined) AS rows_joined,
  (SELECT SUM(request_rate) FROM joined) AS sum_a_in_join,
  (SELECT SUM(error_rate) FROM joined) AS sum_b_in_join;
```

Kỳ vọng:

| rows_a | sum_a | rows_b | sum_b | rows_joined | sum_a_in_join | sum_b_in_join |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 230 | 3 | 12 | 4 | 230 | 12 |

**Đây là phép kiểm tra phù hợp khi đầu vào một hàng/key và join không nhân bản.** Không áp nguyên xi cho dữ liệu 1:N hay khi Join có mục tiêu loại keys.

### 10.4. Đếm khóa mà không nhầm null

`COUNT(DISTINCT service)` trong SQL bỏ qua null. Nếu `service` có thể null, điều kiện “rows = distinct keys” cần bổ sung **đếm null keys** và chính sách khóa không hợp lệ.

Một phép kiểm tra đơn giản:

```sql
SELECT
  COUNT(*) AS total_rows,
  COUNT(service) AS non_null_keys,
  COUNT(DISTINCT service) AS distinct_non_null_keys,
  COUNT(*) - COUNT(service) AS null_keys
FROM request_snapshot;
```

Nếu null key tồn tại, không được coi null là một service hợp lệ để tự join tất cả các rows null với nhau. Hãy sửa dữ liệu hoặc loại khỏi phép kiểm chứng có giải thích.

---

## 11. SQL composite keys: kiểm tra theo environment, region và bucket

Giả sử hệ thống có hai môi trường `prod`/`staging`, hai regions và dữ liệu bucket 5 phút. Tên service không đủ để định danh một hàng.

### 11.1. Khóa đúng

Khóa ví dụ:

```text
(environment, service, region, bucket_start)
```

Nếu SQL chỉ join `ON a.service = b.service`, một hàng production có thể ghép với staging, và 10:00 có thể ghép 10:05.

### 11.2. Query minh họa

```sql
SELECT
  a.bucket_start AS "time",
  a.environment,
  a.service,
  a.region,
  a.requests,
  b.errors
FROM request_buckets AS a
LEFT JOIN error_buckets AS b
  ON  a.bucket_start = b.bucket_start
  AND a.environment = b.environment
  AND a.service = b.service
  AND a.region = b.region
WHERE $__timeFilter(a.bucket_start)
ORDER BY a.bucket_start, a.environment, a.service, a.region;
```

Điểm cần kiểm tra:

1. Mỗi bảng có tối đa một hàng theo **toàn bộ composite key** không?
2. `bucket_start` cùng timezone và cùng kích thước bucket?
3. Nếu error bucket thiếu, có `errors=0` do nguồn đã quan sát không hay `NULL` do không có hàng?
4. Có late-arriving rows làm dữ liệu của bucket 10:00 thay đổi sau lần refresh không?
5. Tổng requests từ A có còn bằng tổng requests sau LEFT JOIN không?
6. Nếu không, xem duplicates ở B trước khi gán lỗi cho Grafana.

### 11.3. Một phép kiểm tra uniqueness của composite key

```sql
SELECT
  environment,
  service,
  region,
  bucket_start,
  COUNT(*) AS row_count
FROM error_buckets
GROUP BY
  environment,
  service,
  region,
  bucket_start
HAVING COUNT(*) > 1
ORDER BY row_count DESC;
```

Nếu query này có rows, phải xác định **lỗi dữ liệu** hay một dimension bị bỏ sót (chẳng hạn `status_code`). Không tự chọn `MAX(errors)` để xóa duplicate nếu không biết logic đo lường.

### 11.4. Ratio đúng loại số liệu

Nếu A/B chứa **counts của cùng bucket không chồng lấn**, ratio trong bucket:

\[
\text{error\_ratio}=\frac{\text{errors}}{\text{requests}}
\]

Nếu A/B chứa **rates tính từ counter**, phải dùng công thức theo rates trong cùng cửa sổ và labels. Không trộn count của 5 phút với rate của 1 phút rồi coi ratio có ý nghĩa.

---

## 12. Kiểm tra phép ghép Grafana theo từng transformation

Grafana có thể trả nhiều data frames khác nhau cho cùng query. Để tìm lỗi, so từng bước thay vì chỉ xem bảng cuối.

### 12.1. Luồng kiểm chứng

```mermaid
flowchart TD
  A["Query A và Query B"] --> B["Chụp raw response<br/>rows, labels, keys, units, time"]
  B --> C["Kiểm tra key uniqueness<br/>và grain của mỗi bên"]
  C --> D["Các bước chuẩn hóa<br/>Reduce / Convert / Labels to fields"]
  D --> E["Join / Merge"]
  E --> F["Đối chiếu<br/>key sets + counts + per-key values"]
  F --> G{"Kiểm tra đạt?"}
  G -- "Không" --> H["Dừng tính toán;<br/>sửa key, mode, schema, granularity"]
  H --> D
  G -- "Có" --> I["Add field from calculation"]
  I --> J["Đối chiếu ratio/totals<br/>với query nguồn"]
  J --> K["Display options<br/>và lưu dashboard"]
```

### 12.2. Bước 1 — Query inspector

Ghi:

- Data source UID, refId A/B, query text sau khi variables được nội suy.
- Query Range hay Instant.
- From/to, timezone, step/min interval, sampling/rate window.
- Số frames/series/rows thật.
- Field names, types, labels, timestamps.
- Error của từng query (nếu có).

Nếu Query B trả **403 Forbidden**, không được kết luận “B không có metrics” rồi điền error_rate=0.

### 12.3. Bước 2 — Inspect → Data

Xem dữ liệu bảng/frame. Tùy phiên bản, Inspector có thể hiện **transformed data** hoặc cung cấp tùy chọn xem raw/format. Không khẳng định mọi bảng ở Inspect Data là raw response.

Nếu cần:

1. Tạm vô hiệu hóa transformations liên quan để xem data frames trước.
2. Bật lại từng bước.
3. Ghi count/keys/fields sau mỗi bước.
4. Quan sát bước đầu tiên có biến động không mong muốn.

### 12.4. Bước 3 — Kiểm tra giảm dữ liệu trước Join

Một **Reduce** có thể lấy Last (not null) nhưng:

- Metric A mới lúc 10:05.
- Metric B mới lúc 09:50.

Sau Reduce, cả hai đều còn **một số**; join tạo một hàng có đủ A/B, nhưng ratio sai thời điểm. Cần đối chiếu **last sample timestamp**/freshness, không chỉ số hàng.

### 12.5. Bước 4 — Chỉ bật Join/Merge

Tạm gỡ các bước:

- Add field from calculation.
- Filter data by values.
- Organize fields.
- Value mappings hiển thị.
- Sort/Limit/Top N nếu làm thay đổi tập kết quả.

Kiểm tra bảng ngay sau Join. Khi đúng mới thêm calculation và presentation lại.

### 12.6. Bước 5 — So một khóa biết trước

Lấy `checkout-api` có giá trị nguồn:

```text
A: 120 req/s
B:   3 err/s
```

Sau join, output phải gắn cùng khóa với hai số này. Nếu output là `120 + 8`, đó là cặp của payment-api bị đặt nhầm, dù tổng cả bảng có thể vẫn hợp lý.

### 12.7. Bước 6 — Kiểm tra hiển thị không che lỗi

Một Field override có thể format `0.025` thành **2.5%**, nhưng cũng có thể gắn Unit sai khiến `0.025` hiện **0.025%**. Đối chiếu **raw value sau calculation** và Unit riêng; tránh kết luận chỉ qua màu thresholds/legend.

---

## 13. Kịch bản kiểm thử hồi quy tối thiểu

Một bộ dữ liệu nhỏ có thể phát hiện phần lớn lỗi ghép. Không nhất thiết cần tạo automated test trong module; có thể kiểm tra trên môi trường staging bằng data sources có kiểm soát.

| ID | Kịch bản | Điều cần xác nhận |
| --- | --- | --- |
| T01 | Hai bảng có cùng khóa, cùng thứ tự | Cặp values chính xác |
| T02 | Đảo thứ tự rows của B | Kết quả không đổi theo key |
| T03 | Có khóa chỉ ở A | Inner loại/Outer giữ theo contract |
| T04 | Có khóa chỉ ở B | Outer hoặc audit thấy được |
| T05 | Key null | Không âm thầm ghép null sai |
| T06 | Key khác kiểu String/Number | Không tự coi khác dạng là cùng entity |
| T07 | Cùng service ở hai regions | Không ghép chéo regions |
| T08 | Một phía có duplicate key | Có dấu hiệu cảnh báo/không tin sums |
| T09 | Hai phía đều có duplicate key | Phát hiện N:M và nhân hàng |
| T10 | Một metric có giá trị 0 thật | Giữ 0, không đồng nhất missing |
| T11 | Một metric null hoặc không có series | Không tự hiển thị Healthy |
| T12 | Một datasource query lỗi | Phân biệt error với empty result |
| T13 | Time keys lệch 30 giây | Không ghép giả |
| T14 | Epoch seconds bị đọc là ms | Phát hiện timestamp bất thường |
| T15 | Time range khác/rate window khác | Không tính ratio sai phạm vi |
| T16 | Query trả service mới | Không bị lọc mất bởi matcher cũ |
| T17 | Variable All/multi-select | Keys/cardinality vẫn đúng |
| T18 | Nguồn metric stale | Không coi snapshot cũ là hiện tại |
| T19 | Series bị ẩn bởi legend/transform | So raw data với visualization |
| T20 | Sau import dashboard JSON | Join schema và phép tính vẫn khớp |

### 13.1. Test đảo thứ tự là bài tập quan trọng

Dữ liệu:

A:

| key | a |
| --- | ---: |
| alpha | 10 |
| beta | 20 |

B:

| key | b |
| --- | ---: |
| beta | 200 |
| alpha | 100 |

Nếu phép ghép đúng:

| key | a | b |
| --- | ---: | ---: |
| alpha | 10 | 100 |
| beta | 20 | 200 |

**Thứ tự nguồn không ảnh hưởng mapping**. Một transformation chỉ đặt fields cạnh nhau có thể không thỏa điều kiện này nếu hàng được căn theo vị trí.

### 13.2. Test mất và trùng đồng thời

A có `alpha,beta,gamma`, B có `alpha,beta,beta`. Sau một phép ghép sai, output có thể vẫn ba rows: alpha, beta, beta. `COUNT(*)=3` giống A nhưng:

- gamma đã mất.
- beta lặp.
- `COUNT(DISTINCT key)=2` khác 3.

Đây là lý do không được dùng duy nhất row count làm bằng chứng.

### 13.3. Test sum trước/sau phải gắn grain

Nếu A/B được định nghĩa một hàng/service, SUM hợp lệ có thể kiểm tra khi join 1:1. Nếu A là events/second samples, không dùng SUM qua tất cả timestamps để suy ra tổng requests.

---

## 14. Phát hiện dữ liệu cũ và thiếu telemetry trước khi kết luận lỗi Join

Một join có thể hoàn toàn đúng trên dữ liệu được cấp nhưng dashboard vẫn sai về trạng thái hiện tại.

### 14.1. Stale metric

Một Stat dùng Last (not null) từ dữ liệu cách 30 phút. Bảng join được với inventory và hiển thị service có lỗi thấp. **Vấn đề là độ mới**, không phải key match.

Cần kiểm tra:

- Timestamp của sample gần nhất.
- Scrape/target health.
- Query range, lookback và refresh.
- Có Now delay/time shift riêng panel không?
- Ingestion lag của backend khác nhau không?

### 14.2. Inventory là nguồn kỳ vọng, không phải metric listing

Nếu danh sách service được sinh từ `label_values(http_requests_total,service)` hoặc truy vấn metrics tương đương, một service mất telemetry có thể **biến mất khỏi danh sách nguồn A lẫn B**, khiến Join không bao giờ thấy nó.

Để phát hiện missing services, cần danh sách kỳ vọng từ deployment/service catalog hoặc inventory đáng tin, không chỉ giao của các metrics còn tồn tại.

### 14.3. Missing series ≠ zero error

Một counter lỗi có thể chỉ được khởi tạo khi lỗi đầu tiên xảy ra. Nếu không có series 5xx, có thể:

- Không có lỗi và exporter chưa sinh series.
- Không có traffic.
- Exporter/collector đang lỗi.
- Labels không khớp.
- Mẫu chưa nằm trong time range.

Chỉ sau khi xác nhận telemetry contract và lượng traffic có đủ mới nên quyết định biểu diễn trường hợp thiếu là 0, null hoặc N/A.

### 14.4. No data, null, zero và query error

| Trạng thái | Có nên tự fill 0? | Lý do |
| --- | --- | --- |
| Nguồn trả numeric 0 | Không cần fill | Số 0 đã được quan sát/tính |
| Join có null vì unmatched key | Thường không | Chưa có giá trị đối ứng |
| Query trả empty series | Không mặc định | Có thể metric/filter/retention |
| Query 403/timeout | Không | Không xác nhận được dữ liệu |
| Dữ liệu stale | Không | Giá trị cũ không chứng minh trạng thái mới |
| Business contract quy định missing=0 và có kiểm tra completeness độc lập | Có thể, có chú giải | Cần bằng chứng và chính sách rõ |

---

## 15. Kiểm tra metrics, logs và traces không bị đếm trùng

### 15.1. Từ metrics tới logs

Giả sử Prometheus trả `http_5xx_requests = 12` trong 5 phút, Loki tìm thấy `18` log lines có level error trong cùng 5 phút. Không được kết luận nguồn nào sai chỉ vì 12 khác 18:

- Một request có thể ghi nhiều log lines.
- Một số log errors không phải HTTP response 5xx.
- Một số HTTP 5xx không ghi log.
- Sampling, retries, async errors và retention khác nhau.
- Event time/ingest time có thể lệch.

Cần so **cùng loại đối tượng đếm** nếu muốn định lượng completeness: có thể dùng request ID duy nhất với contract instrumentation, thay vì đòi các counts thô bằng nhau.

### 15.2. Từ logs tới traces

Một log line có `trace_id`, Tempo có 20 spans trong trace đó. Một join theo trace_id sẽ tạo quan hệ 1:N nếu chuyển spans thành bảng; **đếm log rows sau join có nguy cơ tăng 20 lần**.

Một phép kiểm tra hợp lý:

- Đếm **distinct trace_id** trong log rows khi mục tiêu là số traces được tham chiếu.
- Đếm **distinct (trace_id,span_id)** nếu muốn số spans.
- Giữ **log event identity** nếu muốn số log events.
- Kiểm tra sampling: không phải mọi request có một trace trong Tempo.
- Không biến các counts này thành tỷ lệ HTTP lỗi nếu population khác nhau.

### 15.3. Data link thay cho join khi mục tiêu là drill-down

Nếu mục tiêu là “từ một log lỗi mở trace tương ứng”:

1. Giữ trace ID là String, không Convert Number.
2. Tạo data link từ row/field liên quan sang Tempo hoặc Explore phù hợp.
3. Truyền time range/tenant/datasource hợp lệ.
4. Xác minh trace ID lấy từ **đúng hàng được click**.
5. Nếu trace không tồn tại trong kết quả tìm kiếm, điều tra sampling, ingestion, retention và quyền.

Data link rõ nghĩa hơn một bảng join N:M khi không có yêu cầu thực sự phải tính toán trên các spans.

---

## 16. Case study 1 — Dashboard SLO che mất dịch vụ

### 16.1. Hiện tượng

Table SLO hiển thị hai services checkout-api và payment-api. Đội vận hành kỳ vọng có cả catalog-api.

Query A trả requests/s cho cả ba, Query B chỉ trả error rates cho hai services đầu. Dashboard dùng Inner join.

### 16.2. Điều tra theo bằng chứng

1. Ghi time range và selectors của A/B.
2. Inspect raw Query A: **3 services**.
3. Inspect raw Query B: **2 services**.
4. Xem Join mode: **Inner** theo service.
5. Đối chiếu output: **2 services**, bằng giao.
6. Kết luận: **catalog-api bị loại do join mode**, không có bằng chứng service ngừng chạy.
7. Kiểm tra B vì sao thiếu: no errors metric, scrape missing, query label filter hay ingestion.

### 16.3. Cách sửa theo mục tiêu

Nếu dashboard cần liệt kê mọi service:

- Dùng inventory/expected services rõ nguồn.
- Chọn phép ghép giữ unmatched keys theo khả năng hiện có hoặc backend LEFT JOIN.
- Hiển thị null có ý nghĩa, phân biệt với error ratio 0.
- Thêm completeness/freshness panel.
- Thử một service mất metrics có chủ đích.

Nếu dashboard chỉ muốn services đủ hai metrics, Inner có thể giữ, nhưng phải đổi title/description để không tuyên bố “tất cả production services”.

---

## 17. Case study 2 — HTTP request total tăng sau join

### 17.1. Hiện tượng

Prometheus request rate của checkout-api là **100 req/s**. Bảng dashboard sau join báo **300 req/s**. Không có deploy hay tăng traffic tương ứng.

### 17.2. Phát hiện nhân bản

Query A trả hai pods 40 và 60 req/s. Query B trả ba HTTP status codes với 1, 2 và 3 err/s. Phép ghép theo `service` có quan hệ N:M.

So sánh:

| Đại lượng | Nguồn | Sau một phép N:M kiểu SQL |
| --- | ---: | ---: |
| Request rate | 100 | 300 |
| Error rate | 6 | 12 |
| Error ratio đúng | 6% | Bị biến thành 4% nếu lấy 12/300 |

### 17.3. Khắc phục

1. Tạm bỏ calculation và kiểm tra các rows sau Join.
2. Kiểm tra uniqueness theo `service` ở cả hai nguồn.
3. Tổng hợp A theo service: `40+60=100`.
4. Tổng hợp B theo service: `1+2+3=6`.
5. Join lại một hàng/service.
6. Kiểm tra bất biến: requests 100, errors 6.
7. Tính ratio 6% và so với PromQL độc lập.

### 17.4. Bài học

**Không thể sửa lỗi join bằng cách đổi Unit, Decimals hoặc Thresholds.** Phải sửa grain/khóa hoặc chuyển phép tính xuống nguồn.

---

## 18. Case study 3 — Bảng lỗi ghép theo Time nhưng không có điểm

### 18.1. Bối cảnh

Metric requests từ Prometheus đánh giá mỗi phút đúng giây 00. Metrics khác từ một datasource chạy lệch giây 30. Query A/B đều trả 60 points, nhưng Inner join theo Time cho gần 0 rows.

### 18.2. Chẩn đoán

- Inspect raw timestamps A/B.
- Xác định timezone và Time type.
- Xem step/min interval, Range vs Instant, rate window.
- So sánh evaluation timestamps với event timestamps.
- Kiểm tra có bị convert epoch seconds như milliseconds không.
- Không thêm fill 0 ngay để tạo đồ thị.

### 18.3. Giải pháp

Nếu cả hai metrics biểu diễn HTTP requests cùng backend, cân nhắc tính ratio trong PromQL với labels và window đúng. Nếu hai backends độc lập, phải định nghĩa **bucket alignment/resampling policy** có căn cứ hoặc hiển thị hai series riêng; không join theo thứ tự dòng.

### 18.4. Bài học

**Hai tập 60 điểm không tạo ra 60 cặp hợp lệ nếu timestamps khác nhau.** Row count trước join không xác nhận time alignment.

---

## 19. Case study 4 — Loki logs bị nhân khi ghép với spans

### 19.1. Bối cảnh

Bảng log có 5 error events, trong đó hai events chia sẻ một trace ID. Bảng spans có 12 spans của trace đó. Người biên soạn ghép theo trace_id rồi dùng COUNT(*) trên kết quả để báo “số lỗi”.

### 19.2. Nguy cơ

Các log events cùng trace có thể nhân theo số spans. COUNT(*) sau join đo **số cặp log×span** (trong mô hình join tương đương SQL), không còn đo số log events.

### 19.3. Kiểm chứng

1. Đếm events gốc theo event ID/row identity.
2. Đếm spans gốc theo `(trace_id,span_id)`.
3. Đếm kết quả sau join.
4. So số events distinct trước/sau.
5. Nếu chỉ cần điều tra, thay join bằng Data link.
6. Nếu cần trace-level summary, tổng hợp spans thành một hàng/trace với định nghĩa rõ trước khi ghép.

### 19.4. Bài học

**Có chung trace ID không có nghĩa mọi log và span là một đối tượng đếm.**

---

## 20. Case study 5 — Sai kết luận dù tổng trước/sau bằng nhau

### 20.1. Dữ liệu nguồn

A có 3 services:

| service | requests |
| --- | ---: |
| alpha | 10 |
| beta | 20 |
| gamma | 30 |

Tổng A = **60**.

Sau một loạt transformations, Table cuối:

| service | requests |
| --- | ---: |
| alpha | 10 |
| beta | 20 |
| beta | 30 |

Tổng sau = **60**, số hàng vẫn = **3**.

### 20.2. Kiểm tra thất bại nào?

- Tổng trước/sau: PASS giả.
- Row count: PASS giả.
- Distinct keys: **2 khác 3** → FAIL.
- Key set: thiếu `gamma`, trùng `beta` → FAIL.
- Per-key value: beta có hai values, không còn hợp đồng một hàng/service → FAIL.

### 20.3. Kết luận

**Bất biến tổng chỉ là một lớp kiểm tra.** Để phát hiện mất và trùng đồng thời, phải so set keys, multiplicity và giá trị theo từng key.

---

## 21. Chuẩn hóa phép đo trước khi xác nhận bảng tính

### 21.1. Requests/s khác requests

`rate(http_requests_total[5m])` trả requests/second; `increase(http_requests_total[5m])` trả mức tăng ước lượng trong cửa sổ 5 phút. Không ghép và cộng chúng như cùng đơn vị.

### 21.2. Error ratio là fraction hay percent?

Nếu `errors_per_second=3` và `requests_per_second=120`:

\[
\text{error ratio}=3/120=0.025=2.5\%
\]

Ở Grafana:

- Raw `0.025` → Unit **Percent (0.0–1.0)**.
- Raw `2.5` sau nhân `100` → Unit **Percent (0–100)**.

Sai Unit có thể làm số sau join **trông sai dù phép tính đúng**, hoặc ngược lại che kết quả bất hợp lý.

### 21.3. Cùng service nhưng khác environment

`checkout-api` ở prod và staging là **hai đối tượng khác phạm vi**, ngay cả khi tên service giống nhau. Nếu Query A dùng `environment=prod` và B vô tình dùng staging, join theo service vẫn thành công mà ratio hoàn toàn vô nghĩa.

Luôn kiểm tra query selectors sau khi variables được nội suy trong Query inspector.

### 21.4. Missing B và kết quả tính tỷ lệ

Nếu A có requests 120, B không có error series:

- Không kết luận lỗi = 0.
- Kiểm tra exporter có khởi tạo error counter bằng 0 không.
- Kiểm tra `up` và telemetry completeness.
- Nếu nghiệp vụ chấp nhận fallback có điều kiện, ghi rõ điều kiện để không che mất dữ liệu.

---

## 22. Bộ quy tắc xác nhận theo cấp độ

### 22.1. Cấp 1 — Schema

- Field names tồn tại, types đúng.
- Key không null ngoài phạm vi cho phép.
- Values và units hợp đồng rõ.
- Query A/B không lỗi.
- Time range và selectors phù hợp.

**Nếu thất bại:** Không thực hiện join.

### 22.2. Cấp 2 — Key integrity

- Khóa đúng grain.
- Không có duplicates ngoài ý định.
- Các tập unmatched keys được biết.
- Không ghép chéo environment/region/time.

**Nếu thất bại:** Dừng lại; sửa key/aggregation trước.

### 22.3. Cấp 3 — Cardinality

- Số rows output đúng theo join mode và quan hệ đã định.
- Không có nhân 1:N/N:M làm sai counts.
- Test duplicate và missing keys.

**Nếu thất bại:** Không tin bất kỳ tổng/ratio nào sau join.

### 22.4. Cấp 4 — Numeric integrity

- Giá trị theo key được giữ đúng.
- Tổng additive được bảo toàn trong phạm vi mà phép ghép phải bảo toàn.
- Không cộng p95/unique counts/averages sai.
- Tỷ lệ có mẫu số và unit đúng.

**Nếu thất bại:** Sửa calculation, scope hoặc xử lý null.

### 22.5. Cấp 5 — Observability và presentation

- Timestamp freshness đúng.
- No data khác zero/null/stale/error.
- Legend/filters/field overrides không che trường quan trọng.
- Panel title/description nêu tập khóa và join mode.
- Data links truyền service/trace/time đúng.
- Quyền truy cập dữ liệu nguồn được kiểm tra.

**Nếu thất bại:** Dashboard chưa sẵn sàng cho vận hành dù kỹ thuật join đã chạy.

---

## 23. Thiết kế một bảng đối chiếu đáng tin

Thay vì chỉ hiển thị bảng cuối, một panel kiểm tra có thể gồm các cột:

| service | in_requests | in_errors | requests/s | errors/s | ratio | validation |
| --- | --- | --- | ---: | ---: | ---: | --- |
| checkout-api | yes | yes | 120 | 3 | 2.5% | MATCHED |
| payment-api | yes | yes | 80 | 8 | 10% | MATCHED |
| catalog-api | yes | no | 30 | null | N/A | MISSING_ERRORS |
| legacy-api | no | yes | null | 1 | N/A | MISSING_REQUESTS |

**Các cột `in_requests/in_errors` là cách biểu diễn khái niệm**, không phải do Grafana tự sinh bất kể transformation. Cần query/backend logic hoặc phép tính dữ liệu phù hợp.

### 23.1. Giá trị “missing” phải nhìn thấy được

Đừng map null thành “Healthy”. Một màu xanh khi không có metric sẽ làm đội vận hành bỏ qua thiếu telemetry.

Thử các trạng thái:

- MATCHED.
- ONLY_A.
- ONLY_B.
- DUPLICATE_KEY.
- STALE.
- QUERY_ERROR.
- INVALID_UNIT/TIME.

Không phải mọi trạng thái có thể suy ra chỉ từ một phép join. Query errors và freshness cần thông tin bổ sung.

### 23.2. Kiểm tra với inventory

Nếu muốn biết **tất cả services kỳ vọng**, nên có nguồn inventory hoặc deployment metadata. Bảng chỉ dựa trên metrics hiện có sẽ bỏ sót service đã mất cả requests lẫn errors, bất kể Inner hay Outer join giữa hai metric sets.

### 23.3. Dùng nhiều panels nếu một bảng quá phức tạp

Một bố cục hữu ích:

- **Panel A:** Requests và Errors (time series) theo service.
- **Panel B:** Error ratio với null/No Data policy rõ.
- **Panel C:** Inventory vs metric presence.
- **Panel D:** Bảng đối chiếu keys/cardinality trong khi debug.
- **Panel E:** Logs/trace links cho sự cố cụ thể.

Không ép mọi signals, owners, logs và spans vào cùng Table nếu cardinality và quyền khó kiểm soát.

---

## 24. Thực hành có hướng dẫn

### Thực hành 1 — Kiểm tra phép ghép 1:1

**Đầu vào:**

A: `alpha→10`, `beta→20`.
B: `beta→200`, `alpha→100`.

**Yêu cầu:**

1. Xác định khóa.
2. Đảo thứ tự B.
3. Dùng Join by field theo key.
4. Xác nhận alpha đi với 100, beta đi với 200.
5. So row count và distinct-key count.
6. Tính `b/a` và kiểm tra bằng tay: alpha=10, beta=10.

**Tiêu chí đạt:** Không phụ thuộc thứ tự nguồn, mỗi key đúng một dòng.

### Thực hành 2 — Phát hiện unmatched

**Đầu vào:** Ví dụ xuyên suốt ba services A/B và legacy-api.

**Yêu cầu:**

1. Tính giao/hợp hai tập khóa.
2. Thử Inner join.
3. Thử Outer tabular nếu phiên bản hỗ trợ.
4. Ghi các keys mất ở mỗi mode.
5. So `SUM(request_rate)`/`SUM(error_rate)` trong đúng phạm vi.
6. Giải thích vì sao catalog null không tự là 0%.

**Tiêu chí đạt:** Báo đúng **catalog chỉ A, legacy chỉ B**, không gọi đó là lỗi backend khi chưa có bằng chứng.

### Thực hành 3 — Phát hiện N:M

**Đầu vào:** Hai pods với requests 40+60, ba status errors 1+2+3.

**Yêu cầu:**

1. Ghi grain mỗi nguồn.
2. Xác định khóa service không duy nhất.
3. Dự đoán tối đa số cặp của SQL-style join: 6.
4. Quan sát output transformation trong Grafana thực, không giả định.
5. So totals với nguồn.
6. Tổng hợp mỗi bên về service rồi join lại.
7. Xác minh ratio đúng 6%.

**Tiêu chí đạt:** Không gọi 300 req/s là lượng traffic thật chỉ vì Table có sáu rows.

### Thực hành 4 — Kiểm tra time alignment

**Đầu vào:** A có timestamps giây 00, B có timestamps giây 30.

**Yêu cầu:**

1. Thử join theo Time.
2. Kiểm tra số hàng và null.
3. Ghi step, range window, timezone của hai queries.
4. Đề xuất chính sách bucket chung hoặc tính tại backend.
5. Không fill 0 tùy tiện.

**Tiêu chí đạt:** Giải thích được vì sao các timestamps gần nhau không tự tạo cặp hợp lệ.

### Thực hành 5 — SQL composite key

**Đầu vào:** Buckets theo `(environment,service,region,bucket_start)`.

**Yêu cầu:**

1. Join chỉ theo service và quan sát số hàng.
2. Join theo đầy đủ composite key.
3. Kiểm tra uniqueness mỗi bên.
4. Đối chiếu sums của trường additive.
5. Thử B bị thiếu một bucket.
6. Giữ null với ý nghĩa không có dữ liệu khớp.

**Tiêu chí đạt:** Không ghép production với staging hoặc bucket 10:00 với 10:05.

### Thực hành 6 — Logs và Tempo

**Đầu vào:** Một log event có trace_id, một trace có nhiều spans.

**Yêu cầu:**

1. Đếm log events trước khi ghép.
2. Dự đoán nguy cơ nhân rows sau join trace_id.
3. Giữ `trace_id` là String.
4. Thử Data link mở Tempo thay cho full join.
5. Kiểm tra link theo đúng hàng, time range và tenant.
6. Mô tả sampling/retention có thể làm trace không tìm thấy.

**Tiêu chí đạt:** Không coi một span là một request/log event và không nhân lỗi theo số spans.

---

## 25. Bảng chẩn đoán lỗi phổ biến

| Triệu chứng | Nguyên nhân có thể | Bằng chứng cần thu | Hướng xử lý |
| --- | --- | --- | --- |
| Một service biến mất | Inner join loại unmatched key | Tập khóa A/B/output | Chọn mode hoặc thiết kế coverage đúng |
| Tổng tăng gấp đôi | Duplicate key phía bên kia | COUNT per key, sum trước/sau | Aggregate/khóa đầy đủ |
| Tổng giữ nguyên nhưng sai service | Misaligned rows hoặc mất+trùng | Key sets, per-key values | Join theo khóa thực |
| Ratio bất thường | Numerator/denominator khác grain | Labels, windows, units | Đồng bộ population |
| Table có nhiều null | Outer join với unmatched/timestamps khác | Query response, keys, Time | Điều tra missing/alignment |
| Không có rows sau join Time | Time step/offset không khớp | Sample timestamps | Align có căn cứ hoặc tách panels |
| Service đã mất scrape nhưng bảng vẫn “Healthy” | Null→0, fallback hoặc nguồn inventory động | Scrape health, raw series | Tách telemetry coverage |
| Metrics từ staging ghép vào prod | Khóa thiếu environment | Query selectors và scope | Thêm environment vào key/filter |
| SQL join nhân rows khi thêm status | `service` không unique | GROUP BY key HAVING COUNT>1 | Tổng hợp hoặc composite key |
| Query lỗi 403 nhưng ô hiển thị 0 | Query error bị hiểu là missing/zero | Inspector error | Sửa quyền theo policy |
| Tempo link mở trace sai | Trace ID lấy từ row khác hoặc bị biến đổi | Row data, link preview | Giữ String ID, link đúng context |
| Log lines nhiều hơn requests | Đơn vị quan sát khác nhau | Event/request IDs, sampling | Không chia trực tiếp |
| Một nguồn chậm hơn nguồn kia | Late ingestion/retention | Event time vs ingest time | Dùng cùng range hoặc delay |
| Grafana Import xong join sai | Alias/refId/transform schema thay | JSON diff, Inspect Data | Cập nhật và test staging |
| Đổi variables làm nhân nhiều rows | All/multi tăng grain | Key count, query labels | Giữ grain, tổng hợp đúng |
| Field `Value` bị dùng làm khóa | Tên chung nhưng khác nghĩa | Schema/aliases | Đổi field names, chọn key thật |
| SUM p95 giữa regions | Quantile không additive | Metric definition | Gộp histogram/đúng thuật toán |
| COUNT distinct không bảo toàn | Entity có mặt ở nhiều partitions | Global ID set | Không cộng distinct counts |
| Table chỉ hiện Top 10 | Filter/Limit sau Join | Transform chain | Title rõ “Top 10”, có detail link |
| Values không hiện vì cột bị ẩn | Organize/Filter field | Raw vs transformed data | Kiểm tra visibility, không kết luận missing |

---

## 26. Câu hỏi tự kiểm tra

### Câu 1 — Giao và hợp

A có `checkout,payment,catalog`; B có `checkout,payment,legacy`.

**Hỏi:** Giao/hợp có bao nhiêu keys? Inner/Outer tương ứng giữ những gì?

### Câu 2 — Kiểm tra tổng

Nguồn A có tổng 230 req/s. Sau Inner join chỉ còn 200 req/s.

**Hỏi:** Có phải bug Grafana không? Cần xem điều gì?

### Câu 3 — Null

Catalog-api có request_rate=30 nhưng không có error_rate row.

**Hỏi:** Có thể tính error ratio=0% không?

### Câu 4 — Đảo thứ tự

Hai queries cùng hai rows, nhưng B trả services theo thứ tự ngược A.

**Hỏi:** Làm sao phát hiện một phép ghép theo vị trí?

### Câu 5 — N:M

A có hai rows theo pod, B có ba rows theo status, cả hai cùng service.

**Hỏi:** SQL-style join trên service có thể sinh bao nhiêu cặp? Vì sao SUM sau join nguy hiểm?

### Câu 6 — Ratio sai

A total 100 req/s, B total 6 err/s. Một join nhân thành A=300, B=12.

**Hỏi:** Ratio sau join và ratio đúng bằng bao nhiêu?

### Câu 7 — Khóa nhiều trường

Một service có hai regions và hai environments.

**Hỏi:** Chỉ join theo service có đủ không? Cần bổ sung gì?

### Câu 8 — Null keys

Bảng A có hai rows `service=NULL`.

**Hỏi:** Chúng có đại diện cho cùng một service không? Có được tự cho chúng match không?

### Câu 9 — Time mismatch

A đánh giá ở 10:00:00, B ở 10:00:30.

**Hỏi:** Có nên inner join theo Time rồi fill null 0 nếu không khớp không?

### Câu 10 — Rate window

A dùng `rate(...[5m])`, B dùng `rate(...[1m])`.

**Hỏi:** Join theo cùng Time có đủ để tính ratio tương đương không?

### Câu 11 — Distinct count

A có 3 rows; output cũng có 3 rows nhưng `gamma` mất và `beta` lặp.

**Hỏi:** Vì sao row count không đủ? Cần ít nhất các kiểm tra nào?

### Câu 12 — Percent

Checkout có 3 errors/s trên 120 requests/s.

**Hỏi:** Fraction, percent và Unit Grafana thích hợp là gì?

### Câu 13 — Empty series

Counter HTTP lỗi của service chưa bao giờ được khởi tạo khi số lỗi bằng 0.

**Hỏi:** Bên B thiếu series có đồng nghĩa B trả số 0 không?

### Câu 14 — PromQL labels

Numerator dùng `sum by(service,status)`, denominator dùng `sum by(service)`.

**Hỏi:** Có thể tự mong vector matching cho một tỷ lệ/service chính xác không?

### Câu 15 — Inventory

Một service ngừng scrape và biến mất khỏi cả hai query A/B.

**Hỏi:** Outer join giữa A/B có giúp phát hiện service đó không? Cần thêm nguồn gì?

### Câu 16 — Logs

Loki có 20 log lines timeout, Prometheus có 100 HTTP requests.

**Hỏi:** Có thể gọi 20/100 là 20% requests timeout không?

### Câu 17 — Traces

Một log row có trace chứa 12 spans.

**Hỏi:** Join log với mọi spans theo trace_id có nguy cơ gì?

### Câu 18 — Data freshness

A mới 10:05, B mới 09:50, Reduce đều lấy Last (not null).

**Hỏi:** Join có thể thành công nhưng ratio sai vì sao?

### Câu 19 — Unit

A là requests/s, B là total requests tăng trong 5 phút.

**Hỏi:** Hai giá trị có thể cộng hoặc chia trực tiếp để tính error ratio không?

### Câu 20 — Quantile

Hai regions có p95 lần lượt 200 ms và 900 ms.

**Hỏi:** Có được lấy trung bình hai số để gọi p95 toàn service không?

### Câu 21 — Provisioning

Sau import dashboard JSON, SQL đổi alias `service` thành `app`.

**Hỏi:** Những bước kiểm chứng nào cần thực hiện trước khi công bố bảng?

### Câu 22 — SQL CHECK

Trong bảng errors có ba hàng cùng `service=checkout-api` nhưng mỗi hàng thuộc một `status` khác nhau.

**Hỏi:** `GROUP BY service HAVING COUNT(*)>1` cho biết điều gì? Có nhất thiết dữ liệu nguồn sai không?

### Câu 23 — Inner join đúng nhưng không phù hợp

Dashboard chỉ cần bảng “services có đủ requests/errors metrics”. Một service thiếu metric lỗi nên bị Inner join loại.

**Hỏi:** Cách viết title/description nào minh bạch hơn “All services health”?

### Câu 24 — Bằng chứng kết luận

Dashboard kết quả giảm số hàng từ 20 xuống 12 sau Merge, nhưng Query inspector cho thấy nguồn A/B đều không lỗi.

**Hỏi:** Có thể kết luận Merge gây mất dữ liệu sai không? Bước tiếp theo là gì?

---

## 27. Đáp án tham khảo

1. Giao **2**: checkout, payment. Hợp **4**: checkout, payment, catalog, legacy. Inner giữ giao; Outer dạng full giữ hợp theo semantics đã kiểm chứng.
2. Không nhất thiết là bug: Inner loại unmatched keys. So `K_A∩K_B`, xác định 30 req/s thuộc service nào và mục tiêu panel có chấp nhận không.
3. **Không tự tính 0%.** Null là thiếu giá trị khớp. Kiểm tra counter initialization, scrape/labels và missing policy.
4. Đảo thứ tự B rồi xác minh **cặp theo key** vẫn đúng. Join theo vị trí sẽ dễ gán nhầm.
5. Có thể có **6 cặp** theo mô hình SQL N:M. Mỗi numeric field có thể bị lặp nhiều lần, làm SUM sai.
6. Sau join `12/300 = 0.04 = 4%`; đúng `6/100 = 0.06 = 6%`.
7. Không đủ. Khóa cần phản ánh **environment + service + region**, thêm Time/bucket nếu mỗi đối tượng có nhiều thời điểm.
8. Không có đủ định danh. Null không tự là một service chung; phải sửa key hoặc có chính sách rõ, không join tùy tiện.
9. Không. Timestamps không bằng nhau, fill 0 dễ làm sai ratio. Cần align step/window hoặc tính tại nguồn.
10. Không đủ. Measurement windows khác nhau, ratio có thể sai thời điểm/cửa sổ. Cần đồng bộ phạm vi.
11. Row count và SUM có thể trùng tình cờ. Kiểm tra **distinct keys, key set differences, duplicate counts và values theo từng key**.
12. `3/120 = 0.025 = 2.5%`. Raw fraction `0.025` dùng **Percent (0.0–1.0)**.
13. Không. Missing series khác số 0; cần contract và health checks trước khi đặt fallback.
14. Không. Hai vế khác grain/labels; tổng hợp về cùng `sum by(service)` hoặc xác định vector matching hợp lệ, kiểm tra missing.
15. Không, vì key không có ở cả A và B nên không có trong hợp hai tập. Cần **inventory/expected services**.
16. Không. Một request có thể có nhiều log lines hoặc không log; sampling/drop và filters khác.
17. Một event có thể bị nhân theo số spans; COUNT logs sau join không còn đại diện logs nguồn. Dùng data links nếu mục tiêu là drill-down.
18. Hai values đến từ thời điểm khác nhau; join theo key không kiểm tra freshness. Cần thời gian mẫu và chính sách age.
19. Không trực tiếp: requests/s và count trong 5 phút khác đơn vị. Chuẩn hóa phép đo/cửa sổ và định nghĩa numerator/denominator.
20. Không. p95 không additive; cần histogram/phương pháp gộp distribution đúng, không mean p95.
21. So raw field names/types, sửa join matcher/aliases, kiểm tra key sets, row counts, null, per-key values và dashboard trong staging.
22. Cho biết `service` **không unique**. Không nhất thiết sai: bảng có grain `(service,status)`. Muốn một hàng/service phải aggregate theo policy.
23. Ví dụ: **“Services with both request and error metrics”**; mô tả rằng unmatched services không xuất hiện và có panel coverage riêng.
24. Chưa đủ. Có thể Merge đúng theo shared fields hoặc mất do transform/filter trước. So key sets, shared fields, uniqueness, counts và output từng bước.

---

## 28. Checklist trước khi lưu dashboard có ghép dữ liệu

- [ ] Đã ghi rõ **mục tiêu phép ghép** và grain của mỗi query.
- [ ] Đã xác định **khóa** đủ phân biệt environment, service, region, instance và Time khi cần.
- [ ] Đã kiểm tra **field type**, alias, labels và định dạng timestamp trước Join/Merge.
- [ ] Đã đếm số rows/series và **distinct keys** của mỗi input.
- [ ] Đã phát hiện duplicate keys và hiểu quan hệ 1:1, 1:N, N:1 hay N:M.
- [ ] Đã so tập **matched, only-A, only-B**.
- [ ] Đã chọn Inner/Outer theo đúng **câu hỏi nghiệp vụ**, không chỉ giao diện thuận tiện.
- [ ] Nếu phải giữ inventory, đã có nguồn **expected services** đáng tin.
- [ ] Đã thử đảo thứ tự rows một input để phát hiện ghép theo vị trí.
- [ ] Đã thử missing keys và duplicate keys của cả hai phía.
- [ ] Đã so **per-key values**, không chỉ SUM/COUNT.
- [ ] Đã kiểm tra total additive **trong đúng phạm vi join phải bảo toàn**.
- [ ] Không SUM/AVG p95, distinct counts hoặc các đại lượng không additive tùy tiện.
- [ ] Không dùng log lines hay spans như request counts khi thiếu mapping.
- [ ] Numerator/denominator của ratio cùng scope, window, labels và unit.
- [ ] Null/missing khác zero; không dùng No value “Healthy” để che thiếu nguồn.
- [ ] Query error/403/timeout được xử lý khác kết quả rỗng.
- [ ] Time fields đúng timezone, epoch unit và step/bucket alignment.
- [ ] Đã kiểm tra dữ liệu đến muộn, sample freshness và Range/Instant.
- [ ] Đã xem raw response qua Query inspector/Explore.
- [ ] Đã so data frames **trước và sau từng transformation**.
- [ ] Sau Join mới thêm calculation, thresholds và Display name.
- [ ] Khi variables thay đổi, joins không ghép chéo environment/region.
- [ ] Khi nguồn trả field mới/alias đổi, matcher không mất hiệu lực âm thầm.
- [ ] Data links sang Loki/Tempo truyền đúng service, trace ID và time range.
- [ ] Quyền data source/tenant được thực thi riêng; transformations không phải security boundary.
- [ ] Dashboard title/description ghi đúng subset, join semantics và missing policy.
- [ ] Có regression tests trong staging trước khi deploy provisioning JSON.
- [ ] Kết luận incident ghi **bằng chứng nguồn, phép ghép và số liệu sau đối chiếu**.

---

## 29. Tổng kết và tài liệu tham khảo

Để tránh mất hoặc đếm trùng sau khi ghép nhiều bảng/chuỗi trong Grafana, cần kiểm chứng **đúng bốn điều**:

1. **Đúng đối tượng:** Khóa ghép có thực sự xác định cùng service, environment, region, time bucket, request hay trace?
2. **Đúng số lượng:** Tập keys sau join có phù hợp mode và mục tiêu? Có duplicate, unmatched hoặc nhân hàng N:M?
3. **Đúng số liệu:** Values theo key và các tổng additive cần bảo toàn có còn đúng? Ratio, p95, distinct counts có được tính theo định nghĩa hợp lệ?
4. **Đúng ngữ cảnh:** Time range/step/window, data freshness, null, No data, query errors và quyền truy cập có được phân biệt?

Một panel kết quả có nhiều cột, màu đẹp và không báo lỗi **không phải bằng chứng dữ liệu đúng**. Hãy bắt đầu từ **query nguồn → data frames → khóa/grain → phép ghép → đối chiếu counts/sets/totals → calculation → visualization**. Khi chưa thể chứng minh một bảng join giữa metrics, logs và traces có cùng grain, cân nhắc panels riêng và **data links** để giữ ngữ nghĩa điều tra.

Tài liệu chính thức để tra cứu theo phiên bản Grafana và các hệ thống liên quan:

- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Join by field](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/#join-by-field)
- [Grafana — Merge series/tables](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/#merge-series-tables)
- [Grafana — Join by labels](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/#join-by-labels)
- [Grafana — Concatenate fields](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/#concatenate-fields)
- [Grafana — Data frames](https://grafana.com/developers/plugin-tools/key-concepts/data-frames)
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/)
- [Grafana — Data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/)
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
- [Prometheus — Operators and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
- [PostgreSQL — Table expressions and joins](https://www.postgresql.org/docs/current/queries-table-expressions.html)
