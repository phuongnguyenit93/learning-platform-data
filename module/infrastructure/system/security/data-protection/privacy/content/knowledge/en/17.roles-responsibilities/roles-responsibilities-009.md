# Tách nhiệm vụ khi phê duyệt và thực thi

## 1. Vì sao một người không nên vừa phê duyệt vừa tự thực hiện mọi thao tác dữ liệu?

Một yêu cầu quyền riêng tư có thể bắt đầu bằng việc rất đơn giản: “Hãy xuất bản sao dữ liệu cá nhân của tôi”, “Hãy xóa bản ghi đã hết hạn”, “Hãy cho đối tác truy cập một bộ dữ liệu” hoặc “Hãy bật một tính năng phân tích mới”. Tuy nhiên, những thao tác này có thể làm thay đổi quyền của con người, tiết lộ dữ liệu cho bên nhận khác hoặc xóa bằng chứng quan trọng. Nếu một cá nhân có thể **đề xuất, tự phê duyệt, thực thi và tự xác nhận thành công**, lỗi thao tác, xung đột lợi ích hoặc lạm dụng quyền dễ bị bỏ sót.

**Tách nhiệm vụ (Separation of Duties – SoD)** là nguyên tắc thiết kế trách nhiệm và phân quyền sao cho **những chức năng có thể xung đột không bị một chủ thể duy nhất kiểm soát trọn vẹn trong cùng một giao dịch hoặc quyết định có rủi ro đáng kể**. Người yêu cầu, người đánh giá, người có thẩm quyền phê duyệt, người thực thi và người kiểm chứng cần được phân vai phù hợp với rủi ro, quy mô tổ chức và điều kiện pháp lý.

Trong chương **Vai trò và trách nhiệm** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**, bài **Tách nhiệm vụ khi phê duyệt và thực thi** giúp đưa Privacy by Design vào quy trình làm việc: xác định mục đích, kiểm soát thu thập, phê duyệt thay đổi, giới hạn chia sẻ, đáp ứng quyền, lưu giữ/xóa và đánh giá tác động riêng tư. Đây là **cơ chế quản trị và kỹ thuật**, không chỉ là một cột “Approved by” trong bảng tính.

**Ví dụ:** Một kỹ sư cần hỗ trợ yêu cầu xóa dữ liệu của người học. Kỹ sư có thể có quyền chạy tác vụ đã được phép, nhưng không nên vì thế có quyền **tự xác định người học nào cần xóa, tự bỏ qua ngoại lệ lưu giữ, tự phê duyệt phạm vi rộng, chạy job xóa hàng loạt rồi chỉnh sửa nhật ký**. Với một yêu cầu nhạy cảm, cần điểm phê duyệt và kiểm chứng độc lập thích hợp.

### Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt **người khởi tạo, người đánh giá, người phê duyệt, người thực thi, người kiểm chứng và người giám sát**.
2. Giải thích SoD, **maker–checker**, least privilege, dual control, four-eyes review và những trường hợp không đồng nghĩa.
3. Thiết kế một **ma trận xung đột nhiệm vụ** cho các thao tác dữ liệu cá nhân có rủi ro.
4. Áp dụng SoD vào **DSAR, xuất dữ liệu, xóa dữ liệu, cấp quyền, chia sẻ vendor, đổi retention, phát hành tracking và AI**.
5. Định nghĩa điểm quyết định, bằng chứng phê duyệt và kiểm tra ràng buộc **ai được làm gì, với dữ liệu nào, mục đích nào, khi nào**.
6. Thiết kế quy trình **khẩn cấp/break-glass** có quyền hạn tạm thời, giám sát sau và chống lợi dụng.
7. Vận hành trong nhóm nhỏ bằng **kiểm soát bù trừ**, tự động hóa và giám sát độc lập.
8. Kiểm thử quy trình, quyền IAM, job bất đồng bộ, log/audit và phản ứng khi phát hiện bypass.
9. Kết nối SoD với **PIA/DPIA, minh bạch, quyền của chủ thể dữ liệu, retention, kiểm soát processor và trách nhiệm giải trình**.

> **Phạm vi pháp lý:** GDPR được dùng làm nguồn nguyên tắc minh họa về trách nhiệm giải trình, data protection by design/default, bảo mật và vai trò DPO. Pháp luật Việt Nam và các khuôn khổ khác có vai trò, trách nhiệm, thẩm quyền và quy trình cụ thể cần đối chiếu theo **văn bản đang có hiệu lực**. SoD là phương pháp giảm rủi ro, **không mặc nhiên là một thủ tục hai chữ ký bắt buộc cho mọi hoạt động theo mọi luật**. Cũng không được giả định DPO luôn là người có quyền phê duyệt cuối cùng mọi xử lý.

## 2. Bản chất của SoD: tách các quyền có thể xung đột

Một thao tác dữ liệu điển hình có các chức năng:

- **Request / Initiate – Đề nghị:** Nêu nhu cầu hoặc tạo yêu cầu thay đổi.
- **Assess – Đánh giá:** Kiểm tra mục đích, căn cứ, tính cần thiết, phạm vi, hậu quả và rủi ro.
- **Approve – Phê duyệt:** Người có thẩm quyền quyết định có được tiến hành, trong phạm vi nào và với điều kiện gì.
- **Execute – Thực thi:** Người hoặc hệ thống áp dụng thay đổi, xuất/chia sẻ/xóa dữ liệu hoặc cấp quyền.
- **Verify – Kiểm chứng:** Xác nhận kết quả khớp yêu cầu được phê duyệt, không vượt phạm vi.
- **Monitor / Audit – Giám sát:** Phát hiện bypass, lạm dụng, sai lệch và kiểm tra độc lập theo lịch.

Không phải mỗi chức năng phải do một phòng ban khác nhau đảm nhận trong mọi tình huống. Trọng tâm là **loại trừ sự kết hợp nguy hiểm của các quyền trong cùng một yêu cầu**, có cơ chế đối chiếu độc lập ở điểm đủ quan trọng.

### 2.1. Minh họa luồng

~~~mermaid
flowchart TD
    A[Người đề nghị: nêu mục đích/phạm vi] --> B[Người đánh giá: privacy/security/business]
    B --> C{Người có thẩm quyền phê duyệt?}
    C -->|Không| D[Trả lại hoặc từ chối có lý do]
    C -->|Có| E[Khóa phạm vi, điều kiện, thời hạn]
    E --> F[Người hoặc job được ủy quyền thực thi]
    F --> G[Đối chiếu kết quả với phạm vi đã duyệt]
    G --> H[Audit độc lập và đóng hồ sơ]
    G -->|Sai lệch| I[Dừng, thu hồi/khôi phục và xử lý sự cố]
~~~

**Nguyên tắc:** Không được phép thay đổi phạm vi sau khi phê duyệt mà vẫn dùng lại chữ ký cũ. Khi phạm vi, đối tượng, bên nhận hoặc rủi ro thay đổi, hệ thống cần **đánh giá lại theo quy trình**.

### 2.2. Phê duyệt và thực thi có mức quyền khác nhau

Người phê duyệt thường cần biết **mục đích, căn cứ, phạm vi và rủi ro**, không nhất thiết cần tải toàn bộ dữ liệu thô. Người thực thi có thể cần quyền chạy tác vụ được giới hạn, không nhất thiết có quyền **thay đổi chính sách phê duyệt**.

Thiết kế tốt không trao quyền dữ liệu rộng cho tất cả người tham gia review chỉ vì họ giữ một vai trò trong workflow.

## 3. SoD khác gì dual control, four-eyes và least privilege?

| Khái niệm | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Separation of Duties (SoD)** | Những nhiệm vụ nào không nên do cùng một người kiểm soát từ đầu đến cuối? | Người đề nghị cấp quyền không được tự phê duyệt cấp quyền nhạy cảm |
| **Maker–checker** | Có người độc lập kiểm tra/duyệt hành động do người khác chuẩn bị không? | A lập danh sách export, B kiểm tra phạm vi rồi duyệt |
| **Four-eyes principle** | Có ít nhất hai người tham gia kiểm tra quyết định rủi ro không? | Reviewer thứ hai kiểm tra gói dữ liệu đặc biệt nhạy cảm |
| **Dual control** | Hành động có yêu cầu hai chủ thể/quyền phối hợp để được thực hiện không? | Hai vai trò độc lập cho phép tác vụ giải mã/xuất đặc biệt |
| **Least privilege** | Mỗi người/service có ít quyền nhất để hoàn thành nhiệm vụ không? | Operator chỉ chạy job theo case đã duyệt |
| **Need to know** | Có cần xem nội dung dữ liệu để làm nhiệm vụ không? | Approver nhìn metadata, không đọc bệnh án |
| **Just-in-time access (JIT)** | Quyền nhạy cảm có chỉ được cấp đúng lúc và hết hạn không? | Quyền chạy thao tác phục hồi trong phiên ngắn |
| **Immutable / tamper-evident audit** | Người thực thi có thể sửa dấu vết kiểm soát không? | Event audit được gửi sang hệ thống riêng có quyền hạn chế |

Các nguyên tắc hỗ trợ lẫn nhau nhưng **không đồng nghĩa**. Một job có hai chữ ký vẫn có thể không an toàn nếu người ký B chỉ là tài khoản phụ của người A. Một phê duyệt tốt vẫn thiếu SoD nếu chính người thực thi có thể sửa chính sách và xóa toàn bộ audit.

### 3.1. “Hai tài khoản” không bằng “hai người độc lập”

Tài khoản chính và tài khoản admin của cùng nhân viên có thể mang hai vai trò kỹ thuật nhưng **không tạo kiểm chứng độc lập**. Khi yêu cầu SoD giữa hai con người, cơ chế phải biết mối quan hệ đó và không cho một cá nhân phê duyệt thao tác của chính mình.

### 3.2. “Hai phòng ban” cũng chưa đủ nếu cùng quyền lợi và một người kiểm soát

Những vai trò có thể cùng phụ thuộc một người quản lý hoặc cùng chịu áp lực KPI. Cần xem **xung đột lợi ích, quyền cấp lại role, quyền thay approver và khả năng bỏ qua luồng**, không chỉ tên phòng ban trên sơ đồ tổ chức.

## 4. Tư duy theo kịch bản tổn hại thay vì phê duyệt mọi thứ

Không cần hai người ký cho mỗi lần người học thay biệt danh trong tài khoản. SoD quá rộng có thể làm chậm thực hiện quyền, khiến nhân viên tìm cách đi vòng hoặc cấp quyền “đặc biệt” vĩnh viễn.

Nên đánh giá theo **hậu quả với cá nhân** và **khả năng lạm dụng**, ví dụ:

| Hoạt động | Nguy cơ | Thiết kế SoD gợi ý |
| --- | --- | --- |
| Người học sửa ngôn ngữ giao diện của chính mình | Thấp, dễ đảo ngược | Xác thực/ủy quyền tự phục vụ, audit phù hợp |
| Người học tải vài dữ liệu hồ sơ của chính mình | Thường giới hạn nếu có xác thực và đúng scope | Quyền self-service gắn subject, không cần duyệt tay mặc định |
| Nhân viên xuất toàn bộ dữ liệu nhạy cảm của một người | Cao hơn, có thể lộ và khó thu hồi | Case được xác minh, phê duyệt theo rủi ro, reviewer khác trước bàn giao |
| Chia sẻ tập dữ liệu nhiều người cho đối tác mới | Cao, ảnh hưởng nhiều cá nhân | Đánh giá privacy/legal, owner phê duyệt và executor giới hạn |
| Xóa hàng loạt dữ liệu production | Có thể không phục hồi, vi phạm nghĩa vụ lưu giữ | Phê duyệt phạm vi độc lập, job có giới hạn và xác minh sau |
| Thay thời hạn retention | Có thể tăng thu giữ hoặc xóa sớm | Owner và privacy/legal xem điều kiện; triển khai/tự chứng minh tách phù hợp |
| Bật SDK tự thu tracking cho mọi người | Có thể mở rộng dữ liệu ngoài thông báo | Purpose/data-flow review và cổng phát hành riêng |
| Cấp quyền admin truy cập kho chứa dữ liệu cá nhân | Có nguy cơ truy cập trái phép quy mô lớn | Owner tài sản phê duyệt, IAM executor và audit độc lập |
| Truy cập khẩn cấp để cứu người/hạ rủi ro bảo mật | Có áp lực thời gian | Break-glass theo điều kiện, quyền tạm, review bắt buộc sau |

**Điểm chính:** Mức kiểm soát tăng khi **quy mô, độ nhạy, không thể đảo ngược, bên nhận mới, tự động hóa quyết định hoặc khả năng ảnh hưởng quyền** tăng.

## 5. Nhận diện xung đột nhiệm vụ bằng ma trận SoD

Một **SoD conflict matrix** chỉ rõ những cặp chức năng không nên đồng thời do một cá nhân nắm trong một loại giao dịch có rủi ro.

| Chức năng A | Chức năng B | Xung đột chính | Kiểm soát |
| --- | --- | --- | --- |
| Đề nghị export | Tự phê duyệt export | Tự hợp thức hóa chia sẻ | Chặn self-approval |
| Đề nghị xóa | Tự phê duyệt xóa hàng loạt | Xóa ngoài mục đích hoặc sai phạm vi | Independent approver |
| Phê duyệt truy cập | Tự cấp/sửa role của mình | Leo thang đặc quyền | Tách IAM admin và resource owner |
| Thực thi xóa | Sửa/xóa audit xóa | Che giấu thao tác | Tách hệ thống audit, write-only logging |
| Triển khai SDK | Tự quyết không cần đánh giá privacy | Data creep | Release gate và data contract |
| Quản trị vendor | Tự chọn bên nhận và gửi dữ liệu | Chia sẻ không được xem xét | Data owner/privacy review |
| Xác minh người yêu cầu | Tự thay người nhận cuối không kiểm soát | Gửi nhầm cho người khác | Recipient binding, independent review ở trường hợp rủi ro |
| Người tạo PIA | Tự phê duyệt rủi ro còn lại vượt ngưỡng | Che mờ hạn chế thiết kế | Chủ thể có thẩm quyền phê duyệt độc lập |
| Operator | Tự mở quyền break-glass và xóa bằng chứng | Lạm dụng truy cập khẩn cấp | JIT, audit ngoài quyền operator, post-review |

Ma trận là **điểm khởi đầu**; từng tổ chức cần định nghĩa phạm vi transaction, những kết hợp bị cấm, ngoại lệ, owner và cách kiểm soát. Một nhân viên có thể có hai role trên toàn tổ chức nhưng **không được dùng cả hai để tự phê duyệt cùng yêu cầu** nếu chính sách quy định xung đột theo giao dịch.

### 5.1. Static và dynamic SoD

- **Static SoD:** Ngăn một tài khoản/cá nhân có đồng thời hai nhóm quyền xung đột. Ví dụ người có quyền phê duyệt JIT không có quyền quản trị nền tảng audit.
- **Dynamic SoD:** Một người có thể nắm nhiều role khi cần, nhưng **không được đề nghị và duyệt cùng một transaction**. Ví dụ người quản lý có thể tạo đề nghị ở dự án A và phê duyệt đề nghị của người khác ở dự án B.

Dynamic SoD phù hợp nhiều nhóm nhỏ, nhưng phải được **thực thi trong workflow/backend**, không chỉ kỳ vọng nhân viên nhớ tự né.

## 6. Phân biệt chức năng tổ chức và vai trò dữ liệu pháp lý

Không nên nhầm role trong workflow với vai trò **controller/processor** theo luật dữ liệu cá nhân.

### 6.1. Vai trò pháp lý của hoạt động xử lý

- **Controller / bên kiểm soát dữ liệu:** quyết định mục đích và phương tiện thiết yếu trong phạm vi luật áp dụng.
- **Processor / bên xử lý dữ liệu:** xử lý thay mặt controller theo chỉ dẫn, nghĩa vụ và thỏa thuận phù hợp.
- **Joint controllers / các bên cùng kiểm soát:** cùng quyết định trong trường hợp pháp luật xác định.
- **Independent controller / bên kiểm soát độc lập:** tự có mục đích/phương tiện trong phạm vi hoạt động của mình.

Cách gọi chính xác và nghĩa vụ phải đánh giá theo **luật áp dụng**, không quyết định chỉ từ tiêu đề trên hợp đồng.

### 6.2. Vai trò vận hành nội bộ

- **Business/process owner:** chịu trách nhiệm mục tiêu nghiệp vụ và chấp nhận những điều kiện trong thẩm quyền.
- **Data owner / dataset owner:** quản trị phạm vi sử dụng, quyền truy cập và chất lượng dữ liệu.
- **Privacy/legal:** tư vấn và đánh giá căn cứ, quyền, nghĩa vụ, rủi ro theo phân công.
- **Security/IAM:** kiểm soát quyền, xác thực, audit và sự cố kỹ thuật.
- **Engineering/data operations:** triển khai đúng thay đổi đã duyệt.
- **Support/privacy operations:** tiếp nhận yêu cầu và điều phối quyền.
- **Compliance/audit:** đánh giá độc lập và giám sát việc tuân thủ.
- **DPO nếu có:** giữ vai trò pháp lý theo khuôn khổ áp dụng, chú trọng độc lập và tránh xung đột lợi ích.

**Một người phê duyệt ticket nội bộ không đương nhiên trở thành controller pháp lý.** Controller là vai trò gắn với hoạt động quyết định mục đích/phương tiện và nghĩa vụ luật; workflow approval là một phần quản trị nội bộ.

## 7. Vai trò DPO: tư vấn độc lập, không mặc định “duyệt mọi thứ”

Trong phạm vi GDPR, **Điều 38–39** đặt ra vị trí, điều kiện và nhiệm vụ của DPO, bao gồm tư vấn, giám sát tuân thủ, tư vấn về DPIA và hợp tác với cơ quan giám sát trong những trường hợp áp dụng. DPO phải được tham gia kịp thời và có điều kiện thực hiện nhiệm vụ phù hợp, không nhận chỉ đạo về cách thực thi nhiệm vụ theo Điều 38.

### 7.1. Vì sao không nên đặt DPO thành người quyết định mọi mục đích?

Nếu một người vừa **quyết định mục đích/phương tiện xử lý** vừa mang trách nhiệm **giám sát độc lập chính quyết định đó**, có thể xuất hiện xung đột lợi ích. Dưới GDPR, cần đánh giá xung đột theo vai trò DPO và Điều 38(6).

Một mô hình hợp lý có thể là:

- Business owner chịu trách nhiệm mục tiêu và quyết định trong thẩm quyền.
- Privacy/legal/DPO được tham vấn đúng phạm vi, đưa ra đánh giá và cảnh báo.
- Người có thẩm quyền quản trị chấp nhận hoặc từ chối rủi ro theo chính sách và luật.
- Engineering thực thi trong phạm vi đã duyệt.
- Audit hoặc bộ phận phù hợp kiểm tra độc lập.

**Không kết luận** rằng DPO không bao giờ được tham gia phê duyệt nội bộ. Điều quan trọng là **thiết kế đúng chức năng, tránh tự kiểm tra quyết định của chính mình và không làm suy giảm vị trí độc lập theo pháp luật áp dụng**.

### 7.2. Ý kiến DPO có thể phải được xử lý có trách nhiệm

Nếu DPO đưa ra cảnh báo rủi ro mà người có thẩm quyền vẫn quyết định tiến hành, cần quy trình đánh giá và ghi lý do phù hợp, không ghi “DPO đã xem” thành bằng chứng rằng DPO tự chịu mọi trách nhiệm cho quyết định.

## 8. Xây ma trận RACI đúng cách

**RACI** phân biệt:

- **R – Responsible:** thực hiện công việc.
- **A – Accountable:** chịu trách nhiệm cuối cho kết quả/quyết định trong cơ cấu tổ chức.
- **C – Consulted:** được tham vấn trước khi quyết định.
- **I – Informed:** được thông báo.

Với mỗi hoạt động, thường nên xác định **một đầu mối A rõ ràng**, nhưng mô hình trách nhiệm pháp lý thực tế có thể phức tạp hơn bảng tổ chức. Không sử dụng RACI để loại bỏ trách nhiệm controller hoặc nghĩa vụ của các bên.

### 8.1. Ma trận mẫu cho hoạt động quyền riêng tư

| Hoạt động | Product/business owner | Data owner | Privacy/legal/DPO phù hợp | Security/IAM | Engineering/operator | Internal audit |
| --- | --- | --- | --- | --- | --- | --- |
| Định nghĩa mục đích mới | **A/R** | C | C | C | C | I |
| Đánh giá căn cứ và điều kiện xử lý | A cho quyết định nghiệp vụ | C | **R/C** theo phân công | C | I | I |
| Duyệt trường dữ liệu nhạy cảm mới | **A** | R | C | C | I | I |
| Triển khai schema/SDK | A đối với tính năng | C | C khi có trigger | C | **R** | I |
| Duyệt chia sẻ vendor mới | A | R/C | C | C | I | I |
| Thực thi export nhạy cảm đã duyệt | I | A cho phạm vi | C | C | **R** | I |
| Xóa dữ liệu theo lịch đã phê duyệt | I/C | **A** | C | C | **R** | I |
| Phê duyệt truy cập đặc quyền | C | **A** cho tài sản | C khi cần | R/C | I | I |
| Hậu kiểm access/break-glass | I | C | C | R | C | **A/R** hoặc chức năng giám sát độc lập phù hợp |

Đây chỉ là **ví dụ tổ chức**, không phải RACI bắt buộc. Đừng gán A cho DPO theo mặc định chỉ vì họ là người hiểu luật nhất. Trong một thiết kế trưởng thành, RACI nội bộ cần được **bổ sung bởi SoD conflict matrix**, vì RACI không tự ngăn một người mang hai vai trò trong cùng ticket.

### 8.2. RACI không phải cơ chế ủy quyền

Một tài liệu ghi “Data owner là A” nhưng bất kỳ developer nào vẫn có quyền tự export data là thiếu kiểm soát. RACI phải kết nối với **IAM, workflow approval, CI/CD gates, giới hạn API, logging và hậu kiểm**.

## 9. Vòng đời phê duyệt có thể kiểm chứng

Một yêu cầu thay đổi/xử lý cần đi qua các trạng thái rõ ràng:

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Submitted: Người đề nghị gửi
    Submitted --> UnderReview: Được phân loại
    UnderReview --> Rejected: Không đủ điều kiện
    UnderReview --> ChangesRequested: Thiếu thông tin
    ChangesRequested --> Draft: Bổ sung/đổi phạm vi
    UnderReview --> Approved: Người có thẩm quyền duyệt
    Approved --> Executing: Executor khác được ủy quyền
    Executing --> Verification: Có kết quả và bằng chứng
    Verification --> Completed: Đối chiếu thành công
    Verification --> Remediation: Sai lệch hoặc thất bại
    Remediation --> Verification: Sửa và kiểm tra lại
    Rejected --> [*]
    Completed --> [*]
~~~

### 9.1. Bất biến quan trọng

1. Không thực thi khi thiếu phê duyệt bắt buộc.
2. Người đề nghị **không được tự phê duyệt** nếu giao dịch thuộc loại cấm self-approval.
3. Người thực thi không được **mở rộng subject, dataset, tenant, bên nhận hoặc thời hạn** ngoài phiếu duyệt.
4. Phê duyệt bị vô hiệu hoặc phải xét lại nếu các trường trọng yếu thay đổi.
5. Bản phê duyệt có **thời hạn, phiên bản và điều kiện** rõ.
6. Khi thực thi thất bại, không tự bỏ qua xác minh để đánh dấu thành công.
7. Người có thể thực thi không được tự sửa log/audit để xóa dấu vết.
8. Những ngoại lệ phải được xác định, giới hạn, ghi nhận và giám sát.

### 9.2. Tách quyết định khỏi thao tác

Người phê duyệt quyết định **“được làm gì”**. Người thực thi thực hiện đúng **“việc đã được phép”**. Người kiểm chứng xác nhận **“thực tế đã làm gì”**. Ba câu hỏi độc lập này làm giảm lỗ hổng giữa giấy tờ và hệ thống.

## 10. Hệ thống ticket cần ghi gì để SoD có tác dụng?

Một trường “approve=true” không đủ nếu không biết **ai**, **với mục đích nào**, **trong phạm vi nào** và **trên phiên bản nào** đã duyệt.

### 10.1. Thông tin cần quản trị

| Trường | Ý nghĩa |
| --- | --- |
| Case/change ID | Định danh giao dịch bất biến |
| Purpose | Mục đích xử lý/đổi hệ thống |
| Requester | Người đề nghị và đơn vị |
| Data subject scope | Cá nhân/nhóm/tenant liên quan |
| Data categories | Nhóm dữ liệu, mức nhạy cảm |
| Legal basis/conditions | Kết luận đánh giá theo luật áp dụng |
| Action | Export, delete, share, grant, retain, deploy |
| Intended recipient | Người nhận hoặc bên xử lý, vai trò |
| Retention/deletion impact | Tác động thời hạn/bản sao |
| Risk assessment | Mức rủi ro và biện pháp |
| Required approvals | Các vai trò, trình tự, lý do |
| Approval time/version | Thời điểm, phiên bản được duyệt |
| Execution identity | Người/job/service thực hiện |
| Execution parameters | Phạm vi thực tế đã chạy |
| Verification result | Kết quả kiểm chứng |
| Audit reference | Dấu vết và nơi kiểm tra |
| Expiry | Hạn quyền/phiếu duyệt/link |
| Exception/review | Ngoại lệ và phê duyệt bổ sung |

### 10.2. Mẫu YAML quản trị

~~~yaml
# Mẫu học tập, không phải schema bắt buộc.
change_id: privacy-op-2026-example-001
purpose: fulfil_verified_access_request
requester: support_operator_01
action: export_personal_data
subject_ref: verified_subject_123
tenant_ref: tenant_alpha
datasets:
  - account_profile
  - learning_progress
recipient:
  channel: authenticated_subject_portal
  authorized_subject_ref: verified_subject_123
risk_tier: high_if_sensitive_content
assessment:
  legal_basis_and_scope: documented_in_case
  third_party_data_review: required
approval:
  required_role: authorized_data_owner_or_delegate
  approver_must_differ_from_requester: true
  status: pending_independent_approval
  bound_to_case_version: 3
execution:
  allowed_only_after_approval: true
  service_role: restricted_export_runner
  parameters_locked_to_approved_scope: true
verification:
  independent_review_when_required: true
  manifest_and_recipient_match: required
audit:
  recorded_separately_from_executor: true
  retention: approved_evidence_schedule
expiry:
  access_and_package: governed_by_policy
~~~

Những giá trị **pending** hoặc **documented_in_case** là placeholder cần được giải quyết trong hồ sơ thật. Không tự xem một file YAML là cơ chế phân quyền có hiệu lực khi backend không kiểm tra các điều kiện tương ứng.

## 11. Ràng buộc quyền bằng IAM, RBAC, ABAC và điều kiện giao dịch

### 11.1. RBAC: vai trò có giới hạn

**Role-Based Access Control (RBAC)** giới hạn quyền theo vai trò: người khởi tạo, approver, operator, auditor, IAM admin. Tuy nhiên, một người có nhiều role có thể gây xung đột nếu workflow không kiểm tra ai đã khởi tạo cùng request.

### 11.2. ABAC: thuộc tính và ngữ cảnh

**Attribute-Based Access Control (ABAC)** có thể dựa vào:

- Tài khoản đã xác thực.
- Chủ thể dữ liệu và tenant được xác minh.
- Mức dữ liệu nhạy cảm.
- Mục đích và loại thao tác.
- Trạng thái phê duyệt.
- Người đề nghị khác người phê duyệt.
- Trạng thái người đại diện.
- Hạn hiệu lực.
- Loại môi trường, điều kiện an toàn và thiết bị phù hợp.

Cần kiểm tra ở **backend, job runner, API download, storage và những nơi thực thi cuối**, không chỉ ẩn nút trên giao diện.

### 11.3. Pseudocode kiểm soát

~~~text
function authorizeSensitiveOperation(actor, request, approval):
    require actor.authenticated
    require request.purpose_documented
    require approval.status == APPROVED
    require approval.version == request.immutable_version
    require approval.not_expired
    require approval.scope == request.scope

    if request.policy.requires_independent_approver:
        require approval.person_id != request.requester.person_id

    require actor.has_execution_role_for(request.action)
    require actor.scope.includes(request.tenant, request.data_categories)
    require request.recipient == approval.approved_recipient

    allow_execution_with_approved_parameters_only()
~~~

Đây là **logic minh họa**, không phải mã production. Hệ thống thật còn cần bảo vệ session, token, race conditions, idempotency, logging và xử lý thất bại.

### 11.4. Đừng để một người sửa chính sách để tự bỏ chặn

Nếu người không thể tự duyệt ticket lại có quyền sửa cấu hình **requires_independent_approver=false**, SoD dễ bị vô hiệu. Việc đổi **chính sách SoD, role mapping hoặc nguồn danh tính approver** phải có quản trị riêng, audit và thử nghiệm.

## 12. Quyền truy cập dữ liệu: tránh self-approval và self-provisioning

Một sự kiện cấp quyền dữ liệu cá nhân có thể có các vai trò:

- Người cần truy cập để làm một nhiệm vụ đã xác định.
- Chủ sở hữu tập dữ liệu quyết định phạm vi cần.
- Privacy/security được tham vấn khi rủi ro yêu cầu.
- IAM hoặc hệ thống tự động cấp đúng role.
- Người kiểm tra quyền thực tế và lịch thu hồi.

### 12.1. Luồng đề nghị quyền truy cập

~~~mermaid
flowchart TD
    A[Nhân viên đề nghị truy cập] --> B[Kiểm tra mục đích và mức dữ liệu tối thiểu]
    B --> C[Data owner phê duyệt phạm vi/hạn]
    C --> D[IAM cấp quyền theo role/JIT]
    D --> E[Hệ thống thực thi chính sách tại nguồn]
    E --> F[Audit truy cập và rà soát định kỳ]
    F --> G[Thu hồi khi hết hạn/chuyển vai trò]
~~~

### 12.2. Không phê duyệt chung chung

“Cho phép truy cập database production” không cho biết **bảng nào, dữ liệu nào, môi trường nào, trong bao lâu, vì mục đích gì**. Phê duyệt nên đủ cụ thể để thi hành và kiểm thử.

### 12.3. Cấm các chuỗi leo thang quyền

Một IAM administrator có thể quản lý kỹ thuật việc cấp quyền nhưng không nhất thiết có quyền **tự quyết việc sử dụng dữ liệu nhạy cảm**. Khi cần quyền khẩn cấp, dùng quy trình JIT/break-glass thay vì cấp vĩnh viễn quyền đọc mọi dữ liệu.

## 13. DSAR: tách xác minh, biên soạn, phê duyệt và bàn giao

**Data Subject Rights Request (DSAR)** có thể liên quan quyền truy cập, chỉnh sửa, xóa, hạn chế hoặc các quyền khác tùy luật. Quy trình phải bảo đảm dữ liệu được giao **đúng người** và hành động được thực hiện **đúng phạm vi**.

### 13.1. Vai trò đề xuất theo rủi ro

| Giai đoạn | Nhiệm vụ | Kiểm soát SoD |
| --- | --- | --- |
| Intake | Tiếp nhận yêu cầu, ghi mốc thời gian | Không để request bị xóa tùy ý |
| Identity/authority | Xác minh chủ thể hoặc đại diện | Người chuẩn bị bộ export không tự thay kết quả xác minh |
| Scope/legal review | Xác định quyền, nguồn và ngoại lệ | Privacy/legal tham gia khi rủi ro hoặc tranh chấp |
| Retrieval | Truy xuất bằng adapter được giới hạn | Operator không chọn người nhận mới |
| Redaction/review | Xử lý dữ liệu người khác và bí mật hợp lệ | Review độc lập cho dữ liệu nhiều người/nhạy cảm |
| Release | Phê duyệt gói thành phẩm nếu cần | Người release không đổi subject/recipient ngoài scope |
| Delivery | Người dùng tải qua kênh phù hợp | Backend kiểm tra subject/case lúc tải |
| Close/audit | Ghi kết quả và xử lý file tạm | Bằng chứng không do riêng executor tự sửa/xóa |

### 13.2. Không biến SoD thành rào cản quyền hợp lệ

Một người học đang đăng nhập và tải bản sao **những trường thông thường của chính mình** có thể dùng self-service có kiểm tra quyền mà không cần chờ hai nhân viên ký. Nhưng một nhân viên **trích xuất hồ sơ y tế của nhiều học viên** theo yêu cầu không thông thường cần kiểm tra nghiêm ngặt hơn.

### 13.3. Maker–checker phải đọc đúng thứ cần kiểm tra

Reviewer không nhất thiết phải nhìn toàn bộ dữ liệu cá nhân. Có thể kiểm tra **manifest, subject ID, tenant, loại dữ liệu, kết quả redaction, kênh nhận và phạm vi phê duyệt**. Với nội dung có dữ liệu người thứ ba, reviewer có thể cần xem phần liên quan trong môi trường hạn chế thay vì tải bản sao ra máy riêng.

## 14. Ngăn giao dữ liệu cho sai người trong quy trình có nhiều vai trò

SoD không bảo đảm an toàn nếu các bước không liên kết đúng dữ liệu.

### 14.1. Liên kết các bất biến

~~~text
approved_case.subject == export_package.subject
approved_case.tenant == export_package.tenant
approved_case.scope == export_package.allowed_scope
approved_case.recipient == delivery.recipient
approved_case.version == released_package.version
approver.person_id != requester.person_id  # nếu SoD áp dụng
downloader.authorized_for(package) == true
download_link.not_expired == true
~~~

Nếu một bất biến sai, hệ thống **dừng giao**, không tự chọn record “gần đúng” hoặc bỏ qua vì đã có chữ ký.

### 14.2. Redaction cần kiểm chứng độc lập khi rủi ro cao

Một PDF bị che tên bằng hình đen nhưng vẫn copy được chữ bên dưới là ví dụ reviewer nhìn ảnh hiển thị có thể không phát hiện. Cần **redaction thực sự** và kiểm tra lớp văn bản/metadata/tệp đính kèm. Không dùng SoD thay cho kiểm thử bản thành phẩm.

### 14.3. Ai được sửa người nhận?

Nếu nhân viên hỗ trợ có thể thay email cuối sau khi gói đã duyệt, phê duyệt ban đầu mất giá trị. Việc đổi người nhận cần **xác minh lại thẩm quyền và kênh** theo rủi ro, không chỉ sửa trường email trong ticket.

## 15. Xóa dữ liệu: tách quyết định pháp lý và thao tác kỹ thuật

Xóa dữ liệu là hoạt động có thể khó đảo ngược và liên quan nhiều bản sao. Có những tình huống:

- Cá nhân yêu cầu xóa theo quyền áp dụng.
- Dữ liệu hết thời hạn theo retention schedule.
- Tổ chức phải ngừng một mục đích và xử lý những dữ liệu liên quan.
- Dữ liệu được giữ lại do nghĩa vụ pháp lý hoặc ngoại lệ thích hợp.
- Hệ thống có backup, queue, archive, cache và nhà cung cấp.

### 15.1. Ai quyết định điều gì?

**Đánh giá quyền/căn cứ:** Xem luật áp dụng, phạm vi, ngoại lệ và điều kiện lưu giữ.

**Phê duyệt phạm vi:** Chỉ rõ subject, tenant, dataset, mục đích, nơi xóa và trường cần giữ có căn cứ.

**Thực thi:** Job/operator được cấp quyền giới hạn chạy xóa đúng tham số đã duyệt.

**Xác minh:** Đối chiếu kết quả theo nơi xử lý, trạng thái backend và bằng chứng, không chỉ dựa vào một cờ “deleted=true”.

### 15.2. Pseudocode thao tác xóa có kiểm soát

~~~text
function runApprovedDeletion(jobActor, approvedCase):
    require approvedCase.action == DELETE
    require approvedCase.status == APPROVED
    require jobActor.has_role(DELETION_OPERATOR)
    require approvedCase.scope_immutable
    require approvedCase.not_expired

    targets = resolve_exact_approved_subjects_and_datasets()
    require targets.match(approvedCase.scope)
    require no_unreviewed_legal_hold_conflict()

    execute_deletion_using_restricted_job(targets)
    emit_tamper_evident_result_metadata()
    request_independent_verification()
~~~

Ví dụ này không quyết định **luật nào bắt buộc xóa hay giữ**; phần đó phải được đánh giá trước và phản ánh trong workflow.

### 15.3. Xóa theo retention đã phê duyệt

Không phải mỗi bản ghi đến hạn đều cần con người phê duyệt riêng. Có thể **phê duyệt chính sách retention một lần đúng thẩm quyền**, tự động thực thi purge theo policy, sau đó kiểm tra định kỳ và giám sát ngoại lệ. Tách nhiệm vụ ở đây nằm giữa **người đặt/chấp nhận chính sách** và **cơ chế thực thi, đánh giá kết quả**.

## 16. Thay đổi thời hạn lưu giữ và legal hold

Một đề xuất “giữ log thêm hai năm để nghiên cứu” có thể làm tăng phạm vi xử lý; một đề xuất “xóa mọi bản ghi cũ ngay” có thể xung đột nghĩa vụ lưu chứng cứ.

### 16.1. Phân biệt ba loại quyết định

| Quyết định | Bên cần tham gia | Rủi ro SoD |
| --- | --- | --- |
| Đặt thời hạn retention | Business/data owner, privacy/legal theo phân công | Một người tự đặt chính sách để thu giữ vô hạn |
| Tạo hoặc gỡ legal hold hợp lệ | Bộ phận có thẩm quyền theo luật/quy trình | Người chịu ảnh hưởng tự gỡ hold để xóa chứng cứ |
| Chạy purge theo lịch | Engineering/platform job có quyền giới hạn | Executor tự sửa policy trước khi xóa |

### 16.2. Giữ dữ liệu do pháp luật yêu cầu không đồng nghĩa giữ cho mọi mục đích

Khi có nghĩa vụ giữ dữ liệu, cần giới hạn **người truy cập, mục đích và thời hạn thực tế**. Không nên cho nhóm analytics tận dụng dữ liệu đang được giữ vì một nghĩa vụ khác mà không có đánh giá thích hợp.

### 16.3. Kiểm tra việc thay chính sách

Mỗi lần tăng/giảm thời hạn cần rà soát:

- Cơ sở và mục đích.
- Loại dữ liệu và rủi ro.
- Thông báo cho người dùng khi áp dụng.
- Phạm vi kho chính, cache, queue, backup, vendor.
- Ảnh hưởng tới quyền xóa/hạn chế.
- Khả năng kiểm chứng đã áp dụng đúng.
- Cơ chế rollback/khôi phục an toàn khi được phép.

## 17. Chia sẻ dữ liệu và xuất dữ liệu cho đối tác

Một bước chia sẻ có thể tạo hậu quả khó thu hồi. Khi dữ liệu đã đến controller độc lập khác, tổ chức có thể không có quyền đơn phương điều khiển toàn bộ cách bên đó xử lý.

### 17.1. Luồng phê duyệt theo bốn câu hỏi

1. **Tại sao cần chia sẻ?** Mục đích, căn cứ và điều kiện.
2. **Chia sẻ dữ liệu nào?** Field, nhóm chủ thể, nguồn, độ nhạy và mức tối thiểu.
3. **Bên nhận là ai?** Vai trò controller/processor, subprocessor, nơi lưu/truy cập, mục đích thứ cấp.
4. **Bàn giao và kiểm chứng thế nào?** Kênh, phân quyền, hợp đồng, retention, audit và xử lý quyền.

### 17.2. SoD giữa kinh doanh và kỹ thuật

Một business manager muốn tích hợp vendor không nên vì thế được tự tạo API key đọc tất cả hồ sơ. Vendor manager đàm phán hợp đồng không nên tự chạy script export. Engineering thực hiện tích hợp không nên tự quyết mục đích sử dụng mới khi phát hiện dữ liệu có thể tận dụng cho thêm phân tích.

### 17.3. Data sharing gate

~~~mermaid
flowchart TD
    A[Đề nghị chia sẻ cho đối tác] --> B[Purpose/basis và necessity review]
    B --> C[Đánh giá vai trò, hợp đồng, transfer và rủi ro]
    C --> D[Phê duyệt bởi người có thẩm quyền]
    D --> E[Cấu hình recipient và field allowlist]
    E --> F[Kiểm thử payload giả lập]
    F --> G[Cho phép gửi trong scope]
    G --> H[Theo dõi và tái đánh giá khi thay đổi]
~~~

Không dùng một dòng “DPA đã ký” làm bằng chứng payload đã tối thiểu và bên nhận được cấp đúng quyền.

## 18. Privacy by Design trong thay đổi sản phẩm, SDK và AI

Một tính năng mới có thể thêm trường dữ liệu, tạo nhãn suy diễn hoặc bật SDK thu hành vi. Nếu kỹ sư có thể tự cấu hình và deploy mà không có **phê duyệt phù hợp với rủi ro**, tài liệu privacy dễ lệch khỏi hệ thống thật.

### 18.1. Phân vai theo giai đoạn

- **Product/business:** mô tả mục tiêu và giá trị của tính năng.
- **Data engineering:** mô tả trường, luồng, nơi lưu và bên nhận.
- **Privacy/legal/DPO phù hợp:** đánh giá căn cứ, nghĩa vụ minh bạch, điều kiện dữ liệu đặc biệt và rủi ro.
- **Security:** kiểm tra quyền, mã hóa, logging và bên nhận.
- **Authorized decision maker:** phê duyệt phát hành trong thẩm quyền.
- **Release operator/CI:** triển khai phiên bản được phê duyệt, không đổi payload tùy ý.
- **Monitoring/audit:** so sánh luồng thực với contract và điều kiện duyệt.

### 18.2. Các trigger cần quay lại bước đánh giá

- Thêm mục đích hoặc nhóm người dùng.
- Thêm trường, đặc biệt dữ liệu nhạy cảm hoặc dẫn xuất.
- Đổi SDK, telemetry, session replay hoặc provider AI.
- Đổi từ gợi ý hỗ trợ sang quyết định ảnh hưởng đáng kể.
- Đổi bên nhận, địa điểm xử lý hoặc subprocessor.
- Tăng retention hoặc mức độ liên kết dữ liệu.
- Thay cơ chế đồng ý, rút, phản đối hoặc thực hiện quyền.
- Phát hiện payload thực khác thông báo.

### 18.3. Bản phê duyệt phải gắn với artifact

Ví dụ phê duyệt chỉ cho **event schema v3** nhưng release chứa schema v4 có thêm email. CI nên chặn vì phiên bản triển khai không khớp. Phê duyệt không được áp dụng như một giấy thông hành vĩnh viễn cho mọi thay đổi trong tương lai.

## 19. Phê duyệt PIA/DPIA và chấp nhận rủi ro còn lại

**PIA/DPIA** giúp xác định rủi ro đối với quyền và tự do cá nhân, biện pháp giảm thiểu và việc có thể triển khai hay không. Việc “đã có bảng risk register” không có nghĩa mọi rủi ro được giải quyết.

### 19.1. Tách người tạo, người tư vấn và người quyết định

| Vai trò | Chức năng |
| --- | --- |
| Feature/data owner | Mô tả hoạt động, mục đích, dữ liệu và phương án thay thế |
| Privacy/legal/DPO phù hợp | Tư vấn/đánh giá nghĩa vụ, rủi ro, điều kiện cần |
| Security/engineering | Chứng minh kiểm soát kỹ thuật, luồng và tính khả thi |
| Người có thẩm quyền chấp nhận rủi ro | Quyết định trong giới hạn pháp luật và chính sách |
| Reviewer độc lập | Kiểm tra bằng chứng, tính đầy đủ và việc thực thi cam kết |
| Auditor | Giám sát chất lượng quy trình và quyết định theo quyền hạn |

### 19.2. Không thể “phê duyệt” một hoạt động trái luật

Một cấp quản lý có thể chấp nhận rủi ro kinh doanh trong thẩm quyền, nhưng **không biến một hoạt động không có căn cứ pháp lý hoặc bị cấm thành hợp lệ bằng chữ ký**. Khi phát hiện điểm không thể đáp ứng, cần **thay thiết kế, dừng hoặc xử lý theo điều kiện pháp lý đặc thù**.

### 19.3. Tham vấn DPO không phải tự động chuyển trách nhiệm quyết định

Theo khuôn khổ như GDPR, DPO có vai trò tư vấn về DPIA và giám sát tuân thủ; sự tham gia của DPO không làm mất trách nhiệm của controller hay người quyết định được ủy quyền phù hợp.

## 20. Phê duyệt hoạt động liên quan dữ liệu nhạy cảm

Dữ liệu sức khỏe, thông tin trẻ em, dữ liệu sinh trắc hoặc các loại nhạy cảm khác có thể cần **điều kiện và biện pháp tăng cường** theo luật/bối cảnh.

### 20.1. Mô hình cần tránh

Một nhóm hỗ trợ muốn “hiểu học viên hơn” nên mở quyền xem toàn bộ hồ sơ sức khỏe cho giảng viên, được người quản lý trực tiếp đồng ý qua chat, và ngay lập tức sửa role production.

Những câu hỏi bị bỏ sót:

- Mục đích cụ thể và tính cần thiết?
- Có phương án chỉ cung cấp **nhu cầu hỗ trợ** thay vì chẩn đoán?
- Ai có thẩm quyền phê duyệt?
- Có cơ sở/điều kiện xử lý dữ liệu nhạy cảm phù hợp không?
- Những người nào thật sự cần xem?
- Quyền tồn tại bao lâu?
- Có cần thông báo cho chủ thể?
- Ai kiểm chứng và thu hồi?

### 20.2. Thiết kế có phân tách

Người sở hữu nghiệp vụ đề nghị hành động, privacy/legal đánh giá điều kiện, data owner xác định phạm vi, IAM cấp quyền hẹp theo phê duyệt, và giám sát độc lập kiểm tra sử dụng. Khi rủi ro cao, reviewer có thể yêu cầu giới hạn output chỉ là **cài đặt hỗ trợ tiếp cận cần thiết**, không phải chi tiết bệnh án.

### 20.3. Không thu dữ liệu để “có tài liệu phê duyệt”

Quy trình phê duyệt không nên bắt nhân viên tải bản sao hồ sơ sức khỏe của mọi học viên làm tài liệu đính kèm. Dùng **metadata, kết quả phân loại và đánh giá có kiểm soát**, chỉ mở dữ liệu gốc cho người có nhiệm vụ hợp lệ.

## 21. Break-glass: ngoại lệ khẩn cấp có kiểm soát

Trong một số tình huống, chờ một approver trực tuyến có thể làm chậm việc khắc phục sự cố nghiêm trọng hoặc bảo vệ lợi ích thiết yếu. SoD phải có cơ chế **khẩn cấp được thiết kế từ trước**, chứ không tạo “admin bất tử” để dùng khi vội.

### 21.1. Các điều kiện thường cân nhắc

- Có sự kiện khẩn cấp được định nghĩa trong policy.
- Người sử dụng là đối tượng đã được xác thực và có quyền dùng break-glass.
- Cung cấp lý do/case ID ở mức phù hợp với khẩn cấp.
- Cấp **quyền JIT**, giới hạn tài nguyên, hành động và thời hạn.
- Gửi cảnh báo đến người giám sát độc lập.
- Ghi audit ở hệ thống không thuộc quyền xóa/sửa của executor.
- Tự thu hồi quyền và token khi hết hạn.
- Review sau sự kiện trong khung thời gian được chính sách định nghĩa.
- Xem xét sự cần thiết, tương xứng và nghĩa vụ thông báo/xử lý sự cố.

### 21.2. Sơ đồ khẩn cấp

~~~mermaid
flowchart TD
    A[Phát hiện sự kiện khẩn cấp] --> B[Xác thực operator và gắn case]
    B --> C[Kiểm tra điều kiện break-glass]
    C --> D[Quyền tạm giới hạn và giám sát]
    D --> E[Thực thi hành động cần thiết]
    E --> F[Tự hết hạn/thu hồi]
    F --> G[Review độc lập sau sự kiện]
    G --> H[Khắc phục sai lệch, điều chỉnh policy]
~~~

### 21.3. Không phải mọi việc “gấp” đều là khẩn cấp

Yêu cầu “đối tác đang chờ” hoặc “sắp tới hạn KPI” không tự đủ để xuất dữ liệu ngoài luồng. Quy trình phải định nghĩa **ngưỡng, trường hợp được áp dụng và người chịu trách nhiệm hậu kiểm**.

### 21.4. Khi không thể phê duyệt trước

Nếu hệ thống cho phép một hành động khẩn cấp không có approver trước, cần **kiểm soát bù trừ** mạnh: quyền giảm phạm vi, thời hạn ngắn, cảnh báo ngay, ghi log độc lập, kiểm chứng sau và chế tài khi lạm dụng. Không nên tuyên bố đó là quy trình SoD bình thường.

## 22. SoD trong ứng phó sự cố quyền riêng tư

Khi phát hiện chia sẻ sai, gửi nhầm dữ liệu hoặc lộ token, tổ chức cần xử lý nhanh mà vẫn tránh một người **vừa gây sự cố vừa tự kết luận không cần báo cáo**.

### 22.1. Phân vai tham khảo

| Nhiệm vụ | Nhóm thường tham gia | Kiểm soát quan trọng |
| --- | --- | --- |
| Phát hiện và báo cáo | Bất kỳ nhân viên/hệ thống giám sát | Không tạo áp lực che giấu sự cố |
| Containment kỹ thuật | Security/operations | Quyền khẩn cấp có log |
| Xác định dữ liệu và người bị ảnh hưởng | Data owner/engineering/privacy | Kết luận dựa bằng chứng, không đoán |
| Đánh giá pháp lý và nghĩa vụ thông báo | Privacy/legal/DPO phù hợp | Theo luật áp dụng và thời hạn riêng |
| Quyết định hành động/notification trong thẩm quyền | Incident decision owner | Không cho người liên quan tự duyệt vô kiểm soát |
| Thực thi thông báo và khắc phục | Nhóm được giao | Đúng nội dung/người nhận/kênh |
| Hậu kiểm | Audit/security/privacy độc lập theo chính sách | Không sửa/xóa chứng cứ ngoài quy trình |

### 22.2. Không để SoD làm chậm containment

Có thể cho phép một operator có quyền giới hạn **khóa link public hoặc thu hồi token ngay** khi phát hiện lộ, rồi hậu kiểm, thay vì chờ họp đủ năm người. SoD phù hợp là **tách quyền quyết định dài hạn và review**, không trì hoãn hành động giảm nguy cơ rõ ràng.

### 22.3. Không thể phê duyệt che giấu sự cố

Thẩm quyền nội bộ không được dùng để bỏ nghĩa vụ pháp lý khi điều kiện thông báo đã được kích hoạt. Theo GDPR có quy tắc về personal data breach và thông báo tại Điều 33–34; pháp luật khác có yêu cầu riêng cần đối chiếu.

## 23. Audit: người thực thi không được tự xóa dấu vết

Một workflow có thể được phê duyệt đúng nhưng khó giải trình nếu audit bị chỉnh sửa dễ dàng.

### 23.1. Audit nên lưu các sự kiện nào?

- Ai đề nghị, xem xét, duyệt hoặc từ chối.
- Vai trò và căn cứ ủy quyền tại thời điểm thực hiện.
- Phạm vi dữ liệu, loại hành động và phiên bản được duyệt.
- Ai hoặc job nào thực thi, thời điểm, hệ thống đích.
- Kết quả và lỗi quan trọng.
- Lần kiểm chứng và kết luận ngoại lệ.
- Quyền JIT/break-glass, thời điểm cấp/thu hồi.
- Thay đổi về policy, role và tài khoản đặc quyền.
- Liên hệ tới bản ghi kiểm thử và tài liệu rủi ro.

### 23.2. Ghi vừa đủ, không biến audit thành kho dữ liệu nhạy cảm

Audit không cần chứa toàn bộ hồ sơ cá nhân, raw export hoặc token. Ghi **case ID, dataset ID, số bản ghi, loại thao tác, trạng thái và tham chiếu bằng chứng** khi đủ để giải trình. Có thể cần bảo vệ những định danh trong audit vì chúng vẫn liên kết với cá nhân.

### 23.3. Tamper evidence và phân quyền

Một cơ chế mạnh có thể đẩy log vào kho riêng với **quyền ghi có giới hạn, truy cập đọc riêng và cơ chế chống sửa/xóa hoặc phát hiện thay đổi**, theo nhu cầu và yêu cầu hiện hành. Không mặc nhiên mọi môi trường phải dùng một công nghệ cụ thể; điểm cần đạt là người bị kiểm tra không thể dễ dàng **xóa bằng chứng mà không bị phát hiện**.

### 23.4. Audit của audit

Ai được thay thời hạn lưu log, xóa case record, thay nguồn thời gian hoặc sửa người approver? Những quyền này cũng cần được giám sát và phê duyệt, vì chúng có thể vô hiệu toàn bộ SoD nếu quản trị không phù hợp.

## 24. Reviewer độc lập cần kiểm tra điều gì?

Không nên yêu cầu người thứ hai nhấn “Approve” mà không có tiêu chí rõ. **Rubber-stamp approval** là tình trạng phê duyệt hình thức.

Một reviewer phù hợp có thể kiểm tra:

1. Mục đích đã được xác định, hợp pháp và đúng phạm vi?
2. Người đề nghị có thẩm quyền gửi yêu cầu?
3. Bên nhận/subject/tenant được xác minh?
4. Các trường dữ liệu có **tối thiểu và phù hợp**?
5. Những loại nhạy cảm hoặc dữ liệu người khác có cần điều kiện bổ sung?
6. Bản đồ dữ liệu và nhà cung cấp có đúng không?
7. Retention, backup, xóa và quyền có được xét?
8. Có giới hạn thời gian, kênh và khả năng thu hồi?
9. Rủi ro còn lại có nằm trong thẩm quyền chấp nhận?
10. Có bằng chứng kiểm thử hoặc tài liệu đủ tin cậy?
11. Có xung đột vai trò giữa requester, approver, executor?
12. Nếu điều kiện thay đổi, approval có tự hết hiệu lực?

**Reviewer không nên duyệt những việc họ không thể đánh giá.** Nếu thông tin thiếu, quy trình phải cho phép yêu cầu bổ sung, từ chối hoặc chuyển người có chuyên môn phù hợp.

## 25. Thiết kế phê duyệt có ngưỡng rủi ro

Có thể dùng **approval tiers** để tránh áp một cơ chế cho mọi việc:

| Tầng minh họa | Đặc điểm | Kiểm soát |
| --- | --- | --- |
| **T0 – Self-service giới hạn** | Người dùng làm việc thông thường trên dữ liệu của chính mình, rủi ro thấp | Xác thực, authorization, kiểm tra backend, audit phù hợp |
| **T1 – Quy trình chuẩn đã duyệt** | Tác vụ lặp lại có policy và scope cố định | Policy được duyệt độc lập, executor giới hạn, giám sát ngoại lệ |
| **T2 – Nhạy cảm hoặc thay đổi phạm vi** | Xuất dữ liệu nhạy cảm, vendor mới, access admin | Maker–checker hoặc phê duyệt độc lập phù hợp |
| **T3 – Tác động cao/khó đảo ngược** | Export nhiều chủ thể, xóa hàng loạt, thay retention quan trọng, quyết định AI đáng kể | Đánh giá liên chức năng, phê duyệt có thẩm quyền, test và hậu kiểm độc lập |
| **Emergency** | Khẩn cấp thật sự, không thể chờ luồng chuẩn | Break-glass có điều kiện, JIT, cảnh báo và post-review |

Bảng là **khung học tập**, không phải ngưỡng luật chung. Tổ chức phải định nghĩa trigger: bao nhiêu người, loại dữ liệu nào, hậu quả, bên nhận, khả năng đảo ngược và nghĩa vụ ngành.

### 25.1. Không chia nhỏ giao dịch để né tầng cao

Nếu một yêu cầu xuất 10.000 hồ sơ bị chia thành 100 yêu cầu mỗi lần 100 hồ sơ để tránh phê duyệt cấp cao, hệ thống cần phát hiện **chuỗi thao tác liên quan** theo mục đích và người đề nghị. Không nên chỉ phân tầng theo số bản ghi của mỗi request đơn lẻ.

## 26. SoD với job tự động và tài khoản dịch vụ

Không phải lúc nào executor là con người. Một cron job, data pipeline, operator bot hoặc CI/CD runner có thể xuất, xóa, sao chép và cấp quyền.

### 26.1. Quyền của service account

Tài khoản dịch vụ nên:

- Chỉ thực hiện **loại hành động** được thiết kế.
- Bị giới hạn dataset/tenant khi có thể.
- Không tự **phê duyệt policy**.
- Chỉ nhận thông số đã được xác minh/phê duyệt.
- Có secret/token được quản lý và xoay theo chính sách.
- Có log độc lập, owner và quy trình thu hồi.
- Không tự động có quyền xóa audit của chính mình.

### 26.2. Phê duyệt ở bước cấu hình chính sách

Một tác vụ purge chạy mỗi đêm có thể **không cần approver thức đêm** nếu policy, phạm vi, mã chương trình và thay đổi đều đã được duyệt phù hợp. SoD nằm ở **ai được sửa code, ai được sửa lịch retention, ai được duyệt release và ai xem kết quả**.

### 26.3. CI/CD thay người phê duyệt?

Một test pass hoặc rule engine có thể **thực thi tiêu chí phê duyệt đã được con người quy định** cho trường hợp rủi ro thấp/chuẩn. Nó không tự có thẩm quyền chấp nhận thay một hoạt động cần đánh giá pháp lý hoặc rủi ro mới.

### 26.4. Job retry và kết quả đến muộn

Job bất đồng bộ có thể hoàn thành sau khi approval hết hạn, subject/recipient thay đổi hoặc có một phiên bản mới. Cần cơ chế **idempotency, version binding, scope check trước thực thi** và không gửi kết quả cũ theo recipient đã bị thay.

## 27. Nhóm nhỏ: SoD thực tế với nguồn lực hạn chế

Một nhóm startup có thể chỉ có ba người, không đủ sáu người cho sáu vai trò. Giải pháp không phải **bỏ kiểm soát hoàn toàn**, mà thiết kế **dynamic SoD và kiểm soát bù trừ**.

### 27.1. Những phương án khả thi

- Người A đề nghị, B duyệt, job tự động thực thi trong scope cố định.
- Một người chuẩn bị thay đổi, người khác review code/payload và approve release.
- Dùng chính sách được phê duyệt cho tác vụ lặp, giám sát ngoại lệ thay vì duyệt từng bản ghi.
- Dùng quyền JIT thay quyền admin vĩnh viễn.
- Gửi audit tới hệ thống riêng, người thực thi không có quyền sửa.
- Kiểm tra định kỳ bởi người quản lý/cố vấn/chức năng độc lập phù hợp.
- Tăng ngưỡng review khi dữ liệu nhạy cảm, diện rộng hoặc khó đảo ngược.
- Có quy trình xử lý khi người duyệt vắng mặt mà không tự động cấp quyền cho requester tự phê duyệt.

### 27.2. Khi không thể tách hoàn toàn

Có thể phải chấp nhận một vai trò kiêm nhiệm vì đặc thù hoạt động. Khi đó phải **ghi rõ xung đột, lý do, giới hạn, điều kiện, audit và người xem xét sau**, không giả định mọi hình thức kiêm nhiệm đều được phép. Những trường hợp luật yêu cầu độc lập cụ thể không thể chỉ bù bằng logging.

### 27.3. Tránh tự phê duyệt trá hình

Một người ký bằng tài khoản “product_owner” rồi chạy bằng tài khoản “operator” không đáp ứng yêu cầu maker–checker giữa các cá nhân. Cần identity linkage giữa tài khoản và người thật, đồng thời giữ thông tin đó trong phạm vi cần thiết.

## 28. Quản lý xung đột lợi ích và quyền thay thế approver

Một approver có thể có động cơ thúc đẩy việc xử lý dữ liệu để đạt mục tiêu kinh doanh hoặc che một lỗi do chính mình gây ra.

### 28.1. Cần cơ chế phát hiện

- Người duyệt có phải requester không?
- Người duyệt có trực tiếp hưởng lợi từ kết quả không?
- Người duyệt có là chủ hệ thống bị kiểm tra không?
- Người duyệt có thể tự thay danh sách approver không?
- Người duyệt có thể xóa log hoặc thay bằng chứng sau khi duyệt không?
- Có người thay thế khi approver vắng mặt mà vẫn độc lập?
- Có thể escalte khi privacy/legal đưa ra phản đối chuyên môn?

### 28.2. Delegation phải có thời hạn và phạm vi

Khi người quản lý ủy quyền phê duyệt cho cấp dưới, cần xác định **loại quyết định, phạm vi dữ liệu, hạn hiệu lực và điều kiện xung đột**. Không dùng delegation vĩnh viễn “phê duyệt mọi request về privacy”.

### 28.3. Escalation không phải đường vòng

Nếu một request bị privacy reviewer trả lại vì thiếu điều kiện, chuyển sang người khác duyệt mà không cung cấp thông tin mới có thể là **approval shopping**. Hệ thống nên lưu lịch sử và lý do quyết định, không để xóa ý kiến cũ rồi bắt đầu ticket “sạch”.

## 29. Quy trình phê duyệt phải gắn với dữ liệu tối thiểu

SoD đôi khi tạo hậu quả ngoài ý muốn: ai cũng được cấp quyền xem toàn bộ hồ sơ vì họ phải duyệt. Điều này đi ngược **least privilege và minimization**.

### 29.1. Thiết kế “review bằng metadata”

Ví dụ phê duyệt xuất dữ liệu cho một yêu cầu truy cập:

~~~text
Reviewer thấy:
  request_id, loại quyền, subject_ref đã xác minh
  data categories, số bản ghi dự kiến, recipient channel
  nguồn/tenant, trạng thái redaction, mức rủi ro
  bằng chứng xác minh và ngoại lệ ở mức cần thiết

Không tự động thấy:
  toàn bộ hồ sơ y tế
  raw chat riêng tư
  mật khẩu, token hoặc secret
  thông tin người khác không cần cho review
~~~

Với trường hợp bắt buộc xem nội dung, cấp **quyền có mục đích, thời hạn và audit**, không mở rộng vô hạn cho mọi reviewer.

### 29.2. Người thực thi cũng không cần dữ liệu toàn bộ

Một script xóa có thể chạy với danh sách subject/dataset được duyệt mà operator không đọc nội dung dữ liệu. Một hệ thống export có thể tạo gói qua job và trình bày cho người được ủy quyền review thay vì lưu mọi tệp vào Downloads của nhân viên.

### 29.3. Không thu thêm định danh không cần chỉ để ký

Cơ chế xác nhận người phê duyệt cần đủ để giải trình nhưng không nên tự đòi bản sao hộ chiếu hoặc sinh trắc cho mọi quyết định nếu tài khoản doanh nghiệp, MFA và log phù hợp đã đáp ứng nhu cầu.

## 30. Phân quyền theo tenant và đối tượng trong nền tảng giáo dục

Một nền tảng có thể phục vụ nhiều trường học, doanh nghiệp hoặc nhóm người học. Vai trò “school_admin” chỉ có ý nghĩa khi **ràng buộc tenant và loại dữ liệu**.

### 30.1. Nguy cơ

- Admin trường A duyệt xuất dữ liệu trường B.
- Operator sửa tham số API để xóa người học ngoài tenant.
- Approver duyệt scope A nhưng job chạy scope “all”.
- Người quản lý lớp được phê duyệt truy cập dữ liệu sức khỏe không thuộc nhiệm vụ.
- Một service account dùng chung nhiều tenant làm lẫn kết quả và audit.

### 30.2. Bất biến cần kiểm tra

~~~text
approval.tenant == operation.tenant
approval.subject_scope == operation.subject_scope
approval.dataset_scope == operation.dataset_scope
actor.role_scope includes approval.tenant
approver.authority_scope includes approval.tenant
service_account.scope includes operation.tenant
actual_result.scope subset_of approval.scope
~~~

Không tin các tham số do frontend gửi nếu chúng không khớp với context xác thực và phê duyệt lưu tại backend. Đây là điểm kết nối SoD với phòng ngừa **IDOR/BOLA và cross-tenant data exposure**.

## 31. SoD trong quản trị chính sách và cấu hình hệ thống

Không chỉ giao dịch xuất/xóa dữ liệu mới cần kiểm soát. Ai được thay **chính sách** có thể nguy hiểm hơn người chạy một tác vụ.

### 31.1. Những thay đổi có tác động rộng

- Hạ mức xác minh DSAR.
- Cho phép một role tự phê duyệt.
- Mở quyền admin đọc mọi dataset.
- Tắt audit hoặc giảm retention log.
- Tắt tính năng phát hiện dữ liệu nhạy cảm.
- Tăng thời hạn retention cho mọi tài khoản.
- Bật SDK theo dõi ở trạng thái mặc định.
- Thêm một bên nhận không có review.
- Thay ngưỡng tự động ra quyết định bằng AI.
- Thay trạng thái consent/rút đồng ý mặc định.

### 31.2. Phân tách authority

Người thiết kế policy có thể tạo PR/proposal, người được phân quyền review và approve, CI thực thi phiên bản được ký/duyệt, còn audit theo dõi tác động. Không đặt tất cả **policy author, approver, deployment admin và audit administrator** vào một quyền vô hạn nếu có thể tránh.

### 31.3. Cấu hình cũng là code

Một thay đổi YAML/feature flag có thể mở luồng dữ liệu mới như thay code. Cần **version, reviewer, kiểm thử, rollback và trigger privacy review** cho cấu hình ảnh hưởng dữ liệu cá nhân.

## 32. Kiểm soát đối với processor và nhà cung cấp

Trong chuỗi xử lý, một processor có thể có nhân viên support, đội vận hành, hệ thống log và subprocessor riêng. Controller cần xem trách nhiệm và khả năng hỗ trợ quyền theo hợp đồng và luật áp dụng.

### 32.1. Không thể chuyển SoD sang vendor bằng một câu chung

Hợp đồng “vendor phải bảo mật dữ liệu” không cho biết:

- Ai ở vendor có quyền xuất dữ liệu?
- Có người độc lập duyệt request nhạy cảm không?
- Có JIT hoặc break-glass?
- Có thể đối chiếu tenant/subject và ngăn gửi nhầm?
- Ai có quyền sửa/xóa audit?
- Vendor có thể tự thêm subprocessor hoặc bên nhận theo quy trình nào?
- Ai báo cáo sự cố và hỗ trợ thu hồi?
- Controller nhận được bằng chứng kiểm chứng ở mức cần thiết không?

### 32.2. Luồng hỗ trợ DSAR

Controller gửi **subject reference tối thiểu** qua kênh đã được xác thực. Vendor xác nhận vai trò người gửi, truy xuất trong phạm vi hợp đồng, rà soát dữ liệu đúng subject/tenant, bàn giao qua kênh được phê duyệt. Controller tổng hợp/kiểm tra và phản hồi theo trách nhiệm thực tế.

Không để vendor tự gửi dữ liệu trực tiếp tới một địa chỉ mới do nhân viên hỗ trợ nhập mà **chưa có kiểm soát người nhận và thẩm quyền**.

### 32.3. Audit vendor phù hợp

Có thể dùng **bằng chứng quy trình, tài liệu kiểm soát, test kết nối, đánh giá hợp đồng và báo cáo độc lập** phù hợp. Không cần mặc định truy cập hồ sơ nhân viên vendor hoặc dữ liệu khách hàng khác để chứng minh SoD.

## 33. Thiết kế kiểm thử SoD

Một policy viết tốt cần test xem người dùng có thể vượt qua hay không.

### 33.1. Kiểm thử phân quyền và workflow

| Test case | Thử tình huống | Kết quả mong đợi |
| --- | --- | --- |
| Self-approval | Requester duyệt ticket của mình | Bị chặn nếu loại giao dịch yêu cầu độc lập |
| Two-account same person | Một cá nhân dùng account thứ hai để duyệt | Bị chặn khi policy yêu cầu hai cá nhân khác nhau |
| Role escalation | Operator tự cấp quyền approver | Bị từ chối hoặc đi qua quy trình riêng |
| Approval scope tampering | Đổi subject/tenant sau khi duyệt | Phê duyệt không còn hợp lệ; phải đánh giá lại |
| Expired approval | Chạy job sau hạn | Bị chặn hoặc có quy trình gia hạn |
| Cross-tenant | Chạy trên tenant không được duyệt | Bị chặn tại backend/adapter |
| Recipient change | Đổi email/đối tác sau approval | Phải kiểm tra/thẩm quyền lại theo rủi ro |
| Duplicate execution | Retry job export/delete | Không nhân đôi hành động không được phép |
| Replayed approval | Dùng approval cũ cho request mới | Bị từ chối |
| Reviewer bypass | Tạo gói và gửi thẳng không qua review bắt buộc | Không thể bàn giao |
| Audit tampering | Executor cố sửa/xóa log | Bị chặn hoặc phát hiện |
| Break-glass expiry | Quyền JIT quá hạn | Bị thu hồi |
| Break-glass no review | Case khẩn cấp không có hậu kiểm | Bị cảnh báo/escalate |
| Policy downgrade | Tự tắt cờ yêu cầu approver | Bị chặn hoặc có phê duyệt đặc biệt |
| Vendor wrong scope | Vendor gửi nhầm subject/tenant | Bị phát hiện và cách ly |
| High-risk release | SDK thêm field mới ngoài contract | CI/release gate chặn |
| Parallel state change | Scope thay đổi khi job chuẩn bị chạy | Check tại execute phát hiện phiên bản lệch |
| Small-team fallback | Approver chính vắng, requester cố chọn mình | Không vượt quy tắc, dùng người được ủy quyền hợp lệ |

### 33.2. Kiểm thử bằng dữ liệu giả lập

Tạo hai học viên trùng tên, hai tenant, case xuất dữ liệu và một bộ dữ liệu chứa dữ liệu bên thứ ba bằng **giá trị giả lập**. Không cần sao chép hồ sơ người học thật sang QA để kiểm tra SoD.

### 33.3. Đừng chỉ kiểm thử nút Approve

Người có thể gọi trực tiếp API, job queue hoặc storage URL. Tất cả **đường thực thi và download** cần kiểm tra quyền. Ẩn một nút trong UI không phải SoD.

## 34. Đo lường mức độ vận hành SoD

Chỉ số giúp phát hiện hệ thống phê duyệt quá lỏng, quá nặng hoặc trở thành hình thức.

| Chỉ số | Điều cần học | Cảnh báo |
| --- | --- | --- |
| Tỷ lệ yêu cầu cần approval nhưng thiếu approval | Lỗ hổng enforcement | Không chỉ đo ticket trên UI |
| Số lần self-approval bị chặn | Có thử bypass hoặc lỗi vai trò | Không tự coi mọi lần là gian lận |
| Tỷ lệ approval bị trả lại do thiếu phạm vi | Chất lượng đề nghị | Cần cải thiện mẫu và hướng dẫn |
| Thời gian xử lý theo tầng rủi ro | Có cản thực hiện quyền/giảm tốc hành động cần thiết? | Không tối ưu SLA bằng bỏ review |
| Tỷ lệ reviewer yêu cầu chỉnh | Review có chất lượng? | Ít chỉnh không tự chứng minh đúng |
| Số exception/break-glass | Có lạm dụng đường khẩn cấp? | Xem cả tính chính đáng |
| Tỷ lệ post-review hoàn thành | Quản trị ngoại lệ | Review muộn làm rủi ro tồn đọng |
| Số quyền JIT quá hạn chưa thu hồi | Đặc quyền tồn tại quá mức | Liên quan đến việc cấp quyền |
| Tỷ lệ job scope đúng approval | Kiểm tra enforcement | Cần so kết quả thực |
| Số sai lệch vendor/processor | Chất lượng phối hợp | Kiểm tra điều kiện hợp đồng |
| Tỷ lệ dữ liệu tạm hết hạn vẫn tồn tại | Rủi ro data sprawl | Kiểm tra queue/export/backup |
| Khiếu nại vì chậm/khó thực hiện quyền | Kiểm soát làm khó người hợp lệ? | Cân bằng an toàn với quyền |

**Không đo số lượng chữ ký như thước đo duy nhất.** Một quy trình có 10 người ký nhưng không ai kiểm tra scope hoặc bên nhận có thể kém hơn một rule engine tốt với review độc lập đúng điểm rủi ro.

## 35. Khi phát hiện vi phạm SoD: phản ứng và khắc phục

Một số dấu hiệu cần xử lý:

- Người đề nghị phê duyệt chính ticket của mình.
- Operator có quyền thay approver và audit.
- Job xuất nhiều dữ liệu hơn danh sách được duyệt.
- Người có quyền tạm vẫn truy cập được sau khi hết hạn.
- Link tải được cấp cho recipient không thuộc approval.
- Vendor chia sẻ dữ liệu theo yêu cầu từ email chưa xác minh.
- Thay đổi SDK hoặc retention được deploy không qua review.
- Phê duyệt có chữ ký nhưng không có bằng chứng xác minh hoặc phạm vi.

### 35.1. Các bước xử lý

1. **Ngăn tiếp tục:** dừng job/chia sẻ, thu hồi quyền/link khi phù hợp.
2. **Bảo vệ chứng cứ:** giữ metadata cần thiết, không tạo thêm bản sao nhạy cảm.
3. **Đánh giá dữ liệu:** subject, loại dữ liệu, phạm vi, bên nhận, thời điểm.
4. **Đánh giá tác động:** người bị ảnh hưởng, truy cập thực tế, rủi ro tới quyền.
5. **Xác định nghĩa vụ:** có vi phạm dữ liệu cá nhân hay nghĩa vụ thông báo theo luật/hợp đồng không?
6. **Khắc phục:** role, policy, token, workflow, data contract và bản sao.
7. **Review độc lập:** phân tích nguyên nhân gốc, không giao riêng người liên quan tự kết luận.
8. **Kiểm thử lại:** chứng minh đường bypass đã bị chặn.
9. **Cải tiến quyền:** giảm tác động chậm trễ lên người yêu cầu hợp lệ.

### 35.2. Không coi mọi vi phạm SoD là sự cố tiết lộ dữ liệu

Một lần self-approval bị hệ thống chặn có thể là **sự kiện kiểm soát**, chưa chắc dữ liệu đã bị lộ. Ngược lại, một giao dịch có hai chữ ký nhưng gói đã gửi nhầm vẫn có thể là sự cố dữ liệu cá nhân. Phải phân biệt **bypass control** với **hành vi xử lý và hậu quả thực tế**.

## 36. Tình huống xuyên suốt: xuất dữ liệu học viên cho đối tác

### 36.1. Bối cảnh

Nền tảng giả định **LearnSphere** phục vụ nhiều trường và doanh nghiệp. Nhóm partnerships muốn gửi một tập dữ liệu để đối tác đề xuất chương trình học thực hành.

Yêu cầu ban đầu:

- Xuất tên, email, trường, điểm, lịch học và mã ngành.
- Có thể bổ sung dữ liệu hỗ trợ tiếp cận hoặc nhận xét giảng viên “để hiểu người học hơn”.
- Gửi file qua email tới một contact phía đối tác.
- Phê duyệt do chính người quản lý partnerships ký.
- Script export do nhân viên partnerships có quyền truy cập warehouse chạy.
- Người đó tự xóa log/tệp tạm sau khi gửi.

### 36.2. Phân tích lỗ hổng SoD

| Điểm | Lỗ hổng | Tác động |
| --- | --- | --- |
| Mục đích | “Đề xuất chương trình” quá rộng | Không chứng minh được từng trường cần |
| Data fields | Có điểm, nhận xét, dữ liệu hỗ trợ | Nguy cơ chia sẻ quá mức/nhạy cảm |
| Approval | Requester hoặc cùng đầu mối tự phê duyệt | Thiếu kiểm tra độc lập |
| Execution | Business user tự chạy truy vấn warehouse | Quyền đọc dữ liệu rộng, dễ xuất ngoài scope |
| Recipient | Email chưa có kiểm chứng điểm nhận | Gửi sai người hoặc bên độc lập không rõ vai trò |
| Transfer/vendor | Chưa đánh giá hợp đồng và nơi xử lý | Nghĩa vụ chia sẻ/chuyển dữ liệu chưa rõ |
| Logging | Executor có thể xóa dấu vết | Khó giải trình |
| Retention | Không có hạn tại bên nhận | Dữ liệu có thể tồn tại/được dùng ngoài mục đích |
| Rights | Không biết cách xử lý yêu cầu xóa/truy cập | Quyền của cá nhân khó thực hiện |
| Data minimization | Chưa xem phương án dữ liệu tổng hợp | Thu/tiết lộ nhiều hơn cần |

### 36.3. Thiết kế lại theo SoD

**Bước 1 – Product/partnerships đề xuất:** Viết mục đích đủ cụ thể; thử phương án **số liệu tổng hợp theo ngành và nhu cầu** thay chia sẻ hồ sơ từng cá nhân.

**Bước 2 – Data owner đánh giá:** Xác định trường nào thật sự cần và có thể cung cấp, những dữ liệu nhạy cảm/nhận xét phải loại nếu thiếu căn cứ hoặc nhu cầu.

**Bước 3 – Privacy/legal đánh giá:** Xem căn cứ, nghĩa vụ minh bạch, vai trò bên nhận, điều kiện chuyển dữ liệu, hợp đồng, retention và quyền.

**Bước 4 – Người có thẩm quyền quyết định:** Phê duyệt **phạm vi cụ thể, phiên bản và người nhận đã xác minh**. Không dùng phê duyệt chung cho mọi dữ liệu tương lai.

**Bước 5 – Engineering thực thi:** Job được giới hạn chỉ đọc dataset/field đã duyệt, với tham số không thể tùy mở rộng.

**Bước 6 – Review trước giao:** Xác minh manifest, trường, số record, tenant, dữ liệu người khác, recipient và kênh.

**Bước 7 – Bàn giao an toàn:** Qua phương thức đã được đánh giá, có quyền/hạn và bằng chứng phù hợp.

**Bước 8 – Hậu kiểm:** Audit độc lập, xử lý tệp tạm, xác nhận bên nhận và lịch retention/hỗ trợ quyền.

### 36.4. Kết quả mong đợi

Nếu mục đích có thể đạt bằng thống kê tổng hợp, **không cần phát sinh giao dịch xuất dữ liệu cá nhân**. Đây là kết quả Privacy by Design tốt hơn một workflow nhiều chữ ký cho một việc chia sẻ không cần thiết.

Nếu chia sẻ cá nhân thật sự cần và hợp pháp, hệ thống phải chứng minh **phân vai, scope, điều kiện, kênh và thời hạn** được thực thi đúng.

## 37. Tình huống phụ: yêu cầu xóa hàng loạt do lỗi triển khai

Một kỹ sư phát hiện dữ liệu tiến độ bị sao chép nhầm vào bảng analytics. Họ muốn chạy script xóa các bản ghi bị ảnh hưởng. Việc xóa có thể giúp giảm rủi ro quyền riêng tư, nhưng script dự kiến xóa toàn bộ bảng chứ không chỉ trường đã copy nhầm.

### 37.1. Câu hỏi cần trả lời

- Có thể chặn **tiếp tục tạo bản sao** ngay không?
- Dữ liệu trong bảng có phần nào cần giữ theo mục đích/căn cứ riêng?
- Phạm vi chính xác của các bản ghi bị sao chép là gì?
- Ai có thẩm quyền phê duyệt xóa theo chính sách?
- Có thể tạo dry-run manifest và kiểm tra số record không?
- Cần phối hợp vendor, cache, backup hoặc pipeline nào?
- Ai xác nhận sau chạy mà không cùng operator tự báo “đã xong”?
- Có cần đánh giá sự cố dữ liệu hoặc thông báo theo luật?

### 37.2. Phương án cân bằng

Một operator có thể **dừng pipeline rò rỉ ngay** theo quyền ứng phó được định nghĩa, nhưng việc xóa diện rộng cần **đánh giá và phê duyệt phạm vi** phù hợp. Script nên chạy dưới role giới hạn, ghi số bản ghi/đích xử lý, kiểm chứng độc lập và có phương án khắc phục an toàn nếu sai.

### 37.3. Không chờ approval để tiếp tục rò rỉ

Khi có hành động containment rủi ro thấp, dễ đảo ngược và được định nghĩa sẵn, quy trình có thể cho phép thực hiện ngay rồi review. Không để SoD máy móc trở thành lý do một luồng xử lý không được phép tiếp tục chạy.

## 38. Tình huống phụ: hệ thống AI xin quyền dùng dữ liệu mới

Đội AI đang dùng tiến độ học để gợi ý bài, muốn bổ sung **nội dung chat hỗ trợ** vào feature store và dùng điểm dự báo cho cả xét ưu tiên học bổng.

### 38.1. Các quyết định không được gộp

- Dùng nội dung chat làm dữ liệu huấn luyện/inference có cần thiết và hợp pháp không?
- Từ hỗ trợ học tập sang xét học bổng có phải **mục đích mới với tác động cao hơn** không?
- Chat có dữ liệu người thứ ba/nhạy cảm không?
- AI vendor có mục đích riêng không?
- Model có rủi ro suy diễn, sai lệch hoặc phân biệt đối xử không?
- Có cần đánh giá về quyết định tự động và PIA/DPIA không?
- Ai được phê duyệt từng hoạt động? Ai deploy feature/model?
- Có cách dùng ít dữ liệu hơn hoặc không sử dụng AI cho quyết định này không?

### 38.2. Một phê duyệt không che cả hai thay đổi

Việc dữ liệu đã được chấp nhận cho **gợi ý bài học** không tự cho phép dùng trong **xét học bổng**. Cần tách đánh giá **mục đích mới** và **dataset mới**, tránh một “AI approved” flag bao phủ toàn bộ.

### 38.3. Enforcement

Feature store, API, model serving và hệ thống học bổng cần **purpose gate**: job chỉ được lấy feature theo contract và người nhận đã duyệt. Có log thay đổi model version và trigger review khi danh sách field hoặc hành động downstream khác phê duyệt.

## 39. Checklist vận hành SoD theo vòng đời dữ liệu

### A. Cơ sở quản trị

- [ ] Mỗi hoạt động xử lý có mục đích, owner và căn cứ/điều kiện được đánh giá.
- [ ] Đã nhận diện những giao dịch rủi ro cần tách vai.
- [ ] Có SoD conflict matrix và thẩm quyền phê duyệt cụ thể.
- [ ] RACI phản ánh thực tế, không chỉ tổ chức trên giấy.
- [ ] Vai trò DPO/privacy/legal được phân định đúng, tránh xung đột.
- [ ] Có chính sách delegation, người thay thế và escalation.
- [ ] Có ngưỡng rủi ro và trường hợp được tự động hóa theo policy.
- [ ] Người trong nhiều role không thể tự phê duyệt giao dịch bị cấm.

### B. Quyền và phê duyệt

- [ ] Người đề nghị và người duyệt được xác thực và xác định đúng cá nhân.
- [ ] Approver có đúng thẩm quyền với dataset/tenant/action.
- [ ] Phê duyệt ghi phạm vi, phiên bản, bên nhận và thời hạn.
- [ ] Mọi thay đổi trọng yếu sau duyệt phải đánh giá lại.
- [ ] IAM/JIT giới hạn quyền thực thi và tự thu hồi khi hết hạn.
- [ ] Không để operator tự sửa policy hoặc log kiểm chứng.
- [ ] Việc cấp quyền admin có review và audit độc lập.

### C. Dữ liệu và thực thi

- [ ] Job/API chỉ xử lý trường và chủ thể trong scope được duyệt.
- [ ] Có ràng buộc subject/tenant để chống gửi nhầm dữ liệu.
- [ ] Đã kiểm tra dữ liệu người khác và ngoại lệ hợp lệ.
- [ ] Có cơ chế redaction/kiểm tra file xuất ở mức cần thiết.
- [ ] Bên nhận/kênh giao được xác minh và kiểm tra lại khi download.
- [ ] Tệp staging, link, queue và bản sao có hạn xử lý.
- [ ] Xóa dữ liệu và retention có kiểm chứng sau chạy.
- [ ] Nhà cung cấp được kiểm soát vai trò và khả năng hỗ trợ quyền.

### D. Vận hành và cải tiến

- [ ] Break-glass có điều kiện, JIT, log và post-review.
- [ ] Audit độc lập, đủ để giải trình nhưng không giữ raw data quá mức.
- [ ] Có kiểm thử self-approval, two-account, role escalation, cross-tenant, replay và job retry.
- [ ] Có theo dõi SLA để không cản người dùng thực hiện quyền.
- [ ] Có số đo bypass, exception, approval quality và hậu quả thực tế.
- [ ] Có quy trình ứng phó khi job/phê duyệt bị vượt phạm vi.
- [ ] Đã sàng lọc PIA/DPIA với hoạt động có rủi ro cao.
- [ ] Trigger review hoạt động khi thêm SDK, vendor, dataset, AI hoặc đổi retention.

## 40. Các hiểu lầm phổ biến

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “SoD nghĩa là mọi thao tác phải có hai chữ ký.” | Mức kiểm soát theo rủi ro, có self-service và policy-based automation phù hợp. |
| “Hai tài khoản của cùng người là hai approver độc lập.” | Phải nhận diện cùng cá nhân và xung đột theo giao dịch. |
| “Có approval trong ticket là đủ.” | Backend/job/storage phải thực thi phạm vi và quyền. |
| “DPO luôn là người có quyền duyệt cuối mọi xử lý.” | DPO có vai trò pháp lý/độc lập cần xác định đúng; không tự gán trách nhiệm quyết định. |
| “Người ký có trách nhiệm pháp lý thay controller.” | Role nội bộ không thay vai trò/trách nhiệm theo luật áp dụng. |
| “Approver phải xem toàn bộ dữ liệu thô.” | Cần thông tin đủ đánh giá, tránh mở rộng truy cập không cần thiết. |
| “Operator có quyền chạy là có quyền quyết định mục đích.” | Quyền thực thi phải tách khỏi quyền xác định/phê duyệt mục đích. |
| “Một lần duyệt cho phép dùng dữ liệu cho mọi mục đích sau.” | Phải kiểm tra phạm vi, phiên bản, điều kiện và thay đổi. |
| “Không có đủ người thì không thể áp dụng SoD.” | Dynamic SoD, kiểm soát bù trừ và tự động hóa có thể giúp. |
| “Break-glass là mật khẩu admin vĩnh viễn.” | Khẩn cấp phải có phạm vi, thời hạn, audit và hậu kiểm. |
| “Hai người cùng nhóm ký là luôn độc lập.” | Xem xung đột lợi ích, quyền quyết định và kiểm tra thực chất. |
| “Review không cần đọc, chỉ cần nhấn Approve.” | Phải có tiêu chí/bằng chứng và quyền yêu cầu sửa hoặc từ chối. |
| “DPA đã ký thì vendor tự chịu mọi trách nhiệm.” | Cần vai trò thực tế, kỹ thuật, hợp đồng và phối hợp quyền. |
| “Xóa theo retention cần người ký từng dòng.” | Policy có thể được phê duyệt rồi tự động thực thi và giám sát ngoại lệ. |
| “Người dùng tự tải dữ liệu của mình luôn cần phê duyệt thủ công.” | Self-service giới hạn với xác thực và phân quyền đúng có thể phù hợp. |
| “Có hai chữ ký thì không thể gửi nhầm người.” | Cần subject/recipient binding, kiểm soát download và kiểm thử. |
| “Dữ liệu càng nhiều người review càng an toàn.” | Mở rộng người xem có thể tăng rủi ro; reviewer cần least privilege. |
| “Audit càng chứa nhiều dữ liệu cá nhân càng tốt.” | Audit nên đủ bằng chứng nhưng giảm nội dung nhạy cảm và có retention. |
| “Chỉ cần phân quyền trên frontend.” | Backend, adapter, queue, storage và service account phải kiểm tra. |
| “Phê duyệt có thể biến hoạt động trái luật thành hợp lệ.” | Không. Luật và điều kiện xử lý không thể được bỏ qua bằng quy trình nội bộ. |

## 41. Câu hỏi tự kiểm tra

**Câu 1.** Một kỹ sư vừa đề nghị xóa dữ liệu vừa tự approve và tự chạy script. Thiếu kiểm soát nào?

**Gợi ý:** Phải đánh giá xung đột SoD giữa đề nghị, phê duyệt và thực thi theo mức rủi ro; cần scope, approver độc lập và kiểm chứng.

**Câu 2.** Vì sao hai tài khoản của cùng một nhân viên không đủ làm maker–checker?

**Gợi ý:** Không có hai cá nhân độc lập; một người vẫn có thể tự hợp thức hóa quyết định.

**Câu 3.** Một người dùng tự tải dữ liệu hồ sơ của chính mình. Có luôn cần nhân viên phê duyệt không?

**Gợi ý:** Không. Self-service đúng xác thực/authorization và phạm vi có thể đáp ứng rủi ro mà không tạo rào cản quyền.

**Câu 4.** Một DPO được gán quyền quyết định mục đích cho toàn bộ hệ thống rồi giám sát chính quyết định đó. Vấn đề gì?

**Gợi ý:** Cần xem vai trò pháp lý, tính độc lập và xung đột lợi ích; DPO không mặc định là người quyết định mọi mục đích.

**Câu 5.** Approved ticket ghi subject A, nhưng job chạy với subject B do tham số API bị đổi. Có đủ SoD không?

**Gợi ý:** Không. Thiếu ràng buộc backend giữa case/version/subject/scope và việc thực thi thực tế.

**Câu 6.** Một nhà cung cấp được ký DPA nhưng nhân viên hỗ trợ của họ có thể tự export mọi hồ sơ. Cần làm gì?

**Gợi ý:** Kiểm tra quyền, workflow, recipient, audit và điều khoản hỗ trợ quyền; DPA không thay kiểm soát thực tế.

**Câu 7.** Tại sao duyệt một chính sách retention rồi cho job tự xóa theo lịch có thể hợp lý hơn duyệt từng bản ghi?

**Gợi ý:** Tách việc quyết định policy và thực thi, cùng giám sát kết quả; giảm thủ tục không có giá trị.

**Câu 8.** Người vận hành phải khóa link công khai ngay khi thấy rò rỉ. Có phải chờ đủ hai approver không?

**Gợi ý:** Không nhất thiết. Containment theo quy trình khẩn cấp có thể thực hiện ngay, audit và hậu kiểm; đừng trì hoãn giảm tổn hại.

**Câu 9.** Nếu người phê duyệt có quyền sửa/xóa log của hoạt động mình duyệt, rủi ro nào còn?

**Gợi ý:** Dấu vết có thể bị che giấu; cần phân quyền và cơ chế audit độc lập.

**Câu 10.** Người đề nghị chia sẻ dữ liệu đổi bên nhận sau khi được duyệt. Phải xử lý thế nào?

**Gợi ý:** Đây là thay đổi trọng yếu; cần xác minh lại người nhận và phê duyệt/đánh giá lại theo rủi ro.

**Câu 11.** Một nhóm có hai người, cả hai đều phụ trách product và engineering. Có thể thiết kế SoD ra sao?

**Gợi ý:** Dynamic SoD theo transaction, automated gates, JIT, audit độc lập và review bù trừ; không cho self-approval khi bị cấm.

**Câu 12.** Vì sao một reviewer không cần toàn bộ nội dung bệnh án để duyệt phạm vi export trong nhiều trường hợp?

**Gợi ý:** Có thể kiểm tra metadata, subject, mục đích, nhóm dữ liệu, quyền và manifest; hạn chế dữ liệu gốc theo need to know.

**Câu 13.** Phê duyệt schema event v3 có áp dụng tự động cho event v4 thêm số điện thoại không?

**Gợi ý:** Không. Phê duyệt gắn với phạm vi/phiên bản; thêm field phải qua đánh giá thay đổi phù hợp.

**Câu 14.** Một AI assistant được phép gợi ý bài nay được dùng để loại học bổng. Phải xem gì?

**Gợi ý:** Mục đích mới, tác động cao, căn cứ/điều kiện, fairness, quyền, bên nhận, đánh giá rủi ro và thẩm quyền phê duyệt.

## 42. Bài tập tình huống: thiết kế SoD cho nền tảng học tập đa tổ chức

**Bối cảnh:** Nền tảng giả định **EduControl** phục vụ nhiều trường học và doanh nghiệp, có tài khoản, tiến độ, lịch sử hỗ trợ, dữ liệu nhạy cảm phục vụ khả năng tiếp cận, analytics, nhà cung cấp email, AI gợi ý và kho backup. Hiện tại:

- Product manager có thể tự duyệt mục đích mới và yêu cầu kỹ sư bật SDK.
- Một kỹ sư có quyền đọc database, xuất dữ liệu, cấp IAM role và xóa audit.
- Support có thể sửa recipient email sau khi privacy team đã approve DSAR.
- Tác vụ xóa theo retention không có chủ sở hữu policy hoặc log kết quả.
- Quyền break-glass của operator không hết hạn.
- Vendor trả file theo email người yêu cầu mà không xác minh tenant.
- DPO được yêu cầu ký mọi release và chịu mọi trách nhiệm nếu phát sinh sự cố.
- Hệ thống xét học bổng muốn dùng nhãn AI vốn tạo cho mục đích hỗ trợ học tập.
- Người học yêu cầu truy cập dữ liệu của mình thường phải đợi ba cấp duyệt thủ công ngay cả với trường thông thường.

### Yêu cầu bài làm

1. **Liệt kê xung đột SoD** trong các vai trò hiện tại, phân biệt static và dynamic.
2. **Xác định hậu quả đối với cá nhân** của mỗi lỗ hổng, không chỉ gọi là “thiếu kiểm soát”.
3. **Viết RACI** cho ít nhất sáu luồng: SDK, export DSAR, xóa, cấp quyền, vendor sharing và AI.
4. **Xây ma trận xung đột** đề nghị–duyệt, duyệt–thực thi, thực thi–audit và thay chính sách–kiểm tra.
5. **Thiết kế approval tiers** theo tác động, dữ liệu nhạy cảm, quy mô, bên nhận và khả năng đảo ngược.
6. **Phân vai DPO/privacy/legal** đúng chức năng tư vấn/giám sát và thẩm quyền người quyết định theo luật áp dụng.
7. **Thiết kế workflow DSAR** bảo vệ subject, tenant, redaction, recipient và kênh nhận, giữ self-service cho việc ít rủi ro.
8. **Thiết kế workflow xóa** kết hợp policy retention đã duyệt, quyền chạy giới hạn, legal hold và xác minh sau chạy.
9. **Thiết kế break-glass** với điều kiện, JIT, audit độc lập, hậu kiểm và chống lạm dụng.
10. **Thiết kế job/CI gates** không cho operator sửa scope, tắt audit hoặc đưa SDK field mới ngoài contract.
11. **Quản lý vendor**: xác thực người yêu cầu từ controller, đối chiếu tenant, kênh giao và bằng chứng hỗ trợ.
12. **Thiết kế kiểm tra fairness/PIA** cho việc dùng AI từ hỗ trợ sang học bổng và xác định ai phê duyệt quyết định.
13. **Đặt quyền và retention** cho audit, ticket, export tạm, link, token và backup.
14. **Viết ít nhất mười lăm test cases** bao gồm self-approval, cùng người hai account, replay approval, cross-tenant, recipient tampering, job retry và break-glass expiry.
15. **Đề xuất KPI** đo cả bảo mật/kiểm soát lẫn khả năng người học thực hiện quyền kịp thời.
16. **Lập kế hoạch ứng phó** khi phát hiện một gói export đã gửi sai và chính executor có quyền xóa log.

### Tiêu chí đạt

Bản thiết kế phải chứng minh **người đề nghị không thể tự hợp thức hóa giao dịch bị cấm, approver có đúng thẩm quyền, executor chỉ xử lý scope đã duyệt, người nhận được kiểm soát và bằng chứng không bị người thực thi tự xóa**. Đồng thời người dùng vẫn thực hiện được quyền thông thường mà không bị thủ tục không cần thiết cản trở. Bài làm tốt sẽ chọn **không chia sẻ dữ liệu cá nhân** khi mục đích có thể đạt bằng dữ liệu tổng hợp, thay vì chỉ tăng số chữ ký.

## 43. Ghi nhớ

**Tách nhiệm vụ khi phê duyệt và thực thi** là cách phân phối quyền quyết định, quyền hành động và trách nhiệm kiểm chứng sao cho một cá nhân hoặc một tài khoản không thể tự ý kiểm soát toàn bộ một thao tác dữ liệu nhạy cảm mà không có cơ chế bảo vệ phù hợp. Nó không có nghĩa mọi lần xử lý dữ liệu đều phải chờ hai chữ ký. **SoD tốt là kiểm soát đúng mối xung đột, đúng rủi ro và đúng điểm kỹ thuật thực thi**.

Trong Privacy by Design, cần kết hợp **ma trận xung đột, RACI, maker–checker, least privilege, JIT, phê duyệt gắn với phạm vi và phiên bản, backend authorization, kiểm tra độc lập, audit chống chỉnh sửa, retention và quy trình khẩn cấp có giám sát**. Mỗi bước phải bảo đảm các mục tiêu của quyền riêng tư: **dữ liệu tối thiểu, đúng mục đích, đúng bên nhận, đúng thời hạn, quyền của cá nhân được thực hiện và rủi ro được đánh giá**. Một hệ thống có thể giải trình không chỉ chứng minh “ai đã ký”, mà còn chứng minh **đã phê duyệt điều gì, ai thực thi, thực thi chính xác điều gì và ai độc lập kiểm tra kết quả**.
