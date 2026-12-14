# Skipped hoặc aborted không cung cấp cùng bằng chứng với ca đã đạt

## Mục tiêu học tập

Một báo cáo kiểm thử có thể hiển thị nhiều trạng thái: PASS, FAIL, SKIPPED, ABORTED, BLOCKED hoặc NOT RUN. Các trạng thái này mô tả những điều khác nhau về việc test có được thực hiện hay không và nhóm đã thu được bằng chứng đến mức nào. Nếu một ca bị bỏ qua hoặc bị ngắt được tính như ca đã đạt, báo cáo sẽ phóng đại mức xác minh. Nếu mọi trạng thái không đạt đều bị gộp thành FAIL, nhóm lại có thể quy lỗi cho sản phẩm dù test chưa thực sự kiểm tra hành vi cần thiết.

Một ca PASS cung cấp bằng chứng rằng các bước và oracle bắt buộc đã được thực hiện trong điều kiện đã ghi nhận và kết quả phù hợp với expected result. SKIPPED hoặc ABORTED không cung cấp bằng chứng tương đương. Chúng có thể để lại một số quan sát hữu ích, nhưng chưa chứng minh toàn bộ mục tiêu của ca đã đạt.

Sau bài học, người học có thể:

- Phân biệt PASS, FAIL, SKIPPED, ABORTED, BLOCKED và NOT RUN.
- Phân biệt trạng thái thực thi với kết luận về hành vi sản phẩm.
- Xác định bằng chứng nào được thu trước khi một ca bị bỏ qua hoặc ngắt.
- Ghi nhận lý do, phạm vi và bước cuối cùng đã hoàn tất.
- Đánh giá ảnh hưởng của skipped/aborted đến coverage và quyết định phát hành.
- Xử lý suite bị dừng, timeout, hủy thủ công hoặc mất môi trường.
- Báo cáo retry và kết quả từng attempt mà không che giấu lần chạy đầu.
- Liên kết trạng thái thực thi với defect, rủi ro và kế hoạch chạy bù.

## 1. Kết quả kiểm thử là một tuyên bố dựa trên bằng chứng

Một test case thường có mục tiêu, tiền điều kiện, bước thực hiện, expected result và cách thu thập actual result. Kết luận PASS chỉ có ý nghĩa khi những phần bắt buộc của ca đã được thực hiện và có bằng chứng đủ để đối chiếu.

Ví dụ, test kiểm tra khách hàng có thể hủy đơn đang ở trạng thái PENDING:

1. Tạo đơn PENDING thuộc khách hàng.
2. Đăng nhập bằng đúng khách hàng.
3. Gửi yêu cầu hủy đơn.
4. Đọc lại trạng thái đơn.
5. Xác minh trạng thái là CANCELLED và không tạo shipment.

Nếu test chỉ tạo được đơn rồi runner bị dừng trước bước gửi yêu cầu, nhóm mới có bằng chứng về setup. Chưa có bằng chứng về hành vi hủy đơn. Nếu test gửi yêu cầu nhưng bị ngắt trước khi đọc trạng thái, đã có bằng chứng về request được gửi, nhưng chưa đủ để kết luận trạng thái cuối đúng.

### 1.1. PASS không có nghĩa là đã chạy một phần

PASS nghĩa là tất cả bước và điều kiện quyết định thuộc phạm vi của test đã được thực hiện, các assertion bắt buộc đã được đánh giá và actual result đáp ứng expected result. Nếu một assertion quan trọng chưa chạy, không thể kết luận toàn bộ ca PASS.

Một số test có thể có bước tùy chọn hoặc nhánh không áp dụng. Khi đó, quy tắc phải được xác định trước: nhánh nào là điều kiện bắt buộc, nhánh nào có thể bỏ qua và cách ghi nhận. Không tự coi bước chưa chạy là đạt chỉ vì các bước đã chạy đều thành công.

### 1.2. Bằng chứng có phạm vi

Bằng chứng luôn gắn với:

- Test ID và mục tiêu.
- Build, môi trường và cấu hình.
- Dữ liệu và tiền điều kiện.
- Các bước thực sự đã chạy.
- Oracle hoặc assertion đã được đánh giá.
- Thời điểm và execution ID.

Một log HTTP 200 có thể chứng minh request nhận được response thành công ở tầng HTTP. Nó không tự chứng minh dữ liệu được lưu đúng hoặc toàn bộ quy tắc nghiệp vụ đã đạt.

## 2. Phân biệt các trạng thái thường dùng

Tên trạng thái có thể khác giữa test management tool, framework và pipeline. Nhóm cần định nghĩa mapping nhất quán. Bảng dưới đây mô tả cách hiểu phổ biến:

| Trạng thái | Ý nghĩa | Bằng chứng về mục tiêu test |
| --- | --- | --- |
| PASS | Ca hoàn tất các bước bắt buộc và actual result khớp expected result | Có bằng chứng đạt trong phạm vi đã kiểm tra |
| FAIL | Ca thực hiện đến điểm có thể đánh giá và quan sát được sai lệch so với oracle | Có bằng chứng về failure cần điều tra |
| SKIPPED | Ca được chủ động bỏ qua hoặc điều kiện skip được áp dụng trước khi thực hiện mục tiêu | Không có bằng chứng rằng mục tiêu đã đạt |
| ABORTED | Ca đã bắt đầu nhưng bị ngắt trước khi hoàn tất hoặc trước khi có đủ kết luận | Có thể có bằng chứng một phần, chưa chứng minh toàn bộ mục tiêu |
| BLOCKED | Không thể thực hiện vì tiền điều kiện hoặc phụ thuộc bắt buộc không sẵn sàng | Chưa thu được bằng chứng về hành vi mục tiêu |
| NOT RUN | Ca nằm trong phạm vi dự kiến nhưng chưa được khởi chạy | Không có bằng chứng thực thi |

Các dự án có thể dùng thêm trạng thái như IN PROGRESS, INCONCLUSIVE hoặc PARTIALLY EXECUTED. Điều quan trọng là không gộp các trạng thái chưa có kết luận vào PASS.

### 2.1. SKIPPED

SKIPPED thường có nghĩa ca không được thực hiện do quyết định có chủ đích hoặc điều kiện áp dụng:

- Test chỉ dành cho một nền tảng khác.
- Feature flag không bật trong cấu hình đang kiểm tra.
- Test được tạm loại khỏi suite theo quyết định có owner.
- Một điều kiện tiền đề được xác nhận không áp dụng.
- Nhóm chọn bỏ qua để xử lý một sự cố đã biết.

Lý do skip phải được ghi. Skipped không giải thích vì sao ca bị bỏ qua, ai quyết định, rủi ro nào được chấp nhận hoặc khi nào cần chạy lại.

### 2.2. ABORTED

ABORTED nghĩa là ca đã bắt đầu nhưng bị dừng trước khi hoàn tất. Nguyên nhân có thể là:

- Người vận hành hủy run.
- Runner hoặc process bị kill.
- Mất kết nối hoặc môi trường bị dừng.
- Timeout ở cấp suite hoặc job.
- Sự cố nghiêm trọng khiến không thể tiếp tục an toàn.
- Một bước setup hoặc thao tác làm mất điều kiện để thực hiện các bước còn lại.

Ca ABORTED có thể có log, request, response hoặc assertion đã chạy. Những bằng chứng này vẫn có giá trị cho phần đã thực hiện, nhưng không được mở rộng thành kết luận PASS cho toàn bộ ca.

### 2.3. BLOCKED và NOT RUN

BLOCKED thường dùng khi có lý do cụ thể ngăn việc thực hiện, ví dụ sandbox thanh toán không hoạt động hoặc tài khoản test chưa được cấp quyền. NOT RUN thường chỉ ca chưa được khởi chạy trong phạm vi đã lên kế hoạch, chẳng hạn pipeline bị dừng trước khi đến suite đó.

Một số nhóm dùng BLOCKED cho cả trường hợp chưa thể bắt đầu và trường hợp đang chạy rồi bị phụ thuộc ngăn cản. Nếu vậy, cần ghi thêm execution phase để người đọc biết test đã bắt đầu đến đâu.

### 2.4. FAIL không đồng nghĩa với ABORTED

Nếu test đã thực hiện assertion và phát hiện actual result sai, đó là bằng chứng FAIL. Nếu sau đó suite bị hủy, trạng thái suite có thể là ABORTED trong khi test case cụ thể vẫn là FAIL.

Không xóa failure đã quan sát chỉ vì run tổng thể bị dừng. Ghi riêng trạng thái của từng test và trạng thái của suite/job.

## 3. Hai trục: trạng thái thực thi và kết luận

Một cách giảm nhầm lẫn là tách:

1. **Execution state:** test chưa bắt đầu, đang chạy, đã hoàn tất hay bị ngắt.
2. **Test verdict:** kết quả hành vi đã được đánh giá là đạt, không đạt hay chưa đủ bằng chứng.

Ví dụ:

| Execution state | Verdict | Ví dụ |
| --- | --- | --- |
| Hoàn tất | PASS | Mọi assertion bắt buộc đều đạt |
| Hoàn tất | FAIL | Assertion phát hiện số tiền sai |
| Chưa bắt đầu | Chưa có verdict | Ca bị skip hoặc chưa được schedule |
| Đã bắt đầu, chưa hoàn tất | Chưa có verdict toàn ca | Runner bị kill trước assertion cuối |
| Đã bắt đầu, đã có failure | FAIL đã quan sát; run có thể bị abort sau đó | Assertion đầu phát hiện lỗi, job bị dừng |

Không phải công cụ nào cũng lưu hai trục riêng. Nếu tool chỉ có một trường status, quy ước của nhóm cần bảo toàn thông tin tương đương trong reason, event hoặc report metadata.

### 3.1. Ví dụ suite bị abort sau một failure

Giả sử suite có 20 test. Test T-04 phát hiện tổng tiền sai và được đánh dấu FAIL. Sau đó database test bị ngắt, khiến T-05 đến T-20 không thể chạy.

Kết quả đúng có thể là:

- T-01 đến T-03: PASS.
- T-04: FAIL.
- T-05 đến T-20: BLOCKED hoặc NOT RUN tùy test đã bắt đầu hay chưa.
- Suite: ABORTED.

Không nên gán tất cả 20 test thành ABORTED rồi làm mất failure T-04. Cũng không nên đánh dấu cả suite FAIL nếu báo cáo cần phân biệt nguyên nhân dừng với các kết quả test đã có.

## 4. Bằng chứng của ca PASS khác với ca SKIPPED hoặc ABORTED

### 4.1. Bằng chứng của PASS

Một ca PASS thường cần:

- Tiền điều kiện đã được xác minh.
- Đầu vào và dữ liệu thực tế được ghi nhận.
- Các bước bắt buộc đã thực hiện.
- Expected result hoặc oracle có nguồn rõ.
- Actual result được quan sát ở điểm phù hợp.
- Assertion bắt buộc đã được đánh giá.
- Không có bước quan trọng chưa chạy.
- Execution metadata cho phép truy vết.

Không nhất thiết mọi test đều cần screenshot, log và trace. Loại bằng chứng phụ thuộc mục tiêu. Nhưng phải có đủ bằng chứng để người khác hiểu vì sao kết luận PASS hợp lý.

### 4.2. Bằng chứng của SKIPPED

Với SKIPPED, nên lưu:

- Test ID và mục tiêu chưa được kiểm tra.
- Lý do skip cụ thể.
- Điều kiện hoặc quyết định dẫn đến skip.
- Người hoặc chính sách quyết định.
- Thời điểm và phạm vi ảnh hưởng.
- Rủi ro/requirement chưa có bằng chứng.
- Điều kiện hoặc thời điểm dự kiến chạy lại.

Nếu skip do không áp dụng, cần lưu căn cứ cho kết luận không áp dụng. Nếu skip vì thiếu thời gian hoặc môi trường, requirement vẫn chưa được xác minh trong run đó.

### 4.3. Bằng chứng của ABORTED

Với ABORTED, cần lưu:

- Bước cuối cùng đã hoàn tất.
- Bước đang thực hiện khi bị ngắt.
- Lý do và thời điểm abort.
- Assertion nào đã được đánh giá.
- Request/response hoặc side effect đã xảy ra.
- Trạng thái dữ liệu trước và sau nếu quan sát được.
- Artifact còn thiếu vì run bị dừng.
- Cách khôi phục và chạy lại an toàn.

Nếu test có side effect, phải xác định thao tác đã commit hay chưa. Không giả định hủy runner đồng nghĩa giao dịch đã rollback.

## 5. Không biến phần đã chạy thành bằng chứng cho phần chưa chạy

Một ca có thể gồm nhiều bước với mức bằng chứng khác nhau. Báo cáo cần giữ ranh giới đó.

Ví dụ test đăng ký tài khoản:

1. Gửi request đăng ký.
2. Nhận response 201.
3. Đọc lại tài khoản.
4. Xác minh email verification ở trạng thái PENDING.
5. Gửi mã xác minh.
6. Xác minh tài khoản chuyển ACTIVE.

Nếu runner bị ngắt sau bước 2:

- Có bằng chứng endpoint trả 201.
- Chưa có bằng chứng tài khoản được lưu đúng.
- Chưa có bằng chứng trạng thái verification.
- Chưa có bằng chứng kích hoạt tài khoản.

Có thể ghi nhận bước 1–2 hoàn tất, nhưng toàn bộ test case không PASS. Nếu cần, chia test thành các ca nhỏ hơn với mục tiêu độc lập để kết quả từng phần rõ ràng.

### 5.1. Partial evidence

Bằng chứng một phần có thể hỗ trợ điều tra hoặc chứng minh một assertion riêng. Hãy ghi rõ:

- Phần nào đã được thực hiện.
- Phần nào chưa thực hiện.
- Assertion nào đã đạt hoặc thất bại.
- Mục tiêu nào vẫn chưa có kết luận.

Không dùng từ PASS một phần nếu hệ thống báo cáo có thể hiểu nó là PASS đầy đủ. Có thể dùng PARTIAL/INCOMPLETE trong phần ghi chú và giữ status chính là ABORTED.

### 5.2. Assertion đã fail trước khi abort

Nếu một assertion bắt buộc đã fail, giữ verdict FAIL cho ca hoặc ghi failure event có thể truy vết. Việc suite sau đó bị abort không xóa kết quả này.

Nếu assertion chưa được chạy, không được suy ra nó sẽ PASS hoặc FAIL.

## 6. Ảnh hưởng đến coverage và pass rate

SKIPPED và ABORTED ảnh hưởng trực tiếp đến cách đọc báo cáo. Nếu chúng được tính như PASS, tỷ lệ đạt bị thổi phồng. Nếu bị loại khỏi mọi báo cáo, nhóm có thể không nhận ra các requirement chưa được kiểm tra.

### 6.1. Tách số lượng theo trạng thái

Một báo cáo nên hiển thị riêng:

- Planned: tổng số test nằm trong phạm vi run.
- PASS: test hoàn tất và đạt.
- FAIL: test hoàn tất hoặc đã có failure được xác nhận.
- SKIPPED: test được chủ động bỏ qua.
- ABORTED: test bắt đầu nhưng bị ngắt trước khi hoàn tất.
- BLOCKED: không thể thực hiện do điều kiện cản trở.
- NOT RUN: chưa được khởi chạy.

Các trạng thái phải loại trừ nhau theo quy ước báo cáo. Nếu tool cho phép nhiều event hoặc attempt, cần quy định cách tổng hợp trạng thái cuối của test.

### 6.2. Tính pass rate có mẫu số rõ ràng

Một cách tính phổ biến là:

\[
\text{Pass rate} =
\frac{\text{PASS}}{\text{PASS}+\text{FAIL}}
\times 100\%
\]

Chỉ số này mô tả tỷ lệ đạt trong các ca đã có verdict hoàn tất. Nó không cho biết bao nhiêu test trong kế hoạch đã được thực hiện. Vì vậy, phải báo cùng execution coverage và số ca bị skip/abort/block.

Ví dụ có 100 test được lên kế hoạch:

- 70 PASS.
- 5 FAIL.
- 10 SKIPPED.
- 5 ABORTED.
- 5 BLOCKED.
- 5 NOT RUN.

Pass rate trong các ca có verdict hoàn tất là 70 / (70 + 5) = 93,3%. Nhưng chỉ 75/100 ca có verdict hoàn tất; 25 ca chưa cung cấp kết luận đầy đủ. Chỉ báo cáo 93,3% mà không nêu phần còn lại sẽ tạo ấn tượng sai về độ bao phủ.

### 6.3. Tính tỷ lệ hoàn tất và tỷ lệ bắt đầu

Nhóm có thể báo thêm:

\[
\text{Completion rate} =
\frac{\text{PASS}+\text{FAIL}}{\text{Planned}}
\times 100\%
\]

\[
\text{Start rate} =
\frac{\text{PASS}+\text{FAIL}+\text{ABORTED}}{\text{Planned}}
\times 100\%
\]

Các công thức này chỉ phù hợp nếu BLOCKED, SKIPPED và NOT RUN chưa bắt đầu thực hiện mục tiêu test theo quy ước của nhóm. Nếu một test bị BLOCKED sau khi đã chạy một phần, phải định nghĩa rõ cách đếm hoặc dùng thêm chỉ số theo phase.

### 6.4. Requirement coverage

Một requirement chỉ được coi là có bằng chứng đạt khi các test liên quan đã kiểm tra được hành vi tương ứng. Test SKIPPED hoặc ABORTED không đóng góp bằng chứng PASS cho requirement đó. Có thể vẫn có partial evidence, nhưng phải ghi rõ phạm vi.

Ví dụ, test xác minh quyền xem hồ sơ bị skip vì tài khoản tenant B chưa được tạo. Requirement ngăn truy cập chéo tenant vẫn chưa được kiểm tra trong run đó, dù các test đăng nhập khác PASS.

## 7. Lý do SKIPPED cần có căn cứ và thời hạn

Skip có thể là quyết định hợp lý, nhưng không nên trở thành cách che giấu test khó hoặc defect chưa xử lý.

### 7.1. Lý do skip hợp lệ có thể có

- Tính năng không nằm trong cấu hình hoặc nền tảng của run.
- Test chỉ áp dụng cho một thiết bị hoặc phiên bản khác.
- Test đã được thay thế bằng ca mới và có liên kết.
- Có quyết định quản lý rủi ro tạm thời, owner và thời hạn.
- Điều kiện tiên quyết không áp dụng đã được xác minh.

### 7.2. Lý do skip không đủ rõ

- Test flaky.
- Không có thời gian.
- Không cần chạy.
- Đang lỗi.
- Tạm bỏ.

Những mô tả này không nêu phạm vi, căn cứ, người chịu trách nhiệm hoặc kế hoạch khôi phục. Nếu cần tạm loại test vì flaky, ghi issue, owner, ảnh hưởng coverage và thời hạn review.

### 7.3. Skip theo điều kiện

Nếu test chỉ áp dụng khi feature flag bật, framework có thể skip khi flag tắt. Nhưng báo cáo phải ghi giá trị flag và lý do. Nếu mục tiêu của run là xác minh cấu hình flag tắt, skip có thể là kết quả hợp lý; nếu mục tiêu là kiểm tra luồng khi flag bật, requirement vẫn chưa được xác minh.

## 8. Nguyên nhân ABORTED và cách xử lý

### 8.1. Hủy có chủ đích

Người vận hành có thể dừng suite vì phát hiện tác động nguy hiểm hoặc vì một test trước đã làm môi trường mất an toàn. Ghi người yêu cầu, thời điểm, lý do và các test chưa chạy.

### 8.2. Runner hoặc hạ tầng bị dừng

Process bị kill, runner hết tài nguyên hoặc máy mất kết nối có thể khiến test dừng đột ngột. Cần lưu log runner, thời điểm cuối, trạng thái job và artifact đã upload được.

### 8.3. Timeout

Timeout có thể xảy ra ở request, test case, suite hoặc pipeline. Ghi rõ lớp timeout và thời gian thực tế. Không gộp timeout môi trường với timeout nghiệp vụ nếu chúng có ý nghĩa khác nhau.

### 8.4. Dừng vì an toàn dữ liệu

Nếu test tạo giao dịch thật ngoài ý muốn, truy cập nhầm môi trường hoặc có nguy cơ phá hủy dữ liệu, dừng test có thể là hành động đúng. Tuy nhiên, cần giữ bằng chứng và xác định side effect đã xảy ra để xử lý hậu quả an toàn.

### 8.5. Khôi phục sau abort

Trước khi chạy lại:

1. Xác định test đã thực hiện đến bước nào.
2. Kiểm tra request hoặc transaction có commit không.
3. Xác minh dữ liệu và tài nguyên còn lại.
4. Dọn hoặc khôi phục theo namespace.
5. Tạo execution ID mới hoặc attempt ID mới.
6. Chạy lại với cùng điều kiện logic và ghi liên kết đến lần trước.

Không chạy lại thao tác tạo giao dịch hoặc gửi thông báo một cách mù quáng nếu lần trước có thể đã thành công ở phía server.

## 9. Retry không xóa trạng thái SKIPPED hoặc ABORTED ban đầu

Retry là một attempt mới hoặc lần tiếp tục được ghi nhận riêng, không phải thao tác viết lại lịch sử.

### 9.1. Ghi từng attempt

Ví dụ:

| Attempt | Trạng thái | Ghi chú |
| --- | --- | --- |
| 1 | ABORTED | Runner mất kết nối sau khi gửi request |
| 2 | PASS | Chạy lại với fixture mới, mọi assertion đạt |

Tổng kết cần giữ cả hai sự kiện. Nếu attempt 1 có thể đã tạo side effect, attempt 2 phải kiểm tra hoặc dùng idempotency để tránh tạo dữ liệu trùng.

### 9.2. Không biến skip thành pass bằng cách chạy một test khác

Nếu test A bị skip và test B kiểm tra một phần hành vi tương tự, không tự động gộp kết quả B thành PASS cho A. Chỉ có thể thay thế bằng test khác khi mapping yêu cầu, phạm vi và oracle đã được xác nhận, đồng thời báo cáo liên kết rõ.

### 9.3. Flaky test và kết quả retry

Nếu attempt đầu FAIL rồi attempt sau PASS, cần lưu cả hai và phân loại flaky/retried theo quy ước. Nếu attempt đầu ABORTED rồi attempt sau PASS, lần chạy sau cung cấp bằng chứng mới nhưng không làm lần đầu trở thành PASS.

## 10. Báo cáo CI và test management

Báo cáo nên giúp người đọc hiểu điều gì đã được xác minh, điều gì chưa và tại sao.

### 10.1. Trường thông tin nên có

- Run ID, attempt ID và test ID.
- Build, commit và environment profile.
- Dataset/fixture version.
- Trạng thái thực thi và verdict nếu tách riêng.
- Lý do SKIPPED/BLOCKED/ABORTED.
- Bước cuối cùng đã hoàn tất.
- Assertion đã chạy và kết quả.
- Thời điểm, timeout và người/runner thực hiện.
- Artifact reference.
- Owner, defect ID và kế hoạch chạy lại nếu cần.

### 10.2. Tổng kết suite

Tổng kết nên thể hiện:

- Tổng planned.
- PASS và FAIL.
- SKIPPED, ABORTED, BLOCKED và NOT RUN.
- Pass rate với mẫu số.
- Completion rate.
- Requirement/risk chưa có bằng chứng.
- Lý do suite dừng nếu có.

Không chỉ hiển thị một màu xanh hoặc một phần trăm duy nhất nếu nhiều test chưa chạy.

### 10.3. Bằng chứng trong bug report

Nếu test FAIL trước khi suite ABORTED, defect report cần giữ actual/expected, bước tái hiện, dữ liệu, build, môi trường và artifact. Nếu test ABORTED trước assertion, có thể tạo incident hoặc test execution issue thay vì defect sản phẩm khi chưa có bằng chứng sai lệch.

Một report ABORTED nên ghi rõ “chưa kết luận hành vi mục tiêu” và nêu phần nào đã được quan sát. Điều này tránh tạo bug report khẳng định sai rằng sản phẩm không đạt.

## 11. Ví dụ xuyên suốt: pipeline dừng giữa luồng thanh toán

Một suite có ba test:

- PAY-01: tạo payment request hợp lệ.
- PAY-02: xử lý callback APPROVED.
- PAY-03: xử lý callback DECLINED.

PAY-01 PASS. PAY-02 gửi request và nhận callback, nhưng runner bị kill trước khi đọc trạng thái đơn. PAY-03 chưa được schedule vì pipeline dừng.

### 11.1. Trạng thái phù hợp

| Test | Trạng thái | Bằng chứng |
| --- | --- | --- |
| PAY-01 | PASS | Request, response và assertion cần thiết đã đạt |
| PAY-02 | ABORTED | Request và callback đã được ghi nhận; trạng thái cuối chưa được xác minh |
| PAY-03 | NOT RUN | Chưa được khởi chạy |
| Suite | ABORTED | Pipeline bị dừng trước khi hoàn tất |

Không đánh dấu PAY-02 PASS chỉ vì callback đã nhận. Callback được nhận không chứng minh Order Service đã cập nhật đơn đúng. Không đánh dấu PAY-03 FAIL vì test chưa chạy.

### 11.2. Thu thập bằng chứng còn thiếu

Đối với PAY-02:

- Giữ payment request ID và callback ID.
- Kiểm tra callback đã được xử lý hay còn trong queue.
- Đọc trạng thái đơn qua API hoặc database test được phép.
- Xác minh side effect và số lượng transaction.
- Ghi build, timestamp và correlation ID.

Nếu trạng thái cuối có thể được xác minh sau khi runner chết, ghi nhận một bước điều tra/recovery riêng. Không sửa lịch sử attempt ban đầu.

### 11.3. Chạy tiếp

Sau khi xác minh môi trường và dữ liệu:

- Tạo attempt mới cho PAY-02 hoặc một recovery test có liên kết.
- Bảo đảm không tạo payment trùng.
- Chạy PAY-03 với fixture riêng.
- Cập nhật tổng kết suite và requirement coverage.

## 12. Quy trình phân loại kết quả

Khi một ca không có trạng thái PASS rõ ràng, có thể đi theo các câu hỏi:

1. Ca đã được schedule chưa?
2. Test body hoặc hành động mục tiêu đã bắt đầu chưa?
3. Các bước bắt buộc đã hoàn tất chưa?
4. Có assertion nào đã được đánh giá và phát hiện sai lệch không?
5. Nếu chưa hoàn tất, nguyên nhân là skip có chủ đích, điều kiện bị chặn hay interruption?
6. Bằng chứng một phần nào cần được giữ?
7. Requirement nào vẫn chưa có kết luận?
8. Có thể chạy lại an toàn không và cần điều kiện gì?

~~~mermaid
flowchart TD
    A[Test nằm trong kế hoạch] --> B{Đã khởi chạy?}
    B -->|Chưa| C{Có quyết định bỏ qua?}
    C -->|Có| D[SKIPPED: ghi lý do và rủi ro]
    C -->|Không| E[NOT RUN: chưa có execution]
    B -->|Có| F{Đã hoàn tất các bước bắt buộc?}
    F -->|Không| G{Có assertion đã fail?}
    G -->|Có| H[Giữ FAIL đã quan sát và ghi interruption]
    G -->|Không| I[ABORTED hoặc BLOCKED theo nguyên nhân]
    F -->|Có| J{Actual khớp expected?}
    J -->|Có| K[PASS]
    J -->|Không| L[FAIL]
    D --> M[Đánh giá coverage và kế hoạch chạy bù]
    E --> M
    H --> M
    I --> M
    K --> M
    L --> M
~~~

Sơ đồ là hướng dẫn phân loại tổng quát. Mapping trạng thái cuối cần tuân theo quy ước của dự án, đặc biệt khi một ca có nhiều attempt hoặc assertion fail trước khi bị ngắt.

## 13. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Tính SKIPPED là PASS | Phóng đại coverage và chất lượng | Báo riêng skipped |
| Tính ABORTED là PASS vì vài bước đã chạy | Kết luận vượt quá bằng chứng | Ghi partial evidence và trạng thái chưa hoàn tất |
| Gộp mọi trạng thái thành FAIL | Quy lỗi sai cho sản phẩm | Phân biệt testware, môi trường, interruption và product failure |
| Không ghi lý do skip | Không biết rủi ro và kế hoạch chạy lại | Reason, owner và thời hạn |
| Suite abort làm mất test FAIL trước đó | Mất bằng chứng defect | Giữ verdict từng test và trạng thái suite riêng |
| Retry ghi đè attempt đầu | Che giấu failure hoặc side effect | Lưu attempt riêng và liên kết |
| Test bị abort sau side effect nhưng chạy lại ngay | Tạo giao dịch hoặc dữ liệu trùng | Kiểm tra commit và trạng thái trước retry |
| Chỉ báo pass rate | Che giấu test chưa chạy | Báo planned, completion, pass rate và trạng thái còn lại |
| Bỏ qua requirement vì test đã skip | Bao phủ bị đánh giá sai | Liên kết test chưa chạy với requirement/risk |
| Dùng screenshot duy nhất | Thiếu trạng thái và dữ liệu cấu trúc | Thu request, response, log, trace và state phù hợp |
| Đánh dấu FAIL khi môi trường không sẵn sàng | Tạo defect sai | BLOCKED nếu chưa kiểm tra được hành vi sản phẩm |

## 14. Checklist review kết quả SKIPPED hoặc ABORTED

1. **Định danh:** Có run ID, attempt ID và test ID không?
2. **Trạng thái:** Đây là SKIPPED, ABORTED, BLOCKED hay NOT RUN theo đúng định nghĩa dự án?
3. **Lý do:** Nguyên nhân và người/quy tắc quyết định có được ghi không?
4. **Phạm vi:** Test đã bắt đầu và hoàn tất đến bước nào?
5. **Assertion:** Assertion nào đã chạy, đạt hoặc thất bại?
6. **Partial evidence:** Request, response, log, trace hoặc state nào cần giữ?
7. **Side effect:** Có transaction hoặc thao tác đã commit không?
8. **Coverage:** Requirement/risk nào chưa có bằng chứng?
9. **Retry:** Có thể chạy lại an toàn và cần reset gì?
10. **Attempt history:** Kết quả lần đầu có được giữ nguyên không?
11. **Owner:** Ai chịu trách nhiệm xử lý và chạy bù?
12. **Deadline:** Khi nào cần review hoặc hoàn tất?
13. **Báo cáo:** Pass rate và completion rate có mẫu số rõ không?

## 15. Bài tập tự kiểm tra

Một release có 40 test được lên kế hoạch:

- 28 test PASS.
- 3 test FAIL.
- 4 test SKIPPED vì chưa có thiết bị tương thích.
- 2 test ABORTED do runner mất kết nối.
- 1 test BLOCKED vì sandbox không hoạt động.
- 2 test NOT RUN vì pipeline dừng trước khi schedule.

Hãy:

1. Tính pass rate trong số test có verdict hoàn tất.
2. Tính completion rate.
3. Nêu số test chưa cung cấp kết luận hoàn tất.
4. Xác định các bằng chứng và hành động cần có trước khi đề xuất release.

<details>
<summary>Gợi ý đáp án</summary>

- Pass rate = 28 / (28 + 3) = 90,3%.
- Completion rate = (28 + 3) / 40 = 77,5%.
- Có 9 test chưa có verdict hoàn tất: 4 SKIPPED + 2 ABORTED + 1 BLOCKED + 2 NOT RUN.
- Cần xem 3 defect FAIL theo mức độ nghiêm trọng và rủi ro; kiểm tra 4 test thiết bị có liên quan đến phạm vi phát hành không; khôi phục runner để chạy lại 2 test ABORTED sau khi kiểm tra side effect; khôi phục sandbox cho test BLOCKED; schedule 2 test NOT RUN.
- Chỉ đề xuất release khi các requirement quan trọng có đủ bằng chứng hoặc rủi ro chưa kiểm tra được người có thẩm quyền chấp nhận rõ ràng. Không tính 9 test chưa hoàn tất là PASS.

</details>

## Ghi nhớ

PASS là kết luận rằng các bước và oracle bắt buộc đã được thực hiện và đạt. SKIPPED cho biết ca không được thực hiện theo một quyết định hoặc điều kiện; ABORTED cho biết ca đã bắt đầu nhưng bị ngắt; BLOCKED cho biết không thể thực hiện vì điều kiện cản trở; NOT RUN cho biết chưa khởi chạy. Những trạng thái này không cung cấp bằng chứng tương đương với PASS. Hãy giữ trạng thái từng test và từng attempt, ghi lý do cùng bước cuối đã hoàn tất, bảo toàn failure đã quan sát, báo riêng pass rate và completion rate, rồi lập kế hoạch chạy bù cho requirement còn thiếu bằng chứng.
