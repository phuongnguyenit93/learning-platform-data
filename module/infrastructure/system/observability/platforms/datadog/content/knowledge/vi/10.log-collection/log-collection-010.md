# Kiểm tra timestamp, mã hóa và giới hạn kích thước bản ghi

Một log không xuất hiện trong khoảng thời gian đang xem có thể đã được gán timestamp khác dự kiến. Một message có chữ lỗi có thể đến từ cách giải mã byte. Một request gửi thành công cũng có thể chứa bản ghi đã bị cắt. Ba vấn đề này cần được kiểm tra riêng trước khi kết luận Agent không thu thập được dữ liệu.

Bài này hướng dẫn xác minh thời gian chính thức của log, encoding của file và kích thước bản ghi qua các chặng. Mục tiêu là giữ được cả vị trí đúng trên timeline lẫn nội dung cần thiết cho điều tra.

## 1. Ba hợp đồng của một bản ghi log

| Hợp đồng | Câu hỏi cần trả lời | Lỗi thường thấy |
|---|---|---|
| Thời gian | Timestamp biểu diễn thời điểm nào, theo đơn vị và múi giờ nào? | Lệch nhiều giờ, log nằm ngoài cửa sổ tìm kiếm |
| Mã hóa và framing | Byte được giải mã ra ký tự và tách bản ghi như thế nào? | Chữ Việt hỏng, một event bị tách hoặc nhiều event bị ghép |
| Kích thước | Bản ghi và batch lớn bao nhiêu tại mỗi chặng? | Mất đuôi message, JSON không còn đầy đủ, payload bị từ chối |

Kiểm tra theo chuỗi:

```text
Ứng dụng
  → byte trong file hoặc stream
  → Agent giải mã và ghép bản ghi
  → payload gửi đi
  → preprocessing và pipeline
  → timestamp cùng nội dung trong Datadog
```

Đối chiếu một event có ID riêng qua các chặng. Chỉ nhìn thấy một message tương tự trên giao diện chưa đủ để biết đó là đúng bản ghi và còn nguyên nội dung.

## 2. Phân biệt thời điểm sự kiện và thời điểm nhận

Một event có thể có nhiều mốc thời gian:

| Mốc | Ý nghĩa |
|---|---|
| Event time | Lúc sự kiện xảy ra theo đồng hồ nguồn |
| Write time | Lúc logger thực sự ghi hoặc flush nội dung |
| Read time | Lúc Agent đọc bản ghi |
| Receive time | Lúc hệ thống nhận được dữ liệu |
| Official log timestamp | Thời gian Datadog dùng để đặt log lên timeline |

Ví dụ một lỗi xảy ra lúc 10:00, logger flush lúc 10:01 và dữ liệu đến lúc 10:03. Nếu timestamp chính thức là event time, hãy tìm quanh 10:00. Nếu log được gán thời gian nhận vì không có ánh xạ ngày hợp lệ, nó có thể xuất hiện quanh 10:03.

Độ trễ và timestamp sai có biểu hiện gần giống nhau nhưng cách xử lý khác. Dữ liệu đến trễ cần được theo dõi luồng gửi; dữ liệu bị gán sai giờ cần sửa nguồn thời gian hoặc parsing.

Khi điều tra, ghi lại giá trị timestamp nguyên bản trong log và thời điểm chính thức hiển thị trên Datadog. Việc trình duyệt đổi múi giờ hiển thị không đồng nghĩa dữ liệu đã bị lưu sai.

## 3. Dùng timestamp có offset hoặc UTC rõ ràng

Hai chuỗi sau biểu diễn cùng một thời điểm:

```text
2026-11-29T10:15:30.250+07:00
2026-11-29T03:15:30.250Z
```

Ký hiệu Z chỉ UTC; `+07:00` chỉ độ lệch so với UTC. Chuỗi sau không nói rõ múi giờ:

```text
2026-11-29 10:15:30.250
```

Nếu phải đọc format không có offset, parser cần một timezone được xác định trong hợp đồng. Không mặc định timezone của host, ứng dụng, pipeline và người xem giao diện đều giống nhau.

Các mốc trong ví dụ chỉ dùng để giải thích. Khi phát log lab, sinh timestamp mới tại thời điểm thử để tránh dữ liệu cũ nằm ngoài giới hạn intake hoặc phạm vi tìm kiếm.

Đồng hồ nguồn cũng cần đáng tin. Nếu một máy chạy nhanh hơn vài phút, các log từ cùng request có thể trông như sai thứ tự giữa service. Giữ request/trace ID và sequence khi phù hợp để hỗ trợ đối chiếu, thay vì chỉ dựa vào sắp xếp theo timestamp.

## 4. Epoch giây và epoch mili giây không thể dùng thay nhau

Một số nguồn ghi epoch theo giây, một số theo mili giây hoặc đơn vị nhỏ hơn. Nếu một parser mong mili giây nhưng nhận giây, giá trị có thể bị diễn giải thành một thời điểm rất xa hiện tại.

| Dạng | Đơn vị | Điều cần xác minh |
|---|---|---|
| Epoch seconds | Giây từ mốc epoch | Parser có nhận đúng đơn vị không |
| Epoch milliseconds | Mili giây từ mốc epoch | Có bị nhân hoặc chia thêm 1.000 không |
| Epoch microseconds/nanoseconds | Đơn vị nhỏ hơn mili giây | Có bước chuyển đổi được định nghĩa không |
| Chuỗi ngày giờ | Theo format | Có offset, precision và locale rõ không |

Số chữ số giúp nhận ra sai lệch thường gặp nhưng không thay thế hợp đồng. Đọc tài liệu nguồn và thử parse một giá trị đã biết trước.

Date Remapper của Datadog nhận các format được hỗ trợ như ISO 8601, epoch mili giây và RFC3164. Với format khác, có thể cần parser chuyển sang một thuộc tính thời gian phù hợp trước khi remap. [Log Date Remapper](https://docs.datadoghq.com/logs/log_configuration/processors/log_date_remapper/).

Không chữa lỗi bằng cách cộng hoặc trừ bảy giờ một cách cố định nếu nguyên nhân thực sự là đơn vị epoch. Giải thích được cả giá trị nguồn lẫn kết quả sau parse trước khi sửa pipeline.

## 5. Xác định trường nào là timestamp chính thức

JSON preprocessing có thể nhận một số tên thời gian phổ biến như timestamp, date hoặc eventTime. Một trường tùy chỉnh không tự trở thành official timestamp chỉ vì nó chứa chuỗi ngày hợp lệ.

Ví dụ:

```json
{
  "event_time": "2026-11-29T10:15:30.250+07:00",
  "message": "Checkout request timed out",
  "status": "error",
  "lab_run": "timestamp-01",
  "record_id": "event-001"
}
```

Nếu hợp đồng dùng event_time, cấu hình Date Remapper tương ứng trong pipeline phù hợp:

```json
{
  "type": "date-remapper",
  "name": "Use application event time",
  "is_enabled": true,
  "sources": ["event_time"]
}
```

Đây là mô tả processor trong pipeline, không phải phần tử đặt trực tiếp dưới `logs:` của Agent.

Nếu không có timestamp được nhận diện và không có ánh xạ ngày, Datadog có thể dùng thời gian nhận. Việc thấy trường event_time trong chi tiết log chưa đủ chứng minh timeline đang dùng nó.

Kiểm tra theo thứ tự: JSON được parse chưa, thuộc tính nguồn có đúng kiểu và format không, log có khớp pipeline không, Date Remapper nào được áp dụng và giá trị chính thức sau xử lý là gì. [Pipelines và JSON preprocessing](https://docs.datadoghq.com/logs/log_configuration/pipelines/).

Đừng mặc định mọi remapper đều có cùng quy tắc ưu tiên. Khi có nhiều Date Remapper, đọc thứ tự xử lý và tài liệu phiên bản hiện hành, rồi dùng log mẫu để xác nhận.

## 6. Timestamp nằm ngoài khoảng chấp nhận

Định dạng đúng vẫn có thể chứa thời gian không hợp lệ cho luồng intake thông thường. Tài liệu Date Remapper nêu log có thể được gửi với thời gian tối đa 18 giờ trong quá khứ và hai giờ trong tương lai.

Khi replay một file cũ nhiều ngày, sửa start_position để đọc được file chưa đủ làm dữ liệu hợp lệ với điều kiện thời gian. Cần một kế hoạch replay phù hợp, thay vì đổi timestamp hàng loạt để giả làm sự kiện mới.

Ba phép kiểm tra quan trọng:

1. Event có phải thời gian hiện tại hoặc khoảng dự kiến không?
2. Timezone và đơn vị sau parse có đúng không?
3. Log có nằm trong khoảng được intake hỗ trợ cho cách gửi đang dùng không?

Nếu muốn giữ thời gian gốc phục vụ điều tra, lưu nó thành thuộc tính riêng theo thiết kế. Không âm thầm thay event time bằng thời gian hiện tại rồi tiếp tục dùng dữ liệu đó như lịch sử nguyên bản.

Sự tồn tại của dữ liệu trong file cũng không chứng minh request gửi đã được chấp nhận. Xem log Agent, kết quả gửi và điều kiện tiếp nhận khi dữ liệu vắng mặt.

## 7. Parse format tùy chỉnh trước khi remap

Một log text có thể có dạng:

```text
29/11/2026 10:15:30.250 ERROR checkout timed out
```

Format này không nói rõ timezone và có quy ước ngày/tháng cần thống nhất. Parser phải biết format trước khi biến nó thành thời gian chuẩn.

Grok hỗ trợ date matcher với pattern và timezone. Một quy tắc minh họa cho format trên:

```text
checkout_rule %{date("dd/MM/yyyy HH:mm:ss.SSS","Asia/Ho_Chi_Minh"):event_time} %{word:severity} %{data:message}
```

Sau đó dùng event_time làm nguồn Date Remapper trong pipeline lab tương ứng. Hãy kiểm tra rule với mẫu thật, gồm log có và không có phần mili giây, trước khi áp dụng rộng.

Parser và Date Remapper là hai bước khác nhau: parser trích xuất/chuyển đổi giá trị; remapper chọn giá trị làm timestamp chính thức. [Parsing Dates](https://docs.datadoghq.com/logs/log_configuration/parsing/#parsing-dates).

Không dùng một pattern quá rộng để “parse được mọi thứ” nếu nó có thể nhận nhầm ngày/tháng. Một kết quả parse thành công về cú pháp nhưng sai tháng thường khó phát hiện hơn một lỗi rõ ràng.

## 8. Encoding là cách biến byte thành ký tự

Một file text không chỉ có chữ; trên đĩa nó chứa byte. Cùng một dãy byte có thể hiển thị khác nhau nếu decoder dùng sai encoding.

Các biểu hiện thường gặp:

| Biểu hiện | Giả thuyết |
|---|---|
| Tiếng Việt thành ký tự lạ | Dữ liệu UTF-8 bị giải mã bằng cách khác hoặc đã hỏng ở nguồn |
| Xen kẽ ký tự NUL | Có thể đọc UTF-16 như một dạng byte đơn |
| Một số ký tự thành dấu hỏi hoặc ký tự thay thế | Một chặng không biểu diễn/giải mã được ký tự |
| JSON không parse dù nhìn gần đúng | Byte không hợp lệ, BOM hoặc framing không như dự kiến |
| Chỉ hỏng sau đổi cấu hình | Encoding mới không khớp file đang tail hoặc offset hiện có |

Agent mặc định giả định UTF-8. Với nguồn `type: file`, cấu hình encoding hỗ trợ có thể gồm utf-16-le, utf-16-be và shift-jis theo phiên bản. Một tên encoding không được hỗ trợ có thể bị bỏ qua thay vì tạo bộ chuyển đổi mong muốn. [Advanced Log Collection: Encodings](https://docs.datadoghq.com/agent/logs/advanced_log_collection/#log-file-encodings).

Ví dụ một ứng dụng Windows thực sự ghi UTF-16 little-endian:

```yaml
logs:
  - type: file
    path: 'C:\Logs\checkout\app.log'
    service: checkout-api
    source: checkout
    encoding: utf-16-le
    tags:
      - env:lab
```

Không chọn encoding theo hệ điều hành một cách máy móc. Ứng dụng chạy Windows vẫn có thể ghi UTF-8; ứng dụng chạy Linux vẫn có thể tạo file theo encoding khác.

## 9. Đo byte và thử ký tự đại diện

Một dòng ASCII đơn giản có thể đi qua dù encoding sai với tiếng Việt. Dùng mẫu có dấu và ký tự ngoài ASCII:

```text
Thanh toán thất bại – mã thử nghiệm ✓
```

Kiểm tra cùng chuỗi ở ba nơi:

- Nội dung do ứng dụng tạo trước khi ghi.
- File được đọc bằng encoding nguồn đã xác định.
- Message trong Datadog sau xử lý.

BOM có thể giúp nhận diện một số file, nhưng không phải mọi file UTF-8 đều có BOM và không phải mọi công cụ đều báo encoding chắc chắn. Kết hợp cấu hình logger, kiểm tra byte đầu và mẫu ký tự thực tế.

Khi đổi encoding của một file Agent đã theo dõi, offset cũ tính theo byte có thể không nằm đúng ranh giới ký tự trong nội dung mới. Thay đổi cần đi cùng rotation hoặc một file mới có hợp đồng rõ, rồi kiểm chứng tiếp tục đọc. Không chỉ sửa một khóa và suy ra toàn bộ phần còn lại sẽ được giải mã đúng.

Hãy chuẩn hóa encoding tại ứng dụng khi có thể. Một pipeline parse JSON ở phía đích không phải công cụ tổng quát để khôi phục byte đã bị giải mã sai và thay thế ký tự ở chặng trước.

## 10. Framing: một dòng không luôn là một event

Agent cần biết bản ghi kết thúc ở đâu. Với JSON một dòng, newline là ranh giới đơn giản và dễ kiểm tra. Nếu ứng dụng ghi một dòng chưa có newline, Agent có thể còn chờ thay vì gửi ngay. [Host Agent Log Collection](https://docs.datadoghq.com/agent/logs/).

Một JSON event nên giữ các xuống dòng trong nội dung dưới dạng escape phù hợp nếu format yêu cầu một event trên một dòng. Pretty-print JSON nhiều dòng và stack trace text cần cơ chế ghép bản ghi được thiết kế rõ.

Có hai lỗi ngược nhau:

| Lỗi | Hệ quả |
|---|---|
| Một event bị tách thành nhiều log | Mất liên hệ giữa message đầu và stack trace |
| Nhiều event bị ghép thành một log | Timestamp, severity và kích thước bản ghi không còn đúng từng sự kiện |

Một pattern multiline sai có thể gom nhiều event thành bản ghi quá lớn. Trước khi tăng giới hạn kích thước, kiểm tra xem log dài là do ứng dụng phát nội dung lớn hay do collector ghép nhầm.

Các thiết lập tự nhận diện multiline và mặc định có thể khác theo Agent. Ghi phiên bản và cấu hình hiệu lực trong báo cáo thử, thay vì suy ra từ một hướng dẫn của phiên bản khác.

## 11. Giới hạn kích thước có nhiều tầng

Đừng dùng một con số “giới hạn log” duy nhất cho mọi chặng.

| Tầng | Loại giới hạn |
|---|---|
| Logger ứng dụng | Message, stack trace hoặc payload bị giới hạn từ lúc tạo |
| File hoặc runtime container | Chia dòng, buffer và cơ chế lưu của runtime |
| Agent decoder/multiline | Kích thước bản ghi và bộ đệm xử lý |
| Agent transport | Kích thước log và batch gửi đi |
| Proxy/gateway | Giới hạn body và thời gian request |
| Datadog HTTP intake | Giới hạn bản ghi, payload và số phần tử |

Tài liệu Agent HTTPS transport mô tả giới hạn batch 1 MB, một log 900 kB và tối đa 1.000 log trong batch. Đây là thông tin của tuyến Agent được mô tả, không phải con số để áp dụng cho mọi SDK hoặc forwarder. [Agent Transport for Logs](https://docs.datadoghq.com/agent/logs/log_transport/).

Với HTTP Logs API trực tiếp, tài liệu nêu payload tối đa 5 MB khi chưa nén, một log 1 MB và tối đa 1.000 phần tử trong mảng. Log quá lớn có thể được nhận rồi cắt trong khi API vẫn trả thành công; batch quá lớn có thể bị từ chối. [Send Logs API](https://docs.datadoghq.com/api/latest/logs/send-logs/).

Không lấy giới hạn API trực tiếp làm bằng chứng rằng Agent hoặc proxy trước nó sẽ giữ nguyên bản ghi có cùng kích thước. Luôn tìm chặng có giới hạn nhỏ nhất hoặc hành vi cắt sớm nhất.

## 12. Kích thước ký tự khác kích thước byte

Một message có nhiều chữ Việt hoặc emoji có thể dùng nhiều byte hơn số ký tự hiển thị. JSON escaping và metadata cũng làm payload tăng.

Ví dụ PowerShell để đo một chuỗi JSON đã serialize, không gửi dữ liệu:

```powershell
$entry = [ordered]@{
    message = 'Thanh toán thất bại – mã thử nghiệm ✓'
    lab_run = 'encoding-size-01'
    record_id = 'event-001'
}

$jsonLine = $entry | ConvertTo-Json -Compress
$utf8ByteCount = [System.Text.Encoding]::UTF8.GetByteCount($jsonLine)
$utf8ByteCount
```

Giá trị đo là số byte UTF-8 của chuỗi này. Nếu thêm newline hoặc các trường khác trước khi gửi, kích thước bản ghi thay đổi. Nếu tuyến thu thập thêm metadata, payload vận chuyển còn có thể khác số byte ứng dụng vừa đo.

Nén giúp giảm byte truyền nhưng giới hạn uncompressed không tự biến mất. Một payload nén nhỏ không bảo đảm payload sau giải nén nằm trong điều kiện intake.

Đặt mục tiêu kích thước vận hành nhỏ hơn giới hạn kỹ thuật để có khoảng cho metadata và biến động. Khi cần đính kèm dữ liệu lớn, ghi ID tham chiếu, tóm tắt hoặc các phần có cấu trúc theo thiết kế, thay vì nhét toàn bộ payload lớn vào mỗi sự kiện.

## 13. Phát hiện bản ghi bị cắt bằng marker

Một test record có thể có:

```json
{
  "lab_run": "record-size-01",
  "record_id": "large-001",
  "begin_marker": "BEGIN_large_001",
  "message": "nội dung thử nghiệm có kích thước kiểm soát được",
  "end_marker": "END_large_001"
}
```

Đặt marker đầu/cuối và ID riêng, rồi tạo các kích thước tăng dần trong môi trường lab. Đừng dùng payload sản phẩm hoặc dữ liệu nhạy cảm để thử giới hạn.

Đối chiếu:

| Bằng chứng | Nó giúp xác định gì? |
|---|---|
| File nguồn có đủ end marker | Ứng dụng đã ghi đủ nội dung |
| Agent log hoặc tag báo truncated | Có cắt tại chặng xử lý tương ứng |
| Datadog có record_id nhưng thiếu đuôi | Bản ghi đã đến một phần hoặc parsing mất trường |
| Request trả 2xx | Chặng HTTP nhận request theo hợp đồng, chưa chứng minh nguyên vẹn |
| Hash hoặc độ dài do nguồn ghi kèm | Có thêm dữ liệu đối chiếu nội dung đã serialize |

Nếu JSON bị cắt, parser có thể không tạo được các thuộc tính ở phần sau. Tìm marker trong message và xem nội dung thực tế, thay vì chỉ kết luận từ việc một facet không xuất hiện.

Agent có tùy chọn gắn tag về truncation và multiline:

```yaml
logs_config:
  tag_truncated_logs: true
  tag_multi_line_logs: true
```

Kiểm tra khả năng hỗ trợ trên Agent đang dùng và xem giá trị tag thực tế. Tag truncated có thể chỉ ra cắt single-line hoặc multiline; nó không nói rằng file trên đĩa đã bị truncate. [Automatic Multi-line Detection: Monitoring](https://docs.datadoghq.com/agent/logs/auto_multiline_detection/#monitoring-and-debugging).

## 14. Phân biệt giới hạn bản ghi với lỗi batch

Giả sử có nhiều log nhỏ, mỗi log hợp lệ, nhưng tổng payload vượt giới hạn request. Giảm kích thước mỗi message có thể không phải cách duy nhất; cần kiểm tra batching của thành phần gửi.

Ngược lại, một log đơn quá lớn không được sửa chỉ bằng cách giảm số log trong batch. Nó vẫn có thể bị cắt hoặc từ chối theo giới hạn một bản ghi.

Với lỗi 413, xem request nào bị chặng nào trả lại. Một proxy của tổ chức có thể đặt giới hạn thấp hơn intake. Với phản hồi thành công nhưng nội dung thiếu, điều tra truncation tại logger, runtime, Agent và intake.

Không retry vô hạn cùng một batch chắc chắn vượt giới hạn. Cần sửa cách đóng batch hoặc nội dung theo hợp đồng gửi. Chú ý rằng retry có thể tạo trùng nếu hệ thống không có cơ chế xác định kết quả từng lần gửi.

Một thay đổi giới hạn Agent có thể làm tăng mức dùng bộ nhớ hoặc kích thước payload, đồng thời vẫn không vượt được giới hạn phía sau. Tối ưu cần dựa trên kích thước thật và chặng gây vấn đề, không chỉ tăng mọi buffer.

## 15. Quy trình kiểm tra một event

1. **Gắn ID thử.** Dùng lab_run và record_id để tìm đúng sự kiện.
2. **Giữ mẫu nguồn.** Ghi nội dung, encoding và kích thước byte đã serialize.
3. **Xác minh framing.** Một event có đúng ranh giới và newline không?
4. **Xác minh thời gian.** Đọc trường nguồn, đơn vị, timezone và thời gian chính thức.
5. **Đọc trạng thái thu thập.** Agent có tail đúng file và gửi đúng tuyến không?
6. **Xem preprocessing/pipeline.** Trường nào được parse, remap hoặc thay đổi?
7. **Tìm theo ID.** Dùng time range có tính đến event time và thời gian nhận.
8. **Đối chiếu nội dung.** Kiểm tra tiếng Việt, marker đầu/cuối và thuộc tính sau xử lý.
9. **Ghi giới hạn từng chặng.** Nêu phiên bản, cấu hình hiệu lực và số byte ở chặng có thể đo.
10. **Thử lại bằng lô mới.** Sau khi sửa, phát record_id mới để phân biệt với bản cũ.

Truy vấn lab:

```text
service:checkout-api env:lab @lab_run:encoding-size-01
```

Nếu tìm không ra, mở rộng khoảng thời gian có lý do dựa trên timestamp gốc, kiểm tra scope và tuyến indexing. Không mặc định mọi trường hợp vắng mặt đều là lỗi timestamp.

## 16. Bài thực hành

Tạo một nguồn file lab với UTF-8 rõ ràng và JSON một dòng. Mỗi bài dùng một lab_run riêng.

| Bài thử | Nội dung | Kết quả cần giải thích |
|---|---|---|
| Timestamp có offset | Cùng một thời điểm dưới UTC và +07:00 | Official timestamp tương ứng cùng thời điểm |
| Trường thời gian tùy chỉnh | event_time được remap | Timeline dùng thời gian sự kiện |
| Epoch khác đơn vị | Chỉ thử trong parser preview với giá trị đã biết | Nhận ra sai giây/mili giây |
| Ký tự ngoài ASCII | Tiếng Việt, dấu dài, ký tự kiểm tra | Nội dung giữ nguyên qua các chặng |
| Encoding file khác | File mới theo một encoding được hỗ trợ | Decoder phù hợp, không đổi lẫn trong cùng file |
| Framing | JSON một dòng và một mẫu multiline riêng | Số event đúng, không ghép nhầm |
| Kích thước tăng dần | Bản ghi có marker đầu/cuối | Xác định chặng cắt hoặc từ chối |
| Batch | Nhiều bản ghi nhỏ trong giới hạn thử | Phân biệt giới hạn log và giới hạn request |

Dùng preview cho các timestamp cố tình sai hoặc quá cũ; không cần gửi chúng vào luồng sản phẩm để chứng minh parser. Với bài kích thước, tăng có kiểm soát và dừng khi đã xác định được hành vi cần học.

Báo cáo nên ghi: mẫu nguồn, bytes, encoding, timestamp gốc, timezone, official timestamp, record_id, marker còn/mất, trạng thái gửi và chặng nghi ngờ. Một log “hiển thị được” chỉ là một phần của tiêu chí; cần xác nhận đúng thời gian và nguyên vẹn nội dung mong đợi.

## 17. Câu hỏi tự kiểm tra

- Event time khác thời gian nhận như thế nào?
- Vì sao log có thể được gửi ngay nhưng nằm ngoài last 15 minutes?
- ISO 8601 có offset giúp loại bỏ sự mơ hồ nào?
- Sai epoch giây và mili giây khác sai timezone ra sao?
- Trường event_time đã parse có tự trở thành official timestamp không?
- Vì sao đổi encoding của file đang tail cần xét offset?
- Ký tự NUL và chữ Việt hỏng gợi ý kiểm tra những chặng nào?
- Một request trả 2xx đã chứng minh log không bị cắt chưa?
- Giới hạn một log khác giới hạn batch như thế nào?
- Vì sao một payload nén nhỏ vẫn có thể vượt giới hạn uncompressed?
- Marker đầu/cuối giúp phân biệt trường hợp nào với lỗi hiển thị?
- Truncate message khác truncate file ở đâu?

Một bản ghi đáng tin cần được giải mã đúng, có thời gian chính thức đúng ý nghĩa và giữ được nội dung cần thiết qua toàn bộ tuyến thu thập.