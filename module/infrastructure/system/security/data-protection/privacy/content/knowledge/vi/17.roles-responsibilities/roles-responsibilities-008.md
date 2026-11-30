# RACI cho hoạt động xử lý dữ liệu

> **Chương:** Vai trò và trách nhiệm  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: mục đích, tối thiểu hóa, minh bạch, quyền của chủ thể dữ liệu, Privacy by Design, chia sẻ, lưu giữ, xóa và đánh giá tác động.  
> **Phạm vi bài học:** Dùng ma trận **RACI (Responsible, Accountable, Consulted, Informed)** để phân công trách nhiệm cho từng **hoạt động xử lý dữ liệu**, từ quyết định mục đích tới triển khai kỹ thuật, vận hành, xử lý yêu cầu quyền, sự cố và xóa dữ liệu. Phân biệt **trách nhiệm quản trị nội bộ theo RACI** với **vai trò pháp lý của bên quyết định xử lý/bên xử lý thay mặt**.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Diễn giải đúng bốn ký hiệu **R, A, C, I**, nêu vì sao một hàng công việc thường cần **một A rõ ràng** và người thực hiện R đủ năng lực.
2. Phân biệt **data controller/processor, các trường hợp đồng kiểm soát, DPO và chủ sở hữu công việc nội bộ**, không nhầm ký hiệu `A` với trách nhiệm pháp lý được luật định.
3. Xây dựng RACI theo **mục đích, hoạt động và luồng dữ liệu thực tế**, không chỉ theo sơ đồ phòng ban.
4. Gán nhiệm vụ ở các giai đoạn: xác định mục đích/căn cứ, thu thập, thông báo, consent, data map, bảo mật, chia sẻ, dữ liệu dẫn xuất, retention, yêu cầu quyền, DPIA và sự cố.
5. Thiết kế giao diện trách nhiệm giữa **Product, Privacy/Legal, Engineering, Security, Operations, chủ hoạt động xử lý và nhà cung cấp**.
6. Nhận diện lỗi quản trị: **không có A, nhiều A không phân định phạm vi, người chỉ được thông báo bị giao quyền phê duyệt, DPO phải tự phê duyệt việc mình giám sát** hoặc “mọi người đều chịu trách nhiệm” nhưng không ai thực hiện.
7. Liên kết RACI với **ticket, data contract, release gate, evidence, SLA, escalation và quy trình thay đổi**, để trách nhiệm tồn tại trong vận hành thật.
8. Thực hành điều chỉnh ma trận cho một nền tảng học trực tuyến và kiểm chứng bằng tình huống liên quan đến nhà xử lý, yêu cầu xóa và đánh giá tác động.

## 1. Tình huống mở đầu: Ai chịu trách nhiệm khi dữ liệu vẫn được gửi?

Một nền tảng học trực tuyến ra mắt tính năng “Gợi ý khóa học từ tiến độ học”. Người học có thể tắt tính năng này tại mục Quyền riêng tư. Product thiết kế công tắc; Backend lưu trạng thái; Analytics vẫn phát sự kiện tới một vendor; Customer Support nhận khiếu nại; Security phát hiện dữ liệu vẫn đi ra ngoài.

Trong cuộc họp:

- Product nói: “Tôi chỉ chịu trách nhiệm giao diện”.
- Backend nói: “API lưu lựa chọn đã thành công”.
- Data Engineering nói: “Topic này thuộc Platform, tôi chỉ consume”.
- Platform nói: “Chúng tôi vận hành broker, không quyết định dữ liệu”.
- Privacy nói: “Chúng tôi đã tư vấn mục đích”.
- Vendor nói: “Chúng tôi nhận dữ liệu đúng cấu hình tích hợp”.
- Support nói: “Chúng tôi đã chuyển ticket, chưa có người trả lời”.

Tất cả đều có thể đã làm **một phần công việc**, nhưng chưa ai nhận trách nhiệm **đảm bảo lựa chọn được thực thi xuyên toàn bộ luồng**.

> **Câu hỏi RACI cần trả lời:** Ai *thực hiện* việc chặn event? Ai *chịu trách nhiệm cuối cùng cho kết quả*? Ai phải được *tham vấn trước khi ra quyết định*? Ai cần *được thông báo kết quả*? Và ở ranh giới vendor, **bên nào có nghĩa vụ theo luật/hợp đồng**, ngoài ma trận nội bộ?

Một bảng RACI tốt sẽ không tự sửa được lỗi phần mềm. Nó tạo **cơ chế phân công, phối hợp và chứng minh trách nhiệm** để lỗi không bị bỏ qua giữa các nhóm.

## 2. RACI là gì và không phải là gì?

| Ký hiệu | Tên | Câu hỏi kiểm tra | Hành vi mong đợi |
| --- | --- | --- | --- |
| **R — Responsible** | Người/nhóm thực hiện | Ai trực tiếp làm để hoàn thành tác vụ? | Thiết kế, cấu hình, lập trình, chạy job, kiểm thử hoặc phản hồi theo quy trình. |
| **A — Accountable** | Người/nhóm chịu trách nhiệm cuối cùng **cho tác vụ trong ma trận** | Ai phải bảo đảm việc đó hoàn tất đúng tiêu chí và có quyền ra quyết định trong phạm vi? | Chốt phạm vi, ưu tiên, xác nhận đầu ra và xử lý khi công việc thất bại. |
| **C — Consulted** | Người cần được tham vấn | Ai phải đưa ý kiến chuyên môn **trước** quyết định/thao tác? | Cung cấp đánh giá privacy, pháp lý, bảo mật, kiến trúc, dữ liệu hoặc nhu cầu người dùng. |
| **I — Informed** | Người cần được thông báo | Ai phải biết kết quả hoặc thay đổi để tiếp tục công việc? | Nhận cập nhật phù hợp, không phải người phê duyệt ngầm định. |

### 2.1. Hai khác biệt quan trọng

**R khác A.** Một kỹ sư có thể trực tiếp sửa cách xử lý consent (`R`), còn Engineering Lead là người phải xác nhận việc thay đổi đã hoạt động trên toàn bộ luồng được giao (`A`). Với công việc nhỏ, một vai trò có thể là `A/R` nếu có đủ thẩm quyền và năng lực.

**C khác I.** Privacy được ghi `C` trong quyết định thêm vendor nghĩa là phải được **tham vấn trước khi ký/phát hành**. Gửi một email cho Privacy sau khi dữ liệu đã truyền đi chỉ đạt nghĩa “được thông báo” (`I`), không phải tham vấn.

### 2.2. Những điều RACI không tự giải quyết

RACI **không phải**:

- Bản xác định căn cứ pháp lý cho xử lý dữ liệu.
- Bằng chứng rằng một sự đồng ý đã hợp lệ.
- Hợp đồng với nhà xử lý hoặc thỏa thuận đồng kiểm soát.
- Ma trận quyền truy cập hệ thống; `R` không tự cấp quyền đọc mọi dữ liệu.
- Chứng nhận rằng các công việc đã hoàn tất; vẫn cần test và evidence.
- Cách chuyển trách nhiệm pháp lý sang người được gán chữ `A`.
- Lý do bỏ qua nghĩa vụ đối với chủ thể dữ liệu khi tổ chức có sơ đồ phòng ban phức tạp.

**RACI trả lời “ai làm và ai quản trị việc làm”, còn hồ sơ xử lý và pháp luật trả lời “điều gì được phép, nghĩa vụ thuộc về chủ thể pháp lý nào”.** Hai lớp phải được nối với nhau.

## 3. Đừng nhầm “Accountable” của RACI với “controller” theo pháp luật

Trong khuôn khổ **GDPR**, *controller* được xác định theo vai trò quyết định **mục đích và phương tiện xử lý**; *processor* xử lý dữ liệu **thay mặt controller** trong phạm vi và điều kiện phù hợp. Có những tình huống các bên **đồng quyết định** và cần xem cơ chế *joint controllers*. Các thuật ngữ, định nghĩa và nghĩa vụ ở Việt Nam hoặc khu vực khác có thể khác nhau; phải đối chiếu luật áp dụng.

| Lớp trách nhiệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Vai trò pháp lý của tổ chức** | Pháp nhân nào quyết định mục đích, pháp nhân nào xử lý thay mặt? | Công ty vận hành dịch vụ tự quyết định mục đích sử dụng dữ liệu tài khoản; hoặc xử lý dữ liệu khóa học theo chỉ dẫn của khách hàng tổ chức. |
| **RACI trong tổ chức** | Đội nào chịu trách nhiệm cho từng công việc đã phân? | Product Owner là A cho yêu cầu UX; Engineering Lead là A cho enforcement backend; Privacy là R/C cho đánh giá. |
| **Hợp đồng giữa tổ chức** | Các bên có nghĩa vụ phối hợp, báo cáo, bảo vệ, xử lý quyền và kiểm toán như thế nào? | Hợp đồng dịch vụ, điều khoản xử lý dữ liệu, giao thức hỗ trợ yêu cầu quyền. |
| **Phân quyền kỹ thuật** | Service/user nào được phép đọc, chuyển hoặc xóa bản ghi? | RBAC/ABAC, service identity, quyền theo mục đích. |

**Một người A nội bộ không thay thế nghĩa vụ của pháp nhân theo luật.** Ví dụ, dù Engineering Lead được gán A cho API xóa, trách nhiệm pháp lý của tổ chức đối với quyền xóa không tự chuyển thành trách nhiệm riêng của kỹ sư đó.

### 3.1. DPO không nên trở thành người phê duyệt mọi hoạt động xử lý

Trong phạm vi GDPR, DPO được giao các nhiệm vụ như tư vấn, theo dõi tuân thủ, tư vấn về DPIA và phối hợp với cơ quan giám sát theo Điều 38–39; vai trò DPO có yêu cầu về độc lập và tránh xung đột lợi ích. Không biến DPO thành **A cho việc tổ chức quyết định mục đích hoặc chấp nhận mọi rủi ro** chỉ vì họ có chuyên môn privacy.

DPO (nếu tổ chức có chỉ định và luật áp dụng yêu cầu hoặc cho phép) thường cần được **tham vấn đúng lúc** và có điều kiện thực hiện nhiệm vụ. Một **Privacy Operations Lead** có thể là A cho chất lượng quy trình tiếp nhận yêu cầu nội bộ mà không đồng nghĩa với trách nhiệm pháp lý của DPO.

### 3.2. Vendor được ghi R trong nội bộ có đủ không?

Không. Một vendor có thể nhận **nghĩa vụ thực thi theo hợp đồng**. Nhưng ma trận nội bộ phải nêu ai ở tổ chức là **A đối với việc điều phối và xác nhận công việc của vendor**. Không giao toàn bộ trách nhiệm cho cột “Vendor” rồi xóa vai trò của chính tổ chức.

## 4. Đơn vị phân công đúng là hoạt động xử lý, không phải tên phòng ban

Không nên lập RACI chỉ có những dòng chung chung như “Security”, “Legal”, “Privacy”. Một hoạt động xử lý cần được phân rã đủ để người có thể xác nhận đầu ra.

### 4.1. Dùng inventory hoạt động xử lý

Với nền tảng học, có thể xác định:

| `processing_activity_id` | Mục đích | Dữ liệu | Các điểm xử lý chính |
| --- | --- | --- | --- |
| `course_progress` | Lưu tiến độ để học tiếp | Bài học, thời điểm hoàn thành, mã tài khoản | App → Learning API → DB → backup |
| `optional_recommendations` | Gợi ý bài học tùy chọn | Chủ đề đã học, sở thích, output gợi ý | Learning event → Recommendation → cache |
| `marketing_email` | Gửi email quảng cáo | Địa chỉ email, phạm vi lựa chọn, thông điệp | Campaign → queue → email provider |
| `optional_analytics` | Phân tích sử dụng ở mức đã duyệt | Sự kiện sản phẩm theo data contract | SDK → collector → warehouse/vendor |
| `certificate_sharing` | Chia sẻ chứng chỉ theo phạm vi chọn | Tên, chứng chỉ, liên kết chia sẻ | Profile API → public/private link |
| `security_monitoring` | Phát hiện truy cập bất thường | Sự kiện xác thực và tín hiệu bảo mật cần thiết | Identity → Security Monitoring |
| `rights_request_handling` | Tiếp nhận/thực hiện quyền dữ liệu | Yêu cầu, tham chiếu chủ thể, bằng chứng tối thiểu | Privacy Intake → task service/vendor |

Mỗi hoạt động phải có **mục đích, căn cứ/điều kiện xử lý được đánh giá, chủ sở hữu, nhóm dữ liệu, luồng và thời hạn lưu giữ**. RACI là lớp thực thi quản trị của inventory đó.

### 4.2. Cần chia nhiệm vụ theo “đầu ra kiểm chứng được”

Không ghi “R: Backend — bảo vệ privacy” vì không thể kết luận hoàn tất. Thay bằng:

- “Thiết lập kiểm tra `purpose_id` và trạng thái consent tại Recommendation Consumer”.
- “Chặn email marketing trước khi gửi nếu người dùng đã rút lại”.
- “Kiểm tra danh sách fields phát sang vendor bằng data contract test”.
- “Đối soát tất cả đích dữ liệu thuộc yêu cầu xóa được chấp thuận”.
- “Xác minh đường restore không làm sống lại trạng thái lựa chọn lỗi thời”.

**Mỗi dòng nên có một kết quả có thể kiểm chứng, một A rõ và ít nhất một R đủ năng lực.**

## 5. Những vai trò nội bộ thường tham gia RACI

Một tổ chức có thể đặt tên nhóm khác nhau. Trong phần tiếp theo, dùng mã vai trò minh họa:

| Mã | Vai trò | Phạm vi đóng góp |
| --- | --- | --- |
| **BO** | Business/Processing Owner — chủ hoạt động xử lý | Chịu trách nhiệm quản trị mục đích, nhu cầu, biện pháp và kết quả trong phạm vi được giao; phối hợp nghĩa vụ của tổ chức. |
| **PM** | Product Manager/Feature Owner | Diễn đạt yêu cầu, ưu tiên, trải nghiệm người dùng và acceptance criteria. |
| **PR** | Privacy/Compliance Operations | Tư vấn và điều phối privacy notice, rights workflow, đánh giá tác động và hồ sơ xử lý. |
| **LE** | Legal/Regulatory Counsel | Xác định và tư vấn điều kiện pháp luật, hợp đồng, ngoại lệ và cơ chế khiếu nại. |
| **EN** | Engineering/Data/Platform Owner | Thiết kế và vận hành API, database, event, SDK, warehouse, data map và cơ chế thực thi. |
| **SE** | Security/Incident Response | Kiểm soát truy cập, threat model, giám sát bảo mật, xử lý sự cố và phối hợp thông báo. |
| **OP** | Operations/Customer Support/Service Desk | Tiếp nhận, theo dõi ticket, xử lý tác vụ vận hành, liên hệ người dùng và đối soát. |
| **DP** | DPO hoặc chức năng cố vấn độc lập, nếu có/áp dụng | Tư vấn, theo dõi, hỗ trợ DPIA và các nhiệm vụ độc lập tương ứng; không mặc định là người ra quyết định xử lý. |

**Đây là mã vai trò để học**, không phải tên người hay phòng ban bắt buộc. Nếu tổ chức chỉ có ba nhân sự, nhiều vai trò có thể do cùng người đảm nhiệm nhưng cần kiểm tra xung đột lợi ích, mức độc lập và khả năng kiểm soát.

### 5.1. Phân biệt “một vai trò” và “một cá nhân”

RACI nên gắn **role accountable**; hệ thống quản trị dự án gắn role đó tới **người được bổ nhiệm hiện hành, người thay thế, nhóm trực và kênh escalation**. Nếu chỉ ghi một tên nhân viên mà không có cơ chế thay thế, quy trình dễ dừng khi người ấy nghỉ việc.

### 5.2. Bên ngoài ma trận nội bộ

Vendor, đối tác, khách hàng SaaS hoặc cơ quan có thẩm quyền thường thuộc **interface agreement** hay ma trận liên tổ chức riêng, không tùy tiện đưa chung cột nội bộ như một đội dưới quyền quản lý.

## 6. Quy tắc thiết kế một hàng RACI tốt

Một ma trận chất lượng cao cần nhất quán:

1. **Một A cho một đầu ra được mô tả rõ.** Hai nhóm cùng “A” cho cùng dòng thường khiến không ai ra quyết định cuối.
2. **Có ít nhất một R thực sự làm được việc.** Nếu một dòng chỉ toàn C/I, việc không có người thực hiện.
3. **A có quyền, nguồn lực và khả năng escalation.** Không gán A cho người chỉ có thể gửi email nhắc nhở.
4. **Người C được hỏi trước mốc quyết định.** Không chờ sau deploy mới “xin ý kiến” Privacy.
5. **Không biến mọi người thành C.** Chỉ tham vấn người có chuyên môn/ảnh hưởng thực chất.
6. **Người I được cập nhật có mục đích.** Tránh email quá rộng chứa dữ liệu cá nhân.
7. **Phân biệt phê duyệt nội bộ và phê duyệt pháp lý.** Đánh giá compliance không thể bỏ qua bằng cách đổi A.
8. **Phân rã khi A tranh chấp.** Nếu Product và Platform đều cần A, có thể đang gộp hai đầu ra khác nhau.
9. **RACI được phiên bản hóa.** Thay người, vendor, dữ liệu hoặc hệ thống phải dẫn tới review trách nhiệm.
10. **Mỗi nhiệm vụ có bằng chứng kết quả.** Bảng RACI không được coi là bản ghi đã làm xong.

### 6.1. Khi nào dùng A/R?

Trong các nhóm nhỏ, một vai trò có thể là **A/R**: vừa thực hiện vừa chịu trách nhiệm kết quả. Điều đó có thể chấp nhận cho việc rủi ro thấp và không tạo xung đột. Với hoạt động nhạy cảm, nên cân nhắc tách người thực hiện và người kiểm tra, đặc biệt khi pháp luật hoặc chính sách yêu cầu độc lập.

### 6.2. Không nhất thiết có C và I cho mọi hàng

Một thao tác kỹ thuật thường ngày có thể chỉ có A và R. C/I thêm khi có người cần tham vấn hoặc biết kết quả. Đừng đặt `I` chỉ để “mọi phòng ban đều xuất hiện”.

## 7. Ma trận mẫu — thiết kế mục đích, minh bạch và thu thập

Ký hiệu trong các bảng: `A` là accountable, `R` là responsible, `C` là consulted, `I` là informed; dấu `—` nghĩa là không tham gia trực tiếp tại công việc đó. Mỗi hàng có **một A**, ít nhất một R. Những vai trò cụ thể cần được tổ chức xác nhận.

| Hoạt động/đầu ra | BO | PM | PR | LE | EN | SE | OP | DP |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Định nghĩa mục đích xử lý và tiêu chí cần thiết | **A** | **R** | C | C | C | I | I | C |
| Đánh giá căn cứ/điều kiện xử lý cho mục đích mới | **A** | C | **R** | **R** | I | I | I | C |
| Lập data inventory, sơ đồ luồng dữ liệu qua service | **A** | C | **R** | I | **R** | C | C | I |
| Quyết định nhóm dữ liệu tối thiểu và phạm vi xử lý | **A** | **R** | C | C | **R** | C | I | C |
| Soạn và rà thông báo quyền riêng tư | **A** | C | **R** | C | I | I | I | C |
| Thiết kế trải nghiệm lựa chọn/consent cho một tính năng | C | **A** | **R** | C | **R** | C | I | C |
| Thiết kế quy tắc chính sách theo mục đích ở backend | C | **R** | C | I | **A** | C | **R** | I |
| Thiết kế bảo vệ hồ sơ và phạm vi hiển thị mặc định | C | **A** | C | I | **R** | C | I | C |
| Thực thi phân quyền truy cập cho dữ liệu nhạy cảm | I | C | C | I | **R** | **A** | **R** | I |

Đây là **một ma trận tổ chức giả định**, không phải phân công bắt buộc. Ví dụ, trong hàng “căn cứ xử lý”, BO chịu trách nhiệm ra quyết định kinh doanh trong khuôn khổ luật, còn PR/LE thực hiện đánh giá chuyên môn. Nếu luật hoặc policy đòi tư vấn/phê duyệt riêng, quyết định không được bỏ bước đó.

### 7.1. Vì sao hàng consent UI có PM là A nhưng BO vẫn chịu trách nhiệm pháp lý?

Dòng đó có đầu ra cụ thể là **trải nghiệm người dùng của tính năng**. PM chịu trách nhiệm hoàn thành UX; BO vẫn quản trị hoạt động xử lý và tổ chức vẫn có nghĩa vụ pháp lý tương ứng. Nếu muốn thể hiện phê duyệt tổng thể mục đích, tạo dòng riêng “Quyết định triển khai hoạt động xử lý” có A đúng thẩm quyền, **không nhồi hai kết quả vào cùng dòng**.

### 7.2. Vì sao hàng policy enforcement có EN là A?

Đó là trách nhiệm kỹ thuật bảo đảm các entry point đã định nghĩa đều thực thi quy tắc. BO/PR vẫn tham gia ở lớp mục đích và yêu cầu, nhưng **kết quả triển khai công cụ chặn dữ liệu** do Engineering owner xác minh. Nếu một vendor/consumer ở ngoài Engineering, phải thêm một công việc giao tiếp và đối soát.

## 8. Ma trận mẫu — chia sẻ, lưu giữ và vận hành vòng đời

| Hoạt động/đầu ra | BO | PM | PR | LE | EN | SE | OP | DP |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Phê duyệt mục đích/phạm vi chia sẻ với vendor | **A** | **R** | C | C | C | C | I | C |
| Thực hiện đánh giá bảo mật, quyền truy cập của vendor | I | C | C | C | **R** | **A** | C | I |
| Kiểm tra hợp đồng/điều khoản xử lý dữ liệu | **A** | C | **R** | **R** | C | C | I | C |
| Triển khai data contract và recipient allowlist | I | **R** | C | I | **A** | C | **R** | I |
| Xác định chính sách lưu giữ/xóa theo mục đích | **A** | C | **R** | C | C | C | **R** | C |
| Cấu hình TTL/retention ở DB, topic, cache, log | I | C | C | I | **A** | C | **R** | I |
| Đối soát dữ liệu tại vendor và nhà thầu phụ | **A** | I | **R** | C | C | C | **R** | I |
| Kiểm thử backup/restore giữ đúng trạng thái quyền | I | I | C | I | **A** | **R** | **R** | I |
| Review thay đổi schema/event consumer/mục đích | C | **R** | C | C | **A** | C | **R** | I |

### 8.1. Ma trận gắn với các giai đoạn dữ liệu

Từ xác định mục đích đến xóa, một bản ghi có thể đi qua nhiều hệ thống. Nếu chỉ phân công đến database chính mà bỏ warehouse, log, DLQ, vendor hoặc backup, trách nhiệm bị đứt ở ranh giới.

Một RACI đầy đủ cần bám **data flow map**. Khi thêm một đường outbound, phải biết người được giao:

- Đánh giá mục đích và sự cần thiết;
- Phê duyệt phạm vi/bên nhận;
- Triển khai giới hạn trường và điều kiện truyền;
- Kiểm thử hoạt động thực tế;
- Quản lý retention/đáp ứng quyền ở bên nhận;
- Đối soát khi dừng xử lý hoặc thay nhà cung cấp.

### 8.2. Không xem hợp đồng vendor là kết quả kỹ thuật

Một điều khoản yêu cầu vendor xóa dữ liệu không chứng minh họ đã xóa dữ liệu của một request cụ thể. Ma trận cần gán **R** cho đội gửi yêu cầu và theo dõi kết quả, **A** cho người chịu trách nhiệm bảo đảm phối hợp đến khi có bằng chứng phù hợp.

## 9. Ma trận mẫu — quyền của chủ thể dữ liệu, DPIA và sự cố

| Hoạt động/đầu ra | BO | PM | PR | LE | EN | SE | OP | DP |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Tiếp nhận và phân loại yêu cầu dữ liệu | I | I | **A** | C | I | I | **R** | C |
| Xác minh tư cách yêu cầu theo mức rủi ro | I | I | **A** | C | C | C | **R** | C |
| Quyết định phạm vi quyền và ngoại lệ áp dụng | **A** | I | **R** | **R** | C | C | C | C |
| Thực thi tác vụ truy cập/sửa/xóa ở các service | I | I | C | I | **A** | C | **R** | I |
| Đối soát kết quả toàn bộ đích và vendor | I | I | **A** | C | **R** | C | **R** | C |
| Phê duyệt nội dung phản hồi quyền dữ liệu | **A** | I | **R** | C | C | I | **R** | C |
| Sàng lọc yêu cầu PIA/DPIA, lập hồ sơ đánh giá | **A** | C | **R** | C | C | C | I | C |
| Triển khai biện pháp khắc phục từ đánh giá privacy | C | **R** | C | I | **A** | **R** | **R** | I |
| Điều tra, ngăn chặn sự cố bảo mật có dữ liệu cá nhân | I | I | C | C | **R** | **A** | **R** | C |
| Đánh giá nghĩa vụ thông báo/báo cáo sự cố | **A** | I | **R** | **R** | C | **R** | C | C |
| Rà soát định kỳ hồ sơ xử lý và rủi ro privacy | C | I | **A** | C | **R** | C | **R** | C |

### 9.1. Hàng “thực thi yêu cầu xóa” không chuyển quyền quyết định cho kỹ sư

EN là A cho **chất lượng thực thi kỹ thuật**, không phải người tự xác định luật áp dụng hoặc ngoại lệ xóa. Quyết định xóa đã được phê duyệt ở hàng trước, có phạm vi và căn cứ. Nếu executor phát hiện quyết định sai hoặc thiếu điều kiện, phải **escalate**, không tự mở rộng quyền xóa.

### 9.2. Quyền được thực hiện xuyên nhiều service

Khi PR là A cho đối soát, PR phải có khả năng yêu cầu status/evidence từ các executor, vendor và Operations. Nếu quyền này không tồn tại, RACI chỉ là chữ trên giấy. Có thể đặt **task owner** ở từng hệ thống và deadline thực tế; không để một email chung không ai trực.

### 9.3. Vai trò tư vấn của DPO

Cột DP minh họa nghĩa vụ **tham vấn và giám sát độc lập khi có DPO**. Nó không loại bỏ bất kỳ nhiệm vụ pháp lý riêng nào của DPO. Cần đối chiếu luật và cơ cấu thực tế để biết thời điểm nào phải tham vấn, cách báo cáo và yêu cầu tránh xung đột lợi ích.

## 10. RACI và trách nhiệm giữa controller–processor trong SaaS

Một nhà cung cấp nền tảng học có thể:

- Tự quyết định mục đích dùng dữ liệu tài khoản của người dùng trực tiếp.
- Xử lý điểm số và tiến độ học **theo chỉ dẫn của trường học/doanh nghiệp khách hàng**.
- Dùng dịch vụ email, cloud hoặc analytics bên ngoài để hỗ trợ các hoạt động đã được xác định.

**Vai trò phải đánh giá theo từng hoạt động xử lý**, không gán một nhãn “chúng tôi luôn là processor” cho mọi dữ liệu.

### 10.1. Ví dụ phân chia trách nhiệm liên tổ chức

| Hoạt động | Khách hàng tổ chức quyết định mục đích | Nhà cung cấp SaaS xử lý theo chỉ dẫn | Vendor hạ tầng/nhà thầu phụ |
| --- | --- | --- | --- |
| Mục đích dùng điểm số cho đánh giá đào tạo | Quyết định mục đích và điều kiện theo vai trò thực tế | Triển khai trong phạm vi chỉ dẫn và hợp đồng | Không tự thêm mục đích |
| Cấu hình quyền truy cập báo cáo của tổ chức | Xác định ai được phép sử dụng theo chính sách phù hợp | Áp dụng authorization và audit theo dịch vụ | Hạn truy cập theo hợp đồng |
| Yêu cầu xóa tiến độ học viên | Đánh giá quyền, căn cứ/ngoại lệ và quyết định theo trách nhiệm thực tế | Hỗ trợ thực hiện đúng chỉ dẫn hợp lệ và cung cấp bằng chứng | Hỗ trợ tương ứng trong phạm vi hợp đồng |
| Sự cố dữ liệu trong hạ tầng SaaS | Phối hợp đáp ứng nghĩa vụ của mình | Phát hiện, xử lý và thông báo bên có trách nhiệm theo điều kiện áp dụng | Hỗ trợ báo cáo/kiểm soát theo thỏa thuận |
| Chia sẻ dữ liệu cho nhà cung cấp mới | Đánh giá/ủy quyền theo vai trò và thỏa thuận áp dụng | Đánh giá điều kiện, giới hạn và triển khai chỉ khi được phép | Chỉ xử lý theo trách nhiệm và điều kiện thỏa thuận |

Bảng này là mô hình trách nhiệm, **không tự kết luận vai trò pháp lý cụ thể** của mọi bên. Trong GDPR, hợp đồng processor theo Điều 28, thỏa thuận joint controller theo Điều 26 (nếu có) và các nghĩa vụ liên quan cần được xem theo từng trường hợp. Pháp luật Việt Nam có quy tắc, thuật ngữ và điều kiện riêng cần đối chiếu.

### 10.2. Ma trận nội bộ không thay thế điều khoản hợp đồng

Ngay cả khi khách hàng SaaS là bên quyết định xử lý đối với một hoạt động, nhà cung cấp vẫn cần RACI **bên trong** để biết người nhận chỉ dẫn, người xác minh hợp lệ, người thực hiện, người đối soát và người báo lại khách hàng.

Nếu một chỉ dẫn có vẻ trái luật hoặc ngoài phạm vi đã thỏa thuận, cần quy trình escalation phù hợp, **không làm mù quáng chỉ vì đối tác được đặt chữ A** trong bảng nội bộ.

### 10.3. Trường hợp đồng quyết định xử lý

Khi hai tổ chức thực sự cùng quyết định mục đích và phương tiện trong một hoạt động, chỉ gán mỗi bên một chữ R/A trong bảng dự án không đủ để xác định và thực thi trách nhiệm pháp lý. Cần phân tích vai trò và sắp xếp nghĩa vụ minh bạch theo luật áp dụng.

## 11. Các điểm bàn giao dễ làm rơi trách nhiệm

RACI có giá trị nhất ở **ranh giới nhóm hoặc hệ thống**.

### 11.1. Product → Privacy → Engineering

Product đề xuất cá nhân hóa; Privacy/Legal đánh giá mục đích và dữ liệu; Engineering thiết kế policy gate.

Nếu Product chưa chốt định nghĩa “dữ liệu nào được dùng” thì Privacy không thể đánh giá đủ. Nếu Privacy tư vấn rằng consent cần được kiểm tra tại thời điểm xử lý nhưng Engineering chỉ kiểm tra lúc người dùng bấm nút, có khoảng trống giữa **thiết kế chính sách** và **triển khai**.

Cần có artifact bàn giao: purpose ID, phiên bản mục đích, data contract, consent/choice state, được phép gửi tới đâu, retention, acceptance tests và quyết định review.

### 11.2. Engineering → Platform/Data

Backend có thể phát `lesson.completed` mà không biết một consumer thứ ba vừa được thêm vào broker. Nên có `consumer registry` và release gate với **A** rõ cho quyền đăng ký consumer mới; không chỉ quy định “ai làm code thì người đó chịu trách nhiệm”.

### 11.3. Privacy/Operations → Vendor

Privacy mở yêu cầu dừng xử lý với nhà cung cấp; vendor trả “Accepted”; Operations đánh dấu xong. Cần xác định **A cho đối soát kết quả**, không nhầm chấp nhận yêu cầu với hoàn thành.

### 11.4. Incident Response → Legal/Privacy

Security xử lý xâm nhập; PR/LE phải xác định có dữ liệu cá nhân bị ảnh hưởng và nghĩa vụ thông báo/báo cáo nào. Không nên dùng việc đã vá lỗ hổng làm bằng chứng không còn nghĩa vụ về dữ liệu.

## 12. Một workflow có thể thực thi: từ đề xuất đến release

~~~mermaid
flowchart TD
    P["Product đề xuất xử lý dữ liệu mới"] --> I["Inventory: mục đích, dữ liệu,<br/>chủ thể, hệ thống, bên nhận"]
    I --> BO["Business/Processing Owner<br/>chốt phạm vi và trách nhiệm"]
    BO --> PR["Privacy / Legal tham vấn<br/>điều kiện xử lý và thông báo"]
    PR --> RISK["Đánh giá rủi ro privacy<br/>và DPIA/PIA nếu cần"]
    RISK --> EN["Engineering + Security<br/>thiết kế safeguards"]
    EN --> TEST["Kiểm thử enforcement,<br/>retention, rights và vendor"]
    TEST --> G{"Đã đủ bằng chứng<br/>và điều kiện phát hành?"}
    G -->|"Chưa"| FIX["Owner cụ thể xử lý thiếu sót<br/>và đánh giá lại"]
    FIX --> EN
    G -->|"Đủ"| A["A có thẩm quyền chấp nhận<br/>đầu ra công việc"]
    A --> REL["Phát hành có kiểm soát"]
    REL --> MON["Giám sát, thực hiện quyền<br/>và review khi thay đổi"]
~~~

Mỗi hộp cần có **A/R** ở cấp phù hợp, nhưng không có một người duy nhất phải A cho toàn bộ mọi quyết định trong sơ đồ. Những quyết định pháp lý bắt buộc, DPIA và kiểm soát rủi ro cao cần thực hiện đúng quy trình, không được “vượt gate” chỉ nhờ người quản lý dự án đồng ý.

### 12.1. Ví dụ release checklist gắn RACI

| Điều kiện trước release | A | R | Bằng chứng |
| --- | --- | --- | --- |
| Mục đích và dữ liệu được duyệt | BO | PM, PR | Purpose record, legal review |
| Data flow/consumer map cập nhật | BO | EN, PR | Data map, schema/consumer registry |
| UX lựa chọn minh bạch, không có dark pattern | PM | PM/EN, PR | UX test, bản nội dung phê duyệt |
| Kiểm tra điều kiện xử lý ở các điểm thực thi | EN | EN/OP | Integration test, network test, test queue |
| Quyền truy cập và logging an toàn | SE | EN/SE | Security test, logging review |
| Retention/xóa và rights workflow sẵn sàng | BO | PR, EN, OP | Retention policy, test DSAR |
| Vendor được xem xét và kiểm soát | BO | PM, PR, LE | Hợp đồng, assessment, technical evidence |
| DPIA/PIA hoặc review rủi ro hoàn tất khi cần | BO | PR, EN, SE | Hồ sơ đánh giá và quyết định phù hợp |

Bảng là bản tóm tắt đầu ra; nhiều việc phải chia nhỏ trong issue tracker để tránh “BO A cho mọi thứ” trở thành quá tải.

## 13. RACI cho yêu cầu quyền dữ liệu (DSAR) trong thực tế

Một người học yêu cầu xóa dữ liệu đủ điều kiện. Hệ thống có các nguồn `Account DB`, `Learning DB`, `Analytics Warehouse`, `Email Provider`, `Search Index` và backup.

### 13.1. RACI của các chặng

| Chặng | A | R | C | I |
| --- | --- | --- | --- | --- |
| Tiếp nhận, ghi mốc nhận và phân loại | Privacy Operations Lead | Service Desk | Legal khi khó phân loại | Business Owner |
| Xác minh tư cách khi cần | Privacy Operations Lead | Identity/Support | Security, Legal | Người điều phối |
| Xác định quyền, phạm vi và ngoại lệ | Business/Processing Owner | Privacy + Legal | Data Owners, Security, DPO nếu có | Support |
| Phát task tới các kho liên quan | Rights Coordinator Lead | Service Owners | Privacy | Người phụ trách phản hồi |
| Thực thi tác vụ ở Learning DB | Learning Engineering Lead | Learning Executor | Privacy, Security khi cần | Rights Coordinator |
| Thực thi ở Analytics Warehouse | Data Platform Lead | Data Executor | Privacy, Business Owner | Rights Coordinator |
| Yêu cầu và xác nhận với vendor | Vendor Operations Owner | Vendor Coordinator | Privacy + Legal | Rights Coordinator |
| Đối soát bằng chứng toàn phạm vi | Privacy Operations Lead | Rights Coordinator + Service Owners | Legal, DPO nếu áp dụng | Business Owner |
| Gửi phản hồi đã duyệt cho đúng người | Business/Processing Owner | Privacy/Support | Legal khi cần | Service Owners |

Mỗi hàng có một A ở cấp task. Các vai trò tên gần nhau có thể là cùng người trong tổ chức nhỏ nhưng nên có chính sách chống xung đột, kiểm tra quyền và người thay thế.

### 13.2. Chuỗi thực hiện và bằng chứng

~~~mermaid
sequenceDiagram
    participant U as Người học
    participant IN as Privacy Intake
    participant BO as Processing Owner
    participant CO as Rights Coordinator
    participant LE as Learning Service
    participant WH as Warehouse
    participant VD as Vendor
    U->>IN: Yêu cầu xóa trong phạm vi quyền
    IN->>IN: Tiếp nhận và xác minh phù hợp
    IN->>BO: Trình phạm vi, căn cứ và ngoại lệ
    BO-->>CO: Quyết định được duyệt
    par Thực thi theo data map
      CO->>LE: Task + scope + request ID
      CO->>WH: Task + scope + request ID
      CO->>VD: Yêu cầu theo hợp đồng
    end
    LE-->>CO: Kết quả commit + evidence
    WH-->>CO: Kết quả/ngoại lệ + evidence
    VD-->>CO: Accepted hoặc applied
    CO->>CO: Đối soát các task và đích còn chờ
    CO-->>IN: Kết quả có thể chứng minh
    IN-->>U: Phản hồi phù hợp với kết quả
~~~

Sự kiện `VENDOR_REQUEST_ACCEPTED` chưa đồng nghĩa `VENDOR_APPLIED`. RACI phải đảm bảo người **A cho đối soát** không đóng ticket chỉ vì một nhóm khác đã gửi yêu cầu.

### 13.3. Thời hạn phản hồi

Thời hạn theo loại quyền và luật áp dụng, không do bảng RACI tự quyết định. Người A cần bảo đảm task có **deadline phù hợp, cơ chế escalation và thông báo kết quả**, không “khoán” cho team khác rồi tự coi nghĩa vụ đã chuyển hết.

## 14. RACI cho quản lý consent và lựa chọn của người dùng

Nếu một tính năng dựa vào consent, chuỗi công việc có thể gồm:

1. Xác định mục đích và điều kiện xử lý.
2. Thiết kế bản thông báo và cơ chế lựa chọn.
3. Ghi sự kiện GRANT/DENY/WITHDRAW với mốc thời gian và phiên bản.
4. Đặt điểm kiểm tra tại SDK, API, consumer, queue và vendor.
5. Đồng bộ thay đổi xuyên thiết bị, tránh GRANT cũ ghi đè withdrawal.
6. Dừng hoạt động xử lý mới khi lựa chọn không còn hợp lệ.
7. Đánh giá dữ liệu đã thu và quyền xóa/hạn chế riêng.

### 14.1. Những câu hỏi phải gán A/R

- **Ai là A** cho việc xác định mục đích có thực sự dựa trên consent? Không được tự kết luận chỉ vì Product gọi là “tùy chọn”.
- **Ai là A** cho giao diện rút lại dễ sử dụng? Có người thực hiện usability test không?
- **Ai là A** cho trạng thái authoritative? Thiết bị offline và retry xử lý thế nào?
- **Ai là A** để bảo đảm marketing queue không gửi sau WITHDRAW?
- **Ai là A** cho vendor confirmation nếu đối tác không nhận sự kiện?
- **Ai là A** cho đánh giá dữ liệu lịch sử sau withdrawal?

RACI chính là cách chuyển “tôn trọng lựa chọn người dùng” từ khẩu hiệu thành chuỗi nhiệm vụ có thể kiểm thử.

### 14.2. Không để khoảng trống giữa UI và backend

Nếu PM chỉ A cho UI, EN A cho API và không ai chịu trách nhiệm **test đầu-cuối**, có thể xuất hiện lỗi “UI OFF nhưng data vẫn truyền”. Thêm một đầu ra riêng: **“Xác minh dừng xử lý theo mục đích qua toàn bộ service boundary”** — A là người có quyền chốt end-to-end release gate, R gồm Engineering/QA, với Privacy tham vấn.

## 15. RACI cho đánh giá tác động quyền riêng tư và rủi ro

Đánh giá tác động không phải chỉ tạo một tệp “DPIA.pdf” và để Privacy tự chịu mọi việc.

### 15.1. Phân tách sáu đầu ra

| Đầu ra | A gợi ý | R gợi ý | C bắt buộc xem xét theo tình huống |
| --- | --- | --- | --- |
| Mô tả xử lý, mục đích, hệ thống | Processing Owner | Product + Engineering | Privacy |
| Sàng lọc cần PIA/DPIA theo luật và rủi ro | Processing Owner | Privacy | Legal, DPO nếu có |
| Mô tả kịch bản hậu quả với cá nhân | Processing Owner | Privacy + Data Owners | Security, Legal, đại diện người dùng phù hợp |
| Đề xuất và triển khai biện pháp giảm rủi ro | Engineering Owner cho đầu ra kỹ thuật | Engineering + Platform | Privacy, Security |
| Đánh giá lại rủi ro sau kiểm soát | Processing Owner | Privacy + Engineering | Legal, Security, DPO nếu có |
| Quyết định triển khai/không triển khai trong khuôn khổ quy định | Cấp có thẩm quyền theo policy | Processing Owner | Privacy/Legal/DPO theo nghĩa vụ và đánh giá |

**A gợi ý không thay thế nghĩa vụ cụ thể** của pháp luật. Trong phạm vi GDPR Điều 35, DPO được xin tư vấn khi có DPIA theo quy tắc liên quan; không mặc định DPO là người quyết định mục đích hay chấp nhận thay rủi ro cho tổ chức.

### 15.2. Không “ký nhận” rủi ro không được phép chấp nhận

Nếu hoạt động thiếu căn cứ xử lý hoặc DPIA/thủ tục bắt buộc chưa được thực hiện, việc BO hoặc một lãnh đạo được gán chữ A không hợp thức hóa phát hành. Ma trận cần có hàng **đối chiếu điều kiện pháp lý** và **stop/escalation rule** bên cạnh hàng chấp nhận rủi ro còn lại.

## 16. RACI khi xảy ra sự cố dữ liệu cá nhân

Một sự cố có thể vừa là vấn đề Security vừa là vấn đề privacy. Các nhiệm vụ khác nhau cần A khác nhau:

| Nhiệm vụ | A | R | C/I quan trọng |
| --- | --- | --- | --- |
| Tiếp nhận cảnh báo và kích hoạt incident playbook | Incident Commander | Security Operations | Engineering, Privacy được thông báo theo quy tắc |
| Cô lập thành phần và chặn luồng lộ dữ liệu | Security Lead | Security + Engineering | Service Owner, Privacy |
| Điều tra hệ thống, dữ liệu và chủ thể bị ảnh hưởng | Incident Commander | Security + Data Owners | Privacy, Legal |
| Xác định nghĩa vụ thông báo/báo cáo theo luật áp dụng | Processing/Legal Decision Owner được chỉ định | Privacy + Legal | Security, DPO nếu có |
| Phê duyệt nội dung thông báo/khắc phục với cá nhân | Cấp có thẩm quyền theo chính sách | Privacy + Communications | Legal, Security |
| Sửa lỗ hổng và kiểm thử tái diễn | Engineering Lead | Engineering + Security | Privacy, Product |
| Tổng kết và cập nhật risk register/RACI | Privacy Governance Lead | Privacy + Incident Team | Processing Owner, Legal |

### 16.1. Ví dụ kiểm tra sự cố

Một file export của nhóm học viên bị gửi nhầm. Incident Commander có A cho điều tra và chặn chia sẻ; Legal/Privacy phải đánh giá nghĩa vụ về dữ liệu theo luật áp dụng; Engineering có trách nhiệm chặn đường export sai; Customer Support có thể hỗ trợ liên hệ cá nhân theo nội dung đã được duyệt.

Nếu người duy nhất A cho mọi công việc là “Security”, quy trình có nguy cơ bỏ qua **quyền riêng tư, nội dung thông báo và nghĩa vụ pháp lý**. Cần phân chia theo **đầu ra** chứ không đánh đồng sự cố với việc sửa lỗi kỹ thuật.

## 17. Hợp đồng dữ liệu và tiêu chí bàn giao làm RACI khả thi

RACI không thể chạy tốt nếu người R không biết “xong” nghĩa là gì.

### 17.1. Gắn mỗi công việc với điều kiện hoàn thành

Ví dụ task `IMPLEMENT_PURPOSE_GATE`:

| Thuộc tính | Nội dung ví dụ |
| --- | --- |
| Task | Chặn event cá nhân hóa khi không có lựa chọn hợp lệ |
| Processing activity | `optional_recommendations` |
| A | Recommendation Engineering Lead |
| R | Backend/Consumer Team |
| C | Privacy, Product, Security |
| I | Rights Operations |
| Input | Purpose policy, consent state, revision, event schema |
| Output | Consumer không xử lý event thiếu điều kiện |
| Acceptance test | GRANT/DENY/WITHDRAW, event cũ, retry, mất kết nối |
| Evidence | Test report, log kết quả metadata, change reference |
| Deadline | Mốc triển khai đã được duyệt, không tùy ý hứa |
| Escalation | Engineering Lead → Processing Owner khi không đạt điều kiện release |

Nếu thiếu policy input hoặc vendor contract, đội R có quyền báo **blocked dependency**, không tự giả định “cho phép mặc định” để hoàn thành ticket.

### 17.2. Data contract là giao thức trách nhiệm

Một `data_contract` tốt mô tả:

- `purpose_id` và hoạt động xử lý được duyệt;
- nguồn gửi và nơi nhận;
- những trường được phép gửi và loại dữ liệu;
- điều kiện consent/lựa chọn hoặc căn cứ tương ứng khi áp dụng;
- giới hạn retention và vùng lưu;
- schema version và owner;
- xử lý yêu cầu quyền và thay đổi/xóa;
- hành động khi không kiểm tra được điều kiện;
- test và bằng chứng trước khi thêm consumer.

Ma trận RACI có thể nối mỗi trường trách nhiệm tới một người và đầu ra cụ thể, thay vì chỉ nói “Data team owns everything”.

## 18. Mẫu YAML: RACI gắn processing activity và release gate

~~~yaml
processing_activity_id: optional_recommendations
raci_version: "1.0"
title: "Gợi ý khóa học dựa trên tiến độ"

legal_context:
  role_assessment_ref: APPROVED_ROLE_ASSESSMENT_REQUIRED
  purpose_review_ref: APPROVED_PURPOSE_REVIEW_REQUIRED
  applicable_law_review_ref: ACTUAL_LEGAL_REVIEW_REQUIRED

role_directory:
  BO: "processing_owner_role"
  PM: "product_owner_role"
  PR: "privacy_operations_role"
  LE: "legal_counsel_role"
  EN: "recommendation_engineering_owner_role"
  SE: "security_owner_role"
  OP: "service_operations_role"
  DP: "dpo_if_appointed"

tasks:
  - task_id: PURPOSE_APPROVAL
    deliverable: "Mục đích, dữ liệu và căn cứ được đánh giá"
    A: BO
    R: [PM, PR]
    C: [LE, EN, DP]
    I: [OP]
    evidence_required:
      - approved_processing_record

  - task_id: PRIVACY_CONTROLS
    deliverable: "Chặn xử lý theo lựa chọn và mục đích"
    A: EN
    R: [EN, OP]
    C: [PR, SE, PM]
    I: [BO]
    evidence_required:
      - integration_test_report
      - recipient_allowlist_review
      - withdrawal_replay_test

  - task_id: RELEASE_PRIVACY_GATE
    deliverable: "Review điều kiện xử lý, test và rủi ro trước phát hành"
    A: BO
    R: [PR, EN]
    C: [LE, SE, PM, DP]
    I: [OP]
    evidence_required:
      - legal_conditions_review
      - privacy_risk_decision
      - technical_enforcement_results

governance:
  effective_from: "SET_AFTER_APPROVAL"
  next_review: "ON_MATERIAL_CHANGE"
  triggers:
    - purpose_change
    - data_schema_change
    - new_consumer_or_vendor
    - retention_change
    - rights_incident_or_control_failure
~~~

Đây là **YAML minh họa, không phải cấu hình được phê duyệt**. Các giá trị `APPROVED_*_REQUIRED` phải được thay bằng tài liệu có thật; `DP` chỉ áp dụng nếu vai trò được xác định. Mã vai trò không được tự cấp quyền truy cập dữ liệu.

### 18.1. Tránh biến tài liệu RACI thành danh sách người có dữ liệu nhạy cảm

Tham chiếu `role_directory` có thể trỏ tới nhóm công việc và người trực theo nguồn quản lý nội bộ. Không đưa số định danh, thông tin tài khoản cá nhân hoặc mật khẩu vào tài liệu trách nhiệm.

### 18.2. Gắn thêm phiên bản khi thay đổi

Khi thêm vendor analytics hoặc thay sở hữu service, cập nhật `raci_version`, ngày hiệu lực, scope, đầu ra, người phê duyệt và bằng chứng thay đổi. Không viết đè bản đã phê duyệt ở một thời điểm rồi mất lịch sử ai chịu trách nhiệm khi sự kiện xảy ra.

## 19. Kiểm tra chất lượng RACI bằng quy tắc tự động

Một ma trận lớn dễ mắc các lỗi:

- Một hàng không có A.
- Hai A cùng tồn tại cho một đầu ra chưa tách.
- Không có người R.
- Một role code không có trong danh mục nhân sự.
- A không có authority hoặc người thay thế.
- Nhiệm vụ bắt buộc thiếu evidence hoặc deadline.
- DPO bị gán A cho quyết định có thể làm mất tính độc lập.
- Vendor là bên duy nhất A trong khi tổ chức vẫn phải điều phối.
- Task quyền dữ liệu không nối tới service owner.

### 19.1. Mã giả kiểm tra cơ bản

~~~text
function validateRaci(activity):
    for task in activity.tasks:
        assert task.id is unique
        assert task.deliverable is specific_and_testable

        accountableRoles = normalize(task.A)
        responsibleRoles = normalize(task.R)

        assert count(accountableRoles) == 1
        assert count(responsibleRoles) >= 1

        for role in union(task.A, task.R, task.C, task.I):
            assert role is defined in role_directory

        assert task.A has documented_authority_for(task)
        assert task.evidence_required is not empty for critical_tasks

        if task.is_legal_gate:
            assert required_legal_privacy_reviews_are_present

        if task.involves_external_processor:
            assert internal_vendor_coordination_owner_exists

        if task.is_high_impact:
            assert escalation_and_reviewer_are_defined

    assert role_directory_has_backup_owners
    assert review_triggers_cover_material_changes
    return validation_report
~~~

Đây là **mã giả**, không tự xác định quyền hạn hợp pháp. Một script có thể kiểm tra hình thức, nhưng không biết việc chọn “EN A cho điều khoản pháp lý” có phù hợp thực tế hay không nếu không có governance review.

### 19.2. Phân biệt kiểm tra cú pháp và kiểm tra nội dung

**Cú pháp:** mỗi hàng có đúng một A, ≥1 R, vai trò tồn tại, task ID không trùng.

**Nội dung:** A có quyền thực sự không? C có được tham vấn trước quyết định không? Có bỏ sót vendor, backup, data lineage hay nhóm người dùng bị ảnh hưởng không? Việc chấp nhận rủi ro có đúng thẩm quyền và luật áp dụng không?

Cả hai cần thiết.

## 20. Nguyên tắc về quyền quyết định và khi có xung đột

Không ít trường hợp Product muốn phát hành nhanh nhưng Privacy/Legal hoặc Security nêu vấn đề chưa được giải quyết.

### 20.1. RACI không cho phép A vượt “hard stop”

Nếu có yêu cầu bắt buộc chưa đáp ứng — ví dụ chưa xác định được điều kiện xử lý, chưa thực hiện DPIA khi pháp luật yêu cầu, hoặc có nguy cơ nghiêm trọng chưa được xử lý theo quy định — người A cho release **không được coi quyền quản trị nội bộ là giấy phép bỏ qua**.

Cần quy tắc **stop, escalate, remediate, re-review** với đúng thẩm quyền chuyên môn.

### 20.2. Khi hai người cùng muốn là A

Một ví dụ: PM nhận trách nhiệm phát hành UX, EN nhận trách nhiệm backend enforcement.

Cách giải quyết không phải tùy tiện chọn một người, mà **tách đầu ra**:

- “UX mô tả lựa chọn rõ và thao tác rút lại được” → PM A.
- “Backend áp dụng trạng thái có hiệu lực ở mọi entry point được giao” → EN A.
- “Hoạt động xử lý đã đáp ứng các điều kiện phát hành được duyệt” → BO A, có review chuyên môn theo quy trình.

### 20.3. Khi A không có khả năng kiểm soát vendor

Không đặt một nhân viên junior thành A cho “Vendor xóa dữ liệu” nếu họ chỉ có thể mở ticket. Tách:

- “Gửi yêu cầu theo hợp đồng” — Vendor Coordinator R, Vendor Operations Owner A.
- “Thực thi yêu cầu phía vendor” — trách nhiệm của vendor theo hợp đồng và vai trò pháp lý.
- “Kiểm tra xác nhận/đối soát với quyền dữ liệu” — Privacy Operations Lead A, Vendor Coordinator R.

Điều này thể hiện **giới hạn kiểm soát nhưng không bỏ trách nhiệm phối hợp**.

## 21. Cơ chế escalation, dự phòng và xử lý việc còn treo

Một RACI chỉ định danh vai trò mà không có người trực, deadline và quyền escalation sẽ nhanh chóng mất giá trị.

### 21.1. Cấu trúc vận hành gợi ý

| Thành phần | Ví dụ |
| --- | --- |
| **Task owner (R)** | Một service owner thực hiện tác vụ ở hệ thống cụ thể. |
| **Accountable owner (A)** | Người xác minh kết quả đầu ra của công việc. |
| **Backup owner** | Người thay thế khi người phụ trách vắng mặt. |
| **Deadline policy** | Thời hạn theo tính chất nhiệm vụ và luật áp dụng, không hứa mốc tùy ý. |
| **Escalation trigger** | Quá hạn, lỗi bảo mật, vendor không xác nhận, policy không rõ, dữ liệu ngoài phạm vi. |
| **Escalation path** | Service Lead → Processing Owner → Privacy/Legal/Incident governance theo trường hợp. |
| **Evidence** | Test report, transaction reference, vendor acknowledgement hoặc quyết định review. |
| **Closure criteria** | Kết quả đã được xác minh hoặc ngoại lệ được xử lý phù hợp, không chỉ đổi trạng thái ticket. |

### 21.2. Người I cần biết điều gì?

Người được thông báo chỉ cần metadata phục vụ công việc, ví dụ request ID, loại nhiệm vụ, tình trạng, tác động release. Không gửi nguyên hồ sơ học, tài liệu xác minh danh tính hoặc thông tin nhạy cảm tới danh sách email rộng chỉ vì tất cả đều có chữ I.

### 21.3. Khi xử lý sự cố khẩn

Trong tình huống sự cố, có thể cần người trực có quyền quyết định chặn tạm thời. RACI nên quy định **quyền hành động khẩn**, sau đó điều phối đánh giá/privacy/legal và ghi bằng chứng, thay vì đợi mọi người tham vấn trong khi dữ liệu đang bị lộ.

## 22. Các lỗi thường gặp khi lập RACI cho privacy

| Anti-pattern | Biểu hiện | Hậu quả | Cách khắc phục |
| --- | --- | --- | --- |
| **Everyone accountable** | Gán A cho cả Product, Privacy, Security ở cùng một dòng | Không rõ ai chốt và xử lý khi thất bại | Chia đầu ra nhỏ, một A cho mỗi dòng |
| **No responsible party** | Chỉ có A và nhiều C/I | Không ai thực hiện | Chỉ định R có năng lực, thời hạn và nguồn lực |
| **Privacy owns all privacy work** | PR luôn A/R, Engineering và Product chỉ I | Không ai thực thi tại service thật | BO/PM/EN chịu trách nhiệm phần tương ứng |
| **DPO is universal approver** | DPO A cho mục đích, rủi ro, DPIA và triển khai | Có thể gây xung đột và nhầm nghĩa vụ | Tư vấn/giám sát đúng vai trò; A cho decision owner |
| **Legal consulted after launch** | Đưa LE vào C nhưng chỉ gửi tài liệu khi đã phát hành | Không thể điều chỉnh trước quyết định | Đặt review gate và thời hạn tham vấn |
| **Vendor owns deletion** | Đội nội bộ bỏ task khi gửi API tới vendor | Không ai xác minh kết quả | A nội bộ cho điều phối, theo dõi accepted/applied |
| **One matrix for everything** | Một hàng “Data privacy compliance” cho mọi loại xử lý | Không phân ranh giới và không có evidence | Lập theo activity và loại đầu ra |
| **No data map link** | RACI không biết log, warehouse, backup | Bỏ sót dữ liệu khi xóa hoặc chia sẻ | Nối task với data map/consumer/vendor registry |
| **RACI never updated** | Người A chuyển việc, vendor đổi, bảng không sửa | Handoff thất bại và không còn ownership | Versioning, review trigger, backup owner |
| **RACI equals access control** | Gắn R cho support rồi cấp đọc mọi hồ sơ | Lộ dữ liệu ngoài nhiệm vụ | Phân quyền kỹ thuật riêng theo least privilege |
| **Ticket closed, no evidence** | Các team tự báo DONE nhưng không có kiểm tra | Phản hồi quyền sai hoặc rủi ro tồn đọng | Acceptance criteria và evidence manifest |
| **A without authority** | A không được quyết định nguồn lực hoặc dừng release | Kế hoạch không thể thực thi | Gán A có thẩm quyền hoặc định nghĩa escalation |

### 22.1. Kiểm tra bằng câu hỏi “nếu người đó nghỉ thì sao?”

Nếu một A đi nghỉ hai tuần, liệu team có thể biết ai thay, tác vụ nào còn mở, điều kiện nào chặn release và evidence nằm ở đâu? Nếu không, cần **role directory**, backup owner, dashboard trạng thái và cơ chế chuyển giao.

## 23. Đo hiệu quả phân công RACI

Không chỉ đếm số bảng được viết. Nên xem RACI có khiến công việc diễn ra chính xác hơn không.

| Chỉ số | Ý nghĩa | Điểm cần tránh |
| --- | --- | --- |
| Tỷ lệ processing activity có owner rõ | Mức bao phủ trách nhiệm | Không đồng nghĩa hoạt động đã hợp pháp |
| Tỷ lệ task có một A và ít nhất một R | Chất lượng cấu trúc RACI | Không chứng minh A có đúng thẩm quyền |
| Số công việc privacy bị trễ vì không rõ owner | Lỗ hổng phân công | Phân tích nguyên nhân thay vì đổ lỗi cá nhân |
| Tỷ lệ thay đổi vendor/schema có review đúng thời điểm | Kiểm soát đổi thiết kế | Không coi email CC là một review thực chất |
| Tỷ lệ kiểm soát có evidence đã kiểm chứng | Mức thực thi | Không chấm giảm rủi ro khi control chỉ là kế hoạch |
| Thời gian đưa yêu cầu quyền tới đúng service owner | Năng lực điều phối | Đảm bảo không mở rộng dữ liệu ticket ngoài phạm vi |
| Số vendor request chưa được xác nhận | Phụ thuộc cần escalation | Phân biệt accepted và applied |
| Số kết quả xóa/withdrawal bị đảo ngược khi restore | Rủi ro vòng đời và vận hành | Cần restore test có kiểm chứng |
| Số sự cố có handoff/privacy review thiếu | Hiệu quả incident governance | Xem trách nhiệm nhóm, không lộ chi tiết cá nhân |
| Tỷ lệ RACI được review khi có thay đổi quan trọng | Tính cập nhật | Đừng cập nhật chỉ để hoàn thành KPI |

Dashboard chỉ nên dùng metadata cần thiết. Không tạo một công cụ toàn công ty có thể xem lịch sử yêu cầu quyền riêng tư của từng người học.

## 24. Tình huống tổng hợp: thêm nhà cung cấp phân tích học tập

### 24.1. Bối cảnh

Nền tảng `LearningHub` đang có `Learning Service` và `Analytics Warehouse` nội bộ. Product muốn thêm một vendor để đo mức tương tác. Đề xuất ban đầu gửi mỗi event:

~~~json
{
  "learner_id": "LEARNER-EXAMPLE-1",
  "course_id": "course-security-101",
  "event_name": "lesson_completed",
  "occurred_at": "2026-11-30T02:10:00Z",
  "device_metadata": "DETAILED_DEVICE_INFORMATION"
}
~~~

Nhóm dự án có PM, BO, PR, LE, EN, SE, OP và vendor. Product muốn launch trong một sprint. Nhà cung cấp đã có API key nhưng chưa thống nhất rõ:

- Mục đích và căn cứ cho hoạt động mới;
- Dữ liệu tối thiểu thực sự cần;
- Phạm vi/điều kiện consent hoặc lựa chọn nếu có;
- Data flow và vendor subcontractors;
- Retention, khả năng thực hiện quyền và cơ chế ngừng gửi;
- Ai có thẩm quyền duyệt, ai implement, ai test và ai đối soát sau phát hành.

### 24.2. RACI chưa phù hợp

Một bảng duy nhất:

| Công việc | Product | Engineering | Privacy | Vendor |
| --- | --- | --- | --- | --- |
| “Bổ sung analytics” | A | A | I | R |

Bảng sai vì có **hai A cho công việc quá rộng**, Privacy chỉ biết sau quyết định và vendor là R nhưng không ai chịu trách nhiệm kiểm tra luồng dữ liệu và quyền tại tổ chức.

### 24.3. Phân rã và gán lại

| Đầu ra | A | R | C | Bằng chứng |
| --- | --- | --- | --- | --- |
| Nhu cầu và mục đích kinh doanh cụ thể | BO | PM | PR, LE | Purpose proposal, xử lý thay thế ít dữ liệu hơn |
| Căn cứ/điều kiện và transparency | BO | PR, LE | PM, DPO nếu có | Review tài liệu, notice/consent khi cần |
| Data contract và data map | EN | EN, Data Platform | PR, SE | Schema allowlist, luồng outbound |
| Vendor assessment và hợp đồng | BO | Vendor Coordinator, LE | PR, SE | Assessment/contract theo luật áp dụng |
| Bảo vệ SDK, event và policy gate | EN | SDK/Backend/Data Teams | PR, SE | Test before/after choice, retry và queue |
| Quy tắc retention/xóa/vendor rights | BO | PR, OP, EN | LE | Retention record, task workflow và test |
| Review rủi ro, PIA/DPIA khi cần | BO | PR, EN | LE, SE, DPO | Hồ sơ đánh giá, mitigations |
| Điều kiện phát hành được xác minh | BO | PM, EN, PR | LE, SE | Release checklist và kết quả test |
| Giám sát vận hành sau launch | EN | OP, Data Platform | PR, SE | Dashboard giới hạn dữ liệu, incident trigger |
| Đối soát yêu cầu quyền liên quan tới vendor | PR | OP, Vendor Coordinator | LE, EN | Ticket, accepted/applied evidence |

**Các vai trò A ở đây phụ thuộc phạm vi đầu ra**, không thay thế phân tích vai trò pháp lý của tổ chức và bên xử lý. Với công việc quyền dữ liệu, PR là người được giao A cho **quy trình đối soát nội bộ**, không phải tự thay controller quyết định mục đích.

### 24.4. Hai thay đổi thiết kế quan trọng

**Thứ nhất: tối thiểu hóa.** Đội phân tích cần tỷ lệ hoàn thành theo khóa học, không cần raw device metadata hoặc ID ổn định ở mọi event. Cần xem phương án tổng hợp hoặc giảm chi tiết trước khi trao dữ liệu cá nhân cho vendor.

**Thứ hai: điều kiện lựa chọn và enforcement.** Nếu mục đích phụ thuộc consent, không phát SDK/event tới vendor khi chưa có điều kiện hợp lệ, phải dừng sau withdrawal và kiểm tra khi job chạy. Việc đặt `privacy_notice_link` trên giao diện không thay thế kiểm soát backend.

### 24.5. Khi phát hiện sự cố sau phát hành

Giả sử sau launch, một thử nghiệm cho thấy vendor vẫn nhận dữ liệu từ các tài khoản đã rút consent.

- EN A cho dừng luồng kỹ thuật ở service được giao; EN/SE R sửa và kiểm thử.
- Incident Commander nhận nhiệm vụ điều phối khi đủ ngưỡng sự cố; Security/Engineering điều tra.
- BO, PR, LE đánh giá tác động, nghĩa vụ và cách xử lý phần dữ liệu đã chuyển.
- Vendor Coordinator theo dõi vendor xác nhận những biện pháp tương ứng.
- PR/OP phối hợp các yêu cầu quyền và phản hồi phù hợp.
- Người ra quyết định về tiếp tục/dừng tính năng phải có thẩm quyền và dựa trên điều kiện pháp luật cùng đánh giá rủi ro.

Không đổ toàn bộ lỗi vào một cá nhân “chủ công tắc” nếu thiếu thiết kế ownership ở event broker và bên nhận dữ liệu.

## 25. Bài tập: kiểm tra và sửa RACI có vấn đề

### Đề bài

Một dự án xử lý dữ liệu cá nhân có ma trận:

| Công việc | PM | Privacy | Engineering | Security | Support |
| --- | --- | --- | --- | --- | --- |
| Xác định mục đích và căn cứ | A | I | R | — | — |
| Thiết kế consent UI | A | I | R | — | — |
| Kiểm tra xử lý sau rút consent | — | A | C | I | R |
| Xóa dữ liệu ở warehouse | — | A | I | C | R |
| Báo cáo sự cố dữ liệu | A | A | R | R | I |
| Phối hợp vendor | — | — | R | I | — |

Hãy đánh giá:

1. Những hàng nào thiếu A hoặc có quá nhiều A?
2. “Xác định mục đích và căn cứ” đã có đủ vai trò chuyên môn chưa?
3. Ai thực sự có khả năng code/test việc dừng xử lý sau withdrawal?
4. Support có thể trực tiếp xóa dữ liệu warehouse không? Nếu không, cần chuyển R/A thế nào?
5. Hàng “Báo cáo sự cố” đang gộp những công việc khác nhau nào?
6. Có ai chịu trách nhiệm nội bộ đối với vendor và quyền dữ liệu không?
7. Cần thêm những đầu ra kiểm chứng được nào vào bảng?
8. Trong tổ chức nhỏ, nếu một người làm cả Product và Privacy, cần bảo vệ xung đột và quyền quyết định thế nào?
9. Nếu cùng một dịch vụ là processor cho khách hàng tổ chức nhưng controller cho dữ liệu tài khoản, RACI phải thay đổi ở lớp nào?
10. Tại sao không thể dùng RACI để bỏ qua DPIA bắt buộc hoặc nghĩa vụ thông báo theo luật?

### Gợi ý sửa

- **Mục đích/căn cứ:** BO được chỉ định A, Product R cho nhu cầu; Privacy/Legal tham gia đánh giá phù hợp, DPO nếu có cần được tư vấn khi áp dụng.
- **Consent UX:** PM A là hợp lý cho đầu ra UI nhưng Privacy không nên chỉ là I khi cần đánh giá nội dung lựa chọn; đổi thành C hoặc R theo quy trình.
- **Enforcement sau withdrawal:** Engineering/Service Owner A, Engineering R; Privacy C, Operations R cho đối soát và vendor.
- **Xóa warehouse:** Data Platform Lead A, Data Engineering R; Privacy C/giám sát trong phạm vi, Support nhận và điều phối ticket chứ không mặc nhiên có quyền xóa trực tiếp.
- **Sự cố:** tách containment, đánh giá tác động, quyết định nghĩa vụ báo cáo, thông điệp và khắc phục; mỗi đầu ra một A.
- **Vendor:** cần A nội bộ cho mục đích/chia sẻ/đối soát, R cho đánh giá hợp đồng, kỹ thuật và vận hành tương ứng.
- **Bằng chứng:** purpose record, legal assessment, test kiểm soát, data map, task outcome, vendor confirmation, quyết định rủi ro và response record.
- **Phân lớp:** RACI nội bộ phục vụ quản trị, còn pháp nhân xử lý dữ liệu có vai trò, nghĩa vụ và hợp đồng theo luật áp dụng.

## 26. Checklist xây và vận hành RACI cho xử lý dữ liệu

### Trước khi phân công

- [ ] Có processing activity inventory theo mục đích cụ thể, không chỉ sơ đồ phòng ban.
- [ ] Có data map đến client, API, service, event broker, warehouse, log, backup và vendor.
- [ ] Đã xác định vai trò pháp lý của các tổ chức theo từng hoạt động và luật áp dụng.
- [ ] Có danh mục các nhóm và người thay thế, không phụ thuộc vào tên cá nhân duy nhất.
- [ ] Đã phân biệt nghĩa vụ pháp lý của tổ chức với trách nhiệm công việc nội bộ.

### Chất lượng mỗi hàng RACI

- [ ] Đầu ra được mô tả rõ, có thể nghiệm thu.
- [ ] Mỗi hàng có **đúng một A** trong phạm vi công việc.
- [ ] Có **ít nhất một R** có năng lực và quyền làm việc.
- [ ] A có thẩm quyền, nguồn lực, cơ chế escalation và quyền chốt kết quả.
- [ ] Người C được hỏi **trước** quyết định có tác động; người I chỉ nhận thông tin cần thiết.
- [ ] Không gán DPO làm người quyết định mọi hoạt động xử lý, gây xung đột với vai trò độc lập.
- [ ] Quyền truy cập hệ thống được cấp riêng theo nguyên tắc tối thiểu, không suy từ chữ R.

### Phạm vi vòng đời và phối hợp

- [ ] Có A/R cho mục đích, căn cứ, tối thiểu hóa, thông báo và lựa chọn người dùng.
- [ ] Có A/R cho technical enforcement ở SDK, API, consumer, batch và cache.
- [ ] Có A/R cho vendor assessment, hợp đồng, thay đổi bên nhận và kết quả vendor.
- [ ] Có A/R cho retention, xóa dữ liệu, bản sao, backup và restore.
- [ ] Có A/R cho tiếp nhận, xác minh, quyết định và thực thi yêu cầu quyền.
- [ ] Có A/R cho DPIA/PIA khi cần, review rủi ro và nghĩa vụ sự cố.
- [ ] Có đầu mối phối hợp giữa controller–processor/khách hàng tổ chức tương ứng.

### Bằng chứng và vận hành

- [ ] Task có input, output, acceptance criteria, owner, hạn và evidence.
- [ ] Có release gate không thể vượt khi chưa đáp ứng điều kiện pháp lý bắt buộc.
- [ ] Có escalation cho nhiệm vụ còn treo, vendor chậm, người phụ trách vắng mặt.
- [ ] Bằng chứng phân biệt **đã yêu cầu, đã nhận, đã áp dụng và đã xác minh**.
- [ ] Có RACI version, ngày hiệu lực, trigger review và lịch sử phê duyệt.
- [ ] Định kỳ kiểm tra ma trận bằng bài tập tabletop và tình huống sự cố thực tế.
- [ ] Việc chia sẻ thông tin RACI/ticket không làm lộ dữ liệu cá nhân ngoài nhiệm vụ.

## Tài liệu tham khảo định hướng

- **GDPR — Regulation (EU) 2016/679:** [Văn bản chính thức tại EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/). Xem các điều liên quan: Điều 4(7)–(8) về controller/processor, Điều 5(2) về trách nhiệm giải trình, Điều 24–25 về trách nhiệm và thiết kế, Điều 26 về đồng kiểm soát, Điều 28–29 về processor, Điều 32–36 về an ninh, sự cố và DPIA, Điều 37–39 về DPO.
- **EDPB:** [Hướng dẫn và tài liệu của European Data Protection Board](https://www.edpb.europa.eu/). Dùng để tra cứu thêm cách xác định vai trò controller–processor và nghĩa vụ tương ứng trong phạm vi GDPR.
- **ISO/IEC 27701:** Tài liệu quản trị thông tin quyền riêng tư (PIMS) có thể tham khảo cho phân công trách nhiệm và quản trị hoạt động xử lý; kiểm tra phiên bản tiêu chuẩn hiện hành khi áp dụng.
- **ISO/IEC 27001:** Tài liệu hệ thống quản lý an toàn thông tin có thể hỗ trợ xác định trách nhiệm, quyền và kiểm soát kỹ thuật; không thay thế yêu cầu privacy hoặc vai trò pháp lý.
- **Việt Nam:** Luật Bảo vệ dữ liệu cá nhân số **91/2025/QH15** cùng các quy định chi tiết và pháp luật liên quan có hiệu lực tại thời điểm triển khai. Cần xác định nghĩa vụ của các vai trò tương ứng theo pháp luật Việt Nam, không tự áp nguyên thuật ngữ GDPR hoặc một bảng RACI ví dụ thành quy định pháp lý.

RACI là một **công cụ quản trị có thể điều chỉnh**, không phải một ma trận pháp lý chung cho mọi tổ chức. Phải đối chiếu quyền hạn, hợp đồng, tổ chức thực tế và quy định áp dụng trước khi dùng trong dự án production.

## Ghi nhớ

**RACI cho hoạt động xử lý dữ liệu giúp biến trách nhiệm privacy từ khẩu hiệu thành các đầu ra có người thực hiện, người chịu trách nhiệm cuối cùng, người được tham vấn và người cần biết.** Hãy bắt đầu từ **mục đích, data map và vai trò pháp lý**, rồi phân rã việc theo vòng đời: thiết kế, thu thập, sử dụng, chia sẻ, retention, quyền dữ liệu, sự cố và DPIA. Mỗi hàng cần **một A có quyền**, **R đủ năng lực**, **C được hỏi kịp thời** và **I nhận thông tin vừa đủ**. Đừng nhầm chữ A nội bộ với controller theo luật, đừng đặt toàn bộ nghĩa vụ lên DPO hay vendor, và đừng đánh dấu hoàn tất khi thiếu bằng chứng thực thi. RACI chỉ có giá trị khi được nối với **quy trình thay đổi, release gate, task/evidence và cơ chế escalation**, để mọi lựa chọn và quyền của người dùng được thực thi xuyên hệ thống.
