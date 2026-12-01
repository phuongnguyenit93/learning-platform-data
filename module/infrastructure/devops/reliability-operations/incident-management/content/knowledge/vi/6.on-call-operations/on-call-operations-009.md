# Kiểm tra đường gọi khẩn cấp và kênh dự phòng

## Mục tiêu học tập

Sau bài học, người học có thể:

- Mô tả toàn bộ **đường gọi khẩn cấp (emergency paging/call path)** từ tín hiệu giám sát đến **người có năng lực thực sự xác nhận tiếp nhận**, phân biệt các trạng thái `fired`, `routed`, `sent`, `delivered` và `acknowledged`.
- Xác định **điểm lỗi chung (common-mode failure)** khiến đường chính và đường dự phòng cùng thất bại, đặc biệt khi cả hai phụ thuộc một nhà cung cấp, đường mạng, hệ thống danh tính hoặc nguồn dữ liệu lịch trực.
- Thiết kế và kiểm thử **kênh dự phòng**, **call tree**, tuyến primary/backup, escalation cuối và phương thức kích hoạt thủ công khi nền tảng paging không hoạt động.
- Xây dựng bài thử **mô phỏng, end-to-end có kiểm soát và tabletop gián đoạn**, có người tham gia, điều kiện an toàn, kết quả mong đợi và bằng chứng khách quan.
- Ứng phó khi người trực không nhận cuộc gọi, ACK không truyền về hệ thống, lịch lỗi, SSO/MFA không khả dụng hoặc công cụ incident bridge bị gián đoạn.
- Phân tích kết quả kiểm thử, sửa runbook/danh bạ/routing và sử dụng postmortem không đổ lỗi để duy trì khả năng ứng phó liên tục.

Bài thuộc chương **Trực vận hành** của module **DEVOPS_INCIDENT_MANAGEMENT**. Trong module này, người học rèn luyện từ **phát hiện, phân cấp mức độ ảnh hưởng, tổ chức Incident Command** đến **điều tra, giảm thiểu và xác nhận khôi phục**, rồi tiếp tục với **truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó**. Nếu kênh gọi khẩn cấp không hoạt động, ngay cả một cảnh báo kỹ thuật chính xác cũng có thể không bao giờ đến được người xử lý. Vì vậy, khả năng liên lạc phải được **kiểm thử như một thành phần của độ tin cậy dịch vụ**, không chỉ được mô tả trong tài liệu.

> **Nguyên tắc:** “Công cụ báo đã gửi notification” không đồng nghĩa “responder đã nhận trách nhiệm”. Đường dự phòng chỉ có ý nghĩa khi được kích hoạt **trong điều kiện đường chính thất bại**, có người thật nhận, có khả năng khởi động triage và không chia sẻ tất cả điểm lỗi với đường chính.

## 1. Đường gọi khẩn cấp là gì và tại sao phải kiểm tra?

**Đường gọi khẩn cấp** là chuỗi hệ thống, chính sách và con người dùng để huy động responder khi tín hiệu có thể biểu thị sự cố nghiêm trọng. Chuỗi tối thiểu gồm:

1. **Nguồn phát hiện:** SLI/alert rule, synthetic monitoring, khách hàng hoặc bộ phận hỗ trợ báo sự cố.
2. **Định tuyến:** chọn owner, severity, chính sách paging và lịch trực có hiệu lực.
3. **Liên lạc:** phát push, gọi thoại, SMS hoặc kênh khẩn cấp khác theo policy.
4. **Tiếp nhận:** đúng người xác nhận ACK, biết sự cố thuộc dịch vụ nào và bắt đầu hành động.
5. **Leo thang:** nếu người được gọi không phản hồi, gọi backup/tuyến cuối, hoặc kích hoạt thủ tục dự phòng.
6. **Điều phối:** khi đạt tiêu chí incident, mời IC và các đội liên quan; giữ liên lạc và lịch sử quyết định.
7. **Duy trì và khôi phục đường liên lạc:** nếu công cụ chính lỗi, dùng tuyến khác và đối soát sau khi hệ thống phục hồi.

### 1.1. Các trạng thái không được gộp làm một

| Trạng thái | Điều biết chắc | Điều chưa thể kết luận |
| --- | --- | --- |
| **Alert fired** | Có tín hiệu đủ điều kiện phát alert | Đã chọn đúng đội hay chưa |
| **Routed** | Routing engine đã xác định đích theo rule | Lịch trực có người và thông tin liên hệ hoạt động hay chưa |
| **Sent/accepted by provider** | Thành phần gửi đã chấp nhận yêu cầu | Điện thoại người trực đã nhận hay chưa |
| **Delivered** | Nhà cung cấp báo một kênh được giao thành công theo định nghĩa của họ | Người trực đã thấy/nghe và nhận trách nhiệm hay chưa |
| **Read/opened** | Có tín hiệu người dùng đã mở thông báo, nếu có | Đã nhận nhiệm vụ hay có thể xử lý hay chưa |
| **ACK hợp lệ** | Một responder đủ điều kiện nhận trách nhiệm ban đầu | Đã điều tra/giảm thiểu/khôi phục hay chưa |
| **Engaged/active** | Có bằng chứng responder đang triage, thông báo tiến độ hoặc huy động hỗ trợ | Incident đã khôi phục hay chưa |
| **Mitigated/recovered** | Tác động giảm/đạt tiêu chí phục hồi tương ứng | Mọi dữ liệu, backlog, nghĩa vụ hậu sự cố đã hoàn tất hay chưa |

Điểm đích của bài thử **đường gọi** không phải `sent=true`, mà ít nhất phải chứng minh **người có trách nhiệm phù hợp đã tiếp nhận và có thể bước vào quy trình ứng phó**. Nếu bài thử chỉ xác minh API gửi trả mã thành công, phải gọi đúng tên là **test tích hợp gửi**, không tự tuyên bố end-to-end.

### 1.2. Bức tranh toàn chuỗi

~~~mermaid
flowchart LR
    A["Nguồn alert / phát hiện độc lập"] --> B["Alert router + service catalog"]
    B --> C["Resolve lịch primary/backup"]
    C --> D["Nền tảng paging chính"]
    D --> E["Push / thoại / SMS"]
    E --> F{"Có người ACK hợp lệ?"}
    F -- "Có" --> G["Triage + IC khi cần"]
    F -- "Không" --> H["Backup / escalation"]
    H --> G
    B -. "Hệ thống chính không hoạt động" .-> I["Tuyến khẩn cấp dự phòng"]
    I --> J["Danh bạ/Call tree được bảo vệ"]
    J --> K["Kênh độc lập + xác nhận bằng người"]
    K --> G
    G --> L["Timeline / truyền thông / xác minh khôi phục"]
~~~

**Lưu ý:** mũi tên dự phòng chỉ đúng nếu có một cơ chế **phát hiện chính đường chính đã hỏng** và một người/đội đủ quyền **kích hoạt tuyến dự phòng**. Nếu alert vẫn nằm yên trong router bị lỗi và không hệ thống nào biết, sơ đồ trên giấy không giúp ứng phó.

## 2. Xác định các điểm có thể thất bại

Khả năng dự phòng thường bị đánh giá quá cao vì người vận hành chỉ thay **kênh hiển thị**, không thay **phụ thuộc gây lỗi**.

### 2.1. Bản đồ lỗi theo từng chặng

| Chặng | Lỗi điển hình | Tín hiệu phát hiện | Hướng dự phòng hoặc điều tra |
| --- | --- | --- | --- |
| **Nguồn alert** | Monitoring/collector mất dữ liệu, alert rule không chạy | Không có heartbeat, kiểm tra tổng hợp độc lập thất bại | Synthetic check ngoài vùng lỗi, báo thủ công từ support |
| **Alert router** | Rule sai, queue tích tụ, webhook/API lỗi | Routing error, độ trễ, event thử không tới provider | Intake thủ công theo runbook, nguồn alert độc lập |
| **Catalog/lịch** | Không có owner, schedule rỗng, override/cached roster cũ | Resolver không tìm được primary/backup | Tuyến fallback có lịch riêng và người trực hợp lệ |
| **Paging provider** | API lỗi, status giả thành công, dịch vụ ngừng hoạt động | Health/status độc lập, canary không có ACK | Công cụ/kênh liên lạc không phụ thuộc provider đó |
| **Nhà mạng/thiết bị** | Hết pin, DND, SIM lỗi, roaming, vùng mất sóng | Không ACK dù đã gửi; test kênh không đạt | Backup ở thiết bị/mạng khác nếu có; call tree |
| **Danh tính/SSO/MFA** | Không đăng nhập để xem/ACK được | Login failure, quyền bị thu hồi, sự cố identity | Quy trình nhận liên lạc và ghi ACK thủ công đã phê duyệt |
| **Con người** | Nghỉ đột xuất, cùng người primary/backup, quá tải | No-ACK, không có cập nhật, coverage gap | Escalation người dự phòng và phân phối nguồn lực |
| **Incident bridge** | Chat/video/bridge phụ thuộc một dịch vụ bị lỗi | Không join được, mất cập nhật | Kênh hội thoại khẩn cấp khác và nhật ký tạm |
| **Danh bạ offline** | Bản cũ, không thể mở, không rõ ai có quyền sử dụng | Diễn tập mở danh bạ thất bại, người đã rời nhóm còn tên | Bảo trì, kiểm thử quyền truy cập và bản dự phòng được bảo vệ |

### 2.2. Mô hình lỗi chung

Giả sử đường chính gửi **push** và đường dự phòng gửi **SMS**, nhưng cả hai được phát từ **cùng một paging provider**. Nếu ứng dụng trên điện thoại bị lỗi, SMS có thể giúp. Nhưng nếu API/tenant của paging provider ngừng hoạt động, cả push và SMS có thể cùng không được kích hoạt.

Tương tự:

- Hai tài khoản chat dùng cùng một **SSO** không còn độc lập khi identity provider lỗi.
- Hai số điện thoại nằm trên **cùng nhà mạng** có thể cùng bị ảnh hưởng bởi sự cố mạng diện rộng.
- Một bản danh bạ “offline” lưu trong cùng cloud drive yêu cầu **đăng nhập SSO đang lỗi** không phải giải pháp offline.
- Hai ứng dụng paging cùng truy vấn **một schedule database** có thể cùng chọn sai người nếu lịch bị cấu hình sai.
- Gọi người dự phòng **trùng chính người primary** không tăng khả năng có responder.

**Độc lập là tương đối và theo kịch bản lỗi**, không có đường nào hoàn toàn miễn nhiễm. Mục tiêu là tránh để một lỗi đơn lẻ loại bỏ mọi cách đưa thông tin tới người trực.

### 2.3. Bảng kiểm tra độc lập giữa các đường

| Phụ thuộc | Đường chính (ví dụ) | Dự phòng yếu | Dự phòng tốt hơn cho lỗi đó |
| --- | --- | --- | --- |
| Nền tảng paging | Provider A gửi push | SMS cũng từ Provider A | Kích hoạt qua kênh/call tree có thành phần gửi không phụ thuộc Provider A |
| Mạng thiết bị | Điện thoại trên mạng X | Ứng dụng khác cùng điện thoại/mạng X | Đầu mối backup ở mạng/thiết bị/địa điểm khác khi tổ chức có điều kiện |
| Danh tính | Đăng nhập bằng SSO chính | Link khẩn cấp cũng yêu cầu SSO chính | Thủ tục truy cập khẩn cấp được phê duyệt và kiểm tra riêng |
| Lịch trực | Schedule trong provider A | Screenshot một tháng trước | Danh sách liên hệ dự phòng có owner, phiên bản, hạn rà soát và xác thực |
| Incident chat | Workspace chat chính | Kênh khác cùng workspace | Cầu thoại/kênh ngoài failure domain của workspace đó |
| Người trực | An primary | An cũng là backup | Chi hoặc người dự phòng đủ năng lực đã đồng ý |

**Không công bố một kênh là độc lập chỉ dựa vào tên nhà cung cấp.** Phải kiểm tra các thành phần dùng chung: Internet, DNS, SSO, điện, thiết bị, người sở hữu, webhook, lịch và credential.

## 3. Phân loại đường chính, đường dự phòng và tuyến cuối

### 3.1. Ba lớp liên hệ cần rõ

- **Đường chính:** kênh thường ngày dùng để phát alert và nhận ACK theo escalation policy.
- **Đường dự phòng cấp một:** kênh/đội thay thế khi primary không ACK hoặc một loại giao hàng thất bại; có thể vẫn dùng cùng provider nếu chính sách đánh giá rủi ro chấp nhận được.
- **Đường khẩn cấp độc lập:** thủ tục/manual call tree hoặc nền tảng khác có thể hoạt động khi **toàn bộ paging provider, SSO hoặc hệ thống routing chính** gặp lỗi.

Ví dụ: push rồi gọi thoại từ cùng provider là **đa kênh notification**, không phải bằng chứng provider-independent fallback. Cần nói chính xác **kịch bản nào được dự phòng**.

### 3.2. Khác biệt giữa no-ACK escalation và provider outage

| Trạng thái | Cần làm | Vì sao |
| --- | --- | --- |
| Primary không ACK nhưng provider vẫn hoạt động | Page backup rồi tuyến cuối theo timer | Có thể chỉ một người/thiết bị không sẵn sàng |
| Provider báo gửi thất bại hoặc outage xác minh được | Kích hoạt đường độc lập ngay theo policy, không đợi hết mọi timer | Các retry trên cùng provider có khả năng đều thất bại |
| Provider báo gửi thành công nhưng không ai ACK | Tiếp tục backup/tuyến cuối; song song xác minh delivery và chất lượng kênh | `sent` không bảo đảm con người nhận |
| Không truy vấn được schedule | Dùng tuyến intake/call tree có owner và bản roster được bảo trì | Có thể đang thiếu dữ liệu người trực, không chỉ thiếu kênh |
| Alert rule không tạo sự kiện | Kích hoạt từ synthetic check/nguồn báo khác, dùng tuyến thủ công | Provider paging khỏe vẫn không có việc để gửi |
| Có ACK nhưng người trực không thể hành động | Functional escalation, huy động người có quyền/SME | Đây không còn chỉ là bài toán gửi notification |

**Mục đích không phải gọi càng nhiều càng tốt.** Phải có một người được công bố nhận trách nhiệm, các đội khác được phân vai, tránh nhiều người cùng thao tác production do nhận thông tin từ các kênh khác nhau.

## 4. Điều kiện trước khi được coi là có tuyến dự phòng

Một tuyến dự phòng không hoàn chỉnh nếu chỉ có vài số điện thoại trong bảng tính.

### 4.1. Năng lực tối thiểu của tuyến dự phòng

1. **Người kích hoạt:** ai nhận biết đường chính lỗi và có quyền bắt đầu thủ tục? Có người trực cho chính vai trò này không?
2. **Điều kiện kích hoạt:** timeout hoặc tín hiệu nào đủ để chuyển kênh, có trường hợp khẩn cấp nào phải kích hoạt ngay?
3. **Nguồn liên hệ:** roster/call tree chính thức, có người duy trì và đủ cập nhật.
4. **Đường liên lạc khác:** thoại, nền tảng khác, liên hệ trực tiếp qua nhóm được phân quyền; bảo đảm không dựa vào đúng thành phần bị hỏng.
5. **Người nhận:** primary/backup/incident intake có đủ năng lực, quyền và khả năng triage.
6. **Xác nhận nhận việc:** quy tắc ACK bằng lời hoặc qua công cụ còn hoạt động; không coi chuông đổ là đã nhận.
7. **Chuyển cấp khi không phản hồi:** số bước tối đa hợp lý, thời hạn và tuyến cuối rõ ràng.
8. **Phương thức phối hợp:** incident bridge dự phòng và nơi ghi timeline khi chat/ticket chính không hoạt động.
9. **Điểm quay lại đường chính:** điều kiện xác minh provider đã hồi phục, đối soát sự kiện và ngăn gửi trùng.
10. **Bảo vệ thông tin:** phương thức liên hệ nhạy cảm được lưu/tra theo chính sách, có kiểm soát truy cập, sao lưu và kiểm thử khả năng mở khi SSO lỗi.

### 4.2. Bất biến cần luôn đúng

- Với mỗi dịch vụ critical, **luôn có ít nhất một đầu mối có thể chịu trách nhiệm trong giờ cam kết**; backup và escalation có hiệu lực.
- Tuyến dự phòng **không dùng lại chính người không sẵn sàng** nếu có thể tránh; không dựa độc nhất vào một thiết bị.
- Mỗi bước gọi có **người gọi, người nhận dự kiến, thời hạn, cách xác nhận và bước tiếp**.
- Nếu vẫn chưa có responder, trạng thái phải là **critical unowned**, không đổi thành “đã xử lý” chỉ vì đã gọi hết danh sách.
- Người dùng kênh dự phòng **không vượt quyền sản xuất**, không mượn tài khoản/OTP, không chuyển dữ liệu khách hàng sang kênh không an toàn.
- Khi được kích hoạt, phải có cách **đồng bộ trạng thái và ownership** với hệ thống incident chính khi phục hồi.

## 5. Thiết kế call tree khẩn cấp

**Call tree** là quy trình liên hệ có thứ tự hoặc phân nhánh để tìm đúng responder và mở rộng nguồn lực khi cần. Nó có thể thực hiện thủ công, bằng tự động hóa hoặc kết hợp.

### 5.1. Mẫu call tree cho một dịch vụ quan trọng

Giả sử Payment API production do đội Core Payment sở hữu và có tuyến incident intake độc lập.

~~~mermaid
flowchart TD
    S["Phát hiện đường paging chính không khả dụng"] --> A["Người kích hoạt khẩn cấp / intake"]
    A --> B["Liên hệ primary có hiệu lực"]
    B --> C{"Primary xác nhận nhận?"}
    C -- "Có" --> R["Triage + ghi nhận responder"]
    C -- "Không / quá hạn" --> D["Liên hệ backup theo roster"]
    D --> E{"Backup xác nhận nhận?"}
    E -- "Có" --> R
    E -- "Không / quá hạn" --> F["Tuyến cuối / đội phản ứng khẩn cấp"]
    F --> G{"Có người nhận trách nhiệm?"}
    G -- "Có" --> R
    G -- "Chưa" --> H["Tiếp tục emergency protocol; báo tình trạng critical unowned"]
    R --> I["Kích hoạt IC/SME nếu severity yêu cầu"]
    I --> J["Liên lạc dự phòng + timeline tạm"]
~~~

Nhánh “critical unowned” phải là **trạng thái hành động tiếp**, không phải điểm dừng. Nếu ca trực thực tế không có người nhận, đây là rủi ro rất lớn cần gọi đội điều phối có thẩm quyền tìm nguồn lực ngay.

### 5.2. Mẫu bảng vai trò call tree

| Cấp | Người/đội được phân giải từ đâu | Vai trò | Khi chuyển sang cấp sau |
| --- | --- | --- | --- |
| **Cấp 0 – Người kích hoạt** | Incident intake hoặc người giám sát tuyến chính | Nhận biết lỗi, mở thủ tục, ghi timeline | Nếu không tự liên hệ được responder |
| **Cấp 1 – Primary** | Schedule/roster còn hiệu lực | ACK, triage dịch vụ | Không ACK/không khả dụng trước hạn |
| **Cấp 2 – Backup** | Lịch dự phòng được kiểm tra | Nhận trách nhiệm hoặc hỗ trợ chính | Không ACK, thiếu quyền hoặc quá tải |
| **Cấp 3 – Tuyến cuối** | Đầu mối phản ứng khẩn cấp được ủy quyền | Huy động người đủ năng lực, điều phối fallback | Vẫn chưa có người nhận → khẩn cấp chưa có owner |
| **IC / chuyên gia** | IC rota và SME theo service catalog | Điều phối incident, giải quyết phụ thuộc | Được kích hoạt theo severity/năng lực, không nhất thiết tuần tự |

Các cấp trên là **ví dụ thiết kế**, không phải sơ đồ nhân sự của tổ chức thật. Roster không nên đặt số điện thoại thật trong tài liệu học; phương thức liên hệ được tra qua kho có phân quyền và có lộ trình mở khi hệ thống danh tính chính lỗi.

### 5.3. Quy tắc một cuộc gọi khẩn cấp có ích

Người gọi cần nói tối thiểu:

> “Đây là kiểm tra/ứng phó khẩn cấp cho **Payment API production**, mã sự kiện **INC-EXAMPLE-77**. Hệ thống paging chính đang lỗi; tác động đã xác minh là tỷ lệ thanh toán thành công giảm mạnh từ **02:10 ICT**. Anh/chị có thể **nhận vai trò responder** và xác nhận sẽ vào kênh điều phối dự phòng không? Nếu không, hãy báo ngay để tôi gọi người kế tiếp.”

Nếu đây là **diễn tập**, mở đầu phải nêu rõ “DIỄN TẬP, KHÔNG CÓ SỰ CỐ KHÁCH HÀNG” và chỉ gọi người đã được sắp xếp tham gia.

**Xác nhận hợp lệ** cần có: định danh người nhận, dịch vụ/incident, vai trò tiếp nhận, thời điểm và cách liên lạc tiếp. Có thể dùng nguyên tắc **read-back**: người nhận nhắc lại nhiệm vụ và mốc cập nhật để giảm nghe nhầm trong hoàn cảnh căng thẳng.

### 5.4. Cách ghi ACK thủ công

Khi hệ thống paging/SSO không hoạt động, người trực không thể nhấn nút ACK. Theo policy, có thể ghi trong timeline tạm:

~~~text
2026-12-01 02:15:30 +07:00
Event: EMERGENCY_MANUAL_ACK
Alert/Incident: INC-EXAMPLE-77
Service/Severity: payment-api / Sev1 (temporary classification)
Activated_by_role: incident-intake
Primary_delivery_state: paging-provider-unavailable
Responder_role: core-payment-backup
Responder_acknowledged: yes (voice confirmation with read-back)
Scope_accepted: initial triage and technical response
Coordination_channel: approved-secondary-bridge
Next_update: 02:25 +07:00
Evidence_location: restricted-emergency-log
~~~

Đây là **dữ liệu giả**, không chứa danh tính/số điện thoại thật. Cần phân biệt **người gọi khẳng định đã gọi** với **người nhận đã xác nhận trách nhiệm**. Khi công cụ chính phục hồi, ghi lại sự kiện theo cơ chế incident audit thích hợp mà không giả tạo timestamp hay sửa lịch sử.

## 6. Bảo đảm đường dự phòng đủ độc lập

### 6.1. Phân tích failure domain trước khi chọn kênh

Một cách thực hành là lập ma trận “lỗi gì làm kênh nào ngừng hoạt động”.

| Lỗi mô phỏng | Push qua provider A | Gọi thoại qua provider A | Gọi trực tiếp theo danh bạ bảo vệ qua kênh B | Kênh incident dự phòng |
| --- | --- | --- | --- | --- |
| Ứng dụng push trên máy primary không nhận | Có thể lỗi | Có thể hoạt động | Có thể hoạt động | Phụ thuộc người/thiết bị |
| API provider A lỗi | **Không tin cậy** | **Không tin cậy** | Có thể hoạt động nếu không qua A | Có thể hoạt động nếu độc lập |
| SSO chính lỗi | Có thể bị ảnh hưởng lúc đăng nhập/ACK | Có thể gửi nhưng khó ACK qua app | Có thể hoạt động với quyền dự phòng phù hợp | Phải kiểm tra có dùng SSO chung không |
| Nhà mạng primary mất sóng | Có thể lỗi | Có thể lỗi nếu cùng mạng | Cần thử người/nhà mạng khác | Có thể dùng kết nối mạng khác |
| Schedule bị cấu hình sai | Có thể gọi sai | Có thể gọi sai | Chỉ hoạt động nếu roster dự phòng được kiểm chứng độc lập | Không tự xác định đúng người |
| Điện/mạng vùng chính mất rộng | Có thể lỗi | Có thể lỗi | Phải có người/địa điểm/kênh ngoài vùng ảnh hưởng | Phụ thuộc vùng, thiết bị và kết nối |
| Hai người cùng không khả dụng | Không có ACK | Không có ACK | Cần tuyến cuối đủ năng lực | Kênh chat khỏe cũng không tạo nhân sự |

**“Có thể hoạt động” không có nghĩa đã kiểm chứng.** Bài test phải đo đúng kịch bản và bằng chứng. Đừng mặc định điện thoại, SMS, PSTN hoặc hai nhà mạng luôn độc lập; các dịch vụ có thể dùng chung upstream hoặc hạ tầng vật lý.

### 6.2. Giữ kênh dự phòng sẵn dùng nhưng an toàn

- Xác định ai được đọc **roster khẩn cấp** và ai được kích hoạt call tree; áp dụng quyền tối thiểu.
- Thiết kế thủ tục **emergency access** khi SSO chính lỗi, có phê duyệt, lưu vết và đánh giá sau sử dụng.
- Bảo trì thông tin responder khi chuyển ca, nghỉ phép, đổi thiết bị, gia nhập/rời đội.
- Không đặt danh bạ cá nhân, số điện thoại, OTP, recovery code, token hoặc mật khẩu vào repo hay runbook rộng quyền.
- Ghi phiên bản hoặc thời điểm xác minh của bản roster được phép dùng offline; bảo đảm có thể truy cập khi mạng/identity chính bị lỗi.
- Có phương án khi người duy trì danh bạ cũng chính là người mất liên lạc.
- Tách **dữ liệu liên hệ** khỏi **thông tin kỹ thuật nhạy cảm**: khi gọi qua kênh ít bảo mật, chỉ trao đổi mã incident, phạm vi và cách vào kênh chính thức được phê duyệt.

Nếu quy định tổ chức không cho phép bản sao offline một số thông tin liên hệ, cần thiết kế **phương án truy cập khẩn cấp được phê duyệt** tương đương và kiểm thử trong tình huống mất hệ thống chính. Không tự tạo danh bạ cá nhân ngoài kiểm soát vì mục đích dự phòng.

## 7. Kiểm thử đường chính và dự phòng có những mức nào?

Một kiểm tra API ping đơn lẻ không thể thay thế end-to-end. Có thể sử dụng bốn mức:

| Mức | Mục tiêu | Ví dụ | Giới hạn |
| --- | --- | --- | --- |
| **L1 – Kiểm tra cấu hình** | Rule, schedule, contact, backup, quyền đều hợp lệ | Xem resolver primary/backup tại các mốc | Không chứng minh notification được giao |
| **L2 – Mô phỏng luồng (dry-run)** | Logic escalation/fallback chọn đúng vai trò và kênh | Sự kiện giả lập primary no-ACK, provider outage | Không chứng minh thiết bị/người thật phản hồi |
| **L3 – Test end-to-end có kiểm soát** | Từ sự kiện thử đến đúng người nhận và ACK | Page được đánh dấu TEST đến responder đã đồng ý | Nếu chỉ thử trong điều kiện bình thường, chưa chứng minh fallback |
| **L4 – Diễn tập gián đoạn thành phần (tabletop/chaos có kiểm soát)** | Kênh dự phòng hoạt động khi một phụ thuộc được giả lập mất | Mô phỏng provider A unavailable, mở call tree B và ghi ACK thủ công | Phải tránh ảnh hưởng người dùng hoặc che incident thật |

Mỗi mức tạo bằng chứng riêng. Tốt nhất là **kết hợp nhiều mức theo rủi ro**, không mặc định phải gây gián đoạn thật ở production để chứng minh fallback.

### 7.1. Những gì không nên làm trong buổi thử

- Không tạo Sev1 giả vào luồng khách hàng thật làm tăng alarm fatigue hoặc mở nhầm incident nếu chưa được phê duyệt.
- Không cố tình vô hiệu provider paging production để xem người trực có “tự xoay xở” được không.
- Không gọi dịch vụ cứu hộ/cơ quan khẩn cấp công cộng để kiểm tra đường gọi nội bộ.
- Không phát thông báo tới người chưa biết và chưa đồng ý tham gia diễn tập, trừ bài test vận hành đã được phê duyệt theo chính sách.
- Không thử tràn SMS/cuộc gọi, không reset lịch/SSO production, không phát tán số điện thoại hoặc thông tin nhạy cảm.
- Không lấy một phản hồi “đã thấy tin nhắn” thay cho bằng chứng có người nhận trách nhiệm nếu mục tiêu bài thử là ACK.

## 8. Chuẩn bị một cuộc diễn tập đường khẩn cấp

### 8.1. Định nghĩa phạm vi và điều kiện thành công

Trước buổi test, ghi rõ:

1. **Kịch bản:** chỉ lỗi push, hay lỗi toàn paging provider, SSO, schedule hoặc mất liên lạc với primary?
2. **Đối tượng:** một dịch vụ/đội/schedule, một region và khung hỗ trợ được chọn.
3. **Người tham gia:** primary, backup, người kích hoạt, người giữ đồng hồ, observer, IC giả lập hoặc người điều phối.
4. **Tín hiệu thử:** event có định danh và nhãn `exercise=true`, tách khỏi cảnh báo thật.
5. **Kênh được dùng:** đường chính, dự phòng và kênh điều phối; ai có quyền mở roster.
6. **Giới hạn an toàn:** không gây ảnh hưởng production, ai có quyền dừng, không liên hệ ngoài danh sách.
7. **Giả định thời gian:** ngưỡng ACK/escalation được phê duyệt cho bài tập, không ngụ ý SLA của mọi hệ thống.
8. **Điều kiện đạt:** đúng người nhận, ACK bằng lời/hệ thống, thời gian và trace, mở được kênh phối hợp.
9. **Điều kiện dừng:** alert khách hàng thật đang xảy ra, người tham gia bận ứng phó, rò rỉ dữ liệu, nguy cơ page nhầm hoặc lỗi vượt phạm vi.
10. **Nơi lưu bằng chứng:** nhật ký diễn tập có phân quyền, ticket sửa và người chịu trách nhiệm.

### 8.2. Ví dụ hợp đồng kiểm thử

~~~yaml
# PSEUDO-DATA: ví dụ kế hoạch diễn tập, không phải cú pháp cấu hình công cụ.
exercise_id: "DRILL-CALLPATH-009"
service_id: payment-api
environment: simulated
scope: "paging provider primary unavailable"
time_zone: Asia/Ho_Chi_Minh
participants:
  initiator_role: incident-intake-exercise
  primary_role: core-payment-primary-test
  backup_role: core-payment-backup-test
  observer_role: reliability-facilitator
expected:
  primary_path_unavailable_detected: true
  independent_fallback_activated: true
  backup_contact_resolved_from_approved_roster: true
  qualified_responder_voice_ack: true
  incident_bridge_secondary_available: true
  timeline_recorded_without_sensitive_contacts: true
safety:
  use_test_labels: true
  no_customer_impact: true
  no_unsolicited_pages: true
  abort_on_real_sev1: true
  avoid_disabling_production_provider: true
evidence:
  record_start_and_ack_with_timezone: true
  record_delivery_vs_human_ack_separately: true
  record_route_version_and_failure_injected: true
  create_corrective_ticket_on_failure: true
~~~

Các tên trong YAML là giả định. Khi công cụ có sandbox thật, sử dụng môi trường đó. Khi test liên quan hệ thống chính, cần quyền phê duyệt và thiết kế để **không làm mất đường phản hồi incident thực**.

### 8.3. Bước preflight

- [ ] Danh sách người tham gia và mức được phép gọi đã được xác nhận.
- [ ] Kiểm tra lịch hiện tại/giờ giao ca; không đè lên Sev1/Sev2 đang xử lý.
- [ ] Kênh chính và kênh dự phòng có kết quả kiểm tra quyền truy cập.
- [ ] Người kích hoạt biết cách mở roster/call tree **khi provider A và SSO A không hoạt động** theo kịch bản.
- [ ] Người quan sát có đồng hồ thống nhất, mẫu log và điều kiện dừng.
- [ ] Đã thống nhất câu mở đầu “DIỄN TẬP – KHÔNG CÓ SỰ CỐ THẬT”.
- [ ] Có phương án xử lý nếu bài thử vô tình tạo thông báo thật hoặc kênh chính bị gián đoạn.

## 9. Quy trình kiểm tra end-to-end

### 9.1. Giai đoạn A – Kiểm tra định tuyến theo lịch

Đặt các mốc thử ở **trước, đúng và sau ranh giới giao ca**, kiểm tra primary/backup được hệ thống phân giải có đúng người không. Mọi override, nghỉ phép, timezone, thay đổi owner và ca đặc biệt đều cần phản ánh.

**Điều kiện đạt:** không có ca trống, không dùng một người làm primary lẫn backup ngoài cơ chế đã duyệt, người được chọn có kênh liên hệ hợp lệ.

### 9.2. Giai đoạn B – Test đường chính

Tạo một notification thử có nhãn rõ trong phạm vi được phép. Theo dõi:

1. Event được alert router chấp nhận và chọn đúng service/team.
2. Resolver chọn đúng người có hiệu lực.
3. Paging provider nhận yêu cầu, phát notification qua kênh dự kiến.
4. Thiết bị/tài khoản của responder được xác minh đã nhận **trong điều kiện test**.
5. Người nhận ACK bằng cách chính thức và báo có thể bắt đầu triage.
6. Audit lưu được ID, thời điểm, rule và người nhận.

Nếu một bước lỗi, **đánh dấu fail ở đúng bước đó**, không làm mờ thành “đã test paging”.

### 9.3. Giai đoạn C – Test no-ACK và backup

Trong bài diễn tập được thiết kế để primary **không ACK**, người quan sát kiểm tra hệ thống gọi backup theo ngưỡng. Không reset timer vì một lần gửi lại. Backup xác nhận nhận qua kênh thử và có một người sở hữu phản hồi ban đầu.

Tại ranh giới ACK đến muộn, phải ghi cả việc backup đã được page và việc primary có mặt lại; người điều phối phân vai rõ, tránh hai responder cùng chạy thao tác production.

### 9.4. Giai đoạn D – Test provider outage và kênh độc lập

**Không tắt thật provider A trong production.** Có thể mô phỏng failure ở tầng điều khiển/sandbox hoặc tabletop:

- Tuyên bố “provider A không dùng được”, cấm dùng kênh phụ thuộc A trong kịch bản.
- Người kích hoạt dùng nguồn roster dự phòng đã được duyệt, không tra lại provider A.
- Gọi người dự phòng bằng kênh B theo chính sách test.
- Người nhận xác nhận **bằng read-back**: incident ID, vai trò, bước đầu và thời điểm cập nhật.
- Chuyển sang bridge dự phòng; observer đánh giá các thành phần chung có thật sự được loại bỏ chưa.
- Ghi timeline tạm, thời gian kích hoạt, thời gian đến ACK, lỗi và cách khắc phục.

**Điều kiện đạt:** kịch bản chứng minh có một đường từ **phát hiện lỗi của đường chính** đến **responder thực sự nhận trách nhiệm**. Một cuộc gọi thử thành công từ máy của người quản lý, nhưng không ai biết khi nào phải gọi, **chưa đủ**.

### 9.5. Giai đoạn E – Kiểm tra hòa giải sau khi hệ thống chính phục hồi

- Ghi nhận các lần page thủ công, người ACK và nhiệm vụ được giao.
- Đối chiếu event ID với alert/incident chính, không tạo incident trùng cho cùng tác động.
- Xác định owner duy nhất hoặc phân vai rõ cho các đầu việc đang mở.
- Không phát lại hàng loạt page cũ mà không kiểm soát dedup và mức độ còn tác động.
- Khôi phục lịch, policy, cầu hội thoại và bộ giám sát chính; kiểm tra bằng event thử.
- Lưu thời điểm outage, thời điểm fallback hoạt động, mốc phục hồi và ticket sửa.
- Chỉ đóng bài thử khi cả **đường liên lạc** lẫn **bản ghi trách nhiệm** đã được xác minh.

## 10. Bộ kịch bản kiểm tra bắt buộc theo failure mode

| ID | Tình huống kiểm thử | Kỳ vọng có thể quan sát |
| --- | --- | --- |
| **CP01** | Sự kiện thử khẩn cấp ở giờ trực bình thường | Đúng primary theo schedule, ACK hợp lệ, có audit |
| **CP02** | Primary không ACK | Backup được gọi đúng policy, người nhận nhiệm vụ rõ |
| **CP03** | Cả primary và backup không ACK | Tuyến cuối được kích hoạt; tình trạng chưa có responder không bị che |
| **CP04** | Push bị chặn trên thiết bị primary | Kênh khác/backup hoạt động, có ACK của người thật |
| **CP05** | API paging provider A không khả dụng (giả lập) | Phát hiện lỗi và kích hoạt kênh độc lập |
| **CP06** | Provider A báo gửi thành công nhưng không có ACK | Escalation không dừng vì `sent` hay `delivered` |
| **CP07** | SSO/MFA chính không truy cập được | Có thủ tục liên lạc/ghi ACK đã phê duyệt, không chia sẻ credential |
| **CP08** | Không truy vấn được schedule | Roster/fallback có phiên bản và người đủ năng lực, không dùng tên cũ |
| **CP09** | Call tree phụ thuộc cùng provider lỗi | Test phát hiện điểm lỗi chung, **không** tính là fallback độc lập đạt |
| **CP10** | Nhà mạng/thiết bị của primary mất liên lạc | Có người/kênh khác đủ độc lập theo kịch bản |
| **CP11** | Người trực đổi ca giữa bài test | Event mới đến người mới; incident đang xử lý giữ owner theo bàn giao |
| **CP12** | Người trong roster đã rời nhóm | Không gọi người đó; sửa roster và xác minh nguồn liên hệ |
| **CP13** | ACK đến đúng lúc page backup | Log có cả sự kiện, công bố người chịu trách nhiệm, không thao tác trùng |
| **CP14** | Provider khôi phục và phát lại event cũ | Dedup/reconciliation, không tạo nhiều incident sai |
| **CP15** | Chat/bridge chính cũng ngừng hoạt động | Bridge/kênh tạm hoạt động, người điều phối rõ |
| **CP16** | Có Sev1 thật trong khi đang diễn tập | Dừng diễn tập, ưu tiên ứng phó thật, không nhầm message |
| **CP17** | Hai Sev1 đồng thời và nhân lực hạn chế | IC/backup phân phối nguồn lực, không bỏ alert mới |
| **CP18** | Kênh dự phòng có số liên hệ nhạy cảm | Người được phép truy cập đúng, không lộ dữ liệu trong log test |
| **CP19** | Kích hoạt dự phòng khi nguồn giám sát chính chết | Có tín hiệu/đầu mối độc lập phát hiện và gọi đúng người |
| **CP20** | Người nhận kênh B ACK nhưng thiếu quyền triage | Functional escalation được kích hoạt; không coi bài thử end-to-end đầy đủ |
| **CP21** | Danh bạ offline không mở được khi SSO lỗi | Phát hiện thất bại; yêu cầu phương án emergency access khác đã duyệt |
| **CP22** | Có silence một alert nhưng tín hiệu mới critical xuất hiện | Không làm mất đường huy động theo policy; kiểm tra tác động thật |
| **CP23** | Kênh gọi thoại báo đổ chuông nhưng không ai trả lời | Chưa có ACK; đi tiếp backup/tuyến cuối |
| **CP24** | Failover route đúng nhưng audit không lưu được | Bài test đánh dấu thiếu bằng chứng; dùng sổ tạm và sửa logging |
| **CP25** | Người trực chỉ có một điện thoại và hai ứng dụng | Đánh giá rõ mức dự phòng hạn chế; thêm fallback nhân sự/kênh nếu cần |

**Kết quả “không đạt” là dữ liệu có ích**, không phải lý do che giấu. Mỗi case thiếu năng lực/fallback cần owner sửa, mức độ rủi ro, thời hạn và kết quả test lại. Không gọi “pass” khi bài thử bỏ qua thành phần đang được tuyên bố là dự phòng.

## 11. Mẫu runbook kích hoạt đường dự phòng

Một runbook trực vận hành nên có **đường vào ngắn**, dùng được ngay khi thiếu mạng hoặc thiếu thời gian. Mẫu dưới là cấu trúc tham khảo; thông tin liên hệ thực tế cần nằm trong hệ thống có quyền hạn.

~~~markdown
# Emergency call-path fallback — <service / policy>

## 1. Khi nào kích hoạt?
- Dịch vụ / môi trường và điều kiện severity:
- Tín hiệu provider/alert router/schedule/SSO không khả dụng:
- Người có quyền kích hoạt:
- Kênh ghi tình trạng khẩn cấp khi incident system lỗi:

## 2. Cách lấy roster liên hệ được phê duyệt
- Nguồn chính thức:
- Nguồn emergency access khi nguồn chính không sẵn:
- Người chịu trách nhiệm cập nhật / thời điểm kiểm tra gần nhất:
- Cách xác minh roster không quá hạn:
- Không sao chép số cá nhân / token vào đây.

## 3. Thứ tự liên hệ
| Bước | Vai trò | Kênh độc lập | Hạn xác nhận | Nếu không phản hồi |
| --- | --- | --- | --- | --- |
| 1 | Primary có hiệu lực | <kênh được duyệt> | <theo policy> | Gọi backup |
| 2 | Backup có hiệu lực | <kênh được duyệt> | <theo policy> | Gọi tuyến cuối |
| 3 | Incident intake/last resort | <kênh được duyệt> | <theo policy> | Báo critical unowned và tiếp tục khẩn cấp |

## 4. ACK / read-back
- Người nhận, vai trò, service, incident ID:
- Nhiệm vụ và người sở hữu tác động:
- Mốc cập nhật, kênh trao đổi:
- Thời điểm nhận trách nhiệm theo timezone:
- Ghi ở đâu khi hệ thống chính lỗi:

## 5. Điều phối
- Kích hoạt IC theo severity:
- Cầu thoại/kênh hội thoại dự phòng:
- Chuyên gia theo dependency và cách chuyển cấp:
- Quy tắc không thực hiện thay đổi production khi chưa có quyền:
- Người phụ trách truyền thông và scribe:

## 6. Trở về trạng thái bình thường
- Điều kiện chứng minh paging chính phục hồi:
- Cách đồng bộ ACK/timeline, loại trùng:
- Kiểm tra schedule/policy và test event:
- Người phê duyệt tắt fallback, mốc đóng:
- Ticket cập nhật runbook/danh bạ/kênh:
~~~

### 11.1. Mẫu lệnh điều phối trong buổi diễn tập

> **DIỄN TẬP – không có sự cố thật.** Giả lập provider paging chính không hoạt động từ 14:00 ICT. Người kích hoạt dùng roster dự phòng đã duyệt và liên hệ backup qua kênh B. Người nhận xác nhận bằng lời: “Tôi đã nhận nhiệm vụ responder cho sự kiện DRILL-CALLPATH-009, đang sẵn sàng mở dashboard thử nghiệm và sẽ cập nhật lúc 14:10”. Người quan sát ghi thời điểm, kênh, sự xác nhận và điểm phụ thuộc thất bại.

Một runbook dài khó đọc dưới áp lực nên có phần **quick-start 5–8 bước** ở đầu hoặc liên kết rõ tới quy trình kích hoạt khẩn cấp. Các trường chi tiết phục vụ người điều phối và hậu sự cố, không được che khuất bước hành động đầu tiên.

## 12. Quan sát và phát hiện hỏng đường gọi

Nếu **không ai biết đường gọi đang hỏng**, một kênh dự phòng dù hoạt động tốt vẫn không được kích hoạt. Đây là vấn đề quan sát chính hệ thống ứng phó.

### 12.1. Tín hiệu giám sát cần có

| Tín hiệu | Ý nghĩa | Cách phản ứng |
| --- | --- | --- |
| **Paging API errors** | Provider trả lỗi xác thực, lỗi 5xx hoặc không thể gửi | Xác minh phạm vi, dùng fallback nếu alert critical bị ảnh hưởng |
| **Queue delivery lag** | Notification tích tụ hoặc trễ nhiều bất thường | Kiểm tra router, provider và liên hệ tuyến độc lập |
| **Unacknowledged critical** | Alert quan trọng chưa có người ACK | Gọi backup/tuyến cuối, xác minh thực sự có người nhận |
| **Schedule coverage gap** | Lịch không có primary/backup hợp lệ trong giờ hỗ trợ | Chỉ định người nhận tạm và sửa lịch |
| **Unexpected fallback volume** | Nhiều event vào tuyến fallback | Điều tra metadata, owner, provider, tích hợp |
| **Contact test failing** | Kênh push/voice/SMS của responder không hoạt động | Chuyển người/kênh, sửa profile và thử lại |
| **Dead-man / heartbeat missing** | Thành phần giám sát không phát tín hiệu định kỳ đúng mong đợi | Điều tra xem monitoring/routing có bị mù hay không |
| **Independent canary missed** | Test đầu cuối định kỳ không nhận ACK hợp lệ trong điều kiện đã định | Xem đây là lỗi của đường ứng phó; kích hoạt khắc phục phù hợp |
| **Fallback roster stale** | Danh bạ chưa được xác minh hoặc có người rời đội | Bảo trì roster, kiểm tra emergency access |

**Không phát cảnh báo “paging provider hỏng” chỉ qua chính paging provider đó.** Một phương án có thể dùng **giám sát độc lập với các phụ thuộc quan trọng**, có đầu mối nhận được bằng đường khác. Khi chưa có hệ thống độc lập hoàn chỉnh, cần ghi rủi ro còn lại và xây dựng quy trình báo thủ công từ vận hành/support.

### 12.2. Phân biệt độ trễ phát hiện và độ trễ gọi

Để không che một điểm lỗi:

~~~text
T_detect_alert       = lúc nguồn giám sát tạo alert
T_route              = lúc router chọn đội/lịch
T_first_page_attempt = lúc thử gửi notification đầu tiên
T_primary_ack        = lúc primary ACK hợp lệ (nếu có)
T_fallback_trigger   = lúc xác nhận cần kênh dự phòng
T_fallback_ack       = lúc responder xác nhận nhận qua fallback

Alert-to-human-ACK   = T_ACK_hợp_lệ_đầu_tiên - T_detect_alert
Fallback-activation  = T_fallback_trigger - T_first_page_attempt
Fallback-to-ACK      = T_fallback_ack - T_fallback_trigger
~~~

Đây là tên mốc **minh họa**, không phải bộ chuẩn chung. Khi không có ACK, **không gán thời gian bằng 0**; phải báo riêng tỷ lệ unowned/no-ACK hoặc thời gian chờ bị kiểm duyệt. Với kịch bản nguồn alert chết, cần đo từ mốc **tín hiệu kiểm thử/gián đoạn được phát hiện bởi nguồn độc lập**, không giả định alert chính tồn tại.

## 13. Bằng chứng, audit và tiêu chí đạt

### 13.1. Bản ghi kiểm thử tối thiểu

| Trường | Nội dung |
| --- | --- |
| **Exercise ID / incident ID** | Một định danh xuyên toàn bộ các kênh |
| **Phạm vi và giả định lỗi** | Dịch vụ, severity giả lập, thành phần bị coi là ngừng hoạt động |
| **Phiên bản rule/lịch/roster** | Các nguồn được sử dụng để xác định người gọi |
| **Timestamp có timezone** | Bắt đầu, phát hiện lỗi, gọi primary, backup, kích hoạt fallback, ACK, kết thúc |
| **Kênh và failure domain** | Nhà cung cấp/thành phần dùng chung theo mức đủ để đánh giá độc lập |
| **Delivery và ACK tách biệt** | Kết quả gửi, giao, người xác nhận, cách xác nhận |
| **Nguồn lực/đầu việc** | Người/đội giữ ownership, IC/SME nếu cần |
| **Safety checks** | Không tác động người dùng, không gọi nhầm ngoài phạm vi, không lộ thông tin |
| **Kết quả** | PASS / FAIL / BLOCKED kèm lý do và tiêu chí khách quan |
| **Follow-up** | Ticket, owner sửa, hạn, lần test lại và kết quả |

Không nên lưu số điện thoại hoặc bản ghi cuộc gọi chứa dữ liệu cá nhân nhạy cảm rộng rãi để “làm bằng chứng”. Hãy lưu **định danh vai trò, ID sự kiện, dấu thời gian, kênh và xác nhận đã được kiểm toán** theo chính sách.

### 13.2. Đánh giá kết quả theo cấp độ

- **PASS end-to-end:** đúng alert thử → đúng responder → người thật ACK → có thể bắt đầu quy trình, trong các điều kiện bài thử mô tả; timeline và safety đầy đủ.
- **PASS fallback theo kịch bản:** đường chính được mô phỏng thất bại, cơ chế phát hiện/kích hoạt thay thế hoạt động, kênh B đưa sự kiện tới người thật, có ACK và điều phối; không dùng chung điểm lỗi đang kiểm tra.
- **PARTIAL:** tuyến được mở nhưng chưa có ACK, hoặc đã có ACK mà chỉ có thể xem tin nhắn, không thể triage; nêu rõ phần đã và chưa đạt.
- **FAIL:** không có responder, không mở được roster, gọi sai người, vượt giới hạn an toàn hoặc thiếu kênh thay thế trong kịch bản đã cam kết.
- **BLOCKED:** bài thử phải dừng vì Sev1 thật, người không đồng ý tham gia hoặc điều kiện an toàn không thỏa. Không tự chuyển BLOCKED thành PASS.

Báo cáo đúng sự thật quan trọng hơn báo cáo đạt tỷ lệ cao. Bài thử có kết quả một phần là cơ sở để điều chỉnh kiến trúc dự phòng và diễn tập lại.

## 14. Case study: provider paging hỏng đồng thời SSO lỗi

**Bối cảnh giả định:** Payment API production đang có biểu hiện tăng lỗi thanh toán. Trong cùng khoảng thời gian, provider paging A không xử lý API request, còn hệ thống đăng nhập SSO của tổ chức cũng gián đoạn. Đội có roster khẩn cấp được duy trì theo cơ chế truy cập đã duyệt, kênh liên hệ B và incident bridge độc lập với workspace chính.

### 14.1. Dòng thời gian minh họa

| Mốc giờ ICT | Sự kiện | Điều gì phải được xác minh |
| --- | --- | --- |
| **02:10** | Synthetic check độc lập ghi nhận tỷ lệ giao dịch thành công giảm mạnh | Tín hiệu đến được đầu mối intake khi alert router/paging chính không hoạt động |
| **02:11** | Health check độc lập báo API paging A không khả dụng | Không chờ retry vô hạn trên provider A |
| **02:12** | Người kích hoạt xác nhận áp dụng emergency protocol | Có người chịu trách nhiệm bắt đầu call tree |
| **02:13** | Truy cập roster dự phòng bằng thủ tục đã duyệt, không cần SSO đang lỗi | Roster cập nhật, đúng primary/backup và quyền truy cập |
| **02:14** | Primary chưa liên hệ được qua tuyến dự phòng | Ghi sự kiện không ACK và chuyển cấp đúng policy |
| **02:16** | Backup nhận cuộc gọi từ kênh B, read-back sự kiện và xác nhận làm responder | Đây là **ACK bằng người thật**; ownership được ghi |
| **02:18** | Backup vào bridge B, đánh giá SLI và tác động | Có thể bắt đầu triage dù chat/pager chính lỗi |
| **02:20** | Xác minh Sev1; gọi IC và SME theo kênh khả dụng | IC nhận trách nhiệm điều phối, vai trò kỹ thuật rõ |
| **02:29** | Phương án giảm thiểu được duyệt bắt đầu giảm lỗi | Tiếp tục theo dõi SLI, dữ liệu, backlog và rủi ro |
| **02:45** | Paging A có tín hiệu phục hồi nhưng SSO vẫn chưa ổn định | Chưa vội bỏ fallback nếu không kiểm tra lại |
| **03:05** | Pager/SSO đạt điều kiện khôi phục đã định, event test đi hết đường | Đối soát timeline, owner, retry và thông báo trước khi tắt fallback |

**Tất cả thời gian, tên hệ thống và hiệu quả giảm thiểu là dữ liệu giả định.** Mục tiêu case study là năng lực **tiếp nhận và phối hợp ứng phó**; nó không bảo đảm mọi sự cố dịch vụ sẽ được khôi phục trong khoảng thời gian đó.

### 14.2. Các điểm quyết định cần đánh giá

**Điểm 1 – Nếu synthetic check cũng phụ thuộc vùng đang lỗi?** Cần một nguồn nhận biết khác hoặc quy trình báo thủ công được phê duyệt. Bài kiểm tra phải xác định liệu có thật sự tồn tại **kênh phát hiện** độc lập hay không.

**Điểm 2 – Nếu roster offline mở được nhưng đã cũ?** Không được kết luận pass. Cần tuyến intake/đầu mối cuối có danh sách cập nhật, bảo trì roster và xác định cơ chế cập nhật khi đổi ca. Roster không phù hợp có thể tệ hơn không có vì tạo cảm giác an toàn giả.

**Điểm 3 – Nếu backup nghe máy nhưng không đủ quyền production?** Đã có ACK ban đầu nhưng chưa đủ năng lực xử lý. Backup phải gọi người có quyền/SME đúng policy, giữ trách nhiệm theo dõi, không mượn tài khoản.

**Điểm 4 – Nếu provider A phục hồi và gửi lại các page cũ?** IC/tuyến điều phối xác định một incident/owner chính, đánh dấu những event trùng và kiểm tra alert nào vẫn còn tác động. Không để replay tạo hàng chục responder tự thực hiện thay đổi.

**Điểm 5 – Nếu SSO vẫn hỏng nhưng paging báo đã khỏe?** Đường chính chưa chắc đủ **ACK và incident response**. Có thể giữ fallback cho đến khi cả khả năng đăng nhập, phân giải lịch, gửi thông báo và xác nhận người nhận đạt điều kiện.

## 15. Khôi phục và chuyển ngược từ fallback về đường chính

**Chuyển ngược (failback)** không phải chỉ bật một công tắc. Nếu khôi phục quá sớm, một incident đang xử lý có thể mất người nhận hoặc timeline bị chia thành hai nơi.

### 15.1. Điều kiện failback nên được xác minh

- Provider chính có thông tin khôi phục và test độc lập xác nhận API/notification hoạt động.
- Routing policy và lịch primary/backup hiện hành được phân giải chính xác.
- Contact methods của người trực thực sự nhận được test notification và ACK theo điều kiện đã duyệt.
- SSO/MFA và quyền mở incident/runbook đáp ứng nhu cầu tối thiểu; nếu không, fallback vẫn có thể cần duy trì.
- Alert queue/retry được kiểm soát để tránh page trùng/đánh thức người sai.
- Incident đang mở có IC, responder, chuyên gia và nhịp truyền thông thống nhất.
- Nhật ký khẩn cấp đã được **đối soát**, không làm sai thời điểm xảy ra sự kiện.
- Người được ủy quyền công bố thời điểm **ngừng fallback**, ai giám sát khoảng đầu và điều kiện bật lại nếu lỗi tái diễn.

### 15.2. Nguyên tắc khôi phục audit

Ghi phân biệt:

1. **Thời gian sự kiện thực tế** (theo đồng hồ của người gọi/observer).
2. **Thời gian được nhập lại** vào hệ thống sau khi công cụ hồi phục.
3. **Nguồn xác minh** ACK thủ công và người thực hiện nhập.
4. **Trạng thái còn mở** và các thay đổi được thực hiện trong giai đoạn fallback.

Không thay sự kiện thủ công thành “ACK qua ứng dụng lúc 02:16” nếu thực tế ứng dụng không hoạt động. Kết quả postmortem cần thấy **những gì hệ thống không làm được** để sửa nguyên nhân.

## 16. Tần suất bảo trì và đo chất lượng

### 16.1. Khi nào cần kiểm tra lại?

Không có một tần suất phù hợp cho mọi tổ chức. Hãy chọn theo **rủi ro, mức độ tác động và tốc độ thay đổi**:

- Khi thêm/bỏ người trong rotation hoặc đổi đầu mối tuyến cuối.
- Khi đổi số liên hệ, thiết bị, SSO, provider hoặc kênh dự phòng.
- Khi chuyển owner dịch vụ hoặc thay policy Sev1/Sev2.
- Trước đợt phát hành trọng yếu, cao điểm kinh doanh hoặc diễn tập incident lớn.
- Sau một lỗi no-ACK, misroute, provider outage hoặc kết quả bài thử thất bại.
- Trong chu kỳ diễn tập định kỳ đã được tổ chức phê duyệt, phân bổ để không tạo tải trực quá mức.

Với đường critical, kiểm tra cấu hình thường xuyên có thể hợp lý; **test gọi thật** nên được tổ chức có kiểm soát và không làm người trực mất ngủ vì diễn tập không cần thiết.

### 16.2. Chỉ số minh họa

| Chỉ số | Ý nghĩa | Cách diễn giải |
| --- | --- | --- |
| **Primary path success** | Tỷ lệ bài thử thuộc phạm vi có ACK qua đường chính | Không đại diện fallback khi provider lỗi |
| **Fallback activation success** | Tỷ lệ kịch bản cần fallback đã kích hoạt được nó | Phải xét cả lỗi không ai phát hiện provider hỏng |
| **Fallback-to-human-ACK latency** | Thời gian từ kích hoạt fallback tới người thật xác nhận | Tách khỏi thời gian phát hiện lỗi và định tuyến |
| **Unowned critical duration** | Thời gian alert critical không có responder hợp lệ | Chỉ số rủi ro cao; không giấu các trường hợp không bao giờ ACK |
| **Independent-path coverage** | Tỷ lệ dịch vụ critical có đường thử đạt cho failure mode đã định | Ghi rõ kịch bản; không tuyên bố độc lập tuyệt đối |
| **Stale contact/roster rate** | Tỷ lệ liên hệ lỗi thời/tuyến không có người hợp lệ | Cần cải thiện quy trình đổi ca/offboarding |
| **Call tree hop success** | Tỷ lệ các bước liên hệ dẫn đến xác nhận nhiệm vụ đúng | Xem xét ngưỡng và số bước quá nhiều |
| **Exercise pass by failure mode** | Tỷ lệ bài test đạt trên từng dạng lỗi | Báo riêng provider, SSO, schedule, thiết bị, network |
| **Audit completeness** | Tỷ lệ bài thử có đủ ID, timestamp, ACK, route, owner | Audit thiếu làm khó điều tra và cải tiến |
| **Corrective-action closure** | Việc sửa sau bài test có bằng chứng test lại đạt | Đóng ticket chưa chắc đã hết rủi ro |

~~~text
Fallback activation success (%) =
    Số kịch bản cần fallback mà hệ thống/người trực kích hoạt đúng
    ------------------------------------------------------------- × 100
               Tổng số kịch bản cần fallback đã kiểm tra

End-to-end human ACK success (%) =
    Số bài thử hợp lệ tới được responder đủ điều kiện và có ACK
    ---------------------------------------------------------- × 100
                   Tổng số bài thử hợp lệ
~~~

**Mẫu số phải minh bạch.** Nếu chỉ test khi provider khỏe, tỷ lệ pass 100% không chứng minh đường dự phòng. Khi báo cáo TTA, những alert không ACK phải có thống kê riêng; không loại khỏi kết quả mà không nói rõ.

### 16.3. Postmortem không đổ lỗi

Nếu một sự cố bị chậm vì không liên hệ được người trực, nên phân tích:

- Đường hỏng ở đoạn nào: phát hiện, routing, schedule, provider, carrier, thiết bị, identity hay ACK?
- Tuyến dự phòng có chung điểm lỗi với tuyến chính không?
- Ai có trách nhiệm kích hoạt và có biết điều kiện kích hoạt không?
- Roster còn cập nhật, có mở được khi công cụ danh tính lỗi không?
- Primary/backup có sẵn sàng, đủ quyền và không bị quá tải không?
- Điều kiện để thử, chấp nhận và đo ACK có rõ ràng không?
- Phải dùng kênh dự phòng bao lâu và failback có tạo sự kiện trùng không?
- Bài test hoặc tín hiệu quan sát nào có thể phát hiện lỗi trước sự cố thật?
- Hành động sửa có người sở hữu, mốc hoàn tất và tiêu chí **kiểm thử lại** không?

Mục đích là **cải tiến kiến trúc liên lạc, quy trình trực, khả năng quan sát và runbook**, không đổ lỗi cho người gặp lỗi thiết bị hoặc người không nhận thông báo do hệ thống.

## 17. Bài thực hành: thiết kế hai tuyến dự phòng

### 17.1. Đề bài

Đội Core Payment trực Payment API production 24×7. Primary là An, backup là Chi. Hệ thống:

- Monitoring và alert router tạo page qua **provider A**.
- Provider A được cấu hình gửi **push rồi SMS**; cả hai phụ thuộc cùng API A.
- Lịch trực nằm trong provider A; một bản snapshot roster được lưu trong cloud drive yêu cầu **SSO chung**.
- Người trực dùng một điện thoại cho cả push/SMS.
- Incident bridge chính nằm trên cùng hệ thống SSO.
- Có đầu mối incident intake riêng với kênh liên hệ B, nhưng chưa có quy trình kích hoạt tự động/tài liệu rõ.
- Đội cần chuẩn bị cho kịch bản **provider A và SSO cùng lỗi** trong giờ cao điểm.

### 17.2. Câu hỏi

1. Trong mô hình trên, **push và SMS có thực sự dự phòng lỗi provider A không**? Vì sao?
2. Bản roster trên cloud drive có dùng được khi SSO lỗi không?
3. Đầu mối nào phải phát hiện provider A bị lỗi và **kích hoạt kênh B**? Nếu monitoring chính cũng lỗi thì sao?
4. Cần những vai trò nào trong call tree để chắc chắn không bỏ alert critical?
5. Nếu An không nghe máy nhưng Chi xác nhận nhận bằng cuộc gọi, phải lưu bằng chứng gì?
6. Nếu Chi không có quyền xem log production, sự kiện đã “hoàn tất ứng phó” chưa?
7. Làm sao thử độc lập của kênh B mà **không làm gián đoạn provider A ở production**?
8. Khi provider A phục hồi và gửi lại 20 page, làm sao tránh mở lại cùng một incident?
9. Nêu ba tiêu chí PASS và hai trường hợp FAIL của diễn tập này.
10. Tạo một checklist cập nhật roster, emergency access và runbook sau bài test.

### 17.3. Gợi ý đáp án

**1.** Không. Push và SMS có thể bù lỗi của ứng dụng push hoặc mạng của một thiết bị, nhưng cùng phụ thuộc API provider A nên không chứng minh được khả năng phản hồi khi A lỗi.

**2.** Không chắc; nếu phải đăng nhập qua SSO đang lỗi thì không thể dựa vào bản này. Cần phương án truy cập khẩn cấp/roster đã phê duyệt có khả năng hoạt động trong điều kiện SSO chính mất.

**3.** Đầu mối intake hoặc hệ thống giám sát **độc lập** phải có trách nhiệm phát hiện và kích hoạt. Nếu nguồn giám sát cùng failure domain, cần synthetic check ở nơi khác hoặc quy trình báo thủ công được chấp thuận.

**4.** Người kích hoạt, primary/backup có hiệu lực, tuyến cuối, IC/incident intake khi cần và SME theo tác động; mỗi bước có ngưỡng và xác nhận. Không cần đưa tất cả vào cuộc gọi đầu tiên nếu chưa đạt điều kiện.

**5.** Lưu event ID, giờ có timezone, người gọi/nhận theo định danh vai trò, kênh B, xác nhận read-back, nhiệm vụ Chi nhận, nơi ghi timeline tạm và mốc cập nhật.

**6.** Chưa. Có ACK ban đầu nhưng vẫn phải **functional escalation** tới người đủ quyền và duy trì ownership, đồng thời đánh giá khả năng triage.

**7.** Dùng sandbox hoặc tabletop với giả định A unavailable; yêu cầu người kích hoạt không dùng bất cứ công cụ nào phụ thuộc A; dùng kênh B đến responder tham gia thử, ghi kết quả và xem xét các dependency chung.

**8.** Reconcile event ID với incident đang mở, dùng dedup và cập nhật timeline; IC công bố chủ sở hữu, không để notification replay tạo nhiều luồng thay đổi.

**9.** Ví dụ PASS: phát hiện được lỗi A, truy cập được roster độc lập, người thật ACK và mở bridge B. FAIL: roster không mở được vì SSO; hoặc đã gọi nhưng không ai xác nhận nhận trách nhiệm.

**10.** Có owner roster, thời hạn rà soát, kiểm tra emergency access theo policy, khả năng liên hệ đầu mối B, runbook kích hoạt ngắn gọn và ticket khắc phục các điểm chung phát hiện.

### 17.4. Tiêu chí đánh giá

Bài thực hành đạt yêu cầu khi người học chứng minh **không nhầm “nhiều kênh” với “nhiều failure domain”**, giải thích ai phát hiện và kích hoạt fallback, đưa được một alert thử tới **người thật đủ điều kiện nhận nhiệm vụ**, giữ bảo mật thông tin liên hệ, có bằng chứng và cách hòa giải sau outage. Không cần biết số điện thoại cá nhân hay dùng hệ thống sản xuất thật để trả lời.

## 18. Checklist trước khi công nhận một đường khẩn cấp là sẵn sàng

### Kiến trúc và coverage

- [ ] Đã vẽ chuỗi phát hiện → routing → schedule → provider → thiết bị → ACK → responder.
- [ ] Đã nhận diện failure domain chung: provider, network, DNS, SSO, schedule, thiết bị, con người và bridge.
- [ ] Có primary/backup/tuyến cuối với người đủ năng lực và quyền trong giờ cam kết.
- [ ] Có cách phát hiện **đường chính hỏng** đủ độc lập để kích hoạt fallback.
- [ ] Đường dự phòng phục vụ được **đúng kịch bản lỗi đã cam kết**; giới hạn được ghi rõ.

### Call tree và bảo mật

- [ ] Call tree có người kích hoạt, thứ tự liên hệ, hạn xác nhận và bước tiếp nếu không ACK.
- [ ] Có thủ tục emergency access hợp lệ vào roster; đã thử khi SSO chính được coi là không hoạt động.
- [ ] Danh bạ có owner, phiên bản, lịch cập nhật, cơ chế offboarding.
- [ ] Không lưu số điện thoại cá nhân, OTP, token hoặc mật khẩu ở kênh không được phép.
- [ ] Manual ACK có định danh, timestamp, read-back và nơi ghi log tạm.
- [ ] Có incident bridge thay thế và vai trò IC/communications rõ khi sự cố nghiêm trọng.

### Diễn tập và bằng chứng

- [ ] Đã thử cấu hình lịch/route và kiểm thử end-to-end với event có nhãn TEST.
- [ ] Đã thử no-ACK, provider outage giả lập, SSO lỗi, roster lỗi, lịch trống và ACK đến trễ.
- [ ] Không gây mất kênh ứng phó production hoặc làm phiền người không tham gia khi chưa được phép.
- [ ] Kết quả phân biệt sent/delivered/human ACK; có PASS/FAIL/BLOCKED theo điều kiện quan sát.
- [ ] Có ID, policy/roster version, mốc thời gian và người nhận trách nhiệm.
- [ ] Bài test thất bại có ticket, owner sửa và kế hoạch thử lại.

### Phục hồi và cải tiến

- [ ] Có điều kiện chuyển ngược từ fallback sang đường chính và test xác minh.
- [ ] Có quy trình đồng bộ ACK/timeline, dedup/replay, owner và nhiệm vụ đang mở.
- [ ] Theo dõi unowned critical, độ trễ fallback, chất lượng contact và tỷ lệ bài test đạt theo failure mode.
- [ ] Đã cập nhật runbook, lịch trực, routing, danh bạ và bài tập dựa trên phát hiện.
- [ ] Mọi phân tích hậu sự cố hướng vào nguyên nhân hệ thống và **postmortem không đổ lỗi**.

## Tổng kết

Một đường gọi khẩn cấp đáng tin cậy không được đánh giá bằng số lượng kênh hay lời hứa của nhà cung cấp, mà bằng **khả năng đưa thông tin tới đúng người thật, nhận xác nhận trách nhiệm và khởi động ứng phó ngay cả khi một thành phần quan trọng gặp lỗi**.

Để đạt điều đó, đội trực vận hành phải **vẽ và kiểm tra phụ thuộc, duy trì primary/backup và call tree, thiết kế kênh không chia sẻ điểm lỗi quan trọng, xác định ai kích hoạt fallback, diễn tập end-to-end an toàn, lưu ACK/timeline trung thực và kiểm tra khả năng failback**. Những bằng chứng này hỗ trợ Incident Command, chuyển cấp, truyền thông trong khủng hoảng và cải tiến runbook/postmortem, giúp giảm nguy cơ một sự cố nghiêm trọng bị bỏ mặc vì không ai nhận được lời gọi.
