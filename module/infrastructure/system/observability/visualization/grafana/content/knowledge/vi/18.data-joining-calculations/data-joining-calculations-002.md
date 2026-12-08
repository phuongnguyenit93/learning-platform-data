# Phân biệt ghép trong với ghép ngoài và dữ liệu bị thiếu

Một dashboard Grafana hiển thị bảng tình trạng hệ thống gồm **requests/giây** và **lỗi HTTP 5xx/giây** theo dịch vụ. Khi thêm phép **Join by field**, dịch vụ `checkout` đột nhiên biến mất khỏi bảng. Trong khi đó, Prometheus vẫn ghi nhận lưu lượng của checkout và người trực đang điều tra một sự cố quan trọng.

Điều gì đã xảy ra? Rất có thể hai truy vấn không có cùng tập khóa: truy vấn lưu lượng trả `checkout`, còn truy vấn lỗi không trả series nào cho `checkout` trong khoảng đã chọn. Nếu dùng **Inner Join**, Grafana chỉ giữ các khóa có mặt ở **cả hai phía**, khiến hàng checkout bị loại. Nếu dùng **Outer Join**, hàng checkout có thể còn xuất hiện, nhưng field lỗi bị **null**. Cả hai kết quả đều có logic, song nếu không hiểu chúng, người xem sẽ nhầm **hàng bị loại** với **dịch vụ không tồn tại** hoặc nhầm **lỗi chưa có dữ liệu** với **0 lỗi**.

Bài thuộc chương **Ghép và tính toán** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Trong module, người học xây dựng dashboard Grafana để truy vấn và trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; dùng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để điều tra sự cố hệ thống. Trọng tâm ở đây là **chọn đúng phép ghép và diễn giải chính xác dữ liệu thiếu**, không chỉ tạo bảng đẹp.

> **Nguyên tắc:** Inner Join trả lời “những khóa nào khớp giữa các nguồn?”, còn Outer Join giúp nhận ra “những khóa nào có ở ít nhất một nguồn?”. Việc một field không có giá trị sau ghép **không đồng nghĩa** giá trị đó bằng 0.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích **khóa ghép (join key)**, **cardinality**, **Inner Join**, **Outer Join**, và vì sao khóa khớp khác với dữ liệu có cùng ý nghĩa.
2. Dự đoán chính xác **hàng nào được giữ**, hàng nào bị loại và field nào thành **null** trên các bảng ví dụ.
3. Phân biệt **Outer join cho Time series** và **Outer join cho dữ liệu bảng** trong transformation **Join by field** của Grafana, khi phiên bản hiện hành hỗ trợ.
4. Nhận diện ba trường hợp khác nhau: **zero hợp lệ**, **null sau join** và **query không trả series**; đồng thời không coi query error là zero.
5. Kiểm tra **timestamp alignment**, timezone, query step, nhãn và thời gian trong phép ghép metrics.
6. Phát hiện **join một–nhiều hoặc nhiều–nhiều** làm nhân hàng và sai tổng; xác định cấp độ của từng metric trước khi ghép.
7. Ghép dữ liệu đúng phạm vi khi dùng Prometheus, Loki, Tempo hoặc nguồn SQL/API tương thích; không nhầm số log/span với số request.
8. Dùng **Explore, Query inspector, Inspect → Data** và debug từng transformation để nghiệm thu output.
9. Cân nhắc khi nào cần **đẩy phép ghép/tính toán xuống backend** thay vì làm trong panel.
10. Kiểm tra dashboard sau Save, reload, đổi variables và provisioning.

## 2. Cấu trúc đầu vào: một phép ghép cần ít nhất hai tập dữ liệu

Giả sử Query A trả **tốc độ request** theo dịch vụ:

**Bảng A — Request rate**

| service | requests_per_second |
|---|---:|
| checkout | 100 |
| payment | 80 |
| inventory | 50 |

Query B trả **tốc độ lỗi HTTP 5xx** theo dịch vụ:

**Bảng B — Error rate**

| service | errors_per_second |
|---|---:|
| checkout | 2 |
| inventory | 5 |
| notification | 1 |

Cả hai bảng dùng cột `service` làm khóa. Nhưng tập khóa khác nhau:

```text
Keys(A) = {checkout, payment, inventory}
Keys(B) = {checkout, inventory, notification}

Giao hai tập = {checkout, inventory}
Hợp hai tập = {checkout, payment, inventory, notification}
```

**Inner Join** làm việc với **giao** hai tập khóa. **Full Outer Join** làm việc với **hợp** hai tập khóa, điền null vào những field không có bản ghi tương ứng.

Không nên đọc hai bảng thành “A là danh sách service đúng, B là danh sách service sai”. Chúng chỉ là hai tập quan sát, có thể có filter, retention, label và cách đếm khác nhau.

### 2.1. Khóa ghép có vai trò gì?

Khóa ghép là một hoặc nhiều field được dùng để quyết định các hàng có thuộc cùng đối tượng/điểm thời gian hay không.

Ví dụ:

| Khóa | Trường hợp sử dụng | Nguy cơ |
|---|---|---|
| `service` | Một hàng per service trong cùng môi trường | Trùng tên service giữa clusters/tenants |
| `environment + service` | Một hàng per service per environment | Thiếu một trong hai khóa khi join |
| `cluster + namespace + pod` | Kết hợp telemetry cấp pod | Pod restart/ID đổi, tên không bền |
| `Time` | Hai chuỗi cùng mốc đánh giá | Timestamp lệch vài giây tạo null |
| `Time + service` | Nhiều services theo cùng mốc | Join theo Time đơn độc có thể nhân hàng |
| `trace_id` | Ghép log và trace metadata của cùng trace | Một trace có nhiều log lines/spans, dễ join 1-n |

Khóa **phải mô tả đúng đơn vị quan sát**. Việc hai bảng có field cùng tên `service` không bảo đảm chúng cùng cluster, tenant hoặc definition.

### 2.2. Chọn cấp độ trước khi chọn phép ghép

Một metric `requests_per_second` có thể ở cấp **service**, còn health status ở cấp **pod**. Nếu join theo `service` mà không xác định kết quả mong muốn, RPS có thể bị lặp qua các pods. Cần trả lời:

- Một hàng cuối là **service**, **pod**, **request**, **log line** hay **timestamp/service**?
- Các khóa có **duy nhất** ở mỗi phía không?
- Những metrics có cùng time range, labels và đơn vị không?
- Có dịch vụ nào không trả dữ liệu ở một phía?
- Sau join có dùng **Group by / Sum / Reduce** hay không?

Một phép join đúng cú pháp nhưng sai cấp độ quan sát có thể làm số liệu sai mà Grafana không báo lỗi.

## 3. Inner Join: chỉ giữ các khóa khớp ở cả hai phía

Với A và B ở mục 2, **Inner Join trên `service`** tạo bảng:

| service | requests_per_second | errors_per_second |
|---|---:|---:|
| checkout | 100 | 2 |
| inventory | 50 | 5 |

Giải thích:

- `checkout` có trong cả A và B ⇒ **giữ**.
- `inventory` có trong cả A và B ⇒ **giữ**.
- `payment` chỉ có trong A ⇒ **loại**.
- `notification` chỉ có trong B ⇒ **loại**.

Không được kết luận “payment không có request” hoặc “notification không có lỗi”. Hai hàng đó chỉ **không có đủ điều kiện hiện trong kết quả Inner Join theo khóa đã chọn**.

### 3.1. Khi nào Inner Join phù hợp?

Inner Join có thể phù hợp khi:

- Câu hỏi chỉ áp dụng cho **những đối tượng hiện có ở cả hai nguồn**.
- Cần kết hợp hai metric mà **không muốn giữ hàng thiếu một metric**.
- Bạn đã kiểm chứng rằng **không xuất hiện ở một phía** là trường hợp phải loại theo yêu cầu nghiệp vụ.
- Bảng phục vụ bước tính chỉ chạy được khi đủ cả numerator và denominator, và sự loại bỏ là **có chủ đích, được mô tả minh bạch**.

Ví dụ tiêu đề phù hợp: **“Các service có cả request rate và error rate đã quan sát trong khoảng chọn”**.

### 3.2. Khi nào Inner Join nguy hiểm?

Inner Join không thích hợp nếu bạn muốn dashboard là **danh sách đầy đủ service đang phục vụ**. Khi Query B không có series cho service có zero errors hoặc lỗi instrumentation, một phép Inner Join có thể **ẩn mất service này**.

Một sai lầm khác là lấy số hàng của bảng Inner Join làm **tổng số services đang hoạt động**. Đây chỉ là **số service nằm trong giao của những kết quả query**.

### 3.3. Biểu diễn trực quan

```mermaid
flowchart TD
    A["A: checkout, payment, inventory"] --> J{"Inner Join theo service"}
    B["B: checkout, inventory, notification"] --> J
    J --> C["Output: checkout, inventory"]
    C --> D["payment và notification không xuất hiện"]
```

## 4. Outer Join: giữ cả hàng không khớp và biểu diễn phần thiếu

**Full Outer Join theo `service`** trên cùng dữ liệu:

| service | requests_per_second | errors_per_second |
|---|---:|---:|
| checkout | 100 | 2 |
| payment | 80 | **null** |
| inventory | 50 | 5 |
| notification | **null** | 1 |

Bảng có **bốn hàng**, là hợp các khóa của A và B.

- `payment` vẫn có RPS=80, nhưng Query B **không có kết quả tương ứng**.
- `notification` vẫn có errors/s=1, nhưng Query A **không có kết quả tương ứng**.

Ở đây **null không phải ký hiệu “có lỗi” hay “không có lỗi”**. Nó chỉ cho biết không có giá trị từ phía tương ứng của phép ghép tại khóa đó.

### 4.1. Ưu điểm khi điều tra hệ thống

Outer Join giúp nhìn thấy **độ phủ dữ liệu**:

- Service có metric traffic nhưng không có metric lỗi.
- Service có log lỗi nhưng thiếu application request metric.
- Target tồn tại trong inventory nhưng không có scrape data.
- Cùng mốc thời gian nhưng một truy vấn không trả mẫu.
- Dịch vụ/nhãn chỉ được thấy ở một nguồn.

Nó hữu ích cho bảng **đối chiếu coverage** và phát hiện nguồn thiếu dữ liệu thay vì để Inner Join xóa các hàng bất thường.

### 4.2. Outer Join không có nghĩa mọi dữ liệu đều đúng

Một bảng có nhiều hàng hơn **không nhất thiết tốt hơn** nếu:

- Một key bị viết khác giữa hai nguồn (`checkout` và `checkout-api`).
- Cùng service name ở hai tenants bị gộp.
- Query A và B dùng khoảng thời gian khác nhau.
- Một khóa không duy nhất gây nhân hàng.
- Một biến dashboard làm chỉ một query lọc production, query còn lại lấy staging.
- Một bên thực sự thiếu dữ liệu do instrumentation hỏng.

Outer Join cho thấy **sự không khớp**, nhưng bạn vẫn phải phân biệt **vắng bản ghi hợp lệ** với **sai khóa/nhãn**.

## 5. So sánh tổng hợp Inner và Outer

| Tiêu chí | Inner Join | Full Outer Join |
|---|---|---|
| Giữ khóa có ở **cả hai** phía | Có | Có |
| Giữ khóa chỉ có ở A | Không | Có, field B null |
| Giữ khóa chỉ có ở B | Không | Có, field A null |
| Có thể che service thiếu một metric | **Có** | Ít hơn, vì còn hàng để kiểm tra |
| Dễ tạo null do thiếu phía đối ứng | Không ở khóa khớp, nhưng field gốc vẫn có thể null | **Có** |
| Phù hợp bảng coverage | Không phải lựa chọn chính | Thường hữu ích |
| Phù hợp tính trên những bản ghi đủ hai metric | Có thể | Cần xử lý null có chủ đích |
| Tự biết null nghĩa là zero không? | Không | Không |
| Tự sửa timestamp/labels sai không? | Không | Không |
| Tự tránh join 1-n không? | Không | Không |

### 5.1. SQL còn có Left/Right Join

Trong SQL, **LEFT JOIN** giữ toàn bộ khóa phía trái, còn **RIGHT JOIN** giữ phía phải; **FULL OUTER JOIN** giữ cả hai. Đây là các khái niệm hữu ích để hiểu phép ghép.

Tuy nhiên, **Grafana Join by field không nhất thiết cung cấp riêng mọi biến thể SQL LEFT/RIGHT** ở mọi phiên bản. Giao diện Grafana phổ biến có các mode như **Inner**, **Outer (time series)** và **Outer (tabular)**. Hãy chọn theo mode thật đang có và kiểm tra kết quả, không suy ra rằng mọi lựa chọn SQL đều hiện trên panel editor.

Nếu nghiệp vụ yêu cầu chính xác **tất cả service trong inventory dù không có metric ở cả hai nguồn**, có thể phải xây **bảng nền (universe) riêng từ inventory** rồi ghép có chủ đích tại backend/nguồn SQL; Outer Join giữa A và B **không thể tạo service không có mặt trong cả A lẫn B**.

## 6. Phân biệt dữ liệu thiếu với số 0

Khi bảng sau Outer Join có:

| service | rps | error_rps |
|---|---:|---:|
| checkout | 100 | 0 |
| payment | 80 | null |
| inventory | null | 2 |

Ba tình huống khác nhau:

1. **checkout.error_rps = 0:** có một giá trị **0 được trả về**. Nếu instrumentation và query đúng, đây có thể là bằng chứng số lỗi/giây bằng 0 trong tập quan sát/cửa sổ.
2. **payment.error_rps = null:** thiếu giá trị B khớp `payment`. Không biết lỗi bằng 0 hay query không có series, thiếu nhãn, timeout, permission, hoặc instrumentation.
3. **inventory.rps = null:** thiếu giá trị A. Không được tính tỷ lệ lỗi `2/null` thành một phần trăm có nghĩa.

**Không được thay toàn bộ null thành 0** chỉ vì muốn Table không có ô trống.

### 6.1. Năm trạng thái cần tách riêng

| Trạng thái | Bằng chứng | Có được tự coi là 0? |
|---|---|---|
| **Giá trị 0 hợp lệ** | Query trả field số bằng 0 | Là 0 theo định nghĩa query |
| **Giá trị null** | Field tồn tại nhưng thiếu value | **Không** |
| **Không có series/row** | Query không trả bản ghi tương ứng | **Không**, cần xem lý do |
| **Query error** | Backend timeout, cú pháp sai hoặc không có quyền | **Không**, dữ liệu chưa có kết quả đáng tin |
| **Dữ liệu đến muộn** | Một phía chưa được ingest xong trong cùng khoảng | **Không**, cần độ trễ/chu kỳ làm mới |

Cùng một hình ảnh “trống” có thể đến từ năm nguyên nhân khác nhau. Điều tra nguồn trước khi đặt value mapping.

### 6.2. Missing không phải trạng thái healthy

Nếu một Stat sau phép join lấy `null` rồi mapping thành 0% và tô xanh, người xem có thể tưởng **không có lỗi**, trong khi metric pipeline không hoạt động.

Cách trình bày an toàn:

- Hiển thị **No data / Không có dữ liệu** hoặc ô null tách biệt.
- Cho phép drill-down đến panel kiểm tra ingestion/scrape.
- Nếu có quy tắc điền zero có căn cứ, **tài liệu hóa điều kiện** và kiểm thử độc lập.
- Với Alerting, cấu hình chính sách **No Data/Error** riêng; một transformation trong panel không tự tạo alert rule.

### 6.3. Ví dụ vì sao 0/0 không phải 0%

Giả sử tính:

\[
\text{error ratio (\%)}=100\times\frac{\text{error\_rps}}{\text{request\_rps}}.
\]

| request_rps | error_rps | Kết quả |
|---:|---:|---|
| 100 | 2 | 2% |
| 80 | 0 | 0% nếu cả hai là giá trị hợp lệ cùng phạm vi |
| 80 | null | **Không xác định từ dữ liệu hiện có** |
| 0 | 0 | **Không xác định** vì mẫu số bằng 0 |
| null | 2 | **Không xác định** |
| 100 | 200 | Giá trị bất thường 200%; cần kiểm tra đơn vị, tập đếm và nhân bản |

Đừng dùng transformation “Replace null with 0” cho cả bảng rồi tính ratio mà không chứng minh điều kiện hợp lệ.

## 7. Outer Join trong Grafana: Time series và Tabular khác nhau

Trong **Transformations → Join by field**, Grafana hỗ trợ nhiều cách ghép tùy phiên bản và loại dữ liệu. Những tên thường gặp:

- **Inner**: giữ các bản ghi có khóa phù hợp.
- **Outer (time series)**: ghép các mốc thời gian; giữ những thời điểm không có trong mọi series.
- **Outer (tabular)**: ghép dữ liệu dạng bảng theo field; giữ cả những hàng không khớp.

**Lưu ý:** cách hiển thị tên, tùy chọn field và hình dạng output có thể khác theo Grafana version, data source plugin và loại frames. Hãy dùng kết quả Inspect Data của instance để xác nhận thay vì giả định SQL trực tiếp.

### 7.1. Inner Join tabular

Nguồn một bản ghi per service:

```text
A: [service, rps]
B: [service, error_rps]

Join by field:
  Field = service
  Mode  = Inner
```

Đầu ra chứa những services **có trong cả hai** tập.

### 7.2. Outer Join tabular

```text
A: [service, rps]
B: [service, error_rps]

Join by field:
  Field = service
  Mode  = Outer (tabular)
```

Đầu ra giữ services chỉ ở một trong hai, field còn thiếu là null theo semantics tương ứng.

Đừng nhầm mode tabular với outer time series nếu dữ liệu là bảng Instant query không có field time có ý nghĩa.

### 7.3. Outer Join time series

Nguồn:

**Query A**

| Time | rps |
|---|---:|
| 10:00 | 100 |
| 10:05 | 80 |
| 10:10 | 70 |

**Query B**

| Time | error_rps |
|---|---:|
| 10:00 | 2 |
| 10:06 | 4 |
| 10:10 | 1 |

**Inner Join theo Time:**

| Time | rps | error_rps |
|---|---:|---:|
| 10:00 | 100 | 2 |
| 10:10 | 70 | 1 |

**Outer Join theo Time:**

| Time | rps | error_rps |
|---|---:|---:|
| 10:00 | 100 | 2 |
| 10:05 | 80 | null |
| 10:06 | null | 4 |
| 10:10 | 70 | 1 |

Một mốc 10:05 ở A **không tự khớp** mốc 10:06 ở B. Outer Join không được hiểu là “tự tìm mẫu gần nhất” hoặc “tự nội suy dữ liệu hợp lý”.

### 7.4. Khi số bước query không khớp

Prometheus Query A có step 30s; Loki metric query B có step 1m; hoặc hai backend bắt đầu evaluation từ timestamps khác nhau. Lúc này:

- Inner Join theo Time có thể giảm mạnh số mốc chung.
- Outer Join tạo nhiều mốc với null ở phía đối ứng.
- Một phép Calculate ngay sau join có thể trả phần lớn null.
- Giá trị sau khi “Fill previous” hoặc “Connect null” có thể tạo **ảo giác dữ liệu liên tục**, nếu không có giới hạn freshness.

**Ưu tiên kiểm tra query step, time range, timestamp alignment và bản chất cửa sổ** trước khi thêm transformation để lấp khoảng trống.

### 7.5. Một đồ thị có đường liền chưa chắc có dữ liệu liên tục

Time series panel có tùy chọn nối null hoặc span gaps. Đây là lựa chọn hiển thị; nó không chứng minh metric được đo liên tục. Nếu Outer Join để lộ khoảng thiếu, người trực nên có cách nhìn thấy nó, không che bằng cách nối đường vô hạn.

## 8. Độ phân giải và các cửa sổ thời gian ảnh hưởng phép ghép thế nào?

Một điểm time series có thể là kết quả tổng hợp trên **cửa sổ quá khứ**.

Ví dụ Prometheus:

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production"
    }[5m]
  )
)
```

Giá trị tại 10:05 biểu diễn ước lượng tốc độ dựa trên **mẫu counter trong năm phút trước 10:05**, không phải một request duy nhất đúng 10:05.

Trong Loki:

```logql
sum by (service_name) (
  count_over_time(
    {environment="production"} |= "timeout" [5m]
  )
)
```

Giá trị tại 10:05 là **số log lines khớp trong năm phút trước 10:05**, không phải throughput requests/s. Hai query có thể khớp timestamp nhưng **không có nghĩa số liệu có thể chia trực tiếp**.

### 8.1. Khớp timestamp khác khớp ngữ nghĩa

Một bảng sau join:

| Time | HTTP RPS | Timeout log lines/5m |
|---|---:|---:|
| 10:05 | 120 | 18 |

Là một bảng quan sát có thể hữu ích. Nhưng công thức `18 / 120 = 15%` **sai đơn vị**: tử số là log lines/5m, mẫu số requests/s. Hơn nữa, một request có thể tạo nhiều log lines.

Khi muốn error ratio request, nên dùng **counter requests lỗi** và tổng requests cùng định nghĩa từ Prometheus, hoặc metric tương thích đã chứng minh đếm theo request.

### 8.2. Rate và count không thay thế được bằng rename

| Biểu thức | Đại lượng | Unit |
|---|---|---|
| `rate(counter[5m])` | Tốc độ tăng counter ước tính | Đơn vị/giây |
| `increase(counter[1h])` | Mức tăng counter ước tính trong khoảng | Đơn vị |
| `count_over_time(logs[5m])` | Số dòng log phù hợp trong cửa sổ | Log lines/5m |
| `rate(logs[5m])` | Tốc độ dòng log phù hợp | Log lines/giây |

Không thể đổi tên `log_count_5m` thành `error_rps` hoặc đặt unit requests/s trong field override để làm phép ghép có ý nghĩa mới.

### 8.3. Tránh lấy mẫu một bên quá thưa

Nếu latency p95 được tính 5 phút một điểm, còn request RPS tính 15 giây một điểm, một Outer Join có thể sinh nhiều null ở cột p95. Hãy cân nhắc:

- Có cần ghép hai chuỗi theo từng timestamp không?
- Có thể hiển thị **hai Time series** riêng với chú thích cửa sổ không?
- Có thể query hai metric với cùng evaluation step phù hợp không?
- Có cần giảm về **một giá trị per service** cho bảng điều tra thay vì join mọi điểm?
- Nếu resampling/aggregation được dùng, sai số và ngữ nghĩa có được giải thích không?

Không có transformation nào tự biến những cửa sổ không đồng nhất thành dữ liệu đồng nhất nếu quy tắc nghiệp vụ chưa rõ.

## 9. Ghép theo Time hay theo service?

Một bài toán phổ biến: hai Prometheus queries cùng trả nhiều services và nhiều timestamps.

Query A:

| Time | service | rps |
|---|---|---:|
| 10:00 | checkout | 100 |
| 10:00 | payment | 80 |

Query B:

| Time | service | error_rps |
|---|---|---:|
| 10:00 | checkout | 2 |
| 10:00 | payment | 1 |

Nếu chỉ join trên **Time**, ở mốc 10:00 có hai hàng từ A và hai hàng từ B. Với một phép join tabular theo Time thông thường, có thể tạo **bốn cặp**:

```text
checkout RPS 100 — checkout errors 2    (đúng)
checkout RPS 100 — payment errors 1     (sai)
payment  RPS 80  — checkout errors 2    (sai)
payment  RPS 80  — payment errors 1     (đúng)
```

Đây là lỗi **join nhiều–nhiều vì khóa thiếu service**.

### 9.1. Cần khóa ghép đủ cụ thể

Đơn vị quan sát là **(Time, service)**. Vì vậy để ghép đúng, cần cả hai yếu tố.

Grafana Join by field có thể cho chọn **một field** làm khóa trong một mode nhất định; không mặc định UI hỗ trợ tổ hợp nhiều field giống SQL ở mọi phiên bản. Cách xử lý có thể là:

- **Tính hai đại lượng cùng query ở backend** nếu có thể.
- Dùng **Join by labels** hoặc transformations phù hợp với shape/labels khi hỗ trợ.
- Tạo một khóa tổng hợp **(Time, service)** trong backend/bảng trung gian nếu có logic rõ.
- Chuẩn hóa query và frames thành một dạng cho mỗi service/series trước khi join theo Time.
- Dùng **SQL/API backend** có JOIN nhiều khóa khi yêu cầu phức tạp.
- Tách thành panel riêng nếu ghép không mang lại giá trị vận hành.

**Không nên ghép theo Time đơn độc trên bảng chứa nhiều dịch vụ rồi lấy ratio** nếu chưa chứng minh tất cả cặp kết quả vẫn cùng service.

### 9.2. Khi cần phân biệt environment/cluster

Cùng một `service=checkout` có thể tồn tại trong:

```text
environment=production, cluster=cluster-a
environment=staging,    cluster=cluster-test
```

Join theo service mà bỏ environment/cluster sẽ trộn dữ liệu khác phạm vi. Khóa logic tối thiểu có thể là **environment + cluster + service**, đôi khi cần tenant/namespace.

Trước khi thiết kế transformation, xác định **hợp đồng định danh**: hai nguồn dùng nhãn `service`, `service_name` hay `resource.service.name`, có tương đương thật không?

## 10. Join một–nhiều: vì sao tổng metrics có thể bị nhân đôi?

Giả sử Query A trả RPS cấp service:

| service | rps |
|---|---:|
| checkout | 100 |
| payment | 60 |

Query B trả trạng thái pods:

| service | pod | ready |
|---|---|---|
| checkout | checkout-a | true |
| checkout | checkout-b | true |
| payment | payment-a | true |

Join theo `service` có thể tạo:

| service | rps | pod | ready |
|---|---:|---|---|
| checkout | 100 | checkout-a | true |
| checkout | 100 | checkout-b | true |
| payment | 60 | payment-a | true |

Nếu sau Join có transformation **Group by service / Sum rps**, checkout trở thành **200 RPS**. Nhưng query nguồn chỉ đo **100 RPS cấp service**.

### 10.1. Đọc cardinality trước và sau

| Phía A per key | Phía B per key | Số cặp khớp có thể tạo | Ý nghĩa |
|---:|---:|---:|---|
| 1 | 1 | 1 | Một–một, thường dễ kiểm chứng |
| 1 | 2 | 2 | Một–nhiều, giá trị A bị lặp |
| 3 | 2 | 6 | Nhiều–nhiều, nguy cơ nhân bản lớn |
| 1 | 0 | 0 Inner; 1 unmatched ở Full Outer | Thiếu phía B |
| 0 | 2 | 0 Inner; 2 unmatched ở Full Outer | Thiếu phía A |

Đây là cách hiểu của phép ghép quan hệ trên bảng; chi tiết hình dạng đầu ra Grafana phụ thuộc mode/frame/plugin. Nhưng cảnh báo **một khóa không duy nhất có thể tạo nhiều hàng** luôn cần kiểm chứng.

### 10.2. Chỉnh cấp độ trước khi ghép

Nếu mục tiêu là một hàng per service:

- Tổng hợp pod health thành **số pod ready** và **tổng pod** per service (hoặc một trạng thái service được định nghĩa).
- Giữ RPS cấp service một lần.
- Join hai bảng **đều một hàng per service**.

Nếu mục tiêu là một hàng per pod:

- Cần RPS **per pod** thật, hoặc ghi rõ RPS cấp service không thuộc pod nào cụ thể.
- Đừng sao chép RPS toàn service sang từng pod và gọi đó là RPS pod.

Đừng kỳ vọng **Organize fields**, **Sort by**, **Unit** hay **Thresholds** sửa được lỗi nhân bản của phép ghép.

## 11. Ghép từ Prometheus: “không có series lỗi” là bẫy lớn

Giả sử app instrument counter `http_server_requests_total` với nhãn `service`, `status`, `environment`. Cần kiểm tra metric và nhãn thật trong Explore; chúng không phải tên bắt buộc do Grafana tạo.

### 11.1. Query A: tốc độ tổng requests

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production"
    }[$__rate_interval]
  )
)
```

### 11.2. Query B: tốc độ requests HTTP 5xx

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production",
      status=~"5.."
    }[$__rate_interval]
  )
)
```

Nếu một service chưa từng có HTTP 5xx, có thể **không có counter series cho status 5xx**; do vậy Query B có thể **không trả series** cho service ấy. Điều này khác một series được trả có giá trị số 0.

Nếu ghép Query A/B dạng bảng per service:

- **Inner Join** có thể bỏ service chưa có B.
- **Outer Join** giữ service nếu A trả, nhưng field 5xx có thể null.
- **Biểu thức ratio** sau join không được tự coi null là 0 khi chưa chứng minh metric instrumentation đầy đủ.

### 11.3. Tính error ratio trực tiếp trong PromQL thường an toàn hơn Join thủ công

Khi metric thật và labels phù hợp:

```promql
100 *
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production",
      status=~"5.."
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production"
    }[5m]
  )
)
```

**Lợi ích:** Prometheus thực hiện vector matching theo nhãn tại backend, không cần ghép các Time series bằng timestamp/transformations của panel.

**Nhưng vẫn cần kiểm tra:**

- Query tử số thiếu series có thể khiến ratio vắng, không tự là 0.
- Mẫu số bằng 0 hoặc không có traffic không phải 0% healthy.
- Nhãn `service` không đủ định danh nếu nhiều cluster/tenant được gộp.
- Cửa sổ numerator/denominator phải tương thích.
- Percentile latency không được chia/cộng giống số đếm.
- Nếu prometheus chỉ nhìn một tenant mà dashboard title ghi “toàn production”, cần sửa phạm vi.

Nếu muốn thể hiện **không có error series** thành zero trong trường hợp đã xác nhận có request tổng hợp và instrumentation bảo đảm toàn bộ errors được đếm, có thể thiết kế phép điền zero có điều kiện **từ phía metric tổng hợp hợp lệ**. Đó là một quyết định về ngữ nghĩa monitoring, không phải hành động mặc định của Outer Join.

### 11.4. PromQL vector matching khác Join by field của Grafana

Prometheus có các phép toán nhị phân với **vector matching theo labels**. Grafana Join by field thao tác trên **data frames query đã trả về**.

Khác biệt cần nhớ:

| Khía cạnh | PromQL vector matching | Grafana Join by field |
|---|---|---|
| Nơi chạy | Prometheus/backend tương thích | Tầng transformation của panel |
| Định danh | Labels của samples | Field/khóa trong frames |
| Thời điểm tính | Khi backend đánh giá expression | Sau query responses |
| Xử lý data source khác | Không ghép trực tiếp Loki/Tempo raw frames | Có thể nhận frames từ nhiều sources nhưng cần chuẩn hóa |
| Thiếu dữ liệu | Theo semantics vector matching của PromQL | Theo join mode, null/missing rows |
| Kiểm chứng | Prometheus Explore/query | Explore + Inspect/Debug transformations |

Đừng coi chúng là cùng một hàm với cùng các trường hợp biên.

## 12. Loki và dữ liệu logs: ghép được không đồng nghĩa so sánh được

Loki lưu log lines cùng timestamp, labels và message. Ví dụ tìm log lỗi:

```logql
{service_name="checkout"} |= "timeout"
```

Đây là **log query**, không phải bảng số log requests/second.

Một LogQL metric query:

```logql
sum by (service_name) (
  count_over_time(
    {environment="production"} |= "timeout" [5m]
  )
)
```

có thể trả **số log lines khớp trong cửa sổ 5 phút** theo service.

### 12.1. Ghép log metric với application metric cần chú thích

Nếu ghép Prometheus RPS với Loki count của timeout logs theo service/time:

| service | HTTP RPS | timeout_logs_5m |
|---|---:|---:|
| checkout | 100 | 12 |
| payment | 80 | null |

Bảng này có thể hữu ích để biết **đồng thời có traffic và log timeout hay không**. Nhưng không được tính `timeout_logs_5m / HTTP RPS` và đặt tên “request error ratio”.

Lý do:

- Logs là số **dòng**, không phải requests.
- Một request có thể sinh nhiều dòng timeout.
- Một dòng log có thể được ghi ngay cả khi không có user request.
- Log ingest có thể trễ hơn metric.
- Labels/tenant/time range có thể khác.
- Một cửa sổ count và một tốc độ là hai đại lượng không đồng nhất.

### 12.2. Ghép danh sách log events bằng trace ID

Giả sử một nguồn Table từ Loki đã parse:

| trace_id | service_name | log_message |
|---|---|---|
| t-01 | checkout | timeout |
| t-01 | checkout | retry |
| t-02 | payment | unauthorized |

Một nguồn trace summary có:

| trace_id | duration_ms |
|---|---:|
| t-01 | 430 |
| t-02 | 80 |

Join theo `trace_id` tạo **hai hàng t-01** cùng duration_ms=430. Điều đó có thể phù hợp nếu mục tiêu là **gắn duration vào từng log line**, nhưng không được Sum duration rồi kết luận tổng trace latency=860 ms.

Nếu muốn **mỗi trace một hàng**, cần chuẩn hóa log side thành một hàng per trace (ví dụ đếm số log events per trace) trước khi join.

### 12.3. Log timestamps và trace timestamps cần cùng quy tắc

Ngay cả khi log có trace ID, không nên ghép theo timestamp đơn thuần, vì:

- Timestamp log và span start có thể khác vài mili/giây.
- Một trace có nhiều log events tại nhiều thời điểm.
- Ingestion timestamp có thể khác event timestamp.
- Clock skew giữa services có thể xảy ra.

Trace ID giúp định danh tốt hơn nếu được instrument đúng và hợp lệ; time range vẫn cần giữ để điều tra và giới hạn tìm kiếm.

## 13. Tempo: một trace có nhiều spans, không phải một request-rate series

Tempo lưu traces và spans với cấu trúc parent/child. Một trace có thể có nhiều spans, nhiều services và duration fields.

Nếu bạn có bảng **trace summaries** từ một nguồn tương thích, có thể ghép với một bảng logs theo trace ID. Nhưng cần hiểu:

- **Một trace ID** có thể khớp nhiều **log lines**.
- **Một trace** có thể có nhiều **spans**; join trace summary với span rows là một–nhiều.
- Traces có thể bị **sampling**; không thể coi các rows đó là mọi production requests.
- Span duration cộng lại có thể **không bằng end-to-end duration**, vì spans có thể chồng lấn.
- Trace ID/string cần được giữ nguyên, không Convert thành Numeric.

### 13.1. Bảng minh họa

**Traces:**

| trace_id | root_service | total_duration_ms |
|---|---|---:|
| t-01 | checkout | 430 |
| t-02 | payment | 80 |

**Spans:**

| trace_id | span_id | service | duration_ms |
|---|---|---|---:|
| t-01 | s-1 | checkout | 430 |
| t-01 | s-2 | payment | 250 |
| t-01 | s-3 | database | 35 |
| t-02 | s-4 | payment | 80 |

Sau Join theo trace_id có thể có 3 hàng cho t-01. Field total_duration_ms=430 bị lặp ba lần. **Đừng Sum nó thành 1.290 ms**.

Nếu mục tiêu là **một trace summary mỗi hàng**, nên giữ nguồn trace summary riêng hoặc tổng hợp spans thành một tập chỉ số đúng ngữ nghĩa trước khi join.

### 13.2. Tránh ép raw traces vào Join by field nếu shape không phù hợp

Trace view là cấu trúc chuyên biệt; không mặc định nó trả **bảng quan hệ** với `trace_id/span_id/duration` sẵn cho phép Join. Khi cần join, hãy xác nhận **data source/plugin thực sự trả một data frame dạng bảng**, có fields/keys hợp lệ.

Nếu người trực muốn tìm nguyên nhân request chậm, liên kết từ panel metrics hoặc logs sang **Tempo Trace view** thường an toàn hơn biến toàn bộ spans thành một bảng lớn rồi ghép tùy tiện.

## 14. Join trong SQL: một phép đối chiếu rõ ràng

Khi có SQL backend tương thích, cú pháp SQL giúp minh họa các phép ghép. SQL chạy **ở database**, trước khi Grafana nhận data frames; chỉ dùng nếu môi trường có SQL data source và bảng tương ứng.

Ví dụ PostgreSQL tự chứa với dữ liệu giả lập:

```sql
WITH traffic(service, rps) AS (
  VALUES
    ('checkout', 100.0),
    ('payment', 80.0),
    ('inventory', 50.0)
),
errors(service, error_rps) AS (
  VALUES
    ('checkout', 2.0),
    ('inventory', 5.0),
    ('notification', 1.0)
)
SELECT
  COALESCE(t.service, e.service) AS service,
  t.rps,
  e.error_rps
FROM traffic AS t
FULL OUTER JOIN errors AS e
  ON t.service = e.service
ORDER BY service;
```

Kết quả là bốn services và các trường null như mục 4.

### 14.1. So INNER và FULL OUTER trong SQL

Đổi:

```sql
FULL OUTER JOIN errors AS e
```

thành:

```sql
INNER JOIN errors AS e
```

sẽ chỉ giữ checkout và inventory, như mục 3.

**Đây là minh họa cú pháp PostgreSQL**, không phải hướng dẫn dán SQL vào Query editor Prometheus/Loki. Nhiều hệ quản trị CSDL có cú pháp/khả năng `FULL OUTER JOIN` khác nhau; phải dùng cú pháp của backend thật.

### 14.2. COALESCE trong khóa khác với COALESCE giá trị metric

Trong câu SQL:

```sql
COALESCE(t.service, e.service) AS service
```

chỉ chọn **khóa có mặt** từ A hoặc B để hiển thị tên service ở hàng unmatched. Nó **không biến metric null thành 0**.

Ngược lại:

```sql
COALESCE(e.error_rps, 0) AS error_rps
```

sẽ **đổi mọi null của error_rps thành 0**, bất kể null bắt nguồn từ thiếu bản ghi, lỗi nguồn hay một giá trị null thật. Không nên dùng công thức này trong dashboard vận hành nếu chưa có **hợp đồng dữ liệu** chứng minh null nghĩa là 0.

### 14.3. Left Join cho một tập nền xác định

Nếu có **service inventory** độc lập, SQL LEFT JOIN từ inventory có thể giữ tất cả services trong danh mục:

```sql
SELECT
  i.service,
  t.rps,
  e.error_rps
FROM service_inventory AS i
LEFT JOIN service_rps AS t
  ON t.service = i.service
LEFT JOIN service_errors AS e
  ON e.service = i.service;
```

Đây là **schema giả định**, không phải câu SQL có thể chạy nếu ba bảng chưa tồn tại. Nó minh họa lý do Outer Join giữa hai bảng telemetry **không đủ** khi muốn liệt kê cả service không có bất kỳ metric nào.

Cũng cần biết service inventory có thể chứa service đã ngừng hoạt động; hãy định nghĩa tiêu chí “đang phục vụ” thay vì mặc định inventory=healthy.

## 15. Add field from calculation sau Join

Sau một phép Outer Join, bảng:

| service | rps | error_rps |
|---|---:|---:|
| checkout | 100 | 2 |
| payment | 80 | null |
| inventory | 50 | 5 |
| notification | null | 1 |

Muốn tạo field **error_ratio_pct**, cần:

1. Hai metric cùng đơn vị **requests/s** theo cùng service/cửa sổ.
2. Numerator thật sự là tập con lỗi của denominator.
3. Denominator lớn hơn 0.
4. Không có null/NaN/Inf.
5. Join không nhân bản hàng.
6. Tên service/environment khớp đúng.

Kết quả kỳ vọng:

| service | rps | error_rps | error_ratio_pct |
|---|---:|---:|---:|
| checkout | 100 | 2 | 2% |
| payment | 80 | null | **Không xác định** |
| inventory | 50 | 5 | 10% |
| notification | null | 1 | **Không xác định** |

### 15.1. Dùng Add field from calculation

Trong Grafana, **Add field from calculation** có thể tạo field từ phép tính nhị phân giữa hai fields, với những chế độ như Binary operation/Reduce row tùy phiên bản.

Pipeline minh họa:

```text
Query A → rps per service
Query B → error_rps per service
        ↓
Join by field: service, Outer (tabular)
        ↓
Add field from calculation:
  ratio = error_rps / rps
        ↓
Add field from calculation:
  ratio_pct = ratio * 100
        ↓
Unit: Percent (0-100)
        ↓
Table: service, rps, error_rps, ratio_pct
```

**Không được suy ra** phép tính trên hai fields có hàng null tạo ra 0. Kiểm tra output thực trong Inspect Data; nếu có Infinity/NaN, phải xử lý theo quy tắc đã định nghĩa.

### 15.2. Tỷ lệ sau Join sai nếu khóa bị nhân

Nếu join RPS cấp service với lỗi cấp pod, một dòng service có thể nhân ra nhiều hàng. Khi tính ratio trên các cặp không đúng cấp độ:

- Kết quả có thể là một phần trăm bất thường.
- Group by Mean ratio có thể không phải ratio của tổng requests.
- Sum numerator/denominator sau join có thể đã nhân bản.
- Một service có pod nhiều hơn vô tình được gán trọng số lớn hơn.

Để lấy **tỷ lệ toàn service**, tổng hợp numerator và denominator về cùng một cấp rồi chia, thay vì lấy trung bình các ratios per pod không trọng số.

### 15.3. Trạng thái thiếu cần có cách trình bày riêng

Đối với hệ thống observability, có thể thêm cột **data_quality**:

| service | data_quality | Hành động |
|---|---|---|
| checkout | complete | Cho phép tính tỷ lệ |
| payment | missing_error_metric | Kiểm tra series/metric lỗi |
| inventory | complete | Cho phép tính tỷ lệ |
| notification | missing_request_metric | Kiểm tra traffic metric |

Đây là **thiết kế bảng đề xuất**, không phải transformation Grafana tự sinh đúng các cột ấy. Cần một phép phân loại có căn cứ từ các field/query và lỗi backend. Không thể khẳng định chất lượng dữ liệu “complete” chỉ vì hai số khác null nếu nguồn có sampling hoặc nhãn bị trộn.

## 16. Transformations sau Join: thứ tự rất quan trọng

Grafana thực thi transformations **theo thứ tự**. Một chuỗi thường gặp:

```mermaid
flowchart TD
    A["Queries A/B → data frames"] --> B["Chuẩn hóa names/types/labels"]
    B --> C["Join by field: đúng khóa và mode"]
    C --> D["Đọc output: rows/null/duplicates"]
    D --> E["Add field from calculation (nếu hợp nghĩa)"]
    E --> F["Organize/Filter/Sort"]
    F --> G["Field options: unit, thresholds, mappings"]
    G --> H["Table/Time series"]
    H --> I["Inspect → Data & Save/reload"]
```

### 16.1. Loại khóa quá sớm

Nếu Filter fields by name loại `service` trước Join, Grafana không còn trường khóa để ghép. Sau đó chọn một field khác chỉ để phép Join “chạy được” là cách sửa nguy hiểm.

**Giữ khóa cho đến sau Join**; sau đó mới chọn cách ẩn/đổi tên trong Table nếu đúng.

### 16.2. Rename field trước Join

Một nguồn dùng `service`, nguồn khác dùng `service_name`. Có thể cần **chuẩn hóa tên field** trước Join, nhưng phải chắc giá trị của chúng thật sự cùng ý nghĩa.

Đổi tên `service_name` thành `service` không tự làm `checkout-api` bằng `checkout`. Nếu values khác quy ước, cần mapping có kiểm soát.

### 16.3. Reduce trước Join

Nếu muốn một hàng per service, dùng Reduce/aggregation đúng để mỗi series có **một giá trị** trước khi ghép. Nhưng nếu Reduce làm mất trường `service` hoặc làm tất cả series chỉ còn `Value`, Join có thể không biết ghép theo service nào.

Phải kiểm tra output sau Reduce và giữ danh tính series/labels. Không chọn Reduce Total trên các điểm `rate()` rồi gọi đó là tổng requests.

### 16.4. Filter null sau Outer Join

Nếu dùng Outer Join để **phát hiện những services thiếu dữ liệu**, rồi ngay sau đó Filter data by values bỏ mọi hàng có null, kết quả thực tế trở thành một bảng gần giống Inner Join.

Điều này có thể có chủ đích nếu tiêu đề là **“Chỉ dịch vụ có đủ cả hai metric”**. Nhưng nếu bảng được quảng cáo là **“Kiểm tra coverage của tất cả services”**, đó là sai thiết kế.

### 16.5. Field override sau Join

Join có thể tạo field names như `Value A`/`Value B` hoặc tên được suffix để phân biệt nguồn. Nếu matcher override cũ dựa vào tên `Value`, nó có thể mất tác dụng.

Sau Join kiểm tra:

- Field name cuối và labels.
- Unit RPS, log lines/5m, seconds, ratio 0–100.
- Thresholds và No data mappings.
- Data link dùng field source/target đúng.
- Field được ẩn có còn khả dụng cho link không.

## 17. Bảng khắc phục sai lệch phổ biến

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra |
|---|---|---|
| Một service biến mất sau Join | Inner Join không có khóa ở cả hai nguồn | So tập khóa A/B; dùng Outer nếu cần coverage |
| Hàng có null ở một field | Unmatched key hoặc field gốc null | So query A/B, kiểm tra nguồn và khóa |
| Outer Join có nhiều hàng hơn dự kiến | Hợp khóa lớn, trùng khóa hoặc join 1-n | Đếm khóa và số hàng mỗi phía |
| Bảng RPS tăng gấp đôi | Một–nhiều join rồi Sum | Xem cardinality, cấp service/pod |
| Timestamp 10:05 và 10:06 không khớp | Join trên timestamp cần match chính xác | Kiểm tra step, time range và dữ liệu nguồn |
| Inner Join Time series còn rất ít điểm | Query evaluation timestamps lệch | Kiểm tra interval, step, query mode |
| Error ratio hiển thị 0% khi thiếu series | Null được fill 0 hoặc mapping sai | Xem raw output và chính sách No data |
| Ratio 200% | Numerator khác population, unit sai hoặc nhân bản | Kiểm tra cả hai nguồn, keys và count |
| Prometheus rps và Loki count không chia được | Units/log semantics khác | Không tính request ratio từ log lines |
| Hai dịch vụ bị gộp thành một | Khóa `service` thiếu tenant/cluster | Giữ khóa tổng hợp |
| Không thấy một service dù dùng Outer | Không có trong cả A/B, variable filter hoặc query error | So inventory và nguồn độc lập |
| Data link Tempo mở sai trace | Join log lines ↔ traces 1-n, field reference sai | So trace_id, data frame và URL |
| Value mappings mất sau Join | Field name thay đổi/override không khớp | Inspect final fields và Overrides |
| Query backend nhanh, panel chậm | Join quá nhiều frames/rows trên frontend | Đẩy aggregation/filter hợp lý xuống backend |
| Table trông đầy đủ nhưng thiếu production | Một query staging, một query production | Kiểm tra variables/tenant của từng query |
| Saved dashboard đổi behavior | Provisioning ghi đè/UID khác | Xác minh source-of-truth và readback |
| Viewer không thấy một nguồn | Thiếu quyền data source/tenant | Kiểm tra bằng quyền Viewer thật |

## 18. Quy trình kiểm tra phép ghép trong Grafana

### Bước 1 — Ghi rõ câu hỏi và tập đối tượng

Ví dụ:

> “Hiển thị mọi service có **traffic metric hoặc error metric** trong production, trong năm phút gần nhất. Giữ hàng khi thiếu một metric và đánh dấu missing để người trực kiểm tra.”

Câu này gợi ý **Outer Join** và logic No data minh bạch.

Nếu yêu cầu là:

> “Chỉ tính error ratio cho services có **cả hai metric** hợp lệ, cùng khóa và đơn vị.”

Có thể dùng Inner Join hoặc query backend ratio, nhưng vẫn cần lý do nếu hàng bị loại.

### Bước 2 — Kiểm tra riêng Query A/B trong Explore

Với mỗi query:

- Data source, tenant và quyền.
- Time range, Instant/Range, interval/step.
- Labels: environment, cluster, service, pod.
- Field names/types.
- Số hàng và **số khóa phân biệt**.
- Null, zero, No data hoặc error.
- Unit và độ tin cậy/sampling của nguồn.

Ghi hai tập khóa vào bảng so sánh, không chỉ nhìn hai biểu đồ.

### Bước 3 — Xem Query inspector

Trong panel, mở **Inspect → Query / Query inspector** để kiểm tra:

1. Query thực sau nội suy dashboard variables (nếu UI thể hiện).
2. Ref IDs A/B, data source UIDs, org/tenant.
3. Query mode Instant/Range và step.
4. Thời gian bắt đầu/kết thúc.
5. Response, lỗi và số result series.
6. Query B bị filter thiếu service hay thật sự không có data?

Nếu hai queries dùng time ranges khác nhau, đừng kết luận Join sai trước khi chỉnh phạm vi.

### Bước 4 — Chọn đúng mode và khóa

Trong **Transformations → Join by field**:

- Chọn **Inner** nếu chỉ cần các khóa khớp.
- Chọn **Outer (tabular)** cho bảng dữ liệu cần giữ unmatched rows.
- Chọn **Outer (time series)** khi ghép theo mốc thời gian trong dạng hỗ trợ.
- Chọn **field khóa** thực sự nhận diện đơn vị quan sát.
- Xác minh frame shapes đã tương thích.

Đừng giả định một mode sẽ luôn hoạt động trên mọi tổ hợp data sources; khi UI không hỗ trợ, xem lại định dạng query và transformations chuẩn hóa.

### Bước 5 — Debug output của Join

Nếu UI có **transformation debugger** hoặc chế độ xem input/output từng phép:

- So hàng A/B, số khóa, số kết quả.
- Ghi các khóa unmatched.
- Tìm các khóa xuất hiện nhiều lần.
- Xác nhận null được đặt ở field đúng phía.
- Kiểm tra timestamp có khớp thật không.
- Thử tạm disable Join để xác định bước bắt đầu sai.

Đừng thêm Reduce/Sum trước khi biết kết quả Join có nhân hàng hay không.

### Bước 6 — Inspect → Data

Kiểm tra **data frame cuối**:

| Tiêu chí | Câu hỏi |
|---|---|
| Rows | Inner/Outer giữ đúng tập khóa? |
| Fields | Có tên/kiểu và source rõ? |
| Duplicates | Một key có nhiều hàng ngoài mong đợi? |
| Null | Null do unmatched hay field nguồn vốn null? |
| Timestamps | Có khớp cùng mốc/độ phân giải? |
| Labels | Environment/service/cluster có bị gộp sai? |
| Units | Hai trường có đúng đơn vị cho phép tính? |
| Calculation | Ratio có mẫu số dương và cùng population? |
| Override | Field mới sau Join có đúng unit/threshold? |
| Link | Trace/log drill-down có dùng đúng ID và phạm vi? |

### Bước 7 — Thử biến và tình huống biên

Thử:

- Một service có cả A/B.
- Một service chỉ có A.
- Một service chỉ có B.
- Một service không có ở A/B nhưng có trong inventory.
- Một service có giá trị 0 hợp lệ.
- Một service có RPS=0.
- Một service có nhiều pods ở B.
- Time ranges ngắn/dài, step khác nhau.
- Multi-select/All của variables.
- Query error/quyền backend, không chỉ No data.

### Bước 8 — Save và readback

1. Apply thay đổi panel rồi **Save dashboard**.
2. Reload trên URL/time range đã thử.
3. So dashboard JSON/transformations nếu quy trình quản trị cho phép.
4. Nếu dashboard được provision từ GitOps, cập nhật cấu hình nguồn chính và kiểm tra sau deploy.
5. Mở bằng tài khoản Viewer có quyền tương ứng ở Prometheus/Loki/Tempo.
6. Ghi một ví dụ đối chiếu A/B/output và chính sách null vào description/tài liệu vận hành.

## 19. Tính toán theo dữ liệu thiếu: lựa chọn nào an toàn?

Không có một chính sách đúng cho mọi trường hợp, nhưng có thể dùng ma trận quyết định:

| Mục tiêu | Nên dùng | Cách xử lý missing |
|---|---|---|
| **Chỉ các đối tượng có đủ dữ liệu A/B** | Inner Join hoặc query ratio tại backend | Ghi rõ tập bị loại, không gọi là toàn bộ |
| **Phát hiện nguồn thiếu metric** | Outer Join | Hiển thị null/Unknown và cột data_quality |
| **Giữ mọi service đã biết trong inventory** | Inventory làm tập nền, join có kiểm soát | Giữ hàng dù A/B cùng thiếu |
| **Tính request error ratio** | Query backend với label matching hoặc join đã kiểm chứng | Không chia khi mẫu số 0/null |
| **So logs và throughput** | Table side-by-side hoặc outer join có chú thích | Không tính tỷ lệ logs/requests sai đơn vị |
| **Đối chiếu trace/log cùng request** | Join theo trace_id/request_id có định danh hợp lệ | Kiểm soát một–nhiều; giữ bản ghi gốc |
| **Xem xu hướng hai metric** | Hai Time series hoặc joined frame nếu time alignment đúng | Không tự nối điểm qua gap lớn |
| **Alerting/SLI quan trọng** | Logic ở backend/rule/expression được kiểm chứng | Chính sách No Data/Error riêng |

### 19.1. Khi nào có thể thay null bằng 0?

Chỉ nên cân nhắc khi **đồng thời** chứng minh:

1. Nguồn telemetry vẫn hoạt động và đáng tin trong khoảng.
2. Tập đối tượng có mặt đầy đủ ở một nguồn chuẩn.
3. Định nghĩa metric bảo đảm “không có series con” trong điều kiện ấy **tương đương không có sự kiện**, chứ không phải lỗi thu thập.
4. Việc điền zero được giới hạn **đúng field và trường hợp**, không áp cho mọi null.
5. Có kiểm thử tình huống backend mất kết nối/query lỗi để zero không che sự cố.
6. Người xem biết giá trị đó **được suy ra theo quy tắc**, không phải giá trị thô từ source.

Với lớp hiển thị SLI/SLO, nên ưu tiên quy tắc rõ ở backend hoặc lớp dữ liệu chuẩn, không dựa vào một value mapping “No value = 0” thiếu kiểm chứng.

### 19.2. Không lấy trung bình tỷ lệ từ những hàng sau join

Nếu service A có 1.000 requests và 10 errors, ratio 1%; service B có 10 requests và 1 error, ratio 10%. **Trung bình 1% và 10% là 5,5%**, nhưng tỷ lệ thực trên cả hai là:

\[
\frac{10+1}{1000+10}\times100\%\approx1{,}089\%.
\]

Để tính ratio tổng, cần **tổng numerator / tổng denominator** trên cùng quần thể, không lấy mean các ratios per row. Sau Join, càng phải kiểm tra không có hàng nhân bản làm tăng trọng số.

## 20. Bài thực hành: một bộ dữ liệu, hai kiểu ghép

### 20.1. Điều kiện lab

Có quyền chỉnh sửa một dashboard Grafana thử nghiệm và một data source có thể trả **hai bảng**: Query A và B. Có thể dùng SQL/TestData/source tương thích hoặc metric thật đã được kiểm chứng. Không sửa telemetry production để giả lập lỗi.

Dữ liệu lab:

**Query A:**

| service | rps |
|---|---:|
| checkout | 100 |
| payment | 80 |
| inventory | 50 |

**Query B:**

| service | error_rps |
|---|---:|
| checkout | 2 |
| inventory | 5 |
| notification | 1 |

### Phần A — Kiểm tra dữ liệu gốc

1. Mở Explore chạy A và B riêng; kiểm tra field `service` cùng kiểu và cùng naming convention.
2. Ghi số hàng A=3, B=3, các khóa khác nhau.
3. Xác định đâu là khóa có trong cả hai bảng.
4. Ghi unit của `rps` và `error_rps`.
5. Tạo Table panel có hai queries, đọc frames đầu vào trong Inspect.

### Phần B — Inner Join

1. Thêm **Join by field**, mode Inner, field `service` nếu dữ liệu/frame tương thích.
2. Quan sát output, kỳ vọng **2 hàng**: checkout và inventory.
3. Ghi rằng payment và notification **bị loại vì không khớp khóa**.
4. Thử đổi tên trường khóa ở một phía; giải thích vì sao join không còn hoạt động như trước.
5. Khôi phục field names và kết quả.

### Phần C — Outer Join tabular

1. Chuyển mode sang **Outer (tabular)** nếu phiên bản hỗ trợ và các bảng đúng loại.
2. Kỳ vọng **4 hàng**: checkout, payment, inventory, notification.
3. Ghi chính xác các ô null tại payment.error_rps và notification.rps.
4. So hai kết quả Inner/Outer, khẳng định khác biệt do **tập khóa giữ lại**.
5. Thử tạo cột `data_quality` hoặc một cách chú thích các hàng thiếu, theo khả năng môi trường lab.
6. Không thay null thành zero trong bài nghiệm thu cơ bản.

### Phần D — Join theo Time

Chuẩn bị hai chuỗi:

```text
A: (10:00,100), (10:05,80), (10:10,70)
B: (10:00,2),   (10:06,4), (10:10,1)
```

1. Ghép Inner theo Time và xác nhận **2 mốc**: 10:00, 10:10.
2. Ghép Outer (time series) và xác nhận **4 mốc**: 10:00, 10:05, 10:06, 10:10.
3. Ghi null của những mốc chỉ có A/B.
4. Thử thay step/time range giữa hai queries; giải thích vì sao số mốc chung thay đổi.
5. Không dùng Fill previous/Connect null để che gap nếu chưa có chính sách độ tươi.
6. Hoàn nguyên cấu hình đúng mục đích dashboard.

### Phần E — Join một–nhiều

1. Tạo Query B2 gồm hai pods của checkout.
2. Join với RPS cấp service theo `service` và quan sát RPS của checkout bị lặp.
3. Thử Sum rps trên kết quả join để nhận biết tổng sai.
4. Đề xuất hai cách sửa: tổng hợp B2 về service trước Join, hoặc dùng metric RPS cấp pod và khóa tương ứng.
5. Chứng minh tổng sau sửa bằng query/nguồn độc lập.

### Phần F — Calculation và data quality

1. Tạo `error_ratio_pct=100×error_rps/rps` sau Outer Join trên dữ liệu lab.
2. Kỳ vọng checkout=2%, inventory=10%.
3. Payment/notification có tỷ lệ **không xác định** vì thiếu một phía.
4. Thử trường hợp rps=0/error_rps=0, xác nhận **0/0 không phải 0%**.
5. Kiểm tra unit Percent (0–100), thresholds (nếu có) không biến null thành trạng thái healthy.
6. Nếu metric có sample thật từ Prometheus, đối chiếu ratio query backend cùng phạm vi.

### Phần G — Loki, Tempo và liên kết

1. Nếu Loki có dữ liệu, tạo một Table log events có `trace_id` và một bảng trace summary tương thích nếu được phép.
2. Join theo trace_id; quan sát trường hợp một trace có nhiều log lines.
3. Giải thích vì sao duration bị lặp không được Sum.
4. Tạo link tới Tempo và thử mở trace ID đúng, trong retention và quyền cho phép.
5. Nếu không có dữ liệu Tempo/tabular, ghi **không đủ dữ liệu cho phần mở rộng** thay vì tự bịa trace.

### Phần H — Save và nghiệm thu

1. Dùng Query inspector và Inspect → Data để chứng minh kết quả A/B/Inner/Outer.
2. Thử biến service/environment, single và multi-select/All khi hỗ trợ.
3. Lưu dashboard; reload và kiểm tra mode/field vẫn đúng.
4. Nếu có provisioning, đối chiếu cấu hình nguồn và instance đã deploy.
5. Dùng tài khoản Viewer để xác minh quyền và links.
6. Ghi kết luận: Outer Join để quan sát coverage hay Inner Join cho tập khớp, và **chính sách missing** của dashboard.

### Bảng nghiệm thu

| Mã | Điều kiện đạt |
|---|---|
| **AC-01** | Nêu đúng khóa join và đơn vị quan sát của mỗi hàng |
| **AC-02** | Dự đoán Inner Join A/B có hai hàng checkout, inventory |
| **AC-03** | Dự đoán Outer Join A/B có bốn hàng, đúng ô null |
| **AC-04** | Phân biệt mode Outer time series và Outer tabular |
| **AC-05** | Giải thích khớp timestamp yêu cầu mốc đồng nhất và step/time range phù hợp |
| **AC-06** | Phân biệt zero/null/absent series/query error rõ ràng |
| **AC-07** | Không lấp null thành 0% healthy thiếu bằng chứng |
| **AC-08** | Phát hiện join 1-n/nhân bản và sửa theo cấp service/pod |
| **AC-09** | Tính ratio sau join đúng mẫu số, đơn vị, không chia khi thiếu/zero |
| **AC-10** | Phân biệt PromQL vector matching với Grafana Join by field |
| **AC-11** | Với Loki/Tempo, không nhầm log lines/spans với requests hoặc cộng duration lặp |
| **AC-12** | Kiểm tra Query inspector/Inspect Data và debug từng bước |
| **AC-13** | Thử variables, No data, Save/readback và quyền truy cập |
| **AC-14** | Nêu được khi nào cần inventory/source query/SQL backend thay vì chỉ Outer hai metric |

## 21. Checklist trước khi bàn giao panel ghép dữ liệu

- [ ] Tập đối tượng được nêu rõ: service/pod/trace/timestamp.
- [ ] Hai nguồn có cùng environment, tenant, cluster và time range như dự định.
- [ ] Field khóa có tên, kiểu, giá trị nhất quán.
- [ ] Khóa có **tính duy nhất** phù hợp hoặc đã xử lý cardinality.
- [ ] Đã chọn Inner hay Outer theo **câu hỏi vận hành**, không theo hình trông đầy đủ.
- [ ] Nếu Outer, null được giữ/diễn giải minh bạch.
- [ ] Không tự đồng nhất null, No data, absent series, query error và zero.
- [ ] Nếu ghép time series, đã kiểm tra alignment, step, timestamp, cửa sổ tổng hợp.
- [ ] Không chỉ join theo Time nếu có nhiều services/instances tại cùng thời điểm.
- [ ] Không chỉ join theo service nếu dữ liệu có nhiều environments/clusters.
- [ ] Không để join 1-n/n-n nhân bản RPS, counts hoặc durations.
- [ ] Đã kiểm tra unit của mọi metric trước khi tính toán.
- [ ] Ratio sử dụng numerator/denominator cùng quần thể và mẫu số dương.
- [ ] Không dùng log count/span count để suy ra request error ratio thiếu căn cứ.
- [ ] Không làm mất khóa/field cần thiết trước Join khi áp transformations.
- [ ] Không Filter bỏ hàng null nếu mục tiêu là kiểm tra coverage.
- [ ] Field overrides/thresholds/links vẫn đúng sau khi Join đổi tên field.
- [ ] Query backend và output từng transformation đã được đối chiếu.
- [ ] Nếu cần mọi service từ inventory, có nguồn tập nền đầy đủ.
- [ ] Save/reload và provisioning đã được kiểm tra.
- [ ] Link Prometheus/Loki/Tempo có quyền đúng và không lộ secrets.

## 22. Câu hỏi tự kiểm tra

1. Inner Join giữ những khóa nào từ hai bảng A và B?
2. Full Outer Join có giữ hàng chỉ xuất hiện ở Query A không? Field B nhận gì?
3. Với A={checkout,payment,inventory} và B={checkout,inventory,notification}, Inner/Outer có bao nhiêu khóa?
4. Vì sao null sau Outer Join không đồng nghĩa 0?
5. Một service có RPS nhưng không có series error trong Prometheus có thể bị Inner Join ẩn thế nào?
6. Outer Join hai metrics có tìm ra service không xuất hiện ở cả hai nguồn không?
7. Vì sao cần một service inventory làm tập nền nếu muốn kiểm tra tất cả services đã khai báo?
8. Ghép theo Time, vì sao 10:05 không tự khớp 10:06?
9. Query step của Prometheus và Loki khác nhau có thể ảnh hưởng số hàng Inner Join ra sao?
10. Ghép theo Time nhưng mỗi time có nhiều services có thể gây lỗi gì?
11. Khi nào khóa cần gồm environment, cluster và service?
12. Join RPS cấp service với hai pods của checkout tạo nguy cơ gì khi Group by Sum?
13. Vì sao 0/0 không phải 0% request error ratio?
14. Chia count_over_time logs cho RPS có thể cho một chỉ số request error ratio hợp lệ không?
15. Tại sao một trace summary có thể lặp khi join với nhiều log lines cùng trace_id?
16. Nếu trace ID bị Convert thành số, nguy cơ gì xảy ra?
17. PromQL vector matching khác Grafana Join by field ở lớp nào?
18. SQL `COALESCE(service_a, service_b)` khác `COALESCE(error_rps,0)` như thế nào?
19. Nếu dữ liệu bị sampling, Outer Join có khôi phục những request không thu thập không?
20. Tại sao một bảng Outer với nhiều hàng hơn vẫn có thể sai ngữ nghĩa?
21. Khi nào nên dùng backend aggregation thay vì Join ở panel?
22. Query inspector giúp kiểm tra điều gì mà Inspect Data sau Join không cho biết trực tiếp?
23. Nếu sau Outer Join còn bước Filter loại null, bảng dùng để kiểm tra coverage có còn đúng mục tiêu không?
24. Những thông tin nào phải lưu trong mô tả panel để người khác biết null nghĩa gì?
25. Nếu dashboard được provision, tại sao cần readback sau deploy?
26. Một đường Time series được nối qua null có chứng minh metric liên tục không?

## Ghi nhớ

**Inner Join giữ các khóa khớp; Outer Join giữ cả các khóa không khớp và để lộ phần thiếu.** Đối với Grafana, phải phân biệt dạng **Time series** với **Tabular**, xác định field khóa đúng cấp độ và kiểm tra thời gian, labels, số hàng trước khi tính toán.

Khi thấy một ô trống, hãy hỏi **“đây là 0 hợp lệ, null sau join, query không có series, dữ liệu đến muộn hay query error?”**. Đừng để dashboard biến sự thiếu quan sát thành dấu hiệu khỏe mạnh. Sau khi ghép, tiếp tục kiểm tra **cardinality, đơn vị, ratio, field overrides và data links**, rồi lưu/readback trên dashboard thật. Một kết quả đẹp chỉ đáng tin khi có thể truy ngược về **từng nguồn, từng khóa và từng phép biến đổi**.

## Tài liệu tham khảo

- [Grafana Docs — Transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/): Join by field, Inner/Outer, thứ tự transformations và debug.
- [Grafana Docs — Panel inspector](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): Inspect Data, Query và JSON để kiểm tra data frames.
- [Grafana Docs — Query and transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/): luồng xử lý query/transformations của panel.
- [Prometheus Docs — Operators / vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/): toán tử nhị phân, vector matching theo labels và những trường hợp không khớp.
- [Grafana Loki Docs — Metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/): phân biệt `rate()` và `count_over_time()` cho log lines.
