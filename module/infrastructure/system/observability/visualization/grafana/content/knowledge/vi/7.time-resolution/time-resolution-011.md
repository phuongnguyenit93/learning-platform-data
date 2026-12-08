# Kiểm tra khoảng trống, dữ liệu thưa và so sánh giữa các khoảng

Khi theo dõi hệ thống bằng Grafana, một đoạn **đường biểu diễn bị đứt**, một khoảng trắng trên heatmap hoặc một panel hiển thị *No data* có thể mang nhiều ý nghĩa: ứng dụng thực sự không phát sinh sự kiện, exporter ngừng cung cấp mẫu, pipeline thu thập bị gián đoạn, query đang lọc nhầm nhãn, hoặc cách lấy mẫu và vẽ biểu đồ làm che mất dữ liệu. Tương tự, việc so sánh “hôm nay với hôm qua” có thể gây hiểu nhầm nếu hai khoảng có độ dài, độ phân giải hoặc múi giờ khác nhau.

Bài học thuộc chương **Thời gian và độ phân giải** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Người học sử dụng Grafana để truy vấn và trực quan hóa metrics từ Prometheus, logs từ Loki, traces từ Tempo hoặc nguồn tương thích; kết hợp **Explore, panels, variables, transformations và liên kết tín hiệu** để phân tích sự cố. Các thực hành còn phải phù hợp quyền truy cập và cấu hình dashboard được quản lý qua provisioning khi triển khai thực tế.

Sau bài, người học có thể:

1. Phân biệt **giá trị 0**, **không có mẫu**, **null**, **query lỗi**, **dữ liệu thưa** và **khoảng trống do cách hiển thị**.
2. Kiểm tra chuỗi thời gian theo thứ tự: **thời điểm sự kiện → ingest/scrape → truy vấn → data frame → panel**.
3. Dùng Grafana Explore và Query inspector để đối chiếu **time range, step, interval, nhãn và dữ liệu trả về**.
4. Phát hiện khoảng trống trong metrics, logs, traces mà không tự lấp dữ liệu giả.
5. So sánh hai khoảng theo **cùng định nghĩa chỉ số, độ dài cửa sổ, điều kiện lọc và mức độ phân giải phù hợp**, đồng thời biết dùng PromQL `offset` khi cần.

## 1. Khoảng trống trên biểu đồ nói lên điều gì?

Hãy hình dung một panel *HTTP requests/s* của dịch vụ `checkout` trong 30 phút:

```text
Giá trị
  80 |      /\             /\
  60 |  ___/  \___       _/  \___
  40 |_/          \_____/        \_
     +---------------------------------> Thời gian
       10:00  10:05  10:10  10:15

Trường hợp khác:
  80 |      /\             /\
  60 |  ___/  \_         _/  \___
  40 |_/        \       /        \_
     +----------   --------------------> Thời gian
       10:00   10:05 10:10   10:15
                 ^ không có điểm liên tục
```

Hai biểu đồ có thể trông gần giống nhau nếu cấu hình **nối các điểm thiếu**. Nhưng ý nghĩa khác nhau:

- **Đường hạ về 0:** truy vấn trả các giá trị số 0 ở các thời điểm tương ứng.
- **Đường bị ngắt:** ở một số thời điểm, chuỗi không có mẫu hợp lệ để dựng điểm hoặc giá trị là null.
- **Đường được nối qua khoảng trắng:** có thể panel đã nối hai điểm trước và sau khoảng thiếu; điều này **không chứng minh** backend đã quan sát đầy đủ trong thời gian giữa chúng.
- **Không có cả series:** truy vấn có thể không trả chuỗi nào phù hợp, kể cả trường hợp target biến mất khỏi service discovery.
- **Query error:** backend không thực thi được truy vấn; lỗi này không được diễn giải như “không có sự kiện”.

### 1.1. Sáu trạng thái cần phân biệt

| Trạng thái | Ví dụ | Điều có thể kết luận |
|---|---|---|
| **Giá trị 0 hợp lệ** | `up=0` cho target vẫn nằm trong danh sách scrape nhưng scrape thất bại | Prometheus ghi nhận một lần scrape thất bại tại thời điểm đó |
| **Giá trị khác 0** | `rate(request_counter[5m])=42` | Có các mẫu đủ để tính tốc độ theo cửa sổ query |
| **Không có series** | Metric hoặc label chưa từng được phát sinh trong khoảng hỏi | Chưa thể kết luận bằng 0; cần tìm nguyên nhân thiếu chuỗi |
| **Giá trị null / thiếu điểm** | Join hai frames với timestamps không trùng | Dữ liệu sau biến đổi thiếu giá trị tại vị trí tương ứng |
| **Dữ liệu thưa** | Span/traces được sampling, log lỗi xuất hiện rất ít | Khoảng giữa các sự kiện dài có thể là bình thường |
| **Lỗi query / data source** | HTTP 403, timeout, sai cú pháp | Không có kết quả đáng tin để đánh giá tình trạng hệ thống |

**Nguyên tắc:** *Không quan sát được* khác với *quan sát được giá trị bằng 0*. Cả hai cũng khác với *hệ thống thực sự khỏe*. Khi xử lý sự cố, chính khoảng thiếu có thể là tín hiệu hệ thống quan sát đang gặp vấn đề.

## 2. Thời gian đi qua hệ thống như thế nào?

Một điểm hiển thị trên Grafana liên quan tới nhiều mốc thời gian:

- **Event time:** lúc sự kiện thực sự xảy ra trong ứng dụng.
- **Scrape/collection time:** lúc Prometheus lấy mẫu hoặc agent/collector nhận log/span.
- **Ingest time:** lúc backend nhận dữ liệu; có thể chậm so với event time.
- **Query evaluation time:** lúc backend đánh giá một biểu thức ở mốc thời gian yêu cầu.
- **Render time:** lúc trình duyệt dùng kết quả để vẽ.

```mermaid
flowchart LR
    A["Ứng dụng phát sinh sự kiện"] --> B["Exporter / Agent / Collector"]
    B --> C["Prometheus / Loki / Tempo"]
    C --> D["Grafana truy vấn: range, step, labels"]
    D --> E["Data frames + transformations"]
    E --> F["Panel hiển thị"]
    B -. "chậm/đứt pipeline" .-> X["Khoảng thiếu dữ liệu"]
    D -. "lọc / step / time range" .-> X
    E -. "null / join / nối điểm" .-> X
```

Một biểu đồ trống có thể xuất hiện do lỗi tại **bất kỳ lớp nào**. Vì vậy, trước khi điều chỉnh màu sắc hoặc độ rộng đường, cần biết backend đã thực sự lưu những gì.

### 2.1. Scrape interval, query step và refresh interval là ba thứ khác nhau

| Tham số | Ở đâu? | Ý nghĩa | Ví dụ |
|---|---|---|---|
| **Scrape interval** | Prometheus/agent hoặc pipeline thu thập | Nhịp lấy mẫu metrics từ target | 15 giây |
| **Query step** | Range query tới Prometheus/backend | Khoảng cách giữa các mốc **đánh giá truy vấn** | 30 giây, 1 phút |
| **Grafana interval / min interval** | Panel và query options | Gợi ý độ phân giải cho query/macros, có thể ảnh hưởng step | `$__interval` |
| **Refresh interval** | Dashboard | Bao lâu Grafana **gửi truy vấn mới** | 30 giây |
| **Rate window** | Biểu thức PromQL | Cửa sổ các mẫu dùng để tính `rate()` | `[5m]` hoặc `[$__rate_interval]` |
| **Retention** | Backend Prometheus/Loki/Tempo | Dữ liệu được giữ bao lâu | Tùy hạ tầng |

Ví dụ: metric được scrape mỗi **15 giây**, dashboard refresh mỗi **30 giây**, query range được đánh giá theo step **1 phút**, và mỗi điểm `rate()` dùng mẫu trong **5 phút trước mốc đánh giá**. Chỉ vì dashboard refresh thường xuyên hơn không có nghĩa sẽ xuất hiện nhiều mẫu scrape hoặc dữ liệu lịch sử chi tiết hơn.

**Step không phải thao tác lấy một mẫu thô rồi bỏ phần còn lại theo cách đơn giản.** Mỗi điểm của range query là kết quả *đánh giá biểu thức ở một mốc*. Với `rate()`, backend cần đọc các mẫu nằm trong cửa sổ tính quanh mốc đó; còn một truy vấn instant vector cần tìm mẫu phù hợp theo quy tắc lookback/staleness của hệ thống.

### 2.2. Tại sao tăng time range có thể làm mất đỉnh ngắn?

Khi chuyển dashboard từ **15 phút** sang **7 ngày** trên cùng một panel, Grafana thường chọn step lớn hơn để giới hạn số điểm trả về và lượng dữ liệu vẽ. Sự cố ngắn có thể bị làm mờ hoặc không thể hiện như khi zoom vào một khoảng nhỏ.

Điều này phụ thuộc kiểu metric và phép toán:

- Với **gauge**, truy vấn ở các thời điểm cách xa có thể bỏ lỡ biến động nằm giữa hai mốc đánh giá.
- Với **counter**, `rate()` tính tốc độ bình quân trong cửa sổ; cửa sổ rộng có thể làm mờ một đợt tăng rất ngắn.
- Với **histogram/quantile**, phương pháp tổng hợp và cửa sổ tính cũng tác động khả năng thấy đỉnh.
- Với **log lines**, lọc hoặc giới hạn số dòng trả về có thể khiến người dùng không xem toàn bộ sự kiện; đây là vấn đề khác với step của metric query.

Nếu nghi có sự cố vài chục giây, nên **zoom vào khoảng liên quan** và kiểm tra step/window phù hợp với tần suất dữ liệu thực có, thay vì cố đưa toàn bộ một tuần vào một đường mảnh.

## 3. Khoảng trống ở Prometheus: target lỗi, mất series hay cửa sổ tính quá ngắn?

### 3.1. Đọc metric `up` đúng nghĩa

Prometheus thường tạo metric `up` cho các scrape targets của nó:

- `up=1`: lần scrape tương ứng thành công.
- `up=0`: lần scrape tương ứng thất bại đối với target vẫn được theo dõi.
- **Không có `up`:** target có thể chưa cấu hình, bị loại khỏi service discovery, metric nằm ngoài time range, truy vấn sai label hoặc hệ thống thiếu dữ liệu.

Ví dụ:

```promql
up{job="checkout"}
```

Trong Explore, chạy **Range** trên thời điểm có sự cố và xem từng `instance`. Nếu kết quả có cả `up=0` và `up=1`, Prometheus đang quan sát thành công/thất bại của các lần scrape. Nếu không có series, hãy kiểm tra cấu hình target và metadata ở Prometheus trước khi kết luận target vẫn hoạt động.

Lưu ý: `up` là tình trạng **scrape**. `up=1` không bảo đảm ứng dụng xử lý request thành công hoặc traces/logs đầy đủ.

### 3.2. Dùng `count_over_time()` để biết có bao nhiêu mẫu đã hiện diện

Ví dụ với target có nhãn cụ thể:

```promql
count_over_time(
  up{job="checkout"}[10m]
)
```

Biểu thức đếm **các mẫu được ghi trong 10 phút** đối với mỗi chuỗi `up` hiện diện. Nếu scrape interval là 15 giây và quá trình thu thập ổn định, về lý thuyết có khoảng 40 lần lấy mẫu trong 10 phút; số thực tế còn tùy ranh giới thời gian, thay đổi cấu hình và tình trạng scrape. Không đặt ngưỡng cố định cho mọi hệ thống.

Với target vẫn được theo dõi, các lần scrape thất bại thường vẫn sinh mẫu `up=0`, nên **count vẫn có thể cao dù ứng dụng không scrape được**. Count giúp đánh giá *mức độ có mặt của mẫu*, không thay thế việc đọc giá trị `up`.

Ngoài ra, khi **toàn bộ series vắng mặt**, `count_over_time()` có thể không trả series nào. Nó không tự tạo một hàng chứa số 0.

### 3.3. Dùng `absent_over_time()` để phát hiện không có series nào phù hợp

Ví dụ khi mong đợi luôn có dữ liệu từ job `checkout`:

```promql
absent_over_time(
  up{job="checkout"}[10m]
)
```

Trong Prometheus, biểu thức này trả vector có giá trị **1** khi **không có chuỗi nào** khớp điều kiện trong cửa sổ 10 phút; nếu vẫn có dữ liệu phù hợp thì thường trả **vector rỗng**. Không nên hiểu vector rỗng trong trường hợp này là lỗi query.

**Phạm vi quan trọng:** câu query trên chỉ trả lời “có ít nhất một series `up{job="checkout"}` không?” Nó **không** phát hiện việc mất riêng một instance khi những instance khác của cùng job vẫn còn. Để kiểm tra một instance kỳ vọng, phải chỉ định nhãn `instance` tương ứng hoặc sử dụng danh sách target kỳ vọng từ nguồn inventory/service discovery và phương pháp đối chiếu phù hợp.

### 3.4. Lookback và staleness có thể làm đường biểu diễn khó hiểu

Prometheus instant vector query chọn mẫu gần nhất theo quy tắc **lookback** và xử lý **staleness**. Cấu hình mặc định phổ biến có lookback khoảng **5 phút**, nhưng có thể được tùy chỉnh và hành vi cụ thể tùy cách dữ liệu được thu thập/đánh dấu stale.

Hệ quả:

- Có lúc điểm mới không xuất hiện ngay khi vừa xảy ra gián đoạn, vì phép đánh giá còn tìm thấy mẫu hợp lệ gần trước đó.
- Khi series đã stale hoặc không còn mẫu trong lookback, query có thể không trả series.
- Range functions như `rate()`, `count_over_time()` xét **mẫu trong cửa sổ** và có quy tắc khác với instant selector.

Vì thế, muốn tìm một khoảng thiếu ngắn không nên chỉ quan sát một panel Stat dùng instant query. Hãy dùng **range query** trên đúng giai đoạn và kiểm tra các mẫu của từng instance.

### 3.5. Cửa sổ `rate()` quá ngắn có thể gây *No data*

Counter cần đủ mẫu trong cửa sổ để tính tốc độ. Nếu scrape interval là 30 giây mà query dùng `rate(counter[15s])`, tại nhiều mốc đánh giá sẽ không đủ dữ liệu để tính tốc độ.

Trong Grafana, nên cân nhắc:

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      service="checkout"
    }[$__rate_interval]
  )
)
```

Macro `$__rate_interval` của Grafana thường giúp chọn cửa sổ rate thích hợp hơn với độ phân giải truy vấn và scrape interval đã cấu hình. Tuy vậy, **macro không thể khôi phục mẫu scrape đã mất**, và không thay thế việc kiểm tra giá trị scrape interval thực, cấu hình data source, min step và khả năng có ít nhất hai mẫu phù hợp.

Nếu muốn cố định cửa sổ để so sánh có thể kiểm chứng, dùng biểu thức như `rate(metric[5m])` với cửa sổ đã được xác nhận phù hợp.

### 3.6. Không tự điền 0 khi thiếu series

Ví dụ biểu thức:

```promql
sum(
  rate(http_server_requests_total{
    service="checkout",
    status=~"5.."
  }[5m])
)
```

Nếu metric với `status=5xx` **không tồn tại**, kết quả có thể là vector rỗng chứ không phải một con số 0, tùy data set và cách exporter tạo series. Thêm `or vector(0)` trong một số phép tính có thể tạo đường 0 nhưng dễ che việc collector/exporter hoặc một tập labels đã biến mất. Ngoài ra, cách lấp số 0 bằng vector không nhãn có thể làm thay đổi việc matching theo service.

Chỉ lấp 0 khi có quy tắc nghiệp vụ và **bằng chứng độc lập rằng nguồn đo còn hoạt động**; ví dụ tổng request vẫn hiện diện, định nghĩa metric bảo đảm series lỗi không xuất hiện có nghĩa là không có lỗi. Với SLI hoặc cảnh báo, nên ghi rõ chính sách thiếu dữ liệu thay vì thay rỗng thành số 0 theo mặc định.

## 4. Dữ liệu thưa ở Loki: không có log có phải lỗi không?

Logs thường là **event-based**: chỉ có dòng khi ứng dụng phát sinh sự kiện. Một dịch vụ khỏe mạnh có thể không ghi log lỗi trong hàng giờ. Vẽ một đường từ các dòng log lỗi thưa không giống vẽ metric được scrape đều đặn.

### 4.1. Hai kiểu LogQL phục vụ hai câu hỏi

**Truy vấn các dòng log thực tế:**

```logql
{service_name="checkout"} |= "timeout"
```

Query trả các bản ghi log phù hợp trong khoảng thời gian chọn, nếu có. Khoảng giữa các dòng là **khoảng không có dòng khớp query**, chưa chắc là pipeline logs bị hỏng.

**Truy vấn số log timeout trong các cửa sổ 5 phút:**

```logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout"} |= "timeout" [5m]
  )
)
```

Đây là metric query LogQL. Giá trị thể hiện **số dòng log khớp trong từng cửa sổ 5 phút**, không phải số request/giây và không phải toàn bộ lỗi ứng dụng nếu không phải lỗi nào cũng được ghi log.

Một số phiên bản/configuration có thể biểu diễn cửa sổ không có stream phù hợp bằng **không có series**, thay vì điểm 0 liên tục. Phải kiểm tra kết quả thực trong Explore và không giả định hình dạng của response.

### 4.2. Phân biệt “không có lỗi” với “không có log”

Nếu LogQL lọc `"error"` không trả dòng nào, có ít nhất bốn khả năng:

1. Thực sự không có log chứa chuỗi đó trong khoảng hỏi.
2. Ứng dụng dùng định dạng khác, chẳng hạn `"ERROR"` hoặc trường JSON `level="error"`.
3. Agent/collector không đọc hoặc không chuyển được logs.
4. Sai nhãn `service_name`, tenant, time range hoặc retention.

Muốn đánh giá **sức khỏe pipeline log**, cần thêm bằng chứng: lưu lượng log nói chung, log heartbeat nếu có, hoặc metric sức khỏe của collector/agent từ nguồn metrics. Không dùng “không có log lỗi” làm bằng chứng duy nhất cho việc ingest hoạt động.

### 4.3. Thời gian sự kiện và thời gian ingest có thể khác nhau

Loki có thể nhận log đến muộn do buffer, queue, retry hoặc hệ thống gửi chậm. Tùy pipeline, timestamp gắn vào log có thể được lấy từ **thời gian ứng dụng ghi sự kiện** hoặc từ thời gian collector quan sát. Vì vậy:

- Có thể có log vừa ingest nhưng timestamp nằm **ngoài cửa sổ Last 15 minutes**.
- Timestamp parse sai timezone hoặc định dạng có thể khiến người dùng “không thấy” log.
- Một khoảng trống ngắn có thể được lấp bởi log đến muộn; cần kiểm chứng khi sự cố đang diễn ra.
- Đừng tự thay timestamp hoặc cộng giờ thủ công để biến dữ liệu xuất hiện ở vị trí mong muốn.

Khi điều tra, mở rộng time range và xem timestamp gốc/nhãn thực trong Explore.

## 5. Dữ liệu thưa ở Tempo: tracing và sampling

Traces thường được **lấy mẫu (sampling)** theo tỷ lệ hoặc chính sách. Nếu chỉ một phần request được lưu trace, các thời điểm không có trace hiển thị **không chứng minh** hệ thống không có traffic.

Có thể tìm trace theo service trong Tempo, nếu backend hỗ trợ TraceQL và có attributes phù hợp:

```traceql
{ resource.service.name = "checkout" }
```

Kết quả thưa hoặc trống có thể do:

- Chưa instrument các request cần quan sát.
- Sampling loại bỏ request trong cửa sổ đang xem.
- Collector/receiver thất bại, queue đang trì hoãn hoặc tenant sai.
- Trace đã hết retention.
- Thuộc tính `resource.service.name` không có hoặc khác giá trị.
- Truy vấn lọc quá hẹp hoặc quyền truy cập bị giới hạn.

### 5.1. So sánh traces giữa hai khoảng cần thận trọng

Không thể mặc định rằng “tuần này có 40 traces, tuần trước có 100 traces” đồng nghĩa traffic giảm 60%. Tỷ lệ sampling, logic instrumentation, retention và giới hạn tìm kiếm có thể đã thay đổi. Nếu muốn so sánh **số request hoặc p95 latency của toàn hệ thống**, nên dùng metrics có định nghĩa thống nhất từ Prometheus hoặc span metrics được sinh ra có phương pháp rõ ràng.

Trace view phù hợp để kiểm tra **một request cụ thể**; dashboard metrics và logs giúp xác định quy mô sự cố, rồi liên kết sang trace ID nếu dữ liệu đã được nối bằng derived fields/data links/exemplars.

## 6. Những cấu hình Grafana có thể tạo hoặc che khoảng trống

Ngay cả khi backend có dữ liệu, panel có thể hiển thị khác nhau vì lựa chọn query và rendering.

| Cấu hình/thao tác | Tác động có thể thấy | Rủi ro |
|---|---|---|
| **Time range picker** | Chỉ hỏi trong khoảng người dùng chọn | Xem nhầm khoảng không có sự cố |
| **Query step / interval** | Khoảng cách giữa các lần đánh giá biểu thức | Không thấy biến động ngắn khi step quá thô |
| **Min interval / min step** | Đặt giới hạn cho độ phân giải query theo data source/panel | Không thể tăng chi tiết bằng cách zoom nếu bị giới hạn |
| **Max data points** | Gợi ý giới hạn độ dày kết quả biểu đồ | Thay đổi step/độ thưa của điểm |
| **Refresh** | Gửi query mới theo nhịp | Refresh không tạo lại mẫu backend đã mất |
| **Connect null values / Span nulls** | Nối hoặc không nối đường qua điểm thiếu | Có thể che việc thiếu quan sát |
| **Show points** | Hiện từng điểm đo/evaluation | Giúp nhìn thấy dữ liệu thưa |
| **Transformations** | Join, Reduce, fill, filter, convert type | Có thể sinh null, mất hàng hoặc thay rỗng bằng 0 |
| **Timezone / time shift** | Đổi cách diễn giải thời điểm hoặc khoảng dữ liệu được hỏi | So sánh sai mốc giờ/ngày |
| **Variables** | Thay điều kiện lọc service, cluster, environment | Chọn nhầm label dẫn tới panel trống |

**Cách kiểm tra hữu ích:** trong panel Time series, tạm bật **Show points** và cấu hình không nối các giá trị null để nhìn rõ đoạn thiếu. Tên cài đặt có thể khác giữa các phiên bản Grafana. Đây chỉ là **cách hiển thị rõ thiếu dữ liệu hơn**; không sửa dữ liệu gốc ở Prometheus.

### 6.1. Khoảng trống do transformations

Hai query trả frames:

| Time của query A | Requests/s |
|---|---:|
| 10:00:00 | 40 |
| 10:00:15 | 45 |

| Time của query B | Errors/s |
|---|---:|
| 10:00:05 | 2 |
| 10:00:20 | 3 |

Nếu **Join by field** theo Time cần timestamps khớp tuyệt đối, hai frames có thể không ghép được, tạo bảng trống hoặc các cột null tùy kiểu join. Điều đó **không có nghĩa** metrics ở backend bị mất.

Cách khắc phục cần dựa trên ngữ nghĩa: đưa hai phép tính về cùng cơ chế đánh giá/step, tính tỷ lệ trực tiếp tại backend, hoặc resample có quy tắc rõ. Không lấy giá trị gần nhất một cách tùy tiện nếu điều đó làm sai kết quả sự cố.

### 6.2. Giá trị rỗng có thể có nguồn gốc khác nhau

Trong Inspect → Data:

- **Không có frame:** query/backend có thể trả kết quả rỗng.
- **Có frame nhưng không có hàng:** có field definitions nhưng không có dữ liệu trong khoảng hỏi.
- **Có các hàng `null`:** transformation hoặc nguồn dữ liệu tạo chỗ trống.
- **Có giá trị 0:** có kết quả số 0 thực hoặc đã bị một phép fill/replacement biến đổi.
- **Có số hữu hạn nhưng đường không hiện:** cần kiểm tra field type, field options, overrides và visualization.

Phải xác định **khoảng trống được sinh ở bước nào** trước khi đổi query hoặc dùng chức năng lấp dữ liệu.

## 7. So sánh hai khoảng thời gian: cần bảo đảm “cùng điều kiện”

Một câu như “request rate tuần này tốt hơn tuần trước” chỉ có ý nghĩa nếu biết **so sánh chỉ số nào và hai khoảng được chọn thế nào**.

Trước khi vẽ hai đường so sánh, xác nhận:

1. **Cùng định nghĩa metric:** counter, error ratio hay p95; cùng cách tính mẫu số và cùng đơn vị.
2. **Cùng tập đối tượng:** service, instance, cluster, environment, tenant và nhãn không bị thay đổi.
3. **Khoảng so sánh tương đương:** cùng độ dài hoặc cùng logic lịch (ví dụ cùng thứ trong tuần).
4. **Cùng hoặc tương thích cửa sổ tính:** cùng `rate[5m]`/aggregation; không so một số instant với trung bình 24 giờ mà gọi tương đương.
5. **Dữ liệu đầy đủ:** cả hai khoảng còn trong retention, không có ingest outage lớn hoặc thay đổi sampling/instrumentation.
6. **Múi giờ và lịch:** UTC, giờ địa phương, giờ mùa hè (nếu liên quan), ngày làm việc/cuối tuần.
7. **Độ phân giải:** đủ chi tiết để nhìn biến động có ý nghĩa, nhưng không tạo kỳ vọng có mẫu ở nơi không được thu thập.

### 7.1. Khoảng thời gian tương đối và tuyệt đối

- **Tương đối:** `Last 1 hour`, `Last 24 hours`, `Last 7 days`. Khoảng hỏi di chuyển theo thời điểm hiện tại mỗi lần refresh.
- **Tuyệt đối:** từ `2026-12-01 10:00` đến `2026-12-01 11:00` theo timezone đã chọn. Phù hợp khi điều tra một incident cụ thể hoặc cần tái hiện kết quả.
- **Khoảng lịch:** “ngày hôm qua”, “tuần trước”, “đầu ngày đến cuối ngày” có thể phụ thuộc timezone và quy tắc làm tròn của time picker.

Một giờ **10:00–11:00 hôm nay** so với **10:00–11:00 cùng thứ tuần trước** khác với một giờ bất kỳ 24 giờ trước. Cần nêu rõ muốn so sánh theo **độ dài thời gian** hay theo **chu kỳ hành vi của người dùng**.

### 7.2. Dùng PromQL `offset` để so sánh cùng trục X

Giả sử panel so request/giây hiện tại với cùng giờ **7 ngày trước**. Có thể dùng hai queries trong cùng Time series.

**Query A — hiện tại:**

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      service="checkout",
      environment="production"
    }[5m]
  )
)
```

**Query B — cùng mốc đánh giá của 7 ngày trước:**

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      service="checkout",
      environment="production"
    }[5m] offset 1w
  )
)
```

Trong PromQL, `offset 1w` yêu cầu biểu thức range selector đọc các mẫu **lùi một tuần** so với mỗi thời điểm đánh giá. Giá trị lịch sử được trả ở vị trí đánh giá hiện tại để có thể đặt cạnh đường hiện tại trên cùng trục X. Cần đặt legend rõ ràng, ví dụ **“Hiện tại”** và **“Cùng giờ 7 ngày trước”**.

**Giới hạn cần kiểm tra:**

- Backend phải còn dữ liệu ít nhất một tuần trước và trong toàn bộ cửa sổ query.
- Hai query phải dùng cùng các bộ lọc, cách tính và nhãn; tránh so staging với production do variable khác.
- Dùng cùng cửa sổ `[5m]` giúp phép tính dễ đối chiếu. Nếu dùng macro interval thì phải biết macro được mở rộng giống nhau cho cả hai query.
- `offset 1w` là dịch **7 × 24 giờ** theo thời gian, không tự xử lý ý nghĩa “cùng giờ địa phương” nếu hệ thống có thay đổi DST.
- Giá trị nhìn thấy ở mốc “bây giờ” của đường B thực chất đến từ **một tuần trước**; đừng đặt tên đường B là “live”.

Tương tự có thể dùng `offset 1d` khi thực sự muốn so một ngày trước, hoặc thời gian cố định khác được PromQL/backend hỗ trợ.

### 7.3. So sánh bằng panel time shift hoặc khoảng tuyệt đối

Một số phiên bản Grafana hỗ trợ **time shift/relative time override** ở panel hoặc loại query/data source thích hợp. Có thể sử dụng để dựng so sánh, nhưng cần xác minh:

- Time shift đang áp cho **toàn panel**, một query hay một cơ chế hiển thị khác?
- Khi dashboard chọn time range **tuyệt đối**, override còn hiệu lực không? Một số override chỉ áp dụng với khoảng tương đối.
- URL link/Explore có mang đúng khoảng gốc, khoảng đã dịch và timezone không?
- Backend có lưu đủ dữ liệu không?

Nếu công cụ không hỗ trợ cách chồng hai khoảng đúng ý, dùng hai panel với **khoảng tuyệt đối tương ứng**, trình bày nhãn rõ ràng và đọc bằng số liệu/bảng so sánh. Không dùng hai đường chồng lên nhau mà thiếu chú thích về cách căn thời gian.

## 8. So sánh tỷ lệ, tổng số và độ trễ: ba cách đọc khác nhau

Không phải đại lượng nào cũng so sánh được theo cùng một công thức.

### 8.1. Throughput: request/giây so với tổng request

```promql
sum(
  rate(http_server_requests_total{
    service="checkout"
  }[5m])
)
```

Query này cho **tốc độ trung bình theo giây** trên cửa sổ 5 phút. Đường biểu diễn thích hợp khi muốn xem lưu lượng tăng hay giảm theo thời gian.

Nếu muốn **số request tăng trong cả khoảng 1 giờ** có dữ liệu counter phù hợp, có thể cân nhắc:

```promql
sum(
  increase(http_server_requests_total{
    service="checkout"
  }[1h])
)
```

`increase()` ước lượng mức tăng trong cửa sổ và có cơ chế xử lý counter resets; nó không đơn giản là trừ hai giá trị nếu counter reset. Không so **một giá trị tổng 1 giờ** với **một giá trị RPS tại thời điểm** rồi kết luận hơn/kém về quy mô.

Khi so tổng hai khoảng khác độ dài, cần chuẩn hóa theo thời gian hoặc báo rõ mỗi tổng đo trên bao nhiêu giờ.

### 8.2. Error ratio: chú ý mẫu số và khoảng thiếu

Ví dụ tỷ lệ lỗi HTTP 5xx tính theo phần trăm:

```promql
100 *
sum(
  rate(http_server_requests_total{
    service="checkout",
    status=~"5.."
  }[5m])
)
/
sum(
  rate(http_server_requests_total{
    service="checkout"
  }[5m])
)
```

Để so tuần trước, có thể thêm `offset 1w` **đồng nhất ở cả tử và mẫu**. Không được lấy lỗi tuần trước chia cho traffic hiện tại.

Phải xác định trước:

- Mẫu số có dữ liệu và có khác 0 không?
- Có loại HTTP 4xx nào được tính vào lỗi theo định nghĩa SLI không?
- Nhãn của numerator/denominator có tương thích không?
- Khi series 5xx không hiện diện, hệ thống có chính sách thể hiện *0% lỗi* hay *No data* dựa trên bằng chứng nào?

Nếu thiếu mẫu số hoặc backend không quan sát được traffic, một đường “0%” có thể là kết luận sai. Giữ trạng thái **No data** cho đến khi có quy tắc xử lý dữ liệu thiếu đã được thống nhất.

### 8.3. P95 latency: so cùng histogram và cùng cửa sổ

Với **histogram cổ điển** có buckets phù hợp, ví dụ:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout"
      }[5m]
    )
  )
)
```

Kết quả được tính bằng **giây** theo tên metric. Nếu so với tuần trước, áp dụng `offset 1w` bên trong selector bucket, giữ cùng aggregation và cửa sổ. Với native histogram hoặc kiểu instrument khác cần query tương ứng.

**Không lấy trung bình số học của các giá trị p95 theo từng phút** rồi gọi đó là “p95 của cả giờ”: phân vị của toàn bộ các request không bằng trung bình các phân vị con. Cách tổng hợp p95 phải dựa trên dữ liệu phân bố/histogram và mục tiêu thống kê đã được thống nhất.

## 9. Nhận diện sai lệch do “lấy mẫu biểu đồ” khi so sánh

Giả sử trong 1 giờ có một đợt tăng lỗi kéo dài **40 giây**:

- Panel A vẽ trong khoảng **1 giờ**, step 15 giây, dùng rate window 2 phút.
- Panel B vẽ trong khoảng **7 ngày**, step 5 phút, dùng rate window 10 phút.

Dù cùng backend và cùng lỗi thực tế, đồ thị A có thể thấy một đỉnh rõ còn đồ thị B có thể chỉ thấy một gợn nhỏ. Đây là hệ quả của **cửa sổ tính và độ phân giải query**, không thể tự suy ra lỗi đã nhẹ hơn.

### 9.1. Ba biến cần giữ cố định khi đối chiếu

1. **Time range/coverage:** hai khoảng được đối chiếu có dữ liệu đầy đủ không?
2. **Evaluation step:** biểu thức được đánh giá tại các mốc nào?
3. **Aggregation window:** `rate()`, `increase()`, `count_over_time()` dùng bao nhiêu phút mẫu?

Thêm một biến ít thấy: **series set**. Nếu service mới được triển khai sau thời điểm so sánh, hai tập service/instances không giống nhau; một đường tổng có thể tăng chỉ vì có thêm pod, không phải mỗi pod xử lý nhiều request hơn.

### 9.2. Có nên cố giảm step đến 1 giây?

Không tự động. Nếu Prometheus chỉ scrape mỗi 30 giây, đặt step 1 giây thường tạo nhiều **lần đánh giá truy vấn** nhưng không tạo thêm mẫu vật lý. Điều này có thể tăng chi phí query mà không bổ sung thông tin quan sát có ý nghĩa.

Hãy chọn độ phân giải dựa trên:

- Khoảng thời gian và chiều rộng panel.
- Tần suất dữ liệu nguồn.
- Thời lượng sự cố ngắn nhất cần phát hiện.
- Cửa sổ tính của metric.
- Giới hạn và chi phí backend.

Nếu cần phát hiện sự cố vài giây trong khi metrics chỉ scrape mỗi phút, có thể cần cải thiện instrumentation/sampling hoặc dùng logs/traces đã tồn tại để bổ sung bằng chứng. Grafana không thể tái tạo chi tiết chưa từng được thu thập.

## 10. Quy trình điều tra một khoảng trống thực tế

**Tình huống:** từ 10:05 đến 10:10, panel “checkout requests/s” không có đường. Một on-call nghĩ dịch vụ không có traffic và kết luận lỗi khách hàng đã hết.

Không nên kết luận như vậy trước khi kiểm tra nguồn.

### Bước 1 — Cố định bối cảnh thời gian

Chuyển sang khoảng **tuyệt đối** bao trùm sự cố, ví dụ 10:00–10:15, ghi rõ ngày và timezone. Ghi lại environment, cluster, service, instance và UID data source; tạm ngừng đổi biến khi đối chiếu.

### Bước 2 — Mở Explore và truy vấn tối giản

Kiểm tra:

```promql
up{job="checkout"}
```

và counter thô nếu có:

```promql
http_server_requests_total{service="checkout"}
```

Nếu `up=0`, Prometheus đang báo scrape lỗi. Nếu `up` không có series, xem target discovery/metric availability. Nếu counter có chuỗi nhưng panel rate trống, kiểm tra rate window và hình dạng của series.

### Bước 3 — Kiểm tra mật độ mẫu

```promql
count_over_time(
  up{job="checkout"}[10m]
)
```

So với scrape interval thực tế. Để kiểm tra **mất toàn bộ series** theo job:

```promql
absent_over_time(
  up{job="checkout"}[10m]
)
```

Không dựa vào absent theo job để kết luận một pod cụ thể còn tồn tại; nếu cần, truy vấn theo nhãn instance kỳ vọng.

### Bước 4 — Inspect Query và Inspect Data

Ở panel bị trống, đối chiếu query sau khi nội suy biến với Explore. Xem:

- Time range, query mode Instant/Range, step và cửa sổ `rate()`.
- Có bao nhiêu frames, series và samples?
- Có null sau Join by field hoặc các transformations không?
- Panel đang nối null hoặc lấp null bằng giá trị khác không?
- Có field type time/number phù hợp không?

Nếu Explore có dữ liệu nhưng Inspect Data mất hàng **sau transformation**, cần sửa transformation thay vì pipeline scrape.

### Bước 5 — Kiểm tra Loki và Tempo như bằng chứng bổ sung

Trong Loki:

```logql
{service_name="checkout"} |= "timeout"
```

Đồng thời xem log chung của service theo time range, nếu có. Nếu không thấy log, kiểm tra agent/labels/tenant, không suy diễn là không có request. Nếu log chứa trace ID và Tempo còn lưu trace, mở trace để kiểm tra khoảng thời gian và downstream service.

### Bước 6 — Kết luận theo bằng chứng

| Bằng chứng quan sát | Kết luận phù hợp | Việc tiếp theo |
|---|---|---|
| `up=0` kéo dài và counter không được scrape | Có sự cố scrape/endpoint; thiếu khả năng quan sát metric | Kiểm tra target, network, exporter, Prometheus |
| `up` và counter có mẫu đều, query rate thiếu điểm | Có thể cửa sổ rate/step/query context không phù hợp | Đối chiếu samples, điều chỉnh window/step |
| Explore đúng, Inspect Data thiếu sau join | Lỗi hình dạng/khóa transformation | Chỉnh join/resampling hoặc query |
| Logs cũng gián đoạn, collector báo lỗi | Pipeline log có thể gặp sự cố đồng thời | Kiểm tra collector/queue/ingestion |
| Traces thưa, sampling đang bật | Không đủ để khẳng định request không tồn tại | Dùng metrics/logs làm cơ sở định lượng |
| Counter và logs bình thường, chỉ panel lỗi | Lỗi cấu hình dashboard có thể là nguyên nhân | Sửa panel, ghi bằng chứng trước/sau |

Kết luận incident nên nêu **bằng chứng có và chưa có**, cùng mức tin cậy. “Không thấy dữ liệu” là một phát hiện cần điều tra, không phải bằng chứng để đóng sự cố.

## 11. So sánh sự cố với khoảng bình thường một cách có kiểm chứng

Giả sử sự cố 10:00–11:00 hôm nay và muốn đối chiếu cùng giờ một tuần trước.

### 11.1. Lập bảng trước khi vẽ

| Thuộc tính | Khoảng A — sự cố | Khoảng B — đối chứng |
|---|---|---|
| Thời gian | 10:00–11:00 ngày sự cố | Cùng giờ, lùi 7 ngày |
| Timezone | Đã xác nhận | Giữ giống khoảng A |
| Environment | production | production |
| Service | checkout | checkout |
| Query | RPS, error ratio, p95 đã định nghĩa | Cùng biểu thức với offset hợp lệ |
| Rate window | 5 phút | 5 phút |
| Query step | Cố gắng thống nhất | Cố gắng thống nhất |
| Coverage | Kiểm tra có mẫu từng instance | Kiểm tra có mẫu từng instance |
| Tập nhãn | Xác nhận phiên bản triển khai/instance | Xác nhận thay đổi triển khai/instance |

Nếu một bên có gián đoạn ingest, nên ghi rõ so sánh bị hạn chế; không ước lượng mức cải thiện chính xác chỉ từ các điểm còn lại.

### 11.2. Đọc kết quả không bỏ qua tính đầy đủ

Giả sử đường A cho error ratio cao hơn B trong một khoảng; người đọc cần trả lời:

1. Có thật cả hai khoảng đều có traffic không?
2. Có đủ metrics của service/instance ở cả hai khoảng không?
3. Tỷ lệ lỗi có đang tính theo cùng định nghĩa?
4. Có sự thay đổi traffic, triển khai, routing, sampling hoặc nhãn so với một tuần trước?
5. Các spike có bị làm mờ bởi rate window/step khác nhau không?
6. Logs/traces có củng cố kết luận về nguyên nhân hay chỉ phản ánh một số request đã được quan sát?

Một **con số chênh lệch phần trăm** được tính từ số liệu thiếu có thể gây sai quyết định hơn cả việc tạm ghi “chưa đủ dữ liệu”.

## 12. Checklist vận hành khi gặp gap hoặc so sánh thời gian

- [ ] Ghi **ngày, giờ, timezone và time range tuyệt đối** của khoảng đang điều tra.
- [ ] Xác nhận **data source, tenant, role, environment, cluster và các biến dashboard**.
- [ ] Phân biệt **No data, null, số 0 và query error**; không lấp 0 mặc định.
- [ ] Kiểm tra **scrape/collection cadence**, tình trạng targets và retention của backend.
- [ ] Với Prometheus, thử **`up`, `count_over_time()`, `absent_over_time()`** theo nhãn kỳ vọng.
- [ ] Kiểm tra cửa sổ `rate()` có đủ mẫu và step có phù hợp khoảng muốn quan sát.
- [ ] Mở **Explore** trước; sau đó dùng **Query inspector** và **Inspect → Data** để đối chiếu.
- [ ] Xem liệu **transformations, connect null values, field overrides** có che gap hoặc tạo null không.
- [ ] Với Loki, phân biệt **ít sự kiện** với **pipeline không ingest**; kiểm tra nhãn và timestamp.
- [ ] Với Tempo, ghi nhận **sampling, trace ID, retention và khả năng tìm kiếm**.
- [ ] Khi so sánh hai khoảng, giữ **định nghĩa chỉ số, aggregation, time window, step và nhãn** tương đương.
- [ ] Ghi rõ liệu `offset` là **dịch thời gian cố định** hay mục tiêu so sánh theo lịch địa phương.
- [ ] Đối chiếu dữ liệu bình thường và trường hợp mất mẫu bằng bằng chứng; nêu giới hạn của kết luận.
- [ ] Lưu query/panel và quy tắc hiển thị vào cấu hình dashboard được kiểm soát theo quyền/provisioning của tổ chức.

## 13. Bài thực hành: tạo báo cáo ngắn về khoảng trống và so sánh

### Điều kiện

Có Grafana, Prometheus data source và quyền xem Explore. Nếu lab đã có Loki/Tempo, thực hiện phần mở rộng. Các metric/labels như `job="checkout"` chỉ là ví dụ; thay bằng nhãn thật được instrument. Không tạo số liệu giả nếu backend chưa có dữ liệu.

### Phần A — Nhận diện có mặt và vắng mặt của series

1. Mở Explore với Prometheus, chọn khoảng thời gian **Last 1 hour**, chuyển sang Range query.
2. Chạy `up`, chọn một `job` hoặc `instance` thật có dữ liệu và ghi scrape interval của target.
3. Chạy `count_over_time(up{job="checkout"}[10m])` sau khi thay nhãn phù hợp; đối chiếu số mẫu với lịch scrape.
4. Chạy `absent_over_time(up{job="checkout"}[10m])` và giải thích vì sao kết quả rỗng hoặc bằng 1. Thử với một job **biết chắc không tồn tại** trong lab để quan sát trường hợp vắng series.
5. Chọn khoảng tuyệt đối từng có sự cố scrape, nếu có; xác nhận sự khác nhau giữa `up=0` và **không có series**.

### Phần B — Đo ảnh hưởng của step và cửa sổ tính

1. Chọn một counter có dữ liệu và chạy `rate(counter[5m])` (thay bằng tên metric thực).
2. Vẽ cùng query trên Time series với khoảng **15 phút** và **24 giờ**.
3. Trong Query inspector, ghi step/interval thực tế của từng lần thử và số điểm trả về nếu có.
4. So sánh với một rate window khác phù hợp với scrape interval; giải thích tại sao độ mịn/đỉnh có thể thay đổi.
5. Bật Show points và ngắt kết nối null để kiểm tra có khoảng thiếu thật không. Không biến dữ liệu thiếu thành số 0.

### Phần C — So sánh tuần hiện tại và tuần trước

1. Dùng cùng metric và aggregation theo service, chọn khoảng tương đối **Last 1 hour** để thử.
2. Tạo query A với `rate(metric[5m])` và query B với `rate(metric[5m] offset 1w)`, giữ nguyên filters và labels.
3. Đặt legend **Hiện tại** và **7 ngày trước**; ghi chính xác nghĩa thời gian của đường B.
4. Kiểm tra dữ liệu lịch sử còn trong retention và số samples có đủ. Nếu không có dữ liệu, ghi “không so sánh được” cùng nguyên nhân.
5. So sánh RPS hoặc error ratio với các điều kiện tương đương; không so p95 bằng trung bình các p95 con.

### Phần D — Mở rộng với Loki và Tempo

1. Trong Loki, thử một log query theo nhãn thật và một metric query `count_over_time()`.
2. Chọn khoảng có và không có sự kiện; mô tả lúc nào sự thưa là bình thường và lúc nào cần kiểm tra collector.
3. Nếu Tempo có dữ liệu, mở một trace ID hợp lệ; quan sát khoảng cách giữa các traces và đọc cấu hình sampling nếu có quyền.
4. Dùng Explore/data links để đặt logs và traces cạnh khoảng metrics đang nghi ngờ. Không kết luận số request từ số traces được tìm thấy.

### Phiếu nghiệm thu

| Mã | Điều kiện đạt |
|---|---|
| **AC-01** | Phân biệt đúng `up=0`, series vắng mặt, null, giá trị 0 và query error |
| **AC-02** | Giải thích bằng ví dụ khác nhau giữa scrape interval, query step, rate window và refresh |
| **AC-03** | Dùng Explore/Inspect xác định được ít nhất một nguyên nhân của khoảng trống hoặc nêu rõ không có gap trong lab |
| **AC-04** | Nêu được giới hạn của `count_over_time()` và `absent_over_time()` theo job/instance |
| **AC-05** | Thiết lập được hai query hiện tại và `offset 1w`, giữ cùng đơn vị, nhãn và cửa sổ tính |
| **AC-06** | Kiểm tra retention, độ đầy đủ và sự thay đổi sampling khi so sánh |
| **AC-07** | Không tự thay data thiếu bằng 0; giải thích được các trường hợp “không đủ bằng chứng” |
| **AC-08** | Nếu có Loki/Tempo, mô tả được sự khác nhau giữa logs/traces thưa và metrics thiếu mẫu |

## 14. Câu hỏi tự kiểm tra

1. Vì sao một panel không có đường biểu diễn không có nghĩa dịch vụ có traffic bằng 0?
2. Khác nhau giữa scrape interval 15 giây, query step 1 phút và refresh interval 30 giây là gì?
3. `up=0` khác gì với việc không tìm thấy series `up`?
4. Vì sao `count_over_time(up[10m])` có thể vẫn lớn dù các lần scrape thất bại?
5. `absent_over_time(up{job="checkout"}[10m])` có phát hiện chắc chắn một instance biến mất khi job còn các instance khác không?
6. Điều gì xảy ra khi cửa sổ `rate()` ngắn hơn nhịp có mẫu thực tế?
7. Vì sao nối đường qua các giá trị null không giúp khôi phục dữ liệu đã mất?
8. Tại sao không có log `"timeout"` trong Loki không chứng minh pipeline logs còn khỏe?
9. Tại sao số traces tìm thấy ở Tempo không phải thước đo chắc chắn cho số requests?
10. `offset 1w` có ý nghĩa gì trên cùng trục thời gian của panel và khi nào cần chú ý DST?
11. Vì sao không nên lấy trung bình các giá trị p95 theo phút để gọi là p95 của cả giờ?
12. Nếu metrics tuần trước thiếu 20 phút, bạn cần ghi điều gì trước khi tuyên bố error ratio đã cải thiện?

## Ghi nhớ

**Khoảng trống, dữ liệu thưa và giá trị 0 là ba trạng thái khác nhau.** Trong Grafana, cần truy tìm nguyên nhân theo tuyến **thu thập → backend → query/time range/step → data frames/transformations → visualization**. Prometheus có thể cho biết scrape lỗi hay thiếu series; Loki chứa sự kiện log không liên tục; Tempo có traces phụ thuộc instrumentation, sampling và retention.

Khi so sánh giữa các khoảng, hãy thống nhất **định nghĩa chỉ số, tập nhãn, cửa sổ tính, độ phân giải, múi giờ và mức độ đầy đủ của dữ liệu**. Một biểu đồ trông mượt không thay thế được bằng chứng rằng hệ thống đã được quan sát liên tục; một phép so sánh chỉ đáng tin khi hai phía thực sự có dữ liệu tương đương để đối chiếu.
