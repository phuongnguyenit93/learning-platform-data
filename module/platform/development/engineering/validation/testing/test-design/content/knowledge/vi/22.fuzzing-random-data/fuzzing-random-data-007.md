# Nhận diện crash, hang, lỗi tài nguyên và vi phạm bất biến

Kiểm thử theo các ví dụ đầu vào đã chọn giúp xác minh những tình huống nhóm dự đoán trước. Nhưng một chương trình còn có thể gặp dữ liệu bất thường, cấu trúc hiếm, chuỗi thao tác dài hoặc tổ hợp mà người viết test chưa nghĩ tới. Những trường hợp đó có thể làm tiến trình bị crash, không phản hồi, tiêu thụ tài nguyên quá mức hoặc tiếp tục chạy nhưng để lại trạng thái dữ liệu sai.

**Fuzzing** là kỹ thuật tự động đưa nhiều đầu vào khác nhau vào một mục tiêu kiểm thử để tìm lỗi và hành vi bất thường. Đầu vào có thể được sinh mới, biến đổi từ một tập mẫu hoặc tạo theo cấu trúc của định dạng và giao thức. Một chiến dịch fuzzing tốt không chỉ ghi nhận chương trình có dừng hay không; nó còn theo dõi thời gian phản hồi, tài nguyên sử dụng, trạng thái sau thao tác và các bất biến nghiệp vụ.

Bài học này tập trung vào cách thiết kế fuzzing để nhận diện bốn nhóm vấn đề: **crash**, **hang**, **lỗi tài nguyên** và **vi phạm bất biến**. Mục tiêu là biến quan sát thành test case có dữ liệu tái hiện, điều kiện, oracle và khả năng truy vết rõ ràng. Fuzzing cần chạy trong môi trường kiểm thử được cô lập, với giới hạn và cơ chế thu thập bằng chứng phù hợp.

## 1. Fuzzing là gì và tìm được loại lỗi nào?

Fuzzing tự động tạo hoặc biến đổi đầu vào rồi quan sát hành vi của chương trình. Đầu vào được đưa qua một điểm tiếp nhận như hàm, parser, API, dịch vụ, giao thức hoặc chuỗi thao tác. Hệ thống kiểm thử theo dõi kết quả và đánh dấu những hành vi vi phạm tiêu chí đã xác định.

Fuzzing có thể tìm:

- **Crash:** tiến trình, worker hoặc thành phần dừng bất thường; ví dụ lỗi truy cập bộ nhớ, assertion nội bộ hoặc exception không được xử lý.
- **Hang:** thao tác không hoàn tất trong giới hạn thời gian; ví dụ vòng lặp không kết thúc, deadlock hoặc chờ tài nguyên vô hạn.
- **Lỗi tài nguyên:** CPU, bộ nhớ, đĩa, file handle, thread, connection hoặc hàng đợi tăng vượt giới hạn dự kiến.
- **Vi phạm bất biến:** chương trình vẫn trả kết quả nhưng trạng thái dữ liệu không còn thỏa quy tắc; ví dụ số dư âm, số lượng đặt vượt sức chứa hoặc bản ghi bị nhân đôi.
- **Lỗi xử lý đầu vào:** parser từ chối dữ liệu hợp lệ, chấp nhận dữ liệu sai hoặc tạo kết quả không nhất quán.
- **Lỗi phục hồi:** sau một đầu vào lỗi, hệ thống không thể tiếp tục xử lý đầu vào hợp lệ tiếp theo.

Một lần chạy không crash chưa đủ để kết luận thành công. Ví dụ API trả HTTP 200 nhưng ghi hai giao dịch thanh toán cho cùng một yêu cầu; đây là vi phạm bất biến dù tiến trình vẫn hoạt động.

## 2. Phân biệt fuzzing, kiểm thử ngẫu nhiên và property-based testing

Các kỹ thuật này có phần giao nhau nhưng mục tiêu và cách đánh giá khác nhau.

| Kỹ thuật | Cách tạo đầu vào | Cách đánh giá | Mục tiêu chính |
|---|---|---|---|
| Random testing | Chọn giá trị ngẫu nhiên trong miền hoặc phân bố đã định | So sánh với oracle hoặc kiểm tra lỗi | Khám phá đầu vào đa dạng |
| Fuzzing | Sinh, biến đổi hoặc đột biến dữ liệu; có thể dùng feedback từ coverage | Theo dõi crash, timeout, sanitizer, tài nguyên và invariant | Tìm lỗi bất thường qua đầu vào khó dự đoán |
| Property-based testing | Generator mô tả miền và cấu trúc dữ liệu | Kiểm tra property, invariant hoặc quan hệ tổng quát | Xác minh quy tắc trên nhiều dữ liệu |
| Example-based testing | Người viết chọn từng trường hợp | So sánh expected result cụ thể | Bảo vệ tình huống và yêu cầu đã biết |

Fuzzing có thể dùng generator giống PBT, hoặc chỉ đột biến byte từ một corpus. PBT thường nhấn mạnh property và miền dữ liệu có ý nghĩa; fuzzing thường nhấn mạnh khả năng khám phá đầu vào, phản hồi từ chương trình và phát hiện lỗi thực thi.

Không nên coi fuzzing là cách sinh dữ liệu hoàn toàn ngẫu nhiên. Fuzzing hiệu quả thường kết hợp dữ liệu có cấu trúc, seed đại diện, mutation có định hướng, feedback và oracle rõ ràng.

## 3. Xác định mục tiêu và ranh giới kiểm thử

Trước khi tạo dữ liệu, cần xác định chính xác thành phần sẽ nhận đầu vào và những hành vi cần quan sát.

Ví dụ mục tiêu:

- Parser đọc tệp CSV hoặc JSON.
- Bộ giải mã ảnh hoặc tài liệu.
- API nhận payload tạo đơn.
- Dịch vụ xử lý message từ queue.
- Hàm tính giá, phân bổ hoặc chuyển đổi dữ liệu.
- Workflow gồm nhiều thao tác cập nhật trạng thái.

Hãy xác định:

- Điểm đầu vào và giao thức truyền dữ liệu.
- Kiểu dữ liệu, định dạng và giới hạn được hỗ trợ.
- Các dependency có tham gia vào lần chạy hay không.
- Trạng thái ban đầu cần thiết.
- Những tác động phụ có thể xảy ra.
- Tiến trình hoặc thành phần nào được theo dõi.
- Tiêu chí pass/fail và giới hạn thời gian, tài nguyên.

### 3.1. Chọn mục tiêu có giá trị

Ưu tiên những điểm nhận dữ liệu phức tạp hoặc ảnh hưởng đến trạng thái quan trọng:

- Parser và bộ chuyển đổi định dạng.
- Ranh giới giữa client và server.
- API có nhiều trường tùy chọn hoặc ràng buộc liên trường.
- Thành phần xử lý file, nén, mã hóa hoặc dữ liệu nhị phân.
- Worker xử lý message có thể lặp hoặc đến sai thứ tự.
- Luồng cập nhật số dư, tồn kho, đặt chỗ hoặc quyền truy cập.

Không cần fuzz mọi hàm trong hệ thống. Chọn mục tiêu theo rủi ro, mức độ phức tạp, lịch sử lỗi và khả năng quan sát.

### 3.2. Xác định hợp đồng đầu vào

Fuzzing cần biết đâu là dữ liệu hợp lệ, dữ liệu không hợp lệ và giới hạn được hỗ trợ. Hợp đồng có thể đến từ:

- Schema hoặc API specification.
- Grammar của định dạng.
- Quy tắc nghiệp vụ.
- Giới hạn kích thước, độ dài, số lượng và độ sâu.
- State model và các chuyển trạng thái hợp lệ.

Nếu hợp đồng chưa rõ, cần tách phát hiện về hành vi chưa xác định khỏi lỗi đã xác nhận. Không nên đánh dấu mọi đầu vào bị từ chối là defect; từ chối có thể là phản hồi đúng cho dữ liệu ngoài miền.

## 4. Các chiến lược tạo dữ liệu fuzzing

Không có một cách sinh dữ liệu phù hợp cho mọi mục tiêu. Chọn chiến lược theo cấu trúc đầu vào, khả năng feedback và mục tiêu tìm lỗi.

### 4.1. Generation-based fuzzing

Generation-based fuzzing tạo đầu vào mới theo một mô hình hoặc grammar đã định nghĩa.

Ví dụ với payload tạo đơn:

- Sinh mã sản phẩm thuộc tập hợp lệ.
- Sinh số lượng trong và ngoài giới hạn.
- Sinh địa chỉ có trường bắt buộc và tùy chọn.
- Sinh mã giảm giá có trạng thái khác nhau.
- Sinh các quan hệ hợp lệ hoặc cố ý vi phạm giữa trường.

Ưu điểm:

- Có thể tạo dữ liệu có cấu trúc và gần với dữ liệu thực.
- Dễ kiểm soát miền, lớp tương đương và ràng buộc.
- Có thể tạo cả trường hợp hợp lệ và không hợp lệ.

Giới hạn:

- Generator có thể bỏ sót cấu trúc chưa được mô hình hóa.
- Nếu grammar quá chặt, dữ liệu hiếm hoặc lỗi parser có thể không xuất hiện.
- Generator sai có thể tạo ra lượng lớn dữ liệu vô nghĩa.

### 4.2. Mutation-based fuzzing

Mutation-based fuzzing bắt đầu từ một tập đầu vào mẫu (corpus), sau đó biến đổi các mẫu để tạo trường hợp mới.

Các biến đổi có thể gồm:

- Thay đổi một hoặc nhiều byte.
- Thêm hoặc xóa đoạn dữ liệu.
- Thay đổi độ dài, thứ tự hoặc giá trị trường.
- Lặp một phần dữ liệu.
- Thay đổi dấu phân cách hoặc ký tự mã hóa.
- Cắt ngắn dữ liệu tại các vị trí khác nhau.
- Biến đổi giá trị số quanh giới hạn.

Ưu điểm là có thể giữ lại cấu trúc hữu ích từ seed ban đầu. Hạn chế là mutation ngẫu nhiên có thể phá cấu trúc quá sớm khiến parser từ chối ngay ở bước đầu và không đi sâu vào logic.

### 4.3. Coverage-guided fuzzing

Coverage-guided fuzzing dùng phản hồi như nhánh code hoặc đường thực thi mới để quyết định giữ lại hoặc ưu tiên một đầu vào.

Quy trình khái quát:

1. Chạy một đầu vào trong harness.
2. Thu thập tín hiệu coverage.
3. Nếu đầu vào mở rộng đường thực thi hoặc tạo tín hiệu hữu ích, giữ lại trong corpus.
4. Tiếp tục biến đổi các đầu vào có giá trị.
5. Lưu trường hợp gây crash hoặc vi phạm oracle.

Coverage giúp bộ fuzzing khám phá nhiều nhánh hơn, nhưng coverage cao không chứng minh hệ thống đúng. Cần kết hợp sanitizer, timeout, resource monitor và invariant.

### 4.4. Grammar-based fuzzing

Grammar-based fuzzing tạo dữ liệu theo cấu trúc cú pháp của một định dạng hoặc giao thức.

Ví dụ với JSON:

- Object chứa key-value.
- Array chứa nhiều phần tử.
- String có escape sequence.
- Number ở các dạng được hỗ trợ.
- Null và boolean.
- Cấu trúc lồng nhau với độ sâu khác nhau.

Có thể sinh tài liệu đúng cú pháp để kiểm tra logic sâu, rồi tạo biến thể sai cú pháp để kiểm tra parser và validation. Hai nhóm cần được phân biệt vì expected behavior khác nhau.

### 4.5. Protocol và stateful fuzzing

Một giao thức có thể yêu cầu nhiều thông điệp theo thứ tự. Stateful fuzzing tạo chuỗi thao tác, ví dụ:

1. Kết nối.
2. Xác thực.
3. Gửi yêu cầu.
4. Nhận phản hồi.
5. Gửi lại yêu cầu.
6. Ngắt kết nối.

Có thể biến đổi thứ tự, lặp thông điệp, bỏ bước hoặc gửi dữ liệu ở trạng thái không cho phép. Oracle phải kiểm tra cả phản hồi và state transition.

Không mặc định rằng mọi chuỗi ngẫu nhiên phải thành công. Một chuỗi không hợp lệ có thể bị từ chối đúng theo protocol. Điều quan trọng là hệ thống từ chối an toàn, không crash, hang hoặc để lại trạng thái sai.

## 5. Thiết kế corpus và seed

Corpus là tập dữ liệu mẫu dùng làm điểm xuất phát cho fuzzing. Chất lượng corpus ảnh hưởng lớn đến khả năng khám phá.

Seed nên đại diện cho:

- Một đầu vào tối thiểu hợp lệ.
- Các nhánh hoặc loại dữ liệu quan trọng.
- Các cấu trúc lồng nhau.
- Các trường tùy chọn và trường có ràng buộc.
- Các giá trị biên đã biết.
- Những trường hợp lỗi đã được xác nhận.

Ví dụ corpus cho parser JSON có thể gồm:

| Seed | Mục đích |
|---|---|
| Object rỗng | Kiểm tra trường bắt buộc |
| Object hợp lệ tối thiểu | Đi qua luồng thành công cơ bản |
| Object có trường tùy chọn | Kiểm tra nhánh mở rộng |
| Array rỗng và array nhiều phần tử | Kiểm tra kích thước và vòng lặp |
| String có ký tự escape | Kiểm tra giải mã chuỗi |
| Number sát giới hạn | Kiểm tra chuyển kiểu và miền |
| Object lồng nhiều cấp | Kiểm tra độ sâu và giới hạn tài nguyên |
| Payload sai cú pháp | Kiểm tra từ chối an toàn |

### 5.1. Corpus cần có chất lượng, không chỉ số lượng

Nhiều seed tương tự nhau có thể làm tốn thời gian mà không mở rộng coverage. Có thể loại trùng dựa trên:

- Hash nội dung.
- Kích thước và loại dữ liệu.
- Coverage hoặc fingerprint thực thi.
- Cấu trúc cú pháp.
- Nhánh hoặc trạng thái được kích hoạt.

Không loại một seed chỉ vì nội dung giống seed khác nếu nó kích hoạt môi trường, trạng thái hoặc đường thực thi khác.

### 5.2. Lưu seed khi phát hiện lỗi

Khi một đầu vào gây lỗi, cần lưu:

- Nội dung đầu vào hoặc cách tạo lại.
- Seed ngẫu nhiên và cấu hình generator.
- Phiên bản target và harness.
- Môi trường, cấu hình và giới hạn.
- Log, trace, exit code và thời gian chạy.
- Bản đầu vào đã được thu nhỏ nếu có.

Seed là bằng chứng tái hiện, không chỉ là dữ liệu tạm. Đặt tên theo finding ID hoặc test ID để liên kết với defect và regression suite.

## 6. Nhận diện crash

Crash là khi tiến trình hoặc thành phần dừng bất thường trong khi xử lý đầu vào. Không phải mọi exception đều là crash: một lỗi validation được trả về theo contract có thể là hành vi đúng.

### 6.1. Tín hiệu crash

- Process kết thúc với exit code bất thường.
- Worker hoặc container bị restart ngoài dự kiến.
- Runtime báo lỗi bộ nhớ hoặc assertion nội bộ.
- Unhandled exception làm request hoặc service dừng.
- Kết nối bị đóng bất thường mà không có phản hồi theo contract.
- Thành phần không thể xử lý đầu vào hợp lệ tiếp theo sau sự cố.

### 6.2. Phân biệt crash với từ chối hợp lệ

| Quan sát | Phân loại có thể có |
|---|---|
| API trả lỗi validation và giữ nguyên trạng thái | Từ chối hợp lệ |
| Parser trả lỗi cú pháp đã được quy định | Từ chối hợp lệ |
| Process kết thúc bất thường | Crash |
| Một worker chết nhưng hệ thống phục hồi theo chính sách | Cần đánh giá cơ chế phục hồi và tác động |
| Request timeout nhưng process vẫn sống | Có thể là hang hoặc quá tải; cần điều tra |

Một lỗi đầu vào có thể được xử lý bằng exception nội bộ rồi chuyển thành response an toàn. Nếu contract yêu cầu từ chối, đây không nhất thiết là crash. Cần quan sát process, trạng thái và side effect thay vì chỉ nhìn mã HTTP.

### 6.3. Oracle cho crash

Một test fuzzing có thể đánh dấu fail khi:

- Process thoát ngoài danh sách exit code được chấp nhận.
- Harness nhận thấy process hoặc worker bị mất.
- Sanitizer phát hiện lỗi bộ nhớ hoặc hành vi không xác định.
- Thành phần không thể tiếp tục xử lý sau một đầu vào được cho là có thể từ chối an toàn.

Nên lưu đầu vào gây lỗi, stack trace, exit code, log trước sự cố và phiên bản binary. Nếu chạy qua nhiều worker, ghi rõ worker ID và request ID.

### 6.4. Ví dụ test case phát hiện crash

| Thuộc tính | Giá trị |
|---|---|
| Test ID | TC-FUZZ-CRASH-001 |
| Mục tiêu | Parser không crash khi nhận dữ liệu sai định dạng |
| Requirement | REQ-PARSER-ROBUST-01 |
| Đầu vào | Tập seed JSON hợp lệ và các biến thể bị cắt ngắn hoặc sai cú pháp |
| Tiền điều kiện | Parser chạy trong process kiểm thử riêng; có log và exit code |
| Hành động | Đưa từng đầu vào vào parser |
| Expected | Dữ liệu hợp lệ được parse; dữ liệu sai bị từ chối theo contract; process vẫn hoạt động |
| Fail condition | Process thoát bất thường hoặc sanitizer phát hiện lỗi |
| Bằng chứng | Input seed, exit code, stack trace, log và build ID |

## 7. Nhận diện hang và xử lý timeout

Hang là trạng thái thao tác không tiến triển hoặc không hoàn tất trong thời gian được xem là chấp nhận được. Nguyên nhân có thể là vòng lặp vô hạn, deadlock, chờ khóa, chờ I/O hoặc một thuật toán có độ phức tạp tăng quá nhanh.

### 7.1. Phân biệt hang với xử lý chậm hợp lệ

Không nên coi mọi request chậm là hang. Cần xác định:

- SLA hoặc timeout của chức năng.
- Kích thước và độ phức tạp đầu vào.
- Tải nền và điều kiện môi trường.
- Có tiến triển hay không.
- CPU, thread, lock và I/O đang ở trạng thái nào.
- Sau khi timeout, hệ thống có phục hồi không.

Một request xử lý file lớn có thể chậm hơn request nhỏ nhưng vẫn tiến triển và nằm trong giới hạn được công bố. Ngược lại, CPU liên tục tăng nhưng không có tiến triển cũng có thể là thuật toán kém hiệu quả.

### 7.2. Thiết kế timeout có căn cứ

Timeout nên dựa trên contract, SLA, kích thước đầu vào và baseline đã đo. Nên tách:

- Timeout cho một lần xử lý.
- Timeout cho toàn bộ chiến dịch fuzzing.
- Thời gian chờ phục hồi hoặc khởi động lại.
- Ngưỡng cảnh báo khi thời gian tăng bất thường.

Không dùng một timeout tùy tiện cho mọi kích thước đầu vào. Có thể chia lớp kích thước hoặc đặt ngân sách thời gian theo loại thao tác.

### 7.3. Phát hiện tiến triển

Ngoài thời gian tổng, harness có thể quan sát:

- Số bước hoặc số bản ghi đã xử lý.
- Số message đã tiêu thụ.
- Trạng thái công việc.
- Số byte đã đọc hoặc ghi.
- Heartbeat của worker.
- Trạng thái lock hoặc queue nếu được phép quan sát.

Nếu không có tiến triển trong giới hạn đã định, test có thể đánh dấu timeout. Khi có tiến triển nhưng chậm, cần so sánh với ngưỡng hiệu năng đã xác định.

### 7.4. Phân biệt timeout với lỗi môi trường

Một timeout có thể do hệ thống kiểm thử quá tải, dependency không sẵn sàng hoặc mạng bị gián đoạn. Hãy ghi lại:

- Tải CPU và bộ nhớ của máy chạy test.
- Trạng thái dependency.
- Thời điểm bắt đầu và kết thúc.
- Log phía client và server.
- Có tái hiện được khi chạy cô lập hay không.

Không tự động quy mọi timeout cho đầu vào. Nếu môi trường không đủ điều kiện, đánh dấu inconclusive hoặc environment failure và chạy lại theo quy trình, đồng thời giữ bằng chứng.

### 7.5. Ví dụ test case phát hiện hang

| Thuộc tính | Giá trị |
|---|---|
| Test ID | TC-FUZZ-HANG-002 |
| Mục tiêu | Parser hoàn tất hoặc từ chối dữ liệu trong timeout được quy định |
| Requirement | REQ-PARSER-TIME-02 |
| Đầu vào | Corpus có dữ liệu lồng nhau ở nhiều độ sâu trong giới hạn hỗ trợ và biến thể ngoài giới hạn |
| Tiền điều kiện | Process riêng, timeout dựa trên baseline, giám sát heartbeat |
| Hành động | Parse từng đầu vào trong giới hạn thời gian |
| Expected | Đầu vào hợp lệ hoàn tất; đầu vào ngoài giới hạn bị từ chối có kiểm soát |
| Fail condition | Không hoàn tất, không có tiến triển trong ngưỡng hoặc worker bị kẹt |
| Bằng chứng | Input, thời lượng, heartbeat, CPU, stack snapshot và log |

## 8. Nhận diện lỗi tài nguyên

Lỗi tài nguyên xảy ra khi một đầu vào khiến hệ thống dùng quá nhiều hoặc không giải phóng tài nguyên. Một lần chạy có thể không crash nhưng để lại memory leak, file handle leak hoặc hàng đợi tăng liên tục.

Các tài nguyên cần quan sát:

| Tài nguyên | Dấu hiệu bất thường | Ví dụ oracle |
|---|---|---|
| Memory | Mức dùng tăng không giới hạn hoặc không giảm sau cleanup | Mức tăng sau N lần chạy vượt ngưỡng đã định |
| CPU | Một input nhỏ chiếm CPU kéo dài | Thời gian CPU vượt ngân sách |
| Disk | Tệp tạm hoặc log tăng không kiểm soát | Dung lượng sau cleanup vượt baseline |
| File handle | Handle tăng qua từng lần xử lý | Số handle không trở về vùng ổn định |
| Thread | Thread tăng liên tục hoặc không kết thúc | Thread count vượt giới hạn |
| Connection | Kết nối không được trả về pool | Pool cạn hoặc số connection tồn tăng |
| Queue | Message chờ tăng nhanh hơn tốc độ xử lý | Queue depth vượt ngưỡng |
| Lock | Khóa bị giữ quá lâu | Thời gian chờ lock vượt ngưỡng |

### 8.1. Đo baseline trước khi fuzz

Trước chiến dịch, chạy một nhóm đầu vào chuẩn để đo:

- Mức dùng tài nguyên ban đầu.
- Mức tăng trong một lần xử lý.
- Mức dùng sau khi hoàn tất và cleanup.
- Biến động bình thường giữa các lần chạy.
- Thời gian xử lý theo kích thước đầu vào.

Ngưỡng cần dựa trên yêu cầu sản phẩm và đặc tính môi trường. Không nên đặt ngưỡng quá thấp khiến test luôn fail hoặc quá cao khiến lỗi thực tế bị bỏ qua.

### 8.2. Phát hiện rò rỉ qua nhiều lần lặp

Một số lỗi chỉ xuất hiện khi xử lý lặp:

1. Khởi tạo process và đo baseline.
2. Xử lý một tập đầu vào xác định.
3. Đóng tài nguyên hoặc chạy cleanup theo contract.
4. Đo lại memory, handle, thread và connection.
5. Lặp chu kỳ nhiều lần.
6. So sánh xu hướng với baseline.

Nếu tài nguyên tăng theo số lần lặp và không hội tụ, có thể có leak. Cần loại ảnh hưởng của cache hoặc cơ chế tái sử dụng tài nguyên hợp lệ trước khi kết luận.

### 8.3. Phân biệt tăng tài nguyên hợp lệ và rò rỉ

Cache có thể tăng đến giới hạn rồi ổn định. Connection pool có thể giữ kết nối nhàn rỗi để tái sử dụng. Bộ nhớ runtime có thể chưa trả ngay cho hệ điều hành dù object đã được giải phóng.

Vì vậy, oracle cần xem:

- Có giới hạn hoặc chính sách eviction không?
- Mức dùng có ổn định sau warm-up không?
- Số tài nguyên đang hoạt động hay chỉ là tài nguyên đã reserve?
- Có tăng theo từng vòng lặp không?
- Có vượt giới hạn vận hành hoặc gây suy giảm chức năng không?

### 8.4. Ví dụ test case phát hiện rò rỉ tài nguyên

| Thuộc tính | Giá trị |
|---|---|
| Test ID | TC-FUZZ-RESOURCE-003 |
| Mục tiêu | Xử lý lặp nhiều tệp không làm file handle tăng không giới hạn |
| Requirement | REQ-FILE-RESOURCE-01 |
| Đầu vào | Corpus tệp hợp lệ và không hợp lệ trong giới hạn hỗ trợ |
| Tiền điều kiện | Process riêng; ghi nhận handle baseline; cleanup được bật |
| Hành động | Lặp chu kỳ mở, parse, đóng và cleanup |
| Expected | Handle sau mỗi chu kỳ trở về vùng ổn định; không vượt ngân sách |
| Fail condition | Handle tăng liên tục, chạm giới hạn hoặc làm thao tác tiếp theo thất bại |
| Bằng chứng | Handle count theo vòng lặp, log, input ID và process ID |

## 9. Nhận diện vi phạm bất biến

Bất biến là điều kiện nghiệp vụ hoặc kỹ thuật phải luôn đúng ở các trạng thái được xác định. Fuzzing có thể tìm chuỗi đầu vào khiến chương trình tiếp tục chạy nhưng trạng thái không còn hợp lệ.

Ví dụ bất biến:

- Số dư không âm nếu chính sách không cho phép thấu chi.
- Số lượng đặt chỗ đã xác nhận không vượt sức chứa.
- Một transaction ID không tạo nhiều lần ghi nhận thanh toán.
- Tổng số lượng tồn kho bằng số lượng nhập trừ số lượng xuất và điều chỉnh hợp lệ.
- Một bản ghi đã xóa không xuất hiện trong danh sách đang hoạt động.
- Đơn đã hủy không chuyển sang trạng thái đã giao.
- Tổng các dòng chi tiết khớp tổng được lưu theo quy tắc làm tròn.

### 9.1. Kiểm tra bất biến sau mỗi thao tác

Với fuzzing theo chuỗi thao tác, đừng chỉ kiểm tra trạng thái cuối. Sau mỗi command, hãy xác minh bất biến áp dụng:

1. Tạo trạng thái ban đầu hợp lệ.
2. Sinh một hành động.
3. Thực hiện hành động trên hệ thống.
4. Đọc trạng thái có thẩm quyền.
5. Kiểm tra bất biến.
6. Tiếp tục nếu trạng thái còn hợp lệ hoặc hành động được từ chối theo contract.

Kiểm tra sau mỗi bước giúp xác định chính xác thao tác đầu tiên làm trạng thái sai.

### 9.2. Phân biệt invariant với expected value

Expected value thường là kết quả cụ thể của một test. Invariant là điều kiện tổng quát đúng trong nhiều trạng thái hoặc sau nhiều thao tác.

Ví dụ:

- Expected value: sau khi đặt một chỗ trong hệ thống có 10 chỗ trống, số chỗ còn lại là 9.
- Invariant: số chỗ đã xác nhận luôn nhỏ hơn hoặc bằng tổng sức chứa.

Có thể dùng cả hai: ví dụ cố định xác minh một tình huống, invariant kiểm tra nhiều chuỗi thao tác được sinh.

### 9.3. Oracle độc lập cho bất biến

Oracle cần được xây dựng từ business rule hoặc model độc lập. Nếu lấy cùng một trường tổng trong hệ thống để tự so sánh với chính nó, test không phát hiện được dữ liệu sai.

Ví dụ với tồn kho, có thể duy trì một ledger kiểm thử độc lập gồm các sự kiện nhập, xuất, giữ chỗ và hoàn trả. Sau mỗi chuỗi, so sánh trạng thái hệ thống với kết quả tính từ ledger theo quy tắc đã xác nhận.

### 9.4. Ví dụ test case phát hiện vi phạm bất biến

| Thuộc tính | Giá trị |
|---|---|
| Test ID | TC-FUZZ-INVARIANT-004 |
| Mục tiêu | Không xác nhận số chỗ vượt sức chứa khi có yêu cầu đồng thời |
| Requirement | REQ-BOOK-CAPACITY-01 |
| Trạng thái ban đầu | Sức chứa 10; đã xác nhận 9; còn 1 chỗ |
| Đầu vào | Hai yêu cầu đặt chỗ độc lập được gửi đồng thời |
| Hành động | Chạy hai request với điểm đồng bộ để chúng cạnh tranh cùng chỗ cuối |
| Expected | Tối đa một request được xác nhận; request còn lại bị từ chối hoặc vào trạng thái chờ theo contract |
| Invariant | confirmed_seats không vượt total_capacity |
| Bằng chứng | Request ID, response, booking record, trạng thái cuối và audit |

## 10. Thiết kế oracle tổng hợp cho bốn nhóm lỗi

Một harness fuzzing nên có nhiều lớp oracle thay vì một điều kiện pass/fail duy nhất.

| Nhóm | Oracle chính | Bằng chứng bổ sung |
|---|---|---|
| Crash | Process sống, exit code hợp lệ, không có lỗi sanitizer ngoài dự kiến | Stack trace, stderr, worker restart |
| Hang | Hoàn tất trong timeout và có tiến triển theo hợp đồng | Heartbeat, thời gian, CPU, thread snapshot |
| Resource | Mức sử dụng nằm trong ngân sách và không tăng không giới hạn | Memory, handle, connection, queue, disk |
| Invariant | Mọi quy tắc phải đúng sau mỗi thao tác và ở trạng thái cuối | DB snapshot, ledger, audit, event history |

Có thể bổ sung oracle cho:

- Đầu vào hợp lệ không bị từ chối ngoài contract.
- Đầu vào không hợp lệ được từ chối có kiểm soát.
- Sau một lỗi, đầu vào hợp lệ tiếp theo vẫn được xử lý.
- Không tạo side effect khi validation thất bại.
- Một thao tác idempotent không nhân đôi tác động.

## 11. Thiết kế harness fuzzing ổn định

Harness là lớp điều phối đưa đầu vào vào target, giám sát và thu thập kết quả. Harness tốt giúp phân biệt lỗi sản phẩm với lỗi môi trường hoặc lỗi của chính test.

Một harness cơ bản có thể:

1. Chuẩn bị trạng thái và fixture.
2. Khởi chạy hoặc kết nối target trong môi trường kiểm thử.
3. Đưa một đầu vào vào target.
4. Đặt timeout và ngân sách tài nguyên.
5. Theo dõi process, log, coverage và invariant.
6. Thu thập kết quả.
7. Cleanup dữ liệu và tài nguyên.
8. Lưu input nếu phát hiện lỗi.
9. Reset môi trường hoặc khởi động lại target theo chiến lược.

### 11.1. Cô lập từng lần chạy

Một input có thể làm hỏng trạng thái của input kế tiếp. Nếu dùng chung process hoặc database, cần xác định:

- Trạng thái nào được giữ giữa các lần chạy?
- Khi nào phải reset?
- Tài nguyên nào cần cleanup?
- Một crash có làm hỏng toàn bộ worker không?
- Dữ liệu của các lần chạy song song có xung đột không?

Với parser thuần, có thể chạy nhiều input trong cùng process nếu target được thiết kế an toàn. Với workflow thay đổi dữ liệu, nên dùng fixture riêng hoặc transaction/namespace riêng.

### 11.2. Giới hạn tài nguyên và thời gian

Mỗi worker cần có ngân sách:

- Thời gian xử lý tối đa.
- Memory tối đa.
- CPU hoặc quota phù hợp.
- Kích thước input tối đa.
- Dung lượng corpus và log.
- Số kết nối hoặc thread.
- Số thao tác và độ sâu chuỗi trạng thái.

Giới hạn nên đủ để phát hiện hành vi bất thường nhưng không làm ảnh hưởng máy hoặc dịch vụ dùng chung. Không chạy chiến dịch không giới hạn trên môi trường chia sẻ.

### 11.3. Cleanup và phục hồi

Sau mỗi input hoặc mỗi nhóm input:

- Đóng file, socket và connection.
- Hủy tác vụ còn chạy nếu có thể.
- Xóa dữ liệu tạm do test tạo.
- Hoàn nguyên trạng thái fixture.
- Ghi nhận cleanup thất bại.
- Khởi động lại process nếu trạng thái không còn tin cậy.

Cleanup thất bại có thể là một finding riêng nếu làm rò rỉ tài nguyên hoặc khiến test sau bị ảnh hưởng.

## 12. Fuzzing dữ liệu có cấu trúc

Đầu vào thực tế thường có cấu trúc. Fuzzing nên cân bằng dữ liệu đúng định dạng để đi sâu vào logic và dữ liệu sai định dạng để kiểm tra khả năng từ chối an toàn.

### 12.1. JSON, XML và dữ liệu văn bản

Các biến thể hữu ích:

- Thiếu trường bắt buộc.
- Trường lặp hoặc key trùng nếu định dạng cho phép.
- Chuỗi rỗng, chuỗi dài và ký tự Unicode.
- Escape sequence.
- Number sát giới hạn kiểu.
- Array rỗng hoặc rất nhiều phần tử.
- Cấu trúc lồng sâu trong giới hạn và ngoài giới hạn.
- Dữ liệu bị cắt giữa token hoặc delimiter.

Oracle cần xác định trường hợp nào hợp lệ và trường hợp nào phải trả lỗi cú pháp hoặc validation. Từ chối dữ liệu sai không được làm process crash hoặc để lại bản ghi dở dang.

### 12.2. CSV và dữ liệu bảng

Có thể biến đổi:

- Dòng rỗng.
- Dòng có ít hoặc nhiều cột hơn header.
- Dấu phân cách nằm trong trường được quote.
- Quote không đóng.
- Newline trong trường.
- Encoding khác nhau trong phạm vi hỗ trợ.
- Header trùng hoặc thiếu.
- Giá trị số, ngày và enum sai mẫu.

Kiểm tra cả số bản ghi được import, lỗi theo dòng, trạng thái giao dịch và việc rollback nếu import phải atomic.

### 12.3. Dữ liệu nhị phân và tệp

Các dạng biến thể:

- Tệp rỗng.
- Tệp bị cắt.
- Header đúng nhưng phần nội dung không phù hợp.
- Metadata và kích thước không khớp.
- Nhiều phần hoặc block.
- Nội dung lặp.
- Định dạng hợp lệ ở giới hạn kích thước.
- Định dạng không được hỗ trợ.

Không chỉ kiểm tra parser có đọc được. Hãy quan sát memory, thời gian, file handle, tệp tạm và trạng thái lưu sau khi từ chối.

### 12.4. Số, ngày giờ và chuỗi

Đối với số:

- 0, số âm và số dương.
- Giá trị gần min/max.
- Số rất lớn hoặc rất nhỏ trong kiểu hỗ trợ.
- Số thập phân có nhiều chữ số.
- Giá trị làm tròn.
- Biểu diễn số không hợp lệ.

Đối với ngày giờ:

- Ngày nhuận và ngày cuối tháng.
- Ngày không tồn tại.
- Offset khác nhau.
- Thời điểm mơ hồ hoặc không tồn tại khi đổi giờ mùa hè.
- Giá trị ngoài miền được hỗ trợ.

Đối với chuỗi:

- Chuỗi rỗng và chuỗi dài.
- Khoảng trắng đầu/cuối.
- Unicode kết hợp và ký tự nhiều byte.
- Ký tự điều khiển được phép hoặc bị cấm.
- Chuỗi có escape hoặc dấu phân cách.
- Nội dung bị cắt ở ranh giới byte hoặc code point.

Generator phải phản ánh encoding, locale, timezone và đơn vị độ dài của contract.

## 13. Fuzzing chuỗi thao tác và trạng thái nghiệp vụ

Nhiều bất biến chỉ bị vi phạm sau một chuỗi hành động. Ví dụ thêm rồi xóa item, giữ chỗ rồi hủy, thanh toán rồi nhận callback lặp hoặc cập nhật cùng bản ghi từ nhiều phiên.

### 13.1. Mô hình hóa command

Với mỗi command, xác định:

- Trạng thái nào cho phép command?
- Đầu vào nào được sinh?
- Trạng thái kỳ vọng sau command?
- Side effect nào được phép?
- Invariant nào cần kiểm tra?

Command có thể gồm:

- Create.
- Update.
- Delete.
- Confirm.
- Cancel.
- Retry.
- Replay event.
- Read.

Fuzzer có thể tạo chuỗi command hợp lệ và chuỗi cố ý vi phạm thứ tự. Chuỗi sai phải được từ chối an toàn theo state model.

### 13.2. Kiểm tra sau mỗi bước

Ví dụ luồng đặt chỗ:

1. Tạo booking.
2. Giữ chỗ.
3. Xác nhận.
4. Gửi lại xác nhận.
5. Hủy.
6. Thử xác nhận lại.

Sau mỗi bước, kiểm tra:

- Trạng thái booking.
- Số chỗ đã giữ và đã xác nhận.
- Số event đã phát.
- Không có bản ghi trùng.
- Chuyển trạng thái có hợp lệ không.

Nếu chỉ kiểm tra cuối cùng, khó biết bước nào đầu tiên làm sai trạng thái.

### 13.3. Fuzzing đồng thời

Khi nhiều request có thể cạnh tranh cùng dữ liệu, hãy kiểm soát điểm đồng bộ để tạo ra các interleaving có ý nghĩa.

Ví dụ:

- Hai request cùng đặt chỗ cuối.
- Hai worker cùng xử lý một message.
- Một request hủy trong khi request khác xác nhận.
- Hai client cập nhật cùng version của hồ sơ.

Dùng barrier hoặc hook kiểm thử để kiểm soát thời điểm đọc/ghi. Sleep cố định không bảo đảm thứ tự và thường tạo test không ổn định.

Oracle nên kiểm tra trạng thái cuối, phản hồi từng request, version, event và invariant. Nếu một request bị conflict theo contract thì có thể là hành vi đúng.

## 14. Thu nhỏ đầu vào gây lỗi

Fuzzing có thể tìm được một đầu vào rất lớn hoặc một chuỗi thao tác dài. **Minimization** là quá trình giảm dữ liệu nhưng vẫn giữ được lỗi.

Các cách thu nhỏ:

- Xóa phần dữ liệu không cần thiết.
- Giảm độ dài chuỗi hoặc số phần tử.
- Giảm số trường trong object.
- Giảm giá trị số về gần biên.
- Giảm số bước trong chuỗi thao tác.
- Giữ lại thứ tự sự kiện cần thiết.
- Giữ lại cấu trúc tối thiểu để target đi đến nhánh gây lỗi.

### 14.1. Quy trình minimization

1. Lưu bản đầu vào gốc và metadata lần chạy.
2. Xác định điều kiện thất bại chính xác, ví dụ crash hoặc invariant cụ thể.
3. Thử loại bỏ một phần đầu vào.
4. Chạy lại trong cùng môi trường và cùng oracle.
5. Nếu lỗi vẫn xuất hiện, giữ phiên bản nhỏ hơn.
6. Lặp lại đến khi không thể giảm thêm theo chiến lược.
7. Lưu cả bản gốc và bản tối thiểu.

Không dùng một tiêu chí chung như “process không trả 200” để minimization nếu nhiều lỗi khác nhau có thể cùng thỏa điều kiện đó. Phải giữ đúng failure signature cần điều tra.

### 14.2. Minimization có thể làm mất lỗi

Một số lỗi cần:

- Kích thước tối thiểu hoặc ngưỡng cụ thể.
- Một chuỗi byte có quan hệ với nhau.
- Thứ tự sự kiện.
- Tải đồng thời.
- Một trạng thái dữ liệu được tạo từ bước trước.

Khi thu nhỏ, giữ nguyên điều kiện cần thiết và ghi rõ phần nào không thể bỏ. Một đầu vào nhỏ hơn không hữu ích nếu nó không còn tái hiện cùng lỗi.

## 15. Triage kết quả fuzzing

Fuzzing thường tạo ra nhiều lần chạy, nhưng không phải lần nào cũng là defect mới. Cần phân loại để tập trung điều tra.

| Kết quả | Cách xử lý |
|---|---|
| Crash mới | Lưu input, stack trace, exit code và kiểm tra khả năng tái hiện |
| Crash trùng | Liên kết cùng root cause nếu có bằng chứng; giữ các biến thể có điều kiện khác |
| Timeout | Chạy lại có kiểm soát, kiểm tra tiến triển và môi trường |
| Resource threshold | So sánh baseline, xu hướng và giới hạn sản phẩm |
| Invariant failure | Xác định thao tác đầu tiên làm sai trạng thái và nguồn dữ liệu có thẩm quyền |
| Validation rejection | Xác nhận đầu vào có thuộc miền được hỗ trợ hay không |
| Harness failure | Điều tra harness, fixture, reset và dependency |
| Environment failure | Ghi nhận điều kiện môi trường; không gán lỗi sản phẩm khi chưa đủ bằng chứng |

### 15.1. Gom nhóm crash

Có thể nhóm theo:

- Stack trace hoặc vị trí lỗi.
- Loại sanitizer.
- Exit code.
- Failure signature.
- Thành phần hoặc phiên bản.

Hai input khác nhau có thể kích hoạt cùng một nguyên nhân; một stack trace giống nhau cũng có thể che nhiều nguyên nhân khác nhau. Cần xác nhận bằng điều tra, không chỉ dựa vào tên nhóm tự động.

### 15.2. Xác nhận tính tái hiện

Với mỗi finding:

1. Chạy lại input gốc.
2. Chạy lại input đã thu nhỏ.
3. Kiểm tra trên cùng build và môi trường.
4. Nếu cần, kiểm tra build sửa lỗi để xác nhận regression.
5. Ghi tần suất tái hiện và điều kiện phụ thuộc.

Nếu không tái hiện được, giữ trạng thái chưa kết luận và bổ sung bằng chứng. Không xóa finding chỉ vì một lần chạy sau không lỗi.

## 16. Chuyển phát hiện fuzzing thành test hồi quy

Một finding có giá trị cần trở thành test có thể chạy lặp và truy vết được.

Quy trình:

1. Ghi Finding ID, target, build, môi trường và seed.
2. Lưu input gốc, input đã thu nhỏ và failure signature.
3. Xác nhận lỗi vi phạm requirement, contract hoặc invariant nào.
4. Xác định nguyên nhân ở mức đủ để chọn test level.
5. Viết test cố định với input tối thiểu.
6. Định nghĩa oracle: crash, timeout, resource hoặc invariant.
7. Liên kết test với requirement, risk và corpus.
8. Giữ input trong regression corpus.
9. Chạy test sau khi sửa và trong các lần thay đổi liên quan.

### 16.1. Chọn cấp độ test

| Cấp độ | Khi phù hợp |
|---|---|
| Unit | Lỗi trong parser hoặc hàm thuần có thể cô lập |
| Component | Lỗi vòng đời tài nguyên hoặc state trong một thành phần |
| API / service | Lỗi validation, trạng thái hoặc side effect qua API |
| Integration | Lỗi giữa queue, database, cache hoặc dịch vụ ngoài |
| End-to-end | Lỗi chỉ xuất hiện qua hành trình nhiều thành phần |
| Performance / concurrency | Hang, cạn tài nguyên hoặc race condition dưới tải |

Đặt regression ở cấp thấp nhất có thể bắt đúng lỗi. Giữ thêm test tích hợp nếu nguyên nhân nằm ở ranh giới nhiều thành phần.

### 16.2. Ví dụ test hồi quy từ finding fuzzing

| Thuộc tính | Giá trị |
|---|---|
| Test ID | TC-FUZZ-REG-010 |
| Finding ID | FIND-FUZZ-010 |
| Requirement | REQ-IMPORT-ROBUST-03 |
| Mục tiêu | Tệp import sai cấu trúc bị từ chối mà không để lại bản ghi dở dang |
| Input | Tệp CSV tối thiểu đã thu nhỏ từ corpus gây lỗi |
| Tiền điều kiện | Database fixture rỗng; import worker sẵn sàng |
| Hành động | Gửi tệp qua API import |
| Expected | API trả lỗi validation theo contract; không crash; số bản ghi không đổi |
| Bằng chứng | Input hash, response, import job status, DB snapshot và log |
| Regression link | Finding, commit sửa lỗi và corpus seed |

## 17. Bảo vệ môi trường và dữ liệu khi fuzzing

Fuzzing cố ý tạo dữ liệu bất thường, vì vậy cần bảo vệ hệ thống chạy test và các dịch vụ liên quan.

Thực hành:

- Dùng môi trường local, sandbox hoặc test namespace được cô lập.
- Không gửi dữ liệu fuzz ngẫu nhiên vào production.
- Dùng tài khoản và dữ liệu giả lập.
- Đặt quota CPU, memory, disk, connection và thời gian.
- Hạn chế quyền của process fuzzing.
- Dọn dữ liệu, tệp tạm và message do test tạo.
- Có cơ chế dừng chiến dịch khi vượt ngân sách.
- Không lưu secret hoặc dữ liệu cá nhân vào corpus.

Nếu cần kiểm tra tích hợp với dịch vụ bên ngoài, dùng sandbox hoặc mock có contract rõ ràng. Kiểm tra riêng rằng harness không tạo side effect ngoài dự kiến.

## 18. Đo lường hiệu quả fuzzing

Số lượng input đã chạy không đủ để đánh giá một chiến dịch. Nên theo dõi nhiều chỉ số:

- Tổng số input và tốc độ xử lý.
- Số input hợp lệ, không hợp lệ và bị loại bởi generator.
- Coverage hoặc số đường thực thi mới nếu có.
- Số crash, timeout, resource finding và invariant failure.
- Số finding duy nhất sau khi triage.
- Tỷ lệ tái hiện.
- Số finding đã thu nhỏ và chuyển thành regression.
- Thời gian chạy, CPU, memory và dung lượng corpus.
- Tỷ lệ false positive hoặc harness failure.

Coverage giúp đánh giá khả năng khám phá đường thực thi; finding được xác nhận mới phản ánh lỗi thực tế. Một chiến dịch có nhiều input nhưng không tăng coverage hoặc không chạm được logic mục tiêu có thể cần cải thiện corpus hoặc generator.

### 18.1. Theo dõi tiến triển theo thời gian

So sánh các chiến dịch theo:

- Phiên bản target.
- Corpus và generator version.
- Cấu hình timeout và resource budget.
- Coverage mới.
- Finding đã mở, đã sửa và tái xuất hiện.

Nếu thay đổi corpus hoặc cấu hình, hãy ghi lại để so sánh có ý nghĩa. Không so sánh trực tiếp số finding giữa hai chiến dịch có phạm vi và ngân sách rất khác nhau.

## 19. Những sai lầm thường gặp

- **Chỉ kiểm tra process có sống không:** bỏ qua hang, resource leak và invariant.
- **Coi mọi exception là crash:** bỏ qua validation rejection hợp lệ.
- **Không đặt timeout:** một input có thể chiếm worker vô thời hạn.
- **Không giới hạn tài nguyên:** chiến dịch fuzzing có thể ảnh hưởng môi trường dùng chung.
- **Dùng corpus nghèo:** đầu vào không đi sâu vào logic.
- **Mutation phá cấu trúc quá sớm:** parser từ chối trước khi đến nhánh cần kiểm tra.
- **Chỉ sinh dữ liệu hợp lệ:** bỏ qua xử lý lỗi và khả năng phục hồi.
- **Chỉ sinh dữ liệu sai cú pháp:** không kiểm tra logic nghiệp vụ sâu.
- **Không đo baseline:** khó phân biệt leak với cache hoặc warm-up hợp lệ.
- **Không kiểm tra trạng thái sau lỗi:** dữ liệu dở dang có thể bị bỏ sót.
- **Không reset fixture:** input trước làm sai kết quả input sau.
- **Không lưu seed và input:** finding không thể tái hiện.
- **Minimize sai failure signature:** đầu vào nhỏ hơn nhưng gây lỗi khác.
- **Gom crash quá sớm:** nhiều nguyên nhân bị gộp thành một finding.
- **Đánh giá coverage như bằng chứng đúng:** đi qua code không đồng nghĩa kết quả đúng.
- **Không chuyển finding thành regression:** lỗi đã sửa có thể tái xuất hiện.

## 20. Checklist thiết kế chiến dịch fuzzing

| Nhóm | Câu hỏi rà soát |
|---|---|
| Mục tiêu | Target, điểm nhận dữ liệu và hành vi cần quan sát đã rõ chưa? |
| Hợp đồng | Miền hợp lệ, không hợp lệ và giới hạn có được xác định không? |
| Chiến lược | Generation, mutation, coverage-guided, grammar hay stateful phù hợp? |
| Corpus | Seed có đại diện cho cấu trúc, nhánh và biên quan trọng không? |
| Oracle crash | Có theo dõi process, exit code, exception và sanitizer không? |
| Oracle hang | Timeout có căn cứ và có tín hiệu tiến triển không? |
| Oracle resource | Có baseline, budget và theo dõi memory, CPU, handle, queue không? |
| Invariant | Có kiểm tra sau mỗi thao tác và ở trạng thái cuối không? |
| Harness | Fixture, reset, cleanup và phục hồi có xác định không? |
| Cô lập | Process và dữ liệu fuzz có được cách ly khỏi production không? |
| Tái hiện | Seed, input, build, môi trường và log có được lưu không? |
| Minimization | Failure signature có được giữ trong quá trình thu nhỏ không? |
| Triage | Có phân biệt lỗi sản phẩm, harness và môi trường không? |
| Regression | Finding đã xác nhận có test cố định và corpus entry chưa? |
| Truy vết | Finding, requirement, risk, test ID và run có liên kết không? |
| Đo lường | Có theo dõi coverage, finding duy nhất và chi phí chạy không? |

## 21. Quy trình thực hành

Khi thiết kế một chiến dịch fuzzing để nhận diện crash, hang, lỗi tài nguyên và vi phạm bất biến:

1. Chọn target theo rủi ro, độ phức tạp và lịch sử lỗi.
2. Xác định hợp đồng dữ liệu, miền đầu vào và giới hạn được hỗ trợ.
3. Chọn chiến lược sinh: generation, mutation, coverage-guided, grammar hoặc stateful.
4. Xây corpus seed đại diện cho luồng hợp lệ, không hợp lệ, biên và cấu trúc phức tạp.
5. Xác định oracle riêng cho crash, hang, resource và invariant.
6. Đo baseline và đặt timeout, quota, kích thước input cùng giới hạn tài nguyên.
7. Thiết kế harness có fixture, reset, giám sát, log và cleanup.
8. Chạy fuzzing trong môi trường cô lập, lưu seed và metadata.
9. Triage kết quả để phân biệt defect, validation rejection, lỗi harness và lỗi môi trường.
10. Tái hiện finding, thu nhỏ input và giữ đúng failure signature.
11. Xác nhận vi phạm requirement hoặc invariant và đánh giá rủi ro.
12. Tạo regression test cố định, giữ corpus entry và liên kết với finding.
13. Theo dõi coverage, finding duy nhất, tỷ lệ tái hiện và chi phí chiến dịch.
14. Cập nhật corpus, generator, oracle và giới hạn theo lỗi mới hoặc thay đổi sản phẩm.

Fuzzing có giá trị khi nó tạo ra bằng chứng về cách hệ thống phản ứng trước dữ liệu khó dự đoán. Để nhận diện crash, hang, lỗi tài nguyên và vi phạm bất biến, cần kết hợp đầu vào đa dạng với oracle, giới hạn thời gian, giám sát tài nguyên, kiểm tra trạng thái và khả năng tái hiện. Khi mỗi finding được thu nhỏ, xác nhận theo quy tắc và chuyển thành regression test có truy vết, chiến dịch fuzzing sẽ đóng góp trực tiếp vào chất lượng và độ tin cậy của sản phẩm.
