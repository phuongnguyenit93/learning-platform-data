# Chọn, sắp xếp, ẩn và đổi tên trường

Một bảng Grafana cho người trực vận hành đang hiển thị các cột `Time`, `service`, `environment`, `requests_per_second`, `http_5xx_ratio`, `trace_id` và `debug_payload`. Khi điều tra sự cố, người trực muốn đọc ngay **dịch vụ nào có tỷ lệ lỗi cao nhất**, giữ nguyên khả năng mở trace từ một hàng và tránh nhìn những cột kỹ thuật không cần thiết.

Bài toán tưởng đơn giản: chọn các trường cần thiết, sắp xếp, ẩn và đổi tên chúng. Nhưng nếu áp dụng sai transformation, người xây dashboard có thể:

- Ẩn hoặc loại bỏ cột `Time` trước khi vẽ **Time series**.
- Đổi thứ tự **hàng** thay vì thứ tự **cột**.
- Loại `trace_id` mà **data link tới Tempo** đang cần.
- Dùng regex rộng, vô tình chọn cả các trường xuất hiện sau này.
- Đổi tên trường nhưng không cập nhật **field override** theo tên cũ.
- Giữ những số có vẻ hợp lý nhưng thuộc **dịch vụ hoặc môi trường khác**.

Đây là bài trong chương **Biến đổi dữ liệu** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Trong module, người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** nhằm phân tích sự cố hệ thống.

**Mục tiêu của bài:** thao tác chính xác trên **trường (field/cột)** của data frame sau khi query, không đánh đổi ý nghĩa dữ liệu hoặc tính truy vết chỉ để bảng trông gọn.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **field**, **row**, **series**, **data frame**, **label** và **display name**.
2. Dùng **Filter fields by name** để chọn những trường cần giữ, bằng danh sách, regex hoặc dashboard variable khi môi trường hỗ trợ.
3. Dùng **Organize fields by name** để **sắp xếp cột, ẩn/hiện cột và đổi tên** trong điều kiện đầu vào phù hợp.
4. Phân biệt **thứ tự cột** với **thứ tự hàng**: dùng **Sort by** cho hàng theo giá trị của field.
5. Dùng **Rename by regex** để đổi tên nhất quán, có kiểm thử va chạm, lỗi regex và tên mới làm mất matcher.
6. Hiểu tác động của thứ tự transformations, đặc biệt khi kết hợp **Labels to fields, Join by field, Reduce, Organize**.
7. Giữ đúng **unit, thresholds, value mappings, data links và khóa định danh** khi đổi tên hoặc ẩn trường.
8. Kiểm tra sự khác nhau giữa **chỉ ẩn trên giao diện**, **loại trường trong dữ liệu panel** và **không truy vấn trường từ backend**.
9. Nghiệm thu bằng **Explore, Query inspector, Inspect → Data**, Save/reload và provisioning.

## 2. Trường dữ liệu trong Grafana là gì?

Grafana nhận kết quả truy vấn dưới dạng một hoặc nhiều **data frames**. Mỗi frame chứa các **fields** có tên, kiểu và dãy giá trị; các field có thể có **labels, metadata, unit/config**.

Ví dụ một data frame dạng Table:

| Time | service | environment | rps | error_ratio_pct | trace_id |
|---|---|---|---:|---:|---|
| 10:00 | checkout | production | 120 | 2,0 | abcd01 |
| 10:00 | payment | production | 80 | 0,5 | efgh02 |
| 10:01 | checkout | production | 130 | 3,0 | abcd03 |

**Trường** là các cột `Time`, `service`, `environment`, `rps`, `error_ratio_pct` và `trace_id`. **Hàng** là những bản ghi ở một thời điểm/đối tượng.

Một query Prometheus Time series có thể có data shape khác:

```text
Frame/series A
  Field: Time
  Field: Value, labels={service="checkout"}

Frame/series B
  Field: Time
  Field: Value, labels={service="payment"}
```

Lúc này bạn có thể thấy nhiều series cùng field name `Value` nhưng khác **labels**. Nếu dùng Filter fields by name với tên `Value`, chưa chắc đã chọn riêng checkout. Cần xem data frame cuối, sau đó chọn cách biến đổi/định danh phù hợp.

### 2.1. Kiểu field và ý nghĩa dữ liệu

| Field | Kiểu thường gặp | Ngữ nghĩa | Rủi ro khi chọn/ẩn/đổi tên |
|---|---|---|---|
| `Time` | time | Mốc quan sát | Loại đi có thể làm Time series không vẽ được |
| `service` | string/label | Tên dịch vụ | Bỏ đi khiến không phân biệt các dịch vụ |
| `rps` | number | Requests/second | Đổi thành `Requests` có thể làm người đọc nghĩ là tổng số |
| `error_ratio_pct` | number | Tỷ lệ lỗi theo dải 0–100 | Đổi unit Percent (0–1) sẽ sai 100 lần |
| `latency_seconds` | number | Thời lượng giây | Chỉ đổi tên thành `latency_ms` không đổi số sang ms |
| `status` | string/number | Mã HTTP hoặc trạng thái sức khỏe | Mapping cần đúng kiểu/ý nghĩa |
| `trace_id` | string | Định danh trace | Không được convert sang number hoặc làm mất khi cần link |
| `debug_payload` | string | Trường kỹ thuật có thể nhạy cảm | Ẩn trên panel **không** thay thế phân quyền backend |

### 2.2. Câu hỏi trước khi thao tác

Trước khi chọn các trường cần hiển thị, hãy xác định:

- **Người trực cần quyết định gì?** Xem tổng quan service, xếp hạng lỗi, tìm log cụ thể hay mở trace?
- **Mỗi hàng đại diện cho gì?** Một service tại thời điểm, một pod, một log line hay một lần gọi?
- **Khóa nhận dạng nào cần giữ?** `Time`, `service`, `cluster`, `tenant`, `trace_id`.
- **Đại lượng nào có đơn vị?** requests/s, log lines/5m, seconds, bytes, percentage.
- **Những field nào dùng cho link/override?** Có field không muốn người xem thấy nhưng vẫn phải có trong pipeline không?
- **Panel cuối thuộc loại nào?** Table, Time series, Stat, Logs, Trace hay State timeline?

Không có “bộ cột mặc định tốt cho mọi panel”. Một trường kỹ thuật có thể thừa trên bảng tổng quan nhưng thiết yếu khi drill-down.

## 3. Bốn thao tác khác nhau — đừng dùng lẫn

| Yêu cầu | Transformation thường phù hợp | Thay đổi chính |
|---|---|---|
| Chỉ **giữ** một tập field từ query | **Filter fields by name** | Chọn các trường trong dữ liệu được chuyển tới bước tiếp |
| **Đổi thứ tự cột**, ẩn/hiện, rename bằng tay | **Organize fields by name** | Tổ chức các trường của tập dữ liệu tương thích |
| Đổi tên nhiều field bằng quy tắc | **Rename by regex** | Thay một phần/toàn bộ tên field khớp regex |
| **Sắp xếp hàng** theo giá trị field | **Sort by** | Đổi thứ tự các bản ghi dựa trên field được chọn |

Ngoài ra:

- **Filter data by values** lọc **các hàng** theo điều kiện (ví dụ `error_ratio_pct > 2`), không phải danh sách cột.
- **Filter data by query refId** có thể lọc **kết quả của queries A/B**, không phải chọn cột theo tên.
- **Field override** quyết định unit, màu, threshold, display name hoặc cách ẩn trong visualization cụ thể; không tương đương transformation làm đổi data frame.
- **Query-side projection** như SQL `SELECT service, rps` hoặc PromQL aggregation có thể loại dữ liệu ngay từ backend, không phải từ bước transform của Grafana.

### 3.1. Minh họa bằng một bảng đầu vào

```text
Input:
Time   service   rps   error_pct   trace_id
10:00  checkout  120   2.0         id-1
10:00  payment    80   0.5         id-2
10:01  checkout  130   3.0         id-3

A. Filter fields by name:
   service | rps | error_pct
   (trace_id và Time không còn trong dữ liệu đi tiếp)

B. Organize fields by name:
   service | error_pct | rps | trace_id | Time
   (đổi vị trí cột; có thể ẩn cột không cần xem)

C. Rename by regex:
   error_pct -> "HTTP 5xx (%)"
   (giá trị của field không đổi)

D. Sort by error_pct giảm dần:
   10:01 checkout 3.0
   10:00 checkout 2.0
   10:00 payment  0.5
   (thứ tự hàng đổi; thứ tự cột không nhất thiết đổi)
```

**Kiểm tra quan trọng:** Sort by chỉ đổi **thứ tự hàng** của từng frame theo field, còn Organize fields sắp xếp **thứ tự cột/field**. Dù tên giao diện đều có từ “Sort”, mục tiêu khác nhau.

## 4. Filter fields by name — chọn đúng trường cần giữ

Grafana cho phép Filter fields by name theo **tên trường**, với các cách chọn như **regex**, **chọn bằng tay** và **dashboard variable** theo tính năng phiên bản đang dùng.

### 4.1. Chọn field bằng danh sách

Giả sử Table đang có:

| Time | service | rps | error_pct | latency_p95_seconds | trace_id | internal_debug |
|---|---|---:|---:|---:|---|---|
| 10:00 | checkout | 120 | 2,0 | 0,35 | abcd01 | ... |

Nếu panel dành cho quan sát lỗi tổng quan, có thể chỉ chọn:

```text
Time
service
rps
error_pct
latency_p95_seconds
```

Những field không nằm trong lựa chọn sẽ **không còn được truyền tiếp như cột của output transform này**. Điều đó có thể hữu ích để đơn giản hóa bảng, nhưng có thể phá một data link cần `trace_id`.

**Nguyên tắc:** chỉ chọn trường khi đã hiểu các bước sau trong pipeline có còn cần những field bị loại không.

### 4.2. Chọn theo regex

Nếu field names tuân thủ quy ước:

```text
checkout_rps
checkout_error_pct
payment_rps
payment_error_pct
checkout_trace_id
```

Một regex để giữ các metric tỷ lệ lỗi:

```regex
^.+_error_pct$
```

Nó có thể chọn `checkout_error_pct` và `payment_error_pct`, nhưng không chọn `checkout_rps` hoặc `checkout_trace_id`.

Regex để giữ cả RPS và error ratio:

```regex
^.+_(rps|error_pct)$
```

Khi dùng regex trong transformation:

1. Kiểm tra field names **đúng như dữ liệu đầu vào transformation**.
2. Dùng `^` và `$` khi muốn khớp toàn bộ tên.
3. Thử ít nhất một field **phải được giữ** và một field **không được giữ**.
4. Kiểm tra regex có vô tình loại `Time`, `service` hoặc khóa cần join hay không.
5. Nếu dùng lựa chọn bằng tay cùng regex, nhớ rằng **các field khớp regex vẫn được include** theo quy tắc mà phiên bản hiện hành tài liệu hóa, ngay cả khi checkbox thủ công ở trạng thái không được chọn. Hãy kiểm tra output thực.

Regex không biết **ngữ nghĩa**. Một field đặt tên sai `logs_rps` có thể bị chọn dù nó là log lines/s, không phải requests/s.

### 4.3. Dùng dashboard variable để chọn trường

Trong những phiên bản hỗ trợ, **From variable** của Filter fields by name có thể lấy danh sách field names từ dashboard variable, nhờ đó người xem chọn các field cần hiện.

Ví dụ một variable `visible_metrics` có các giá trị:

```text
checkout_rps
checkout_error_pct
checkout_latency_seconds
```

Khi người xem chọn hai giá trị, phép Filter fields giữ hai field tương ứng (và các trường khóa cần thiết nếu được cấu hình giữ đúng).

Điều kiện phải xác minh:

- Variable chứa **tên field thực** chứ không chỉ label dịch sang tiếng Việt.
- Field names có đổi khi chọn service/cluster/environment không?
- Variable có Multi-value/All không; cách Grafana nội suy phù hợp với transformation?
- Nếu field bị mất do nguồn không có dữ liệu, panel có trạng thái dễ hiểu không?
- Có giữ đủ **Time/key** để panel còn hợp lệ không?
- Người dùng không thể dùng variable để vượt qua quyền data source; quyền backend vẫn phải đúng.

### 4.4. Filter fields không phải Filter data by values

Hai transformation dễ bị nhầm:

**Filter fields by name:** chọn cột `service`, `rps`, `error_pct`; các hàng vẫn hiện nếu còn các field được chọn.

**Filter data by values:** chọn điều kiện `error_pct ≥ 2`; các hàng có `0,5` bị loại, nhưng cấu trúc cột có thể vẫn giữ nguyên.

| Nhu cầu | Lựa chọn |
|---|---|
| Không cho bảng hiển thị `internal_debug` | Filter fields hoặc Organize hide, tùy mục đích |
| Chỉ xem service có error ratio ≥2% | Filter data by values |
| Giữ toàn bộ services nhưng đưa error ratio cao lên trên | Sort by, giảm dần |
| Chỉ giữ kết quả Query A, không Query B | Filter data by query refId, khi tương thích |
| Không cho backend trả field nhạy cảm | Sửa query/phân quyền, không trông cậy vào transform |

**Không đặt tên bảng “Tất cả services” nếu đang lọc bỏ các hàng không đạt threshold.** Một bảng có ít hàng không đồng nghĩa hệ thống có ít services.

## 5. Organize fields by name — đổi thứ tự, ẩn/hiện và rename trong một bước

Theo tài liệu Grafana, **Organize fields by name** cho phép **reorder, hide/show, rename** các fields từ **một query** trong panel. Trong tình huống nhiều queries, cần xử lý bằng một dạng dữ liệu thống nhất hoặc dùng transformation khác trước; đừng mặc định Organize có thể thao tác tùy ý qua nhiều query results độc lập.

### 5.1. Khi nào chọn Organize fields?

- Một Table từ SQL/Prometheus Instant đã có **một data frame** gồm nhiều cột.
- Bạn cần đổi vị trí cột theo thói quen đọc: danh tính → mức độ lỗi → latency → throughput.
- Cột kỹ thuật không nên hiện trong bảng chính.
- Cần rename vài field riêng lẻ, không cần regex chung.
- Sau Join/Labels to fields, output cuối đã được kiểm chứng phù hợp để tổ chức bằng tên.

### 5.2. Sắp xếp cột thủ công (Manual)

Giả sử query trả:

| timestamp | error_ratio_pct | rps | service | p95_latency_seconds |
|---|---:|---:|---|---:|
| 10:00 | 2,0 | 120 | checkout | 0,35 |

Với Organize fields, bạn có thể đặt thứ tự:

| service | HTTP 5xx (%) | p95 latency | Requests/s | Time |
|---|---:|---:|---:|---|
| checkout | 2,0 | 0,35 | 120 | 10:00 |

**Thứ tự được thiết kế theo mục tiêu:**

1. Đối tượng cần nhận diện (service/cluster/pod).
2. Tín hiệu quyết định (error ratio).
3. Chỉ số bổ trợ (latency/throughput).
4. Thời điểm và dữ liệu chi tiết khi cần.

Trong chế độ **Manual**, giao diện thường cho kéo-thả fields để đặt thứ tự. Chỉ đổi vị trí cột **không làm thay đổi giá trị/thứ tự hàng**.

### 5.3. Chế độ Auto sắp xếp fields

Grafana cũng có thể cung cấp **Auto** trong Organize fields, với lựa chọn **OFF/ASC/DESC** để xếp fields dựa trên **field name hoặc labels**, và ưu tiên tiêu chí được chọn.

Điều này hữu ích khi danh sách fields thay đổi theo service, chẳng hạn cột `checkout_rps` và `payment_rps` xuất hiện động. Tuy nhiên:

- Auto sắp cột theo **tên/nhãn**, không phải theo error ratio hay RPS trong hàng.
- Thêm service mới có thể đổi vị trí cột.
- Nếu thay đổi schema/labels, thứ tự Auto có thể thay đổi.
- Một bảng điều tra sự cố thường cần vài cột chủ chốt cố định; cân nhắc Manual khi cần ưu tiên nghiệp vụ.

### 5.4. Ẩn/hiện field bằng biểu tượng con mắt

Trong Organize fields, có thể ẩn những trường không liên quan đến bảng chính. Nhưng cần phân biệt **ẩn trong đầu ra biểu diễn** với **ngăn backend trả dữ liệu**.

Ví dụ:

| Field | Hiện trong bảng chính? | Lý do |
|---|---|---|
| `service` | Có | Xác định service |
| `error_ratio_pct` | Có | Tín hiệu chính |
| `latency_seconds` | Có | Đối chiếu độ trễ |
| `request_id` | Có hoặc ẩn tùy link | Dùng để điều tra từng request |
| `trace_id` | Tùy yêu cầu drill-down | ID để mở Tempo |
| `internal_debug` | Không | Không có giá trị cho người trực |

Nếu một data link hoặc bước transformation **cần** trường bị ẩn, phải kiểm chứng thật xem trường ấy **còn khả dụng với cách cấu hình hiện tại hay không**. Đừng khẳng định Organize hide luôn giữ field để data link sử dụng; có thể cần một cách ẩn trong visualization nhưng vẫn giữ dữ liệu trong frame, hoặc thiết kế link ở bước khác.

### 5.5. Rename tại Organize

Ví dụ đổi:

```text
error_ratio_pct       -> HTTP 5xx (%)
p95_latency_seconds   -> p95 latency
rps                   -> Requests/s
```

Đổi tên **không đổi phép tính hay đơn vị gốc**. Field `p95_latency_seconds` có giá trị `0,35` vẫn biểu diễn **0,35 giây**; nếu đổi thành `350 ms` trong tên mà chưa đổi dữ liệu, người xem có thể hiểu sai.

Hãy đặt Standard options unit theo dữ liệu và chọn display name rõ nghĩa. Sau rename, **field overrides theo tên cũ hoặc data links tham chiếu tên cũ** cần kiểm tra lại.

### 5.6. Hạn chế nhiều queries

Một panel có Query A là Prometheus RPS và Query B là Prometheus error ratio. Cả hai trả frames riêng; Organize fields by name không phải công cụ join tự động.

Quy trình có thể là:

1. Truy vấn A/B để có giá trị đúng.
2. Chuẩn hóa nhãn khóa và đơn vị.
3. Dùng **Join by field/Join by labels** hoặc transformation khác phù hợp khi muốn một bảng chung.
4. Kiểm tra row/field cardinality và null sau join.
5. **Chỉ sau đó**, dùng Organize fields để sắp, ẩn hoặc rename các cột trong tập dữ liệu đã phù hợp.

Nếu Join không đúng hoặc khiến giá trị nhân bản, **dừng tại bước Join**. Không cố làm bảng đẹp bằng Organize trước khi sửa dữ liệu.

## 6. Sắp xếp cột khác hoàn toàn sắp xếp hàng

Một bảng services:

| service | rps | error_pct |
|---|---:|---:|
| checkout | 120 | 3,5 |
| payment | 70 | 0,4 |
| inventory | 100 | 1,0 |

Có ít nhất ba nghĩa của từ “sắp xếp”:

1. **Reorder fields/columns:** đưa `error_pct` đứng trước `rps`, giữ nguyên thứ tự hàng.
2. **Sort rows:** xếp ba hàng theo error_pct giảm dần: checkout, inventory, payment.
3. **Sort field names automatically:** sắp cột theo chữ cái hay labels, không theo độ lớn dữ liệu.

### 6.1. Sort by — sắp xếp hàng

Transformation **Sort by** sắp xếp các hàng của mỗi data frame theo một field. Chọn field `error_pct` và thứ tự **giảm dần** (Reverse nếu UI đang dùng cơ chế đảo chiều):

| service | error_pct | rps |
|---|---:|---:|
| checkout | 3,5 | 120 |
| inventory | 1,0 | 100 |
| payment | 0,4 | 70 |

**Đây là sắp xếp giá trị của hàng**, không phải thay đổi cột nào nằm bên trái.

### 6.2. SQL ORDER BY và Sort by Grafana

Nếu nguồn SQL được quyền truy vấn và có dữ liệu bảng phù hợp, có thể sắp xếp ở backend:

```sql
SELECT service, rps, error_ratio_pct
FROM service_health_snapshot
WHERE environment = 'production'
ORDER BY error_ratio_pct DESC;
```

SQL trên chỉ minh họa một bảng dữ liệu giả định. Trong SQL query thực, cần xác nhận schema/đơn vị và cách truy cập.

So với Sort by trong Grafana:

- **SQL ORDER BY** áp lên kết quả xử lý tại database.
- **Grafana Sort by** áp lên những rows **đã được query trả về**.
- Nếu backend query đã dùng `LIMIT 10` **trước khi chọn đúng tiêu chí**, Grafana không thể khôi phục rows nằm ngoài kết quả.
- Nếu query trả nhiều frames, Sort by cần kiểm tra frame nào đang được sắp.

Với tập dữ liệu lớn, nên làm sorting/filtering/aggregation hợp lý ở backend để giảm khối lượng truyền về panel khi mục tiêu cho phép.

### 6.3. Thứ tự thời gian không giống xếp hạng

Time series cần timestamps có ý nghĩa và được xử lý phù hợp. Nếu Sort by giảm dần theo latency thay vì theo Time, bạn có thể tạo thứ tự rows làm một Time series hoặc downstream calculation khó đọc/sai kỳ vọng.

Đối với bảng xếp hạng, Sort by latency/error ratio là hữu ích. Đối với một chuỗi thời gian, **giữ Time có thứ tự và cùng ngữ nghĩa** trước khi tính toán theo cửa sổ.

### 6.4. Sort by + Limit: đúng thứ tự mới thành Top N

Giả sử query trả 50 services, người trực muốn **5 services có error ratio cao nhất**:

```text
Query trả đủ 50 services
        ↓
Sort by error_pct giảm dần
        ↓
Limit 5
        ↓
Table: Top 5 theo tỷ lệ lỗi
```

Đảo thứ tự thành Limit 5 → Sort by chỉ xếp **năm hàng đã giữ ngẫu nhiên/theo thứ tự nguồn**, **không bảo đảm Top 5 toàn bộ 50 services**.

Ngay cả khi thứ tự đúng, ghi rõ đây là **Top 5 trong tập kết quả query**, không phải “Top 5 toàn tổ chức” nếu đã lọc environment, service hoặc data source đang thiếu dữ liệu.

### 6.5. Null, chuỗi số và thứ tự

Một field `"9"` và `"100"` dạng **string** có thể được sắp theo từ điển khác với số học. Dùng **Convert field type** khi nguồn trả số dưới dạng string và đã kiểm chứng parse.

Khi có null:

- Xác nhận cách Sort by của phiên bản đặt null đầu/cuối.
- Không thay null bằng 0 chỉ để đạt thứ tự đẹp.
- Không diễn giải “field trống” thành “dịch vụ khỏe”.

Nếu dashboard là danh sách điều tra, cân nhắc cho các service thiếu telemetry hiển thị rõ trạng thái *No data* thay vì biến mất khỏi bảng.

## 7. Rename by regex — đặt tên có quy tắc, không xóa danh tính

Một bảng có nhiều tên được sinh động:

```text
request_rate{service="checkout"}
request_rate{service="payment"}
request_rate{service="inventory"}
```

Bạn muốn legend chỉ hiển thị tên service mà không có prefix lặp lại. Nếu field names theo quy ước chặt, có thể dùng **Rename by regex**.

### 7.1. Ví dụ giữ nhóm bằng back-reference

Giả sử tên đầu vào thực sự có dạng:

```text
service_checkout_rps
service_payment_rps
service_inventory_rps
```

Regex minh họa:

```regex
^service_(.+)_rps$
```

Replacement:

```text
$1
```

Tên đầu ra:

```text
checkout
payment
inventory
```

Dấu `^` và `$` giúp match toàn tên. `(.+)` giữ phần service; `$1` tham chiếu nhóm đã capture, phù hợp với chức năng replacement của Rename by regex.

### 7.2. Đừng đổi tên thành quá ngắn khi panel chứa nhiều đại lượng

Nếu panel có:

```text
service_checkout_rps
service_checkout_error_pct
```

và bạn đổi cả hai thành `checkout`, hai fields trở nên **khó phân biệt** hoặc có tên trùng nhau.

Một quy ước an toàn hơn:

```text
service_checkout_rps        -> checkout · RPS
service_checkout_error_pct  -> checkout · 5xx %
```

Các tên khác biệt cho phép gắn unit/override/link đúng field.

### 7.3. Regex không thay đổi giá trị

Nếu field `checkout_latency_seconds` chứa `0,35`, Rename by regex để hiển thị `checkout_latency_ms` **không nhân 1000**. Field vẫn chứa 0,35 giây.

Cần một phép chuyển đổi có ý nghĩa như:

\[
\text{latency}_{ms}=\text{latency}_{s}\times1000,
\]

sau đó mới dùng tên/đơn vị ms thích hợp. Hoặc giữ giá trị giây và cấu hình **Unit** thích hợp để Grafana hiển thị duration; đừng gắn nhãn sai đơn vị.

### 7.4. Kiểm tra va chạm tên

Ma trận kiểm thử regex:

| Tên đầu vào | Có nên đổi? | Kết quả dự kiến |
|---|---|---|
| `service_checkout_rps` | Có | `checkout` |
| `service_payment_rps` | Có | `payment` |
| `service_checkout_error_pct` | Không | Giữ nguyên |
| `service_checkout_rps_backup` | Không | Giữ nguyên |
| `Time` | Không | Giữ nguyên |
| `trace_id` | Không | Giữ nguyên |

Nếu regex đang match sai trường, sửa pattern **trước khi áp toàn dashboard**. Dùng những tên thật nhìn thấy trong Inspect Data, không tự đoán Grafana đang ghép labels và field names theo dạng nào.

### 7.5. Khác Rename by regex và Display name override

**Rename by regex** là một transformation dùng quy tắc đổi tên field trong pipeline.

**Display name** trong field options/overrides là cách đặt **tên hiển thị** cho field thỏa matcher. Cách tên được áp và việc matcher nhận diện field theo tên nào có thể thay đổi theo UI/phiên bản.

Quy trình an toàn:

1. Xác định field name/labels sau transformations.
2. Chọn transformation rename hoặc display name cho đúng mục đích.
3. Kiểm tra **override by name/by regex/by query** đang chọn đúng field.
4. Kiểm tra legend, tooltip, Table headers và data links.
5. Save/reload, thử thêm một service mới.

## 8. Ẩn, bỏ và không truy vấn trường: ba phạm vi khác nhau

**Ẩn field** chỉ để bớt cột trên bảng **không đồng nghĩa** bảo đảm field đó chưa được tải về.

| Cách làm | Vị trí | Kết quả mong muốn | Không bảo đảm |
|---|---|---|---|
| **Organize fields → Hide** | Transformation/panel | Field không hiện theo cấu hình | Không tự ngăn query backend trả field |
| **Filter fields by name** | Transformation/panel | Field không còn trong tập output qua bước filter | Không xóa field khỏi nguồn dữ liệu |
| **Field override/column visibility** | Lớp hiển thị nếu panel hỗ trợ | Ẩn một field trong visualization | Không phải cơ chế phân quyền backend |
| **SQL SELECT cột cần dùng** | Backend query | Không yêu cầu trường ngoài phạm vi SELECT | Vẫn cần quyền/kiểm tra JOIN và metadata |
| **PromQL chỉ trả metric cần thiết** | Backend query | Giảm dữ liệu/labels được truyền nếu query thiết kế đúng | Không biến nhãn/metric bí mật thành an toàn nếu backend cấp quá rộng |
| **RBAC/tenant/query authorization** | Grafana/data source/backend | Kiểm soát ai được truy cập dữ liệu | Không tự thiết kế layout dễ đọc |

### 8.1. Cột dùng cho data link

Một Table có `trace_id`, nhưng người trực chỉ muốn thấy `service, status, duration` và click để mở Tempo.

Có thể ẩn cột `trace_id` **nếu** cơ chế data link được cấu hình vẫn có thể tham chiếu đúng giá trị của cùng hàng. Cách làm tùy phiên bản/panel:

- Kiểm tra khi ẩn bằng Organize, field còn có mặt ở tầng cần thiết hay đã bị loại.
- Khi có lựa chọn ẩn hiển thị nhưng **giữ field để dùng trong link**, xác minh chính xác cách đó trên instance thật.
- Thử link của **ít nhất hai hàng** với trace IDs khác nhau.
- Nếu link không nhận đúng ID, đổi chiến lược tổ chức field/thiết kế link.

**Không giả định mọi kiểu ẩn đều giữ nguyên khả năng tham chiếu field.**

### 8.2. Field nhạy cảm phải được xử lý phía nguồn

Ví dụ `debug_payload` chứa bearer token hoặc dữ liệu cá nhân. Chọn Hide trong Organize hoặc Filter fields ở panel **không phải biện pháp bảo mật đầy đủ**: dữ liệu có thể đã được query và chuyển qua các lớp hệ thống trước khi trình bày.

Cần giảm thiểu/chặn dữ liệu nhạy cảm **ngay ở ứng dụng/collector/backend/query và quyền truy cập**, theo chính sách của tổ chức. Tránh đưa secrets, session IDs hoặc payload riêng tư vào dashboard JSON, data links, URLs và logs.

## 9. Thứ tự transformations: có thể chọn/ẩn quá sớm

Grafana thực thi các transformations **theo thứ tự**, đầu ra của bước trước là đầu vào cho bước sau. Điều này đặc biệt quan trọng khi một phép Filter làm mất khóa hoặc Rename đổi tên mà bước sau vẫn tham chiếu tên cũ.

### 9.1. Sơ đồ pipeline thường gặp

```mermaid
flowchart TD
    A["Explore: query đúng phạm vi & đơn vị"] --> B["Data frames: field names/types/labels"]
    B --> C{"Cần Join / Labels to fields / Calculation?"}
    C -->|Có| D["Chuẩn hóa và thực hiện các bước cần khóa gốc"]
    C -->|Không| E["Chọn fields cuối"]
    D --> E
    E --> F["Rename / Organize fields"]
    F --> G["Sort rows hoặc đặt thứ tự cột theo mục tiêu"]
    G --> H["Field options / Overrides / Data links"]
    H --> I["Table / Time series / Stat"]
    I --> J["Inspect → Data & Save/readback"]
```

Sơ đồ là **gợi ý thiết kế**, không phải một thứ tự bắt buộc cho mọi panel. Ví dụ muốn Sort by một field được ẩn khỏi bảng cuối, có thể cần **Sort by trước khi loại field**. Muốn Join hai tables theo `service` thì phải **giữ service** đến lúc Join xong.

### 9.2. Ví dụ Sort trước khi Filter field

Input:

| service | error_pct | internal_priority |
|---|---:|---:|
| checkout | 2,0 | 10 |
| payment | 4,0 | 30 |
| inventory | 3,0 | 20 |

Mục tiêu: bảng hiển thị `service` và `error_pct`, nhưng xếp theo **internal_priority giảm dần**.

**Pipeline có nghĩa:**

```text
Query result
  ↓
Sort by internal_priority DESC
  ↓
Filter fields: service, error_pct
  ↓
Organize: service | error_pct
```

Nếu Filter fields bỏ `internal_priority` **trước** Sort by, bước sắp xếp không còn field khóa. Kết quả có thể lỗi hoặc Sort không còn áp đúng.

**Minh bạch:** nếu người trực không thấy khóa sort, tiêu đề/mô tả nên ghi “Sắp theo mức ưu tiên nội bộ” để người đọc không nhầm đó là xếp hạng theo lỗi.

### 9.3. Ví dụ Rename trước Filter với regex cũ

Input field `checkout_5xx_pct`; Rename by regex đổi thành `checkout_error_ratio_pct`.

Nếu Filter fields by name ở bước sau vẫn chọn `^.+_5xx_pct$`, field sẽ không còn được giữ. Cách sửa:

- Chuyển Filter lên trước Rename nếu phù hợp; hoặc
- Cập nhật regex Filter theo **tên sau rename**.

Đừng cố “chữa” bằng cách mở regex thành `.*` vì có thể đưa lại các field không liên quan.

### 9.4. Join trước Organize khi có nhiều queries

Giả sử Query A trả:

| service | rps |
|---|---:|
| checkout | 120 |
| payment | 80 |

Query B trả:

| service | error_pct |
|---|---:|
| checkout | 2 |
| payment | 0,5 |

Nếu hai nguồn có key `service` duy nhất và cùng phạm vi, một phép **Join by field** có thể tạo:

| service | rps | error_pct |
|---|---:|---:|
| checkout | 120 | 2 |
| payment | 80 | 0,5 |

Sau đó dùng Organize để đặt thứ tự:

| Service | HTTP 5xx (%) | Requests/s |
|---|---:|---:|
| checkout | 2 | 120 |
| payment | 0,5 | 80 |

**Không sắp/ẩn/rename mất `service` trước Join** rồi kỳ vọng Grafana tự ghép theo đối tượng. Nếu labels của A/B không cùng tên, chuẩn hóa rõ trước khi Join.

### 9.5. Bẫy Join một-nhiều

Nếu Query B trả mỗi service **hai pods** nhưng Query A có một RPS tổng theo service, Join theo `service` có thể nhân bản RPS thành nhiều hàng. Organize không sửa được vấn đề này. Cần chỉnh khóa/aggregation hoặc tách panel.

Với mọi Join:

- So số hàng trước/sau.
- Kiểm tra tính duy nhất của khóa.
- Đối chiếu tổng đơn vị metric.
- Kiểm tra null do không khớp keys/timestamps.
- Chỉ Organize sau khi data frame đúng ngữ nghĩa.

## 10. Bài toán thực tế với Prometheus: bảng RPS theo service

Giả sử exporter ứng dụng có counter `http_server_requests_total` với các labels `environment` và `service`. Đây chỉ là metric minh họa: phải kiểm tra tên/labels có thật bằng Explore.

### 10.1. Query throughput

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production"
    }[5m]
  )
)
```

Kết quả là **requests/second** theo service trong cửa sổ 5 phút, không phải tổng requests trong 5 phút.

Nếu chạy **Instant**, query có thể tạo một số per service tại thời điểm đánh giá, phù hợp làm Table xếp hạng hiện tại. Nếu chạy **Range**, có nhiều điểm theo thời gian; để ra một hàng per service cần biết reduction nào đang được dùng (Last, Max, Mean, v.v.).

### 10.2. Tạo bảng xếp hạng

Quy trình:

1. Mở Explore chạy query ở trên, xác nhận service labels.
2. Tạo Table panel, dùng Instant nếu cần một giá trị tại thời điểm hiện tại.
3. Nếu có nhiều series/frames, dùng dạng dữ liệu/transformations phù hợp để mỗi service là **một hàng** hoặc giá trị riêng có nhãn rõ.
4. Đặt tiêu chí Sort by **RPS giảm dần**.
5. Nếu muốn Top N, chỉ **Limit N sau Sort** hoặc dùng query-side topk phù hợp.
6. Dùng Organize/Field options để đặt tên cột **Service** và **Requests/s**.
7. Thử thêm service mới, multi-select variable và *No data*.

Một lựa chọn backend cho **Top 5** tại thời điểm đánh giá:

```promql
topk(
  5,
  sum by (service) (
    rate(http_server_requests_total{
      environment="production"
    }[5m])
  )
)
```

Không đọc thứ tự/hạng của Time series nhiều mốc từ `topk()` như một bảng xếp hạng cố định: tập series top có thể thay đổi qua từng thời điểm. Nếu mục tiêu là “Top 5 hiện tại”, dùng Instant phù hợp và kiểm tra kết quả thật.

### 10.3. Biến môi trường hoặc service

Nếu dashboard có variable `$environment` và `$service`, một biểu thức có thể là:

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      environment="$environment",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

Chỉ hợp lệ khi variables đã được định nghĩa, selectors tương ứng labels thật, và Multi-value/All có cách nội suy regex đúng.

Khi đổi `$service` từ checkout sang payment:

- Labels/field names được tạo bởi transformations có thể thay đổi.
- Filter regex cứng `checkout.*` có thể làm panel trống.
- Organize Manual có thể đang tham chiếu tên field không còn tồn tại.
- Overrides theo tên cũ có thể không khớp.
- Mô tả bảng “Top checkout” không còn đúng.

**Test ít nhất ba trạng thái:** chọn một service, chọn nhiều services và chọn *All* nếu có.

### 10.4. Có cần ẩn nhãn môi trường?

Nếu query chỉ trả một environment cố định, có thể không cần một cột `environment` dài lặp lại trong Table. Nhưng **tiêu đề panel/dashboard phải nói rõ environment** để người xem không lầm sản phẩm staging thành production.

Nếu query có thể trả nhiều environments, không ẩn environment khi danh tính service có thể trùng giữa môi trường.

## 11. Bài toán Loki: từ log fields tới bảng điều tra

Loki truy vấn **log lines** có timestamp, labels và message. Một truy vấn minh họa:

```logql
{service_name="checkout"} | json | level="ERROR"
```

Điều kiện: nguồn log thật sự có label `service_name` và trường JSON `level`. Query trả các **log events**, không tự là numeric time series. Tùy plugin/format, một số parsed fields có thể được đưa vào data frame/Log details và cần thao tác khác để hiện thành Table.

### 11.1. Ví dụ bảng sau khi parse

Giả sử một nguồn dữ liệu tương thích đã tạo bảng:

| Time | service | level | message | trace_id | request_id | raw_json |
|---|---|---|---|---|---|---|
| 10:12 | checkout | ERROR | gateway timeout | trace-a | req-1 | ... |
| 10:13 | checkout | ERROR | validation error | trace-b | req-2 | ... |

Mục tiêu bảng điều tra:

| Time | Service | Level | Message | Trace |
|---|---|---|---|---|
| 10:12 | checkout | ERROR | gateway timeout | Mở trace |
| 10:13 | checkout | ERROR | validation error | Mở trace |

Quy trình:

1. Xác minh log timestamp, service và parsed fields trong Explore.
2. Giữ `trace_id` nếu dùng làm data link tới Tempo.
3. Organize để đổi tên và sắp thứ tự cột.
4. Chọn cách ẩn thông tin kỹ thuật chỉ khi không làm mất giá trị link.
5. Nếu muốn log mới nhất trước, Sort by `Time` giảm dần trong **Table**.
6. Thử link của từng hàng, kiểm tra trace ID/tenant/retention.

### 11.2. Đếm logs cần metric query, không phải rename

Nếu người trực cần bảng **số log lỗi trong 5 phút** theo service:

```logql
sum by (service_name) (
  count_over_time(
    {service_name=~".+"} | json | level="ERROR" [5m]
  )
)
```

Kết quả là **số log lines thỏa điều kiện trong cửa sổ 5 phút**. Đổi tên field thành `Error requests` **không biến log lines thành số requests lỗi**. Một request có thể tạo nhiều log.

Nếu muốn rate logs/s, dùng `rate()` LogQL rồi đặt tên/đơn vị tương ứng. Field selection/rename chỉ tổ chức đầu ra, không đổi ngữ nghĩa đếm.

### 11.3. Cẩn trọng khi ẩn message

Trong một bảng logs, cột `message` có thể là bằng chứng chính. Không ẩn nó chỉ vì dài; có thể cần wrapping/truncation ở chế độ hiển thị, còn bản gốc phải truy cập được khi điều tra. Với dữ liệu nhạy cảm, xử lý ở phía nguồn và quyền truy cập.

## 12. Tempo: trace IDs, duration fields và giới hạn của transformation

Tempo lưu traces và spans; Trace view có cấu trúc quan hệ và thời lượng riêng, không phải một bảng metrics số thông thường. Những thao tác chọn/ẩn/rename cột thường có ích khi **nguồn đã trả một Table trace-search results**, hoặc một dataset tương thích có các fields như:

| trace_id | service_name | duration_ms | root_span | error |
|---|---|---:|---|---|
| 9b08... | checkout | 420 | POST /pay | true |
| 6f20... | payment | 85 | POST /auth | false |

Tùy data source/version, shape và fields thực tế khác nhau. Không mặc định mọi kết quả Tempo có thể dùng **Organize fields** giống một SQL Table.

### 12.1. Field `trace_id` là danh tính

Không chuyển `trace_id` thành number, không đổi ID hex thành số hiển thị và không xóa các ký tự quan trọng. Nếu muốn hiển thị cột ngắn hơn, cân nhắc **Display name: Trace** hoặc link, nhưng giữ **giá trị ID gốc**.

Nếu dùng Data link dựa trên trace ID:

- Trước khi ẩn: xác nhận giá trị field và định dạng.
- Sau khi ẩn/rename: nhấp link mở đúng trace cụ thể.
- Nếu link truyền biến field name, cập nhật theo tên mới hoặc lựa chọn cách tham chiếu ổn định.
- Test với tài khoản Viewer, cùng tenant và retention.

### 12.2. Duration và đơn vị không được đổi bằng tên

Trường `duration_ms=420` biểu diễn 420 ms. Nếu Rename thành `duration_seconds` mà không chia 1000 thì kết quả **sai**. Nếu field thực đã là seconds và chỉ được đặt tên sai, sửa tên cùng unit, không nhân số lần nữa.

Với traces bị **sampling**, Sort by duration giảm dần chỉ xếp **các trace results đã nhận**, không nhất thiết tìm được “traces chậm nhất toàn production”.

### 12.3. Không thay đổi quan hệ spans bằng Organize

Một Trace view hiển thị cây parent/child. Chọn/ẩn field trong một Table **không có nghĩa** đã xác minh quan hệ causal giữa services. Nếu mục tiêu là tìm service dependency, dùng dữ liệu service graph/Node graph có bằng chứng; nếu mục tiêu xem một request cụ thể, dùng Trace view.

## 13. Cấu hình field options và overrides sau khi đổi tên

Khi đã tổ chức fields, cần kiểm tra **unit, thresholds, màu, trục, mappings, data links**. Rename trong transformation có thể khiến override matcher cũ **không còn khớp** hoặc **khớp field khác**.

### 13.1. Ví dụ matcher bị mất

Trước Rename:

```text
Field name: checkout_error_pct
Override:
  Fields with name = checkout_error_pct
  Unit = Percent (0–100)
  Threshold = 2
```

Sau Rename by regex, field trở thành `checkout_5xx_ratio_pct`. Nếu matcher vẫn là `checkout_error_pct`, unit/threshold có thể không còn áp.

Kiểm tra:

1. Field name cuối trong **Inspect → Data** hoặc editor.
2. Matcher/regex trong **Overrides**.
3. Những field đang được match.
4. Field options thực tế trên panel.
5. Kết quả tại ngưỡng và sau Save/reload.

### 13.2. Field name và display name không luôn là một

Một field có:

```text
Internal field name: Value
Labels: service=checkout, status=5xx
Display name: Checkout · 5xx (%)
```

Nếu dùng một transformation chọn tên `Value` và có nhiều series cùng tên, phép chọn không tự biết bạn chỉ muốn một status. Có thể cần:

- Grouping/query để tạo series đúng.
- Labels to fields/Prepare time series tạo tên/labels phân biệt.
- Matcher theo query/field name/regex phù hợp.
- Kiểm tra thực tế tập field được chọn.

**Đừng dựa vào dòng chữ của legend để đoán field identity**; phải nhìn cả labels và data shape.

### 13.3. Unit và threshold phụ thuộc giá trị gốc

| Metric/field | Giá trị gốc | Cách hiểu | Cần giữ đúng |
|---|---:|---|---|
| `error_ratio` | 0,05 | 5% (dải 0–1) | Percent (0–1), threshold 0,05 |
| `error_ratio_pct` | 5 | 5% (dải 0–100) | Percent (0–100), threshold 5 |
| `latency_seconds` | 0,25 | 250 ms | Seconds/duration, threshold 0,3 s nếu mốc 300 ms |
| `rps` | 120 | 120 requests/s | Unit requests/s |
| `memory_bytes` | 1073741824 | 1 GiB | Unit bytes |
| `log_count_5m` | 40 | 40 log lines/5m | Count theo cửa sổ, không phải logs/s |

Tránh nhầm **Threshold Mode Percentage của Grafana** (có thể dựa trên dải Min/Max) với **metric ratio đã tính %**. Đối với error ratio trả 0–100, nhiều bài toán cần **Absolute threshold=2**, không bật Percentage mode chỉ vì field hiển thị dấu %.

### 13.4. Data links còn đúng sau khi ẩn/rename?

Một link từ cột `trace_id` hoặc `service` có thể dùng tên field để lấy giá trị. Nếu tên bị đổi hoặc field bị loại khỏi pipeline, URL có thể trống hoặc dùng sai giá trị.

Test:

- Link từ hai hàng khác nhau tạo **hai trace IDs khác nhau** đúng kỳ vọng.
- Environment/service/time range vẫn đi cùng liên kết.
- Không nhúng secrets hoặc token vào URL.
- Người xem có quyền Tempo/Loki/Prometheus đích.
- Một hàng không có trace ID phải có cách xử lý phù hợp, không mở nhầm trace cũ.

## 14. Case study: bảng “Top 5 dịch vụ lỗi” sau một lần refactor

**Bối cảnh:** Dashboard `Checkout Operations` trước đây dùng Table có cột:

```text
service, error_ratio_pct, rps, p95_latency_seconds
```

Sau một lần đổi query, data frame có thêm `cluster` và các tên field mới. Một developer muốn:

- Chỉ giữ production.
- Xếp hạng theo error ratio.
- Hiển thị đúng năm service đứng đầu.
- Đưa `service` lên trước.
- Ẩn cột nội bộ.
- Giữ data link sang logs.

### 14.1. Dữ liệu nguồn minh họa

| service | cluster | error_ratio_pct | rps | p95_latency_seconds | log_query_ref |
|---|---|---:|---:|---:|---|
| checkout | prod-a | 4,2 | 120 | 0,48 | checkout |
| inventory | prod-a | 0,8 | 90 | 0,12 | inventory |
| payment | prod-a | 3,5 | 75 | 0,38 | payment |
| search | prod-a | 0,1 | 200 | 0,09 | search |
| notification | prod-a | 1,5 | 40 | 0,15 | notification |
| billing | prod-a | 2,8 | 65 | 0,29 | billing |

Mọi metric và số ở bảng chỉ là **dữ liệu giả lập** cho bài học. Nếu một service có nhiều clusters, cần quyết định xếp hạng **theo từng cluster/service** hay tổng hợp service toàn bộ cluster đúng ngữ nghĩa trước.

### 14.2. Pipeline hợp lý

1. **Query** lấy đúng production và cùng khoảng đánh giá.
2. Kiểm tra mỗi hàng là một **service/cluster**, không có duplicates do join.
3. Nếu dùng `log_query_ref` để tạo link, giữ field cho tới khi link được cấu hình theo cách có thể truy cập đúng.
4. **Sort by** `error_ratio_pct` giảm dần.
5. **Limit** 5 hàng (nếu dữ liệu nguồn đủ 6; tổng hợp Top 5 theo phạm vi đã chọn).
6. **Organize fields**: thứ tự `service, error_ratio_pct, p95_latency_seconds, rps` và chọn cách ẩn fields kỹ thuật.
7. **Rename** headers thành Service, 5xx ratio (%), p95 latency, Requests/s.
8. Đặt **units/thresholds**, kiểm tra data links.
9. Save/reload, đối chiếu với data frame nguồn.

### 14.3. Bảng kỳ vọng

| Service | HTTP 5xx (%) | p95 latency (s) | Requests/s |
|---|---:|---:|---:|
| checkout | 4,2 | 0,48 | 120 |
| payment | 3,5 | 0,38 | 75 |
| billing | 2,8 | 0,29 | 65 |
| notification | 1,5 | 0,15 | 40 |
| inventory | 0,8 | 0,12 | 90 |

Service `search` không có trong Top 5 vì lỗi chỉ **0,1%**, không phải vì service ấy không tồn tại. **Đây là xếp hạng theo error ratio**, không theo số lỗi tuyệt đối: 4,2% của traffic 120 RPS có ý nghĩa khác 2,8% của 65 RPS. Khi cần prioritization, nên hiển thị thêm throughput và số lỗi/giây.

### 14.4. Những cách làm sai

- Limit 5 trước Sort → có thể bỏ `billing` dù lỗi cao.
- Filter fields bỏ `error_ratio_pct` trước Sort → không còn khóa sort.
- Ẩn `service` → mất danh tính hàng.
- Rename `p95_latency_seconds` thành “p95 (ms)” mà chưa đổi giá trị → sai đơn vị.
- Đổi tên `error_ratio_pct` nhưng quên update field override → thiếu màu/ngưỡng.
- Lấy error ratio trung bình giữa các pods không trọng số rồi gọi là service error ratio → sai mẫu số.
- Giữ `log_query_ref` ở bảng hiển thị dù chứa thông tin không nên lộ → cần xử lý nguồn/quyền và UI phù hợp.
- Không thử user Viewer → data link có thể không mở được.

## 15. Quy trình kiểm tra bằng Explore và Inspect

### Bước 1 — Cố định ngữ cảnh

Ghi dashboard UID, data source, `environment`, `service`, time range, timezone và query mode. Đối với metrics, phân biệt **Instant** với **Range**.

Một bảng xếp hạng “hiện tại” dùng Instant query hoặc phép Reduce phù hợp; một bảng log lines thường là danh sách sự kiện qua time range; không coi hai loại đầu vào giống nhau.

### Bước 2 — Xem query gốc trong Explore

Đối chiếu:

- Field names và types.
- Labels/series identity.
- Giá trị số gốc và đơn vị.
- Có missing series/null hay không.
- Số hàng hoặc series trước transformations.
- Query có lỗi/quyền hạn chế không.

Nếu query sai, đừng dùng Rename để “chữa” ý nghĩa field.

### Bước 3 — Dùng Query inspector

Trong panel, mở **Inspect → Query / Query inspector** tùy phiên bản:

- Query A/B và datasource UID.
- Variables đã nội suy hoặc query request hiển thị.
- Time range, interval/step, Instant/Range.
- Query response, lỗi và số lượng dữ liệu trả về.

Cần bảo đảm panel và Explore cùng ngữ cảnh; nếu không, so sánh fields có thể sai.

### Bước 4 — Kiểm tra từng transformation

Ở tab **Transformations**:

1. Xác nhận tên transformation.
2. Kiểm tra input fields của bước đó.
3. So output fields sau khi chọn/lọc/đổi tên.
4. So **số rows** sau Sort/Limit; Sort không nên tự làm mất hàng.
5. So **field order** sau Organize; reorder cột không nên đổi giá trị.
6. Xem trường cần data link có còn khi cần.
7. Tạm disable từng transformation để cô lập lỗi nếu UI hỗ trợ.
8. Kiểm tra **thứ tự** của các transformations.

Trong một số phiên bản Grafana có khả năng debug input/output từng bước. Nếu phiên bản không có, thử vô hiệu từng bước trong bản sao panel để quan sát.

### Bước 5 — Inspect → Data

Xác nhận dữ liệu cuối:

| Kiểm tra | Câu hỏi |
|---|---|
| Field names | Tên cuối có đúng sau rename? |
| Field types | Số vẫn là number, Time vẫn time? |
| Field order | Cột quan trọng đứng ở vị trí dễ đọc? |
| Row order | Sort by đúng field, đúng chiều? |
| Row count | Filter/Limit có loại đúng những hàng dự kiến? |
| Labels | Service/cluster/namespace còn được phân biệt? |
| Null/No data | Có chuyển thiếu dữ liệu thành 0 hoặc bỏ hết dòng? |
| Units | Giá trị gốc phù hợp với unit formatter? |
| Links | Các giá trị field dùng cho link vẫn tồn tại và đúng hàng? |
| Overrides | Matcher có còn nhắm đúng field sau rename? |

Nếu kết quả Inspect Data **đúng** nhưng panel vẫn hiển thị sai, xem lại **field options/overrides, column visibility, value mappings, visualization-specific options**.

### Bước 6 — Save, reload và kiểm tra người nhận

- Save dashboard, không chỉ Apply thay đổi trong panel editor.
- Reload bằng URL sạch hoặc đúng URL có variables cần thử.
- Kiểm tra với role Viewer có quyền data sources.
- Nếu dashboard được provision, kiểm tra source-of-truth và trạng thái sau deploy.
- Thử data links sang Loki/Tempo trong cùng time range.

## 16. Xử lý trường động và biến dashboard

Biến dashboard giúp một panel dùng chung cho nhiều services, nhưng cũng làm **tập tên field thay đổi**.

### 16.1. Một field có thể biến mất khi đổi service

Giả sử Labels to fields tạo:

```text
checkout_rps
payment_rps
inventory_rps
```

Filter fields by name được hard-code chỉ giữ `checkout_rps`. Khi variable service chọn `payment`, bảng có thể trống.

Lựa chọn phù hợp:

- Dùng regex dựa trên quy ước tên, ví dụ `^.+_rps$`.
- Dùng dashboard variable trong Filter fields by name nếu tương thích.
- Tránh pivot động nếu Table dạng **service + rps** dễ bảo trì hơn.
- Kiểm chứng cả trường hợp service chưa có metrics ở time range.

### 16.2. Include All không bảo đảm các field luôn có mặt

Một variable chọn *All* có thể chỉ gồm tập options sau filter environment/tenant. Một service có thể không trả series, dù vẫn nằm trong lựa chọn.

Phân biệt:

- **Không có field vì không có dữ liệu**.
- **Field bị Filter fields by name loại**.
- **Field bị Organize hide**.
- **Field không tồn tại do Labels to fields/Join thay đổi shape**.
- **Field bị đổi tên** sau Rename by regex.

Mỗi nguyên nhân cần khắc phục khác nhau; không mặc định là query backend lỗi.

### 16.3. Vấn đề danh tính sau khi bỏ label

Nếu metric có hai series:

```text
{service="checkout", cluster="prod-a"}
{service="checkout", cluster="prod-b"}
```

và transformation đổi cả hai tên thành `checkout`, bạn có thể tạo hai fields **cùng display name**. Để người trực không nhầm, cần giữ `cluster` trong nhãn/tên hoặc tổng hợp có chủ đích ở backend trước.

**Tên đẹp không thay thế khóa duy nhất.**

## 17. Những lỗi phổ biến và cách chẩn đoán

| Triệu chứng | Khả năng nguyên nhân | Bước kiểm tra |
|---|---|---|
| “Thiếu cột Time” trong Time series | Filter/Organize đã loại Time | Inspect input/output và field type |
| Table không đúng thứ tự services | Chỉ reorder cột, chưa Sort by rows | Xem Sort by và giá trị sort |
| Dữ liệu Top 5 không phải Top 5 | Limit trước Sort hoặc query đã limit sai | So dữ liệu nguồn và thứ tự pipeline |
| Cột tên mới nhưng unit cũ/sai | Rename không đổi giá trị; override cũ | Kiểm tra unit và matcher |
| Regex chọn quá nhiều fields | Pattern không có ranh giới hoặc tên động | Test regex bằng các field có/không nên match |
| Regex chọn thiếu fields | Rename trước Filter, tên đã đổi | So tên tại đầu vào từng transform |
| Hai cột cùng tên `checkout` | Đã bỏ label phân biệt, regex collision | Kiểm tra labels/field identities |
| Organize báo không áp được | Nhiều query results chưa được hợp nhất thích hợp | Kiểm tra dữ liệu một-query, Join khi cần |
| Sort by không có field được chọn | Field bị Filter/Hide/Reduce trước bước sort | Đổi thứ tự hoặc giữ khóa |
| Numeric sort có thứ tự lạ | Field số thực là string | Inspect type, Convert field type hợp lệ |
| Ẩn trace_id làm link lỗi | Field reference không còn có thể truy cập | Thử link thực, chọn cách giữ field thích hợp |
| Bảng chỉ còn một service sau đổi variable | Hard-coded field name/filter regex | Kiểm tra options, field names và variable |
| Table không có rows nhưng Explore có | Transformation lọc rows/fields hoặc thiếu join | Disable các bước và so counts |
| Log count bị hiển thị “requests/s” | Đổi tên sai ngữ nghĩa/override áp nhầm | Kiểm tra LogQL count/rate và units |
| Tempo trace ID bị mất ký tự | Convert ID sang number hoặc xử lý string sai | Giữ ID string nguyên vẹn |
| Thiếu dữ liệu được hiển thị là 0% | Fill null/mapping hoặc query vắng series | Phân biệt null, zero, No data |
| Query chậm khi nhiều fields | Lấy quá nhiều dữ liệu rồi mới lọc tại panel | Đẩy lọc thích hợp xuống backend |
| Viewer thấy khác Editor | Quyền data source/tenant hoặc URL/default khác | Test role thực và inspect query |
| Save/reload mất thay đổi | Chưa Save dashboard hoặc provisioning ghi đè | Kiểm tra dashboard JSON/source-of-truth |

## 18. Hiệu năng, bảo mật và provisioning

### 18.1. Lọc ở panel hay backend?

Nếu query trả **100.000 log lines** nhưng panel chỉ cần năm trường, Filter fields by name **không tự làm giảm lượng log đã được backend gửi** ở các bước trước transform. Khi có thể, thiết kế query/pipeline phía nguồn để trả đúng phạm vi, giảm dữ liệu nhạy cảm và chi phí.

Đối với Prometheus, giảm cardinality bằng selectors/aggregation có căn cứ; đối với Loki, dùng label selectors/LogQL filter hợp lệ; đối với SQL, chỉ SELECT các cột cần dùng. Không làm mất fields cần cho drill-down hoặc phép tính downstream.

### 18.2. Ẩn/rename là quyết định trình bày, không thay đổi governance

- Field `trace_id` là ID để liên kết, không phải giá trị nhạy cảm mặc định; nhưng dữ liệu đi kèm có thể nhạy cảm theo chính sách.
- Field `customer_email` hoặc token không nên được query rồi chỉ hide.
- Đổi tên `secret_token` thành `debug` không làm dữ liệu bớt nhạy cảm.
- Data source/backend RBAC/tenant boundaries phải được thực thi độc lập với dashboard variables/transformations.

### 18.3. Khi dashboard quản lý bằng provisioning/GitOps

Field organization và transformations có thể nằm trong **dashboard JSON**, thường cùng cấu hình queries, field options và links. Sau mỗi lần sửa:

1. Đọc lại file cấu hình nguồn trong quy trình được cấp quyền.
2. Review thứ tự transformations và field names cuối.
3. Đối chiếu matcher của overrides và links.
4. Kiểm tra dashboard UID/data source UID giữa môi trường.
5. Deploy/reload và so kết quả với bản thử.
6. Kiểm tra quyền Viewer và các services/variables động.

**Không chỉ đánh giá dựa trên JSON đúng cú pháp**; phải kiểm chứng những fields sau query/transform thực sự tương thích với cấu hình đã lưu.

### 18.4. Fragment cấu hình minh họa

Đây là **ví dụ khái niệm**, không phải dashboard JSON hoàn chỉnh để import:

```json
{
  "transformations": [
    {
      "id": "sortBy",
      "options": {
        "sort": [
          {"field": "error_ratio_pct", "desc": true}
        ]
      }
    },
    {
      "id": "organize",
      "options": {
        "indexByName": {
          "service": 0,
          "error_ratio_pct": 1,
          "rps": 2
        },
        "renameByName": {
          "service": "Service",
          "error_ratio_pct": "HTTP 5xx (%)",
          "rps": "Requests/s"
        }
      }
    }
  ]
}
```

**Lưu ý:** shape/options thực tế của transformation JSON **phụ thuộc phiên bản và panel**; ví dụ trên chỉ cho thấy loại thông tin có thể được lưu. Hãy **xuất JSON do Grafana instance của bạn tạo ra** rồi readback, thay vì copy fragment vào production.

## 19. Bài thực hành: chọn, sắp, ẩn và rename fields có kiểm chứng

### Điều kiện lab

Có Grafana và quyền tạo/sửa dashboard **thử nghiệm**. Sử dụng Prometheus data source được phép truy cập, hoặc một SQL/TestData/source tương thích cung cấp bảng hợp lệ; Loki/Tempo là phần mở rộng nếu đã có logs/traces. Không sửa dữ liệu production để tạo lỗi.

### Phần A — Xem dữ liệu trước khi biến đổi

1. Trong Explore, chạy một query có ít nhất ba fields/series.
2. Ghi data source, time range, labels/field types, số hàng.
3. Tạo Table panel, chưa thêm transformations.
4. Mở **Inspect → Data** lưu bảng dữ liệu nguồn.
5. Ghi câu hỏi cần trả lời: “dịch vụ nào có tỷ lệ lỗi cao nhất?” hoặc “log lỗi nào mới nhất?”.
6. Quyết định các fields cần **hiển thị**, cần **giữ làm khóa/link**, cần **loại khỏi nguồn**.

### Phần B — Filter fields by name

1. Thêm **Filter fields by name**.
2. Chọn thủ công một tập field, ghi số field trước/sau.
3. Thử regex `^.+_(rps|error_pct)$` trên dữ liệu có tên theo quy ước; nếu không có, tạo tên phù hợp trên bản lab trước.
4. Thử thêm một field không nên khớp, ví dụ `checkout_trace_id`.
5. Xác nhận Time/service keys có còn nếu panel cần.
6. Nếu có dashboard variables, thử From variable và multi-select theo tính năng instance; kiểm tra kết quả cuối.
7. Disable phép lọc để chứng minh field nào bị loại.

### Phần C — Organize fields by name

1. Với nguồn một-query phù hợp, thêm **Organize fields by name**.
2. Đặt **Manual** và reorder cột: service → error ratio → latency → throughput → time.
3. Thử **Auto** nếu phiên bản hỗ trợ, ghi sự khác biệt giữa thứ tự theo field name/labels với thứ tự Manual.
4. Ẩn một field không cần nhìn, ví dụ `internal_debug` trong dữ liệu lab.
5. Rename headers có ngữ nghĩa và unit đúng.
6. Kiểm tra data links/matcher nếu trường bị ẩn/rename.
7. Save tạm bản lab, reload và đối chiếu thứ tự cột.

### Phần D — Sort by và thứ tự pipeline

1. Chuẩn bị ít nhất sáu hàng service với error ratio khác nhau.
2. Thêm **Sort by error ratio giảm dần**; quan sát hàng.
3. Thêm **Limit 5 sau Sort** và kiểm tra Top 5.
4. Đảo thử Limit trước Sort trên bản lab, ghi trường hợp sai.
5. Thử Sort theo một field sau đó **Filter fields** loại field ấy; kiểm tra vì sao Sort phải chạy trước khi bỏ khóa.
6. Thử giá trị string `"100"` và `"9"`, Convert thành Numeric có kiểm chứng, so thứ tự.
7. Hoàn tác thay đổi gây sai hoặc chỉ dùng để minh họa.

### Phần E — Rename by regex và override

1. Tạo các tên field `service_checkout_rps`, `service_payment_rps`.
2. Dùng regex `^service_(.+)_rps$`, replacement `$1`.
3. Thử field không khớp như `service_checkout_error_pct`.
4. Cố ý tạo tình huống hai fields có cùng tên sau rename trong bản lab, phát hiện và sửa.
5. Cập nhật Field override theo tên mới nếu cần.
6. Kiểm tra unit, threshold, legend, tooltip và link của các fields.
7. Save/reload và xác nhận matcher còn đúng.

### Phần F — Loki/Tempo và liên kết

1. Nếu Loki có log JSON, kiểm tra fields `Time`, `level`, `message`, `trace_id`.
2. Tạo Table tổ chức các cột theo mục tiêu điều tra.
3. Thử ẩn `trace_id` theo một cách và click link tới Tempo; nếu link sai, thay bằng cách giữ field có thể tham chiếu hợp lệ.
4. Xác minh `trace_id` giữ string nguyên vẹn.
5. Thử Sort by Time mới nhất trước trên Table logs, không kết luận đó là thứ tự cần giữ cho Time series.
6. Kiểm tra hai trace IDs khác nhau mở hai traces đúng khi tồn tại trong retention/quyền truy cập.

### Phần G — Nghiệm thu cuối

1. Dùng Query inspector kiểm tra query và variables thực thi.
2. Xem Inspect Data trước/sau từng transformation hoặc disable từng bước.
3. Đổi service, environment, time range và Multi-value/All nếu có.
4. Thử null/No data, không tự tạo xanh/0 giả.
5. Save dashboard và reload.
6. Với provisioning, xác minh source-of-truth và cấu hình sau deploy.
7. Thử bằng Viewer có quyền đúng.

### Phiếu nghiệm thu

| Mã | Điều kiện đạt |
|---|---|
| **AC-01** | Phân biệt được field/row/series/data frame/label/display name |
| **AC-02** | Dùng Filter fields by name giữ đúng cột cần thiết và không mất khóa quan trọng |
| **AC-03** | Nêu rõ khác biệt giữa Filter fields và Filter data by values |
| **AC-04** | Dùng Organize thay thứ tự cột, ẩn, rename trong đầu vào phù hợp |
| **AC-05** | Phân biệt Manual/Auto column order với Sort by rows |
| **AC-06** | Sort by và Limit đặt đúng thứ tự để tạo Top N của tập kết quả |
| **AC-07** | Rename by regex giữ định danh, không làm trùng tên hoặc đổi sai đơn vị |
| **AC-08** | Kiểm tra override sau rename và unit/threshold vẫn đúng |
| **AC-09** | Trường cần link có thể được tham chiếu đúng sau khi ẩn/đổi tên |
| **AC-10** | Chứng minh sự khác biệt giữa hide, filter và backend query projection |
| **AC-11** | Khi có nhiều queries, hiểu giới hạn Organize và kiểm chứng Join trước |
| **AC-12** | Tìm được lỗi khi variable/labels động làm tên field thay đổi |
| **AC-13** | Xử lý No data/null/zero khác nhau, không tạo tín hiệu khỏe giả |
| **AC-14** | Kiểm tra Explore, Query inspector và Inspect → Data để audit pipeline |
| **AC-15** | Save/reload/provisioning và quyền Viewer đều được thử |
| **AC-16** | Khi dùng Loki/Tempo, không nhầm log count với request count hoặc đổi trace ID thành số |

## 20. Checklist trước khi bàn giao bảng/panel

- [ ] Đã xác định **câu hỏi vận hành** và đơn vị của mỗi field.
- [ ] Đã kiểm tra **data frames gốc** trong Explore/Inspect.
- [ ] Biết field nào cần **giữ để hiển thị** và field nào cần làm **khóa join/link**.
- [ ] Filter fields by name không loại mất Time hoặc khóa định danh cần thiết.
- [ ] Regex chọn field có kiểm tra cả trường hợp khớp và không khớp.
- [ ] Organize fields chỉ dùng khi input phù hợp (đặc biệt điều kiện một query).
- [ ] **Thứ tự cột** và **thứ tự hàng** được kiểm tra riêng.
- [ ] Sort by đang dùng field đúng kiểu, đơn vị và hướng sắp xếp.
- [ ] Limit/Top N được áp **sau khi xác định đúng tập và tiêu chí sort**.
- [ ] Rename by regex không tạo hai tên giống nhau hoặc bỏ mất labels quan trọng.
- [ ] Không chỉ đổi tên để giả vờ chuyển từ seconds sang milliseconds hoặc rate sang count.
- [ ] Field override/threshold/mapping/axis khớp tên cuối sau transformations.
- [ ] Data links tới logs/traces còn hoạt động sau ẩn/rename.
- [ ] Null, No data và giá trị 0 được phân biệt.
- [ ] Variable service/environment/cluster không làm bảng mất cột ngoài ý muốn.
- [ ] Đã đối chiếu số hàng, số field và giá trị trước/sau transformations.
- [ ] Không dùng hide/filter của panel làm cách bảo vệ dữ liệu nhạy cảm.
- [ ] Đã kiểm tra hiệu năng/cost nếu backend trả nhiều fields/rows.
- [ ] Dashboard Save/reload đúng; provisioning được review/readback.
- [ ] Quyền Viewer của data sources đích phù hợp và link không lộ secrets.

## 21. Câu hỏi tự kiểm tra

1. Field và row trong một Grafana data frame khác nhau như thế nào?
2. Vì sao nhiều Prometheus series có thể cùng tên `Value` nhưng khác labels?
3. Filter fields by name khác Filter data by values ở đơn vị thao tác nào?
4. Khi nào nên dùng regex để chọn fields thay vì danh sách tên cố định?
5. Vì sao regex không khớp `Time` có thể khiến Time series bị lỗi?
6. Organize fields by name hỗ trợ những thao tác nào và có hạn chế thường gặp gì khi panel có nhiều queries?
7. Manual order và Auto order trong Organize khác nhau như thế nào?
8. Sort by thay đổi **hàng** hay **cột**?
9. Tại sao phải đặt Sort by trước Limit khi muốn Top 5?
10. Nếu một khóa sort bị Filter fields loại trước khi Sort, chuyện gì có thể xảy ra?
11. Có thể thay đổi giá trị `0,35 giây` thành `350 ms` chỉ bằng Rename by regex không?
12. Tại sao một regex quá rộng có thể làm một trường lỗi (%) biến thành tên “RPS”?
13. Hai trường có cùng display name có thể là hai series khác nhau không? Cần kiểm tra thêm gì?
14. Sau Rename, tại sao một field override by name có thể mất hiệu lực?
15. Nếu ẩn `trace_id` bằng Organize, có thể tự tin rằng data link vẫn dùng được field này không?
16. Vì sao một field nhạy cảm cần được loại ở backend/quyền truy cập thay vì chỉ Hide?
17. Khi nào Table logs nên Sort by Time giảm dần, còn Time series vẫn cần giữ thứ tự thời gian?
18. Query Instant Prometheus khác Range query thế nào khi muốn bảng xếp hạng service hiện tại?
19. Vì sao Loki `count_over_time()` không phải số HTTP requests lỗi nếu chỉ đếm log lines?
20. Một trace ID có ký tự số/hex có nên Convert field type sang number không?
21. Khi Group/Join nhiều data sources, cần kiểm tra nhãn khóa và row cardinality nào?
22. Vì sao một bảng Top 5 theo tỷ lệ lỗi không phải bảng Top 5 theo số lỗi tuyệt đối?
23. Tại sao một link Grafana được tạo thành công chưa chứng minh query đúng service và time range?
24. Query inspector và Inspect → Data khác nhau ở bước kiểm chứng nào?
25. Khi đổi dashboard variable mà bảng trống, làm sao phân biệt thiếu dữ liệu, Filter loại field và Rename làm mismatch?
26. Sau khi Save dashboard, vì sao còn cần kiểm tra provisioning/GitOps?
27. Khi nào nên chuyển việc chọn/sắp fields về query backend thay vì dùng transformations?

## Ghi nhớ

**“Chọn, sắp xếp, ẩn và đổi tên trường” là các thao tác khác nhau.** Filter fields by name chọn các cột cần giữ; Organize fields by name đổi thứ tự, ẩn/hiện hoặc rename trong đầu vào phù hợp; Rename by regex đổi tên theo quy tắc; Sort by **sắp xếp hàng theo giá trị field**, không phải vị trí cột. Thứ tự các bước có thể làm mất khóa sort, làm sai data links hoặc khiến field overrides không còn khớp.

Hãy đi theo chuỗi **query đúng → xác minh data frames → chọn fields có chủ đích → sắp cột/hàng đúng yêu cầu → rename không sai ngữ nghĩa → kiểm tra overrides và links → Save/readback**. Với Prometheus, Loki và Tempo, luôn giữ đúng đơn vị, thời gian, labels và quyền; **một panel gọn đẹp chỉ đáng tin khi người trực kiểm chứng được số liệu và ngữ cảnh của từng field**.

## Tài liệu tham khảo

- [Grafana Docs — Transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/): Filter fields by name, Organize fields by name, Rename by regex, Sort by, thứ tự và debugging transformations.
- [Grafana Learning Path — Organize fields by name](https://grafana.com/docs/learning-paths/data-transformation/organize-by-fields/): thao tác đổi thứ tự, hide/show và rename fields.
- [Grafana Docs — Query and transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/): trình biên tập query/transformations và data frames.
- [Grafana Docs — Panel inspector](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): kiểm tra dữ liệu và query của panel để nghiệm thu.
