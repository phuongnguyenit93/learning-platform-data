# Ánh xạ giá trị đơn, khoảng và giá trị đặc biệt

Một panel Grafana hiển thị giá trị **1**, một panel khác hiển thị **0,035**, và một bảng có ô trống. Nếu không hiểu ngữ nghĩa, người xem khó nhận biết rằng **1** có thể là một lần scrape thành công, **0,035** có thể là tỷ lệ lỗi **3,5%**, còn ô trống có thể nghĩa là dữ liệu **không được quan sát**, không phải giá trị 0. **Value mappings** trong Grafana cho phép biến các giá trị đã truy vấn thành **nhãn và màu dễ đọc**, chẳng hạn **1 → Scrape OK**, **0 → Scrape Fail**, **0,01–0,05 → Cần theo dõi**, hoặc **Null → Chưa có dữ liệu**.

Bài học nằm trong chương **Tùy biến trường** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Module tập trung vào thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hay backend tương thích; dùng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Ở đây, trọng tâm là **ánh xạ giá trị đơn, khoảng và giá trị đặc biệt** sao cho người đọc hiểu tín hiệu nhanh mà không bị đánh lừa bởi nhãn và màu.

> **Nguyên tắc nền tảng:** Value mapping chủ yếu **thay đổi cách Grafana trình bày giá trị**, không thay đổi dữ liệu thô ở Prometheus, Loki, Tempo hoặc SQL. Ánh xạ **0 thành “OK”** không chứng minh hệ thống khỏe; ánh xạ **Null thành “Offline”** không tự chứng minh service down. Muốn dùng một nhãn trạng thái, phải xác nhận **ý nghĩa metric, đơn vị, thời điểm và chất lượng dữ liệu**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **Value mappings**, **Thresholds**, **Standard options/Units**, **Field overrides** và **Transformations**.
2. Tạo ánh xạ **một giá trị cụ thể (Value)**, **một khoảng số (Range)** và **giá trị đặc biệt (Special)** trong Grafana.
3. Chọn đúng ánh xạ cho **0/1**, **HTTP status code**, **error ratio**, **boolean**, **null**, **NaN** và kết quả thiếu dữ liệu.
4. Hiểu tùy chọn **Regex mapping** như một bổ sung cho trường văn bản nếu phiên bản hỗ trợ, không nhầm nó với Range.
5. Áp dụng mapping cho **Stat, Table, State timeline, Status history, Gauge, Bar gauge** hoặc visualization tương thích mà không giả định mọi panel đều dùng màu mapping như nhau.
6. Chọn **field cụ thể** trong kết quả nhiều query hoặc nhiều series bằng **Field overrides**, tránh áp nhầm mapping cho trường khác đơn vị.
7. Kiểm tra bản ghi thô bằng **Inspect → Data/JSON, Explore hoặc Query inspector** trước và sau khi tùy biến.
8. Biết cách biểu diễn trung thực **No data, null, NaN, 0** và tránh dùng màu hiển thị để thay thế alert rules hay kiểm soát truy cập.

## 2. Value mappings là gì và hoạt động ở đâu?

### 2.1. Dòng chảy từ dữ liệu đến nhãn hiển thị

~~~mermaid
flowchart TD
    Q["Query<br/>Prometheus / Loki / SQL / nguồn khác"] --> F["Data frames<br/>field: name, type, labels, values"]
    F --> T["Transformations nếu có"]
    T --> C["Field configuration<br/>unit, decimals, overrides"]
    C --> M["Value mappings<br/>Value / Range / Special / Regex"]
    M --> V["Visualization<br/>Stat, Table, Gauge, State timeline..."]
    V --> O["Người xem thấy<br/>tên trạng thái và màu có ý nghĩa"]
~~~

Sơ đồ biểu diễn **các lớp logic**. Thứ tự áp dụng chi tiết, khả năng tô màu và cách hiển thị text phụ thuộc kiểu visualization và phiên bản Grafana. Mấu chốt là mapping sử dụng **giá trị của field sau khi query và các phép biến đổi phù hợp đã hoàn tất**.

### 2.2. Ví dụ một giá trị với hai cách hiển thị

Giả sử Prometheus trả:

~~~text
Tên field: up
Labels: job="checkout", instance="checkout-1"
Giá trị: 1
~~~

Khi **không có mapping**, Stat có thể hiển thị **1**. Khi dùng Value mapping **1 → Scrape OK**, Stat có thể hiển thị **Scrape OK** với màu xanh nếu đã chọn màu và cấu hình visualization hiển thị màu đó.

**Giá trị nền vẫn là 1.** Mapping không cập nhật Prometheus, không làm exporter có dữ liệu mới và không sửa biểu thức trong alert rule.

### 2.3. Các loại mapping thường gặp

| Loại mapping | Tiêu chí khớp | Ví dụ | Cần lưu ý |
|---|---|---|---|
| **Value** | Giá trị cụ thể | **1 → Scrape OK**; **0 → Scrape Fail** | Kiểu dữ liệu, giá trị thực, sai số số thực |
| **Range** | Giá trị số nằm trong khoảng | **0,01–0,05 → Cần theo dõi** | Đơn vị, biên khoảng, vùng chồng lấn |
| **Special** | Giá trị thuộc nhóm đặc biệt được Grafana hỗ trợ | **Null → Không có mẫu**, **NaN → Không hợp lệ** | No data toàn query không đồng nghĩa một ô null |
| **Regex** (bổ sung) | Văn bản khớp biểu thức chính quy | **^5..$ → Server error** cho mã dạng text | Phù hợp string, kiểm tra pattern và độ ưu tiên |

Tên và tùy chọn chính xác có thể khác theo bản Grafana; không phải visualization nào cũng hỗ trợ tất cả màu/nhãn theo cùng cách. Chủ đề chính của bài là **Value, Range và Special**; Regex được nhắc để người học biết khi nào không nên dùng Value/Range.

## 3. Value mapping khác Threshold và Transformations

Đây là phần dễ nhầm nhất khi dùng panel Stat và Table.

| Thành phần | Vai trò chính | Có sửa giá trị query gốc không? | Ví dụ |
|---|---|---|---|
| **Value mapping** | Chọn text và có thể màu tương ứng với giá trị/nhóm giá trị | **Không** | **1 → Scrape OK** |
| **Thresholds** | Xác định các ngưỡng và màu mức độ cho field | **Không** | Error ratio từ 5% được tô đỏ |
| **Standard options → Unit** | Chọn cách định dạng đơn vị và thang hiển thị | **Không** | **0,035 → 3,5%** khi unit Percent 0–1 |
| **Decimals / Display name** | Chỉnh làm tròn hoặc tên field hiển thị | **Không** | **0,8236 s → 824 ms** khi unit phù hợp |
| **Field override** | Áp cấu hình riêng cho field khớp tên, regex hoặc điều kiện hỗ trợ | **Không** đối với phép cấu hình hiển thị | Chỉ map field **up** thành OK/Fail |
| **Transformation** | Sửa hình dạng/kết quả data frame mà panel sử dụng | **Có thể** thay đổi dữ liệu đưa vào visualization | Reduce Last, Join by field, Add field from calculation |
| **Backend query** | Lọc, tính toán, tổng hợp tại data source | Thay đổi kết quả được trả về | PromQL tính error ratio |
| **Alert rule** | Kiểm tra điều kiện theo lịch và tạo trạng thái cảnh báo | Độc lập với mapping màu trong panel | Error ratio > 0,05 trong 5 phút |

### 3.1. Threshold màu và Range mapping có vẻ giống nhau

Có thể tô đỏ từ **5%** bằng **Thresholds**; cũng có thể tạo **Range mapping** trả nhãn **“Lỗi cao”** và màu đỏ cho phạm vi tỷ lệ lỗi tương ứng.

Khác biệt:

- **Thresholds** là một hệ thống định nghĩa mức màu/ngưỡng gắn với field; tùy visualization, có thể xuất hiện như đường mức hoặc vùng trên biểu đồ.
- **Value mappings** còn cho phép đổi **text hiển thị**, ví dụ **“Cần chú ý”**, **“Lỗi cao”**, **“Chưa đủ dữ liệu”**.
- Có thể dùng cả hai nhưng màu cuối cùng phụ thuộc **cấu hình color mode**, visualization, mappings và overrides. Không nên đặt hai hệ quy ước màu mâu thuẫn.
- **Cả hai không tạo alert Firing.** Cần rule có query, condition, evaluation interval, trạng thái No Data/Error và notification policy riêng.

### 3.2. Mapping không phải phép đổi số

Ví dụ Prometheus trả **0,07** (7% error ratio). Value mapping **0,07 → “7%”** là nhãn tĩnh cho một số cụ thể; các giá trị **0,06** hoặc **0,071** không được tự chuyển thành 6% hay 7,1%. Nếu mục tiêu là hiển thị tỷ lệ chuẩn, hãy chọn **Unit: Percent (0.0–1.0)** thay vì khai báo hàng trăm Value mappings.

Nếu phải tính **errors / requests**, làm phép chia trong PromQL hoặc transformation được thiết kế rõ. Mapping không tạo phép chia.

## 4. Ánh xạ một giá trị cụ thể (Value)

### 4.1. Khi nào dùng Value?

Value mapping phù hợp với **các mã rời rạc có ý nghĩa rõ**, ví dụ:

- **1 / 0** của trạng thái scrape.
- **200 / 404 / 500** từ một trường HTTP status code.
- **0 / 1 / 2** của các trạng thái ứng dụng tự định nghĩa.
- **true / false** nếu backend cung cấp field boolean và phiên bản hỗ trợ cách so khớp phù hợp.

Không phù hợp khi giá trị liên tục có hàng nghìn khả năng, chẳng hạn latency 12,342 ms hay CPU 37,128%.

### 4.2. Ví dụ Prometheus: up = 1 hoặc 0

Truy vấn:

~~~promql
up{job="checkout"}
~~~

Prometheus thường trả các series theo từng target/instance:

- **up=1**: lần scrape gần nhất thành công.
- **up=0**: lần scrape thất bại với target được theo dõi.
- **No data**: có thể không có series, selector không khớp hoặc nguồn thiếu dữ liệu; không khẳng định bằng 0.

Tạo hai mapping:

| Input value | Display text | Màu gợi ý | Diễn giải chính xác |
|---|---|---|---|
| **1** | **Scrape OK** | Xanh | Prometheus scrape target thành công |
| **0** | **Scrape Fail** | Đỏ | Prometheus scrape target thất bại |

**Không đặt “Service Healthy” cho 1** nếu chỉ có metric **up**: exporter có thể scrape thành công trong khi ứng dụng trả HTTP 500 hoặc latency rất cao.

Nếu query trả **nhiều instances**, cần hiển thị nhãn instance hoặc chọn một mục tiêu cụ thể. Ánh xạ **1 → Scrape OK** trên một giá trị tổng hợp **sum(up)** là sai: với 10 targets, giá trị có thể là 9, không phải mã nhị phân.

### 4.3. Ví dụ SQL: mã trạng thái ứng dụng

Giả sử SQL data source trả các hàng:

| service | state_code |
|---|---:|
| checkout | 0 |
| inventory | 1 |
| payment | 2 |

Ứng dụng đã có hợp đồng định nghĩa:

~~~text
0 = Ready
1 = Degraded
2 = Stopped
~~~

Trong Table hoặc State timeline phù hợp, Value mappings cho field **state_code**:

| Value | Text | Màu |
|---|---|---|
| **0** | Ready | Xanh |
| **1** | Degraded | Vàng |
| **2** | Stopped | Đỏ |

**Quy ước này không phổ quát.** Một ứng dụng khác có thể quy định **0 = Failed**. Không sao chép mappings mà không đọc hợp đồng dữ liệu của ứng dụng; mapping chỉ là **từ điển hiển thị** cho mã nguồn.

### 4.4. Dữ liệu numeric và string có thể khác nhau

Giả sử HTTP status được backend trả **số 500** ở một bảng, nhưng trả **chuỗi "500"** ở bảng khác. Các cấu hình Value/Regex và cách match có thể khác theo kiểu field, plugin và phiên bản.

Cần Inspect xem field thực tế là **number** hay **string**, không suy từ việc ô được vẽ thành chữ. Nếu cần chuyển kiểu hoặc chuẩn hóa, thực hiện có chủ đích tại query/transformations rồi kiểm tra mapping lại.

### 4.5. Tại sao số thực không nên dùng Value match tùy tiện?

Ví dụ error ratio thực trả **0,0499997** chứ không chính xác **0,05**. Một mapping chỉ cho **0,05** có thể không khớp. Ngược lại, UI làm tròn thành **5,0%** không làm raw value trở thành đúng **0,05**.

**Khuyến nghị:** Dùng **Range mapping** hoặc Thresholds cho đại lượng liên tục; Value mapping chỉ dành cho mã rời rạc hoặc hằng số có ý nghĩa rõ.

## 5. Ánh xạ khoảng giá trị (Range)

### 5.1. Range trả lời “giá trị nằm trong mức nào?”

Range mapping áp nhãn/màu cho một **khoảng số** thay vì một giá trị chính xác.

Ví dụ tỷ lệ lỗi HTTP 5xx của checkout được tính theo thang **0–1**:

~~~promql
sum(
  rate(http_requests_total{
    env="prod", service="checkout", status=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    env="prod", service="checkout"
  }[5m])
)
~~~

Nếu tử và mẫu có dữ liệu hợp lệ và mẫu số dương, kết quả như **0,02** tương ứng **2%**. Đây là một tỷ lệ; chọn **Unit: Percent (0.0–1.0)** để hiển thị dễ hiểu.

Một bộ mức minh họa:

| Tỷ lệ lỗi raw | Hiển thị nhãn | Màu gợi ý | Ý nghĩa |
|---|---|---|---|
| Từ **0** đến dưới **0,01** | Bình thường | Xanh | Dưới 1% |
| Từ **0,01** đến dưới **0,05** | Cần theo dõi | Vàng | Từ 1% đến dưới 5% |
| Từ **0,05** đến **1** | Lỗi cao | Đỏ | Từ 5% trở lên |

**Những mốc này chỉ để thực hành**, không phải chuẩn SLO cho mọi service. Phải xác định các yêu cầu nghiệp vụ, độ nhạy và lưu lượng trước khi dùng trong production.

### 5.2. Kiểm tra hai đầu khoảng và chồng lấn

Giao diện Range mapping thường cho nhập giá trị bắt đầu/kết thúc. Cách xử lý **bao gồm hay không bao gồm biên** và cách ưu tiên mappings chồng lấn có thể khác theo phiên bản/kiểu field. Vì vậy không nên chỉ dựa vào phép suy luận “0,05 chắc chắn thuộc bậc thứ hai” khi các bậc cùng dùng mốc 0,05.

**Cách an toàn:**

1. Tạo các khoảng sao cho mục tiêu logic không mơ hồ.
2. Tránh **chồng lấn** khi có thể.
3. Kiểm tra giá trị sát biên như **0,0099**, **0,0100**, **0,0499**, **0,0500**.
4. Dùng **Inspect Data** để xác nhận raw values (tránh lẫn với số đã làm tròn).
5. Nếu hợp đồng yêu cầu quy tắc **<** và **>=** chính xác, cân nhắc tạo status code trong backend/query hoặc transformation có kiểm chứng rồi dùng Value mapping; không để vấn đề biên phụ thuộc cách tô màu ngầm định.
6. Ghi rõ thời gian/cửa sổ tính chỉ số, chẳng hạn **error ratio 5m**.

### 5.3. Ví dụ khác: p95 latency

Nếu metric histogram của checkout có đơn vị **giây**:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      env="prod", service="checkout"
    }[5m])
  )
)
~~~

Các khoảng học tập:

| Giá trị p95 (seconds) | Nhãn | Màu |
|---|---|---|
| Dưới **0,3 s** | Nhanh | Xanh |
| **0,3–0,8 s** | Cần xem xét | Vàng |
| Từ **0,8 s** | Chậm | Đỏ |

Đừng nhập **800** vào threshold hoặc Range nếu dữ liệu raw trả giây và muốn biểu thị **800 ms**. Có thể để Grafana hiển thị bằng mili giây nhưng **giá trị raw vẫn ở giây**; xác nhận đơn vị và phạm vi trước khi cấu hình.

Cũng không được coi p95 là một giá trị đại diện cho tất cả requests: một p95 cao nói về phân vị của tập quan sát/cửa sổ, không chứng minh mọi request đều chậm.

### 5.4. Range mapping không phải một phép histogram

Một Range mapping “0–1% / 1–5% / >5%” chỉ **đổi text/màu của một giá trị tỷ lệ lỗi**. Nó **không đếm** có bao nhiêu request nằm trong các khoảng latency hay tỷ lệ lỗi.

Nếu cần **phân bố giá trị**, dùng Histogram/Heatmap hoặc query tính bucket counts. Nếu cần **cảnh báo khi error ratio vượt 5% trong 5 phút**, dùng alert rule thay vì chỉ tô đỏ Stat.

## 6. Ánh xạ giá trị đặc biệt (Special)

Giá trị đặc biệt cần được xử lý thận trọng vì chúng có thể biểu thị **thiếu hoặc không hợp lệ**, không phải một giá trị đo bình thường.

### 6.1. Những trường hợp thường gặp

Tùy phiên bản Grafana, Special mappings có thể hỗ trợ các trường hợp như **Null**, **NaN (Not a Number)**, **True**, **False**, **Empty** hoặc một số nhóm kết hợp. Danh sách chính xác được cung cấp trong menu **Special value** của phiên bản đang dùng.

| Dữ liệu đầu vào | Ý nghĩa dữ liệu thường gặp | Nhãn hiển thị gợi ý |
|---|---|---|
| **Null** | Field/hàng tồn tại nhưng giá trị thiếu | Không có mẫu |
| **NaN** | Kết quả số học không phải một số hữu hạn hợp lệ | Giá trị không hợp lệ |
| **Empty string** | Trường text có nội dung rỗng | Chưa khai báo |
| **True** | Giá trị boolean true | Bật |
| **False** | Giá trị boolean false | Tắt |

**Không ép tất cả Special thành “Down”.** Những trạng thái này có nguyên nhân rất khác nhau. Null có thể do query không có dữ liệu; NaN có thể phát sinh từ một phép tính không xác định; false có thể là trạng thái hợp lệ của một công tắc đã tắt.

### 6.2. Null khác No data toàn query

Hai tình huống:

**A — Có hàng nhưng một ô bị null:**

| time | service | error_ratio |
|---|---|---:|
| 10:00 | checkout | 0,02 |
| 10:01 | checkout | null |
| 10:02 | checkout | 0,03 |

Special mapping **Null → Không có mẫu** có thể hiện ở ô 10:01 nếu visualization hỗ trợ.

**B — Query không trả hàng, không có series/frame:**

~~~text
Query result: empty / No data
~~~

Khi không có field/value nào để map, một Special mapping **Null** thường **không thể tự tạo ra một ô hoặc một series “Không có mẫu”**. Panel có thể hiện thông báo **No data** theo cơ chế visualization; cần kiểm tra data source, query và cách panel xử lý kết quả rỗng riêng.

### 6.3. Null, 0 và stale là ba trường hợp khác nhau

Ví dụ một status panel dùng Prometheus **up**:

- **0**: một mẫu xác nhận scrape thất bại cho target đang được theo dõi.
- **1**: một mẫu xác nhận scrape thành công.
- **Null/No data**: dữ liệu không có tại một vị trí hoặc query rỗng, có thể do mất metric/target, selector sai hoặc pipeline có vấn đề.
- **Giá trị cũ (stale):** Stat dùng **Last not null** có thể hiển thị lại mẫu 1 trước đó khi hiện tại không có mẫu mới, tùy query/range và hành vi visualization.

**Giá trị cũ 1 không trở thành null chỉ vì bạn tạo Special mapping Null.** Nếu cần giám sát độ mới, bổ sung logic **sample presence/freshness** ở query/backend hoặc panel giám sát thu thập.

### 6.4. NaN không luôn được hiển thị giống nhau

**NaN** là trạng thái số học, có thể xuất hiện từ phép tính không xác định hoặc dữ liệu bất thường. Đối với error ratio:

~~~text
error_ratio = errors_per_second / requests_per_second
~~~

Nếu mẫu số không hợp lệ hoặc bằng 0, kết quả có thể là **NaN, +Inf, -Inf, không có series** hoặc dạng khác tùy phép tính/nguồn. Không mặc định mọi phép chia cho 0 đều trả một NaN được Grafana Special mapping nhận biết.

Kiểm tra giá trị thực ở Query inspector/Inspect Data. Nếu muốn phân biệt **“không có requests nên tỷ lệ không xác định”**, thiết kế query và nhãn hiển thị dựa trên ngữ nghĩa, không đơn giản dùng **NaN → 0%**.

### 6.5. Boolean không mặc nhiên là 0/1

Một field kiểu **boolean** có **true/false** khác với một field **number** có **1/0**, dù cả hai đôi khi được dùng để mã hóa trạng thái.

- Dữ liệu trả true/false: xem Special mapping hoặc cơ chế boolean mapping của phiên bản.
- Dữ liệu trả 1/0: dùng Value mapping 1/0.
- Dữ liệu trả chuỗi "true"/"false": có thể cần Value hoặc Regex mapping trên **string**, tùy dữ liệu.

Trước khi viết mapping, xem **field type** thực tế; đừng suy kiểu từ text đang hiển thị.

## 7. Regex mapping: bổ sung cho dữ liệu dạng chuỗi

Một số phiên bản Grafana cung cấp **Regex** như một loại Value mapping cho **string fields**. Nó hữu ích khi cần nhóm nhiều chuỗi có mẫu chung, ví dụ mã lỗi được lưu dưới dạng text.

Giả sử SQL/Table trả:

~~~text
"HTTP 200"
"HTTP 201"
"HTTP 404"
"HTTP 502"
"HTTP 503"
~~~

Một pattern minh họa trên chuỗi chuẩn hóa:

~~~regex
^HTTP 5[0-9][0-9]$
~~~

Có thể ánh xạ các giá trị khớp thành nhãn **Server error**. Với field numeric **status=500**, nên xem các phép ánh xạ số/biến đổi phù hợp, không mặc định regex được so khớp trực tiếp trên mọi số.

**Cẩn trọng:** Regex mapping không thay thế một query **WHERE status >= 500** hoặc **LogQL filter**. Nó chỉ điều khiển cách kết quả **đã được lấy về** được trình bày. Không dùng regex mapping để bảo vệ dữ liệu nhạy cảm hoặc cắt giảm dữ liệu từ backend.

## 8. Field overrides: chỉ áp mapping vào đúng trường

Một panel Table có thể chứa các cột khác nghĩa:

| service | error_ratio | p95_seconds | scrape_up |
|---|---:|---:|---:|
| checkout | 0,035 | 0,82 | 1 |
| payment | 0,002 | 0,18 | 0 |
| inventory | null | 0,30 | 1 |

Nếu áp một **Range mapping 0–0,05 → Bình thường** cho mọi numeric fields, nó có thể vô tình đổi giá trị **p95=0,035 giây** thành **Bình thường** trong khi ngữ nghĩa của mapping vốn dành cho error_ratio.

### 8.1. Quy tắc thiết kế

- **error_ratio**: Unit Percent (0.0–1.0); Range mapping theo tỷ lệ lỗi; Special Null = Chưa đủ dữ liệu.
- **p95_seconds**: Unit seconds; Range mapping theo latency **riêng**.
- **scrape_up**: Value mapping **1/0**; Special/No data xử lý riêng.
- **service**: để nguyên chuỗi hoặc mapping nhóm tên nếu có lý do thực sự.

**Field override** cho phép chọn một field theo tên hoặc matcher phù hợp rồi khai báo mappings riêng. Các tên menu có thể là **Overrides → Add field override → Fields with name** hoặc cơ chế tương ứng.

### 8.2. Cách làm

1. Mở **Edit panel**.
2. Chọn đúng visualization **Table** hoặc **Stat** theo nhu cầu.
3. Xác minh các cột và kiểu field ở **Inspect → Data**.
4. Mở **Overrides**, chọn **Add field override**.
5. Chọn matcher cho field **error_ratio** (theo tên thật).
6. Thêm **Unit** và **Value mappings** dành cho error_ratio.
7. Lặp lại cho **p95_seconds** và **scrape_up** với bộ mapping riêng.
8. Xem preview ở từng cột; nếu field bị đổi tên bởi transformation, sửa matcher.
9. Tránh matcher quá rộng khi nhiều fields có tên **Value** nhưng labels/query khác nhau.

### 8.3. Nhiều series có cùng tên field

Prometheus có thể trả nhiều series đều có field tên **Value**, khác label **service** hoặc **instance**. Nếu override theo tên chung **Value**, mapping có thể áp cho tất cả series. Muốn tách biệt, xem các matcher theo **fields returned by query**, tên series có nhãn, hoặc tạo kết quả với field names ổn định theo tính năng được hỗ trợ.

Không dựa vào **thứ tự field** khi cấu hình quan trọng: query mới hoặc service mới có thể làm thứ tự series thay đổi mà panel vẫn hiển thị màu trông hợp lý.

## 9. Hướng dẫn thao tác trong Grafana

Tên nút có thể thay đổi theo phiên bản, nhưng quy trình cơ bản là **query → chọn field → thêm mapping → kiểm tra preview → lưu dashboard**.

### Bước 1 — Chọn một field có dữ liệu thật

1. Vào dashboard thực hành, mở panel hoặc tạo **Add visualization**.
2. Chọn data source đã được cấp quyền, ví dụ **Prometheus**.
3. Chạy một query phù hợp và kiểm tra dữ liệu:
   - **up{job="checkout"}** cho mã scrape 0/1.
   - Query error ratio ở mục 5 cho số liên tục 0–1.
   - Một SQL table có field nullable/boolean nếu lab đã có SQL datasource.
4. Chọn visualization **Stat**, **Gauge** hoặc **Table** khi phù hợp.
5. Xem **Inspect → Data/JSON** để biết field names/types và các null values.

### Bước 2 — Tạo Value mapping

1. Trong panel editor, tìm **Field options → Value mappings** hoặc vị trí tương ứng.
2. Chọn **Add value mapping**.
3. Chọn kiểu **Value**.
4. Nhập giá trị **1**, text **Scrape OK**, màu xanh.
5. Thêm giá trị **0**, text **Scrape Fail**, màu đỏ.
6. Nếu cùng panel có fields khác nghĩa, chuyển mapping vào **Override cho field up** thay vì áp toàn cục.
7. Xem preview với dữ liệu thật.

**Kiểm tra ngữ nghĩa:** Nếu query là **sum(up)**, kết quả có thể là 7 hoặc 10, không còn 0/1. Đừng dùng bộ mapping up 0/1 cho một đại lượng đếm targets thành công.

### Bước 3 — Tạo Range mapping

1. Chọn field **error_ratio** (đúng field/query).
2. Đặt **Unit: Percent (0.0–1.0)** nếu backend trả tỷ lệ raw 0–1.
3. Thêm **Range** cho khoảng thấp, nhãn **Bình thường**, màu xanh.
4. Thêm khoảng trung bình, nhãn **Cần theo dõi**, màu vàng.
5. Thêm khoảng cao, nhãn **Lỗi cao**, màu đỏ.
6. Kiểm tra các giá trị ví dụ **0,005**, **0,025**, **0,07** và các giá trị sát ranh giới **0,01/0,05**.
7. Nếu màn hình cấu hình không cho biểu đạt chính xác quy tắc bất đẳng thức mong muốn, định nghĩa mức trạng thái ở query và chuyển sang Value mapping có mã rời rạc.

### Bước 4 — Tạo Special mapping

1. Chọn field có thể thiếu hoặc không hợp lệ.
2. Thêm mapping kiểu **Special**.
3. Chọn **Null** hoặc loại đặc biệt mà UI hiện đang hỗ trợ.
4. Đặt text **Không có mẫu**; chọn màu trung tính hoặc một kiểu màu dễ phân biệt với Healthy/Down.
5. Nếu có **NaN**, tạo nhãn riêng như **Giá trị không hợp lệ**.
6. Nếu có boolean true/false, tạo mapping tương ứng khi kiểu dữ liệu và UI hỗ trợ.
7. Thử với **hàng chứa null thật**, không chỉ một query không trả bất kỳ hàng nào.

### Bước 5 — Điều chỉnh hiển thị và kiểm thử

1. Trong **Stat**, chọn **Color mode** tương thích với việc hiển thị màu (ví dụ Value/Background nếu có) rồi kiểm tra.
2. Trong **Table**, cân nhắc **Cell display mode** như Color text/Color background nếu được hỗ trợ.
3. Trong **State timeline/Status history**, kiểm tra các đoạn trạng thái và mappings được trình bày như mong muốn.
4. Trong **Time series**, không giả định Value mapping sẽ đổi toàn bộ đường vẽ thành các đoạn có nhãn; cách vẽ time series có thể ưu tiên numeric values/thresholds. Kiểm tra cụ thể visualization.
5. Xem **No data**, lỗi query và các giá trị nằm ngoài mọi Range.
6. Chọn **Apply** rồi **Save dashboard**.
7. Mở lại dashboard, thử các time range/variables và xác nhận mappings/overrides vẫn đúng.

**Apply không đồng nghĩa Save.** Nếu muốn cấu hình tồn tại sau khi tải lại, cần lưu dashboard theo quyền được cấp.

## 10. Thực hành với dữ liệu SQL có thể kiểm chứng

Nếu lab có PostgreSQL data source, có thể tạo một **bảng dữ liệu ảo chỉ đọc** bằng câu SELECT không ghi vào database. Đây là thí nghiệm phụ, không bắt buộc nếu môi trường chỉ có Prometheus.

### 10.1. Query minh họa gồm mã trạng thái, tỷ lệ và giá trị đặc biệt

~~~sql
SELECT *
FROM (
  VALUES
    ('checkout',  1, 0.032::double precision, 0.72::double precision, TRUE),
    ('inventory', 0, 0.081::double precision, 1.20::double precision, FALSE),
    ('payment',   1, NULL::double precision, 0.27::double precision, TRUE),
    ('search',    1, 'NaN'::double precision, 0.54::double precision, TRUE)
) AS sample(service, scrape_up, error_ratio, p95_seconds, feature_enabled);
~~~

Đây là **PostgreSQL SQL minh họa**, không phải truy vấn cho mọi SQL datasource. Field **scrape_up** do mẫu dữ liệu tạo ra; nếu tên là scrape_up, ta chỉ dùng để luyện ánh xạ mã 1/0, **không có bằng chứng Prometheus đang scrape các dịch vụ trên**.

Khi chạy ở chế độ **Format as Table**, kết quả dự kiến về mặt logic:

| service | scrape_up | error_ratio | p95_seconds | feature_enabled |
|---|---:|---:|---:|---|
| checkout | 1 | 0,032 | 0,72 | true |
| inventory | 0 | 0,081 | 1,20 | false |
| payment | 1 | null | 0,27 | true |
| search | 1 | NaN | 0,54 | true |

**Lưu ý:** Cách hiển thị/chuẩn hóa **NaN** có thể khác theo PostgreSQL driver, plugin và phiên bản Grafana; cần Inspect xem nó còn là NaN, chuyển thành null hay biểu diễn khác trước khi thử mapping.

### 10.2. Bộ mapping đề xuất cho các cột

| Field | Mapping | Input | Display text |
|---|---|---|---|
| scrape_up | Value | 1 | Scrape OK |
| scrape_up | Value | 0 | Scrape Fail |
| error_ratio | Range | 0–0,01 | Bình thường |
| error_ratio | Range | 0,01–0,05 | Cần theo dõi |
| error_ratio | Range | 0,05–1 | Lỗi cao |
| error_ratio | Special | Null | Không có tỷ lệ |
| error_ratio | Special | NaN, nếu hỗ trợ | Tỷ lệ không hợp lệ |
| feature_enabled | Special/boolean mapping | True | Bật |
| feature_enabled | Special/boolean mapping | False | Tắt |

**Chỉ áp mapping lên đúng field.** Không đem các khoảng error_ratio áp lên p95_seconds. Với các ranh giới Range có thể chồng lấn theo cách cấu hình của UI, kiểm tra và điều chỉnh chính xác như mục 5.2.

### 10.3. Ba phép kiểm tra

**Kiểm tra A — Giá trị rời rạc:**

- Checkout **scrape_up=1** nên hiện **Scrape OK**.
- Inventory **scrape_up=0** nên hiện **Scrape Fail**.

**Kiểm tra B — Khoảng giá trị:**

- Checkout **0,032 = 3,2%** nên hiện **Cần theo dõi**.
- Inventory **0,081 = 8,1%** nên hiện **Lỗi cao**.

**Kiểm tra C — Giá trị đặc biệt:**

- Payment có **error_ratio=null** nên hiện nhãn riêng cho Null khi visualization và field mapping hỗ trợ.
- Search có **NaN**; nếu plugin không chuyển được Special NaN, ghi nhận hành vi thật thay vì ép kết luận bài lab sai.

### 10.4. Không có PostgreSQL thì làm thế nào?

Dùng **Prometheus vector** để tập Value/Range trên số giả lập, ví dụ:

~~~promql
vector(1)
~~~

~~~promql
vector(0)
~~~

~~~promql
vector(0.035)
~~~

Đây là các biểu thức PromQL dùng **hằng số** để thử UI, không phải metric thật của service. Có thể chọn một query mỗi lần để quan sát nhãn/Range. Với Special Null, cần một nguồn có **hàng giá trị null thật**, hoặc chỉ mô phỏng bằng bảng ở mục 6; **vector không trả series** không tạo ra một ô null.

## 11. Value mapping trong các visualization chuyên biệt

### 11.1. Stat và Gauge

**Stat** phù hợp cho KPI hoặc trạng thái đại diện một giá trị (Last/Last not null/Max...). Value mappings giúp thay số mã thành nhãn có ý nghĩa.

**Gauge/Bar gauge** thường biểu diễn một giá trị số trên scale; các loại mapping có thể điều chỉnh nhãn/màu tùy cấu hình. Nếu hiển thị một Range label cho ratio thay cho con số, hãy giữ một cách xem được raw value khi điều tra. Đối với đại lượng liên tục, threshold và unit thường quan trọng không kém mapping.

**Cảnh giác Last not null:** Khi query mất dữ liệu mới, reducer có thể giữ giá trị cũ từ khung thời gian. Mapping vẫn tạo **Scrape OK** từ giá trị 1 cũ; không có cảnh báo “mẫu đã stale” nếu không thiết kế kiểm tra thêm.

### 11.2. Table

Trong Table có nhiều cột và nhiều hàng, Value mapping rất hữu ích với:

- Mã status.
- Tỷ lệ lỗi được phân thành mức.
- Trạng thái boolean.
- Null hoặc dữ liệu không hợp lệ.

Dùng **Field overrides** để tách bộ mapping cho từng cột, và kiểm tra **Cell display mode** để màu thực sự xuất hiện. Nếu chỉ dựa vào màu, người mù màu hoặc người xem bản in không màu có thể mất thông tin; luôn kèm text có ý nghĩa.

### 11.3. State timeline và Status history

Những visualization trạng thái theo thời gian có thể dùng mappings để chuyển:

~~~text
0 -> Ready
1 -> Degraded
2 -> Down
~~~

Tuy nhiên, cần xem:

- Field đầu vào là **giá trị trạng thái ở mỗi mốc thời gian**, không chỉ một tổng.
- Khoảng thời gian giữa các mốc có được nối/duy trì trạng thái thế nào.
- Missing intervals/Null có được thể hiện như **Unknown** hay bị kéo dài trạng thái trước đó.
- Việc giá trị 0/1/2 có đúng hợp đồng trạng thái của nguồn hay không.

**Không dùng Value mappings để tạo các giai đoạn trạng thái từ một metric raw** nếu chưa có quy tắc biến metric thành state. Nếu cần status từ error ratio, hãy định nghĩa điều kiện rõ rồi kiểm chứng trước khi tô màu.

### 11.4. Canvas

Một Canvas element có gắn metric-value có thể dùng mapping để hiện **Scrape OK/Fail** hoặc **Cần theo dõi**, nếu element và phiên bản hỗ trợ field options/value mappings. Không giả định mọi shape đều đổi màu động chỉ nhờ khai báo mapping; cần kiểm tra loại element cụ thể.

Như các panel khác, mapping không tự suy topology hoặc định nghĩa trạng thái khỏe; chỉ hiển thị giá trị đã chọn.

### 11.5. Time series

Time series ưu tiên dữ liệu số trên trục thời gian. Ngay cả khi một field có Value mappings, **khả năng hiển thị nhãn/màu mapping trên đường, tooltip hoặc legend** phụ thuộc visualization. Nếu mục tiêu là tô mức trên đường Time series, hãy tìm hiểu **Thresholds**, field color và các options hỗ trợ; nếu mục tiêu là trạng thái rời rạc theo thời gian, **State timeline/Status history** thường phù hợp hơn.

## 12. Kết hợp Prometheus, Loki và Tempo mà không đánh tráo ngữ nghĩa

### 12.1. Prometheus: biểu diễn mã và tỷ lệ

- **up**: mã 0/1 cho scrape của target.
- **Error ratio**: số liên tục 0–1, phù hợp Range/threshold khi có request volume.
- **p95 latency**: số liên tục theo seconds, mapping theo mốc độ trễ nếu cần.
- **Counter raw**: không map trực tiếp giá trị tích lũy thành “request rate” mà chưa áp **rate/increase** đúng.

Trong panel dùng **Mixed**, mỗi query có thể trả data frames khác nhau; phải gắn mapping vào đúng field/label.

### 12.2. Loki: log level là string, số dòng log là number

Truy vấn logs:

~~~logql
{service="checkout"} | json
~~~

Nếu log có field **level="error"**, một bảng log có thể dùng Value/Regex mapping trên trường **level** để hiển thị **Lỗi** màu đỏ, **Cảnh báo** màu vàng. Nhưng cách truy vấn/visualization Logs hỗ trợ mapping có thể khác Table. Nếu muốn chắc chắn xem mapping theo cột, sử dụng một **Table** có field level sau khi đã kiểm tra schema.

Với LogQL metric query:

~~~logql
sum(
  rate({service="checkout"} | json | level="error" [5m])
)
~~~

Kết quả có đơn vị **log lines/giây**, là numeric series. Một Range mapping trên rate có thể nói **Ít / Nhiều log lỗi**, nhưng không thể tự gọi nó **HTTP 5xx ratio**; một request có thể tạo nhiều log và có lỗi không sinh log.

### 12.3. Tempo: trace status không phải service availability

Một span trace có thể có **status/error flag**; nếu xuất ra field phù hợp trong Table, có thể dùng mapping theo mã/boolean. Tuy nhiên:

- Một trace chứa nhiều spans và quan hệ, không chỉ một mã trạng thái.
- Sampling/retention có thể làm tập traces không đại diện toàn bộ requests.
- Không tìm thấy trace không đồng nghĩa service khỏe.
- Một **trace-specific status** không tự trở thành availability của toàn dịch vụ.

Dùng **Tempo trace view** để giải thích đường đi và thời lượng spans; dùng metrics/SLI đã định nghĩa để làm trạng thái tổng quan.

## 13. Dữ liệu thiếu và nhầm lẫn nguy hiểm khi vận hành

### 13.1. Bốn trường hợp cần phân biệt

| Tình huống | Ví dụ | Không nên gắn nhãn | Việc nên làm |
|---|---|---|---|
| **Giá trị 0 có thật** | up=0 | “Không có dữ liệu” | Ánh xạ chính xác Scrape Fail |
| **Null** | error_ratio=null trong một hàng | “Không có lỗi” | Ánh xạ Chưa có dữ liệu và xem nguyên nhân |
| **Query No data** | Không có series up phù hợp | “Scrape OK” | Kiểm tra selector, target discovery, retention |
| **NaN** | Phép chia không xác định | “0% lỗi” | Kiểm tra mẫu số và phép tính |
| **Stale value** | Last not null từ 20 phút trước | “Đang khỏe” nếu freshness chưa xác nhận | Kiểm tra timestamp mới nhất/sample presence |

Sự khác biệt này ảnh hưởng quyết định trực ca, vì một panel màu xanh dựa trên dữ liệu stale có thể nguy hiểm hơn một panel hiển thị “Unknown”.

### 13.2. Mapping không sửa mất dữ liệu

Một Special Null mapping có thể làm ô thiếu nổi bật hơn, nhưng **không yêu cầu Prometheus scrape lại**, không sửa query Loki và không phục hồi traces Tempo. Nếu query không trả series, cần kiểm tra nguyên nhân tại nguồn.

Nếu mục tiêu là giám sát sự hiện diện của metric, cân nhắc thêm truy vấn kiểm tra như:

~~~promql
count_over_time(up{job="checkout"}[5m])
~~~

Truy vấn này đếm **các mẫu up có mặt trong cửa sổ** cho mỗi series còn tồn tại. Nó **không tự kiểm kê target đã biến mất** nếu không biết danh sách target kỳ vọng. Không coi một số đếm mẫu dương là bằng chứng mọi target đang khỏe.

### 13.3. Màu xanh không phải chứng cứ “hệ thống khỏe”

Nếu một error ratio bằng **0** vì backend không ghi nhận bất kỳ request nào trong khung thời gian, việc đặt mapping “0 → Healthy” có thể thiếu bối cảnh. Với tỷ lệ lỗi, nên hiển thị **traffic/request volume** bên cạnh; mẫu số bằng 0 hoặc thiếu dữ liệu cần xử lý riêng.

Cần kết hợp **metric đúng ngữ nghĩa**, **độ mới**, **số quan sát** và **thông tin service/dependency** trước khi diễn giải màu.

## 14. Xử lý chồng lấn và thứ tự mapping

Một field có thể thỏa nhiều điều kiện nếu cấu hình không cẩn thận:

- Value mapping **0 → Không lỗi**.
- Range mapping **0–0,01 → Bình thường**.
- Special mapping **False → Tắt** nếu field lại là boolean.
- Regex mapping trên chuỗi tương ứng.

**Không nên tự dự đoán cơ chế chọn mapping đầu tiên/cuối cùng cho mọi phiên bản.** Khi có mappings chồng lấn, hãy tránh mơ hồ bằng cách:

1. Xác định **kiểu dữ liệu** (number/string/boolean).
2. Chọn **một quy tắc chính**: Value cho mã rời rạc, Range cho số liên tục, Special cho giá trị đặc biệt.
3. Không đặt Value cụ thể nằm trong Range nếu không có lý do và đã thử kết quả.
4. Không để hai Ranges chung biên theo cách gây mâu thuẫn mà chưa thử.
5. Kiểm tra dữ liệu sát ranh giới với preview/query thử nghiệm.
6. Xem **Value mappings** và **Overrides** sau khi transformations thay field/type.
7. Ghi chú ý nghĩa nhãn/màu trong mô tả panel hoặc runbook.

**Nếu cần một thứ tự ưu tiên nghiệp vụ không thể mơ hồ**, cách bền vững hơn là tính **một mã trạng thái duy nhất** ở query/backend theo quy tắc đã định nghĩa, rồi dùng Value mapping đơn giản cho mã đó.

## 15. Tương tác, data links và tính dễ tiếp cận

### 15.1. Giữ khả năng truy nguyên giá trị thô

Khi một Stat hiển thị **Lỗi cao** thay vì **7,3%**, người trực có thể cần con số thực để quyết định. Nên cung cấp:

- Tooltip, panel description hoặc data link đến Time series chi tiết.
- Đơn vị, cửa sổ metric và labels trong tiêu đề/mô tả.
- **Inspect → Data** để thấy raw values.
- Ngữ cảnh request volume nếu đang hiển thị tỷ lệ.

Không thay toàn bộ số liệu bằng các nhãn chung **OK/Fail** nếu vận hành cần xác định mức độ và xu hướng.

### 15.2. Links nên dùng đúng raw value hoặc ngữ cảnh field

Một số data links trong Grafana cung cấp biến ngữ cảnh như giá trị raw và text hiển thị, hoặc labels/field names tùy phiên bản. Khi tạo link sang Explore, dashboard hay runbook, hãy kiểm tra **biến dùng trong URL thực tế**: nếu truyền text đã map **“Lỗi cao”** vào tham số mà backend cần số **0,073**, truy vấn liên kết có thể sai.

**Tránh nhúng secrets** vào URL hoặc mapping text; người xem có thể đọc được nhãn/link. Dùng data source permissions và tổ chức phân quyền phù hợp.

### 15.3. Đừng dựa hoàn toàn vào màu

Một người khó phân biệt màu đỏ/xanh hoặc xem screenshot in đen trắng cần vẫn hiểu được trạng thái:

- Gắn **nhãn có nghĩa** (Scrape Fail, Không có dữ liệu).
- Dùng **legend/description** ngắn gọn cho ngưỡng.
- Không dùng chỉ hai màu gần giống nhau để biểu thị mức quan trọng.
- Tránh đặt “0” thành một nhãn khó hiểu chỉ vì màu làm nhiệm vụ chính.
- Trong Table, dùng text mapping và cell color nếu phù hợp; text phải tự đủ ý.

## 16. Hiệu năng, phân quyền và provisioning

### 16.1. Value mappings không phải công cụ tối ưu query

Nếu query trả 20.000 series rồi dùng mapping để hiện một trạng thái “Bình thường”, backend vẫn có thể phải đọc và trả nhiều dữ liệu. Nên:

- Lọc theo **env/service/region** ở Prometheus/Loki/SQL.
- Tổng hợp rõ ở backend khi mục tiêu chỉ là một số.
- Chọn interval và time range hợp lý.
- Giữ labels cần thiết để điều tra.
- Không cố dùng mapping như một phép filter dữ liệu nguồn.

### 16.2. Mappings không thay thế phân quyền

Một Table có thể ẩn hoặc đổi tên một giá trị nhạy cảm nhờ field options/mapping, nhưng người có quyền truy vấn rộng vẫn có thể xem dữ liệu gốc qua Explore hoặc API theo phân quyền hệ thống. Không dùng mapping để **che dữ liệu nhạy cảm** như một biện pháp bảo mật; cần RBAC, data source/tenant và quyền truy cập tại nguồn.

### 16.3. Mappings được lưu trong cấu hình dashboard

Khi **Apply → Save dashboard**, mappings thường thuộc cấu hình field/panel (và có thể nằm trong overrides). Khi dùng provisioning/GitOps:

1. Review cùng với query, unit, schema field và nhãn.
2. Kiểm tra tương thích phiên bản Grafana và visualization.
3. Kiểm tra tên field sau transformations hoặc thay đổi backend.
4. Không coi việc chỉnh UI là đã cập nhật source of truth nếu dashboard được quản lý qua mã nguồn.
5. Lưu định nghĩa mã trạng thái hoặc SLO trong tài liệu hệ thống để tránh mỗi dashboard dùng một quy ước khác.
6. Kiểm tra ở môi trường test trước khi triển khai production.

## 17. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra / sửa |
|---|---|---|
| up=1 nhưng hiện “Không xác định” | Mapping 1 không khớp field/kiểu dữ liệu | Inspect Data; chọn đúng field, Value=1 |
| Panel không đổi màu dù text đã map | Visualization/color mode chưa dùng mapping color | Kiểm tra Stat color mode, Table cell display |
| 0,07 hiển thị 0,07% | Unit sai thang | Dùng Percent (0.0–1.0) cho raw 0–1 |
| Error ratio 7% nhưng rule >5 không Firing | Rule so raw 0,07 với 5 | Condition >0,05 khi dùng raw 0–1 |
| p95 0,8 s bị map như 0,8 ms | Đơn vị không thống nhất | Kiểm tra raw seconds và unit |
| Range 0,01–0,05 sai tại 0,05 | Biên/overlap hoặc làm tròn | Thử giá trị biên, sửa quy tắc |
| Một field số bị dùng mapping của field khác | Override matcher quá rộng | Chọn field đúng theo tên/query |
| Regex không hoạt động với status=500 | Field numeric hoặc pattern không khớp | Xem type và dùng Value/range phù hợp |
| Null không hiện nhãn dù đã tạo Special | Query không có hàng/series hoặc visualization không hỗ trợ | Kiểm tra Null thật vs No data |
| NaN không hiện như dự kiến | Backend/plugin chuyển NaN thành null hoặc string | Inspect JSON và kiểu field |
| Boolean true không khớp mapping 1 | Boolean khác numeric | Dùng Special true hoặc mapping theo type |
| Stat hiện Scrape OK trong khi dữ liệu ngừng mới | Reducer Last not null giữ giá trị cũ | Kiểm tra freshness và time range |
| Table có cột status đổi nhãn nhưng Time series không | Visualization hỗ trợ mapping khác nhau | Kiểm tra loại panel và cách sử dụng mappings |
| Mappings biến mất sau đổi transformation | Field name/type thay đổi | Cập nhật override/mapping, Inspect |
| Panel đỏ nhưng không có notification | Value mappings không phải alert rule | Kiểm tra Alerting, condition và routing |
| Panel không còn mã status gốc để điều tra | Mapping che mất số thô trong UI | Bổ sung tooltip/data link/Inspect |
| Màu giống nhau cho Missing và Healthy | Mapping Special chọn màu thiếu rõ | Dùng nhãn Unknown và màu riêng |
| Kết quả khác giữa prod và test | Khác metric schema, data source, version | Kiểm tra provisioning/query/field types |
| Đổi mappings không được lưu | Chỉ Apply mà chưa Save dashboard | Save, mở lại và xác nhận |
| Một query lấy quá nhiều dữ liệu | Mapping không giảm query volume | Lọc/tổng hợp ở backend |

## 18. Kịch bản sự cố: ngưỡng màu che mất No data

Giả sử dashboard checkout có ba Stat:

| Panel | Raw value | Mapping | Người xem nhìn |
|---|---|---|---|
| Checkout error ratio | 0,072 | Range từ 0,05 → Lỗi cao | Đỏ, “Lỗi cao” |
| Inventory scrape | 1 | Value 1 → Scrape OK | Xanh, “Scrape OK” |
| Payment error ratio | null | Special Null → Không có mẫu | Trung tính, “Không có mẫu” |

Đồng thời người trực nhận phản hồi **thanh toán chậm**. Nếu người thiết kế thay **Null → Bình thường**, payment sẽ hiện xanh và có thể đánh lạc hướng xử lý sự cố.

### 18.1. Trình tự xử lý

1. Mở **Inspect → Data** để xác nhận payment thật sự trả null, không phải 0.
2. Kiểm tra query payment, labels **env/service**, mẫu số request volume và time range.
3. Nếu metric vắng, kiểm tra Prometheus scrape status, service discovery và thay đổi instrumentation.
4. Mở **Explore Loki** theo service payment và khoảng thời gian trước/sau tín hiệu lỗi; xem log level, timeout, trace ID.
5. Nếu có trace ID, mở **Tempo trace view** để xem dependency và span liên quan; lưu ý sampling.
6. Xác minh checkout **error ratio 7,2%** là giá trị thực, không phải nhầm unit 0–1.
7. Khi thông tin được phục hồi, cập nhật dashboard để phân biệt **lỗi đã đo** với **không thể quan sát**.

### 18.2. Điều nào kết luận được?

- Checkout đang có error ratio vượt ngưỡng minh họa nếu query đúng và còn dữ liệu.
- Inventory exporter đã scrape thành công ở mẫu được quan sát nếu up=1.
- Payment **không có mẫu hợp lệ** tại ô được xem.

**Chưa thể kết luận:** Payment hoàn toàn khỏe, hoàn toàn down, hay là nguyên nhân trực tiếp khiến checkout lỗi. Mappings chỉ cho thấy cách diễn giải giá trị hiện có, không thay thế bằng chứng từ metrics/logs/traces.

## 19. Bài tập thực hành

### Bài A — Ánh xạ mã rời rạc

Cho các mã:

~~~text
service=checkout, status=0
service=inventory, status=1
service=payment, status=2
~~~

Hợp đồng dữ liệu của bài tập quy định **0=Ready, 1=Degraded, 2=Stopped**.

1. Tạo ba Value mappings với text và màu.
2. Giải thích tại sao **0** không mặc nhiên có nghĩa “Stopped” trong mọi hệ thống.
3. Nếu một field status là chuỗi "0", cần xác minh điều gì?
4. Chọn Table hoặc State timeline phù hợp với dữ liệu đang có.

### Bài B — Ánh xạ error ratio

Query trả các giá trị raw:

~~~text
checkout = 0.003
payment  = 0.028
inventory = 0.071
~~~

Với quy ước mức: dưới 1% bình thường; 1% đến dưới 5% cần theo dõi; từ 5% lỗi cao.

1. Gán nhãn và màu cho ba service.
2. Chọn Unit đúng khi raw ở thang 0–1.
3. Nêu giá trị raw cần dùng cho mốc 5%.
4. Thử giá trị raw **0,05** và giải thích vì sao cần kiểm tra biên Range.

**Đáp án ngắn:** checkout **0,3% → Bình thường**; payment **2,8% → Cần theo dõi**; inventory **7,1% → Lỗi cao**; mốc 5% là raw **0,05**.

### Bài C — Null khác No data

Cho dữ liệu Table:

| time | service | rate |
|---|---|---:|
| 10:00 | checkout | 12 |
| 10:01 | checkout | null |
| 10:02 | checkout | 0 |

1. Gắn Special Null nhãn **Không có mẫu**.
2. Tại 10:02 nên hiển thị 0 hay Không có mẫu?
3. Nếu query trả **không có hàng nào**, Special Null có chắc tạo được một ô Không có mẫu không?
4. Nêu cách kiểm tra nguồn có mất dữ liệu thật hay không.

**Đáp án ngắn:** 10:02 là giá trị **0 đã ghi**, không phải null. Query rỗng là tình huống **No data** cần xử lý riêng.

### Bài D — Mapping trong panel nhiều trường

Cho Table:

| service | error_ratio | p95_seconds | up |
|---|---:|---:|---:|
| checkout | 0,08 | 1,2 | 1 |

1. Thiết kế Range mapping riêng cho error_ratio.
2. Thiết kế Range mapping riêng cho p95_seconds.
3. Thiết kế Value mapping cho up.
4. Giải thích vì sao cần Field overrides và không nên áp một mapping chung.
5. Mô tả cách kiểm tra trước/sau khi panel áp transformations.

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Value mapping **1 → Scrape OK** có làm Prometheus ghi thêm mẫu hoặc gửi notification không?

**Câu 2.** Khi nào nên dùng **Value** thay vì **Range**?

**Câu 3.** Một tỷ lệ lỗi raw **0,075** được hiển thị 7,5%. Threshold hoặc Range bắt đầu mức đỏ từ 5% nên dùng raw bao nhiêu?

**Câu 4.** **Special Null** có tạo ra một series mới khi PromQL trả No data hoàn toàn không?

**Câu 5.** Một field **p95_seconds** và một field **error_ratio** đều có raw value **0,8**. Có nên dùng chung Range mapping 0,5–1 → Lỗi cao không?

**Câu 6.** Một field boolean **false** có chắc được match bằng mapping numeric **0** không?

**Câu 7.** Vì sao mapping **NaN → 0%** có thể gây hiểu lầm?

**Câu 8.** Panel Stat đang dùng **Last not null** và hiện **Scrape OK** nhưng backend mất dữ liệu 10 phút. Mappings có tự cảnh báo stale không?

**Câu 9.** Vì sao thay một nhãn bằng Regex trong Table không tương đương lọc dữ liệu tại Loki/SQL?

**Câu 10.** Khi muốn người trực biết error ratio đã vượt 5% liên tục trong 5 phút mà không cần mở dashboard, cần cơ chế nào?

### Gợi ý đáp án

1. **Không.** Mapping chỉ thay đổi cách hiển thị; query và alerting độc lập.
2. **Value** cho mã rời rạc/chính xác, **Range** cho đại lượng liên tục hoặc nhóm giá trị số.
3. **0,05** nếu raw ở thang 0–1.
4. **Không chắc, thường không.** Không có field/value thì không có ô null để ánh xạ; cần xử lý No data riêng.
5. **Không.** 0,8 giây và 80% có ngữ nghĩa, thang và quy tắc đánh giá khác nhau.
6. **Không.** Kiểm tra field type; boolean false khác numeric 0.
7. NaN có thể nghĩa là phép tính không xác định/mẫu số sai; đổi thành 0% tạo ấn tượng “không có lỗi” thiếu căn cứ.
8. **Không.** Mapping giữ nhãn từ giá trị đã chọn; cần kiểm tra freshness/sample presence riêng.
9. Regex mapping chỉ áp trên dữ liệu đã truy vấn; không làm backend loại những bản ghi khỏi kết quả ban đầu.
10. **Alert rule** có condition, lịch đánh giá, pending period và notification policy/contact point phù hợp.

## 21. Checklist trước khi lưu và bàn giao

- [ ] Tôi biết **metric hoặc field gốc** có kiểu number, string hay boolean.
- [ ] Tôi phân biệt **Value**, **Range**, **Special** (và Regex khi phù hợp).
- [ ] Tôi biết mapping chỉ đổi **text/màu**, không thay data source query hoặc alerts.
- [ ] Tôi xác nhận đơn vị **0–1 với 0–100**, giây với mili giây trước khi đặt khoảng.
- [ ] Tôi đã kiểm tra **biên Range** và tránh chồng lấn gây mơ hồ.
- [ ] Tôi không dùng Value mapping cho từng giá trị số thực liên tục khi Range/Units phù hợp hơn.
- [ ] Tôi phân biệt **0**, **Null**, **NaN**, **No data** và **stale value**.
- [ ] Tôi không tô “Healthy” cho dữ liệu thiếu chỉ để panel xanh.
- [ ] Tôi dùng **Field overrides** để áp mapping đúng cột/series, không áp nhầm đơn vị.
- [ ] Tôi xem **Inspect Data/JSON/Explore** để biết giá trị thô trước khi tùy biến.
- [ ] Tôi đã thử visualization thực tế để xác nhận text và màu có được hỗ trợ.
- [ ] Tôi kiểm tra dữ liệu **một giá trị**, **các ranh giới**, **giá trị thiếu**, **ngoài khoảng**.
- [ ] Tôi không nhầm **visual thresholds** với alert rules/notifications.
- [ ] Tôi có khả năng truy ngược từ nhãn trạng thái sang giá trị raw và query.
- [ ] Tôi kiểm tra link điều tra logs/traces nếu dashboard dùng trong xử lý sự cố.
- [ ] Tôi không dùng mapping làm biện pháp ẩn dữ liệu bảo mật.
- [ ] Tôi đã **Apply → Save dashboard → mở lại** để xác nhận mappings/overrides tồn tại.
- [ ] Nếu dashboard được provisioning, tôi đã kiểm tra field names/types và cấu hình môi trường đích.

## 22. Ghi nhớ

**Value mapping** biến một **giá trị cụ thể** thành text/màu, phù hợp với mã trạng thái rời rạc. **Range mapping** biến **một khoảng số** thành mức hiển thị, phù hợp với tỷ lệ lỗi hoặc độ trễ khi đã xác nhận đơn vị và quy tắc ranh giới. **Special mapping** xử lý **null, NaN, boolean hoặc giá trị đặc biệt được phiên bản hỗ trợ**, giúp người trực phân biệt dữ liệu thiếu với trạng thái đã đo.

Một nhãn **Scrape OK**, **Lỗi cao** hay **Không có mẫu** chỉ có ý nghĩa khi đặt trên **field đúng, query đúng, phép tính đúng và dữ liệu đủ mới**. Trong Grafana, hãy kết hợp Value mappings với Field overrides, Units, Thresholds, Inspect và các liên kết sang Prometheus/Loki/Tempo theo ngữ cảnh. **Không sử dụng màu và nhãn để thay thế việc kiểm chứng dữ liệu, phân quyền hay cảnh báo tự động.**
