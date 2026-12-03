# Thu thập evidence

## Mục tiêu học tập

Sau bài thực hành này, người học có thể:

- Xác định mục đích, phạm vi và tiêu chí thu thập bằng chứng trong quản trị, rủi ro và tuân thủ (GRC).
- Phân biệt bằng chứng về thiết kế, triển khai và vận hành của kiểm soát.
- Lập kế hoạch thu thập evidence dựa trên yêu cầu, kiểm soát, kỳ đánh giá và mức rủi ro.
- Xác định nguồn có thẩm quyền, người cung cấp, phương pháp lấy và định dạng bằng chứng phù hợp.
- Kiểm tra tính liên quan, đầy đủ, chính xác, kịp thời, toàn vẹn và khả năng truy xuất của evidence.
- Quản lý metadata, phiên bản, quyền truy cập, lưu giữ và chuỗi quản lý bằng chứng.
- Xử lý bằng chứng thiếu, không nhất quán, lỗi thời hoặc có dấu hiệu bị thay đổi.
- Xây dựng evidence register và evidence package phục vụ đánh giá, kiểm toán và quyết định quản trị.
- Thiết kế hoạt động thu thập tự động có kiểm soát và xác nhận của con người.

## 1. Bối cảnh thực hành

### 1.1. Bài toán

Một doanh nghiệp cung cấp dịch vụ số cần chuẩn bị hồ sơ để đánh giá hiệu lực các kiểm soát an toàn thông tin. Chương trình đánh giá bao gồm quản lý quyền truy cập, quản lý thay đổi, giám sát nhật ký, sao lưu và phục hồi, quản lý nhà cung cấp, xử lý sự cố và rà soát rủi ro.

Các bằng chứng hiện nằm rải rác trong hệ thống IAM, ITSM, SIEM, nền tảng sao lưu, kho tài liệu, email và thư mục của từng nhóm. Một số hồ sơ có tên chung chung như report-final.xlsx; một số ảnh chụp màn hình không có thời điểm hoặc phạm vi; một số biên bản chỉ thể hiện cuộc họp đã diễn ra nhưng không chứng minh hành động được hoàn tất. Người phụ trách đánh giá phải hỏi lại nhiều lần và không thể xác định chắc chắn bằng chứng nào là bản có thẩm quyền.

Nhiệm vụ của người học là thiết kế và thực hiện một quy trình thu thập evidence có thể kiểm chứng. Mục tiêu không chỉ là tập hợp tệp, mà là chứng minh từng yêu cầu được đáp ứng như thế nào, trong phạm vi nào, ở thời điểm nào và dựa trên nguồn nào.

### 1.2. Ngữ cảnh quản trị

Trong module SECURITY_GOVERNANCE_RISK, evidence hỗ trợ các hoạt động nhận diện tài sản, đánh giá rủi ro, xác định khẩu vị, lựa chọn biện pháp xử lý, quản lý kiểm soát, đánh giá tuân thủ, chấp nhận rủi ro và kiểm toán. Bằng chứng giúp người ra quyết định hiểu trạng thái thực tế, đồng thời giúp người đánh giá độc lập kiểm tra kết luận.

Evidence có thể là tài liệu, bản ghi hệ thống, dữ liệu cấu hình, log, ticket, biên bản, kết quả kiểm thử, báo cáo của nhà cung cấp hoặc lời xác nhận được ghi nhận chính thức. Mỗi loại có mức độ tin cậy và giới hạn khác nhau. Một ảnh chụp màn hình có thể cho thấy một cấu hình tại một thời điểm, nhưng không tự chứng minh cấu hình đó đã áp dụng cho toàn bộ môi trường trong suốt kỳ đánh giá.

### 1.3. Nguyên tắc của bài thực hành

- Mỗi bằng chứng phải phục vụ một câu hỏi hoặc tiêu chí đánh giá xác định.
- Nguồn gốc và phạm vi của bằng chứng phải được ghi lại.
- Chỉ thu thập dữ liệu cần thiết cho mục đích đã xác định.
- Không sửa nội dung nguồn để làm cho bằng chứng có vẻ phù hợp.
- Phân biệt dữ liệu gốc, bản trích xuất, bản sao làm việc và bản đã biên tập để chia sẻ.
- Bảo vệ bằng chứng theo mức độ nhạy cảm và nghĩa vụ lưu giữ.
- Ghi nhận giới hạn và điểm chưa xác minh thay vì đưa ra kết luận vượt quá bằng chứng.

## 2. Evidence trong GRC là gì?

**Evidence** (bằng chứng) là thông tin có thể kiểm tra được, được sử dụng để hỗ trợ hoặc bác bỏ một nhận định về yêu cầu, rủi ro, kiểm soát, hoạt động hoặc quyết định quản trị. Trong GRC, evidence giúp trả lời các câu hỏi như:

- Chính sách đã được phê duyệt và có hiệu lực chưa?
- Kiểm soát có được triển khai trên đúng phạm vi hệ thống không?
- Người có trách nhiệm đã thực hiện hoạt động kiểm soát trong kỳ chưa?
- Kết quả có được rà soát và xử lý khi phát hiện sai lệch không?
- Rủi ro còn lại đã được đánh giá và chấp nhận đúng thẩm quyền chưa?
- Nhà cung cấp có thực hiện cam kết và cung cấp bằng chứng phù hợp không?

Bằng chứng không nhất thiết phải là tài liệu chính thức. Một bản ghi từ hệ thống có kiểm soát truy cập và lịch sử thay đổi có thể đáng tin cậy hơn một bảng tính được tạo thủ công. Tuy nhiên, nguồn hệ thống cũng cần được đánh giá về tính đầy đủ, cấu hình, thời gian và khả năng sửa đổi.

Evidence luôn gắn với một nhận định cụ thể. Ví dụ, “quyền truy cập đã được rà soát” là một nhận định. Bằng chứng có thể gồm danh sách quyền tại thời điểm rà soát, người rà soát, quyết định giữ/thu hồi, ticket xử lý và log xác nhận thu hồi. Một email nhắc người quản lý rà soát chỉ chứng minh yêu cầu đã được gửi, không chứng minh việc rà soát đã hoàn tất.

## 3. Phân biệt bằng chứng với các hồ sơ liên quan

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Requirement/Obligation | Điều phải đáp ứng | Quyền truy cập nhạy cảm phải được rà soát định kỳ |
| Control objective | Kết quả kiểm soát cần đạt | Quyền nhạy cảm còn phù hợp với nhiệm vụ |
| Control | Hoạt động được thiết kế để đạt mục tiêu | Chủ sở hữu ứng dụng rà soát quyền theo chu kỳ |
| Evidence | Thông tin hỗ trợ xác minh kiểm soát | Danh sách quyền, quyết định rà soát, ticket thu hồi |
| Assessment | Đánh giá dựa trên tiêu chí và evidence | Kết luận thiết kế phù hợp, vận hành chưa đầy đủ |
| Finding/Gap | Vấn đề được xác định qua đánh giá | Một số quyền không có bằng chứng rà soát |
| Action plan | Công việc khắc phục hoặc cải tiến | Thu hồi quyền và bổ sung workflow tự động |
| Risk acceptance | Quyết định chấp nhận rủi ro còn lại | Người có thẩm quyền chấp nhận trong thời hạn xác định |

Một hồ sơ có thể đóng nhiều vai trò, nhưng cần chỉ rõ nó đang được dùng để chứng minh điều gì. Không nên dùng một tài liệu chính sách để thay thế bằng chứng vận hành hoặc dùng một ticket yêu cầu làm bằng chứng rằng thay đổi đã được triển khai.

## 4. Ba lớp bằng chứng: thiết kế, triển khai và vận hành

### 4.1. Bằng chứng thiết kế (design evidence)

Bằng chứng thiết kế cho thấy kiểm soát đã được xác định, phê duyệt và thiết kế phù hợp với mục tiêu.

Ví dụ:

- Chính sách quản lý truy cập đã được phê duyệt.
- Quy trình cấp quyền nêu rõ người yêu cầu, người phê duyệt và người thực hiện.
- Ma trận phân tách nhiệm vụ xác định tổ hợp quyền xung đột.
- Tiêu chuẩn ghi log quy định sự kiện cần ghi, thời gian lưu và quyền truy cập.
- Kế hoạch phục hồi nêu RTO, RPO, vai trò và điều kiện kích hoạt.

Design evidence trả lời câu hỏi “kiểm soát được thiết kế như thế nào?”. Nó chưa chứng minh kiểm soát đã được triển khai hoặc vận hành trong kỳ.

### 4.2. Bằng chứng triển khai (implementation evidence)

Bằng chứng triển khai cho thấy kiểm soát đã được cấu hình hoặc đưa vào sử dụng trong phạm vi cần thiết.

Ví dụ:

- Cấu hình MFA được áp dụng cho nhóm tài khoản đặc quyền.
- Workflow phê duyệt quyền đã được cấu hình trong hệ thống IAM.
- Nguồn log của các máy chủ trọng yếu đã được kết nối đến SIEM.
- Chính sách sao lưu đã được cấu hình cho các cơ sở dữ liệu thuộc phạm vi.
- Danh sách nhà cung cấp trọng yếu đã được tạo trong hệ thống GRC.

Implementation evidence cần thể hiện phạm vi và thời điểm. Một ảnh chụp cấu hình của môi trường thử nghiệm không chứng minh cấu hình tương tự đã được triển khai ở môi trường sản xuất.

### 4.3. Bằng chứng vận hành (operating evidence)

Bằng chứng vận hành cho thấy kiểm soát đã được thực hiện và tạo kết quả trong kỳ đánh giá.

Ví dụ:

- Các yêu cầu cấp quyền có phê duyệt và log cấp quyền tương ứng.
- Access review đã hoàn tất, kèm quyết định và bằng chứng thu hồi.
- Báo cáo cảnh báo được phân tích, phân công và đóng theo quy trình.
- Các bản sao lưu hoàn tất và có kết quả kiểm thử phục hồi.
- Các thay đổi sản xuất có đánh giá, phê duyệt, kiểm thử và hậu kiểm.

Operating evidence thường cần bao phủ toàn bộ kỳ hoặc một mẫu được lựa chọn có căn cứ. Một hồ sơ đơn lẻ không chứng minh kiểm soát được thực hiện đều đặn trong cả năm.

### 4.4. Bảng đối chiếu

| Câu hỏi đánh giá | Loại bằng chứng chính | Bằng chứng chưa đủ nếu đứng riêng |
|---|---|---|
| Quy trình có được phê duyệt không? | Design | Bản nháp chưa có phê duyệt |
| Cấu hình đã được triển khai chưa? | Implementation | Tài liệu thiết kế hoặc ảnh môi trường demo |
| Hoạt động có diễn ra trong kỳ không? | Operating | Chính sách hoặc cấu hình hiện tại |
| Sai lệch có được xử lý không? | Operating và remediation | Báo cáo phát hiện không có ticket xử lý |
| Kiểm soát có hiệu quả không? | Kết hợp design, implementation, operating và kiểm tra | Một lời xác nhận của chủ sở hữu |

## 5. Thuộc tính của evidence tốt

Evidence tốt phải phù hợp với câu hỏi đánh giá và cho phép người khác kiểm tra lại. Có thể sử dụng các thuộc tính sau để đánh giá.

### 5.1. Tính liên quan (relevance)

Bằng chứng phải liên quan trực tiếp đến yêu cầu hoặc kiểm soát. Nếu đánh giá kiểm soát phê duyệt quyền truy cập, một báo cáo đào tạo chung không chứng minh việc phê duyệt đã được thực hiện.

### 5.2. Tính đầy đủ (completeness)

Bằng chứng cần bao phủ đúng phạm vi, đối tượng, thời gian và trường thông tin cần thiết. Danh sách chỉ có tài khoản hoạt động mà thiếu quyền kế thừa có thể chưa đầy đủ khi mục tiêu là đánh giá quyền hiệu lực.

### 5.3. Tính chính xác (accuracy)

Dữ liệu phải phản ánh đúng sự kiện hoặc trạng thái. Cần kiểm tra bộ lọc, công thức, định dạng, múi giờ, mã định danh và nguồn tạo báo cáo.

### 5.4. Tính kịp thời (timeliness)

Bằng chứng phải phù hợp kỳ đánh giá và thời điểm của nhận định. Một ảnh chụp cấu hình hiện tại không chứng minh cấu hình đã tồn tại trong toàn bộ kỳ trước đó.

### 5.5. Tính xác thực (authenticity)

Cần xác định bằng chứng đến từ nguồn nào, ai tạo, ai xuất và có dấu hiệu bị làm giả hoặc chỉnh sửa không. Chữ ký, hệ thống nguồn, lịch sử thay đổi và metadata có thể hỗ trợ xác thực.

### 5.6. Tính toàn vẹn (integrity)

Bằng chứng cần được bảo vệ khỏi sửa đổi hoặc xóa trái phép. Có thể dùng quyền truy cập hạn chế, kho chỉ đọc, versioning, log, checksum hoặc chữ ký số tùy mức độ cần thiết.

### 5.7. Khả năng truy xuất (traceability)

Người đánh giá cần lần theo được bằng chứng đến nguồn, yêu cầu, kiểm soát, kỳ đánh giá, người cung cấp và kết luận. Tên tệp dễ hiểu và mã định danh ổn định giúp giảm nhầm lẫn.

### 5.8. Khả năng tái thực hiện (reproducibility)

Với báo cáo hoặc truy vấn được tạo từ hệ thống, cần lưu điều kiện truy vấn, bộ lọc, thời gian trích xuất, nguồn dữ liệu và phương pháp xử lý để người khác có thể tái tạo hoặc kiểm tra kết quả.

### 5.9. Tính tối thiểu cần thiết

Evidence chỉ nên chứa dữ liệu cần thiết để chứng minh nhận định. Không thu thập toàn bộ hồ sơ khách hàng hoặc bí mật xác thực nếu chỉ cần metadata, mã tham chiếu hoặc một trường đã được che phù hợp.

## 6. Quy trình thu thập evidence

Quy trình chuẩn có thể chia thành các bước sau:

1. Xác định mục tiêu và tiêu chí đánh giá.
2. Xác định yêu cầu, kiểm soát, phạm vi và kỳ cần chứng minh.
3. Lập danh sách evidence cần thiết.
4. Xác định nguồn có thẩm quyền và người cung cấp.
5. Chọn phương pháp thu thập và cách bảo vệ.
6. Thu thập bản gốc hoặc bản trích xuất có kiểm soát.
7. Ghi metadata và liên kết với evidence register.
8. Kiểm tra chất lượng, tính đầy đủ và tính toàn vẹn.
9. Làm rõ thiếu sót hoặc yêu cầu bổ sung.
10. Đánh giá, phê duyệt và đóng gói evidence.
11. Lưu giữ, kiểm soát truy cập và theo dõi thời hạn.

~~~mermaid
flowchart TD
    A[Xác định yêu cầu và tiêu chí] --> B[Xác định phạm vi và kỳ]
    B --> C[Lập evidence request list]
    C --> D[Xác định nguồn và người cung cấp]
    D --> E[Thu thập có kiểm soát]
    E --> F[Ghi metadata và đăng ký]
    F --> G[Kiểm tra chất lượng và toàn vẹn]
    G --> H{Đủ và phù hợp?}
    H -->|Chưa| I[Làm rõ / yêu cầu bổ sung]
    I --> E
    H -->|Đủ| J[Đánh giá và liên kết kết luận]
    J --> K[Phê duyệt evidence package]
    K --> L[Lưu giữ và theo dõi]
~~~

### 6.1. Xác định câu hỏi trước khi yêu cầu bằng chứng

Không nên bắt đầu bằng câu “hãy gửi tất cả tài liệu về IAM”. Hãy chuyển yêu cầu thành câu hỏi có thể kiểm tra, ví dụ:

- Trong kỳ từ ngày A đến ngày B, quyền truy cập đặc quyền có được phê duyệt trước khi cấp không?
- Các quyền không còn phù hợp được thu hồi trong thời hạn quy định không?
- Tài khoản nhà cung cấp có ngày hết hạn và chủ sở hữu không?
- Log quản trị có được chuyển đến kho độc lập và bảo vệ khỏi sửa đổi không?

Mỗi câu hỏi cần có tiêu chí, phạm vi, kỳ và bằng chứng mong đợi.

### 6.2. Xác định kỳ và phạm vi

Ghi rõ pháp nhân, hệ thống, môi trường, địa điểm, nhóm danh tính, dữ liệu và khoảng thời gian. Nếu phạm vi thay đổi trong kỳ, cần lưu mốc thay đổi và cách xử lý các giai đoạn khác nhau.

### 6.3. Lập danh sách yêu cầu evidence

Evidence request list (ERL) là danh sách có cấu trúc về bằng chứng cần thu thập. Mỗi yêu cầu nên có mã, mô tả, mục đích, tiêu chí, người cung cấp, nguồn, kỳ, hạn, trạng thái và người xác minh.

### 6.4. Thu thập theo mức rủi ro

Ưu tiên bằng chứng cho kiểm soát trọng yếu, rủi ro vượt khẩu vị, nghĩa vụ có thời hạn, hệ thống chứa dữ liệu nhạy cảm và nhà cung cấp có mức phụ thuộc cao. Với kiểm soát ít rủi ro, có thể sử dụng cách lấy mẫu hoặc chu kỳ khác nếu phương pháp đánh giá cho phép.

## 7. Xác định nguồn evidence

Nguồn evidence cần phù hợp với bản chất kiểm soát và có thẩm quyền cung cấp thông tin.

| Nhóm nguồn | Evidence có thể thu thập | Điểm cần kiểm tra |
|---|---|---|
| IAM/IGA/PAM | Danh sách danh tính, quyền, phê duyệt, access review, phiên đặc quyền | Quyền hiệu lực, phạm vi tenant, quyền kế thừa, thời điểm trích xuất |
| ITSM | Ticket thay đổi, sự cố, yêu cầu, phê duyệt và đóng việc | Trạng thái, người duyệt, liên kết với log triển khai |
| SIEM/Logging | Sự kiện, cảnh báo, truy vấn, báo cáo giám sát | Nguồn log, độ bao phủ, đồng bộ thời gian, retention |
| CMDB/Asset inventory | Tài sản, chủ sở hữu, quan hệ phụ thuộc | Tính cập nhật và độ đầy đủ |
| Vulnerability management | Kết quả quét, mức độ, ngoại lệ và trạng thái khắc phục | Phạm vi quét, thời điểm, xác nhận xử lý |
| Backup/DR | Job sao lưu, trạng thái, restore test, DR exercise | Kết quả thực tế, dữ liệu, thời gian và tính toàn vẹn |
| HRIS | Trạng thái nhân sự, vị trí, ngày vào/ra, đơn vị | Quyền truy cập dữ liệu nhân sự và mục đích |
| Vendor management | Hồ sơ thẩm định, hợp đồng, chứng nhận, đánh giá định kỳ | Phạm vi dịch vụ, kỳ hiệu lực, subprocessor |
| Document management | Chính sách, quy trình, phê duyệt và phiên bản | Bản có hiệu lực, lịch sử thay đổi |
| Nền tảng dữ liệu/DLP | Nhãn, luồng dữ liệu, cảnh báo chia sẻ | Phạm vi phát hiện, quy tắc và giới hạn công cụ |
| Biên bản và xác nhận | Quyết định, họp, kiểm tra thủ công | Người tham gia, thẩm quyền, hành động và chữ ký |

### 7.1. Ưu tiên nguồn hệ thống có thẩm quyền

Khi có thể, lấy bằng chứng trực tiếp từ hệ thống nguồn hoặc báo cáo được tạo theo quy trình có kiểm soát. Bản tóm tắt do một cá nhân tự lập có thể hữu ích để định hướng nhưng cần đối chiếu với dữ liệu nguồn khi dùng làm bằng chứng chính.

### 7.2. Xác định chủ sở hữu nguồn

Mỗi nguồn cần có người chịu trách nhiệm về độ chính xác và khả năng cung cấp. Ví dụ, IAM owner chịu trách nhiệm về dữ liệu quyền; application owner xác nhận phạm vi ứng dụng; HR chịu trách nhiệm về trạng thái nhân sự; vendor manager quản lý hồ sơ hợp đồng.

### 7.3. Kiểm tra nguồn có bao phủ đúng đối tượng

Một báo cáo có thể không bao gồm tài khoản dịch vụ, tài khoản khẩn cấp, hệ thống cũ hoặc tenant khác. Trước khi chấp nhận, cần so sánh phạm vi nguồn với phạm vi đánh giá.

## 8. Phương pháp thu thập evidence

### 8.1. Trích xuất trực tiếp từ hệ thống

Dùng chức năng báo cáo, truy vấn hoặc API được phê duyệt. Ghi lại nguồn, tài khoản thực hiện, thời điểm, tham số và bộ lọc. Nếu có thể, xuất ở định dạng giữ được cấu trúc và metadata.

### 8.2. Truy xuất tài liệu có kiểm soát

Lấy tài liệu từ kho quản lý chính thức, bảo đảm đúng phiên bản, trạng thái phê duyệt và ngày hiệu lực. Không lấy bản nháp trong thư mục cá nhân khi cần chứng minh chính sách có hiệu lực.

### 8.3. Quan sát trực tiếp

Người đánh giá quan sát một hoạt động hoặc cấu hình đang diễn ra. Cần ghi người quan sát, thời gian, môi trường, bước thực hiện và kết quả. Quan sát chỉ chứng minh những gì được quan sát trong phạm vi và thời điểm đó.

### 8.4. Phỏng vấn và xác nhận

Phỏng vấn giúp hiểu quy trình, trách nhiệm và bối cảnh. Lời nói đơn thuần thường chưa đủ để chứng minh hoạt động vận hành. Cần ghi người được hỏi, vai trò, ngày, câu hỏi, câu trả lời và hồ sơ hỗ trợ; xác minh với nguồn khác khi phù hợp.

### 8.5. Kiểm tra mẫu

Chọn một tập hồ sơ từ tổng thể để kiểm tra. Phải ghi phương pháp chọn mẫu, tổng thể, kích thước mẫu, tiêu chí và giới hạn suy rộng. Không chọn riêng các trường hợp dễ lấy hoặc do người cung cấp tự chọn nếu mục tiêu là đánh giá tính nhất quán.

### 8.6. Kiểm thử lại (reperformance)

Người đánh giá tự thực hiện lại một bước kiểm soát hoặc tính toán để xác minh kết quả. Ví dụ, tái tính thời gian xử lý ticket hoặc đối chiếu danh sách quyền với phê duyệt gốc. Cần ghi dữ liệu đầu vào, công thức và kết quả.

### 8.7. Xác nhận từ bên thứ ba

Báo cáo assurance, chứng nhận hoặc xác nhận nhà cung cấp có thể hỗ trợ đánh giá, nhưng cần kiểm tra đơn vị phát hành, phạm vi, kỳ, dịch vụ được bao phủ, ngoại lệ và phần trách nhiệm còn lại của khách hàng. Không mặc định một chứng nhận bao phủ mọi dịch vụ hoặc mọi nghĩa vụ.

### 8.8. Ảnh chụp màn hình

Ảnh chụp có thể hỗ trợ chứng minh trạng thái giao diện hoặc cấu hình tại một thời điểm. Nên ghi nguồn, môi trường, đường dẫn hoặc tên màn hình, thời gian, người chụp và bộ lọc. Ảnh chụp không nên là bằng chứng duy nhất nếu có thể xuất báo cáo hoặc log có cấu trúc.

## 9. Lập Evidence Request List (ERL)

ERL giúp người thu thập và người cung cấp hiểu chính xác cần gì, để làm gì và khi nào.

### 9.1. Trường dữ liệu đề xuất

| Trường | Ý nghĩa |
|---|---|
| Evidence Request ID | Mã yêu cầu duy nhất |
| Control/Requirement ID | Kiểm soát hoặc nghĩa vụ liên quan |
| Request description | Mô tả bằng chứng cần cung cấp |
| Purpose and criteria | Câu hỏi và tiêu chí cần xác minh |
| Scope | Pháp nhân, hệ thống, môi trường, dữ liệu và đơn vị |
| Period | Kỳ đánh giá |
| Expected source | Hệ thống hoặc kho có thẩm quyền |
| Provider/Owner | Người cung cấp và chủ sở hữu nguồn |
| Due date | Thời hạn |
| Status | Chưa yêu cầu, đã yêu cầu, đã nhận, cần bổ sung, đã xác minh, đã chấp nhận |
| Reviewer | Người kiểm tra |
| Evidence ID | Mã bằng chứng được tạo sau khi nhận |
| Notes/limitations | Giới hạn hoặc vấn đề cần làm rõ |

### 9.2. Ví dụ ERL cho quản lý truy cập

| Request ID | Câu hỏi cần chứng minh | Evidence mong đợi | Nguồn |
|---|---|---|---|
| ERL-IAM-01 | Ai có quyền đặc quyền trong kỳ? | Danh sách quyền hiệu lực và tài khoản liên quan | IAM/PAM |
| ERL-IAM-02 | Quyền có được phê duyệt trước khi cấp? | Ticket, phê duyệt và log cấp quyền theo mẫu | ITSM/IAM |
| ERL-IAM-03 | Quyền có được rà soát? | Kết quả access review, người rà soát và ngày | IGA |
| ERL-IAM-04 | Quyền không phù hợp có được thu hồi? | Quyết định, ticket và log thu hồi | IGA/ITSM/IAM |
| ERL-IAM-05 | Hoạt động đặc quyền có được giám sát? | Log phiên, cảnh báo và hồ sơ xử lý | PAM/SIEM |
| ERL-IAM-06 | Tài khoản nhà cung cấp có giới hạn? | Danh sách tài khoản, chủ sở hữu, thời hạn và phê duyệt | IAM/Vendor management |

### 9.3. Viết yêu cầu đủ cụ thể

Yêu cầu “gửi log IAM” quá rộng. Một yêu cầu tốt hơn là: “Cung cấp báo cáo các thay đổi thành viên nhóm quản trị của hệ thống X trong kỳ đánh giá, gồm danh tính thực hiện, tài khoản bị thay đổi, thời điểm, giá trị trước/sau, ticket và người phê duyệt; báo cáo cần thể hiện bộ lọc và thời gian trích xuất.”

Yêu cầu càng rõ thì khả năng nhận được bằng chứng phù hợp ngay từ lần đầu càng cao.

## 10. Evidence Register và metadata

Evidence Register là danh mục theo dõi từng bằng chứng đã nhận, kiểm tra và sử dụng. Nó tạo mối liên kết giữa file, nguồn, kiểm soát, yêu cầu và kết luận.

### 10.1. Metadata tối thiểu

- Evidence ID duy nhất.
- Tên hiển thị và tên file gốc.
- Mô tả nội dung và mục đích sử dụng.
- Nguồn, hệ thống và người cung cấp.
- Người thu thập, người xác minh và thời điểm.
- Kỳ, phạm vi, pháp nhân, hệ thống và môi trường.
- Requirement ID, Control ID và Assessment ID liên quan.
- Phiên bản, định dạng, kích thước và vị trí lưu.
- Trạng thái xác minh và giới hạn.
- Mức phân loại, quyền truy cập và thời hạn lưu giữ.
- Hash hoặc thông tin kiểm tra toàn vẹn nếu áp dụng.

### 10.2. Quy tắc đặt tên

Tên tệp nên giúp nhận biết mã bằng chứng, kiểm soát, phạm vi và kỳ. Ví dụ:

~~~text
EV-IAM-004_CTRL-IAM-03_ProdAccessReview_2026Q4_v1.xlsx
EV-BCP-012_CTRL-BCP-02_CRM-RestoreTest_2026-11-18_v1.pdf
EV-CHG-021_CTRL-CHG-01_ERP-ChangeSample_2026Q4_v1.csv
~~~

Quy tắc đặt tên chỉ là hỗ trợ. Metadata trong register mới là nơi lưu thông tin có cấu trúc và mối liên kết chính thức. Không đưa dữ liệu cá nhân hoặc bí mật vào tên file.

### 10.3. Ví dụ Evidence Register

| Evidence ID | Control ID | Mô tả | Nguồn | Kỳ/phạm vi | Trạng thái |
|---|---|---|---|---|---|
| EV-IAM-004 | CTRL-IAM-03 | Kết quả rà soát quyền quản trị | IGA | 2026 Q4 / Production | Đã xác minh |
| EV-CHG-021 | CTRL-CHG-01 | Hồ sơ thay đổi ERP được chọn mẫu | ITSM | 2026 Q4 / ERP | Cần bổ sung |
| EV-LOG-008 | CTRL-LOG-02 | Báo cáo độ bao phủ nguồn log | SIEM | 2026-11-30 / Critical systems | Đã nhận |
| EV-BCP-012 | CTRL-BCP-02 | Kết quả kiểm thử phục hồi CRM | Backup/DR | 2026-11-18 / CRM | Đã xác minh |
| EV-VND-006 | CTRL-VND-01 | Báo cáo assurance nhà cung cấp | Vendor portal | 2026 / Cloud service | Có giới hạn |

### 10.4. Trạng thái evidence

Có thể dùng các trạng thái:

- Requested: đã gửi yêu cầu.
- Submitted: người cung cấp đã gửi.
- Received: đã nhận và lưu.
- Under review: đang kiểm tra.
- Clarification required: cần làm rõ hoặc bổ sung.
- Accepted: phù hợp với tiêu chí đã xác định.
- Rejected: không phù hợp hoặc không thể xác minh.
- Superseded: đã có phiên bản mới thay thế.
- Archived: đã chuyển sang lưu trữ theo chính sách.

Không nên đồng nhất “Received” với “Accepted”. Nhận được tệp chỉ là bước đầu; bằng chứng cần được kiểm tra trước khi dùng để kết luận.

## 11. Kiểm tra chất lượng evidence

### 11.1. Kiểm tra tính liên quan

Đối chiếu nội dung với câu hỏi đánh giá. Nếu bằng chứng nói về môi trường thử nghiệm trong khi kiểm soát áp dụng cho sản xuất, cần yêu cầu đúng phạm vi.

### 11.2. Kiểm tra tính đầy đủ

Kiểm tra có đủ trường, bản ghi, hệ thống, khoảng thời gian và đối tượng. Với danh sách quyền, cần xác định có bao gồm tài khoản dịch vụ, tài khoản khẩn cấp, nhóm lồng nhau và quyền kế thừa không.

### 11.3. Kiểm tra tính chính xác

Đối chiếu tổng số, bộ lọc, mẫu bản ghi, thời gian và dữ liệu nguồn. Với báo cáo tính toán, kiểm tra công thức hoặc tái thực hiện một phần.

### 11.4. Kiểm tra tính kịp thời

So sánh thời điểm tạo bằng chứng với kỳ đánh giá và ngày thực hiện kiểm soát. Tài liệu có thể còn hiệu lực nhưng không chứng minh được hoạt động trong kỳ cần đánh giá.

### 11.5. Kiểm tra tính xác thực và toàn vẹn

Kiểm tra nguồn, người tạo, lịch sử phiên bản, chữ ký hoặc hash nếu phù hợp. Với dữ liệu trích xuất, lưu thông tin truy vấn và phương pháp xuất.

### 11.6. Kiểm tra phạm vi

Đối chiếu bằng chứng với danh mục hệ thống, pháp nhân và tài sản trong phạm vi. Nếu nguồn không bao phủ một hệ thống, phải ghi rõ giới hạn và đánh giá ảnh hưởng đến kết luận.

### 11.7. Kiểm tra tính nhất quán

So sánh các bằng chứng liên quan. Ví dụ, ticket ghi quyền đã thu hồi nhưng báo cáo IAM sau thời điểm đó vẫn cho thấy quyền tồn tại. Đây là mâu thuẫn cần xác minh, không nên tự chọn nguồn thuận lợi hơn.

### 11.8. Ghi nhận kết quả kiểm tra

Mỗi evidence nên có kết quả kiểm tra, người xác minh, ngày, tiêu chí đã áp dụng, giới hạn và yêu cầu bổ sung. Nếu chấp nhận bằng chứng có giới hạn, cần nêu rõ kết luận nào vẫn có thể đưa ra và kết luận nào chưa đủ cơ sở.

## 12. Thu thập theo mẫu và kiểm tra tổng thể

Không phải lúc nào cũng có thể kiểm tra toàn bộ giao dịch. Lấy mẫu có thể giảm công sức, nhưng phải có phương pháp minh bạch.

### 12.1. Xác định tổng thể

Tổng thể (population) là tập đối tượng thuộc phạm vi kiểm tra, ví dụ tất cả yêu cầu cấp quyền đặc quyền trong kỳ. Cần xác định nguồn, số lượng, bộ lọc, kỳ và cách loại bỏ bản ghi ngoài phạm vi.

### 12.2. Chọn phương pháp lấy mẫu

- **Lấy mẫu ngẫu nhiên:** mỗi phần tử trong tổng thể có cơ hội được chọn theo phương pháp xác định.
- **Lấy mẫu theo rủi ro:** ưu tiên giao dịch giá trị cao, quyền đặc quyền, thay đổi khẩn cấp hoặc trường hợp bất thường.
- **Lấy mẫu phân tầng:** chia tổng thể theo nhóm rồi chọn mẫu trong từng nhóm.
- **Kiểm tra toàn bộ:** phù hợp khi tổng thể nhỏ hoặc rủi ro/tiêu chí yêu cầu kiểm tra 100%.

### 12.3. Ghi nhận phương pháp

Hồ sơ cần ghi tổng thể, tiêu chí chọn, số lượng, phương pháp, ngày chọn, người thực hiện và giới hạn suy rộng. Nếu mẫu do đơn vị được đánh giá tự chọn, cần nêu rõ vì có thể tạo thiên lệch.

### 12.4. Không suy rộng quá mức

Nếu kiểm tra 10 ticket và không thấy sai lệch, không thể tự động kết luận toàn bộ hàng nghìn ticket đều phù hợp. Kết luận cần dựa trên phương pháp, kích thước mẫu, đặc điểm tổng thể và mục tiêu kiểm tra.

## 13. Chuỗi quản lý evidence (chain of custody)

Với bằng chứng nhạy cảm hoặc có thể được dùng trong điều tra, tranh chấp hay quy trình pháp lý, cần quản lý quá trình thu thập và chuyển giao một cách có thể truy vết.

### 13.1. Nội dung cần ghi

- Mã evidence và mô tả.
- Nguồn và vị trí thu thập.
- Người thu thập và vai trò.
- Ngày giờ, múi giờ và phương pháp.
- Trạng thái nguồn tại thời điểm thu thập.
- Công cụ, truy vấn hoặc thiết bị được sử dụng khi liên quan.
- Hash/checksum hoặc phương pháp xác minh toàn vẹn nếu áp dụng.
- Vị trí lưu ban đầu và vị trí lưu tiếp theo.
- Người nhận, người chuyển giao và thời điểm.
- Mọi thao tác sao chép, chuyển định dạng hoặc biên tập.
- Lý do và phê duyệt cho mỗi thao tác.

### 13.2. Bảo toàn bản gốc

Giữ bản gốc hoặc bản trích xuất nguyên trạng trong kho được kiểm soát. Nếu cần che thông tin hoặc tạo bản phục vụ chia sẻ, thực hiện trên bản sao và lưu liên kết đến bản gốc. Ghi rõ trường đã che và lý do.

### 13.3. Hash và checksum

Hash có thể giúp phát hiện thay đổi nội dung giữa các lần kiểm tra. Hash không chứng minh nguồn ban đầu là xác thực, cũng không chứng minh dữ liệu được thu thập đầy đủ. Cần kết hợp hash với thông tin nguồn, người thu thập, thời điểm và quy trình bảo quản.

### 13.4. Phân biệt evidence kiểm toán và evidence pháp chứng

Bằng chứng phục vụ kiểm toán thường tập trung chứng minh kiểm soát, phạm vi và hoạt động trong kỳ. Bằng chứng pháp chứng có thể cần quy trình bảo toàn nghiêm ngặt hơn để phục vụ điều tra hoặc thủ tục pháp lý. Khi có khả năng liên quan đến điều tra, cần phối hợp với nhóm pháp chứng và pháp chế trước khi thực hiện thao tác có thể làm thay đổi dữ liệu.

## 14. Bảo vệ dữ liệu trong evidence

Bằng chứng GRC có thể chứa thông tin nhạy cảm như danh tính, dữ liệu khách hàng, cấu hình, địa chỉ mạng, lỗ hổng, thông tin hợp đồng hoặc nội dung điều tra.

### 14.1. Phân loại evidence

Áp dụng chính sách phân loại dữ liệu của tổ chức cho kho evidence. Không mặc định mọi bằng chứng đều là nội bộ hoặc có thể chia sẻ rộng rãi.

### 14.2. Giới hạn quyền truy cập

Chỉ người có nhiệm vụ mới được xem, tải, sửa hoặc chia sẻ bằng chứng. Quyền sửa metadata và quyền thay đổi nội dung nên được phân biệt. Với hồ sơ nhạy cảm, dùng xác thực mạnh, log truy cập và rà soát quyền.

### 14.3. Che dữ liệu và giảm thiểu

Có thể che tên, địa chỉ, mã định danh hoặc nội dung không cần thiết trước khi chia sẻ cho người đánh giá. Bản đã che cần giữ đủ thông tin để kiểm tra nhận định và phải được liên kết với bản gốc có kiểm soát.

### 14.4. Không thu thập bí mật xác thực

Không đưa mật khẩu, token, private key hoặc bí mật tương tự vào evidence package. Nếu cần chứng minh cơ chế bảo vệ bí mật, dùng cấu hình, metadata hoặc kết quả kiểm tra đã được làm sạch.

### 14.5. Lưu giữ và tiêu hủy

Thời hạn lưu evidence cần theo chính sách, hợp đồng, nghĩa vụ pháp lý và nhu cầu kiểm toán/điều tra. Khi hết thời hạn, tiêu hủy theo quy trình có xác minh; xem xét cả bản sao, bản xuất và kho của nhà cung cấp.

## 15. Quản lý bằng chứng thiếu hoặc không đạt

Không phải mọi yêu cầu evidence đều được đáp ứng ngay. Cần phân loại vấn đề và xử lý minh bạch.

### 15.1. Các trường hợp thường gặp

- Không có tài liệu hoặc log cho kỳ đánh giá.
- Có tài liệu nhưng không có phê duyệt.
- Bằng chứng sai môi trường hoặc sai pháp nhân.
- Bằng chứng không bao phủ toàn bộ kỳ.
- Báo cáo không thể xác định bộ lọc hoặc tổng thể.
- File bị lỗi, thiếu trang hoặc không đọc được.
- Hai nguồn cung cấp thông tin mâu thuẫn.
- Bằng chứng được tạo sau sự kiện nhưng trình bày như thể đã tồn tại trước đó.
- Nhà cung cấp không cung cấp được hồ sơ theo cam kết.
- Bằng chứng chứa dữ liệu nhạy cảm vượt quá phạm vi yêu cầu.

### 15.2. Phân loại khoảng trống evidence

| Loại | Ý nghĩa | Hướng xử lý |
|---|---|---|
| Missing evidence | Không có bằng chứng cần thiết | Xác định kiểm soát có thực hiện không và nguồn thay thế |
| Insufficient evidence | Có bằng chứng nhưng không đủ để kết luận | Yêu cầu bổ sung hoặc kiểm tra lại |
| Stale evidence | Bằng chứng lỗi thời hoặc ngoài kỳ | Lấy bản đúng kỳ hoặc đánh giá giới hạn |
| Scope mismatch | Không đúng hệ thống, pháp nhân hoặc môi trường | Xác định đúng phạm vi và thu thập lại |
| Integrity concern | Có dấu hiệu bị thay đổi hoặc không xác thực | Bảo toàn, xác minh nguồn và chuyển cấp |
| Inconsistent evidence | Nguồn mâu thuẫn | Đối chiếu, điều tra nguyên nhân và ghi kết quả |
| Access restriction | Không được phép truy cập nguồn | Tìm cơ chế cung cấp an toàn hoặc ghi nhận giới hạn |

### 15.3. Không tạo bằng chứng hồi tố

Nếu hoạt động kiểm soát đã không được thực hiện, không được tạo biên bản giả hoặc sửa ngày để làm như hoạt động đã diễn ra. Có thể thực hiện kiểm soát hiện tại, ghi nhận sai lệch của kỳ trước, đánh giá tác động và lập kế hoạch khắc phục. Bằng chứng được tạo sau phải thể hiện đúng thời điểm.

### 15.4. Sử dụng bằng chứng thay thế

Khi nguồn chính không còn, có thể xem xét log hệ thống, ticket, xác nhận độc lập hoặc dữ liệu liên quan khác. Cần đánh giá bằng chứng thay thế có đủ tin cậy và bao phủ nhận định không. Ghi rõ đây là bằng chứng thay thế và giới hạn của nó.

## 16. Thu thập evidence cho các nhóm kiểm soát GRC

### 16.1. Governance và chính sách

Evidence có thể gồm:

- Chính sách và tiêu chuẩn có mã, phiên bản và phê duyệt.
- Biên bản hoặc quyết định phê duyệt.
- Danh sách đối tượng áp dụng và xác nhận truyền thông.
- Hồ sơ rà soát định kỳ.
- Lịch sử thay đổi và lý do.

Cần xác minh chính sách có hiệu lực trong kỳ, được truyền đạt đến đúng đối tượng và có cơ chế thực thi. Một file PDF có chữ ký không tự chứng minh nhân viên đã được thông báo hoặc quy trình đã được triển khai.

### 16.2. Asset ownership và data governance

Evidence có thể gồm danh mục tài sản, chủ sở hữu, phân loại dữ liệu, luồng dữ liệu, phê duyệt chia sẻ và hồ sơ rà soát. Cần kiểm tra phạm vi danh mục, ngày cập nhật và tài sản mới/chưa đăng ký.

### 16.3. Risk assessment và risk treatment

Evidence có thể gồm phương pháp đánh giá, kịch bản rủi ro, căn cứ chấm điểm, quyết định xử lý, kế hoạch hành động, phê duyệt chấp nhận rủi ro và bằng chứng kiểm soát bù đắp.

### 16.4. IAM và SoD

Evidence có thể gồm danh sách quyền hiệu lực, ticket cấp quyền, phê duyệt, access review, log thu hồi, ma trận xung đột và hồ sơ ngoại lệ. Cần xem cả tài khoản dịch vụ, quyền kế thừa, tài khoản khẩn cấp và quyền nhà cung cấp.

### 16.5. Change governance

Evidence có thể gồm yêu cầu thay đổi, phân loại rủi ro, đánh giá tác động, phê duyệt, kết quả kiểm thử, kế hoạch rollback, log triển khai và hậu kiểm. Với thay đổi khẩn cấp, cần có lý do, phê duyệt theo quy trình và rà soát sau thực hiện.

### 16.6. Incident governance

Evidence có thể gồm mã sự cố, phân cấp, chỉ định Incident Commander, SITREP, nhật ký quyết định, bằng chứng kỹ thuật, thông báo, bàn giao, tiêu chí kết thúc và post-incident review. Cần phân biệt thông tin đã xác minh với giả thuyết.

### 16.7. Resilience và continuity

Evidence có thể gồm BIA, MTPD, RTO, RPO, MBCO, kế hoạch liên tục, sơ đồ phụ thuộc, kết quả backup, restore test, DR exercise và hành động sau diễn tập. Một báo cáo backup thành công không thay thế bằng chứng phục hồi đã được kiểm thử.

### 16.8. Third-party governance

Evidence có thể gồm hồ sơ thẩm định, hợp đồng, phụ lục bảo mật, danh sách subprocessor, báo cáo assurance, kết quả đánh giá định kỳ, sự cố nhà cung cấp và hồ sơ thoát dịch vụ. Cần kiểm tra phạm vi báo cáo có bao phủ đúng dịch vụ và kỳ hay không.

### 16.9. Compliance mapping

Evidence có thể gồm nguồn yêu cầu, điều khoản, diễn giải nghĩa vụ, control catalog, ma trận mapping, kết quả đánh giá, ngoại lệ và bằng chứng vận hành. Không dùng số lượng mapping làm bằng chứng duy nhất cho kết luận tuân thủ.

## 17. Làm việc với người cung cấp evidence

Thu thập evidence là hoạt động phối hợp. Yêu cầu không rõ hoặc thiếu bối cảnh có thể làm tăng thời gian và tạo ra hồ sơ không phù hợp.

### 17.1. Nêu rõ mục đích

Giải thích bằng chứng được yêu cầu để xác minh tiêu chí nào, kỳ nào và phạm vi nào. Người cung cấp cần biết thông tin được sử dụng và ai có quyền truy cập.

### 17.2. Cung cấp mẫu và ví dụ

Với yêu cầu lặp lại, dùng mẫu ERL, quy tắc đặt tên, metadata và ví dụ định dạng. Mẫu cần đủ linh hoạt để phù hợp nguồn khác nhau nhưng giữ các trường bắt buộc.

### 17.3. Thống nhất kênh gửi

Dùng kho được phê duyệt có quyền truy cập, versioning và log. Tránh gửi hồ sơ nhạy cảm qua email cá nhân hoặc ứng dụng không được quản lý.

### 17.4. Theo dõi và nhắc hạn

Ghi nhận thời hạn, trạng thái và người chịu trách nhiệm. Khi chậm, xác định nguyên nhân: chưa rõ yêu cầu, không có quyền truy cập, nguồn dữ liệu thiếu hoặc kiểm soát chưa thực hiện.

### 17.5. Xử lý bất đồng

Nếu người cung cấp không đồng ý với cách hiểu hoặc yêu cầu, trao đổi tiêu chí và căn cứ. Không gây áp lực để người cung cấp thay đổi nội dung bằng chứng. Nếu bất đồng về tính áp dụng hoặc phạm vi, chuyển đến người có thẩm quyền xác nhận.

## 18. Tự động hóa thu thập evidence

Tự động hóa giúp giảm thao tác thủ công, tăng tần suất và cải thiện khả năng theo dõi. Tuy nhiên, cần quản lý nguồn, quyền truy cập, chất lượng dữ liệu và các quyết định của con người.

### 18.1. Các hoạt động có thể tự động hóa

- Tạo yêu cầu evidence theo lịch.
- Kết nối API để lấy báo cáo quyền, thay đổi hoặc trạng thái sao lưu.
- Thu thập log và metadata từ hệ thống nguồn.
- Kiểm tra file thiếu trường, thiếu kỳ hoặc sai định dạng.
- Gán mã, đặt tên và cập nhật Evidence Register.
- Nhắc người cung cấp và người xác minh khi gần đến hạn.
- Phát hiện bằng chứng hết hiệu lực hoặc phiên bản mới.
- Tạo dashboard trạng thái evidence theo kiểm soát.
- Tạo bản trích xuất đã che dữ liệu theo quy tắc được phê duyệt.

### 18.2. Workflow tự động hóa tham khảo

~~~mermaid
flowchart TD
    A[Lịch đánh giá hoặc sự kiện kích hoạt] --> B[Tạo evidence request]
    B --> C[Định tuyến đến source owner]
    C --> D[Thu thập qua API / upload có kiểm soát]
    D --> E[Kiểm tra schema, kỳ và phạm vi]
    E --> F[Ghi metadata, ID và hash]
    F --> G[Đưa vào hàng đợi xác minh]
    G --> H{Reviewer chấp nhận?}
    H -->|Không| I[Yêu cầu bổ sung / ghi giới hạn]
    I --> D
    H -->|Có| J[Liên kết assessment và control]
    J --> K[Phê duyệt evidence package]
    K --> L[Lưu giữ, báo cáo và theo dõi]
~~~

### 18.3. Human-in-the-loop

Hệ thống có thể xác nhận file đã nhận, kiểm tra cấu trúc và so khớp mã. Người có thẩm quyền vẫn cần xác nhận tính liên quan, phạm vi, kết luận và việc chấp nhận ngoại lệ. Không nên để công cụ tự đánh dấu kiểm soát “hiệu quả” chỉ vì đã nhận được file.

### 18.4. Quản lý quyền của tích hợp

Tài khoản hoặc service principal dùng để thu thập cần có quyền tối thiểu, phạm vi API rõ, bí mật được bảo vệ và luân chuyển. Log phải ghi nhận lần truy cập, dữ liệu lấy, lỗi và người chịu trách nhiệm. Không cấp quyền quản trị toàn cục chỉ để đơn giản hóa việc thu thập.

### 18.5. Kiểm tra chất lượng tự động

Các quy tắc tự động có thể kiểm tra:

- Có đúng mã yêu cầu và kiểm soát không?
- Có đúng kỳ và phạm vi không?
- Có đủ trường bắt buộc không?
- File có đọc được và đúng định dạng không?
- Có phiên bản trùng hoặc cũ hơn không?
- Hash có thay đổi sau khi đăng ký không?
- Người cung cấp có thuộc nguồn được phép không?

Các kiểm tra này không thay thế việc đánh giá nội dung và ngữ cảnh.

## 19. Evidence package phục vụ đánh giá

Evidence package là tập hợp có cấu trúc gồm bằng chứng, metadata, liên kết và ghi chú cần thiết để người đánh giá kiểm tra một kiểm soát hoặc một nhóm yêu cầu.

### 19.1. Cấu trúc package

~~~text
EVIDENCE-PACKAGE/
  README.md
  scope-and-period.md
  evidence-register.csv
  requirements/
    obligation-list.csv
  controls/
    control-catalog.csv
  evidence/
    EV-IAM-004/
      original/
      working-copy/
      metadata.yml
      validation-notes.md
    EV-CHG-021/
      original/
      metadata.yml
      validation-notes.md
  assessments/
    control-assessment.csv
  findings/
    gap-register.csv
  approvals/
    package-approval.pdf
~~~

Đây là cấu trúc logic minh họa. Tổ chức có thể dùng nền tảng GRC hoặc kho tài liệu khác nếu hỗ trợ phân quyền, versioning, log và liên kết.

### 19.2. README của package

README nên mô tả:

- Mục đích và phạm vi package.
- Pháp nhân, hệ thống, dịch vụ và kỳ đánh giá.
- Phiên bản danh sách yêu cầu và kiểm soát.
- Cách đọc mã evidence.
- Nguồn và trạng thái xác minh.
- Các giới hạn, ngoại lệ và bằng chứng chưa có.
- Người liên hệ và ngày cập nhật.

### 19.3. Tách bản gốc và bản làm việc

Bản gốc giữ nguyên nội dung nhận từ nguồn. Bản làm việc có thể được lọc, chuyển định dạng hoặc che dữ liệu. Cần ghi rõ quan hệ giữa hai bản, người thực hiện và thao tác đã làm.

### 19.4. Liên kết đến kết luận

Mỗi kết luận assessment cần trỏ đến Evidence ID cụ thể. Nếu kết luận dựa trên nhiều bằng chứng, ghi vai trò từng bằng chứng và cách chúng hỗ trợ nhận định. Nếu có bằng chứng mâu thuẫn, ghi rõ cách xử lý.

## 20. Ví dụ thực hành: thu thập evidence cho access review

### 20.1. Yêu cầu

Kiểm soát CTRL-IAM-03 quy định chủ sở hữu ứng dụng phải rà soát quyền truy cập nhạy cảm theo chu kỳ được phê duyệt, xác nhận từng quyền còn phù hợp và theo dõi thu hồi quyền không còn cần thiết.

Phạm vi ví dụ là hệ thống CRM production trong quý IV. Người đánh giá cần xác minh:

1. Tổng thể người dùng và quyền nhạy cảm có được xác định đầy đủ không?
2. Người có thẩm quyền đã thực hiện rà soát trong kỳ chưa?
3. Quyết định giữ hoặc thu hồi có được ghi nhận không?
4. Quyền bị yêu cầu thu hồi đã thực sự bị thu hồi chưa?
5. Ngoại lệ có chủ sở hữu, lý do và thời hạn không?

### 20.2. Lập ERL

| Request ID | Evidence cần lấy | Nguồn | Người cung cấp |
|---|---|---|---|
| ERL-01 | Danh sách tài khoản và quyền hiệu lực tại thời điểm rà soát | IAM/CRM | IAM owner |
| ERL-02 | Định nghĩa quyền nhạy cảm và phạm vi ứng dụng | Control catalog/CRM | Application owner |
| ERL-03 | Hồ sơ access review, người rà soát và ngày hoàn tất | IGA | Application owner |
| ERL-04 | Danh sách quyết định thu hồi và lý do | IGA | Reviewer |
| ERL-05 | Ticket và log chứng minh quyền đã thu hồi | ITSM/IAM | IAM operations |
| ERL-06 | Ngoại lệ đang còn hiệu lực và phê duyệt | GRC | Risk owner |

### 20.3. Thu thập

Người thu thập yêu cầu báo cáo quyền hiệu lực từ IAM với bộ lọc rõ ràng: tenant CRM production, nhóm quyền nhạy cảm, ngày chụp dữ liệu và cách tính quyền kế thừa. Hồ sơ access review được lấy từ IGA, bao gồm danh tính người rà soát, thời điểm, quyết định và ghi chú. Ticket thu hồi được lấy từ ITSM và đối chiếu với trạng thái quyền sau xử lý.

### 20.4. Xác minh

Người đánh giá kiểm tra tổng thể quyền có bao gồm tài khoản dịch vụ và tài khoản quản trị không. Sau đó chọn mẫu các quyết định thu hồi để đối chiếu:

- Quyết định thu hồi trong access review.
- Ticket được giao cho IAM operations.
- Phê duyệt hoặc xác nhận cần thiết.
- Log thực hiện thay đổi.
- Báo cáo quyền hiệu lực sau thay đổi.

Nếu ticket đã đóng nhưng quyền vẫn còn, bằng chứng không hỗ trợ kết luận rằng quyền đã được thu hồi. Cần mở làm rõ, xác định nguyên nhân và đánh giá ảnh hưởng.

### 20.5. Kết luận minh họa

Giả sử hồ sơ cho thấy access review đã được thực hiện đúng kỳ, nhưng hai quyền bị yêu cầu thu hồi chưa có log xác nhận và vẫn xuất hiện trong báo cáo quyền hiệu lực. Kết luận phù hợp là kiểm soát đã được thực hiện nhưng việc xử lý sau rà soát chưa hoàn tất; không thể kết luận kiểm soát vận hành đầy đủ. Cần ghi nhận khoảng trống, đánh giá mức độ quyền, giao chủ sở hữu xử lý và xác minh lại.

### 20.6. Evidence Register minh họa

| Evidence ID | Mô tả | Nguồn | Kiểm tra | Kết quả |
|---|---|---|---|---|
| EV-CRM-01 | Danh sách quyền hiệu lực | IAM | Phạm vi, quyền kế thừa, thời điểm | Accepted |
| EV-CRM-02 | Hồ sơ access review | IGA | Người rà soát, ngày, quyết định | Accepted |
| EV-CRM-03 | Ticket thu hồi | ITSM | Liên kết quyết định và người thực hiện | Accepted with limitation |
| EV-CRM-04 | Log quyền sau thu hồi | IAM | Trạng thái quyền thực tế | Gap identified |
| EV-CRM-05 | Danh sách ngoại lệ | GRC | Chủ sở hữu, phê duyệt, ngày hết hạn | Accepted |

## 21. Ví dụ thực hành: evidence cho kiểm thử phục hồi

### 21.1. Yêu cầu

Kiểm soát CTRL-BCP-02 yêu cầu dịch vụ trọng yếu được kiểm thử phục hồi theo kế hoạch và kết quả được đánh giá so với RTO/RPO đã phê duyệt.

### 21.2. Bằng chứng cần thu thập

- BIA và mục tiêu RTO/RPO/MBCO có phê duyệt.
- Kế hoạch kiểm thử và kịch bản.
- Phạm vi hệ thống, dữ liệu và phụ thuộc.
- Phê duyệt cửa sổ kiểm thử và phương án quay lui.
- Log backup/restore và thời gian thực tế.
- Kết quả xác minh tính toàn vẹn dữ liệu.
- Xác nhận của chủ sở hữu nghiệp vụ.
- Sai lệch, phát hiện và hành động khắc phục.

### 21.3. Kiểm tra chất lượng

Người đánh giá cần xác định cuộc kiểm thử có bao phủ dịch vụ đầu cuối hay chỉ một máy chủ. Nếu CRM phụ thuộc IAM, DNS và cổng tích hợp, việc phục hồi riêng cơ sở dữ liệu không chứng minh toàn bộ dịch vụ đã phục hồi.

So sánh thời gian thực tế với RTO, dữ liệu mất với RPO và chức năng duy trì với MBCO. Nếu báo cáo ghi “thành công” nhưng không có thời gian hoặc kiểm tra dữ liệu, bằng chứng chưa đủ để kết luận đạt mục tiêu.

## 22. Làm việc với bằng chứng của nhà cung cấp

Nhà cung cấp có thể cung cấp chứng nhận, báo cáo assurance, kết quả kiểm thử, chính sách hoặc thư xác nhận. Cần kiểm tra:

- Đơn vị phát hành và tính xác thực.
- Dịch vụ, pháp nhân và địa điểm được bao phủ.
- Kỳ báo cáo và ngày hiệu lực.
- Tiêu chí hoặc khuôn khổ được đánh giá.
- Ngoại lệ, phát hiện và ý kiến của bên đánh giá.
- Kiểm soát mà khách hàng phải tự thực hiện.
- Subprocessor và các phụ thuộc chưa được bao phủ.
- Khả năng áp dụng cho dịch vụ mà tổ chức đang sử dụng.

Một báo cáo có thể có ý kiến phù hợp nhưng chỉ bao phủ một trung tâm dữ liệu hoặc một dịch vụ. Tổ chức cần đối chiếu với phạm vi hợp đồng và kiến trúc thực tế. Nếu còn phần không được bao phủ, cần lấy bằng chứng bổ sung hoặc ghi nhận rủi ro.

## 23. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Evidence requester | Xác định câu hỏi, tiêu chí, phạm vi và thời hạn |
| Evidence provider/source owner | Cung cấp bản ghi chính xác từ nguồn có thẩm quyền và giải thích giới hạn |
| Control owner | Xác nhận mục đích, phạm vi và cách kiểm soát vận hành |
| Evidence collector | Thu thập, ghi metadata, lưu bản gốc và cập nhật register |
| Reviewer/assessor | Kiểm tra tính phù hợp, đầy đủ, chính xác và đưa ra nhận định |
| GRC program owner | Quản lý phương pháp, mẫu, kho và báo cáo |
| Legal/Privacy | Hướng dẫn xử lý dữ liệu nhạy cảm, nghĩa vụ và bảo toàn hồ sơ |
| Information security | Xác định yêu cầu bảo vệ và hỗ trợ kiểm tra nguồn kỹ thuật |
| Records manager | Quản lý lưu giữ, truy xuất và tiêu hủy hồ sơ |
| Internal audit | Đánh giá độc lập theo phạm vi kiểm toán |

Trong hoạt động đánh giá, người cung cấp bằng chứng không nên tự quyết định kết luận về hiệu lực của kiểm soát mà họ vận hành. Người đánh giá cần giữ tính độc lập phù hợp và ghi nhận xung đột lợi ích nếu có.

## 24. Chỉ số theo dõi quy trình evidence

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Tỷ lệ evidence nhận đúng hạn | Khả năng phối hợp và chuẩn bị | Phân tích theo nguồn và nhóm kiểm soát |
| Tỷ lệ evidence được chấp nhận lần đầu | Chất lượng yêu cầu và dữ liệu cung cấp | Cần định nghĩa rõ tiêu chí chấp nhận |
| Tỷ lệ yêu cầu phải bổ sung | Mức độ rõ ràng và đầy đủ | Phân tích nguyên nhân thiếu |
| Thời gian từ yêu cầu đến chấp nhận | Hiệu quả chu trình thu thập | Tách thời gian chờ và thời gian xác minh |
| Tỷ lệ evidence có metadata đầy đủ | Khả năng truy xuất | Kiểm tra cả nguồn, kỳ, phạm vi và người cung cấp |
| Tỷ lệ evidence lỗi thời | Chất lượng duy trì | Theo dõi kỳ và ngày hiệu lực |
| Tỷ lệ bằng chứng có nguồn tự động | Mức độ tự động hóa | Không đồng nghĩa bằng chứng đáng tin hơn nếu chưa kiểm tra |
| Số phát hiện do thiếu bằng chứng | Khoảng trống chứng minh | Phân biệt thiếu hoạt động và thiếu hồ sơ |
| Tỷ lệ evidence được truy xuất thành công | Khả năng phục vụ đánh giá | Kiểm tra quyền và tính sẵn sàng của kho |
| Số sự kiện vi phạm quyền truy cập kho evidence | Hiệu lực bảo vệ hồ sơ | Theo dõi điều tra và xử lý |

Chỉ số cần có định nghĩa, nguồn dữ liệu, kỳ đo, chủ sở hữu và ngưỡng hành động. Không nên tối ưu tỷ lệ nhận lần đầu bằng cách hạ thấp tiêu chí chất lượng.

## 25. Hồ sơ cần bàn giao

Kết thúc một đợt thu thập, người phụ trách nên bàn giao:

- Evidence Request List đã cập nhật trạng thái.
- Evidence Register với mã và metadata đầy đủ.
- Evidence package có cấu trúc.
- Danh sách bằng chứng bị thiếu, bị từ chối hoặc có giới hạn.
- Kết quả kiểm tra chất lượng và toàn vẹn.
- Hồ sơ lấy mẫu và phương pháp kiểm tra.
- Nhật ký chuyển giao hoặc chain of custody khi áp dụng.
- Liên kết giữa evidence, requirement, control và assessment.
- Danh sách phát hiện và hành động cần xử lý.
- Xác nhận phê duyệt package và người chịu trách nhiệm lưu giữ.

Bàn giao cần nêu rõ điều gì đã được xác minh, điều gì chưa đủ bằng chứng và giới hạn nào ảnh hưởng đến kết luận. Không nên chỉ gửi một thư mục tệp mà không có register hoặc hướng dẫn truy xuất.

## 26. Bài tập thực hành tổng hợp

### 26.1. Tình huống

Một doanh nghiệp có dịch vụ CRM dùng chung cho ba đơn vị kinh doanh. Trong kỳ đánh giá, doanh nghiệp cần chứng minh bốn nhóm kiểm soát:

1. Quyền truy cập nhạy cảm được phê duyệt và rà soát.
2. Thay đổi cấu hình sản xuất được đánh giá và phê duyệt.
3. Nhật ký quản trị được thu thập và bảo vệ.
4. Dịch vụ có khả năng phục hồi theo mục tiêu đã phê duyệt.

Nguồn dữ liệu gồm IAM, ITSM, SIEM, nền tảng backup, kho tài liệu và nhà cung cấp CRM. Một số hồ sơ có thể chứa dữ liệu khách hàng và thông tin kỹ thuật nhạy cảm. Có một yêu cầu cấp quyền khẩn cấp, một thay đổi khẩn cấp và một lần kiểm thử phục hồi chưa đạt RTO.

### 26.2. Nhiệm vụ

1. Xác định phạm vi đánh giá, kỳ, pháp nhân và môi trường.
2. Xây dựng ít nhất 12 dòng Evidence Request List, bao phủ bốn nhóm kiểm soát.
3. Xác định nguồn có thẩm quyền, người cung cấp và người xác minh cho từng yêu cầu.
4. Thiết kế Evidence Register với metadata và trạng thái.
5. Chỉ ra bằng chứng nào là design, implementation và operating.
6. Đề xuất phương pháp lấy mẫu cho yêu cầu cấp quyền và thay đổi.
7. Thiết kế bước kiểm tra tính đầy đủ, chính xác, kịp thời và toàn vẹn.
8. Nêu cách bảo vệ dữ liệu khách hàng và thông tin kỹ thuật trong package.
9. Xử lý ba trường hợp ngoại lệ: quyền khẩn cấp, thay đổi khẩn cấp và kiểm thử phục hồi không đạt RTO.
10. Viết nhận định sơ bộ dựa trên bằng chứng, nêu rõ giới hạn và hành động cần tiếp theo.

### 26.3. Sản phẩm đầu ra

Người học cần nộp:

- Phạm vi và tiêu chí đánh giá.
- Evidence Request List.
- Evidence Register.
- Cấu trúc evidence package.
- Biên bản kiểm tra chất lượng.
- Bảng mẫu và kết quả đối chiếu.
- Danh sách thiếu sót/giới hạn.
- Nhận định kiểm soát và đề xuất hành động.
- Danh sách bằng chứng cần bảo toàn đặc biệt.

### 26.4. Gợi ý xử lý tình huống

Quyền khẩn cấp cần có lý do, người phê duyệt theo cơ chế khẩn cấp, thời hạn và hậu kiểm; không chỉ dùng ticket để chứng minh đã tuân thủ. Thay đổi khẩn cấp cần có log thực hiện, lý do, phê duyệt và rà soát sau triển khai. Kiểm thử phục hồi không đạt RTO là bằng chứng về khoảng trống năng lực, không nên loại khỏi package hoặc thay đổi báo cáo để thể hiện thành công. Cần ghi kết quả thực tế, tác động, biện pháp tạm thời, người chấp nhận rủi ro và kế hoạch khắc phục.

## 27. Tiêu chí tự đánh giá sản phẩm

| Tiêu chí | Đạt khi |
|---|---|
| Phạm vi | Nêu rõ pháp nhân, hệ thống, môi trường, kỳ và nhóm kiểm soát |
| ERL | Mỗi yêu cầu có câu hỏi, tiêu chí, nguồn, người cung cấp và hạn |
| Evidence Register | Mỗi bằng chứng có mã, metadata, trạng thái và liên kết |
| Chất lượng | Có kiểm tra liên quan, đầy đủ, chính xác, kịp thời và toàn vẹn |
| Phương pháp lấy mẫu | Có tổng thể, cách chọn, kích thước và giới hạn suy rộng |
| Bảo vệ dữ liệu | Có phân loại, phân quyền, che dữ liệu và lưu giữ |
| Ngoại lệ | Ghi đúng thời điểm, thẩm quyền, rủi ro và hậu kiểm |
| Kết luận | Không vượt quá những gì evidence chứng minh |
| Truy xuất | Người khác có thể tìm nguồn, tái kiểm tra và hiểu cách kết luận |
| Bàn giao | Có package, danh sách thiếu sót, người chịu trách nhiệm và bước tiếp theo |

## 28. Những sai lầm thường gặp

- **Thu thập tài liệu trước khi xác định câu hỏi:** nhận nhiều tệp nhưng không biết chúng chứng minh điều gì.
- **Chỉ dùng chính sách làm bằng chứng:** không chứng minh triển khai hoặc vận hành.
- **Không ghi kỳ và phạm vi:** dùng dữ liệu sai môi trường hoặc ngoài thời gian đánh giá.
- **Tin vào ảnh chụp màn hình đơn lẻ:** không xác minh nguồn, bộ lọc và tính đầy đủ.
- **Dùng báo cáo tổng hợp không rõ cách tạo:** không thể tái thực hiện hoặc kiểm tra dữ liệu đầu vào.
- **Không phân biệt Received và Accepted:** coi việc nhận file là đã xác minh.
- **Để người cung cấp tự chọn mẫu:** có nguy cơ thiên lệch và bỏ sót ngoại lệ.
- **Sửa bằng chứng gốc:** làm mất khả năng xác minh và tính toàn vẹn.
- **Tạo hồ sơ hồi tố:** trình bày sai thời điểm hoặc che giấu hoạt động chưa thực hiện.
- **Không quản lý bản sao:** không biết bản nào là nguồn, bản nào đã được che hoặc chuyển đổi.
- **Thu thập quá nhiều dữ liệu nhạy cảm:** tăng rủi ro và không phù hợp nguyên tắc tối thiểu.
- **Bỏ qua chain of custody:** không thể tái dựng quá trình chuyển giao bằng chứng quan trọng.
- **Không ghi giới hạn:** kết luận có vẻ chắc chắn hơn mức evidence hỗ trợ.
- **Không theo dõi thiếu sót:** yêu cầu bổ sung bị bỏ quên và ảnh hưởng tiến độ đánh giá.
- **Tự động hóa mà không xác minh:** file được đồng bộ thành công nhưng nội dung có thể sai hoặc thiếu phạm vi.

## 29. Kết luận

Thu thập evidence là quá trình có kế hoạch nhằm tạo ra hồ sơ đáng tin cậy để kiểm tra yêu cầu, kiểm soát, rủi ro và quyết định GRC. Người thu thập cần bắt đầu từ câu hỏi và tiêu chí đánh giá, xác định đúng phạm vi, nguồn có thẩm quyền, người cung cấp và phương pháp lấy. Mỗi bằng chứng phải có metadata, được kiểm tra về tính liên quan, đầy đủ, chính xác, kịp thời, xác thực, toàn vẹn và khả năng truy xuất. Bản gốc cần được bảo vệ; bản làm việc và bản chia sẻ phải có quan hệ rõ ràng; bằng chứng thiếu hoặc mâu thuẫn cần được ghi nhận minh bạch. Khi ERL, Evidence Register, evidence package và quy trình xác minh được vận hành nhất quán, tổ chức có thể hỗ trợ đánh giá độc lập, ra quyết định có căn cứ và duy trì hồ sơ phục vụ kiểm toán.
