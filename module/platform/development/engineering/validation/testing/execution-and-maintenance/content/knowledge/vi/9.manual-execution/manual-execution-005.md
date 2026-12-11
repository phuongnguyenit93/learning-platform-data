# Thu thập ảnh, video, log và thời điểm xảy ra lỗi

Khi thực hiện kiểm thử thủ công, một mô tả như “màn hình bị lỗi” hoặc “thanh toán không thành công” thường chưa đủ để nhóm phát triển tái hiện và xác định nguyên nhân. Bằng chứng cần cho thấy **điều gì đã xảy ra, xảy ra ở đâu, vào thời điểm nào, trong điều kiện nào và kết quả thực tế khác kết quả mong đợi ra sao**. Ảnh chụp, video, log và mốc thời gian bổ sung cho nhau: ảnh ghi lại trạng thái tại một thời điểm, video thể hiện chuỗi thao tác, log ghi sự kiện kỹ thuật và timestamp giúp ghép các nguồn bằng chứng thành một dòng thời gian.

Thu thập bằng chứng là một phần của thực thi test và quản lý defect. Người kiểm thử cần chuẩn bị cách ghi nhận trước khi chạy, chụp hoặc quay đúng thời điểm, lưu log liên quan, ghi mốc thời gian có múi giờ và liên kết mọi artifact với test case, lần chạy và defect. Bằng chứng phải đủ rõ để người khác hiểu và kiểm tra lại, đồng thời được xử lý theo quy định bảo vệ dữ liệu và bảo mật của môi trường.

## 1. Mục tiêu và nguyên tắc thu thập bằng chứng

Bằng chứng kiểm thử (test evidence) là thông tin được lưu lại để hỗ trợ kết luận về kết quả thực thi. Bằng chứng có thể đến từ giao diện, trình duyệt, thiết bị, ứng dụng, service, database, CI runner hoặc hệ thống quan sát.

Một bộ bằng chứng hữu ích cần đáp ứng các nguyên tắc sau:

- **Liên quan:** trực tiếp hỗ trợ mô tả lỗi hoặc xác minh kết quả mong đợi.
- **Đúng ngữ cảnh:** thể hiện phiên bản, môi trường, dữ liệu và điều kiện của lần chạy gây lỗi.
- **Có thời điểm:** ghi được lúc thao tác và lúc lỗi xuất hiện, kèm múi giờ hoặc quy ước thời gian rõ ràng.
- **Có thể đối chiếu:** liên kết được screenshot, video, log và test case qua run ID, test ID, correlation ID hoặc timestamp.
- **Toàn vẹn:** giữ nguyên artifact gốc, tránh chỉnh sửa làm thay đổi ý nghĩa bằng chứng; mọi bản che thông tin cần được nhận diện là bản đã xử lý.
- **Có thể truy cập:** đặt ở nơi nhóm có quyền xem, với tên file và đường dẫn dễ tìm.
- **An toàn:** không làm lộ mật khẩu, token, dữ liệu cá nhân hoặc thông tin nhạy cảm không cần thiết.

Không cần thu thập mọi thứ trong mọi lần chạy. Hãy chọn loại bằng chứng theo bản chất lỗi. Một lỗi căn chỉnh giao diện có thể cần screenshot; lỗi chỉ xuất hiện sau nhiều bước cần video; lỗi API hoặc xử lý nền cần log và correlation ID; lỗi phụ thuộc thời gian cần timestamp chính xác cùng log liên quan.

## 2. Chuẩn bị trước khi thực thi test

Nếu đợi đến khi lỗi xuất hiện mới tìm cách bật recording hoặc lấy log, có thể bỏ lỡ thời điểm quan trọng. Trước khi chạy, xác định cách thu thập bằng chứng và kiểm tra công cụ có hoạt động.

Thông tin nên chuẩn bị gồm:

1. **Định danh lần chạy:** run ID, test case ID, test run hoặc session ID, defect ID nếu đã có.
2. **Phiên bản sản phẩm:** build number, commit, release hoặc phiên bản ứng dụng trên thiết bị.
3. **Môi trường:** local, integration, staging hoặc production; URL/endpoint phù hợp, region, tenant và cấu hình liên quan.
4. **Thiết bị và client:** hệ điều hành, model thiết bị nếu cần, trình duyệt và phiên bản, độ phân giải, ứng dụng và phiên bản.
5. **Dữ liệu test:** tài khoản hoặc test data ID, trạng thái ban đầu, mã đơn hàng, mã giao dịch hoặc correlation ID.
6. **Công cụ thu thập:** chức năng chụp ảnh/quay màn hình, log console, network log, log thiết bị, log ứng dụng và nơi lưu artifact.
7. **Đồng hồ hệ thống:** múi giờ, trạng thái đồng bộ thời gian và định dạng timestamp được dùng trong báo cáo.

Trước khi bắt đầu, thử chụp một ảnh hoặc tạo một log mẫu để xác nhận file có thể lưu và mở được. Nếu quay video, kiểm tra dung lượng còn trống, âm thanh có cần thiết hay không và video có ghi được toàn bộ cửa sổ hoặc thiết bị dự kiến.

### Mẫu thông tin lần chạy

| Trường | Ví dụ minh họa |
| --- | --- |
| Test ID | `PAY-UI-014` |
| Run ID | `STG-2026-12-11-042` |
| Build | `web-2.18.0+8421` |
| Environment | `staging` |
| Browser/device | `Chrome 131 / Windows 11` |
| Test data | `order-test-7f3a` |
| Expected result | Đơn hàng hiển thị trạng thái `PAID` sau callback thành công |
| Actual result | Giao diện vẫn hiển thị `PENDING` sau khi tải lại |
| Occurrence time | `2026-12-11T03:14:22.450Z` |

Các giá trị trên chỉ là ví dụ. Báo cáo thật phải dùng dữ liệu và định danh được tạo trong lần chạy thực tế.

## 3. Chụp screenshot có giá trị chẩn đoán

Screenshot lưu trạng thái giao diện tại một thời điểm. Nó đặc biệt hữu ích với lỗi hiển thị, nội dung sai, trạng thái nút, thông báo validation, bố cục, dữ liệu trên màn hình hoặc lỗi chỉ xảy ra ở một kích thước cửa sổ nhất định.

### Chụp đúng thời điểm

Khi phát hiện lỗi, hãy giữ nguyên trạng thái đủ lâu để chụp lại trước khi refresh, điều hướng sang trang khác hoặc thử thao tác sửa. Nếu lỗi xuất hiện sau một chuỗi bước, chụp trạng thái cuối cùng và, khi cần, chụp thêm trạng thái ngay trước thao tác gây lỗi.

Một screenshot tốt nên cho thấy:

- Vùng giao diện có lỗi và phần ngữ cảnh cần thiết để nhận biết màn hình.
- Nội dung hoặc trạng thái thực tế không đúng.
- Thông báo lỗi, mã lỗi hoặc trạng thái loading nếu có.
- Địa chỉ trang hoặc tên màn hình khi thông tin đó cần để định vị lỗi.
- Kích thước cửa sổ hoặc thiết bị nếu lỗi liên quan đến responsive layout.
- Mốc thời gian hoặc liên kết tới run ID trong tên file/metadata đi kèm.

Không cắt ảnh quá sát khiến mất ngữ cảnh. Nếu cần phóng to vùng lỗi để người xem dễ quan sát, giữ thêm bản screenshot toàn màn hình hoặc chỉ rõ vùng đã phóng to là bản dẫn xuất.

### Giữ nguyên bằng chứng gốc

Ảnh gốc nên được lưu nguyên trạng. Nếu cần che dữ liệu nhạy cảm, tạo một bản đã redaction để chia sẻ và giữ bản gốc trong nơi lưu được kiểm soát theo chính sách. Đánh dấu rõ bản đã che thông tin; không xóa hoặc vẽ thêm chi tiết làm thay đổi nội dung lỗi.

### Ví dụ đặt tên

```text
STG-2026-12-11-042_PAY-UI-014_20261211T031422Z_screenshot-01.png
```

Tên file nên dễ đọc, có run/test ID và thời điểm ở định dạng thống nhất. Tránh dùng tên chung như `error.png`, `final2.png` hoặc `screenshot-new.png` vì dễ ghi đè và khó truy vết.

## 4. Quay video để ghi lại chuỗi thao tác

Video phù hợp khi lỗi phụ thuộc vào thứ tự thao tác, chuyển trạng thái, timing, animation, tương tác nhiều màn hình hoặc chỉ xuất hiện thoáng qua. Video cho người xem thấy cách lỗi được kích hoạt và trạng thái ngay trước/sau lỗi.

### Nội dung nên có trong video

- Bắt đầu từ trạng thái hoặc màn hình có thể nhận diện.
- Thể hiện các bước quan trọng theo thứ tự thực hiện.
- Không tua nhanh hoặc cắt bỏ đoạn cần thiết để hiểu nguyên nhân.
- Giữ lại thời điểm lỗi xuất hiện và trạng thái sau lỗi.
- Nếu phải che dữ liệu nhạy cảm, dùng bản chia sẻ đã xử lý và ghi nhận rằng video đã được redaction.

Trước khi quay, đóng các cửa sổ hoặc tab không liên quan để tránh ghi lại thông tin ngoài phạm vi. Không hiển thị mật khẩu, token, mã xác thực một lần, dữ liệu cá nhân thật hoặc nội dung nội bộ không cần thiết. Nếu lỗi xảy ra trong một phiên đã đăng nhập, sử dụng tài khoản test có dữ liệu giả lập.

### Khi nào cần video và khi nào screenshot là đủ?

| Tình huống | Bằng chứng ưu tiên | Lý do |
| --- | --- | --- |
| Sai màu, sai vị trí hoặc thiếu nội dung | Screenshot | Trạng thái tại thời điểm lỗi là đủ để đánh giá |
| Nút bấm không phản hồi sau một chuỗi thao tác | Video và screenshot cuối | Cần biết thao tác nào đã xảy ra trước lỗi |
| Loading kéo dài hoặc spinner không kết thúc | Video, timestamp và log | Cần đo khoảng thời gian và đối chiếu sự kiện nền |
| Trạng thái thay đổi rồi tự quay lại | Video và log trạng thái | Cần ghi nhận trình tự chuyển trạng thái |
| Lỗi chỉ xảy ra không ổn định | Video nếu tái hiện được, log và timestamp mỗi attempt | Cần so sánh các lần chạy |
| API trả dữ liệu sai nhưng giao diện không thể hiện chi tiết | Network log, response và correlation ID | Screenshot không cho thấy đầy đủ response kỹ thuật |

### Quản lý dung lượng và chất lượng video

Chọn độ phân giải và tốc độ khung hình đủ để đọc nội dung và nhận biết thao tác. Không cần quay ở chất lượng cao nhất nếu video chỉ ghi một biểu mẫu đơn giản. Đảm bảo âm thanh chỉ được ghi khi cần và được phép. Với video dài, có thể tạo clip ngắn làm bản tham khảo nhưng giữ bản gốc theo chính sách retention.

## 5. Thu thập log từ đúng lớp hệ thống

Log cung cấp thông tin kỹ thuật mà screenshot hoặc video không thể hiện. Khi một thao tác trên giao diện kích hoạt nhiều thành phần, cần lấy log từ các lớp liên quan và ghép chúng bằng thời gian, request ID hoặc correlation ID.

### Các loại log thường dùng

| Nguồn log | Nội dung có thể cung cấp | Khi hữu ích |
| --- | --- | --- |
| Browser console | JavaScript exception, warning, lỗi tải tài nguyên | Lỗi giao diện, script hoặc runtime trình duyệt |
| Browser network/HAR | Request, response, status code, timing, header và payload | API lỗi, timeout, dữ liệu trả về sai |
| Mobile/device log | Crash, exception, permission, lifecycle và thông tin thiết bị | Lỗi ứng dụng di động hoặc tích hợp hệ điều hành |
| Application log | Xử lý nghiệp vụ, validation, exception và trạng thái service | Lỗi logic hoặc lỗi xử lý request |
| API gateway/load balancer log | Routing, status, upstream latency và request ID | Lỗi kết nối hoặc định tuyến |
| Database log/audit | Query lỗi, constraint, transaction và thay đổi dữ liệu được phép quan sát | Sai lệch dữ liệu hoặc transaction |
| Worker/queue log | Nhận message, retry, dead-letter và thời gian xử lý | Lỗi bất đồng bộ hoặc tác vụ nền |
| CI/test runner log | Lệnh chạy, bước test, assertion, timeout và worker state | Lỗi thực thi hoặc môi trường kiểm thử |

Không phải lúc nào người kiểm thử cũng có quyền truy cập tất cả log. Hãy thu thập những gì được phép từ client, sau đó ghi rõ nguồn log còn thiếu và nhờ owner của hệ thống truy xuất phần cần thiết theo quy trình.

### Lấy log quanh thời điểm xảy ra lỗi

Log cần bao phủ một khoảng thời gian đủ để thấy sự kiện dẫn tới lỗi và hậu quả ngay sau đó. Khoảng thời gian phụ thuộc hệ thống; có thể bắt đầu từ một vài phút trước và sau lỗi rồi thu hẹp theo timestamp hoặc correlation ID. Đừng chỉ lấy đúng một dòng exception nếu cần biết request nào đã kích hoạt nó.

Khi có thể, lưu:

- Timestamp có độ chính xác phù hợp.
- Log level và logger/service name.
- Request ID, trace ID, correlation ID hoặc event ID.
- Endpoint hoặc operation đã thực hiện.
- Status code, error code và latency.
- Component version và instance/worker ID.
- Stack trace đầy đủ trong phạm vi được phép.
- Các sự kiện liên quan trước và sau lỗi.

### HAR và network trace

HAR có thể chứa URL, header, cookie, request/response body và thông tin xác thực. Trước khi chia sẻ, cần kiểm tra và loại bỏ credential, session cookie, token hoặc dữ liệu cá nhân theo chính sách. Giữ bản gốc ở nơi có quyền truy cập phù hợp nếu cần cho điều tra; bản redacted dùng để chia sẻ rộng hơn.

Không bật logging quá chi tiết trong production nếu điều đó có thể ghi lại secret hoặc dữ liệu nhạy cảm. Nếu cần tăng log level để tái hiện lỗi, thực hiện theo quy trình vận hành và giới hạn thời gian, phạm vi.

## 6. Ghi nhận thời điểm xảy ra lỗi chính xác

Timestamp giúp ghép screenshot, video, log client, log server và sự kiện nền. Nếu các hệ thống dùng múi giờ khác nhau hoặc đồng hồ lệch, thứ tự sự kiện có thể bị hiểu sai.

### Dùng định dạng thời gian rõ ràng

Ưu tiên lưu timestamp theo ISO 8601 có múi giờ hoặc UTC, ví dụ:

```text
2026-12-11T03:14:22.450Z
```

Hậu tố `Z` biểu thị UTC. Nếu ghi giờ địa phương, phải kèm offset, ví dụ `2026-12-11T10:14:22.450+07:00`. Tránh ghi `10:14` mà không có ngày, múi giờ hoặc thông tin lần chạy.

Nên lưu cả:

- **Occurrence time:** thời điểm người kiểm thử quan sát thấy lỗi.
- **Action time:** thời điểm thao tác có khả năng kích hoạt lỗi được thực hiện.
- **Capture time:** thời điểm screenshot, video hoặc log được lưu.
- **Server event time:** timestamp từ service hoặc hệ thống xử lý liên quan.

Các mốc này có thể khác nhau. Ví dụ người kiểm thử bấm “Thanh toán” lúc 10:14:20, server nhận request lúc 03:14:20Z, callback đến lúc 03:14:22Z và người kiểm thử nhận thấy giao diện sai lúc 10:14:23 giờ địa phương. Ghi riêng từng mốc giúp xác định độ trễ và thứ tự xử lý.

### Đồng bộ đồng hồ

Máy kiểm thử, thiết bị, runner, server và database nên đồng bộ thời gian bằng cơ chế thời gian chuẩn của tổ chức, thường là NTP hoặc dịch vụ đồng bộ tương đương. Ghi nhận timezone và trạng thái đồng bộ khi lỗi có liên quan tới timing.

Trong cùng một tiến trình, monotonic clock hữu ích để đo khoảng thời gian vì không bị nhảy khi đồng hồ hệ thống được điều chỉnh. Tuy nhiên, monotonic timestamp không thể so sánh trực tiếp giữa các máy; dùng wall-clock timestamp có múi giờ để đối chiếu giữa hệ thống, và duration/monotonic time để đo elapsed time trong một nguồn.

### Độ chính xác và sai lệch thời gian

Không nên giả định mọi nguồn log đều có độ chính xác mili giây hoặc đồng hồ hoàn toàn đồng bộ. Nếu có clock skew, ghi nhận độ lệch ước tính hoặc dùng trace ID để liên kết sự kiện. Khi sắp xếp log, không chỉ dựa vào thứ tự dòng được xuất ra vì hệ thống phân tán có thể ghi log bất đồng bộ.

## 7. Lập dòng thời gian sự cố (incident timeline)

Một dòng thời gian ngắn giúp người tiếp nhận hiểu sự kiện theo thứ tự. Nó đặc biệt hữu ích khi lỗi liên quan tới nhiều bước hoặc nhiều service.

Ví dụ:

| Thời điểm (UTC) | Sự kiện | Nguồn bằng chứng |
| --- | --- | --- |
| 03:14:20.120 | Người kiểm thử nhấn nút thanh toán | Video `..._recording.mp4` |
| 03:14:20.180 | Browser gửi request tạo payment | HAR, request ID `req-81a2` |
| 03:14:20.420 | Payment service trả HTTP 202 | Application log, trace `tr-51c9` |
| 03:14:22.010 | Callback thành công được xử lý | Worker log, event `evt-771` |
| 03:14:23.450 | Giao diện vẫn hiển thị `PENDING` | Screenshot `..._screenshot-01.png` |

Các ID và thời điểm trong bảng chỉ để minh họa. Dòng thời gian thực tế phải lấy từ artifact của cùng một lần chạy. Nếu không biết một mốc chính xác, ghi rõ đó là thời gian ước tính hoặc thời điểm quan sát, không tự suy ra timestamp kỹ thuật.

## 8. Liên kết ảnh, video và log với test case và defect

Bằng chứng cần có quan hệ rõ với test case và defect. Một thư mục chứa nhiều file nhưng không có manifest hoặc mô tả sẽ khiến người nhận mất thời gian tìm kiếm và có thể nhầm artifact giữa các lần chạy.

Một cấu trúc thư mục có thể dùng:

```text
evidence/
  STG-2026-12-11-042/
    manifest.yml
    screenshots/
      PAY-UI-014_20261211T031423Z_01.png
    videos/
      PAY-UI-014_20261211T031420Z_repro.mp4
    logs/
      browser-console.log
      network-redacted.har
      payment-service.log
    timeline.md
```

Manifest nên ghi:

```yaml
run_id: STG-2026-12-11-042
test_id: PAY-UI-014
defect_id: BUG-4821
build: web-2.18.0+8421
environment: staging
timezone: UTC
artifacts:
  - path: screenshots/PAY-UI-014_20261211T031423Z_01.png
    type: screenshot
    captured_at: 2026-12-11T03:14:23.450Z
    description: Order page remains PENDING after successful callback
  - path: videos/PAY-UI-014_20261211T031420Z_repro.mp4
    type: video
    captured_at: 2026-12-11T03:14:20.000Z
    description: Manual steps from payment submission to stale status
```

Đây là schema minh họa. Dự án có thể dùng test management tool, defect tracker hoặc artifact store thay cho manifest file. Điều quan trọng là mỗi artifact có định danh, loại, thời điểm, mô tả và liên kết tới run/test/defect.

## 9. Bảo toàn tính toàn vẹn và khả năng truy vết của artifact

Sau khi thu thập, giữ nguyên file gốc và tránh ghi đè. Nếu cần chuyển định dạng, nén, cắt video hoặc redaction, tạo artifact mới và ghi liên kết tới bản nguồn.

Với quy trình yêu cầu kiểm soát chặt, có thể tính checksum như SHA-256 cho từng artifact và lưu trong manifest. Checksum giúp phát hiện file bị thay đổi sau khi thu thập; nó không tự chứng minh nội dung là đúng hoặc người tạo là ai. Khi cần xác thực nguồn, áp dụng cơ chế ký hoặc audit trail của hệ thống lưu trữ theo chính sách tổ chức.

Các biện pháp thực tế:

- Lưu file trong artifact store hoặc defect tracker có phân quyền.
- Dùng run ID và test ID trong tên file hoặc metadata.
- Không chỉnh sửa trực tiếp bản gốc sau khi upload.
- Ghi người thu thập, thời điểm thu thập và nguồn thiết bị/công cụ khi cần.
- Lưu checksum hoặc version ID nếu quy trình yêu cầu tính toàn vẹn.
- Dùng retention phù hợp; xóa theo chính sách thay vì giữ vô thời hạn.
- Kiểm tra file mở được và nội dung không bị cắt cụt sau khi upload.

## 10. Bảo vệ dữ liệu nhạy cảm khi ghi nhận bằng chứng

Screenshot, video và log có thể vô tình ghi lại dữ liệu cá nhân, thông tin khách hàng, session cookie, access token, mật khẩu, API key hoặc dữ liệu nghiệp vụ. Người kiểm thử phải xem xét nội dung trước khi chia sẻ.

Nên áp dụng các nguyên tắc:

- Dùng tài khoản và dữ liệu tổng hợp dành riêng cho kiểm thử.
- Đóng tab, cửa sổ hoặc thông báo không liên quan trước khi quay/chụp.
- Không nhập hoặc hiển thị mật khẩu, mã OTP hay secret trong video.
- Redact token, cookie, header xác thực và dữ liệu cá nhân khỏi bản chia sẻ.
- Chỉ cấp quyền truy cập artifact cho nhóm cần điều tra.
- Tuân thủ chính sách lưu trữ, retention và chuyển dữ liệu giữa môi trường.
- Nếu phát hiện secret đã bị ghi vào artifact, xử lý theo quy trình lộ lọt thông tin của tổ chức; không chỉ xóa một dòng log rồi xem như sự cố đã kết thúc.

Redaction cần được thực hiện trên bản sao. Giữ bản gốc chỉ khi được phép và ở nơi có kiểm soát truy cập thích hợp. Nếu chính sách yêu cầu không lưu dữ liệu nhạy cảm ngay từ đầu, hãy cấu hình công cụ để che hoặc loại bỏ trước khi ghi.

## 11. Quy trình thu thập bằng chứng khi thực thi thủ công

Một quy trình thực tế có thể thực hiện theo các bước sau:

1. **Đọc test case:** xác định precondition, bước thao tác, expected result và dữ liệu cần dùng.
2. **Tạo run context:** ghi run ID, test ID, build, môi trường, thiết bị/trình duyệt và dữ liệu test.
3. **Kiểm tra công cụ:** xác nhận screenshot, recording và log có thể lưu; kiểm tra dung lượng và quyền truy cập.
4. **Đồng bộ thời gian:** xác định timezone và cách ghi timestamp; ghi nhận sai lệch nếu biết.
5. **Thực hiện test:** làm theo bước đã định, ghi thời điểm của thao tác quan trọng và không thay đổi trạng thái ngoài kế hoạch.
6. **Khi phát hiện lỗi:** giữ nguyên trạng thái, ghi occurrence time, chụp screenshot và bắt đầu/dừng video phù hợp.
7. **Thu thập log:** lấy console, network, device hoặc application log quanh thời điểm lỗi; ghi correlation/request ID.
8. **Lập timeline:** ghép action time, server event time, occurrence time và capture time.
9. **Kiểm tra artifact:** mở file, xác minh nội dung, tên, dung lượng và liên kết với run/test.
10. **Tạo hoặc cập nhật defect:** mô tả expected/actual, bước tái hiện, điều kiện môi trường và danh sách evidence.
11. **Chia sẻ an toàn:** redaction bản chia sẻ, đặt quyền truy cập và giữ bản gốc theo chính sách.

Nếu lỗi không tái hiện được, vẫn lưu bằng chứng đã có và ghi rõ số lần thử, lần nào xảy ra lỗi, lần nào không, cùng điều kiện mỗi attempt. Không xóa các lần chạy không lỗi vì chúng có thể giúp xác định tính không ổn định.

## 12. Ví dụ hoàn chỉnh: giao diện không cập nhật trạng thái thanh toán

Giả sử test case yêu cầu sau khi cổng thanh toán xác nhận thành công, trang chi tiết đơn hàng phải hiển thị `PAID`. Người kiểm thử thực hiện trên staging và thấy trang vẫn hiển thị `PENDING`.

### Bằng chứng cần thu thập

| Loại | Nội dung |
| --- | --- |
| Screenshot | Trang chi tiết đơn hiển thị `PENDING`, có order reference và ngữ cảnh cần thiết |
| Video | Từ lúc nhấn thanh toán, chờ callback, tải lại trang đến khi quan sát trạng thái vẫn `PENDING` |
| Browser network | Request lấy trạng thái đơn, response body và timing; đã loại bỏ cookie/token khỏi bản chia sẻ |
| Browser console | Exception hoặc lỗi render nếu có |
| Payment service log | Nhận callback, event ID, trạng thái xử lý và correlation ID |
| Order service log | Nhận sự kiện cập nhật đơn và kết quả ghi trạng thái |
| Timeline | Thời điểm submit, callback, xử lý event, refresh và quan sát lỗi |

### Cách mô tả defect

```text
Title:
Order detail remains PENDING after successful payment callback

Environment:
Staging / build web-2.18.0+8421

Precondition:
An order is in PENDING state and the payment sandbox is available.

Steps:
1. Open the order detail page.
2. Complete the payment flow using the test payment profile.
3. Wait for the successful callback to be processed.
4. Refresh the order detail page.

Expected:
The order detail page shows PAID.

Actual:
The page continues to show PENDING.

Occurrence time:
2026-12-11T03:14:23.450Z

Evidence:
- screenshot: ..._screenshot-01.png
- video: ..._repro.mp4
- browser network: network-redacted.har
- service logs: payment-service.log, order-service.log
- correlation ID: tr-51c9
```

Nội dung trên chỉ minh họa cách trình bày; khi tạo defect thực tế, thay bằng giá trị và artifact của lần chạy đã thực hiện. Nếu log cho thấy callback đã được xử lý thành công nhưng Order service chưa cập nhật trạng thái, nhóm có thể tiếp tục điều tra luồng event. Nếu callback chưa tới, cần xem gateway simulator, network hoặc cấu hình callback. Evidence giúp khoanh vùng, nhưng kết luận nguyên nhân vẫn cần kiểm tra thêm.

## 13. Các sai lệch thường gặp

| Sai lệch | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chụp ảnh sau khi đã refresh hoặc sửa trạng thái | Mất trạng thái lỗi ban đầu | Giữ nguyên màn hình và chụp ngay khi phát hiện |
| Video không ghi được bước kích hoạt lỗi | Người khác không thể tái hiện | Bắt đầu quay trước chuỗi thao tác quan trọng |
| Log không có timezone hoặc request ID | Khó ghép sự kiện giữa client và server | Ghi UTC/offset và correlation ID |
| Chỉ gửi một dòng exception | Thiếu ngữ cảnh trước/sau lỗi | Lấy log theo khoảng thời gian và ID liên quan |
| Dùng tên file chung hoặc ghi đè | Nhầm bằng chứng giữa các lần chạy | Đặt tên theo run ID, test ID và timestamp |
| Chỉnh sửa trực tiếp artifact gốc | Giảm khả năng xác minh tính toàn vẹn | Giữ bản gốc, tạo bản redacted/dẫn xuất riêng |
| Đính kèm HAR hoặc video có token | Làm lộ thông tin xác thực | Kiểm tra và redaction trước khi chia sẻ |
| Ghi giờ địa phương không kèm múi giờ | Dòng thời gian sai lệch | Dùng ISO 8601 UTC hoặc offset rõ ràng |
| Không lưu lần chạy không tái hiện được | Mất dữ liệu để phân tích flaky behavior | Lưu cả attempt lỗi và attempt không lỗi |
| Artifact không liên kết với test/defect | Người tiếp nhận khó tìm và hiểu | Dùng manifest hoặc trường attachment có định danh |

## 14. Checklist thu thập và bàn giao evidence

Trước khi kết thúc một lần thực thi có lỗi, hãy xác nhận:

- [ ] Đã ghi test ID, run ID, build và môi trường.
- [ ] Screenshot thể hiện rõ trạng thái lỗi và đủ ngữ cảnh.
- [ ] Video ghi được chuỗi thao tác cần thiết nếu lỗi phụ thuộc trình tự hoặc timing.
- [ ] Console, network, device hoặc application log liên quan đã được lưu.
- [ ] Timestamp có ngày, múi giờ/offset và độ chính xác phù hợp.
- [ ] Action time, occurrence time và capture time được phân biệt khi cần.
- [ ] Correlation/request/event ID được ghi lại để đối chiếu log.
- [ ] Artifact mở được, không bị cắt cụt và có tên dễ truy vết.
- [ ] Bản gốc được giữ nguyên theo chính sách; bản chia sẻ đã redacted khi cần.
- [ ] Evidence được liên kết với test case và defect tương ứng.
- [ ] Expected result, actual result, steps và preconditions được ghi rõ.
- [ ] Các attempt không tái hiện được cũng được giữ nếu cần phân tích flaky behavior.

Ảnh, video, log và timestamp chỉ phát huy giá trị khi được thu thập có chủ đích và liên kết với cùng một lần chạy. Khi người kiểm thử giữ được trạng thái lỗi, ghi lại chuỗi thao tác, lấy log đúng lớp và lập dòng thời gian có múi giờ, nhóm phát triển có thể tái hiện, khoanh vùng và xác minh defect nhanh hơn. Bằng chứng đầy đủ, nguyên vẹn và được chia sẻ an toàn cũng giúp kết quả kiểm thử có thể truy vết trong suốt vòng đời xử lý lỗi.
