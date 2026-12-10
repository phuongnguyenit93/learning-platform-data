# Trình bày khoảng trống bao phủ và rủi ro còn lại

Một báo cáo kiểm thử có thể cho biết hàng trăm test đã chạy và phần lớn đều PASS, nhưng người ra quyết định vẫn chưa biết sản phẩm còn rủi ro nào. Có thể một luồng thanh toán quan trọng chưa được kiểm thử, một trình duyệt được hỗ trợ chưa có môi trường xác minh, một yêu cầu chưa có test tương ứng, hoặc một lỗi nghiêm trọng vẫn đang mở. Nếu chỉ báo số lượng test và tỷ lệ PASS, những khoảng trống đó dễ bị che khuất.

**Khoảng trống bao phủ (coverage gap)** là phần phạm vi cần được kiểm tra nhưng chưa có bằng chứng kiểm thử đầy đủ theo tiêu chí đã xác định. Khoảng trống có thể nằm ở yêu cầu, quy tắc nghiệp vụ, trạng thái, dữ liệu, tổ hợp tham số, đường đi, nền tảng, thuộc tính chất lượng hoặc rủi ro. **Rủi ro còn lại (residual risk)** là rủi ro vẫn tồn tại sau khi đã áp dụng các biện pháp kiểm soát và kiểm thử hiện có.

Trình bày khoảng trống và rủi ro còn lại là một phần của thiết kế và báo cáo kiểm thử. Người kiểm thử cần nêu rõ phạm vi đã đánh giá, cách tính bao phủ, bằng chứng đã thu thập, điều chưa được kiểm tra, lý do, tác động có thể xảy ra và hành động tiếp theo. Báo cáo tốt giúp chủ sở hữu sản phẩm, kỹ thuật và vận hành quyết định có thể phát hành, cần bổ sung kiểm thử hay phải chấp nhận rủi ro có điều kiện.

Bài học này hướng dẫn phân biệt các loại coverage, xác định mẫu số hợp lệ, xây dựng truy vết hai chiều, phân loại khoảng trống, đánh giá rủi ro còn lại, và trình bày kết quả một cách trung thực. Ví dụ xuyên suốt sử dụng nền tảng học tập với các chức năng đăng nhập, tìm khóa học, ghi danh, thanh toán, nộp bài và xem kết quả.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích khoảng trống bao phủ và rủi ro còn lại.
- Phân biệt coverage theo yêu cầu, test design, thực thi, cấu trúc mã, dữ liệu và môi trường.
- Xác định phạm vi, mẫu số và quy tắc tính coverage rõ ràng.
- Phân biệt chưa có test, chưa chạy, bị chặn, không áp dụng và đã kiểm tra thất bại.
- Xây dựng ma trận truy vết yêu cầu, rủi ro, test và bằng chứng.
- Nhận diện test có tên nhưng chưa cung cấp bằng chứng đủ mạnh.
- Đánh giá khoảng trống theo tác động, khả năng xảy ra và khả năng phát hiện.
- Ghi nhận giả định, ngoại lệ và phạm vi chưa được xác minh.
- Trình bày rủi ro còn lại cùng biện pháp giảm thiểu, chủ sở hữu và quyết định.
- Tránh dùng tỷ lệ coverage đơn lẻ để kết luận chất lượng.
- Viết báo cáo coverage gap phục vụ quyết định phát hành.
- Duy trì truy vết khi yêu cầu, test và phạm vi hỗ trợ thay đổi.

## 1. Coverage cho biết điều gì?

Coverage là mức độ một phạm vi đã được kiểm tra theo một tiêu chí được định nghĩa. Trước khi đọc một con số coverage, cần biết nó đo đối tượng nào, mẫu số là gì và điều kiện nào được tính là đã bao phủ.

Ví dụ, “90% coverage” chưa đủ ý nghĩa nếu không nói:

- 90% yêu cầu nào?
- Có tính yêu cầu chưa được phê duyệt không?
- Một yêu cầu được xem là bao phủ khi có test được thiết kế hay khi test đã chạy thành công?
- Test bị chặn có được tính không?
- Các yêu cầu có trọng số như nhau không?
- Phạm vi phiên bản, trình duyệt và môi trường nào?

### 1.1. Các loại coverage thường gặp

| Loại coverage | Đối tượng được đo | Câu hỏi |
|---|---|---|
| Requirements coverage | Yêu cầu hoặc tiêu chí chấp nhận | Mỗi yêu cầu có test liên kết không? |
| Test design coverage | Quy tắc, lớp, biên, trạng thái, tổ hợp | Các tình huống cần kiểm tra đã được thiết kế chưa? |
| Test execution coverage | Test đã chạy trong phạm vi | Bao nhiêu test được thực thi? |
| Pass coverage | Test có kết quả đạt | Bao nhiêu test đã chạy và PASS? |
| Code coverage | Statement, branch, condition, path hoặc function | Mã nào đã được thực thi? |
| Risk coverage | Rủi ro đã có biện pháp và bằng chứng | Rủi ro quan trọng nào đã được kiểm tra? |
| Data coverage | Miền dữ liệu, lớp tương đương và biên | Các loại dữ liệu quan trọng đã được thử chưa? |
| Configuration coverage | Trình duyệt, thiết bị, OS, phiên bản, cấu hình | Các môi trường hỗ trợ nào đã được xác minh? |
| Interface coverage | API, event, message và integration | Các hợp đồng và ranh giới đã được kiểm tra chưa? |
| Non-functional coverage | Hiệu năng, bảo mật, độ tin cậy, khả năng phục hồi | Các mục tiêu chất lượng đã có bằng chứng chưa? |

Các loại coverage trả lời những câu hỏi khác nhau. Không cộng hoặc thay thế chúng cho nhau nếu chưa có mô hình được thống nhất.

### 1.2. Có test không đồng nghĩa đã có bằng chứng

Một yêu cầu có thể có test case được viết nhưng:

- Test chưa được chạy.
- Test bị chặn vì môi trường không sẵn sàng.
- Test chạy nhưng thất bại.
- Test chỉ kiểm tra một phần tiêu chí chấp nhận.
- Test dùng dữ liệu không đại diện.
- Test chỉ kiểm tra response code mà bỏ qua tác dụng phụ.
- Test đã lỗi thời so với phiên bản yêu cầu hiện tại.

Vì vậy, báo cáo cần phân biệt **được thiết kế**, **đã thực thi**, **đã PASS** và **đã có bằng chứng đủ mạnh**.

### 1.3. Coverage cao không tự chứng minh chất lượng cao

Một suite có 100% statement coverage vẫn có thể thiếu:

- Assertion đúng cho kết quả nghiệp vụ.
- Test cho điều kiện biên.
- Kiểm tra quyền truy cập.
- Test tích hợp với database hoặc provider thật.
- Kiểm tra lỗi và phục hồi.
- Test trên nền tảng được hỗ trợ.

Coverage là tín hiệu về phạm vi kiểm tra, không phải bằng chứng độc lập rằng hệ thống không có lỗi.

## 2. Định nghĩa phạm vi trước khi tính coverage

Không thể tính coverage có ý nghĩa nếu chưa xác định phạm vi. Mẫu số cần có danh sách nguồn rõ ràng và một mốc phiên bản.

### 2.1. Xác định baseline

Baseline có thể gồm:

- Yêu cầu đã được phê duyệt cho release.
- Tiêu chí chấp nhận của user story.
- Quy tắc nghiệp vụ đã xác nhận.
- API hoặc event contract được hỗ trợ.
- Rủi ro trong risk register.
- Nền tảng và cấu hình nằm trong chính sách hỗ trợ.
- Yêu cầu phi chức năng đã được chủ sở hữu xác nhận.

Ghi rõ ID phiên bản, ngày hoặc commit của baseline. Nếu yêu cầu thay đổi giữa chu kỳ, phải xác định báo cáo dùng baseline nào.

### 2.2. Phân biệt trong phạm vi và ngoài phạm vi

Một mục chỉ được loại khỏi mẫu số khi có lý do được ghi nhận:

- Chức năng không nằm trong release.
- Nền tảng không được hỗ trợ.
- Yêu cầu đã bị thay thế hoặc hủy có phê duyệt.
- Hành vi được xác định không áp dụng cho cấu hình này.

Không loại mục chỉ vì chưa có test, khó kiểm tra hoặc môi trường chưa sẵn sàng. Đó là khoảng trống hoặc blocker cần được báo cáo.

### 2.3. Tránh mẫu số thay đổi âm thầm

Nếu một báo cáo có 90/100 yêu cầu được bao phủ, còn báo cáo khác có 90/95, không thể kết luận coverage tăng nếu chưa biết năm yêu cầu đã bị loại vì lý do gì.

Mỗi lần thay đổi mẫu số cần ghi:

- Mục được thêm hoặc loại.
- Lý do.
- Người phê duyệt.
- Thời điểm hiệu lực.
- Ảnh hưởng đến số liệu trước và sau.

### 2.4. Ví dụ phạm vi

Một release nền tảng học tập có baseline:

- 20 yêu cầu chức năng.
- 5 yêu cầu phi chức năng.
- 8 rủi ro đã được đánh giá.
- 3 trình duyệt và 2 kích thước viewport được hỗ trợ.

Các nhóm này có mẫu số riêng. Không nên cộng 20 + 5 + 8 + 6 thành một mẫu số 39 rồi báo một tỷ lệ chung nếu không có quy tắc trọng số và ý nghĩa được phê duyệt.

## 3. Phân biệt trạng thái coverage

Một báo cáo tốt không gộp mọi trạng thái vào hai nhóm PASS và FAIL.

| Trạng thái | Ý nghĩa | Cách báo cáo |
|---|---|---|
| Covered and passed | Có test phù hợp, đã chạy và đạt | Có bằng chứng PASS |
| Covered and failed | Có test phù hợp, đã chạy và thất bại | Có defect hoặc điều tra |
| Designed, not run | Có test nhưng chưa thực thi | Khoảng trống thực thi |
| Blocked | Không thể chạy do dependency, môi trường hoặc quyền | Nêu blocker và tác động |
| Not designed | Chưa có test phù hợp | Khoảng trống thiết kế |
| Partially covered | Chỉ một phần tiêu chí hoặc nhánh đã được kiểm tra | Nêu phần đã có và còn thiếu |
| Not applicable | Không áp dụng theo phạm vi đã phê duyệt | Nêu lý do và người xác nhận |
| Deferred | Có quyết định hoãn sang thời điểm khác | Nêu thời hạn và rủi ro tạm thời |
| Accepted risk | Chủ sở hữu có thẩm quyền chấp nhận rủi ro | Ghi người quyết định, căn cứ và điều kiện |

### 3.1. Không tính blocked là passed

Test bị chặn không cung cấp bằng chứng về hành vi. Nếu test bảo mật bị chặn vì thiếu tài khoản quyền thấp, không thể báo rằng yêu cầu phân quyền đã được kiểm tra.

### 3.2. Not applicable cần có căn cứ

Not applicable không phải cách đánh dấu một test khó hoặc chưa có thời gian. Cần chỉ ra:

- Điều kiện nào khiến mục không áp dụng.
- Nguồn quy định phạm vi.
- Người có thẩm quyền xác nhận.
- Phiên bản hoặc cấu hình áp dụng.

### 3.3. Partially covered phải nêu phần còn thiếu

Ví dụ, test đăng nhập đã kiểm tra mật khẩu đúng và sai nhưng chưa kiểm tra khóa tài khoản sau nhiều lần thất bại. Ghi “login covered” sẽ che mất khoảng trống về chính sách khóa tài khoản.

Hãy mô tả phần đã kiểm tra và phần chưa kiểm tra ở mức tiêu chí chấp nhận hoặc điều kiện cụ thể.

## 4. Tính coverage có mẫu số rõ ràng

Một tỷ lệ chỉ có ý nghĩa khi tử số, mẫu số và quy tắc tính được công bố.

### 4.1. Requirements coverage

Một cách tính phổ biến:

\[
Requirements\ Coverage =
\frac{\text{Số yêu cầu có ít nhất một test phù hợp}}
{\text{Tổng số yêu cầu trong baseline}}
\times 100\%
\]

Chỉ số này đo sự tồn tại của liên kết test, không chứng minh test đã chạy hoặc PASS.

### 4.2. Executed coverage

\[
Executed\ Coverage =
\frac{\text{Số test đã thực thi}}
{\text{Tổng số test trong phạm vi kế hoạch}}
\times 100\%
\]

Test bị blocked hoặc chưa chạy không nằm trong tử số. Cần định nghĩa rõ test bị skip theo cấu hình có nằm trong mẫu số hay không.

### 4.3. Pass rate

\[
Pass\ Rate =
\frac{\text{Số test PASS}}
{\text{Số test đã thực thi}}
\times 100\%
\]

Pass rate không đo mức độ bao phủ yêu cầu. Một suite chỉ có 10 test cho 100 yêu cầu có thể đạt 100% pass rate nhưng coverage rất thấp.

### 4.4. Risk coverage

Có thể báo số rủi ro ưu tiên cao đã có biện pháp kiểm tra và bằng chứng:

\[
High\ Risk\ Coverage =
\frac{\text{Số rủi ro cao có test phù hợp đã chạy}}
{\text{Tổng số rủi ro cao trong baseline}}
\times 100\%
\]

Nếu test chạy nhưng thất bại, rủi ro đã được kiểm tra nhưng chưa được kiểm soát thành công. Vì vậy nên báo thêm số rủi ro cao đã PASS, FAIL, BLOCKED và chưa có test.

### 4.5. Không gộp các tỷ lệ không tương đương

Requirements coverage, executed coverage, pass rate và code coverage có mẫu số khác nhau. Nếu trình bày trên dashboard, hãy đặt tên đầy đủ và mô tả ngắn cách tính.

## 5. Coverage theo yêu cầu và tiêu chí chấp nhận

Một yêu cầu thường có nhiều tiêu chí. Một test liên kết với yêu cầu không có nghĩa mọi tiêu chí đã được bao phủ.

### 5.1. Phân rã yêu cầu

Ví dụ yêu cầu ENR-01:

“Người học đủ điều kiện có thể ghi danh khóa học đang mở và còn chỗ.”

Các tiêu chí:

- AC-01: tài khoản đang hoạt động.
- AC-02: vai trò là người học.
- AC-03: đăng ký khóa học đang mở.
- AC-04: khóa học còn ít nhất một chỗ.
- AC-05: ghi danh được lưu đúng trạng thái.
- AC-06: không tạo ghi danh trùng.
- AC-07: event xác nhận chỉ phát khi ghi danh thành công.

Nếu test chỉ xác minh API trả 200, các tiêu chí về trạng thái, trùng lặp và event vẫn có thể chưa được kiểm tra.

### 5.2. Ma trận truy vết

| Requirement / AC | Test ID | Kỹ thuật | Trạng thái | Bằng chứng |
|---|---|---|---|---|
| AC-01 | ENR-001, ENR-002 | Equivalence | PASS | Report run 42 |
| AC-02 | ENR-003 | Decision table | PASS | Report run 42 |
| AC-03 | ENR-004, ENR-005 | State/negative | PASS | Report run 42 |
| AC-04 | ENR-006, ENR-007 | Boundary | PASS | Report run 42 |
| AC-05 | ENR-008 | State verification | PASS | DB assertion |
| AC-06 | ENR-009 | Duplicate request | BLOCKED | DB test environment unavailable |
| AC-07 | ENR-010 | Event assertion | Not designed | Chưa có event test harness |

Ma trận cho thấy yêu cầu đã có nhiều bằng chứng, nhưng AC-06 và AC-07 vẫn là khoảng trống. Không nên ghi toàn bộ ENR-01 là “covered” mà không có chú thích.

### 5.3. Truy vết hai chiều

Truy vết xuôi:

- Yêu cầu dẫn đến tiêu chí chấp nhận.
- Tiêu chí dẫn đến test.
- Test dẫn đến lần chạy và bằng chứng.

Truy vết ngược:

- Test phải có nguồn hoặc lý do tồn tại.
- Bằng chứng phải chỉ ra test và phiên bản.
- Defect phải liên kết tới test, yêu cầu hoặc rủi ro liên quan.

Truy vết hai chiều giúp phát hiện yêu cầu chưa có test và test không còn nguồn hoặc mục tiêu rõ ràng.

## 6. Coverage theo kỹ thuật thiết kế test

Một yêu cầu có thể được kiểm tra bằng nhiều kỹ thuật. Cần xem xét lớp dữ liệu và quy tắc nào đã được bao phủ.

### 6.1. Equivalence partitioning

Liệt kê các lớp tương đương và xác định lớp nào có đại diện test:

- Lớp hợp lệ.
- Lớp không hợp lệ.
- Lớp đặc biệt như rỗng, null hoặc không xác định.

Khoảng trống có thể là một lớp chưa có đại diện, hoặc đại diện không thực sự phân biệt được hành vi.

### 6.2. Boundary value analysis

Với giới hạn dung lượng tệp 20 MB, cần xác định:

- Dưới giới hạn.
- Đúng giới hạn.
- Trên giới hạn.
- Giá trị nhỏ nhất hoặc bằng 0 nếu có ý nghĩa.

Một test dùng tệp 10 MB không chứng minh biên 20 MB đã được kiểm tra.

### 6.3. Decision table

Liệt kê điều kiện và kết quả. Khoảng trống có thể nằm ở một quy tắc kết hợp chưa có test, ví dụ tài khoản bị khóa nhưng token vẫn còn hiệu lực.

### 6.4. State transition

Kiểm tra trạng thái, sự kiện kích hoạt, chuyển đổi hợp lệ và chuyển đổi bị cấm. Khoảng trống có thể là một chuyển đổi chưa được thử, trạng thái terminal hoặc hành vi lặp event.

### 6.5. Risk-based testing

Coverage theo rủi ro không chỉ đếm test. Cần xác định:

- Rủi ro nào đã có test.
- Test có tạo đúng điều kiện gây rủi ro không.
- Oracle có phát hiện hậu quả không.
- Test đã chạy trong môi trường đủ đại diện chưa.
- Bằng chứng còn hiệu lực với phiên bản hiện tại không.

### 6.6. Một kỹ thuật không thay thế mọi kỹ thuật khác

Một test giá trị biên có thể không kiểm tra chuyển trạng thái. Một test state transition có thể không kiểm tra mọi lớp dữ liệu. Báo cáo nên thể hiện khoảng trống theo kỹ thuật khi kỹ thuật đó là một phần của chiến lược đã thống nhất.

## 7. Coverage theo cấu trúc mã

Code coverage có ích để tìm đoạn mã chưa được thực thi, nhưng cần diễn giải đúng phạm vi.

### 7.1. Các mức thường gặp

- Statement coverage: câu lệnh đã được thực thi.
- Branch coverage: các nhánh quyết định đã được đi qua.
- Condition coverage: các điều kiện con đã nhận giá trị true và false theo định nghĩa công cụ.
- Function coverage: hàm đã được gọi.
- Path coverage: các đường đi được thực thi; số đường đi có thể rất lớn hoặc vô hạn khi có vòng lặp.

### 7.2. Khoảng trống code coverage

Ví dụ:

- Một nhánh xử lý timeout chưa được chạy.
- Một nhánh fallback khi enum không biết chưa được kích hoạt.
- Một handler chỉ chạy khi queue lỗi chưa được kiểm tra.
- Một đoạn cleanup chỉ chạy khi cancellation chưa được bao phủ.

Những khoảng trống này cần được liên hệ với yêu cầu và rủi ro. Một dòng code chưa chạy có thể là mã không còn dùng, nhưng cũng có thể là nhánh phục hồi quan trọng.

### 7.3. Code coverage không chứng minh assertion đúng

Test có thể chạy qua nhánh sai nhưng không kiểm tra kết quả. Ví dụ, test gọi hàm tính tiền và chỉ xác minh không có exception; nó có thể đạt statement coverage mà không phát hiện tổng tiền sai.

Hãy kết hợp code coverage với chất lượng oracle, mutation testing hoặc review assertion khi phù hợp.

### 7.4. Đọc code coverage theo module và rủi ro

Không chỉ nhìn một tỷ lệ toàn dự án. Xem:

- Module xử lý thanh toán.
- Phân quyền và xác thực.
- Ghi danh và quản lý chỗ.
- Xử lý bài nộp.
- Retry, timeout và cleanup.

Một vùng nhỏ có tác động cao nhưng coverage thấp có thể đáng ưu tiên hơn nhiều dòng tiện ích có coverage thấp.

## 8. Coverage theo dữ liệu, cấu hình và môi trường

Test có thể bao phủ chức năng nhưng chỉ chạy trên một bộ dữ liệu hoặc một môi trường.

### 8.1. Data coverage

Kiểm tra các nhóm dữ liệu quan trọng:

- Dữ liệu bình thường và dữ liệu biên.
- Dữ liệu rỗng, null hoặc thiếu trường.
- Dữ liệu lớn và nhiều bản ghi.
- Unicode, ký tự đặc biệt và định dạng địa phương.
- Dữ liệu lịch sử từ phiên bản cũ.
- Dữ liệu không nhất quán hoặc bị lỗi nếu hệ thống phải xử lý.

### 8.2. Configuration coverage

Ghi rõ các cấu hình:

- Feature flag bật/tắt.
- Vai trò và quyền.
- Tenant hoặc nhóm người dùng.
- Region và timezone.
- Cấu hình cache.
- Giới hạn rate và timeout.
- Phiên bản API hoặc schema.

Một chức năng có thể hoạt động với feature flag bật nhưng hỏng khi tắt. Nếu cả hai cấu hình đều được hỗ trợ, cần xác minh cả hai hoặc ghi rõ lý do loại trừ.

### 8.3. Platform coverage

Ví dụ ma trận:

| Nền tảng | Đăng nhập | Ghi danh | Nộp bài | Trạng thái |
|---|---|---|---|---|
| Browser A phiên bản hỗ trợ | PASS | PASS | PASS | Đã kiểm tra |
| Browser B phiên bản hỗ trợ | PASS | BLOCKED | Not run | Thiếu môi trường upload |
| Browser C phiên bản hỗ trợ | Not run | Not run | Not run | Chưa có agent test |
| Mobile viewport | PASS | PASS | Partial | Chưa kiểm tra file lớn |

Không gộp một nền tảng chưa chạy thành PASS chỉ vì nền tảng khác đã PASS.

### 8.4. Môi trường test không đại diện

Nếu test chạy trên fake service hoặc cấu hình nhỏ, báo cáo phải nêu giới hạn. Test có thể cung cấp bằng chứng về logic ứng dụng nhưng chưa chứng minh:

- Hiệu năng ở tải production.
- Transaction của database thật.
- TLS hoặc authentication thật.
- Khả năng phục hồi khi mất vùng.
- Hành vi của provider bên ngoài.

## 9. Xác định và phân loại coverage gap

Khoảng trống nên được mô tả cụ thể, không chỉ ghi “chưa đủ coverage”.

### 9.1. Nhóm khoảng trống

| Nhóm | Ví dụ |
|---|---|
| Requirement gap | Yêu cầu không có test liên kết |
| Acceptance gap | Có test cho yêu cầu nhưng thiếu một tiêu chí |
| Design gap | Chưa có test cho lớp dữ liệu hoặc chuyển trạng thái |
| Execution gap | Test đã thiết kế nhưng chưa chạy |
| Environment gap | Không có môi trường hoặc thiết bị cần thiết |
| Evidence gap | Test chạy nhưng không lưu được kết quả đáng tin cậy |
| Oracle gap | Không có expected result hoặc assertion đủ mạnh |
| Integration gap | Dependency thật hoặc ranh giới chưa được xác minh |
| Data gap | Chưa thử dữ liệu lịch sử, lớn, rỗng hoặc bất thường |
| Configuration gap | Chưa kiểm tra cấu hình được hỗ trợ |
| Non-functional gap | Thiếu kiểm thử hiệu năng, bảo mật hoặc phục hồi |
| Traceability gap | Test hoặc defect không liên kết được với nguồn |

### 9.2. Viết gap có thể hành động

Một mô tả tốt gồm:

- ID yêu cầu hoặc rủi ro.
- Điều kiện cụ thể chưa được kiểm tra.
- Bằng chứng hiện có.
- Lý do thiếu.
- Hậu quả có thể xảy ra.
- Hành động đề xuất.
- Chủ sở hữu và thời hạn.

Ví dụ:

“ENR-AC-06 chưa có bằng chứng chống ghi danh trùng khi hai request đồng thời. Test đơn luồng đã PASS; test concurrency bị BLOCKED vì môi trường database không cấp transaction isolation tương đương production. Rủi ro là có thể tạo hai enrollment cho cùng người học. Cần chạy integration test với database phù hợp trước khi phát hành luồng ghi danh; owner: nhóm Enrollment.”

### 9.3. Phân biệt gap và defect

- Gap: chưa có đủ kiểm tra hoặc bằng chứng.
- Defect: hành vi quan sát được không đáp ứng yêu cầu.
- Risk: khả năng và hậu quả của một sự kiện không mong muốn.

Một gap có thể tồn tại dù chưa phát hiện defect. Một defect có thể được phát hiện trong test đã bao phủ. Không dùng hai thuật ngữ thay thế nhau.

## 10. Đánh giá rủi ro còn lại

Rủi ro còn lại là phần rủi ro vẫn tồn tại sau các biện pháp đã thực hiện. Test có thể giảm bất định nhưng không loại bỏ mọi rủi ro.

### 10.1. Mô tả rủi ro

Một mô tả rủi ro hữu ích gồm:

- Tài sản hoặc mục tiêu bị ảnh hưởng.
- Sự kiện có thể xảy ra.
- Nguyên nhân hoặc điều kiện.
- Hậu quả.
- Biện pháp kiểm soát hiện có.
- Bằng chứng đã thu thập.
- Phần rủi ro còn lại.

Ví dụ:

“Nếu database gặp lỗi trong lúc ghi danh, có thể tạo trạng thái enrollment và reservation không nhất quán, vì thao tác cập nhật hai tài nguyên chưa được kiểm tra trong môi trường failover. Hậu quả là giữ chỗ sai hoặc người học không thể ghi danh lại.”

### 10.2. Đánh giá likelihood và impact

Có thể dùng ma trận định tính:

| Khả năng xảy ra | Mô tả gợi ý |
|---|---|
| Thấp | Hiếm gặp trong điều kiện vận hành dự kiến |
| Trung bình | Có thể xảy ra trong một số điều kiện thực tế |
| Cao | Có khả năng xảy ra thường xuyên hoặc dễ kích hoạt |

| Tác động | Mô tả gợi ý |
|---|---|
| Thấp | Ảnh hưởng nhỏ, dễ khôi phục, ít người dùng |
| Trung bình | Gián đoạn một nhóm chức năng hoặc cần can thiệp |
| Cao | Mất dữ liệu, sai thanh toán, vi phạm quyền hoặc gián đoạn diện rộng |

Nhóm có thể dùng thang điểm số nếu chính sách yêu cầu, nhưng cần định nghĩa từng mức và tránh tạo cảm giác chính xác giả.

### 10.3. Khả năng phát hiện

Khả năng phát hiện giúp đánh giá liệu lỗi có được nhận biết trước khi hậu quả lan rộng:

- Có metric hoặc alert không?
- Có audit trail không?
- Có thể đối soát dữ liệu không?
- Có rollback hoặc kill switch không?
- Người dùng có thể báo lỗi trước khi thiệt hại lớn không?

Một lỗi có tác động cao nhưng dễ phát hiện và phục hồi có thể có hồ sơ rủi ro khác với lỗi âm thầm làm sai dữ liệu trong thời gian dài.

### 10.4. Inherent risk và residual risk

- Inherent risk: rủi ro trước khi áp dụng biện pháp kiểm soát.
- Residual risk: rủi ro còn lại sau khi áp dụng biện pháp kiểm soát và đánh giá hiệu lực.

Không tự động giảm mức rủi ro chỉ vì đã viết thêm test. Cần xem test có thực thi được, có oracle phù hợp, có môi trường đại diện và có bằng chứng đáng tin cậy hay không.

### 10.5. Ví dụ đánh giá

| Rủi ro | Kiểm soát/bằng chứng | Khoảng trống còn lại | Mức rủi ro còn lại |
|---|---|---|---|
| Ghi danh trùng khi request đồng thời | Unit test và test đơn luồng PASS | Chưa có integration test concurrency với DB thật | Cao cho tới khi xác minh |
| Tìm kiếm chậm khi tải cao | Load test ở 100 người dùng | Mục tiêu release là 300 người dùng | Trung bình/cao tùy tải dự kiến |
| Người học đọc bài của người khác | API authorization test PASS | Chưa kiểm tra mọi endpoint tải tệp | Cao nếu endpoint chưa xác minh |
| Bài nộp mất sau failover | Backup và restore test gần nhất | Chưa thử kịch bản lỗi sau xác nhận lưu | Cần đánh giá theo RPO |

Mức rủi ro cần được chủ sở hữu xác nhận theo chính sách của tổ chức. Bảng minh họa cách trình bày, không phải kết luận định lượng mặc định.

## 11. Biện pháp xử lý khoảng trống và rủi ro

Không phải mọi gap đều cần cùng một hành động. Chọn biện pháp dựa trên nguyên nhân và hậu quả.

### 11.1. Bổ sung kiểm thử

Phù hợp khi:

- Có thể tạo test bằng dữ liệu hoặc môi trường sẵn có.
- Thiếu lớp tương đương, biên, trạng thái hoặc tổ hợp.
- Thiếu assertion về tác dụng phụ.
- Thiếu kiểm tra regression.

### 11.2. Bổ sung môi trường hoặc công cụ

Phù hợp khi:

- Cần database hoặc broker thật.
- Cần thiết bị hoặc trình duyệt được hỗ trợ.
- Cần load generator hoặc dữ liệu đại diện.
- Cần instrumentation để lưu trace và metric.

### 11.3. Giảm phạm vi hoặc trì hoãn phát hành

Có thể phù hợp khi:

- Rủi ro cao chưa được kiểm soát.
- Chức năng có thể tách khỏi release.
- Không thể thu thập bằng chứng cần thiết trước thời hạn.
- Có phương án vô hiệu hóa hoặc giới hạn người dùng.

Quyết định cần được chủ sở hữu sản phẩm và người có thẩm quyền chấp nhận.

### 11.4. Chấp nhận rủi ro

Chấp nhận rủi ro không xóa bỏ rủi ro. Hồ sơ cần ghi:

- Mô tả và mức rủi ro.
- Lý do chấp nhận.
- Người có thẩm quyền.
- Phạm vi và thời hạn.
- Điều kiện theo dõi.
- Tín hiệu kích hoạt xem xét lại.
- Kế hoạch ứng phó hoặc rollback.

Người kiểm thử cung cấp bằng chứng và đánh giá; quyết định chấp nhận rủi ro thuộc chủ sở hữu có thẩm quyền theo quy trình.

### 11.5. Theo dõi sau phát hành

Nếu phát hành với rủi ro còn lại:

- Xác định metric hoặc alert theo dõi.
- Đặt ngưỡng kích hoạt hành động.
- Giao owner và thời hạn.
- Có kế hoạch rollback hoặc tắt tính năng.
- Xác định khi nào cần chạy lại test.

Không ghi “monitor in production” chung chung mà không nêu điều gì được theo dõi và ai phản ứng.

## 12. Ma trận truy vết từ rủi ro đến bằng chứng

Ma trận này nối mục tiêu, rủi ro và kết quả kiểm thử.

| Risk ID | Yêu cầu | Kịch bản rủi ro | Test ID | Kết quả | Residual risk |
|---|---|---|---|---|---|
| R-ENR-01 | ENR-AC-06 | Hai request tạo ghi danh trùng | ENR-CONC-01 | BLOCKED | Cao |
| R-PAY-02 | PAY-AC-04 | Retry sau timeout thu tiền hai lần | PAY-IDEM-03 | PASS | Thấp, còn phụ thuộc provider |
| R-SEC-03 | SEC-AC-02 | Người học đọc bài của người khác | SEC-DOC-05 | PASS | Thấp trong endpoint đã kiểm tra |
| R-SUB-04 | SUB-AC-08 | Bài nộp mất sau failover | SUB-REC-02 | Not run | Chưa đánh giá đủ |

### 12.1. Một rủi ro có thể có nhiều test

Rủi ro concurrency có thể cần:

- Unit test logic.
- Integration test với database thật.
- Stress test.
- Kiểm tra invariant sau nhiều request.
- Test retry và phục hồi.

Không nên đánh dấu rủi ro “covered” chỉ vì có một test liên kết nếu test đó không kiểm tra điều kiện gây rủi ro.

### 12.2. Một test có thể giảm nhiều rủi ro

Một test phục hồi có thể kiểm tra tính toàn vẹn dữ liệu, idempotency và availability. Tuy nhiên, cần liên kết riêng từng mục tiêu và assertion để tránh ghi nhận coverage quá mức.

### 12.3. Bằng chứng phải có định danh

Ghi:

- Test run ID.
- Phiên bản ứng dụng.
- Baseline yêu cầu.
- Môi trường và cấu hình.
- Thời điểm chạy.
- Kết quả và artifact.
- Defect hoặc ngoại lệ liên quan.

Một ảnh chụp dashboard không có thời điểm, phiên bản hoặc nguồn metric có thể không đủ để chứng minh kết quả thuộc release đang đánh giá.

## 13. Trình bày khoảng trống bằng dashboard và báo cáo

Dashboard cần giúp người đọc tìm ra quyết định cần đưa ra. Tránh chỉ trình bày một vòng tròn phần trăm xanh.

### 13.1. Phần tổng quan

Có thể trình bày:

- Số yêu cầu trong baseline.
- Số yêu cầu có test liên kết.
- Số yêu cầu có test đã chạy.
- Số yêu cầu có bằng chứng PASS.
- Số yêu cầu có phần coverage chưa hoàn tất.
- Số test FAIL, BLOCKED và NOT RUN.
- Số rủi ro cao chưa có bằng chứng đủ mạnh.

### 13.2. Phân tách theo mức độ rủi ro

Ví dụ:

| Mức rủi ro | Tổng | Có bằng chứng PASS | FAIL | BLOCKED/Not run |
|---|---:|---:|---:|---:|
| Cao | 8 | 5 | 1 | 2 |
| Trung bình | 12 | 9 | 1 | 2 |
| Thấp | 20 | 16 | 0 | 4 |

Bảng này làm rõ các khoảng trống quan trọng hơn tổng pass rate. Các con số phải lấy từ dữ liệu thực của chu kỳ kiểm thử; không dùng ví dụ minh họa làm báo cáo thực tế.

### 13.3. Danh sách gap có thể hành động

Mỗi gap nên có:

| Trường | Nội dung |
|---|---|
| Gap ID | Mã duy nhất |
| Requirement/Risk ID | Nguồn liên quan |
| Gap description | Điều kiện chưa được xác minh |
| Evidence | Test và kết quả hiện có |
| Reason | Vì sao chưa kiểm tra |
| Impact | Hậu quả nếu có lỗi |
| Likelihood | Khả năng xảy ra theo đánh giá |
| Residual level | Mức rủi ro còn lại |
| Action | Bổ sung test, môi trường, giảm phạm vi hoặc chấp nhận |
| Owner | Người chịu trách nhiệm |
| Due date | Thời hạn |
| Decision | Trạng thái quyết định |

### 13.4. Không dùng màu thay cho giải thích

Màu xanh, vàng hoặc đỏ có thể hỗ trợ đọc nhanh, nhưng cần có nhãn và định nghĩa. Người đọc phải hiểu tại sao một mục màu đỏ và hành động nào cần thực hiện.

## 14. Ví dụ báo cáo coverage cho release nền tảng học tập

Giả sử baseline release có:

- 20 yêu cầu chức năng.
- 5 yêu cầu phi chức năng.
- 8 rủi ro ưu tiên cao.

Kết quả minh họa:

| Nhóm | Tổng | Có test | Đã chạy | PASS | Gap chính |
|---|---:|---:|---:|---:|---|
| Chức năng | 20 | 19 | 18 | 17 | Một yêu cầu chưa có test; một test chưa chạy |
| Phi chức năng | 5 | 4 | 3 | 2 | Thiếu kiểm thử phục hồi và tải đỉnh |
| Rủi ro cao | 8 | 7 | 6 | 5 | Một rủi ro concurrency bị block; một rủi ro chưa có test |

Không nên cộng các hàng để tính một tỷ lệ tổng vì nhóm yêu cầu và rủi ro có thể chồng lấn. Một yêu cầu chức năng có thể liên kết với nhiều rủi ro.

### 14.1. Tóm tắt điều hành

“Phần lớn luồng chức năng chính đã có test và đã thực thi. Tuy nhiên, release vẫn còn hai khoảng trống đáng chú ý: tính nguyên tử của ghi danh đồng thời chưa được xác minh với database thật; khả năng phục hồi bài nộp sau failover chưa có kết quả cho phiên bản hiện tại. Các test đơn luồng về ghi danh và nộp bài đã PASS, nhưng không thay thế được bằng chứng cho hai tình huống này. Đề xuất hoàn tất integration test concurrency và recovery test trước khi mở rộng phát hành. Nếu không thể hoàn tất, chủ sở hữu cần quyết định phạm vi hạn chế, biện pháp theo dõi và chấp nhận rủi ro bằng văn bản.”

### 14.2. Gap chi tiết

**GAP-ENR-01 — Ghi danh đồng thời**

- Nguồn: ENR-AC-06, R-ENR-01.
- Đã có: unit test và test đơn luồng PASS.
- Thiếu: test hai request cùng tranh chỗ bằng database thật.
- Lý do: môi trường integration hiện tại không có cấu hình transaction phù hợp.
- Tác động: có thể vượt sức chứa hoặc tạo ghi danh trùng.
- Hành động: bổ sung database test tương đương và chạy concurrency test.
- Owner: nhóm Enrollment.

**GAP-SUB-02 — Phục hồi bài nộp**

- Nguồn: SUB-AC-08, R-SUB-04.
- Đã có: test upload và đọc lại trong hoạt động bình thường PASS.
- Thiếu: test failover sau khi hệ thống xác nhận đã lưu.
- Lý do: chưa có môi trường phục hồi đại diện.
- Tác động: có thể mất dữ liệu đã xác nhận hoặc tạo trạng thái không nhất quán.
- Hành động: chạy recovery test, đối chiếu hash và audit trail.
- Owner: nhóm Storage/Operations.

### 14.3. Quyết định

Trạng thái từng gap có thể là:

- Open: cần xử lý trước mốc quyết định.
- Mitigated: đã có biện pháp giảm rủi ro, cần bằng chứng.
- Accepted: chủ sở hữu chấp nhận rủi ro trong phạm vi và thời hạn xác định.
- Deferred: chuyển sang mốc sau, có owner và deadline.
- Closed: đã có bằng chứng đáp ứng tiêu chí hoặc phạm vi đã được phê duyệt thay đổi.

Không chuyển gap sang Closed chỉ vì đã tạo ticket hoặc viết test; cần bằng chứng phù hợp với tiêu chí.

## 15. Cách diễn đạt giới hạn bằng chứng

Ngôn ngữ trong báo cáo cần phân biệt điều đã biết, điều chưa biết và điều được suy luận.

### 15.1. Cách diễn đạt phù hợp

- “Đã kiểm tra luồng ghi danh tuần tự với 500 bộ dữ liệu trong môi trường staging.”
- “Chưa có bằng chứng cho hai request đồng thời tranh chỗ bằng database production-equivalent.”
- “Test API authorization PASS cho endpoint tải bài nộp; endpoint export chưa được kiểm tra.”
- “Không quan sát thấy lỗi trong 10.000 lần chạy stress với cấu hình đã ghi.”
- “Rủi ro mất bài nộp sau failover vẫn chưa được đánh giá đầy đủ.”

### 15.2. Tránh kết luận quá mức

Không nên viết:

- “Hệ thống hoàn toàn an toàn.”
- “Không còn lỗi.”
- “100% chất lượng.”
- “Không thể mất dữ liệu.”
- “Concurrency đã được kiểm tra đầy đủ” nếu chỉ chạy một lịch.
- “Bảo mật đã PASS” chỉ vì scanner không phát hiện cảnh báo.

Thay vào đó, nêu phạm vi, phương pháp, bằng chứng và giới hạn.

### 15.3. Phân biệt không phát hiện và không tồn tại

“Không phát hiện lỗi trong phạm vi test” là kết luận dựa trên bằng chứng. “Không tồn tại lỗi” là khẳng định tuyệt đối thường không thể chứng minh bằng một tập test hữu hạn.

## 16. Khi nào cần thêm test và khi nào cần chấp nhận rủi ro?

Quyết định phụ thuộc mức rủi ro, chi phí kiểm tra và khả năng giảm thiểu.

### 16.1. Ưu tiên bổ sung test khi

- Hậu quả tiềm tàng cao.
- Lỗi có thể ảnh hưởng dữ liệu, tiền hoặc quyền truy cập.
- Có thể tạo điều kiện kiểm thử đại diện.
- Test mới có khả năng thay đổi quyết định phát hành.
- Gap liên quan yêu cầu bắt buộc hoặc cam kết bên ngoài.

### 16.2. Có thể cân nhắc chấp nhận rủi ro khi

- Rủi ro được hiểu và định lượng/định tính rõ.
- Có biện pháp giảm thiểu hoặc giới hạn phạm vi.
- Chủ sở hữu có thẩm quyền chấp nhận.
- Có thời hạn, điều kiện theo dõi và phương án ứng phó.
- Không vi phạm yêu cầu bắt buộc hoặc chính sách không thể miễn trừ.

### 16.3. Không dùng chấp nhận rủi ro để đổi tên một blocker

Nếu test không chạy do thiếu môi trường, đó vẫn là gap. Chỉ khi người có thẩm quyền quyết định chấp nhận rủi ro phát sinh từ gap, hồ sơ mới có trạng thái accepted risk. Ghi rõ quyết định và người chịu trách nhiệm.

## 17. Duy trì coverage và truy vết qua thay đổi

Coverage không phải báo cáo chỉ lập một lần trước release. Nó thay đổi khi yêu cầu, test, code, dữ liệu hoặc nền tảng được cập nhật.

### 17.1. Khi yêu cầu thay đổi

- Xác định test nào bị ảnh hưởng.
- Kiểm tra expected result còn đúng không.
- Xác định liên kết yêu cầu đã lỗi thời.
- Bổ sung hoặc bỏ test có lý do.
- Cập nhật baseline và báo cáo coverage.

### 17.2. Khi test bị xóa hoặc vô hiệu hóa

Ghi lý do:

- Trùng lặp có bằng chứng.
- Hành vi đã bị loại bỏ.
- Test được thay bằng test khác mạnh hơn.
- Test không ổn định cần sửa.

Không xóa test đang FAIL hoặc flaky chỉ để tăng pass rate.

### 17.3. Khi thay đổi môi trường hỗ trợ

Nếu thêm trình duyệt, thiết bị, region hoặc API version mới, cập nhật ma trận configuration coverage. Nếu ngừng hỗ trợ, ghi quyết định và mốc hiệu lực.

### 17.4. Kiểm tra truy vết tự động

Có thể dùng công cụ để phát hiện:

- Yêu cầu không có test liên kết.
- Test không có nguồn.
- Defect không liên kết với yêu cầu hoặc test.
- Test đã xóa nhưng vẫn được tham chiếu.
- Test chưa chạy trong baseline hiện tại.
- Risk cao không có test hoặc biện pháp kiểm soát.

Tự động hóa giúp tìm liên kết thiếu, nhưng người có trách nhiệm vẫn cần xác minh chất lượng và ý nghĩa của liên kết.

## 18. Mẫu báo cáo coverage gap và residual risk

~~~text
RELEASE / BUILD:
BASELINE VERSION:
TEST ENVIRONMENT:
REPORT DATE:
SCOPE:
OUT OF SCOPE (with approval):

1. COVERAGE SUMMARY
- Requirements in baseline:
- Requirements with linked tests:
- Requirements with executed tests:
- Requirements with passing evidence:
- Tests passed / failed / blocked / not run:
- High risks with passing evidence:
- Coverage definitions and denominators:

2. IMPORTANT GAPS
- Gap ID:
- Requirement / Risk ID:
- Missing condition:
- Existing evidence:
- Reason:
- Potential impact:
- Proposed action:
- Owner:
- Due date:

3. RESIDUAL RISKS
- Risk ID:
- Scenario and cause:
- Existing controls:
- Evidence:
- Likelihood:
- Impact:
- Detectability:
- Residual level:
- Mitigation / monitoring:
- Decision owner:
- Acceptance expiry or review date:

4. RELEASE DECISION
- Open blockers:
- Accepted risks:
- Conditions for release:
- Rollback / containment:
- Decision and approver:

5. LIMITATIONS
- Unverified versions / platforms:
- Unrepresentative environments:
- Data or workload limitations:
- Tests not executed:
- Assumptions:
~~~

Đây là cấu trúc tham khảo. Điều chỉnh trường theo quy trình quản trị của tổ chức, nhưng không bỏ phần định nghĩa phạm vi, bằng chứng, gap và quyết định.

## 19. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Báo một tỷ lệ coverage duy nhất | Che khuất mẫu số và loại coverage | Tách requirements, execution, pass, risk và code coverage |
| Tính test có liên kết là đã PASS | Nhầm thiết kế với bằng chứng thực thi | Báo riêng designed, executed và passed |
| Tính blocked là covered | Che giấu thiếu bằng chứng | Giữ trạng thái blocked và nêu nguyên nhân |
| Loại yêu cầu khó kiểm thử khỏi mẫu số | Tăng coverage giả tạo | Chỉ loại theo quyết định phạm vi có căn cứ |
| Không phân rã acceptance criteria | Một test hời hợt đại diện cả yêu cầu | Truy vết đến từng tiêu chí |
| Chỉ nhìn code coverage | Bỏ qua assertion và hành vi nghiệp vụ | Kết hợp requirement/risk coverage |
| Gọi gap là defect | Nhầm thiếu bằng chứng với lỗi đã quan sát | Phân biệt gap, defect và risk |
| Gọi rủi ro đã có test là đã xử lý | Test có thể chưa chạy hoặc không đủ mạnh | Đánh giá oracle, môi trường và kết quả |
| Chấp nhận rủi ro không có owner | Không ai chịu trách nhiệm theo dõi | Ghi approver, owner và thời hạn |
| Chỉ ghi “monitor after release” | Không có tín hiệu hoặc hành động rõ | Định nghĩa metric, ngưỡng và runbook |
| Đóng gap khi đã tạo ticket | Không có bằng chứng hoàn tất | Chỉ đóng khi tiêu chí được đáp ứng hoặc phạm vi được duyệt |
| Không lưu baseline và phiên bản | Số liệu không thể so sánh | Gắn báo cáo với release và requirement baseline |

## 20. Quy trình trình bày coverage gap và residual risk

1. Chốt baseline, release và phạm vi đánh giá.
2. Xác định từng loại coverage và mẫu số.
3. Thu thập liên kết requirement, acceptance criteria, risk, test và evidence.
4. Phân loại trạng thái từng test và từng tiêu chí.
5. Xác định gap theo yêu cầu, kỹ thuật, thực thi, môi trường, dữ liệu và oracle.
6. Kiểm tra chất lượng bằng chứng, không chỉ sự tồn tại của test.
7. Đánh giá likelihood, impact và khả năng phát hiện cho rủi ro còn lại.
8. Đề xuất bổ sung test, môi trường, giảm phạm vi, mitigation hoặc chấp nhận.
9. Gán owner, deadline và điều kiện theo dõi.
10. Trình bày tổng quan cùng danh sách gap có thể hành động.
11. Ghi rõ giới hạn, giả định và điều chưa được xác minh.
12. Lưu quyết định và cập nhật khi baseline hoặc sản phẩm thay đổi.

## 21. Checklist rà soát báo cáo

- [ ] Baseline và phạm vi báo cáo có phiên bản rõ ràng.
- [ ] Mẫu số của từng tỷ lệ coverage được định nghĩa.
- [ ] Requirements coverage, execution coverage, pass rate và code coverage được tách riêng.
- [ ] Yêu cầu được phân rã đến tiêu chí chấp nhận cần thiết.
- [ ] Trạng thái PASS, FAIL, BLOCKED, NOT RUN, PARTIAL và N/A được phân biệt.
- [ ] N/A có lý do và xác nhận phù hợp.
- [ ] Test có assertion và oracle đủ mạnh cho hành vi cần chứng minh.
- [ ] Các lớp tương đương, biên, trạng thái và tổ hợp quan trọng được xem xét.
- [ ] Môi trường, dữ liệu và cấu hình được ghi rõ.
- [ ] Rủi ro cao được liên kết đến test và bằng chứng cụ thể.
- [ ] Gap mô tả điều kiện chưa kiểm tra, lý do và tác động.
- [ ] Defect, gap và risk không bị dùng thay thế nhau.
- [ ] Residual risk có likelihood, impact và khả năng phát hiện theo quy ước.
- [ ] Biện pháp giảm thiểu có owner và thời hạn.
- [ ] Accepted risk có approver, phạm vi và ngày xem xét lại.
- [ ] Điều kiện theo dõi sau phát hành có metric và ngưỡng.
- [ ] Báo cáo không tuyên bố tuyệt đối vượt quá bằng chứng.
- [ ] Test, yêu cầu, risk và evidence có liên kết hai chiều.
- [ ] Thay đổi baseline hoặc mẫu số được ghi nhận.
- [ ] Có quyết định phát hành và điều kiện/giới hạn đi kèm.

## Kết luận

Trình bày coverage gap và residual risk đòi hỏi nhiều hơn một tỷ lệ phần trăm. Hãy xác định baseline, loại coverage và mẫu số; phân biệt test được thiết kế, đã chạy, PASS, FAIL và BLOCKED; rồi truy vết từng yêu cầu và rủi ro đến bằng chứng cụ thể. Mỗi khoảng trống cần mô tả điều kiện chưa kiểm tra, lý do, tác động và hành động. Rủi ro còn lại cần có đánh giá, biện pháp theo dõi, owner và quyết định của người có thẩm quyền. Báo cáo trung thực về giới hạn giúp nhóm đưa ra quyết định phát hành dựa trên bằng chứng, đồng thời tránh biến “chưa phát hiện lỗi” thành lời khẳng định rằng không còn rủi ro.
