# Chuẩn hóa workflow

Chuẩn hóa workflow là việc thiết kế và thống nhất cách một công việc đi từ lúc phát sinh đến khi hoàn tất, bao gồm điểm bắt đầu, thông tin đầu vào, các bước xử lý, vai trò, quyết định, kiểm soát, trạng thái, thời hạn và bằng chứng. Trong quản trị rủi ro an toàn thông tin, workflow chuẩn giúp các đơn vị xử lý những công việc như đánh giá rủi ro, phê duyệt ngoại lệ, thay đổi chính sách, rà soát quyền truy cập và quản lý nhà cung cấp theo cách nhất quán, có thể theo dõi và kiểm tra.

Workflow không chỉ là sơ đồ các ô nối với nhau. Nó mô tả cách công việc thực sự được thực hiện và cách quyết định được đưa ra. Một workflow tốt giúp người tham gia biết khi nào cần hành động, cần thông tin gì, ai có quyền quyết định, điều kiện nào cho phép chuyển bước và phải lưu bằng chứng nào. Chuẩn hóa giúp giảm cách làm tùy tiện giữa các nhóm, hạn chế bỏ sót kiểm soát và tạo dữ liệu đáng tin cậy cho quản trị.

Trong module **SECURITY_GOVERNANCE_RISK**, workflow là cầu nối giữa chính sách, vai trò và quản trị rủi ro: từ nhận diện tài sản, đánh giá khả năng và tác động, so sánh với khẩu vị rủi ro, lựa chọn biện pháp ứng phó đến theo dõi rủi ro còn lại. Chuẩn hóa các luồng công việc này giúp doanh nghiệp thực hiện chính sách nhất quán, phân định trách nhiệm và tạo hồ sơ phục vụ quyết định, kiểm toán.

## 1. Workflow là gì và vì sao cần chuẩn hóa?

Workflow (luồng công việc) là chuỗi hoạt động và quyết định có thứ tự nhằm tạo ra một kết quả xác định. Một workflow thường có điểm kích hoạt, người yêu cầu, dữ liệu đầu vào, các bước xử lý, điểm kiểm soát, nhánh quyết định, người phê duyệt, đầu ra, thời hạn và hồ sơ.

Trong thực tế, một công việc có thể được xử lý qua email, bảng tính, hệ thống ticket, cuộc họp hoặc trao đổi trực tiếp. Nếu không có cách làm thống nhất, cùng một loại yêu cầu có thể được xử lý khác nhau tùy người nhận: có nơi đánh giá rủi ro trước khi phê duyệt, có nơi làm sau; có nơi ghi nhận ngoại lệ, có nơi chỉ trao đổi miệng; có nơi lưu bằng chứng, có nơi không thể truy xuất quyết định.

Chuẩn hóa workflow giúp:

- **Nhất quán:** các đơn vị thực hiện cùng một loại công việc theo các bước và tiêu chí chung.
- **Rõ trách nhiệm:** biết ai tiếp nhận, ai thực hiện, ai rà soát, ai phê duyệt và ai theo dõi.
- **Kiểm soát rủi ro:** đặt điểm kiểm soát tại nơi có thể ngăn quyết định thiếu thông tin hoặc vượt thẩm quyền.
- **Tăng khả năng truy vết:** lưu trạng thái, thời điểm, người thao tác, quyết định và bằng chứng.
- **Rút ngắn thời gian xử lý:** giảm yêu cầu bổ sung nhiều lần, bàn giao sai nơi và chờ phê duyệt không rõ đầu mối.
- **Hỗ trợ đo lường:** tạo dữ liệu về khối lượng, thời gian, tồn đọng, sai lệch và hiệu quả kiểm soát.
- **Tạo nền tảng tự động hóa:** giúp công cụ workflow thực hiện định tuyến, nhắc việc, kiểm tra điều kiện và ghi nhận lịch sử theo quy tắc.

Chuẩn hóa không có nghĩa là mọi tình huống đều phải đi qua một chuỗi bước cứng nhắc. Các trường hợp có mức rủi ro, tính khẩn cấp hoặc yêu cầu pháp lý khác nhau có thể cần nhánh xử lý khác nhau. Mục tiêu là thống nhất nguyên tắc và điểm kiểm soát, đồng thời cho phép xử lý ngoại lệ có căn cứ.

## 2. Phân biệt workflow, process, procedure và policy

Các thuật ngữ thường được dùng thay thế nhau trong giao tiếp, nhưng khi thiết kế quản trị cần làm rõ:

| Khái niệm | Trọng tâm | Câu hỏi chính | Ví dụ |
|---|---|---|---|
| Policy (chính sách) | Định hướng, nguyên tắc và yêu cầu quản trị | Tổ chức yêu cầu điều gì và vì sao? | Rủi ro an toàn thông tin phải được đánh giá trước khi đưa hệ thống trọng yếu vào vận hành |
| Process (quy trình nghiệp vụ) | Các hoạt động đầu cuối tạo ra kết quả | Những hoạt động nào cần diễn ra để đạt mục tiêu? | Quy trình quản trị rủi ro từ nhận diện đến theo dõi rủi ro còn lại |
| Workflow (luồng công việc) | Trình tự thực hiện, bàn giao, trạng thái và quyết định trong một trường hợp cụ thể | Yêu cầu đi qua những bước nào, ai xử lý tiếp theo? | Một yêu cầu đánh giá rủi ro được tiếp nhận, phân công, rà soát, phê duyệt và đóng |
| Procedure (quy trình thao tác) | Hướng dẫn thực hiện một hoạt động hoặc bước cụ thể | Người thực hiện phải làm thế nào? | Hướng dẫn lập hồ sơ đánh giá tác động và lưu bằng chứng |

Một process có thể gồm nhiều workflow. Ví dụ, quy trình quản trị rủi ro có thể sử dụng workflow đánh giá rủi ro mới, workflow xử lý rủi ro vượt khẩu vị, workflow chấp nhận rủi ro và workflow rà soát định kỳ. Mỗi workflow có thể được hỗ trợ bởi nhiều procedure, biểu mẫu và hướng dẫn.

Policy đặt ra yêu cầu và giới hạn. Workflow chuyển yêu cầu đó thành hoạt động, quyết định và bằng chứng. Nếu workflow cho phép bỏ qua một yêu cầu bắt buộc của policy, tổ chức cần sửa workflow hoặc xử lý thay đổi chính sách theo đúng thẩm quyền; không nên tự tạo một cách làm trái với yêu cầu đã phê duyệt.

## 3. Nguyên tắc chuẩn hóa workflow

### 3.1. Bắt đầu từ kết quả và rủi ro

Trước khi vẽ luồng, xác định kết quả cần đạt và rủi ro cần kiểm soát. Ví dụ, workflow phê duyệt ngoại lệ phải bảo đảm ngoại lệ có phạm vi, lý do, đánh giá rủi ro, biện pháp bù đắp, người phê duyệt và thời hạn. Nếu chỉ tối ưu số bước mà bỏ các điều kiện này, luồng có thể nhanh hơn nhưng làm suy yếu governance.

### 3.2. Đơn giản và dễ hiểu

Mỗi bước cần có mục đích, đầu vào, người thực hiện và đầu ra rõ ràng. Tránh tạo nhiều bước chỉ để chuyển trạng thái hoặc yêu cầu cùng một thông tin nhiều lần. Nếu một bước không tạo ra quyết định, kiểm soát hoặc đầu ra hữu ích, cần xem xét gộp hoặc loại bỏ.

### 3.3. Một chủ sở hữu cho mỗi quyết định

Mỗi hoạt động nên có người chịu trách nhiệm thực hiện và một vai trò chịu trách nhiệm cuối cùng. Với quyết định quan trọng như chấp nhận rủi ro hoặc phê duyệt ngoại lệ, phải xác định rõ người có thẩm quyền. Không để yêu cầu ở trạng thái chờ vì không biết ai là người quyết định.

### 3.4. Kiểm soát được đặt đúng điểm

Điểm kiểm soát cần xuất hiện trước khi một hành động tạo ra hậu quả khó đảo ngược. Ví dụ, đánh giá rủi ro và phê duyệt an toàn cần diễn ra trước khi đưa dịch vụ vào vận hành; xác minh quyền hạn cần diễn ra trước khi cấp quyền; kiểm tra điều kiện ngoại lệ cần hoàn tất trước khi cho phép tiếp tục hoạt động.

### 3.5. Tương xứng với mức rủi ro

Yêu cầu có mức rủi ro cao cần phân tích sâu hơn, cấp phê duyệt phù hợp hơn và bằng chứng đầy đủ hơn. Trường hợp đơn giản có thể dùng workflow rút gọn nếu tiêu chí rõ ràng và không bỏ qua nghĩa vụ hoặc kiểm soát bắt buộc.

### 3.6. Truy vết được từ đầu đến cuối

Mỗi yêu cầu cần có mã định danh, người yêu cầu, chủ sở hữu, trạng thái, thời điểm, quyết định, tài liệu liên quan và bằng chứng. Khi chuyển giao giữa các nhóm, lịch sử phải thể hiện ai đã xử lý và vì sao yêu cầu được chuyển bước.

### 3.7. Có nhánh ngoại lệ và escalation

Workflow cần quy định cách xử lý khi thiếu dữ liệu, quá hạn, không đồng ý, vượt thẩm quyền, có xung đột lợi ích hoặc xuất hiện sự cố khẩn cấp. Không nên giải quyết các tình huống này bằng thỏa thuận miệng ngoài luồng.

### 3.8. Đo lường và cải tiến

Workflow phải tạo dữ liệu đủ để đánh giá thời gian xử lý, số lần trả lại, tỷ lệ quá hạn, chất lượng bằng chứng, số quyết định bị mở lại và hiệu lực kiểm soát. Dữ liệu được dùng để cải tiến luồng, không chỉ để đánh giá hiệu suất cá nhân.

## 4. Các thành phần chuẩn của một workflow

Một workflow quản trị nên được mô tả bằng các thành phần thống nhất. Không phải luồng nào cũng cần nhiều trường, nhưng các thông tin cốt lõi phải có.

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Trigger (điểm kích hoạt) | Điều gì làm workflow bắt đầu? | Yêu cầu đánh giá rủi ro mới được gửi |
| Scope (phạm vi) | Đối tượng và trường hợp nào thuộc luồng? | Hệ thống xử lý dữ liệu khách hàng hoặc dịch vụ trọng yếu |
| Input (đầu vào) | Cần thông tin, hồ sơ nào để xử lý? | Mô tả hệ thống, tài sản, dữ liệu, chủ sở hữu và sơ đồ phụ thuộc |
| Activity (hoạt động) | Ai thực hiện công việc gì? | Phân tích khả năng, tác động và kiểm soát hiện có |
| Decision (điểm quyết định) | Điều kiện nào dẫn đến nhánh tiếp theo? | Rủi ro trong khẩu vị hay vượt ngưỡng? |
| Role (vai trò) | Ai thực hiện, rà soát, phê duyệt và được thông báo? | Chủ sở hữu rủi ro, CISO, lãnh đạo đơn vị |
| Control gate (cổng kiểm soát) | Điều kiện nào phải đạt trước khi tiếp tục? | Hồ sơ đủ, đánh giá hoàn tất và đúng thẩm quyền |
| State (trạng thái) | Yêu cầu đang ở giai đoạn nào? | Mới tạo, đang đánh giá, chờ phê duyệt, đang xử lý, hoàn tất |
| SLA/Time limit (thời hạn) | Khi nào phải xử lý hoặc escalation? | Thời hạn phản hồi theo mức độ ưu tiên |
| Output (đầu ra) | Kết quả nào được tạo ra? | Báo cáo rủi ro và quyết định xử lý |
| Evidence (bằng chứng) | Hồ sơ nào chứng minh hoạt động và quyết định? | Đánh giá, phê duyệt, nhật ký, biên bản |
| Exception (ngoại lệ) | Điều gì xảy ra khi không đáp ứng luồng chuẩn? | Thiếu dữ liệu, khẩn cấp hoặc cần gia hạn |
| Owner (chủ sở hữu) | Ai chịu trách nhiệm duy trì luồng và kết quả? | Chủ sở hữu workflow hoặc process owner |

### 4.1. Mô tả bước theo một mẫu thống nhất

Mỗi bước có thể được mô tả bằng mẫu:

```text
Mã bước:
Tên bước:
Mục tiêu:
Trigger/điều kiện vào:
Vai trò thực hiện:
Vai trò chịu trách nhiệm cuối cùng:
Đầu vào bắt buộc:
Hoạt động cần thực hiện:
Tiêu chí hoàn thành:
Đầu ra:
Bằng chứng cần lưu:
Thời hạn/SLA:
Điều kiện chuyển bước:
Nhánh lỗi/ngoại lệ/escalation:
```

Mẫu này giúp các workflow có cấu trúc tương tự và hỗ trợ rà soát xem có thiếu vai trò, điều kiện hoặc bằng chứng hay không.

## 5. Cách xây dựng workflow chuẩn

Chuẩn hóa nên bắt đầu từ công việc đang diễn ra, hiểu điểm yếu của cách làm hiện tại rồi thiết kế luồng mục tiêu. Không nên chỉ sao chép một sơ đồ mẫu mà chưa xác nhận quy trình, rủi ro và thẩm quyền của doanh nghiệp.

### Bước 1. Chọn workflow cần chuẩn hóa

Lập danh sách các luồng công việc trong chương trình governance, chẳng hạn đánh giá rủi ro, phê duyệt chấp nhận rủi ro, xử lý ngoại lệ, thay đổi policy, rà soát quyền, đánh giá nhà cung cấp và xử lý phát hiện. Ưu tiên luồng có khối lượng lớn, nhiều bàn giao, tác động rủi ro cao, thường xuyên quá hạn hoặc có kết quả không nhất quán.

Không cần chuẩn hóa tất cả cùng lúc. Chọn một workflow có giá trị rõ ràng, thử nghiệm và rút kinh nghiệm trước khi nhân rộng.

### Bước 2. Xác định mục tiêu, phạm vi và khách hàng của workflow

Làm rõ workflow phục vụ ai, bắt đầu trong trường hợp nào, kết thúc khi nào và kết quả nào được xem là hoàn tất. Xác định đơn vị, hệ thống, dữ liệu, loại yêu cầu và trường hợp loại trừ. Cần phân biệt người gửi yêu cầu, người sử dụng đầu ra và người chịu trách nhiệm về rủi ro.

### Bước 3. Khảo sát cách làm hiện tại (as-is)

Thu thập biểu mẫu, ticket, email, hồ sơ, sơ đồ và trao đổi với người thực hiện. Theo dõi một số trường hợp thực tế từ lúc bắt đầu đến khi đóng để hiểu các bước, thời gian chờ, bàn giao, yêu cầu bổ sung và cách xử lý ngoại lệ.

Không chỉ ghi lại quy trình được mô tả trên tài liệu. Cần phát hiện các bước không chính thức, phê duyệt qua trao đổi riêng, dữ liệu được nhập lại nhiều lần hoặc công việc bị treo mà không có chủ sở hữu.

### Bước 4. Phân tích điểm nghẽn và rủi ro

Đánh giá nơi phát sinh sai sót, chờ đợi, lặp lại, thiếu bằng chứng, vượt thẩm quyền hoặc bỏ qua kiểm soát. Xem xét tác động nếu bước bị bỏ qua, dữ liệu sai hoặc người có trách nhiệm không sẵn sàng. Xác định nguyên nhân gốc thay vì chỉ thêm bước kiểm tra cho mọi vấn đề.

### Bước 5. Thiết kế luồng mục tiêu (to-be)

Xác định các bước cần thiết, nhánh quyết định, cổng kiểm soát, vai trò, trạng thái, thời hạn, đầu ra và bằng chứng. Thiết kế đường đi chuẩn cho trường hợp phổ biến và các nhánh cho trường hợp rủi ro cao, thiếu thông tin, khẩn cấp hoặc vượt thẩm quyền.

### Bước 6. Phân định trách nhiệm và thẩm quyền

Dùng RACI hoặc bảng trách nhiệm để xác định người thực hiện, người chịu trách nhiệm cuối cùng, người được tham vấn và người được thông báo. Kiểm tra việc phân tách nhiệm vụ ở những điểm nhạy cảm, ví dụ người đề xuất không tự phê duyệt ngoại lệ của mình nếu quy định yêu cầu độc lập.

### Bước 7. Chuẩn hóa dữ liệu và trạng thái

Định nghĩa các trường bắt buộc, thuật ngữ, mã trạng thái, mức ưu tiên, loại quyết định và cách ghi nhận thời gian. Trạng thái phải phản ánh tiến độ thực tế, không dùng một nhãn chung như “đang xử lý” cho mọi tình huống.

### Bước 8. Xác định thời hạn và cơ chế escalation

Thiết lập SLA hoặc thời hạn mục tiêu theo mức độ rủi ro và loại công việc. Xác định khi nào nhắc việc, khi nào chuyển quản lý, khi nào báo CISO hoặc ban điều hành và khi nào cần đưa lên cấp quản trị. Thời hạn cần tính cả thời gian chờ người yêu cầu bổ sung thông tin.

### Bước 9. Rà soát kiểm soát và khả năng truy vết

Kiểm tra workflow có thực hiện đúng policy, standard và ma trận thẩm quyền không. Mỗi điểm quyết định quan trọng phải có điều kiện và bằng chứng. Kiểm tra quyền truy cập vào hồ sơ, lịch sử thay đổi và khả năng tái dựng quyết định.

### Bước 10. Thử nghiệm và xác nhận

Chạy thử với các tình huống phổ biến và tình huống ngoại lệ. Kiểm tra người dùng có hiểu bước tiếp theo không, thông tin đầu vào có đủ không, định tuyến có đúng không và báo cáo có phản ánh trạng thái không. Ghi nhận vấn đề, chỉnh sửa và xin xác nhận của process owner cùng các bên liên quan.

### Bước 11. Phê duyệt và ban hành

Trình workflow cùng mục tiêu, phạm vi, vai trò, điểm kiểm soát, SLA, bằng chứng và kế hoạch triển khai. Người có thẩm quyền phê duyệt theo quy chế. Sau phê duyệt, công bố phiên bản chính thức, ngày hiệu lực, chủ sở hữu và nơi lưu.

### Bước 12. Triển khai, giám sát và cải tiến

Đào tạo người tham gia, cấu hình công cụ nếu có, theo dõi các chỉ số và rà soát phản hồi. Khi chính sách, công nghệ, rủi ro hoặc cơ cấu thay đổi, đánh giá lại workflow và cập nhật phiên bản có kiểm soát.

## 6. Mô hình trạng thái và chuyển bước

Trạng thái giúp các bên hiểu một yêu cầu đang ở đâu và ai cần hành động tiếp theo. Tên trạng thái phải rõ nghĩa, có điều kiện vào/ra và người chịu trách nhiệm.

Một bộ trạng thái tham khảo cho yêu cầu governance:

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp |
|---|---|---|
| Draft (Bản nháp) | Người yêu cầu đang chuẩn bị thông tin | Gửi yêu cầu và đáp ứng trường bắt buộc |
| Submitted (Đã gửi) | Yêu cầu đã được ghi nhận | Đầu mối tiếp nhận bắt đầu phân loại |
| Triage (Phân loại) | Kiểm tra phạm vi, loại yêu cầu, ưu tiên và tính đầy đủ | Chấp nhận xử lý, yêu cầu bổ sung hoặc chuyển đúng luồng |
| In Review (Đang rà soát) | Chuyên gia/chủ sở hữu đánh giá nội dung và rủi ro | Hoàn tất phân tích và chuẩn bị khuyến nghị |
| Pending Approval (Chờ phê duyệt) | Hồ sơ đã sẵn sàng, đang chờ người có thẩm quyền | Phê duyệt, từ chối hoặc yêu cầu sửa đổi |
| Approved (Đã phê duyệt) | Quyết định được chấp thuận theo điều kiện ghi nhận | Giao nhiệm vụ triển khai hoặc kích hoạt quyết định |
| In Progress (Đang thực hiện) | Các hành động đã được giao và đang triển khai | Hoàn tất và nộp bằng chứng |
| Validation (Đang xác minh) | Kiểm tra kết quả và hiệu lực | Đạt tiêu chí, yêu cầu làm lại hoặc mở phát hiện |
| Closed (Đã đóng) | Kết quả được xác nhận, hồ sơ đầy đủ | Chỉ mở lại khi có trigger hợp lệ |
| Rejected (Bị từ chối) | Yêu cầu không được chấp thuận | Ghi lý do và thông báo; kết thúc hoặc tạo yêu cầu mới |
| Cancelled (Đã hủy) | Người yêu cầu rút hoặc yêu cầu không còn cần thiết | Ghi lý do, người xác nhận và đóng hồ sơ |

Các trạng thái chờ cần có chủ sở hữu và thời hạn. Ví dụ, `Pending Approval` phải chỉ rõ người phê duyệt và ngày cần quyết định; `Waiting for Information` cần ghi người phải bổ sung và hạn phản hồi. Nếu không, trạng thái chỉ phản ánh việc hồ sơ bị treo mà không giúp điều phối.

### 6.1. Quy tắc chuyển trạng thái

Mỗi chuyển trạng thái nên có điều kiện rõ ràng. Ví dụ, không được chuyển sang `Pending Approval` nếu thiếu đánh giá rủi ro, chưa xác định người chịu trách nhiệm hoặc chưa có khuyến nghị. Không được chuyển sang `Closed` khi chưa có bằng chứng hoàn tất, chưa xác minh điều kiện phê duyệt hoặc còn hành động bắt buộc chưa được xử lý.

Nếu workflow cho phép chuyển bước khẩn cấp, cần ghi rõ ai có quyền kích hoạt, lý do, phạm vi, biện pháp tạm thời và thời điểm rà soát lại. Hệ thống cần lưu lịch sử của chuyển bước khẩn cấp để kiểm tra sau này.

## 7. Thiết kế cổng kiểm soát và điểm quyết định

Cổng kiểm soát (control gate) là điều kiện phải được đáp ứng trước khi workflow tiếp tục. Nó giúp ngăn yêu cầu thiếu thông tin, sai thẩm quyền hoặc có rủi ro chưa được xử lý đi qua các bước quan trọng.

| Cổng kiểm soát | Điều kiện cần xác minh | Rủi ro nếu bỏ qua |
|---|---|---|
| Tiếp nhận | Yêu cầu có chủ sở hữu, phạm vi và thông tin tối thiểu | Không xác định được ai chịu trách nhiệm hoặc đánh giá sai đối tượng |
| Phân tích | Có kịch bản rủi ro, tác động, kiểm soát và giả định | Quyết định dựa trên mô tả chung hoặc thiếu dữ liệu |
| Thẩm quyền | Người phê duyệt có quyền đối với mức rủi ro và loại quyết định | Chấp nhận rủi ro hoặc ngoại lệ sai thẩm quyền |
| Triển khai | Có quyết định, người thực hiện, nguồn lực và thời hạn | Hành động không có trách nhiệm hoặc không thể hoàn tất |
| Xác minh | Có bằng chứng và tiêu chí hoàn thành | Đóng yêu cầu dù kiểm soát chưa hoạt động |
| Đóng hồ sơ | Rủi ro còn lại, ngoại lệ và hành động tồn đọng được ghi nhận | Mất dấu vết và bỏ sót trách nhiệm tiếp tục theo dõi |

Không nên đặt cổng kiểm soát chỉ để tăng số bước. Mỗi cổng cần ngăn một rủi ro cụ thể và có cách xác minh. Có thể tự động kiểm tra trường bắt buộc hoặc quyền phê duyệt; những đánh giá chuyên môn cần người có năng lực chịu trách nhiệm.

## 8. Chuẩn hóa vai trò và trách nhiệm

Workflow liên quan nhiều đơn vị nên cần phân biệt rõ vai trò. Các vai trò phổ biến trong quản trị rủi ro an toàn thông tin gồm:

| Vai trò | Trách nhiệm trong workflow |
|---|---|
| Requester (Người yêu cầu) | Khởi tạo yêu cầu, cung cấp thông tin chính xác và phản hồi khi cần bổ sung |
| Process owner (Chủ sở hữu quy trình) | Chịu trách nhiệm thiết kế, hiệu lực và cải tiến workflow đầu cuối |
| Workflow coordinator (Điều phối luồng) | Theo dõi hàng đợi, phân công, nhắc việc và cập nhật trạng thái |
| Risk owner (Chủ sở hữu rủi ro) | Đánh giá rủi ro thuộc phạm vi, đề xuất xử lý và theo dõi rủi ro còn lại |
| Control owner (Chủ sở hữu kiểm soát) | Thực hiện kiểm soát, lưu bằng chứng và xử lý sai lệch |
| Reviewer (Người rà soát) | Kiểm tra nội dung, phương pháp, bằng chứng và tính nhất quán |
| Approver (Người phê duyệt) | Đưa ra quyết định trong phạm vi thẩm quyền |
| CISO/GRC | Tư vấn phương pháp, giám sát, tổng hợp rủi ro và hỗ trợ escalation |
| Legal/Compliance | Làm rõ nghĩa vụ pháp lý, hợp đồng và yêu cầu tuân thủ |
| Auditor (Người đánh giá độc lập) | Đánh giá độc lập khi được giao, không thay thế chủ sở hữu vận hành |

Một người có thể kiêm nhiệm nhiều vai trò trong tổ chức nhỏ, nhưng cần chú ý phân tách nhiệm vụ ở các quyết định nhạy cảm. Người đề xuất không nên tự phê duyệt rủi ro vượt thẩm quyền; người vận hành kiểm soát không nên là nguồn bảo đảm độc lập duy nhất về hiệu lực của chính kiểm soát đó.

### 8.1. Ma trận RACI tham khảo

RACI gồm R (thực hiện), A (chịu trách nhiệm cuối cùng), C (được tham vấn) và I (được thông báo). Mỗi hoạt động cần có một vai trò A rõ ràng; bảng phải được điều chỉnh theo cơ cấu thực tế.

| Hoạt động | Requester | Process owner | CISO/GRC | Risk owner | Control owner | Approver |
|---|---|---|---|---|---|---|
| Khởi tạo và gửi yêu cầu | R | A | I | C | I | I |
| Phân loại và phân công | C | A/R | C | I | I | I |
| Đánh giá rủi ro | C | I | C | A/R | C | I |
| Đề xuất biện pháp | C | I | C | A | R | I |
| Rà soát hồ sơ | I | C | R | C | C | I |
| Phê duyệt quyết định | I | I | C | R | C | A |
| Triển khai kiểm soát | I | I | C | A | R | I |
| Xác minh và đóng | I | A | R/C | C | R | I |

RACI không thay thế ma trận thẩm quyền. Đối với quyết định chấp nhận rủi ro, cấp phê duyệt phải được xác định theo mức rủi ro và quyền hạn được giao; không mặc định người giữ vai trò Approver trong một workflow có quyền phê duyệt mọi trường hợp.

## 9. SLA, ưu tiên và quản lý hàng đợi

SLA (Service Level Agreement) hoặc thời hạn xử lý nội bộ xác định khoảng thời gian mục tiêu cho một bước hoặc toàn bộ workflow. Thời hạn giúp các bên biết khi nào cần phản hồi và khi nào phải escalation.

SLA nên được thiết kế dựa trên:

- mức độ rủi ro và tác động nếu chậm xử lý;
- loại yêu cầu và độ phức tạp;
- thời gian cần để thu thập bằng chứng hoặc tham vấn;
- giờ làm việc, ngày nghỉ và cơ chế hỗ trợ ngoài giờ;
- phụ thuộc vào nhà cung cấp hoặc cấp phê duyệt;
- nghĩa vụ pháp lý, hợp đồng và thời hạn bắt buộc.

Không nên đặt một SLA giống nhau cho mọi yêu cầu. Một yêu cầu chấp nhận rủi ro liên quan dịch vụ trọng yếu cần ưu tiên khác với một yêu cầu cập nhật thông tin hành chính. Khi người yêu cầu chưa cung cấp đủ thông tin, cần quy định SLA có tạm dừng hay không, cách ghi thời gian chờ và người chịu trách nhiệm nhắc bổ sung.

### 9.1. Mức ưu tiên tham khảo

| Mức | Tiêu chí tham khảo | Cách điều phối |
|---|---|---|
| Khẩn cấp | Rủi ro đang diễn biến, sự cố nghiêm trọng, nguy cơ vi phạm nghĩa vụ có thời hạn ngắn | Kích hoạt kênh khẩn cấp, thông báo ngay cấp cần thiết, cập nhật liên tục |
| Cao | Rủi ro vượt khẩu vị, hệ thống trọng yếu, phát hiện nghiêm trọng hoặc quyết định đang chặn hoạt động quan trọng | Ưu tiên phân công, theo dõi sát và escalation nếu quá hạn |
| Trung bình | Có tác động đáng kể nhưng chưa cần xử lý tức thời | Xử lý theo hàng đợi ưu tiên và thời hạn đã thống nhất |
| Thấp | Tác động hạn chế, công việc cải tiến hoặc cập nhật hành chính | Lập lịch theo năng lực và chu kỳ quản trị |

Các mức trên là ví dụ. Tổ chức cần định nghĩa tiêu chí, thời gian phản hồi và người có quyền thay đổi mức ưu tiên. Người gửi yêu cầu không nên tự nâng mức chỉ để được xử lý sớm nếu không có căn cứ.

## 10. Chuẩn hóa dữ liệu và hồ sơ workflow

Workflow chỉ có thể được đo lường nếu dữ liệu đầu vào và trạng thái được ghi nhận thống nhất. Một hồ sơ yêu cầu governance có thể có các trường:

| Nhóm trường | Trường thông tin tham khảo |
|---|---|
| Định danh | Mã yêu cầu, loại workflow, phiên bản workflow, ngày tạo |
| Người và đơn vị | Người yêu cầu, đơn vị, chủ sở hữu quy trình, chủ sở hữu rủi ro, người xử lý |
| Phạm vi | Tài sản, hệ thống, dữ liệu, dịch vụ, nhà cung cấp, môi trường |
| Nội dung | Mục tiêu, mô tả vấn đề, trigger, lý do, phạm vi và mức độ ưu tiên |
| Rủi ro | Kịch bản, khả năng, tác động, kiểm soát, rủi ro còn lại, giả định |
| Quyết định | Phương án, người rà soát, người phê duyệt, căn cứ, điều kiện |
| Tiến độ | Trạng thái, thời điểm chuyển bước, SLA, thời gian chờ, ngày đến hạn |
| Hành động | Công việc, người phụ trách, thời hạn, trạng thái và bằng chứng hoàn thành |
| Kết quả | Trạng thái cuối, rủi ro còn lại, ngoại lệ, lý do đóng hoặc từ chối |
| Truy vết | Lịch sử thay đổi, bình luận, tệp đính kèm, nhật ký thao tác |

Không phải mọi workflow đều cần tất cả trường. Chỉ thu thập thông tin cần cho quyết định, kiểm soát và bằng chứng. Dữ liệu nhạy cảm cần được phân loại, giới hạn quyền truy cập và lưu giữ theo quy định của doanh nghiệp.

## 11. Tự động hóa workflow có kiểm soát

Khi luồng công việc đã rõ và ổn định, doanh nghiệp có thể dùng hệ thống workflow, ticketing, GRC hoặc công cụ quản lý tài liệu để tự động hóa một phần. Tự động hóa có thể giảm thao tác lặp lại, định tuyến đúng người, nhắc việc, kiểm tra trường bắt buộc, quản lý SLA và tạo báo cáo.

### 11.1. Việc phù hợp để tự động hóa

- tạo mã yêu cầu và ghi nhận thời điểm;
- kiểm tra trường bắt buộc và định dạng dữ liệu;
- định tuyến theo loại yêu cầu, mức rủi ro hoặc đơn vị;
- nhắc việc và cảnh báo quá hạn;
- ghi lịch sử trạng thái, người thao tác và thời điểm;
- tổng hợp chỉ số khối lượng, thời gian và tồn đọng;
- thông báo kết quả và yêu cầu bổ sung thông tin.

### 11.2. Quyết định cần giữ trách nhiệm của con người

Đánh giá tác động, diễn giải bối cảnh, chấp nhận rủi ro, phê duyệt ngoại lệ trọng yếu và quyết định dừng hoặc tiếp tục dịch vụ cần người có thẩm quyền chịu trách nhiệm. Công cụ có thể cung cấp dữ liệu hoặc gợi ý định tuyến, nhưng không nên tự phê duyệt rủi ro vượt giới hạn nếu không có cơ chế được tổ chức cho phép và kiểm soát phù hợp.

### 11.3. Kiểm soát rủi ro của tự động hóa

Workflow tự động cũng có thể tạo rủi ro: định tuyến sai, quyền phê duyệt cấu hình không đúng, dữ liệu thiếu, thông báo bị bỏ lỡ hoặc thay đổi quy tắc không được kiểm tra. Cần quản lý quyền truy cập, phân tách nhiệm vụ, kiểm thử trước triển khai, kiểm soát phiên bản cấu hình, nhật ký và cơ chế xử lý khi công cụ gián đoạn.

Nếu workflow có tích hợp với hệ thống nhân sự, định danh, quản lý tài sản hoặc công cụ ticket, cần xác định nguồn dữ liệu chính, cách xử lý bản ghi trùng, độ trễ đồng bộ và trách nhiệm khi dữ liệu giữa các hệ thống khác nhau.

## 12. Quản lý ngoại lệ, nhánh lỗi và escalation

Luồng chuẩn không thể bao quát mọi tình huống. Cần xác định trước những trường hợp workflow được phép rẽ nhánh và cách ghi nhận.

| Tình huống | Cách xử lý trong workflow |
|---|---|
| Thiếu thông tin | Chuyển sang trạng thái chờ bổ sung, chỉ rõ trường thiếu, người bổ sung và hạn phản hồi |
| Yêu cầu sai phạm vi | Chuyển đúng process owner hoặc từ chối có lý do và hướng dẫn luồng phù hợp |
| Rủi ro vượt thẩm quyền | Giữ nguyên chủ sở hữu rủi ro, chuyển cấp có thẩm quyền và ghi rõ quyết định cần thiết |
| Có xung đột lợi ích | Sử dụng người rà soát hoặc tuyến phê duyệt thay thế theo quy chế |
| Quá hạn | Nhắc việc, thông báo quản lý và escalation theo mức độ |
| Tình huống khẩn cấp | Kích hoạt nhánh khẩn cấp, áp dụng biện pháp tức thời được phép và rà soát sau đó |
| Không đạt cổng kiểm soát | Không chuyển bước; ghi sai lệch, hành động khắc phục và người chịu trách nhiệm |
| Công cụ workflow gián đoạn | Dùng phương án dự phòng có kiểm soát, sau đó nhập lại dữ liệu và đối chiếu lịch sử |

Ngoại lệ không được trở thành đường đi mặc định. Nếu cùng một loại ngoại lệ xuất hiện thường xuyên, process owner cần xem xét liệu workflow chuẩn có thiếu bước, tiêu chí không thực tế, thiếu nguồn lực hoặc không phù hợp với hoạt động hiện tại.

## 13. Quản trị và duy trì workflow

Workflow cần có chủ sở hữu và vòng đời tài liệu tương tự policy hoặc standard. Hồ sơ quản trị nên xác định:

- tên, mã, mục tiêu và phạm vi workflow;
- process owner và đầu mối điều phối;
- phiên bản, trạng thái, ngày phê duyệt và ngày hiệu lực;
- sơ đồ luồng, mô tả bước, trạng thái và điều kiện chuyển bước;
- RACI, ma trận thẩm quyền và tuyến escalation;
- SLA, chỉ số, nguồn dữ liệu và ngưỡng;
- biểu mẫu, trường dữ liệu, bằng chứng và quyền truy cập;
- workflow hoặc chính sách liên quan;
- lịch sử thay đổi, người rà soát và người phê duyệt.

### 13.1. Khi nào cần rà soát workflow?

Rà soát theo chu kỳ và khi có sự kiện như:

- chính sách, tiêu chuẩn hoặc nghĩa vụ thay đổi;
- cơ cấu tổ chức, vai trò hoặc thẩm quyền thay đổi;
- công nghệ hoặc công cụ workflow được thay thế;
- khối lượng yêu cầu hoặc thời gian xử lý thay đổi đáng kể;
- nhiều yêu cầu bị trả lại, quá hạn hoặc xử lý ngoài luồng;
- phát hiện kiểm toán hoặc sự cố cho thấy điểm kiểm soát không hiệu quả;
- thay đổi khẩu vị rủi ro hoặc mức độ trọng yếu của tài sản;
- xuất hiện nhà cung cấp hoặc phụ thuộc mới.

Khi thay đổi workflow, cần đánh giá tác động đến yêu cầu đang mở. Không nên thay đổi trạng thái hoặc quy tắc giữa chừng mà không xác định cách xử lý hồ sơ đã được tạo theo phiên bản trước.

## 14. Đo lường hiệu quả workflow

Đo lường giúp xác định workflow có tạo ra kết quả đúng, nhanh và có kiểm soát hay không. Nên kết hợp chỉ số hiệu suất, chất lượng, rủi ro và tuân thủ.

| Nhóm chỉ số | Ví dụ | Câu hỏi quản trị |
|---|---|---|
| Khối lượng | Số yêu cầu mới, hoàn tất, tồn đọng theo loại và mức ưu tiên | Năng lực xử lý có đáp ứng nhu cầu không? |
| Thời gian | Thời gian từ gửi đến phân loại, từ phân loại đến quyết định, tổng thời gian xử lý | Bước nào tạo thời gian chờ lớn nhất? |
| Đúng hạn | Tỷ lệ bước hoặc yêu cầu hoàn thành trong SLA | Có nhóm hoặc cấp phê duyệt thường xuyên quá hạn không? |
| Chất lượng đầu vào | Tỷ lệ hồ sơ đầy đủ ngay lần đầu, số lần yêu cầu bổ sung | Biểu mẫu và hướng dẫn có đủ rõ không? |
| Chất lượng đầu ra | Tỷ lệ yêu cầu bị mở lại, quyết định phải sửa, hồ sơ thiếu bằng chứng | Quyết định có chính xác và đầy đủ không? |
| Kiểm soát | Số trường hợp bỏ qua cổng kiểm soát, sai thẩm quyền hoặc xử lý ngoài luồng | Workflow có bảo đảm tuân thủ không? |
| Rủi ro | Số rủi ro vượt khẩu vị chưa xử lý, ngoại lệ quá hạn, phát hiện tái diễn | Luồng có giúp giảm hoặc kiểm soát rủi ro không? |
| Trải nghiệm | Phản hồi người yêu cầu và người thực hiện, mức độ dễ sử dụng | Quy trình có rõ và thuận tiện không? |

### 14.1. Đọc chỉ số cùng bối cảnh

Thời gian xử lý trung bình giảm có thể do workflow được cải thiện, nhưng cũng có thể do các yêu cầu phức tạp bị bỏ ngoài thống kê. Tỷ lệ hoàn thành SLA cao có thể che giấu việc đặt SLA quá dài. Tỷ lệ yêu cầu bị trả lại thấp có thể do người rà soát bỏ qua lỗi. Vì vậy, cần phân đoạn theo độ phức tạp, mức rủi ro, loại yêu cầu và đơn vị.

### 14.2. Xác định điểm nghẽn

Phân tích thời gian theo từng trạng thái để tìm nơi yêu cầu chờ lâu. Phân biệt thời gian làm việc thực tế với thời gian chờ người khác phản hồi. Kiểm tra số lần chuyển người xử lý, số lần trả lại và nguyên nhân. Điều này giúp quyết định nên bổ sung năng lực, làm rõ tiêu chí, thay đổi thứ tự bước hay tự động hóa một thao tác.

## 15. Ví dụ: chuẩn hóa workflow đánh giá và xử lý rủi ro

Một doanh nghiệp có nhiều đơn vị phát triển và vận hành dịch vụ số. Mỗi đơn vị đang đánh giá rủi ro theo mẫu khác nhau; có đơn vị phê duyệt trước khi có đánh giá, có đơn vị không ghi nhận chủ sở hữu rủi ro và một số hồ sơ không thể truy xuất quyết định.

**Mục tiêu:** chuẩn hóa cách tiếp nhận, đánh giá, quyết định và theo dõi rủi ro để mọi dịch vụ trọng yếu có hồ sơ nhất quán và quyết định đúng thẩm quyền.

**Trigger:** yêu cầu đánh giá rủi ro được tạo khi có hệ thống/dịch vụ mới, thay đổi trọng yếu, phát hiện mới hoặc đến kỳ rà soát.

**Đầu vào:** mô tả mục tiêu và dịch vụ, chủ sở hữu, danh mục tài sản, loại dữ liệu, sơ đồ luồng dữ liệu, nhà cung cấp, yêu cầu áp dụng và kiểm soát hiện có.

**Luồng chuẩn:**

```mermaid
flowchart TD
    A[Tạo yêu cầu và khai báo phạm vi] --> B[Điều phối kiểm tra tính đầy đủ]
    B --> C{Hồ sơ đủ?}
    C -- Không --> D[Yêu cầu bổ sung]
    D --> B
    C -- Có --> E[Chủ sở hữu rủi ro và chuyên gia đánh giá]
    E --> F[Phân tích khả năng, tác động và kiểm soát]
    F --> G[Đánh giá rủi ro còn lại]
    G --> H{Trong khẩu vị?}
    H -- Có --> I[Chủ sở hữu xác nhận và giao giám sát]
    H -- Không --> J[Lập phương án xử lý và trình cấp có thẩm quyền]
    J --> K{Quyết định}
    K -- Chấp nhận có điều kiện --> L[Ghi nhận điều kiện, thời hạn và chủ sở hữu]
    K -- Yêu cầu giảm thiểu --> M[Triển khai kiểm soát]
    K -- Từ chối --> N[Điều chỉnh hoặc dừng hoạt động]
    L --> O[Xác minh và theo dõi]
    M --> O
    I --> O
    N --> P[Đóng yêu cầu với lý do]
    O --> Q[Đánh giá lại theo lịch hoặc khi có thay đổi]
```

**Vai trò:** requester cung cấp thông tin; workflow coordinator kiểm tra và phân công; risk owner chịu trách nhiệm về đánh giá và kế hoạch; CISO/GRC tư vấn phương pháp; control owner triển khai kiểm soát; approver quyết định theo thẩm quyền.

**Cổng kiểm soát:** không chuyển sang phê duyệt nếu thiếu chủ sở hữu rủi ro, đánh giá tác động hoặc bằng chứng kiểm soát. Không đóng yêu cầu nếu điều kiện chấp nhận rủi ro chưa được giao người theo dõi hoặc hành động giảm thiểu chưa được xác minh.

**Chỉ số:** thời gian từ tạo đến phân công, tỷ lệ hồ sơ đầy đủ ngay lần đầu, tỷ lệ đánh giá hoàn thành đúng hạn, số rủi ro vượt khẩu vị chờ quyết định, số hành động quá hạn và tỷ lệ hồ sơ có bằng chứng đầy đủ.

Sau khi chạy thử ở một số đơn vị, doanh nghiệp điều chỉnh biểu mẫu và tiêu chí để phù hợp với thực tế. Khi workflow được ban hành, các đơn vị sử dụng cùng trạng thái và nguyên tắc, còn nhánh xử lý được chọn theo mức độ rủi ro và thẩm quyền.

## 16. Những sai lầm thường gặp khi chuẩn hóa workflow

- **Bắt đầu từ công cụ thay vì công việc:** cấu hình phần mềm trước khi hiểu luồng thực tế dẫn đến nhiều trạng thái và bước không cần thiết. Cần khảo sát as-is và xác định to-be trước.
- **Vẽ sơ đồ nhưng thiếu trách nhiệm:** các ô có hoạt động nhưng không có người chịu trách nhiệm cuối cùng. Cần RACI và ma trận thẩm quyền.
- **Không định nghĩa điều kiện chuyển bước:** hồ sơ có thể chuyển tiếp dù thiếu dữ liệu hoặc phê duyệt. Cần cổng kiểm soát và tiêu chí hoàn thành.
- **Dùng trạng thái quá chung:** không biết yêu cầu đang chờ ai hoặc vì sao bị treo. Cần trạng thái cụ thể và chủ sở hữu cho từng trạng thái chờ.
- **Một luồng cho mọi mức rủi ro:** trường hợp đơn giản bị chậm, trường hợp trọng yếu lại thiếu kiểm soát. Cần nhánh xử lý tương xứng.
- **SLA không có căn cứ:** đặt thời hạn tùy ý hoặc không tính thời gian chờ. Cần dựa trên rủi ro, khối lượng và nghĩa vụ.
- **Tự động hóa quyết định nhạy cảm:** công cụ tự phê duyệt ngoại lệ hoặc chấp nhận rủi ro mà không có thẩm quyền rõ. Cần giữ trách nhiệm của người có quyền quyết định.
- **Không quản lý ngoại lệ:** các nhóm đi đường vòng qua email hoặc trao đổi miệng. Cần ghi nhận ngoại lệ, lý do, người phê duyệt và thời hạn.
- **Chỉ đo tốc độ:** bỏ qua chất lượng hồ sơ và hiệu lực kiểm soát. Cần đo cả thời gian, chất lượng, rủi ro và tuân thủ.
- **Không cập nhật workflow:** chính sách và công nghệ đã thay đổi nhưng luồng vẫn cũ. Cần process owner và trigger rà soát.

## 17. Câu hỏi kiểm tra trước khi ban hành workflow

Trước khi đưa một workflow governance vào sử dụng, process owner có thể kiểm tra:

1. Mục tiêu, trigger, phạm vi và đầu ra của workflow đã rõ chưa?
2. Luồng có phản ánh cách công việc thực tế diễn ra và giải quyết đúng vấn đề không?
3. Mỗi bước có đầu vào, người thực hiện, đầu ra và tiêu chí hoàn thành không?
4. Các vai trò RACI và thẩm quyền phê duyệt đã được xác định chưa?
5. Cổng kiểm soát có ngăn được yêu cầu thiếu thông tin hoặc sai thẩm quyền không?
6. Trạng thái, điều kiện chuyển bước và người sở hữu trạng thái chờ đã rõ chưa?
7. SLA và ngưỡng escalation có phù hợp với mức rủi ro và nghĩa vụ không?
8. Ngoại lệ, nhánh khẩn cấp, xung đột lợi ích và gián đoạn công cụ được xử lý thế nào?
9. Hồ sơ, dữ liệu và bằng chứng có thể truy vết, bảo vệ và lưu giữ phù hợp không?
10. Chỉ số có phản ánh chất lượng, hiệu lực kiểm soát và kết quả rủi ro không?
11. Người dùng đã thử nghiệm, được đào tạo và biết nơi tìm phiên bản có hiệu lực chưa?
12. Ai sở hữu workflow và khi nào phải rà soát hoặc cập nhật?

Nếu một điểm kiểm soát quan trọng chưa rõ, cần hoàn thiện trước khi ban hành hoặc ghi nhận điều kiện triển khai có người chịu trách nhiệm và thời hạn cụ thể.

## Kết luận

Chuẩn hóa workflow giúp doanh nghiệp chuyển chính sách và quy trình quản trị thành cách làm nhất quán, có trách nhiệm và truy vết được. Một workflow tốt xác định rõ trigger, phạm vi, đầu vào, hoạt động, quyết định, vai trò, trạng thái, thời hạn, cổng kiểm soát, đầu ra và bằng chứng. Khi được thiết kế dựa trên rủi ro, thử nghiệm với tình huống thực tế, phê duyệt đúng thẩm quyền và đo lường thường xuyên, workflow hỗ trợ doanh nghiệp xử lý công việc hiệu quả, duy trì kiểm soát và theo dõi rủi ro an toàn thông tin trong toàn tổ chức.
