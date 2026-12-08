# Sắp xếp, lọc và phân trang theo khả năng của bảng

## 1. Mục tiêu bài học

Trong chương **Bảng và danh mục** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, bảng (*Table visualization*) giúp người vận hành so sánh nhiều đối tượng bằng những số liệu và thuộc tính cụ thể. Thay vì nhìn một đường biểu đồ để biết thời điểm có lỗi, bảng giúp trả lời: **dịch vụ nào có nhiều lỗi 5xx nhất**, **instance nào đang DOWN**, **những log nào thuộc một request** hoặc **top N đối tượng cần xử lý trước**.

Bài này tập trung vào ba thao tác tưởng đơn giản nhưng ảnh hưởng trực tiếp tới kết luận khi điều tra sự cố: **sắp xếp**, **lọc** và **phân trang**. Người học cần phân biệt thao tác thực hiện **trên các hàng đã được tải vào Grafana** với thao tác **tại backend trước khi trả dữ liệu**.

Sau khi hoàn thành, người học có thể:

1. Chọn Table khi cần đọc hàng và cột, rồi thiết kế trường dữ liệu rõ kiểu, đơn vị, nhãn và thời điểm.
2. Sắp xếp các hàng bằng tiêu đề cột, **Sort by transformation** hoặc `ORDER BY`/cú pháp tương đương tại nguồn.
3. Lọc theo cột, **Filter data by values**, biến dashboard và điều kiện query mà không nhầm lẫn phạm vi lọc.
4. Bật phân trang của Table (khi phiên bản hỗ trợ) và phân biệt **phân trang giao diện** với **LIMIT/OFFSET hoặc phân trang phía server**.
5. Sắp xếp thứ tự các transformations để không bỏ mất những hàng quan trọng trước khi lọc hoặc lấy top N.
6. Xử lý bảng lớn, nhiều nhãn, null, kiểu số/chuỗi, refresh và các hạn chế từ Prometheus, Loki, Tempo, SQL hoặc plugin tương thích.
7. Tạo một bảng ưu tiên điều tra lỗi dịch vụ, giải thích mỗi hàng đến từ đâu và kiểm chứng được kết quả trong Explore.

> **Phạm vi thực hành:** các tên metric, label, bảng SQL và giá trị minh họa trong bài không bảo đảm có sẵn ở môi trường của người học. Để làm theo, cần Grafana có data source hoạt động và đủ quyền query; Prometheus, Loki hoặc Tempo phải **thực sự nhận dữ liệu** trước. Phiên bản Grafana và từng plugin có thể cung cấp các tùy chọn UI hơi khác nhau.

## 2. Vì sao một bảng có thể dẫn tới kết luận sai?

Giả sử dashboard `Checkout — Incident Triage` đang hiển thị dữ liệu minh họa:

| service | requests/s | 5xx % | p95 latency (ms) | thời điểm có dữ liệu gần nhất (UTC) |
|---|---:|---:|---:|---|
| catalog | 310 | 0,1 | 140 | 2026-12-08 03:15 |
| checkout | 185 | 4,2 | 420 | 2026-12-08 03:15 |
| payments | 62 | 0,8 | 610 | 2026-12-08 03:14 |
| profile | 44 | 1,2 | 220 | 2026-12-08 03:15 |

Những số này **chỉ để minh họa**; không phải kết quả truy vấn một hệ thống thực. Với cùng bốn hàng:

- Sắp xếp theo `requests/s` giảm dần cho `catalog` lên đầu, phù hợp tìm dịch vụ nhiều lưu lượng.
- Sắp xếp theo `5xx %` giảm dần cho `checkout` lên đầu, phù hợp tìm dịch vụ có tỷ lệ lỗi cao.
- Sắp xếp theo `p95 latency` giảm dần cho `payments` lên đầu, phù hợp ưu tiên điều tra độ trễ.
- Lọc `5xx % >= 1` chỉ còn `checkout` và `profile`; đây là **tập con theo điều kiện**, không phải “chỉ hai dịch vụ trong hệ thống có lỗi”.
- Chọn trang đầu tiên của bảng khi có hàng trăm service **không đồng nghĩa** đã xem tất cả service.

**Thông điệp:** Bảng không tự quyết định đâu là sự cố quan trọng. **Thứ tự sắp xếp, bộ lọc, time range và giới hạn kết quả** cần gắn với câu hỏi đang điều tra.

### 2.1. Bốn cấp độ kiểm soát dữ liệu

~~~mermaid
flowchart LR
    A[(Prometheus / Loki / Tempo / SQL)] -->|Query + time range + limit| B[Data frame trả về Grafana]
    B -->|Transformations:<br/>lọc, đổi trường, sort, limit| C[Hàng và cột của panel]
    C -->|Tương tác Table:<br/>sort/filter cột| D[Hàng đang hiển thị]
    D -->|Pagination / scrolling| E[Trang hiện tại]
~~~

Một **bộ lọc ở backend** có thể giảm dữ liệu phải truyền qua mạng; một **bộ lọc trong transformation** chỉ thao tác trên những gì query **đã trả về**; một **bộ lọc cột trong UI** thường giúp người xem thu hẹp dữ liệu đã tải chứ không nhất thiết gửi lại query tới backend. Phân trang hiển thị **không tự tìm thêm dữ liệu chưa được query**.

## 3. Thiết kế dữ liệu bảng có ý nghĩa

Table nhận dữ liệu mà data source/plugin biểu diễn dưới dạng một hoặc nhiều **data frames**. Mỗi frame có các trường (fields), kiểu dữ liệu, và các hàng. Một số truy vấn trả kết quả **dạng bảng** trực tiếp; time series từ Prometheus/Loki có thể cần chế độ **Instant**, định dạng Table hoặc transformations để tạo hàng theo service.

### 3.1. Chọn cột từ câu hỏi vận hành

Với bảng ưu tiên dịch vụ lỗi, các cột hữu ích có thể là:

| Cột | Kiểu nên dùng | Đơn vị | Vai trò |
|---|---|---|---|
| `service` | String | Không có | Định danh hàng, dùng cho lọc/drilldown |
| `request_rate` | Number | requests/sec | Quy mô traffic |
| `http_5xx_pct` | Number | Percent (0–100) nếu query trả 0–100 | Mức lỗi tương đối |
| `http_5xx_count` | Number | events trong cửa sổ xác định | Mức lỗi tuyệt đối |
| `p95_ms` | Number | milliseconds | Độ trễ p95 |
| `last_seen` | Time | UTC timestamp, có timezone hiển thị | Đánh giá độ mới của dữ liệu |

Giá trị số phải giữ **kiểu Number**, không chuyển thành chuỗi như `"9.5%"` hoặc `"120 ms"` tại backend nếu cần sắp xếp số học. Để Grafana **định dạng Unit** trên số gốc; nếu một cột là chuỗi, thao tác sort có thể so **theo ký tự**: `"100"` đứng trước `"9"` trong một số cách sắp xếp từ điển.

Tên trường nên phân biệt rõ `errors_5xx_5m` với `errors_5xx_per_second`; hai đại lượng này không tương đương. Một hàng cần phản ánh cùng phạm vi service/tenant và cửa sổ thời gian thích hợp, đặc biệt khi gộp nhiều nguồn dữ liệu.

### 3.2. Bảng không phải dữ liệu đầy đủ chỉ vì có nhiều hàng

Câu truy vấn có thể đã áp dụng `topk(20, ...)`, backend SQL đã `LIMIT 100` hoặc Loki chỉ trả giới hạn dòng log. Khi bảng hiển thị 20 hay 100 hàng, đó có thể là **tập dữ liệu đã bị cắt từ nguồn**. Hãy ghi rõ trong tiêu đề hoặc mô tả: “Top 20 services theo lỗi 5xx trong 1 giờ”, thay vì “Tất cả dịch vụ”.

## 4. Sắp xếp: tương tác trong bảng, transformation hay tại nguồn?

**Sorting** xác định thứ tự hàng theo một hoặc nhiều trường. Trước khi chọn cơ chế, phải biết mình muốn **thứ tự để xem tạm thời** hay **thứ tự mặc định có tính tái lập**.

### 4.1. Sắp xếp bằng tiêu đề cột trong Table

Trong các phiên bản Table hỗ trợ tương tác này, người xem có thể **nhấp tiêu đề cột** để sắp xếp tăng dần/giảm dần; thao tác cụ thể và khả năng sắp theo nhiều cột có thể khác theo phiên bản.

Ví dụ:

1. Nhấp tiêu đề cột `http_5xx_pct`.
2. Chọn/thử chiều **Descending** để đưa tỷ lệ lỗi cao lên trên.
3. Đọc lại tiêu đề, mũi tên thứ tự, đơn vị và số hàng đã trả về.
4. Nếu đang dùng phân trang, xác nhận trang đầu phản ánh đúng thứ tự đã chọn.

Đây là thao tác khám phá hữu ích, nhưng **đừng coi thứ tự vừa nhấp là cấu hình mặc định đã được mọi người dùng lưu lại**. Muốn một bảng luôn mở theo thứ tự nhất quán, hãy đặt thứ tự trong **query** hoặc **Sort by transformation** rồi kiểm tra kết quả khi tải lại dashboard.

### 4.2. Sort by transformation

Trong panel editor, nhóm **Transform data** có transformation **Sort by** ở các phiên bản hỗ trợ. Chọn field (ví dụ `http_5xx_pct`), chọn thứ tự tăng hoặc giảm, rồi kiểm tra bảng hiển thị.

Hữu ích khi:

- Query không có `ORDER BY`, như dữ liệu dạng data frame từ một số plugins.
- Cần giữ mặc định “dịch vụ nhiều lỗi nhất lên đầu” sau khi reload panel.
- Muốn sắp xếp sau khi đã lọc một tập hàng được trả về.

**Giới hạn:** transformation chỉ xử lý những hàng **đã được backend trả về**. Nếu query đã trả top 10 theo traffic, `Sort by error_rate` không thể tìm một service có lỗi cao nhưng **không nằm trong top traffic** ban đầu.

### 4.3. Sắp xếp ngay trong query backend

Khi data source hỗ trợ, ưu tiên **query-side sorting** cho tập dữ liệu lớn hoặc khi kết hợp `LIMIT`.

**PostgreSQL minh họa:**

~~~sql
SELECT
  service,
  COUNT(*) AS request_count,
  COUNT(*) FILTER (
    WHERE status_code >= 500 AND status_code < 600
  ) AS errors_5xx
FROM request_events
WHERE $__timeFilter(observed_at)
  AND environment = 'prod'
GROUP BY service
ORDER BY errors_5xx DESC, service ASC
LIMIT 100;
~~~

Đây là SQL mẫu chạy qua Grafana PostgreSQL plugin; giả định bảng `request_events` có các cột `service`, `status_code`, `environment` và `observed_at` (kiểu thời gian phù hợp). Macro `$__timeFilter` là của Grafana, không chạy nguyên văn bên ngoài query editor.

`ORDER BY errors_5xx DESC, service ASC` đặt dịch vụ nhiều lỗi nhất lên trước, rồi dùng tên service để **phân định những hàng bằng nhau**, làm thứ tự dễ dự đoán hơn. `LIMIT 100` giới hạn ở **100 hàng** tại backend: nếu database có 5.000 service, bảng chỉ nhận tối đa 100 service theo thứ tự này.

**Prometheus** có các hàm sắp xếp vector như:

~~~promql
sort_desc(
  sum by (service) (
    rate(http_requests_total{environment="prod",code=~"5.."}[5m])
  )
)
~~~

Hàm `sort_desc()` hữu ích khi lấy **instant vector** để hiển thị bảng xếp hạng tại một thời điểm. Với **range query**, trật tự series trên đồ thị không có ý nghĩa như `ORDER BY` các hàng SQL; hãy dùng đúng chế độ truy vấn/transformations của panel. Tên metric và labels trên là ví dụ, phải đối chiếu với hệ thống thực.

### 4.4. Sắp xếp theo giá trị thô, không theo hình thức trình bày

Một số trường nhìn thấy như `3.2%`, `900 ms`, `1.1 GiB` thực chất phải được lưu và sắp xếp theo **số gốc**. Đơn vị, số thập phân, thresholds và value mappings là các lớp **hiển thị**. Nếu backend hoặc transformation chuyển trường số thành chuỗi định dạng, phép sort có thể trở nên không đúng số học.

Với timestamp, cần dùng **kiểu Time** thay vì chuỗi giờ địa phương thiếu timezone. Hai người xem ở vùng giờ khác nhau có thể thấy giờ địa phương khác nhưng instant và thứ tự thời gian thực phải thống nhất.

### 4.5. Null, NaN và các hàng bằng nhau

Kiểm tra cách phiên bản/plugin đặt giá trị null/NaN ở đầu hay cuối bảng. Khi cần mặc định ổn định hoặc chia trang phía server, khai báo chính sách rõ ràng, chẳng hạn SQL `NULLS LAST` (nếu backend hỗ trợ) và cột phân định cuối cùng có thứ tự duy nhất. **Một lần sort không chứng minh dữ liệu đầy đủ**, đặc biệt khi có giới hạn hàng và refresh liên tục.

## 5. Lọc: cột UI, transformation, variable và backend

**Filtering** lựa chọn **những hàng đáp ứng điều kiện**. Có nhiều nơi áp dụng lọc với phạm vi tác động khác nhau.

| Tầng lọc | Ví dụ | Khi nên dùng | Điều không làm được |
|---|---|---|---|
| **Table column filtering** | Chỉ hiện hàng có `service` chứa `checkout` | Khám phá nhanh trong bảng đã tải | Không tự truy vấn thêm hàng bị backend bỏ qua |
| **Filter data by values transformation** | Giữ `http_5xx_pct >= 2` | Định nghĩa danh sách quan trọng ở panel | Không giảm dữ liệu đã truyền từ backend tới Grafana |
| **Filter fields by name / Organize fields** | Ẩn cột `internal_id` | Chọn cột nhìn thấy, không phải lọc hàng | Không làm backend ngừng trả trường nếu query vẫn lấy |
| **Dashboard variable / filter input trong query** | Chọn `environment=prod` | Cho người xem đổi phạm vi backend theo lựa chọn | Không phải cơ chế phân quyền |
| **Điều kiện trong backend query** | SQL `WHERE`, PromQL label selector, LogQL stream selector | Hạn chế dữ liệu từ sớm, hỗ trợ quy mô lớn | Chỉ đúng khi label/cột và dữ liệu tồn tại |

### 5.1. Bật bộ lọc cột tương tác

Trong các phiên bản Table có hỗ trợ, mở **Edit panel → Table options** và tìm tùy chọn **Column filter / Column filtering** (hoặc nhãn tương đương), bật nó rồi lưu panel. Người xem có thể sử dụng biểu tượng lọc ở đầu cột để chọn giá trị hoặc đặt điều kiện theo khả năng của loại trường/phiên bản.

**Thực hành:** với trường `service` là chuỗi, lọc theo `checkout`; với trường `errors_5xx` là số, thử điều kiện lớn hơn 0 nếu bộ lọc tương ứng được cung cấp. Quan sát số hàng còn lại và trạng thái lọc đang bật. Để trở lại toàn bộ **tập dữ liệu đã tải**, xóa điều kiện lọc.

Tên nút, loại bộ lọc được cung cấp, khả năng kết hợp điều kiện và trạng thái được lưu cho mỗi người xem có thể khác nhau giữa các phiên bản/plugin. **Không giả định mọi tùy chọn lọc là query chạy ở backend**. Dùng Query inspector/Network nếu cần xác định có request mới được gửi đi hay không.

### 5.2. Filter data by values transformation

Ví dụ dashboard luôn muốn chỉ liệt kê dịch vụ có tỷ lệ lỗi **ít nhất 2%**:

1. Mở panel editor, chọn tab **Transform data**.
2. Thêm transformation **Filter data by values**.
3. Chọn field `http_5xx_pct`, điều kiện số **Greater than or equal** (hoặc điều kiện tương đương) và ngưỡng `2` khi query trả giá trị percent trên thang 0–100.
4. Kiểm tra những hàng được giữ lại; ghi trong panel title “Services with 5xx ≥ 2%”.

Nếu query trả tỉ lệ trong khoảng **0–1**, ngưỡng phải là `0.02` chứ không phải `2`. **Unit hiển thị** không thay đổi giá trị được so sánh trong biểu thức lọc một cách kỳ diệu.

**Lưu ý hiệu năng:** transformation lọc **sau khi đã nhận data frame**. Nếu nguồn trả 100.000 hàng, Grafana vẫn cần tải và xử lý khối dữ liệu ấy. Khi kết quả quá lớn, đưa điều kiện lọc xuống backend sẽ hiệu quả hơn.

### 5.3. Lọc ngay từ nguồn

**PromQL chọn nhãn:**

~~~promql
sum by (service) (
  rate(
    http_requests_total{environment="prod",service=~"checkout|payments",code=~"5.."}[5m]
  )
)
~~~

Đây là ví dụ đếm **tốc độ HTTP 5xx mỗi giây** cho hai service có nhãn tương ứng, không phải **số lỗi tuyệt đối**. Nếu chỉ cần một service, dùng `service="checkout"` sẽ đơn giản hơn và thường dễ quản lý hơn regex. Không đưa trực tiếp chuỗi không tin cậy vào regex mà không kiểm soát.

**LogQL chọn stream rồi lọc nội dung:**

~~~logql
{environment="prod",service_name="checkout"} |= "ERROR"
~~~

Biểu thức này chỉ có dữ liệu nếu Loki đã ingest logs chứa labels ấy. Trong Loki, **label selector** và **log pipeline filter** là hai tầng khác nhau; chọn stream hẹp trước rồi mới lọc nội dung giúp giảm lượng log phải quét.

**SQL:**

~~~sql
SELECT service, status_code, observed_at
FROM request_events
WHERE $__timeFilter(observed_at)
  AND environment = 'prod'
  AND status_code >= 500
  AND status_code < 600
ORDER BY observed_at DESC
LIMIT 100;
~~~

SQL lọc hàng **trước khi** trả về Grafana, đồng thời có giới hạn 100 hàng. Đối với tập dữ liệu lớn, query-side filtering thường thích hợp hơn lọc cột tương tác đơn thuần.

### 5.4. Dashboard variables không thay thế quyền truy cập

Một biến dashboard như `$environment` hoặc `$service` có thể dùng để chọn label và tự điều chỉnh query. **Biến không phải ranh giới phân quyền**: ẩn lựa chọn production hoặc tenant khỏi dropdown không đồng nghĩa người dùng không truy vấn được dữ liệu ấy. Cần cấu hình RBAC, data source permissions (nếu khả dụng) và kiểm soát tenant/backend tương ứng.

Nếu dùng biến trong SQL, sử dụng phương pháp nội suy/escaping được plugin hỗ trợ, giới hạn tập giá trị hợp lệ và tránh xây query bằng cách nối trực tiếp input tùy ý. Kiểm tra biểu thức được Grafana gửi bằng Query inspector khi gặp bất thường.

## 6. Phân trang: nhìn thấy nhiều trang không đồng nghĩa backend có đủ dữ liệu

Một bảng có 200 hàng, mỗi trang hiển thị 20 hàng sẽ có **10 trang** nếu toàn bộ 200 hàng đã được tải và không có bộ lọc đang giảm số hàng. Nhưng cách phân trang phụ thuộc vào **lớp thực hiện**.

### 6.1. Phân trang bên trong Table visualization

Khi phiên bản Table có **Enable pagination / Pagination** trong **Table options**, bạn có thể bật để chia dữ liệu **đang hiển thị** thành các trang. Một số phiên bản hỗ trợ lựa chọn số hàng/trang, số khác tự xác định theo kích thước/cấu hình. Nếu không có tùy chọn này trong môi trường đang dùng, sử dụng scrolling hoặc một cách triển khai/phần mở rộng phù hợp; **không giả định mọi Grafana có giao diện phân trang giống nhau**.

Quy trình:

1. Mở panel Table, tìm tùy chọn pagination và bật nếu có.
2. Xác nhận bảng có thứ tự mặc định phù hợp; nên đưa hàng rủi ro nhất lên trước nếu mục đích là triage.
3. Xác minh số hàng trên một trang, số trang và bộ lọc cột đang có hiệu lực.
4. Chuyển trang, kiểm tra các hàng không bị lặp/bỏ qua một cách khó giải thích trong **cùng kết quả đã tải**.
5. Nếu auto-refresh đang bật, dữ liệu có thể thay đổi giữa hai lần xem; hãy xác nhận time range và thời điểm refresh khi đối chiếu hai trang.

**Quan trọng:** pagination UI chủ yếu chia **kết quả đã có trong panel**, không tự thực hiện truy vấn tiếp để lấy hàng thứ 101 nếu backend chỉ trả 100 hàng. Phân trang không phải cách khắc phục truy vấn thiếu dữ liệu do `LIMIT`, `topk`, retention hay backend limit.

### 6.2. Ví dụ “5 trang” dễ gây hiểu nhầm

Giả sử database có **10.000 service**, nhưng query chạy:

~~~sql
SELECT service, COUNT(*) AS errors
FROM request_events
WHERE status_code >= 500 AND status_code < 600
  AND $__timeFilter(observed_at)
GROUP BY service
ORDER BY errors DESC, service ASC
LIMIT 100;
~~~

Bảng nhận **tối đa 100 service**. Nếu Table hiển thị 20 hàng/trang, nó có **tối đa 5 trang**. Trang 5 không phải trang cuối của **10.000 service trong database**; nó là trang cuối của **100 service mà query đã trả**.

Hãy đặt tiêu đề như **Top 100 services — 5xx events in selected period**, không ghi “Tất cả services”. Nếu chỉ có 70 service có HTTP 5xx trong khoảng chọn thì query có thể trả 70 hàng, không tự thêm 30 hàng có 0 lỗi.

### 6.3. Phân trang phía backend: LIMIT/OFFSET và cursor

Khi phải duyệt lượng dữ liệu rất lớn, backend có thể hỗ trợ **LIMIT/OFFSET**, cursor hoặc **keyset pagination**. Đây là chức năng của **truy vấn/API/backend**, không phải điều mà tùy chọn Pagination trong Table tự động thiết lập.

Ví dụ PostgreSQL dùng thứ tự ổn định:

~~~sql
SELECT
  event_id,
  observed_at,
  service,
  status_code
FROM request_events
WHERE $__timeFilter(observed_at)
  AND environment = 'prod'
ORDER BY observed_at DESC, event_id DESC
LIMIT 25 OFFSET 50;
~~~

Query này lấy tối đa **25 hàng sau khi bỏ qua 50 hàng đầu tiên theo thứ tự**, tức “trang thứ 3” nếu các trang được quy ước 25 hàng và bộ lọc không đổi. Cột `event_id` là khóa duy nhất minh họa dùng để phá hòa khi nhiều events có cùng `observed_at`.

Để người dùng thực sự đổi “trang backend”, cần có **cơ chế thay OFFSET/cursor và chạy lại query** được triển khai/chấp nhận trong công cụ đang dùng. Bật pagination UI **không tự viết lại SQL** và không chuyển một Table panel thông thường thành hệ thống paging backend hoàn chỉnh.

**Hạn chế OFFSET:** với trang quá xa, database có thể phải đi qua nhiều hàng trước khi trả kết quả; dữ liệu chèn mới trong lúc chuyển trang còn có thể làm hàng bị lặp hoặc bỏ qua. Với event stream lớn và cần phân trang nhất quán, cân nhắc **cursor/keyset** theo khóa có thứ tự ổn định và chính sách snapshot/time range phù hợp, nếu data source/API cho phép.

### 6.4. Bộ lọc và phân trang phải được phối hợp

Thứ tự đúng về logic là **lọc tập dữ liệu cần xem → sắp xếp → lấy phần trang**. Nếu query đã lấy `LIMIT 20` trước khi người xem lọc “service=checkout”, bộ lọc UI chỉ tìm trong 20 hàng ấy; không thể chứng minh checkout không có dữ liệu trong toàn backend.

## 7. Bài thực hành Prometheus: bảng xếp hạng dịch vụ lỗi

### 7.1. Điều kiện chuẩn bị

Cần một Prometheus data source đã có metric counter HTTP request và label `service`/`code` tương ứng. Nếu hệ thống dùng `http_server_requests_seconds_count`, `status` hoặc `status_code`, phải thay query theo **metric thật** và hiểu đơn vị. **Không có metric thì không có kết quả**, kể cả UI Table đã cấu hình đúng.

Giả sử câu hỏi: “**20 service có số request 5xx ước lượng nhiều nhất trong giờ trước**, đánh giá tại thời điểm cuối time range là những service nào?”.

### 7.2. Dùng PromQL để giới hạn Top N

Chọn data source Prometheus trong **Explore**, dùng chế độ **Instant query** tại cuối khoảng thời gian cần phân tích (theo UI/plugin đang dùng), rồi chạy:

~~~promql
topk(
  20,
  sum by (service) (
    increase(
      http_requests_total{environment="prod",code=~"5.."}[1h]
    )
  )
)
~~~

Giải thích:

1. `http_requests_total` là counter; `increase(...[1h])` ước lượng mức tăng trong 1 giờ trước **thời điểm đánh giá**, có thể cho số thập phân do ngoại suy.
2. `sum by (service)` cộng các series cùng service; đúng khi mỗi request chỉ được đếm một lần trên các series tham gia.
3. `topk(20, ...)` giữ tối đa 20 service có giá trị lớn nhất **tại thời điểm đánh giá**.
4. Đây là **top 20 theo số lỗi 5xx**, không phải top 20 theo tỷ lệ lỗi; service traffic lớn có thể đứng đầu dù tỷ lệ lỗi thấp.

Khi chạy dạng **range query**, tập series xuất hiện trong kết quả `topk` có thể thay đổi theo từng bước đánh giá; tổng số service duy nhất trên cả dải thời gian có thể lớn hơn 20. Để có **một hàng mỗi service** cho bảng xếp hạng tại một thời điểm, ưu tiên **Instant** và kiểm tra format trả về của plugin.

### 7.3. Hiển thị như Table

1. Tạo **Dashboard → Add visualization**, chọn data source Prometheus và dán biểu thức đã kiểm tra trong Explore.
2. Chọn visualization **Table**; bật truy vấn Instant/Format phù hợp nếu plugin yêu cầu để có một giá trị mỗi series.
3. Nếu kết quả đang là nhãn `service` nằm trong labels hoặc các series/frames riêng, sử dụng **Labels to fields** hoặc transformation thích hợp để đưa `service` thành cột và giữ trường `Value` dạng số. Cách chuyển phụ thuộc cấu trúc dữ liệu plugin trả về.
4. Dùng **Organize fields by name** hoặc lựa chọn tương đương để đổi tên `Value` thành `estimated_5xx_1h`, giữ `service` và ẩn các trường không cần.
5. Đặt **Unit: short/none** cho số lượng ước lượng, tên panel **Top 20 services by estimated 5xx in 1h**.
6. Dùng **Sort by** giảm dần theo `estimated_5xx_1h` nếu cần thứ tự mặc định trong panel; nếu dữ liệu đã từ `topk`, vẫn cần kiểm tra cách plugin/Table sắp xếp các hàng.
7. Bật **Column filter** hoặc **Pagination** nếu phiên bản hỗ trợ, rồi thử tương tác với bảng.

**Kết quả mong đợi:** có tối đa 20 hàng (khi nhiều nhất 20 service có metric tương ứng), mỗi hàng chứa tên service và số lỗi 5xx ước lượng trong 1 giờ. Một số service không phát sinh series 5xx có thể **không xuất hiện**, chứ không mặc nhiên có giá trị 0.

### 7.4. Bài toán bẫy: lọc sau Top N

Nếu nguồn có 500 service và `checkout` đứng thứ 21 theo lỗi 5xx, query `topk(20,...)` **không trả hàng checkout**. Bật Column filter với `service=checkout` lúc ấy sẽ hiển thị trống. Điều này **không có nghĩa checkout không có lỗi**.

Muốn đánh giá riêng checkout, hãy **đưa bộ lọc xuống PromQL trước topk** hoặc chạy query riêng:

~~~promql
sum(
  increase(
    http_requests_total{environment="prod",service="checkout",code=~"5.."}[1h]
  )
)
~~~

Khi đi từ danh sách rủi ro tới một service, điều chỉnh query nguồn sẽ đáng tin hơn thao tác filter UI trên tập top N.

## 8. Bài thực hành SQL: bảng nhiều cột có sort và pagination

Đối với data source PostgreSQL, bảng tổng hợp nhiều cột có thể được tạo bằng một query. Giả sử tồn tại bảng request events:

~~~sql
-- Cấu trúc minh họa; không yêu cầu tạo bảng mới trong bài này:
-- request_events(
--   event_id bigint, observed_at timestamptz,
--   environment text, service text, status_code int
-- )
~~~

### 8.1. Lọc và tổng hợp tại database

~~~sql
WITH per_service AS (
  SELECT
    service,
    COUNT(*) AS requests,
    COUNT(*) FILTER (
      WHERE status_code BETWEEN 500 AND 599
    ) AS errors_5xx,
    MAX(observed_at) AS last_request_at
  FROM request_events
  WHERE $__timeFilter(observed_at)
    AND environment = 'prod'
  GROUP BY service
)
SELECT
  service,
  requests,
  errors_5xx,
  ROUND(100.0 * errors_5xx / NULLIF(requests, 0), 2) AS error_pct,
  last_request_at
FROM per_service
ORDER BY errors_5xx DESC, service ASC
LIMIT 100;
~~~

**Ý nghĩa:** tổng hợp theo service trong **time range dashboard**, đếm requests, số HTTP 5xx, tỷ lệ lỗi phần trăm và **thời điểm request cuối**; sắp thứ tự theo **số lỗi tuyệt đối** rồi tên service; trả tối đa 100 service. `last_request_at` **không** phải “thời điểm lỗi 5xx cuối”, vì phép `MAX(observed_at)` đang tính trên **mọi request** trong phạm vi.

Đặt các Unit và tên trường trong Table: `requests` là số đếm; `errors_5xx` là số đếm; `error_pct` là Percent (0–100); `last_request_at` là Time. Nếu cột `observed_at` được lưu kiểu không có timezone, cần kiểm tra cách nguồn dữ liệu diễn giải instant trước khi tin vào thứ tự thời gian.

### 8.2. Sắp xếp theo mục tiêu khác

Nếu ưu tiên dịch vụ có **tỷ lệ lỗi cao**, đổi ở query thành:

~~~sql
ORDER BY error_pct DESC NULLS LAST, service ASC
LIMIT 100;
~~~

Đây là **đoạn thay thế cho ORDER BY/LIMIT cuối query ở trên**, không phải một câu SQL độc lập. Khi `requests` quá ít, một service có 1 lỗi/1 request có tỷ lệ 100% nhưng có thể chưa phải ưu tiên cao hơn một service có 500 lỗi/10.000 request. Quy tắc triage thường cần kết hợp **tỷ lệ, số lượng và traffic**, thay vì một cột duy nhất.

### 8.3. Bảng điều tra log và số trang

Muốn xem request events theo thời gian:

~~~sql
SELECT
  event_id,
  observed_at,
  service,
  status_code
FROM request_events
WHERE $__timeFilter(observed_at)
  AND environment = 'prod'
  AND status_code >= 500
  AND status_code < 600
ORDER BY observed_at DESC, event_id DESC
LIMIT 200;
~~~

Nếu có **200 hàng trả về**, UI pagination 25 hàng/trang (nếu cấu hình đó có) tạo tối đa **8 trang**, nhưng không thể xem request lỗi thứ 201 qua việc lật trang của cùng kết quả. Cần truy vấn bổ sung hoặc cơ chế paging backend để lấy thêm dữ liệu.

### 8.4. Giữ query và bảng khớp cùng time range

Dashboard time range nên được ghi rõ, ví dụ `2026-12-08T03:00:00Z` → `2026-12-08T04:00:00Z`. Khi dùng auto refresh, kết quả Top 100 có thể đổi sau một vài phút; nếu người điều tra đang so nhiều trang, một **absolute time range** sẽ giúp ổn định phạm vi. Tuy vậy, nếu dữ liệu lịch sử được ingest muộn hoặc chỉnh sửa, hai lần query vẫn có thể cho kết quả khác; muốn phân trang chặt chẽ ở quy mô lớn cần cơ chế nhất quán phía backend.

## 9. Loki và Tempo: khi nào Table phù hợp hơn Logs/Traces?

### 9.1. Loki: bảng thống kê theo service

Từ Loki, có thể tạo metric query đếm số dòng log chứa `ERROR` trong 15 phút:

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="prod"} |= "ERROR" [15m]
  )
)
~~~

Với chế độ Instant/format tương thích của plugin, kết quả có thể trình bày dưới dạng Table: mỗi hàng là service, giá trị là **số dòng log trong cửa sổ 15 phút**. Dùng sort giảm dần để ưu tiên các service phát nhiều ERROR; đặt **Unit: số log lines / 15m**, không gọi nó là “số request lỗi”.

Nếu mục tiêu là đọc **từng dòng log cụ thể** cùng timestamp, labels và trace ID, giao diện **Explore Logs** thường hữu ích hơn vì có cách hiển thị log chuyên dụng, mở rộng chi tiết và ngữ cảnh thời gian. Table chỉ phù hợp nếu plugin trả cấu trúc hàng/cột thích hợp và người xem thực sự cần danh sách/tổng hợp.

### 9.2. Tempo: bảng danh sách traces

Một số truy vấn tìm kiếm trace có thể trả danh sách traces cùng thời gian, duration, root service, trạng thái hoặc metadata; khả năng hiển thị Table phụ thuộc **Tempo plugin, Grafana/Tempo version và API**. Không mặc định mọi tìm kiếm Tempo đều cung cấp cùng tập cột hay cho phép sort/pagination backend qua Table.

Để điều tra một trace đã biết, **Explore → Tempo theo Trace ID** hoặc trace waterfall chuyên dụng thường tốt hơn Table. Nếu phải tạo bảng trace candidates, hãy giới hạn thời gian và điều kiện tìm kiếm, rồi kiểm tra dữ liệu có bị sampling, retention hoặc giới hạn search trả về chi phối không.

### 9.3. Không trộn kết quả khác nghĩa vào một bảng

Khi ghép data frames từ Prometheus, Loki, Tempo hoặc SQL, cần có **khóa join rõ ràng** (service, environment, tenant, time bucket, trace ID) và hiểu phép join. Ghép một metrics time series 5 phút với một tập logs 15 phút chỉ theo tên service có thể tạo tỷ lệ/đếm sai ý nghĩa.

Grafana transformations như **Join by field**, **Merge series/tables**, **Labels to fields**, **Group by** hoặc **Reduce** có thể hỗ trợ tùy kiểu dữ liệu. Cần xác nhận thứ tự, khóa ghép và cardinality, tránh nhân bản hàng khi hai nguồn đều có nhiều dòng cho cùng khóa. **Transformations không thay thế việc thu thập telemetry đúng nguồn**.

## 10. Thứ tự transformations quyết định hàng nào còn lại

Các transformations trong Grafana thường chạy **theo thứ tự đã cấu hình**, trên data frames mà query trả về. Việc đặt `Limit` quá sớm có thể vô tình bỏ những hàng quan trọng.

### 10.1. Trình tự đề xuất cho bảng top N

~~~mermaid
flowchart TD
    Q[Backend trả tập kết quả đã giới hạn hợp lý] --> A[Chuyển labels / fields thành bảng nếu cần]
    A --> F[Filter data by values<br/>lọc hàng theo điều kiện]
    F --> S[Sort by<br/>xếp theo mức ưu tiên]
    S --> L[Limit<br/>chọn N hàng đầu]
    L --> O[Organize fields / Unit / Overrides<br/>đổi tên, ẩn cột, định dạng]
    O --> P[UI column filter / sorting / pagination<br/>trên các hàng đã tải]
~~~

Ví dụ muốn **10 service có error_pct cao nhất trong những service có ít nhất 100 requests**:

1. Query trả `service`, `requests`, `error_pct` cho một tập dịch vụ đã được kiểm soát ở nguồn.
2. **Filter data by values:** `requests >= 100`.
3. **Sort by:** `error_pct` giảm dần.
4. **Limit:** 10 hàng.
5. Đặt tiêu đề chính xác: “Top 10 error rate — services with ≥100 requests”.

Nếu đảo thành **Limit 10 trước Filter**, bạn chỉ lọc **10 hàng đầu của thứ tự cũ**, có thể loại mất dịch vụ đáng xem. Nếu query **đã LIMIT 10 ở backend theo tiêu chí khác**, transformation không thể lấy lại các hàng đã bị cắt.

### 10.2. Những điểm cần kiểm tra trong transformation chain

- Transformation **Filter fields by name** chỉ chọn **cột**; muốn chọn **hàng** cần **Filter data by values** hoặc query condition.
- **Organize fields** có thể đổi tên trường. Transformation Sort by phía sau phải tham chiếu đúng tên field **ở thời điểm đó**; đổi thứ tự transformations có thể làm mất field match.
- **Reduce** chuyển nhiều điểm thời gian thành một giá trị; dùng `Last` hay `Max` phải khớp câu hỏi (“mới nhất” khác “cao nhất trong kỳ”).
- **Join by field** có thể tăng số hàng hoặc tạo null khi không khớp; đừng sort và phân trang một bảng join trước khi kiểm tra khóa.
- **Limit** chỉ cắt dữ liệu **đã có tại tầng transformation**, không phải quyền hạn hay quota truy vấn backend.
- Hình thức UI sort/filter có thể thay đổi thứ tự tạm thời mà không thay đổi pipeline đã lưu; hãy kiểm tra qua **reload dashboard**.

### 10.3. Query-side xử lý vẫn là ưu tiên cho dữ liệu rất lớn

Nếu bảng có hàng trăm nghìn event, đưa **filter, aggregation, sort và limit** xuống Prometheus/SQL/Loki/backend thích hợp thường giúp giảm số dữ liệu trả về hơn là phụ thuộc vào transformation client-side. Điều này cũng giảm áp lực bộ nhớ, CPU render và thời gian phản hồi Grafana.

## 11. Hướng dẫn thao tác Table hoàn chỉnh

### Bước 1 — Xác minh query trong Explore

Chọn đúng data source, time range và chạy query gốc; xác nhận ít nhất một giá trị, label và timestamp phù hợp. Với Prometheus hoặc Loki metric query, cân nhắc Instant khi muốn **một hàng mỗi service**. Với SQL, xác minh `WHERE`, `GROUP BY` và `ORDER BY`.

### Bước 2 — Tạo panel Table

Vào **Dashboards → Add visualization**, chọn data source và truy vấn đã kiểm tra; đặt **Visualization: Table**. Nếu dữ liệu là nhiều series, áp dụng transformation cần thiết để biến labels hoặc giá trị thành cột. Kiểm tra kết quả có đúng **một hàng cho một đối tượng** hay có nhiều hàng cho mỗi timestamp.

### Bước 3 — Đặt tên và đơn vị cột

Trong **Field options/Standard options** và **Overrides** (tên/vị trí có thể khác theo phiên bản):

- Đặt `Display name` rõ ràng: `service`, `5xx in 1h`, `error rate (%)`, `last seen (UTC)`.
- Chọn đơn vị số: count, req/s, percent 0–100 hoặc millisecond theo query.
- Dùng **Cell options** như Colored text/background, Colored background, Gauge/Gradient gauge, Data links hoặc value mappings khi phiên bản hỗ trợ; tránh dùng màu để che mất số thật.
- Ẩn cột không phục vụ người xem nhưng **không nhầm ẩn cột với việc backend ngừng trả dữ liệu**.

### Bước 4 — Đặt thứ tự mặc định

Chọn trường ưu tiên, ví dụ `errors_5xx` giảm dần. Khi có nhiều hàng bằng nhau, xác định thứ tự phụ nếu backend có thể hỗ trợ. Sắp xếp lại theo tên/tỷ lệ lỗi ở UI để thực hành và kiểm tra kết quả; sau đó reload để biết thứ tự nào đã được lưu.

### Bước 5 — Bật bộ lọc cột khi cần

Nếu **Column filter** có sẵn, bật và thử lọc `service=checkout`. Xóa bộ lọc rồi so số hàng. Với bảng lớn, lọc tiếp tại query backend hoặc biến dashboard để tránh tải dư dữ liệu.

### Bước 6 — Bật pagination nếu có

Trong **Table options**, tìm **Pagination** và bật. Kiểm tra số trang có thể duyệt, nhưng luôn đọc lại giới hạn query: `LIMIT 100`, `topk(20)` hoặc limit logs **không biến mất** khi bật phân trang.

### Bước 7 — Lưu dashboard và thử bằng hai tình huống

1. **Triage:** muốn dịch vụ nhiều lỗi lên đầu khi dashboard vừa mở.
2. **Điều tra riêng:** tìm service `checkout` dù nó không nằm trong top N.

Tình huống (1) cần mặc định sort phù hợp. Tình huống (2) có thể cần **bộ lọc tại backend** hoặc query riêng thay vì chỉ tìm trong bảng top N. Với dashboard chia sẻ, thử bằng tài khoản có quyền **Viewer/Editor** thực tế; tài khoản admin thành công không bảo đảm người khác được query cùng nguồn.

## 12. Phân quyền, dữ liệu nhạy cảm và hiệu năng

### 12.1. Không đưa toàn bộ dữ liệu ra bảng rồi mới giấu

Nếu một bảng đã truy vấn các bản ghi chứa PII, token hoặc dữ liệu tenant không được phép, việc **ẩn cột**, dùng column filter hay pagination **không phải** biện pháp bảo mật đáng tin. Người dùng có quyền query có thể tiếp cận dữ liệu qua các đường khác. Cần **giới hạn ngay tại data source/backend**, kiểm soát truy cập và che/loại thông tin nhạy cảm trong pipeline.

Khi dùng data links ở cột `service` hoặc `trace_id`:

- Chỉ mở dashboard/Explore đích đã được kiểm tra, với data source UID/tenant đúng.
- Tránh đưa token, secret hay dữ liệu cá nhân vào URL query string.
- Tránh tin nội dung log tùy ý như một URL chuyển hướng đáng tin; sử dụng cơ chế nội suy/encode mà Grafana hỗ trợ.

### 12.2. Giảm chi phí truy vấn và render

| Nguy cơ | Cách làm phù hợp |
|---|---|
| SQL quét toàn bộ bảng events | Filter theo time range/tenant trước; index phù hợp; aggregation và LIMIT có chủ đích |
| Prometheus có cardinality cao | Tổng hợp theo nhãn hữu ích; tránh bảng theo `request_id`, raw URL hoặc user ID |
| Loki truy vấn quá rộng | Chọn stream labels hẹp, time range nhỏ, thêm text filter; dùng hạn mức log query hợp lý |
| Quá nhiều data frames/cột | Lấy dữ liệu cần thiết; giảm join/transform nặng; giới hạn số hàng trả về |
| Sắp xếp một triệu hàng sau khi tải | Đưa `ORDER BY` + `LIMIT`/topk phù hợp xuống backend |
| Bật pagination rồi kỳ vọng query nhanh | Pagination UI chỉ chia kết quả hiển thị; vẫn phải đo lượng dữ liệu được fetch |
| Refresh quá dày làm thứ tự bảng thay đổi | Dùng refresh phù hợp; khi cần so snapshot, dùng absolute time range |

### 12.3. Query Inspector là bằng chứng

Khi nghi Table bỏ sót hàng:

1. Xem query trong **Explore** với đúng data source UID và time range.
2. Trong panel, mở **Inspect / Query inspector** tùy phiên bản; xem request và số hàng/trường trả về.
3. Tìm các giới hạn như `topk`, `LIMIT`, log line limit, transform `Limit` và filter đang bật.
4. Tạm bỏ lọc/transform theo quy trình trong **lab** để xác định bước nào làm dữ liệu biến mất.
5. Đối chiếu số hàng trong dữ liệu thô với số hàng sau transformation và số hàng trên trang UI.

Thông tin inspector có thể chứa URL nội bộ và dữ liệu nhạy cảm. Trước khi gửi ticket, chỉ chia sẻ phần cần thiết và loại secrets/PII.

## 13. Chẩn đoán các vấn đề thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách khắc phục |
|---|---|---|
| Bảng sắp `100` đứng trước `9` | Giá trị đang là chuỗi, không phải số | Giữ/convert sang Number; dùng unit formatting thay vì ghép chuỗi |
| Bảng “Top 10 errors” không có service đang lỗi | Query topk/limit theo tiêu chí khác hoặc filter sau limit | Kiểm tra query nguồn, đổi thứ tự filter/sort/limit; query service riêng |
| Lọc cột không thấy một service có thật | Service không nằm trong kết quả backend đã trả | Đổi query/khung thời gian; không chỉ đổi UI filter |
| Bật pagination nhưng chỉ có một vài trang | Backend limit hoặc transform Limit đã cắt hàng | Kiểm tra số hàng gốc và tiêu đề Top N |
| Lật trang thấy hàng thay đổi hoặc bị lặp sau refresh | Kết quả đang cập nhật; sort có nhiều hàng bằng nhau | Dùng absolute time range, khóa phụ `ORDER BY` ổn định, cân nhắc snapshot |
| SQL OFFSET sâu chạy rất chậm | Database phải bỏ qua nhiều hàng | Index, filter trước, dùng keyset/cursor khi backend hỗ trợ |
| Table có nhiều hàng trên cùng service | Dữ liệu chứa nhiều timestamps/labels hoặc join một-nhiều | Chọn Instant/Reduce/Group by với khóa rõ |
| Bảng tỷ lệ lỗi luôn lớn hơn 100% | Sai phép tính hoặc Percent 0–1 vs 0–100 | Kiểm tra PromQL/SQL và cấu hình Unit |
| Sort theo ngày bị sai | Trường là chuỗi giờ địa phương, timezone mơ hồ | Dùng timestamp kiểu Time và offset/UTC đúng |
| Lọc chỉ có “No data” | Sai label, query rỗng, không có ingest hoặc data frame trước đó đã bị cắt | Bỏ dần filter, kiểm tra Explore và backend |
| Table rất chậm dù chỉ hiển thị 20 hàng/trang | Query đã tải rất nhiều hàng, pagination chỉ UI | Giảm dữ liệu tại backend, đẩy filter/aggregation/limit xuống query |
| Người xem không thấy dữ liệu nhưng admin thấy | Thiếu quyền data source/backend/tenant, không phải lỗi pagination | Kiểm tra RBAC, data source permissions và quyền backend |
| Màu ô thể hiện lỗi nhưng value đúng là 0 | Threshold/value mapping sai đơn vị hoặc phạm vi | Kiểm tra giá trị gốc, mappings, thresholds và unit |

## 14. Bài tập thực hành và tự đánh giá

### Bài tập A — Phân biệt ba loại sắp xếp

Cho danh sách dịch vụ minh họa:

| service | errors_5xx | error_pct |
|---|---:|---:|
| checkout | 280 | 4,2 |
| payments | 50 | 8,0 |
| catalog | 20 | 0,5 |
| profile | 30 | 3,0 |

**Yêu cầu:** (1) sắp theo `errors_5xx` giảm dần; (2) sắp theo `error_pct` giảm dần; (3) giải thích vì sao bảng đầu tiên và thứ hai không nên được đặt cùng tiêu đề “Top services”.

**Đáp án định hướng:** (1) checkout → payments → profile → catalog; (2) payments → checkout → profile → catalog. Tiêu chí ưu tiên khác nhau: **số lỗi tuyệt đối** so với **tỷ lệ lỗi**.

### Bài tập B — Lọc sau Top 20

Prometheus trả 20 service nhiều lỗi nhất, nhưng `checkout` đứng thứ 21. Người dùng bật lọc cột `service = checkout` và nhìn thấy bảng trống.

**Câu hỏi:** có thể kết luận checkout không có lỗi 5xx không? Thao tác đúng là gì?

**Đáp án định hướng:** không. UI chỉ lọc 20 service đã tải. Phải truy vấn riêng checkout hoặc đặt selector service **trước khi giới hạn topk**; kiểm tra time range và labels.

### Bài tập C — Tính số trang

Database có 12.000 sự kiện, query `LIMIT 200` trả đúng 200 hàng, Table hiển thị 25 hàng/trang.

**Câu hỏi:** người xem duyệt được mấy trang trong **kết quả hiện tại**? Có tự nhìn thấy event thứ 201 bằng cách chuyển sang trang 9 không?

**Đáp án định hướng:** 8 trang; **không**. Muốn truy vấn thêm dữ liệu phải dùng cơ chế khác từ backend/query, không chỉ pagination UI.

### Bài tập D — Transformation sai thứ tự

Mục tiêu: lấy 10 service có error rate cao nhất nhưng chỉ xét các service có ≥100 requests. Người tạo panel đặt `Sort by error_pct DESC → Limit 10 → Filter requests >=100`.

**Yêu cầu:** sửa thứ tự và giải thích tác hại của thứ tự cũ.

**Đáp án định hướng:** **Filter requests ≥100 → Sort by error_pct DESC → Limit 10**. Nếu limit trước filter, vài service ít traffic bị loại sau đó làm bảng còn ít hơn 10 hàng và bỏ qua service đủ điều kiện phía dưới.

### Bài tập E — Tìm lỗi dữ liệu và quyền

Một Table có cột `trace_id` và `service`, đã bật pagination, nhưng Viewer không mở được trace dù Admin mở được.

**Yêu cầu:** giải thích tại sao không thể sửa bằng thay đổi số hàng/trang; nêu ba nhóm nguyên nhân cần kiểm tra.

**Đáp án định hướng:** khả năng lớn là quyền Grafana/Tempo hoặc backend tenant, data link trỏ sai UID/URL, trace bị sampling/retention hoặc ID không tồn tại. Pagination chỉ đổi cách hiển thị những hàng đã tải.

### Checklist hoàn thành

- [ ] Phân biệt được sorting/filtering/pagination **trên UI**, trong **transformations** và tại **backend**.
- [ ] Biết sort cột số/thời gian đúng kiểu và đọc mục đích của tiêu chí sort.
- [ ] Biết bật bộ lọc cột tương tác khi Table phiên bản đang dùng có hỗ trợ.
- [ ] Biết tạo pipeline lọc hàng → sắp xếp → giới hạn, tránh lọc sau top N sai phạm vi.
- [ ] Giải thích được vì sao pagination UI không tự vượt `LIMIT`, `topk` hoặc backend result limit.
- [ ] Tạo được bảng Prometheus top N hoặc SQL có `ORDER BY` và `LIMIT` với tên cột/đơn vị rõ.
- [ ] Biết khi nào nên dùng Explore Logs/Tempo thay cho bảng chung.
- [ ] Kiểm tra Query inspector khi thiếu hàng và phân biệt lỗi quyền với lỗi filter.

## 15. Tài liệu tham khảo chính thức

- [Grafana — Table visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/table/).
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/).
- [Grafana — Filter data by values transformation](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/).
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/).
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/).
- [Grafana — PostgreSQL data source](https://grafana.com/docs/grafana/latest/datasources/postgres/).
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/).
- [Grafana — Data links and actions](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/).
- [Prometheus — Operators and functions](https://prometheus.io/docs/prometheus/latest/querying/operators/).
- [Loki — LogQL metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/).

**Ghi nhớ:** **Sort** quyết định hàng nào đứng trước; **Filter** quyết định hàng nào còn trong tập xét; **Pagination** quyết định bao nhiêu hàng của **kết quả đã có** được nhìn thấy trên mỗi trang. Khi xây bảng phục vụ điều tra sự cố, luôn xác định **giới hạn từ backend**, thứ tự transformations, kiểu dữ liệu, đơn vị và quyền truy cập trước khi coi bảng là bức tranh đầy đủ của hệ thống.
