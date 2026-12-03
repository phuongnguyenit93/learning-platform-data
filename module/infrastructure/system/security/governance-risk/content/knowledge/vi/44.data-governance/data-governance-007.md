# Data access review

Dữ liệu của tổ chức thường được lưu ở nhiều nơi: cơ sở dữ liệu nghiệp vụ, kho dữ liệu, nền tảng phân tích, dịch vụ đám mây, ứng dụng SaaS, hệ thống quản lý tài liệu và các giao diện API. Người dùng có thể cần quyền khác nhau tùy nhiệm vụ; một số tài khoản kỹ thuật hoặc nhà cung cấp cũng cần truy cập để vận hành dịch vụ. Khi tổ chức thay đổi nhân sự, vai trò, dự án hoặc hệ thống, quyền truy cập có thể không còn phù hợp. Tài khoản cũ vẫn hoạt động, quyền được cấp tạm thời không bị thu hồi, hoặc một nhóm người dùng có thể xem dữ liệu rộng hơn nhu cầu công việc.

**Data access review (rà soát quyền truy cập dữ liệu)** là hoạt động kiểm tra định kỳ hoặc theo sự kiện để xác nhận ai đang có quyền truy cập dữ liệu nào, quyền đó có còn cần thiết và phù hợp hay không, có được phê duyệt đúng thẩm quyền và có đáp ứng nguyên tắc bảo vệ dữ liệu hay không. Kết quả rà soát có thể giữ nguyên, điều chỉnh, thu hồi hoặc yêu cầu xác minh thêm quyền truy cập.

Rà soát quyền truy cập là một thành phần của quản trị dữ liệu và quản lý danh tính, quyền truy cập (Identity and Access Management - IAM). Hoạt động này giúp tổ chức duy trì quyền tối thiểu, giảm nguy cơ truy cập trái phép, hỗ trợ nghĩa vụ bảo mật và tạo bằng chứng cho kiểm toán. Rà soát chỉ có giá trị khi dữ liệu đầu vào đầy đủ, người đánh giá hiểu vai trò và độ nhạy cảm của dữ liệu, quyết định được thực hiện đúng hạn và việc thu hồi quyền được xác minh.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích mục đích, phạm vi và nguyên tắc của data access review.
- Xác định các loại danh tính, quyền và tài sản dữ liệu cần đưa vào rà soát.
- Phân công vai trò giữa chủ sở hữu dữ liệu, quản lý, bộ phận IAM và an toàn thông tin.
- Thiết kế chu kỳ rà soát theo mức độ nhạy cảm và rủi ro dữ liệu.
- Đánh giá quyền truy cập dựa trên nhiệm vụ, mục đích, phạm vi và thời hạn.
- Nhận diện quyền dư thừa, quyền đặc quyền, xung đột nhiệm vụ và tài khoản không còn cần thiết.
- Quản lý ngoại lệ, thu hồi quyền và xác minh kết quả.
- Xây dựng bằng chứng, chỉ số và quy trình cải tiến hoạt động rà soát.

## 1. Data access review là gì?

Data access review là quá trình xác nhận quyền truy cập hiện tại đối với dữ liệu có phù hợp với nhu cầu công việc, phân loại dữ liệu, chính sách và nghĩa vụ của tổ chức hay không. Rà soát có thể tập trung vào một tập dữ liệu, một hệ thống, một nhóm người dùng, một loại quyền hoặc toàn bộ quyền truy cập trong một phạm vi được xác định.

Ví dụ, chủ sở hữu dữ liệu khách hàng rà soát danh sách người dùng có thể xem hoặc xuất dữ liệu. Họ xác nhận nhân viên chăm sóc khách hàng chỉ xem các trường cần cho nhiệm vụ, nhóm phân tích chỉ nhận dữ liệu đã được giảm thiểu hoặc giả danh hóa khi phù hợp, còn tài khoản nhà cung cấp chỉ được cấp quyền trong thời gian hỗ trợ đã phê duyệt.

### 1.1. Mục đích

- **Duy trì quyền tối thiểu:** bảo đảm người dùng chỉ có quyền cần thiết để thực hiện nhiệm vụ.
- **Giảm quyền tồn dư:** phát hiện quyền không còn phù hợp sau khi nhân viên chuyển vai trò, rời tổ chức hoặc kết thúc dự án.
- **Bảo vệ dữ liệu nhạy cảm:** kiểm soát ai có thể xem, sửa, tải xuống, chia sẻ hoặc xóa dữ liệu.
- **Phát hiện quyền bất thường:** nhận diện tài khoản đặc quyền, quyền trực tiếp, nhóm truy cập quá rộng hoặc truy cập từ bên ngoài.
- **Hỗ trợ tuân thủ:** chứng minh tổ chức rà soát quyền theo chính sách và nghĩa vụ áp dụng.
- **Tăng trách nhiệm giải trình:** xác định người phê duyệt, người đánh giá và người thực hiện thu hồi.
- **Cải thiện chất lượng quản trị dữ liệu:** phát hiện dữ liệu chưa có chủ sở hữu hoặc chưa được phân loại rõ.

### 1.2. Rà soát quyền khác với cấp quyền

| Hoạt động | Mục tiêu | Câu hỏi chính |
|---|---|---|
| Access request | Yêu cầu quyền mới hoặc thay đổi quyền | Người dùng cần quyền gì và vì sao? |
| Access provisioning | Thực hiện cấp, thay đổi hoặc thu hồi quyền | Quyền đã được cấu hình đúng chưa? |
| Data access review | Xác nhận quyền hiện tại còn phù hợp | Người dùng có còn cần quyền này không? |
| Access monitoring | Theo dõi hoạt động sử dụng quyền | Quyền được dùng như thế nào, có hành vi bất thường không? |
| Access audit | Đánh giá độc lập thiết kế và hiệu lực kiểm soát | Quy trình và kiểm soát có đáp ứng tiêu chí không? |

Một yêu cầu cấp quyền được phê duyệt đúng lúc không chứng minh quyền đó sẽ còn phù hợp mãi mãi. Vai trò công việc có thể thay đổi, dự án có thể kết thúc và dữ liệu có thể được phân loại lại. Vì vậy, rà soát cần đánh giá lại quyền đã cấp theo trạng thái hiện tại.

### 1.3. Rà soát không thay thế giám sát hoạt động

Rà soát quyền thường kiểm tra trạng thái quyền tại một thời điểm hoặc trong một kỳ. Nó có thể không phát hiện được mọi hành vi lạm dụng xảy ra giữa hai kỳ rà soát. Tổ chức vẫn cần nhật ký truy cập, cảnh báo, phát hiện bất thường và điều tra sự cố phù hợp.

Ngược lại, giám sát log không tự xác nhận mọi quyền đang tồn tại đều hợp lệ. Một tài khoản có quyền quá rộng nhưng chưa sử dụng quyền đó vẫn là rủi ro. Hai hoạt động bổ trợ cho nhau.

## 2. Phạm vi quyền truy cập cần rà soát

Phạm vi cần được xác định theo dữ liệu và cách dữ liệu được truy cập, không chỉ theo danh sách nhân viên hoặc ứng dụng. Một người có thể truy cập dữ liệu qua nhiều đường: giao diện ứng dụng, truy vấn trực tiếp, API, công cụ báo cáo, thư mục chia sẻ hoặc tài khoản kỹ thuật.

### 2.1. Đối tượng dữ liệu

Tùy môi trường, phạm vi có thể gồm:

- Cơ sở dữ liệu khách hàng, nhân sự, tài chính và giao dịch.
- Kho dữ liệu, data lake, data mart và nền tảng phân tích.
- Tệp, thư mục dùng chung, kho tài liệu và hệ thống lưu trữ đám mây.
- Báo cáo, dashboard, bảng tính và công cụ xuất dữ liệu.
- Ứng dụng SaaS và nền tảng cộng tác.
- API, dịch vụ tích hợp, hàng đợi và tài khoản máy.
- Dữ liệu sao lưu, bản sao, môi trường thử nghiệm và môi trường phát triển.
- Dữ liệu do nhà cung cấp hoặc nhà xử lý phụ lưu trữ.

Không nên bỏ qua bản sao dữ liệu. Một người có thể không còn quyền trong ứng dụng nguồn nhưng vẫn giữ bản xuất trên thư mục chia sẻ hoặc thiết bị cá nhân. Phạm vi rà soát cần xem xét các kênh sao chép và chia sẻ có ý nghĩa.

### 2.2. Các loại danh tính

| Loại danh tính | Ví dụ | Điểm cần chú ý |
|---|---|---|
| Người dùng nội bộ | Nhân viên, quản lý, chuyên viên | Vai trò, đơn vị, nhiệm vụ và trạng thái làm việc |
| Người dùng bên ngoài | Khách hàng, đối tác, cộng tác viên | Phạm vi dữ liệu, thời hạn và điều kiện hợp đồng |
| Nhà cung cấp | Nhân viên hỗ trợ hoặc kỹ thuật của bên thứ ba | Phê duyệt, thời gian truy cập, giám sát và thu hồi |
| Tài khoản đặc quyền | Quản trị viên cơ sở dữ liệu, hệ thống hoặc kho dữ liệu | Mức quyền cao, kiểm soát phiên và phê duyệt tăng cường |
| Tài khoản dịch vụ | Ứng dụng, tác vụ nền, tích hợp | Chủ sở hữu kỹ thuật, mục đích, bí mật và quyền tối thiểu |
| Danh tính workload | Máy ảo, container, pipeline hoặc dịch vụ đám mây | Phạm vi quyền tự động và vòng đời của workload |
| Tài khoản dùng chung | Tài khoản nhóm hoặc tài khoản vận hành chung | Khả năng quy trách nhiệm và ghi nhận từng người sử dụng |

Rà soát chỉ người dùng con người sẽ bỏ sót tài khoản dịch vụ, danh tính máy và quyền của nhà cung cấp. Các danh tính phi con người cần có chủ sở hữu kỹ thuật, mục đích, cơ chế xác thực, phạm vi quyền và chu kỳ đánh giá riêng.

### 2.3. Các loại quyền

Quyền cần được xem xét theo hành động có thể thực hiện:

- Đọc hoặc xem dữ liệu.
- Tạo, thêm hoặc nhập dữ liệu.
- Sửa hoặc cập nhật dữ liệu.
- Xóa hoặc hủy dữ liệu.
- Xuất, tải xuống hoặc sao chép dữ liệu.
- Chia sẻ dữ liệu hoặc cấp quyền cho người khác.
- Quản lý cấu trúc, schema hoặc chính sách dữ liệu.
- Thay đổi quyền truy cập và nhóm.
- Truy cập dữ liệu thô, dữ liệu nhạy cảm hoặc bản sao lưu.

Tên vai trò như “viewer”, “analyst” hoặc “administrator” không luôn thể hiện chính xác quyền thực tế. Cần hiểu các quyền hiệu lực được tạo bởi nhóm, vai trò, quyền trực tiếp, chính sách kế thừa và cấu hình ở nhiều lớp.

### 2.4. Ranh giới và phạm vi rà soát

Trước khi bắt đầu, hãy ghi:

- Hệ thống, tập dữ liệu và môi trường được bao gồm.
- Pháp nhân, đơn vị và địa điểm liên quan.
- Nhóm người dùng và loại danh tính.
- Loại quyền và hành động dữ liệu được rà soát.
- Khoảng thời gian hoặc thời điểm trích xuất.
- Những nguồn quyền không thể đưa vào phạm vi và lý do.
- Người chịu trách nhiệm xác nhận tính đầy đủ của dữ liệu.

Nếu một hệ thống không cung cấp danh sách quyền đầy đủ, phải ghi giới hạn và đánh giá ảnh hưởng. Không nên kết luận toàn bộ quyền đã được rà soát chỉ vì một báo cáo xuất từ hệ thống chính.

## 3. Nguyên tắc quản trị quyền truy cập dữ liệu

Rà soát cần dựa trên nguyên tắc nhất quán để người đánh giá có thể đưa ra quyết định và giải thích kết quả.

### 3.1. Quyền tối thiểu

Người dùng chỉ nên có quyền cần thiết để thực hiện nhiệm vụ được giao. Nếu công việc chỉ yêu cầu xem dữ liệu, không nên giữ quyền sửa hoặc xuất dữ liệu nếu không có nhu cầu được phê duyệt.

Quyền tối thiểu cần được áp dụng ở mức phù hợp: tập dữ liệu, bảng, trường dữ liệu, hàng dữ liệu, chức năng, API hoặc hành động. Ví dụ, nhân viên hỗ trợ có thể xem thông tin liên hệ và trạng thái yêu cầu nhưng không cần xem toàn bộ thông tin thanh toán.

### 3.2. Need-to-know và mục đích sử dụng

Quyền truy cập cần gắn với nhu cầu công việc và mục đích đã xác định. Việc một người thuộc cùng phòng ban không có nghĩa họ cần xem mọi dữ liệu của phòng ban đó. Chủ sở hữu dữ liệu cần xem cả mục đích, phạm vi và thời gian cần quyền.

### 3.3. Phân tách nhiệm vụ

Một số nhiệm vụ cần được tách để giảm nguy cơ sai sót hoặc lạm dụng. Ví dụ, người tạo giao dịch không nên đồng thời có toàn quyền phê duyệt giao dịch; người quản lý quyền không nên tự phê duyệt mọi quyền đặc quyền của mình.

Rà soát cần kiểm tra các tổ hợp quyền có thể tạo xung đột, không chỉ từng quyền riêng lẻ. Xung đột có thể được quản lý bằng phân tách vai trò, phê duyệt bổ sung, giám sát hoặc kiểm soát bù trừ.

### 3.4. Quyền có thời hạn

Quyền tạm thời cần có ngày bắt đầu, ngày hết hạn, lý do và người phê duyệt. Khi hết hạn, hệ thống nên tự thu hồi nếu có thể; nếu không, phải có danh sách theo dõi và xác minh thủ công.

### 3.5. Trách nhiệm của chủ sở hữu dữ liệu

Chủ sở hữu dữ liệu chịu trách nhiệm xác định yêu cầu truy cập phù hợp với mục đích, phân loại và mức độ nhạy cảm của dữ liệu. Bộ phận IAM hoặc IT có thể thực hiện cấu hình, nhưng không nên tự quyết định nhu cầu nghiệp vụ thay cho chủ sở hữu dữ liệu.

### 3.6. Bằng chứng và khả năng truy vết

Mỗi quyết định giữ, sửa hoặc thu hồi quyền cần có người đánh giá, thời điểm, lý do và trạng thái thực hiện. Bằng chứng cần cho phép truy từ quyền đến danh tính, tập dữ liệu, người phê duyệt và kết quả xử lý.

## 4. Vai trò và trách nhiệm trong data access review

Rà soát quyền thường cần nhiều vai trò phối hợp. Phân công rõ giúp tránh việc người hiểu dữ liệu không được tham gia hoặc người thực hiện kỹ thuật tự phê duyệt nhu cầu nghiệp vụ.

| Vai trò | Trách nhiệm |
|---|---|
| Chủ sở hữu dữ liệu (Data Owner) | Xác định phân loại, mục đích, phạm vi truy cập và quyết định giữ/thu hồi theo thẩm quyền |
| Data Steward | Duy trì mô tả dữ liệu, quy tắc sử dụng, phân loại và hỗ trợ giải thích ngữ cảnh |
| Quản lý trực tiếp | Xác nhận nhân sự còn thuộc nhóm và còn nhu cầu công việc |
| Chủ sở hữu ứng dụng/hệ thống | Cung cấp danh sách quyền hiệu lực và giải thích cấu hình |
| Nhóm IAM/IT | Trích xuất dữ liệu, điều phối chiến dịch và thực hiện thay đổi quyền |
| An toàn thông tin | Định nghĩa tiêu chí rủi ro, rà soát quyền nhạy cảm và giám sát ngoại lệ |
| Pháp chế/tuân thủ/riêng tư | Tư vấn nghĩa vụ và hạn chế liên quan dữ liệu |
| Người đánh giá | Xem xét quyền và ghi quyết định có căn cứ |
| Người xác minh | Kiểm tra quyền đã được điều chỉnh hoặc thu hồi đúng |

Với một số tập dữ liệu, chủ sở hữu dữ liệu và người quản lý trực tiếp có thể cùng đánh giá: quản lý xác nhận nhu cầu công việc, chủ sở hữu dữ liệu xác nhận mức quyền phù hợp. Với quyền đặc quyền hoặc dữ liệu có độ nhạy cảm cao, có thể cần phê duyệt bổ sung.

### 4.1. Phân biệt người yêu cầu, phê duyệt và thực hiện

Một quy trình tốt phân biệt:

- Người yêu cầu quyền hoặc người quản lý đề xuất.
- Chủ sở hữu dữ liệu hoặc người được ủy quyền phê duyệt nhu cầu.
- Nhóm kỹ thuật thực hiện cấp, sửa hoặc thu hồi.
- Người độc lập hoặc chủ sở hữu kiểm soát xác minh kết quả.

Không phải mọi tổ chức đều cần bốn người khác nhau cho mọi quyền. Tuy nhiên, quyền nhạy cảm và quyền đặc quyền cần kiểm soát xung đột lợi ích, tự phê duyệt và thay đổi trái phép.

### 4.2. RACI minh họa

| Hoạt động | Data Owner | Quản lý | IAM/IT | An toàn thông tin | Tuân thủ |
|---|---|---|---|---|---|
| Xác định phạm vi dữ liệu | A | C | R | C | C |
| Trích xuất quyền | C | I | A/R | C | I |
| Xác nhận nhu cầu công việc | C | A/R | I | I | I |
| Quyết định quyền dữ liệu | A/R | C | I | C | C |
| Thực hiện thu hồi/sửa quyền | C | I | A/R | C | I |
| Xác minh quyền đã thay đổi | A | C | R | R/C | I |
| Báo cáo ngoại lệ nghiêm trọng | A | C | R | R | C |

R = Responsible (thực hiện), A = Accountable (chịu trách nhiệm cuối cùng), C = Consulted (được tham vấn), I = Informed (được thông báo). Đây là ví dụ; tổ chức cần điều chỉnh theo cơ cấu và ma trận thẩm quyền.

## 5. Chuẩn bị dữ liệu cho chiến dịch rà soát

Chất lượng rà soát phụ thuộc trực tiếp vào dữ liệu đầu vào. Danh sách thiếu người dùng, thiếu quyền kế thừa hoặc không xác định được tập dữ liệu sẽ làm người đánh giá đưa ra quyết định sai.

### 5.1. Nguồn dữ liệu

Các nguồn thường gặp:

- Hệ thống quản lý danh tính hoặc thư mục người dùng.
- Nền tảng IAM/IGA (Identity Governance and Administration).
- Ứng dụng nghiệp vụ và hệ thống quản lý vai trò.
- Cơ sở dữ liệu, kho dữ liệu và nền tảng phân tích.
- Nền tảng lưu trữ và chia sẻ tệp.
- Hệ thống quản lý API và tài khoản dịch vụ.
- Hệ thống quản lý nhà cung cấp và hợp đồng.
- Hồ sơ nhân sự, danh sách đơn vị và trạng thái làm việc.
- Danh mục dữ liệu, phân loại và chủ sở hữu.

Không nên giả định một nguồn có toàn bộ quyền. Ví dụ, hệ thống thư mục có thể thể hiện nhóm người dùng nhưng không thể hiện quyền truy cập trực tiếp ở cấp bảng dữ liệu hoặc quyền chia sẻ công khai trên kho tệp.

### 5.2. Trường dữ liệu tối thiểu

Một tập dữ liệu rà soát có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| User/Identity ID | Định danh duy nhất của danh tính |
| Tên hiển thị | Giúp người đánh giá nhận diện |
| Loại danh tính | Nhân viên, bên ngoài, dịch vụ, workload hoặc đặc quyền |
| Trạng thái | Đang hoạt động, khóa, nghỉ việc hoặc chưa xác định |
| Đơn vị/vai trò | Ngữ cảnh công việc |
| Manager | Người quản lý trực tiếp |
| Data asset | Tập dữ liệu hoặc hệ thống được truy cập |
| Entitlement/Role | Vai trò hoặc quyền được cấp |
| Effective permission | Quyền thực tế sau khi tính kế thừa và chính sách |
| Access path | Nhóm, vai trò, quyền trực tiếp, API hoặc chia sẻ |
| Access level | Đọc, sửa, xuất, xóa, quản trị |
| Approval reference | Hồ sơ phê duyệt hoặc mã yêu cầu |
| Grant date | Ngày cấp quyền |
| Expiry date | Ngày hết hạn nếu có |
| Last activity | Hoạt động gần nhất nếu nguồn hỗ trợ |
| Data classification | Mức phân loại dữ liệu |
| Owner | Chủ sở hữu dữ liệu hoặc hệ thống |

Trường nào không có sẵn cần được ghi rõ. Không nên điền giá trị suy đoán vào trường chủ sở hữu, người phê duyệt hoặc ngày cấp quyền.

### 5.3. Kiểm tra tính đầy đủ

Trước khi gửi danh sách cho người đánh giá:

1. Đối chiếu tổng số danh tính với nguồn nhân sự hoặc nguồn quản lý danh tính phù hợp.
2. Đối chiếu tổng số quyền với báo cáo từ hệ thống đích.
3. Kiểm tra các nhóm lồng nhau và quyền kế thừa.
4. Xác định quyền trực tiếp ngoài nhóm chuẩn.
5. Bao gồm tài khoản dịch vụ, tài khoản nhà cung cấp và tài khoản đặc quyền.
6. Kiểm tra các tập dữ liệu nhạy cảm và bản sao có liên quan.
7. Xác định bản ghi trùng, tài khoản không có chủ sở hữu hoặc trạng thái không rõ.
8. Ghi thời điểm trích xuất và bộ lọc đã dùng.

Nếu không thể chứng minh danh sách đầy đủ, phải ghi giới hạn phạm vi. Một chiến dịch có thể hoàn thành về mặt quy trình nhưng chưa cung cấp mức đảm bảo đầy đủ nếu thiếu nguồn quyền quan trọng.

### 5.4. Làm rõ quyền hiệu lực

Người dùng có thể nhận quyền từ nhiều đường: được gán trực tiếp, thành viên nhóm, vai trò kế thừa, chính sách tự động hoặc quyền chia sẻ. Quyền hiệu lực là tổng hợp những quyền thực sự có thể sử dụng sau khi tính các đường cấp quyền và điều kiện áp dụng.

Ví dụ, người dùng không có quyền đọc một bảng trực tiếp nhưng thuộc nhóm “Data Analysts” có quyền đọc toàn bộ schema. Nếu danh sách rà soát chỉ lấy quyền trực tiếp, quyền hiệu lực sẽ bị bỏ sót.

## 6. Lập kế hoạch và tần suất rà soát

Tần suất cần dựa trên mức độ nhạy cảm, tác động, quyền truy cập và tốc độ thay đổi. Không có một chu kỳ duy nhất phù hợp với mọi loại dữ liệu.

### 6.1. Các yếu tố xác định tần suất

- Mức phân loại và độ nhạy cảm của dữ liệu.
- Tác động nếu quyền bị sử dụng sai.
- Quyền đọc, sửa, xuất, xóa hoặc quản trị.
- Số lượng người và bên ngoài có quyền.
- Tốc độ thay đổi nhân sự và vai trò.
- Mức độ tự động hóa cấp/thu hồi quyền.
- Kết quả rà soát trước và lịch sử phát hiện.
- Yêu cầu pháp lý, quản lý, hợp đồng hoặc chính sách.
- Khả năng giám sát và phát hiện bất thường.

### 6.2. Chu kỳ minh họa theo rủi ro

| Mức dữ liệu/quyền | Ví dụ | Chu kỳ tham khảo |
|---|---|---|
| Rất nhạy cảm hoặc quyền đặc quyền | Dữ liệu định danh nhạy cảm, hồ sơ tài chính trọng yếu, quyền quản trị kho dữ liệu | Rà soát thường xuyên hơn, có thể theo quý hoặc theo chu kỳ ngắn do tổ chức quy định |
| Nhạy cảm | Dữ liệu khách hàng, hồ sơ nhân sự, báo cáo kinh doanh hạn chế | Rà soát định kỳ, có thể theo quý hoặc nửa năm tùy mức rủi ro |
| Nội bộ thông thường | Tài liệu vận hành không nhạy cảm | Có thể theo chu kỳ dài hơn, ví dụ hằng năm |
| Công khai | Nội dung đã được phê duyệt công khai | Rà soát theo thay đổi, mục đích và chính sách quản lý |

Đây là ví dụ để thiết kế chính sách, không phải tần suất bắt buộc. Tổ chức cần xác định chu kỳ theo rủi ro, nghĩa vụ và năng lực kiểm soát. Quyền đặc quyền có thể cần giám sát liên tục và phê duyệt theo phiên ngoài chiến dịch rà soát định kỳ.

### 6.3. Rà soát theo sự kiện

Ngoài chu kỳ, cần kích hoạt rà soát khi:

- Nhân viên chuyển đơn vị hoặc thay đổi vai trò.
- Nhân viên nghỉ việc hoặc kết thúc hợp đồng.
- Dự án kết thúc hoặc quyền tạm thời hết hạn.
- Nhà cung cấp thay đổi nhân sự hỗ trợ hoặc phạm vi dịch vụ.
- Tập dữ liệu được phân loại lại hoặc thay đổi chủ sở hữu.
- Có sự cố, cảnh báo lạm dụng quyền hoặc phát hiện kiểm toán.
- Hệ thống được thay đổi, sáp nhập hoặc chuyển sang nền tảng mới.
- Có yêu cầu pháp lý, hợp đồng hoặc khách hàng làm thay đổi phạm vi.

Sự kiện nghỉ việc hoặc chấm dứt truy cập thường cần quy trình thu hồi kịp thời, không chờ đến kỳ rà soát tiếp theo.

### 6.4. Kế hoạch chiến dịch

Kế hoạch chiến dịch cần xác định:

- Mục tiêu và phạm vi.
- Tập dữ liệu và hệ thống.
- Danh tính và quyền thuộc phạm vi.
- Chủ sở hữu và người đánh giá.
- Ngày trích xuất và thời hạn hoàn thành.
- Quy tắc quyết định và phân loại ngoại lệ.
- Cách nhắc việc và chuyển cấp khi quá hạn.
- Người thực hiện thay đổi quyền.
- Người xác minh và cách lưu bằng chứng.

## 7. Thực hiện rà soát quyền truy cập

Một chiến dịch nên được tổ chức theo từng bước, có hướng dẫn rõ để người đánh giá hiểu họ cần xác nhận điều gì.

### 7.1. Bước 1 - Xác định danh tính và quyền

Với mỗi bản ghi, xác định:

- Ai hoặc hệ thống nào đang có quyền?
- Quyền thuộc về người dùng, nhóm hay tài khoản dịch vụ?
- Tập dữ liệu và môi trường nào bị ảnh hưởng?
- Quyền thực tế cho phép hành động gì?
- Quyền được cấp qua đường nào?
- Có hồ sơ phê duyệt, mục đích và thời hạn không?
- Danh tính có còn hoạt động và có chủ sở hữu không?

### 7.2. Bước 2 - Xác nhận nhu cầu

Người đánh giá xem xét liệu danh tính còn cần quyền theo nhiệm vụ hiện tại. Cần kiểm tra:

- Người dùng còn làm việc hoặc còn thuộc đơn vị liên quan không?
- Vai trò và nhiệm vụ có còn yêu cầu quyền không?
- Dữ liệu được truy cập có phù hợp với mục đích không?
- Mức quyền có rộng hơn nhu cầu không?
- Quyền có thời hạn đã hết hạn chưa?
- Có quyền trùng lặp hoặc quyền qua nhóm không còn cần thiết không?
- Có xung đột nhiệm vụ không?
- Có hoạt động bất thường hoặc quyền chưa từng sử dụng cần điều tra không?

Thông tin “last activity” có thể hỗ trợ đánh giá nhưng không nên là tiêu chí duy nhất. Một quyền cần thiết có thể ít được sử dụng; ngược lại, quyền được dùng thường xuyên vẫn có thể vượt phạm vi được phép.

### 7.3. Bước 3 - Đưa ra quyết định

Các quyết định cơ bản:

| Quyết định | Khi nào dùng | Hành động |
|---|---|---|
| Keep | Quyền vẫn cần và phù hợp | Giữ nguyên, ghi lý do hoặc xác nhận theo quy trình |
| Modify | Quyền cần nhưng mức hoặc phạm vi quá rộng | Giảm quyền, thay vai trò hoặc giới hạn dữ liệu |
| Revoke | Không còn nhu cầu hoặc không hợp lệ | Thu hồi quyền và xác minh |
| Time-bound | Chỉ cần quyền trong thời gian xác định | Gán ngày hết hạn và người chịu trách nhiệm |
| Investigate | Chưa đủ thông tin hoặc có dấu hiệu bất thường | Tạm giữ ở trạng thái cần xác minh, chuyển cấp theo rủi ro |
| Exception | Có lý do nghiệp vụ đặc biệt và được phép xem xét | Ghi biện pháp bù trừ, người phê duyệt và ngày hết hạn |

Không nên tự động giữ quyền chỉ vì người đánh giá không biết người dùng. Thiếu thông tin cần được chuyển cho quản lý hoặc chủ sở hữu dữ liệu xác minh. Với quyền nhạy cảm, có thể cần áp dụng biện pháp hạn chế tạm thời theo chính sách nếu không xác minh kịp thời.

### 7.4. Bước 4 - Ghi lý do

Mỗi quyết định cần ghi đủ thông tin:

- Danh tính và quyền được xem xét.
- Tập dữ liệu và mức phân loại.
- Người đánh giá và thời điểm.
- Quyết định.
- Lý do hoặc căn cứ.
- Người phê duyệt bổ sung nếu cần.
- Hành động thực hiện và thời hạn.
- Bằng chứng xác minh kết quả.

Ghi “approved” hoặc “keep” mà không có người đánh giá, thời gian và phạm vi sẽ làm giảm khả năng truy vết.

### 7.5. Bước 5 - Thu hồi hoặc điều chỉnh quyền

Nhóm IAM/IT hoặc chủ sở hữu hệ thống thực hiện thay đổi theo quyết định đã được phê duyệt. Cần kiểm tra cả quyền trực tiếp, nhóm, vai trò kế thừa, token, khóa API, phiên đăng nhập và các đường truy cập liên quan.

Sau khi thu hồi, cần xác minh:

- Quyền không còn trong cấu hình hiệu lực.
- Người dùng không thể truy cập qua nhóm hoặc đường khác.
- Token, phiên hoặc khóa cũ được xử lý phù hợp.
- Các bản sao hoặc quyền chia sẻ liên quan đã được xem xét.
- Nhật ký thay đổi và bằng chứng được lưu.

### 7.6. Bước 6 - Đóng chiến dịch

Chiến dịch chỉ nên được đóng khi:

- Phạm vi và nguồn dữ liệu đã được xác nhận.
- Các quyền thuộc phạm vi đã có quyết định.
- Ngoại lệ và bản ghi chưa xác minh được chuyển cấp.
- Hành động sửa hoặc thu hồi đã được thực hiện.
- Kết quả quan trọng đã được xác minh độc lập hoặc theo cơ chế phù hợp.
- Bằng chứng được lưu và báo cáo được phát hành.

Nếu một phần dữ liệu hoặc hệ thống không thể rà soát, báo cáo cần nêu rõ giới hạn thay vì ghi chiến dịch hoàn tất toàn bộ.

## 8. Rà soát quyền đặc quyền và tài khoản phi con người

Quyền đặc quyền có thể cho phép truy cập lượng lớn dữ liệu, thay đổi cấu hình hoặc quản lý danh tính khác. Tài khoản dịch vụ và workload có thể hoạt động liên tục, ít được con người chú ý. Hai nhóm này cần cách rà soát riêng.

### 8.1. Quyền đặc quyền

Với tài khoản quản trị hoặc quyền có khả năng thay đổi dữ liệu diện rộng, cần kiểm tra:

- Nhu cầu nghiệp vụ và chủ sở hữu.
- Phạm vi quyền và hệ thống có thể tác động.
- Cơ chế phê duyệt và thời hạn.
- Xác thực mạnh và quản lý phiên.
- Ghi nhật ký, giám sát và cảnh báo.
- Tài khoản khẩn cấp và quy trình truy cập khẩn cấp.
- Tách biệt tài khoản thường và tài khoản quản trị.
- Rà soát độc lập và xử lý xung đột nhiệm vụ.

Quyền đặc quyền thường cần được cấp theo thời gian hoặc phiên khi có thể. Việc có quyền thường trực phải được biện minh và giám sát theo mức rủi ro.

### 8.2. Tài khoản dịch vụ và workload

Mỗi tài khoản phi con người cần có:

- Chủ sở hữu kỹ thuật hoặc nhóm chịu trách nhiệm.
- Mục đích sử dụng và ứng dụng liên quan.
- Danh sách tài nguyên và dữ liệu được truy cập.
- Quyền tối thiểu và giới hạn môi trường.
- Cơ chế xác thực và quản lý bí mật.
- Chu kỳ thay khóa hoặc cơ chế cấp thông tin xác thực.
- Ngày xem xét hoặc điều kiện hết hạn.
- Cách giám sát hoạt động và phát hiện sử dụng bất thường.

Không nên giữ tài khoản dịch vụ không rõ chủ sở hữu hoặc không còn ứng dụng sử dụng. Trước khi thu hồi, cần xác minh phụ thuộc để tránh làm gián đoạn tác vụ hợp lệ.

### 8.3. Tài khoản dùng chung

Tài khoản dùng chung làm giảm khả năng quy trách nhiệm nếu nhiều người sử dụng cùng thông tin xác thực. Nếu chưa thể loại bỏ, cần có cơ chế quản lý mật khẩu, cấp quyền theo phiên, ghi nhận người sử dụng thực tế, phê duyệt và rà soát chặt chẽ. Nên ưu tiên danh tính cá nhân hoặc cơ chế truy cập đặc quyền có thể truy vết.

## 9. Quyền truy cập dữ liệu nhạy cảm

Mức độ rà soát cần tăng khi dữ liệu có thể gây tác động lớn nếu bị tiết lộ, sửa đổi hoặc xóa. Phân loại dữ liệu cần được dùng để xác định mức quyền, người phê duyệt và tần suất rà soát.

### 9.1. Rà soát theo cấp độ dữ liệu

| Loại dữ liệu | Ví dụ | Điểm cần xem |
|---|---|---|
| Công khai | Tài liệu đã được phê duyệt công khai | Quyền sửa, xuất bản và thay đổi nội dung |
| Nội bộ | Quy trình vận hành, tài liệu làm việc | Phạm vi chia sẻ, người ngoài tổ chức và quyền chỉnh sửa |
| Mật | Kế hoạch kinh doanh, hợp đồng, dữ liệu khách hàng | Quyền theo nhiệm vụ, tải xuống, chia sẻ và giám sát |
| Rất nhạy cảm | Dữ liệu định danh nhạy cảm, hồ sơ tài chính hoặc thông tin có tác động cao | Phê duyệt tăng cường, giới hạn trường/hàng, giám sát và rà soát thường xuyên |

Tên cấp phân loại cần theo chính sách dữ liệu của tổ chức. Không nên dùng bảng này để tự gán phân loại pháp lý cho dữ liệu; cần theo định nghĩa và nghĩa vụ áp dụng.

### 9.2. Quyền ở mức hàng và trường

Trong một số hệ thống, người dùng không cần xem toàn bộ bảng hoặc hồ sơ. Có thể áp dụng:

- Row-level security để giới hạn bản ghi theo đơn vị, khách hàng hoặc phạm vi công việc.
- Column-level security để ẩn trường nhạy cảm.
- Data masking để che dữ liệu khi không cần giá trị thật.
- Pseudonymization hoặc tokenization khi mục đích phân tích không cần định danh trực tiếp.
- View hoặc dataset được kiểm soát thay vì quyền truy cập bảng nguồn.

Rà soát cần xác định quyền thực tế ở các lớp này. Một vai trò “read-only” vẫn có thể cho phép xem dữ liệu quá rộng hoặc xuất dữ liệu nếu cấu hình khác không được xem xét.

### 9.3. Dữ liệu được chia sẻ và xuất ra ngoài

Quyền tải xuống hoặc chia sẻ có thể tạo bản sao nằm ngoài kiểm soát của hệ thống nguồn. Cần rà soát:

- Người có quyền xuất hoặc chia sẻ.
- Kênh và địa chỉ nhận.
- Liên kết chia sẻ công khai hoặc chia sẻ bên ngoài.
- Thời hạn liên kết và khả năng thu hồi.
- Cách bảo vệ bản sao tải xuống.
- Nghĩa vụ lưu giữ, xóa và xử lý yêu cầu dữ liệu.

Thu hồi quyền trong ứng dụng nguồn không tự động xóa bản sao đã xuất. Cần có quy trình quản lý bản sao và yêu cầu xóa phù hợp.

## 10. Xử lý xung đột nhiệm vụ và quyền bất thường

Rà soát quyền cần tìm những tổ hợp quyền tạo ra khả năng lạm dụng hoặc làm suy yếu kiểm soát.

### 10.1. Xung đột nhiệm vụ

Ví dụ:

- Một người vừa tạo vừa phê duyệt bản ghi thanh toán.
- Một người vừa quản lý quyền vừa tự cấp quyền đặc quyền cho mình.
- Một người có thể sửa dữ liệu và xóa nhật ký liên quan.
- Một người có thể xuất dữ liệu khách hàng và thay đổi quy tắc kiểm soát xuất.

Tổ chức cần xây dựng ma trận xung đột phù hợp quy trình. Không phải mọi tổ hợp đều có cùng mức rủi ro; cần xem xét vai trò thực tế, giới hạn hệ thống và kiểm soát bù trừ.

### 10.2. Quyền bất thường

Các dấu hiệu cần xem xét:

- Quyền quản trị được gán cho tài khoản không thuộc nhóm vận hành.
- Tài khoản nghỉ việc hoặc không còn hoạt động vẫn có quyền.
- Quyền truy cập dữ liệu nhạy cảm không có hồ sơ phê duyệt.
- Người dùng có quyền ở nhiều đơn vị không liên quan.
- Tài khoản nhà cung cấp có quyền thường trực hoặc không có ngày hết hạn.
- Nhóm truy cập quá rộng hoặc chứa nhóm lồng nhau không rõ mục đích.
- Tài khoản dịch vụ có quyền quản trị toàn bộ thay vì phạm vi cần thiết.
- Quyền chia sẻ công khai hoặc chia sẻ ngoài tổ chức không có chủ sở hữu.

### 10.3. Phân biệt quyền ít dùng và quyền không cần

Quyền không được sử dụng trong một thời gian có thể là dấu hiệu để điều tra, nhưng không tự động chứng minh quyền không cần thiết. Một quyền khẩn cấp có thể hiếm khi dùng nhưng vẫn cần thiết. Người đánh giá nên xem mục đích, vai trò, khả năng thay thế và điều kiện kích hoạt trước khi thu hồi.

Ngược lại, quyền được sử dụng thường xuyên cũng không mặc nhiên hợp lệ. Cần xác nhận hoạt động có phù hợp nhiệm vụ và chính sách hay không.

## 11. Ngoại lệ và quyết định giữ quyền

Một số quyền có thể cần thiết trong tình huống đặc biệt nhưng không phù hợp mô hình chuẩn. Ví dụ, chuyên gia hỗ trợ có thể cần quyền tạm thời để điều tra sự cố hoặc nhà phân tích cần truy cập dữ liệu rộng trong một dự án được phê duyệt.

### 11.1. Nội dung ngoại lệ

Hồ sơ ngoại lệ nên ghi:

- Danh tính và quyền được đề nghị.
- Tập dữ liệu, hệ thống và hành động có thể thực hiện.
- Mục đích và lý do nghiệp vụ.
- Thời gian bắt đầu và hết hạn.
- Rủi ro phát sinh.
- Biện pháp bù trừ và giám sát.
- Người đề xuất, người phê duyệt và chủ sở hữu dữ liệu.
- Ngày rà soát lại và điều kiện thu hồi.

### 11.2. Điều kiện chấp nhận

Ngoại lệ chỉ được chấp nhận khi phù hợp chính sách và thẩm quyền. Cần xem:

- Có phương án ít quyền hơn không?
- Có thể giới hạn theo phiên hoặc thời gian không?
- Có thể dùng dữ liệu giảm định danh hoặc môi trường riêng không?
- Có cần giám sát tăng cường hoặc phê duyệt hai người không?
- Có nghĩa vụ pháp lý hoặc hợp đồng giới hạn việc truy cập không?
- Rủi ro còn lại có nằm trong ngưỡng được phép không?

Quyết định giữ quyền cần có ngày hết hạn hoặc sự kiện đánh giá lại. Không nên biến ngoại lệ tạm thời thành quyền thường trực do không ai theo dõi.

### 11.3. Khi chưa xác định được người đánh giá

Nếu chủ sở hữu dữ liệu hoặc quản lý không phản hồi, không nên tự động coi im lặng là phê duyệt. Cần nhắc việc, chuyển cấp và xử lý theo quy tắc đã được tổ chức phê duyệt. Với quyền rủi ro cao, có thể cần giới hạn hoặc tạm khóa theo quy trình khi không thể xác minh trong thời hạn.

## 12. Xác minh thu hồi và thay đổi quyền

Quyết định trên bảng rà soát chưa có tác dụng nếu quyền thực tế vẫn tồn tại. Cần tách bước quyết định khỏi bước thực hiện và xác minh.

### 12.1. Quy trình thực hiện

1. Nhận quyết định đã được phê duyệt.
2. Xác định tất cả đường cấp quyền liên quan.
3. Tạo yêu cầu thay đổi trong hệ thống quản lý truy cập.
4. Thực hiện sửa hoặc thu hồi quyền.
5. Kiểm tra quyền hiệu lực sau thay đổi.
6. Thu hồi token, phiên hoặc khóa liên quan khi cần.
7. Xác nhận với chủ sở hữu dữ liệu hoặc người yêu cầu.
8. Lưu nhật ký và bằng chứng.
9. Đóng bản ghi sau khi xác minh.

### 12.2. Kiểm tra quyền kế thừa

Nếu quyền được cấp qua nhóm, việc xóa một quyền trực tiếp có thể không thay đổi quyền hiệu lực. Cần kiểm tra:

- Thành viên nhóm trực tiếp và lồng nhau.
- Vai trò kế thừa từ đơn vị hoặc chức danh.
- Chính sách tự động cấp quyền.
- Quyền được cấp qua nhóm dự án.
- Quyền chia sẻ riêng ở cấp tệp hoặc thư mục.
- Token, khóa API hoặc tài khoản dịch vụ có thể truy cập thay mặt người dùng.

### 12.3. Xác minh độc lập

Với quyền nhạy cảm, nên có người khác với người thực hiện kiểm tra kết quả. Bằng chứng có thể gồm báo cáo quyền sau thay đổi, kiểm tra truy cập thực tế, nhật ký thay đổi và xác nhận của chủ sở hữu dữ liệu.

Nếu việc thu hồi có thể ảnh hưởng hoạt động, cần phối hợp với người sử dụng và chủ sở hữu hệ thống để xác minh không còn phụ thuộc hợp lệ. Tuy nhiên, sự phụ thuộc kỹ thuật không nên trở thành lý do giữ quyền vô thời hạn; cần có hành động thay thế và thời hạn.

## 13. Bằng chứng và hồ sơ rà soát

Hồ sơ cần chứng minh phạm vi được rà soát, ai đưa ra quyết định, quyền nào được giữ hoặc thu hồi và hành động đã hoàn tất.

### 13.1. Bộ hồ sơ cơ bản

| Hồ sơ | Nội dung |
|---|---|
| Kế hoạch chiến dịch | Mục tiêu, phạm vi, thời gian, vai trò và quy tắc |
| Danh sách quyền đầu vào | Danh tính, dữ liệu, quyền, đường cấp và trạng thái |
| Bằng chứng tính đầy đủ | Nguồn, thời điểm trích xuất, đối chiếu và giới hạn |
| Phân loại dữ liệu | Mức nhạy cảm và chủ sở hữu |
| Quyết định rà soát | Keep, modify, revoke, time-bound, investigate hoặc exception |
| Lý do và phê duyệt | Người đánh giá, căn cứ, thời điểm và phê duyệt bổ sung |
| Yêu cầu thay đổi quyền | Mã yêu cầu, người thực hiện và trạng thái |
| Bằng chứng xác minh | Kết quả sau thay đổi, kiểm tra quyền hiệu lực và nhật ký |
| Danh sách ngoại lệ | Lý do, biện pháp bù trừ, thời hạn và người phê duyệt |
| Báo cáo chiến dịch | Mức bao phủ, kết quả, vấn đề và hành động còn mở |

### 13.2. Yêu cầu chất lượng bằng chứng

Bằng chứng cần:

- Có nguồn và thời điểm rõ ràng.
- Đúng phạm vi và phiên bản dữ liệu quyền.
- Có thể liên kết đến danh tính và tài sản dữ liệu.
- Ghi nhận người đánh giá và quyết định.
- Chứng minh thay đổi đã được thực hiện, không chỉ được yêu cầu.
- Được bảo vệ khỏi sửa đổi hoặc truy cập trái phép.
- Có thời hạn lưu giữ theo chính sách và nghĩa vụ áp dụng.

Ảnh chụp màn hình có thể hỗ trợ nhưng không phải lúc nào cũng đủ. Với chiến dịch lớn, báo cáo xuất có mã định danh, dấu thời gian, truy vấn tạo báo cáo và nhật ký thay đổi thường giúp truy vết tốt hơn.

### 13.3. Bảo vệ thông tin rà soát

Danh sách quyền có thể tiết lộ cấu trúc tổ chức, tài khoản đặc quyền, hệ thống nhạy cảm và người có quyền truy cập dữ liệu. Cần giới hạn người xem, lưu trong kho được kiểm soát và tránh gửi toàn bộ danh sách qua kênh không an toàn.

## 14. Chỉ số theo dõi hiệu quả

Chỉ số giúp tổ chức biết chiến dịch có bao phủ đúng phạm vi, xử lý kịp thời và giảm quyền không cần thiết hay không.

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Tỷ lệ quyền được rà soát | Mức bao phủ quyết định | Cần tính trên tổng quyền thuộc phạm vi đã xác minh |
| Tỷ lệ người đánh giá hoàn thành đúng hạn | Tiến độ chiến dịch | Không phản ánh chất lượng quyết định |
| Số quyền bị thu hồi hoặc giảm | Mức điều chỉnh quyền | Không nên đặt mục tiêu thu hồi cao bằng mọi giá |
| Số quyền đặc quyền chưa có chủ sở hữu | Khoảng trống quản trị nghiêm trọng | Cần theo dõi riêng và chuyển cấp |
| Tỷ lệ hành động hoàn thành đúng hạn | Hiệu quả thực thi quyết định | Cần xác minh quyền hiệu lực |
| Số ngoại lệ quá hạn | Rủi ro tồn đọng | Theo dõi mức độ, chủ sở hữu và biện pháp bù trừ |
| Tỷ lệ tài khoản dịch vụ có chủ sở hữu | Mức độ quản trị danh tính phi con người | Cần kiểm tra mục đích và quyền thực tế |
| Số quyền không có hồ sơ phê duyệt | Chất lượng kiểm soát cấp quyền | Cần phân biệt thiếu hồ sơ với quyền thực sự trái phép |
| Thời gian xử lý thu hồi | Khả năng thực hiện quyết định | Đo từ phê duyệt đến xác minh hoàn tất |

Không nên dùng tỷ lệ thu hồi làm mục tiêu duy nhất. Tỷ lệ thu hồi cao có thể phản ánh rà soát hiệu quả nhưng cũng có thể do cấp quyền ban đầu quá rộng hoặc do người đánh giá thiếu ngữ cảnh. Cần xem nguyên nhân, mức độ và xu hướng.

## 15. Ví dụ thực hành: rà soát quyền truy cập dữ liệu khách hàng

Một tổ chức có hệ thống quản lý khách hàng, kho dữ liệu phân tích và thư mục chia sẻ báo cáo. Dữ liệu gồm thông tin liên hệ, lịch sử giao dịch và một số trường nhạy cảm. Nhóm quản trị dữ liệu tổ chức chiến dịch rà soát quyền của các đơn vị bán hàng, chăm sóc khách hàng, phân tích và nhà cung cấp hỗ trợ.

### 15.1. Xác định phạm vi

Phạm vi gồm:

- Ứng dụng quản lý khách hàng.
- Kho dữ liệu phân tích.
- Thư mục chia sẻ báo cáo khách hàng.
- Tài khoản nhân viên, tài khoản phân tích, tài khoản hỗ trợ nhà cung cấp và tài khoản dịch vụ liên quan.
- Quyền xem, sửa, xuất và quản trị.

Nhóm trích xuất danh sách quyền từ ba hệ thống, đối chiếu với danh sách nhân sự và danh mục nhà cung cấp. Nhóm cũng kiểm tra quyền kế thừa từ nhóm người dùng.

### 15.2. Kết quả rà soát minh họa

| Danh tính | Quyền hiện tại | Ngữ cảnh | Quyết định |
|---|---|---|---|
| Nhân viên chăm sóc khách hàng A | Xem và xuất toàn bộ dữ liệu khách hàng | Nhiệm vụ chỉ cần xem hồ sơ được phân công | Modify: giới hạn theo nhóm khách hàng, bỏ quyền xuất |
| Chuyên viên phân tích B | Đọc dữ liệu đã giảm định danh | Phục vụ báo cáo xu hướng | Keep: xác nhận mục đích và phạm vi |
| Nhân viên C | Quyền truy cập qua nhóm bán hàng cũ | Đã chuyển sang bộ phận khác | Revoke: gỡ khỏi nhóm và xác minh quyền hiệu lực |
| Tài khoản hỗ trợ nhà cung cấp | Quyền truy cập thường trực vào môi trường thật | Chỉ cần khi có yêu cầu hỗ trợ | Time-bound: truy cập theo phiên và có phê duyệt |
| Tài khoản dịch vụ báo cáo | Đọc toàn bộ schema | Chỉ cần một số bảng báo cáo | Modify: giới hạn vào view hoặc dataset cần thiết |

### 15.3. Thực hiện và xác minh

Nhóm IAM thực hiện thay đổi theo quyết định. Với nhân viên C, chỉ xóa quyền trực tiếp là chưa đủ vì quyền còn được kế thừa qua nhóm. Nhóm kiểm tra thành viên nhóm và báo cáo quyền hiệu lực sau thay đổi.

Với tài khoản hỗ trợ nhà cung cấp, nhóm thiết lập cơ chế phê duyệt theo phiên, giới hạn thời gian và ghi nhật ký. Với tài khoản báo cáo, nhóm tạo quyền chỉ đọc trên tập dữ liệu cần thiết và xác minh báo cáo vẫn chạy.

### 15.4. Kết quả chiến dịch

Báo cáo nêu tổng quyền trong phạm vi, số quyền đã xác nhận, số quyền được sửa hoặc thu hồi, ngoại lệ còn mở và các hệ thống không thể cung cấp dữ liệu đầy đủ. Chủ sở hữu dữ liệu xác nhận kết quả; người độc lập kiểm tra một số quyền nhạy cảm sau khi thay đổi.

Chiến dịch cũng phát hiện một số nhóm cũ không có chủ sở hữu. Tổ chức tạo hành động để xác định người chịu trách nhiệm và rà soát các thành viên trước khi quyết định giữ hoặc xóa nhóm.

## 16. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách hạn chế |
|---|---|---|
| Chỉ rà soát người dùng mà bỏ tài khoản dịch vụ | Bỏ sót danh tính có quyền truy cập dữ liệu | Bao gồm tài khoản phi con người và workload |
| Chỉ lấy quyền trực tiếp | Bỏ qua quyền kế thừa từ nhóm hoặc vai trò | Tính quyền hiệu lực và các đường cấp quyền |
| Không xác định chủ sở hữu dữ liệu | Người đánh giá không đủ ngữ cảnh | Gán chủ sở hữu trước khi chạy chiến dịch |
| Người quản lý tự xác nhận mọi quyền | Có thể bỏ qua nhu cầu và phân loại dữ liệu | Kết hợp xác nhận quản lý với chủ sở hữu dữ liệu |
| Coi im lặng là phê duyệt | Quyền không cần thiết tiếp tục tồn tại | Nhắc việc và chuyển cấp theo chính sách |
| Dùng last activity làm tiêu chí duy nhất | Có thể thu hồi quyền cần thiết nhưng ít dùng | Xem mục đích, nhiệm vụ và tính khẩn cấp |
| Chỉ ghi nhận quyết định, không xác minh | Quyền thực tế vẫn còn | Kiểm tra sau thay đổi và quyền kế thừa |
| Không rà soát bản xuất và chia sẻ | Bản sao dữ liệu nằm ngoài kiểm soát | Đưa quyền xuất/chia sẻ và bản sao vào phạm vi |
| Ngoại lệ không có ngày hết hạn | Quyền tạm thời trở thành thường trực | Gán thời hạn và cơ chế tái phê duyệt |
| Không đối chiếu tính đầy đủ | Kết quả chiến dịch có thể sai lệch | Đối chiếu nhiều nguồn và ghi giới hạn |
| Đặt mục tiêu thu hồi bằng mọi giá | Có thể làm gián đoạn nhiệm vụ hợp lệ | Đo chất lượng quyết định và rủi ro giảm được |
| Không bảo vệ hồ sơ | Lộ thông tin về quyền và hệ thống nhạy cảm | Giới hạn truy cập và lưu trữ an toàn |

## 17. Quy trình thực hành data access review

Có thể áp dụng quy trình sau cho một chiến dịch:

1. **Xác định mục tiêu:** nêu dữ liệu và rủi ro cần kiểm soát.
2. **Xác định phạm vi:** hệ thống, tập dữ liệu, danh tính, loại quyền và thời điểm.
3. **Phân công:** xác định chủ sở hữu dữ liệu, người đánh giá, IAM và người xác minh.
4. **Trích xuất:** lấy danh sách quyền từ các nguồn liên quan.
5. **Kiểm tra đầy đủ:** đối chiếu danh tính, quyền kế thừa, tài khoản dịch vụ và bên ngoài.
6. **Đánh giá:** xác nhận nhu cầu, mức quyền, mục đích, thời hạn và xung đột.
7. **Quyết định:** giữ, sửa, thu hồi, giới hạn thời gian, điều tra hoặc ngoại lệ.
8. **Thực hiện:** thay đổi quyền theo quyết định đã được phê duyệt.
9. **Xác minh:** kiểm tra quyền hiệu lực, token, nhóm và đường truy cập khác.
10. **Báo cáo:** tổng hợp kết quả, giới hạn, ngoại lệ và hành động còn mở.
11. **Lưu bằng chứng:** bảo vệ hồ sơ và liên kết quyết định với kết quả.
12. **Cải tiến:** xử lý nhóm không có chủ sở hữu, nguồn dữ liệu thiếu và quyền cấp quá rộng.

## 18. Mẫu hồ sơ rà soát quyền truy cập

Mỗi dòng quyền có thể được ghi nhận theo cấu trúc:

```text
REVIEW_ID:
REVIEW_PERIOD:
DATA_ASSET:
DATA_CLASSIFICATION:
DATA_OWNER:
IDENTITY_ID:
IDENTITY_TYPE:
USER_OR_SERVICE_NAME:
MANAGER_OR_TECHNICAL_OWNER:
SYSTEM:
ROLE_OR_ENTITLEMENT:
EFFECTIVE_PERMISSION:
ACCESS_PATH:
ACCESS_PURPOSE:
APPROVAL_REFERENCE:
GRANT_DATE:
EXPIRY_DATE:
LAST_ACTIVITY (IF AVAILABLE):
REVIEWER:
REVIEW_DATE:
DECISION: KEEP / MODIFY / REVOKE / TIME-BOUND / INVESTIGATE / EXCEPTION
DECISION_REASON:
APPROVER:
ACTION_OWNER:
ACTION_DUE_DATE:
IMPLEMENTATION_REFERENCE:
VERIFICATION_EVIDENCE:
VERIFIED_BY:
VERIFICATION_DATE:
FINAL_STATUS:
```

Mẫu cần được điều chỉnh theo hệ thống và chính sách của tổ chức. Không lưu thông tin xác thực bí mật trong hồ sơ rà soát. Nếu một trường không có dữ liệu, ghi rõ chưa có hoặc không áp dụng thay vì tự điền.

## 19. Danh sách kiểm tra

Trước chiến dịch:

- Mục tiêu, phạm vi và tiêu chí đã được xác định chưa?
- Các tập dữ liệu có phân loại và chủ sở hữu chưa?
- Nguồn quyền có bao phủ quyền trực tiếp, kế thừa và quyền chia sẻ không?
- Tài khoản dịch vụ, nhà cung cấp và quyền đặc quyền đã được đưa vào chưa?
- Người đánh giá có đủ ngữ cảnh và thẩm quyền không?
- Thời hạn, nhắc việc và chuyển cấp đã rõ chưa?

Trong chiến dịch:

- Danh tính và quyền hiệu lực có được xác minh không?
- Nhu cầu công việc và mục đích sử dụng có còn phù hợp không?
- Quyền có rộng hơn mức cần thiết không?
- Có xung đột nhiệm vụ hoặc ngoại lệ quá hạn không?
- Quyết định có lý do và người đánh giá không?

Sau chiến dịch:

- Quyền được sửa hoặc thu hồi đã được thực hiện chưa?
- Có kiểm tra quyền kế thừa và đường truy cập khác không?
- Bằng chứng xác minh đã được lưu chưa?
- Bản ghi chưa xử lý và ngoại lệ có người phụ trách không?
- Báo cáo có nêu giới hạn phạm vi và vấn đề tồn đọng không?
- Bài học có được chuyển thành cải tiến quy trình cấp quyền không?

## 20. Tự kiểm tra

### Câu hỏi 1

Một nhân viên không có quyền trực tiếp vào bảng dữ liệu nhưng thuộc nhóm có quyền đọc toàn bộ schema. Rà soát chỉ lấy quyền trực tiếp có đủ không?

**Gợi ý:** không. Cần xác định quyền hiệu lực, bao gồm nhóm lồng nhau, vai trò kế thừa, chính sách và quyền chia sẻ. Nếu không, quyền truy cập thực tế có thể bị bỏ sót.

### Câu hỏi 2

Một tài khoản dịch vụ ít hoạt động trong sáu tháng. Có nên thu hồi ngay không?

**Gợi ý:** chưa thể quyết định chỉ dựa trên hoạt động gần nhất. Cần xác định chủ sở hữu, ứng dụng phụ thuộc, mục đích, lịch chạy và khả năng thay thế. Nếu không còn cần, lập kế hoạch thu hồi có kiểm soát; nếu vẫn cần, xác nhận quyền tối thiểu và giám sát.

### Câu hỏi 3

Người quản lý không phản hồi chiến dịch rà soát. Có thể giữ nguyên quyền của nhân viên vì không có yêu cầu thu hồi không?

**Gợi ý:** không nên coi im lặng là phê duyệt. Cần nhắc việc và chuyển cấp theo quy trình. Với quyền nhạy cảm, áp dụng biện pháp hạn chế tạm thời nếu chính sách quy định và đánh giá tác động trước khi thực hiện.

### Câu hỏi 4

Một người dùng được phê duyệt quyền đọc dữ liệu khách hàng nhưng công việc chỉ cần xem một nhóm khách hàng cụ thể. Nên xử lý thế nào?

**Gợi ý:** quyền đọc vẫn có thể quá rộng. Nên giới hạn theo hàng, nhóm khách hàng, vai trò hoặc view dữ liệu phù hợp, đồng thời xác minh rằng giới hạn có hiệu lực trong mọi đường truy cập liên quan.

### Bài tập thực hành

Chọn một tập dữ liệu giả định như hồ sơ khách hàng, dữ liệu nhân sự, dữ liệu giao dịch hoặc kho báo cáo. Thiết kế một chiến dịch data access review:

| Nội dung | Yêu cầu |
|---|---|
| Phạm vi | Xác định hệ thống, dữ liệu, môi trường và loại danh tính |
| Phân loại | Xác định mức nhạy cảm và chủ sở hữu dữ liệu |
| Quyền | Liệt kê quyền đọc, sửa, xuất, xóa và quản trị |
| Nguồn | Nêu nơi lấy danh sách danh tính và quyền hiệu lực |
| Tần suất | Đề xuất chu kỳ và sự kiện kích hoạt |
| Vai trò | Phân công người đánh giá, phê duyệt, thực hiện và xác minh |
| Tiêu chí | Xác định căn cứ giữ, sửa, thu hồi hoặc ngoại lệ |
| Bằng chứng | Nêu dữ liệu đầu vào, quyết định và xác minh sau thay đổi |
| Chỉ số | Chọn chỉ số theo dõi bao phủ, tiến độ và ngoại lệ |

Sau khi thiết kế, hãy tạo một số bản ghi giả định gồm nhân viên chuyển bộ phận, tài khoản dịch vụ không rõ chủ sở hữu, nhà cung cấp cần truy cập tạm thời và người dùng có quyền xuất dữ liệu rộng. Thực hiện quyết định cho từng trường hợp và giải thích căn cứ. Kiểm tra xem người khác có thể truy từ dữ liệu đến quyết định và bằng chứng thu hồi hay không.

## Ghi nhớ

Data access review xác nhận quyền truy cập dữ liệu còn phù hợp với nhiệm vụ, mục đích, phân loại và mức rủi ro hay không. Phạm vi cần bao gồm người dùng, tài khoản đặc quyền, tài khoản dịch vụ, nhà cung cấp, quyền trực tiếp, quyền kế thừa và khả năng xuất hoặc chia sẻ dữ liệu. Chủ sở hữu dữ liệu quyết định nhu cầu truy cập; IAM/IT thực hiện thay đổi; việc thu hồi cần được xác minh trên quyền hiệu lực. Chu kỳ rà soát dựa trên rủi ro và phải bổ sung rà soát theo sự kiện. Mọi quyết định, ngoại lệ và hành động cần có người chịu trách nhiệm, thời hạn và bằng chứng có thể truy vết.
