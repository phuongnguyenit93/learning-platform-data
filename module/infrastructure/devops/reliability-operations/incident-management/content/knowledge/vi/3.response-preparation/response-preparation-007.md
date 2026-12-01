# Chuẩn bị quyền truy cập, tài khoản khẩn cấp và cơ chế kiểm soát

> **Chương:** Chuẩn bị ứng phó  
> **Học phần:** DEVOPS_INCIDENT_MANAGEMENT — Quản lý sự cố dịch vụ

Lúc 02:13, hệ thống đăng nhập tập trung (SSO) của tổ chức gặp sự cố. Khách hàng bắt đầu không đăng nhập được; đồng thời người trực không thể mở dashboard, truy cập nền tảng quản lý cloud hoặc đọc runbook vì tất cả đều phụ thuộc cùng hệ thống định danh. Một kỹ sư biết cách khôi phục dịch vụ nhưng chỉ có quyền xem; người có quyền thay đổi đang nghỉ và phải chờ người khác phê duyệt qua chính SSO đã lỗi. **Không có đường truy cập hợp lệ, năng lực kỹ thuật không chuyển thành hành động khôi phục được.**

Ngược lại, cấp sẵn quyền quản trị toàn hệ thống cho mọi người trực có thể tạo rủi ro nghiêm trọng: thao tác nhầm, lộ thông tin khách hàng, thay đổi không có dấu vết hoặc tài khoản bị chiếm đoạt. Vì vậy, chuẩn bị ứng phó cần giải quyết **hai mục tiêu đồng thời**:

1. **Availability of access:** Khi xảy ra incident, đúng người có thể nhanh chóng sử dụng quyền cần thiết để xác minh, giảm thiểu và khôi phục.
2. **Security and accountability:** Quyền được giới hạn theo nhu cầu, có định danh người sử dụng, phê duyệt thích hợp, thời hạn, ghi nhật ký, giám sát và thu hồi.

Bài này hướng dẫn cách thiết kế **quyền vận hành bình thường**, **quyền nâng tạm thời** và **tài khoản/cơ chế khẩn cấp (break-glass)** trong học phần DEVOPS_INCIDENT_MANAGEMENT. Những cơ chế này hỗ trợ tổ chức Incident Command, điều tra, xử lý sự cố an toàn, truyền thông khẩn, xác nhận khôi phục và cải tiến runbook, chứ không cho phép bỏ qua chính sách bảo mật hay nghĩa vụ bảo vệ dữ liệu.

**Mục tiêu học tập:**

1. Phân biệt danh tính, vai trò, quyền, chứng thực, phiên và các đường cấp quyền trong vận hành production.
2. Xây dựng ma trận quyền theo công việc thực sự cần làm trong phát hiện, điều tra, giảm thiểu và khôi phục.
3. Thiết kế cơ chế cấp quyền tạm thời (just-in-time) và break-glass an toàn khi SSO, PAM hoặc hệ thống liên quan không khả dụng.
4. Đặt điều kiện kích hoạt, người có thẩm quyền, cơ chế xác thực, thời hạn, ghi nhận và thu hồi quyền khẩn.
5. Ngăn rủi ro do quyền quá rộng, tài khoản dùng chung, thao tác dữ liệu nhạy cảm và phụ thuộc vòng giữa hệ thống ứng phó với hệ thống bị lỗi.
6. Diễn tập toàn bộ hành trình **nhận cảnh báo → có quyền → thực hiện biện pháp được phép → ghi chứng cứ → thu hồi quyền → hậu kiểm**.

## 1. Các thuật ngữ phải được thống nhất

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Identity / Principal** | Danh tính có thể xác thực và được cấp quyền; có thể là người hoặc workload | Nhân sự trực A, service account của automation |
| **Authentication (AuthN)** | Xác minh chủ thể thực sự là ai | Khóa bảo mật, MFA, đăng nhập qua identity provider |
| **Authorization (AuthZ)** | Quyết định chủ thể đã xác thực được phép làm gì | Quyền đọc log, rollback deployment, quản lý khóa |
| **Role / Permission** | Tập quyền gắn với một chức năng hoặc thao tác cụ thể | incident-observer, deployment-rollback-operator |
| **Session / Token** | Phiên hoặc chứng thực có thời hạn được dùng để truy cập tài nguyên | Session quản trị tạm thời có TTL và audit |
| **Least privilege** | Chỉ cấp quyền và phạm vi cần thiết để hoàn thành nhiệm vụ | Được rollback một dịch vụ, không được quản trị toàn tài khoản cloud |
| **Just-in-time access (JIT)** | Quyền được nâng tạm thời khi có nhu cầu hợp lệ, sau đó hết hạn/thu hồi | Nâng quyền 30 phút để khôi phục một cluster |
| **Privileged Access Management (PAM)** | Cơ chế quản lý truy cập đặc quyền: cấp, kiểm soát, ghi nhận, thu hồi | Phê duyệt phiên đặc quyền, truy xuất chứng thực từ vault |
| **Break-glass** | Đường truy cập khẩn đã được phê duyệt và bảo vệ cho trường hợp đường thông thường bị chặn | Danh tính dự phòng độc lập với SSO gặp lỗi |
| **Separation of duties / dual control** | Phân chia trách nhiệm và kiểm soát quyết định nhạy cảm | Một người đề xuất chuyển primary DB, người đủ thẩm quyền khác phê duyệt |
| **Audit trail** | Dữ kiện đủ để tái dựng ai yêu cầu, ai phê duyệt, thao tác gì và kết quả ra sao | Request ID, incident ID, principal, role, thời gian, hành động |

**Phân biệt quan trọng:** Một tài khoản khẩn cấp không đồng nghĩa một tài khoản quản trị root toàn năng. Tùy kiến trúc, break-glass có thể là **một danh tính dự phòng**, **một vai trò khôi phục giới hạn** hoặc **quy trình tiếp cận chứng thực bảo vệ đặc biệt**. Quyền càng rộng thì điều kiện kích hoạt và kiểm soát càng phải nghiêm ngặt.

### 1.1. Quyền truy cập khác năng lực thao tác

Một người có quyền xem dashboard chưa chắc có quyền đọc log chứa dữ liệu nhạy cảm. Người có thể chạy lệnh rollback chưa chắc hiểu migration của database có tương thích phiên bản cũ hay không. Ngược lại, người có đủ kiến thức nhưng thiếu route truy cập cũng không thể khôi phục hệ thống.

Do đó cần kiểm tra **ba yếu tố cùng lúc**:

- **Được phép:** Quyền được cấp đúng tài nguyên và hành động.
- **Có khả năng:** Đã được đào tạo, có runbook và biết điều kiện an toàn.
- **Có thể truy cập khi cần:** AuthN, mạng, thiết bị, công cụ, chứng thực và kênh phê duyệt vẫn hoạt động hoặc có đường dự phòng.

## 2. Bắt đầu từ công việc ứng phó, không bắt đầu từ quyền admin

Một cách chuẩn bị yếu là hỏi “ai cần quyền administrator?”. Cách tốt hơn là liệt kê những **tác vụ cần thiết trong incident** rồi xác định mức quyền tối thiểu, thời hạn và người được ủy quyền.

| Tác vụ trong incident | Đối tượng cần truy cập | Quyền tối thiểu gợi ý | Rủi ro cần kiểm soát |
| --- | --- | --- | --- |
| Xác minh ảnh hưởng người dùng | SLI, dashboard, synthetic test | Đọc telemetry theo dịch vụ/vùng | Không nhìn đủ phân đoạn, dữ liệu có thể chứa PII |
| Điều tra lỗi | Log, trace, metric, config đang chạy | Đọc có giới hạn, che/mã hóa thông tin nhạy cảm | Truy cập dữ liệu cá nhân và bí mật qua log |
| Xác minh thay đổi gần đây | Audit, deployment history, feature flags | Đọc lịch sử và trạng thái config | Đọc nhầm môi trường hoặc thiếu thông tin rollout |
| Rollback dịch vụ | Hệ thống deploy/cluster | Quyền rollback trên đúng dịch vụ/môi trường | Schema không tương thích, rollback gây lỗi dữ liệu |
| Chỉnh giới hạn tải | Gateway, queue, autoscaler | Quyền đổi tham số được runbook cho phép | Gây cạn tài nguyên hoặc chặn người dùng |
| Failover hạ tầng | DNS, load balancer, database, region | Quyền thay đổi cụ thể với phê duyệt phù hợp | Split-brain, replication lag, mất dữ liệu |
| Đối soát dữ liệu | Kho giao dịch, hệ thống reconciliation | Đọc xác minh có kiểm toán, chạy tác vụ chuẩn đã phê duyệt | Lộ dữ liệu, ghi trùng, xóa nhầm |
| Thu hồi chứng thực bị lộ | IAM, secrets, key management | Quyền thu hồi/rotate theo quy trình | Khóa dịch vụ đang hoạt động, gián đoạn dây chuyền |
| Cập nhật người dùng/đối tác | Status page, hệ thống truyền thông | Quyền soạn/phê duyệt/công bố được phân biệt | Công bố thông tin chưa xác minh hoặc nhạy cảm |
| Lưu chứng cứ sau incident | Incident tracker, kho bằng chứng | Ghi vào nơi có audit và thời gian lưu | Mất dấu vết hoặc phát tán bí mật |

Quyền được xác định theo **action + resource + environment + conditions**. Ví dụ “cho phép rollback *checkout-api* tại *production-region-A* khi có incident ID hợp lệ và phiên được phê duyệt” hẹp hơn nhiều so với “quản trị Kubernetes production”.

### 2.1. Ba cấp truy cập vận hành

Có thể dùng khung ba cấp để làm rõ:

| Cấp | Đặc điểm | Khi sử dụng |
| --- | --- | --- |
| **Đọc thường trực có kiểm soát** | Xem dashboard, log đã che dữ liệu, catalog và runbook; được quản lý theo vai trò trực | Điều tra ban đầu, phân cấp ảnh hưởng, xác nhận khôi phục |
| **Quyền thao tác nâng tạm thời (JIT)** | Chỉ cấp khi phát sinh nhiệm vụ; thời hạn và phạm vi hẹp; có audit | Rollback, thay cấu hình, xử lý một nguồn tài nguyên |
| **Quyền khẩn cấp (break-glass)** | Đường đi dự phòng khi cơ chế bình thường bị lỗi hoặc không đáp ứng đủ nhanh trước rủi ro lớn | SSO không hoạt động; quy trình PAM bị chặn; tình huống khôi phục đặc biệt |

Không phải mọi hành động trong một incident đều cần break-glass. **Ưu tiên đường bình thường còn hoạt động** để giảm quyền thừa. Break-glass là ngoại lệ có kiểm soát, không phải đường làm việc hằng ngày nhằm tiết kiệm thao tác phê duyệt.

### 2.2. Từ SLO/RTO đến chuẩn bị quyền

Dịch vụ có mục tiêu phục hồi nhanh nhưng chỉ người quản trị đang nghỉ phép mới đủ quyền thực hiện thao tác an toàn thì kế hoạch khôi phục chưa khả thi. Khi lập kế hoạch phục hồi, phải đo cả **thời gian có được quyền phù hợp**, không chỉ thời gian thao tác sau khi đăng nhập.

Ví dụ, mục tiêu RTO theo kịch bản mất vùng là 60 phút; nếu thời gian trung bình huy động người phê duyệt 45 phút và truy cập vault cần SSO đang lỗi, phương án failover có thể không khả thi. Cần diễn tập đường cấp quyền, xác thực, phê duyệt và quyền dữ liệu cùng quy trình failover kỹ thuật.

## 3. Ma trận quyền theo vai trò

Một ma trận quyền giúp tránh vừa **cấp quá rộng** vừa **không ai làm được việc** trong ca trực.

| Vai trò | Đọc telemetry | Đọc log nhạy cảm | Rollback ứng dụng | Thay đổi dữ liệu/DB | Duyệt thông báo ngoài |
| --- | --- | --- | --- | --- | --- |
| **On-call dịch vụ** | Theo phạm vi sở hữu | Khi có nhu cầu và quyền phù hợp | Qua quyền thường trực giới hạn hoặc JIT | Không mặc định | Không |
| **Technical Lead** | Theo phạm vi điều tra | Theo quyền được cấp | Đề xuất/điều phối thao tác | Đề xuất, phối hợp owner dữ liệu | Không |
| **Đội nền tảng/DB** | Theo hạ tầng sở hữu | Khi phù hợp vai trò | Chỉ với tài nguyên được giao | Qua quy trình có kiểm soát | Không |
| **Incident Commander** | Đọc bức tranh ảnh hưởng | Không mặc định | Điều phối/phê duyệt theo quy trình, không tự động có quyền thực thi | Không mặc định | Điều phối với Communications theo chính sách |
| **Communications Lead** | Đọc impact đã xác minh | Không | Không | Không | Soạn/duyệt/công bố theo phân quyền |
| **Security/privacy** | Theo nhiệm vụ điều tra | Khi được ủy quyền | Theo phạm vi chuyên trách | Có cơ chế kiểm soát riêng | Tham gia kiểm tra nội dung liên quan dữ liệu/bảo mật |
| **Người quản trị break-glass** | Theo tài nguyên được ủy quyền | Chỉ khi cần | Quyền khôi phục đặc biệt có thời hạn và kiểm toán | Quyền cực nhạy cảm cần kiểm soát bổ sung | Không tự động |

Bảng chỉ là **mẫu thiết kế**, không phải một chính sách phân quyền bắt buộc. Ở tổ chức nhỏ, một người có thể kiêm vai trò; tuy vậy cần ghi rõ khi nào người đó **đang điều phối**, khi nào **đang thực thi** và ai đóng vai trò kiểm soát độc lập cho thay đổi rủi ro cao.

### 3.1. Nguyên tắc kỹ thuật khi cấp quyền

- **Role-based access control (RBAC):** Gắn quyền với vai trò, không gán thủ công rộng cho từng cá nhân.
- **Attribute/condition-based controls:** Giới hạn theo tài nguyên, môi trường, thời hạn, trạng thái incident hoặc dấu hiệu xác thực phù hợp khi nền tảng hỗ trợ.
- **Just-in-time / just-enough access:** Chỉ cấp thời gian và tập hành động đủ để hoàn thành nhiệm vụ.
- **Separation of duties:** Với thao tác nguy cơ cao, phân biệt người đề xuất, người chấp thuận và người kiểm chứng khi điều kiện cho phép.
- **Strong authentication:** Sử dụng xác thực mạnh, ưu tiên phương thức chống lừa đảo khi hạ tầng hỗ trợ; bảo vệ chứng thực dự phòng tương xứng độ đặc quyền.
- **No shared daily admin account:** Không dùng chung một tài khoản quản trị làm công cụ trực hằng ngày; truy vết cần gắn danh tính cá nhân hoặc có phương án quy trách nhiệm được kiểm chứng.
- **Default deny:** Quyền nhạy cảm không được cấp chỉ vì người dùng thuộc một kênh chat hoặc biết URL nội bộ.

## 4. Kiểm tra các phụ thuộc của chính đường truy cập

Người vận hành thường kiểm tra tính sẵn sàng của dịch vụ khách hàng nhưng bỏ qua **chuỗi phụ thuộc để mình đăng nhập và khôi phục**.

### 4.1. Sơ đồ một đường truy cập bình thường

~~~mermaid
flowchart LR
    USER["On-call / Technical Lead"] --> DEVICE["Thiết bị & mạng được phê duyệt"]
    DEVICE --> SSO["SSO / Identity Provider"]
    SSO --> MFA["Xác thực mạnh"]
    MFA --> PAM["PAM / cấp quyền JIT"]
    PAM --> TOOL["Cloud / Cluster / DB console"]
    TOOL --> SERVICE["Dịch vụ cần xử lý"]
    PAM --> AUDIT["Audit và cảnh báo truy cập"]
~~~

Đây là đường logic, không phải thứ tự bắt buộc của mọi nền tảng IAM. Khi SSO, mạng riêng, PAM, MFA provider, vault, DNS, certificate hoặc logging cùng phụ thuộc một vùng gặp lỗi, đội trực có thể mất đường điều khiển ngay cả khi hạ tầng phục vụ traffic vẫn hoạt động.

### 4.2. Đặt câu hỏi về lỗi chung (common-mode failure)

| Phụ thuộc | Nếu hỏng, người trực mất gì? | Điều cần chuẩn bị |
| --- | --- | --- |
| **SSO/IdP** | Không thể đăng nhập dashboard, cloud console, chat và runbook | Danh tính dự phòng không cùng điểm lỗi, đường chứng thực có kiểm soát |
| **PAM/JIT approval** | Không cấp được quyền nâng tạm thời | Luồng phê duyệt khẩn độc lập hoặc quyền dự phòng được thiết kế trước |
| **Secret vault/KMS** | Không thể lấy chứng thực cần cho recovery | Phương án khôi phục theo kiến trúc và custody được bảo vệ |
| **MFA provider hoặc thiết bị** | Người có quyền không hoàn tất xác thực | Hệ số xác thực dự phòng đủ mạnh đã đăng ký và thử trước |
| **DNS/VPN/bastion/network** | Không đến được control plane | Đường mạng quản trị thay thế được phê duyệt và bảo vệ |
| **Cloud control plane / IAM** | Không sửa cấu hình hoặc cấp quyền qua API quản trị | Runbook theo kịch bản control plane hỏng; biết giới hạn phương án dự phòng |
| **Logging/SIEM** | Mất hoặc trễ khả năng ghi audit | Bản ghi cục bộ/bù sau khi khôi phục theo chính sách; cảnh báo khi audit gián đoạn |
| **Paging/chat/tracker** | Không lấy phê duyệt, không gọi được người giữ quyền | Kênh liên lạc thay thế đã được kiểm thử, mẫu record dự phòng |

**Tránh vòng phụ thuộc:** Nếu hệ thống IAM đang lỗi mà muốn sửa IAM phải đăng nhập qua IAM, đường khôi phục không còn khả dụng. Tương tự, nếu khóa truy cập khẩn được giữ trong vault bắt buộc SSO đang gặp sự cố, nó không thực sự là đường dự phòng.

### 4.3. Không đồng nghĩa “độc lập” là “không có kiểm soát”

Một đường truy cập khẩn cần **độc lập vừa đủ** so với những điểm lỗi dự kiến, nhưng vẫn phải có xác thực mạnh, quyền giới hạn, giám sát và người chịu trách nhiệm. Không nên giải quyết bài toán phụ thuộc SSO bằng cách tạo một tài khoản không MFA, mật khẩu dùng chung và không ghi log.

Nếu không thể giữ toàn bộ kiểm soát trực tuyến khi công cụ giám sát lỗi, cần thiết kế **bằng chứng bổ sung, custody nhiều người hoặc quy trình ghi chép và kiểm tra hậu kỳ**, được phê duyệt từ trước. Mục tiêu là duy trì khả năng khôi phục mà không mở một đường truy cập vô hình.

## 5. Thiết kế cơ chế nâng quyền tạm thời (JIT)

### 5.1. Chuỗi cấp quyền bình thường

~~~mermaid
flowchart TD
    A["Người trực phát hiện nhu cầu thao tác"] --> B["Định danh incident ID, mục đích, phạm vi và thời hạn"]
    B --> C{"Có quyền thường trực đủ và an toàn?"}
    C -->|"Có"| D["Thực hiện theo runbook và quyền hiện có"]
    C -->|"Không"| E["Yêu cầu JIT với role và resource cụ thể"]
    E --> F{"Đã qua xác thực, chính sách và phê duyệt phù hợp?"}
    F -->|"Không"| G["Bổ sung bằng chứng hoặc chuyển cấp thẩm quyền"]
    F -->|"Có"| H["Cấp phiên tạm thời; audit và giám sát"]
    H --> I["Thực hiện thao tác đã duyệt; ghi kết quả"]
    I --> J["Hết TTL hoặc hoàn tất: thu hồi / đóng phiên"]
    D --> K["Xác minh hiệu quả và cập nhật timeline"]
    J --> K
~~~

**TTL (time to live)** là thời hạn quyền/phiên được cấp. Chọn TTL đủ để thực hiện việc cần làm, nhưng không dài hơn cần thiết; phải xác định cách xử lý khi nhiệm vụ kéo dài. Tăng TTL hoặc cấp lại quyền cần được ghi và đánh giá, không âm thầm chuyển quyền tạm thành quyền thường trực.

### 5.2. Trường tối thiểu của một yêu cầu JIT

| Trường | Nội dung gợi ý |
| --- | --- |
| **request_id / incident_id** | Liên kết yêu cầu với sự cố và bản ghi điều phối |
| **requester identity** | Người thực sự cần thao tác; xác minh theo chính sách |
| **role / permissions** | Tập thao tác tối thiểu cần nâng |
| **resource scope** | Dịch vụ, môi trường, region, cluster, tài nguyên cụ thể |
| **business justification** | Tác động, lý do cấp quyền và phương án thay thế đã cân nhắc |
| **duration / expiry** | Thời hạn dự kiến và thời điểm hết hiệu lực |
| **approver / approval evidence** | Vai trò có thẩm quyền, thời điểm và phạm vi duyệt |
| **constraints** | Điểm truy cập, phiên được giám sát, điều kiện cần dừng |
| **audit reference** | Log của cấp quyền, phiên và thao tác |
| **revoke / verification** | Người xác nhận đã thu hồi và kiểm tra kết quả |

Trong một incident gấp, biểu mẫu phải **ngắn và dễ hoàn thành**, nhưng không được thiếu thông tin khiến về sau không thể biết ai đã thao tác vào production.

### 5.3. Khi JIT không đủ

JIT có thể thất bại khi công cụ phê duyệt, SSO, PAM hoặc mạng đang lỗi. Khi đó người trực cần xác định:

1. Có **quyền đọc thông thường** để tiếp tục điều tra trong lúc chờ không?
2. Có **người khác đã có quyền hợp lệ** mà việc huy động nhanh hơn và ít rủi ro hơn?
3. Mức ảnh hưởng/rủi ro có đáp ứng **điều kiện kích hoạt break-glass** không?
4. Đường break-glass có độc lập với chính thành phần bị lỗi không?
5. Người có thẩm quyền hoặc cơ chế khẩn nào sẽ phê duyệt và ghi nhận việc sử dụng?

Chỉ chuyển sang break-glass khi có lý do phù hợp. Không dùng vì “JIT phải điền thêm một biểu mẫu” nếu hệ thống bình thường vẫn hoạt động.

## 6. Break-glass: Quy tắc trước khi có sự cố

**Break-glass** là quyền khẩn được chuẩn bị, bảo vệ và kiểm thử để xử lý những tình huống không thể dùng đường truy cập bình thường, đặc biệt khi tiếp tục chờ có thể làm tăng thiệt hại hoặc cản trở khôi phục dịch vụ.

### 6.1. Các điều kiện kích hoạt tham khảo

Có thể cho phép sử dụng khi **đồng thời** có:

- **Nhu cầu khẩn hợp lệ:** Khôi phục dịch vụ trọng yếu, ngăn mất/sai dữ liệu, cô lập một rủi ro an ninh hoặc thực hiện công việc khôi phục đã được định nghĩa.
- **Đường thường không khả dụng hoặc không đủ kịp thời:** SSO/PAM/approval path gặp lỗi, không có người có quyền hợp lệ nhận trong giới hạn hỗ trợ, hoặc đường thường gây phụ thuộc vòng.
- **Phạm vi và mục tiêu rõ:** Cần quyền nào, trên tài nguyên nào, dự kiến thực hiện thao tác gì và kiểm tra ra sao.
- **Cơ chế ghi nhận và kiểm soát:** Có cách liên hệ người có thẩm quyền, thông báo kích hoạt, lưu chứng cứ và hậu kiểm theo chính sách.

Nếu có dấu hiệu xâm nhập hoặc tài khoản bị chiếm đoạt, **không tùy tiện sử dụng tài khoản khẩn trong môi trường đang bị nghi ngờ**. Phối hợp Security để bảo vệ chứng thực, lựa chọn điểm truy cập an toàn và bảo toàn chứng cứ.

### 6.2. Những điều break-glass không cho phép

- Không dùng để bỏ qua phê duyệt thay đổi rủi ro cao chỉ vì quá trình phê duyệt bất tiện.
- Không chia sẻ mật khẩu hoặc mã xác thực giữa nhiều người trong chat/cuộc họp.
- Không cấp quyền lâu dài rồi quên thu hồi sau incident.
- Không sử dụng cho tác vụ thường nhật, kiểm thử tự phát hoặc tài khoản cá nhân ngoài phạm vi được phê duyệt.
- Không tắt logging/audit chỉ để thao tác nhanh nếu có phương án an toàn khác.
- Không tự thực hiện thay đổi dữ liệu, quyền riêng tư hoặc thanh toán ngoài runbook và thẩm quyền đã quy định.
- Không coi “có quyền admin” là bằng chứng rằng biện pháp khôi phục đúng hay an toàn.

### 6.3. Các lớp kiểm soát nên có

| Lớp kiểm soát | Mục tiêu | Cách áp dụng |
| --- | --- | --- |
| **Danh tính/custody** | Biết ai được quyền khởi động và ai đã dùng | Gắn danh tính có thể kiểm toán; nếu chứng thực khẩn dùng chung theo giới hạn nền tảng, ghi nhận người nhận và áp dụng kiểm soát bù |
| **Xác thực mạnh độc lập** | Tránh phụ thuộc hệ thống đang lỗi, chống chiếm quyền | Phương thức dự phòng đã đăng ký, giữ trong quy trình bảo vệ thích hợp |
| **Phạm vi quyền tối thiểu khả thi** | Giới hạn blast radius do thao tác hoặc chiếm đoạt | Vai trò khôi phục giới hạn theo account/region/resource khi thiết kế cho phép |
| **Cơ chế phê duyệt khẩn** | Có người chịu trách nhiệm hoặc kiểm soát bù | Pre-authorization theo loại tình huống, dual control khi khả thi, báo ngay cho IC/Security |
| **Thời hạn sử dụng** | Tránh đặc quyền tồn tại vô thời hạn | Phiên ngắn, credential rotation/thu hồi sau dùng, kiểm tra session cũ |
| **Audit bất biến phù hợp** | Phát hiện bất thường và tái dựng hành động | Log đăng nhập, cấp quyền, API changes, đường xuất log độc lập khi có thể |
| **Cảnh báo tức thời** | Không để truy cập khẩn âm thầm | Paging cho đội Security/IAM và IC khi tài khoản được kích hoạt |
| **Định kỳ chứng minh sẵn sàng** | Tài khoản chưa bị khóa/hết hạn/mất thiết bị | Diễn tập ở môi trường hoặc phạm vi an toàn có kiểm soát |
| **Post-use review** | Xác nhận mục đích phù hợp, không còn đặc quyền | Đối chiếu incident ID, log và kết quả; luân chuyển chứng thực khi cần |

Với các quyền **đặc biệt nhạy cảm** như root của cloud account, key management hoặc thao tác primary database, nên áp dụng phương thức custody/dual-control, phân quyền tách biệt và phê duyệt bổ sung tương xứng rủi ro. Không phải mọi nền tảng hỗ trợ hạn chế từng lệnh trên tài khoản gốc; nếu bắt buộc phải giữ quyền rộng, cần **kiểm soát tổ chức và kỹ thuật bù** được duyệt trước.

## 7. Quy trình break-glass khi incident đang diễn ra

Quy trình được viết trước sẽ giúp đội không phải thiết kế quy tắc bảo mật mới trong lúc áp lực. Các bước dưới đây mô tả **quản trị và kiểm soát**, không phải hướng dẫn lấy mật khẩu, vượt MFA hay bypass kiểm soát.

### 7.1. Từng bước từ kích hoạt đến thu hồi

1. **Xác minh tình huống:** On-call/Technical Lead xác định ảnh hưởng người dùng, giới hạn truy cập thông thường và lý do cần quyền khẩn.
2. **Gắn với bản ghi incident:** Tạo hoặc sử dụng incident ID, ghi dịch vụ, môi trường, mục tiêu và người yêu cầu. Nếu tracker bị lỗi, dùng mẫu nhật ký dự phòng có kiểm soát.
3. **Đánh giá phương án ít đặc quyền hơn:** Huy động owner đang có quyền, dùng tài khoản dự phòng vai trò hẹp hoặc tiếp tục điều tra đọc-only nếu đáp ứng yêu cầu.
4. **Xác nhận điều kiện và thẩm quyền:** Người chịu trách nhiệm theo chính sách kiểm tra tiêu chí kích hoạt; áp dụng dual-control hoặc phê duyệt khẩn nếu được yêu cầu.
5. **Kích hoạt đường truy cập đã chuẩn bị:** Người được ủy quyền dùng phương thức xác thực và custody được phê duyệt; không trao đổi bí mật qua kênh điều phối rộng.
6. **Thông báo và ghi sự kiện:** Kích hoạt cảnh báo sử dụng break-glass; ghi timestamp, principal, phạm vi và lý do. Nếu logging trung tâm tạm lỗi, phải có cơ chế ghi bổ sung và nhập bù.
7. **Thực hiện đúng thao tác được phép:** Theo runbook, có điểm kiểm tra trước/sau, kế hoạch dừng/hoàn tác và người theo dõi tác động; không mở rộng phạm vi tự phát.
8. **Kiểm chứng khôi phục:** Đánh giá SLI hành trình người dùng, thay đổi lỗi/latency, dữ liệu và các tác vụ còn tồn; cập nhật IC.
9. **Kết thúc phiên, thu hồi/rotate:** Vô hiệu hóa quyền tạm thời, đóng phiên, xoay chứng thực khi chính sách yêu cầu, xác nhận không còn token/session vượt thời hạn.
10. **Hậu kiểm độc lập:** Security/IAM và owner đối chiếu thao tác với sự kiện đã được ủy quyền, rà soát bất thường và bổ sung hành động cải tiến.

Không để bước 9 “đến sau” rồi bị bỏ quên. **Thu hồi và xác nhận không còn đặc quyền** là một phần của định nghĩa hoàn tất sử dụng quyền khẩn, có owner/hạn cụ thể kể cả khi incident dịch vụ đã được khôi phục.

### 7.2. Chuỗi vai trò và quyết định

~~~mermaid
sequenceDiagram
    participant O as On-call
    participant I as Incident Commander
    participant A as IAM / Approver
    participant S as Security monitoring
    participant T as Technical operator
    O->>I: Báo ảnh hưởng và đường truy cập bình thường bị chặn
    I->>A: Đề nghị đánh giá điều kiện break-glass theo policy
    A-->>I: Xác nhận phạm vi, quyền và kiểm soát bắt buộc
    A->>S: Thông báo kích hoạt, incident ID
    A->>T: Cho phép truy cập qua cơ chế khẩn được bảo vệ
    T->>T: Thực hiện theo runbook với log
    T-->>I: Kết quả thao tác và kiểm chứng khôi phục
    T->>A: Kết thúc phiên, yêu cầu thu hồi quyền
    A->>S: Gửi bằng chứng thu hồi và hậu kiểm
    S-->>I: Kết quả review bất thường và việc còn tồn
~~~

Sơ đồ minh họa **trách nhiệm**, không bắt buộc mỗi bước xảy ra tuần tự hoặc cần các cá nhân riêng biệt trong mọi tổ chức. Khi người duyệt chính không thể truy cập, chính sách phải định nghĩa **đường phê duyệt thay thế hoặc pre-authorization có điều kiện**, tránh bế tắc vô hạn. Quyền của IC là điều phối và đánh giá ảnh hưởng; IC **không đương nhiên là người có thẩm quyền cấp root access**.

### 7.3. Mẫu yêu cầu và ghi nhận sử dụng quyền khẩn

~~~markdown
# Yêu cầu truy cập khẩn — INC-2026-0142

Trạng thái: REQUESTED
Thời điểm yêu cầu: 2026-11-20T02:18:00+07:00
Người yêu cầu: On-call của nhóm Identity
Incident: INC-2026-0142 — đăng nhập production suy giảm
Ảnh hưởng đã xác minh: một phần người dùng không tạo được phiên
Đường thường bị chặn: SSO phụ thuộc chính dịch vụ đang lỗi

Mục tiêu: khôi phục thành phần identity theo runbook đã duyệt
Phạm vi cần quyền: vùng production A, tài nguyên identity-control được chỉ định
Quyền đề nghị: emergency-recovery-operator (role giả định)
Thời hạn đề nghị: 30 phút, phải đánh giá lại nếu kéo dài
Rủi ro thao tác: thay đổi routing có thể ảnh hưởng phiên đang hoạt động
Điều kiện an toàn: technical owner kiểm tra phương án hoàn tác
Người phê duyệt/cơ chế thay thế: theo chính sách truy cập khẩn hiện hành
Kênh ghi audit: đường dẫn tới phiên và nhật ký thao tác có phân quyền

## Sau sử dụng
- Thời điểm bắt đầu/kết thúc phiên:
- Thao tác đã thực hiện và change ID:
- Bằng chứng kết quả:
- Quyền/phiên đã thu hồi:
- Chứng thực cần rotate: có/không và owner
- Người hậu kiểm và kết luận:
~~~

Tên role, tài nguyên và thời hạn là **dữ liệu minh họa**. Không ghi mật khẩu, khóa bí mật, mã OTP hoặc dữ liệu khách hàng trong biểu mẫu.

## 8. Kiểm soát đặc quyền theo từng loại hệ thống

Một policy chung chưa đủ: thao tác với cloud root, database primary hay trang trạng thái công khai có hậu quả khác nhau. Cần phụ lục theo hệ thống, gắn đúng owner và runbook.

### 8.1. Cloud account và nền tảng hạ tầng

- Tách **vai trò đọc**, **vai trò deploy/rollback theo tài nguyên** và **vai trò quản trị tổ chức/account**.
- Chỉ rõ tài nguyên thuộc production, region, account/subscription; tránh cấp quyền rộng qua nhiều account khi không cần.
- Đối với quyền root hoặc đặc quyền cao nhất, thiết kế custody đặc biệt, MFA mạnh và giám sát/khôi phục theo quy tắc của nền tảng.
- Không dựa hoàn toàn vào một đường federation nếu chính federation là đối tượng sự cố; kiểm thử phương án được nhà cung cấp hỗ trợ.
- Với failover hoặc route traffic, kiểm tra dữ liệu, khả năng ghi, năng lực vùng dự phòng và kế hoạch rollback trước khi thay.
- Ghi **trạng thái trước/sau và change ID**, không chỉ ghi “đã khôi phục cluster”.

### 8.2. Kubernetes và workload

- Dùng RBAC theo namespace/workload khi khả thi; hạn chế các quyền đặc biệt như quản lý cluster-wide hoặc secrets.
- Điều tra trước bằng quyền quan sát: trạng thái deployment, sự kiện, metric, log đã che dữ liệu.
- Nếu cần restart hoặc rollback, dùng role scoped và runbook đã kiểm chứng.
- Tránh mở sẵn quyền truy cập trực tiếp tới mọi node hoặc cơ chế điều khiển vượt lớp kiểm soát; nếu bắt buộc cho recovery, áp dụng chính sách quyền khẩn riêng.
- Kiểm tra sau thao tác: rollout state, readiness, error rate và hành trình người dùng; không chỉ nhìn số pod Running.

### 8.3. Cơ sở dữ liệu và tính toàn vẹn

Khả năng **đọc metadata trạng thái** khác xa quyền **sửa dữ liệu production**. Với incident có rủi ro thanh toán trùng hoặc dữ liệu sai:

1. Xác định hệ thống là nguồn dữ liệu chuẩn, phạm vi bản ghi và tác động nghiệp vụ.
2. Ưu tiên truy vấn/đối soát được phê duyệt, có kiểm toán, giảm khả năng lộ PII.
3. Nếu phải ghi sửa dữ liệu, dùng kế hoạch được owner dữ liệu review, có backup/snapshot phù hợp và khả năng kiểm chứng.
4. Đánh giá idempotency, thứ tự giao dịch, replication và tác động tới hệ thống tiêu thụ downstream.
5. Không tái chạy hàng loạt giao dịch có trạng thái chưa rõ chỉ vì đã có quyền ghi.
6. Ghi người phê duyệt, script/change ID, phạm vi và kết quả đối soát.

Đặc biệt, **không đánh đồng quyền break-glass với quyền bỏ qua kiểm soát tính đúng đắn dữ liệu**. Trong nhiều tình huống, một phương án giảm chức năng an toàn tốt hơn thao tác khẩn tạo sai lệch không thể khôi phục.

### 8.4. Secrets, keys và dịch vụ bảo mật

- Gắn quyền truy cập vào secrets với từng nhiệm vụ và giới hạn phạm vi; không cho phép đọc mọi bí mật để điều tra một dịch vụ.
- Dùng cơ chế rotate/thu hồi được chuẩn bị, kiểm tra tác động tới workload đang dùng khóa.
- Khi nghi có lộ chứng thực, phối hợp Security để chọn thiết bị/đường truy cập an toàn và bảo toàn bằng chứng.
- Không in token, secret value, private key hoặc thông tin nhạy cảm vào chat, ticket, runbook hay audit thông thường.
- Sau thay đổi, xác nhận hệ thống mới nhận chứng thực hợp lệ và bản cũ đã bị vô hiệu hóa theo kế hoạch.

### 8.5. Truyền thông và công cụ điều phối

Quyền đọc incident record khác quyền **thay severity**, **đóng incident**, **phê duyệt công bố** hoặc **đăng status page**. Cần tách role phù hợp; người kỹ thuật cung cấp dữ kiện, Communications kiểm tra thông điệp và vai trò có quyền phê duyệt mới công bố ra ngoài. Không vì thiếu người lúc khẩn mà sử dụng tài khoản truyền thông dùng chung không có audit.

### 8.6. Vendor và bên thứ ba

Khi cần nhà cung cấp hỗ trợ điều tra, nên dùng **quyền tạm thời và có phạm vi**, không tạo tài khoản vendor quản trị tồn tại vô thời hạn. Xác định:

- Owner nội bộ chịu trách nhiệm cấp và thu hồi;
- Phạm vi dữ liệu/tài nguyên được phép xem;
- Phê duyệt, NDA/hợp đồng và ràng buộc bảo vệ dữ liệu áp dụng;
- Kênh làm việc, thời hạn truy cập và cách theo dõi phiên;
- Điều kiện dừng truy cập nếu vendor không còn tham gia hoặc nghi vấn an ninh.

Vendor không mặc nhiên được mời vào mọi kênh nội bộ hay có quyền xem log chứa dữ liệu khách hàng.

## 9. Một phương án kiểm soát quyền khẩn bằng cấu hình

Mẫu YAML sau dùng để diễn giải chính sách của một hệ thống **giả định**, **không phải** cấu hình hợp lệ sẵn cho cloud, PAM hay IAM nào. Không chứa chứng thực thật.

~~~yaml
policy_id: incident-emergency-access
version: "example-1.0"
owner_team: security-iam
operational_partners:
  - reliability-operations
  - platform-engineering
  - data-platform

scope:
  environments: [production]
  service_groups:
    - critical-services
    - shared-platforms

access_modes:
  read_only:
    availability: standing_with_review
    conditions:
      - managed_identity
      - appropriate_logging
  just_in_time:
    availability: request_based
    require:
      - incident_id_or_approved_change
      - named_requester
      - scoped_resource_and_role
      - approval_per_risk_level
      - session_audit
    default_ttl_minutes: 30
    maximum_ttl_minutes: 60
    renewal_requires_review: true
  break_glass:
    availability: exception_only
    conditions:
      - credible_urgent_recovery_need
      - normal_access_unavailable_or_inadequate
      - scope_documented
    authentication: approved_independent_strong_method
    approval: preauthorized_conditions_or_emergency_dual_control
    immediate_notifications:
      - security-iam-duty
      - incident-command-duty
    allowed_role: emergency-recovery-operator
    audit_required: true
    post_use_review_required: true
    access_termination_required: true
    credential_rotation: per_account_policy

restrictions:
  do_not_store_secrets_in_incident_record: true
  vendor_access_requires_separate_approval: true
  data_mutation_requires_data_owner_control: true
  public_communication_requires_comms_authority: true
  no_auto_grant_based_on_alert_severity_alone: true

fallback:
  if_sso_unavailable: approved_independent_identity_path
  if_pam_unavailable: approved_emergency_custody_workflow
  if_incident_tracker_unavailable: controlled_offline_record_and_reconcile
  if_audit_pipeline_delayed: approved_local_evidence_and_post_reconciliation

post_use:
  owner: security-iam
  checklist:
    - end_privileged_session
    - revoke_temporary_grants
    - rotate_credentials_if_required
    - check_for_unexpected_actions
    - confirm_recovery_evidence
    - reconcile_emergency_audit_records
    - create_follow_up_actions

review:
  on_team_change: true
  on_platform_change: true
  after_each_break_glass_use: true
  scheduled_review_days: 90
  exercise_required: true
~~~

**Lưu ý khi áp dụng:** Mốc TTL 30–60 phút và chu kỳ review 90 ngày chỉ là **ví dụ cho thiết kế**, không phải chuẩn chung. Một hệ thống yêu cầu quyền root không thể dùng cùng cơ chế cho quyền đọc dashboard; cần phân loại mức rủi ro, khả năng thực thi và cơ chế hậu kiểm riêng. Trường **allowed_role** phải ánh xạ tới quyền thật và được review bởi owner tài nguyên.

## 10. Kiểm toán, phát hiện lạm dụng và khôi phục dấu vết

Đường break-glass tốt phải làm được hai việc: **người hợp lệ có thể sử dụng khi cần** và **mọi lần sử dụng đều được nhận biết, kiểm tra được**.

### 10.1. Những sự kiện nên ghi

| Sự kiện | Dữ liệu cần có |
| --- | --- |
| Yêu cầu quyền | Request ID, incident ID, người yêu cầu, mục tiêu, phạm vi, thời hạn |
| Phê duyệt hoặc kích hoạt theo điều kiện | Người/cơ chế có thẩm quyền, thời gian, lý do, điều kiện ngoại lệ |
| Xác thực và mở phiên | Danh tính, phương thức xác thực, thời gian, nguồn truy cập được phép |
| Cấp hoặc mở khóa quyền | Role, resource, environment, thời gian hiệu lực |
| Thao tác đặc quyền | Principal, hành động, tài nguyên, timestamp, kết quả, liên kết change ID |
| Thay đổi ngoài dự kiến | Truy cập ngoài phạm vi, hành động không gắn incident, lỗi xác thực, attempt bất thường |
| Kết thúc quyền | Logout/session termination, revoke/rotation và kiểm tra token còn hiệu lực |
| Hậu kiểm | Người kiểm tra, phát hiện, hành động sửa, xác nhận đóng |

Audit nên dùng **timestamp chuẩn**, giữ được tính toàn vẹn và tách quyền chỉnh sửa khỏi người thực hiện thao tác khi có thể. Hạn lưu giữ, vị trí lưu và quyền truy cập log cần theo chính sách tổ chức. Không tự đặt thời hạn pháp lý nếu chưa xác minh yêu cầu áp dụng.

### 10.2. Phát hiện khi nào là bất thường

Các tín hiệu cần được Security/IAM đánh giá gồm:

- Tài khoản khẩn được dùng **ngoài incident/diễn tập đã duyệt**.
- Truy cập từ thiết bị, vị trí hoặc kênh không thuộc cấu hình được phép.
- Cấp quyền vượt danh sách tài nguyên đề nghị hoặc kéo dài phiên bất thường.
- Truy vấn/đọc lượng lớn dữ liệu nhạy cảm không phục vụ mục đích khôi phục.
- Thử tắt logging, tạo chứng thực mới, thay đổi IAM rộng hoặc cấu hình chính sách an toàn.
- Tài khoản sử dụng sau khi đã thông báo kết thúc phiên hoặc sau khi incident đóng.

Một tín hiệu bất thường **không tự chứng minh có hành vi sai trái**; cần điều tra dựa trên bối cảnh và bằng chứng. Tuy nhiên việc sử dụng break-glass phải tạo ra sự kiện đủ nổi bật để không bị che bởi hàng nghìn log vận hành thông thường.

### 10.3. Khi log tập trung cũng gặp sự cố

Nếu audit pipeline đang gián đoạn, đội không nên mặc định tắt toàn bộ kiểm soát và tiếp tục không dấu vết. Chính sách cần xác định:

1. Loại thao tác nào **phải dừng** nếu không có khả năng ghi log tối thiểu.
2. Loại thao tác khôi phục thiết yếu nào được phép theo cơ chế khẩn đã duyệt, với **kiểm soát bù**.
3. Nơi ghi sự kiện dự phòng có thể bảo vệ, người giữ bản ghi và cách xác nhận timestamp.
4. Cách nhập bù và so khớp với log hệ thống khi nền tảng phục hồi.
5. Ai chịu trách nhiệm hậu kiểm và đánh giá bất thường sau khi khôi phục logging.

**Không khẳng định có audit đầy đủ** nếu thực tế chỉ có ghi chép thủ công. Nêu rõ khoảng trống, nguồn bù và rủi ro còn lại.

## 11. Kết nối quyền truy cập với Incident Command

Sự cố lớn dễ tạo xung đột quyền hạn nếu vai trò không được xác định trước. Một IC có thể yêu cầu Technical Lead thực hiện giảm thiểu, nhưng **phê duyệt kỹ thuật và quyền truy cập** phải do vai trò được giao theo chính sách.

| Quyết định | Trách nhiệm chính | Yêu cầu phối hợp |
| --- | --- | --- |
| Tuyên bố incident, phân cấp severity | Người được ủy quyền theo chính sách; IC điều phối | Căn cứ ảnh hưởng người dùng và rủi ro |
| Huy động chuyên gia có quyền | IC / Duty Coordinator | Service owner, IAM/Security nếu cần |
| Yêu cầu nâng JIT | Người thực hiện/Technical Lead | Approver tương ứng resource/rủi ro |
| Kích hoạt break-glass | Vai trò được quy định trong emergency access policy | IC biết phạm vi; Security/IAM được thông báo/kiểm soát |
| Thực hiện rollback có kiểm soát | Technical operator trong quyền được cấp | Technical Lead/owner đánh giá an toàn |
| Failover database hoặc thay đổi dữ liệu nhạy cảm | Owner có thẩm quyền chuyên môn | Phê duyệt đặc biệt, kiểm tra consistency và tác động |
| Công bố thông tin bên ngoài | Communications authority | IC cung cấp dữ kiện đã xác minh |
| Đóng phiên đặc quyền | Người sử dụng cùng IAM/PAM theo quy trình | Bằng chứng revoke/rotation và hậu kiểm |
| Xác nhận khôi phục dịch vụ | IC dựa trên bằng chứng từ owner | SLI người dùng, dữ liệu, backlog, phạm vi bị ảnh hưởng |

### 11.1. Chuyển giao ca khi quyền tạm còn hiệu lực

Giả sử người trực A được cấp quyền JIT trong 30 phút, nhưng chỉ còn 10 phút trước khi đổi ca. Không nên gửi token cho người trực B rồi tiếp tục sử dụng như một phiên chung. Quy trình cần:

1. Ghi trạng thái thao tác, rủi ro và thời hạn phiên của A.
2. Bàn giao nhiệm vụ có **người B xác nhận** trong incident record.
3. Nếu B cần tiếp tục, B yêu cầu quyền theo **danh tính riêng**, với phạm vi và thời hạn phù hợp.
4. A đóng phiên và xác nhận không còn quyền không cần thiết.
5. IC theo dõi sự liên tục của việc khôi phục và kiểm tra không có thay đổi sản xuất chồng chéo.

Quyền cá nhân không nên được “bàn giao” bằng cách chia sẻ một chứng thực hoặc dùng chung tài khoản.

### 11.2. Quyền truy cập trong truyền thông khẩn

Nhân sự truyền thông có thể cần xem bản tóm tắt impact và status nhưng không cần đọc mọi log nhạy cảm hoặc truy cập cloud admin. Tương tự, người kỹ thuật được quyền rollback không tự động được công bố thông báo đối tác. Tách rõ điều này từ đầu giúp tránh **vừa thiếu quyền cần thiết vừa mở rộng dữ liệu nhạy cảm** khi incident có nhiều người tham gia.

## 12. Tình huống minh họa: Identity outage làm mất đường khôi phục

### 12.1. Bối cảnh

Nền tảng SaaS sử dụng identity provider chung để xác thực khách hàng và đăng nhập vào các công cụ vận hành. Lúc **02:13**, tỷ lệ đăng nhập người dùng giảm từ khoảng 99% xuống 65% tại một region. Dashboard nội bộ và công cụ quản lý cloud yêu cầu cùng SSO, khiến on-call không thể đăng nhập mới. Đội nền tảng có một đường khẩn đã được thiết kế trước, nhưng chưa từng được thử trong diễn tập cùng với quy trình phê duyệt.

**Rủi ro kép:**

1. Người dùng không đăng nhập được — ảnh hưởng sản phẩm cần phân cấp severity.
2. Đội ứng phó khó truy cập công cụ để khắc phục — giới hạn năng lực phục hồi, có thể kéo dài gián đoạn.

### 12.2. Áp dụng quy trình

| Thời điểm minh họa | Quyết định | Kiểm soát và bằng chứng |
| --- | --- | --- |
| **02:13** | Alert journey login; on-call xác minh bằng tín hiệu còn truy cập được | Ghi timestamp, phân đoạn bị ảnh hưởng và mức tin cậy |
| **02:16** | Tuyên bố incident theo chính sách; huy động IC, Identity owner và IAM/Security duty | Tạo incident ID và mở kênh điều phối còn hoạt động |
| **02:18** | Xác nhận SSO cũng chặn đường truy cập vận hành | Ghi hệ thống nào không vào được và đường phụ thuộc chung |
| **02:20** | Xem phương án quyền thường còn khả dụng; đánh giá điều kiện break-glass | Không tự sử dụng tài khoản khẩn chỉ vì tiện |
| **02:23** | Vai trò có thẩm quyền cho phép cơ chế truy cập khẩn trong phạm vi phục hồi Identity | Ghi phê duyệt/điều kiện, principal, role, TTL và thông báo Security |
| **02:25** | Operator thực hiện runbook qua đường đã được phê duyệt | Ghi change ID, thao tác, trạng thái trước/sau và rủi ro |
| **02:32** | SLI đăng nhập cải thiện; tiếp tục kiểm tra các vùng và phiên bị ảnh hưởng | Không tuyên bố toàn bộ đã khôi phục từ một pod xanh |
| **02:45** | Luồng xác thực đầu cuối ổn định; quyền thường đã hoạt động trở lại | Kiểm thử người dùng và công cụ quản trị; xác nhận recovery |
| **02:48** | Kết thúc phiên khẩn, thu hồi/quản lý chứng thực theo policy | Log hoàn tất, Security/IAM hậu kiểm |
| **Sau incident** | Đánh giá vì sao đường khẩn chưa được thử và có điểm nào phụ thuộc SSO | Action item sửa runbook, kiểm thử và quyền dự phòng |

Các mốc thời gian và tỷ lệ là **số liệu giả định để học**. Không thể suy ra severity cụ thể chỉ từ tỷ lệ đăng nhập; cần xem số người dùng, hợp đồng, dữ liệu, phạm vi và chính sách hiện hành.

### 12.3. Điều gì có thể xảy ra nếu kiểm soát yếu?

**Trường hợp A — Tài khoản khẩn nằm trong vault bắt buộc SSO.** On-call không thể lấy chứng thực; phương án “dự phòng” tồn tại trên giấy nhưng không sử dụng được. Cần thiết kế và kiểm thử **phụ thuộc của đường khẩn**.

**Trường hợp B — Một người đưa mật khẩu tài khoản khẩn vào chat để đồng nghiệp dùng.** Không xác định được ai đã thực hiện thao tác, rủi ro lộ chứng thực tăng. Cần custody và cơ chế định danh/kiểm toán được phê duyệt, **không truyền bí mật trong kênh rộng**.

**Trường hợp C — Người trực có quyền root rồi thay đổi đồng thời IAM và network.** Một hành động có thể che nguyên nhân và mở rộng blast radius. Cần phạm vi nhỏ nhất, Technical Lead, thay đổi theo thứ tự và phép kiểm tra sau từng bước.

**Trường hợp D — Khôi phục xong nhưng phiên khẩn vẫn mở.** Quyền đặc biệt tồn tại sau nhu cầu, tăng bề mặt tấn công. Cần xác nhận revoke/rotation và review cuối cùng, không chỉ đóng incident khách hàng.

**Trường hợp E — Logging lỗi nhưng report viết “đã được ghi audit đầy đủ”.** Hậu kiểm có thể bỏ sót thao tác. Cần nêu rõ khoảng trống và cơ chế bằng chứng bù, đối chiếu khi log phục hồi.

## 13. Kế hoạch diễn tập quyền truy cập và break-glass

Một quy trình được văn bản hóa chưa đủ; cần chứng minh **thực hiện được khi các phụ thuộc thật sự lỗi**. Diễn tập phải được phê duyệt và thiết kế không làm gián đoạn production không cần thiết.

### 13.1. Các lớp kiểm thử

| Cấp kiểm thử | Nội dung kiểm tra | Giới hạn an toàn |
| --- | --- | --- |
| **Kiểm tra cấu hình tĩnh** | Mỗi dịch vụ trọng yếu có owner, role khôi phục, approver, nguồn audit và route dự phòng | Chỉ kiểm tra metadata, không cấp quyền thực |
| **Kiểm tra người trực bình thường** | Có mở dashboard, log, runbook và dùng JIT đúng tài nguyên không? | Chỉ sử dụng tác vụ đọc hoặc hành động vô hại được duyệt |
| **Tabletop mất SSO/PAM** | Người trực biết điều kiện kích hoạt, nguồn chứng thực dự phòng và người có quyền phê duyệt | Không tiết lộ bí mật thật trong cuộc họp |
| **Diễn tập break-glass kiểm soát** | Đường AuthN và cấp quyền thực sự hoạt động, cảnh báo/audit có ghi, thu hồi được | Dùng tài nguyên sandbox hoặc thao tác chỉ-đọc có kiểm soát nếu hợp lệ |
| **Diễn tập mất logging** | Phương án chứng cứ dự phòng có thể dùng và nhập bù | Không tắt audit production chỉ để thử |
| **Bàn giao giữa ca** | Người mới lấy quyền bằng danh tính mình, người cũ thu hồi | Không chia sẻ session/token |
| **Game day đa đội** | IC, owner, IAM và Security phối hợp khi phụ thuộc chung lỗi | Có stop condition và phạm vi được phê duyệt |

### 13.2. Một buổi tabletop mẫu

**Vai trò:** On-call Identity, IC dự bị, IAM duty, Security duty, Technical Lead và Scribe.

**Các inject:**

1. **SSO gián đoạn:** Login SLI giảm, cùng lúc dashboard mới không mở được. Hỏi người tham gia xác minh được những gì khi công cụ bình thường bị chặn.
2. **JIT không khả dụng:** PAM yêu cầu xác thực qua SSO đang lỗi. Hỏi đường dự phòng có thật sự độc lập không, ai có quyền cho phép dùng.
3. **Người duyệt chính không phản hồi:** Kiểm tra pre-authorization hoặc approver dự phòng, timer và quy tắc chuyển cấp.
4. **Role khẩn quá rộng:** Người tham gia thấy quyền truy cập nhiều account ngoài phạm vi incident. Hỏi cách giới hạn tác vụ, kiểm soát bù và hành động sửa sau diễn tập.
5. **Có yêu cầu sửa dữ liệu:** Một người đề xuất cập nhật bản ghi production để “xóa lỗi”. Hỏi điều kiện kiểm tra tính đúng đắn, owner dữ liệu và thẩm quyền.
6. **Log tập trung trễ:** Phiên đã hoạt động nhưng SIEM chưa nhận event. Hỏi bằng chứng dự phòng và hành động nào phải hoãn.
7. **Khôi phục dịch vụ:** SLI đăng nhập bình thường nhưng quyền khẩn vẫn còn. Hỏi điều kiện kết thúc phiên và ai kiểm tra revoke.
8. **Bàn giao:** On-call hết ca khi quyền JIT còn 8 phút. Hỏi quy trình cấp quyền mới theo danh tính người nhận.

**Cách đánh giá:** Không chấm điểm dựa trên việc người tham gia “biết mật khẩu khẩn”; mục tiêu là **biết quy trình, chứng minh được phương án có thể dùng và bảo vệ chứng thực**.

### 13.3. Dữ kiện cần ghi sau diễn tập

- Người trực có tìm được quy trình trong nguồn tài liệu còn hoạt động không?
- Đường khẩn có độc lập với phụ thuộc bị giả lập hỏng không?
- Quyền được cấp có đúng scope và TTL không? Có tình trạng quá quyền hoặc chồng vai trò không?
- Có xác định được người duyệt/người thực hiện và cảnh báo Security hoạt động không?
- Audit có đủ để tái dựng mục đích, thao tác và kết quả không?
- Có thể thu hồi phiên/chứng thực và kiểm tra phiên còn tồn không?
- Thời gian từ yêu cầu đến có quyền có phù hợp mục tiêu phục hồi không?
- Những bước cần đào tạo, sửa runbook hoặc thay kiến trúc IAM là gì?

Nếu test thất bại, cần tạo action item có **owner, độ ưu tiên theo rủi ro, hạn, bằng chứng kiểm tra lại**, không chỉ cập nhật một dòng “đã lưu ý”.

## 14. Chỉ số đánh giá khả năng truy cập an toàn

| Chỉ số | Cách tính/kiểm tra | Cần đọc trong bối cảnh nào? |
| --- | --- | --- |
| **Độ phủ quyền vận hành** | Tỷ lệ dịch vụ trọng yếu có bộ role đọc, thao tác JIT và approver được xác nhận | Có dịch vụ nào khôi phục phụ thuộc một người? |
| **Độ phủ đường khẩn** | Tỷ lệ luồng khôi phục quan trọng có phương án khi AuthN/PAM bình thường lỗi | Đường khẩn có cùng điểm lỗi không? |
| **Thời gian tới quyền hợp lệ** | Từ khi xác định nhu cầu đến khi operator có phiên đúng scope | Chậm do cấp quyền, approval, thiết bị hay mạng? |
| **Tỷ lệ cấp đúng phạm vi** | Yêu cầu JIT/break-glass đúng resource, role, TTL / tổng yêu cầu được kiểm tra | Có overprivilege không? |
| **Tỷ lệ ghi audit đầy đủ** | Phiên đặc quyền có liên kết request/incident, hành động, kết thúc / tổng phiên | Có vùng mù cần khắc phục? |
| **Thời gian thu hồi sau dùng** | Từ hoàn tất nhiệm vụ đến thời điểm quyền/phiên không còn hiệu lực | Có phiên đặc quyền tồn đọng không? |
| **Tỷ lệ cảnh báo kích hoạt thành công** | Lần sử dụng emergency access tạo cảnh báo tới đội được giao / tổng lần sử dụng | Có thể phát hiện dùng sai hoặc tài khoản bị chiếm đoạt không? |
| **Tỷ lệ hậu kiểm hoàn thành** | Các phiên khẩn đã được review và đóng action / tổng phiên khẩn | Có vấn đề lặp lại không? |
| **Chất lượng diễn tập** | Bài test hoàn thành đầy đủ: có quyền, có audit, thực hiện an toàn, thu hồi | Kết quả có tái lập được mà không dùng người thiết kế? |
| **Số phụ thuộc chưa giải quyết** | Đường recovery còn phụ thuộc vào đúng dịch vụ đang cần sửa | Nên ưu tiên giảm phụ thuộc nào? |

Một mục tiêu chỉ nhắm tới “cấp quyền càng nhanh càng tốt” có thể tạo áp lực bỏ kiểm soát. Nên đánh giá **thời gian cùng với độ đúng phạm vi, audit, khả năng thu hồi và mức độ phục hồi người dùng**. Tương tự, không dùng số lần sử dụng break-glass làm KPI cá nhân: ít sử dụng có thể tốt do JIT hiệu quả, nhưng cũng có thể là dấu hiệu đội không dám báo thiếu quyền.

## 15. Quy trình quản trị và duy trì

### 15.1. Chủ sở hữu và vòng đời quyền

| Nhóm | Trách nhiệm |
| --- | --- |
| **Service Owner** | Liệt kê tác vụ phục hồi cần quyền nào, ai trực và phụ thuộc nào có thể chặn |
| **Platform/IAM** | Thiết kế role, cấp JIT, bảo đảm danh tính, TTL, revoke, khả năng truy cập dự phòng |
| **Security** | Đánh giá rủi ro, giám sát sử dụng khẩn, audit và hậu kiểm |
| **SRE/Incident Management** | Nối policy quyền với severity, IC, runbook và diễn tập |
| **Data/Business Owner** | Phê duyệt rủi ro liên quan dữ liệu, thanh toán hoặc nghĩa vụ nghiệp vụ |
| **Risk/Compliance/Legal** | Tư vấn nghĩa vụ lưu giữ và kiểm soát theo quy định áp dụng khi có liên quan |

Quy trình phải có thay đổi chủ động khi:

1. Nhân sự chuyển đội, nghỉ việc, thay vai trò trực hoặc mất thiết bị xác thực.
2. Service tách/gộp, chuyển region/cloud account hoặc có database mới.
3. Công cụ SSO, PAM, vault, bastion, network hoặc logging thay đổi.
4. Một runbook yêu cầu thao tác chưa có quyền tương ứng.
5. Incident/postmortem phát hiện truy cập chậm, overprivilege hoặc đường khẩn không hoạt động.
6. Chính sách security/privacy và yêu cầu hợp đồng thay đổi.

Quyền thường trực, JIT, tài khoản khẩn và tài khoản vendor cần được rà soát **theo rủi ro**, không chỉ theo một kỳ kiểm kê chung.

### 15.2. Những thông tin phải được lưu ở đâu?

- **Service catalog:** service_id, owner, những tác vụ vận hành quan trọng và link tới access runbook.
- **IAM/PAM:** role, quyền thực, đối tượng được cấp, điều kiện AuthN, TTL, approve/revoke.
- **On-call directory:** tuyến gọi người có thẩm quyền và người dự phòng; không đưa chứng thực vào danh bạ.
- **Runbook:** điều kiện sử dụng quyền, thao tác an toàn, phạm vi và phép kiểm tra khôi phục.
- **Incident tracker:** lý do, quyết định, request/session reference, kết quả và hậu kiểm.
- **Audit/Security monitoring:** sự kiện đăng nhập, nâng quyền, thao tác và dấu hiệu bất thường.

Tránh duy trì nhiều bản sao mâu thuẫn. Tài liệu hướng dẫn chỉ nên **trỏ tới nguồn quyền thực**, không chứa mật khẩu, token hoặc bí mật được cập nhật bằng tay.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Điều chỉnh |
| --- | --- | --- |
| Cấp quyền admin vĩnh viễn cho toàn bộ on-call | Tăng blast radius do nhầm lẫn hoặc chiếm đoạt | Đọc có kiểm soát, JIT theo resource, break-glass cho ngoại lệ |
| Break-glass lại yêu cầu đúng SSO đang lỗi | Không thể truy cập khi cần nhất | Phân tích phụ thuộc của đường khẩn và diễn tập độc lập |
| Giữ mật khẩu khẩn trong wiki/chat | Lộ chứng thực, mất quy trách nhiệm | Custody được bảo vệ, phân quyền và kiểm toán |
| Tài khoản khẩn không MFA hoặc không audit | Dễ chiếm quyền và không có bằng chứng | Xác thực mạnh, cảnh báo và kiểm soát bù phù hợp |
| Không có approver dự phòng | Incident lớn bị bế tắc chờ một người | Đường phê duyệt thay thế hoặc pre-authorization theo điều kiện |
| Role khẩn luôn có quyền root mọi account | Một thao tác gây ảnh hưởng diện rộng | Role scoped, kiểm soát đặc biệt cho quyền tối cao |
| Đã được cấp quyền nhưng thiếu runbook | Có thể thực hiện thay đổi sai hoặc vượt quyền | Đào tạo/kiểm thử thao tác an toàn và quyền trong một workflow |
| Không ghi change ID, kết quả hoặc người thực hiện | Postmortem khó tái dựng hành động | Timeline với actor, approval, audit ref và verification |
| Đóng incident rồi quên thu hồi phiên | Đặc quyền tồn tại lâu hơn cần thiết | Checklist revoke/rotation với owner/hạn |
| Chia sẻ phiên/token khi đổi ca | Không phân biệt được ai thao tác, tăng rủi ro | Người nhận tự xác thực và yêu cầu quyền riêng |
| Dùng quyền DB để thử sửa sai ngay | Giao dịch trùng, mất dữ liệu, khó đối soát | Quyền/approval riêng cho data mutation và kiểm tra tính đúng đắn |
| Tự cho rằng audit đầy đủ khi SIEM lỗi | Có vùng mù không được giải thích | Ghi nhận khoảng trống, chứng cứ bù và đối soát |
| Chỉ diễn tập kỹ thuật mà không diễn tập truy cập | Khôi phục trên giấy nhưng không làm được thật | Game day bao gồm AuthN, approval, quyền, audit, revoke |

## 17. Bài tập thực hành

**Bối cảnh:** Một hệ thống đặt lịch y tế gồm Appointment API, Identity, Slot Database, Payment Adapter, Notification Worker và các công cụ cloud quản trị. Mọi nhân viên dùng SSO để mở dashboard, ticket, chat và PAM. Người trực Appointment có quyền đọc metric nhưng phải yêu cầu JIT để rollback. Slot Database chỉ cho đội Data Platform truy cập ghi. Tổ chức có một tài khoản khẩn quyền rất rộng nhưng chưa kiểm tra trong sáu tháng.

Trong đêm xảy ra ba tình huống:

- **A — 02:05:** Đăng nhập người dùng ở region A thất bại; SSO nội bộ đồng thời không cấp phiên mới cho on-call.
- **B — 02:10:** Appointment API báo lỗi commit dữ liệu; có bằng chứng một số lịch hẹn được thanh toán nhưng không có mã lịch.
- **C — 02:20:** IAM/PAM hoạt động trở lại, nhưng một phiên break-glass vẫn còn mở và người trực chính sắp hết ca.

**Yêu cầu:**

1. Lập ma trận vai trò tối thiểu cho Appointment on-call, Identity owner, Data Platform, IC, IAM/Security và Communications. Phân biệt đọc telemetry, rollback ứng dụng, thay đổi dữ liệu và công bố thông tin.
2. Vẽ chuỗi phụ thuộc **người trực → SSO/MFA → PAM → công cụ quản trị** và đánh dấu nơi có thể gây phụ thuộc vòng trong tình huống A.
3. Định nghĩa điều kiện chính xác để **cân nhắc break-glass**, đồng thời nêu khi nào nên tiếp tục dùng đường bình thường hoặc huy động người đã có quyền.
4. Thiết kế một **yêu cầu quyền khẩn** gồm incident ID, người yêu cầu, scope, mục tiêu, TTL, approver, bằng chứng và điều kiện thu hồi; không sử dụng chứng thực thật.
5. Trong tình huống B, giải thích vì sao **có quyền ghi database không đồng nghĩa được phép tự sửa dữ liệu**. Đề xuất cách kiểm tra idempotency, đối soát giao dịch và kiểm soát người phê duyệt.
6. Đối với tình huống C, trình bày cách bàn giao ca mà không chia sẻ token, cách kết thúc phiên khẩn và bằng chứng revoke.
7. Thiết kế cảnh báo khi tài khoản khẩn được dùng ngoài incident hoặc thay đổi quyền rộng không đúng scope.
8. Nếu SIEM đồng thời lỗi, viết kế hoạch chứng cứ bổ sung và điều kiện dừng đối với thao tác nguy cơ cao.
9. Đề xuất một buổi game day có phạm vi an toàn để kiểm thử đường truy cập khi SSO hỏng và các bước hậu kiểm.
10. Chọn ít nhất năm KPI để đánh giá tốc độ và **an toàn** của quy trình access, không dùng KPI nhằm quy trách nhiệm cá nhân.

**Gợi ý tự đối chiếu:**

- Incident A là ví dụ rõ của **phụ thuộc vòng** giữa sản phẩm và công cụ khôi phục; đường break-glass phải được kiểm thử độc lập vừa đủ.
- Incident B có rủi ro **toàn vẹn dữ liệu và giao dịch trùng**; không nên sửa bản ghi production hoặc retry thanh toán khi trạng thái chưa rõ.
- Incident C yêu cầu **thu hồi phiên cũ**, người nhận ca xin quyền theo danh tính riêng và IAM/Security kiểm tra sự kiện đặc quyền.
- IC điều phối quyết định và severity, không tự động có toàn bộ quyền kỹ thuật hoặc quyền công bố.
- Nhật ký cần phân biệt yêu cầu, chấp thuận, thao tác, kết quả, thu hồi; không ghi token, mật khẩu hoặc dữ liệu bệnh nhân vào kênh rộng.

## 18. Checklist nghiệm thu năng lực truy cập khi có incident

- [ ] Có **ma trận công việc và quyền** cho hành trình/dịch vụ trọng yếu, phân biệt đọc, thao tác và thay đổi dữ liệu.
- [ ] Quyền thường trực tuân theo **least privilege**, JIT cho tác vụ nâng quyền, break-glass cho ngoại lệ được phê duyệt.
- [ ] Đã xác định **owner, approver, IC, IAM/Security, người thực thi và người hậu kiểm** cho mỗi loại thao tác.
- [ ] Đường đăng nhập quản trị đã được phân tích phụ thuộc vào **SSO, MFA, PAM, vault, network, DNS, cloud control plane và audit**.
- [ ] Cơ chế khẩn **độc lập vừa đủ với điểm lỗi cần xử lý**, nhưng vẫn có xác thực mạnh, scope và kiểm soát truy cập.
- [ ] Tài khoản/chứng thực khẩn được **bảo vệ theo custody**, không lưu trong chat/wiki hoặc chia sẻ token giữa người trực.
- [ ] Có điều kiện rõ ràng cho **kích hoạt break-glass, quyền phê duyệt thay thế, thông báo và giám sát**.
- [ ] Mỗi yêu cầu đặc quyền gắn **incident ID, mục tiêu, phạm vi, TTL, thẩm quyền và audit reference**.
- [ ] Runbook mô tả **điều kiện an toàn, giới hạn thao tác và phép kiểm tra khôi phục**; quyền truy cập không thay thế phê duyệt rủi ro dữ liệu.
- [ ] Khi kết thúc, có **thu hồi phiên/quyền, rotate chứng thực khi cần, kiểm tra trạng thái và hậu kiểm độc lập**.
- [ ] Có phương án khi **SSO/PAM/secret vault/logging/pager** lỗi, không tự tạo quyền không kiểm soát để xử lý.
- [ ] Đường vendor access và quyền dữ liệu nhạy cảm được quản trị riêng, có phạm vi, hạn và cơ chế revoke.
- [ ] Đã **diễn tập** đường đọc bình thường, cấp JIT, truy cập khẩn có kiểm soát, audit, thu hồi và bàn giao ca.
- [ ] Các điểm yếu được đưa vào **postmortem không đổ lỗi**, có owner/hạn và kiểm tra lại.
- [ ] Chỉ tuyên bố khôi phục khi có **bằng chứng từ hành trình người dùng và dữ liệu**, không chỉ vì operator đã đăng nhập được.

**Ghi nhớ:** Quyền truy cập sẵn sàng ứng phó không có nghĩa “mọi người luôn có quyền cao nhất”. Nó có nghĩa là **người đúng vai trò có thể được xác thực, được cấp đủ quyền trong phạm vi cần thiết, thực hiện hành động an toàn, để lại dấu vết và thu hồi quyền khi xong** — kể cả khi một phần hạ tầng định danh đang gặp sự cố. Đây là nền tảng để Incident Command điều phối nhanh mà vẫn bảo vệ hệ thống, dữ liệu và niềm tin của người dùng.
