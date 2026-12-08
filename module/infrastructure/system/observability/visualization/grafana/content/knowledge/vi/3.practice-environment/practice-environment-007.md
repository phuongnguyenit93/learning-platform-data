# Phân biệt dữ liệu mẫu với dữ liệu từ hệ thống đang hoạt động

Khi học Grafana, người học thường bắt đầu với các dashboard có sẵn, bộ dữ liệu giả lập hoặc ví dụ được phát lại để tập thao tác nhanh. Những biểu đồ này có thể rất giống dữ liệu vận hành thực tế: có đường biểu diễn CPU, tỷ lệ lỗi, độ trễ, log cảnh báo, thậm chí trace mô phỏng một request bị lỗi. Tuy nhiên, **một biểu đồ trông hợp lý không chứng minh rằng nó đang phản ánh hệ thống thực sự hoạt động**.

Bài học thuộc chương **Môi trường thực hành** trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Module tập trung vào thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết giữa các tín hiệu, phân quyền và provisioning trong phân tích sự cố. Vì vậy, trước khi diễn giải biểu đồ, cần trả lời câu hỏi nền tảng: **Dữ liệu này đến từ đâu, đại diện cho môi trường nào và mới tới mức nào?**

Sau bài học, bạn có thể:

- Nhận biết dữ liệu mẫu, dữ liệu giả lập, dữ liệu phát lại, dữ liệu thử nghiệm đang phát sinh và dữ liệu từ hệ thống vận hành.
- Xác minh nguồn gốc một panel Grafana thông qua data source, truy vấn, nhãn, timestamps và đường thu thập.
- Hiểu vì sao dữ liệu cập nhật liên tục vẫn có thể là dữ liệu giả lập, còn dữ liệu thật có thể đến trễ hoặc ngừng cập nhật.
- Tách biệt dashboard dùng để **học thao tác** với dashboard đủ căn cứ để **đánh giá sức khỏe dịch vụ**.
- Thiết kế bài thực hành an toàn, dễ tái lập và có tiêu chí kiểm tra nguồn dữ liệu rõ ràng.

## 1. Hai biểu đồ giống nhau có thể mang ý nghĩa hoàn toàn khác

Giả sử hai panel đều hiển thị đường latency p95 của dịch vụ `checkout` tăng từ 200 ms lên 2 s trong 15 phút:

- **Panel A** dùng Grafana **TestData DB** tạo đường dữ liệu có hình dạng giống sự cố, nhằm luyện cách đặt ngưỡng và đọc time series.
- **Panel B** truy vấn Prometheus đang thu thập metric từ một dịch vụ `checkout` trong môi trường production.

Đường biểu diễn có thể tương tự nhau, nhưng ý nghĩa khác biệt. Panel A chứng minh bạn đã dựng và đọc được cách trực quan hóa. Panel B có thể góp phần xác định sự cố thật **nếu** nguồn truy vấn, nhãn môi trường, thời gian và pipeline thu thập đều đáng tin cậy. Cũng có thể panel B đang đọc một chuỗi metric cũ, môi trường staging hoặc một exporter thử nghiệm bị đặt nhãn sai.

Không nên đánh đồng **“Grafana đang vẽ được biểu đồ”** với **“hệ thống đang khỏe hoặc đang gặp sự cố”**.

### Các khái niệm cần phân biệt

| Loại dữ liệu | Nguồn phát sinh | Tính thời gian | Dùng tốt cho | Không nên suy ra |
| --- | --- | --- | --- | --- |
| **Mẫu tĩnh** | CSV, JSON, snapshot, file fixture, bảng ví dụ | Giá trị và thời điểm thường được cố định | Học panel, transformations, phân tích ví dụ | Tình trạng hiện tại của dịch vụ |
| **Giả lập/synthetic** | Bộ sinh dữ liệu, TestData DB, script tạo metric/log/trace | Có thể tạo điểm mới liên tục | Luyện dashboard, cảnh báo thử, bố cục, drilldown | Tác động đến người dùng thật |
| **Phát lại/replay** | Dữ liệu lịch sử được đưa lại vào pipeline | Timestamp có thể là gốc hoặc được dịch sang hiện tại | Tái hiện sự cố, kiểm tra truy vấn | Sự cố hiện đang xảy ra |
| **Dữ liệu từ môi trường test/staging đang chạy** | Ứng dụng, exporter và collector của môi trường kiểm thử | Có thể cập nhật sát thời gian thực | Kiểm tra instrumentation và luồng telemetry | Tình trạng production |
| **Dữ liệu từ hệ thống production** | Ứng dụng, exporter và collector production | Thường gần thời gian thực nhưng có độ trễ | Điều tra sức khỏe dịch vụ nếu nguồn hợp lệ | Độ bao phủ đầy đủ hoặc nguyên nhân gốc chỉ từ một panel |

Từ **“dữ liệu thật”** không nhất thiết đồng nghĩa **“production”**: log từ một dịch vụ staging đang chạy là log thật của *staging*. Ngược lại, dữ liệu synthetic được ghi vào Prometheus hoặc Loki production vẫn là dữ liệu giả lập về mặt nội dung.

**Grafana Live** là tên một khả năng cập nhật/streaming trong Grafana. Nó không tự chứng nhận dữ liệu có nguồn gốc từ workload production; một luồng synthetic cũng có thể được phát liên tục. Cần phân biệt *cơ chế truyền/cập nhật* với *nguồn gốc phép đo*.

## 2. Xác minh theo năm chiều, không dựa vào tên dashboard

Một panel thường chỉ hiển thị giá trị. Để tin vào ý nghĩa vận hành, cần xác minh ít nhất năm chiều sau:

| Chiều xác minh | Câu hỏi thực tế | Ví dụ bằng chứng |
| --- | --- | --- |
| **Nguồn gốc** | Ai/điều gì tạo ra bản ghi? | Dịch vụ chạy thật, TestData DB, script replay, exporter, collector |
| **Môi trường** | Dữ liệu thuộc lab, dev, staging hay prod? | Data source, endpoint, tenant, labels `environment`, `cluster`, `service` |
| **Thời gian** | Khi nào sự kiện xảy ra và khi nào Grafana nhận được? | Sample timestamp, log event time, ingestion time, time picker, độ trễ |
| **Đường thu thập** | Có pipeline nào đo, truyền, lọc hoặc lấy mẫu? | Prometheus scrape/remote write, Loki agent/collector, Tempo tracing pipeline |
| **Mục đích sử dụng** | Dữ liệu phù hợp để luyện thao tác hay ra quyết định vận hành? | Độ tin cậy, độ bao phủ, tính cập nhật, quy tắc cảnh báo, quyền truy cập |

Tên như `Prometheus-Prod`, nhãn `env="prod"` hoặc chữ **LIVE** trên dashboard chỉ là *dấu hiệu gợi ý*, chưa phải bằng chứng độc lập. Nguồn có thể bị đặt tên nhầm, nhãn bị ghi sai hoặc query vô tình trỏ vào một tập dữ liệu thử nghiệm.

### Chuỗi xuất xứ của dữ liệu

```mermaid
flowchart LR
    A["Ứng dụng / workload"] --> B["Instrumentation / exporter"]
    B --> C["Collector / agent / scrape"]
    C --> D["Lưu trữ: Prometheus, Loki, Tempo"]
    D --> E["Grafana data source"]
    E --> F["Panel / Explore"]
    G["Generator / fixture / replay"] --> C
    H["TestData DB"] --> E
```

Một chuỗi thu thập hoàn chỉnh giúp trả lời *dữ liệu đi qua đâu*, nhưng vẫn cần kiểm tra điểm bắt đầu: collector có thể nhận dữ liệu từ workload thật **hoặc** từ generator. Cả hai đều có thể đến cùng một panel.

## 3. Các nguồn dữ liệu mẫu thường gặp khi thực hành Grafana

### 3.1. TestData DB

Grafana có data source **TestData DB** phục vụ thử nghiệm hoặc trình diễn. Tùy phiên bản và cấu hình, nguồn này cung cấp các kịch bản tạo chuỗi thời gian, dữ liệu dạng bảng hoặc mẫu khác. Người học có thể dùng nó khi chưa có Prometheus hay ứng dụng instrument.

TestData DB phù hợp để:

- Thử panel Time series, Stat, Table, Threshold và Field options.
- Kiểm tra cách hiển thị `No data`, giá trị thay đổi hoặc điểm bất thường bằng dữ liệu có thể kiểm soát.
- Thực hành transformations, variables hoặc data links khi kịch bản dữ liệu đáp ứng yêu cầu.

**Giới hạn:** dữ liệu do TestData DB tạo không phản ánh CPU, HTTP requests hay lỗi của một ứng dụng cụ thể chỉ vì panel đặt tên như vậy. Tùy kịch bản, giá trị mới vẫn có thể xuất hiện khi bạn refresh.

### 3.2. File, snapshot và dữ liệu nhập sẵn

CSV/JSON, dashboard snapshot, hoặc một file được nhập qua data source/plugin tương ứng có thể tạo bài tập ổn định, đặc biệt cho bảng và biến đổi dữ liệu. Cần lưu ý tính năng nhập file phụ thuộc data source hoặc plugin đã cài, không phải mọi phiên bản Grafana đều có cùng cách nhập.

Snapshot thường cố định **dữ liệu được trình bày ở thời điểm chụp**. Mở lại snapshot không có nghĩa Grafana đang truy vấn mới tới nguồn gốc; khi cần dữ liệu hiện tại, hãy mở dashboard có data source và query thật.

### 3.3. Generator và replay đẩy vào hệ telemetry

Một script có thể phát request thử đến ứng dụng lab, hoặc tạo trực tiếp log/metric/trace rồi gửi vào pipeline thu thập. Dữ liệu có timestamp mới và xuất hiện trong Prometheus/Loki/Tempo, nhưng **mục tiêu đo có thể hoàn toàn là kịch bản thử nghiệm**.

Phân biệt hai trường hợp:

1. **Tạo workload thử**: script gửi HTTP requests đến dịch vụ lab đang chạy; metric do dịch vụ đo lại là phép đo thật của workload thử.
2. **Tạo bản ghi synthetic**: script phát metric/log/trace mà không cần sự kiện nghiệp vụ tương ứng; nội dung bản ghi do generator quyết định.

Cả hai đều hữu ích, nhưng cần ghi rõ đó là **lab/test** và hoạt động nào sinh dữ liệu, để tránh hiểu nhầm thành lưu lượng người dùng thực.

## 4. Cách kiểm tra một panel bất kỳ trong Grafana

Trong môi trường học, người hướng dẫn có thể cung cấp dashboard mẫu. Quy trình dưới đây dùng để xác minh trước khi đọc giá trị.

### Bước 1 — Xem ngữ cảnh dashboard

Kiểm tra **title**, mô tả, folder, tags, time picker, variables và chú thích có sẵn. Một dashboard nên thể hiện rõ nhãn như `DEMO`, `LAB`, `STAGING` hoặc `PROD` và dịch vụ mà nó muốn mô tả.

Đây chỉ là bước định hướng. Nhãn trên giao diện có thể lỗi thời sau khi clone dashboard, thay data source hoặc deploy lại; luôn kiểm tra tiếp truy vấn.

### Bước 2 — Xem data source và truy vấn của panel

Trong menu panel, mở trình chỉnh sửa hoặc **Inspect → Query/Data** nếu quyền và phiên bản giao diện cho phép. Ghi nhận:

- Data source cụ thể đang được chọn, tốt nhất cả UID hoặc loại kết nối khi có thể xem.
- Câu truy vấn thực tế và các variables đã được thay giá trị.
- Filters theo `service`, `environment`, `cluster`, `namespace`, `job` hoặc các nhãn tương ứng.
- Panel có dùng **transformations**, expressions, mixed data sources hay overrides làm thay đổi ý nghĩa hiển thị không.
- Khoảng thời gian và query options, gồm trường hợp panel có time override khác dashboard.

Ví dụ, một panel tên **Checkout errors – prod** nhưng query chỉ chứa `job="demo-generator"`, hoặc data source thực sự là **TestData DB**, thì tên panel không đủ để kết luận đó là lỗi production.

Nếu không có quyền xem cấu hình truy vấn, hãy ghi rõ **chưa xác minh được nguồn dữ liệu**; yêu cầu người quản trị cung cấp nguồn, không suy đoán từ hình dạng đồ thị.

### Bước 3 — Kiểm tra cấu hình data source và đích thu thập

Với quyền phù hợp, kiểm tra cấu hình kết nối của Prometheus, Loki, Tempo hoặc data source tương thích. URL/endpoint, tenant, tổ chức, cluster và cách định tuyến trong provisioning có thể giúp xác định môi trường thực tế.

Lưu ý:

- **URL/UID xác định nơi truy vấn**, chưa chứng minh từng record được tạo bởi ứng dụng thật. Một endpoint có thể chứa cả dữ liệu test và production nếu không phân tách rõ.
- Không cần xem hoặc sao chép API key, mật khẩu hay token để xác minh. Chỉ đối chiếu thông tin không nhạy cảm như môi trường đích và quy ước nhãn.
- Nếu không có quyền quản trị data source, người học vẫn có thể xác minh ở mức query, nhãn và quan sát dữ liệu; cần nêu rõ giới hạn.

### Bước 4 — Kiểm tra thời gian và tính cập nhật

Xác định **timestamp của phép đo/sự kiện**, không chỉ thời điểm bạn bấm refresh. Ví dụ, panel có thể liên tục lấy cùng dữ liệu lịch sử và vẽ lại mỗi 10 giây.

- Với metrics, xem điểm dữ liệu gần nhất, khoảng lấy mẫu và khả năng series đã biến mất.
- Với logs, đối chiếu timestamp trong bản ghi với giờ sự kiện và thời điểm bản ghi đến Loki nếu pipeline có trường này.
- Với traces, đối chiếu thời gian bắt đầu trace, thời lượng span và sampling; truy vấn thấy một trace mới không chứng minh có đủ mọi request.
- Với dữ liệu replay, xác minh timestamp còn là thời gian lịch sử hay đã được viết lại thành thời gian hiện tại.

Không nên dùng riêng biểu tượng refresh, một đường Time series có nhiều điểm hoặc status `Data source connected` để khẳng định dữ liệu đủ mới.

### Bước 5 — Đối chiếu từ hơn một tín hiệu

Nếu dashboard nhằm thể hiện hệ thống đang chạy, kiểm tra thêm ít nhất một bằng chứng khác: tỷ lệ HTTP requests thay đổi khi có workload lab hợp lệ; một log tương ứng xuất hiện; một trace có dịch vụ và thời điểm phù hợp; hoặc trạng thái scrape/ingestion xác nhận đường thu thập.

Những phép đối chiếu này củng cố nguồn gốc và độ bao phủ nhưng không bảo đảm tuyệt đối. Ví dụ, metrics và logs có thể cùng xuất phát từ **một** generator synthetic, hoặc các pipeline có thể bị trễ theo cách khác nhau.

## 5. Metrics: đọc Prometheus đúng ngữ cảnh

Giả sử bài lab có Prometheus và dịch vụ tên `checkout`, được instrument để xuất metric counter `http_requests_total` cùng labels `job`, `environment`, `code`. Các tên metric/label dưới đây **chỉ là giả định minh họa**; phải đổi theo dữ liệu thực của bài lab.

### Có request nào được ghi nhận gần đây?

```promql
sum(
  rate(
    http_requests_total{
      job="checkout",
      environment="lab"
    }[5m]
  )
)
```

Nếu kết quả tăng khi gửi lưu lượng thử vào dịch vụ lab, điều đó **ủng hộ** việc dữ liệu đang đến từ workload của lab. Nhưng chưa chứng minh traffic là người dùng thật: request có thể do load generator tạo ra.

Nếu kết quả trống, có thể do không có series tương ứng, tên metric khác, nhãn không khớp, exporter chưa được scrape hoặc khối lượng request quá ít để quan sát qua cửa sổ 5 phút. Không tự hiểu “không có dữ liệu” là “0 request”.

### Prometheus có scrape được target không?

```promql
up{job="checkout"}
```

Với target tồn tại và được scrape, giá trị `up = 1` nghĩa là lần scrape gần nhất thành công, `up = 0` nghĩa là scrape thất bại. Nó **không** chứng minh ứng dụng đáp ứng request nghiệp vụ, không bảo đảm mọi metric mong muốn đều tồn tại và không phát hiện target hoàn toàn không được cấu hình.

Để xem timestamp mẫu mới nhất của một series:

```promql
timestamp(up{job="checkout"})
```

Để xem tuổi của mẫu tại thời điểm truy vấn tức thời:

```promql
time() - timestamp(up{job="checkout"})
```

Đơn vị kết quả là **giây**. Giá trị này nói về độ mới của **mẫu `up` mà Prometheus truy vấn được**, không phải độ mới của từng HTTP request hay timestamp trong ứng dụng. Nếu target biến mất đủ lâu, series có thể không còn được trả về thay vì trả một con số tuổi rất lớn. Các ví dụ này nên chạy ở chế độ **Instant** để kiểm tra trạng thái hiện tại cho dễ đọc.

### Vì sao cùng một hình dạng metric chưa nói lên nguồn gốc?

Một generator có thể xuất `http_requests_total` với nhãn `environment="prod"` và Prometheus vẫn lưu bình thường. Ngược lại, một ứng dụng production thật có thể có các điểm thưa do khoảng scrape dài, bộ lọc query không đúng hoặc độ trễ remote write. Cần ghép ba loại thông tin:

1. **Phép đo:** tên metric, giá trị, timestamp, label.
2. **Đường đo:** exporter/collector, target, scrape hoặc ingestion.
3. **Đối tượng đo:** workload thực, thử tải, synthetic generator hay dữ liệu phát lại.

## 6. Logs: phân biệt bản ghi thật, bản ghi thử và bản ghi phát lại

Trong Loki, bộ selector nhãn tìm ra **luồng log được lưu**, không tự chứng minh đó là môi trường nào. Ví dụ:

```logql
{service_name="checkout", environment="lab"} |= "timeout"
```

Truy vấn này tìm log có chuỗi `timeout` trong dòng log thuộc bộ nhãn đã chọn. Chỉ sử dụng được nếu pipeline thực tế gắn những nhãn đó. Với log JSON, bạn có thể dùng bộ phân tích `| json` để xem các trường như HTTP status, request ID hoặc trace ID, nhưng tên trường tùy ứng dụng.

Để phân biệt nguồn, hãy xem:

- Bản ghi có trường xác định môi trường, dịch vụ, instance, version hay nguồn sinh hay không?
- Timestamp trong log có hợp lý với hoạt động đã diễn ra ở lab không?
- Log là kết quả của request thực đến dịch vụ lab, do generator cố tình in ra, hay là tập log lịch sử được nạp lại?
- Có thể đối chiếu log với request/trace tương ứng không, và định danh được truyền xuyên các dịch vụ hay không?

Một bộ log replay có thể chứa thông báo “production failure” từ tháng trước nhưng xuất hiện trong Loki đang hoạt động hôm nay. **Nội dung thông báo** và **môi trường lưu trữ hiện tại** đều không đủ để khẳng định đó là sự cố production mới.

Không thêm dữ liệu cá nhân, token hoặc nội dung nghiệp vụ nhạy cảm vào log thực hành. Các nhãn có nhiều giá trị như request ID hoặc trace ID thường không phù hợp để dùng trực tiếp làm nhãn index có cardinality cao của Loki.

## 7. Traces: xem bằng chứng của từng request, lưu ý sampling

Tempo hoặc backend trace tương thích chứa các traces/spans do instrumentation hoặc generator gửi tới. Một ví dụ truy vấn TraceQL để tìm trace có span liên quan tới dịch vụ `checkout`:

```traceql
{ resource.service.name = "checkout" }
```

Trong Grafana Explore, bạn có thể xem trace waterfall, dịch vụ tham gia, thời gian và metadata để kiểm tra đường đi của request. Nhưng cần đọc đúng phạm vi:

- **Trace do ứng dụng lab đang chạy tạo ra:** phản ánh hành trình request thực trong lab, dù request có thể do người học hoặc công cụ tạo tải phát ra.
- **Trace synthetic:** mô phỏng lời gọi giữa các dịch vụ và thời gian span; hữu ích để học cách xem waterfall nhưng không chứng minh các lời gọi đó đã diễn ra.
- **Trace được phát lại:** có thể mang tên dịch vụ, lỗi và thời lượng như dữ liệu cũ; phải xem thời điểm nguồn và quy trình replay.
- **Trace production được lấy mẫu:** chỉ là tập con request được thu thập; không thể suy ra tỷ lệ lỗi của toàn dịch vụ chỉ từ số trace lỗi tìm thấy.

Một trace mới cũng có thể bị gắn attribute `deployment.environment="lab"` hoặc được gửi từ môi trường khác theo cấu hình collector. Tốt nhất đối chiếu **resource attributes**, đích nhận dữ liệu và trace ID liên kết tới log/request trong đúng môi trường.

## 8. Trường hợp dễ nhầm: dữ liệu mới, nhưng không phải tín hiệu vận hành

| Quan sát | Kết luận vội dễ mắc | Cách kiểm tra lại |
| --- | --- | --- |
| Panel được refresh mỗi 5 giây | Có phép đo production mới mỗi 5 giây | Kiểm tra timestamp mới nhất, query và nguồn |
| `up = 1` | Dịch vụ hoàn toàn khỏe | Xem request, SLI, lỗi nghiệp vụ và health checks |
| Data source tên `PROD` | Mọi bản ghi thuộc production | Xác minh endpoint, tenant, labels và nơi phát dữ liệu |
| Đường CPU biến thiên đều | CPU của máy thật đang biến thiên | Xem generator/TestData DB và đường thu thập |
| Log có mức `ERROR` | Production đang có lỗi | Xem môi trường, timestamp, người/tiến trình sinh log |
| Tempo có trace lỗi | Tỷ lệ lỗi toàn hệ thống tăng | Kiểm tra sampling và metrics tổng quan |
| Dashboard snapshot hiện cảnh báo | Cảnh báo hiện còn đang active | Mở nguồn hiện tại, kiểm tra trạng thái cảnh báo |
| Metric không có dữ liệu | Không có sự cố | Kiểm tra target, scrape, label và quyền truy vấn |
| Metric còn timestamp gần đây | Mọi dữ liệu đều là “real time” | Đối chiếu độ trễ ingest, clock skew và cửa sổ query |

Một tín hiệu có thể **thật nhưng cũ**, **mới nhưng synthetic**, **thật trong staging**, hoặc **thật trong production nhưng không đại diện cho toàn bộ lưu lượng**. Chính những phân biệt này giúp tránh ra quyết định sai khi diễn tập hoặc xử lý sự cố.

## 9. Thiết kế dashboard thực hành không gây nhầm với vận hành

Nên sử dụng quy ước thể hiện nguồn gốc ngay trên dashboard, thay vì phụ thuộc vào lời giải thích bên ngoài lớp học.

| Thành phần | Gợi ý cho bài lab | Lý do |
| --- | --- | --- |
| Tên dashboard | `[LAB] Checkout - Metrics`; `[DEMO] Synthetic Traffic` | Nhận diện ngữ cảnh ngay từ danh sách |
| Mô tả panel | Ghi rõ metric synthetic, fixture hoặc nguồn scrape | Người mới không suy luận từ tiêu đề |
| Variables | `environment`, `service`, `cluster` khi dữ liệu có nhãn | Giảm truy vấn nhầm môi trường |
| Data sources | Dùng UID ổn định, tên môi trường rõ ràng, đích tách biệt | Hạn chế trỏ nhầm khi sao chép/provision |
| Thời gian | Ghi rõ dữ liệu tĩnh/replay và cửa sổ gợi ý | Tránh tưởng replay là sự kiện mới |
| Links | Giữ environment, service và time range khi drilldown | Không mất ngữ cảnh khi sang Explore |
| Quyền | Phân quyền folder/data source phù hợp với môi trường | Bảo vệ hệ thống thật khỏi thay đổi ngoài ý muốn |

Khi có thể, tách data sources hoặc tenants dành riêng cho lab khỏi production. Nếu bắt buộc dùng hạ tầng lưu trữ chung, nên dùng bộ nhãn đáng tin cậy, định tuyến collector rõ ràng và kiểm soát quyền thực tế; tên variable **không phải** cơ chế cách ly dữ liệu.

**Provisioning:** Với lab dùng lại nhiều lần, quản lý dashboard JSON và cấu hình data source theo phiên bản giúp người học có môi trường nhất quán. Khi chuyển từ lab sang staging hay production, cần kiểm tra UID và endpoint của từng data source, mặc định variable, nhãn và links. Một dashboard clone từ production vào lab vẫn có thể còn tham chiếu tới nguồn production nếu quá trình chuyển đổi không thay đúng cấu hình.

**Thông báo và cảnh báo:** Nếu bài lab có alerting, hãy đánh dấu rõ đây là thử nghiệm, sử dụng chính sách thông báo thử nghiệm phù hợp để tránh gửi tín hiệu synthetic vào kênh trực vận hành. Việc tạo hoặc sửa alert rules cần thực hiện theo quyền và hướng dẫn của môi trường thực hành.

## 10. Bài thực hành: kiểm tra xuất xứ của hai panel

### Bối cảnh

Người hướng dẫn cung cấp hai panel có cùng tiêu đề tạm thời **Checkout request rate**:

- **Panel A:** dựng bằng TestData DB hoặc nguồn synthetic được xác nhận, hiển thị dữ liệu biến thiên gần đây.
- **Panel B:** truy vấn Prometheus của môi trường lab với metric request từ dịch vụ thử nghiệm đang chạy.

Nếu môi trường không có TestData DB hoặc Prometheus, người học có thể thực hiện phần quan sát bằng ảnh/chụp cấu hình và dữ liệu mô tả đã chuẩn bị; phải ghi rõ phần nào chưa xác minh trực tiếp.

### Các bước

1. **Đọc dashboard:** ghi lại tên, folder, mô tả, time range, variables và trạng thái auto-refresh. Chưa được kết luận nguồn gốc chỉ từ tên.
2. **Inspect panel:** xác định loại data source, query, filters và transformations. Ghi lại bằng chứng nào cho thấy A là synthetic và B đang truy vấn Prometheus.
3. **Kiểm tra thời gian:** ghi timestamp mới nhất và so với thời gian quan sát. Thử đổi time picker từ 15 phút sang 1 giờ; mô tả sự thay đổi và giới hạn diễn giải.
4. **Xác minh B:** nếu có quyền và được phép tạo workload trong **lab**, thực hiện một số request kiểm thử được chỉ định rồi quan sát request rate; có thể kiểm tra thêm `up`. Nếu không được phép tác động workload, chỉ dùng dữ liệu sẵn có và ghi “chưa kiểm chứng bằng thay đổi tải”.
5. **Đối chiếu logs/traces (nếu có):** mở Explore ở cùng dịch vụ, môi trường và thời gian; tìm log hoặc trace liên quan. Không giả định cả hai nguồn đã được cấu hình tương quan.
6. **Đặt lại nhãn:** sửa mô tả hoặc đề xuất tên panel phản ánh đúng nguồn: `[DEMO] Generated request rate` và `[LAB] Checkout request rate`. Nếu không có quyền sửa, lập đề xuất thay đổi.
7. **Viết kết luận:** nêu bằng chứng xác định nguồn, độ mới, phạm vi môi trường, mức độ tin cậy và những gì chưa biết.

### Mẫu phiếu ghi nhận

| Hạng mục | Panel A | Panel B |
| --- | --- | --- |
| Data source / UID | Điền theo kiểm tra | Điền theo kiểm tra |
| Query / generator | Điền theo kiểm tra | Điền theo kiểm tra |
| Dịch vụ và môi trường | Điền hoặc ghi chưa rõ | Điền hoặc ghi chưa rõ |
| Timestamp mới nhất | Điền theo quan sát | Điền theo quan sát |
| Đường tạo dữ liệu | Synthetic/fixture/replay? | Exporter/collector/scrape? |
| Bằng chứng đối chiếu | Kịch bản generator | Target, traffic, log, trace nếu có |
| Có đủ căn cứ để đánh giá vận hành? | Có/Không và vì sao | Có/Không và vì sao |
| Giới hạn chưa xác minh | Nêu rõ | Nêu rõ |

### Một câu trả lời đạt yêu cầu

> “Panel A lấy dữ liệu từ TestData DB, dùng để kiểm tra hiển thị; dù các điểm mới xuất hiện khi refresh, tôi chưa có bằng chứng về một dịch vụ thật tương ứng. Panel B truy vấn Prometheus của lab với nhãn checkout, và request rate biến đổi cùng workload kiểm thử. Điều này cho thấy panel B phản ánh dịch vụ lab đang chạy, nhưng chưa nói gì về production. Tôi cần xác nhận thêm cấu hình target và đường thu thập nếu muốn sử dụng nó làm chỉ báo vận hành.”

Ví dụ trả lời này cố ý phân biệt **điều đã quan sát**, **điều suy ra** và **giới hạn chưa được kiểm chứng**.

## 11. Câu hỏi tự kiểm tra

**1. Một panel dùng TestData DB và refresh liên tục. Nó có phải dữ liệu từ production không?**  
Không. Việc có điểm dữ liệu mới chỉ chứng minh nguồn tạo dữ liệu và Grafana đang cập nhật được. Nguồn tạo dữ liệu vẫn có thể là synthetic.

**2. Log thật từ staging có được coi là dữ liệu mẫu không?**  
Nó là log thật của môi trường staging. Khi dùng nó làm bài thực hành, phải ghi đúng môi trường; không được kết luận về tình trạng production.

**3. Nếu `up{job="checkout"}` bằng 1 thì có thể kết luận checkout đang phục vụ người dùng bình thường không?**  
Không. Giá trị đó cho biết lần scrape của target thành công. Cần kiểm tra thêm SLI như request success/error rate, latency và hành vi nghiệp vụ.

**4. Một trace có tên dịch vụ checkout, timestamp mới và status lỗi. Đã đủ để báo sự cố production chưa?**  
Chưa. Cần xác minh nguồn phát trace, môi trường, sampling và đối chiếu với metrics/logs của cùng phạm vi thời gian.

**5. Vì sao phải xem query của panel thay vì chỉ xem dashboard title?**  
Vì title và mô tả có thể được sao chép hoặc đặt sai. Query, data source và nhãn giúp xác định dữ liệu thực tế đang được truy vấn.

## Ghi nhớ

Trong Grafana, **biểu đồ** là cách trình bày kết quả truy vấn, còn **nguồn gốc và giá trị vận hành** của kết quả phải được xác minh riêng. Để phân biệt dữ liệu mẫu với dữ liệu từ hệ thống đang hoạt động, hãy kiểm tra đối tượng tạo dữ liệu, môi trường, đường thu thập, timestamp và khả năng đối chiếu giữa metrics, logs, traces. Dữ liệu giả lập giúp học cách xây dashboard; dữ liệu từ workload lab giúp học cách quan sát hệ thống chạy; dữ liệu production chỉ hỗ trợ quyết định vận hành khi bối cảnh và chất lượng thu thập đã được xác nhận.
