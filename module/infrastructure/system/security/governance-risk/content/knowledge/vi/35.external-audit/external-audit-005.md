# Quản lý bằng chứng cung cấp

## Quản lý yêu cầu và chuyển giao bằng chứng cho kiểm toán bên ngoài

Khi thực hiện kiểm toán bên ngoài, tổ chức cần cung cấp thông tin và bằng chứng để kiểm toán viên hiểu hoạt động, kiểm tra các kiểm soát và hình thành kết luận trong phạm vi được giao. **Quản lý bằng chứng cung cấp (audit evidence provision management)** là quá trình tiếp nhận, làm rõ, phân công, thu thập, xác minh, phê duyệt, chuyển giao và lưu vết các bằng chứng được yêu cầu.

Quy trình này giúp tổ chức trả lời đúng yêu cầu, bảo vệ thông tin nhạy cảm, duy trì tính toàn vẹn của hồ sơ và tránh việc nhiều nhóm gửi các phiên bản không nhất quán. Bằng chứng cần phản ánh trung thực trạng thái và hoạt động thực tế trong kỳ kiểm toán. Nếu tài liệu không tồn tại, không đầy đủ hoặc không thể cung cấp, tổ chức cần ghi nhận rõ giới hạn và trao đổi với kiểm toán viên về phương án thay thế phù hợp.

Trong module SECURITY_GOVERNANCE_RISK, quản lý bằng chứng cung cấp kết nối quản trị rủi ro, vận hành kiểm soát, trách nhiệm của chủ sở hữu và yêu cầu assurance từ bên ngoài. Một quy trình tốt giúp ban quản lý biết ai đang chịu trách nhiệm cho từng yêu cầu, bằng chứng nằm ở đâu, ai đã rà soát, nội dung nào đã được gửi và vấn đề nào còn chờ giải quyết.

Quản lý bằng chứng không phải là hoạt động chọn lọc tài liệu để tạo ra hình ảnh thuận lợi. Tổ chức không được sửa, làm sai lệch, che giấu hoặc tạo ngược hồ sơ nhằm tác động đến kết quả kiểm toán. Mọi giải thích, giới hạn, ngoại lệ và hành động khắc phục cần được trình bày trung thực, có căn cứ và có thể truy xuất.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò của quy trình cung cấp bằng chứng trong kiểm toán bên ngoài.
- Phân biệt yêu cầu bằng chứng, bằng chứng gốc, bản trích xuất, bản giải thích và phản hồi quản lý.
- Thiết lập danh mục yêu cầu bằng chứng (PBC/request register) và phân công owner.
- Xác định tính liên quan, đầy đủ, chính xác, xác thực và toàn vẹn của bằng chứng.
- Quản lý dữ liệu nhạy cảm, quyền riêng tư, redaction và kênh chuyển giao.
- Duy trì dấu vết phê duyệt, chuyển giao, câu hỏi bổ sung và phiên bản.
- Xử lý bằng chứng thiếu, ngoại lệ, yêu cầu quá rộng và bất đồng với kiểm toán viên.
- Đóng hồ sơ kiểm toán và quản lý lưu giữ hoặc hoàn trả tài liệu.

## 1. Bằng chứng kiểm toán là gì?

Bằng chứng kiểm toán là thông tin mà kiểm toán viên sử dụng để hỗ trợ các thủ tục và kết luận trong phạm vi kiểm toán. Bằng chứng có thể là hồ sơ, dữ liệu hệ thống, log, cấu hình, hợp đồng, biên bản, quan sát, xác nhận từ bên thứ ba hoặc kết quả kiểm tra. Giá trị của bằng chứng phụ thuộc vào mức độ liên quan đến mục tiêu kiểm toán và độ tin cậy của nguồn cũng như cách thu thập.

Trong quy trình của tổ chức, cần phân biệt:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Evidence request | Yêu cầu cụ thể do kiểm toán viên gửi | Cung cấp danh sách tài khoản đặc quyền tại ngày kết thúc kỳ |
| Source evidence | Hồ sơ hoặc dữ liệu gốc phát sinh từ hoạt động | Log IAM, ticket phê duyệt, bản ghi thay đổi |
| Evidence extract | Bản trích xuất từ nguồn có thẩm quyền | Báo cáo tài khoản xuất trực tiếp từ hệ thống IAM |
| Management explanation | Giải thích bối cảnh hoặc cách vận hành | Mô tả quy trình cấp quyền khẩn cấp |
| Management representation/attestation | Xác nhận chính thức của người quản lý | Xác nhận phạm vi hệ thống và trách nhiệm quản lý |
| Auditor workpaper | Hồ sơ làm việc do kiểm toán viên lập | Ghi chú thủ tục, chọn mẫu và đánh giá bằng chứng |

Giải thích của quản lý có thể giúp hiểu bằng chứng nhưng không tự động thay thế bằng chứng gốc khi cần kiểm tra hoạt động. Tương tự, một bản xác nhận của management không thay thế mọi thủ tục mà kiểm toán viên cần thực hiện.

### Ví dụ

Kiểm toán viên yêu cầu bằng chứng cho thấy quyền truy cập production được rà soát trong quý. Một gói bằng chứng phù hợp có thể gồm danh sách tài khoản từ nguồn IAM, hồ sơ rà soát có người xác nhận, danh sách ngoại lệ, ticket thu hồi quyền và log thay đổi. Một email ghi “đã rà soát xong” chỉ là lời giải thích hoặc xác nhận; nó chưa chứng minh danh sách nào đã được xem xét và ngoại lệ được xử lý ra sao.

## 2. Vì sao cần quản lý bằng chứng có quy trình?

Yêu cầu kiểm toán thường liên quan nhiều phòng ban và hệ thống. Nếu không có đầu mối và cách theo dõi thống nhất, tổ chức có thể gửi thiếu tài liệu, gửi sai kỳ, gửi bản cũ, lộ dữ liệu ngoài phạm vi hoặc mất dấu ai đã cung cấp nội dung.

Quy trình quản lý bằng chứng giúp:

- Theo dõi đầy đủ yêu cầu, người phụ trách, hạn trả lời và trạng thái.
- Xác định đúng nguồn dữ liệu và chủ sở hữu hồ sơ.
- Giảm trùng lặp và mâu thuẫn giữa các phiên bản được gửi.
- Kiểm tra bằng chứng trước khi chuyển cho kiểm toán viên.
- Bảo vệ dữ liệu cá nhân, bí mật kinh doanh và thông tin an ninh.
- Duy trì lịch sử phê duyệt, chuyển giao và câu hỏi bổ sung.
- Phát hiện sớm hồ sơ thiếu, ngoại lệ hoặc kiểm soát không vận hành.
- Giúp management theo dõi vấn đề và chuẩn bị phản hồi có trách nhiệm.
- Tạo dấu vết phục vụ kiểm toán tiếp theo và kiểm tra nội bộ.

Quy trình cũng giúp phân biệt yêu cầu cung cấp tài liệu với yêu cầu giải thích, xác nhận hoặc thực hiện một thủ tục. Điều này quan trọng vì mỗi loại yêu cầu có thể cần owner, bằng chứng và cấp phê duyệt khác nhau.

## 3. Nguyên tắc quản lý bằng chứng

### 3.1. Trung thực và không làm sai lệch hồ sơ

Bằng chứng phải phản ánh đúng nguồn, thời điểm và trạng thái thực tế. Không được sửa log, thay ngày, bổ sung phê duyệt giả, xóa ngoại lệ hoặc tạo tài liệu như thể đã tồn tại trong quá khứ. Nếu cần lập bản giải thích hiện tại về một sự kiện trước đây, phải ghi rõ ngày lập, người lập và căn cứ.

### 3.2. Liên quan đến mục tiêu kiểm toán

Chỉ cung cấp nội dung phù hợp với yêu cầu và phạm vi đã thống nhất. Một tài liệu dài không có nghĩa là bằng chứng tốt nếu nó không hỗ trợ mục tiêu kiểm tra.

### 3.3. Đầy đủ và có thể truy xuất

Gói bằng chứng cần thể hiện kỳ, phạm vi, tổng thể, tiêu chí và các ngoại lệ liên quan. Người xem xét phải có khả năng lần từ kết luận đến tài liệu và nguồn dữ liệu.

### 3.4. Bảo toàn nguồn và tính toàn vẹn

Ưu tiên trích xuất từ hệ thống có thẩm quyền hoặc lấy bản sao kiểm soát được. Giữ nguyên bản gốc theo chính sách lưu trữ; mọi thao tác lọc, tổng hợp hoặc che dữ liệu phải được ghi lại.

### 3.5. Quyền truy cập tối thiểu

Chỉ người có nhiệm vụ mới được xem, phê duyệt hoặc chuyển giao bằng chứng. Kênh nhận và lưu tài liệu cần có quyền truy cập, xác thực và thời hạn phù hợp.

### 3.6. Phân định trách nhiệm

Người tạo bằng chứng, người xác nhận nội dung, người rà soát nhạy cảm và người phê duyệt gửi ra ngoài có thể là các vai trò khác nhau. Phân tách phù hợp giúp giảm lỗi và xung đột lợi ích.

### 3.7. Kịp thời và có thể giải trình

Tuân thủ thời hạn đã thống nhất, nhưng không vì áp lực thời gian mà bỏ qua kiểm tra. Nếu chưa thể đáp ứng, cần báo sớm, nêu lý do, rủi ro và ngày dự kiến.

## 4. Vòng đời yêu cầu bằng chứng

Một yêu cầu thường đi qua các bước sau:

1. Nhận yêu cầu từ kiểm toán viên hoặc đầu mối kiểm toán.
2. Ghi vào request register và xác định hạn phản hồi.
3. Làm rõ mục tiêu, kỳ, phạm vi, định dạng và tiêu chí.
4. Phân công evidence owner và người hỗ trợ.
5. Xác định nguồn, tổng thể và phương pháp trích xuất.
6. Thu thập bằng chứng và ghi nhận nguồn gốc.
7. Kiểm tra tính liên quan, đầy đủ, chính xác và nhất quán.
8. Rà soát dữ liệu nhạy cảm, quyền riêng tư và giới hạn chia sẻ.
9. Xin xác nhận và phê duyệt theo thẩm quyền.
10. Chuyển giao qua kênh được chấp thuận và ghi nhận receipt.
11. Trả lời câu hỏi bổ sung, lưu phiên bản và theo dõi vấn đề.
12. Đối soát, đóng yêu cầu và quản lý hồ sơ sau kiểm toán.

~~~mermaid
flowchart TD
    A[Nhận yêu cầu kiểm toán] --> B[Ghi request register]
    B --> C[Làm rõ phạm vi và tiêu chí]
    C --> D[Phân công evidence owner]
    D --> E[Thu thập từ nguồn có thẩm quyền]
    E --> F[Kiểm tra chất lượng và tính đầy đủ]
    F --> G[Rà soát nhạy cảm và phê duyệt]
    G --> H[Chuyển giao an toàn]
    H --> I[Theo dõi receipt và câu hỏi bổ sung]
    I --> J{Đã đáp ứng yêu cầu?}
    J -->|Chưa| C
    J -->|Rồi| K[Đóng yêu cầu và lưu hồ sơ]
~~~

Quy trình có thể lặp lại khi kiểm toán viên yêu cầu bổ sung hoặc làm rõ. Mỗi lần bổ sung cần liên kết với yêu cầu ban đầu để giữ được lịch sử.

## 5. Tiếp nhận và làm rõ yêu cầu kiểm toán

Không nên chuyển yêu cầu trực tiếp cho một nhóm mà chưa xác định nội dung cần cung cấp. Một yêu cầu có thể chưa rõ kỳ, phạm vi, định dạng hoặc mức chi tiết.

Khi tiếp nhận, cần xác định:

- Mã yêu cầu và người gửi.
- Mục tiêu hoặc assertion mà thủ tục kiểm toán hướng đến.
- Kỳ kiểm toán và mốc thời gian cụ thể.
- Hệ thống, pháp nhân, đơn vị, môi trường hoặc loại giao dịch.
- Tổng thể cần cung cấp và tiêu chí lọc.
- Định dạng, cấu trúc, ngôn ngữ và cách chuyển giao.
- Hạn phản hồi và mức ưu tiên.
- Dữ liệu nhạy cảm hoặc giới hạn pháp lý có thể áp dụng.
- Người liên hệ để làm rõ và người nhận cuối cùng.

### Khi yêu cầu quá rộng hoặc chưa rõ

Ví dụ, yêu cầu “cung cấp toàn bộ log truy cập trong năm” có thể tạo ra khối lượng lớn và chứa dữ liệu cá nhân hoặc thông tin an ninh. Đầu mối kiểm toán nên làm rõ hệ thống, loại log, khoảng thời gian, sự kiện, mục tiêu kiểm tra và định dạng cần thiết. Nếu kiểm toán viên cần chọn mẫu, tổ chức cần thống nhất cách tạo tổng thể và cung cấp dữ liệu phù hợp để kiểm toán viên thực hiện lựa chọn độc lập.

Không tự ý thu hẹp phạm vi theo cách làm mất thông tin liên quan. Mọi giới hạn hoặc cách diễn giải cần được trao đổi và ghi nhận.

## 6. Request register và quản lý trạng thái

Request register là danh mục trung tâm để theo dõi toàn bộ yêu cầu bằng chứng. Mỗi yêu cầu nên có mã duy nhất và liên kết với các lần cung cấp, câu hỏi bổ sung và finding liên quan.

### Các trường nên có

| Trường | Nội dung |
|---|---|
| Request ID | Mã yêu cầu duy nhất |
| Audit/project | Cuộc kiểm toán, hợp đồng hoặc đợt assurance |
| Request date | Ngày nhận yêu cầu |
| Requestor | Kiểm toán viên hoặc đầu mối yêu cầu |
| Objective | Mục tiêu kiểm tra hoặc nội dung cần xác minh |
| Requested evidence | Mô tả tài liệu, dữ liệu hoặc xác nhận cần cung cấp |
| Period/population | Kỳ và tổng thể |
| Scope/system | Hệ thống, đơn vị, pháp nhân và môi trường |
| Format/channel | Định dạng và kênh chuyển giao |
| Due date | Hạn phản hồi |
| Evidence owner | Người chịu trách nhiệm thu thập |
| Reviewer/approver | Người rà soát và phê duyệt |
| Sensitivity | Phân loại dữ liệu và hạn chế truy cập |
| Status | Trạng thái xử lý |
| Evidence reference | Mã hoặc đường dẫn đến hồ sơ |
| Version/submission date | Phiên bản và ngày gửi |
| Receipt | Xác nhận đã nhận |
| Follow-up | Câu hỏi bổ sung hoặc hành động còn mở |
| Closure date | Ngày đóng yêu cầu |

### Trạng thái tham khảo

| Trạng thái | Ý nghĩa |
|---|---|
| New | Đã nhận nhưng chưa phân công |
| Clarification required | Cần làm rõ nội dung hoặc phạm vi |
| Assigned | Đã có evidence owner |
| Collecting | Đang thu thập |
| Under review | Đang kiểm tra nội dung và chất lượng |
| Pending approval | Chờ phê duyệt chuyển giao |
| Submitted | Đã gửi |
| Follow-up | Kiểm toán viên yêu cầu bổ sung hoặc giải thích |
| Partially fulfilled | Đã cung cấp một phần, còn nội dung chưa đáp ứng |
| Blocked | Bị chặn bởi vấn đề pháp lý, kỹ thuật hoặc nguồn dữ liệu |
| Closed | Đã đáp ứng hoặc đã thống nhất kết thúc yêu cầu |

Trạng thái “Submitted” chỉ có nghĩa là đã chuyển giao; nó không chứng minh kiểm toán viên đã chấp nhận bằng chứng hoặc hoàn tất thủ tục. Cần lưu receipt và theo dõi phản hồi.

## 7. Phân công vai trò và chủ sở hữu bằng chứng

Evidence owner là người chịu trách nhiệm tìm, thu thập và giải thích hồ sơ từ nguồn thuộc phạm vi của mình. Người này không nhất thiết là người phê duyệt gửi tài liệu ra ngoài.

| Vai trò | Trách nhiệm |
|---|---|
| Audit liaison/coordinator | Đầu mối nhận yêu cầu, làm rõ, quản lý register và phối hợp với kiểm toán viên |
| Evidence owner | Xác định nguồn, thu thập, mô tả và xác nhận nguồn gốc bằng chứng |
| System/data owner | Xác nhận hệ thống, dữ liệu, tổng thể, phạm vi và tính chính xác |
| Control owner | Giải thích thiết kế và vận hành kiểm soát, cung cấp hồ sơ thực hiện |
| Legal/Privacy | Tư vấn nghĩa vụ, quyền chia sẻ, dữ liệu cá nhân và giới hạn pháp lý |
| Security/IT | Kiểm tra phân loại, an toàn tệp, kênh truyền và quyền truy cập |
| Management reviewer | Rà soát nội dung, ngoại lệ, tính nhất quán và mức độ phù hợp |
| Authorized approver | Phê duyệt chuyển giao theo chính sách và thẩm quyền |
| Records manager | Hỗ trợ lưu trữ, retention, legal hold và đóng hồ sơ |

### RACI tham khảo

| Hoạt động | Audit liaison | Evidence owner | Legal/Security | Management reviewer | Approver |
|---|---|---|---|---|---|
| Ghi nhận yêu cầu | A/R | I | I | I | I |
| Làm rõ phạm vi | R | C | C | A/C | I |
| Thu thập bằng chứng | C | A/R | C | I | I |
| Xác minh nguồn và tổng thể | C | R | C | A | I |
| Rà soát nhạy cảm | C | C | A/R | C | I |
| Phê duyệt chuyển giao | C | I | C | R/C | A |
| Chuyển giao và receipt | A/R | C | C | I | I |
| Xử lý câu hỏi bổ sung | A | R | C | C | I |
| Đóng và lưu hồ sơ | R | C | C | A | I |

RACI phải được điều chỉnh theo quy mô tổ chức và loại dữ liệu. Với bằng chứng trọng yếu hoặc nhạy cảm, người tạo dữ liệu không nên là người duy nhất xác minh và phê duyệt việc chuyển giao.

## 8. Thu thập bằng chứng từ nguồn có thẩm quyền

Chất lượng bằng chứng phụ thuộc lớn vào nguồn và cách thu thập. Ưu tiên nguồn tạo ra hồ sơ trong hoạt động bình thường và có khả năng truy xuất.

Ví dụ về nguồn:

- IAM hoặc directory service cho danh sách danh tính, quyền và sự kiện xác thực.
- Ticketing/change management cho yêu cầu, phê duyệt và kết quả thay đổi.
- SIEM/log platform cho sự kiện và cảnh báo.
- Backup platform cho lịch chạy, kết quả và lịch sử restore.
- CMDB/cloud inventory cho danh mục hệ thống và tài sản.
- ERP hoặc hệ thống giao dịch cho giao dịch, đối soát và phê duyệt.
- Contract repository cho hợp đồng, phụ lục và điều khoản.
- HR system cho trạng thái nhân sự và thay đổi vai trò, trong giới hạn quyền được phép.

### Ghi nhận nguồn gốc

Khi trích xuất, cần ghi:

- Tên hệ thống và môi trường nguồn.
- Người thực hiện và quyền sử dụng.
- Ngày giờ trích xuất, múi giờ và khoảng thời gian dữ liệu.
- Bộ lọc, truy vấn, tham số hoặc tiêu chí chọn dữ liệu.
- Tổng số bản ghi và cách xử lý bản ghi trùng/thiếu.
- Định dạng, công cụ và phiên bản nếu có ảnh hưởng.
- Nơi lưu bản gốc và mã tham chiếu.
- Các thao tác làm sạch, tổng hợp, che hoặc biến đổi dữ liệu.

Không nên chỉ gửi ảnh chụp màn hình khi mục tiêu cần xác minh toàn bộ danh sách hoặc lịch sử. Ảnh có thể hữu ích để minh họa cấu hình, nhưng cần bổ sung dữ liệu nguồn hoặc cách xác minh phù hợp.

## 9. Kiểm tra chất lượng bằng chứng trước khi gửi

Trước khi chuyển giao, người rà soát cần kiểm tra bằng chứng có thực sự hỗ trợ yêu cầu và có thể được kiểm chứng hay không.

### 9.1. Tính liên quan

Bằng chứng phải liên quan trực tiếp đến mục tiêu, hệ thống, kỳ và phạm vi được yêu cầu. Một chính sách hiện hành có thể không chứng minh cách kiểm soát đã hoạt động trong kỳ trước.

### 9.2. Tính đầy đủ

Kiểm tra có đủ tổng thể, khoảng thời gian, loại bản ghi, trang, phụ lục và ngoại lệ không. Nếu chỉ cung cấp mẫu, cần ghi rõ đây là mẫu và để kiểm toán viên xác định hoặc phê duyệt phương pháp chọn mẫu.

### 9.3. Tính chính xác

Đối chiếu dữ liệu với nguồn có thẩm quyền, kiểm tra bộ lọc, phép tính, đơn vị, ngày giờ và các trường quan trọng. Nếu bảng tổng hợp được tạo thủ công, cần giữ nguồn và cách tính để tái lập.

### 9.4. Tính xác thực và nguồn gốc

Xác định ai tạo hồ sơ, hệ thống nào tạo, thời điểm nào và hồ sơ có được tạo trong hoạt động bình thường hay lập sau theo yêu cầu. Tài liệu được lập sau cần được ghi rõ là giải thích hoặc tái dựng hiện tại, không mô tả như hồ sơ gốc của thời điểm trước.

### 9.5. Tính toàn vẹn

Giữ bản gốc, hạn chế sửa đổi, lưu lịch sử phiên bản và kiểm soát quyền truy cập. Với gói dữ liệu lớn hoặc nhạy cảm, có thể dùng checksum/hash và manifest để hỗ trợ xác minh tệp không bị thay đổi trong quá trình chuyển giao.

### 9.6. Tính nhất quán

So sánh bằng chứng với risk register, control register, incident record, báo cáo quản lý và các tài liệu liên quan. Nếu các nguồn mâu thuẫn, cần điều tra và giải thích thay vì chọn nguồn thuận lợi hơn.

### 9.7. Tính kịp thời

Kiểm tra bằng chứng có thuộc kỳ và mốc ngày yêu cầu không. Nếu dữ liệu được trích xuất sau kỳ, cần phân biệt thời điểm trích xuất với khoảng thời gian dữ liệu phản ánh.

## 10. Quản lý tổng thể và chọn mẫu

Nhiều thủ tục kiểm toán cần tổng thể đầy đủ trước khi chọn mẫu, chẳng hạn danh sách giao dịch, tài khoản, thay đổi hoặc ticket.

Khi cung cấp tổng thể:

- Xác định nguồn hệ thống và tiêu chí lọc.
- Xác định kỳ, trạng thái và loại bản ghi được bao gồm.
- Kiểm tra số lượng, bản ghi trùng và khoảng trống.
- Ghi cách xử lý dữ liệu bị loại và lý do.
- Bảo toàn bản xuất ban đầu và truy vấn.
- Không tự chọn một số hồ sơ thuận lợi rồi trình bày như tổng thể.
- Trao đổi nếu không thể xuất đầy đủ hoặc nguồn có giới hạn.

Nếu kiểm toán viên yêu cầu tổng thể để chọn mẫu, tổ chức cần cung cấp dữ liệu có thể sử dụng và cho phép kiểm toán viên lựa chọn mẫu theo phương pháp của họ. Nếu hai bên thống nhất một mẫu do tổ chức cung cấp vì lý do thực tế, cần ghi rõ phương pháp và giới hạn; không được trình bày mẫu thuận tiện như mẫu ngẫu nhiên hoặc đại diện khi không có cơ sở.

## 11. Phân loại và bảo vệ dữ liệu nhạy cảm

Bằng chứng kiểm toán có thể chứa dữ liệu cá nhân, thông tin khách hàng, bí mật kinh doanh, thông tin xác thực, cấu hình bảo mật, lỗ hổng, sơ đồ mạng hoặc dữ liệu hợp đồng. Trước khi gửi, cần phân loại và xác định quyền chia sẻ.

### Các câu hỏi cần kiểm tra

- Tài liệu có chứa dữ liệu cá nhân hoặc dữ liệu nhạy cảm không?
- Có bí mật, mật khẩu, token, private key hoặc thông tin xác thực không?
- Có thông tin an ninh có thể làm tăng rủi ro nếu bị lộ không?
- Có dữ liệu của khách hàng hoặc bên thứ ba bị ràng buộc bởi hợp đồng không?
- Có giới hạn về vị trí lưu trữ hoặc chuyển dữ liệu xuyên biên giới không?
- Người nhận và kênh chuyển giao có được phê duyệt không?
- Có thể giảm dữ liệu mà vẫn đáp ứng mục tiêu kiểm toán không?

### Redaction và masking

Có thể cần che hoặc giảm dữ liệu khi nội dung không cần thiết cho mục tiêu kiểm tra, nhưng việc này phải được thực hiện có kiểm soát.

Nguyên tắc:

- Chỉ che phần không cần thiết và được phép che.
- Không che trường trọng yếu mà kiểm toán viên cần kiểm tra.
- Ghi rõ phần đã redaction và lý do.
- Giữ bản gốc trong kho được kiểm soát.
- Ghi người thực hiện, người phê duyệt và phiên bản.
- Trao đổi với kiểm toán viên nếu việc che ảnh hưởng khả năng thực hiện thủ tục.

Không được dùng redaction để giấu ngoại lệ, finding hoặc thông tin bất lợi có liên quan. Nếu không thể cung cấp dữ liệu đầy đủ vì nghĩa vụ pháp lý hoặc hợp đồng, cần nêu căn cứ và thống nhất phương án hợp lệ, ví dụ kiểm tra tại chỗ, truy cập có giám sát hoặc cung cấp dữ liệu đã giảm định danh.

### Những dữ liệu không nên gửi qua kênh thông thường

Không gửi mật khẩu, private key, token còn hiệu lực hoặc bí mật truy cập qua email hay thư mục chia sẻ thông thường. Nếu kiểm toán cần xác minh cơ chế bảo vệ bí mật, có thể cung cấp chính sách, cấu hình đã che giá trị bí mật, kết quả kiểm tra hoặc một phiên làm việc có kiểm soát.

## 12. Phê duyệt và chuyển giao an toàn

Trước khi gửi, cần xác nhận nội dung, người nhận và kênh chuyển giao.

### Phê duyệt nội bộ

Người rà soát nên xác nhận:

- Đúng yêu cầu, đúng kỳ và đúng phạm vi.
- Tệp có thể mở, không lỗi và không chứa dữ liệu ngoài dự kiến.
- Tên tệp và nội dung mô tả chính xác.
- Có ghi nguồn, thời điểm và giới hạn cần thiết.
- Dữ liệu nhạy cảm đã được xử lý đúng chính sách.
- Việc chia sẻ được phép theo hợp đồng và nghĩa vụ.
- Người nhận thuộc nhóm được phép tiếp cận.
- Các ngoại lệ và nội dung chưa đáp ứng được ghi rõ.

### Kênh chuyển giao

Ưu tiên cổng audit portal hoặc kho chia sẻ được tổ chức phê duyệt, có xác thực, quyền truy cập giới hạn và log. Nếu phải dùng phương thức khác, cần xác nhận biện pháp bảo vệ, người nhận và thời hạn truy cập.

Khi chuyển giao, ghi:

- Request ID và Submission ID.
- Danh sách tệp và phiên bản.
- Người gửi, người nhận và người phê duyệt.
- Ngày giờ, kênh và quyền truy cập.
- Mã checksum nếu được dùng.
- Receipt hoặc xác nhận nhận tệp.
- Thời điểm thu hồi quyền hoặc đóng liên kết chia sẻ.

Không gửi cùng một gói bằng chứng đến nhiều người nhận ngoài danh sách đã phê duyệt. Nếu gửi nhầm, cần kích hoạt quy trình xử lý sự cố dữ liệu hoặc an ninh phù hợp, thu hồi quyền và đánh giá nghĩa vụ thông báo.

## 13. Quản lý câu hỏi bổ sung và phiên bản

Kiểm toán viên có thể yêu cầu làm rõ, dữ liệu bổ sung hoặc giải thích chênh lệch. Mỗi phản hồi cần liên kết với yêu cầu gốc và ghi nhận phiên bản.

Quy trình xử lý:

1. Ghi câu hỏi bổ sung với mã tham chiếu.
2. Xác định nội dung cần trả lời và thời hạn.
3. Phân công owner có kiến thức về nguồn.
4. Kiểm tra lại bằng chứng và đối chiếu với lần gửi trước.
5. Ghi rõ nội dung mới, nội dung thay thế hoặc phần giải thích.
6. Rà soát và phê duyệt theo cùng nguyên tắc như lần gửi đầu.
7. Chuyển giao phiên bản mới và ghi receipt.
8. Cập nhật request register và trạng thái.

Không ghi đè tệp cũ mà không lưu phiên bản. Nếu phát hiện bản gửi trước sai hoặc thiếu, cần thông báo rõ, giải thích ảnh hưởng và gửi bản sửa có nhận diện phiên bản.

### Trả lời câu hỏi của kiểm toán viên

Phản hồi nên ngắn gọn, trực tiếp và có tham chiếu:

- Trả lời đúng câu hỏi.
- Nêu nguồn và kỳ của bằng chứng.
- Chỉ ra mã tệp hoặc trang liên quan.
- Phân biệt sự kiện, giả định và giải thích.
- Nêu rõ phần chưa biết hoặc chưa xác minh.
- Không suy đoán thay cho owner hoặc bộ phận chuyên môn.

Nếu câu hỏi liên quan đến kết luận kiểm toán, management có thể cung cấp dữ kiện, giải thích và phản hồi chính thức. Kiểm toán viên chịu trách nhiệm độc lập về thủ tục và kết luận của họ.

## 14. Khi bằng chứng không tồn tại hoặc không thể cung cấp

Trong thực tế, một số hồ sơ có thể không tồn tại, đã hết thời hạn lưu, không thể trích xuất hoặc bị giới hạn bởi pháp luật/hợp đồng. Cần xử lý minh bạch.

### Cách xử lý

1. Xác minh tài liệu thực sự không tồn tại hay chỉ chưa tìm thấy.
2. Kiểm tra nguồn thay thế và hệ thống lưu trữ có liên quan.
3. Xác định nguyên nhân: chưa từng tạo, thất lạc, hết retention, lỗi kỹ thuật hay giới hạn chia sẻ.
4. Đánh giá tác động đến kiểm soát và mục tiêu kiểm toán.
5. Thông báo đầu mối kiểm toán và management.
6. Đề xuất bằng chứng thay thế nếu có, nêu rõ giới hạn.
7. Ghi nhận deficiency hoặc sự cố nếu việc thiếu hồ sơ phản ánh vấn đề kiểm soát.
8. Giao action owner và thời hạn nếu cần cải thiện.

### Bằng chứng thay thế

Tùy mục tiêu, có thể xem xét:

- Log từ hệ thống liên quan khác.
- Ticket, email phê duyệt hoặc bản ghi giao dịch.
- Xác nhận của bên thứ ba.
- Báo cáo hệ thống độc lập.
- Quan sát trực tiếp hoặc walkthrough.
- Kiểm tra lại cấu hình hiện tại, nếu phù hợp với câu hỏi.
- Tái dựng phân tích từ dữ liệu còn lại, có ghi rõ phương pháp và giới hạn.

Bằng chứng thay thế không tự động tương đương với hồ sơ gốc. Cần để kiểm toán viên đánh giá mức độ phù hợp. Không tạo tài liệu giả để lấp khoảng trống; một bản giải thích lập hôm nay phải mang ngày hiện tại và nói rõ dữ liệu lịch sử nào được dùng.

## 15. Trao đổi về phạm vi và bất đồng với kiểm toán viên

Có thể phát sinh bất đồng về phạm vi yêu cầu, tính đầy đủ của bằng chứng, mức độ nhạy cảm hoặc cách diễn giải. Nên giải quyết theo quy trình rõ ràng.

- Xác định chính xác yêu cầu và tiêu chí đang được áp dụng.
- Nêu dữ kiện, nghĩa vụ hoặc giới hạn liên quan.
- Giải thích bằng chứng hiện có và phần còn thiếu.
- Đề xuất phương án thay thế có thể đáp ứng mục tiêu.
- Ghi lại quyết định và người tham gia.
- Chuyển cấp khi bất đồng ảnh hưởng phạm vi, thời hạn hoặc nghĩa vụ.

Management không nên gây áp lực để kiểm toán viên thay đổi kết luận hoặc loại bỏ phát hiện chỉ vì kết quả bất lợi. Nếu management không đồng ý với finding, có thể gửi phản hồi bằng văn bản kèm dữ kiện, bằng chứng và lý do; kiểm toán viên sẽ đánh giá độc lập và ghi nhận quan điểm phù hợp.

## 16. Quản lý thời hạn và yêu cầu quá hạn

Thời hạn cần được thống nhất theo độ phức tạp, mức nhạy cảm, nguồn dữ liệu và yêu cầu kiểm tra. Audit liaison nên theo dõi các yêu cầu sắp đến hạn và chủ động gỡ vướng.

Các biện pháp:

- Thiết lập SLA nội bộ theo loại yêu cầu.
- Xác định yêu cầu ưu tiên cao hoặc ảnh hưởng đến lịch kiểm toán.
- Nhắc owner trước hạn và theo dõi mốc trung gian.
- Ghi rõ lý do chậm, phụ thuộc và phương án tạm thời.
- Chuyển cấp khi yêu cầu trọng yếu có nguy cơ trễ.
- Không đánh dấu hoàn tất khi chỉ mới gửi một phần.
- Báo kiểm toán viên sớm nếu cần thống nhất thời hạn mới.

Không nên tạo áp lực khiến owner bỏ qua bước kiểm tra hoặc gửi dữ liệu chưa được phê duyệt. Nếu phải cung cấp từng phần, hãy liệt kê phần đã gửi, phần còn thiếu và thời gian dự kiến.

## 17. Bảo quản, lưu giữ và đóng hồ sơ

Sau khi yêu cầu được đóng, tổ chức cần lưu hồ sơ theo chính sách retention, yêu cầu pháp lý, hợp đồng và legal hold. Không nên tự ý xóa tài liệu chỉ vì cuộc kiểm toán đã kết thúc.

Hồ sơ có thể gồm:

- Yêu cầu ban đầu và các lần làm rõ.
- Request register và lịch sử trạng thái.
- Bản gốc hoặc tham chiếu nguồn của bằng chứng.
- Bản trích xuất và thông tin nguồn gốc.
- Các phiên bản đã rà soát và gửi.
- Phê duyệt, receipt và log truy cập.
- Câu hỏi bổ sung và phản hồi.
- Các giới hạn, ngoại lệ và quyết định liên quan.
- Finding, management response và action plan.
- Quyết định retention, hoàn trả hoặc tiêu hủy.

### Đóng yêu cầu

Một yêu cầu chỉ nên đóng khi:

- Đã cung cấp nội dung đã thống nhất hoặc ghi nhận rõ phần không thể cung cấp.
- Kiểm toán viên đã xác nhận nhận hoặc hai bên đã thống nhất trạng thái cuối.
- Câu hỏi bổ sung đã được xử lý hoặc chuyển thành vấn đề theo dõi.
- Request register đã cập nhật đầy đủ tham chiếu và phiên bản.
- Quyền chia sẻ tạm thời đã được rà soát và thu hồi khi không còn cần.
- Hồ sơ đã được đưa vào kho lưu trữ có kiểm soát.

Đóng request không đồng nghĩa với việc finding liên quan đã được khắc phục. Các hành động sau kiểm toán cần tiếp tục được theo dõi trong hệ thống quản lý phát hiện.

## 18. Quản lý bằng chứng từ nhà cung cấp

Một số bằng chứng nằm ở bên thứ ba như cloud provider, SaaS, đơn vị xử lý dữ liệu hoặc nhà cung cấp dịch vụ bảo mật. Cần xác định quyền yêu cầu và cách lấy bằng chứng từ hợp đồng.

Nguồn có thể gồm:

- SOC 1/SOC 2 report hoặc báo cáo assurance tương đương.
- Chứng nhận ISO và phạm vi chứng nhận.
- SLA, báo cáo availability và incident summary.
- Kết quả kiểm thử hoặc đánh giá độc lập.
- Danh sách subservice organization và complementary user entity controls.
- Xác nhận về xử lý dữ liệu, vị trí và retention.
- Hồ sơ thay đổi, truy cập hỗ trợ và xử lý sự cố.

Khi nhận báo cáo của nhà cung cấp, cần kiểm tra:

- Pháp nhân, dịch vụ và môi trường có đúng phạm vi sử dụng không?
- Kỳ báo cáo có phù hợp với kỳ kiểm toán không?
- Có carve-out, qualification hoặc finding liên quan không?
- Có complementary user entity controls mà tổ chức phải thực hiện không?
- Báo cáo có nêu subservice organization không?
- Có bridge letter hoặc thông tin cập nhật khi kỳ báo cáo kết thúc trước kỳ cần xem xét không?
- Người nhận có quyền chia sẻ báo cáo theo điều khoản bảo mật không?

Một chứng chỉ hoặc báo cáo tổng quát không tự động chứng minh kiểm soát phía khách hàng đã được triển khai. Cần kết hợp bằng chứng của nhà cung cấp với cấu hình, quyền truy cập và hoạt động của chính tổ chức.

## 19. Rủi ro và kiểm soát trong chính quy trình cung cấp bằng chứng

Quy trình audit evidence cũng có rủi ro cần quản lý.

| Rủi ro | Hậu quả | Kiểm soát phù hợp |
|---|---|---|
| Gửi sai người nhận | Lộ dữ liệu hoặc bí mật | Whitelist người nhận, xác thực và phê duyệt |
| Gửi sai phiên bản | Kiểm toán dựa trên dữ liệu cũ hoặc không nhất quán | Version control, manifest và register |
| Thiếu tổng thể | Mẫu hoặc kết luận không đáng tin cậy | Xác minh nguồn, bộ lọc và số lượng |
| Chỉnh sửa không được ghi nhận | Mất tính toàn vẹn và khả năng giải trình | Bảo toàn bản gốc, audit trail và checksum khi phù hợp |
| Lộ thông tin xác thực | Tạo nguy cơ xâm nhập | Loại bỏ bí mật, dùng kênh an toàn và xử lý sự cố |
| Không phê duyệt chia sẻ | Vi phạm chính sách hoặc hợp đồng | Phân loại dữ liệu và approval workflow |
| Owner tự xác nhận thiếu challenge | Sai sót hoặc thiên lệch không được phát hiện | Rà soát độc lập theo mức độ trọng yếu |
| Trễ hạn | Ảnh hưởng lịch kiểm toán | SLA, cảnh báo và escalation |
| Xóa hồ sơ quá sớm | Mất khả năng giải trình hoặc vi phạm retention | Retention schedule và legal hold |
| Che giấu ngoại lệ | Kết luận kiểm toán sai lệch | Quy định trung thực, kênh escalation và trách nhiệm quản lý |

## 20. Chỉ số theo dõi quy trình cung cấp bằng chứng

Các chỉ số có thể giúp phát hiện nút thắt và cải thiện quy trình:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ yêu cầu được phân công đúng hạn | Khả năng tiếp nhận và điều phối |
| Tỷ lệ phản hồi đúng hạn | Mức đáp ứng lịch kiểm toán |
| Tỷ lệ yêu cầu phải gửi lại do sai/thiếu | Chất lượng thu thập và rà soát ban đầu |
| Tỷ lệ bằng chứng có nguồn gốc đầy đủ | Khả năng truy xuất và xác minh |
| Số yêu cầu quá hạn theo owner | Điểm nghẽn trách nhiệm |
| Thời gian trung bình từ nhận đến gửi | Hiệu quả xử lý |
| Số lần gửi nhầm hoặc vi phạm quyền truy cập | Hiệu quả bảo vệ dữ liệu |
| Tỷ lệ câu hỏi bổ sung được xử lý đúng SLA | Khả năng phối hợp và giải thích |
| Tỷ lệ yêu cầu đóng có receipt và hồ sơ đầy đủ | Chất lượng đóng hồ sơ |
| Số phát hiện liên quan đến thiếu hồ sơ | Mức trưởng thành của quản lý bằng chứng |

Không nên chỉ đặt mục tiêu giảm thời gian phản hồi. Nếu rút ngắn thời gian bằng cách bỏ qua kiểm tra, rủi ro sai lệch và lộ dữ liệu sẽ tăng. Chỉ số tốc độ cần được xem cùng chất lượng, tính toàn vẹn và an toàn.

## 21. Ví dụ thực hành: cung cấp bằng chứng rà soát quyền truy cập

Kiểm toán viên bên ngoài yêu cầu bằng chứng cho thấy quyền truy cập vào hệ thống CRM production được rà soát trong kỳ sáu tháng. Hệ thống có tài khoản nhân viên, tài khoản dịch vụ và tài khoản nhà cung cấp.

### Tiếp nhận và làm rõ

Audit liaison ghi yêu cầu AUD-AC-014, xác nhận kỳ, tenant, loại quyền, ngày chốt dữ liệu và định dạng. Hai bên làm rõ rằng cần tổng thể tài khoản tại ngày cuối kỳ, hồ sơ rà soát, các ngoại lệ và bằng chứng thu hồi quyền.

### Phân công

IAM owner chịu trách nhiệm trích xuất tài khoản; application owner cung cấp kết quả rà soát; HR hoặc vendor owner xác nhận thay đổi nhân sự và nhà cung cấp trong phạm vi được phép; Security rà soát dữ liệu nhạy cảm; management reviewer phê duyệt gói gửi.

### Thu thập và xác minh

Nhóm trích xuất danh sách từ IAM và đối chiếu với cloud/application inventory. Báo cáo ghi nguồn, thời điểm, bộ lọc và tổng số bản ghi. Nhóm phát hiện ba tài khoản dịch vụ không có owner và một tài khoản nhà cung cấp chưa được xác nhận trong kỳ.

### Rà soát và chuyển giao

Nhóm không loại các tài khoản ngoại lệ khỏi danh sách để làm tỷ lệ đạt cao hơn. Họ giữ bản xuất gốc, tạo bản trình bày có phân loại, ghi rõ các ngoại lệ, kèm ticket xử lý và biện pháp tạm thời. Security và management kiểm tra quyền chia sẻ; gói được chuyển qua audit portal và receipt được ghi vào register.

### Câu hỏi bổ sung

Kiểm toán viên hỏi vì sao một tài khoản dịch vụ vẫn hoạt động. IAM owner cung cấp mục đích kỹ thuật, owner nghiệp vụ, quyền hiện có, log sử dụng và kế hoạch thay thế. Nếu owner chưa xác định được, tổ chức phải nêu rõ thiếu sót và hành động đang thực hiện; không tạo xác nhận hồi tố.

### Đóng yêu cầu

Audit liaison cập nhật phiên bản, receipt và câu hỏi bổ sung. Finding liên quan đến tài khoản không có owner được chuyển sang action register riêng. Request có thể đóng khi kiểm toán viên đã nhận đủ phản hồi đã thống nhất, dù hành động khắc phục vẫn tiếp tục.

## 22. Mẫu request register và evidence manifest

### Mẫu request register

| Request ID | Yêu cầu | Owner | Kỳ/phạm vi | Hạn | Trạng thái | Evidence ref |
|---|---|---|---|---|---|---|
| AUD-AC-014 | Danh sách và rà soát quyền CRM | IAM owner | CRM production, 6 tháng | 15/05 | Under review | EV-AUD-014 |
| AUD-CHG-006 | Mẫu thay đổi production | IT operations | Quý 1 | 17/05 | Submitted | EV-AUD-021 |
| AUD-BKP-003 | Kết quả backup và restore test | Infrastructure owner | Hệ thống trọng yếu | 20/05 | Follow-up | EV-AUD-026 |

Các mã và ngày trong bảng chỉ là ví dụ.

### Mẫu evidence manifest

| Trường | Nội dung |
|---|---|
| Submission ID | Mã lần chuyển giao |
| Request ID | Yêu cầu gốc |
| File name | Tên tệp |
| Version | Phiên bản |
| Source system | Hệ thống nguồn |
| Extracted by | Người trích xuất |
| Extracted at | Thời điểm trích xuất và múi giờ |
| Period/filter | Kỳ và tiêu chí lọc |
| Record count | Số bản ghi hoặc trang |
| Classification | Mức độ nhạy cảm |
| Redaction | Nội dung đã che và lý do |
| Reviewer/approver | Người rà soát và phê duyệt |
| Hash/checksum | Giá trị xác minh tệp nếu áp dụng |
| Transfer channel | Kênh chuyển giao |
| Recipient/receipt | Người nhận và xác nhận nhận |

Manifest giúp người nhận hiểu tệp là gì, đến từ đâu và được xử lý thế nào. Nó không thay thế nội dung bằng chứng hoặc việc kiểm toán viên đánh giá tính phù hợp.

## 23. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Gửi tài liệu ngay khi nhận yêu cầu | Có thể sai kỳ, sai phạm vi hoặc lộ dữ liệu | Làm rõ và ghi register trước |
| Chỉ dùng email làm nơi theo dõi | Mất trạng thái, owner và lịch sử phiên bản | Dùng request register và kho lưu tập trung |
| Gửi bảng tổng hợp không có nguồn | Không thể xác minh dữ liệu | Ghi nguồn, truy vấn, thời điểm và tổng thể |
| Chỉ gửi mẫu thuận tiện | Có thể tạo hình ảnh sai về toàn bộ hoạt động | Cung cấp tổng thể khi được yêu cầu và để auditor chọn mẫu |
| Sửa hồ sơ gốc để dễ đọc | Mất tính toàn vẹn | Giữ bản gốc, tạo bản dẫn xuất có ghi nhận |
| Che cả ngoại lệ hoặc trường trọng yếu | Làm sai lệch thông tin kiểm toán | Chỉ redaction phần được phép, ghi lý do và trao đổi |
| Gửi thông tin xác thực cùng bằng chứng | Tăng nguy cơ xâm nhập | Loại bỏ bí mật và dùng phương thức xác minh an toàn |
| Đánh dấu Submitted là Closed | Bỏ sót câu hỏi bổ sung | Chờ receipt và cập nhật trạng thái thực tế |
| Không ghi nhận thiếu hồ sơ | Không xử lý nguyên nhân và residual risk | Ghi limitation, đánh giá tác động và action |
| Tự chọn bằng chứng có lợi | Làm giảm tính khách quan | Dùng tiêu chí thống nhất, ghi ngoại lệ và nguồn đầy đủ |
| Đóng request đồng nghĩa đóng finding | Bỏ dở việc khắc phục | Theo dõi action trong hệ thống riêng đến khi xác minh |

## Tự kiểm tra

Trước khi phê duyệt một gói bằng chứng, hãy tự hỏi:

- Yêu cầu, kỳ, phạm vi và mục tiêu kiểm toán đã rõ chưa?
- Evidence owner và người phê duyệt đã được phân công chưa?
- Bằng chứng đến từ nguồn có thẩm quyền và có ghi nguồn gốc không?
- Tổng thể, bộ lọc, số bản ghi và ngoại lệ đã được xác minh chưa?
- Bản gốc có được bảo toàn và phiên bản gửi có thể truy xuất không?
- Bằng chứng có liên quan, đầy đủ, chính xác và đúng kỳ không?
- Có dữ liệu cá nhân, bí mật hoặc thông tin an ninh cần bảo vệ không?
- Redaction có hợp lệ, giới hạn và được ghi nhận không?
- Người nhận và kênh chuyển giao có được phê duyệt không?
- Receipt, câu hỏi bổ sung và lịch sử phiên bản đã được lưu chưa?
- Nội dung thiếu hoặc không thể cung cấp đã được giải thích trung thực chưa?
- Hồ sơ đã được lưu theo retention và legal hold chưa?

Nếu có câu trả lời chưa rõ, cần bổ sung kiểm tra hoặc ghi rõ giới hạn trước khi gửi. Bằng chứng có giá trị khi người khác có thể hiểu nguồn, phạm vi, thời điểm, cách xử lý và mối liên hệ của nó với yêu cầu kiểm toán.

## Kết luận

Quản lý bằng chứng cung cấp là quy trình có kiểm soát để tiếp nhận, làm rõ, phân công, thu thập, xác minh, phê duyệt, chuyển giao và lưu vết bằng chứng cho kiểm toán bên ngoài. Quy trình cần có request register, owner rõ ràng, tiêu chí chất lượng, quản lý phiên bản, bảo vệ dữ liệu nhạy cảm và dấu vết chuyển giao.

Tổ chức phải bảo toàn tính trung thực và toàn vẹn của hồ sơ, công khai ngoại lệ và giới hạn, xử lý câu hỏi bổ sung có thể truy xuất và lưu tài liệu theo chính sách. Management chịu trách nhiệm về thông tin do tổ chức cung cấp; kiểm toán viên độc lập đánh giá bằng chứng và đưa ra kết luận trong phạm vi kiểm toán. Một quy trình minh bạch giúp cuộc kiểm toán hiệu quả hơn, giảm rủi ro rò rỉ dữ liệu và củng cố khả năng giải trình của tổ chức.
