# Trách nhiệm của security engineer

> **Chương:** Vai trò và trách nhiệm  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — tìm hiểu bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập đến thông báo minh bạch và quyền của chủ thể; áp dụng Privacy by Design, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.  
> **Đối tượng:** Security Engineer, AppSec, Cloud Security, IAM Engineer, Backend/Data Engineer, Product, Privacy/Legal, QA, SRE và người quản lý kỹ thuật.  
> **Đầu ra:** Một bản mô tả trách nhiệm có thể thực thi của Security Engineer: **xác định rủi ro → đề xuất kiểm soát → tích hợp vào kiến trúc → kiểm chứng → theo dõi và ứng phó**, với ranh giới rõ đối với các bên khác.

## 1. Security Engineer bảo vệ quyền riêng tư bằng cách nào?

Một nền tảng học trực tuyến thu email và tiến độ học để cung cấp tài khoản, tiếp tục bài học và gửi thông báo phù hợp. Đội Product muốn thử gợi ý khóa học, đội Data muốn đo tỷ lệ hoàn thành và nhà cung cấp email sẽ gửi thư cho người dùng. Security Engineer kiểm tra thấy ứng dụng có kết nối TLS, database mã hóa và đăng nhập bằng MFA cho quản trị viên.

Những biện pháp ấy hữu ích nhưng **chưa đủ để kết luận quyền riêng tư đã được bảo vệ**. Chúng không tự giải đáp:

- Có cần thu cả ngày sinh và địa chỉ nhà chỉ để hiển thị tiến độ học không?
- Event nào được phép gửi cho nhà cung cấp phân tích, với mục đích và bên nhận nào?
- Người dùng đã rút lại đồng ý cá nhân hóa thì batch job có tiếp tục tạo hồ sơ không?
- Nhân viên hỗ trợ có thể xem dữ liệu học tập của bất kỳ học viên nào chỉ vì có tài khoản Support không?
- Khi xóa tài khoản, dữ liệu còn ở kho phân tích, cache, log, nhà cung cấp và bản sao lưu không?

**Security Engineer** là người thiết kế, triển khai hoặc xác minh các biện pháp bảo vệ hệ thống và dữ liệu trước truy cập, sử dụng, thay đổi, tiết lộ, mất mát hoặc khôi phục không được phép. Trong lĩnh vực bảo vệ dữ liệu cá nhân, vai trò đó cần làm việc với Product, Data Owner, Privacy/Legal, SRE và các bên liên quan để **hiện thực hóa yêu cầu quyền riêng tư thành kiểm soát kỹ thuật có thể kiểm thử**.

Security Engineer **không tự mình là toàn bộ chức năng bảo vệ dữ liệu cá nhân**. Họ thường không có thẩm quyền đơn phương quyết định cơ sở pháp lý, mục đích kinh doanh, nội dung thông báo cho người dùng, ngoại lệ quyền xóa hoặc thời hạn lưu theo pháp luật. Nhưng họ phải có khả năng **phát hiện, nêu rủi ro và không lặng lẽ cho qua** khi thiết kế kỹ thuật mâu thuẫn với những quyết định đã được phê duyệt.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân định nhiệm vụ của Security Engineer với Privacy/Legal, Product, Data, SRE và đội vận hành quyền chủ thể.
2. Lập danh mục dữ liệu, tài sản, luồng truyền, trust boundary, tác nhân và rủi ro đối với cá nhân.
3. Thiết kế bảo vệ truy cập, mã hóa, bí mật hệ thống, mạng, API, log và chia sẻ với bên thứ ba theo nguyên tắc tối thiểu.
4. Hỗ trợ các yêu cầu về mục đích, consent, quyền của chủ thể, retention, xóa và đánh giá tác động bằng kiểm soát kỹ thuật.
5. Phát hiện, hạn chế và điều tra sự cố dữ liệu cá nhân với bằng chứng tối thiểu, có trách nhiệm.
6. Viết test case, security acceptance criteria, checklist và chỉ số đánh giá có thể bàn giao.

## 2. Bảo mật và quyền riêng tư liên quan nhưng không đồng nhất

**Bảo mật thông tin (security)** quan tâm tới tính bí mật, toàn vẹn, sẵn sàng và khả năng sử dụng tài nguyên theo quyền. **Quyền riêng tư (privacy/data protection)** còn đòi xử lý dữ liệu cá nhân trong phạm vi mục đích, điều kiện hợp lệ, mức cần thiết, minh bạch và quyền của chủ thể.

| Câu hỏi | Góc nhìn security | Góc nhìn privacy | Việc Security Engineer cần làm |
| --- | --- | --- | --- |
| Dữ liệu có bị bên trái phép đọc không? | Xác thực, phân quyền, mã hóa, giám sát | Tiết lộ trái phạm vi ảnh hưởng quyền cá nhân | Thiết kế và kiểm thử quyền truy cập, kiểm soát truy xuất |
| Thu những dữ liệu nào? | Giảm bề mặt tấn công | Tối thiểu hóa theo mục đích | Chỉ ra trường dư, hỗ trợ field allowlist và giảm sao chép |
| Có được dùng cho quảng cáo không? | Không chỉ là vấn đề kỹ thuật bảo mật | Cần đánh giá mục đích, điều kiện và lựa chọn | Tạo cổng kiểm tra policy; không tự xác định căn cứ pháp lý |
| Ai có thể gửi bản xuất? | Authorization và egress control | Kiểm soát chia sẻ và bên nhận | Kiểm soát tenant, scope, recipient và audit |
| Dữ liệu còn bao lâu? | Giảm rủi ro khi giữ lâu | Giới hạn lưu theo mục đích và nghĩa vụ | Hỗ trợ kiểm kê, xóa, luân chuyển và khôi phục an toàn |
| Người dùng yêu cầu xóa | Chống giả mạo, xóa nhầm và mất dữ liệu | Quyền có điều kiện, ngoại lệ, thời hạn | Bảo vệ xác minh, workflow và bằng chứng kỹ thuật |
| Có sự cố rò rỉ? | Containment, forensic, khắc phục | Tác động tới chủ thể và nghĩa vụ thông báo | Phát hiện/điều tra, cung cấp bằng chứng cho Privacy/Legal |

**Ví dụ đối lập:**

- Một kho dữ liệu được mã hóa đúng nhưng chứa bản sao chi tiết vị trí người dùng không còn cần thiết: bảo mật tốt **không khắc phục được việc thu/lưu quá mức**.
- Một form thu ít trường nhưng API trả dữ liệu của người khác do lỗi IDOR/BOLA: mục đích đúng **không bù được phân quyền sai**.
- Một hệ thống có thể xóa hồ sơ nhưng không có bản đồ downstream: nút “Xóa dữ liệu” **không chứng minh đã thực thi toàn bộ phạm vi**.

### Nguyên tắc phối hợp

Product và Data Owner mô tả nhu cầu thật; Privacy/Legal đánh giá điều kiện, quyền và nghĩa vụ; Security Engineer **chuyển các quyết định được phê duyệt thành yêu cầu kỹ thuật và kiểm chứng chúng**. Khi một điều kiện chưa rõ, phải ghi điểm mở và chuyển đúng người, không tự chọn câu trả lời thuận tiện nhất.

## 3. Ranh giới trách nhiệm: điều Security Engineer làm và không làm

| Lĩnh vực | Security Engineer trực tiếp chịu trách nhiệm hoặc tham gia chính | Không nên tự quyết thay vai trò khác |
| --- | --- | --- |
| Threat modeling | Xác định tác nhân, trust boundary, abuse case, rủi ro tiết lộ/nhầm quyền | Không đơn phương định nghĩa toàn bộ mục đích xử lý |
| IAM, authorization | Xây nguyên tắc quyền tối thiểu, kiểm thử tài khoản/tenant và privileged access | Không tự cấp quyền nghiệp vụ cho mọi bộ phận |
| Mã hóa, khóa, secrets | Chọn/kiểm tra biện pháp, quản trị khóa và xoay vòng | Không tuyên bố mã hóa làm dữ liệu trở nên vô danh |
| API, ứng dụng, cloud | Đề xuất và kiểm thử các kiểm soát truy cập, đầu vào, đầu ra, cấu hình | Không tự bỏ điều kiện vì áp lực deadline sản phẩm |
| Logging, monitoring | Chặn lộ dữ liệu vào log, chọn tín hiệu, bảo vệ audit | Không tự đặt thời hạn lưu audit theo luật mà chưa review |
| Quản lý bên nhận | Đánh giá rủi ro kỹ thuật, xác thực, hợp đồng API, egress, vendor evidence | Không thay Legal/Procurement quyết định vai trò pháp lý hoặc DPA |
| Quyền chủ thể | Bảo vệ xác minh, thao tác an toàn, audit và chống xóa/truy cập nhầm | Không đơn phương chấp nhận/từ chối quyền hoặc ngoại lệ |
| Incident response | Điều tra kỹ thuật, containment, ảnh hưởng dữ liệu và bằng chứng | Không tự kết luận nghĩa vụ thông báo cơ quan/chủ thể |
| Retention, xóa, backup | Thiết kế xóa an toàn, quyền, restore guard và xác minh | Không tự chọn retention chung cho mọi dataset |
| PIA/DPIA | Đóng góp data flow, threat/risk, biện pháp và residual risk | Không thay người có thẩm quyền quyết định kết quả pháp lý |
| Vận hành SDLC | Security gate, review, test, evidence và theo dõi ngoại lệ | Không được ký duyệt thay chủ thể có quyền chấp nhận rủi ro |

### Phân biệt trách nhiệm kỹ thuật với trách nhiệm pháp lý

Tùy luật áp dụng và cấu trúc tổ chức, có các vai trò như bên kiểm soát, bên xử lý, bên kiểm soát và xử lý, người phụ trách quyền riêng tư, Data Owner, DPO hoặc đầu mối tương đương. **Security Engineer là chức danh chuyên môn, không tự động trùng với một vai trò pháp lý.**

Một kỹ sư có thể được phân công kiêm nhiệm các nhiệm vụ khác, nhưng việc đó phải có **thẩm quyền, trách nhiệm giải trình, cơ chế tránh xung đột và quy trình được xác định**, không suy ra chỉ từ chức danh.

## 4. Trách nhiệm đi theo toàn bộ vòng đời dữ liệu cá nhân

Các kiểm soát không chỉ đặt ở database sau khi dữ liệu được thu. Security Engineer cần phối hợp trên vòng đời:

~~~mermaid
flowchart LR
    A["Xác định mục đích<br/>và điều kiện"] --> B["Thu thập tối thiểu"]
    B --> C["Lưu trữ và bảo vệ"]
    C --> D["Truy cập / sử dụng<br/>theo phạm vi"]
    D --> E["Chia sẻ / dẫn xuất<br/>đã đánh giá"]
    E --> F["Retention, xóa,<br/>khử nhận dạng"]
    F --> G["Bản sao, backup,<br/>khôi phục có kiểm soát"]
    G -.->|"Không được tái sinh trái phạm vi"| D
~~~

| Giai đoạn | Rủi ro kỹ thuật | Việc Security Engineer cần kiểm tra |
| --- | --- | --- |
| Thiết kế | Không xác định mục đích, trường, trust boundary, owner | Yêu cầu data flow, policy và threat model trước khi triển khai |
| Thu thập | SDK tự gửi trường, API ghi payload thừa | Field allowlist, consent/purpose gate ở nơi thích hợp, test network |
| Lưu trữ | Quyền đọc rộng, backup không mã hóa, secrets lộ | IAM, mã hóa, phân tách môi trường, cấu hình lưu trữ |
| Xử lý | Job chạy ngoài scope, query vượt tenant, mô hình dùng nguồn mới | Authorization, dataset policy, lineage, monitoring |
| Chia sẻ | Bên nhận sai, export nhiều trường, subprocessor chưa kiểm kê | Recipient/field contract, egress, kênh an toàn và bằng chứng |
| Thực thi quyền | Xóa nhầm, xuất thông tin người khác, yêu cầu bị mất | Kiểm tra danh tính, phân quyền, transaction, case evidence |
| Hết hạn/xóa | Bản sao/analytics không xóa, job tái tạo dữ liệu | Data locator, orchestration, retention monitor và restore guard |

**Bằng chứng phải đi cùng vòng đời:** kiểm soát được bật ở đâu, ai kiểm tra, test nào chứng minh không phát sinh dữ liệu ngoài phạm vi, sự cố nào còn mở và lúc nào cần đánh giá lại.

## 5. Tham gia SDLC: Security Engineer hiện diện ở những cổng nào?

### 5.1. Discovery và xác định phạm vi

Trước khi tạo một trường dữ liệu mới, hỏi Product: thu để làm gì, có cần nhận diện cá nhân không, có thể tính toán cục bộ hoặc tổng hợp thay thế không, ai là Data Owner, dữ liệu thuộc nhóm chủ thể nào, có nhà cung cấp hay model mới không? Chuyển các câu hỏi về căn cứ pháp lý và minh bạch tới Privacy/Legal.

**Đầu ra:** data flow sơ bộ, câu hỏi quyền riêng tư, danh sách hệ thống và điểm cần phê duyệt.

### 5.2. Architecture review và threat modeling

Kiểm tra cách định danh, phân vùng tenant, quyền truy cập, xử lý tại client, API, queue, data store, bên nhận, backup, nguồn log. Gắn rủi ro với kiểm soát và chủ sở hữu. Không chỉ đưa kết luận “dùng HTTPS”.

**Đầu ra:** sơ đồ trust boundary, threat/risk register và các yêu cầu kiến trúc.

### 5.3. Implementation và code review

Kiểm soát authentication, authorization, validation, field allowlist, secret handling, policy enforcement, log, test. Có thể dùng static analysis, dependency scanning, IaC scanning và kiểm tra cấu hình cloud kết hợp với review thủ công theo luồng dữ liệu.

**Đầu ra:** pull request evidence, test bảo mật và những ngoại lệ được duyệt.

### 5.4. Testing và pre-release

Thử positive/negative tests: client giả mạo quyền, sai tenant, SDK gửi trước consent, vendor trả 202, queue replay, log chứa dữ liệu không được phép, deletion/backup restore. Không chỉ kiểm tra UI.

**Đầu ra:** security/privacy acceptance criteria, kết quả kiểm thử, đánh giá rủi ro còn lại.

### 5.5. Deploy và vận hành

Theo dõi truy cập bất thường, data egress, privileged access, thay đổi schema/SDK, trạng thái retention job và sự kiện quyền chủ thể. Kích hoạt điều tra khi hành vi thực tế không khớp thiết kế.

**Đầu ra:** alert, runbook, đối chiếu định kỳ và backlog khắc phục.

### 5.6. Kết thúc tính năng và thay đổi nhà cung cấp

Đảm bảo dữ liệu, token, API key, job cũ, bản sao, subprocessor và quyền truy cập được xử lý đúng kế hoạch. Những yêu cầu chủ thể còn mở cần chủ sở hữu tiếp nhận.

**Đầu ra:** offboarding checklist, evidence trả/xóa dữ liệu và thu hồi quyền.

### Ví dụ cổng review

~~~mermaid
flowchart TD
    A["Feature có dữ liệu cá nhân"] --> B["Product + Privacy<br/>mục đích, phạm vi, điều kiện"]
    B --> C["Security + Engineering<br/>data flow, threat model"]
    C --> D["Triển khai kiểm soát<br/>và unit/integration tests"]
    D --> E{"Điều kiện và<br/>bằng chứng đạt?"}
    E -->|"Chưa"| F["Sửa, review ngoại lệ<br/>hoặc không triển khai phần rủi ro"]
    F --> D
    E -->|"Đạt"| G["Phát hành có giám sát"]
    G --> H["Phát hiện drift, incident,<br/>DSAR và thay đổi"]
    H --> B
~~~

## 6. Data discovery và data mapping: hiểu mình đang bảo vệ thứ gì

Không thể bảo vệ đúng nếu không biết dữ liệu ở đâu hoặc đang đi qua những nơi nào. Security Engineer không nhất thiết tự làm Data Steward, nhưng phải biết sử dụng và cải thiện **data inventory, data map và lineage**.

### 6.1. Những câu hỏi cần hỏi Data Owner và Engineering

1. Những dataset nào chứa thông tin định danh trực tiếp, gián tiếp hoặc suy luận?
2. Ai là chủ thể: người dùng đăng nhập, người nhận hàng, nhân viên, trẻ em, khách không có tài khoản hay người xuất hiện trong nội dung?
3. Nguồn thu nằm ở form, SDK, API, thiết bị, dữ liệu từ đối tác hay dữ liệu dẫn xuất?
4. Có những bản sao trong cache, log, search index, data warehouse, test, file export và backup nào?
5. Trường nào được gửi cho vendor, mục đích nào và có subprocessor không?
6. Ai có khả năng đọc/xuất, và ai thực tế đã sử dụng dữ liệu?
7. Thời hạn lưu và phương án xóa/khôi phục của từng nguồn là gì?
8. Những vị trí nào chưa có owner hoặc không thể quan sát đầy đủ?

### 6.2. Phân biệt ba loại bản đồ

| Công cụ | Trả lời | Security Engineer sử dụng |
| --- | --- | --- |
| **Data inventory** | Dữ liệu nào tồn tại, ở đâu, owner nào | Ưu tiên phân quyền, mã hóa, classification và retention |
| **Data flow map** | Dữ liệu đi từ nguồn qua dịch vụ tới bên nhận nào | Xác định trust boundary, egress và kiểm soát chia sẻ |
| **Data lineage** | Dữ liệu dẫn xuất nào được tạo từ nguồn và biến đổi nào | Truy vết ảnh hưởng khi thay mục đích, xóa, sửa, sự cố |

**Điểm mù thường gặp:** snapshot tạm, query BI tải CSV về máy nhân viên, log chứa request body, feature store/embedding, bản sao trong môi trường thử nghiệm và SDK tự động gửi thuộc tính. Không kết luận “không có dữ liệu” chỉ vì catalog chưa ghi nhận.

### 6.3. Ví dụ data flow của ứng dụng học trực tuyến

~~~mermaid
flowchart LR
    U["Học viên"] --> F["Web/App form và SDK"]
    F --> API["Learning API"]
    API --> DB[("User + progress DB")]
    API --> Q["Event queue"]
    Q --> DW[("Data warehouse")]
    DW --> ML["Mô hình gợi ý"]
    API --> V["Nhà cung cấp thông báo"]
    DB --> BK[("Backup")]
    API --> LG[("Logs")]
    V --> SV["Subprocessor<br/>theo hợp đồng"]
~~~

Đánh dấu nơi có dữ liệu cá nhân, nơi chỉ cần dữ liệu tổng hợp, người nhận, căn cứ/điều kiện được xem xét và những tác vụ xóa. Security Engineer quan tâm đặc biệt tới **ranh giới giữa client–API, API–queue, production–warehouse, doanh nghiệp–vendor và production–backup/test**.

## 7. Threat modeling cho quyền riêng tư: không chỉ chống hacker

Security threat modeling thường bắt đầu với tài sản, kẻ tấn công, quyền và điểm yếu. Privacy threat modeling cần thêm các tình huống **xử lý sai dù không có kẻ tấn công**.

### 7.1. Bốn nhóm nguy cơ

| Nhóm | Ví dụ | Hậu quả cần xem |
| --- | --- | --- |
| **Truy cập trái phép** | IDOR/BOLA, nhầm tenant, token lộ | Một người thấy thông tin người khác |
| **Lạm dụng quyền hợp lệ** | Nhân viên đọc hồ sơ không phục vụ ticket | Sử dụng vượt mục đích và phạm vi công việc |
| **Tái sử dụng dữ liệu ngoài mục đích** | Job quảng cáo lấy dữ liệu tiến độ chỉ dành cho chức năng học | Hồ sơ cá nhân hóa không được đánh giá |
| **Lỗi vòng đời** | Xóa DB nhưng index/backup/vendor còn dùng dữ liệu | Yêu cầu quyền không hoàn thành, dữ liệu tái sinh |

### 7.2. Câu hỏi threat model

- Nếu một người đoán được ID khác, API có trả dữ liệu không?
- Nếu service chỉ định purpose_id tùy ý, có thể mạo danh mục đích để đọc dataset khác không?
- Nếu consent service timeout, hệ thống có tự bật xử lý không?
- Nếu một admin có quyền kỹ thuật, họ có thể xuất toàn bộ dữ liệu khi không có nhu cầu nghiệp vụ không?
- Nếu job được replay, nó có sử dụng snapshot đã hết hiệu lực không?
- Nếu vendor không thực hiện lệnh xóa, ai có khả năng phát hiện?
- Nếu backup được restore, dữ liệu bị yêu cầu xóa có xuất hiện lại không?
- Nếu log hoặc trace bật mức debug, dữ liệu cá nhân thô có đi vào công cụ mới không?
- Nếu báo cáo “ẩn danh” nhưng nhóm chỉ có một người, có thể nhận diện lại không?
- Nếu dữ liệu trẻ em hoặc thông tin nhạy cảm xuất hiện ngoài dự kiến, đường xử lý thay đổi ra sao?

### 7.3. Lập risk register có trách nhiệm

| Rủi ro | Kiểm soát đề xuất | Owner | Bằng chứng |
| --- | --- | --- | --- |
| User A đọc hồ sơ User B | Tenant/subject authorization phía server | Backend + Security | Negative API test và access review |
| Truyền dữ liệu cho vendor sai mục đích | Purpose/recipient gate và egress control | Product/Privacy + Engineering/Security | Policy review và test payload |
| Dữ liệu xuất vào log | Logging allowlist, redaction | Platform/Security | Error-injection test và log scan |
| Withdrawal không đến batch | Versioned state và recheck trước side effect | Data/Platform | Race-condition test |
| Xóa thiếu search index | Deletion orchestration và verification | Backend/Data + Security | Per-system result |
| Backup restore dữ liệu đã xóa | Restore guard và runbook | SRE + Security/Privacy | Recovery drill evidence |

**Lựa chọn phương pháp:** Có thể dùng STRIDE cho đe dọa bảo mật và một phương pháp đánh giá privacy threat bổ sung như LINDDUN khi phù hợp. Tên phương pháp không quan trọng bằng việc thực sự bao phủ **tác động đối với cá nhân, mục đích, dữ liệu, nguồn gốc và khả năng kiểm chứng**.

## 8. Data minimization và purpose limitation: Security Engineer đóng góp gì?

**Quyết định dữ liệu nào thật sự cần** thường bắt đầu từ Product và Privacy/Legal. Security Engineer có trách nhiệm đưa yêu cầu đó vào kiến trúc và phát hiện đường vòng kỹ thuật.

### 8.1. Chặn trường thừa ở mọi ranh giới

| Nơi xử lý | Biện pháp |
| --- | --- |
| Form | Không hỏi trường không cần; chú ý tracking SDK có thể thu thêm |
| API request | Schema/field allowlist, giới hạn độ dài và loại, không tự lưu extra fields |
| Database | Schema chỉ có thuộc tính cần thiết, phân lớp dữ liệu và access control |
| Event/queue | Chỉ truyền metadata/fields cần cho consumer, tránh clone toàn hồ sơ |
| Analytics | Tổng hợp theo mục đích, hạn chế khả năng nhận diện |
| Vendor export | Recipient và field contract đã duyệt, mã tham chiếu khi đủ |
| Logs | Ghi event metadata, không ghi raw payload/secret |
| Test | Dữ liệu tổng hợp/giả lập theo rủi ro, không copy production tùy tiện |

### 8.2. Mục đích mới cần kiểm tra mới

Học viên cung cấp tiến độ để ứng dụng hiển thị bài học còn dang dở. Tính năng quảng cáo hoặc huấn luyện mô hình mới **không tự được phép** sử dụng dữ liệu đó vì Engineering có thể đọc cùng database.

Security Engineer nên thiết kế hoặc kiểm tra **purpose-to-operation policy** và cơ chế thực thi tại API/job, nhưng **không tự suy đoán căn cứ pháp lý**. Một trường hợp không rõ phải đưa về Privacy/Legal và Product để xác định yêu cầu trước khi triển khai side effect.

### 8.3. Giảm độ chính xác và định danh khi có thể

Trong nhiều trường hợp có thể dùng thống kê tổng hợp, phân nhóm phù hợp, thời gian làm tròn, tính toán phía client hoặc tham chiếu bút danh thay cho họ tên/email. Tuy nhiên, **băm, mã hóa hoặc bút danh không tự khiến dữ liệu ẩn danh**; xem khả năng liên kết qua khóa, dữ liệu phụ trợ và bối cảnh.

## 9. IAM và quyền truy cập theo nhu cầu thật

Đây là một trong những trách nhiệm kỹ thuật trung tâm của Security Engineer: **đúng người hoặc service, đúng tài nguyên, đúng thao tác, đúng bối cảnh, đúng thời điểm**.

### 9.1. Tách authentication và authorization

**Authentication** xác minh danh tính. **Authorization** quyết định người đó có thể đọc, sửa, xuất hoặc xóa dữ liệu cụ thể không. Người dùng đăng nhập hợp lệ không mặc nhiên có quyền xem mọi đơn hàng; nhân viên Support có tài khoản nội bộ không tự có quyền xem mọi dữ liệu nhạy cảm.

### 9.2. Kiểu kiểm soát

| Cơ chế | Vai trò | Lưu ý |
| --- | --- | --- |
| RBAC | Quyền theo vai trò công việc | Vai trò quá rộng dễ thành “admin cho tất cả” |
| ABAC | Điều kiện theo thuộc tính người, dữ liệu, mục đích, tenant, thời điểm | Thuộc tính phải đáng tin và cập nhật |
| Row-/field-level authorization | Hạn chế bản ghi/trường trả về | Phải thực thi phía server, không chỉ ẩn UI |
| Just-in-time access | Chỉ cấp quyền cao khi có nhu cầu và thời hạn | Có phê duyệt, ghi dấu vết, tự thu hồi |
| Privileged access management | Quản lý tài khoản đặc quyền, phiên và bí mật | Tài khoản break-glass cần kiểm soát và review |
| Service-to-service identity | Quyền giữa API/job/queue và bên nhận | Tránh dùng shared secret có quyền tất cả |
| Periodic access review | Phát hiện quyền không còn phù hợp | Owner nghiệp vụ xác nhận nhu cầu; Security hỗ trợ bằng chứng |

### 9.3. Quyền xem dữ liệu khách hàng của nhân viên hỗ trợ

Một thiết kế có thể yêu cầu: nhân viên có ticket được giao, trạng thái ticket hợp lệ, nhóm dữ liệu cần xem, thời hạn và audit. Truy vấn cần xác thực quan hệ ticket–subject chứ không chỉ kiểm tra role=SUPPORT. Với hồ sơ nhạy cảm có thể cần phê duyệt bổ sung hoặc che trường không cần.

### 9.4. Tenant isolation

Trong SaaS nhiều doanh nghiệp, mọi truy vấn tới dữ liệu tenant cần ràng buộc theo danh tính và tenant có thẩm quyền tại **server-side enforcement point**. Không dựa duy nhất vào client-supplied tenant_id, path param hoặc UI filter.

### 9.5. Khi dependency IAM lỗi

Không chuyển sang fail-open, tài khoản quản trị mặc định hoặc quyền rộng để giữ tính sẵn sàng. Có thể giữ chức năng công khai độc lập, cung cấp kênh hỗ trợ, hoặc một quy trình break-glass được thiết kế trước với phạm vi, thời gian, xác thực, owner và kiểm tra sau sự kiện.

## 10. Mã hóa, quản lý khóa và bí mật: bảo vệ mạnh nhưng đúng ý nghĩa

Security Engineer cần đảm bảo **dữ liệu được bảo vệ khi truyền, khi lưu và trong các thao tác nhạy cảm**, theo rủi ro, công nghệ và yêu cầu áp dụng. Tuy nhiên, mã hóa không giải quyết mọi nghĩa vụ privacy.

| Lĩnh vực | Trách nhiệm kỹ thuật | Điểm không nên kết luận sai |
| --- | --- | --- |
| Transport encryption | Bảo vệ API, service-to-service và kênh vendor phù hợp | TLS không chứng minh bên nhận đúng mục đích |
| Encryption at rest | Bảo vệ volume, database, object và backup | Người có quyền giải mã vẫn có thể sử dụng quá mức |
| Key management | Tách quyền, vòng đời khóa, rotation, backup/DR, truy cập KMS/HSM | Hủy một khóa không chắc xóa mọi bản rõ/bản sao |
| Secret management | Không hardcode hoặc ghi token vào log; phân phối/rotation an toàn | Shared secret có quyền rộng vẫn rủi ro dù được mã hóa |
| Tokenization/pseudonymization | Giảm định danh trực tiếp trên các luồng được phép | Giữ bảng ánh xạ nghĩa là còn nguy cơ liên kết |
| Integrity | Chống sửa trái phép các bản ghi quyền, audit hoặc consent | Có log toàn vẹn không đồng nghĩa nội dung xử lý hợp lệ |

### Điều cần có trong kiến trúc khóa

- Chủ sở hữu và phạm vi sử dụng khóa.
- Quyền đọc, tạo, rotate, revoke và destroy tách biệt.
- Cơ chế bảo vệ bản sao khóa và quy trình khôi phục được kiểm soát.
- Giới hạn môi trường dev/test/prod.
- Audit việc dùng khóa và truy cập vào secrets.
- Kế hoạch khi khóa bị lộ hoặc mất, kèm impact đối với quyền chủ thể và khả năng phục hồi.

### Mã hóa và xóa dữ liệu

Trong một số thiết kế, **cryptographic erasure** có thể hỗ trợ làm dữ liệu không còn giải mã được nếu tất cả bản sao liên quan chỉ dùng khóa đã được hủy và không tồn tại đường khôi phục hợp lệ khác. Điều này cần đánh giá kỹ thuật và pháp lý riêng; **không tự hứa “đã xóa mọi dữ liệu” chỉ vì xóa một khóa**.

## 11. Bảo vệ API, ứng dụng và ranh giới dữ liệu

Security Engineer chuyển data contract và business authorization thành các test khó vượt qua.

### 11.1. Những lỗ hổng cần kiểm tra

- **BOLA/IDOR:** sửa record ID để xem dữ liệu người khác.
- **Broken function-level authorization:** người không có quyền export/delete vẫn gọi được endpoint.
- **Mass assignment:** API tự lưu các thuộc tính client thêm vào, như isAdmin hoặc dữ liệu ngoài schema.
- **Excessive data exposure:** response trả nhiều trường cá nhân hơn UI thật sự cần.
- **Tenant confusion:** cùng record ID xuất hiện trong hai tenant nhưng API thiếu tenant binding.
- **Insecure file upload/download:** file chứa hồ sơ nhiều người được tải qua link dễ đoán hoặc không xác thực.
- **SSRF hoặc webhook giả:** luồng tích hợp dẫn dữ liệu sang endpoint không được duyệt.
- **Error information leak:** stack trace, request body hoặc token bị ghi/hiển thị khi lỗi.
- **Unsafe defaults:** service mới tự bật tracking hoặc quyền admin rộng.

### 11.2. Ví dụ security acceptance criteria

| Tình huống | Kết quả bắt buộc |
| --- | --- |
| User A gọi GET hồ sơ User B | Không cung cấp dữ liệu của B; không xác nhận chi tiết bí mật |
| Support gọi export không có ticket phù hợp | Từ chối theo policy và ghi metadata tối thiểu |
| Client thêm trường không được duyệt | Không lưu trường dư; không ghi nó vào error log |
| Gửi tới recipient chưa có trong allowlist | Không export dữ liệu |
| Policy service timeout | Không cấp quyền rộng hay tự cho phép hoạt động phụ |
| Webhook vendor thiếu xác thực | Không cập nhật trạng thái quyền hoặc kích hoạt tác vụ |

### 11.3. Tách tầng bảo vệ

Authentication, authorization và purpose checks nên được thực thi tại điểm tin cậy gần side effect. UI che nút chỉ là hỗ trợ trải nghiệm. Với SDK tự động thu ở client, ngăn khởi tạo trước điều kiện còn cần làm ở **client-side**; không thể trông chờ backend chặn tất cả request đã đi tới vendor.

## 12. Logging, telemetry và giám sát không được thành nguồn rò rỉ mới

Log là công cụ bảo mật cần thiết nhưng bản thân có thể là **dữ liệu cá nhân**, thậm chí nhạy cảm. Một Security Engineer phải cân đối khả năng điều tra với nguyên tắc tối thiểu hóa và giới hạn lưu.

### 12.1. Điều nên ghi

Tham chiếu yêu cầu, loại operation, actor/service được bảo vệ, dataset/purpose ID, policy version, thời gian, kết quả ALLOW/DENY/REVIEW, correlation ID, loại rủi ro và trạng thái kết quả. Chỉ thêm thông tin định danh khi có mục đích thật và quyền phù hợp.

### 12.2. Điều nên tránh ghi mặc định

Raw HTTP body, full URL có token, Authorization header, session cookie, OTP, mật khẩu, giấy tờ tùy thân, hồ sơ y tế, nội dung tin nhắn riêng tư, ảnh/âm thanh, email hoặc số điện thoại khi không thực sự cần. Trong nhiều tình huống, một đoạn stack trace hoặc query string đủ để làm lộ dữ liệu.

### 12.3. Bốn trách nhiệm vận hành

1. **Instrumentation:** log được phát từ nơi thật sự kiểm tra hoặc xử lý, không chỉ từ UI.
2. **Access control:** SOC/SRE/Engineering có quyền phù hợp, tránh mọi nhân viên đọc toàn bộ log cá nhân.
3. **Retention và bảo vệ:** thời hạn có căn cứ, mã hóa khi cần, hạn chế sao chép ra ngoài.
4. **Verification:** dùng dữ liệu canary giả lập để kiểm tra payload lỗi có bị ghi nhầm không.

### 12.4. Phân biệt decision và outcome

Một policy decision ALLOW chứng minh thao tác đã được đánh giá nhưng chưa chứng minh nó đã chạy; một response HTTP 202 từ vendor có thể chỉ là đã nhận request. Khi điều tra, cần nối **decision evidence → execution evidence → reconciliation evidence** thay vì suy diễn từ một dòng log.

## 13. Consent, choice và mục đích: điểm Security Engineer phải hỗ trợ

Những hoạt động dựa trên sự đồng ý cần **bằng chứng về sự đồng ý hợp lệ cho đúng mục đích, đúng phạm vi và còn hiệu lực** theo luật áp dụng. Security Engineer không quyết định mọi trường hợp phải dùng consent, nhưng phải thiết kế kiểm soát để **không biến trạng thái UNKNOWN hoặc hệ thống lỗi thành GRANTED**.

### 13.1. State khác Boolean

| State | Ý nghĩa | Hoạt động dựa trên consent |
| --- | --- | --- |
| UNKNOWN/PENDING | Chưa xác minh được lựa chọn | Không cho thực hiện |
| GRANTED | Có bằng chứng phù hợp, chưa bị thay thế/rút | Chỉ cho phép khi những điều kiện khác cũng đủ |
| DENIED | Đã từ chối | Không cho thực hiện |
| WITHDRAWN | Đã rút lại | Ngừng xử lý mới dựa trên lựa chọn đó |
| STALE/OUT_OF_SCOPE | Bản ghi cũ hoặc không bao trùm purpose/recipient | Chặn và yêu cầu cập nhật/review |

### 13.2. Những kiểm soát Security Engineer nên kiểm chứng

- Backend không tin trường consent=true do client tự khai.
- SDK không chạy/thu dữ liệu thuộc mục đích cần đồng ý trước khi có điều kiện.
- Consent record gắn đúng người, purpose, scope/version, bằng chứng và nguồn có thẩm quyền.
- Worker kiểm tra lại trạng thái trước khi gửi/huấn luyện/tạo hồ sơ.
- Version mới không bị sự kiện GRANTED cũ ghi đè sau withdrawal.
- Cache, queue, vendor và data warehouse không dùng trạng thái cũ trái phạm vi.
- Rút lại được xử lý ở một đường quyền riêng, không bị chặn vì không còn consent quảng cáo.

**Chú ý:** Có những hoạt động xử lý dựa trên căn cứ hoặc trường hợp khác đã được xác minh. Không viết một cổng global bắt mọi giao dịch cần consent, nhưng cũng không dùng một cơ sở khác chưa được đánh giá làm fallback để tiếp tục marketing.

## 14. Hỗ trợ quyền của chủ thể dữ liệu (DSAR) một cách an toàn

Một cá nhân có thể yêu cầu truy cập, sửa, xóa, hạn chế hoặc thực hiện quyền khác theo chế độ pháp lý áp dụng. Security Engineer **không phải người mặc nhiên quyết định có chấp thuận hay từ chối**; vai trò là bảo vệ quy trình trước giả mạo, nhầm đối tượng, thất lạc yêu cầu, tiết lộ dữ liệu của người khác và kết luận hoàn tất không có bằng chứng.

### 14.1. Tiếp nhận và xác minh

| Rủi ro | Đóng góp của Security Engineer |
| --- | --- |
| Kẻ khác giả chủ thể yêu cầu xuất dữ liệu | Đánh giá cơ chế xác thực, định danh và quyền đại diện tương xứng |
| Tài khoản bị chiếm quyền yêu cầu xóa | Phát hiện bất thường và kiểm soát bổ sung theo mức rủi ro, không tự trì hoãn vô hạn |
| Người không có tài khoản bị bỏ sót | Hỗ trợ phương án xác minh an toàn qua kênh khác và định vị dữ liệu phù hợp |
| Dữ liệu về nhiều người bị xuất cùng | Field/record filtering, phân quyền và review các phần nhạy cảm |
| Quy trình hỏi quá nhiều giấy tờ | Đề xuất xác minh ít dữ liệu hơn, bảo vệ tài liệu xác minh và retention |
| Form DSAR bị lỗi | Kênh tiếp nhận dự phòng có kiểm soát và ghi mốc nhận đáng tin |

### 14.2. Thực thi và kiểm chứng

**Truy cập:** Dữ liệu trả về phải thuộc phạm vi quyền đã được đánh giá, không lộ token, dữ liệu của người khác hoặc thông tin bí mật trái điều kiện. Đường tải file cần xác thực và thời hạn phù hợp.

**Sửa:** Tìm nguồn sự thật, cache, index và vendor; kiểm tra bản ghi mới không bị job đồng bộ cũ ghi đè. Audit thay đổi phải không sao chép dữ liệu nhạy cảm ngoài nhu cầu.

**Xóa/hủy:** Bảo đảm thao tác đúng chủ thể và dataset; theo dõi cache, search, warehouse, backup và bên nhận; phân biệt tình trạng QUEUED, EXECUTED và VERIFIED. Không dùng lệnh xóa tùy tiện với dữ liệu thuộc nhiều cá nhân.

**Hạn chế hoặc rút lại:** Chặn tác vụ không còn được phép tại API/queue/batch/vendor, nhưng không vô hiệu hóa các hoạt động hợp lệ độc lập.

### 14.3. Luồng phối hợp điển hình

~~~mermaid
flowchart LR
    U["Chủ thể gửi yêu cầu"] --> S["Support / Privacy Ops"]
    S --> V["Xác minh danh tính<br/>và điều kiện"]
    V --> P["Legal/Privacy quyết định<br/>phạm vi và ngoại lệ"]
    P --> D["Data/Engineering<br/>tìm dataset & bên nhận"]
    D --> E["Thực thi đúng phạm vi"]
    E --> Q["Security + QA<br/>kiểm tra truy cập, bằng chứng"]
    Q --> S
    S --> U
~~~

**Ranh giới quyết định:** Privacy/Legal hoặc vai trò được ủy quyền xác định quyền và ngoại lệ; Engineering thực thi; Security bảo đảm cơ chế bảo vệ và kiểm chứng; Support/Privacy Operations theo dõi mốc thời hạn và giao tiếp. Một tổ chức có thể phân vai khác, nhưng trách nhiệm phải được ghi rõ.

## 15. Retention, xóa dữ liệu và khôi phục an toàn

**Giữ dữ liệu lâu hơn mức cần thiết** vừa mở rộng bề mặt tấn công vừa có thể vi phạm yêu cầu giới hạn lưu. Security Engineer cần giúp biến chính sách retention đã phê duyệt thành **biện pháp kỹ thuật hoạt động được và có thể kiểm chứng**.

### 15.1. Theo dõi nơi dữ liệu tồn tại

| Nơi lưu | Thách thức | Kiểm soát Security Engineer cần tham gia |
| --- | --- | --- |
| Database chính | Xóa nhầm, quyền DELETE quá rộng | Scoped authorization, transaction, approval theo rủi ro |
| Replica/cache | Bản sao còn phục vụ query | Invalidation, TTL, kiểm tra phiên bản |
| Search index | Dữ liệu vẫn tìm thấy sau xóa nguồn | Reindex/remove theo subject/dataset phù hợp |
| Data warehouse | Sự kiện và bảng dẫn xuất có ID liên kết | Lineage, giới hạn truy cập, deletion propagation |
| Log/telemetry | Dữ liệu vô tình bị ghi vào nơi khó xóa | Chặn PII trước khi ghi, retention theo chính sách |
| File export | CSV, PDF, ticket, thiết bị nhân viên | Kiểm soát export, DLP phù hợp, xử lý bản sao |
| Backup/snapshot | Không thể xóa từng record tức thì | Kiểm soát vòng quay, encryption, restore guard |
| Vendor/subprocessor | Không có quyền thao tác trực tiếp | Chỉ dẫn có thẩm quyền, xác minh kết quả, escalation |
| Feature store/AI | Dữ liệu suy luận và embedding có thể còn liên kết | Kiểm tra tính liên quan, lineage và phương án xử lý riêng |

### 15.2. Xóa phải an toàn trước cả hành động xóa

Một yêu cầu xóa có thể bị giả mạo. Trước khi thực thi, phải xác minh danh tính, phạm vi quyền, quan hệ người–bản ghi và quyết định ngoại lệ. Với thao tác không thể đảo ngược hoặc ảnh hưởng số lượng lớn, dùng phê duyệt/ràng buộc bổ sung theo rủi ro.

### 15.3. Chống dữ liệu tái sinh

Một job phân tích có thể tái tạo hồ sơ cá nhân hóa sau khi hệ thống đã xóa bản ghi. Cần thiết kế versioned policy, recheck trước side effect, xử lý event cũ và **không phục hồi dữ liệu đã phải xóa hợp lệ** từ snapshot mà bỏ qua cập nhật quyền.

### 15.4. Backup không phải giấy phép giữ hoặc xử lý vô hạn

Security/SRE phải biết dữ liệu backup được bảo vệ, tồn tại bao lâu, có thể khôi phục bởi ai, trong điều kiện nào và khi restore sẽ áp dụng các quyết định xóa/hạn chế đã có ra sao. Nếu không thể xóa chọn lọc ngay, giải pháp cần được đánh giá theo rủi ro và luật áp dụng, với quyền truy cập và vòng quay phù hợp. Không tự tuyên bố “đã xóa hết mọi nơi” khi chưa có chứng cứ.

### 15.5. Legal hold và ngoại lệ

Security Engineer không tự quyết rằng mọi dữ liệu phải giữ vì “điều tra”. Legal/Privacy xác định căn cứ, phạm vi và thời hạn; Security/SRE bảo vệ phần được giữ và ngăn dùng ngoài mục đích hợp lệ. Sau khi điều kiện kết thúc, phải có đường đưa về retention thông thường.

## 16. Chia sẻ dữ liệu và trách nhiệm với nhà cung cấp

Một tích hợp có thể đúng về TLS nhưng sai về dữ liệu, mục đích hoặc quyền truy cập. Security Engineer cùng Vendor Management, Product và Privacy/Legal đánh giá cả **giao thức và thực tế xử lý**.

### 16.1. Trước khi gửi dữ liệu

1. Xác minh vendor/recipient và vai trò trong hoạt động cụ thể.
2. Kiểm tra mục đích, dữ liệu tối thiểu, nhóm chủ thể và điều kiện được xem xét.
3. Ràng buộc recipient bằng allowlist/destination policy và danh tính tin cậy.
4. Xác thực hai phía hoặc kênh đủ bảo vệ; bảo vệ credential và khóa.
5. Kiểm tra payload/field contract, không gửi raw profile nếu chỉ cần contact reference.
6. Có cơ chế logging tối thiểu, idempotency và xử lý lỗi gửi/nhận.
7. Kiểm tra sự phụ thuộc vào subprocessor, nơi lưu và quyền kiểm tra theo hợp đồng.
8. Có plan khi khách rút đồng ý, yêu cầu xóa hoặc khi hợp đồng kết thúc.

### 16.2. Phân vai không chỉ dựa tên “vendor”

Một nhà cung cấp có thể xử lý theo chỉ dẫn hoặc xác định mục đích riêng đối với một phần dữ liệu. Vai trò controller, processor, subprocessor hay bên khác cần Legal/Privacy xác minh theo luật áp dụng, thỏa thuận và hành vi thật. Security Engineer cung cấp data flow, payload, endpoint, lưu trữ, kết quả test và quyền kỹ thuật để đánh giá; **không tự kết luận chỉ từ brochure của nhà cung cấp**.

### 16.3. Chống lỗi nhầm tenant và nhầm người nhận

Một recipient API có nhiều tenant. Khi gọi export, ràng buộc **controller/customer tenant, dataset, subject và scope** với credential đã cấp. Không tin tenant_id do client cung cấp. Thử gửi yêu cầu cố tình trỏ sang tenant khác và xác minh không có dữ liệu đi ra.

### 16.4. Theo dõi kết quả thực tế

| Trạng thái | Có thể xác minh | Không thể tự suy ra |
| --- | --- | --- |
| SENT | Request được phát từ hệ thống | Vendor đã nhận hay thực hiện |
| ACKNOWLEDGED | Vendor xác nhận nhận | Dữ liệu đã xóa/sửa |
| EXECUTED | Vendor báo thao tác đã chạy | Mọi bản sao và subprocessor đã được xác minh |
| VERIFIED | Đã đối chiếu kết quả theo phạm vi | Không có bản sao không quan sát được ở nơi khác |
| PARTIAL/FAILED | Có phần chưa hoàn thành | Case quyền của chủ thể đã xong |

### 16.5. Chuyển dữ liệu ra nước ngoài

Khi có xử lý xuyên biên giới, Security Engineer cung cấp sơ đồ nơi dữ liệu được gửi/lưu/truy cập, phương thức bảo vệ, mã hóa, quyền, vendor/subprocessor và phương án ứng phó. Quyết định yêu cầu pháp lý và thủ tục phù hợp thuộc đầu mối Privacy/Legal và quản trị tổ chức; **mã hóa hay đặt server ở một khu vực không tự quyết mọi nghĩa vụ chuyển dữ liệu**.

## 17. Trách nhiệm trong cloud, hạ tầng và môi trường phát triển

Cloud Security là một phần quan trọng của bảo vệ dữ liệu cá nhân, nhưng **shared responsibility model** có giới hạn tùy dịch vụ và hợp đồng. Dùng hạ tầng của nhà cung cấp lớn không có nghĩa tổ chức được miễn đánh giá quyền, mục đích, cấu hình và dữ liệu.

### 17.1. Hạ tầng tối thiểu cần xem

| Lớp | Điểm kiểm tra |
| --- | --- |
| Network | Private connectivity khi phù hợp, network segmentation, egress và endpoint policy |
| Storage | Không public bucket, encryption, lifecycle, object versioning và backup |
| IAM | Identity cho workload, quyền tối thiểu, MFA với quyền đặc quyền |
| Secrets | KMS/vault, không lưu trong code, config hoặc log, rotation |
| Compute | Hardening, patching, image/container scanning, workload identity |
| CI/CD | Bảo vệ token, branch/review, secret scanning và deployment identity |
| Observability | Audit phù hợp, chống lưu raw PII, phân quyền dashboard |
| Dev/test | Tách môi trường, tránh sao chép production vô điều kiện |
| DR/backup | Bảo vệ bản sao và restore guard đối với dữ liệu đã xóa |
| Configuration | IaC review, drift detection và policy-as-code khi hữu ích |

### 17.2. Một lỗi cấu hình storage

Một bucket chứa ảnh hồ sơ học viên bị bật public-read. Security Engineer cần phát hiện, cô lập/đổi cấu hình, xác định có truy cập hay xuất dữ liệu không, ghi bằng chứng cần thiết, chuyển quy trình incident và phối hợp Privacy/Legal đánh giá tác động. Không chỉ sửa cờ public rồi kết luận chưa có sự cố vì dịch vụ vẫn chạy bình thường.

### 17.3. Môi trường thử nghiệm

Data Scientist yêu cầu clone production để thử mô hình. Security Engineer cần hỏi mức dữ liệu thực sự cần, có thể dùng dữ liệu tổng hợp/giả lập không, ai có quyền, môi trường có kết nối ra ngoài không, retention và xóa sau thử nghiệm thế nào. **Tách mạng không thay thế việc tối thiểu hóa dữ liệu**.

## 18. Data engineering, analytics và mô hình AI

Security Engineer thường không viết toàn bộ ETL hoặc quyết định mô hình kinh doanh, nhưng phải hiểu những rủi ro khi dữ liệu được **sao chép, kết hợp, suy luận và dùng lại**.

### 18.1. Các điểm cần review trong pipeline

- Nguồn dữ liệu đã có owner và mục đích phù hợp chưa?
- Job có đọc thêm bảng CRM/support/health hoặc dữ liệu trẻ em ngoài thiết kế không?
- Output có chứa ID ổn định, tọa độ, nhóm quá nhỏ hoặc dữ liệu dễ tái nhận dạng không?
- Có dữ liệu dẫn xuất ở feature store, vector DB, model artifact hoặc dashboard?
- Consumer có xác minh lại điều kiện xử lý trước side effect, nhất là sau withdrawal?
- Dataset training được version hóa, có lineage và chính sách truy cập/retention không?
- Mô hình có khả năng tiết lộ thông tin về người cụ thể qua đầu ra không?
- Có kênh xuất dữ liệu/model cho vendor khác hoặc dịch vụ bên ngoài không?

### 18.2. Không đồng nhất “ẩn danh” với băm định danh

Một bảng có user_id được băm vẫn có thể là dữ liệu cá nhân nếu tổ chức có thể liên kết khóa, đối chiếu với log hoặc kết hợp dữ liệu. Security Engineer nên đề xuất và kiểm tra khả năng giảm liên kết, tách khóa, giới hạn chi tiết, kiểm soát truy cập và kiểm thử tái nhận diện theo rủi ro. Kết luận pháp lý về tính ẩn danh cần review phù hợp.

### 18.3. Rủi ro từ model/LLM

Khi ứng dụng đưa nội dung người dùng vào API AI, xem dữ liệu đầu vào, bên nhận, thỏa thuận, retention, khả năng huấn luyện trên dữ liệu, prompt/response logging, quyền truy cập và dữ liệu có thể bị đưa vào kết quả. Không coi một API AI là “chỉ tính toán tạm” nếu chưa xác minh hành vi và hợp đồng.

### 18.4. Trường hợp cần tạm dừng

Nếu một pipeline mới muốn dùng lịch sử học cho quảng cáo nhưng mục đích/điều kiện chưa được xác định, Security Engineer có thể đề xuất chặn luồng xuất/huấn luyện đó, đồng thời giữ tính năng học tập độc lập hoạt động. Không tự gán dữ liệu sang mục đích “cải thiện dịch vụ” để bypass policy.

## 19. Incident response: từ cảnh báo kỹ thuật đến đánh giá tác động quyền riêng tư

Một **sự cố bảo mật** có thể gây tác động tới dữ liệu cá nhân; một **sai lệch quyền riêng tư** cũng có thể xảy ra không có hacker, như gửi dữ liệu cho vendor sai mục đích hoặc không áp dụng withdrawal. Security Engineer cần phát hiện và điều tra sự kiện, sau đó cung cấp dữ kiện để Privacy/Legal xác định nghĩa vụ liên quan.

### 19.1. Quy trình phối hợp

~~~mermaid
flowchart TD
    A["Alert, phản ánh hoặc phát hiện drift"] --> B["Security triage<br/>dữ liệu, phạm vi, nguyên nhân"]
    B --> C{"Có khả năng ảnh hưởng<br/>dữ liệu cá nhân?"}
    C -->|"Có / chưa rõ"| D["Containment, evidence<br/>và Privacy/Legal review"]
    C -->|"Không"| E["Xử lý lỗi kỹ thuật và theo dõi"]
    D --> F["Đánh giá đối tượng, loại dữ liệu,<br/>hậu quả, nghĩa vụ"]
    F --> G["Khắc phục kỹ thuật, vendor<br/>và quyền chủ thể khi cần"]
    G --> H["Kiểm tra phục hồi,<br/>bài học và phòng ngừa"]
~~~

### 19.2. Những dữ kiện Security Engineer nên cung cấp

| Nhóm | Ví dụ |
| --- | --- |
| Thời điểm | Phát hiện khi nào, bắt đầu/kết thúc được xác minh đến đâu |
| Hệ thống | API, bucket, DB, job, SDK, vendor và phiên bản cấu hình |
| Loại dữ liệu | Danh mục trường, mức độ nhạy cảm, khả năng nhận diện |
| Chủ thể | Nhóm người có thể bị ảnh hưởng, phạm vi ước tính có căn cứ |
| Hành vi | Đã truy cập, đã xuất, đã xử lý, hay chỉ có khả năng? |
| Tác nhân | Người, service, credential, tenant hoặc bên nhận liên quan |
| Biện pháp | Đã chặn, thu hồi token, xoay khóa, dừng job, hạn chế vendor |
| Bằng chứng | Log tối thiểu, request ID, outcome, dữ liệu còn chưa xác minh |
| Residual risk | Bản sao chưa thu hồi, điểm mù, lỗi còn có thể tái diễn |

Không suy diễn “không bị lộ” chỉ vì không có log truy cập khi logging chưa bao phủ đầy đủ. Ngược lại không phóng đại quy mô sự cố từ một request mẫu. Trình bày **quan sát được / suy luận có căn cứ / chưa thể xác minh**.

### 19.3. Bảo vệ bằng chứng điều tra

Áp dụng quyền truy cập cần biết, dấu thời gian, tính toàn vẹn phù hợp và quy tắc retention. Nếu phải lấy dữ liệu cá nhân làm bằng chứng, dùng phạm vi tối thiểu, tránh tải toàn bộ production ra máy cá nhân hoặc gửi qua chat không được phê duyệt.

### 19.4. Quyết định thông báo và báo cáo

Security Engineer phối hợp sự kiện và kỹ thuật; Privacy/Legal cùng người có thẩm quyền xác định luật áp dụng, nghĩa vụ báo cáo/thông báo, nội dung và hạn. Không tự gửi thông tin pháp lý cho người dùng hoặc cơ quan trên cơ sở kết luận chưa được xác minh, trừ quy trình phân quyền rõ ràng.

## 20. Hỗ trợ PIA/DPIA và đánh giá rủi ro quyền riêng tư

**Privacy Impact Assessment (PIA)** hoặc **Data Protection Impact Assessment (DPIA)**, trong các tình huống chế độ pháp lý yêu cầu, xem rủi ro của hoạt động xử lý với cá nhân và biện pháp giảm thiểu. Security Engineer đóng góp thông tin kỹ thuật cụ thể thay vì chỉ tick “đã mã hóa”.

### 20.1. Hồ sơ Security Engineer đưa vào đánh giá

| Nội dung | Bằng chứng có thể cung cấp |
| --- | --- |
| Kiến trúc | Data flow, trust boundaries, môi trường và vendor |
| Loại dữ liệu | Dataset, trường, nhóm chủ thể, đường thu thập |
| Quyền | IAM/RBAC/ABAC, role review, privileged access |
| Truyền và lưu | Encryption, key/secrets, backup, network protection |
| Processing | API/job/model, mục đích ở tầng kỹ thuật và nơi enforcement |
| Lưu và xóa | Retention job, data lineage, deletion/restore controls |
| Chia sẻ | Bên nhận, field contract, subprocessor, egress |
| Giám sát | Log giới hạn, alert, incident runbook |
| Test | Negative tests, code/IaC review, DAST/SAST nếu phù hợp |
| Residual risk | Khoảng trống, khả năng thất bại, công việc cần hoàn thành |

### 20.2. Security controls không tự đóng DPIA

Nếu hoạt động profiling không cần thiết hoặc thiếu minh bạch, việc mã hóa và MFA không đủ giải quyết tác động. Product/Privacy cần xem **tính cần thiết, tương xứng, quyền, mục đích, nhóm người và hệ quả**, còn Security Engineer cung cấp biện pháp bảo vệ và bằng chứng rủi ro còn lại.

### 20.3. Trigger review lại

Thêm dữ liệu nhạy cảm, đối tác mới, mô hình mới, mục đích mới, thay đổi logic quyết định, công nghệ tracking, chuyển dữ liệu xuyên biên giới, sự cố hoặc phát hiện sai lệch đáng kể đều có thể dẫn đến cập nhật đánh giá. Không coi PIA/DPIA là hồ sơ một lần rồi không xem lại.

## 21. RACI cụ thể: ai quyết định, ai thực hiện, ai kiểm chứng?

RACI dưới đây là ví dụ vận hành, không tự thay thế trách nhiệm pháp lý hay sơ đồ tổ chức. **R = thực hiện; A = chịu trách nhiệm cuối cho việc được giao; C = tham vấn; I = được thông tin.** Mỗi công việc chỉ nên có một đầu mối accountable rõ theo thiết kế thực tế.

| Hoạt động | Product/Data Owner | Privacy/Legal | Security Engineer | Engineering/Data | SRE/Vendor |
| --- | --- | --- | --- | --- | --- |
| Xác định mục đích/tính cần thiết | A/R | C | C | C | I |
| Xác định điều kiện pháp lý, ngoại lệ | C | A/R | C | C | I |
| Data inventory/lineage | A/C | C | C | R | R phần hạ tầng |
| Threat model và kiểm soát security | C | C | A/R | R cho phần hệ thống | C |
| Triển khai authorization/purpose gate | A về yêu cầu nghiệp vụ | C | C/Reviewer | R | C |
| Giám sát IAM, secrets, mã hóa, access | I/C | C | A cho chính sách security | R theo thành phần | R theo hạ tầng |
| Đề xuất thời hạn lưu theo nhu cầu nghiệp vụ | A/R | C | C | C | C |
| Xác minh nghĩa vụ và giới hạn lưu theo pháp luật | C | A/R | C | C | I |
| Chạy xóa/backup/restore | C | C | C/Reviewer | R phần ứng dụng/dữ liệu | A/R phần vận hành |
| Nhận và phản hồi DSAR | C | A về quyết định | C/Reviewer | R phần kỹ thuật | R phần vendor |
| Triage sự cố kỹ thuật | I | C | A/R trong phạm vi Security | R hỗ trợ | R hỗ trợ |
| Quyết định nghĩa vụ thông báo sự cố | C | A/R | C, cung cấp chứng cứ | I/C | I/C |
| Phê duyệt residual risk | A theo ủy quyền | C | C | C | I |

**Lưu ý:** Hai hoạt động về retention được tách riêng vì quyết định nghiệp vụ và việc xác minh nghĩa vụ pháp lý có người chịu trách nhiệm khác nhau. Trước khi áp dụng RACI chính thức, tổ chức cần xác định thêm ai có thẩm quyền phê duyệt **quy tắc retention cuối cùng** sau khi kết hợp hai đầu vào, tránh mơ hồ trách nhiệm.

### Khi có tranh luận

Product yêu cầu xuất toàn bộ lịch sử học cho đối tác vì “cần cá nhân hóa”; Security nhận thấy không có field contract hoặc điều kiện xử lý đã được xác minh. Quy trình nên là: Security nêu risk và tạm giữ side effect có nguy cơ; Product chứng minh nhu cầu và phương án tối thiểu; Privacy/Legal xác định điều kiện và minh bạch; Engineering triển khai kiểm soát; owner có thẩm quyền đánh giá/duyệt phần rủi ro còn lại. Không dùng một câu “Security đã review” làm thay cho mọi quyết định.

## 22. Case study: ứng dụng đặt hàng và yêu cầu xuất dữ liệu

### 22.1. Hệ thống

Một sàn bán hàng có:

- API tài khoản và đơn hàng cho người mua.
- Dịch vụ giao vận nhận tên, số điện thoại và địa chỉ người nhận.
- Nền tảng email nhận địa chỉ liên hệ để gửi thông báo.
- CRM và data warehouse phân tích hành vi.
- Công cụ Support có thể tra cứu một phần đơn hàng.
- Backup và hệ thống log tập trung.

Khách hàng An muốn xem dữ liệu của mình và yêu cầu xóa hồ sơ quảng cáo; trong một số đơn hàng có dữ liệu của người nhận Bình.

### 22.2. Các rủi ro phải nhận diện

| Nguy cơ | Security Engineer cần làm | Ai quyết định phạm vi? |
| --- | --- | --- |
| User An gửi request trực tiếp xem đơn của người khác | Test authorization theo account/order/tenant | Product/Data Owner đặt quy tắc; Privacy xác minh nếu liên quan quyền |
| Export hồ sơ An kèm số điện thoại Bình | Redaction/field filtering và test nhiều chủ thể | Privacy/Legal xem quyền của An và Bình |
| Vendor email có danh sách quảng cáo sau withdrawal | Kiểm soát vendor instruction, trạng thái và bằng chứng | Privacy/Legal và owner quyết định phần cần dừng/xóa |
| Warehouse tạo lại advertising segment | Purpose gate ở batch và recheck version | Product/Privacy duyệt mục đích, Data triển khai |
| Chứng từ được giữ quá rộng | Kiểm soát quyền truy cập/retention kỹ thuật | Finance/Data Owner và Privacy/Legal xác minh nghĩa vụ |
| Backup restore khôi phục hồ sơ đã xóa | Restore guard và kiểm thử DR | SRE triển khai, Privacy xác định phạm vi |

### 22.3. Bảng triển khai

| Điểm kiểm soát | Đầu vào | Hành động | Bằng chứng |
| --- | --- | --- | --- |
| API order | Caller + order ID + tenant | Kiểm tra ownership/authorization | Wrong-subject test |
| DSAR export | Case đã duyệt + subject mapping | Trích đúng dữ liệu, lọc dữ liệu người khác | Export review trên dữ liệu giả |
| Marketing event producer | Purpose + consent/current policy | Không phát khi điều kiện không đủ | Network/queue negative test |
| Vendor deletion | Instruction ID + scope | Gửi an toàn, theo dõi outcome | ACK/EXECUTED/VERIFIED |
| Data warehouse consumer | Current scope/version | Không tạo segment ngoài mục đích | Replay/race test |
| Backup restore | Snapshot + deletion state | Chặn tái tạo sai phạm vi | Recovery drill |

### 22.4. Kết luận thực hành

Security Engineer không thay An thực hiện quyền, không tự quyết xóa hóa đơn, nhưng là người có thể chứng minh hệ thống **không trả sai người, không xuất quá mức, không báo vendor đã xong khi chưa xong và không tái tạo hồ sơ từ job cũ**.

## 23. Case study: nền tảng học trực tuyến và dữ liệu cá nhân hóa

### Bối cảnh

Nền tảng lưu tiến độ học, lịch sử xem, chủ đề quan tâm; có nhà cung cấp analytics và một mô hình gợi ý. Product muốn cải thiện tỷ lệ hoàn thành bằng gợi ý cá nhân hóa. Một số học viên từ chối hoạt động cá nhân hóa dựa trên consent trong tình huống giả định.

### Phân tách mục đích và kiểm soát

| Hoạt động | Mục đích minh họa | Kiểm soát của Security Engineer |
| --- | --- | --- |
| Ghi tiến độ đã học | P-LEARN theo điều kiện riêng đã xác minh | API auth, bảo vệ dữ liệu, giới hạn role, log tối thiểu |
| Tổng hợp tỷ lệ hoàn thành | P-METRIC | Field/schema review, giảm nhận diện, query permission |
| Tạo gợi ý cá nhân hóa | P-RECOMMEND, cần đánh giá điều kiện riêng | Purpose gate, choice state/version nếu dựa consent |
| Gửi event tới analytics vendor | Theo mục đích đã phê duyệt | Recipient/field allowlist, egress monitoring |
| Dùng tiến độ huấn luyện mô hình mới | P-TRAIN-MODEL (chưa tự động được duyệt) | Chặn pipeline chờ review, kiểm tra lineage và nguồn |

### Sự cố giả định

Consent service timeout. Frontend vẫn khởi động SDK, backend cho batch chạy với cache từ hôm trước, một số học viên đã WITHDRAWN. Security Engineer cần yêu cầu chặn tracking ở client, recheck ở consumer, version monotonic, giám sát request thực và điều tra dữ liệu đã chuyển. Nếu tính năng gợi ý không hoạt động, **không có lý do tự động dừng toàn bộ bài học hợp lệ**, có thể hiển thị danh mục chung.

### Tiêu chí kiểm thử

1. Không có request cá nhân hóa khi trạng thái không đủ điều kiện.
2. Bản ghi WITHDRAWN mới không bị GRANTED cũ ghi đè.
3. Job chờ không phát sự kiện sau khi trạng thái thay đổi trái phạm vi.
4. User A không đọc tiến độ User B.
5. Chỉ trường và recipient thuộc scope được gửi ra ngoài.
6. Dữ liệu lỗi và request thử không nằm trong log ở dạng raw PII.
7. Những hoạt động học tập độc lập có căn cứ riêng vẫn hoạt động đúng.

## 24. Artefact và bằng chứng Security Engineer nên bàn giao

| Artefact | Nội dung | Người sử dụng |
| --- | --- | --- |
| Security/privacy architecture note | Data flow, trust boundary, dữ liệu, quyền, điểm kiểm tra | Engineering, Privacy, Data Owner |
| Threat model / risk register | Threat, tác động, control, owner, residual risk | Security, Product, Privacy |
| IAM matrix | Vai trò/service, dataset, operation, tenant/scope, phê duyệt | App/Platform, Access Review |
| Data classification & handling policy | Nhóm dữ liệu và yêu cầu bảo vệ kỹ thuật | Data, SRE, vendor |
| Field/recipient contract | Dữ liệu nào ra khỏi hệ thống, sang ai, cho việc gì | Backend, vendor, QA |
| Secure logging specification | Event cần ghi, PII bị cấm, quyền đọc, retention | SRE, SOC, App teams |
| Test evidence | Wrong-subject, negative consent, export, retention, restore | QA, Release, audit |
| Incident playbook | Triage, containment, evidence, escalation, owner | SOC, Privacy Operations |
| DSAR security checklist | Identity, authorization, export filtering, deletion verification | Support, Privacy, Engineering |
| Vendor security review | API/channel, credentials, subprocessor, backup, handling | Procurement, Legal/Privacy |
| PIA/DPIA security input | Biện pháp, hiệu quả kiểm soát và rủi ro còn lại | Privacy, lãnh đạo phê duyệt |
| Exceptions register | Thiếu control nào, thời hạn khắc phục, người chấp nhận | Risk Owner, Security |

### Thế nào là bằng chứng có giá trị?

Một dòng checklist “Đã mã hóa” chưa đủ. Bằng chứng tốt gắn với **phạm vi và phương pháp**: tài nguyên nào, loại khóa/cơ chế nào, ai có quyền, kiểm thử ra sao, ngày review, điểm nào chưa bao phủ. Tương tự “Đã xóa dữ liệu” cần phân biệt nguồn, bản sao, vendor và kết quả đã xác minh.

### Việc nào không nên ghi

Không chép mật khẩu, token, ảnh giấy tờ, nội dung tin nhắn hoặc toàn bộ tập dữ liệu cá nhân vào hồ sơ review chỉ để chứng minh đã kiểm tra. Dùng ID tham chiếu và quyền truy cập hạn chế; nếu cần bằng chứng dữ liệu thật, phải có quy trình và thời hạn bảo vệ riêng.

## 25. Ví dụ kỹ thuật: kiểm tra truy cập và mục đích trước xử lý

Một API đọc hồ sơ học viên cần kiểm tra **ai gọi**, **đọc dữ liệu nào**, **cho operation và mục đích nào**, **trong tenant nào**, **điều kiện xử lý nào cần thiết**. Security Engineer nên review chính sách, điểm cưỡng chế và bài kiểm thử chống bỏ qua.

### 25.1. Giả mã TypeScript

~~~typescript
type ProcessingIntent = {
  tenantRef: string;
  subjectRef: string;
  datasetId: string;
  purposeId: string;
  operation: "READ" | "EXPORT" | "AGGREGATE";
  recipientRef: string;
};

type GateDecision =
  | { status: "ALLOW"; policyVersion: number }
  | { status: "DENY"; reason: string }
  | { status: "REVIEW"; reason: string };

async function authorizeProcessing(
  principal: VerifiedPrincipal,
  intent: ProcessingIntent
): Promise<GateDecision> {
  if (!principal.isAuthenticated) {
    return { status: "DENY", reason: "NOT_AUTHENTICATED" };
  }

  // Server có trách nhiệm liên kết principal với tenant và subject.
  if (!await serverSideAuthorization(principal, intent)) {
    return { status: "DENY", reason: "NOT_AUTHORIZED" };
  }

  const policy = await getApprovedPurposePolicy(intent.purposeId);
  if (!policy) {
    return { status: "REVIEW", reason: "UNKNOWN_PURPOSE" };
  }

  if (!policy.matchesDatasetOperationRecipient(intent)) {
    return { status: "DENY", reason: "OUT_OF_SCOPE" };
  }

  const basisResult = await evaluateApprovedConditions(policy, intent);
  if (basisResult === "UNKNOWN") {
    return { status: "REVIEW", reason: "CONDITIONS_UNKNOWN" };
  }
  if (basisResult !== "SATISFIED") {
    return { status: "DENY", reason: "CONDITIONS_NOT_MET" };
  }

  if (policy.requiresConsent) {
    const choice = await getAuthoritativeConsent(
      intent.subjectRef, intent.purposeId
    );
    if (!choice || choice.status !== "GRANTED" ||
        !choice.matchesApprovedScope(intent, policy) ||
        choice.withdrawnOrSuperseded) {
      return { status: "DENY", reason: "CONSENT_NOT_VERIFIED" };
    }
  }

  return { status: "ALLOW", policyVersion: policy.version };
}

async function handleRequest(
  principal: VerifiedPrincipal,
  intent: ProcessingIntent
) {
  let decision: GateDecision;
  try {
    decision = await authorizeProcessing(principal, intent);
  } catch {
    decision = { status: "REVIEW", reason: "DEPENDENCY_FAILURE" };
  }

  auditDecisionMetadataOnly(intent, decision);

  if (decision.status !== "ALLOW") {
    return { status: "NOT_PROCESSED" };
  }

  // Production cần xử lý race giữa quyết định và side effect:
  // recheck/transaction/version ràng buộc với policy và choice.
  return executeApprovedOperationWithVersionCheck(intent, decision);
}
~~~

### 25.2. Security Engineer cần review những gì?

1. **Không tin principal do client khai:** phải lấy từ xác thực đáng tin.
2. **Ràng buộc tenant và subject:** không chỉ so một record ID hoặc vai trò chung.
3. **Policy version:** kiểm tra đúng bản đã phê duyệt và vẫn hợp lệ trước side effect.
4. **Không tự đổi căn cứ:** nếu yêu cầu dựa trên consent nhưng không xác minh được, không chuyển thành “lợi ích công ty” để tiếp tục xử lý.
5. **Tách operation:** export cho vendor không đồng nghĩa được phép read mọi trường.
6. **Lỗi không cho phép mặc định:** UNKNOWN/REVIEW chặn side effect rủi ro cho mục đích đang xét.
7. **Không lộ chi tiết từ response:** error không cho biết có dữ liệu của người khác.
8. **Audit tối thiểu:** không ghi request payload hoặc dữ liệu học viên vào log chỉ để biết decision.
9. **Khả năng test:** có thể mô phỏng wrong tenant, missing purpose, stale choice và dependency timeout.

**Giới hạn:** Đây là pseudocode phụ thuộc các hàm chưa được triển khai, không phải giải pháp production. Vai trò xác nhận điều kiện pháp lý thuộc người có thẩm quyền; kiểm soát xác thực, race, transaction, dữ liệu dẫn xuất và vendor cần thiết kế chi tiết theo hệ thống.

## 26. Mẫu hồ sơ kiểm soát Security Engineer dành cho một tính năng

Mẫu YAML sau chỉ minh họa cách kết nối quyết định Privacy, kiểm soát kỹ thuật và bằng chứng. Các giá trị review/approval trong ví dụ không có ý nghĩa đã được phê duyệt trong hệ thống thật.

~~~yaml
feature_id: "learning-recommendation-demo"
service_name: "SECURITY_DATA_PROTECTION_PRIVACY"
business_owner: "Learning Product"
privacy_owner: "Privacy Operations"
security_owner: "AppSec Team"
purpose:
  id: "P-RECOMMEND"
  description: "Gợi ý nội dung học dựa trên tiến độ và lựa chọn"
  legal_review_status: "pending_real_approval"
  scope_version: "scope-3"
data:
  subject_group: "learners"
  categories:
    - "learning_progress"
    - "selected_interests"
  inventory_refs:
    - "DS-COURSE-PROGRESS"
    - "DS-USER-INTERESTS"
  prohibited_extra_fields:
    - "home_address"
    - "government_identifier"
actors_and_access:
  approved_workloads:
    - "recommendation-api"
    - "recommendation-worker"
  privileged_access: "time_bound_and_reviewed"
  tenant_binding: "required"
approved_recipients:
  - "internal-recommendation-service"
security_controls:
  server_side_authorization: true
  purpose_and_scope_gate: true
  authoritative_choice_check_if_required: true
  recheck_before_side_effect: true
  idempotency_and_versioning: true
  field_and_recipient_allowlist: true
  encryption_in_transit_and_at_rest: true
  key_and_secret_access_review: true
  metadata_only_audit: true
  isolated_test_environment: true
failure_behavior:
  unknown_policy: "REVIEW_AND_BLOCK_THIS_PURPOSE"
  consent_unavailable: "BLOCK_IF_CONSENT_BASED"
  vendor_unavailable: "NO_UNAPPROVED_EXPORT"
  wrong_tenant: "DENY"
data_lifecycle:
  retention_policy_ref: "pending_privacy_review"
  deletion_owner: "Data Platform"
  downstream_reconciliation: "required"
  restore_guard: "required_where_applicable"
evidence:
  threat_model: "pending"
  authorization_negative_tests: "pending"
  sdk_network_tests: "pending"
  vendor_field_contract_test: "pending"
  deletion_recovery_test: "pending"
risk_and_review:
  residual_risk_owner: "designated_risk_owner"
  open_items: []
  review_triggers:
    - "new_field"
    - "new_purpose"
    - "new_vendor"
    - "new_model"
    - "incident_or_policy_change"
~~~

### Cách sử dụng mẫu

Product nhập mục đích, dữ liệu và nhu cầu; Privacy/Legal xác minh điều kiện và retention; Security Engineer mô tả control/verification; Engineering/Data triển khai; SRE/Vendor xác nhận bản sao và vận hành. Khi một field quan trọng còn trạng thái **pending**, không được tự hiểu là “approved” để phát hành phần xử lý có rủi ro tương ứng.

### Review một thay đổi cụ thể

Nhóm Data muốn bổ sung lịch sử nhấp chuột vào mô hình. Security Engineer cập nhật data flow, kiểm tra có mục đích và điều kiện phù hợp, đánh giá field/recipient, quyền truy cập, log và biến thể sai lệch. Sau khi Product/Privacy xem phạm vi, Engineering triển khai và QA chạy test. Thay đổi không được chỉ cập nhật mảng data.categories trong YAML mà bỏ các bước còn lại.

## 27. Nhịp làm việc thường xuyên của Security Engineer

### Hằng ngày hoặc theo luồng thay đổi

- Review những thay đổi có dữ liệu cá nhân, authz, SDK, vendor, schema hoặc log.
- Theo dõi cảnh báo truy cập bất thường, secret lộ, misconfiguration và data egress.
- Kiểm tra trạng thái xử lý các lỗ hổng nghiêm trọng và ngoại lệ sắp hết hạn.
- Phối hợp khi có sự kiện quyền chủ thể hoặc sự cố cần bằng chứng kỹ thuật.

### Hằng tuần hoặc theo sprint

- Kiểm tra quyền đặc quyền, các nhóm quyền mở rộng và access review backlog.
- Đối chiếu những luồng dữ liệu mới với inventory/data map, purpose và contract.
- Bổ sung negative test cho API, job, SDK hoặc processor mới.
- Review những tài sản không có owner, secret chưa rotate, retention job lỗi.
- Theo dõi khắc phục rủi ro được ghi trong threat model/PIA.

### Trước mỗi lần phát hành nhạy cảm

- Xác nhận phạm vi xử lý đã được review bởi vai trò có thẩm quyền.
- Kiểm tra server-side authorization, tenant isolation và field allowlist.
- Xem lại log/debug mode, SDK tự động thu, vendor allowlist.
- Thử timeout, stale cache, race, duplicate và fail-safe behavior khi phù hợp.
- Xác nhận rollback và xử lý dữ liệu đã thu/phát sinh nếu rollback code.
- Ghi lại kết quả, residual risk và người có quyền chấp nhận rủi ro.

### Theo đợt định kỳ

- Rà soát data discovery, kho dữ liệu “mồ côi”, bản xuất thủ công và môi trường thử nghiệm.
- Thực hành incident/restore drills, kiểm tra dữ liệu đã xóa không tái sinh.
- Review năng lực DSAR cùng Privacy Operations và nhà cung cấp.
- Cập nhật threat model khi phát sinh tính năng, vùng dữ liệu hoặc nhóm chủ thể mới.

**Không biến cadence thành check-the-box:** một rủi ro đang diễn ra cần xử lý theo mức ảnh hưởng, không đợi đến phiên review định kỳ.

## 28. Chỉ số giúp đánh giá trách nhiệm kỹ thuật

| Chỉ số | Câu hỏi muốn trả lời | Cách sử dụng đúng |
| --- | --- | --- |
| Tỷ lệ API nhạy cảm có authorization negative tests | Người dùng có thể xem/xuất nhầm dữ liệu không? | Đo phạm vi đã kiểm thử, không chỉ số lượng endpoint |
| Tỷ lệ dataset có owner/classification | Tổ chức biết dữ liệu nào cần bảo vệ không? | Phát hiện phần chưa có chủ và ưu tiên khắc phục |
| Số quyền đặc quyền không còn nhu cầu | Least privilege có được duy trì không? | Kết hợp owner nghiệp vụ xác nhận |
| Số secret phát hiện trong code/log | Có kênh lộ thông tin xác thực không? | Phân loại mức ảnh hưởng và khắc phục nhanh |
| Tỷ lệ job cá nhân hóa có purpose/choice check | Điều kiện xử lý có thực thi tại job không? | Test khi consent UNKNOWN/WITHDRAWN và dependency lỗi |
| Số vendor/recipient ngoài data map | Có chia sẻ không được rà soát không? | Điều tra role và hoạt động, không tự gắn nhãn vi phạm |
| Số log chứa dữ liệu canary bị cấm | Error handling có làm lộ PII không? | Dùng giá trị thử, không dùng PII thật |
| Tỷ lệ DSAR có outcome VERIFIED | Có bằng chứng thực thi hay chỉ xác nhận tiếp nhận? | Phân biệt trạng thái per-system |
| Tỷ lệ retention job chạy/hoàn tất đúng | Dữ liệu có được xử lý vòng đời đúng kế hoạch? | Xem lý do lỗi và ngoại lệ hợp lệ |
| Số lần data reappears sau restore/replay | Khôi phục có vi phạm quyết định xóa? | Thử nghiệm trên dữ liệu mô phỏng và kiểm soát |
| Mean time to detect/contain theo loại sự cố | Có phát hiện/giới hạn rủi ro kịp thời không? | Không hy sinh điều tra chính xác để đẹp chỉ số |
| Số finding chưa có owner/deadline | Rủi ro còn tồn tại có được quản trị không? | Gắn mức ưu tiên và trách nhiệm giải trình |

**Không tối ưu sai:** Ít alert không chứng minh ít rủi ro nếu logging bị tắt; “100% mã hóa” không chứng minh thu thập đúng mục đích; “100% ticket đóng” không chứng minh dữ liệu đã xóa. Kết hợp số liệu với test và review thực tế.

## 29. Sai lầm phổ biến khi giao trách nhiệm cho Security Engineer

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| “Có Security rồi thì privacy đã ổn” | Bỏ sót mục đích, minh bạch, quyền và căn cứ | Rõ vai trò Privacy/Legal, Product, Data Owner |
| “Cứ mã hóa là được thu dữ liệu” | Thu/lưu quá mức hoặc dùng sai mục đích | Kiểm tra nhu cầu và field contract trước bảo mật |
| Security tự quyết legal basis | Kết luận ngoài thẩm quyền chuyên môn | Chuyển Privacy/Legal quyết định, kỹ thuật thực thi |
| Data Owner tự cấp admin cho mọi analyst | Quyền rộng, khó giải trình | IAM least privilege và access review có phê duyệt |
| Chỉ có UI permission | API/job vẫn có thể đọc/xuất | Enforce server-side và kiểm thử trực tiếp |
| Nhầm authentication với authorization | Đăng nhập đúng nhưng xem sai người | Kiểm tra subject, record và tenant trên mỗi thao tác |
| Một purpose_id khai báo tự do | Job gắn nhãn “analytics” để dùng mọi dataset | Policy đã duyệt, scope, output và recipient checks |
| Đưa toàn bộ payload vào audit | Tạo kho PII mới và rủi ro log | Structured logs, redaction, retention |
| Tin “vendor có chứng chỉ” thay kiểm tra thực tế | Không biết payload, subprocessor hoặc hành vi xóa | Review kỹ thuật/hợp đồng và test thực |
| API trả 202 rồi báo quyền đã hoàn thành | Dữ liệu có thể còn ở vendor | Theo dõi ACK, EXECUTED, VERIFIED |
| Xóa database chính rồi dừng | Warehouse, index, cache hoặc backup còn dữ liệu | Data map, deletion orchestration, restore guard |
| Để legacy job replay mọi event | Tái sinh hồ sơ sau withdrawal | Versioned policy và consumer recheck |
| Coi nhóm tổng hợp là ẩn danh tuyệt đối | Có thể nhận diện lại qua nhóm nhỏ/nguồn khác | Đánh giá tái nhận diện, giảm chi tiết |
| Dùng dữ liệu production cho test không kiểm soát | Mở rộng xử lý và sao chép | Dữ liệu mô phỏng, phân quyền, kiểm soát test |
| Khi xảy ra sự cố chỉ sửa cấu hình | Không xác định dữ liệu đã bị tác động | Incident workflow và bằng chứng về phạm vi |
| Security nhận mọi việc nên không ai có quyền quyết định | Chậm xử lý, thiếu accountability | RACI và risk owner rõ, escalation |

## 30. Bài tập thực hành

### Bài tập A — API tra cứu hồ sơ bị lỗi quyền

Hệ thống hỗ trợ khách hàng cho phép nhân viên nhập số đơn hàng để xem thông tin người mua và người nhận. Nhân viên có vai trò SUPPORT, nhưng API chỉ kiểm tra vai trò, không đối chiếu ticket được giao.

**Yêu cầu:**

1. Vẽ trust boundary từ Support UI đến API, database và log.
2. Viết các điều kiện authorization cần có, bao gồm quan hệ ticket–subject và tenant.
3. Phân biệt việc Product/Data Owner quyết định quyền nghiệp vụ với Security Engineer thiết kế kiểm tra.
4. Viết ít nhất năm negative tests, gồm nhân viên không phụ trách ticket, sai tenant và đổi record ID.
5. Mô tả audit metadata tối thiểu mà không chép số điện thoại/địa chỉ vào log.

**Gợi ý:** Có role SUPPORT chưa đủ. Phải xác minh scope thực tế và giảm trường hiển thị; câu hỏi người nhận hàng có quyền gì phải được Privacy/Legal đánh giá riêng.

### Bài tập B — Theo dõi hành vi học viên qua SDK

Một ứng dụng học muốn đo tỷ lệ hoàn thành. SDK mới tự gửi mã thiết bị, ID học viên và URL bài học vào nền tảng phân tích. Product cho rằng chỉ đo thống kê, Privacy chưa review payload, còn Security thấy traffic có TLS.

**Yêu cầu:**

1. Lập bảng dự kiến–thực tế về dữ liệu, mục đích và bên nhận.
2. Xác định rủi ro không được giải quyết bởi TLS.
3. Đề xuất biện pháp tối thiểu hóa sự kiện, trường và tính nhận diện.
4. Viết test network trước/sau lựa chọn phù hợp với điều kiện xử lý.
5. Lập trình tự trách nhiệm Product–Privacy–Security–Engineering trước khi bật SDK.

**Gợi ý:** Không gọi dữ liệu là ẩn danh chỉ vì hiển thị thống kê; cần xem payload và khả năng liên kết tới người học, điều kiện và hoạt động thật ở vendor.

### Bài tập C — Yêu cầu xóa liên quan ba hệ thống

Người dùng yêu cầu xóa hồ sơ quảng cáo. CRM nội bộ đã xử lý, data warehouse còn segment gắn ID, nhà gửi email trả HTTP 202 và backup sẽ được khôi phục trong lần diễn tập tới.

**Yêu cầu:**

1. Lập data map và ma trận xóa/giữ có review.
2. Phân biệt RECEIVED, ACKNOWLEDGED, EXECUTED, VERIFIED.
3. Viết ba biện pháp chặn dữ liệu tái sinh từ job hoặc restore.
4. Xác định phần Security Engineer chịu trách nhiệm và phần cần Privacy/Legal quyết định.
5. Viết phản hồi kỹ thuật cho DSAR Operations nêu rõ điểm đã/chưa xác minh.

**Gợi ý:** Không hứa “xóa hoàn toàn” khi vendor mới ACK; không tự xóa chứng từ có nghĩa vụ hợp lệ, cũng không giữ mọi dữ liệu vì lý do chung chung.

### Bài tập D — Ứng dụng nhiều tenant và data export

Hai doanh nghiệp A và B dùng một SaaS. Mỗi bên có khách hàng với ID số 1007. Một endpoint export cho phép truyền tenantId trong query parameter, trong khi token chỉ chứng minh người dùng đã đăng nhập.

**Yêu cầu:** Viết threat model, xác định kiểm soát ràng buộc tenant ở server, test sai tenant và record ID, chính sách log, hành vi khi IAM timeout và phương án giảm tác động.

**Gợi ý:** Không tin tenantId do client tự khai. Thực thi row-/tenant-level authorization trước khi đọc hoặc xuất, không tiết lộ việc record tồn tại ở tenant khác.

### Bài tập E — Mô hình AI sử dụng thêm dữ liệu không có trong thiết kế

Nhóm Data muốn huấn luyện mô hình rủi ro bỏ học bằng tiến độ, hành vi click và nội dung ticket hỗ trợ. Ban đầu purpose register chỉ mô tả tiến độ và gợi ý nội dung; chưa có đánh giá cho nội dung ticket và dữ liệu người liên quan trong ticket.

**Yêu cầu:**

1. Lập source–transform–model–output lineage.
2. Đánh giá những trường, bên nhận, quyền và rủi ro nhận diện cần xem.
3. Đề xuất điểm cần chặn pipeline trước khi review mục đích mới.
4. Phân định ai đánh giá tính cần thiết, căn cứ, quyền và tác động; ai kiểm chứng kỹ thuật.
5. Viết hai test dữ liệu thừa không đi vào training và một test model/log không tiết lộ nội dung thật.

**Gợi ý:** Security Engineer không tự hợp thức hóa mục đích mới bằng cách đổi nhãn “cải thiện dịch vụ”; Privacy/Legal và Product phải review, Security/Data triển khai kiểm soát.

### Bài tập F — Ứng phó bucket cloud bị công khai

Một kho lưu ảnh học viên bị đổi cấu hình cho phép public read trong 40 phút. Có cloud access logs nhưng chưa chắc ghi đầy đủ tải xuống. SRE đã sửa cấu hình và muốn đóng incident ngay.

**Yêu cầu:**

1. Xác định loại dữ liệu, nhóm người, thời điểm và mức độ chắc chắn của bằng chứng.
2. Nêu hành động containment và kiểm tra cấu hình tương tự.
3. Đề xuất phương án điều tra an toàn, hạn chế sao chép ảnh thật.
4. Phân biệt điều Security xác minh được với nghĩa vụ thông báo do Privacy/Legal đánh giá.
5. Viết checklist regression cho IaC và cấu hình public access.

**Gợi ý:** Sửa cấu hình là bước containment, chưa tự chứng minh không có dữ liệu bị truy cập. Báo cáo rủi ro theo dữ kiện quan sát và điểm chưa xác minh.

### Thang đánh giá bài tập

Mỗi tiêu chí cho **0 = chưa nêu, 1 = nêu nhưng thiếu bằng chứng, 2 = có phạm vi/owner/test rõ**:

| Tiêu chí | Minh chứng khi đạt 2 |
| --- | --- |
| Phạm vi dữ liệu và mục đích | Biết nhóm chủ thể, dataset, hoạt động, bên nhận |
| Ranh giới vai trò | Phân biệt Security, Product, Privacy/Legal, Data/SRE |
| Threat/risk modeling | Có kịch bản, hậu quả, kiểm soát và điểm mù |
| Kiểm soát kỹ thuật | IAM, field/purpose gate, encryption/log và lifecycle thích hợp |
| Bằng chứng kiểm thử | Có negative tests và quan sát tại nơi side effect |
| Khôi phục/vận hành | Có owner, trạng thái, escalation và phản hồi trung thực |

**Mục tiêu tự học gợi ý 10/12 điểm.** Điểm này không phải chứng nhận tuân thủ pháp lý hoặc chứng chỉ an toàn.

## 31. Checklist bàn giao của Security Engineer trước khi release

- [ ] Mục đích xử lý, người phụ trách và phạm vi dữ liệu đã được mô tả.
- [ ] Những quyết định pháp lý còn mở đã được chuyển Privacy/Legal; không tự giả định phê duyệt.
- [ ] Data flow, trust boundary, dataset và bên nhận đã được ghi nhận.
- [ ] Có threat model bao gồm lỗi có/không có kẻ tấn công và tác động tới chủ thể.
- [ ] API có server-side authentication và authorization, không chỉ UI filter.
- [ ] Đã kiểm thử wrong-subject, wrong-tenant, horizontal/vertical privilege escalation.
- [ ] Quyền dữ liệu theo vai trò/tác vụ/thời gian là tối thiểu; privileged access có owner.
- [ ] Dữ liệu và secret được bảo vệ trên đường truyền, lưu trữ, backup và trong môi trường test theo rủi ro.
- [ ] API/queue/schema không ghi trường ngoài phạm vi đã được duyệt.
- [ ] SDK phía client không tự phát dữ liệu thuộc mục đích cần consent trước khi đủ điều kiện.
- [ ] Khi lựa chọn bị rút hoặc policy đổi, worker và vendor không dùng trạng thái cũ trái phạm vi.
- [ ] Log và crash report không chứa raw PII, token hoặc request body thừa.
- [ ] Audit ghi đúng decision/outcome, có quyền truy cập và retention.
- [ ] Vendor/recipient có kênh, quyền, field contract và subprocessor map đã review.
- [ ] DSAR export được giới hạn đúng chủ thể và không lộ dữ liệu người khác.
- [ ] Quy trình xóa có per-system status, xử lý lỗi và xác minh, không chỉ chạy lệnh tại DB chính.
- [ ] Retention job và restore guard được kiểm thử để tránh giữ/tái sinh dữ liệu trái phạm vi.
- [ ] Dữ liệu dẫn xuất/AI và model mới có lineage cùng trigger review.
- [ ] Sự cố liên quan dữ liệu cá nhân có luồng escalation tới Privacy/Legal, Product và owner.
- [ ] Có fault-injection/negative tests cho dependency timeout, cache stale, duplicate, replay và vendor failure.
- [ ] Các residual risks có người chịu trách nhiệm và quyết định có thẩm quyền.
- [ ] Chứng cứ không tự tạo thêm kho dữ liệu cá nhân.

### Tiêu chí review

Chọn một operation có dữ liệu cá nhân, một người chưa tham gia thiết kế phải lần được:

**Purpose/Policy → subject/dataset → actor và quyền → nơi lưu và data flow → kiểm soát → test lỗi → side effect → bên nhận/bản sao → retention/quyền → evidence và owner**.

Nếu thiếu một mắt xích, ghi trạng thái **chưa xác minh**, mức rủi ro và người phụ trách. Một checklist được tick hết nhưng không có bằng chứng hoặc có quyết định pháp lý chưa rõ thì chưa đủ cho kết luận toàn diện.

## 32. Câu hỏi tự kiểm tra

1. Security Engineer bảo vệ dữ liệu cá nhân khác gì với người quyết định mục đích xử lý?
2. Vì sao mã hóa tốt không chứng minh rằng việc thu dữ liệu là cần thiết và hợp lệ?
3. Khi nào phải liên hệ Privacy/Legal thay vì tự quyết cơ sở xử lý?
4. Data inventory, data flow và lineage hỗ trợ Security Engineer khác nhau thế nào?
5. Một nhân viên Support đăng nhập thành công có được xem mọi hồ sơ không?
6. Vì sao tenant isolation phải có ở server thay vì chỉ UI?
7. Những loại dữ liệu nào dễ vô tình đi vào log lỗi?
8. Khi consent service timeout, điều gì cần xảy ra với một job cá nhân hóa dựa trên consent?
9. Vì sao worker cần kiểm tra lại trạng thái trước khi phát dữ liệu từ queue?
10. API vendor trả HTTP 202 chứng minh được điều gì, và chưa chứng minh được điều gì?
11. Một request xóa tài khoản có thể ảnh hưởng những bản sao/dataset nào?
12. Vì sao backup restore có thể làm quyền xóa trở nên không hiệu quả?
13. Bút danh, mã hóa và ẩn danh có phải cùng một khái niệm không?
14. Security Engineer đóng góp gì trong PIA/DPIA?
15. Security có thể khẳng định “không có dữ liệu bị truy cập” khi log chưa được bật đầy đủ không?
16. Khi cloud bucket bị public, Security và Privacy/Legal phân công ra sao?
17. Khi một model dùng nguồn dữ liệu mới, những trigger review nào cần kích hoạt?
18. Một bảng RACI tốt cần làm rõ những quyết định và trách nhiệm nào?
19. Những negative tests quan trọng nhất trước khi phát hành API xuất dữ liệu là gì?
20. Vì sao chỉ số ít cảnh báo hoặc 100% ticket đóng có thể gây hiểu nhầm?

**Gợi ý trả lời:** Security Engineer chịu trách nhiệm về kiến trúc và kiểm chứng các kiểm soát bảo vệ, còn mục đích, điều kiện và ngoại lệ cần vai trò có thẩm quyền khác. Inventory chỉ ra dữ liệu, flow chỉ ra đường truyền, lineage chỉ ra nguồn–dẫn xuất. Kiểm tra phân quyền phải tại server theo người và tenant. Consent/policy không rõ không cấp quyền mới cho tác vụ phụ. Vendor ACK chưa chứng minh đã xử lý. DSAR/retention cần xóa và xác minh xuyên hệ thống, kể cả backup/restore. Sự cố cần bằng chứng kỹ thuật và đánh giá tác động cùng Privacy/Legal, không kết luận chỉ từ một log hoặc dashboard.

## 33. Tài liệu tham khảo và đọc thêm

1. **EU GDPR — Regulation (EU) 2016/679**, đặc biệt Điều 5 (nguyên tắc xử lý), Điều 25 (bảo vệ dữ liệu theo thiết kế và mặc định), Điều 28 (bên xử lý), Điều 32 (bảo mật xử lý), cùng những điều về quyền và nghĩa vụ phù hợp: [EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/).
2. **NIST Privacy Framework**, hỗ trợ nhận diện/quản lý rủi ro quyền riêng tư trong hoạt động của tổ chức: [NIST Privacy Framework](https://www.nist.gov/privacy-framework).
3. **NIST Cybersecurity Framework**, cấu trúc quản trị rủi ro an ninh mạng, nhận diện, bảo vệ, phát hiện, phản hồi và phục hồi: [NIST CSF](https://www.nist.gov/cyberframework).
4. **OWASP**, các hướng dẫn kiểm soát API, lỗi, logging, xác thực và phân quyền: [OWASP Cheat Sheet Series](https://cheatsheetseries.owasp.org/); [OWASP API Security](https://owasp.org/www-project-api-security/).
5. **Việt Nam — Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15** và **Nghị định 356/2025/NĐ-CP**, tham khảo văn bản chính thức: [Công báo Chính phủ](https://congbao.chinhphu.vn/van-ban/luat-so-91-2025-qh15-45578.htm), [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=216387&pageid=27160).

Khi áp dụng trong một tổ chức thật, kiểm tra **bản pháp luật đang có hiệu lực, chế độ áp dụng, quy định chuyên ngành, trách nhiệm theo vai trò và hợp đồng**. Những mô hình RACI, giả mã và checklist là tài liệu đào tạo, không tự thay thế quyết định pháp lý, kiến trúc có kiểm chứng hoặc phê duyệt rủi ro.

## 34. Ghi nhớ và áp dụng

**Security Engineer là người giúp những cam kết bảo vệ dữ liệu cá nhân trở thành cơ chế kỹ thuật thực tế, chứ không phải người một mình quyết định mọi quyền và nghĩa vụ liên quan đến dữ liệu.** Công việc cần đi xuyên vòng đời: hiểu dữ liệu và mục đích, xác định trust boundary, triển khai quyền tối thiểu, mã hóa và log phù hợp, kiểm tra xử lý/chia sẻ, hỗ trợ quyền chủ thể, bảo đảm retention/xóa/backup, phát hiện sự cố và cung cấp bằng chứng.

Trong tính năng tiếp theo, hãy lấy **một luồng dữ liệu cá nhân có ít nhất hai hệ thống và một bên nhận**. Vẽ data flow, viết ba threat scenarios, phân trách nhiệm Product–Privacy–Security–Engineering, chọn ít nhất năm kiểm soát và thực hiện **hai negative tests cùng một bài thử recovery**. Khi bạn có thể chứng minh dữ liệu không đi sai người hoặc sai mục đích, yêu cầu quyền không bị bỏ sót và rủi ro còn lại có owner rõ, bạn đã thực hiện được trách nhiệm cốt lõi của một Security Engineer trong *Privacy by Design*.
