# Điều tra lỗi parsing, timestamp và log rotation

Một service vừa deploy và dashboard lỗi đột nhiên trống. Trên máy ứng dụng vẫn có logs, Agent vẫn chạy, nhưng chưa đủ bằng chứng để kết luận log đã mất. Có thể parser không còn nhận format mới, timestamp bị dịch sang một cửa sổ khác hoặc file sau rotation không còn được Agent đọc. Ba vấn đề này có biểu hiện giống nhau ở đầu ra nhưng cần cách sửa khác nhau.

Điều tra cần lần theo **một event đại diện qua từng bước**, từ dữ liệu ứng dụng ghi ra, cách Agent tạo event, pipeline xử lý, timestamp chính thức đến truy vấn trong Datadog. Sau sửa, xác nhận cả log mới, các trường cấu trúc và tính liên tục qua rotation; chỉ thấy một dòng trong Explorer chưa đủ để kết luận toàn bộ đường thu thập đã ổn định.

Bài học tập trung vào logs ghi ra file và được Datadog Agent thu thập, rồi xử lý bằng Log Pipelines. Với container stdout/stderr, cloud forwarder hoặc Observability Pipelines Worker, cần xác định đúng thành phần tạo event và cơ chế rotation; không áp nguyên cấu hình file tailing vào mọi kiến trúc. Các logs và kết quả trong ví dụ là giả định để thực hành.

## 1. Phân biệt dữ liệu mất, dữ liệu sai cấu trúc và dữ liệu nằm sai thời gian

| Dấu hiệu | Giả thuyết cần ưu tiên | Bằng chứng để kiểm tra |
| --- | --- | --- |
| Message còn nguyên nhưng thiếu `request_id` hoặc duration | Pipeline không khớp, parser sai hoặc lấy sai source attribute | Event thô, filter pipeline, đầu vào và đầu ra processor |
| Tìm bằng message được nhưng lọc theo trường thì không | Trường chưa được tạo, sai tên hoặc sai kiểu | JSON attributes của chính event đó |
| Log xuất hiện lệch đúng vài giờ | Timezone, offset hoặc display timezone | Timestamp gốc, thời gian chính thức, cấu hình ngày giờ |
| Log xuất hiện với thời gian lúc nhận thay vì lúc phát sinh | Chưa chọn đúng trường timestamp | Date remapper, preprocessing và processor trước đó |
| Ngừng ở đúng mốc rotation | Quyền file mới, đường dẫn, file identity hoặc đọc không kịp | Metadata trước/sau rotation, Agent logs/status |
| Stack trace bị tách nhiều events | Ranh giới multi-line không phù hợp | Dữ liệu gốc, cấu hình aggregation và message Datadog nhận |
| Nhiều events bị ghép thành một message rất dài | Rule bắt đầu log không nhận format mới | Hai event liên tiếp và kết quả aggregation |
| Có cảnh báo unread bytes sau rotation | Agent đóng file khi còn dữ liệu chưa đọc | Cảnh báo, số bytes, thời điểm và backpressure |

Bảng chỉ hướng điều tra. Một service có thể đồng thời đổi format timestamp và cách rotation trong cùng release. Cần giữ từng giả thuyết độc lập cho tới khi có bằng chứng.

### 1.1. Vẽ lại đường dữ liệu thực tế

```mermaid
flowchart TD
    A[Ứng dụng tạo log] --> B[File hoặc stdout/stderr]
    B --> C[Agent đọc nguồn]
    C --> D[Chia event, multi-line và rules phía Agent]
    D --> E[Gửi tới Datadog]
    E --> F[JSON preprocessing và pipelines]
    F --> G[Parser và remappers]
    G --> H[Định tuyến, retention và tập dữ liệu truy vấn]
    H --> I[Explorer với scope và time range]
```

Sơ đồ là mô hình để xác định vị trí, không yêu cầu mọi triển khai có đúng một đường như trên. Ghi thêm shipper, gateway hoặc Worker nếu chúng thực sự nằm giữa ứng dụng và Datadog.

Datadog cung cấp nhiều phương thức log collection như file tailing, container logs và forwarder; cần chọn tài liệu khớp phương thức của mình. [Tài liệu Log Collection and Integrations](https://docs.datadoghq.com/logs/log_collection/).

Nếu message đã bị ghép sai trước ingest, sửa Grok phía Datadog chưa chắc khôi phục đúng event boundary. Nếu Agent không đọc được file mới, sửa date remapper cũng không làm dữ liệu đó xuất hiện.

## 2. Chuẩn bị mẫu và mốc thời gian trước khi sửa

Chọn một nhóm nhỏ logs đại diện, gồm ít nhất một mẫu thành công và một mẫu lỗi từ cùng service. Giữ lại format, dấu phân cách, khoảng trắng và newline khi che thông tin nhạy cảm; thay chúng tùy tiện có thể làm mất điều kiện gây lỗi parser.

Với mỗi mẫu, ghi:

```text
Service / env / version:
Host hoặc pod/container:
Đường dẫn file và cách thu thập:
Thời điểm ứng dụng ghi theo log:
Timezone hoặc offset của nguồn:
Thời điểm Agent quan sát nếu xác định được:
Thời điểm hiển thị trong Datadog:
Message và attributes thực nhận:
Pipeline/processor dự kiến áp dụng:
Rotation xảy ra khi nào nếu liên quan:
```

Không đưa tokens, dữ liệu khách hàng hoặc credentials thật vào sample của parser. Khi cần giá trị để thử pattern, dùng giá trị giả có cùng kiểu và đặc điểm định dạng.

### 2.1. Tìm event từ truy vấn rộng có kiểm soát

Bắt đầu bằng đúng organization, service và một khoảng thời gian đủ để bao quanh mốc nghi vấn. Tạm bỏ bộ lọc dựa trên các trường đang nghi parsing lỗi. Ví dụ nếu `@request_id` chưa được trích xuất, tìm bằng một chuỗi nhận diện còn trong message sẽ hữu ích hơn cứ lặp lại bộ lọc theo trường đó.

Phân biệt các kết quả:

- Tìm được event nhưng thiếu trường: tập trung vào processing và schema.
- Tìm được event ở giờ khác: tập trung vào timestamp.
- Không tìm được event: chưa đủ bằng chứng về parsing; cần kiểm tra collection, gửi, routing/retention và scope tìm kiếm.

Live Tail có cửa sổ thời gian riêng; timestamp lệch có thể khiến logs mong đợi không xuất hiện ở đó. [Tài liệu Live Tail Troubleshooting](https://docs.datadoghq.com/logs/troubleshooting/live_tail/). Không dùng riêng việc Live Tail trống để kết luận file tailer không đọc.

### 2.2. Đọc trạng thái Agent tại nguồn đang lỗi

Trên Linux có Host Agent:

```shell
sudo datadog-agent status
```

Trên Windows với vị trí cài đặt mặc định:

```powershell
& "$env:ProgramFiles\Datadog\Datadog Agent\bin\agent.exe" status
```

Dùng `status` để kiểm tra phần Logs Agent và các nguồn đang thu thập. Lệnh theo nền tảng được mô tả trong [Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/).

Ghi phiên bản Agent, đường dẫn nguồn, lỗi quyền hoặc gửi dữ liệu và các cảnh báo quanh mốc thiếu log. Nếu chạy trong container/pod, thực hiện kiểm tra trên đúng thành phần đang đọc nguồn; trạng thái một Agent khác không chứng minh nguồn này hoạt động.

Không xóa registry hoặc trạng thái offset như bước thử đầu tiên. Điều đó thay đổi vị trí đọc, có thể tạo gửi lại dữ liệu và làm mất bằng chứng về điểm dừng ban đầu.

## 3. Điều tra parsing theo đường pipeline thật

Datadog tự parse logs JSON hợp lệ. Với text không cấu trúc, Grok có thể trích attributes. Quy tắc Grok phải khớp toàn event; trong cùng parser, rule khớp đầu tiên theo thứ tự sẽ xử lý event. [Tài liệu Parsing](https://docs.datadoghq.com/logs/log_configuration/parsing/).

Nếu một rule hoạt động trong trình thử mẫu nhưng logs mới vẫn thiếu trường, cần kiểm tra event thật có đi vào đúng pipeline và parser hay không. Việc rule hợp lệ chỉ trả lời về mẫu đã thử.

### 3.1. Kiểm tra filter và thứ tự processors

Log Pipelines áp dụng processors theo thứ tự; mỗi log được kiểm tra với pipeline filters và có thể tiếp tục qua pipeline khác. JSON preprocessing diễn ra trước processing trong pipeline. [Tài liệu Pipelines](https://docs.datadoghq.com/logs/log_configuration/pipelines/).

Rà soát theo thứ tự:

1. Service/source/tags của event mới có còn khớp filter không?
2. Parser đang lấy `message` hay một attribute text khác?
3. Processor phía trước có đổi message hoặc tên trường không?
4. Parser tạo ra những attributes nào, đúng kiểu chưa?
5. Processor phía sau có remap hoặc ghi đè kết quả không?
6. Một pipeline tiếp theo có tiếp tục thay đổi event không?

Nếu release đổi `source` hoặc `service`, filter cũ có thể không còn nhận event dù format message vẫn đúng. Ngược lại, filter quá rộng có thể đưa format của service khác vào một parser dành riêng cho checkout.

### 3.2. So raw input với input thực của parser

Xét ứng dụng dự kiến ghi một JSON event:

```json
{"event_time":"2026-11-30T10:15:00.123+07:00","level":"ERROR","request_id":"req-demo-17","duration_ms":245,"message":"payment provider timeout"}
```

Kiểm tra dữ liệu tại từng chỗ. Có thể file thật chứa JSON như trên, nhưng forwarder bọc nó vào một trường string. Hoặc JSON bị thêm prefix text, hoặc mỗi dòng của pretty-printed JSON bị gửi thành event riêng. Tất cả khác với “một JSON object hợp lệ cho mỗi event”.

Khi dữ liệu được bọc, xác định attribute chứa nội dung cần parse. Không viết Grok cho toàn bộ JSON hiển thị trong panel nếu parser thực tế chỉ lấy chuỗi `message` bên trong.

### 3.3. Ví dụ Grok cho một format text cụ thể

Mẫu log giả định có một event trên một dòng:

```text
2026-11-30T03:15:00.123+00:00 ERROR request_id=req-demo-17 duration_ms=245 payment provider timeout
```

Rule minh họa cho ingest-time Grok Parser:

```text
checkout_v1 %{date("yyyy-MM-dd'T'HH:mm:ss.SSSZZ"):event_time} %{word:log_level} request_id=%{notSpace:request_id} duration_ms=%{integer:duration_ms} %{data:details}
```

Kết quả cần kiểm tra là `request_id` bằng `req-demo-17`, `duration_ms` là số 245, `log_level` bằng `ERROR`, `details` giữ phần thông báo và `event_time` là kết quả parse ngày giờ. Cú pháp matcher/extract và date pattern dựa trên [tài liệu Datadog Parsing](https://docs.datadoghq.com/logs/log_configuration/parsing/).

Đây là rule cho đúng format ví dụ, không phải parser cho mọi checkout log. Dán mẫu vào công cụ thử Grok, xác nhận output rồi thử thêm biến thể thực tế trước khi lưu. Date được trích xuất chưa tự trở thành official timestamp; phần timestamp sẽ xử lý bước remap riêng.

### 3.4. Tạo bộ mẫu thay vì chỉ thử một dòng

| Mẫu | Điều cần xác nhận |
| --- | --- |
| Success log thông thường | Các trường luôn có được trích đúng |
| Error kèm stack trace | Event boundary và phần message không bị mất |
| Có request ID chứa dấu gạch nối | Matcher không dừng ở ký tự hợp lệ của định danh |
| Không có trường tùy chọn | Rule phản ánh đúng schema, không thất bại toàn dòng ngoài ý muốn |
| Duration có số thập phân nếu ứng dụng cho phép | Kiểu matcher đúng với dữ liệu |
| Phiên bản format cũ và mới | Thứ tự rule không làm format này bị rule kia nhận nhầm |
| Message dài hoặc có Unicode | Dấu phân cách và nội dung được giữ như mong đợi |

Grok Parser có khu vực thử với log samples và lựa chọn source attribute. [Tài liệu Grok Parser](https://docs.datadoghq.com/logs/log_configuration/processors/grok_parser/).

Một rule chỉ thử với success log có thể thất bại đúng lúc cần dùng nhất: khi exception thêm newline, dấu phân cách hoặc trường rỗng. Giữ các mẫu format quan trọng cùng mô tả parser để lần đổi logging sau có dữ liệu đối chiếu.

### 3.5. Thu hẹp lỗi thay vì mở rộng wildcard vô hạn

Có thể thử trích từng đoạn để xác định vị trí không khớp, rồi hoàn thiện rule cho toàn event. Hướng dẫn parsing khuyến nghị dùng matcher đơn giản phù hợp dữ liệu và kiểm tra từng attribute. [Tài liệu Log Parsing Best Practices](https://docs.datadoghq.com/logs/guide/log-parsing-best-practice/).

Khi rule gần đúng nhưng không match, xem kỹ một ký tự: dấu cách thừa, tab, CRLF, dấu nháy, chữ hoa/thường hoặc timestamp đổi precision. Không thay mọi đoạn bằng `.*` chỉ để mẫu báo match.

Các wildcard rộng và mơ hồ có thể làm regex backtracking nhiều; Datadog khuyến nghị pattern rõ ràng để tránh parsing timeout. [Tài liệu Writing Effective Grok Rules](https://docs.datadoghq.com/logs/guide/regex_log_parsing/).

Nếu rule nhận cả những format ngoài dự kiến, kết quả có thể sai âm thầm thay vì hiện lỗi. Điều cần đạt là trường có ý nghĩa đúng, không chỉ trạng thái match.

## 4. Điều tra timestamp bằng ba mốc khác nhau

Phân biệt:

1. **Event time gốc**: ứng dụng muốn ghi nhận sự kiện xảy ra lúc nào.
2. **Official timestamp**: thời gian Datadog dùng cho log trong truy vấn và biểu đồ.
3. **Display timezone**: cách thời gian đó được trình bày cho người đang xem.

Datadog lưu timestamps ở UTC và hiển thị theo timezone của người dùng. Trước khi sửa parser, kiểm tra phần Time zone trong Preferences. [Tài liệu Logs Not Showing the Expected Timestamp](https://docs.datadoghq.com/logs/guide/logs-not-showing-expected-timestamp/).

Ví dụ hai chuỗi sau chỉ cùng một thời điểm:

```text
2026-11-30T10:15:00.123+07:00
2026-11-30T03:15:00.123Z
```

Thấy chênh 7 giờ giữa phần text và giao diện chưa đủ kết luận timestamp sai. Trước tiên chuyển cả hai về UTC hoặc cùng offset rồi so.

### 4.1. Lập bảng đối chiếu thời gian cho một event

| Thuộc tính | Giá trị giả định |
| --- | --- |
| Chuỗi trong ứng dụng | `2026-11-30 10:15:00.123` |
| Timezone của nguồn đã xác nhận | UTC+07:00 |
| UTC kỳ vọng | `2026-11-30T03:15:00.123Z` |
| Official timestamp quan sát | `2026-11-30T10:15:00.123Z` |
| Sai khác sau quy về cùng múi giờ | +7 giờ |

Trong ví dụ này, nguồn đã ghi giờ địa phương nhưng bước xử lý có vẻ diễn giải như UTC. Đây là giả thuyết cần đối chiếu với parser/date mapping thực tế, không phải lý do cộng hoặc trừ 7 giờ cho mọi service.

Nếu sai khác không cố định và tăng theo thời gian, kiểm tra đồng hồ nguồn hoặc độ trễ chuyển dữ liệu. Nếu chỉ một máy xem có chênh lệch, kiểm tra display timezone trước.

### 4.2. Trích xuất date và remap là hai bước khác nhau

Log Date Remapper chọn attribute làm official timestamp. Nếu format chưa được nhận, cần parse hoặc chuẩn hóa trước, rồi mới remap. Tài liệu nhận ISO8601, Unix epoch milliseconds và RFC3164; nếu không có trường thời gian được định nghĩa phù hợp, log dùng thời gian nhận. [Tài liệu Log Date Remapper](https://docs.datadoghq.com/logs/log_configuration/processors/log_date_remapper/).

Một đường xử lý có thể là:

```text
Message hoặc custom time attribute
          ↓
Parser/chuẩn hóa → event_time
          ↓
Log Date Remapper dùng event_time
          ↓
Official timestamp để truy vấn
```

Với mẫu Grok ở mục 3, xem output `event_time` đã đúng UTC kỳ vọng chưa. Sau đó thêm Date Remapper dùng trường này. Kiểm tra cả hai đầu ra; không chỉ thấy `event_time` trong JSON rồi mặc định biểu đồ đã dùng nó.

Nếu timestamp gốc không chứa offset, xác định timezone của nguồn và dùng date matcher với timezone phù hợp. Hướng dẫn Datadog có cách chuyển timestamp địa phương về UTC trước khi remap. [Tài liệu Logs Troubleshooting về timestamp](https://docs.datadoghq.com/logs/troubleshooting/).

Giữ timezone rõ trong format ứng dụng là cách giảm sự mơ hồ. Một chuỗi ngày giờ không có offset dễ bị diễn giải khác khi ứng dụng hoặc hạ tầng chuyển vùng.

### 4.3. Phân biệt epoch seconds, milliseconds và precision khác

Ví dụ các giá trị biểu diễn cùng một mốc về mặt đơn vị:

```text
Epoch seconds      : t
Epoch milliseconds : t × 1 000
Epoch microseconds : t × 1 000 000
```

Nếu gửi seconds vào chỗ cần milliseconds, giá trị ngày giờ sẽ lệch rất xa. Nếu format chứa microseconds hoặc nanoseconds, cũng phải kiểm tra parser và nguồn nhận đang mong đơn vị nào; không đoán chỉ theo số chữ số mà bỏ qua hợp đồng dữ liệu của ứng dụng.

Với một attribute số đã xác nhận là epoch seconds, có thể tạo trường mới theo phép tính:

```text
event_time_ms = event_time_seconds * 1000
```

Arithmetic Processor hỗ trợ tạo attribute từ công thức với các toán tử số học. [Tài liệu Arithmetic Processor](https://docs.datadoghq.com/logs/log_configuration/processors/arithmetic_processor/). Sau đó cấu hình Date Remapper dùng trường milliseconds đã được kiểm tra.

Giữ trường gốc trong giai đoạn thử để đối chiếu. Không nhân hoặc chia một timestamp đã ở milliseconds chỉ vì một nguồn khác dùng seconds.

### 4.4. Kiểm tra thứ tự remappers và JSON preprocessing

Nếu cùng event có nhiều trường như `timestamp`, `date`, `event_time`, xem trường nào thực sự được chọn. JSON preprocessing có thể xử lý các reserved attributes trước pipeline. [Tài liệu Pipelines và JSON Preprocessing](https://docs.datadoghq.com/logs/log_configuration/pipelines/#preprocessing).

Với nhiều Date Remappers áp dụng cho cùng log, tài liệu nêu remapper cuối theo thứ tự pipeline được tính đến. Log còn có giới hạn thời gian gửi thông thường: tối đa 18 giờ trong quá khứ và 2 giờ trong tương lai. [Tài liệu Log Date Remapper](https://docs.datadoghq.com/logs/log_configuration/processors/log_date_remapper/).

Vì vậy, một timestamp bị hiểu lệch xa có thể ảnh hưởng cả khả năng nhận hoặc tìm log, không chỉ cách xếp thứ tự. Khi cần dữ liệu lịch sử ngoài cửa sổ thông thường, dùng quy trình nhập dữ liệu phù hợp được tài khoản hỗ trợ; không giả thời gian hiện tại để làm như sự kiện vừa xảy ra.

### 4.5. Xác minh bằng logs mới sau thay đổi

Thay đổi pipeline chỉ tác động logs mới được xử lý tại ingest, không tự sửa lại mọi event đã lưu. [Tài liệu sửa timestamp trong Pipeline](https://docs.datadoghq.com/logs/guide/logs-not-showing-expected-timestamp/).

Sau khi lưu thay đổi trong phạm vi được phép, tạo một event thử mới có định danh riêng và timestamp đã biết. So message, attribute đã parse, official timestamp và vị trí trong cửa sổ tìm kiếm. Nếu mở lại một event cũ để chờ nó đổi timestamp, phép thử sẽ không phản ánh tác dụng cấu hình mới.

## 5. Kiểm tra multi-line và encoding trước khi đổ lỗi cho Grok

### 5.1. Ranh giới event sai làm đầu vào parser khác dự kiến

Mẫu stack trace:

```text
2026-11-30 10:15:00.123 ERROR request_id=req-demo-21 payment failed
    java.lang.IllegalStateException: provider unavailable
        at demo.PaymentClient.call(PaymentClient.java:42)
2026-11-30 10:15:01.000 INFO request_id=req-demo-22 payment accepted
```

Mục tiêu trong ví dụ là hai events: event lỗi chứa ba dòng đầu, event INFO là event tiếp theo. Nếu Agent gửi từng dòng thành event, rule dành cho header không thể trích timestamp từ dòng `at ...`. Nếu hai header bị ghép cùng nhau, một official timestamp có thể bị áp cho phần nội dung chứa nhiều sự kiện.

Manual multi-line của Agent dùng pattern nhận biết đầu event mới. Pattern cần khớp từ đầu log; rule không bao giờ khớp có thể gây mất dữ liệu. [Tài liệu Advanced Log Collection](https://docs.datadoghq.com/agent/logs/advanced_log_collection/#manually-aggregate-multi-line-logs).

Đoạn cấu hình minh họa cho đúng format thời gian ở trên:

```yaml
logs:
  - type: file
    path: /var/log/checkout/app.log
    service: checkout-api
    source: java
    log_processing_rules:
      - type: multi_line
        name: event_starts_with_timestamp
        pattern: '^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d{3}'
```

Dùng đoạn này như mẫu định dạng, không như cấu hình chung cho mọi Java log. Nếu nguồn đổi sang timestamp ISO có ký tự `T`, pattern phải được đánh giá lại. Khi đặt regex trong JSON annotations thay vì YAML như trên, kiểm tra escaping theo cú pháp bao bọc tương ứng.

### 5.2. Chọn cơ chế multi-line đúng phiên bản

Datadog có Automatic Multi-line Detection and Aggregation; cơ chế hiện tại có điều kiện phiên bản và hành vi mặc định khác nhau giữa các phiên bản Agent. [Tài liệu Automatic Multi-line Detection](https://docs.datadoghq.com/agent/logs/auto_multiline_detection/).

Ghi trong hồ sơ nguồn đang dùng manual rule, auto detection hay cơ chế của runtime/shipper trước Agent. Kiểm tra với header bình thường, exception dài, event ngay sau exception và lúc file được rotate. Đừng chỉ thử một stack trace đứng riêng.

Không bật nhiều tầng aggregation mà chưa biết tầng trước đã tạo event hoàn chỉnh hay chưa. Mục tiêu là Datadog nhận đúng một event logic; mỗi tầng thêm phải có vai trò rõ ràng.

### 5.3. Encoding khác khiến ký tự và dấu phân cách thay đổi

Agent mặc định đọc UTF-8; cấu hình file logs có trường `encoding` cho các encoding được hỗ trợ. [Tài liệu Log File Encodings](https://docs.datadoghq.com/agent/logs/advanced_log_collection/#log-file-encodings).

Nếu ký tự bị biến dạng, xuất hiện ký tự NUL hoặc timestamp trông đúng trong editor nhưng parser không match, kiểm tra bytes/encoding tại nguồn. Xác nhận editor có đang tự chuyển encoding khi mở hay không.

Đổi encoding của file đang được tail có thể làm offset byte cũ không khớp ranh giới ký tự. Tài liệu nêu cần xử lý việc bắt đầu đọc đúng encoding khi thay đổi. [Lưu ý thay encoding khi Agent đang tail](https://docs.datadoghq.com/agent/logs/advanced_log_collection/#log-file-encodings).

Lập kế hoạch trên môi trường thử trước khi áp dụng. Không reset offset toàn bộ để “thử xem có hết lỗi” vì có thể đọc lại nhiều dữ liệu. Ghi rõ dữ liệu nào có nguy cơ lặp và cách nhận biết event thử mới.

## 6. Điều tra rotation bằng file identity, quyền và tốc độ đọc

Rotation thay đổi quan hệ giữa đường dẫn, file đang mở và nơi ứng dụng tiếp tục ghi. Kiểm tra cơ chế thật sự dùng: ứng dụng tự rotate, logrotate, runtime container hay một tác nhân khác.

### 6.1. Phân biệt rename/create với copytruncate

| Cơ chế | Thay đổi ở nguồn | Điều cần kiểm tra |
| --- | --- | --- |
| Rename rồi tạo file mới | File cũ đổi tên, đường dẫn active trỏ tới file mới | Agent còn đọc file cũ và có đọc được file mới không; ứng dụng đã ghi vào đâu |
| Copytruncate | Nội dung được copy, file gốc bị truncate | Khoảng copy/truncate, kích thước file và việc nhận biết thay đổi |
| Ứng dụng tự mở file theo ngày | Tên file active thay đổi theo lịch | Path pattern có chọn file mới, giới hạn tailing và quyền |
| Container/runtime rotation | Runtime quản lý nguồn logs | Cấu hình runtime, lifecycle container và phương thức Agent thu thập |

Mỗi cơ chế có hành vi riêng; không đổi cơ chế rotation chỉ để khớp một giả thuyết chưa được kiểm chứng. Với copytruncate, cần chú ý dữ liệu ghi đồng thời trong cửa sổ copy/truncate và kiểm tra trên tải đại diện.

### 6.2. Thu metadata ngay trước và sau rotation

Trên Linux, ví dụ lệnh chỉ đọc cho một nguồn đã biết:

```shell
stat /var/log/checkout/app.log
ls -li /var/log/checkout/
getfacl /var/log/checkout/app.log
```

Ghi inode/file identity, kích thước, modification time, owner/group và ACL. Xem ứng dụng còn ghi vào file cũ sau khi đường dẫn đã đổi hay không bằng công cụ phù hợp của hệ thống.

Trên Windows, có thể bắt đầu bằng metadata và ACL:

```powershell
Get-Item -LiteralPath 'C:\Logs\Checkout\app.log' |
    Select-Object FullName, Length, LastWriteTimeUtc
Get-Acl -LiteralPath 'C:\Logs\Checkout\app.log'
```

Những lệnh này giúp thu bằng chứng, chưa xác nhận service account có thể đọc theo cùng ngữ cảnh với shell. Kiểm tra quyền của danh tính Agent và mọi thư mục cha cần đi qua.

### 6.3. File mới có thể không kế thừa quyền của file cũ

Một log được đọc bình thường cho tới lần rotation đầu tiên thường gợi ý quyền hoặc path mới. Nếu chỉ cấp quyền trên file hiện có, file mới do rotation tạo có thể không giữ quyền đó.

Datadog hướng dẫn dùng quyền đọc phù hợp và duy trì ACL qua rotation trên Linux. Default ACL chỉ giúp các file mới được tạo trong điều kiện phù hợp; copytruncate giữ file gốc thay vì tạo file mới. [Tài liệu File Permissions for Rotating Logs](https://docs.datadoghq.com/logs/guide/setting-file-permissions-for-rotating-logs/).

Sửa quyền có phạm vi: danh tính Agent cần đọc log và truy cập thư mục cần thiết. Không dùng mở quyền ghi rộng cho mọi người như cách chữa thiếu quyền đọc.

Nếu cần hook trong logrotate, sửa cấu hình đang quản lý đúng nguồn; tránh tạo hai rule quản lý cùng file. Tài liệu Datadog có lưu ý lỗi duplicate log entry khi cấu hình trùng. [Hướng dẫn duy trì ACL khi rotation](https://docs.datadoghq.com/logs/guide/setting-file-permissions-for-rotating-logs/).

### 6.4. Kiểm tra path và giới hạn số files được tail

Nếu ứng dụng đổi tên file theo ngày, path chỉ khớp tên hôm qua sẽ không thu file hôm nay. Nếu wildcard quá rộng, Agent có thể phải xem rất nhiều files ngoài dự kiến.

Agent hỗ trợ wildcard paths, `exclude_paths` và giới hạn `logs_config.open_files_limit` cho số files tail đồng thời. [Tài liệu Tail Directories Using Wildcards](https://docs.datadoghq.com/agent/logs/advanced_log_collection/#tail-directories-using-wildcards).

Đối chiếu danh sách path thật với cấu hình và status. Không mở rộng thành `/var/log/*` chỉ để tìm lại một nguồn; phạm vi mới có thể thu dữ liệu ngoài nhu cầu, tăng volume hoặc tạo nhiều đường đọc chồng nhau.

Tách ba câu hỏi: file có tồn tại, nó có khớp cấu hình, và Agent có đang tail nó. Câu trả lời “có” cho câu đầu chưa chứng minh hai câu sau.

## 7. Nhận biết unread bytes và backpressure sau rotation

Sau khi phát hiện rotation, Agent tiếp tục đọc file cũ trong `logs_config.close_timeout`, mặc định 60 giây. Nếu còn bytes chưa đọc khi hết thời gian, Agent đóng file và ghi cảnh báo. Từ Agent 7.82 trở lên, status có thông tin Logs Agent Backpressure để hỗ trợ khoanh vùng. [Tài liệu Troubleshoot Missing Log Bytes](https://docs.datadoghq.com/agent/troubleshooting/missing_log_bytes/).

Nếu có cảnh báo unread bytes, đó là bằng chứng cụ thể về dữ liệu chưa đọc trong phạm vi file và thời điểm được nêu. Không quy nó thành số events chính xác nếu chưa biết kích thước/ranh giới từng event.

### 7.1. Gắn cảnh báo với nguồn và thời điểm

Ghi:

```text
File bị ảnh hưởng:
Thời điểm phát hiện/cảnh báo:
Số unread bytes:
Mốc rotation tương ứng:
Volume và tốc độ ghi của ứng dụng:
Trạng thái gửi logs quanh cùng thời điểm:
Backpressure của Agent nếu phiên bản có cung cấp:
```

Nếu cảnh báo lặp lại đúng lúc tải cao, xem đường gửi, CPU, network và xử lý trong Agent. Một Agent chưa gửi được logs do lỗi mạng có thể chậm đọc nguồn; việc parser phía Datadog trông đúng không giải quyết được điểm nghẽn đó.

Tài liệu Datadog nêu các nguyên nhân như delivery errors, tốc độ log lớn, processing/multi-line và giới hạn tài nguyên. Metric `datadog.agent.logs.bytes_missed` hỗ trợ theo dõi lượng bytes không đọc kịp từ rotated files. [Tài liệu Missing Log Bytes](https://docs.datadoghq.com/agent/troubleshooting/missing_log_bytes/).

### 7.2. Tăng timeout cần đi cùng điều tra điểm nghẽn

Ví dụ cấu hình khi bằng chứng cho thấy Agent cần thêm thời gian đọc file cũ:

```yaml
logs_config:
  close_timeout: 180
```

Đây là giá trị minh họa, không phải mức khuyến nghị cho mọi nguồn. Timeout dài hơn giữ rotated files mở lâu hơn và có thể tăng file descriptors hoặc disk usage. [Hướng dẫn điều chỉnh Close Timeout](https://docs.datadoghq.com/agent/troubleshooting/missing_log_bytes/#give-the-agent-more-time-to-read-rotated-files).

Nếu tốc độ ghi luôn vượt tốc độ xử lý hoặc gửi, kéo dài timeout chỉ thêm thời gian chờ. Sau mỗi thay đổi, quan sát dưới tải đại diện và qua nhiều chu kỳ rotation. Kiểm tra cảnh báo mới, backlog, tài nguyên và dữ liệu thực nhận trước khi điều chỉnh tiếp.

### 7.3. Giữ file đủ lâu để có cơ hội đọc

Agent lưu vị trí đọc cho file logs; khả năng tiếp tục đọc phụ thuộc dữ liệu nguồn còn truy cập được. Với container, nếu nguồn bị gỡ trước khi việc gửi phục hồi, dữ liệu có thể không còn để đọc tiếp. [Tài liệu Mechanisms to Ensure Logs are Not Lost](https://docs.datadoghq.com/logs/guide/mechanisms-ensure-logs-not-lost/).

Đối chiếu chính sách rotation, nén, xóa và thời gian giữ nguồn với tốc độ thu thập thực tế. Không xóa hoặc truncate file còn là bằng chứng chỉ để hết cảnh báo. Nếu dữ liệu đã mất, ghi rõ khoảng và phạm vi đã xác nhận; không dùng cách sửa cho dữ liệu tương lai để tuyên bố dữ liệu cũ đã được khôi phục.

## 8. Ba tình huống phân biệt nguyên nhân

Các tình huống dưới đây là giả định. Mục tiêu là luyện cách nối dấu hiệu với bằng chứng, không mô tả sự cố đã xảy ra trên một hệ thống cụ thể.

### 8.1. Deploy đổi format làm parser không còn khớp

**Hiện tượng:** biểu đồ dựa trên `duration_ms` trống sau release mới. Message vẫn tìm được bằng một chuỗi nhận diện riêng.

**Bằng chứng:** format cũ có `duration_ms=245`; format mới đổi thành `duration=245.7ms`. Rule cũ chờ đúng tên trường và số nguyên. Pipeline filter vẫn khớp, timestamp đúng, Agent không có lỗi đọc hoặc gửi.

**Kết luận:** dữ liệu đến nhưng cấu trúc không còn phù hợp với parser. Chưa có bằng chứng mất logs tại nguồn.

**Cách xử lý:** thống nhất schema duration và đơn vị, cập nhật rule có phạm vi cho format mới hoặc giữ tương thích các format còn tồn tại. Thử số nguyên, số thập phân, lỗi và trường tùy chọn; kiểm tra metric/dashboard phụ thuộc có còn dùng đúng kiểu số.

**Xác minh:** tạo event mới của cả format còn được hỗ trợ, xem trường đã trích, đơn vị và truy vấn. Không chỉ kiểm tra rule báo match với một mẫu.

### 8.2. Timestamp thiếu offset khiến event đi sang cửa sổ khác

**Hiện tượng:** logs được tạo lúc 10:15 giờ Việt Nam không xuất hiện trong cửa sổ mong đợi. Mở rộng tìm kiếm thấy event có official timestamp 10:15 UTC.

**Bằng chứng:** ứng dụng ghi `2026-11-30 10:15:00.123`, nguồn được xác nhận UTC+07:00. Parser xử lý như UTC. Event time kỳ vọng là 03:15 UTC, nên sai khác +7 giờ sau khi so cùng múi giờ.

**Kết luận:** lỗi nằm ở diễn giải timestamp; không phải dữ liệu đến muộn 7 giờ chỉ từ dấu hiệu này.

**Cách xử lý:** chuẩn hóa timestamp ứng dụng có offset hoặc cấu hình parse với timezone đúng, rồi remap trường đã parse thành official timestamp. Đọc toàn bộ preprocessing/pipelines để tránh remapper khác đổi lại kết quả.

**Xác minh:** gửi event mới có thời điểm và định danh đã biết, so UTC kỳ vọng với official timestamp, rồi xem trong display timezone của người trực. Dữ liệu cũ vẫn cần được phân biệt với dữ liệu sau sửa.

### 8.3. Mất logs sau rotation do file mới thiếu quyền

**Hiện tượng:** trước nửa đêm thu thập ổn định; sau rotation, service vẫn ghi log nhưng không thấy events mới.

**Bằng chứng:** path active có file mới với owner/ACL khác. Quyền từng được cấp chỉ trên file cũ. Agent báo lỗi đọc file mới, trong khi pipeline vẫn parse được những logs đã tới trước đó.

**Kết luận:** điểm thiếu dữ liệu nằm tại quyền đọc sau rotation. Sửa Grok hoặc mở rộng time range không làm file mới được đọc.

**Cách xử lý:** duy trì quyền đọc và truy cập thư mục cho danh tính Agent qua cơ chế rotation đang dùng, rồi kiểm tra lại trên file mới kế tiếp.

**Xác minh:** tạo event trước và sau một lần rotation thử được kiểm soát; xác nhận Agent đọc cả hai, metadata file mới đúng và dữ liệu tới Datadog. Nếu còn cảnh báo unread bytes, điều tra thêm backpressure thay vì coi việc sửa ACL đã giải quyết mọi nguyên nhân.

## 9. Thực hiện thay đổi nhỏ và kiểm chứng đầu cuối

Giữ chuỗi lập luận:

```text
Dấu hiệu → event/file đại diện → lớp thất bại → thay đổi cụ thể
         → dữ liệu mới → kết quả qua tải và rotation đại diện
```

### 9.1. Trước thay đổi

Lưu cấu hình liên quan và bộ mẫu đã che thông tin nhạy cảm. Ghi source path, version ứng dụng, version Agent, filter pipeline, parser source, date mapping và cơ chế rotation.

Chọn tiêu chí đạt theo lỗi đang xử lý. Ví dụ:

| Vấn đề | Tiêu chí xác minh |
| --- | --- |
| Thiếu attributes | Mẫu đại diện có trường đúng tên, đúng kiểu và đúng nội dung |
| Timestamp sai | Official timestamp trùng thời điểm kỳ vọng khi quy về UTC |
| Multi-line sai | Một event logic có đủ stack trace và không ghép header event tiếp theo |
| Không đọc file mới | Agent đọc file sau rotation bằng danh tính vận hành |
| Unread bytes | Không còn cảnh báo mới dưới tải/rotation đã chọn và nguồn thử tới đủ |
| Nghi gửi trùng | Các event thử có định danh riêng không xuất hiện lặp ngoài dự kiến |

Các tiêu chí được giới hạn trong phạm vi và điều kiện thử. Nếu chỉ thử tải thấp, ghi rõ còn cần quan sát giờ cao điểm.

### 9.2. Sau thay đổi

Tạo logs mới bằng cách ứng dụng hỗ trợ trong môi trường thử hoặc phạm vi vận hành cho phép. Đặt định danh thử rõ ràng, chẳng hạn `diagnostic_id=rotation-demo-01`, để lần theo dữ liệu mà không cần dùng thông tin người dùng thật.

Theo dõi các mốc:

1. Event được ứng dụng ghi đúng format và timestamp.
2. Agent đọc đúng source, không lỗi quyền/encoding hoặc gửi dữ liệu.
3. Message trong Datadog có event boundary đúng.
4. Fields và official timestamp đúng.
5. Query, dashboard hoặc monitor phụ thuộc đọc được event mới.
6. Sau rotation, file mới tiếp tục được thu và không có dấu hiệu mất/lặp bất thường.

Không chờ một event cũ tự thay đổi sau khi sửa ingest pipeline. Đồng thời, không dùng một dòng test gửi qua API trực tiếp để chứng minh đường file tailing đã hoạt động: hai đường khác nhau.

### 9.3. Theo dõi tác động tới volume và correlation

Sửa multi-line có thể làm số events giảm trong khi tổng nội dung vẫn gần tương đương vì các dòng stack trace được ghép đúng. Sửa parser có thể làm biểu đồ duration xuất hiện trở lại mà lượng bytes ingest không thay đổi. Giữ cả ngữ nghĩa event và các phép đếm để giải thích kết quả.

Nếu log phục vụ correlation với APM, kiểm tra request/trace identifiers cần thiết vẫn được giữ đúng. Nếu pipeline đổi tên field dùng trong truy vấn hay cảnh báo, rà lại các tài nguyên liên quan trong phạm vi thay đổi. Không coi field đẹp hơn trong panel là đủ khi monitor quan trọng còn tìm tên cũ.

Sau sửa timestamp, hình dạng biểu đồ theo giờ có thể đổi. Ghi mốc cấu hình và phân biệt dữ liệu trước/sau để tránh giải thích nhầm một thay đổi processing thành biến động của ứng dụng.

## 10. Ghi hồ sơ và chuẩn bị hỗ trợ

Hồ sơ điều tra có thể theo mẫu:

```text
Triệu chứng và câu hỏi cần trả lời:
Site/org, service/env/version và nguồn file/container:
Thời gian sự cố, timezone và mốc rotation:
Phiên bản Agent và phương thức thu thập:
Mẫu raw đã che thông tin nhạy cảm:
Message/attributes/timestamp thực nhận:
Pipeline filter, parser source và thứ tự processors liên quan:
Cấu hình multi-line/encoding liên quan:
File metadata và quyền trước/sau rotation:
Agent errors, unread bytes hoặc backpressure tại cùng mốc:
Giả thuyết đã loại trừ và bằng chứng:
Thay đổi đã làm:
Kết quả logs mới và vòng rotation sau sửa:
Khoảng dữ liệu mất hoặc chưa xác minh:
Owner và bước tiếp theo:
```

Gửi kèm mẫu đủ đại diện và thời điểm chính xác khi cần đội khác hỗ trợ. Đừng chỉ gửi ảnh dashboard trống: ảnh không cho biết Agent đã đọc chưa, event có timestamp nào hoặc query đang phụ thuộc field bị lỗi.

Nếu không thể khôi phục phần logs đã mất, ghi nhận giới hạn đó cùng nguyên nhân đã xác nhận. Biện pháp phòng ngừa cần gắn với điểm hỏng: kiểm tra schema khi đổi logging, giữ timezone rõ, kiểm tra quyền qua rotation và theo dõi unread bytes thay vì chỉ nhìn Agent service còn chạy.

## 11. Bài thực hành

### 11.1. Chọn lớp điều tra cho từng dấu hiệu

| Dấu hiệu giả định | Bước đầu phù hợp |
| --- | --- |
| Message tìm được, `@duration_ms` không có | Xem raw event và đường pipeline/parser |
| Event có giờ lệch 7 tiếng | Quy về cùng UTC, kiểm tra nguồn timezone và official timestamp |
| Chỉ ngừng sau tạo file mới | So quyền, identity, path và Agent status sau rotation |
| Stack trace mỗi dòng một event | Kiểm tra framing/multi-line trước Grok |
| Có warning bytes chưa đọc sau rotation | Gắn warning với file, tải và backpressure |
| Parser test đúng nhưng event mới sai | Kiểm tra filter, source attribute và processors trong đường thật |

Với mỗi dòng, viết thêm một điều chưa thể kết luận. Chẳng hạn “chưa có duration_ms” chưa chứng minh mất logs; “Agent chạy” chưa chứng minh file mới đọc được.

### 11.2. Tạo bộ mẫu và kết quả kỳ vọng

Chuẩn bị trong môi trường học:

- Một log bình thường và một error có stack trace.
- Một mẫu timestamp có offset và một mẫu không có offset nhưng biết timezone nguồn.
- Hai format cũ/mới nếu đang thay schema.
- Một event ngay trước và một event ngay sau rotation thử.

Lập bảng expected fields, expected UTC và expected event boundaries trước khi thử parser. Nếu không có môi trường Agent, hoàn thành phần phân tích mẫu và mô tả phép thử rotation cần làm; đánh dấu chưa kiểm chứng thực tế thay vì tự điền kết quả thành công.

### 11.3. Kết quả cần bàn giao

Một kết quả đạt yêu cầu trả lời được:

1. Event bị mất tại nguồn/collection hay vẫn tồn tại nhưng sai cấu trúc/thời gian?
2. Cấu hình có hiệu lực nào gây ra hoặc liên quan đến lỗi?
3. Bằng chứng nào loại trừ các giả thuyết còn lại?
4. Sau sửa, event mới có trường và official timestamp đúng chưa?
5. Qua rotation và tải đã chọn, Agent còn đọc liên tục và không tạo trùng ngoài dự kiến không?
6. Có khoảng dữ liệu nào còn mất hoặc chưa đủ bằng chứng để xác nhận không?

Giữ kết luận đúng phạm vi đã thử. Nhờ đó, người trực có thể tiếp tục điều tra từ bằng chứng cụ thể, thay vì lặp lại việc sửa parser, giờ và rotation cùng lúc mà không biết thay đổi nào thực sự có tác dụng.