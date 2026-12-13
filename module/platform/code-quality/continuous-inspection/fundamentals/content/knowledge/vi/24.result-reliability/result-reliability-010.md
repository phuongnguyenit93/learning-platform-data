# Đối chứng kết quả trên ví dụ có vấn đề đã biết

Một công cụ phân tích chất lượng mã có thể chạy thành công, tạo dashboard và trả về hàng trăm finding nhưng điều đó chưa chứng minh kết quả của nó đáng tin cậy. Nhóm cần biết công cụ có phát hiện được những vấn đề mà mình đã xác nhận hay không, có báo nhầm trên mã an toàn hay không, có chỉ đúng vị trí và mức độ phù hợp hay không, và có giữ được hành vi ổn định khi nâng phiên bản scanner hoặc thay đổi quality profile hay không.

Đối chứng kết quả trên ví dụ có vấn đề đã biết là cách kiểm tra này bằng một bộ mã mẫu có nhãn và kết quả kỳ vọng được review trước. Bộ mẫu nên chứa cả ví dụ chắc chắn có vấn đề, ví dụ an toàn nhưng dễ bị nhầm, trường hợp biên và các mẫu đại diện cho ngôn ngữ/framework của dự án. Sau khi chạy công cụ, nhóm so sánh kết quả thực tế với ground truth để đo khả năng phát hiện, false positive, false negative, độ chính xác vị trí và mức độ phù hợp của remediation.

Đây là một hoạt động kiểm chứng có kiểm soát, không phải cuộc thi đếm số cảnh báo. Một scanner phát hiện được nhiều issue nhưng báo sai thường xuyên vẫn tạo gánh nặng cho developer. Ngược lại, một scanner rất ít false positive nhưng bỏ sót vấn đề quan trọng cũng không đáp ứng mục tiêu. Bộ ví dụ chuẩn giúp nhóm nhìn rõ cả hai phía và có bằng chứng khi chọn công cụ, điều chỉnh rule, nâng cấp analyzer hoặc thay đổi quality gate.

## Vì sao cần đối chứng bằng ví dụ đã biết?

Khi triển khai continuous inspection, nhóm thường đánh giá công cụ qua một vài dấu hiệu dễ thấy: scanner chạy xong, dashboard có dữ liệu, PR nhận được status check hoặc số issue thay đổi. Các dấu hiệu này xác nhận đường tích hợp có hoạt động ở mức nào đó, nhưng chưa xác nhận chất lượng phân tích.

Một công cụ có thể:

- Không nhận diện được một số cú pháp hoặc framework mà dự án sử dụng.
- Bỏ qua module do thiếu bytecode, compile database hoặc dependency metadata.
- Phát hiện đúng loại vấn đề nhưng chỉ sai file hoặc sai dòng.
- Báo cảnh báo trên một mẫu code an toàn vì rule không hiểu ngữ cảnh.
- Không phát hiện vấn đề do rule bị tắt hoặc profile không áp dụng.
- Thay đổi số finding sau khi nâng phiên bản mà không có thay đổi mã.
- Nhập coverage report không đúng commit hoặc không đúng source path.
- Tính duplication hoặc complexity theo phạm vi khác với kỳ vọng của dự án.

Nếu không có bộ ví dụ đã được review, nhóm khó phân biệt các nguyên nhân này. Một finding không xuất hiện có thể do scanner bỏ sót, file không nằm trong scope, rule chưa bật hoặc analysis run chưa hoàn tất. Một finding mới có thể là phát hiện đúng, false positive hoặc khác biệt do analyzer version.

Đối chứng giúp trả lời các câu hỏi cụ thể:

1. Công cụ có phát hiện được những vấn đề quan trọng mà nhóm chủ động đưa vào bộ mẫu không?
2. Công cụ có tránh báo nhầm trên các mẫu an toàn có cấu trúc gần giống không?
3. Finding có đúng rule, category, severity và vị trí cần thiết không?
4. Kết quả có ổn định khi chạy lại cùng revision và cấu hình không?
5. Khi nâng scanner hoặc đổi profile, finding nào mới xuất hiện, biến mất hoặc thay đổi?
6. Các metric như coverage, duplication và complexity có phản ánh đúng fixture và report đầu vào không?

## Bộ ví dụ chuẩn là gì?

Bộ ví dụ chuẩn (known-issue corpus, benchmark corpus hoặc validation suite) là tập hợp các mẫu mã và dữ liệu kiểm thử có kết luận kỳ vọng đã được xác minh. Mỗi mẫu cần có mục tiêu rõ, ngữ cảnh đủ để phân tích và nhãn được người có chuyên môn review.

Không nên chỉ thu thập các đoạn code mà scanner từng báo. Nếu bộ mẫu được tạo từ kết quả của chính công cụ đang đánh giá, nó có thể thiên lệch về những gì công cụ đã biết phát hiện và không có ví dụ để kiểm tra các vấn đề bị bỏ sót.

Một bộ mẫu cân bằng nên có ít nhất bốn nhóm:

| Nhóm | Nội dung | Mục đích |
|---|---|---|
| Positive cases | Mẫu có vấn đề đã được xác nhận | Kiểm tra công cụ có phát hiện vấn đề cần phát hiện không |
| Negative controls | Mẫu an toàn, không nên tạo finding mục tiêu | Kiểm tra false positive |
| Boundary cases | Mẫu gần ranh giới của rule, framework hoặc ngưỡng metric | Kiểm tra cách công cụ xử lý ngữ cảnh và điều kiện biên |
| Regression cases | Mẫu từng bị bỏ sót, báo nhầm hoặc thay đổi kết quả ở phiên bản trước | Ngăn lỗi cũ quay lại sau khi nâng cấp hoặc đổi cấu hình |

Có thể bổ sung các mẫu về multi-module, generated code, dependency, test/coverage và dữ liệu cấu hình. Bộ mẫu cần đại diện cho công nghệ và rủi ro của dự án, không chỉ các ví dụ dễ tạo.

## Phân loại mẫu và định nghĩa ground truth

Ground truth là kết luận tham chiếu đã được xác minh cho từng mẫu. Nó mô tả vấn đề có tồn tại hay không, thuộc loại nào, nằm ở đâu, mức độ quan trọng ra sao và điều kiện nào khiến kết luận đúng.

### Positive case

Positive case là mẫu mà nhóm xác nhận có một vấn đề cụ thể. Ví dụ:

- Một đoạn xử lý dữ liệu đầu vào có nguy cơ SQL injection.
- Một nhánh logic bỏ qua kiểm tra null và có thể gây lỗi.
- Một phương thức có độ phức tạp vượt ngưỡng nội bộ đã thống nhất.
- Một đoạn mã trùng lặp vượt ngưỡng block/token do dự án quy định.
- Một dependency mẫu có phiên bản nằm trong phạm vi bị ảnh hưởng bởi advisory đã xác minh.
- Một thay đổi có test nhưng không thực thi nhánh quan trọng đã được xác định trước.

Positive case cần nêu chính xác điều gì được kỳ vọng. Nếu mục tiêu là kiểm tra rule SQL injection, không nên chỉ ghi “mẫu này không an toàn”; hãy chỉ ra source, sink, điều kiện đầu vào và rule/category kỳ vọng.

### Negative control

Negative control là mẫu an toàn có chủ đích, thường được thiết kế gần giống positive case nhưng có biện pháp kiểm soát phù hợp. Nó giúp phát hiện rule quá rộng hoặc analyzer không hiểu ngữ cảnh.

Ví dụ:

- Truy vấn SQL dùng parameter binding thay vì nối chuỗi đầu vào.
- Đường dẫn file được chuẩn hóa và kiểm tra theo thư mục gốc cho phép.
- Hàm có nhiều nhánh nhưng được tách rõ, không vượt ngưỡng complexity của quy ước dự án.
- Hai đoạn code có cấu trúc tương tự nhưng khác trách nhiệm và không được xem là duplication theo tiêu chí đã chọn.
- Một biến được kiểm tra null trước khi truy cập.

Không nên coi negative control là “không có bất kỳ finding nào”. Mẫu an toàn có thể chứa code smell khác ngoài mục tiêu kiểm tra. Ground truth cần ghi rule nào không được xuất hiện và rule nào vẫn có thể xuất hiện hợp lệ.

### Boundary case

Boundary case kiểm tra điều kiện gần ngưỡng hoặc tình huống phụ thuộc ngữ cảnh. Ví dụ:

- Một block duplication nằm ngay dưới và ngay trên ngưỡng token/dòng.
- Một method có complexity bằng ngưỡng và một method vượt ngưỡng một đơn vị.
- Một test thực thi dòng lệnh nhưng không đi qua nhánh điều kiện.
- Một truy vấn dùng parameter binding ở phần chính nhưng có một thành phần động khác cần xem xét.
- Một file generated code được cấu hình loại trừ, trong khi file source tương ứng vẫn phải được phân tích.

Boundary case đặc biệt hữu ích để xác minh cách cấu hình threshold, exclusions và rule parameters.

### Regression case

Regression case lưu lại một lỗi của chính quy trình phân tích. Có thể là:

- Một positive case trước đây scanner không phát hiện.
- Một negative control trước đây bị báo nhầm.
- Một finding bị gán sai module hoặc vị trí sau khi file được đổi tên.
- Một report coverage không được nhập do thay đổi path mapping.
- Một rule bị vô tình tắt sau khi cập nhật profile.

Khi lỗi được khắc phục, giữ mẫu đó trong bộ regression để xác minh các phiên bản sau không tái tạo lỗi.

## Một mẫu chuẩn cần lưu những thông tin nào?

Mỗi case nên có một định danh ổn định và metadata đủ để người khác hiểu cách tạo, chạy và đánh giá kết quả.

| Trường | Ý nghĩa |
|---|---|
| Case ID | Mã duy nhất của mẫu |
| Title | Tên ngắn mô tả mục tiêu kiểm tra |
| Category | Bug, security, maintainability, coverage, duplication, complexity hoặc dependency |
| Label | Positive, negative, boundary hoặc regression |
| Language/framework | Ngôn ngữ, phiên bản và framework liên quan |
| Fixture path | Đường dẫn đến mã hoặc dữ liệu mẫu |
| Expected result | Finding/rule/metric được kỳ vọng hoặc không được kỳ vọng |
| Expected location | File, symbol, dòng/vùng hoặc vị trí logic |
| Preconditions | Build flags, dependency, cấu hình, dữ liệu và môi trường cần thiết |
| Rationale | Vì sao kết luận ground truth là đúng |
| Evidence | Test, review, advisory, tiêu chuẩn hoặc phân tích hỗ trợ kết luận |
| Owner/reviewer | Người tạo và người xác nhận mẫu |
| Version | Phiên bản case và lịch sử thay đổi |

Ground truth cần được review độc lập với kết quả scanner đang đánh giá. Nếu chỉ một người tạo mẫu và tự xác nhận mà không có bằng chứng, bộ dữ liệu có thể mang theo giả định sai.

### Ví dụ manifest cho một case

~~~yaml
case_id: SEC-JAVA-001
title: Truy vấn SQL nối trực tiếp dữ liệu đầu vào
label: positive
category: security
language: java
language_version: 21
framework: jdbc
fixture:
  path: fixtures/java/sql/unsafe-query/
  entry_file: SearchRepository.java
expected:
  findings:
    - rule_family: sql-injection
      severity_minimum: high
      location:
        symbol: SearchRepository.findByQuery
        file: SearchRepository.java
  forbidden_findings: []
preconditions:
  build_required: true
  test_required: false
ground_truth:
  rationale: Đầu vào không tin cậy được ghép trực tiếp vào câu truy vấn.
  evidence: reviewed-example
  reviewer: application-security-reviewer
case_version: 1
~~~

Đây là manifest minh họa, không phải schema bắt buộc. Giá trị rule family và severity cần được ánh xạ theo taxonomy của dự án. Không nên gắn một rule ID riêng của nhà cung cấp vào ground truth nếu mục tiêu là so sánh nhiều công cụ; có thể lưu cả taxonomy chung và mapping theo từng analyzer.

## Thiết kế positive và negative case thành cặp

Một cách hiệu quả là tạo cặp mẫu có cùng mục tiêu nhưng khác cách triển khai. Điều này giúp biết scanner phân biệt được vấn đề thực sự hay chỉ phản ứng với một chuỗi ký tự.

### Ví dụ: SQL query

Positive case:

~~~java
String sql = "SELECT * FROM orders WHERE customer_id = '" + customerId + "'";
Statement statement = connection.createStatement();
ResultSet result = statement.executeQuery(sql);
~~~

Negative control:

~~~java
String sql = "SELECT * FROM orders WHERE customer_id = ?";
PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, customerId);
ResultSet result = statement.executeQuery();
~~~

Mục tiêu không phải kiểm tra scanner có tìm được từ khóa SQL hay không. Scanner cần nhận diện được cách dữ liệu được đưa vào truy vấn và phân biệt cách nối chuỗi với parameter binding. Ground truth phải ghi rõ framework/API và điều kiện dữ liệu đầu vào.

### Ví dụ: kiểm tra null

Positive case có thể truy cập thuộc tính mà không kiểm tra đối tượng có null hay không. Negative control kiểm tra null hoặc dùng kiểu dữ liệu/construct bảo đảm giá trị tồn tại trước khi truy cập.

Khi đánh giá, cần xem ngữ cảnh khởi tạo và hợp đồng của method. Một biến có thể không cần kiểm tra null nếu API đảm bảo non-null; rule chỉ nhìn một dòng có thể báo nhầm. Bộ mẫu nên có cả trường hợp hợp đồng non-null được khai báo rõ để kiểm tra hiểu biết ngữ nghĩa.

### Ví dụ: duplication

Tạo hai mẫu với hai block trùng lặp có cùng cấu trúc nhưng khác ngưỡng:

- Một cặp block vượt ngưỡng mà dự án quy định.
- Một cặp ngắn hơn ngưỡng hoặc chỉ giống cấu trúc cú pháp nhưng không được tính là duplicate theo policy.

Không nên mặc định mọi đoạn giống nhau đều cần trích xuất thành hàm chung. Ground truth ở đây là kết quả theo định nghĩa duplication của công cụ và policy dự án, còn quyết định refactor vẫn cần đánh giá thiết kế.

### Ví dụ: complexity

Tạo một method có số nhánh và luồng điều khiển đã tính trước, cùng một method tương đương về hành vi nhưng được chia thành các hàm nhỏ. Ghi rõ metric đang kiểm tra là Cyclomatic Complexity, Cognitive Complexity hay metric khác. Không gộp các định nghĩa thành một nhãn “complexity” chung.

## Định nghĩa kết quả kỳ vọng ở cấp finding

Ground truth không nhất thiết phải biết chính xác ID nội bộ mà scanner sẽ tạo. Thay vào đó, mô tả các thuộc tính đủ để đối chiếu:

- Loại vấn đề hoặc taxonomy chung.
- Rule family hoặc nhóm rule được kỳ vọng.
- Mức độ tối thiểu nếu severity có thể khác giữa công cụ.
- File và symbol chứa vấn đề.
- Vị trí chính hoặc vùng mã, với sai số cho phép nếu line mapping khác nhau.
- Bằng chứng hoặc dataflow cần được nhận diện.
- Các finding không được xuất hiện trên negative control.
- Trường hợp được chấp nhận là không hỗ trợ hoặc ngoài scope.

Ví dụ, hai scanner có thể dùng rule ID khác nhau nhưng cùng phát hiện SQL injection tại method mục tiêu. Hệ thống đối chứng cần có mapping từ rule của từng scanner sang taxonomy chung. Không nên yêu cầu hai công cụ có ID hoặc message giống hệt nhau.

### Đối chiếu vị trí

Vị trí finding có thể dịch chuyển do formatter, import hoặc thay đổi dòng ở phía trên. Vì vậy:

- Ưu tiên file và symbol khi có.
- Dùng line range để kiểm tra vị trí trên revision cụ thể.
- Cho phép tolerance đã định nghĩa trước nếu công cụ có cách đánh dấu vùng khác nhau.
- Không cho phép tolerance quá rộng đến mức finding ở method khác vẫn được coi là đúng.
- Với dataflow, kiểm tra cả source và sink nếu mục tiêu case yêu cầu.

Nếu scanner báo đúng category nhưng chỉ sai file hoặc symbol, không nên tính là phát hiện hoàn toàn chính xác. Có thể ghi nhận thành partial match để phân tích chất lượng location riêng.

## Đo precision, recall và false alarm

Khi case được gắn nhãn rõ ràng, nhóm có thể đánh giá kết quả bằng ma trận confusion ở cấp case hoặc finding.

| Kết quả | Ý nghĩa |
|---|---|
| True Positive (TP) | Công cụ phát hiện đúng một vấn đề đã được xác nhận |
| False Positive (FP) | Công cụ báo vấn đề trên mẫu được xác nhận là an toàn đối với rule mục tiêu |
| False Negative (FN) | Vấn đề đã biết nhưng công cụ không phát hiện |
| True Negative (TN) | Công cụ không báo rule mục tiêu trên mẫu được xác nhận an toàn |

Hai chỉ số thường dùng:

\[
\text{Precision} = \frac{TP}{TP + FP}
\]

\[
\text{Recall} = \frac{TP}{TP + FN}
\]

Precision cao nghĩa là trong số các finding công cụ báo, tỷ lệ finding đúng cao. Recall cao nghĩa là trong số các vấn đề đã biết trong bộ mẫu, công cụ phát hiện được tỷ lệ lớn.

Có thể dùng F1 để xem cân bằng giữa precision và recall:

\[
F1 = 2 \times \frac{\text{Precision} \times \text{Recall}}{\text{Precision} + \text{Recall}}
\]

### Ví dụ tính toán

Giả sử bộ kiểm thử có 20 positive case và 30 negative control. Scanner phát hiện đúng 18 positive case, bỏ sót 2 positive case và tạo 3 finding sai trên negative control.

- TP = 18
- FN = 2
- FP = 3
- TN = 27 nếu mỗi negative control được tính là một đơn vị và không có finding mục tiêu.

Khi đó:

- Precision = 18 / (18 + 3) ≈ 85,7%.
- Recall = 18 / (18 + 2) = 90%.
- F1 ≈ 87,8%.

Các con số chỉ có ý nghĩa với cách định nghĩa đơn vị đo đã nêu. Nếu một file có thể chứa nhiều finding, đếm theo file sẽ khác đếm theo issue instance. Nhóm cần ghi rõ đang tính ở cấp case, finding hay file.

### Cẩn trọng khi dùng TN

Trong phân tích tĩnh, không gian “không có vấn đề” rất lớn và khó liệt kê đầy đủ. Vì vậy, TN thường chỉ phản ánh các negative control đã chọn, không đại diện cho toàn bộ repository. Không nên dùng accuracy = (TP + TN) / tổng số mẫu làm chỉ số duy nhất vì số lượng negative case có thể áp đảo và làm kết quả trông tốt hơn thực tế.

Precision, recall và F1 cũng không thay thế review chuyên môn. Ground truth có thể thiếu, case có thể không đại diện hoặc một rule có thể không áp dụng cho mọi framework.

## Đánh giá riêng chất lượng vị trí và mức độ cảnh báo

Một finding đúng loại nhưng không chỉ được vị trí hữu ích sẽ làm developer tốn thời gian tìm nguyên nhân. Nên đánh giá thêm:

- **Location accuracy:** file, symbol và line range có trỏ đúng vùng mã không?
- **Rule accuracy:** rule hoặc category có mô tả đúng vấn đề không?
- **Severity calibration:** mức độ có phù hợp với policy và bối cảnh của case không?
- **Evidence quality:** message, dataflow hoặc code context có đủ để xác minh không?
- **Remediation usefulness:** hướng khắc phục có đúng và khả thi không?

Có thể chấm từng thuộc tính theo thang định tính như **Correct**, **Partially correct**, **Incorrect** và **Not available**. Không nên gộp mọi thuộc tính vào một điểm duy nhất nếu nhóm cần biết nguyên nhân chất lượng thấp.

Severity cần được đánh giá theo rubric của dự án. Một tool có thể dùng Critical, tool khác dùng Blocker; hãy ánh xạ theo tác động và policy thay vì so sánh tên trực tiếp.

## Đối chứng coverage bằng test fixture đã biết

Coverage là phép đo dựa trên test execution và report. Để kiểm tra độ tin cậy của coverage pipeline, cần có fixture với hành vi và đường đi thực thi đã biết.

### Xây dựng fixture coverage

Một fixture nhỏ có thể có:

- Một hàm với hai nhánh điều kiện.
- Một test chỉ đi qua nhánh đúng.
- Một test bổ sung đi qua nhánh sai.
- Một dòng không thể thực thi hoặc được công cụ loại trừ theo quy tắc.

Ví dụ:

~~~java
int classify(int value) {
    if (value > 0) {
        return 1;
    }
    return 0;
}
~~~

Nếu test chỉ gọi hàm với giá trị dương, nhánh điều kiện false chưa được thực thi. Khi thêm test với giá trị bằng không hoặc âm, cả hai nhánh có thể được thực thi. Kết quả line coverage và branch coverage có thể khác nhau, vì vậy fixture cần ghi rõ metric đang đối chứng.

### Những gì cần xác minh

- Test runner thực sự chạy các test được dự kiến.
- Coverage agent/collector được kích hoạt.
- Report được tạo và không rỗng.
- Report thuộc đúng commit và đúng bytecode.
- File path trong report khớp source path scanner.
- Dòng và nhánh được đánh dấu đúng.
- Test bị skip hoặc report thiếu được thể hiện là trạng thái dữ liệu lỗi, không phải coverage bằng không.
- Report tổng hợp nhiều module không cộng trùng số liệu.

### Phân biệt test coverage và rule coverage

Test coverage đo mức độ mã được thực thi bởi test theo một định nghĩa cụ thể. Rule coverage có thể được dùng theo nghĩa khác, chẳng hạn tỷ lệ rule được kích hoạt hoặc số loại kiểm tra đã chạy. Hai khái niệm này không được dùng thay thế nhau.

Một fixture có coverage 100% không chứng minh scanner phát hiện đúng bug. Ngược lại, scanner phát hiện đúng một vấn đề không chứng minh test suite bao phủ đủ hành vi. Nên đối chứng từng loại kết quả riêng.

## Đối chứng duplication và complexity

Các metric maintainability cũng cần fixture có kỳ vọng rõ, nhưng không phải lúc nào cũng có một đáp án tuyệt đối. Nhóm cần cố định định nghĩa và threshold trước khi đánh giá.

### Duplication

Chuẩn bị các trường hợp:

1. Hai block trùng nhau vượt ngưỡng tối thiểu.
2. Hai block giống nhau nhưng ngắn hơn ngưỡng.
3. Hai đoạn có cùng cấu trúc cú pháp nhưng khác ngữ nghĩa.
4. Một đoạn lặp trong generated code được loại trừ theo policy.
5. Một đoạn lặp trong test code nếu cấu hình có quy định riêng.

Ghi lại token/line threshold, file type, exclusions và cách tính duplication density. Kết quả kỳ vọng nên nêu block nào phải được phát hiện và block nào không thuộc phạm vi.

### Complexity

Chuẩn bị các method có complexity đã được tính theo đúng metric và phiên bản quy tắc. Có thể có:

- Method đơn giản dưới ngưỡng.
- Method đúng bằng ngưỡng.
- Method vượt ngưỡng một đơn vị.
- Method có nhiều điều kiện lồng nhau để phân biệt Cyclomatic và Cognitive Complexity.
- Refactor chia method lớn thành các hàm nhỏ nhưng giữ nguyên hành vi.

Không nên so sánh metric complexity giữa hai công cụ nếu chúng dùng công thức khác nhau mà không chuẩn hóa. Cần lưu tên metric, công thức hoặc tài liệu định nghĩa, ngưỡng và cách tổng hợp theo method/class/module.

### Không biến metric thành kết luận thiết kế tự động

Duplication hoặc complexity cao là tín hiệu cần review. Có trường hợp duplication được chấp nhận để giữ độc lập giữa các module; có trường hợp một hàm nhiều nhánh là biểu diễn rõ ràng của quy tắc nghiệp vụ. Ground truth của fixture cần xác định điều gì đang được kiểm tra, còn quyết định refactor vẫn cần xem xét bối cảnh.

## Đối chứng rule profile và quality gate

Bộ mẫu có thể kiểm tra không chỉ scanner mà cả cấu hình thực thi:

- Rule mục tiêu có được bật trong quality profile không?
- Rule có áp dụng cho đúng ngôn ngữ và phiên bản không?
- Severity có được mapping đúng không?
- File/module có nằm trong scope không?
- Exclusion có vô tình loại mẫu cần kiểm tra không?
- Finding mới có được phân biệt với finding tồn đọng không?
- Quality gate có đánh giá đúng metric và ngưỡng không?
- Trạng thái Pending, Error, Missing có bị chuyển nhầm thành Passed không?

Nên có ít nhất một positive case được thiết kế để làm gate fail và một bộ mẫu đạt gate. Sau đó thay đổi một điều kiện có kiểm soát để xác nhận gate phản ứng đúng.

| Tình huống | Kết quả mong đợi |
|---|---|
| Positive case tạo finding bị gate chặn | Gate failed với đúng điều kiện và finding |
| Negative control không tạo finding mục tiêu | Không bị gate chặn bởi rule đó |
| Coverage report hợp lệ dưới ngưỡng | Gate failed theo coverage condition |
| Coverage report thiếu | Gate error/pending theo policy, không tự coi là 0 hoặc pass |
| Scanner không hoàn tất | Không được báo gate passed |
| Rule bị tắt có chủ đích trong profile thử nghiệm | Báo cáo cho thấy rule không được áp dụng, không kết luận scanner bỏ sót |

Quality gate là chính sách của tổ chức. Ground truth cần ghi cả kết quả kỹ thuật và điều kiện gate kỳ vọng để phân biệt lỗi analyzer với lỗi cấu hình.

## Tổ chức bộ corpus để chạy lặp lại

Một cấu trúc đơn giản có thể chia fixture theo ngôn ngữ, loại vấn đề và nhãn:

~~~text
known-cases/
  manifest.yml
  java/
    security/
      positive/
        sql-injection-001/
      negative/
        parameterized-query-001/
    reliability/
      positive/
        unchecked-null-001/
      negative/
        explicit-null-guard-001/
    metrics/
      coverage/
        branch-not-covered-001/
      duplication/
        duplicate-block-above-threshold-001/
      complexity/
        nested-conditions-above-threshold-001/
  typescript/
    security/
    maintainability/
  python/
    reliability/
  regression/
    scanner-version/
    profile-change/
    path-mapping/
~~~

Đây là ví dụ tổ chức. Có thể dùng repository riêng hoặc thư mục test trong repository công cụ. Mỗi fixture nên độc lập, có README hoặc manifest mô tả cách build/run và không phụ thuộc vào dữ liệu bí mật hoặc dịch vụ production.

### Giữ mẫu nhỏ và cô lập

Một fixture tốt nên kiểm tra một mục tiêu chính. Nếu một file đồng thời chứa SQL injection, null dereference, complexity cao và duplication, scanner có thể báo nhiều finding nhưng nhóm khó xác định case nào thất bại.

Có thể tạo fixture tổng hợp cho tình huống tích hợp, nhưng cần giữ các case đơn lẻ để tìm nguyên nhân. Khi fixture phụ thuộc framework hoặc dependency, khóa phiên bản và cung cấp build command có thể chạy từ checkout sạch.

### Lưu bằng chứng và phiên bản ground truth

Ground truth có thể thay đổi khi:

- Framework thay đổi semantics.
- Rule được định nghĩa lại.
- Một advisory được sửa hoặc rút lại.
- Nhóm cập nhật severity rubric.
- Fixture được chỉnh để loại bỏ yếu tố không liên quan.

Không sửa nhãn cũ mà không lưu lịch sử. Hãy version case, ghi người review, lý do thay đổi và thời điểm có hiệu lực. Khi ground truth thay đổi, cần biết kết quả scanner cũ đã được đánh giá theo phiên bản nhãn nào.

## Quy trình chạy đối chứng

Một lần chạy đối chứng cần cố định các điều kiện để kết quả có thể giải thích và tái lập.

1. Chọn phiên bản corpus và danh sách case.
2. Xác nhận ground truth đã được review và không có case hết hiệu lực.
3. Khóa commit của fixture, dependency và build tool.
4. Ghi scanner, server, plugin, quality profile và rule version.
5. Ghi scope, exclusions, baseline và quality gate.
6. Chạy build/test và tạo report đầu vào nếu case yêu cầu.
7. Chạy analyzer trên đúng revision và lưu analysis ID.
8. Xuất finding ở định dạng có cấu trúc, kèm log và trạng thái từng module.
9. Chuẩn hóa finding và đối chiếu với expected result.
10. Tính precision/recall theo đơn vị đã định nghĩa.
11. Đánh giá vị trí, severity, evidence và remediation riêng.
12. Lưu kết quả, cấu hình và sai khác để có thể chạy lại.

~~~mermaid
flowchart TD
    A[Chọn corpus và phiên bản ground truth] --> B[Khóa revision và điều kiện chạy]
    B --> C[Build, test và tạo report]
    C --> D[Chạy scanner và quality gate]
    D --> E[Kiểm tra analysis complete và scope]
    E --> F[Chuẩn hóa finding thực tế]
    F --> G[Đối chiếu với expected findings]
    G --> H[Tính TP, FP, FN và metric phù hợp]
    H --> I[Review location, severity và evidence]
    I --> J[Lưu kết quả và regression baseline]
~~~

Nếu analysis run lỗi hoặc partial, không nên tính các case không được phân tích như false negative. Hãy đánh dấu Not evaluated hoặc Invalid run, sửa nguyên nhân pipeline rồi chạy lại.

## Đối chiếu giữa nhiều công cụ

Khi so sánh nhiều scanner, ground truth phải độc lập với từng sản phẩm. Không nên lấy rule ID của Tool A làm kết quả kỳ vọng duy nhất rồi coi Tool B không có cùng ID là bỏ sót.

### Dùng taxonomy chung

Có thể dùng taxonomy nội bộ hoặc tiêu chuẩn phân loại phù hợp để mô tả loại vấn đề. Sau đó lập mapping riêng:

| Ground truth | Tool A | Tool B | Tool C |
|---|---|---|---|
| SQL injection | Rule A-101 | Rule B-SQL-4 | Rule C-22 |
| Null dereference | Rule A-210 | Rule B-NPE-1 | Rule C-08 |
| Duplicate block | Metric A-DUP | Metric B-CLONE | Metric C-DUP |

Mapping phải được xác minh bằng tài liệu và kết quả thực tế. Một rule có tên gần giống không đảm bảo semantics giống nhau. Nếu một tool không có khả năng tương đương, ghi Not supported thay vì tính thành false negative.

### So sánh trong cùng điều kiện

Để so sánh công bằng:

- Dùng cùng revision và fixture.
- Dùng cùng scope và exclusions nếu khả năng hỗ trợ cho phép.
- Dùng cùng report coverage hoặc test data.
- Dùng profile tương đương về mục tiêu, không nhất thiết cùng tên.
- Ghi phiên bản từng công cụ và plugin.
- Ghi rõ feature không hỗ trợ hoặc giới hạn.
- Không điều chỉnh riêng một tool sau khi xem kết quả mà không ghi lại.

Nếu mỗi tool cần cấu hình khác nhau để đạt kết quả tốt, lưu cấu hình đó như một phần của phương án đánh giá. Mục tiêu là so sánh giải pháp có thể triển khai thực tế, không phải so sánh một tool được tinh chỉnh với một tool chạy mặc định mà không công bố khác biệt.

## Phân tích mismatch thay vì chỉ ghi điểm

Khi kết quả thực tế khác ground truth, hãy phân loại nguyên nhân trước khi sửa cấu hình.

| Loại sai khác | Dấu hiệu | Hướng điều tra |
|---|---|---|
| Missed detection | Positive case không có finding kỳ vọng | Rule có bật không, ngôn ngữ/framework có được hỗ trợ không, file có nằm trong scope không? |
| False alarm | Negative control bị báo finding mục tiêu | Rule có quá rộng không, analyzer có hiểu framework/context không? |
| Wrong location | Finding đúng loại nhưng trỏ sai file/dòng | Source mapping, generated code, line mapping và revision có đúng không? |
| Wrong classification | Finding có nhưng sai category/rule | Rule mapping, taxonomy và message semantics |
| Severity mismatch | Severity khác rubric kỳ vọng | Severity mapping, context và policy |
| Missing input | Coverage/test/dependency report không có | Build/test task, đường dẫn report và artifact provenance |
| Partial analysis | Một số module không có kết quả | Build failure, timeout, language support và scope |
| Gate mismatch | Kết quả kỹ thuật đúng nhưng gate sai trạng thái | Threshold, new-code baseline và cách xử lý missing data |
| Nondeterministic result | Cùng điều kiện nhưng output thay đổi | Dependency ngoài, cache, concurrency, scanner service và thời gian |

Mỗi mismatch nên có owner và trạng thái xử lý. Không sửa ground truth chỉ để làm cho scanner đạt điểm cao. Chỉ cập nhật nhãn khi có bằng chứng mới cho thấy kết luận tham chiếu ban đầu sai hoặc không còn phù hợp.

## Ngưỡng chấp nhận phải theo rủi ro

Không có một tỷ lệ precision/recall phù hợp cho mọi loại rule. Rule bảo mật có rủi ro cao có thể cần recall cao và quy trình review false positive chặt. Rule style hoặc maintainability có thể chấp nhận mức ưu tiên khác tùy chi phí triage.

Khi đặt ngưỡng, cân nhắc:

- Tác động nếu bỏ sót vấn đề.
- Chi phí xử lý false positive.
- Khả năng kiểm chứng thủ công.
- Mức độ quan trọng của ngôn ngữ/framework.
- Mức độ đại diện của corpus.
- Số lượng case và độ tin cậy của ground truth.
- Hành vi của rule trong repository thực tế.

Không nên đặt ngưỡng tuyệt đối chỉ từ một corpus nhỏ. Một kết quả tốt trên 10 fixture không chứng minh công cụ có cùng hiệu năng trên hàng triệu dòng mã. Corpus là một bằng chứng có kiểm soát, cần kết hợp với pilot trên repository thật, review của chuyên gia và theo dõi sau triển khai.

### Không tối ưu scanner theo một bộ mẫu cố định

Nếu nhà cung cấp hoặc nhóm phát triển biết chính xác mọi fixture, có nguy cơ tinh chỉnh rule để chỉ nhận diện các ví dụ đó. Để giảm rủi ro:

- Duy trì một phần case công khai trong nhóm.
- Giữ một phần case holdout chỉ dùng khi đánh giá phiên bản.
- Thêm case mới từ incident, defect và review đã xác minh.
- Tránh dùng lại fixture huấn luyện hoặc demo của nhà cung cấp làm toàn bộ corpus.
- Kiểm tra các biến thể ngữ cảnh và framework.
- Review định kỳ độ đại diện và nhãn.

Holdout không cần là dữ liệu bí mật; mục tiêu là hạn chế việc cấu hình bị tối ưu quá mức cho một vài ví dụ quen thuộc.

## Tích hợp corpus vào CI và quy trình nâng cấp

Bộ đối chứng có thể chạy như một pipeline riêng khi:

- Nâng phiên bản scanner hoặc language analyzer.
- Thay đổi quality profile hoặc rule parameters.
- Thêm ngôn ngữ/framework mới.
- Thay đổi build tool hoặc report format.
- Thay đổi coverage, duplication hoặc complexity threshold.
- Sửa bộ tích hợp PR hoặc source path mapping.

Không nhất thiết chạy toàn bộ corpus trên mọi commit ứng dụng. Có thể chia:

- **Smoke suite:** vài case đại diện, chạy nhanh khi thay đổi integration.
- **Core regression suite:** các case quan trọng, chạy khi thay scanner/profile.
- **Full validation suite:** toàn bộ corpus, chạy theo lịch hoặc trước release công cụ.

Mỗi pipeline cần lưu version corpus, scanner, profile, commit, analysis ID và report. Nếu một case không chạy do hạ tầng, trạng thái phải là blocked/invalid thay vì pass.

### Ví dụ pipeline logic

~~~yaml
name: Analyzer validation

on:
  workflow_dispatch:
  schedule:
    - cron: "0 3 * * 1"

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Build known-case fixtures
        run: ./scripts/build-known-cases.sh
      - name: Run analyzer
        run: ./scripts/run-known-case-analysis.sh
      - name: Compare with ground truth
        run: ./scripts/compare-known-case-results.sh
      - name: Upload validation evidence
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: analyzer-validation-run-id
          path: validation-results/
          if-no-files-found: warn
          retention-days: 30
~~~

Đây là khung minh họa, các script và đường dẫn cần được xây dựng theo repository thật. Bước upload evidence giúp điều tra cả khi build, scanner hoặc so sánh thất bại. Không để script so sánh trả pass khi analysis run chưa hoàn tất hoặc ground truth không được tải đầy đủ.

## Bảo vệ corpus và dữ liệu nhạy cảm

Ví dụ có vấn đề đã biết có thể chứa pattern bảo mật hoặc code thuộc sở hữu của tổ chức. Bộ corpus cần được quản lý như một tài sản kỹ thuật:

- Không đưa secret thật, token, private key hoặc dữ liệu production vào fixture.
- Dùng dữ liệu giả lập và credential giả không có quyền truy cập.
- Loại bỏ thông tin cá nhân và dữ liệu khách hàng.
- Kiểm soát quyền đọc/ghi corpus và ground-truth manifest.
- Review thay đổi nhãn và fixture qua pull request.
- Lưu lịch sử phiên bản, người phê duyệt và lý do thay đổi.
- Nếu dùng ví dụ từ incident thật, ẩn danh và chỉ giữ phần tối thiểu cần kiểm chứng.
- Xem xét giấy phép trước khi đưa mã nguồn bên ngoài vào corpus.
- Không gửi fixture nhạy cảm đến dịch vụ SaaS nếu chưa được phép.

Các mẫu code cố ý chứa lỗi nên được cô lập trong repository/test project, không được đóng gói hoặc triển khai vào môi trường production. Test runner cần chạy trong môi trường không có credential hoặc dữ liệu thật.

## Quản lý vòng đời của bộ ví dụ chuẩn

Corpus không phải tài liệu tạo một lần rồi bỏ quên. Ngôn ngữ, framework, rule và kiến trúc dự án thay đổi; ground truth cần được duy trì.

Một quy trình quản lý có thể gồm:

1. Đề xuất case mới từ issue đã xác minh, regression hoặc nhu cầu kiểm tra.
2. Viết fixture nhỏ, độc lập và có thể chạy lại.
3. Ghi expected result, rationale và evidence.
4. Review bởi owner ngôn ngữ hoặc chuyên gia bảo mật/chất lượng phù hợp.
5. Gắn version và đưa vào nhóm positive, negative, boundary hoặc regression.
6. Chạy trên scanner/profile chuẩn để xác nhận fixture có thể được phân tích.
7. Lưu kết quả baseline của các phiên bản công cụ.
8. Rà soát định kỳ các case đã lỗi thời hoặc không còn đại diện.
9. Khi sửa ground truth, giữ lịch sử và đánh giá ảnh hưởng đến báo cáo cũ.

Không xóa một case chỉ vì scanner mới không còn phát hiện nó. Trước tiên cần xác định fixture có còn hợp lệ, rule có thay đổi semantics hay công cụ đã có regression.

## Những sai lầm thường gặp khi đối chứng

- **Chỉ dùng ví dụ scanner đã từng phát hiện:** corpus thiên lệch và không kiểm tra được false negative.
- **Không có negative control:** không biết công cụ báo nhầm trên mã an toàn.
- **Ground truth chỉ ghi “có lỗi”:** không thể đối chiếu rule, vị trí, severity hoặc điều kiện.
- **Dùng một file chứa quá nhiều vấn đề:** khi case thất bại khó tìm nguyên nhân.
- **Coi mọi finding trên negative case là false positive:** có thể case chứa vấn đề khác ngoài rule mục tiêu.
- **Đòi rule ID giống nhau giữa các công cụ:** bỏ qua khác biệt taxonomy và semantics.
- **Không định nghĩa cách matching:** cùng issue có thể bị đếm thành FN và FP cùng lúc.
- **Đếm theo file thay vì finding instance:** làm sai precision/recall khi một file có nhiều issue.
- **Coi analysis partial là false negative:** nhầm lỗi pipeline với năng lực scanner.
- **Chỉ dùng accuracy:** số negative lớn có thể che recall thấp.
- **Không kiểm tra location và remediation:** finding đúng loại nhưng khó hành động vẫn bị xem là thành công.
- **Thay ground truth để khớp output:** làm mất tính độc lập của bộ đối chứng.
- **Không version corpus:** kết quả cũ không thể giải thích khi nhãn thay đổi.
- **Không giữ holdout/regression case:** lỗi đã sửa có thể quay lại mà không được nhận ra.
- **Dùng fixture có secret hoặc code production:** tạo rủi ro dữ liệu và vận hành.
- **Chỉ chạy trước khi mua tool:** không phát hiện regression sau nâng cấp scanner/profile.

## Quy trình triển khai đối chứng theo bằng chứng

Nhóm có thể thực hiện theo trình tự:

1. Xác định mục tiêu: kiểm tra năng lực phát hiện, false positive, location, metric hay gate.
2. Lập danh sách rủi ro và công nghệ quan trọng của repository.
3. Tạo positive, negative, boundary và regression cases.
4. Xác minh ground truth độc lập, có rationale và evidence.
5. Chuẩn hóa schema và cách matching finding.
6. Khóa revision, tool version, profile, scope, build/test input và environment.
7. Chạy scanner và xác nhận analysis complete.
8. Đối chiếu finding, vị trí, severity và evidence.
9. Tính precision/recall theo cấp case hoặc finding đã định nghĩa.
10. Đối chứng riêng coverage, duplication, complexity và quality gate.
11. Phân loại mismatch và giao owner xử lý.
12. Lưu baseline, corpus version và báo cáo để so sánh lần sau.
13. Chạy lại khi nâng cấp hoặc thay đổi cấu hình có ảnh hưởng.

## Checklist bộ đối chứng

- [ ] Có mục tiêu rõ cho từng case và từng lần chạy.
- [ ] Corpus có positive, negative, boundary và regression cases.
- [ ] Ground truth được review độc lập và có rationale/evidence.
- [ ] Mỗi case có ID, version, ngôn ngữ, framework và preconditions.
- [ ] Expected rule/category, location và severity được mô tả đủ.
- [ ] Có negative control tương tự positive case để kiểm tra false positive.
- [ ] Có quy tắc matching và tolerance vị trí được định nghĩa trước.
- [ ] Đơn vị tính TP/FP/FN/TN là case, finding hay file được công bố.
- [ ] Precision và recall được xem cùng nhau; accuracy không phải chỉ số duy nhất.
- [ ] Location, severity, evidence và remediation được đánh giá riêng.
- [ ] Coverage fixture kiểm tra report, mapping và nhánh thực thi.
- [ ] Duplication/complexity fixture dùng đúng metric và threshold đã định nghĩa.
- [ ] Quality gate được kiểm tra cả pass, fail, missing và error.
- [ ] Analysis partial/failed không bị tính như scanner bỏ sót.
- [ ] Tool version, profile, scope, baseline và commit được lưu.
- [ ] Corpus có version, owner, reviewer và lịch sử thay đổi.
- [ ] Có smoke, regression và full validation suites phù hợp.
- [ ] Fixture không chứa secret, dữ liệu production hoặc mã không được phép.

## Kết luận

Đối chứng kết quả trên ví dụ có vấn đề đã biết giúp nhóm xác minh scanner và cấu hình bằng bằng chứng có thể lặp lại. Bộ corpus cần có positive case để đo khả năng phát hiện, negative control để đo false positive, boundary case để kiểm tra ngưỡng/ngữ cảnh và regression case để ngăn lỗi cũ quay lại. Ground truth phải được review độc lập, mô tả rõ rule/category, vị trí và điều kiện kỳ vọng; kết quả cần được đối chiếu theo finding với cách matching được định nghĩa trước. Precision, recall, location accuracy, severity và remediation nên được đánh giá riêng; coverage, duplication, complexity và quality gate cũng cần fixture và phép kiểm tra phù hợp với từng metric. Khi khóa revision, tool version, profile, scope và report input, lưu provenance và duy trì corpus theo phiên bản, nhóm có thể so sánh công cụ và phát hiện regression mà không nhầm lỗi phân tích với lỗi pipeline hoặc thay đổi cấu hình.
