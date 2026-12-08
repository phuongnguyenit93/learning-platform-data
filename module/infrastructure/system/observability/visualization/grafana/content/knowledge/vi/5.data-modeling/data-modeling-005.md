# Vai trò của trường thời gian và thứ tự dữ liệu

## 1. Vì sao thời gian là một phần của mô hình dữ liệu Grafana?

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, Grafana được dùng để truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học có thể dùng Explore, panels, variables, transformations và liên kết tín hiệu để tìm nguyên nhân sự cố. Nhưng một biểu đồ có đúng metric và một log có đúng nội dung vẫn có thể dẫn đến kết luận sai khi **timestamp không đúng**, **đơn vị thời gian bị hiểu nhầm** hoặc **các hàng dữ liệu chưa được sắp theo thứ tự phù hợp**.

Hãy tưởng tượng dashboard cho thấy tỉ lệ lỗi tăng lúc 10:01, Loki liệt kê log lỗi lúc 10:00:58, còn trace được mở từ log bắt đầu lúc 10:00:57. Chuỗi sự kiện này có thể hoàn toàn hợp lý: hệ thống đã ghi nhận lỗi trước khi Prometheus scrape và trước khi biểu đồ tính toán một điểm trong khoảng thời gian. Ngược lại, nếu một máy chủ có đồng hồ lệch 7 phút, cùng một sự cố có thể trông như những sự kiện không liên quan.

**Trường thời gian (time field)** trả lời “giá trị hoặc sự kiện thuộc thời điểm nào?”. **Thứ tự dữ liệu (data ordering)** trả lời “các bản ghi/điểm được tổ chức theo quy tắc nào?”. Đây là hai khái niệm liên quan nhưng không đồng nhất:

- Một bộ dữ liệu có timestamp đúng nhưng các hàng trả về bị đảo lộn.
- Một danh sách được sắp tăng dần vẫn sai nếu timestamp được gán nhầm đơn vị hoặc múi giờ.
- Một bảng có thể sắp theo giá trị lớn nhất, trong khi biểu đồ thời gian cần thứ tự theo trục X.
- Các tín hiệu có thể dùng timestamp hợp lệ nhưng mang **ý nghĩa thời gian khác nhau**, ví dụ thời gian bắt đầu span khác thời gian Prometheus scrape counter.

Sau bài học, người học có thể:

1. Nhận biết vai trò, kiểu dữ liệu, độ chính xác và múi giờ của trường thời gian.
2. Phân biệt event time, collection/scrape time, ingestion time và query/evaluation time trong observability.
3. Giải thích thứ tự cần thiết đối với time series, logs, traces và dữ liệu dạng bảng.
4. Sử dụng query và transformation của Grafana để kiểm tra và điều chỉnh cách sắp xếp phù hợp.
5. Xây dựng một timeline điều tra sự cố mà không suy luận sai quan hệ nhân quả giữa metrics, logs, traces.

## 2. Bốn kiểu “thời gian” thường xuất hiện

Một luồng dữ liệu thực tế có thể chứa nhiều mốc thời gian. Tùy nguồn, tên trường và độ chính xác khác nhau, nhưng cần phân biệt ít nhất bốn ý nghĩa dưới đây.

| Khái niệm | Nội dung | Ví dụ | Câu hỏi cần kiểm tra |
| --- | --- | --- | --- |
| **Event time** | Thời điểm sự kiện thực sự xảy ra theo nguồn phát | App ghi lỗi tại `10:00:04.120Z` | Đồng hồ ứng dụng có đúng không? Timestamp trong nội dung log hay metadata? |
| **Collection/scrape time** | Thời điểm agent/Prometheus thu thập điểm đo | Prometheus scrape lúc `10:00:15Z` | Điểm đo biểu diễn giá trị tức thời hay tổng tích lũy tại thời điểm scrape? |
| **Ingestion time** | Thời điểm backend tiếp nhận/ghi dữ liệu | Loki nhận log lúc `10:00:08Z` | Có hàng đợi, retry hoặc dữ liệu đến muộn không? |
| **Query/evaluation time** | Mốc mà truy vấn tính kết quả hoặc khoảng thời gian đang xem | PromQL tại `10:01:00Z` với cửa sổ `[5m]` | Bảng/biểu đồ đang xem kết quả tại thời điểm đánh giá hay các raw samples? |

Cùng một sự kiện có thể có chuỗi sau:

~~~text
10:00:04.120Z  Ứng dụng phát sinh lỗi (event time)
10:00:04.130Z  Ứng dụng ghi log, tạo trace/span
10:00:08.000Z  Loki nhận log qua agent/collector (ingestion time)
10:00:15.000Z  Prometheus scrape counter lỗi (scrape time)
10:01:00.000Z  Người dùng chạy query trong Explore (query time)
~~~

**Không suy ra** rằng lỗi “xảy ra lúc 10:00:15” chỉ vì counter lần đầu tăng ở scrape 10:00:15. Một metric dạng counter thường không giữ thời gian chính xác của từng request; nó thể hiện tổng tích lũy được quan sát khi scrape. Logs và traces có thể cung cấp mốc chi tiết hơn, nhưng vẫn phụ thuộc đồng hồ nguồn phát, đường truyền và kỹ thuật instrument.

### 2.1. Event time khác ingestion time

Ví dụ một ứng dụng ngoại tuyến tạo log tại **10:00**, nhưng agent chỉ gửi vào Loki lúc **10:08**. Nếu log được gán timestamp từ sự kiện, nó nằm ở **10:00** trên timeline dù được lưu sau. Nếu agent bỏ qua timestamp trong bản ghi và dùng thời gian đọc file, nó có thể nằm ở **10:08**, làm sai trật tự điều tra.

Trong hệ thống logs, cần biết pipeline lấy timestamp từ đâu: trường `timestamp` trong JSON, metadata của container, định dạng log parser hay đồng hồ của collector. Loki có quy tắc nhận log đến lệch thứ tự; **không phải mọi log cũ đều được nhận vô điều kiện**. Giới hạn phụ thuộc phiên bản và cấu hình lưu trữ/ingester.

### 2.2. Thời gian của trace bao gồm cả khoảng

Một span thường có **start time** và **end time**; duration được suy ra từ độ dài khoảng đó (cần đồng hồ phù hợp). Trace gồm nhiều span lồng nhau hoặc song song, nên không thể biểu diễn đầy đủ bằng cách sắp mỗi span theo một số “time” mà không giữ quan hệ cha–con và khoảng thời gian.

~~~text
UTC         10:00:00       10:00:01       10:00:02       10:00:03
            |--------------|--------------|--------------|
HTTP server    [------------------------------]
DB query                  [--------]
Cache lookup                     [----]
~~~

Ví dụ trên chỉ minh họa sự chồng lấn thời gian; kích thước dấu ngoặc không phải một biểu đồ định lượng. Span có start sớm chưa chắc đã “gây ra” span xuất hiện sau; **quan hệ parent–child, thuộc tính span và ngữ cảnh request** mới giúp diễn giải thứ tự nghiệp vụ.

## 3. Kiểu dữ liệu, độ chính xác, múi giờ và giá trị thiếu

### 3.1. Time field phải được hiểu là thời gian

Một giá trị có hình dạng giống ngày giờ chưa chắc được Grafana nhận diện là kiểu **Time**. Ví dụ bảng dữ liệu từ CSV/SQL/API:

| Giá trị nguồn | Kiểu nguồn | Nguy cơ |
| --- | --- | --- |
| `2026-12-08T03:00:00Z` | Chuỗi ISO 8601 | Có thể là string nếu connector không parse; `Z` chỉ UTC. |
| `2026-12-08 10:00:00` | Chuỗi không có offset | Không biết đó là UTC hay giờ Việt Nam nếu thiếu quy ước. |
| `1700000000` | Unix epoch **giây** | Có thể bị hiểu là milliseconds nếu gắn sai kiểu/đơn vị. |
| `1700000000000` | Unix epoch **milliseconds** | Lệch 1.000 lần nếu giải mã như seconds. |
| `1700000000000000000` | Unix epoch **nanoseconds** | Có thể cần chuyển đổi; không dùng số JS thông thường để bảo toàn mọi nanosecond. |
| `null` hoặc chuỗi rỗng | Thiếu dữ liệu | Không thể đặt điểm vào timeline bằng một mốc thời gian xác định. |

Đối với ví dụ epoch ở bảng: **1700000000 giây = 2023-11-14T22:13:20Z**; các giá trị dài hơn chỉ biểu diễn cùng thời điểm với đơn vị nhỏ hơn. Quy tắc chuyển đổi:

~~~text
epoch_milliseconds = epoch_seconds * 1000
epoch_nanoseconds  = epoch_seconds * 1_000_000_000

time_ms = time_ns / 1_000_000
~~~

Dùng kiểu số nguyên đủ lớn khi giữ nanoseconds để tránh mất chính xác. Trong hệ thống thực, luôn kiểm tra **hợp đồng dữ liệu** của plugin/nguồn trước khi đổi đơn vị: một số API đã dùng milliseconds, một số yêu cầu seconds hoặc RFC3339.

Nếu dữ liệu trả về là string, transformation **Convert field type** có thể hỗ trợ chuyển sang kiểu Time khi định dạng tương thích. Tuy vậy, chuyển kiểu hiển thị không thể khôi phục mốc đúng nếu giá trị gốc đã sai đơn vị, sai múi giờ hoặc bị cắt mất độ chính xác.

### 3.2. Lưu trữ UTC, hiển thị theo múi giờ

Cùng một thời điểm tuyệt đối:

~~~text
UTC:                 2026-12-08T03:00:00Z
Asia/Ho_Chi_Minh:    2026-12-08T10:00:00+07:00
~~~

Hai cách viết trên là **cùng một instant**, chỉ khác biểu diễn. Grafana cho phép chọn timezone cho dashboard hoặc theo cấu hình user/organization/browser tùy phiên bản. Đổi timezone hiển thị **không** làm dữ liệu nguồn tự dịch sang một thời điểm khác.

Các lỗi thường gặp:

- Gửi giờ địa phương `10:00` như thể đó là UTC `10:00Z` → lệch 7 giờ với Việt Nam.
- Trộn timestamp có offset và timestamp không có offset nhưng cùng coi là UTC.
- So sánh screenshot của hai người dùng ở hai múi giờ mà không chuẩn hóa.
- Lọc `now-1h` đúng nhưng dữ liệu có timestamp ngoài giờ hiện tại do đồng hồ máy gửi lệch.
- Kết luận rằng hai bản ghi có timestamp giống nhau thì đồng thời hoàn toàn, mặc dù một nguồn chỉ có độ phân giải theo giây.

Khi điều tra, ghi mốc tuyệt đối với **offset hoặc `Z`**, đồng thời ghi timezone của dashboard. Muốn so sánh dữ liệu từ nhiều nguồn, trước tiên quy về cùng trục thời gian.

### 3.3. Đồng hồ lệch, độ phân giải và timestamp trùng nhau

Nếu hai dịch vụ A và B có clock skew ± vài giây, một log của B có thể trông như xảy ra trước request ở A. Việc đồng bộ đồng hồ bằng cơ chế vận hành phù hợp là quan trọng, nhưng vẫn cần tính đến network delay và buffering.

Hai sự kiện có timestamp giống nhau không nhất thiết là một bản ghi trùng lặp. Để có thứ tự ổn định trong bảng sự kiện, có thể bổ sung `event_id`, `sequence` hoặc trường định danh làm **tie-breaker**. Riêng metrics, hai mẫu cùng timestamp cho cùng một chuỗi có thể xung đột hoặc bị xử lý tùy hệ lưu trữ; không tự gộp hay giữ ngẫu nhiên trước khi xem nguồn dữ liệu.

## 4. Thứ tự hàng: dữ liệu đến trước không nhất thiết xảy ra trước

Xét bốn bản ghi được ứng dụng truyền tới theo thứ tự **nhận**:

| Thứ tự nhận | `event_time` (UTC) | `event_id` | Nội dung |
| ---: | --- | --- | --- |
| 1 | 10:00:12 | E-104 | HTTP 500 trả về |
| 2 | 10:00:03 | E-101 | Bắt đầu request |
| 3 | 10:00:07 | E-103 | DB timeout |
| 4 | 10:00:05 | E-102 | Bắt đầu truy vấn DB |

Khi dựng timeline **sự kiện**, cần sắp tăng theo `event_time`:

~~~text
10:00:03  E-101  Bắt đầu request
10:00:05  E-102  Bắt đầu truy vấn DB
10:00:07  E-103  DB timeout
10:00:12  E-104  HTTP 500 trả về
~~~

Nếu chỉ hiển thị thứ tự nhận 1,2,3,4, người học có thể hiểu sai rằng HTTP 500 xảy ra **trước** khi bắt đầu request.

**Thứ tự tăng dần theo thời gian** thường cần cho dữ liệu time series. **Thứ tự giảm dần** thường hữu ích khi đọc log mới nhất trước. **Thứ tự theo severity**, theo giá trị hoặc theo duration hữu ích cho bảng xếp hạng, nhưng không còn là thứ tự thời gian. Không có một phép sort duy nhất đúng cho mọi ngữ cảnh.

| Mục đích | Trường sắp xếp ưu tiên | Chiều sắp xếp thường dùng |
| --- | --- | --- |
| Vẽ đường thời gian của một series | Time | Tăng dần từ cũ đến mới |
| Xem log mới nhất để phát hiện sự cố | Timestamp của log | Giảm dần từ mới đến cũ |
| Xây dựng timeline nguyên nhân – kết quả | Event time chuẩn hóa, thêm ID khi trùng | Tăng dần |
| Bảng “request chậm nhất” | Duration | Giảm dần |
| Danh sách span trong trace | Start time kết hợp cấu trúc parent–child | Theo timeline của trace viewer |
| Top service lỗi nhiều nhất | Số lỗi/tỉ lệ lỗi | Giảm dần theo giá trị, không theo Time |

Lưu ý: **đổi thứ tự hiển thị không sửa timestamp**, không tạo dữ liệu bị thiếu và không thay đổi thứ tự sự kiện đã xảy ra.

## 5. Grafana biểu diễn dữ liệu thời gian như thế nào?

### 5.1. Data frame và trường Time

Grafana sử dụng mô hình **data frame** để truyền dữ liệu từ query tới panel và transformation. Mỗi frame có các trường (fields), ví dụ `Time`, `Value` và metadata/labels. Đối với time series, trường thời gian phải có kiểu được nhận diện; trường giá trị thường là số.

Một ví dụ:

| Time (UTC) | Value | Labels |
| --- | ---: | --- |
| 10:00:00 | 120 | `service=api` |
| 10:00:15 | 124 | `service=api` |
| 10:00:30 | 130 | `service=api` |

Nếu một plugin trả cột `created_at` chỉ dưới dạng chuỗi, panel Time series có thể không nhận ra trục X hoặc báo thiếu trường time. Đối với SQL datasource như PostgreSQL, kết quả định dạng **Time series** cần cột tên `time` có kiểu timestamp hoặc epoch seconds phù hợp, và kết quả cần **ORDER BY time ASC** để biểu diễn đúng.

### 5.2. Wide và long time series

Cùng dữ liệu từ hai dịch vụ có thể có hai hình dạng:

**Long format:**

| Time | service | latency_ms |
| --- | --- | ---: |
| 10:00:00 | api | 100 |
| 10:00:00 | worker | 80 |
| 10:00:15 | api | 110 |
| 10:00:15 | worker | 90 |

**Wide format:**

| Time | api | worker |
| --- | ---: | ---: |
| 10:00:00 | 100 | 80 |
| 10:00:15 | 110 | 90 |

Wide format có **một trường Time chung** và nhiều trường giá trị. Long format thường dùng trường nhãn để tách series. Transformation **Prepare time series** của Grafana có thể chuyển đổi dạng dữ liệu trong những trường hợp phù hợp.

Điểm cần nhớ:

- Khi ghép các series theo thời gian, timestamps cần tương thích; một điểm ở `10:00:01` và một điểm ở `10:00:00` **không tự nhiên là cùng bucket**.
- Thao tác pivot sang wide có thể cần xử lý bản ghi trùng cùng khóa time/series trước.
- Dữ liệu mất khoảng thời gian có thể hiện `null`, khoảng trống hoặc kết quả đã fill/interpolate tùy query, transformation và panel.
- Cách vẽ nối các điểm không tự chứng minh dịch vụ đã có giá trị trung gian ở mọi thời điểm giữa hai mẫu.

### 5.3. Query trước, transformation sau, panel hiển thị cuối

~~~mermaid
flowchart LR
    A[Backend / Data source] --> B[Query lọc thời gian, chọn trường]
    B --> C[Data frame Time + Values + Labels]
    C --> D[Transformations: sort / convert / join / group]
    D --> E[Panel: Time series / Table / Logs]
    E --> F[Người xem phân tích]
~~~

Trình tự này giúp chọn đúng nơi sửa lỗi:

- **Timestamp sai từ nguồn:** sửa parser, đồng hồ, pipeline hoặc SQL conversion.
- **Kết quả query không có trường Time:** sửa query hoặc cấu hình định dạng.
- **Hàng trả về đảo thứ tự:** ưu tiên chỉnh thứ tự tại query; có thể dùng transformation **Sort by** trên các frame phù hợp.
- **Thứ tự cột không hợp lý:** dùng **Organize fields by name**; đây là thứ tự **cột**, không phải thứ tự **hàng theo thời gian**.
- **Dữ liệu đúng nhưng panel hiển thị khó đọc:** kiểm tra time range, timezone, field type, kiểu panel và các tùy chọn hiển thị.

Grafana cũng có kiểu sort ở Table visualization. Khi người xem nhấn tiêu đề cột Time để đổi chiều sắp xếp, đó là thao tác trình bày bảng; không có nghĩa backend đã thay đổi thứ tự ingest.

## 6. Metrics từ Prometheus: thời điểm lấy mẫu và cửa sổ tính toán

### 6.1. Mỗi điểm metric mang timestamp

Prometheus lưu các mẫu theo chuỗi thời gian được xác định bởi **metric name + labels**. Một ví dụ counter request:

| Timestamp UTC | `http_requests_total{job="api"}` |
| --- | ---: |
| 10:00:00 | 120 |
| 10:00:15 | 124 |
| 10:00:30 | 130 |

Ở ví dụ này, counter tăng **4** giữa hai lần scrape đầu, nhưng không biết **chính xác** bốn request xảy ra lúc nào trong khoảng đó. Đường biểu diễn nối các điểm là cách trực quan hóa mẫu, không phải log giao dịch.

Một số truy vấn để quan sát:

~~~promql
# Giá trị tại mỗi mốc đánh giá của query
http_requests_total{job="api"}

# Tốc độ trung bình theo giây trong cửa sổ 5 phút
rate(http_requests_total{job="api"}[5m])

# Ước lượng số request tăng trong cửa sổ 5 phút
increase(http_requests_total{job="api"}[5m])

# Timestamp của sample được chọn (epoch seconds)
timestamp(http_requests_total{job="api"})
~~~

Các dấu chú thích `#` ở đây là bình luận trong PromQL minh họa; tùy nơi nhập có thể chạy từng biểu thức riêng để dễ đọc kết quả.

**Instant query** đánh giá biểu thức tại một thời điểm. **Range query** đánh giá biểu thức nhiều lần trên một dãy thời điểm, theo một **step** xác định. Khoảng `[5m]` của `rate()` là cửa sổ mẫu được dùng **ở mỗi lần đánh giá**, khác với time range mà người dùng chọn để hiển thị toàn bộ dashboard.

### 6.2. Vì sao kết quả có thể khác “đếm tay”?

- `rate()` và `increase()` sử dụng mẫu trong cửa sổ và có thể nội suy/extrapolate, vì vậy kết quả ước lượng không nhất thiết là số nguyên.
- Counter có thể reset khi tiến trình khởi động lại; tính toán `rate()` được thiết kế để xử lý các lần reset phù hợp, còn trừ hai giá trị counter thô có thể cho kết quả âm và gây hiểu nhầm.
- Scrape bị bỏ lỡ khiến khoảng giữa các mẫu dài hơn. Một đường trên dashboard không thể xác nhận mọi request đã được quan sát ở độ phân giải từng mili giây.
- Thay đổi dashboard time range hoặc `step` ảnh hưởng độ phân giải điểm trả về và khả năng thấy những đợt tăng ngắn.
- Series không có mẫu trong thời gian xem có thể biến mất hoặc rỗng do staleness, label khác, target chưa chạy hay data source/truy vấn lỗi.

Khi điều tra tăng đột biến, hãy bắt đầu từ **time range**, **scrape interval**, **query step** và loại metric (counter/gauge/histogram) rồi mới suy diễn về sự kiện tương ứng trong logs/traces.

### 6.3. Thứ tự trong metrics

Đối với một time series cụ thể, diễn biến theo thời gian cần được đọc từ mẫu cũ sang mới. Nhưng **thứ tự các series** trong legend, tooltip hay kết quả vector không phải thứ tự thời gian và không được dùng để suy ra chuỗi nguyên nhân. Muốn xếp các dịch vụ theo mức lỗi, có thể sort theo **giá trị** (ví dụ `sort_desc` trong PromQL), còn trục X của biểu đồ vẫn dựa trên timestamp.

## 7. Logs từ Loki: timestamp gắn với mỗi dòng và thứ tự kết quả

### 7.1. Dòng log có thời gian, nhãn và nội dung

Một log stream Loki được nhận diện bởi tập labels, ví dụ `{service_name="checkout",environment="staging"}`. Mỗi entry có timestamp và một dòng nội dung; log JSON có thể còn chứa `trace_id`, `level`, `message`.

~~~json
{
  "time": "2026-12-08T03:00:04.120Z",
  "level": "error",
  "service_name": "checkout",
  "trace_id": "e9c1bb125bf645a38d2b96f1c9408e22",
  "message": "payment gateway timeout"
}
~~~

Trong ví dụ, trường `time` nằm trong **nội dung JSON**. Nó **chưa chắc** là timestamp mà Loki đang lập chỉ mục cho log entry. Pipeline thu thập phải parse và gán timestamp phù hợp; nếu không, Loki có thể dùng thời điểm do agent/collector gắn. Người học phải phân biệt **trường thời gian trong message** với **timestamp metadata của log entry**.

### 7.2. Truy vấn logs trong Explore

~~~logql
{service_name="checkout", environment="staging"}

{service_name="checkout", environment="staging"} | json | level="error"

{service_name="checkout", environment="staging"} |= "payment gateway timeout"
~~~

Trên Explore, có thể điều chỉnh time range và chiều sắp xếp log (cũ → mới hoặc mới → cũ, tùy phiên bản và chế độ xem). Các query trên **không tự suy ra** rằng log xuất hiện đầu tiên là sự kiện xảy ra đầu tiên. Muốn dựng timeline, hãy chọn chiều tăng dần và kiểm tra timestamp.

Loki hỗ trợ nhận log **out-of-order** trong phạm vi cấu hình. Theo tài liệu của một số phiên bản, cửa sổ chấp nhận log đến muộn phụ thuộc `max_chunk_age` và giới hạn của ingester; log quá cũ so với entry mới nhất của stream có thể bị từ chối. Không ghi cứng một giới hạn cho mọi cụm Loki: hãy đối chiếu **phiên bản và cấu hình thực tế**.

### 7.3. Hai log trùng timestamp và thứ tự phụ

Ví dụ hai log cùng có `10:00:04.120Z` vì logger chỉ lưu theo milliseconds. Dù được sort theo timestamp, **thứ tự tuyệt đối giữa chúng vẫn chưa xác định**. Nếu cần suy ra thứ tự xử lý, xem thêm:

- `trace_id` và `span_id` để liên kết request/span.
- `sequence_number` hoặc ID giao dịch tăng dần nếu hệ thống có bảo đảm.
- Mốc start/end từ tracing.
- Mối quan hệ nghiệp vụ; đừng coi thứ tự hàng trong truy vấn là bằng chứng tuyệt đối.

Tránh dùng nhãn có cardinality cao như một `trace_id` riêng cho từng request làm stream label Loki trong hệ thống thật. Trace ID thường thích hợp hơn ở **nội dung hoặc structured metadata** để tìm và liên kết, tùy pipeline.

## 8. Traces từ Tempo: thời gian bắt đầu, kết thúc và thứ tự span

Một trace chứa những span đại diện các công việc có start/end, quan hệ cha–con và thuộc tính. Với Tempo, Grafana có thể hiển thị trace timeline, truy vấn TraceQL và liên kết tới logs hoặc metrics khi cấu hình hỗ trợ.

Truy vấn ví dụ trong Explore (nếu có dữ liệu và phiên bản Tempo hỗ trợ):

~~~traceql
{ resource.service.name = "checkout" }
~~~

Hãy xem xét:

1. **Trace start:** mốc bắt đầu request hoặc span đầu tiên được quan sát.
2. **Span start và end:** cho biết công việc diễn ra trong khoảng nào.
3. **Duration:** độ dài span, không phải thời điểm xảy ra.
4. **Quan hệ parent–child:** cấu trúc gọi dịch vụ có thể bổ sung thông tin mà thứ tự start không thể cung cấp.
5. **Sampling và thiếu span:** không thấy span không chứng minh công việc chưa bao giờ xảy ra.
6. **Clock skew giữa máy:** một span child có thể trông như bắt đầu trước parent khi clock không đồng bộ; cần kiểm tra đồng hồ và instrument.

Ví dụ:

| Span | Start (UTC) | End (UTC) | Duration | Quan hệ |
| --- | --- | --- | ---: | --- |
| `POST /checkout` | 10:00:01.000 | 10:00:01.800 | 800 ms | Parent |
| `db SELECT order` | 10:00:01.100 | 10:00:01.300 | 200 ms | Child |
| `payment API` | 10:00:01.350 | 10:00:01.750 | 400 ms | Child |

Nếu sort giảm dần theo duration, `POST /checkout` sẽ đứng đầu. Điều đó **không** có nghĩa parent là nút nghẽn duy nhất; nó bao gồm thời gian của các child. Cần xem các span song song, critical path và thời gian tự thân (self time) khi công cụ cung cấp.

## 9. Truy vấn SQL hoặc nguồn tùy biến: chọn Time và ORDER BY rõ ràng

Khi Grafana kết nối PostgreSQL hoặc nguồn SQL tương thích, query cho Time series cần cột `time` đúng kiểu và kết quả theo trật tự thời gian. Giả sử bảng `request_events` chứa:

~~~sql
-- Lược đồ minh họa trong PostgreSQL
CREATE TABLE request_events (
    event_id     BIGINT PRIMARY KEY,
    occurred_at  TIMESTAMPTZ NOT NULL,
    service      TEXT NOT NULL,
    latency_ms   DOUBLE PRECISION NOT NULL
);
~~~

Để xem latency của mỗi sự kiện theo thời gian trong Grafana PostgreSQL data source:

~~~sql
SELECT
    $__time(occurred_at),
    latency_ms,
    service
FROM request_events
WHERE $__timeFilter(occurred_at)
ORDER BY "time" ASC, service ASC;
~~~

Trong code mode của PostgreSQL plugin:

- `$__time(occurred_at)` trả cột thời gian với alias `time`.
- `$__timeFilter(occurred_at)` lọc theo khoảng thời gian dashboard/Explore.
- `ORDER BY "time" ASC` cho phép các điểm đi từ cũ đến mới.
- Trường `service` giúp phân biệt các series nếu định dạng/kết quả và phiên bản plugin nhận diện phù hợp.

Nếu chỉ cần bảng các request chậm nhất, truy vấn khác:

~~~sql
SELECT
    event_id,
    occurred_at,
    service,
    latency_ms
FROM request_events
WHERE $__timeFilter(occurred_at)
ORDER BY latency_ms DESC, event_id ASC
LIMIT 20;
~~~

Truy vấn này chủ đích **sắp theo độ trễ**, phù hợp cho Table. Không dùng thứ tự hàng này để dựng timeline thời gian.

### 9.1. Gộp bucket phải giữ đúng ý nghĩa thời gian

Ví dụ gộp sự kiện theo mỗi phút (phần cụ thể cho PostgreSQL):

~~~sql
SELECT
    $__timeGroupAlias(occurred_at, '1m'),
    COUNT(*)::DOUBLE PRECISION AS requests,
    service
FROM request_events
WHERE $__timeFilter(occurred_at)
GROUP BY 1, 3
ORDER BY 1 ASC, 3 ASC;
~~~

Một bucket ở `10:00:00` có thể chứa tất cả request trong khoảng phút tương ứng, không có nghĩa **mọi request xảy ra đúng 10:00:00**. Khi kết hợp với metrics từ Prometheus, phải xem xét bucket width, alignment, timezone và cách nội suy của từng nguồn.

### 9.2. Dữ liệu API/CSV: chọn schema trước khi vẽ

Một API có thể trả:

~~~json
[
  {"ts": "2026-12-08T03:00:10Z", "value": 27.0},
  {"ts": "2026-12-08T03:00:00Z", "value": 25.0},
  {"ts": "2026-12-08T03:00:05Z", "value": 26.0}
]
~~~

Để hiển thị một time series đúng, nguồn hoặc plugin cần biến `ts` thành trường kiểu Time, `value` thành số và sắp theo timestamp thành **00 → 05 → 10**. Nếu không sửa được upstream, có thể dùng transformations `Convert field type` và `Sort by` (khi phù hợp với phiên bản và định dạng frame), sau đó kiểm tra lại dữ liệu trong Table/Query inspector.

## 10. Sort, convert, join và transformation: khi nào nên làm ở đâu?

### 10.1. Sắp theo thời gian trong query hay transformation?

| Trường hợp | Ưu tiên | Lý do |
| --- | --- | --- |
| SQL Time series | `ORDER BY time ASC` ngay trong query | Trả về dữ liệu ổn định, đúng yêu cầu time series của datasource. |
| Raw API/CSV bị đảo hàng | Sửa order upstream/plugin; dùng **Sort by** nếu cần | Tránh dựa hoàn toàn vào cách panel tự xử lý thứ tự đầu vào. |
| Chỉ muốn bảng log mới nhất trước | Sort giảm theo timestamp ở query/chế độ xem Table/Logs | Phù hợp nhu cầu đọc sự kiện mới nhất. |
| Bảng top lỗi theo dịch vụ | Sort theo tổng lỗi hoặc tỉ lệ lỗi | Mục tiêu là thứ hạng theo giá trị, không phải timeline. |
| Trường Time đang là string | Chỉnh type/parsing trước; sau đó mới sort | Sort lexicographic của chuỗi không bảo đảm đúng thời gian nếu format khác nhau. |
| Nhiều frame/series cần ghép | Chuẩn hóa time type, interval, labels và phép join | Sort từng frame không làm timestamps lệch nhau tự khớp. |

Trong Grafana, transformation **Sort by** sắp xếp **từng frame** theo field được chọn; tùy chọn đảo chiều dùng để chuyển tăng ↔ giảm. Transformation **Organize fields** giúp đổi tên/ẩn/đổi vị trí **cột**, không thay thế phép sort hàng. Trước khi điều chỉnh, mở bảng dữ liệu hoặc Query inspector để biết thực sự có bao nhiêu frame và field Time đang mang kiểu gì.

### 10.2. Join theo thời gian không phải ghép theo vị trí hàng

Giả sử Prometheus trả:

| Time | RPS |
| --- | ---: |
| 10:00:00 | 30 |
| 10:00:15 | 45 |
| 10:00:30 | 20 |

Một nguồn SQL trả:

| Time | DB latency |
| --- | ---: |
| 10:00:02 | 90 |
| 10:00:17 | 120 |
| 10:00:32 | 70 |

Nếu join theo **timestamp đúng bằng nhau**, sẽ không có cặp khớp dù hai tập gần nhau. Nếu ghép theo **vị trí hàng** 1–1, kết quả có thể trông hợp lý nhưng thiếu cơ sở về sự đồng thời.

Các cách giải quyết phụ thuộc câu hỏi phân tích:

- Quy định **bucket chung** (ví dụ 15 giây) và cách gán sự kiện vào bucket.
- Dùng join/outer join phù hợp để thấy điểm không có cặp thay vì làm mất dữ liệu.
- Truy vấn nguồn ở cùng khoảng thời gian và độ phân giải thích hợp.
- Khi dùng resampling/interpolation, ghi rõ đó là **ước lượng** và xác minh không tạo ảo giác chính xác.
- Đối với logs/traces, ưu tiên **trace_id** hoặc ID nghiệp vụ khi cần nối những sự kiện cùng request; timestamp chỉ giới hạn khoảng tìm kiếm.

### 10.3. Missing, null, zero và duplicate

| Hiện tượng | Diễn giải đúng | Sai lầm thường gặp |
| --- | --- | --- |
| `null` | Không có giá trị tại mốc đó trong kết quả | Tự động coi là số 0. |
| `0` | Có giá trị đo bằng 0 theo nguồn/query | Coi là “thiếu dữ liệu”. |
| Hai hàng cùng timestamp, khác nhãn | Có thể là hai series khác nhau | Xóa một hàng vì nghĩ duplicate. |
| Hai hàng cùng timestamp và cùng key | Có thể là ingest lặp hoặc nhiều event thật; phải xác minh | Giữ một hàng tùy ý mà không có quy tắc. |
| Khoảng trống trong đồ thị | Có thể mất sample, target down, time range không phù hợp | Mặc định nối đường và kết luận hệ thống ổn định. |

Sự lựa chọn fill missing values bằng `0`, giữ `null` hay nội suy phụ thuộc **ý nghĩa metric**. Ví dụ thiếu dữ liệu CPU không có nghĩa CPU = 0%; nhưng số request theo bucket có thể được fill 0 **nếu biết chắc bucket được quan sát đầy đủ**.

## 11. Kết hợp metrics, logs và traces thành timeline sự cố

Khi thiết kế liên kết từ Prometheus → Loki → Tempo, phải giữ hai điều kiện: **đúng định danh tín hiệu** và **đúng phạm vi thời gian**. Thời gian là bộ lọc giúp thu hẹp điều tra, không nên thay thế hoàn toàn các ID.

### Ví dụ: request checkout thất bại

Giả sử:

| Tín hiệu | Timestamp (UTC) | Bằng chứng |
| --- | --- | --- |
| Trace (Tempo) | Start `10:00:57.200`, End `10:00:58.400` | `trace_id=abc...`, span `payment API` lỗi |
| Log (Loki) | `10:00:58.120` | `level=error`, cùng `trace_id` |
| Metric (Prometheus) | Scrape `10:01:00` | `checkout_errors_total` tăng |
| Grafana query | `10:03:00` | Panel `rate(...[5m])` hiển thị tăng |

Mối liên hệ hợp lý là request lỗi được trace/log ghi gần 10:00:58, rồi counter được scrape ở 10:01. Nhưng **chỉ từ bảng này không thể khẳng định** mỗi điểm tăng của counter thuộc đúng request đó, trừ khi có thêm bằng chứng nhãn hoặc ID và khối lượng dữ liệu phù hợp.

Quy trình điều tra:

1. Ở dashboard, chọn time range bao phủ đợt tăng lỗi; ghi timezone đang xem.
2. Trong Explore Prometheus, kiểm tra metric và `scrape_interval`; xác định khoảng tăng thay vì giả định một timestamp event chính xác.
3. Trong Explore Loki, lọc `service_name`, khoảng thời gian mở rộng quanh sự cố và `level=error`, sau đó sắp tăng dần nếu cần dựng trình tự.
4. Mở trace bằng `trace_id` từ dòng log (derived field hoặc correlation đã cấu hình); so sánh start/end của span với thời gian log.
5. Nếu không tìm thấy trace, kiểm tra sampling, ingest delay, retention, quyền, clock skew, data source UID và range của truy vấn.
6. Tổng hợp kết luận với độ chính xác phù hợp: “lỗi được ghi lúc 10:00:58 và counter tăng ở mẫu scrape 10:01:00”, thay vì viết “Prometheus chứng minh request lỗi đúng 10:01:00”.

### Liên kết tín hiệu cần xử lý khoảng thời gian

- **Logs → traces:** trích trace ID, chuyển đúng datasource Tempo và kiểm tra trace đó có tồn tại.
- **Traces → logs:** truyền service, labels/fields và time range quanh span; thêm buffer hợp lý nếu timestamp agent ghi log khác span start/end một khoảng.
- **Metrics → traces:** nếu dùng exemplars hoặc trace ID từ một sample, cần kiểm tra exporter, data source, việc lưu exemplar và link mapping.
- **Dashboard → Explore:** giữ `from`/`to` và timezone phù hợp; các biến dashboard và quyền data source phải được truyền/áp dụng theo cấu hình.

Một đường link mở được nhưng đích “No data” có thể xuất phát từ **time range quá hẹp** hoặc đồng hồ sai, không chỉ do thiếu cấu hình liên kết.

## 12. Những lỗi thường gặp và cách kiểm tra theo thứ tự

| Triệu chứng trong Grafana | Nguyên nhân có thể | Bước kiểm tra đầu tiên |
| --- | --- | --- |
| Time series báo thiếu time field | Query trả cột chuỗi hoặc sai alias/type | Inspect data frame, xác nhận kiểu Time; đối với SQL dùng alias `time`. |
| Đồ thị nhảy ngược thời gian | Dữ liệu query không sort, timestamp sai đơn vị | Kiểm tra bản ghi thô, `ORDER BY time ASC` và độ dài epoch. |
| Log mới nhất nằm “trước” log cũ | Chế độ sort đang giảm theo thời gian | Xem hướng sắp xếp; đổi sang tăng để dựng timeline. |
| Log xuất hiện trễ nhiều phút | Queue/retry, agent gán ingest time thay event time | So sánh timestamp trong message với metadata và thời điểm backend nhận. |
| Không thấy log trong Last 15 minutes | Lệch timezone, đồng hồ, timestamp quá cũ, ingest bị từ chối | Chọn khoảng tuyệt đối rộng hơn, kiểm tra clock và lỗi ingest. |
| Metrics tăng sau khi trace kết thúc | Scrape diễn ra muộn hơn sự kiện | Kiểm tra `scrape_interval` và timestamp sample. |
| Hai series không join được | Không cùng bucket/time type/độ phân giải | So sánh timestamp chính xác, chuẩn hóa time, chọn quy tắc join. |
| Đường đồ thị có đoạn mất | Null/missing/staleness | Kiểm tra raw samples và quy tắc fill/nối trong panel. |
| Trace có child bắt đầu trước parent | Đồng hồ các host lệch hoặc instrumentation sai | So sánh clock, span ID và parent ID, không chỉ thứ tự trong bảng. |
| Phần log/traces theo link bị trống | Range hẹp, ID/labels sai, dữ liệu bị sampling/retention | Mở trực tiếp ID, tăng time range, kiểm tra quyền/data source. |
| Kết quả `rate()` khác đếm tay | Cửa sổ, step, counter reset, extrapolation | So sánh raw counter, cửa sổ lấy mẫu và số scrape thực. |

Cách chẩn đoán có thể tóm tắt:

~~~mermaid
flowchart TD
  A[Panel hoặc Explore bất thường] --> B{Có trường Time đúng kiểu?}
  B -- Không --> B1[Kiểm tra schema, parser, đơn vị epoch]
  B -- Có --> C{Timestamp đúng instant/timezone?}
  C -- Không --> C1[Kiểm tra UTC, clock skew, event/ingest time]
  C -- Có --> D{Rows và frames có thứ tự phù hợp?}
  D -- Không --> D1[Sửa ORDER BY hoặc Sort by]
  D -- Có --> E{Time range, step, bucket và join đúng?}
  E -- Không --> E1[Chỉnh query, range, interval và liên kết]
  E -- Có --> F[Đọc kết quả theo ngữ nghĩa metrics/logs/traces]
~~~

## 13. Bài thực hành: phục dựng trình tự một sự cố

**Bối cảnh:** bạn là người vận hành dịch vụ `checkout`. Dữ liệu được thu thập không đồng bộ; một collector phát lại log theo lô, trong khi Prometheus scrape mỗi 15 giây.

### 13.1. Đầu vào

Bảng log theo **thứ tự đến**:

| Thứ tự đến | Event time UTC | Nội dung | Trace ID |
| ---: | --- | --- | --- |
| 1 | 10:00:18.000 | HTTP 500 sent | `t-42` |
| 2 | 10:00:04.000 | request started | `t-42` |
| 3 | 10:00:12.000 | payment timeout | `t-42` |
| 4 | 10:00:06.000 | payment called | `t-42` |

Bảng counter metrics:

| Sample time UTC | `checkout_errors_total` |
| --- | ---: |
| 10:00:00 | 6 |
| 10:00:15 | 6 |
| 10:00:30 | 7 |

Trace `t-42` (ID rút gọn chỉ để minh họa, **không phải định dạng trace ID hợp lệ của Tempo**) có span root bắt đầu `10:00:04` và kết thúc `10:00:18`.

### 13.2. Nhiệm vụ

1. Sắp lại bốn log theo **event time tăng dần**. Ghi chuỗi bước nghiệp vụ theo thời gian.
2. Giải thích vì sao `checkout_errors_total` chỉ tăng ở sample `10:00:30` mặc dù log lỗi ghi `10:00:12`.
3. Nêu ít nhất **hai điều cần xác minh** trước khi khẳng định `t-42` làm counter tăng đúng một đơn vị.
4. Nếu log không xuất hiện trong time range của Grafana, nêu cách kiểm tra múi giờ, parser timestamp, ingest time và việc log có bị Loki từ chối.
5. Nếu hai nguồn SQL và Prometheus lần lượt tạo điểm tại `10:00:14` và `10:00:15`, giải thích tại sao join bằng **timestamp bằng nhau** không khớp và đề xuất cách căn bucket.

### 13.3. Gợi ý đáp án

- Thứ tự thời gian: **10:00:04 request started → 10:00:06 payment called → 10:00:12 payment timeout → 10:00:18 HTTP 500 sent**.
- Sample scrape lúc `10:00:15` có thể lấy trước khi request bị xác định là thất bại hoàn toàn hoặc trước khi bộ đếm được cập nhật. Đến `10:00:30`, counter đã tăng và được quan sát. Cần kiểm tra thời điểm instrument tăng counter và khả năng scrape trễ; không tự gán metric về thời điểm log.
- Để liên kết counter với request cụ thể, cần đối chiếu label/định danh, log và trace cùng dịch vụ, kiểm tra có request lỗi nào khác trong khoảng và xác nhận chính sách cập nhật counter.
- Time range nên thử **absolute UTC** bao phủ sự kiện; đối chiếu timezone của dashboard, timestamp metadata, timestamp trong message, đồng hồ và log ingest, query tại backend.
- Join bằng equality của `10:00:14` và `10:00:15` không có kết quả; cần quy tắc **bucketing chung**, ví dụ mỗi 15 giây có cùng biên bucket, rồi gộp/đổi độ phân giải trước khi join. Không ép khớp theo thứ tự hàng.

### 13.4. Bài mở rộng trong môi trường Grafana thực hành

Nếu môi trường đã có Prometheus, Loki và Tempo:

1. Mở Explore và chạy một metric counter có thật, xem cùng biểu thức ở chế độ **Instant** và **Range** để quan sát khác biệt.
2. Đổi timezone dashboard giữa UTC và Asia/Ho_Chi_Minh; chọn một mốc tuyệt đối và xác nhận rằng **giá trị thời điểm tuyệt đối không đổi**.
3. Trong Loki, lấy một log có `trace_id`; thử sắp log theo thời gian tăng/giảm và mở trace tương ứng.
4. Trong một Table có trường Time, áp dụng **Sort by Time**, sau đó so sánh với việc nhấn sort của bảng và truy vấn SQL có `ORDER BY`.
5. Ghi lại nguồn timestamp của mỗi tín hiệu, interval của truy vấn và những điểm dữ liệu bị thiếu hoặc chưa chắc chắn.

**Tiêu chí đạt:** người học trình bày được timeline hợp lý và chỉ ra chính xác **timestamp nào là event**, **timestamp nào là sample**, **timestamp nào dùng để query**, đồng thời không dùng thứ tự ingest để thay thế quan hệ nhân quả.

## 14. Checklist khi thiết kế dashboard và liên kết dữ liệu

Trước khi chốt một panel hoặc một timeline sự cố, trả lời được:

- **Nguồn timestamp:** sự kiện, scrape, ingestion hay query? Ai gán timestamp?
- **Schema:** trường Time thực sự là kiểu thời gian hay chỉ là chuỗi? Đơn vị epoch nào?
- **Timezone:** UTC hay offset nào? Mốc đã được chuẩn hóa chưa?
- **Độ phân giải:** nanoseconds, milliseconds, seconds hay bucket theo phút?
- **Ordering:** kết quả theo time tăng/giảm, theo giá trị, hay theo thứ tự nhận?
- **Series/frame:** dữ liệu wide hay long, một hay nhiều frame, có field/label phân biệt không?
- **Trùng/thiếu:** timestamp trùng xử lý thế nào, `null` có bị nhầm thành 0 không?
- **Sampling/window:** Prometheus scrape interval, query step, range selector và Loki/Tempo retention/sampling có phù hợp không?
- **Correlation:** link có truyền đúng time range, trace ID, labels, data source UID và quyền không?
- **Bằng chứng:** đã kiểm tra query result ở Explore/Inspector và ghi lại timestamp cụ thể chưa?

Trường thời gian cho dữ liệu **vị trí trên trục thời gian**; thứ tự dữ liệu cho người xem **cách đọc các điểm/bản ghi**. Chỉ khi cả hai được xác định đúng, Grafana mới giúp so sánh metrics, logs, traces và dựng được một tiến trình sự cố có thể giải thích, kiểm chứng và tái hiện.

## 15. Tài liệu tham khảo

Các tài liệu chính thức nên đối chiếu theo **phiên bản đang sử dụng**, vì menu, transformations và giới hạn ingest có thể thay đổi:

- Grafana — Query and transform data: https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/
- Grafana — Transform data (Sort by, Convert field type, Prepare time series): https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/
- Grafana — PostgreSQL query editor (Time series, time macros, ORDER BY): https://grafana.com/docs/grafana/latest/datasources/postgres/query-editor/
- Grafana — Dashboard time ranges/timezones: https://grafana.com/docs/grafana/latest/visualizations/dashboards/use-dashboards/
- Prometheus — Querying basics: https://prometheus.io/docs/prometheus/latest/querying/basics/
- Prometheus — Query functions: https://prometheus.io/docs/prometheus/latest/querying/functions/
- Loki — Troubleshoot log ingestion and out-of-order timestamps: https://grafana.com/docs/loki/latest/operations/troubleshooting/troubleshoot-ingest/
- Tempo — Traces and TraceQL: https://grafana.com/docs/tempo/latest/traceql/

Tài liệu dùng nhánh `latest` là nguồn để **đối chiếu**, không phải bảo đảm tính năng/cú pháp sẽ giống ở mọi phiên bản Grafana, Prometheus, Loki hoặc Tempo.
