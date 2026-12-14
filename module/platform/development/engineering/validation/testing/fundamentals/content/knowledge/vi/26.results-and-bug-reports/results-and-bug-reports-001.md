# Phân biệt đạt, không đạt, bị chặn và chưa thực hiện

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích ý nghĩa của bốn trạng thái kết quả kiểm thử: PASS, FAIL, BLOCKED và NOT RUN.
2. Chọn trạng thái dựa trên bằng chứng và điều kiện thực thi, không dựa riêng vào màu sắc hoặc thông báo của công cụ.
3. Phân biệt test result với trạng thái defect, trạng thái công việc và kết luận phát hành.
4. Tổng hợp kết quả ở cấp test case, test suite và chu kỳ kiểm thử mà không làm mất thông tin quan trọng.
5. Xử lý test bị gián đoạn, flaky test, rerun, retest và regression test.
6. Ghi nhận defect với bước tái hiện, expected result, actual result, môi trường và bằng chứng rõ ràng.
7. Báo cáo tiến độ, phạm vi đã kiểm tra và rủi ro còn lại một cách trung thực.

## 1. Vì sao cần phân biệt trạng thái kết quả?

Khi chạy một bộ kiểm thử, nhóm thường nhìn thấy các dấu hiệu như màu xanh, màu đỏ, biểu tượng cảnh báo hoặc con số tổng hợp. Nhưng một test không chạy được vì môi trường mất kết nối khác với một test đã thực thi và phát hiện hành vi sai. Một test chưa được đưa vào lịch chạy cũng khác với một test bị chặn bởi dữ liệu thiếu.

Nếu tất cả trường hợp không xanh đều bị gọi chung là FAIL, báo cáo sẽ phóng đại số defect và không cho biết nhóm cần sửa sản phẩm hay khôi phục môi trường. Nếu mọi lỗi tạm thời đều được đánh dấu PASS sau khi retry, báo cáo lại che giấu độ không ổn định và rủi ro thực tế.

Bốn trạng thái cơ bản giúp trả lời bốn câu hỏi:

- **PASS (Đạt):** test đã thực hiện hợp lệ và kết quả đáp ứng tiêu chí mong đợi.
- **FAIL (Không đạt):** test đã thực hiện đủ để đánh giá và actual result vi phạm expected result hoặc tiêu chí đã xác định.
- **BLOCKED (Bị chặn):** test không thể bắt đầu hoặc hoàn tất việc đánh giá vì một điều kiện thiết yếu chưa sẵn sàng.
- **NOT RUN (Chưa thực hiện):** test chưa được thực thi trong chu kỳ hoặc phạm vi báo cáo.

Trạng thái phải phản ánh điều thực sự đã xảy ra. Một test có thể bị BLOCKED dù sản phẩm chưa có defect được chứng minh. Một test có thể NOT RUN vì chưa nằm trong kế hoạch. Một test có thể FAIL dù môi trường hoàn toàn khỏe mạnh. Phân loại chính xác giúp chọn hành động tiếp theo phù hợp.

## 2. PASS — Đạt

Một test được đánh dấu PASS khi:

1. Test đã thực thi theo phạm vi và điều kiện đã xác định.
2. Dữ liệu, môi trường và tiền điều kiện cần thiết hợp lệ.
3. Actual result được quan sát từ nguồn phù hợp.
4. Các assertion hoặc tiêu chí đánh giá cần thiết đều đạt.
5. Không có bằng chứng cho thấy test đã bị bỏ qua một phần quan trọng hoặc bị làm sai lệch.

Ví dụ, test tạo đơn với sản phẩm đang bán và tồn kho đủ. API trả phản hồi thành công, đơn được lưu đúng khách hàng, số lượng và tổng tiền; tồn kho thay đổi đúng theo quy tắc. Nếu tất cả tiêu chí của test đều đạt, kết quả là PASS.

### 2.1. PASS chỉ có ý nghĩa trong phạm vi đã kiểm tra

PASS không có nghĩa:

- Toàn bộ sản phẩm không còn defect.
- Mọi tổ hợp đầu vào đã được kiểm tra.
- Mọi môi trường và cấu hình đều đúng.
- Các yêu cầu ngoài phạm vi test đã được xác minh.
- Một lần chạy thành công chứng minh test luôn ổn định.

Ví dụ, một test đăng nhập thành công với tài khoản ACTIVE không chứng minh tài khoản bị khóa sẽ bị từ chối. Test chỉ cung cấp bằng chứng cho tình huống cụ thể đó.

### 2.2. PASS cần có bằng chứng

Tùy loại test, bằng chứng có thể gồm:

- Test ID, run ID và build được kiểm tra.
- Input và trạng thái ban đầu.
- Actual response hoặc giá trị trả về.
- Assertion result.
- ID bản ghi hoặc correlation ID.
- Log, trace hoặc ảnh chụp màn hình cần thiết.

Không nên đánh dấu PASS chỉ vì test không phát sinh exception. Nếu mục tiêu là xác minh tổng tiền, cần assertion về tổng tiền; nếu mục tiêu là xác minh không tạo đơn trùng, cần kiểm tra số lượng đơn hoặc trạng thái tương ứng.

## 3. FAIL — Không đạt

Một test được đánh dấu FAIL khi phép kiểm thử đã thực hiện trong điều kiện đủ hợp lệ để đánh giá, nhưng actual result không đáp ứng expected result hoặc tiêu chí đã định nghĩa.

Ví dụ:

- API trả HTTP 200 nhưng hợp đồng yêu cầu 201 cho thao tác tạo mới.
- Người dùng không có quyền vẫn truy cập được báo cáo quản trị.
- Tổng tiền thực tế là 220.000 đồng trong khi quy tắc và dữ liệu hợp lệ cho kết quả 200.000 đồng.
- Hệ thống tạo hai đơn cho một yêu cầu có cùng idempotency key.
- Phiên đăng nhập vẫn hợp lệ sau thời điểm hết hạn theo quy tắc đã xác nhận.

### 3.1. FAIL không đồng nghĩa đã biết nguyên nhân gốc

FAIL là kết quả của phép kiểm thử. Nó chưa tự chứng minh nguyên nhân gốc nằm ở dòng code nào hoặc thành phần nào.

Ví dụ, test API trả 503 có thể liên quan đến:

- Lỗi định tuyến của gateway.
- Ứng dụng không sẵn sàng.
- Database hoặc dịch vụ phụ thuộc không đáp ứng.
- Cấu hình endpoint sai.
- Chính sách xử lý lỗi của sản phẩm vi phạm yêu cầu.

Nếu test đang kiểm tra luồng tạo đơn thông thường và một phụ thuộc ngoài phạm vi ngừng hoạt động trước khi test bắt đầu, BLOCKED có thể phù hợp hơn. Nếu test chủ động mô phỏng phụ thuộc timeout và yêu cầu sản phẩm xử lý an toàn, phản ứng sai của sản phẩm có thể là FAIL.

### 3.2. Khi nào cần tạo defect?

Khi FAIL có bằng chứng về sai khác của sản phẩm, nhóm thường tạo hoặc cập nhật defect. Defect record cần liên kết với:

- Test case và test run.
- Build, môi trường và cấu hình.
- Dữ liệu và bước tái hiện.
- Expected result và actual result.
- Log, trace, ảnh hoặc response.
- Mức độ ảnh hưởng và rủi ro.

Nếu nguyên nhân chưa rõ, vẫn có thể ghi nhận một failure cần điều tra. Không nên khẳng định nguyên nhân gốc khi bằng chứng chưa hỗ trợ kết luận đó.

### 3.3. Một test có thể FAIL vì test code sai

Assertion sai, expected result lỗi thời hoặc setup không đúng có thể làm test đỏ dù sản phẩm đáp ứng yêu cầu. Khi xác minh được test basis hoặc test code sai, cần phân loại đó là test issue và sửa test. Không tạo defect sản phẩm chỉ dựa vào màu đỏ của pipeline.

## 4. BLOCKED — Bị chặn

BLOCKED nghĩa là test không thể được thực hiện hoặc không thể hoàn tất đánh giá vì một điều kiện thiết yếu chưa sẵn sàng. Test chưa tạo đủ bằng chứng để kết luận hành vi sản phẩm PASS hay FAIL trong mục tiêu đó.

Ví dụ:

- Test runner không kết nối được môi trường trước khi gửi request.
- Tài khoản test cần thiết chưa được cấp quyền.
- Fixture bắt buộc không tạo được.
- Dịch vụ sandbox ngoài phạm vi test ngừng hoạt động.
- Build chưa được triển khai vào môi trường cần kiểm tra.
- Dữ liệu hoặc chứng thư bắt buộc bị thiếu.

### 4.1. BLOCKED khác FAIL ở đâu?

Điểm khác biệt là khả năng đánh giá:

- Với FAIL, test đã thực hiện đủ để so sánh actual với expected và phát hiện sai khác.
- Với BLOCKED, test không thể tạo ra phép so sánh đáng tin cậy vì điều kiện cần thiết chưa đạt.

Không tự động đổi BLOCKED thành FAIL chỉ vì test runner hiển thị màu đỏ. Cũng không đổi FAIL thành BLOCKED chỉ vì nhóm chưa biết nguyên nhân.

### 4.2. Ghi rõ nguyên nhân và điều kiện gỡ chặn

Một trạng thái BLOCKED hữu ích cần nêu:

- Điều kiện nào chưa đạt.
- Bằng chứng cho thấy điều kiện đó chưa đạt.
- Phạm vi test bị ảnh hưởng.
- Người hoặc nhóm phụ trách xử lý.
- Việc cần hoàn tất trước khi chạy lại.

Ví dụ:

**TC-ORDER-08 — BLOCKED**

- Mục tiêu: tạo đơn khi tồn kho đủ.
- Điều kiện chặn: Inventory Service chưa readiness trong môi trường integration.
- Bằng chứng: health check không đạt và request chưa tới Order Service.
- Tác động: chưa đánh giá được luồng tạo đơn.
- Việc tiếp theo: khôi phục Inventory Service, xác minh readiness và chạy lại test.

Không dùng ghi chú chung chung như “environment issue” nếu có thể nêu cụ thể dịch vụ hoặc điều kiện.

### 4.3. Khi nào BLOCKED trở thành FAIL?

Nếu mục tiêu test chính là xác minh khả năng phục hồi khi một phụ thuộc ngừng hoạt động, phụ thuộc không sẵn sàng là điều kiện thử có chủ đích. Khi đó, nếu sản phẩm phản ứng sai theo oracle, test phải FAIL.

Phạm vi và test basis quyết định kết luận. Cùng một sự cố hạ tầng có thể là nguyên nhân BLOCKED trong test chức năng thông thường, nhưng là điều kiện đầu vào hợp lệ trong resilience test.

## 5. NOT RUN — Chưa thực hiện

NOT RUN nghĩa là test chưa được thực thi trong chu kỳ, build hoặc phạm vi báo cáo hiện tại.

Ví dụ:

- Test chưa được đưa vào kế hoạch của sprint.
- Test thuộc nền tảng không nằm trong build hiện tại.
- Nhóm chưa bắt đầu chạy test.
- Test được lên lịch ở giai đoạn sau.
- Phạm vi kiểm thử được giới hạn theo quyết định đã ghi nhận.

NOT RUN không nói rằng test không thể chạy. Nó chỉ mô tả rằng chưa có lần thực thi trong phạm vi đang báo cáo.

### 5.1. NOT RUN khác BLOCKED

| Tình huống | Trạng thái phù hợp |
| --- | --- |
| Test chưa được đưa vào lịch chạy | NOT RUN |
| Test nằm trong kế hoạch nhưng chưa tới lượt | NOT RUN |
| Test được yêu cầu chạy nhưng thiếu tài khoản bắt buộc | BLOCKED |
| Test bắt đầu nhưng runner không thể kết nối trước khi thực thi | BLOCKED |
| Test đã thực thi và actual vi phạm expected | FAIL |
| Test đã thực thi và mọi tiêu chí đạt | PASS |

Nếu test được đánh dấu skip bởi framework, hãy xác định skip là quyết định theo kế hoạch hay do điều kiện môi trường. Báo cáo có thể dùng SKIPPED như nhãn kỹ thuật riêng, nhưng phải ánh xạ rõ sang NOT RUN hoặc trạng thái tương đương theo quy ước của nhóm.

### 5.2. NOT RUN cần có lý do

Một danh sách NOT RUN không có lý do làm người đọc không biết test bị bỏ qua có chủ đích hay bị quên.

Nên ghi:

- Lý do chưa thực hiện.
- Phạm vi bị loại trừ.
- Người hoặc vai trò quyết định.
- Điều kiện hoặc mốc để thực hiện sau.
- Rủi ro còn lại do chưa có bằng chứng.

Không được tính NOT RUN là PASS trong tỷ lệ đạt. Không được âm thầm loại các test quan trọng khỏi mẫu số để làm báo cáo đẹp hơn.

## 6. So sánh bốn trạng thái

| Trạng thái | Đã thực thi? | Có thể kết luận đúng/sai? | Hành động tiếp theo |
| --- | --- | --- | --- |
| PASS | Có | Có, trong phạm vi test | Lưu bằng chứng và tiếp tục phạm vi còn lại. |
| FAIL | Có đủ để đánh giá | Có sai khác cần điều tra | Ghi defect/failure, đánh giá rủi ro và retest sau sửa. |
| BLOCKED | Chưa hoàn tất hoặc không thể đánh giá | Chưa thể kết luận hành vi | Gỡ điều kiện chặn rồi chạy lại. |
| NOT RUN | Không | Chưa có bằng chứng | Lên lịch, xác nhận loại trừ hoặc ghi rủi ro. |

~~~mermaid
flowchart TD
    A["Một test được đưa vào phạm vi báo cáo"] --> B{"Đã thực thi đủ để đánh giá?"}
    B -->|"Chưa"| C{"Có điều kiện thiết yếu đang chặn?"}
    C -->|"Có"| D["BLOCKED"]
    C -->|"Không"| E["NOT RUN"]
    B -->|"Rồi"| F{"Actual có đáp ứng expected và tiêu chí?"}
    F -->|"Có"| G["PASS"]
    F -->|"Không"| H["FAIL"]
    D --> I["Ghi lý do và điều kiện tiếp theo"]
    E --> I
    H --> J["Ghi bằng chứng và defect/failure"]
    G --> K["Lưu bằng chứng PASS"]
~~~

Sơ đồ là mô hình phân loại cơ bản. Với test bị gián đoạn giữa chừng hoặc thiếu bằng chứng, nhóm có thể cần trạng thái kỹ thuật bổ sung như INCONCLUSIVE. Nếu công cụ hỗ trợ trạng thái này, hãy định nghĩa rõ và không gộp tùy tiện vào PASS hoặc FAIL.

## 7. Phân biệt test result với trạng thái defect và trạng thái công việc

Một test case có thể FAIL trong một run, sau đó PASS khi chạy lại sau khi sửa. Defect liên quan có vòng đời riêng: Open, In Progress, Fixed, Ready for Retest, Closed hoặc Reopened tùy quy trình nhóm.

Các loại trạng thái này trả lời câu hỏi khác nhau:

| Loại trạng thái | Câu hỏi |
| --- | --- |
| Test result | Phép kiểm thử trong lần chạy này đạt hay không? |
| Defect status | Vấn đề được ghi nhận đang ở giai đoạn xử lý nào? |
| Work item status | Công việc phát triển hoặc kiểm thử đang tiến triển ra sao? |
| Release decision | Bản build có đáp ứng điều kiện phát hành và mức rủi ro chấp nhận được không? |

Không tự động đóng defect chỉ vì một lần rerun PASS. Cần xác minh bản sửa, kiểm tra điều kiện tái hiện ban đầu và chạy regression phù hợp. Tương tự, một defect đang Open không có nghĩa mọi test liên quan trong mọi build đều FAIL.

## 8. Kết quả ở cấp test case, test suite và chu kỳ

### 8.1. Cấp test case

Mỗi test case cần có trạng thái cho từng lần thực thi hoặc mỗi test run. Không ghi đè kết quả cũ khi chạy lại; cần giữ lịch sử để thấy lần đầu FAIL, lần sau PASS hoặc lần khác BLOCKED.

Ví dụ:

| Test ID | Mục tiêu | Run 1 | Run 2 |
| --- | --- | --- | --- |
| AUTH-01 | Đăng nhập hợp lệ | PASS | PASS |
| AUTH-02 | Mật khẩu sai bị từ chối | FAIL | PASS sau khi sửa |
| AUTH-03 | Tài khoản bị khóa | BLOCKED | PASS sau khi cấp fixture |
| AUTH-04 | Đăng nhập bằng thiết bị được hỗ trợ | NOT RUN | NOT RUN |

Run 2 không xóa ý nghĩa lịch sử của Run 1. Lần đầu đã phát hiện sai khác và lần sau cung cấp bằng chứng mới sau sửa.

### 8.2. Cấp test suite

Test suite tổng hợp trạng thái của nhiều test case. Ví dụ:

| Trạng thái | Số lượng |
| --- | ---: |
| PASS | 72 |
| FAIL | 8 |
| BLOCKED | 5 |
| NOT RUN | 15 |
| Tổng phạm vi | 100 |

Nhìn vào bảng, nhóm biết 72 test đã đạt, 8 test phát hiện sai khác, 5 test bị chặn và 15 test chưa thực hiện.

Không chỉ báo “72% PASS” nếu không nêu mẫu số. Người đọc cần biết tỷ lệ được tính trên tổng phạm vi hay trên số test đã thực thi.

### 8.3. Cấp chu kỳ kiểm thử

Báo cáo chu kỳ nên nêu:

- Build và môi trường được kiểm tra.
- Phạm vi test dự kiến.
- Số lượng theo từng trạng thái.
- Các defect quan trọng.
- Test bị chặn và nguyên nhân.
- Test chưa thực hiện và lý do.
- Rủi ro còn lại.
- Khuyến nghị hoặc quyết định cần người có thẩm quyền đưa ra.

Một báo cáo tốt giúp người đọc biết điều gì đã được xác minh và điều gì vẫn chưa có bằng chứng.

## 9. Cách tính và diễn giải tỷ lệ

Tỷ lệ cần đi kèm mẫu số và quy tắc tính.

Giả sử có:

- PASS = 72
- FAIL = 8
- BLOCKED = 5
- NOT RUN = 15
- Tổng phạm vi = 100

**Tỷ lệ thực thi** có thể tính:

\[
\text{Execution rate} =
\frac{PASS + FAIL}{Total\ scope} \times 100\%
\]

Trong ví dụ:

\[
\frac{72 + 8}{100} \times 100\% = 80\%
\]

**Tỷ lệ PASS trên số test đã thực thi**:

\[
\text{Pass rate} =
\frac{PASS}{PASS + FAIL} \times 100\%
\]

Trong ví dụ:

\[
\frac{72}{72 + 8} \times 100\% = 90\%
\]

Hai tỷ lệ trả lời hai câu hỏi khác nhau:

- Execution rate cho biết bao nhiêu phần của phạm vi đã được đánh giá.
- Pass rate cho biết trong số test đã thực thi và phân loại được PASS/FAIL, bao nhiêu test đạt.

Không nên dùng pass rate 90% để nói toàn bộ phạm vi đã đạt 90%. Còn 20 test BLOCKED hoặc NOT RUN chưa cung cấp bằng chứng kết quả.

### 9.1. Không gộp BLOCKED và NOT RUN mà mất lý do

Có thể tổng hợp chúng thành nhóm “chưa có kết quả thực thi” cho một số báo cáo, nhưng bảng chi tiết vẫn phải giữ hai trạng thái riêng:

- BLOCKED cần hành động gỡ chặn.
- NOT RUN cần quyết định lịch chạy hoặc lý do loại trừ.

Hai trạng thái có rủi ro và chủ sở hữu hành động khác nhau.

### 9.2. Không lấy trung bình các tỷ lệ không cùng mẫu số

Nếu nhiều nhóm test có quy mô khác nhau, không lấy trung bình đơn giản các pass rate để tạo tỷ lệ toàn bộ. Hãy cộng số lượng PASS và số lượng test đã thực thi rồi tính lại theo mẫu số thống nhất.

### 9.3. Tỷ lệ không thay thế phân tích rủi ro

Một test FAIL ở chức năng thanh toán hoặc phân quyền có thể quan trọng hơn nhiều test PASS ở giao diện ít rủi ro. Báo cáo cần kết hợp số lượng, mức độ nghiêm trọng, phạm vi ảnh hưởng và phần chưa được kiểm tra.

## 10. Rerun, retest và regression test

Các hoạt động chạy lại có mục tiêu khác nhau.

### 10.1. Rerun

Rerun là chạy lại test, có thể dùng để xác minh tính ổn định hoặc kiểm tra một lần thực thi bị ảnh hưởng bởi điều kiện tạm thời.

Khi rerun:

- Giữ kết quả lần đầu.
- Ghi build, môi trường và dữ liệu của từng lần.
- Ghi số lần retry và lý do.
- Không chỉ giữ kết quả xanh cuối cùng.
- Phân tích nếu cùng điều kiện mà kết quả thay đổi.

Nếu lần đầu FAIL và lần hai PASS, test có thể là flaky hoặc môi trường thay đổi. Cần điều tra thay vì tự động xóa lần FAIL.

### 10.2. Retest

Retest xác minh defect đã được sửa hay chưa bằng cách chạy lại test hoặc kịch bản liên quan tới lỗi đã ghi nhận.

Retest cần:

1. Xác định defect và điều kiện tái hiện.
2. Xác định bản build có chứa bản sửa.
3. Chuẩn bị lại dữ liệu và môi trường phù hợp.
4. Chạy lại đúng bước tái hiện.
5. So sánh actual với expected ban đầu.
6. Cập nhật test result và defect status theo quy trình.

Nếu defect không còn tái hiện và bằng chứng đủ, có thể đề nghị đóng defect theo quy trình. Nếu vẫn tái hiện, giữ hoặc mở lại defect.

### 10.3. Regression test

Regression test tìm kiếm tác động ngoài ý muốn do thay đổi code, cấu hình hoặc dữ liệu. Phạm vi regression có thể gồm:

- Test trực tiếp liên quan tới vùng sửa.
- Test các chức năng phụ thuộc.
- Test các luồng nghiệp vụ quan trọng.
- Test có rủi ro hồi quy cao.

Retest trả lời “lỗi đã sửa chưa?”. Regression trả lời “thay đổi có làm hỏng hành vi khác không?”. Một test có thể phục vụ cả hai mục tiêu, nhưng báo cáo nên phân biệt rõ.

## 11. Flaky test và kết quả không ổn định

Flaky test là test có thể cho kết quả khác nhau giữa các lần chạy trong điều kiện tưởng như tương đương. Các nguyên nhân thường gặp:

- Race condition hoặc lịch thực thi bất định.
- Dữ liệu dùng chung hoặc test phụ thuộc thứ tự.
- Chờ cố định thay vì chờ điều kiện.
- Mạng hoặc dịch vụ ngoài không ổn định.
- Đồng hồ, timezone hoặc random không được kiểm soát.
- Cleanup thiếu hoặc test để lại trạng thái.
- Assertion quá chặt với thứ tự hoặc giá trị biến thiên.

### 11.1. Không tự động bỏ qua lần FAIL đầu

Một chính sách retry có thể giảm nhiễu tạm thời nhưng cũng có thể che defect. Nếu test FAIL rồi PASS khi rerun:

- Giữ cả hai kết quả.
- So sánh thời điểm, build, runner, dữ liệu và phụ thuộc.
- Xác định có điều kiện nào thay đổi không.
- Kiểm tra race, timeout và side effect.
- Ghi nhận flaky test nếu chưa giải thích được.

Nếu quy trình có trạng thái FLAKY riêng, hãy dùng nó như một nhãn bổ sung hoặc phân loại có lịch sử. Không gộp flaky vào PASS mà không thể hiện lần thất bại.

### 11.2. Flaky test vẫn là rủi ro

Một test thỉnh thoảng FAIL có thể phản ánh:

- Defect concurrency hiếm.
- Lỗi timeout chỉ xuất hiện khi tải tăng.
- Dữ liệu dùng chung bị ghi đè.
- Sự cố phụ thuộc không được xử lý đúng.

Không nên quarantine test rồi quên. Nếu tạm thời loại test khỏi cổng phát hành, cần ghi lý do, chủ sở hữu, thời hạn xem xét và cách kiểm tra thay thế.

## 12. Xử lý test bị gián đoạn hoặc chỉ chạy một phần

Một test có thể bắt đầu nhưng runner bị dừng, job hết thời gian hoặc kết nối mất trước khi assertion cuối hoàn tất.

Không nên tự động đánh dấu PASS vì một số bước đầu đã chạy. Cũng không nên đánh dấu FAIL nếu chưa có actual result vi phạm oracle.

Tùy quy ước công cụ:

- BLOCKED nếu điều kiện bên ngoài khiến test không thể hoàn tất đánh giá.
- INCONCLUSIVE nếu đã có quan sát nhưng bằng chứng không đủ để kết luận.
- NOT RUN nếu test thực tế chưa bắt đầu.

Nếu test đã hoàn tất assertion chính rồi cleanup bị lỗi, ghi kết quả chức năng riêng với cleanup result. Không để lỗi cleanup che khuất bằng chứng PASS/FAIL của hành vi chính.

### 12.1. Ghi nhận phần đã thực hiện

Với test dài, lưu checkpoint hoặc step result:

| Bước | Trạng thái | Bằng chứng |
| --- | --- | --- |
| Setup dữ liệu | PASS | Customer ID, product ID |
| Gửi request | PASS | Request ID, response |
| Kiểm tra đơn | Chưa hoàn tất | Runner bị ngắt trước truy vấn |
| Cleanup | Chưa thực hiện | Tài nguyên còn gắn run ID |

Trạng thái tổng của test chưa thể PASS vì assertion quan trọng chưa hoàn tất. Cần ghi phần nào đã chạy và điều kiện tiếp tục.

## 13. Cách viết defect report hữu ích

Defect report cần giúp người khác hiểu vấn đề, tái hiện, đánh giá tác động và xác minh bản sửa.

### 13.1. Các trường thông tin cốt lõi

| Trường | Nội dung cần ghi |
| --- | --- |
| Title | Mô tả ngắn hành vi sai và điều kiện xảy ra. |
| ID | Mã defect duy nhất. |
| Environment | Môi trường, thiết bị, trình duyệt hoặc cấu hình liên quan. |
| Build/version | Phiên bản có thể tái hiện lỗi. |
| Preconditions | Dữ liệu và trạng thái ban đầu. |
| Steps to reproduce | Các bước cụ thể, có thể lặp lại. |
| Expected result | Kết quả đúng theo yêu cầu hoặc hợp đồng. |
| Actual result | Điều thực tế quan sát được. |
| Evidence | Log, trace, request/response, screenshot, video hoặc dữ liệu. |
| Reproducibility | Luôn xảy ra, thỉnh thoảng hay chỉ một lần. |
| Impact | Người dùng, dữ liệu, nghiệp vụ hoặc hệ thống bị ảnh hưởng. |
| Severity | Mức độ nghiêm trọng của tác động. |
| Priority | Mức ưu tiên xử lý theo nhu cầu sản phẩm và kế hoạch. |
| Workaround | Cách tránh hoặc giảm tác động nếu có. |
| Related tests | Test case, test run và regression liên quan. |

### 13.2. Expected và actual phải cụ thể

Không ghi:

- Expected: hoạt động đúng.
- Actual: không hoạt động.

Nên ghi:

- Expected: với tài khoản VIEWER, API báo cáo quản trị trả 403 và không trả nội dung báo cáo.
- Actual: API trả 200 và response chứa dữ liệu báo cáo.

Mô tả cụ thể giúp người đọc hiểu sai khác mà không cần suy đoán.

### 13.3. Steps to reproduce

Bước tái hiện nên:

- Đánh số theo thứ tự.
- Nêu dữ liệu cần dùng.
- Nêu trạng thái trước khi thao tác.
- Không bỏ qua thao tác quyết định kết quả.
- Có thể thực hiện lại trong môi trường tương ứng.

Nếu lỗi chỉ xảy ra dưới tải hoặc theo thời gian, ghi rõ tải, số worker, khoảng thời gian, seed hoặc điều kiện đồng bộ cần thiết.

## 14. Severity và Priority

Severity và Priority có liên quan nhưng trả lời hai câu hỏi khác nhau.

- **Severity:** mức độ nghiêm trọng của tác động khi lỗi xảy ra.
- **Priority:** mức ưu tiên xử lý theo nhu cầu sản phẩm, thời điểm, phạm vi phát hành và nguồn lực.

Ví dụ:

| Tình huống | Severity có thể có | Priority có thể có |
| --- | --- | --- |
| Người dùng có thể xem dữ liệu nhạy cảm của người khác | Critical/High | Thường rất cao |
| Một chức năng phụ ít dùng hiển thị sai biểu tượng | Low | Có thể thấp |
| Báo cáo quan trọng sai số liệu vào ngày chốt kỳ | High | Có thể rất cao do thời điểm |
| Lỗi hiếm ở màn hình thử nghiệm chưa phát hành | Low/Medium | Có thể thấp nếu phạm vi hạn chế |

Mức cụ thể phải theo thang đo và chính sách của tổ chức. Không tự gán severity chỉ theo số lần tái hiện; một lỗi hiếm nhưng gây mất dữ liệu có thể rất nghiêm trọng.

## 15. Ví dụ defect report hoàn chỉnh

**Title:** Người dùng VIEWER truy cập được API báo cáo quản trị và nhận dữ liệu báo cáo.

**Environment:** Integration test, API build 245, cấu hình quyền theo ma trận vai trò phiên bản 3.

**Preconditions:**

- Có tài khoản USER-VIEW-01 với vai trò VIEWER.
- Tài khoản đã đăng nhập và token còn hiệu lực.
- Có báo cáo quản trị chứa dữ liệu thử nghiệm.

**Steps to reproduce:**

1. Đăng nhập bằng USER-VIEW-01.
2. Lấy access token của phiên.
3. Gửi GET request tới endpoint báo cáo quản trị.
4. Quan sát HTTP status và response body.

**Expected result:**

- API trả HTTP 403 theo hợp đồng.
- Response không chứa dữ liệu báo cáo quản trị.
- Không ghi nhận thao tác truy cập thành công.

**Actual result:**

- API trả HTTP 200.
- Response body chứa dữ liệu báo cáo.

**Evidence:**

- Test ID: AUTHZ-REPORT-04.
- Run ID: RUN-4821.
- Request ID: REQ-4821-009.
- Đã lưu request/response đã lọc token và dữ liệu nhạy cảm.
- Có trace ID liên kết với log API.

**Reproducibility:** Tái hiện 5/5 lần trên cùng build và môi trường.

**Impact:** Người dùng không có quyền quản trị có thể đọc dữ liệu báo cáo.

**Severity/Priority:** Đề xuất mức cao theo chính sách phân quyền và quy trình xử lý bảo mật của nhóm.

**Related tests:** AUTHZ-REPORT-04; regression cho vai trò ADMIN, EDITOR và VIEWER.

Ví dụ này nêu quan sát và đề xuất đánh giá. Severity, priority và nguyên nhân gốc cuối cùng cần được xác nhận theo quy trình của nhóm.

## 16. Tổng hợp kết quả và báo cáo rủi ro

Một báo cáo kết quả tốt không chỉ đếm PASS và FAIL. Nó cần thể hiện phạm vi chưa được đánh giá và các rủi ro quan trọng.

Ví dụ báo cáo:

| Chỉ số | Số lượng |
| --- | ---: |
| Tổng test trong phạm vi | 100 |
| PASS | 72 |
| FAIL | 8 |
| BLOCKED | 5 |
| NOT RUN | 15 |
| Test đã thực thi và có kết luận PASS/FAIL | 80 |

Diễn giải:

- 80/100 test đã được thực thi và phân loại PASS/FAIL.
- 72/80 test đã thực thi đạt, tương đương pass rate 90%.
- 5 test bị chặn do phụ thuộc môi trường.
- 15 test chưa được thực hiện theo phạm vi chu kỳ.
- 8 test FAIL cần được đánh giá defect và rủi ro.

Báo cáo cần nêu thêm:

- Có defect Critical/High nào chưa xử lý không?
- Test FAIL nào ảnh hưởng luồng nghiệp vụ quan trọng?
- BLOCKED có tập trung vào một phụ thuộc hoặc môi trường không?
- NOT RUN có chứa test bắt buộc hoặc test rủi ro cao không?
- Có flaky test hoặc rerun làm thay đổi kết quả không?
- Những rủi ro nào cần chấp nhận hoặc xử lý trước phát hành?

Không kết luận phát hành chỉ dựa trên pass rate. Quyết định cần xem phạm vi, mức nghiêm trọng, tiêu chí phát hành, rủi ro còn lại và thẩm quyền phê duyệt.

## 17. Những anti-pattern khi báo cáo kết quả

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Gọi mọi test đỏ là defect sản phẩm | Nhầm lỗi môi trường/test với lỗi hành vi | Phân loại theo điều kiện thực thi và oracle. |
| Gọi test không chạy được là FAIL | Phóng đại defect, không chỉ ra điều kiện chặn | Dùng BLOCKED và ghi nguyên nhân. |
| Gọi test chưa được lên lịch là BLOCKED | Nhầm kế hoạch với sự cố | Dùng NOT RUN và ghi lý do. |
| Rerun PASS rồi xóa lần FAIL | Che giấu flaky test hoặc lỗi hiếm | Giữ lịch sử tất cả lần chạy. |
| Tính NOT RUN là PASS | Làm sai tỷ lệ đạt | Giữ mẫu số và trạng thái rõ. |
| Báo pass rate không có mẫu số | Người đọc hiểu sai mức hoàn tất | Ghi công thức và số lượng. |
| Ghi expected/actual chung chung | Khó tái hiện và xác minh | Dùng giá trị, mã lỗi và trạng thái cụ thể. |
| Gán severity theo cảm tính | Ưu tiên xử lý sai | Dùng thang đo và tác động đã thống nhất. |
| Đóng defect chỉ vì một rerun xanh | Chưa xác minh bản sửa và hồi quy | Retest, regression và cập nhật trạng thái theo quy trình. |
| Không ghi build/môi trường | Không thể so sánh hoặc tái hiện | Gắn version, config và run ID. |
| Ẩn test bị chặn trong báo cáo tổng | Che giấu phần chưa có bằng chứng | Báo riêng BLOCKED và chủ sở hữu gỡ chặn. |

## 18. Checklist phân loại và báo cáo

### Trước khi kết luận trạng thái

- [ ] Test ID, run ID, build và môi trường được xác định.
- [ ] Test basis và expected result rõ ràng.
- [ ] Đã xác minh test có thực thi đủ để đánh giá hay không.
- [ ] Actual result và nguồn quan sát được ghi lại.
- [ ] Điều kiện môi trường, dữ liệu và phụ thuộc được kiểm tra.
- [ ] PASS, FAIL, BLOCKED hoặc NOT RUN được chọn đúng ý nghĩa.

### Khi ghi FAIL hoặc defect

- [ ] Steps to reproduce cụ thể và có thể lặp lại.
- [ ] Expected và actual có giá trị hoặc hành vi rõ.
- [ ] Evidence có request ID, trace, log hoặc ảnh phù hợp.
- [ ] Build, môi trường và dữ liệu được ghi.
- [ ] Impact, severity và priority được đánh giá theo quy tắc.
- [ ] Không khẳng định nguyên nhân gốc khi chưa có bằng chứng.

### Khi báo cáo suite

- [ ] Tổng phạm vi và số lượng từng trạng thái được nêu.
- [ ] Công thức pass rate/execution rate và mẫu số rõ ràng.
- [ ] BLOCKED và NOT RUN có lý do riêng.
- [ ] Rerun và flaky test không bị che giấu.
- [ ] Defect quan trọng và rủi ro còn lại được nêu.
- [ ] Quyết định phát hành thuộc đúng vai trò có thẩm quyền.

## 19. Bài tập thực hành

### Bài tập 1 — Chọn trạng thái đúng

Test đăng nhập hợp lệ chưa được đưa vào kế hoạch chạy của chu kỳ này. Nên ghi PASS, FAIL, BLOCKED hay NOT RUN? Vì sao?

**Gợi ý tự đối chiếu:** NOT RUN vì test chưa được thực thi và không có điều kiện chặn phát sinh từ một lần chạy. Ghi lý do chưa đưa vào phạm vi và rủi ro còn lại.

### Bài tập 2 — Phân biệt BLOCKED và FAIL

Test kiểm tra tính tổng đơn hàng không thể gửi request vì môi trường database chưa sẵn sàng. Nên kết luận thế nào? Nếu test đang kiểm tra khả năng phục hồi khi database replica bị dừng có chủ đích thì sao?

**Gợi ý tự đối chiếu:** Với test tính tổng thông thường, BLOCKED vì điều kiện vào không đạt. Với resilience test, việc dừng replica là điều kiện kịch bản; phản ứng của sản phẩm được so với oracle và có thể FAIL nếu không đáp ứng yêu cầu.

### Bài tập 3 — Diễn giải tỷ lệ

Một suite có 40 PASS, 5 FAIL, 3 BLOCKED và 2 NOT RUN. Hãy tính execution rate và pass rate trên số test đã thực thi.

**Gợi ý tự đối chiếu:** Tổng phạm vi 50. Test đã thực thi và phân loại PASS/FAIL là 45. Execution rate = 45/50 = 90%. Pass rate = 40/45, xấp xỉ 88,89%. Ba BLOCKED và hai NOT RUN vẫn là phần chưa có kết luận PASS/FAIL.

### Bài tập 4 — Xử lý rerun

Một test FAIL ở lần đầu vì timeout, PASS ở lần thứ hai. Có nên đóng vấn đề và báo PASS duy nhất không?

**Gợi ý tự đối chiếu:** Không. Giữ cả hai kết quả, so sánh môi trường, tải, dữ liệu, log và trace. Xác định timeout là flaky, hạ tầng hay failure sản phẩm; nếu chưa rõ, ghi nhận rủi ro và chủ sở hữu điều tra.

### Bài tập 5 — Viết defect report

Một người dùng VIEWER gọi API báo cáo quản trị và nhận HTTP 200 cùng dữ liệu. Hãy nêu các trường chính của defect report.

**Gợi ý tự đối chiếu:** Title mô tả vai trò và endpoint; build/môi trường; tài khoản và token test đã lọc; bước đăng nhập và gửi request; expected 403 và không có dữ liệu; actual 200 có dữ liệu; request ID, trace/log; mức ảnh hưởng phân quyền; reproducibility; severity/priority theo chính sách; test liên quan.

## Ghi nhớ để áp dụng

PASS, FAIL, BLOCKED và NOT RUN mô tả những trạng thái khác nhau của bằng chứng kiểm thử. PASS xác nhận tiêu chí đã kiểm tra được đáp ứng; FAIL xác nhận có sai khác; BLOCKED cho biết điều kiện thiết yếu ngăn việc đánh giá; NOT RUN cho biết chưa có lần thực thi trong phạm vi báo cáo.

Hãy giữ lịch sử từng lần chạy, ghi rõ build và môi trường, dùng expected result có căn cứ và lưu actual result đủ cụ thể. Một báo cáo đáng tin cậy phải cho thấy cả điều đã đạt, điều không đạt, điều bị chặn và điều chưa được thực hiện. Từ đó nhóm mới có thể ưu tiên sửa lỗi, gỡ chặn, lên lịch kiểm thử và đánh giá rủi ro phát hành dựa trên bằng chứng.
