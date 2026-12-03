# Data quality của metric

Trong quản trị rủi ro, một chỉ số có thể ảnh hưởng đến quyết định ưu tiên xử lý lỗ hổng, chấp nhận rủi ro còn lại, phân bổ ngân sách hoặc báo cáo với lãnh đạo. Nếu dữ liệu đầu vào thiếu, sai, cũ hoặc không nhất quán, kết quả tính toán có thể trông rất chính xác nhưng lại mô tả sai tình trạng thực tế. Ví dụ, dashboard hiển thị không có lỗ hổng nghiêm trọng quá hạn có thể xuất phát từ việc một nhóm máy chủ chưa gửi dữ liệu quét; tỷ lệ kiểm soát đạt cao có thể do các kiểm soát chưa được đánh giá bị loại khỏi mẫu số.

**Data quality của metric (chất lượng dữ liệu của chỉ số)** là mức độ dữ liệu được dùng để tính toán, diễn giải và báo cáo một metric đáp ứng các yêu cầu đã xác định về tính đầy đủ, chính xác, hợp lệ, nhất quán, duy nhất, kịp thời, toàn vẹn và khả năng truy vết. Chất lượng cần được đánh giá xuyên suốt từ nguồn dữ liệu, quá trình thu thập và biến đổi đến công thức tính, dashboard và báo cáo.

Trong GRC, metric có thể là KPI đo hiệu suất, KRI theo dõi mức phơi nhiễm rủi ro hoặc KCI phản ánh hoạt động của kiểm soát. Chất lượng dữ liệu quyết định liệu các chỉ số này có đủ tin cậy để hỗ trợ quyết định hay không. Vì vậy, tổ chức cần định nghĩa tiêu chí chất lượng, gán trách nhiệm cho dữ liệu và metric, kiểm tra tự động lẫn thủ công, công khai giới hạn và xử lý sai lệch theo quy trình.

Chất lượng dữ liệu không đồng nghĩa với việc mọi trường đều phải có giá trị hoặc mọi chỉ số phải được cập nhật tức thời. Dữ liệu phù hợp là dữ liệu đáp ứng mục đích đo lường, phạm vi, độ chính xác và thời gian cần thiết. Một báo cáo tháng có thể chấp nhận dữ liệu cập nhật theo tháng nếu ngày chốt được công bố; cùng dữ liệu đó có thể không phù hợp để điều hành một cảnh báo cần phản ứng trong vài phút.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao chất lượng dữ liệu ảnh hưởng đến độ tin cậy của KPI, KRI và KCI.
- Phân biệt các chiều chất lượng dữ liệu và lựa chọn tiêu chí phù hợp với từng metric.
- Xác định nguồn dữ liệu, chủ sở hữu, phạm vi và luồng biến đổi của metric.
- Thiết kế quy tắc kiểm tra chất lượng tại nguồn, khi xử lý và trước khi báo cáo.
- Thực hiện đối chiếu, kiểm tra mẫu số, xử lý dữ liệu thiếu, trùng và đến muộn.
- Phân biệt giá trị bằng không, dữ liệu thiếu, dữ liệu không hợp lệ và không áp dụng.
- Thiết lập trạng thái chất lượng, ngưỡng chấp nhận và quy trình xử lý sai lệch.
- Quản lý thay đổi định nghĩa, công thức, nguồn và phiên bản metric.
- Đánh giá tác động của lỗi dữ liệu đến rủi ro và quyết định quản trị.
- Xây dựng bằng chứng, chỉ số chất lượng và kế hoạch cải tiến.

## 1. Chất lượng dữ liệu của metric là gì?

Metric là kết quả đo được tạo ra từ dữ liệu theo một định nghĩa và phương pháp tính. Một metric GRC thường kết hợp nhiều bản ghi từ các hệ thống khác nhau. Ví dụ, tỷ lệ tài khoản đặc quyền được rà soát đúng hạn có thể cần dữ liệu từ IAM, danh mục tài sản, hồ sơ nhân sự, lịch chiến dịch và hệ thống phê duyệt.

Chất lượng dữ liệu của metric là khả năng dữ liệu đáp ứng đúng yêu cầu sử dụng. Nó không chỉ là việc dữ liệu không có lỗi cú pháp. Một bản ghi có định dạng ngày hợp lệ nhưng thuộc sai kỳ báo cáo vẫn là dữ liệu kém chất lượng đối với metric theo tháng. Một danh sách tài sản có đủ trường nhưng thiếu toàn bộ máy chủ thuộc một đơn vị cũng không đầy đủ.

### 1.1. Vì sao chất lượng dữ liệu quan trọng?

- **Tránh quyết định sai:** lãnh đạo không nên chấp nhận rủi ro hoặc giảm nguồn lực dựa trên số liệu sai.
- **Phát hiện điểm mù:** dữ liệu thiếu có thể cho thấy tài sản, hệ thống hoặc kiểm soát chưa được giám sát.
- **Đảm bảo so sánh:** số liệu giữa các kỳ chỉ có ý nghĩa khi định nghĩa và phạm vi tương đương.
- **Hỗ trợ kiểm toán:** kết quả cần truy về nguồn, cách tính và người xác nhận.
- **Tăng trách nhiệm:** chủ sở hữu biết dữ liệu nào mình phải duy trì và xử lý.
- **Giảm cảnh báo sai:** dữ liệu trùng hoặc lỗi có thể tạo cảnh báo không cần thiết.
- **Đo hiệu quả kiểm soát:** dữ liệu không đáng tin có thể làm kiểm soát có vẻ hiệu quả hoặc kém hiệu quả hơn thực tế.

### 1.2. Chất lượng dữ liệu và chất lượng metric

Hai khái niệm có liên quan nhưng không giống nhau:

| Khái niệm | Trọng tâm | Ví dụ vấn đề |
|---|---|---|
| Data quality | Dữ liệu đầu vào và dữ liệu trung gian có đáp ứng tiêu chí không? | Thiếu bản ghi tài sản, ngày sai, bản ghi trùng |
| Metric quality | Định nghĩa, công thức, phạm vi và cách diễn giải có phù hợp không? | Mẫu số không phù hợp, ngưỡng không có căn cứ |
| Reporting quality | Kết quả có được trình bày đúng kỳ, rõ giới hạn và đúng đối tượng không? | Dashboard hiển thị dữ liệu cũ như dữ liệu mới |

Một metric có thể được tính đúng từ dữ liệu đầu vào nhưng vẫn không có ý nghĩa nếu định nghĩa sai. Ngược lại, định nghĩa tốt cũng không cứu được metric khi dữ liệu nguồn thiếu hoặc không chính xác. Cần kiểm soát cả ba lớp.

### 1.3. Chất lượng phụ thuộc mục đích

Không có một ngưỡng chất lượng áp dụng cho mọi dữ liệu. Mức chấp nhận cần căn cứ vào:

- Mức độ trọng yếu của rủi ro hoặc quyết định.
- Tốc độ dữ liệu cần được cập nhật.
- Mức chính xác cần thiết.
- Phạm vi tài sản hoặc đơn vị.
- Nghĩa vụ pháp lý, hợp đồng và chính sách.
- Khả năng xác minh và chi phí thu thập.

Ví dụ, một báo cáo tổng hợp xu hướng theo quý có thể dùng dữ liệu đã đối chiếu theo kỳ. Cảnh báo về tài khoản đặc quyền bất thường cần dữ liệu cập nhật nhanh và nguồn có độ bao phủ cao hơn.

## 2. Các chiều chất lượng dữ liệu

Để đánh giá có hệ thống, tổ chức cần phân biệt các chiều chất lượng. Một nguồn có thể đạt ở chiều này nhưng chưa đạt ở chiều khác.

### 2.1. Tính đầy đủ (Completeness)

Tính đầy đủ phản ánh liệu dữ liệu cần thiết có hiện diện trong phạm vi đo hay không.

Ví dụ:

- Danh mục tài sản có bao gồm toàn bộ máy chủ production không?
- Danh sách tài khoản có bao gồm tài khoản dịch vụ và nhà cung cấp không?
- Kết quả kiểm tra kiểm soát có đủ cho tất cả đơn vị thuộc phạm vi không?
- Mỗi hành động khắc phục có mã, owner và hạn hoàn thành không?

Có thể đo tỷ lệ bản ghi có đủ trường bắt buộc:

[
\text{Completeness} =
\frac{\text{Số bản ghi đáp ứng trường bắt buộc}}
{\text{Tổng bản ghi thuộc phạm vi}}
\times 100\%
\]

Tỷ lệ này chỉ đo sự hiện diện của trường, không chứng minh giá trị trong trường là đúng. Cần kiểm tra cả độ bao phủ của toàn bộ tập dữ liệu, không chỉ các bản ghi đã được trích xuất.

### 2.2. Tính chính xác (Accuracy)

Tính chính xác phản ánh dữ liệu có đúng với trạng thái hoặc sự kiện thực tế không.

Ví dụ:

- Chủ sở hữu ghi trong CMDB có còn chịu trách nhiệm tài sản không?
- Trạng thái lỗ hổng đã được khắc phục có đúng với kết quả xác minh không?
- Ngày đóng sự cố có phản ánh thời điểm thực tế đáp ứng tiêu chí đóng không?
- Mức độ nghiêm trọng có phù hợp với phương pháp phân loại được phê duyệt không?

Accuracy thường cần đối chiếu với nguồn có thẩm quyền, kiểm tra mẫu, quan sát thực tế hoặc xác nhận của người chịu trách nhiệm. Dữ liệu đúng định dạng không đồng nghĩa dữ liệu chính xác.

### 2.3. Tính hợp lệ (Validity)

Tính hợp lệ kiểm tra dữ liệu có tuân theo miền giá trị, định dạng, kiểu và quy tắc nghiệp vụ đã định nghĩa không.

Ví dụ:

- Trạng thái phát hiện chỉ được nhận các giá trị đã quy định.
- Ngày hết hạn phải sau ngày cấp quyền.
- Tỷ lệ phải nằm trong khoảng 0% đến 100%.
- Mức độ rủi ro phải thuộc thang được phê duyệt.
- Mã đơn vị phải tồn tại trong danh mục hợp lệ.

### 2.4. Tính nhất quán (Consistency)

Tính nhất quán phản ánh dữ liệu không mâu thuẫn giữa các trường, hệ thống hoặc kỳ báo cáo.

Ví dụ:

- Một mã rủi ro không được có hai chủ sở hữu khác nhau trong cùng thời điểm nếu mô hình dữ liệu chỉ cho phép một owner chính.
- Sự cố ở trạng thái Closed phải có ngày đóng và tiêu chí đóng phù hợp.
- Tổng số bản ghi theo các nhóm phải khớp tổng số trong phạm vi nếu các nhóm loại trừ lẫn nhau.
- Một tài sản không nên có hai mức phân loại khác nhau giữa CMDB và báo cáo dữ liệu nếu chưa có quy tắc ưu tiên.

Nhất quán không có nghĩa mọi hệ thống phải có cùng cấu trúc. Cần có quy tắc ánh xạ và nguồn có thẩm quyền khi các hệ thống sử dụng mô hình khác nhau.

### 2.5. Tính duy nhất (Uniqueness)

Tính duy nhất kiểm tra một thực thể có bị ghi nhận nhiều lần ngoài ý muốn hay không.

Ví dụ:

- Một phát hiện lỗ hổng được nhập hai lần từ hai nguồn.
- Một nhà cung cấp có nhiều tên hiển thị nhưng cùng pháp nhân.
- Một tài sản có hai mã khác nhau do di chuyển giữa hệ thống.
- Một hành động được tạo lại sau khi đồng bộ lỗi.

Không phải mọi bản ghi giống nhau đều là trùng. Hai sự cố có cùng loại và cùng ngày vẫn có thể là hai sự kiện riêng. Cần xác định khóa nghiệp vụ hoặc quy tắc nhận diện trùng trước khi loại bỏ.

### 2.6. Tính kịp thời và độ mới (Timeliness/Freshness)

Timeliness phản ánh dữ liệu có sẵn khi cần sử dụng không. Freshness phản ánh dữ liệu có được cập nhật trong giới hạn tuổi dữ liệu đã quy định không.

Ví dụ:

- Dữ liệu KRI cập nhật hằng tuần nhưng báo cáo được phát hành trước khi lần đồng bộ tuần hoàn tất.
- Danh sách nhân sự đã cũ khiến tài khoản của người nghỉ việc vẫn xuất hiện như tài khoản hợp lệ.
- Báo cáo lỗ hổng dùng kết quả quét từ nhiều tuần trước trong khi hệ thống thay đổi liên tục.

Có thể đo tuổi dữ liệu:

[
\text{Data age} = \text{Thời điểm hiện tại} - \text{Thời điểm dữ liệu nguồn được cập nhật}
\]

Giới hạn tuổi dữ liệu cần được xác định theo mục đích. Không nên chỉ dựa vào thời điểm file được tải lên; cần biết thời điểm dữ liệu nguồn thực sự được ghi nhận.

### 2.7. Tính toàn vẹn (Integrity)

Tính toàn vẹn phản ánh dữ liệu có được bảo vệ khỏi sửa đổi, xóa hoặc thay thế trái phép hay không. Cần có kiểm soát truy cập, phân tách nhiệm vụ, nhật ký thay đổi, sao lưu và cơ chế xác minh khi phù hợp.

Đối với báo cáo GRC đã phê duyệt, cần giữ phiên bản và lịch sử thay đổi. Nếu số liệu bị thay đổi sau phát hành mà không có dấu vết, người dùng không thể xác định bản báo cáo nào là căn cứ cho quyết định.

### 2.8. Khả năng truy vết (Traceability)

Khả năng truy vết cho phép đi từ kết quả metric về công thức, dữ liệu trung gian, bản ghi nguồn, thời điểm và người chịu trách nhiệm.

Ví dụ, khi dashboard báo có 18 lỗ hổng nghiêm trọng quá hạn, người xem cần biết:

- 18 bản ghi nào được tính?
- Tài sản và chủ sở hữu tương ứng là ai?
- Mức nghiêm trọng lấy từ nguồn nào?
- Ngày đến hạn được xác định theo quy tắc nào?
- Bản ghi nào bị loại và vì sao?
- Ai xác nhận dữ liệu và thời điểm nào?

### 2.9. Mức độ phù hợp (Relevance)

Dữ liệu có thể chính xác nhưng không phù hợp với mục đích đo. Ví dụ, số lượng email phishing được gửi đến toàn tổ chức không trực tiếp cho biết số nhân viên đã nhấp vào liên kết; dùng số lượng email làm đại diện cho mức độ nhận thức có thể dẫn đến diễn giải sai.

Tính phù hợp yêu cầu chỉ số và dữ liệu phản ánh đúng khái niệm cần đo, phạm vi và quyết định đang hỗ trợ.

### 2.10. Bảng tổng hợp

| Chiều chất lượng | Câu hỏi cốt lõi | Ví dụ lỗi |
|---|---|---|
| Completeness | Có thiếu bản ghi hoặc trường bắt buộc không? | Thiếu một nhóm tài sản |
| Accuracy | Giá trị có đúng thực tế không? | Owner đã chuyển công tác |
| Validity | Giá trị có tuân theo quy tắc không? | Ngày đóng trước ngày mở |
| Consistency | Các nguồn và trường có mâu thuẫn không? | Trạng thái khác nhau giữa hai hệ thống |
| Uniqueness | Có bản ghi trùng không? | Một phát hiện bị tính hai lần |
| Timeliness/Freshness | Dữ liệu có đủ mới và đúng lúc không? | Kết quả quét đã cũ |
| Integrity | Dữ liệu có được bảo vệ không? | Báo cáo bị sửa không có log |
| Traceability | Có truy về nguồn và cách tính không? | Không biết số liệu đến từ truy vấn nào |
| Relevance | Dữ liệu có đo đúng điều cần đo không? | Dùng số email gửi thay cho hành vi nhấp |

## 3. Chất lượng dữ liệu trong vòng đời metric

Chất lượng cần được kiểm soát ở từng điểm trong luồng dữ liệu. Chỉ kiểm tra khi dashboard đã được tạo sẽ khiến lỗi nguồn và lỗi biến đổi khó xác định.

### 3.1. Vòng đời dữ liệu

<CodeBlock language="mermaid" editable>
flowchart LR
    A["Nguồn dữ liệu"] --> B["Thu thập / Ingestion"]
    B --> C["Kiểm tra đầu vào"]
    C --> D["Chuẩn hóa và biến đổi"]
    D --> E["Kiểm tra quy tắc metric"]
    E --> F["Tính toán"]
    F --> G["Đối chiếu và xác nhận"]
    G --> H["Dashboard / Report"]
    H --> I["Quyết định và hành động"]
    C --> J["Data quality issue"]
    E --> J
    G --> J
    J --> K["Khắc phục và chạy lại có kiểm soát"]
    K --> D
</CodeBlock>

### 3.2. Kiểm soát tại nguồn

Nguồn dữ liệu cần được thiết kế để tạo bản ghi có định danh, thời điểm, trạng thái và chủ sở hữu phù hợp. Ví dụ, hệ thống quản lý hành động cần yêu cầu mã hành động duy nhất, owner, due date và trạng thái hợp lệ.

Kiểm soát tại nguồn thường hiệu quả vì ngăn lỗi ngay khi dữ liệu được tạo. Tuy nhiên, không phải mọi nguồn đều thuộc quyền kiểm soát trực tiếp của nhóm GRC; khi đó cần thỏa thuận dữ liệu, kiểm tra đầu vào và ghi nhận giới hạn.

### 3.3. Kiểm soát khi thu thập

Quá trình ingestion cần kiểm tra:

- Kết nối và quyền truy cập nguồn.
- Kỳ dữ liệu và thời điểm trích xuất.
- Số lượng bản ghi nhận được.
- Schema và kiểu dữ liệu.
- Bản ghi trùng hoặc thiếu khóa.
- Lỗi phân trang, giới hạn API hoặc timeout.
- Trạng thái hoàn thành của lần đồng bộ.

Một lần thu thập lỗi một phần không nên được đánh dấu thành công toàn bộ. Cần ghi rõ nguồn nào thành công, nguồn nào thiếu và tác động đến metric.

### 3.4. Kiểm soát trong biến đổi

Các phép biến đổi như ánh xạ trạng thái, chuẩn hóa tên, loại trùng và kết hợp nhiều bảng có thể làm thay đổi ý nghĩa dữ liệu. Cần quản lý:

- Quy tắc ánh xạ.
- Khóa kết nối (join key).
- Điều kiện lọc.
- Quy tắc loại trừ.
- Xử lý giá trị trống.
- Xử lý bản ghi đến muộn.
- Múi giờ và ranh giới kỳ.
- Phiên bản mã hoặc truy vấn.

### 3.5. Kiểm soát trước báo cáo

Trước khi công bố metric, cần:

- Kiểm tra chất lượng dữ liệu và ngưỡng chấp nhận.
- Đối chiếu với nguồn hoặc báo cáo độc lập.
- Kiểm tra biến động bất thường.
- Xác nhận phạm vi và thời điểm chốt.
- Xác nhận công thức và phiên bản.
- Ghi chú giới hạn và trạng thái dữ liệu.
- Rà soát, phê duyệt theo thẩm quyền.

### 3.6. Kiểm soát sau báo cáo

Nếu phát hiện lỗi sau khi phát hành, cần xác định báo cáo, chỉ số, kỳ và quyết định bị ảnh hưởng; đánh giá mức độ nghiêm trọng; phát hành bản điều chỉnh có phiên bản; thông báo người nhận phù hợp; lưu báo cáo cũ và bằng chứng thay đổi; đồng thời xử lý nguyên nhân gốc.

## 4. Xác định nguồn và chủ sở hữu dữ liệu

Metric GRC thường kết hợp nhiều nguồn. Nếu không xác định nguồn có thẩm quyền và người chịu trách nhiệm, các nhóm có thể tranh luận về con số mà không biết ai có quyền xác nhận.

### 4.1. Nguồn dữ liệu thường gặp

| Miền dữ liệu | Nguồn ví dụ | Metric có thể sử dụng |
|---|---|---|
| Tài sản | CMDB, asset inventory, cloud inventory | Tỷ lệ tài sản có owner, độ bao phủ quét |
| Danh tính | IAM/IGA, thư mục người dùng, HRIS | Tỷ lệ quyền được rà soát, tài khoản tồn dư |
| Lỗ hổng | Vulnerability scanner, patch management | Lỗ hổng quá hạn, thời gian khắc phục |
| Kiểm soát | Control repository, test records | Tỷ lệ kiểm soát được kiểm tra và đạt |
| Sự cố | Incident management, SIEM, SOC | Số sự cố, thời gian phát hiện và xử lý |
| Hành động | GRC workflow, ticketing | Hành động quá hạn, tuổi tồn đọng |
| Nhà cung cấp | Vendor management, procurement | Đánh giá quá hạn, phát hiện chưa khắc phục |
| Tuân thủ | Compliance repository, evidence store | Yêu cầu thiếu bằng chứng, nghĩa vụ đến hạn |
| Phục hồi | Backup, DR test, BCP records | Tỷ lệ thử khôi phục, mức đạt RTO/RPO |

### 4.2. Hệ thống ghi nhận chính thức (System of Record)

Với mỗi thực thể, tổ chức cần xác định nguồn chính thức. Ví dụ, HRIS có thể là nguồn chính về trạng thái nhân sự; IAM là nguồn chính về quyền hiệu lực; incident management là nguồn chính về trạng thái xử lý sự cố.

Nếu hai hệ thống mâu thuẫn, cần quy tắc giải quyết:

- Nguồn nào có thẩm quyền cho trường dữ liệu đó?
- Thời điểm hiệu lực nào được ưu tiên?
- Có cần xác nhận thủ công không?
- Mâu thuẫn được lưu và theo dõi ở đâu?

Không nên chọn nguồn chỉ vì dễ truy cập hoặc trả dữ liệu nhanh hơn.

### 4.3. Data owner và metric owner

Hai vai trò này có trách nhiệm khác nhau:

- **Data owner/source owner:** chịu trách nhiệm về ý nghĩa, quy tắc và chất lượng dữ liệu trong miền mình quản lý.
- **Metric owner:** chịu trách nhiệm về mục đích, định nghĩa, công thức, diễn giải và vòng đời metric.
- **Data steward:** hỗ trợ duy trì metadata, chuẩn dữ liệu và xử lý chất lượng.
- **Data engineer/analyst:** triển khai thu thập, biến đổi, tính toán và kiểm tra kỹ thuật.
- **Risk owner:** chịu trách nhiệm về rủi ro được metric theo dõi và hành động khi có tín hiệu.

Một metric có thể lấy dữ liệu từ nhiều data owner nhưng chỉ có một metric owner chịu trách nhiệm tổng thể về cách sử dụng chỉ số.

### 4.4. Data contract

Data contract là thỏa thuận về cấu trúc, ý nghĩa, chất lượng, tần suất và trách nhiệm của dữ liệu trao đổi giữa nguồn và bên sử dụng. Một data contract có thể quy định:

- Tên tập dữ liệu và phiên bản schema.
- Trường bắt buộc và kiểu dữ liệu.
- Ý nghĩa nghiệp vụ của từng trường.
- Khóa định danh và quy tắc duy nhất.
- Tần suất cập nhật và thời gian cung cấp.
- Mức độ đầy đủ tối thiểu.
- Cách thông báo thay đổi.
- Cách xử lý dữ liệu lỗi hoặc đến muộn.
- Người liên hệ và SLA dữ liệu.

Data contract đặc biệt hữu ích khi metric phụ thuộc API, nhà cung cấp hoặc hệ thống do nhóm khác vận hành.

## 5. Định nghĩa metric và tiêu chí chất lượng

Không thể kiểm tra chất lượng nếu chưa biết metric cần đo điều gì và dữ liệu nào được xem là hợp lệ.

### 5.1. Metric definition

Một định nghĩa metric cần có:

- Mã và tên metric.
- Loại: KPI, KRI, KCI hoặc loại khác.
- Mục đích và quyết định được hỗ trợ.
- Rủi ro hoặc kiểm soát liên quan.
- Đơn vị và công thức.
- Tử số, mẫu số và phạm vi.
- Quy tắc bao gồm và loại trừ.
- Nguồn dữ liệu và ngày chốt.
- Tần suất và độ trễ chấp nhận.
- Chủ sở hữu dữ liệu và metric.
- Ngưỡng và hành động.
- Giới hạn, giả định và phiên bản.

### 5.2. Quality rule

Với mỗi metric, cần định nghĩa quy tắc chất lượng có thể kiểm tra. Ví dụ cho metric “Tỷ lệ tài khoản đặc quyền được rà soát đúng hạn”:

| Chiều | Quy tắc minh họa |
|---|---|
| Completeness | 100% tài khoản thuộc phạm vi có identity ID, loại tài khoản và trạng thái |
| Accuracy | Trạng thái tài khoản đối chiếu với IAM tại ngày chốt |
| Validity | Ngày rà soát không trước ngày tạo tài khoản |
| Consistency | Trạng thái người dùng từ HRIS được ánh xạ theo quy tắc đã phê duyệt |
| Uniqueness | Một identity ID chỉ được tính một lần trong phạm vi |
| Freshness | Snapshot quyền không quá 24 giờ tại thời điểm chốt |
| Traceability | Mỗi kết quả có thể truy về bản ghi IAM và hồ sơ review |

Các tiêu chí trên chỉ là ví dụ. Tổ chức cần đặt mức chấp nhận theo mức độ rủi ro, khả năng nguồn và tần suất sử dụng.

### 5.3. Tách tiêu chí bắt buộc và tiêu chí cảnh báo

Không phải mọi lỗi dữ liệu đều có mức độ như nhau:

- **Hard validation:** vi phạm khiến dữ liệu không thể sử dụng an toàn, ví dụ thiếu khóa định danh hoặc sai kiểu.
- **Soft validation:** dữ liệu có thể dùng có điều kiện nhưng cần cảnh báo, ví dụ trường mô tả tùy chọn còn trống.
- **Business exception:** dữ liệu hợp lệ về kỹ thuật nhưng có ngoại lệ nghiệp vụ được phê duyệt.

Quy tắc cần nêu rõ khi nào bản ghi bị từ chối, đưa vào vùng cách ly (quarantine), đánh dấu cần xác minh hoặc được chấp nhận có điều kiện.

## 6. Kiểm tra dữ liệu đầu vào

Kiểm tra đầu vào giúp phát hiện vấn đề trước khi dữ liệu được kết hợp và tính toán.

### 6.1. Kiểm tra schema

Schema validation kiểm tra:

- Tên trường và kiểu dữ liệu.
- Trường bắt buộc.
- Độ dài và định dạng.
- Giá trị enum được phép.
- Cấu trúc lồng nhau.
- Phiên bản schema.

Ví dụ, một bản ghi hành động có thể yêu cầu:

```json
{
  "action_id": "ACT-2026-0042",
  "owner_id": "EMP-0187",
  "status": "IN_PROGRESS",
  "due_date": "2026-12-20",
  "source_system": "GRC_WORKFLOW"
}
```

Đây là dữ liệu minh họa. Kiểm tra schema xác nhận cấu trúc và kiểu, nhưng vẫn cần kiểm tra owner có tồn tại, ngày đến hạn có hợp lý và trạng thái có phù hợp với vòng đời hành động hay không.

### 6.2. Kiểm tra miền giá trị

Ví dụ:

- Mức độ: Low, Medium, High, Critical theo từ điển đã phê duyệt.
- Trạng thái: Open, In Progress, Blocked, Implemented, Verified, Closed.
- Tỷ lệ: từ 0 đến 100%.
- Ngày: theo định dạng và múi giờ thống nhất.
- Mã đơn vị: tồn tại trong danh mục tổ chức có hiệu lực.

### 6.3. Kiểm tra khóa và tham chiếu

Kiểm tra primary key không rỗng và duy nhất; foreign key phải trỏ đến bản ghi tồn tại. Ví dụ, một finding cần tham chiếu đến risk ID hoặc audit ID hợp lệ nếu mô hình dữ liệu yêu cầu.

### 6.4. Kiểm tra số lượng và phạm vi

So sánh:

- Số bản ghi nguồn với số bản ghi nhận được.
- Số tài sản theo từng môi trường.
- Số tài khoản theo loại danh tính.
- Số phát hiện theo trạng thái.
- Ngày dữ liệu mới nhất và cũ nhất.

Nếu nguồn hỗ trợ phân trang hoặc giới hạn API, cần xác minh đã đọc hết các trang. Một lần gọi API thành công chưa chứng minh đã thu thập đủ dữ liệu.

### 6.5. Vùng cách ly dữ liệu lỗi

Dữ liệu không vượt qua kiểm tra nghiêm trọng nên được đưa vào vùng cách ly để điều tra. Cần lưu:

- Bản ghi hoặc mã tham chiếu.
- Quy tắc bị vi phạm.
- Nguồn và thời điểm nhận.
- Lỗi chi tiết.
- Người xử lý.
- Quyết định sửa, loại bỏ hoặc chấp nhận ngoại lệ.

Không nên âm thầm loại bản ghi lỗi khỏi metric vì việc đó có thể làm giảm mẫu số và khiến kết quả tốt hơn giả tạo.

## 7. Kiểm tra dữ liệu trong biến đổi và tính toán

Dữ liệu thường được chuẩn hóa, kết hợp và tổng hợp trước khi tạo metric. Đây là giai đoạn có nguy cơ làm mất bản ghi hoặc thay đổi ý nghĩa.

### 7.1. Kiểm tra phép kết hợp (Join)

Khi kết hợp danh sách tài sản với kết quả quét lỗ hổng, cần kiểm tra:

- Khóa nối có duy nhất ở mỗi phía không?
- Có tài sản không tìm thấy kết quả quét không?
- Có kết quả quét không gắn được tài sản không?
- Phép nối có làm nhân đôi bản ghi không?
- Có dùng đúng mã tài sản và khoảng thời gian hiệu lực không?

Ví dụ, nếu một tài sản có nhiều kết quả quét trong kỳ, phép nối có thể tạo nhiều dòng cho cùng một tài sản. Nếu metric đếm số tài sản bị ảnh hưởng, cần xác định cách gom nhóm và không đếm mỗi kết quả quét thành một tài sản riêng.

### 7.2. Kiểm tra bộ lọc

Mỗi bộ lọc cần được ghi rõ:

- Trạng thái được bao gồm.
- Trạng thái bị loại.
- Môi trường và loại tài sản.
- Khoảng thời gian.
- Mức độ rủi ro.
- Quy tắc xử lý bản ghi đã đóng hoặc bị hủy.

Bộ lọc không được thay đổi tùy tiện giữa các kỳ. Nếu thay đổi, cần ghi phiên bản và đánh giá khả năng so sánh.

### 7.3. Kiểm tra tổng hợp

Kiểm tra các quan hệ số học và nghiệp vụ:

- Tổng nhóm có khớp tổng phạm vi không?
- Tỷ lệ có nằm trong miền hợp lệ không?
- Mẫu số có lớn hơn hoặc bằng tử số khi định nghĩa yêu cầu không?
- Tổng số hành động theo trạng thái có khớp số hành động đang mở và đã đóng không?
- Số lượng trước và sau loại trùng có giải thích được không?

### 7.4. Quy tắc kỳ báo cáo

Metric cần xác định:

- Kỳ theo ngày lịch hay kỳ vận hành.
- Múi giờ sử dụng.
- Thời điểm chốt dữ liệu.
- Cách xử lý sự kiện phát sinh sát ranh giới kỳ.
- Cách xử lý bản ghi đến muộn.
- Có dùng snapshot tại thời điểm chốt hay trạng thái hiện tại.

Ví dụ, hành động đến hạn vào ngày cuối tháng nhưng được cập nhật hoàn thành vào ngày đầu tháng sau. Nếu báo cáo đo trạng thái tại ngày chốt, cần giữ snapshot và không ghi đè lịch sử bằng trạng thái hiện tại.

### 7.5. Xử lý bản ghi đến muộn

Late-arriving data là dữ liệu đến sau thời điểm chốt kỳ nhưng phản ánh sự kiện đã xảy ra trong kỳ trước. Tổ chức cần quy định:

- Có mở lại kỳ cũ hay không.
- Có cập nhật phiên bản báo cáo hay ghi nhận điều chỉnh ở kỳ hiện tại.
- Ngưỡng thời gian chấp nhận dữ liệu muộn.
- Ai phê duyệt điều chỉnh.
- Cách lưu lịch sử trước và sau điều chỉnh.

Không nên âm thầm cập nhật số liệu kỳ cũ mà không có dấu vết.

## 8. Xử lý dữ liệu thiếu, bằng không và không áp dụng

Đây là một trong những nguyên nhân phổ biến làm metric sai. Các trạng thái này có ý nghĩa khác nhau và cần được lưu riêng.

### 8.1. Giá trị bằng không (Zero)

Zero nghĩa là dữ liệu đã được đo đầy đủ trong phạm vi và kết quả thực sự bằng không.

Ví dụ: hệ thống quét toàn bộ 200 máy chủ thuộc phạm vi, không phát hiện lỗ hổng Critical theo tiêu chí đã định nghĩa. Kết quả có thể là 0, với điều kiện độ bao phủ quét được xác nhận.

### 8.2. Dữ liệu thiếu (Missing)

Missing nghĩa là không có giá trị hoặc chưa thu thập được. Ví dụ, một đơn vị chưa gửi danh sách tài sản hoặc API nguồn lỗi. Không thể thay missing bằng 0 vì chưa biết kết quả thực tế.

### 8.3. Không hợp lệ (Invalid)

Invalid nghĩa là có dữ liệu nhưng vi phạm quy tắc. Ví dụ ngày đóng sự cố trước ngày mở hoặc mức độ nằm ngoài danh mục.

### 8.4. Không áp dụng (Not applicable)

Not applicable nghĩa là metric hoặc trường không áp dụng cho bản ghi theo tiêu chí đã được xác định và có căn cứ. Ví dụ một kiểm soát về quyền truy cập vật lý có thể không áp dụng cho một dịch vụ chỉ tồn tại dưới dạng SaaS, nếu phạm vi trách nhiệm và tiêu chí cho phép kết luận đó.

Không được dùng “không áp dụng” để loại bản ghi khó đo hoặc chưa có bằng chứng.

### 8.5. Chưa xác minh (Pending validation)

Đây là trạng thái tạm thời khi dữ liệu đang được kiểm tra. Cần có người xử lý và thời hạn xác minh. Không nên đưa trạng thái này vào nhóm đạt.

### 8.6. Bảng phân biệt

| Trạng thái | Ý nghĩa | Cách hiển thị |
|---|---|---|
| 0 | Đã đo, kết quả bằng không | Hiển thị 0 |
| Missing | Chưa có dữ liệu | Unknown/Missing |
| Invalid | Có dữ liệu nhưng không hợp lệ | Invalid/Quarantined |
| N/A | Không áp dụng có căn cứ | N/A kèm lý do |
| Pending | Đang xác minh | Pending validation |
| Stale | Dữ liệu quá cũ | Stale kèm thời điểm cuối |

Dashboard không nên hiển thị missing, invalid hoặc stale như màu xanh. Người đọc phải biết khi nào kết quả chưa đủ tin cậy để kết luận.

## 9. Đối chiếu dữ liệu (Reconciliation)

Reconciliation là hoạt động đối chiếu giữa các tập dữ liệu hoặc giữa kết quả metric và nguồn có thẩm quyền nhằm phát hiện thiếu, thừa, trùng hoặc sai lệch.

### 9.1. Đối chiếu số lượng

Ví dụ, số tài khoản đặc quyền trên dashboard cần được đối chiếu với IAM snapshot theo cùng thời điểm, cùng loại tài khoản và cùng phạm vi. Nếu hai con số khác nhau, cần phân tích:

- Bộ lọc khác nhau.
- Tài khoản dịch vụ bị bỏ sót.
- Bản ghi trùng.
- Thời điểm trích xuất khác nhau.
- Quyền kế thừa chưa được tính.
- Lỗi đồng bộ hoặc phân trang.

### 9.2. Đối chiếu giữa hệ thống

Ví dụ:

| Hệ thống A | Hệ thống B | Câu hỏi đối chiếu |
|---|---|---|
| HRIS | IAM | Người đã nghỉ việc có còn tài khoản hoạt động không? |
| CMDB | Vulnerability scanner | Tài sản trọng yếu nào chưa có kết quả quét? |
| GRC workflow | Audit finding register | Hành động và phát hiện có khớp trạng thái không? |
| Vendor register | Procurement | Nhà cung cấp có hợp đồng nhưng thiếu hồ sơ rủi ro không? |
| Backup platform | BCP/DR register | Dịch vụ trọng yếu nào chưa có bằng chứng thử restore? |

### 9.3. Đối chiếu theo tổng kiểm soát

Có thể lưu tổng số bản ghi, tổng giá trị hoặc hash của tập dữ liệu tại thời điểm trích xuất để kiểm tra việc truyền và xử lý. Tổng kiểm soát không tự chứng minh nội dung đúng, nhưng giúp phát hiện mất hoặc thay đổi dữ liệu giữa các bước.

### 9.4. Xử lý chênh lệch

Mỗi chênh lệch cần có:

- Mã đối chiếu.
- Nguồn và thời điểm của từng phía.
- Giá trị kỳ vọng và giá trị thực tế.
- Phân loại nguyên nhân.
- Tác động đến metric.
- Người xử lý và thời hạn.
- Kết quả điều chỉnh và bằng chứng.

Không nên ép hai hệ thống khớp bằng cách sửa dữ liệu một phía khi chưa hiểu nguồn nào có thẩm quyền.

## 10. Đo lường và chấm điểm chất lượng dữ liệu

Tổ chức có thể dùng các phép đo chất lượng để theo dõi tình trạng dữ liệu. Điểm tổng hợp có thể hỗ trợ so sánh nhưng cần giữ lại từng chiều để không che khuất lỗi nghiêm trọng.

### 10.1. Tỷ lệ vượt quy tắc

Ví dụ tỷ lệ bản ghi hợp lệ:

[
\text{Validity rate} =
\frac{\text{Số bản ghi vượt qua quy tắc hợp lệ}}
{\text{Tổng bản ghi được kiểm tra}}
\times 100\%
\]

Tỷ lệ completeness có thể tính theo trường bắt buộc; tỷ lệ uniqueness có thể tính theo số khóa duy nhất so với số bản ghi. Mỗi phép đo cần nêu rõ đơn vị đánh giá là bản ghi, trường hay tập dữ liệu.

### 10.2. Tỷ lệ lỗi theo chiều

Có thể báo cáo:

- Tỷ lệ thiếu trường bắt buộc.
- Tỷ lệ bản ghi trùng.
- Tỷ lệ giá trị không hợp lệ.
- Tỷ lệ dữ liệu stale.
- Tỷ lệ bản ghi không đối chiếu được.
- Tỷ lệ bản ghi không có nguồn truy vết.

Các tỷ lệ này không nên cộng trực tiếp vì một bản ghi có thể vi phạm nhiều chiều.

### 10.3. Điểm chất lượng tổng hợp

Nếu cần một điểm tổng hợp, có thể dùng trọng số:

[
\text{DQ score} =
\sum_{i=1}^{n}(w_i \times s_i)
\]

Trong đó (s_i) là điểm của một chiều chất lượng đã chuẩn hóa, (w_i) là trọng số và tổng trọng số bằng 1.

Ví dụ minh họa:

| Chiều | Điểm | Trọng số |
|---|---:|---:|
| Completeness | 95 | 0,25 |
| Accuracy | 90 | 0,25 |
| Validity | 98 | 0,15 |
| Consistency | 92 | 0,15 |
| Freshness | 80 | 0,10 |
| Traceability | 96 | 0,10 |

Điểm tổng hợp không thay thế tiêu chí bắt buộc. Nếu completeness của một nguồn trọng yếu bằng 0 do mất kết nối, điểm trung bình cao ở các chiều khác không được dùng để kết luận metric đáng tin.

### 10.4. Cách chọn trọng số

Trọng số cần phản ánh mục đích metric và được phê duyệt. Với KRI cần cảnh báo sớm, freshness có thể quan trọng hơn. Với báo cáo kiểm toán, traceability và integrity có thể được ưu tiên cao. Không nên chọn trọng số để làm điểm tổng hợp đẹp hơn.

### 10.5. Ngưỡng chất lượng

Có thể dùng trạng thái:

- **Đạt:** mọi tiêu chí trọng yếu đáp ứng ngưỡng.
- **Đạt có điều kiện:** có sai lệch nhỏ, đã ghi nhận và không làm thay đổi kết luận trọng yếu.
- **Cần xác minh:** thiếu một phần dữ liệu hoặc đang đối chiếu.
- **Không đạt:** vi phạm tiêu chí bắt buộc hoặc không đủ căn cứ sử dụng metric.

Ngưỡng cần được xác định theo rủi ro. Một tỷ lệ completeness 98% có thể chấp nhận cho một báo cáo tổng hợp, nhưng không đủ nếu 2% bị thiếu chính là các hệ thống quan trọng nhất.

## 11. Data lineage và khả năng tái tạo metric

Data lineage mô tả đường đi của dữ liệu từ nguồn đến kết quả. Nó giúp điều tra lỗi, giải thích số liệu và tái tạo báo cáo khi cần.

### 11.1. Các lớp lineage

1. **Source lineage:** dữ liệu đến từ hệ thống và bảng nào.
2. **Field lineage:** trường nào được dùng và ánh xạ ra sao.
3. **Transformation lineage:** bộ lọc, chuẩn hóa, kết hợp và tính toán nào đã áp dụng.
4. **Metric lineage:** công thức và phiên bản metric.
5. **Report lineage:** dashboard hoặc báo cáo nào sử dụng kết quả.
6. **Decision lineage:** quyết định hoặc hành động nào dựa trên báo cáo.

### 11.2. Ví dụ lineage cho KRI lỗ hổng quá hạn

    Vulnerability scanner
      -> Asset ID + Finding ID + Severity + First seen
      -> CMDB mapping (criticality, owner, environment)
      -> Remediation system (due date, status, exception)
      -> Filter: production + critical assets + overdue + not verified
      -> Deduplicate by Finding ID and affected asset
      -> KRI calculation
      -> Risk dashboard
      -> Remediation action / escalation

### 11.3. Snapshot và tái tạo

Để tái tạo một báo cáo đã phát hành, cần lưu:

- Snapshot dữ liệu đầu vào hoặc tham chiếu bất biến.
- Thời điểm chốt và múi giờ.
- Phiên bản schema và quy tắc biến đổi.
- Phiên bản công thức metric.
- Bộ lọc và tham số.
- Kết quả kiểm tra chất lượng.
- Phiên bản dashboard/report.
- Người rà soát và phê duyệt.

Nếu chỉ lưu kết quả cuối mà không lưu định nghĩa và dữ liệu nguồn, việc giải thích thay đổi lịch sử sẽ khó khăn.

### 11.4. Metadata

Metadata cần mô tả:

- Chủ sở hữu dữ liệu.
- Mục đích sử dụng.
- Phân loại và độ nhạy cảm.
- Nguồn và thời gian cập nhật.
- Quy tắc chất lượng.
- Thời hạn lưu giữ.
- Quyền truy cập.
- Liên kết với metric và báo cáo.

## 12. Xử lý sự cố chất lượng dữ liệu

Lỗi dữ liệu có thể làm sai báo cáo, kích hoạt cảnh báo giả hoặc che giấu rủi ro. Cần có quy trình xử lý như một loại issue có chủ sở hữu và mức độ.

### 12.1. Khi nào cần mở data quality issue?

- Nguồn dữ liệu không cập nhật đúng lịch.
- Tỷ lệ bản ghi thiếu hoặc không hợp lệ vượt ngưỡng.
- Số liệu không khớp giữa nguồn và dashboard.
- Công thức hoặc schema thay đổi không được phê duyệt.
- Bản ghi trùng ảnh hưởng kết quả.
- Không xác định được owner hoặc nguồn chính thức.
- Dữ liệu bị sửa hoặc mất dấu vết.
- Phạm vi dữ liệu thiếu tài sản hoặc đơn vị trọng yếu.

### 12.2. Phân loại mức độ

| Mức | Mô tả | Xử lý tham khảo |
|---|---|---|
| Critical | Có thể làm sai quyết định trọng yếu hoặc che giấu rủi ro nghiêm trọng | Tạm ngừng công bố metric bị ảnh hưởng, chuyển cấp ngay |
| High | Sai lệch lớn, phạm vi đáng kể hoặc kéo dài | Sửa trước kỳ báo cáo tiếp theo hoặc theo thời hạn khẩn |
| Medium | Sai lệch có giới hạn, có thể đánh giá tác động | Giao owner và thời hạn xử lý |
| Low | Vấn đề nhỏ, ít ảnh hưởng đến kết luận | Theo dõi và xử lý theo kế hoạch |

Mức độ thực tế cần căn cứ vào loại metric, rủi ro và quyết định bị ảnh hưởng, không chỉ số lượng bản ghi lỗi.

### 12.3. Quy trình xử lý

1. Phát hiện và ghi nhận vấn đề.
2. Xác định metric, kỳ và báo cáo bị ảnh hưởng.
3. Đánh giá mức độ và rủi ro từ việc sử dụng dữ liệu sai.
4. Tạm dừng, gắn cảnh báo hoặc phát hành có điều kiện nếu cần.
5. Xác định nguyên nhân tại nguồn, ingestion, biến đổi hoặc công thức.
6. Sửa dữ liệu hoặc quy tắc theo thẩm quyền.
7. Chạy lại và kiểm tra kết quả.
8. Rà soát báo cáo và quyết định đã phát hành.
9. Thông báo người nhận bị ảnh hưởng.
10. Xác minh biện pháp phòng ngừa và đóng issue.

### 12.4. Khi metric đã được dùng để ra quyết định

Nếu phát hiện lỗi sau khi lãnh đạo đã sử dụng metric, cần xác định:

- Quyết định nào đã dựa trên số liệu.
- Mức chênh lệch và khả năng thay đổi kết luận.
- Có cần thông báo hoặc xem xét lại quyết định không.
- Ai có thẩm quyền phê duyệt báo cáo điều chỉnh.
- Bằng chứng nào cần lưu để giải thích sự thay đổi.

Không nên chỉ sửa dashboard hiện tại mà bỏ qua báo cáo cũ hoặc quyết định đã được đưa ra.

### 12.5. Phân tích nguyên nhân gốc

Nguyên nhân có thể thuộc:

- Quy trình nhập liệu.
- Thiết kế nguồn hoặc schema.
- Quyền truy cập và trách nhiệm.
- Lỗi tích hợp hoặc API.
- Logic biến đổi và phép join.
- Định nghĩa metric không rõ.
- Thay đổi hệ thống không được thông báo.
- Thiếu kiểm tra hoặc giám sát.
- Năng lực và nguồn lực.

Hành động cần xử lý nguyên nhân, không chỉ sửa bản ghi hiện tại.

## 13. Quản lý thay đổi metric và dữ liệu

Metric và nguồn dữ liệu thay đổi theo hệ thống, quy trình và mục tiêu quản trị. Thay đổi không được kiểm soát có thể phá vỡ khả năng so sánh và làm báo cáo lịch sử mất ý nghĩa.

### 13.1. Các thay đổi cần quản lý

- Thêm hoặc bỏ nguồn dữ liệu.
- Thay đổi schema hoặc API.
- Thay đổi trường, bộ lọc hoặc quy tắc loại trừ.
- Thay đổi công thức, tử số hoặc mẫu số.
- Thay đổi kỳ và múi giờ.
- Thay đổi ngưỡng hoặc trọng số.
- Thay đổi chủ sở hữu hoặc hệ thống ghi nhận chính.
- Thay đổi phân loại và phạm vi tài sản.

### 13.2. Quy trình quản lý thay đổi

1. Ghi nhận yêu cầu và lý do.
2. Xác định metric, báo cáo và quyết định bị ảnh hưởng.
3. Đánh giá tác động đến lịch sử và khả năng so sánh.
4. Cập nhật định nghĩa, data contract và quality rules.
5. Kiểm thử trên dữ liệu mẫu hoặc chạy song song.
6. Review và phê duyệt.
7. Triển khai theo phiên bản.
8. Theo dõi kết quả sau triển khai.
9. Cập nhật tài liệu và thông báo người dùng.

### 13.3. Chạy song song (parallel run)

Khi thay đổi nguồn hoặc công thức lớn, có thể tính metric theo cả phương pháp cũ và mới trong một số kỳ. So sánh kết quả để hiểu chênh lệch, xác định ảnh hưởng và chọn ngày chuyển đổi.

### 13.4. Quản lý lịch sử

Không nên ghi đè định nghĩa cũ. Cần giữ:

- Phiên bản.
- Ngày hiệu lực.
- Người đề xuất và phê duyệt.
- Lý do thay đổi.
- Kết quả kiểm thử.
- Ảnh hưởng đến chuỗi lịch sử.

Nếu cần tính lại lịch sử theo định nghĩa mới, phải ghi rõ đây là chuỗi số liệu được tái tính và không trộn với kết quả đã phát hành theo phương pháp cũ mà không chú thích.

## 14. Bảo mật và quyền riêng tư của dữ liệu metric

Dữ liệu GRC có thể tiết lộ điểm yếu, tài sản trọng yếu, tài khoản đặc quyền, sự cố, khách hàng hoặc nhân viên. Bản thân kho dữ liệu metric cũng cần được bảo vệ.

### 14.1. Phân loại dữ liệu

Xác định:

- Dữ liệu công khai, nội bộ, mật hoặc nhạy cảm.
- Dữ liệu cá nhân và thông tin định danh.
- Chi tiết lỗ hổng và cấu hình bảo mật.
- Hồ sơ điều tra và bằng chứng kiểm toán.
- Thông tin nhà cung cấp và hợp đồng.

Chỉ thu thập trường cần thiết cho mục đích metric. Tránh sao chép dữ liệu cá nhân hoặc chi tiết nhạy cảm nếu chỉ cần số liệu tổng hợp.

### 14.2. Kiểm soát truy cập

- Phân quyền theo vai trò và nhu cầu công việc.
- Tách quyền đọc, sửa, phê duyệt và quản trị.
- Giới hạn quyền truy cập dữ liệu nguồn.
- Kiểm soát xuất file và chia sẻ.
- Ghi log truy cập và thay đổi.
- Rà soát quyền định kỳ.
- Bảo vệ tài khoản dịch vụ và kết nối dữ liệu.

### 14.3. Che dữ liệu và tổng hợp

Khi báo cáo cho lãnh đạo, có thể dùng dữ liệu tổng hợp thay vì hiển thị tên cá nhân, địa chỉ hệ thống hoặc chi tiết điều tra. Với dashboard theo đơn vị, cần tránh việc bộ lọc nhỏ làm lộ danh tính từ các nhóm có ít người.

### 14.4. Lưu giữ và xóa

Thời hạn lưu dữ liệu nguồn, snapshot, log và báo cáo cần theo chính sách và nghĩa vụ áp dụng. Khi hết hạn, dữ liệu phải được xóa hoặc ẩn danh theo quy trình. Cần cân bằng giữa yêu cầu truy vết lịch sử và nguyên tắc giảm thiểu dữ liệu.

## 15. Chất lượng dữ liệu cho KPI, KRI và KCI

Mỗi loại metric có những rủi ro chất lượng đặc thù. Tiêu chí cần phản ánh cách chỉ số được sử dụng.

### 15.1. KRI

KRI theo dõi mức phơi nhiễm hoặc điều kiện rủi ro. Chất lượng đặc biệt quan trọng ở:

- Độ bao phủ tài sản và dữ liệu.
- Tính mới của tín hiệu.
- Độ chính xác của mức độ và phân loại.
- Mẫu số phản ánh đúng phạm vi.
- Khả năng truy vết đến bản ghi rủi ro.

Ví dụ, KRI “số lỗ hổng nghiêm trọng quá hạn” sẽ bị đánh giá thấp nếu tài sản chưa được quét bị loại khỏi phạm vi mà không hiển thị khoảng trống.

### 15.2. KPI

KPI đo kết quả hoặc hiệu suất hoạt động. Cần chú ý:

- Định nghĩa điểm bắt đầu và kết thúc thời gian.
- Quy tắc tính SLA và trường hợp tạm dừng.
- Phân biệt hoàn thành với đóng hồ sơ.
- Không thay đổi mẫu số để cải thiện tỷ lệ.
- Phân nhóm theo độ phức tạp và mức ưu tiên.

Ví dụ, tỷ lệ xử lý yêu cầu đúng SLA có thể bị tăng giả tạo nếu các ticket bị hủy hoặc chuyển nhóm được loại khỏi mẫu số mà không có quy tắc.

### 15.3. KCI

KCI theo dõi việc thiết kế hoặc vận hành kiểm soát. Cần xác định:

- Kiểm soát thuộc phạm vi nào.
- Kỳ thực hiện và tần suất.
- Bằng chứng tối thiểu.
- Tiêu chí đạt/không đạt.
- Cách xử lý kiểm soát chưa được đánh giá.
- Người thực hiện và người xác minh.

Không được coi kiểm soát chưa có bằng chứng là đạt. Cũng không nên tự động coi là thất bại nếu chưa có đánh giá; cần thể hiện trạng thái chưa xác định.

### 15.4. Bảng kiểm tra theo loại metric

| Metric | Rủi ro chất lượng thường gặp | Kiểm tra trọng yếu |
|---|---|---|
| KRI lỗ hổng quá hạn | Thiếu tài sản, trùng finding, ngày đến hạn sai | Đối chiếu CMDB, khóa finding, due date và phạm vi quét |
| KPI xử lý ticket | Ticket bị đóng/hủy không nhất quán | Kiểm tra trạng thái, timestamp và quy tắc SLA |
| KCI kiểm soát hiệu quả | Thiếu bằng chứng bị tính là đạt | Kiểm tra mẫu, tiêu chí và người xác minh |
| KRI quyền tồn dư | Bỏ sót tài khoản dịch vụ hoặc quyền kế thừa | Đối chiếu IAM, HRIS và effective permissions |
| KRI nhà cung cấp quá hạn | Danh mục vendor thiếu hoặc ngày đánh giá sai | Đối chiếu hợp đồng, tiering và lịch đánh giá |

## 16. Ví dụ thực hành: chất lượng dữ liệu của KRI lỗ hổng

### 16.1. Bối cảnh

An Phúc Retail theo dõi KRI “Số lỗ hổng nghiêm trọng quá hạn trên tài sản production trọng yếu”. Metric được tính hằng tuần từ công cụ quét lỗ hổng, CMDB và hệ thống remediation.

Định nghĩa:

- Phạm vi: tài sản production được đánh dấu Critical hoặc High theo danh mục trọng yếu.
- Tử số: số finding nghiêm trọng đã quá hạn, chưa được xác minh khắc phục.
- Đơn vị: số finding duy nhất theo finding ID và asset ID.
- Nguồn: scanner, CMDB và remediation workflow.
- Tần suất: hằng tuần.
- Owner: Vulnerability Management Lead.

### 16.2. Kết quả ban đầu

Dashboard báo cáo 12 lỗ hổng quá hạn. Khi đối chiếu:

- CMDB có 500 tài sản production trọng yếu.
- Scanner chỉ có kết quả mới cho 430 tài sản.
- 20 tài sản không có owner.
- 8 finding bị trùng do cùng một lỗ hổng được ghi nhận qua hai lần quét.
- 5 finding có trạng thái “Resolved” nhưng chưa có bằng chứng xác minh.
- Dữ liệu scanner được cập nhật trước ngày chốt hai ngày.

### 16.3. Đánh giá chất lượng

| Vấn đề | Chiều chất lượng | Ảnh hưởng |
|---|---|---|
| Chỉ 430/500 tài sản có kết quả quét mới | Completeness/Freshness | KRI có thể thấp hơn mức phơi nhiễm thực |
| 20 tài sản thiếu owner | Completeness/Accuracy | Không xác định được trách nhiệm xử lý |
| 8 finding trùng | Uniqueness | KRI có thể bị đếm cao |
| 5 finding chưa xác minh nhưng đã Resolved | Accuracy/Validity | KRI có thể bị đếm thấp |
| Snapshot cũ hai ngày | Timeliness | Không phản ánh thay đổi gần ngày chốt |

Không thể kết luận giá trị 12 là đúng hoặc sai chỉ bằng một phép điều chỉnh đơn giản. Các vấn đề có thể làm metric tăng hoặc giảm theo những hướng khác nhau. Cần tái xử lý dữ liệu, xác minh phạm vi và tính lại theo định nghĩa được phê duyệt.

### 16.4. Hành động khắc phục

1. Đối chiếu 70 tài sản chưa có kết quả quét và xác định nguyên nhân.
2. Gán owner cho tài sản còn thiếu theo quy trình quản lý tài sản.
3. Chuẩn hóa khóa finding và quy tắc loại trùng.
4. Yêu cầu bằng chứng trước khi chuyển trạng thái Resolved thành Verified.
5. Xác định freshness requirement cho kỳ báo cáo.
6. Hiển thị độ bao phủ quét cùng KRI.
7. Tạm đánh dấu metric là cần xác minh nếu phạm vi chưa đạt ngưỡng.

### 16.5. Cách báo cáo sau kiểm tra

Báo cáo nên nêu:

- Giá trị metric theo dữ liệu hiện có và trạng thái chưa xác minh.
- Độ bao phủ tài sản có kết quả quét mới.
- Số finding trùng và số finding cần xác minh trạng thái.
- Phạm vi chưa có dữ liệu.
- Ảnh hưởng tiềm tàng đến kết luận.
- Người chịu trách nhiệm và hạn xử lý.

Khi dữ liệu đã được xử lý và kiểm tra, phát hành kết quả cập nhật kèm phiên bản và giải thích chênh lệch so với báo cáo ban đầu.

## 17. Ví dụ thực hành: chất lượng dữ liệu của KCI kiểm soát

### 17.1. Bối cảnh

Tổ chức theo dõi KCI “Tỷ lệ kiểm soát trọng yếu được thực hiện và có bằng chứng đạt yêu cầu trong kỳ”. Một dashboard ban đầu hiển thị 96%.

Định nghĩa cần xác minh:

- Tử số: số kiểm soát trọng yếu có bằng chứng được đánh giá đạt.
- Mẫu số: tổng số kiểm soát trọng yếu đến hạn trong kỳ.
- Nguồn: control repository và evidence store.

### 17.2. Phát hiện chất lượng

- 10 kiểm soát chưa đến hạn bị đưa vào mẫu số của một báo cáo, nhưng bị loại khỏi mẫu số của báo cáo khác.
- 6 kiểm soát không có bằng chứng được đánh dấu “Not Applicable”.
- 4 kiểm soát có bằng chứng từ kỳ trước nhưng được tính là đã thực hiện trong kỳ hiện tại.
- Một số kiểm soát có bằng chứng nhưng thiếu người xác minh.

### 17.3. Phân tích

Vấn đề không chỉ nằm ở dữ liệu. Định nghĩa metric và quy tắc trạng thái cũng chưa rõ. Cần thống nhất:

- Thế nào là kiểm soát đến hạn.
- Bằng chứng nào được chấp nhận.
- Khi nào được dùng Not Applicable.
- Bằng chứng cũ có được tái sử dụng không.
- Ai có thẩm quyền đánh giá và xác minh.

### 17.4. Kết quả cần báo cáo

Không nên tiếp tục hiển thị 96% như kết quả chắc chắn. Có thể hiển thị “đang xác minh” và công bố phạm vi bị ảnh hưởng cho đến khi tính lại. Sau đó, tổ chức cần lưu định nghĩa mới, kết quả tái tính và lý do thay đổi để duy trì khả năng so sánh.

## 18. Dashboard chất lượng dữ liệu

Ngoài dashboard rủi ro, tổ chức có thể xây dashboard riêng để theo dõi chất lượng các nguồn và metric trọng yếu.

### 18.1. Chỉ số nên theo dõi

| Chỉ số chất lượng | Ý nghĩa |
|---|---|
| Tỷ lệ bản ghi đủ trường bắt buộc | Completeness |
| Tỷ lệ bản ghi vượt quy tắc hợp lệ | Validity |
| Tỷ lệ bản ghi trùng | Uniqueness |
| Tỷ lệ dữ liệu cập nhật đúng SLA | Timeliness |
| Tuổi dữ liệu nguồn lớn nhất/trung vị | Freshness |
| Số chênh lệch reconciliation chưa xử lý | Consistency |
| Tỷ lệ metric có lineage đầy đủ | Traceability |
| Số lỗi chất lượng theo mức độ | Tình trạng issue |
| Thời gian xử lý issue chất lượng | Năng lực khắc phục |
| Tỷ lệ issue tái diễn | Hiệu quả cải tiến |

### 18.2. Bố cục

Một dashboard có thể gồm:

1. Trạng thái cập nhật và phạm vi nguồn.
2. Metric trọng yếu có chất lượng đạt, có điều kiện hoặc không đạt.
3. Xu hướng lỗi theo chiều chất lượng.
4. Nguồn dữ liệu stale hoặc không cập nhật.
5. Chênh lệch reconciliation.
6. Issue chất lượng đang mở theo mức độ.
7. Owner và thời hạn xử lý.
8. Metric hoặc báo cáo đang bị ảnh hưởng.

### 18.3. Trạng thái chất lượng metric

| Trạng thái | Điều kiện tham khảo | Cách sử dụng |
|---|---|---|
| Trusted | Đáp ứng tiêu chí trọng yếu, nguồn và lineage được xác nhận | Có thể dùng theo mục đích đã phê duyệt |
| Conditional | Có sai lệch giới hạn, đã đánh giá ảnh hưởng và được chấp nhận có điều kiện | Hiển thị kèm chú thích |
| Pending | Đang xác minh hoặc chờ dữ liệu | Không kết luận như trạng thái đạt |
| Unreliable | Vi phạm tiêu chí trọng yếu hoặc phạm vi không đủ | Không dùng làm căn cứ duy nhất cho quyết định |
| Stale | Dữ liệu quá tuổi quy định | Hiển thị ngày dữ liệu cuối và giới hạn |

Tên trạng thái có thể điều chỉnh, nhưng cần có định nghĩa và quy tắc sử dụng rõ ràng.

## 19. Tự động hóa kiểm tra chất lượng

Tự động hóa giúp kiểm tra thường xuyên, giảm thao tác thủ công và phát hiện lỗi sớm. Tuy nhiên, quy tắc tự động phải được quản lý và kiểm thử như một phần của hệ thống kiểm soát.

### 19.1. Các kiểm tra có thể tự động hóa

- Schema và kiểu dữ liệu.
- Trường bắt buộc và miền giá trị.
- Khóa duy nhất và tham chiếu.
- Số lượng bản ghi và độ bao phủ.
- Freshness và thời gian cập nhật.
- Kiểm tra logic ngày tháng và trạng thái.
- Phát hiện bản ghi trùng.
- Reconciliation giữa các nguồn.
- Kiểm tra biến động bất thường.
- Kiểm tra ngưỡng chất lượng.
- Tạo issue và cảnh báo.

### 19.2. Ví dụ quy tắc kiểm tra

```text
DATASET: critical_asset_vulnerability
REQUIRED_FIELDS:
  - asset_id
  - finding_id
  - severity
  - first_seen
  - due_date
  - status
VALID_SEVERITY:
  - HIGH
  - CRITICAL
UNIQUE_KEY:
  - asset_id
  - finding_id
FRESHNESS_MAX_AGE_HOURS: 24
RECONCILIATION:
  asset_scope: CMDB.critical_production_assets
  scan_scope: vulnerability_scanner.latest_completed_scan
ON_FAILURE:
  - mark_metric_quality: PENDING
  - create_data_quality_issue
  - notify_metric_owner
```

Đây là mô tả logic minh họa, không phải cú pháp của một công cụ cụ thể. Quy tắc thực tế cần xác định rõ cách xử lý tài sản không hỗ trợ quét, trường hợp ngoại lệ và nguồn dữ liệu có thẩm quyền.

### 19.3. Giám sát pipeline

Pipeline cần theo dõi:

- Lần chạy thành công/thất bại.
- Thời gian chạy và độ trễ.
- Số bản ghi đầu vào/đầu ra.
- Số bản ghi bị cách ly.
- Số lỗi theo quy tắc.
- Thời điểm dữ liệu mới nhất.
- Phiên bản schema và mã xử lý.

Nếu pipeline thất bại, cần giữ trạng thái lỗi và thông báo. Không nên tiếp tục hiển thị số liệu cũ mà không đánh dấu stale.

### 19.4. Tự động sửa và giới hạn

Một số lỗi có thể tự sửa an toàn, như chuẩn hóa định dạng ngày hoặc loại bỏ khoảng trắng thừa. Những thay đổi có thể làm mất ý nghĩa nghiệp vụ, như gộp bản ghi trùng hoặc tự điền owner, cần quy tắc rõ và có thể yêu cầu người xác nhận.

Tự động sửa cần lưu giá trị gốc, giá trị sau sửa, quy tắc, thời điểm và người/tiến trình thực hiện. Không nên âm thầm thay đổi dữ liệu gốc.

### 19.5. Human-in-the-loop

Các trường hợp mơ hồ hoặc ảnh hưởng lớn cần người có thẩm quyền xác minh. Ví dụ, hệ thống có thể phát hiện hai nhà cung cấp có tên gần giống nhưng không tự gộp pháp nhân; Data Steward hoặc Vendor Owner cần xác nhận.

## 20. Vai trò và trách nhiệm quản trị chất lượng

Chất lượng dữ liệu không chỉ là trách nhiệm của đội kỹ thuật. Người tạo, sở hữu, biến đổi và sử dụng dữ liệu đều có trách nhiệm tương ứng.

### 20.1. Vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Data owner | Xác định ý nghĩa, quy tắc và chất lượng dữ liệu nguồn |
| Data steward | Duy trì metadata, từ điển và xử lý vấn đề chất lượng |
| Metric owner | Chịu trách nhiệm định nghĩa, công thức và mục đích metric |
| Risk owner | Đánh giá tín hiệu và hành động đối với rủi ro |
| Data engineer | Xây pipeline, kiểm tra kỹ thuật và lineage |
| Analyst/Report preparer | Tính toán, phân tích và trình bày |
| GRC operations | Điều phối issue, đối chiếu và bằng chứng |
| Reviewer/Approver | Rà soát kết quả và phê duyệt theo thẩm quyền |
| Internal Audit | Đánh giá độc lập thiết kế và hiệu lực kiểm soát dữ liệu |

### 20.2. RACI minh họa

| Hoạt động | Data owner | Data steward | Metric owner | Data engineer | Risk owner |
|---|---|---|---|---|---|
| Định nghĩa dữ liệu nguồn | A | R | C | C | I |
| Xác định metric | C | C | A/R | C | C |
| Xây quy tắc chất lượng | A | R | A/C | R | C |
| Thu thập và biến đổi | C | C | C | A/R | I |
| Xác nhận kết quả metric | C | R | A | C | C |
| Đánh giá tác động rủi ro | I | C | C | I | A/R |
| Xử lý lỗi dữ liệu nguồn | A | R | C | C | I |
| Phê duyệt báo cáo | I | C | R | I | A/C |

R = Responsible (thực hiện), A = Accountable (chịu trách nhiệm cuối cùng), C = Consulted (được tham vấn), I = Informed (được thông báo). Một tổ chức có thể gộp vai trò nhưng cần tránh xung đột, đặc biệt khi cùng một người tạo dữ liệu, sửa dữ liệu và tự xác nhận kết quả trọng yếu.

## 21. Bằng chứng và kiểm toán chất lượng dữ liệu

Tổ chức cần chứng minh metric được tính từ dữ liệu có kiểm soát, các lỗi được xử lý và báo cáo được phát hành theo quy trình.

### 21.1. Bằng chứng cần lưu

- Từ điển metric và phiên bản.
- Data contract và schema.
- Danh mục nguồn và chủ sở hữu.
- Quy tắc chất lượng và kết quả kiểm tra.
- Log ingestion và pipeline.
- Kết quả reconciliation.
- Danh sách bản ghi lỗi và quyết định xử lý.
- Snapshot dữ liệu và tham số tính.
- Báo cáo chất lượng trước phát hành.
- Phê duyệt và lịch sử điều chỉnh.
- Data lineage và liên kết đến báo cáo.
- Hồ sơ hành động khắc phục.

### 21.2. Yêu cầu bằng chứng

Bằng chứng cần có nguồn, thời điểm, phạm vi, phiên bản và người chịu trách nhiệm. Nên lưu theo cách hạn chế sửa đổi trái phép và cho phép truy cập theo vai trò. Khi dùng ảnh chụp màn hình, cần bổ sung ngữ cảnh về bộ lọc, ngày chụp và nguồn; ảnh đơn lẻ thường không đủ để tái tạo phép tính.

### 21.3. Kiểm tra độc lập

Với metric trọng yếu, có thể chọn mẫu để:

- Tái tính kết quả từ dữ liệu nguồn.
- Đối chiếu bản ghi với hệ thống ghi nhận chính.
- Kiểm tra công thức và bộ lọc.
- Xác minh quyền thay đổi dữ liệu.
- Kiểm tra issue chất lượng đã được đóng đúng cách.
- Đánh giá khả năng tái tạo báo cáo đã phát hành.

Kiểm tra độc lập cần được thiết kế theo rủi ro và không thay thế trách nhiệm vận hành thường xuyên của data owner và metric owner.

## 22. Chỉ số theo dõi chất lượng dữ liệu

Chương trình quản trị dữ liệu cần đo chính hiệu quả chất lượng, không chỉ đo số lỗi đã xử lý.

| Chỉ số | Cách đo tham khảo | Ý nghĩa |
|---|---|---|
| Tỷ lệ bản ghi đầy đủ | Bản ghi đủ trường / tổng bản ghi | Completeness |
| Tỷ lệ hợp lệ | Bản ghi vượt quy tắc / tổng bản ghi kiểm tra | Validity |
| Tỷ lệ trùng | Bản ghi trùng / tổng bản ghi | Uniqueness |
| Tỷ lệ nguồn cập nhật đúng SLA | Lần cập nhật đúng hạn / tổng lần dự kiến | Timeliness |
| Số metric có lineage đầy đủ | Metric đủ lineage / tổng metric trọng yếu | Traceability |
| Số chênh lệch reconciliation mở | Đếm issue chưa xử lý | Consistency |
| Thời gian xử lý data quality issue | Từ phát hiện đến xác minh đóng | Hiệu quả khắc phục |
| Tỷ lệ lỗi tái diễn | Issue tái diễn / tổng issue đã đóng | Hiệu quả xử lý nguyên nhân |
| Tỷ lệ metric có owner | Metric có owner / tổng metric trong danh mục | Trách nhiệm |
| Tỷ lệ báo cáo điều chỉnh | Báo cáo phải sửa sau phát hành / tổng báo cáo | Chất lượng kiểm soát trước phát hành |

Chỉ số cần có định nghĩa và phạm vi. Ví dụ, tỷ lệ issue tái diễn cần quy tắc xác định “cùng nguyên nhân”; nếu không, các nhóm có thể phân loại khác nhau.

## 23. Lộ trình cải thiện chất lượng dữ liệu metric

Tổ chức có thể cải thiện theo từng bước, bắt đầu với metric có ảnh hưởng lớn đến quyết định.

1. **Lập danh mục metric:** xác định KPI, KRI, KCI, owner và báo cáo sử dụng.
2. **Xác định metric trọng yếu:** ưu tiên metric gắn với rủi ro vượt khẩu vị, kiểm soát quan trọng hoặc nghĩa vụ.
3. **Lập bản đồ nguồn:** xác định system of record, data owner và luồng dữ liệu.
4. **Chuẩn hóa định nghĩa:** công thức, phạm vi, kỳ, bộ lọc và trạng thái.
5. **Đặt tiêu chí chất lượng:** chọn các chiều và ngưỡng phù hợp.
6. **Triển khai kiểm tra:** schema, completeness, validity, uniqueness, freshness và reconciliation.
7. **Thiết lập workflow issue:** owner, mức độ, thời hạn và xác minh.
8. **Quản lý lineage và phiên bản:** lưu snapshot, công thức và thay đổi.
9. **Báo cáo chất lượng:** hiển thị trạng thái, giới hạn và ảnh hưởng.
10. **Đo cải tiến:** theo dõi lỗi tái diễn, thời gian xử lý và quyết định được hỗ trợ.

Không cần chờ toàn bộ dữ liệu của tổ chức hoàn hảo mới bắt đầu. Có thể triển khai với một nhóm metric trọng yếu, nhưng phải công khai giới hạn và tránh dùng dữ liệu chưa đủ tin cậy cho kết luận vượt quá bằng chứng.

## 24. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách hạn chế |
|---|---|---|
| Coi dữ liệu thiếu là 0 | Tạo cảm giác rủi ro thấp giả tạo | Phân biệt zero, missing và unknown |
| Chỉ kiểm tra định dạng | Dữ liệu hợp lệ về cú pháp nhưng sai thực tế | Kiểm tra accuracy và business rules |
| Không kiểm tra độ bao phủ | Bỏ sót tài sản hoặc đơn vị | Đối chiếu với danh mục có thẩm quyền |
| Đếm trùng bản ghi | Metric bị thổi phồng | Xác định khóa nghiệp vụ và quy tắc dedup |
| Loại dữ liệu lỗi âm thầm | Mẫu số thay đổi và kết quả sai lệch | Quarantine, ghi lý do và báo cáo ảnh hưởng |
| Không hiển thị ngày dữ liệu | Người dùng hiểu dữ liệu cũ là mới | Hiển thị data as of và freshness status |
| Dùng nguồn không có thẩm quyền | Kết quả mâu thuẫn giữa báo cáo | Xác định system of record |
| Thay đổi công thức không phiên bản | Mất khả năng so sánh | Change management và versioning |
| Dùng điểm chất lượng trung bình để che lỗi nghiêm trọng | Metric không đáng tin vẫn được công bố | Đặt hard rule và điều kiện loại trừ |
| Không lưu snapshot | Không tái tạo được báo cáo cũ | Lưu dữ liệu, tham số và phiên bản |
| Tự động sửa không có dấu vết | Không biết giá trị gốc và ai sửa | Lưu before/after và audit trail |
| Chỉ giao lỗi cho IT | Vấn đề định nghĩa và nghiệp vụ không được xử lý | Phân vai data owner, metric owner và kỹ thuật |
| Đóng issue khi đã sửa dữ liệu | Nguyên nhân gốc có thể còn tồn tại | Xác minh phòng ngừa và theo dõi tái diễn |
| Không đánh giá quyết định đã bị ảnh hưởng | Báo cáo sai tiếp tục được sử dụng | Truy vết người nhận và quyết định liên quan |

## 25. Mẫu hồ sơ data quality của metric

Mẫu dưới đây giúp ghi nhận định nghĩa và tiêu chí chất lượng:

```text
METRIC_ID:
METRIC_NAME:
METRIC_TYPE: KPI / KRI / KCI
PURPOSE:
RELATED_RISK_OR_CONTROL:
METRIC_OWNER:
REPORT_OWNER:

1. METRIC DEFINITION
   Description:
   Formula:
   Numerator:
   Denominator:
   Unit:
   Scope:
   Inclusion_rules:
   Exclusion_rules:
   Reporting_period:
   Timezone:

2. DATA SOURCES
   Source_system:
   System_of_record:
   Source_owner:
   Dataset/table:
   Required_fields:
   Refresh_frequency:
   Data_as_of:
   Data_contract_reference:

3. QUALITY RULES
   Completeness:
   Accuracy:
   Validity:
   Consistency:
   Uniqueness:
   Timeliness/Freshness:
   Integrity:
   Traceability:
   Relevance:

4. VALIDATION
   Schema_checks:
   Business_rules:
   Reconciliation:
   Duplicate_handling:
   Missing_value_handling:
   Late_arriving_data:
   Quarantine_rule:

5. QUALITY STATUS
   Acceptance_threshold:
   Hard_fail_conditions:
   Current_status:
   Known_limitations:
   Open_data_quality_issues:

6. REPORTING AND GOVERNANCE
   Calculation_frequency:
   Thresholds:
   Report_recipients:
   Escalation_rule:
   Evidence_location:
   Version:
   Approved_by:
   Effective_date:
   Last_review:
   Next_review:
```

Không phải mọi trường đều áp dụng cho mọi metric. Các trường về định nghĩa, nguồn, owner, quy tắc chất lượng, trạng thái và giới hạn cần được ghi đủ để người khác có thể tái tạo và đánh giá kết quả.

## 26. Danh sách kiểm tra

**Trước khi sử dụng metric**

- Metric có mục đích và quyết định được hỗ trợ rõ ràng không?
- Công thức, phạm vi, kỳ và bộ lọc đã được phê duyệt chưa?
- Nguồn chính thức và data owner đã xác định chưa?
- Có data contract hoặc mô tả schema phù hợp không?
- Các chiều chất lượng trọng yếu đã có quy tắc chưa?
- Mẫu số và độ bao phủ có được xác minh không?
- Dữ liệu thiếu, stale và invalid có được phân biệt không?
- Có thể truy về nguồn và tái tạo phép tính không?

**Trước khi phát hành**

- Pipeline đã hoàn thành đầy đủ chưa?
- Số lượng đầu vào và đầu ra có được đối chiếu không?
- Dữ liệu có vượt ngưỡng chất lượng không?
- Biến động bất thường đã được giải thích chưa?
- Thay đổi công thức hoặc nguồn có được chú thích không?
- Có issue trọng yếu nào ảnh hưởng kết luận không?
- Trạng thái và giới hạn dữ liệu có được hiển thị không?
- Người rà soát và phê duyệt đã xác nhận chưa?

**Trong vận hành**

- Nguồn có cập nhật đúng SLA không?
- Lỗi có được gán owner và thời hạn không?
- Reconciliation có được thực hiện theo lịch không?
- Công thức và schema có được quản lý phiên bản không?
- Báo cáo điều chỉnh có giữ lịch sử không?
- Issue đã đóng có được xác minh nguyên nhân và phòng ngừa không?
- Quyền truy cập và thời hạn lưu dữ liệu có được rà soát không?

## 27. Tự kiểm tra

### Câu hỏi 1

Dashboard hiển thị 0 lỗ hổng nghiêm trọng nhưng 20% máy chủ trọng yếu chưa có kết quả quét mới. Có thể kết luận rủi ro lỗ hổng đang ở mức xanh không?

**Gợi ý:** không. Giá trị 0 chỉ mô tả các tài sản đã được đo. Độ bao phủ thiếu có thể che khuất lỗ hổng. Cần hiển thị coverage, trạng thái dữ liệu và đánh giá tác động của các máy chủ chưa có kết quả.

### Câu hỏi 2

Một bản ghi có đầy đủ mã, ngày và trạng thái hợp lệ. Điều đó có chứng minh dữ liệu chính xác không?

**Gợi ý:** không. Schema và validity chỉ chứng minh cấu trúc và giá trị tuân theo quy tắc. Cần đối chiếu với nguồn có thẩm quyền hoặc bằng chứng thực tế để đánh giá accuracy.

### Câu hỏi 3

Hai hệ thống báo số lượng tài khoản đặc quyền khác nhau. Nên chọn số lớn hơn để thận trọng?

**Gợi ý:** chưa đủ cơ sở. Cần so sánh thời điểm, phạm vi, loại tài khoản, quyền kế thừa và nguồn có thẩm quyền. Có thể dùng số lớn hơn như tín hiệu tạm thời để điều tra, nhưng không nên coi đó là kết quả đã xác minh.

### Câu hỏi 4

Một metric có điểm chất lượng tổng hợp 97/100 nhưng nguồn của một hệ thống trọng yếu bị lỗi hoàn toàn. Có thể công bố trạng thái Trusted không?

**Gợi ý:** không nếu nguồn lỗi làm mất độ bao phủ của phạm vi trọng yếu. Hard-fail condition cần được ưu tiên hơn điểm trung bình. Phải đánh dấu metric pending hoặc unreliable và nêu giới hạn.

### Câu hỏi 5

Một báo cáo tháng đã phát hành được cập nhật lại sau khi nhận dữ liệu đến muộn. Cần làm gì để giữ khả năng truy vết?

**Gợi ý:** giữ phiên bản cũ, ghi nguồn và thời điểm dữ liệu đến, xác định ảnh hưởng, phê duyệt điều chỉnh, phát hành phiên bản mới có chú thích và thông báo người nhận bị ảnh hưởng.

### Bài tập thực hành

Chọn một metric GRC như tỷ lệ quyền truy cập được rà soát, số lỗ hổng quá hạn, tỷ lệ kiểm soát đạt hoặc số nhà cung cấp trọng yếu thẩm định quá hạn. Xây dựng hồ sơ chất lượng:

| Nội dung | Yêu cầu |
|---|---|
| Định nghĩa | Nêu mục đích, công thức, phạm vi, tử số và mẫu số |
| Nguồn | Xác định system of record và data owner |
| Chất lượng | Đặt quy tắc cho ít nhất sáu chiều chất lượng |
| Validation | Thiết kế kiểm tra schema, logic, trùng và độ bao phủ |
| Reconciliation | Chọn một nguồn độc lập để đối chiếu |
| Missing data | Quy định cách hiển thị zero, missing, invalid và N/A |
| Freshness | Đặt giới hạn tuổi dữ liệu và hành động khi stale |
| Lineage | Vẽ luồng từ nguồn đến dashboard |
| Issue handling | Tạo một lỗi dữ liệu giả định và quy trình xử lý |
| Evidence | Liệt kê snapshot, log, phiên bản và phê duyệt cần lưu |

Sau đó tạo một tập dữ liệu giả định có ít nhất một bản ghi trùng, một bản ghi thiếu owner, một ngày không hợp lệ, một nguồn stale và một tài sản không có kết quả quét. Tính metric trước và sau khi xử lý; giải thích chênh lệch, trạng thái chất lượng và liệu kết quả có đủ tin cậy để báo cáo hay không.

## Ghi nhớ

Chất lượng dữ liệu của metric quyết định liệu KPI, KRI và KCI có thể hỗ trợ quyết định đáng tin cậy hay không. Cần đánh giá dữ liệu theo các chiều đầy đủ, chính xác, hợp lệ, nhất quán, duy nhất, kịp thời, toàn vẹn, truy vết và phù hợp. Kiểm soát phải bao phủ nguồn, ingestion, biến đổi, tính toán và báo cáo. Giá trị bằng không khác dữ liệu thiếu, không hợp lệ hoặc không áp dụng; dữ liệu stale không được trình bày như kết quả mới. Mỗi metric cần có định nghĩa, nguồn chính thức, owner, quality rules, lineage, ngưỡng và quy trình xử lý lỗi. Khi chất lượng không đạt, phải công khai giới hạn, đánh giá quyết định bị ảnh hưởng và chỉ công bố lại sau khi dữ liệu cùng phép tính được xác minh.
