# Giới hạn, sắp xếp và gom dữ liệu trước khi hiển thị trong Grafana

## 1. Mục tiêu: chọn đúng dữ liệu, đúng thứ tự, đúng độ chi tiết

Một dashboard quan sát hệ thống có thể nhận hàng trăm series Prometheus, hàng nghìn sự kiện Loki hoặc nhiều bản ghi từ SQL. Người trực không thể quét mọi hàng khi cần trả lời: **“Ba dịch vụ nào có nhiều lỗi nhất trong 15 phút?”**, **“Namespace nào có tổng lưu lượng cao nhất?”**, hay **“Trong các pod thuộc checkout, pod nào gần bão hòa?”**.

Trong Grafana, ba nhóm thao tác đặc biệt hữu ích là:

- **Giới hạn (Limit):** chỉ giữ một số hàng/giá trị trong kết quả, theo thứ tự đang có.
- **Sắp xếp (Sort by):** đặt các hàng theo trường, chiều tăng/giảm và quy tắc so sánh.
- **Gom nhóm (Group by):** ghép các bản ghi cùng khóa thành nhóm, rồi dùng phép tổng hợp như Sum, Count, Min, Max hoặc Mean cho những field thích hợp.

Bài học thuộc chương **Biến đổi dữ liệu** của mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`: thiết kế dashboard để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học kết hợp Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố.

### Sau bài này, người học có thể

1. Nêu chính xác **Limit**, **Sort by** và **Group by** thay đổi phần nào của data frame.
2. Xây chuỗi xử lý đúng cho **Top N theo tổng giá trị**, không nhầm “N hàng đầu” với “N giá trị lớn nhất”.
3. Chọn **khóa nhóm**, phép tổng hợp và cửa sổ thời gian theo ngữ nghĩa metrics/logs; tránh cộng trùng, trung bình tỷ lệ sai hoặc tính p95 sai.
4. Biết khi nào **gom/sắp xếp/giới hạn ở backend query** hiệu quả hơn làm sau ở Grafana.
5. Chuẩn bị dữ liệu phù hợp cho **Table, Bar chart, Stat, Time series** và drilldown.
6. Kiểm chứng **No data, null, tie, cardinality, biến dashboard, quyền và độ tươi dữ liệu** trước khi tin vào bảng Top N.

> **Nguyên tắc:** Khi muốn “Top N service theo tổng số lỗi”, thứ tự tư duy thường là **lọc phạm vi → gom đúng service → tính chỉ số → sắp xếp theo chỉ số → giới hạn N → hiển thị**. Đổi thứ tự có thể làm mất dữ liệu cần tính tổng hoặc chọn nhầm đối tượng.

## 2. Ba transformation nhìn giống nhau nhưng trả lời ba câu hỏi khác

| Thao tác | Câu hỏi nó trả lời | Đầu vào | Tác động thường thấy |
|---|---|---|---|
| **Group by** | “Những hàng nào thuộc cùng một đối tượng?” | Khóa `service`, `pod` hoặc `region` cùng các field số | Ít hàng hơn, giá trị tổng hợp mới |
| **Sort by** | “Ai đứng trước ai theo một tiêu chí?” | Field số/chuỗi/thời gian phù hợp | Thứ tự hàng thay đổi; giá trị số thường giữ nguyên |
| **Limit** | “Chỉ giữ bao nhiêu hàng?” | Frame đã có thứ tự | Hàng vượt quá giới hạn bị loại khỏi kết quả đi tiếp |

Các transformation này xử lý **data frame mà Grafana đã nhận**, không tự sửa raw samples ở Prometheus hoặc xóa log ở Loki. Chúng cũng không tự tạo quyền truy cập: bỏ một hàng trong panel **không cấm** người có quyền truy vấn backend tìm lại nó.

### 2.1. “Top N” không phải chỉ một thao tác Limit

Nếu query trả 100 hàng theo thứ tự không xác định, **Limit 10** chỉ chọn **10 hàng đầu tiên theo thứ tự hiện có**, không bảo đảm đó là 10 hàng có giá trị cao nhất. Muốn **Top 10**, cần xác định:

1. **Đại lượng xếp hạng:** lỗi tuyệt đối, tỷ lệ lỗi, p95 duration, CPU cores hay queue utilization?
2. **Đơn vị và thời gian:** count trong 15 phút hay requests/second ở thời điểm đánh giá?
3. **Đơn vị đối tượng:** service, pod, endpoint hay region?
4. **Quy tắc tính mỗi đối tượng:** Sum, Max, latest value, ratio có mẫu số?
5. **Chiều xếp:** lớn nhất trước hay nhỏ nhất trước?
6. **N:** có cần giữ tất cả nhóm đồng hạng hay chỉ N hàng?

Sau đó mới giới hạn số phần tử trên panel.

## 3. Luồng xử lý có thứ tự trong Grafana

```mermaid
flowchart LR
    A[Query / source<br/>đúng scope + time range]
    B[Data frame<br/>pod, service, errors, requests]
    C[Group by service<br/>SUM errors, SUM requests]
    D[Calculate field<br/>error_ratio = errors / requests]
    E[Sort by<br/>error_count DESC]
    F[Limit<br/>Top 3]
    G[Table / Bar chart<br/>nhãn, đơn vị, link]
    A --> B --> C --> D --> E --> F --> G
```

Transformations trong Panel editor được **thực hiện theo thứ tự cấu hình**. Bước sau nhận đầu ra từ bước trước; nếu bước trước bỏ một field mà bước sau cần, pipeline sẽ không tính đúng. Tên, vị trí các nút và khả năng của từng transformation có thể thay đổi theo phiên bản Grafana hoặc plugin, nhưng **thứ tự xử lý dữ liệu vẫn là yếu tố phải kiểm tra**.

Ví dụ ba lỗi thứ tự:

- **Limit trước Group by:** bỏ bớt bản ghi pod trước khi cộng service ⇒ tổng service sai.
- **Limit trước Sort by:** lấy hàng đầu không nhất thiết có giá trị lớn nhất ⇒ Top N sai.
- **Sort by error_count trước Group by:** xếp thứ tự các **pod** chứ không phải service đã cộng; thứ tự xếp sau khi Group by có thể khác hoặc không được giữ.

Nếu mục tiêu là Top N **theo tỷ lệ lỗi**, cần **tính tỷ lệ từ tổng tử và tổng mẫu số trước rồi mới Sort by tỷ lệ**, không xếp theo error_count chỉ vì cả hai đều có chữ “lỗi”.

## 4. Bộ dữ liệu mẫu xuyên suốt

Giả sử cùng một cửa sổ 15 phút tại `prod` có dữ liệu đã đếm đúng một lần tại cùng điểm instrumentation:

| service | pod | errors_5xx | requests_total |
|---|---|---:|---:|
| checkout | checkout-a | 90 | 9.000 |
| checkout | checkout-b | 100 | 1.000 |
| catalog | catalog-a | 16 | 8.000 |
| payment | payment-a | 20 | 500 |
| payment | payment-b | 0 | 500 |
| search | search-a | 40 | 2.000 |

**Tất cả số liệu trong bảng chỉ là giả định để thực hành.** Giả sử các nhóm pod không ghi trùng một request, cùng environment, cùng thời gian và error_count thuộc requests_total. Nếu cùng một request được gateway lẫn service ghi nhận thì việc cộng có thể đếm trùng.

### 4.1. Group by service

Chọn `service` làm khóa; tính **Sum** cho `errors_5xx` và `requests_total`:

| service | SUM(errors_5xx) | SUM(requests_total) |
|---|---:|---:|
| checkout | **190** | **10.000** |
| catalog | **16** | **8.000** |
| payment | **20** | **1.000** |
| search | **40** | **2.000** |

Đây là bảng **4 service**, khác bảng gốc **6 pod**. Phép Group by vừa **thay số hàng**, vừa **tính giá trị mới**.

### 4.2. Tính tỷ lệ lỗi sau khi gom

Với mỗi service:

\[
\text{5xx ratio} = \frac{\sum \text{errors}_{5xx}}{\sum \text{requests}_{total}}
\]

| service | Errors | Requests | 5xx ratio |
|---|---:|---:|---:|
| checkout | 190 | 10.000 | **1,90%** |
| catalog | 16 | 8.000 | **0,20%** |
| payment | 20 | 1.000 | **2,00%** |
| search | 40 | 2.000 | **2,00%** |

Nếu `requests_total = 0`, tỷ lệ không xác định; không tự gán 0% chỉ để có biểu đồ đẹp. Trong Grafana, nếu tạo field tỷ lệ bằng **Add field from calculation**, hãy bảo đảm dữ liệu numeric và xử lý rõ trường hợp chia cho 0; việc thực hiện ngay trong query backend thường cho phép quy tắc tính được kiểm chứng và tái sử dụng tốt hơn.

### 4.3. Sắp xếp và giới hạn theo **số lỗi**

**Sort by Errors DESC**, rồi **Limit 3**:

| Thứ tự | service | Errors | 5xx ratio |
|---:|---|---:|---:|
| 1 | checkout | 190 | 1,90% |
| 2 | search | 40 | 2,00% |
| 3 | payment | 20 | 2,00% |

Trong trường hợp này, catalog bị loại khỏi panel vì chỉ có 16 lỗi. Kết luận đúng là **“Top 3 theo số HTTP 5xx trong 15 phút”**, không phải “Top 3 dịch vụ nguy hiểm nhất”, vì còn phải xét mẫu số, loại request, mức độ ảnh hưởng và SLO.

### 4.4. Sắp xếp và giới hạn theo **tỷ lệ lỗi**

**Sort by 5xx ratio DESC**, rồi **Limit 3** sẽ chọn:

| Thứ hạng theo tỷ lệ | service | Errors | 5xx ratio |
|---:|---|---:|---:|
| 1–2 | payment | 20 | 2,00% |
| 1–2 | search | 40 | 2,00% |
| 3 | checkout | 190 | 1,90% |

Payment và search **đồng hạng 2%**. Thứ tự đứng trước giữa chúng cần **quy tắc phụ** nếu dashboard muốn ổn định, chẳng hạn error_count DESC rồi service ASC. Không nên hứa rằng một lần Sort by trong mọi phiên bản Grafana đều hỗ trợ đa khóa; khi cần thứ tự quyết định và tái lập được, có thể dùng `ORDER BY` đa trường ở SQL hoặc logic ranking tại backend.

**Cảnh báo:** dữ liệu traffic thấp có thể tạo tỷ lệ cao không ổn định. Một service có 1 lỗi trên 2 request là **50%**, nhưng không có cùng mức ảnh hưởng tuyệt đối với service có 500 lỗi trên 100.000 request. Muốn tránh kết luận sai nên hiển thị **tử số, mẫu số và tỷ lệ** cạnh nhau, có ngưỡng tối thiểu về độ tin cậy khi chính sách vận hành yêu cầu.

## 5. Cấu hình Group by trong Grafana

### 5.1. Khóa gom nhóm là quyết định nghiệp vụ

Ví dụ một bảng có các field:

```text
environment | namespace | service | pod | errors_5xx | requests_total
```

Ta có thể chọn:

- `Group by service`: cộng mọi pod thuộc service, nhưng phải giữ đúng environment/tenant.
- `Group by namespace, service`: phân biệt các namespace có service cùng tên.
- `Group by environment, service`: tách prod khỏi staging.
- `Group by pod`: so pod, **không** so service tổng.

Nếu dashboard cho phép người xem chọn nhiều environments và nhóm **chỉ theo service**, checkout của `prod` và `staging` có thể bị cộng chung. Đó là kết quả toán học hợp lệ của Group by nhưng **sai câu hỏi vận hành**. Hãy kiểm tra biến/dashboard scope và dùng khóa đầy đủ.

### 5.2. Chọn phép aggregate cho từng field

| Field | Câu hỏi | Aggregate thường có ý nghĩa | Cảnh báo |
|---|---|---|---|
| `errors_5xx` | Tổng lỗi từ các pod không đếm trùng | **Sum** | Nếu cùng request ở nhiều điểm đo, Sum đếm trùng |
| `requests_total` | Tổng request trong cùng cửa sổ | **Sum** | Raw counter tích lũy giữa pod không tự là số request trong cửa sổ |
| `queue_depth` | Tổng số việc đang chờ qua queue độc lập | **Sum** khi các queue không trùng | Nếu queue chung bị nhiều pod báo lại, Sum sai |
| `cpu_cores` | Tổng cores sử dụng | **Sum** khi đúng phạm vi | Không tự thành tỷ lệ CPU capacity |
| `max_queue_depth` | Pod có queue lớn nhất | **Max** | Không cho biết tổng queue |
| `last_observed_at` | Độ tươi các điểm | Max để xem bản mới nhất, **Min** để tìm nguồn cũ nhất | Đừng tự coi timestamp Max là mọi pod đều mới |
| `error_ratio` | Tỷ lệ lỗi tổng theo service | **Tính từ Sum(errors)/Sum(requests)** | Mean của các ratio pod thường sai |
| `p95_seconds` | Phân vị 95 của toàn service | Cần histogram/distribution gốc | Mean/Max của p95 pod không tạo p95 toàn service |

**Group by không tự hiểu ngữ nghĩa field.** Nó chỉ áp phép aggregate mà người thiết kế chọn; mỗi phép cần trả lời đúng câu hỏi đo lường.

### 5.3. Cách thao tác ở Panel editor

1. Mở panel, xác minh query và **frame đầu vào** bằng Table/Inspect.
2. Trong **Transformations**, thêm **Group by** nếu phiên bản/visualization hỗ trợ.
3. Đánh dấu những field dùng làm **Group by** (ví dụ `environment, service`).
4. Với các numeric fields, chọn phép **Calculate** phù hợp (Sum/Count/Min/Max/Mean tùy nhu cầu).
5. Kiểm tra số hàng từ 6 pod còn 4 service như ví dụ; so phép cộng bằng tay một service.
6. Nếu cần ratio, thêm field tính **sau khi đã gom tử/mẫu** hoặc tính bằng query backend.
7. Đặt field display/overrides **sau** khi xác định raw value; dùng Unit Percent (0–1) nếu ratio raw là 0–1.

Không nên bỏ các field khóa tenant/environment chỉ để bảng ngắn hơn nếu điều đó làm các đối tượng khác nhau bị gộp lại. Có thể **giữ khóa trong phép Group by và ẩn khỏi phần trình bày** nếu phạm vi đã được đảm bảo và việc ẩn không gây hiểu lầm.

## 6. Sort by: chọn tiêu chí, chiều và thứ tự ổn định

### 6.1. Sắp xếp theo số hay theo chữ?

| Field | Kiểu mong đợi | Ví dụ thứ tự |
|---|---|---|
| `errors_5xx` | **Number** | 190, 40, 20, 16 khi DESC |
| `error_ratio` | **Number** | 0.020, 0.019, 0.002 khi DESC |
| `service` | **String** | Catalog, checkout, payment theo quy tắc so chữ |
| `Time` | **Time** | Mới nhất/trước nhất theo timestamp |
| `"100"`, `"20"` | **String**, nếu chưa convert | Có thể sắp xếp theo thứ tự từ điển, không phải số học |

Ví dụ nếu một API trả chuỗi `"9"`, `"80"`, `"100"`, sắp xếp theo string có thể khác sắp xếp 9, 80, 100 dưới kiểu number. Nếu cần xếp hạng số, xác minh field type; dùng **Convert field type** hoặc sửa query để trả number đúng, rồi mới Sort by.

### 6.2. Ascending và descending

- **DESC** thường phù hợp để tìm số lỗi lớn nhất, request rate cao nhất, hàng đợi đầy nhất.
- **ASC** có thể phù hợp để tìm **remaining capacity thấp nhất**, số pod Ready ít nhất hoặc availability thấp nhất.
- Với một chỉ số không có chiều tốt/xấu như `requests/s`, thứ tự cao nhất không tự đồng nghĩa ưu tiên xử lý.

Nếu bảng có cả `error_count` và `error_ratio`, người dùng cần biết đang sort theo cột nào. Tiêu đề nên ghi **“Top 10 by HTTP 5xx count – 15m”** thay vì chỉ **“Top Errors”**.

### 6.3. Đồng hạng và ổn định

Hai service cùng 2% error ratio có thể đổi chỗ qua các lần refresh nếu nguồn hoặc phép Sort không quy định tie-break. Khi bảng Top N chỉ cho 3 hàng, những phần tử ở ranh giới có thể lúc hiện lúc biến mất dù giá trị vẫn bằng nhau.

Nếu yêu cầu thứ tự tái lập được để báo cáo:

1. Đặt tiêu chí chính như `error_count DESC`.
2. Thêm tiêu chí phụ rõ nghĩa, ví dụ `service ASC`, nếu backend hỗ trợ.
3. Khi cần chọn tất cả các đối tượng đồng hạng tại hạng N, **LIMIT N** thông thường không thực hiện điều đó; cần chính sách đồng hạng và phép ranking riêng.

Trong Grafana Table, người xem có thể bấm header cột để **thay sort tương tác**; việc đó không nhất thiết thay **thứ tự transformations lưu trong dashboard** hoặc bảo đảm Limit sẽ được tính lại như ý khi tương tác. Hãy kiểm chứng chính xác hành vi trên phiên bản/visualization đang chạy.

## 7. Limit: giảm số hàng được đưa sang bước hiển thị

### 7.1. Limit giới hạn cái gì?

Transformation **Limit** thường áp một mức giới hạn số hàng trong frame kết quả tại vị trí nó được đặt. Nếu frame có nhiều hàng, những hàng **sau giới hạn theo thứ tự hiện tại** không còn được truyền tới các bước tiếp. Với query có nhiều frames/series, hành vi giới hạn theo frame và cách tổ chức data frames có thể cần kiểm tra trên plugin/phiên bản cụ thể.

**Limit không tự là “Top N”.** Limit sau khi Sort by trên giá trị tổng đã gom mới tạo đúng bảng Top N theo ý nghĩa đã xác định.

### 7.2. Phân biệt ba cách giới hạn

| Cơ chế | Giới hạn ở đâu? | Điểm cần nhớ |
|---|---|---|
| **`LIMIT N` / `ORDER BY` trong SQL** | Backend query | Có thể giảm số hàng truyền về nếu query tối ưu đúng |
| **PromQL `topk(N, expr)`** | Backend Prometheus | Lựa chọn N series theo giá trị tại từng thời điểm đánh giá; cần hiểu Instant vs Range |
| **Grafana Limit transformation** | Sau khi query trả data frame | Chỉ giảm dữ liệu được xử lý/hiển thị tiếp, **không mặc nhiên giảm query backend** |
| **Table pagination / số hàng trên trang** | Lớp giao diện Table | Chỉ đổi lượng hàng hiển thị cùng lúc; không đồng nghĩa loại hàng khỏi frame/query |
| **Max data points / Min interval** | Độ phân giải/step theo thời gian | Không phải Top N service hoặc Limit số đối tượng |

Đừng giới hạn 10 hàng ở Grafana rồi kết luận datasource chỉ truy vấn 10 hàng. Nếu đã tải 100.000 bản ghi từ SQL/Loki, Limit ở panel thường **không hoàn tác được chi phí backend/truyền dữ liệu**. Muốn tối ưu, hãy xem khả năng **pushdown aggregation/sort/limit** vào query.

### 7.3. Limit và tính công bằng giữa các đối tượng

Giả sử query trả một frame có thứ tự pod ngẫu nhiên. Limit 5 sẽ giữ một tập pod có thể thay đổi theo lần chạy. Nếu panel hiển thị “Top 5 pod”, đó là nhãn sai. Trước khi giới hạn:

- Đảm bảo đã tính metric **cho từng pod**.
- Sort theo metric đó.
- Có quy tắc khi đồng hạng và khi số pod thay đổi.
- Ghi rõ phạm vi environment, namespace và cửa sổ thời gian.

Không dùng Limit để “che” các dịch vụ bị lỗi nhưng có giá trị thấp hơn khi câu hỏi cần **phân tích toàn bộ ảnh hưởng**. Một dashboard Top N nên có link/Table đến danh sách đầy đủ khi điều tra.

## 8. Đổi thứ tự sẽ tạo ra kết quả sai thế nào?

### 8.1. Limit 3 ngay trên bảng pod rồi mới Group by

Bảng mục 4 có thứ tự:

1. checkout-a: 90 lỗi;
2. checkout-b: 100 lỗi;
3. catalog-a: 16 lỗi;
4. payment-a: 20 lỗi;
5. payment-b: 0 lỗi;
6. search-a: 40 lỗi.

**Limit 3** trước sẽ chỉ giữ hai checkout pod và một catalog pod. Group by sau đó trả checkout=190, catalog=16, **mất payment và search**. Một bảng này hoàn toàn không còn mô tả “Top 3 service” của hệ thống, dù phép Sum trên ba hàng còn lại được tính đúng.

### 8.2. Sort by errors DESC ở mức pod, rồi Limit 3 và Group by

Nếu sort trên **pod errors**, ba pod đầu có thể là checkout-b=100, checkout-a=90 và search-a=40. Group by sau đó cho checkout=190 và search=40, **không có payment**, không bảo đảm đó là một pipeline duy trì đủ các service Top N khi dữ liệu thay đổi.

Một service gồm rất nhiều pod có giá trị lỗi từng pod thấp nhưng **tổng cao** có thể hoàn toàn bị bỏ khỏi Top N nếu Limit được áp ở mức pod.

### 8.3. Group by → Sort → Limit

Gom tất cả pod thành tổng theo service, sau đó sort tổng lỗi DESC và limit 3 mới trả **checkout, search, payment** như mục 4.3. Đó là chuỗi thích hợp cho câu hỏi **Top 3 theo tổng lỗi**.

### 8.4. Tính tỷ lệ trước khi gom và lấy Mean

Ví dụ hai pod checkout:

| pod | Errors | Requests | Ratio |
|---|---:|---:|---:|
| checkout-a | 90 | 9.000 | 1% |
| checkout-b | 100 | 1.000 | 10% |

**Mean(1%, 10%) = 5,5%**, nhưng tỷ lệ service đúng theo tổng request là:

\[
\frac{90+100}{9000+1000}=0.019=1.9\%
\]

Vì các mẫu số không bằng nhau, **trung bình tỷ lệ theo pod không phải tỷ lệ lỗi của service**. Quy trình hợp lý: Sum lỗi, Sum requests rồi chia. Việc cấu hình Unit Percent sau đó chỉ định dạng số, không cứu được công thức đã sai.

## 9. Backend query trước hay Grafana transformations trước?

Hai cách có thể cho kết quả giống nhau nếu đúng logic, nhưng khác chi phí và tính tái sử dụng.

| Tiêu chí | Gom/sort/limit ở backend | Gom/sort/limit trong Grafana |
|---|---|---|
| Khối lượng dữ liệu truyền | Có thể giảm nhiều nếu backend trả kết quả đã gọn | Backend vẫn có thể trả nhiều frames/rows |
| Hiệu quả thống kê | Engine biết ngữ nghĩa counter, histogram, SQL aggregate | Người viết phải tự đảm bảo Sum/Mean/rate đúng |
| Liên kết nhiều datasource | Khó hơn nếu dữ liệu nằm ở nhiều nguồn khác nhau | Có thể join các bảng nhỏ sau khi query |
| Tái sử dụng | Query, view, recording rule hoặc API có thể dùng lại | Thường bị giới hạn trong panel cụ thể |
| Khả năng debug | Kiểm tra query và response tại nguồn | Kiểm tra từng bước transformation và frame |
| Rủi ro | Query quá rộng, cardinality cao, ORDER/LIMIT sai | Join nhân hàng, group sai, limit trước sort, thiếu source fields |

**Quy tắc thực hành:** Nếu chỉ cần **Top 10 trong số hàng trăm nghìn dòng SQL**, nên tổng hợp và sắp xếp/giới hạn ở SQL. Nếu cần ghép **một bảng metrics nhỏ** với **bảng owner/service inventory** trong cùng dashboard, transformations có thể hợp lý. Hãy kiểm tra query cost, dữ liệu truyền và khả năng đo lỗi trước khi chọn.

## 10. SQL: ví dụ chuẩn để tạo Top N có thứ tự rõ

Giả sử PostgreSQL có bảng giả định `http_request_events`, mỗi hàng đại diện **một request** với `created_at`, `service`, `environment` và `status_code`. Muốn Top 3 service theo **số HTTP 5xx trong dashboard time range**:

```sql
SELECT
    service,
    COUNT(*) AS requests_total,
    COUNT(*) FILTER (
        WHERE status_code BETWEEN 500 AND 599
    ) AS errors_5xx,
    COUNT(*) FILTER (
        WHERE status_code BETWEEN 500 AND 599
    )::numeric / NULLIF(COUNT(*), 0) AS error_ratio
FROM http_request_events
WHERE $__timeFilter(created_at)
  AND environment = 'prod'
GROUP BY service
ORDER BY errors_5xx DESC, service ASC
LIMIT 3;
```

**Lưu ý:**

1. `$__timeFilter(created_at)` là macro của Grafana PostgreSQL datasource, không phải PromQL/LogQL.
2. `GROUP BY service` gom từ request events thành service.
3. `COUNT(*) FILTER` tạo tử số 5xx và tổng mẫu số từ **cùng tập event**.
4. `NULLIF(COUNT(*), 0)` xử lý mẫu số 0 bằng kết quả null thay vì chia 0; trong dữ liệu nhóm thực có ít nhất một hàng, nhưng logic vẫn rõ ràng.
5. `ORDER BY errors_5xx DESC, service ASC` đặt tiêu chí và tie-break ổn định.
6. `LIMIT 3` diễn ra **sau** phép tổng hợp và ORDER BY của query, trả Top 3 theo số lỗi.

Nếu mục tiêu là **Top 3 theo tỷ lệ lỗi**, đổi thành `ORDER BY error_ratio DESC, errors_5xx DESC, service ASC`. Tuy nhiên, khi số request cực thấp, tỷ lệ dễ dao động; cần hiển thị mẫu số và cân nhắc chính sách thống kê, chẳng hạn ngưỡng traffic tối thiểu đã được nhóm xác nhận. Không tự thêm bộ lọc mẫu số mà không ghi rõ nó làm thay population.

### 10.1. SQL dùng LIMIT nhưng không ORDER BY

```sql
SELECT service, COUNT(*) AS errors_5xx
FROM http_request_events
WHERE $__timeFilter(created_at)
  AND status_code BETWEEN 500 AND 599
GROUP BY service
LIMIT 3;
```

Query này **không đảm bảo Top 3 có nhiều lỗi nhất**, vì không xác định thứ tự. SQL backend được phép trả bất kỳ ba nhóm phù hợp. Đây là lỗi logic, không phải lỗi hiển thị Grafana.

### 10.2. Giới hạn trong subquery trước aggregation

Nếu viết một subquery `LIMIT 100` trên raw events rồi mới đếm lỗi theo service, bạn sẽ tính **tỷ lệ và tổng trên 100 event được chọn**, không phải toàn bộ time range. Muốn sampling, phải mô tả đúng phương pháp và không gắn nhãn “Toàn bộ traffic” cho kết quả từ tập đã giới hạn.

### 10.3. Quyền và hiệu năng

Thực thi query với tài khoản **read-only**, giới hạn nguồn/tenant theo quyền thật. Sắp xếp/aggregate có thể nặng nếu bảng lớn, cần indexes/partition phù hợp và xem execution plan bằng công cụ quản trị được phép; không suy rằng `LIMIT 3` luôn khiến database chỉ đọc ba hàng. Query phải tính các nhóm trước khi biết ba nhóm đứng đầu.

## 11. Prometheus: tổng hợp và chọn Top K ở backend

Prometheus dữ liệu là **time series**, không phải sẵn một bảng event theo từng request. Giả sử có counter `http_requests_total{service,environment,status,pod}`. Trước tiên xác minh metric/labels trong Explore.

### 11.1. Top 3 service theo tốc độ HTTP 5xx

```promql
topk(
  3,
  sum by (service) (
    rate(
      http_requests_total{
        environment="prod",
        status=~"5.."
      }[5m]
    )
  )
)
```

Diễn giải:

- `rate(counter[5m])` trả **requests/second** cho lỗi 5xx, không phải count 5xx trong 5 phút.
- `sum by (service)` tổng hợp các series/pod theo service, nếu điểm instrument không đếm trùng.
- `topk(3, ...)` chọn ba service theo tốc độ 5xx cao nhất **ở mỗi thời điểm đánh giá**.

Kết quả có thể đưa vào **Stat/Table/Bar gauge** sau khi chuẩn hóa dạng dữ liệu nếu mục tiêu là một snapshot, hoặc Time series nếu muốn xem các đường. Đặt title **“Top 3 services by HTTP 5xx/s”**, không gọi là “Top 3 error ratios”.

### 11.2. Top 3 service theo tỷ lệ HTTP 5xx

```promql
topk(
  3,
  (
    sum by (service) (
      rate(
        http_requests_total{
          environment="prod",
          status=~"5.."
        }[5m]
      )
    )
    /
    sum by (service) (
      rate(
        http_requests_total{
          environment="prod"
        }[5m]
      )
    )
  )
)
```

Query trả **tỷ số 0–1** của các service có mẫu số hợp lệ. Với Grafana, chọn Unit **Percent (0.0–1.0)**; raw `0.02` được hiển thị 2%. Đây là **Top 3 tỷ lệ lỗi**, có thể khác **Top 3 số lỗi tuyệt đối**. Hãy xem tổng request/s để tránh đánh giá quá mức tỷ lệ trên ít request.

### 11.3. Instant và Range: tập Top K có thể đổi theo thời gian

Đây là điểm cần đặc biệt lưu ý:

- Với **Instant query**, `topk(3, expr)` chọn Top 3 **ở đúng thời điểm đánh giá**. Khi muốn bảng snapshot, đây thường là lựa chọn rõ ràng.
- Với **Range query**, Prometheus đánh giá biểu thức qua **nhiều timestamp**. Top 3 ở 10:00 có thể khác Top 3 ở 10:10; vì vậy biểu đồ Time series có thể hiển thị **nhiều hơn ba service trên toàn khoảng** do các service khác nhau lần lượt lọt Top 3.
- Không kết luận “đã dùng `topk(3)` thì bảng/biểu đồ Range luôn chỉ có tối đa ba đường trong toàn thời gian”.

Muốn **ba service cố định theo tổng lỗi trong toàn khoảng** rồi hiển thị lịch sử của chính ba service đó, cần một cách chọn cohort có tiêu chí trên **toàn khoảng** và áp vào truy vấn lịch sử. Đây là bài toán khác với `topk` theo từng bước; có thể dùng query/recording logic ở backend, biến query chọn dịch vụ hoặc quy trình hai giai đoạn được kiểm chứng. Không chỉ thêm Grafana Limit 3 vào những hàng đầu của một Range frame rồi tin rằng đã chọn cohort ổn định.

### 11.4. Topk khác Limit transformation

`topk` chạy tại **Prometheus** và có ngữ nghĩa chọn series; Grafana `Limit` thường giới hạn **hàng của frame sau khi nhận query**. Với một Time series dài, Limit 10 hàng có thể cắt **10 timestamp đầu**, chứ không phải giữ **10 service có giá trị cao nhất**. Cần xem loại frame/time series và conversion trước khi áp.

## 12. Loki: gom và xếp hạng log mà không nhầm với requests

Loki lưu log streams; có thể tạo metric series từ logs bằng **LogQL metric queries**. Giả sử log có label `service` và `environment`.

### 12.1. Top 3 service theo số dòng timeout trong 15 phút

```logql
topk(
  3,
  sum by (service) (
    count_over_time(
      {environment="prod"} |= "timeout" [15m]
    )
  )
)
```

Query này trả số **log lines chứa chuỗi timeout trong cửa sổ 15 phút** theo service. Nó không tự là **HTTP 5xx count**, vì một request có thể tạo nhiều log hoặc không có log nào; một dòng timeout cũng có thể đến từ background job.

### 12.2. Top 3 service theo tốc độ log timeout

```logql
topk(
  3,
  sum by (service) (
    rate(
      {environment="prod"} |= "timeout" [5m]
    )
  )
)
```

Giá trị là **log lines/second**; không gắn Unit requests/s và không dùng ngưỡng HTTP error ratio cho số này. Hành vi tập Top K biến động theo từng thời điểm của Range query cần được kiểm tra tương tự khái niệm đánh giá theo thời gian; không coi `Topk` snapshot là bảng “Top trong toàn khoảng”.

### 12.3. Logs view và sắp xếp sự kiện

Nếu mục tiêu là **đọc 20 dòng log gần nhất** của checkout, dùng chế độ query logs/time range và cách sắp xếp theo timestamp được **Loki/Grafana hỗ trợ**. Đừng chỉ áp Limit 20 lên một tập logs đã có thứ tự không rõ: nó không bảo đảm giữ **20 sự kiện mới nhất**. Cần kiểm tra chiều sort theo Time, query direction, giới hạn kết quả của data source và timestamp chính xác.

Nếu muốn **đếm log theo service**, dùng metric query/aggregation; nếu muốn **đọc nội dung log**, dùng Logs/Explore. Không tự chuyển một bảng log có 100 hàng thành “số lỗi 100” nếu log stream có thể đếm trùng hoặc bị sampling.

## 13. Tempo: không áp Top N của span lên chất lượng toàn dịch vụ tùy tiện

Tempo cung cấp traces/spans theo điều kiện truy vấn như:

```traceql
{ resource.service.name = "checkout" }
```

Một truy vấn TraceQL tìm traces liên quan service **không tự là số request toàn phần hoặc p95 latency**. Nếu cần danh sách một số trace chậm để xem:

- Phải hiểu query/sort/limit được **Tempo data source hoặc plugin đang chạy** hỗ trợ ra sao; không suy rằng Grafana Limit trên Table tạo đúng danh sách trace chậm nhất của cả hệ thống.
- Traces có thể **sampling**, không đầy đủ mọi request; retention hoặc giới hạn kết quả search có thể che các trace khác.
- Một trace có nhiều spans. Sort từng span duration rồi chọn N spans không tương đương **Top N requests chậm nhất**.
- Một trace 800 ms không được gọi là **p95** chỉ vì nó đứng đầu danh sách đã sắp.

Khi từ Top 3 service nhiều lỗi trong Prometheus mở Loki để tìm timeout, rồi mở Tempo qua `trace_id` (nếu có), phải giữ **service, environment, time range, quyền và trace context**. Việc Group/Sort/Limit ở một panel không tự truyền các filter sang nguồn khác; cần data links/variables được thiết kế rõ.

## 14. Chuẩn bị data frame cho Table, Bar chart và Time series

### 14.1. Table: nhìn ra Top N và số cụ thể

Table phù hợp với `service, errors, requests, ratio`. Một pipeline thường là:

1. Query trả mỗi pod một hàng đã được tính số request/lỗi **trong cùng cửa sổ**.
2. Group by `service` và Sum các counts.
3. Calculate ratio từ tổng lỗi/tổng requests.
4. Sort by `errors DESC`.
5. Limit 10.
6. Đặt Field options/Overrides: errors và requests là counts, ratio là Percent 0–1.

Đừng chỉ click sort ở Table sau khi Limit đã cắt dữ liệu và coi đó là Top N toàn bộ population. Nếu cần đảm bảo thứ tự trước giới hạn, đặt Sort transformation **trước** Limit hoặc dùng backend ORDER BY/LIMIT.

### 14.2. Bar chart: một category, một chỉ số xếp hạng

Với Top 5 services theo error count, Bar chart có category `service` và numeric field `errors_5xx`. Đặt trục bắt đầu từ 0 khi dùng chiều cao cột để so số lượng; sắp thứ tự theo lỗi DESC. Nếu đồng thời hiển thị error ratio %, phải phân biệt **khác unit**; không stack chúng thành một tổng.

Màu đỏ có thể dành cho lỗi ở dashboard, nhưng **không đồng nghĩa** với Grafana Alerting. Nên có Table/tooltip cho requests_total để người trực không chỉ đọc một số lỗi mà thiếu mẫu số.

### 14.3. Time series: giữ trật tự timestamp

**Cẩn trọng:** Sort by theo một giá trị ở mức **row** của time series có thể làm **sai trật tự thời gian** nếu đưa frame đã sort sang visualization cần thứ tự `Time`. Đối với Time series, mục tiêu thường là:

- Sắp theo **timestamp** để giữ diễn biến, không đảo các điểm theo độ lớn chỉ để trông như ranking.
- Giảm số **series/label cardinality** ở query nếu cần chọn Top K, không áp một Limit hàng tùy tiện làm mất phần lớn thời gian.
- Dùng **step/max data points/min interval** phù hợp để kiểm soát độ phân giải, không nhầm đó là giới hạn Top N đối tượng.

Nếu muốn Top 10 theo **giá trị hiện tại**, có thể làm **Instant query** rồi Table/Bar chart. Nếu muốn lịch sử của Top 10 được chọn theo **cả khoảng**, phải định nghĩa cách chọn cohort rõ và dùng truy vấn lịch sử tương ứng.

### 14.4. Stat/Gauge: Reduce có ý nghĩa riêng

Stat/Gauge thường hiển thị một giá trị đại diện qua `Last`, `Max`, `Mean` hay phép tính khác, tùy query và Value options. **Reduce transformation** có thể thay frame cho bước sau; **Calculation trong Value options** chọn đại diện hiển thị ở visualization. Cả hai có thể đổi ý nghĩa con số nhưng **khác với Unit/Decimals** chỉ định dạng.

Ví dụ Gauge “Queue hiện tại” nên dùng một giá trị tương đối mới; nếu nó hiển thị `Max trong 24h` phải đổi title thành “Queue peak – 24h” hoặc giải thích rõ. Limit không phải biện pháp chọn Last đúng nghĩa.

## 15. Null, No data, giá trị cũ và thứ tự trước/sau khi lọc

| Tình huống | Tác hại nếu bỏ qua | Hướng kiểm chứng |
|---|---|---|
| Null ở field xếp hạng | Một số hàng lên/xuống vị trí không mong muốn | Xác định null sorting và thiếu dữ liệu |
| Không có series của một service | Service biến mất khỏi bảng Top N | So inventory, scrape status, quyền và time range |
| `requests_total=0` | Ratio chia 0/NaN | Không tự cho 0% lỗi; hiển thị undefined/missing rõ |
| Giá trị Last đã cũ | “Top current” dựa trên mẫu stale | Hiển thị/kiểm tra observed_at, scrape/ingest freshness |
| Join sai khóa | Nhân errors/requests trước Group by | Kiểm tra uniqueness, số hàng trước/sau Join |
| Filter trước Group by | Nhóm chỉ từ một phần dữ liệu | Phân biệt có chủ đích “các pod đang lỗi” vs “tổng service” |
| Sort trước Calculate | Chưa có field xếp hạng | Đặt Calculate trước Sort |
| Limit sau Sort trên string `"100"` | Thứ tự từ điển sai số học | Sửa type numeric trước Sort |
| Limit chỉ tác động hàng của một frame | Nhiều series/frame vẫn hiện | Kiểm tra Inspect và hình dạng frames |

### 15.1. “0 lỗi” không giống “không có dữ liệu”

Một service có metrics đầy đủ và đúng cửa sổ, `errors_5xx=0` có thể được xếp cuối bảng theo errors. Nhưng một service **không phát metrics** có thể không có hàng trong kết quả; nếu dashboard chỉ hiển thị Top 10, người trực dễ tưởng service này không có lỗi. Nên có panel hoặc quy trình **đối chiếu danh sách service cần giám sát với danh sách đang có telemetry**, đặc biệt trong ca trực.

### 15.2. Vì sao chỉ lọc service có lỗi trước khi Group by có thể sai?

Giả sử bộ dữ liệu pod có một pod payment không lỗi (0 errors, 500 requests). Nếu **Filter errors > 0** trước khi Group by, pod payment-b bị loại, sau đó payment chỉ còn **20 errors / 500 requests = 4%**.

Tỷ lệ đúng trên toàn service là **20 / (500+500) = 2%**. Lọc các hàng “không lỗi” trước khi tính mẫu số làm tỷ lệ **tăng giả**. Muốn lọc service có lỗi, **Group by và Calculate ratio trên toàn tập trước**, rồi mới Filter service theo số lỗi hoặc ngưỡng nghiệp vụ.

### 15.3. Time window phải thống nhất

Không cộng `errors_5xx` của 15 phút với `requests_total` của 1 giờ. Không so một service theo `rate(...[1m])` với service khác theo `rate(...[15m])` rồi sort như cùng một metric. Nếu dữ liệu phân nhóm theo thời gian, cần xác định **cửa sổ tính**, timezone và evaluation time trước khi so Top N.

## 16. Kiểm chứng bằng Explore, Inspect và Query inspector

### 16.1. Quy trình kiểm tra

1. **Explore:** chạy query gốc; xác nhận datasource, labels, unit, time range và số hàng/series.
2. **Query inspector:** xem query sau khi nội suy variables/macros, response và số điểm trả về nếu plugin hỗ trợ.
3. **Inspect data:** xem cấu trúc frame, field names/types, số hàng; kiểm tra thao tác có hiển thị dữ liệu trước/sau transformations hay không theo phiên bản.
4. **Transformations:** xác nhận thứ tự, ví dụ Group by → Calculate → Sort by → Limit → Organize fields.
5. **Đối chiếu phép cộng thủ công:** checkout 90+100=190; payment 20+0=20; tỷ lệ payment 20/(500+500)=2%.
6. **Đổi tiêu chí Sort:** errors DESC khác error_ratio DESC. Sửa title theo đại lượng.
7. **Thử các biên:** Top 1/3/5, đồng hạng, null, duplicate key, thiếu service, traffic bằng 0.
8. **Đổi variables:** `environment`, `namespace`, `service`; xem grouping có vô tình trộn tenant không.
9. **Đối chiếu chi phí query:** số hàng backend trả và số hàng sau Limit; không đoán Limit đã tối ưu datasource.
10. **Lưu mô tả panel:** tiêu chí Top N, unit, time window, group key, sort direction, tie-break và chính sách dữ liệu thiếu.

### 16.2. Sơ đồ chẩn đoán kết quả Top N bất thường

```mermaid
flowchart TD
    A[Bảng Top N có giá trị/thứ tự lạ]
    B{Query gốc đúng nguồn,<br/>scope và time range?}
    C[Sửa selector, quyền,<br/>đơn vị và window]
    D{Group key và aggregate<br/>đúng ý nghĩa?}
    E[Kiểm tra join, đếm trùng,<br/>Sum/Mean, mẫu số]
    F{Field sort là number<br/>và tiêu chí đúng?}
    G[Convert type / Calculate,<br/>Sort DESC/ASC]
    H{Limit sau Sort<br/>và theo đúng frame?}
    I[Đổi thứ tự transforms,<br/>kiểm tra frames]
    J[Đối chiếu Table/Inspect,<br/>tie/null và data freshness]
    A --> B
    B -->|Không| C --> J
    B -->|Có| D
    D -->|Không| E --> J
    D -->|Có| F
    F -->|Không| G --> J
    F -->|Có| H
    H -->|Không| I --> J
    H -->|Có| J
```

## 17. Hiệu năng, phân quyền và vòng đời dashboard

### 17.1. Tránh kéo toàn bộ dữ liệu chỉ để hiển thị Top 10

Nếu nguồn SQL có hàng triệu events hoặc Loki có rất nhiều streams, query “lấy hết rồi Limit 10” có thể vẫn tốn **CPU, I/O, memory và băng thông**. Khi kết quả cần aggregation/ranking nhỏ, ưu tiên:

- **Aggregation + ORDER BY + LIMIT** trong SQL khi phù hợp.
- **`sum by` + `topk`** trong PromQL/LogQL khi có ngữ nghĩa chính xác và phạm vi đã xác minh.
- Query thời gian tối thiểu hợp lý, labels không vượt cardinality, tránh `All` vô hạn.
- Chỉ dùng Grafana transformations trên các **frames đủ nhỏ và có khóa đồng nhất**.

`Limit 10` sau query không bảo đảm backend nhanh hơn. Với SQL, để tìm Top 10 chính xác vẫn có thể cần quét/tính trên toàn bộ tập phù hợp; đo query plan hoặc latency thay vì suy từ số hàng trả về.

### 17.2. Variables, data links và drilldown

Một Table Top 3 có thể liên kết mỗi service sang:

1. **Time series** của HTTP 5xx/s, error ratio và throughput.
2. **Loki Explore** lọc service/environment/time range tương ứng, đọc các log lỗi.
3. **Tempo Trace view** qua trace ID từ log/exemplar nếu telemetry và plugin hỗ trợ.

Giữ **khoảng thời gian tuyệt đối** khi tái hiện một sự cố lịch sử; tránh link tự nhảy sang “Last 1 hour” rồi có vẻ không còn dữ liệu. URL variables phải được escape/encode đúng; tên label giữa Prometheus, Loki, Tempo có thể khác.

### 17.3. Lọc hiển thị không phải phân quyền

Nhóm/sort/limit ở panel không chặn người dùng truy vấn source khác hoặc sửa URL/variables. Nếu có yêu cầu tenant isolation hoặc bảo vệ PII, cần áp **datasource permissions, folder/dashboard permissions, service account và backend authorization**. Đừng dùng Filter/Limit để “che” service không được phép xem rồi nghĩ như vậy là bảo mật.

Không đưa access token, password, PII vào field/tooltip/labels hoặc dashboard JSON.

### 17.4. Provisioning và tái lập kết quả

Với dashboard-as-code:

- Quản lý **queries, thứ tự transformations và fieldConfig** trong version control.
- Khi đổi Group key, Sort field hoặc Limit N, review vì có thể đổi **định nghĩa Top N**, không chỉ giao diện.
- Kiểm tra cấu hình export/provision trên **phiên bản Grafana đích**, vì tên transformation, cấu trúc JSON và chức năng UI có thể thay đổi.
- Nếu phụ thuộc tiêu chí ranking ổn định, ưu tiên diễn đạt rõ trong backend query/logic có thể kiểm thử.
- Không copy một pipeline Top 10 từ môi trường có khác nhãn/metric rồi giả định vẫn đúng.

## 18. Bài thực hành: xây Top 3 dịch vụ theo lỗi mà không làm sai mẫu số

**Bối cảnh:** nhóm SRE theo dõi `checkout`, `catalog`, `payment` và `search` ở `prod`. Dữ liệu 15 phút gồm sáu hàng pod của mục 4. Mục tiêu là xây một **Table Top 3 service theo 5xx count**, sau đó so với **Top 3 theo 5xx ratio**. Nguồn metrics thật có thể là Prometheus; dữ liệu ví dụ dùng để kiểm chứng toán học trước.

### Phần A — Chuẩn bị dữ liệu

1. Nhập hoặc mô phỏng bảng `service, pod, errors_5xx, requests_total` như mục 4 trong một nguồn test hợp lệ. Không đẩy dữ liệu giả vào production.
2. Trong Explore/Table, xác nhận hai cột counts là **number**, không phải chuỗi.
3. Kiểm tra toàn bộ hàng cùng khoảng 15 phút, cùng environment và cùng điểm đo, không đếm trùng.
4. Ghi lại tổng thủ công: checkout 190/10000; catalog 16/8000; payment 20/1000; search 40/2000.

### Phần B — Xây chuỗi transformations

5. Thêm **Group by** theo `service`, Sum `errors_5xx` và Sum `requests_total`.
6. Tạo `error_ratio = errors_5xx / requests_total` bằng phép tính phù hợp trong panel/query. Xử lý rõ trường hợp denominator=0.
7. Thêm **Sort by** `errors_5xx DESC`.
8. Thêm **Limit 3** sau Sort.
9. Dùng **Organize fields** và field overrides để hiển thị: Service, 5xx count, Requests, 5xx ratio. Đặt Unit Percent (0–1) cho ratio, giữ count là số nguyên.
10. Đổi Sort field sang `error_ratio DESC`, xác định khác biệt trong thứ hạng và tình huống đồng hạng.

### Phần C — Cố tình làm sai để hiểu vì sao

11. Đặt Limit 3 **trước** Group by; so số hàng còn lại và giải thích vì sao search/payment biến mất.
12. Đặt Filter `errors_5xx > 0` **trước** Group by; giải thích vì sao payment ratio có thể trở thành **4% thay vì 2%**.
13. Tính tỷ lệ riêng hai checkout pod (1% và 10%), rồi lấy Mean = 5,5%; so với tỷ lệ tổng đúng 1,9%.
14. Thử chuyển `errors_5xx` thành kiểu string trước Sort; kiểm tra sự khác biệt thứ tự và khôi phục number.
15. Thêm hàng thiếu request_count hoặc một service chưa scrape: không coi null là 0 và kiểm tra No data/freshness.

### Phần D — Đưa về môi trường truy vấn thực

16. Viết SQL `GROUP BY service ORDER BY errors_5xx DESC LIMIT 3` ở mục 10 khi có bảng event thích hợp; kiểm tra logic so với bảng mẫu.
17. Viết PromQL `topk(3, sum by(service)(rate(...[5m])))`. So Instant và Range, ghi nhận vì sao Range có thể hiển thị nhiều hơn ba service theo toàn khoảng.
18. Thử LogQL `topk(3, sum by(service)(count_over_time(...[15m])))` và giải thích đơn vị **log lines/15m** khác **HTTP 5xx requests/15m**.
19. Thêm data link từ Table đến Time series, Loki logs và Tempo theo trace ID nếu có; giữ service/environment/time range và kiểm tra quyền.
20. Kiểm tra số hàng trả từ backend trước và sau Limit bằng Query inspector, đánh giá vì sao aggregation ở nguồn có thể tiết kiệm chi phí.

### Tiêu chí hoàn thành

| Năng lực | Bằng chứng cần trình bày |
|---|---|
| Thứ tự đúng | Group → Calculate → Sort → Limit khi chọn Top service |
| Group đúng | Checkout errors=190, requests=10000; payment=20/1000 |
| Ratio đúng | Checkout 1,9%; catalog 0,2%; payment 2%; search 2% |
| Top count | Checkout 190 → search 40 → payment 20 |
| Sort vs Limit | Limit một mình không tạo Top N |
| Trung bình sai | Mean checkout pod ratios=5,5% ≠ service ratio=1,9% |
| Filter sai | Bỏ payment-b trước group làm ratio thành 4% |
| PromQL | Hiểu `topk` Instant vs Range và unit requests/s |
| LogQL | Phân biệt log lines với HTTP requests |
| Vận hành | Kiểm tra null, No data, quyền, query cost và data links |

## 19. Câu hỏi tự kiểm tra

1. Một frame có 50 hàng theo thứ tự bất kỳ. Vì sao `Limit 5` chưa tạo ra “Top 5”?
2. Khi muốn Top 10 **service theo tổng 5xx**, vì sao không nên Limit trước Group by?
3. Vì sao `Mean` của 1% và 10% ở hai pod checkout không bằng tỷ lệ lỗi chung của service?
4. Với SQL, `LIMIT 3` mà thiếu `ORDER BY` có bảo đảm trả ba nhóm lớn nhất không?
5. `topk(3, ...)` trong PromQL Range query có bảo đảm trên toàn khoảng chỉ có ba service không?
6. Query Limit đã đặt trong Grafana có chắc giúp giảm lượng dữ liệu được backend phải xử lý không?
7. Vì sao `Sort by` trên một numeric field đang là string dễ trả thứ tự sai?
8. Tại sao dùng Sort theo `errors_5xx` có thể cho Top N khác Sort theo `error_ratio`?
9. Filter pod có `errors_5xx=0` trước khi tính tỷ lệ service có thể làm sai số theo hướng nào?
10. Có thể xem một span lâu nhất trong Tempo là p95 latency toàn service bằng cách Sort/Limit không?
11. No data và 0 lỗi khác nhau ở điểm nào khi bảng chỉ hiển thị Top 10?
12. Làm thế nào kiểm chứng một pipeline Group → Sort → Limit khi người dùng phản ánh kết quả sai?

**Gợi ý:** (1) chưa sắp theo tiêu chí; (2) bỏ hàng cần tính tổng; (3) mẫu số 9000 và 1000 khác nhau; (4) không; (5) không vì chọn Top K theo từng thời điểm; (6) không; (7) sort từ điển khác số học; (8) mục tiêu số lỗi và tỷ lệ lỗi khác; (9) có thể tăng giả tỷ lệ; (10) không; (11) thiếu quan sát khác số đo bằng 0; (12) kiểm tra Explore/Inspect, khóa group, aggregate, type, thứ tự, thời gian và dữ liệu thiếu.

## 20. Ghi nhớ

**Group by** tạo nhóm và giá trị tổng hợp, **Sort by** xác định thứ tự, **Limit** chỉ giữ số hàng đã chọn. Đối với Top N đúng nghĩa, hãy **xác định population và cửa sổ thời gian → gom theo khóa đúng → tính chỉ số từ dữ liệu đầy đủ → sắp theo chỉ số đó → giới hạn N**, rồi trình bày rõ unit, mẫu số và tiêu chí. Không lấy trung bình các tỷ lệ có mẫu số khác nhau, không Limit raw pod rows trước khi tính tổng service, và không coi Grafana Limit là tối ưu query backend. Với Prometheus, hiểu `topk` khác nhau giữa Instant/Range; với Loki, log count không tự là HTTP request count; với Tempo, span duration không tự là p95 toàn dịch vụ. Kiểm chứng **query → data frame → transformations theo thứ tự → visualization**, giữ riêng No data và 0, rồi liên kết các tín hiệu khi điều tra sự cố.
