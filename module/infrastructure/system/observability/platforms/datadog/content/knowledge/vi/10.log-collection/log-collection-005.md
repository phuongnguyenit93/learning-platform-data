# Ghép nhiều dòng và stack trace Java tại nguồn thu thập

Một exception Java thường bắt đầu bằng một dòng log có timestamp và mức độ, tiếp theo là tên exception, các frame `at`, `Caused by`, `Suppressed` hoặc `... more`. Nếu mỗi dòng được gửi như một sự kiện riêng, người điều tra khó đọc đầy đủ ngữ cảnh và số lượng log có thể không còn phản ánh số sự kiện logic.

Multiline tại nguồn thu thập giúp Agent nhận diện ranh giới record trước khi chuyển tiếp. Mục tiêu là một sự kiện lỗi cùng stack trace tương ứng, đồng thời giữ những sự kiện kế tiếp tách biệt.

Bài học dùng quy tắc bắt đầu record dựa trên một định dạng Java cụ thể. Không có một regex duy nhất đúng cho mọi framework, timestamp hoặc kiểu output. Cần kiểm tra bằng dữ liệu đại diện của chính nguồn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt dòng vật lý với sự kiện log logic.
- Viết quy tắc multiline dựa trên dòng mở đầu record.
- Giữ các frame, `Caused by` và `Suppressed` trong cùng sự kiện.
- Nhận diện lỗi ghép nhầm khi timestamp hoặc mức log không khớp pattern.
- Phân biệt ghép multiline với parsing timestamp, severity và thuộc tính.
- Kiểm chứng số sự kiện và ranh giới bằng một fixture nhỏ.
- Đánh giá ảnh hưởng tới độ trễ, giới hạn record, chi phí và các phép đếm logs.

Chuẩn bị Agent đã bật log collection, nguồn file hoặc stream được xác định rõ, quyền đọc cùng organization và site phù hợp. Bài học không yêu cầu chạy một ứng dụng Java production hoặc gửi dữ liệu nhạy cảm.

## 2. Dòng vật lý khác sự kiện logic

Ví dụ một sự kiện lỗi:

```text
2026-02-10T09:00:00.123Z ERROR [http-worker-3] com.example.PaymentService - Payment failed
java.lang.IllegalStateException: Payment dependency failed
    at com.example.PaymentService.charge(PaymentService.java:42)
    at com.example.CheckoutService.submit(CheckoutService.java:71)
Caused by: java.net.SocketTimeoutException: Read timed out
    at com.example.GatewayClient.call(GatewayClient.java:28)
    ... 2 more
```

Có nhiều dòng vật lý nhưng cùng một sự kiện logic. Dòng đầu cung cấp thời gian, severity và nội dung. Những dòng sau bổ sung cấu trúc exception.

Khi Agent chỉ tách theo newline, từng frame có thể thành record riêng. Khi ghép quá rộng, nhiều sự kiện độc lập có thể bị nhập vào cùng record. Cả hai đều làm việc tìm kiếm và đếm sự kiện khó diễn giải.

### Multiline khác parsing

```text
Multiline:
Dòng nào thuộc cùng một record?

Parsing:
Trong record đó, trường nào là timestamp, level, logger hoặc exception?
```

Ghép đúng stack trace chưa tự bảo đảm status đã được ánh xạ thành error hoặc trace ID đã được nhận diện. Các bước xử lý nội dung cần được kiểm tra riêng.

## 3. Chọn ranh giới theo dòng bắt đầu record

Với định dạng trong bài, một record mới bắt đầu bằng:

```text
Timestamp UTC có ba chữ số mili giây
→ khoảng trắng
→ mức log
→ khoảng trắng
→ phần thông điệp còn lại.
```

Các dòng stack trace không bắt đầu theo cấu trúc này nên được xem là phần tiếp tục của record trước theo quy tắc.

Một pattern minh họa:

```regex
^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z[ \t]+(TRACE|DEBUG|INFO|WARN|ERROR|FATAL)[ \t]+
```

### Đọc pattern

| Phần | Vai trò |
| --- | --- |
| `^` | Chỉ khớp ở đầu dòng |
| Ngày và giờ có `T` | Khớp định dạng được chọn cho nguồn |
| `\.\d{3}Z` | Dấu chấm, đúng ba số mili giây và UTC `Z` |
| `[ \t]+` | Khoảng cách hoặc tab theo vị trí quy định |
| Danh sách mức log | Nhận diện cả sự kiện thành công lẫn lỗi |

Pattern cố ý cụ thể với định dạng lab. Nếu ứng dụng dùng dấu phẩy cho mili giây, offset `+07:00`, thiếu mili giây hoặc có prefix khác, cần đổi quy tắc theo dữ liệu đó.

Không chỉ khớp `ERROR`. Nếu INFO và WARN không được nhận là dòng mới, chúng có thể bị ghép vào lỗi trước đó.

## 4. Đồng bộ định dạng tại ứng dụng

Nếu kiểm soát được logging, một định dạng nhất quán làm multiline đáng tin cậy hơn.

Ví dụ một pattern Logback minh họa:

```text
%d{yyyy-MM-dd'T'HH:mm:ss.SSS'Z',UTC} %-5level [%thread] %logger{36} - %msg%n%ex
```

Đây là ví dụ cho hệ logging hỗ trợ cú pháp tương ứng, không phải cấu hình chung của mọi logger Java.

Điều cần bảo đảm:

- Timestamp và severity nằm trên dòng mở đầu sự kiện.
- Stack trace được xuất đầy đủ sau thông điệp.
- Không tự thêm cùng prefix timestamp vào từng frame nếu quy tắc dựa vào prefix đó.
- Những mức log được ứng dụng dùng đều nằm trong tập nhận diện.
- Encoding và ký tự kết thúc dòng nhất quán.

Nếu mỗi dòng stack trace đã bị một lớp khác thêm timestamp giống dòng mở đầu, quy tắc trên có thể tách chúng thành những record mới. Cần thiết kế theo định dạng thực tế tại điểm Agent đọc, không chỉ định dạng trong mã ứng dụng.

## 5. Cấu hình multiline tại nguồn file Agent

Bật pipeline logs theo cơ chế triển khai, ví dụ:

```yaml
logs_enabled: true
```

Hoặc cung cấp `DD_LOGS_ENABLED=true` cho đúng tiến trình Agent nếu triển khai dùng biến môi trường hỗ trợ.

Một nguồn file có quy tắc multiline:

```yaml
logs:
  - type: file
    path: /var/log/java-multiline-lab/app.log
    service: java-multiline-lab
    source: java
    tags:
      - env:lab
      - project:java-multiline-learning
    log_processing_rules:
      - type: multi_line
        name: java_record_starts_with_utc_timestamp
        pattern: '^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z[ \t]+(TRACE|DEBUG|INFO|WARN|ERROR|FATAL)[ \t]+'
```

Trong triển khai host, cấu hình nằm ở nguồn dưới `conf.d` phù hợp. Trong container, path phải là đường Agent nhìn thấy qua mount, không phải một đường host chưa được cung cấp.

YAML dùng dấu nháy đơn để giữ backslash của regex. Không sao chép nguyên cách escape của JSON hoặc shell vào YAML rồi mặc định chúng tương đương.

### Phạm vi quy tắc

Quy tắc áp dụng cho nguồn được khai báo. Không nên dùng một pattern Java cho cả file chứa JSON, access log và thông báo ứng dụng với nhiều format khác nhau.

Bắt đầu bằng một quy tắc ranh giới rõ ràng. Nếu có cơ chế tự động nhận multiline hoặc xử lý khác đã được bật, kiểm tra tương tác theo phiên bản thay vì chồng nhiều lựa chọn mà chưa hiểu.

## 6. Caused by, Suppressed và các frame được giữ như thế nào?

Với quy tắc bắt đầu record, không cần liệt kê mọi dạng continuation để ghép từng loại frame.

```text
Dòng khớp pattern → bắt đầu record mới.
Dòng tiếp tục không khớp → thuộc record đang được ghép theo cơ chế nguồn.
```

Vì vậy, các dòng sau có thể được giữ cùng exception:

```text
java.lang.IllegalStateException: ...
    at ...
    Suppressed: ...
        at ...
Caused by: ...
    ... 2 more
```

Cách này có ích hơn việc chỉ chọn những dòng bắt đầu bằng `at`, vì stack trace còn có tên exception, chuỗi cause, suppressed exception hoặc dòng bổ sung.

### Giới hạn của nhận diện theo pattern

Nếu một thông điệp nhiều dòng chứa một dòng tình cờ giống hệt header mới, Agent có thể tách sai. Nếu một header thực không khớp, Agent có thể ghép sai.

Regex chỉ có thể sử dụng những dấu hiệu trong stream. Nó không tự biết quan hệ exception khi dữ liệu nguồn đã mơ hồ.

## 7. Ghép multiline có thể cần thời gian chờ

Để biết record kết thúc, bộ thu nhận thường cần thấy dòng bắt đầu record tiếp theo hoặc sử dụng cơ chế xả buffer theo điều kiện được hỗ trợ.

Record cuối của một file hoặc stream ít hoạt động có thể chưa xuất hiện ngay. Hành vi timeout, giới hạn và flush phụ thuộc nguồn cùng phiên bản Agent.

Khi kiểm tra:

- Bảo đảm dòng cuối đã có newline theo thiết kế.
- Chờ theo hành vi flush phù hợp.
- Kiểm tra trạng thái nguồn và lỗi liên quan.
- Không kết luận mất log chỉ vì record cuối xuất hiện chậm hơn các record trước.

Không thêm vô số dòng giả để ép flush trong vận hành. Điều đó làm nhiễu dữ liệu và thay đổi số sự kiện. Nếu độ trễ không phù hợp, kiểm tra cơ chế và cấu hình được hỗ trợ.

## 8. Tạo fixture nhỏ với thời gian hiện tại

Chọn một file lab mà Agent đã có quyền đọc và cấu hình. Ví dụ dưới đây append tại một đường host dành riêng cho lab; thay đường đó cho đúng môi trường và ánh xạ vào path Agent đã khai báo.

```powershell
$labLogPath = 'C:\lab\java-multiline\app.log'
$baseTime = (Get-Date).ToUniversalTime()
$format = "yyyy-MM-dd'T'HH:mm:ss.fff'Z'"
$t1 = $baseTime.AddSeconds(-2).ToString($format)
$t2 = $baseTime.AddSeconds(-1).ToString($format)
$t3 = $baseTime.ToString($format)

$lines = @(
    "$t1 ERROR [lab-worker-1] com.example.PaymentService - lab_event_id=ml-error-001 payment failed"
    'java.lang.IllegalStateException: Lab payment dependency failed'
    "`tat com.example.PaymentService.charge(PaymentService.java:42)"
    "`tSuppressed: java.io.IOException: Lab cleanup failed"
    "`t`tat com.example.Resource.close(Resource.java:18)"
    'Caused by: java.net.SocketTimeoutException: Lab read timed out'
    "`tat com.example.GatewayClient.call(GatewayClient.java:28)"
    "`t... 2 more"
    "$t2 INFO [lab-worker-1] com.example.CheckoutService - lab_event_id=ml-info-001 request completed"
    "$t3 WARN [lab-worker-2] com.example.Worker - lab_event_id=ml-warn-001 retry scheduled"
)

[System.IO.File]::AppendAllText(
    $labLogPath,
    ($lines -join "`n") + "`n",
    [System.Text.UTF8Encoding]::new($false)
)
```

Thư mục cùng file cần được chuẩn bị riêng cho lab; không ghi vào log của ứng dụng thật. Trong môi trường Linux hoặc container, có thể dùng cách tạo fixture tương ứng nhưng giữ nguyên format và newline.

Dấu mốc là dữ liệu giả và hữu hạn. Không gửi credential, JDBC URL có password, token hoặc dữ liệu cá nhân trong exception thử.

### Kết quả logic mong đợi

| Record | Nội dung |
| --- | --- |
| 1 | Dòng ERROR cùng tên exception, frame, Suppressed, Caused by và phần tiếp tục |
| 2 | Dòng INFO độc lập |
| 3 | Dòng WARN độc lập |

Fixture có mười dòng vật lý và ba sự kiện logic. Record cuối có thể cần thời gian flush theo cơ chế nguồn.

## 9. Kiểm tra ở nguồn, Agent và Datadog

### Nguồn

Xác nhận file có đầy đủ dòng theo thứ tự, encoding phù hợp và newline cuối. Kiểm tra timestamp khớp pattern thực tế.

Nếu một dòng có prefix khác hoặc có khoảng trắng trước timestamp, đó là thay đổi cần được xử lý có chủ đích. Đừng sửa regex bằng một wildcard quá rộng trước khi biết dữ liệu.

### Agent

Trên triển khai phù hợp:

```bash
sudo datadog-agent status
```

Hoặc gọi lệnh tương ứng trong container. Đọc phần logs, nguồn file, lỗi cấu hình regex, quyền đọc và chuyển tiếp theo output phiên bản.

Kiểm tra pattern bằng Agent thực tế hoặc môi trường có cùng cơ chế regex. Một regex chạy được trong công cụ dùng dialect khác chưa chắc được thành phần thu thập chấp nhận. Tránh những cấu trúc regex không được engine nguồn hỗ trợ.

### Datadog

Mở đúng organization, site và khoảng thời gian. Bắt đầu với:

```text
service:java-multiline-lab env:lab
```

Tìm ba dấu mốc và mở nội dung đầy đủ:

- `ml-error-001` phải chứa toàn bộ stack trace tương ứng.
- `ml-info-001` phải là record độc lập.
- `ml-warn-001` phải là record độc lập.

Nếu một dấu mốc tìm được trong cùng record lỗi không mong muốn, đó là dấu hiệu ghép quá rộng, không phải thành công chỉ vì mọi chuỗi đều xuất hiện.

## 10. Các lỗi pattern điển hình

| Hiện tượng | Nguyên nhân cần xem xét | Hướng sửa |
| --- | --- | --- |
| INFO bị ghép vào ERROR | Pattern chỉ nhận ERROR hoặc thiếu mức khác | Nhận diện mọi header hợp lệ của nguồn |
| Nhiều ERROR bị ghép thành một | Timestamp thực không khớp format | So raw header, offset, dấu chấm/phẩy và prefix |
| Mỗi frame thành một record | Pattern khớp quá rộng hoặc lớp khác thêm header mỗi dòng | Xác định format tại điểm đọc và ranh giới thật |
| Caused by tách riêng | Quy tắc chỉ gom một số dòng continuation | Dùng ranh giới đầu record phù hợp |
| Record cuối chưa xuất hiện | Buffer chờ, newline hoặc flush | Kiểm tra cơ chế nguồn trước khi gọi là mất log |
| Agent không nhận cấu hình | YAML escape, regex không hợp lệ, mount hoặc vị trí file | Xác nhận cấu hình có hiệu lực và lỗi Agent |
| Log tới nhưng severity sai | Parsing/remapping chưa phù hợp | Kiểm tra pipeline nội dung riêng với multiline |
| Kết quả thay đổi sau đổi logging format | Pattern cũ không còn đúng hợp đồng | Kiểm tra và triển khai thay đổi cùng ứng dụng |

Không thay API key để sửa ranh giới record. Cũng không ép mọi thứ thành một thông điệp lớn để tránh frame bị tách.

## 11. Khi không thể ghép đúng chỉ bằng timestamp

### Dòng bị đan xen

Nếu nhiều tiến trình hoặc một lớp gom stream làm các dòng exception đan xen, không có một thứ tự liên tục đơn giản cho từng sự kiện. Pattern timestamp không tự khôi phục quan hệ đã mất.

Cần xem cách ứng dụng hoặc appender ghi record, nguồn bị trộn ở đâu và có thể giữ một sự kiện thành đơn vị xuất nguyên vẹn hay không.

### Nhiều định dạng trong cùng nguồn

Nếu cùng file có log Java dạng text, JSON một dòng và thông báo không timestamp, một rule đơn có thể không phân biệt đầy đủ. Tách nguồn hoặc chuẩn hóa output có thể bền vững hơn một regex ngày càng phức tạp.

### Header nằm trong nội dung

Một thông điệp có thể chứa bản sao log khác hoặc nội dung do bên ngoài cung cấp. Nếu dòng đó giống header, nó có thể bị coi là record mới.

Khi yêu cầu ranh giới chặt chẽ, ưu tiên định dạng nguồn có cấu trúc và quy ước rõ ràng. Không coi regex là khả năng hiểu ngữ nghĩa của mọi payload.

## 12. JSON một dòng là một lựa chọn cấu trúc khác

Một ứng dụng có thể ghi một JSON record trên một dòng vật lý, với stack trace chứa ký tự newline đã escape bên trong chuỗi.

Ví dụ minh họa:

```json
{"timestamp":"2026-02-10T09:00:00.123Z","level":"error","message":"Lab payment failed","error":{"stack":"java.lang.IllegalStateException: Lab failure\n\tat com.example.PaymentService.charge(PaymentService.java:42)"}}
```

Record có một dòng vật lý. Những `\n` và `\t` trong JSON là dữ liệu escape của chuỗi, không phải những dòng độc lập trong file nguồn.

Nếu JSON được pretty-print ra nhiều dòng, ranh giới lại khác. Không áp rule timestamp text trong bài vào JSON nhiều dòng mà không thiết kế lại.

Parsing thuộc tính stack và ánh xạ severity vẫn cần được kiểm tra. Một dòng JSON hợp lệ giúp ranh giới rõ hơn, nhưng không tự bảo đảm mọi trường đã có ngữ nghĩa Datadog mong muốn.

## 13. Container logs có thể có thêm lớp ranh giới

Ứng dụng có thể viết text hoặc JSON ra stdout, còn runtime container lưu theo định dạng riêng và có thể chia dữ liệu thành phần theo cơ chế của nó.

Cần phân biệt:

```text
Sự kiện ứng dụng
→ các dòng hoặc payload ứng dụng xuất
→ cách runtime ghi và chia dữ liệu
→ nguồn mà Agent thực sự đọc
→ quy tắc multiline áp dụng tại đó.
```

Một lớp ghép phần của runtime và một quy tắc ghép stack trace ứng dụng có thể là hai nhiệm vụ khác nhau. Kiểm tra cơ chế được triển khai hỗ trợ, tránh cấu hình chồng mà không biết thứ tự xử lý.

Cũng cần biết stdout và stderr hoặc nhiều nguồn có bị gom chung không. Khi thứ tự đã bị trộn, timestamp của một dòng không đủ để suy ra mọi dòng tiếp theo thuộc cùng exception.

## 14. Kích thước, độ trễ và an toàn dữ liệu

Một exception có thể rất dài. Ghép nhiều dòng làm record logic lớn hơn và có thể chạm giới hạn buffer hoặc kích thước theo pipeline.

Trước khi mở rộng, kiểm tra:

- Stack trace dài có đầy đủ hay bị cắt/chia theo cơ chế nguồn?
- Record cuối bị chờ bao lâu trong điều kiện ít log?
- Có ghép nhầm nhiều sự kiện thành record lớn không?
- Bộ nhớ và CPU của collector có chịu được phạm vi dữ liệu không?
- Có bí mật hoặc dữ liệu cá nhân trong message, cause hoặc frame bổ sung không?

Không tăng mọi giới hạn chỉ để một regex sai có thể chứa thêm dữ liệu. Sửa ranh giới trước, rồi đánh giá giới hạn đúng nhu cầu.

Exception có thể chứa URL, tham số kết nối hoặc payload nghiệp vụ. Ưu tiên hạn chế dữ liệu nhạy cảm ngay tại nguồn và kiểm tra các bước xử lý theo chính sách của tổ chức.

## 15. Ghép dòng ảnh hưởng các phép đếm và cảnh báo

Trước khi ghép, một exception có thể thành nhiều log events. Sau khi ghép đúng, nó có thể thành một event. Số bản ghi tìm kiếm hoặc metric được sinh từ logs có thể đổi dù số exception nghiệp vụ không đổi.

Vì vậy, kiểm tra:

- Monitor đang đếm record hay đếm một loại sự kiện logic?
- Bộ lọc severity có áp dụng đúng cho record ghép không?
- Metric từ logs có cần cập nhật cách diễn giải không?
- Mốc thay đổi có được ghi để đọc lịch sử không?

Số dòng giảm không tự chứng minh lỗi ứng dụng giảm. Nó có thể là kết quả ranh giới record đã thay đổi.

Chi phí logs cũng không được suy ra đơn giản từ số dòng trước và sau. Khối lượng, lưu giữ, index và mô hình sản phẩm đều cần được xem xét theo dữ liệu thực tế.

## 16. Quy trình triển khai thay đổi multiline

1. Thu một fixture đã che dữ liệu nhạy cảm gồm nhiều loại header và exception.
2. Xác định format tại đúng điểm Agent đọc.
3. Chọn pattern đầu record và kiểm tra dialect regex.
4. Thử nguồn lab với record đơn, stack trace, Caused by, Suppressed và record cuối.
5. Kiểm tra cả không tách thiếu lẫn không ghép thừa.
6. Triển khai phạm vi nhỏ và xác nhận cấu hình có hiệu lực.
7. Theo dõi record mới, độ trễ, lỗi collector và kích thước.
8. Kiểm tra dashboard, log-based metric và monitor phụ thuộc.
9. Ghi mốc thay đổi và phối hợp khi ứng dụng đổi logging format.

Dữ liệu đã gửi với ranh giới cũ không tự được viết lại bằng một rule mới. Đánh giá lịch sử theo mốc cấu hình, không xem mọi record trong cùng cửa sổ dài là cùng hợp đồng.

## 17. Mẫu ghi nhận nguồn multiline

```text
Dịch vụ / môi trường:
Nguồn file hoặc stream:
Path từ phía Agent:
Encoding và kết thúc dòng:
Logging framework / format:

Quy tắc đầu record:
Các mức log được hỗ trợ:
Các biến thể timestamp:
Caused by / Suppressed / dòng trống đã thử:
Record cuối và hành vi flush:
Giới hạn kích thước đã kiểm tra:

Số dòng fixture và số event mong đợi:
Bằng chứng tại Agent:
Bằng chứng tại Datadog:
Monitor hoặc phép đếm cần cập nhật:
Giới hạn còn tồn tại:
```

Không đưa secret hoặc stack trace thật chưa được kiểm tra vào ghi chú. Dùng fixture và dấu mốc đủ để người có quyền tái hiện.

## 18. Bài tập thực hành tư duy

Một pattern chỉ khớp `ERROR` được áp cho file có cả INFO, WARN và ERROR. Sau triển khai, một log lỗi chứa thêm hai thông báo thành công và record cuối xuất hiện chậm.

Hãy trả lời:

1. Vì sao các thông báo thành công bị ghép vào lỗi?
2. Cần xác định những biến thể header nào trước khi sửa pattern?
3. Làm sao chứng minh đã sửa cả ranh giới tách và ghép?
4. Chậm ở record cuối có những nguyên nhân nào ngoài mất dữ liệu?
5. Nếu ứng dụng bắt đầu ghi JSON một dòng, rule text cần được đánh giá lại ra sao?
6. Monitor đếm error records trước và sau có thể thay đổi thế nào?
7. Nếu stack trace bị đan xen giữa hai nguồn, regex đầu dòng có khôi phục đầy đủ không?

Bài làm đạt yêu cầu khi phân biệt ranh giới record, flush và parsing, đồng thời không dùng số event giảm làm bằng chứng lỗi ứng dụng giảm.

## 19. Tự kiểm tra

1. Dòng vật lý khác sự kiện logic như thế nào?
2. Vì sao pattern đầu record thường phù hợp hơn chỉ nhận diện frame `at`?
3. Tại sao phải nhận diện các mức log khác ERROR?
4. Multiline và parsing timestamp hoặc severity khác vai trò ra sao?
5. Những thay đổi format nào có thể làm pattern timestamp không còn khớp?
6. Vì sao record cuối có thể cần thời gian chờ?
7. JSON một dòng với newline escape khác JSON pretty-print ra nhiều dòng thế nào?
8. Những trường hợp nào regex không thể khôi phục quan hệ đã mất trong stream?
9. Ghép dòng cần được đánh giá cùng những phép đếm, giới hạn và chi phí nào?

Hãy trả lời bằng một fixture có nhiều loại sự kiện và kiểm tra nội dung đầy đủ của từng record. Ranh giới đúng giúp stack trace Java trở thành bằng chứng điều tra có ngữ cảnh, thay vì những dòng rời hoặc một khối log bị ghép lẫn.
