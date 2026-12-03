# Chuẩn bị evidence cho audit

Trong chương **Bằng chứng kiểm soát**, chuẩn bị evidence cho audit là quá trình xác định, thu thập, kiểm tra, tổ chức và bảo vệ bằng chứng để chứng minh một kiểm soát đã được thiết kế, triển khai và vận hành theo yêu cầu trong phạm vi được đánh giá. Bằng chứng cần giúp người đánh giá hiểu kiểm soát nhằm đạt mục tiêu gì, áp dụng cho tài sản hoặc quy trình nào, ai thực hiện, thực hiện khi nào, kết quả ra sao và sai lệch được xử lý như thế nào.

Trong module **SECURITY_GOVERNANCE_RISK**, bằng chứng kiểm soát kết nối chính sách, vai trò, tài sản, rủi ro, hoạt động kiểm soát và quyết định xử lý. Chuẩn bị tốt giúp tổ chức chứng minh việc quản trị rủi ro an toàn thông tin bằng dữ liệu có nguồn gốc, đầy đủ và có thể kiểm tra; đồng thời phát hiện khoảng trống trong vận hành trước khi đánh giá độc lập diễn ra. Một gói evidence đáng tin cậy phản ánh đúng sự kiện đã xảy ra, có thể truy nguyên về nguồn và được chia sẻ theo quyền phù hợp.

## 1. Evidence cho audit là gì?

**Evidence (bằng chứng)** là thông tin hoặc tài liệu được sử dụng để hỗ trợ một nhận định, kết luận hoặc đánh giá. Trong audit an toàn thông tin, evidence có thể là hồ sơ phê duyệt, cấu hình hệ thống, nhật ký, báo cáo, kết quả kiểm thử, bản ghi giao dịch, biên bản rà soát, dữ liệu trích xuất hoặc xác nhận từ người có trách nhiệm.

**Chuẩn bị evidence cho audit** bao gồm các hoạt động:

1. Hiểu mục tiêu kiểm soát và yêu cầu cần chứng minh.
2. Xác định phạm vi, kỳ đánh giá và đối tượng thuộc phạm vi.
3. Xác định loại bằng chứng phù hợp với từng yêu cầu.
4. Thu thập bằng chứng từ nguồn có thẩm quyền.
5. Kiểm tra tính liên quan, đầy đủ, chính xác và tính toàn vẹn.
6. Liên kết bằng chứng với kiểm soát, tài sản, rủi ro và kỳ thực hiện.
7. Tổ chức chỉ mục, giải thích và lưu trữ có kiểm soát.
8. Cung cấp bằng chứng cho người đánh giá qua kênh được phép.
9. Theo dõi yêu cầu bổ sung, phát hiện và hành động khắc phục.

Evidence không chỉ là một tệp đính kèm. Người đánh giá cần hiểu tệp đó chứng minh điều gì và giới hạn của nó. Ví dụ, ảnh chụp màn hình cho thấy MFA đang được bật tại thời điểm chụp có thể hỗ trợ chứng minh cấu hình hiện tại, nhưng tự nó chưa chứng minh mọi tài khoản thuộc phạm vi đều được bảo vệ trong suốt kỳ audit.

## 2. Evidence chứng minh điều gì?

Một kiểm soát thường được xem xét ở ba khía cạnh: thiết kế, triển khai và vận hành.

| Khía cạnh | Câu hỏi audit thường đặt ra | Ví dụ bằng chứng |
|---|---|---|
| Thiết kế (design) | Kiểm soát có được thiết kế phù hợp với rủi ro và mục tiêu không? | Chính sách, quy trình, mô tả kiểm soát, ma trận trách nhiệm, tiêu chí và tần suất |
| Triển khai (implementation) | Kiểm soát đã được đưa vào hoạt động trên đúng phạm vi chưa? | Cấu hình hệ thống, danh sách tài sản, cấu hình IAM, biên bản triển khai, phê duyệt thay đổi |
| Vận hành (operating effectiveness) | Kiểm soát có được thực hiện nhất quán trong kỳ và tạo ra kết quả như thiết kế không? | Nhật ký thực hiện, hồ sơ rà soát, mẫu giao dịch, kết quả kiểm tra, bằng chứng xử lý sai lệch |

Ba khía cạnh liên quan nhưng không thay thế cho nhau. Một chính sách được phê duyệt chứng minh tổ chức đã thiết lập yêu cầu; nó không chứng minh yêu cầu được thực hiện trong thực tế. Một ảnh chụp cấu hình chứng minh trạng thái tại một thời điểm; nó không nhất thiết chứng minh hoạt động liên tục trong toàn bộ kỳ. Để đánh giá vận hành, cần evidence theo kỳ và theo phạm vi, chẳng hạn các lần rà soát quyền, log thực thi, kết quả và hành động sau rà soát.

## 3. Nguyên tắc của evidence đáng tin cậy

Bằng chứng nên đáp ứng các tiêu chí dưới đây. Mức độ cần thiết phụ thuộc vào mục tiêu, rủi ro và phương pháp audit.

### 3.1. Liên quan (relevance)

Bằng chứng phải hỗ trợ trực tiếp yêu cầu hoặc nhận định đang được kiểm tra. Tệp có tên phù hợp nhưng không liên quan đến kiểm soát, tài sản hoặc kỳ đánh giá sẽ không giúp chứng minh.

### 3.2. Đầy đủ (completeness)

Bằng chứng cần bao phủ toàn bộ phạm vi đã xác định hoặc nêu rõ giới hạn. Nếu kiểm soát áp dụng cho 120 máy chủ nhưng báo cáo chỉ có 90 máy, phải giải thích 30 máy còn lại và đánh giá ảnh hưởng đến kết luận.

### 3.3. Chính xác (accuracy)

Thông tin phải phản ánh đúng dữ liệu nguồn, phép tính, thời gian và trạng thái. Cần kiểm tra công thức, bộ lọc, truy vấn, múi giờ và cách chuyển đổi dữ liệu.

### 3.4. Có nguồn gốc (provenance)

Cần biết bằng chứng được tạo từ hệ thống nào, ai trích xuất, khi nào, bằng cách nào và phiên bản nào. Bằng chứng không có nguồn rõ ràng khó được xác minh độc lập.

### 3.5. Toàn vẹn (integrity)

Bằng chứng phải được bảo vệ khỏi thay đổi hoặc xóa trái phép. Có thể sử dụng quyền truy cập, kho lưu trữ có kiểm soát, nhật ký thao tác, phiên bản và mã băm để hỗ trợ kiểm tra tính toàn vẹn.

### 3.6. Kịp thời (timeliness)

Bằng chứng phải thuộc đúng kỳ hoặc thời điểm liên quan. Một cấu hình hiện tại không tự động chứng minh cấu hình đó đã tồn tại từ đầu kỳ.

### 3.7. Có thể truy nguyên (traceability)

Người đánh giá có thể lần từ yêu cầu đến kiểm soát, từ kiểm soát đến lần thực hiện, từ kết quả đến bằng chứng và hành động khắc phục.

### 3.8. Có thể đọc và hiểu (readability)

Bằng chứng cần có ngữ cảnh, tiêu đề, chú giải, đơn vị, thời gian và mô tả đủ để người không trực tiếp vận hành vẫn hiểu được.

### 3.9. Được bảo vệ phù hợp (confidentiality)

Evidence có thể chứa dữ liệu cá nhân, thông tin khách hàng, cấu hình nhạy cảm hoặc bí mật xác thực. Chỉ chia sẻ phần cần thiết với người được phép, qua kênh bảo mật và theo yêu cầu lưu giữ.

Không có một loại bằng chứng luôn tốt nhất trong mọi trường hợp. Độ tin cậy phụ thuộc vào nguồn, cách tạo, quyền kiểm soát nguồn, mức độ độc lập, phạm vi và mục tiêu kiểm tra.

## 4. Phân loại nguồn evidence

Bằng chứng có thể đến từ nhiều nguồn. Cần hiểu ưu điểm và giới hạn của từng loại để kết hợp phù hợp.

| Loại evidence | Ví dụ | Điểm cần kiểm tra |
|---|---|---|
| Tài liệu quản trị | Chính sách, tiêu chuẩn, quy trình, quyết định, biên bản | Phiên bản, hiệu lực, phê duyệt và phạm vi áp dụng |
| Bằng chứng hệ thống | Cấu hình IAM, firewall, EDR, SIEM, backup, cloud | Nguồn, thời điểm trích xuất, phạm vi và quyền quản trị |
| Nhật ký (logs) | Nhật ký đăng nhập, thay đổi, truy cập, thực thi job | Đồng bộ thời gian, tính đầy đủ, khả năng sửa đổi và thời hạn lưu |
| Hồ sơ nghiệp vụ | Ticket, yêu cầu thay đổi, hồ sơ cấp quyền, biên bản đối soát | Người yêu cầu, người duyệt, trạng thái và dấu thời gian |
| Báo cáo kiểm tra | Báo cáo quét lỗ hổng, kiểm thử khôi phục, đánh giá cấu hình | Phương pháp, phạm vi, công cụ, phiên bản và kết quả |
| Bằng chứng từ bên thứ ba | Báo cáo bảo đảm, chứng nhận, SLA, xác nhận nhà cung cấp | Phạm vi, kỳ, ngoại lệ, độ độc lập và trách nhiệm |
| Phỏng vấn hoặc xác nhận | Trả lời của control owner, operator hoặc quản lý | Vai trò, kiến thức trực tiếp và bằng chứng hỗ trợ |
| Quan sát trực tiếp | Quan sát thao tác, quy trình hoặc cấu hình đang vận hành | Thời điểm, người quan sát, phạm vi và giới hạn của lần quan sát |

Lời giải thích hoặc phỏng vấn có thể giúp hiểu quy trình và tìm ra nguồn bằng chứng, nhưng với các khẳng định quan trọng cần đối chiếu tài liệu hoặc dữ liệu hỗ trợ. Tương tự, báo cáo do bên thứ ba phát hành có thể hữu ích nhưng phải kiểm tra đúng dịch vụ, địa điểm, thời kỳ và các ngoại lệ được nêu.

## 5. Xác định yêu cầu audit và phạm vi evidence

Trước khi thu thập, cần chuyển yêu cầu audit thành các câu hỏi có thể kiểm chứng.

Một yêu cầu thường có các thành phần:
- **Tiêu chí (criteria):** chính sách, tiêu chuẩn, quy định, hợp đồng hoặc mục tiêu kiểm soát cần đáp ứng.
- **Kiểm soát (control):** hoạt động hoặc cơ chế được tổ chức thiết kế để đáp ứng tiêu chí.
- **Đối tượng (population):** tài sản, tài khoản, giao dịch, thay đổi hoặc lần thực hiện thuộc phạm vi.
- **Kỳ (period):** khoảng thời gian được kiểm tra.
- **Thủ tục (procedure):** cách người đánh giá kiểm tra.
- **Evidence expected:** loại bằng chứng cần cung cấp.
- **Đầu mối (owner/contact):** người chịu trách nhiệm giải thích và cung cấp.
- **Tiêu chí kết luận:** điều kiện để xác định đạt, không đạt hoặc chưa đủ bằng chứng.

Ví dụ, yêu cầu “rà soát quyền truy cập định kỳ” cần được cụ thể hóa:
- Hệ thống nào thuộc phạm vi?
- Nhóm tài khoản nào phải được rà soát?
- Kỳ audit gồm những tháng nào?
- Tần suất và hạn hoàn thành theo chính sách là gì?
- Ai thực hiện, ai phê duyệt?
- Bằng chứng nào cho thấy danh sách đầu vào đầy đủ?
- Kết quả rà soát và quyền bị thu hồi được ghi nhận ở đâu?
- Sai lệch quá hạn được xử lý ra sao?

Nếu yêu cầu audit chưa rõ, cần làm rõ với audit lead hoặc người phụ trách trước khi trích xuất hàng loạt. Không nên tự thu thập lượng lớn dữ liệu không có mục đích vì điều đó làm tăng rủi ro lộ lọt và khó quản lý.

## 6. Xây dựng ma trận yêu cầu và evidence

Ma trận evidence giúp liên kết tiêu chí audit với kiểm soát và tài liệu thực tế. Mỗi dòng nên tương ứng với một yêu cầu hoặc một phần có thể kiểm tra độc lập.

| Trường | Nội dung |
|---|---|
| Audit ID / Request ID | Mã yêu cầu audit |
| Criteria | Tiêu chí hoặc điều khoản cần chứng minh |
| Control ID | Mã kiểm soát liên quan |
| Control objective | Mục tiêu kiểm soát |
| Scope | Hệ thống, tài sản, đơn vị hoặc đối tượng |
| Period | Kỳ được đánh giá |
| Evidence required | Loại bằng chứng cần có |
| Evidence owner | Người chịu trách nhiệm cung cấp |
| Source system | Hệ thống nguồn |
| Evidence reference | Tên tệp hoặc đường dẫn trong kho được phép |
| Validation | Kết quả kiểm tra tính đầy đủ và chính xác |
| Status | Chưa thu thập, đang chuẩn bị, chờ xác minh, sẵn sàng, đã gửi hoặc cần bổ sung |
| Gap / action | Khoảng trống, người xử lý và thời hạn |
| Reviewer note | Ghi chú kiểm tra và kết luận liên quan |

Ví dụ ma trận rút gọn:

| Yêu cầu | Kiểm soát | Evidence cần chuẩn bị | Owner |
|---|---|---|---|
| Quyền quản trị được phê duyệt | Cấp quyền đặc quyền | Ticket yêu cầu, phê duyệt, nhật ký cấp quyền | IAM owner |
| Quyền được rà soát định kỳ | Access review | Danh sách đầy đủ, xác nhận của owner, ticket thu hồi | System owner |
| Lỗ hổng được xử lý theo thời hạn | Vulnerability management | Báo cáo quét, mức độ, ticket, kết quả quét lại | Security operations |
| Sao lưu có thể khôi phục | Backup and recovery | Báo cáo job, kết quả restore test, sai lệch và khắc phục | Infrastructure owner |
| Thay đổi được phê duyệt | Change management | Change request, đánh giá tác động, phê duyệt, triển khai và kiểm tra | Change owner |

Ma trận nên được quản lý phiên bản. Khi phạm vi hoặc yêu cầu thay đổi, cần cập nhật người chịu trách nhiệm, evidence cần thiết và lịch sử thay đổi.

## 7. Lập kế hoạch thu thập evidence

Không nên chờ đến sát ngày audit mới bắt đầu tìm bằng chứng. Một kế hoạch thu thập giúp phân bổ công việc, phát hiện nguồn thiếu và xử lý khoảng trống kịp thời.

Các bước đề xuất:

1. **Nhận yêu cầu:** ghi mã yêu cầu, người yêu cầu, kỳ và thời hạn.
2. **Phân tích tiêu chí:** xác định chính xác điều cần chứng minh.
3. **Lập danh sách kiểm soát:** liên kết yêu cầu với Control ID và owner.
4. **Xác định nguồn:** chọn hệ thống hoặc hồ sơ có thẩm quyền.
5. **Xác định population:** lập danh sách đầy đủ đối tượng và kỳ cần kiểm tra.
6. **Phân công:** giao owner, reviewer và hạn cung cấp.
7. **Thu thập:** trích xuất hoặc nhận tài liệu theo quy trình được phép.
8. **Xác minh:** kiểm tra phạm vi, nguồn, thời gian, tính toàn vẹn và nội dung.
9. **Xử lý khoảng trống:** yêu cầu bổ sung hoặc ghi rõ giới hạn và hành động.
10. **Đóng gói:** tạo chỉ mục, chú giải, phiên bản và liên kết.
11. **Rà soát trước khi gửi:** kiểm tra quyền chia sẻ, dữ liệu nhạy cảm và tính nhất quán.
12. **Theo dõi yêu cầu bổ sung:** ghi nhận câu hỏi, phản hồi, evidence mới và trạng thái.

Nên bắt đầu từ các kiểm soát có rủi ro cao, phạm vi lớn hoặc phụ thuộc nhiều hệ thống. Việc này tạo đủ thời gian xử lý dữ liệu thiếu, lỗi tích hợp và bằng chứng cần xác nhận từ bên thứ ba.

## 8. Thu thập evidence từ hệ thống nguồn

Evidence hệ thống thường có giá trị cao khi được trích xuất trực tiếp từ nguồn có thẩm quyền và giữ lại ngữ cảnh cần thiết.

Khi trích xuất, ghi nhận:
- Tên hệ thống và môi trường (production, staging, tenant hoặc account).
- Chủ sở hữu hệ thống và người thực hiện trích xuất.
- Thời điểm trích xuất, múi giờ và khoảng thời gian dữ liệu.
- Bộ lọc, truy vấn, điều kiện và tham số được sử dụng.
- Phạm vi bản ghi và số lượng kết quả.
- Phiên bản công cụ hoặc báo cáo nếu có.
- Cách dữ liệu được xuất và lưu.
- Các lỗi, giới hạn hoặc phần dữ liệu không thể truy xuất.

Ví dụ, khi xuất danh sách tài khoản đặc quyền từ IAM, cần ghi tenant, nhóm được lọc, trạng thái tài khoản, thời điểm xuất và tổng số bản ghi. Nếu danh sách được xử lý bằng bảng tính, giữ lại bản xuất gốc và ghi nhận mọi bước lọc hoặc biến đổi. Không chỉ gửi bảng đã chỉnh sửa mà không có cách tái tạo.

Với nhật ký, cần xác định hệ thống có đồng bộ thời gian, có khoảng mất log, có chính sách xoay vòng và có quyền sửa hoặc xóa hay không. Nếu log được tổng hợp qua SIEM, cần hiểu nguồn nào gửi dữ liệu, thời gian trễ và cách phát hiện nguồn bị mất kết nối.

## 9. Kiểm tra tính đầy đủ và chính xác của dữ liệu

Bằng chứng có thể trông hợp lý nhưng vẫn thiếu phạm vi hoặc sai do bộ lọc. Cần kiểm tra trước khi dùng.

### 9.1. Kiểm tra population

Population là toàn bộ đối tượng có thể thuộc phạm vi của thủ tục audit. Ví dụ, population của rà soát quyền có thể là tất cả tài khoản đặc quyền tồn tại trong kỳ, không chỉ những tài khoản được người quản lý gửi đến.

Kiểm tra:
- Nguồn danh sách có phải nguồn chính thức không?
- Có bao gồm mọi hệ thống và đơn vị trong phạm vi không?
- Có tài khoản dịch vụ, tài khoản khẩn cấp và tài khoản nhà cung cấp không?
- Có bản ghi trùng hoặc bản ghi bị loại không?
- Có giải thích tiêu chí bao gồm và loại trừ không?
- Tổng số bản ghi có đối chiếu với hệ thống quản lý tài sản hoặc IAM không?

### 9.2. Kiểm tra kỳ

Xác nhận dữ liệu bắt đầu và kết thúc đúng kỳ audit. Kiểm tra múi giờ, ngày bắt đầu/kết thúc, dữ liệu phát sinh sát ranh giới kỳ và thời điểm trích xuất.

### 9.3. Kiểm tra độ chính xác

Đối chiếu mẫu bản ghi với hệ thống nguồn. Kiểm tra công thức, trường dữ liệu, đơn vị, trạng thái và phép tính. Với báo cáo tổng hợp, cần xác minh cách tính và dữ liệu đầu vào.

### 9.4. Kiểm tra tính nhất quán

So sánh dữ liệu giữa các nguồn liên quan. Ví dụ, danh sách tài khoản từ IAM nên được đối chiếu với danh mục hệ thống, hồ sơ nhân sự hoặc danh sách nhà cung cấp phù hợp. Chênh lệch phải được giải thích thay vì tự loại bỏ.

### 9.5. Ghi nhận giới hạn

Nếu nguồn không thể cung cấp dữ liệu đầy đủ, ghi rõ phần thiếu, nguyên nhân, thời gian ảnh hưởng và tác động đến kết luận. Không nên tuyên bố population đầy đủ khi chưa có căn cứ.

## 10. Bằng chứng cho kiểm soát thủ công, tự động và kết hợp

Loại kiểm soát quyết định cách chuẩn bị bằng chứng.

| Loại kiểm soát | Bằng chứng thường cần | Điểm cần xác minh |
|---|---|---|
| Thủ công (manual) | Biểu mẫu, danh sách, phê duyệt, biên bản, chữ ký hoặc xác nhận | Ai thực hiện, ai kiểm tra, ngày giờ và thủ tục đã làm |
| Tự động (automated) | Cấu hình, rule, log, kết quả job, phiên bản và trạng thái giám sát | Rule hoạt động trong kỳ, dữ liệu đầu vào đầy đủ, thay đổi được kiểm soát |
| Kết hợp (IT-dependent manual) | Bằng chứng hệ thống tạo dữ liệu và hồ sơ người dùng rà soát, phê duyệt | Báo cáo đầu vào chính xác và bước đánh giá của con người được thực hiện |
| Kiểm soát từ bên thứ ba | Báo cáo bảo đảm, SLA, hợp đồng, kết quả đánh giá và xác nhận | Phạm vi dịch vụ, kỳ báo cáo, ngoại lệ và trách nhiệm của tổ chức |

Với kiểm soát tự động, cần chứng minh cấu hình liên quan có hiệu lực trong kỳ và thay đổi được quản lý. Một ảnh chụp cấu hình hiện tại không đủ nếu audit yêu cầu bằng chứng lịch sử. Có thể cần change log, configuration history hoặc báo cáo kiểm soát thay đổi.

Với kiểm soát thủ công, cần bằng chứng cho từng lần thực hiện hoặc mẫu được chọn. Một quy trình được ký duyệt không chứng minh người vận hành đã thực hiện đúng từng kỳ.

## 11. Chứng minh tần suất và hoạt động trong suốt kỳ

Nhiều kiểm soát có yêu cầu hằng ngày, hằng tháng hoặc hằng quý. Evidence phải cho thấy hoạt động đã được thực hiện trong các kỳ liên quan, không chỉ ở thời điểm audit.

Ví dụ với rà soát quyền hằng quý:
- Danh sách population tại từng kỳ.
- Ngày gửi và ngày hoàn thành rà soát.
- Người xác nhận và vai trò.
- Quyết định giữ, sửa hoặc thu hồi quyền.
- Ticket hoặc nhật ký chứng minh hành động đã thực hiện.
- Kiểm tra độc lập hoặc phê duyệt nếu quy trình yêu cầu.
- Danh sách kỳ bị bỏ lỡ hoặc hoàn thành trễ.
- Biện pháp xử lý và quyết định ngoại lệ nếu có.

Nếu audit kiểm tra 12 tháng, chỉ cung cấp một biên bản quý cuối không chứng minh được kiểm soát vận hành đủ bốn kỳ. Nếu một kỳ không thực hiện, phải ghi rõ và đánh giá ảnh hưởng; không tạo tài liệu hồi tố để lấp khoảng trống.

## 12. Bằng chứng về sai lệch và hành động khắc phục

Evidence không chỉ gồm kết quả đạt. Sai lệch và cách xử lý cũng là phần quan trọng để đánh giá hiệu lực kiểm soát.

Một hồ sơ sai lệch nên có:
- Mã phát hiện hoặc ticket.
- Kiểm soát và kỳ liên quan.
- Mô tả sự kiện hoặc sai lệch.
- Thời điểm phát hiện và nguồn.
- Tác động, mức độ và tài sản liên quan.
- Người chịu trách nhiệm.
- Hành động khắc phục hoặc biện pháp bù đắp.
- Hạn hoàn thành và trạng thái.
- Bằng chứng xác minh sau khắc phục.
- Quyết định chấp nhận rủi ro nếu có và đúng thẩm quyền.

Nếu có phát hiện nhưng không có bằng chứng xử lý, không nên chỉ bỏ phát hiện khỏi gói evidence để làm báo cáo đẹp hơn. Cần cung cấp hồ sơ trung thực, giải thích trạng thái và ghi rõ phần còn mở.

## 13. Chuẩn hóa tên tệp, cấu trúc thư mục và chỉ mục

Một gói evidence có cấu trúc giúp người đánh giá tìm nhanh và giảm nhầm lẫn. Tổ chức nên có quy ước đặt tên nhất quán.

Ví dụ quy ước tên:

```text
<AuditID>_<ControlID>_<EvidenceType>_<Scope>_<Period>_<Version>.<ext>
```

Ví dụ:

```text
AUD-2026-04_CTL-IAM-03_AccessReview_CoreBanking_2026Q1_v1.xlsx
AUD-2026-04_CTL-IAM-03_Approval_CoreBanking_2026Q1_v1.pdf
AUD-2026-04_CTL-IAM-03_RevocationLogs_CoreBanking_2026Q1_v1.csv
```

Tên cần đủ nhận diện nhưng không đưa thông tin bí mật hoặc dữ liệu cá nhân vào tên tệp.

Cấu trúc thư mục tham khảo:

```text
AUD-2026-04/
  00_Index/
    evidence-register.xlsx
    scope-and-period.md
  01_Governance/
    policies/
    approvals/
  02_Control_Design/
    control-descriptions/
    procedures/
  03_Operating_Evidence/
    IAM/
    Vulnerability/
    Backup/
    Change/
  04_Findings_and_Actions/
  05_Third_Party/
  06_Submission/
```

Cấu trúc này chỉ là ví dụ. Cần dùng kho lưu trữ được tổ chức phê duyệt, áp dụng quyền truy cập, mã hóa và chính sách lưu giữ. Không tự tạo bản sao ở thư mục cá nhân hoặc dịch vụ chia sẻ công khai.

Chỉ mục evidence nên có:
- Evidence ID.
- Audit Request ID.
- Control ID.
- Tên tệp và phiên bản.
- Mô tả nội dung.
- Nguồn và ngày trích xuất.
- Kỳ và phạm vi.
- Owner.
- Trạng thái xác minh.
- Mức phân loại và quyền chia sẻ.
- Ghi chú về giới hạn hoặc redaction.

## 14. Ví dụ cấu trúc evidence register

Một bảng chỉ mục có thể được tổ chức như sau:

| Evidence ID | Control ID | Tên tệp | Kỳ | Nguồn | Owner | Trạng thái |
|---|---|---|---|---|---|---|
| EV-001 | CTL-IAM-03 | AccessReview_2026Q1.xlsx | 2026 Q1 | IAM + workflow | IAM owner | Đã xác minh |
| EV-002 | CTL-IAM-03 | Approval_2026Q1.pdf | 2026 Q1 | Workflow | System owner | Đã xác minh |
| EV-003 | CTL-IAM-03 | RevocationLogs_2026Q1.csv | 2026 Q1 | IAM logs | IAM operator | Chờ kiểm tra |
| EV-004 | CTL-VUL-02 | VulnerabilityReport_2026Q1.pdf | 2026 Q1 | Scanner | Security operations | Đã xác minh |
| EV-005 | CTL-BKP-01 | RestoreTest_2026Q1.pdf | 2026 Q1 | Backup platform | Infrastructure owner | Cần bổ sung phạm vi |

Trạng thái cần phản ánh tiến độ chuẩn bị, không phải kết luận audit. “Đã xác minh” nghĩa là người chuẩn bị đã thực hiện bước kiểm tra nội bộ theo tiêu chí; audit lead vẫn có quyền đánh giá độc lập và yêu cầu thêm thông tin.

Có thể dùng mẫu dữ liệu dạng YAML hoặc JSON để lưu metadata, nhưng cần chọn một định dạng thống nhất và bảo đảm hệ thống có thể đọc, kiểm soát phiên bản.

```yaml
evidence_id: EV-001
audit_request_id: AUD-2026-04-REQ-07
control_id: CTL-IAM-03
title: Quarterly privileged access review
source_system: IAM workflow
scope: Core banking production privileged accounts
period:
  start: 2026-01-01
  end: 2026-03-31
extracted_at: 2026-04-03T09:30:00+07:00
prepared_by: iam_evidence_owner
validated_by: control_reviewer
status: validated
file_reference: AUD-2026-04/03_Operating_Evidence/IAM/EV-001.xlsx
limitations: []
```

Giá trị trong ví dụ chỉ minh họa cấu trúc. Khi áp dụng, cần dùng mã, tên vai trò, đường dẫn và thời gian thực tế của tổ chức.

## 15. Bảo vệ tính toàn vẹn và nguồn gốc của evidence

Evidence có thể bị nghi ngờ nếu không chứng minh được nó đến từ nguồn nào và có bị thay đổi sau khi thu thập hay không.

Các biện pháp phù hợp gồm:
- Lưu bản xuất gốc ở chế độ chỉ đọc hoặc kho có kiểm soát.
- Giới hạn người có quyền tạo, sửa, duyệt và xóa.
- Ghi nhật ký truy cập và thay đổi.
- Giữ thông tin về truy vấn, bộ lọc, tham số và công cụ xuất.
- Dùng phiên bản hoặc mã định danh cho từng bản evidence.
- Tạo mã băm (hash) cho tệp quan trọng khi quy trình yêu cầu.
- Đối chiếu mã băm khi chuyển hoặc nhận tệp.
- Ghi rõ mọi bước chuyển đổi, lọc, tổng hợp hoặc che dữ liệu.
- Không sửa trực tiếp bản gốc; tạo bản làm việc riêng có ghi nhận.
- Lưu bản gốc và bản cung cấp theo chính sách lưu giữ.

Ví dụ PowerShell để tính SHA-256 cho một tệp:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath ".\EV-001.xlsx"
```

Mã băm giúp phát hiện thay đổi nội dung tệp sau thời điểm tính, nhưng không tự chứng minh tệp ban đầu là chính xác hoặc đến từ nguồn đáng tin cậy. Cần kết hợp hash với nguồn, thời điểm, quyền truy cập và lịch sử thu thập.

## 16. Xử lý ảnh chụp màn hình, log và dữ liệu trích xuất

### 16.1. Ảnh chụp màn hình

Ảnh chụp có thể minh họa giao diện hoặc cấu hình, nhưng dễ thiếu ngữ cảnh. Nên giữ:
- Tên hệ thống, môi trường và trang hoặc chức năng.
- Thời điểm chụp và múi giờ.
- Người thực hiện.
- Bộ lọc hoặc phạm vi đang hiển thị.
- Giải thích trường nào chứng minh yêu cầu.
- Liên kết đến nguồn dữ liệu hoặc báo cáo gốc nếu có.

Không nên cắt ảnh đến mức mất thông tin định danh, thời gian hoặc phạm vi cần thiết. Nếu cần che thông tin nhạy cảm, lưu bản gốc trong kho được phép và ghi nhận bản đã che dùng cho audit.

### 16.2. Nhật ký hệ thống

Log cần được trích xuất theo khoảng thời gian và nguồn xác định. Kiểm tra:
- Đồng bộ thời gian và múi giờ.
- Khoảng mất dữ liệu hoặc nguồn không gửi log.
- Bộ lọc và điều kiện truy vấn.
- Quyền quản trị có thể sửa hoặc xóa log.
- Chính sách lưu giữ và luân chuyển.
- Cách liên kết sự kiện với tài khoản, hệ thống và ticket.

Một tập log lớn mà không có truy vấn, bộ lọc hoặc hướng dẫn đọc sẽ khó kiểm tra. Nên cung cấp phần giải thích về trường dữ liệu, mã sự kiện và cách xác định các bản ghi liên quan.

### 16.3. Bảng tính và dữ liệu trích xuất

Khi dùng Excel hoặc CSV:
- Giữ bản xuất gốc.
- Ghi nguồn, thời gian và bộ lọc.
- Ghi công thức hoặc bước xử lý.
- Không xóa hàng bị loại mà không lưu tiêu chí.
- Kiểm tra tổng số bản ghi trước và sau xử lý.
- Đối chiếu mẫu với hệ thống nguồn.
- Tránh công thức ẩn, liên kết ngoài không kiểm soát và tab không giải thích.
- Bảo vệ dữ liệu cá nhân và thông tin nhạy cảm.

Nếu dữ liệu được tổng hợp từ nhiều hệ thống, ghi rõ cách ghép khóa, xử lý bản ghi trùng và trường hợp không khớp.

## 17. Lựa chọn mẫu và chứng minh phạm vi

Một số thủ tục audit không kiểm tra toàn bộ population mà chọn mẫu. Khi đó, cần lưu thông tin để người đánh giá hiểu mẫu được chọn như thế nào.

Hồ sơ mẫu nên nêu:
- Population đầy đủ và nguồn tạo population.
- Kỳ và phạm vi.
- Tổng số phần tử.
- Phương pháp chọn mẫu: ngẫu nhiên, theo rủi ro, theo thuộc tính hoặc theo phán đoán.
- Tiêu chí chọn và lý do.
- Kích thước mẫu và người chọn.
- Các phần tử được chọn và bằng chứng tương ứng.
- Kết quả kiểm tra từng phần tử.
- Sai lệch phát hiện và cách đánh giá ảnh hưởng.

Không tự ý chọn những trường hợp dễ đạt để thay cho mẫu do audit lead lựa chọn. Nếu có phần tử không thể cung cấp, ghi lý do và để người đánh giá quyết định thay thế hoặc mở rộng thủ tục.

Mẫu chỉ có ý nghĩa khi population đầy đủ và phương pháp phù hợp. Một mẫu tốt từ danh sách thiếu vẫn có thể dẫn đến kết luận sai.

## 18. Bảo vệ dữ liệu nhạy cảm khi cung cấp evidence

Evidence có thể chứa thông tin cá nhân, dữ liệu khách hàng, bí mật kinh doanh, cấu hình bảo mật hoặc thông tin xác thực. Cần cân bằng giữa khả năng kiểm tra và nghĩa vụ bảo vệ dữ liệu.

Trước khi chia sẻ:
1. Xác định phân loại dữ liệu và người nhận có quyền truy cập.
2. Chỉ cung cấp trường và bản ghi cần thiết cho mục tiêu audit.
3. Che hoặc loại bỏ thông tin không cần thiết theo quy định.
4. Không gửi mật khẩu, token, private key, secret hoặc thông tin xác thực đang hoạt động.
5. Dùng kho lưu trữ hoặc kênh truyền được phê duyệt.
6. Áp dụng quyền truy cập theo người nhận và thời hạn.
7. Ghi nhận ai đã nhận, khi nào và phiên bản nào.
8. Thu hồi quyền chia sẻ khi hết nhu cầu.
9. Lưu bằng chứng về việc cung cấp và xử lý yêu cầu.

Redaction không được làm sai lệch ý nghĩa bằng chứng. Nếu che một trường làm mất khả năng kiểm tra, cần trao đổi với audit lead để thống nhất phương án thay thế, chẳng hạn kiểm tra tại chỗ hoặc cung cấp bản đã che một phần với bản gốc được giữ trong môi trường kiểm soát.

Không gửi evidence qua email cá nhân, liên kết công khai hoặc dịch vụ lưu trữ chưa được phê duyệt. Nếu phát hiện gửi nhầm hoặc lộ dữ liệu, xử lý theo quy trình sự cố của tổ chức.

## 19. Quản lý yêu cầu bổ sung và câu hỏi của auditor

Audit thường có câu hỏi tiếp theo sau khi xem evidence ban đầu. Cần quản lý chúng như các yêu cầu có trạng thái và owner riêng.

Một quy trình phản hồi:
- Ghi mã câu hỏi hoặc request mới.
- Liên kết với yêu cầu audit và evidence đã gửi.
- Làm rõ chính xác thông tin cần bổ sung.
- Giao owner và thời hạn.
- Xác định nguồn dữ liệu bổ sung.
- Kiểm tra tính nhất quán với evidence đã cung cấp.
- Ghi phiên bản và lý do bổ sung.
- Cập nhật chỉ mục và trạng thái gửi.
- Lưu câu trả lời và kết quả trao đổi.

Nếu evidence ban đầu có sai sót, cần báo rõ và cung cấp bản sửa với lịch sử. Không âm thầm thay thế tệp đã gửi vì điều đó làm mất dấu vết và có thể ảnh hưởng đến tính tin cậy.

Nếu không có bằng chứng hoặc bằng chứng không thể tái tạo, cần nói rõ giới hạn, giải thích nguyên nhân và đề xuất nguồn thay thế hoặc hành động khắc phục. Không được tạo tài liệu giả, chỉnh ngày hoặc dựng lại một lần kiểm soát chưa từng diễn ra.

## 20. Quy trình rà soát gói evidence trước khi gửi

Trước khi gửi, thực hiện một vòng kiểm tra độc lập hoặc kiểm tra chéo phù hợp.

### Nội dung và phạm vi
- Mỗi yêu cầu có evidence tương ứng hoặc ghi nhận khoảng trống.
- Evidence đúng kỳ, đúng hệ thống và đúng phạm vi.
- Population, mẫu và tiêu chí loại trừ được giải thích.
- Tài liệu không mâu thuẫn về số liệu, ngày tháng hoặc trạng thái.

### Nguồn và chất lượng
- Nguồn có thẩm quyền và được ghi nhận.
- Bản xuất có thời gian, người trích xuất và bộ lọc.
- Công thức, truy vấn và phép biến đổi có thể kiểm tra.
- Log có múi giờ, nguồn và giới hạn.
- Bằng chứng có thể đọc và có ngữ cảnh.

### Quản trị và phê duyệt
- Owner và reviewer được xác định.
- Bằng chứng nhạy cảm được phân loại và bảo vệ.
- Quyền chia sẻ đã được phê duyệt.
- Phiên bản và lịch sử thay đổi được lưu.
- Khoảng trống và phát hiện không bị che giấu.

### Đóng gói và bàn giao
- Evidence register khớp với tệp thực tế.
- Tên tệp và đường dẫn nhất quán.
- Tệp mở được, không hỏng hoặc thiếu.
- Chỉ mục mô tả đúng nội dung.
- Kênh bàn giao được phép và có dấu vết.
- Người nhận, thời điểm và phiên bản đã được ghi nhận.

## 21. Ví dụ: chuẩn bị evidence cho audit rà soát quyền đặc quyền

Một tổ chức cần chứng minh kiểm soát rà soát quyền đặc quyền trên hệ thống thanh toán được thực hiện hằng quý trong năm đánh giá.

**Yêu cầu cần chứng minh**

- Tài khoản đặc quyền thuộc phạm vi được xác định đầy đủ.
- Mỗi kỳ rà soát được thực hiện đúng hạn.
- Người có thẩm quyền xác nhận quyền còn cần thiết.
- Quyền không phù hợp được thu hồi.
- Sai lệch được theo dõi đến khi xử lý.
- Bằng chứng được lưu và có thể truy nguyên.

**Evidence cần chuẩn bị**

| Evidence | Nội dung | Cách kiểm tra |
|---|---|---|
| Mô tả kiểm soát | Mục tiêu, owner, tần suất, phạm vi và thủ tục | Đối chiếu chính sách và phiên bản có hiệu lực |
| Danh mục hệ thống | Các hệ thống thanh toán thuộc phạm vi | Đối chiếu CMDB hoặc nguồn danh mục chính thức |
| Population theo quý | Danh sách tài khoản đặc quyền từng kỳ | Kiểm tra nguồn, số lượng, tài khoản dịch vụ và phạm vi |
| Hồ sơ rà soát | Xác nhận giữ, sửa hoặc thu hồi quyền | Kiểm tra người duyệt, ngày và từng quyết định |
| Nhật ký cấp/thu hồi | Bằng chứng quyền đã thay đổi trên hệ thống | Đối chiếu ticket và log IAM |
| Sai lệch và hành động | Ticket, owner, hạn và kết quả xử lý | Kiểm tra trạng thái, thời gian và bằng chứng đóng |
| Kiểm tra độc lập | Reviewer xác nhận tính đầy đủ và kết quả | Kiểm tra dấu vết review và tiêu chí |
| Lịch sử ngoại lệ | Ngoại lệ được duyệt, phạm vi và ngày hết hạn | Xác minh ngoại lệ còn hiệu lực và được giám sát |

**Kiểm tra population**

Nhóm IAM xuất danh sách từ hệ thống nguồn cho từng kỳ. Evidence owner ghi lại tenant, bộ lọc, thời điểm xuất, tổng số bản ghi và tiêu chí nhận diện tài khoản đặc quyền. Danh sách được đối chiếu với danh mục hệ thống và hồ sơ nhà cung cấp. Mọi chênh lệch được giải thích.

**Kiểm tra thực hiện**

Với mỗi quý, hồ sơ cần cho thấy ngày bắt đầu, ngày hoàn tất, người rà soát và kết quả. Nếu một quý hoàn tất trễ, phải ghi nhận độ trễ và cách xử lý. Không tạo biên bản mới mang ngày trong quá khứ để thay cho kỳ bị bỏ lỡ.

**Kiểm tra hành động**

Nếu một tài khoản không còn cần thiết, cần liên kết quyết định thu hồi với ticket và nhật ký hệ thống. Nếu ticket đã đóng nhưng log cho thấy quyền vẫn tồn tại, evidence chưa đủ để kết luận khắc phục thành công.

**Đóng gói**

Gói gửi gồm chỉ mục, mô tả phạm vi, tài liệu thiết kế, bốn bộ hồ sơ theo quý, báo cáo sai lệch và giải thích giới hạn. Các tệp được kiểm tra quyền truy cập, phiên bản và thông tin nhạy cảm trước khi bàn giao.

Ví dụ này cho thấy bằng chứng phải kết nối được từ yêu cầu audit đến population, từng lần thực hiện, quyết định và kết quả khắc phục. Một thư mục chứa nhiều ảnh chụp rời rạc không thay thế được mối liên kết đó.

## 22. Vai trò trong chuẩn bị evidence

| Vai trò | Trách nhiệm |
|---|---|
| Audit coordinator | Quản lý yêu cầu, phạm vi, lịch, trạng thái và đầu mối trao đổi |
| Control owner | Giải thích mục tiêu, thiết kế, tần suất và kết quả kiểm soát |
| Evidence owner | Thu thập, lập chỉ mục, kiểm tra và cung cấp bằng chứng |
| Control operator | Cung cấp hồ sơ thực hiện, log và kết quả theo kỳ |
| System / asset owner | Xác nhận phạm vi tài sản, nguồn dữ liệu và cấu hình |
| Risk owner | Giải thích rủi ro, ngoại lệ, sai lệch và quyết định xử lý |
| Data owner | Xác nhận phân loại, phạm vi và quyền chia sẻ dữ liệu |
| Reviewer / QA | Kiểm tra độc lập tính đầy đủ, chính xác và khả năng truy nguyên |
| Legal / Compliance / Privacy | Xem xét nghĩa vụ, giới hạn chia sẻ và yêu cầu lưu giữ |
| Auditor | Xác định thủ tục, lựa chọn mẫu và đánh giá evidence độc lập |

Một người có thể đảm nhiệm nhiều vai trò trong tổ chức nhỏ, nhưng trách nhiệm cần được ghi rõ. Người chuẩn bị evidence không nên tự kết luận thay cho auditor rằng kiểm soát đã đạt; vai trò của họ là cung cấp thông tin trung thực và có thể kiểm tra.

## 23. Chỉ số quản lý evidence

Một số chỉ số giúp theo dõi mức sẵn sàng và chất lượng evidence:

| Chỉ số | Cách đo tham khảo | Ý nghĩa |
|---|---|---|
| Tỷ lệ yêu cầu có evidence | Yêu cầu có evidence được lập chỉ mục / tổng yêu cầu | Đo mức độ bao phủ |
| Tỷ lệ evidence được xác minh | Evidence đạt kiểm tra nội bộ / tổng evidence đã thu thập | Đo chất lượng chuẩn bị |
| Tỷ lệ evidence đúng hạn | Evidence được cung cấp đúng hạn / tổng evidence đến hạn | Đo khả năng đáp ứng |
| Tỷ lệ evidence bị trả lại | Evidence bị yêu cầu sửa hoặc bổ sung / tổng evidence đã gửi | Phát hiện vấn đề chất lượng |
| Thời gian đáp ứng yêu cầu | Thời gian từ nhận yêu cầu đến khi gửi evidence hợp lệ | Theo dõi hiệu quả phối hợp |
| Tỷ lệ population được đối chiếu | Population đã đối chiếu với nguồn độc lập / population cần kiểm tra | Đo độ tin cậy phạm vi |
| Tỷ lệ thiếu bằng chứng vận hành | Kiểm soát thiếu evidence theo kỳ / tổng kiểm soát thuộc phạm vi | Phát hiện khoảng trống |
| Tỷ lệ phát hiện tái diễn | Phát hiện lặp lại cùng nguyên nhân / tổng phát hiện | Đánh giá hiệu quả khắc phục |
| Tỷ lệ tệp có metadata đầy đủ | Tệp có nguồn, thời gian, phạm vi và owner / tổng tệp | Đo khả năng truy nguyên |

Không nên tối ưu chỉ số bằng cách tăng số lượng tệp hoặc đánh dấu mọi mục là sẵn sàng. Chất lượng evidence phụ thuộc khả năng chứng minh yêu cầu và tái tạo cách thu thập, không phụ thuộc số lượng tệp.

## 24. Những sai lầm thường gặp

- **Gửi tài liệu chính sách thay cho bằng chứng vận hành:** tài liệu mô tả điều phải làm nhưng không chứng minh việc đã làm.
- **Chỉ cung cấp ảnh chụp hiện tại:** không chứng minh trạng thái trong kỳ lịch sử.
- **Population không đầy đủ:** bỏ sót tài khoản, hệ thống hoặc giao dịch thuộc phạm vi.
- **Không ghi bộ lọc và truy vấn:** người khác không thể tái tạo dữ liệu.
- **Thiếu dấu thời gian hoặc múi giờ:** khó xác định evidence thuộc kỳ nào.
- **Không phân biệt bản gốc và bản đã xử lý:** mất khả năng truy nguyên.
- **Gộp nhiều kỳ vào một báo cáo không rõ ranh giới:** khó chứng minh tần suất.
- **Chỉ đưa kết quả đạt:** che mất sai lệch, ngoại lệ hoặc hành động còn mở.
- **Không liên kết ticket với log:** không chứng minh hành động khắc phục đã thực sự xảy ra.
- **Chia sẻ quá nhiều dữ liệu nhạy cảm:** tăng nguy cơ lộ lọt và vi phạm quyền truy cập.
- **Không lưu phiên bản:** không biết auditor đã xem bản nào.
- **Thay thế tệp đã gửi mà không ghi nhận:** làm đứt lịch sử bàn giao.
- **Tạo hoặc chỉnh ngày evidence hồi tố:** làm sai lệch hồ sơ và phá vỡ tính tin cậy.
- **Không nêu giới hạn:** tạo ấn tượng sai rằng bằng chứng bao phủ toàn bộ phạm vi.
- **Không có owner:** yêu cầu bổ sung bị đình trệ và không ai chịu trách nhiệm.

## 25. Tự kiểm tra trước khi bàn giao evidence

Trước khi gửi gói bằng chứng cho audit, hãy kiểm tra:

1. Mỗi yêu cầu audit đã được liên kết với tiêu chí và Control ID chưa?
2. Kỳ, phạm vi và population có được xác định rõ không?
3. Evidence có chứng minh thiết kế, triển khai hoặc vận hành đúng khía cạnh cần kiểm tra không?
4. Nguồn, người trích xuất, thời điểm, bộ lọc và phiên bản có được ghi không?
5. Dữ liệu có đầy đủ, chính xác, nhất quán và đúng kỳ không?
6. Các lần thực hiện định kỳ có được chứng minh cho toàn bộ kỳ audit không?
7. Sai lệch, ngoại lệ và hành động khắc phục có được trình bày trung thực không?
8. Bằng chứng có chỉ mục, tên tệp, owner và trạng thái xác minh không?
9. Bản gốc, bản xử lý và lịch sử thay đổi có thể phân biệt không?
10. Dữ liệu nhạy cảm đã được bảo vệ và chia sẻ đúng quyền chưa?
11. Gói evidence có được kiểm tra mở tệp, phiên bản và đường dẫn trước khi gửi không?
12. Việc bàn giao, câu hỏi bổ sung và phiên bản gửi có được ghi nhận không?

Chuẩn bị evidence cho audit giúp tổ chức chứng minh kiểm soát bằng thông tin có nguồn gốc, đúng phạm vi và có thể truy nguyên. Khi yêu cầu được liên kết với kiểm soát, population, kỳ thực hiện, kết quả và hành động khắc phục; bằng chứng được kiểm tra và bảo vệ trước khi chia sẻ, tổ chức có thể hỗ trợ đánh giá độc lập, phát hiện khoảng trống quản trị và đưa ra quyết định cải thiện dựa trên dữ liệu đáng tin cậy.
