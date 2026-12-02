# Kiểm tra khả năng truy cập công cụ khi hệ thống chính bị gián đoạn

> **Chương:** Chuẩn bị ứng phó  
> **Học phần:** DEVOPS_INCIDENT_MANAGEMENT — Quản lý sự cố dịch vụ

**Tình huống mở đầu:** 02:05, người dùng không thể đăng nhập vào nền tảng thương mại điện tử. Cùng lúc, hệ thống đăng nhập một lần (SSO) của nhân viên lỗi, khiến người trực không mở được dashboard, hệ thống quản lý incident, trang runbook và bảng điều khiển cloud. Pager vẫn gửi thông báo nhưng liên kết trong cảnh báo đều dẫn tới trang yêu cầu SSO. Người trực biết phương án khôi phục nhưng không thể lấy dữ kiện và không có đường điều khiển được phê duyệt. Nhóm ứng phó gặp **sự cố kép**: sản phẩm bị gián đoạn và công cụ để sửa sản phẩm cũng không sẵn sàng.

Vì vậy, ở giai đoạn **chuẩn bị ứng phó**, không đủ để hỏi “đã có dashboard và runbook chưa?”. Cần chứng minh: **khi hệ thống hoặc phụ thuộc chính không hoạt động, người trực có còn liên lạc được, xem được bằng chứng đáng tin cậy, dùng được quyền phù hợp, thực thi phương án giảm thiểu an toàn và ghi lại hành động không?**

Bài học thuộc phạm vi **DEVOPS_INCIDENT_MANAGEMENT**: việc kiểm thử này giúp phát hiện và phân cấp sự cố đúng lúc, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp và cung cấp bằng chứng cho postmortem không đổ lỗi. Chủ đề ở đây là **kiểm tra khả năng truy cập và sử dụng công cụ trong điều kiện suy giảm**, không chỉ là cấu hình tài khoản khẩn hoặc mua thêm một công cụ dự phòng.

**Kết quả học tập:** Sau bài, người học có thể:

1. Phân biệt công cụ **có thể mở**, **có thể xác thực**, **có quyền**, **có dữ liệu đáng tin** và **có thể hoàn thành tác vụ ứng phó**.
2. Lập bản đồ các phụ thuộc của bộ công cụ vận hành, nhận diện **điểm lỗi chung** với sản phẩm đang cần khôi phục.
3. Xác định những tác vụ tối thiểu phải tiếp tục làm được khi mất SSO, DNS, VPN, region, chat, telemetry, IAM/PAM hoặc control plane.
4. Thiết kế bộ tình huống kiểm thử gồm điều kiện đầu vào, bước xác minh, tiêu chí đạt/không đạt, bằng chứng và điều kiện dừng an toàn.
5. Diễn tập chuyển sang kênh/công cụ dự phòng, duy trì Incident Command, nhật ký và kiểm soát truy cập.
6. Kiểm tra khôi phục cả công cụ lẫn hành trình người dùng, xác nhận thu hồi quyền đặc biệt và đồng bộ dữ kiện sau sự cố.
7. Duy trì tính sẵn sàng bằng số đo, lịch diễn tập, quản lý thay đổi và hành động cải tiến có trách nhiệm rõ.

## 1. Định nghĩa đúng “truy cập công cụ được”

Việc mở thành công một URL không chứng minh đội ứng phó làm được việc. Một dashboard có thể tải trang nhưng truy vấn lỗi; cloud console có thể đăng nhập nhưng không có quyền rollback; chat có thể hoạt động nhưng người trực không tìm được IC hoặc kênh incident.

### 1.1. Sáu mức kiểm tra từ truy cập tới hành động

| Mức | Điều kiện kiểm tra | Ví dụ đạt | Ví dụ chưa đạt |
| --- | --- | --- | --- |
| **1 — Tìm được** | Người trực xác định đúng công cụ, liên kết và quy trình trong tình huống giả lập | Từ alert tìm được runbook và route liên hệ khẩn | Link dự phòng nằm trong wiki không mở được |
| **2 — Kết nối được** | DNS, mạng, proxy, VPN/bastion hoặc đường quay số cho phép tới dịch vụ | Mở được địa chỉ đích qua đường dự phòng đã duyệt | Trình duyệt báo timeout do DNS dùng chung bị lỗi |
| **3 — Xác thực được** | Danh tính và phương thức xác thực hoạt động trong kịch bản | Dùng phương thức đăng nhập dự phòng được phê duyệt | Mọi lối vào vẫn chuyển hướng tới SSO đang gián đoạn |
| **4 — Đủ quyền** | Người trực có đúng quyền đọc hoặc thao tác cần thiết | Xem được metric production và mở đúng role khôi phục giới hạn | Đăng nhập thành công nhưng gặp Access Denied khi thực hiện runbook |
| **5 — Dữ kiện và thao tác hữu dụng** | Dữ liệu đủ mới, đúng phạm vi; chức năng cần dùng hoạt động | Truy vấn được metric đúng region và xác minh thay đổi an toàn | Trang dashboard hiện dữ liệu cũ mà không cảnh báo |
| **6 — Có thể kiểm chứng và kiểm toán** | Có dấu vết về người thực hiện, quyết định, kết quả, quyền được thu hồi | Timeline, change ID và log truy cập có thể đối chiếu | Thao tác bằng tài khoản dùng chung nhưng không biết ai làm |

**Đạt kiểm thử** nghĩa là hoàn tất **tác vụ đầu-cuối đã định nghĩa** trong kịch bản lỗi, không chỉ “URL trả HTTP 200”. Một công cụ có thể đạt cho tác vụ **xem số liệu** nhưng không đạt cho tác vụ **thay đổi production**; kết quả phải ghi rõ phạm vi.

### 1.2. Phân biệt các loại đường truy cập

- **Read path:** Xem cảnh báo, dashboard, log/trace, topology, lịch trực và runbook.
- **Communication path:** Gọi người trực, huy động IC, kết nối cầu họp, cập nhật bên liên quan.
- **Control path:** Thực hiện rollback, chỉnh traffic, cô lập workload, xử lý failover hoặc thao tác phục hồi được phép.
- **Evidence path:** Ghi nhật ký quyết định, thay đổi, bằng chứng và hậu kiểm.
- **Recovery verification path:** Chạy kiểm tra đầu-cuối, theo dõi backlog và tính đúng đắn dữ liệu sau giảm thiểu.

Nếu mất một trong năm đường, tổ chức vẫn có thể bắt đầu điều tra nhưng **không thể khẳng định sẵn sàng ứng phó hoàn chỉnh**. Ví dụ có quyền rollback nhưng không quan sát được tác động sau rollback là rủi ro đáng kể; có bridge nhưng không có nơi ghi timeline sẽ làm khó điều phối và hậu kiểm.

## 2. Bản đồ phụ thuộc của bộ công cụ ứng phó

### 2.1. Công cụ vận hành là một hệ thống có phụ thuộc

Một bộ công cụ thường gồm:

| Chức năng | Công cụ/nguồn thường gặp | Phụ thuộc cần xem |
| --- | --- | --- |
| **Nhận cảnh báo** | Alert manager, paging, SMS/voice/push | Metric pipeline, Internet, vendor paging, định tuyến service ID |
| **Định vị trách nhiệm** | Service catalog, on-call schedule | SSO, IAM, DNS, lịch trực, đường truy cập dự phòng |
| **Họp và điều phối** | Chat, conference bridge, incident tracker | IdP, mạng, domain, quyền mời/host |
| **Đọc số liệu** | Metrics, logs, traces, dashboard | Collector, backend lưu trữ, query API, quyền xem và đồng hồ hệ thống |
| **Tìm runbook** | Wiki, repository, tài liệu offline được quản lý | Git/hosting, SSO, VPN, quyền truy cập tài liệu |
| **Điều khiển hạ tầng** | Cloud console/API, Kubernetes, bastion, GitOps/CI/CD | AuthN/AuthZ, IAM/PAM, control plane, mạng quản trị, runner |
| **Dữ liệu và khôi phục** | Database console, công cụ backup/restore, object storage | Storage, KMS/keys, quyền owner dữ liệu, mạng và tính toàn vẹn |
| **Thông báo bên ngoài** | Status page, hệ thống email/CRM | Quyền công bố, provider, quy trình duyệt |
| **Chứng cứ và kiểm toán** | Incident timeline, audit log, SIEM | Pipeline ingest, nguồn thời gian, nơi lưu, quyền xem |

Chỉ liệt kê tên công cụ là chưa đủ. **Đầu vào của kiểm thử phải là quan hệ phụ thuộc thật**: để vào console cần SSO nào, để truy vấn log cần gateway nào, để chạy CI/CD cần runner và secret nào, để gọi IC cần mạng di động hay provider nào.

### 2.2. Điểm lỗi chung (common-mode failure)

Một phụ thuộc có thể nằm trên cả đường phục vụ khách hàng và đường ứng phó. Ví dụ Identity Provider dùng cho người mua và đăng nhập vào:

~~~mermaid
flowchart TB
    IDP["SSO / Identity Provider"]
    USER["Khách hàng đăng nhập"] --> IDP
    ONCALL["On-call"] --> IDP
    DASH["Dashboard"] -->|"xác thực qua"| IDP
    CHAT["Chat / Incident Tracker"] -->|"xác thực qua"| IDP
    PAM["PAM / JIT Access"] -->|"xác thực qua"| IDP
    CONSOLE["Cloud & Cluster Control"] -->|"cấp quyền qua"| PAM
    RUNBOOK["Runbook trên wiki"] --> IDP
~~~

Sơ đồ thể hiện **chiều phụ thuộc từ bên sử dụng đến bên cung cấp**, không phải hướng lưu lượng chính xác của từng request. Khi IdP hỏng, những công cụ phụ thuộc vào nó có thể mất chức năng dù máy chủ của chúng không lỗi. Nếu cả “tài khoản dự phòng” cũng phải vào vault bằng chính IdP này, phương án dự phòng chưa độc lập.

**Độc lập không chỉ là khác tên nhà cung cấp.** Hai công cụ khác nhau vẫn có thể cùng sử dụng DNS, một region cloud, cùng tổ chức IAM, mạng văn phòng, cùng kênh xác thực hoặc cùng nhà cung cấp hạ tầng. Phải kiểm tra **failure domain** và khả năng mất đồng thời.

### 2.3. Control plane khác data plane

- **Data plane:** Phần trực tiếp xử lý traffic/dữ liệu người dùng; có thể tiếp tục chạy khi quản trị bị lỗi.
- **Control plane:** Phần thay đổi, cấu hình, lập lịch, triển khai, phân phối quyền hoặc điều khiển dịch vụ.
- **Observability plane:** Đường thu thập/truy vấn tín hiệu giám sát; có thể suy giảm độc lập với đường phục vụ traffic.
- **Collaboration plane:** Paging, chat, cầu họp, ticket và truyền thông.

Mất control plane có thể chưa làm mọi request hiện tại thất bại nhưng **ngăn deploy, autoscale, rollback hoặc failover**. Đặc biệt: **CLI thường gọi cùng API với cloud console**; thay giao diện đồ họa bằng dòng lệnh **không tự tạo tính độc lập**. Kiểm thử phải xác minh backend API, credential, mạng và quyền của đường thay thế.

### 2.4. Ma trận phụ thuộc sơ bộ

| Tác vụ | SSO | DNS nội bộ | VPN/Bastion | Cloud Control Plane | Hệ thống log | Kênh chat |
| --- | --- | --- | --- | --- | --- | --- |
| Nhận page qua ứng dụng | Có thể | Không nhất thiết | Thường không | Không | Nguồn alert có thể phụ thuộc | Không |
| Tra cứu người đang trực | Thường có | Có thể | Có thể | Không | Không | Có thể |
| Xem dashboard | Thường có | Có | Có thể | Không | Tùy metric backend | Không |
| Đọc runbook trực tuyến | Thường có | Có | Có thể | Không | Không | Không |
| Rollback qua GitOps | Có thể | Có | Có thể | Có thể | Không bắt buộc để chạy | Không, nhưng cần phối hợp |
| Kiểm chứng kết quả rollback | Có thể | Có thể | Có thể | Không nhất thiết | Có thể là nguồn quan trọng | Không |

Đây chỉ là **mẫu phân tích**; cần điền theo hệ thống thật và đánh dấu **đã kiểm chứng, chưa rõ, khác theo vùng/phiên bản**. Một dấu “không” trong bảng không có nghĩa đường đi độc lập tuyệt đối nếu chưa phân tích đủ DNS, mạng và quyền.

## 3. Chọn tác vụ tối thiểu phải làm được khi có incident

Không cần mọi chức năng quản trị vẫn hoạt động trong mọi kịch bản. Nhưng phải xác định **những thao tác cần nhất để bảo vệ người dùng và phục hồi an toàn**.

### 3.1. Bộ tác vụ tối thiểu

1. **Phát hiện/nhận thông tin:** On-call nhận được cảnh báo hoặc phản ánh có mã dịch vụ và dấu hiệu tác động.
2. **Gọi người có thể hành động:** Tìm lịch trực hiện tại, huy động primary/backup và IC khi phù hợp.
3. **Thiết lập điểm điều phối:** Có kênh incident và cầu họp hoặc phương án tương đương; chia sẻ trạng thái chính thức.
4. **Xác minh phạm vi:** Đọc được ít nhất một nguồn dữ kiện đáng tin về ảnh hưởng người dùng, phân đoạn và thời gian.
5. **Đọc hướng dẫn:** Mở được runbook, sơ đồ phụ thuộc, danh bạ và điều kiện an toàn của biện pháp.
6. **Có quyền phù hợp:** Người được ủy quyền có thể xác thực và thực hiện tác vụ khôi phục cần thiết theo quyền, không mặc nhiên dùng quyền cao nhất.
7. **Triển khai biện pháp giảm thiểu:** Thao tác được phê duyệt, có giới hạn phạm vi và đường hoàn tác.
8. **Đo lại kết quả:** Kiểm tra end-to-end, dữ liệu, backlog, vùng người dùng bị ảnh hưởng và tác động phụ.
9. **Duy trì nhật ký/truyền thông:** Ghi quyết định, bằng chứng, timeline và cập nhật cho đúng đối tượng.
10. **Trở về trạng thái bình thường:** Thu hồi phiên đặc quyền, đối chiếu nhật ký dự phòng và đóng kênh ứng phó theo chính sách.

Với mỗi tác vụ, chỉ định **owner, nguồn chính, nguồn dự phòng, giới hạn và phép kiểm tra thực tế**. Một bản danh sách “có backup” nhưng không chỉ ra backup dành cho **tác vụ nào** rất khó được nghiệm thu.

### 3.2. Ví dụ phân loại mức quan trọng

| Tác vụ | Khi không làm được | Mức ưu tiên kiểm thử |
| --- | --- | --- |
| Gọi người trực và IC | Không có người phối hợp, chậm tuyên bố incident | Rất cao |
| Xác minh trải nghiệm người dùng | Có nguy cơ phân cấp sai và tuyên bố khôi phục sai | Rất cao |
| Đọc runbook cho failover dữ liệu | Thao tác rủi ro cao thiếu điều kiện an toàn | Rất cao |
| Rollback thay đổi ứng dụng | Mất một phương án giảm thiểu quan trọng | Cao, phụ thuộc chiến lược khôi phục |
| Gửi email báo cáo nội bộ định kỳ | Truyền thông có thể trễ nhưng còn kênh khác | Theo yêu cầu vận hành |
| Xem dashboard chi tiết cho tính năng tùy chọn | Có thể dùng metric tổng hợp hoặc kiểm tra khác | Theo tác động thực tế |

Mức ưu tiên **không đồng nhất với severity**. Đây là ưu tiên **chuẩn bị năng lực**; severity vẫn được đánh giá theo ảnh hưởng của sự cố đang diễn ra.

## 4. Xác định kịch bản gián đoạn cần kiểm tra

### 4.1. Không chỉ kiểm tra một kịch bản mất SSO

| Kịch bản | Dấu hiệu ở bộ công cụ | Điều phải kiểm chứng |
| --- | --- | --- |
| **SSO/Identity lỗi** | Không tạo được phiên mới; phiên cũ có thể vẫn dùng | Đường nhận page, danh bạ, runbook, quyền khẩn có thực sự độc lập? |
| **DNS hoặc certificate lỗi** | URL không phân giải hoặc TLS thất bại | Đường thay thế được duyệt có phụ thuộc cùng DNS/CA không? |
| **VPN/bastion/mạng văn phòng lỗi** | Không vào được mạng quản trị | Đường quản trị ngoài băng được phê duyệt có hoạt động không? |
| **Một cloud region/AZ lỗi** | Công cụ và sản phẩm cùng nằm trong vùng hỏng | Catalog, bridge, observability và quyền điều khiển ở failure domain nào? |
| **Control plane suy giảm** | Console/CLI hoặc deploy API lỗi | Có phương án giảm thiểu khác trong giới hạn đã chuẩn bị? |
| **PAM/secret vault lỗi** | Không nâng quyền hoặc lấy chứng thực theo đường thường | Quy trình khẩn có thể được kích hoạt, giám sát và thu hồi? |
| **Metrics/logging lỗi** | Dashboard trống, dữ liệu cũ, trace thiếu | Còn nguồn xác minh độc lập và cách ghi bằng chứng không? |
| **Chat/tracker/bridge lỗi** | Không tạo kênh, họp hoặc ghi timeline | Kênh dự phòng, host dự phòng, nhật ký tạm và nhập bù? |
| **Paging provider lỗi** | Không gửi cuộc gọi hoặc không cập nhật ACK | Có đường liên hệ khác và bản danh bạ tối thiểu có bảo vệ? |
| **Vendor portal lỗi** | Không mở được ticket hỗ trợ khẩn | Có tuyến liên hệ theo hợp đồng và owner nội bộ? |
| **Thiết bị/MFA của người trực lỗi** | Người có quyền không thể xác thực | Phương thức xác thực dự phòng đủ mạnh và người trực thay thế? |
| **Lỗi đồng thời** | SSO và chat hoặc region và logging cùng hỏng | Phương án độc lập thực chất, không chỉ là nhiều link cùng miền |

Để chọn kịch bản, dùng **lịch sử sự cố, kiến trúc phụ thuộc, rủi ro dữ liệu, giờ cao điểm và những thay đổi gần đây**. Không nhất thiết diễn tập tất cả kịch bản bằng fault injection thực; tabletop và kiểm thử không phá hủy có thể kiểm chứng nhiều bước nguy hiểm.

### 4.2. Phạm vi kịch bản phải cụ thể

Ví dụ “SSO hỏng” còn mơ hồ. Cần nói rõ:

- Không đăng nhập mới được nhưng session cũ có thể sống, hay toàn bộ token bị từ chối?
- Một region, một tenant IAM hay cả tổ chức?
- DNS vẫn hoạt động hay cũng lỗi?
- Kênh pager có bị ảnh hưởng bởi SSO không?
- Có người được cấp quyền trước hay phải nâng JIT trong lúc sự cố?
- Đường quan sát có đủ mới để xác nhận rollback không?

Nếu diễn tập chỉ dùng phiên đăng nhập từ trước, kết quả **không chứng minh một người trực mới nhận ca có thể truy cập khi SSO lỗi**. Phải kiểm tra đúng điều kiện đầu vào đã định.

## 5. Thiết kế phương án dự phòng theo chức năng

### 5.1. Một bảng phương án, không phải danh sách URL

| Chức năng | Đường chính | Đường dự phòng có thể xem xét | Điều kiện an toàn |
| --- | --- | --- | --- |
| Paging | Ứng dụng và voice của provider A | Kênh gọi khác có route đã kiểm chứng | Không phơi bày số cá nhân ngoài hệ thống được phép |
| Danh bạ | Catalog qua SSO | Bản liên hệ tối thiểu có custody hoặc truy cập độc lập | Có owner cập nhật, quyền đọc giới hạn, kiểm soát phiên |
| Phối hợp | Chat chính | Conference/đường nhắn khác được phê duyệt | Xác nhận thành phần và kênh chính hiện tại |
| Runbook | Wiki/repository qua SSO | Snapshot offline được kiểm soát hoặc phương thức độc lập | Có phiên bản, ngày xác minh, không chứa secrets |
| Telemetry | Dashboard trung tâm | SLI từ edge, synthetic test, chỉ số từ hệ thống khác | Hiển thị tuổi dữ liệu và phạm vi đo |
| Điều khiển | Console/GitOps/PAM thường | Quy trình khôi phục khác đã được thiết kế và thử | Không vượt quyền, không giả định CLI độc lập với API |
| Nhật ký | Incident tracker | Mẫu log dự phòng có bảo vệ | Timestamp, người ghi, nhập bù và kiểm toán |
| Truyền thông | Status page chính | Kênh được phê duyệt khác qua Communications | Có người duyệt và một thông điệp nhất quán |

**Dự phòng phải có chủ đích:** Một công cụ thứ hai chỉ có ý nghĩa nếu **đáp ứng cùng tác vụ cốt lõi**, **có đường truy cập thật** và **không cùng điểm lỗi đang xét**.

### 5.2. Đặt “đường đi tối thiểu” cho mỗi tình huống

Ví dụ khi SSO lỗi, đường tối thiểu có thể là:

~~~mermaid
flowchart LR
    ALERT["Alert / khách hàng báo lỗi"] --> PAGE["Paging độc lập đủ dùng"]
    PAGE --> OWNER["On-call + IC"]
    OWNER --> BRIDGE["Kênh phối hợp dự phòng"]
    BRIDGE --> EVIDENCE["Số liệu ảnh hưởng còn truy cập được"]
    EVIDENCE --> RUNBOOK["Runbook dự phòng được kiểm chứng"]
    RUNBOOK --> ACCESS["Quyền khôi phục được ủy quyền"]
    ACCESS --> ACTION["Biện pháp giảm thiểu an toàn"]
    ACTION --> VERIFY["Kiểm chứng hành trình & dữ liệu"]
    VERIFY --> RECORD["Nhật ký và nhập bù"]
~~~

Đường đi trên là **quy trình điều phối**, không phải chỉ dẫn kỹ thuật để vượt hệ thống bảo mật. Điểm quan trọng là mỗi mũi nối phải được **chứng minh bằng thử nghiệm**, không chỉ vẽ trong sơ đồ.

### 5.3. Biện pháp dự phòng có thể giảm chức năng

Khi logging trung tâm lỗi, có thể dựa vào synthetic transaction và metric khác để ước lượng ảnh hưởng trước mắt, nhưng **không được tuyên bố biết đầy đủ root cause hoặc tính đúng đắn dữ liệu**. Khi công cụ deploy không hoạt động, có thể lựa chọn giảm tải, cô lập một tuyến lỗi hoặc tạm dừng chức năng đã được phê duyệt, nhưng chỉ nếu đường đó thật sự hoạt động và an toàn.

**Degraded operations** (vận hành suy giảm) cần ghi rõ:

1. Chức năng nào vẫn làm được?
2. Chức năng hoặc bằng chứng nào đang thiếu?
3. Rủi ro còn lại là gì?
4. Ai chấp nhận rủi ro và giới hạn thời gian?
5. Tín hiệu nào buộc phải dừng thay đổi hoặc chuyển cấp?

Nếu không còn cách quan sát kết quả thay đổi, nhiều thao tác có rủi ro cao **phải được hoãn hoặc áp dụng kiểm soát bổ sung**, thay vì làm mù rồi hy vọng khôi phục.

## 6. Xây dựng quy trình kiểm thử nhiều lớp

Kiểm thử một công cụ nên đi từ **khả năng tìm đường** tới **khả năng hoàn thành công việc và ghi chứng cứ**. Cần dùng danh tính và thiết bị đại diện cho **người trực thực tế**, không chỉ tài khoản admin của người thiết kế hệ thống.

### 6.1. Lớp A — Discoverability

- Từ cảnh báo hiện có, có tìm được service ID, owner, lịch trực, runbook và đường dự phòng không?
- Người mới được đưa vào ca có biết **khi nào** được dùng đường dự phòng và cần gọi ai?
- Có thể tìm thông tin khi wiki chính hoặc SSO không mở được không?
- Tài liệu dự phòng có phiên bản, ngày kiểm chứng và người phụ trách không?

**Bằng chứng:** ID cảnh báo thử, liên kết hoặc bản ghi đã kiểm chứng, thời gian người trực tìm đúng quy trình và ảnh chụp không có dữ liệu nhạy cảm.

### 6.2. Lớp B — Connectivity và authentication

- Đường mạng thay thế thực sự truy cập được từ thiết bị được phép?
- DNS/TLS, mạng quản trị, VPN/bastion dự phòng có dùng cùng thành phần đang giả lập lỗi?
- Người trực có thể xác thực bằng cơ chế được phê duyệt khi phiên đăng nhập cũ hết hạn không?
- MFA hoặc thiết bị dự phòng còn hiệu lực không?

Không “thử nhanh” bằng cách tắt TLS validation hoặc bỏ MFA. Nếu một đường chỉ hoạt động khi vô hiệu hóa kiểm soát an ninh, ghi **FAIL** và thiết kế lại.

### 6.3. Lớp C — Authorization và quyền thao tác

- Người trực có quyền **đọc đúng dữ liệu** phục vụ triage không?
- Với tác vụ cần JIT/PAM, có cách cấp, phê duyệt và thu hồi khi hệ thống chính lỗi không?
- Với quyền break-glass, có đúng điều kiện kích hoạt, phạm vi, người giám sát và dấu vết?
- Quyền có giới hạn tài nguyên, môi trường và thời hạn hay quá rộng?

Nên kiểm tra bằng **tác vụ vô hại hoặc đọc-only**, hoặc trong sandbox có mô hình quyền tương đương. Việc chạy thao tác thay đổi production trong diễn tập phải được phê duyệt riêng, có stop condition và kế hoạch hoàn tác.

### 6.4. Lớp D — Dữ liệu có ý nghĩa

- Dashboard có hiển thị rõ **last update** và thời gian trễ/độ mới của số liệu?
- Log/trace đang thu thập ở tất cả region liên quan hay chỉ ở vùng còn khỏe?
- Synthetic test có đo **kết quả người dùng** hay chỉ kiểm tra HTTP 200?
- Có nguồn quan sát khác để đối chiếu nếu nguồn chính mất không?
- Người trực có biết giới hạn của dữ liệu còn lại và không nhầm “không thấy lỗi” với “đã khôi phục”?

**Thành công giả:** Truy cập dashboard được nhưng mọi đồ thị đứng yên ở thời điểm trước sự cố. Bài test phải phân biệt **khả dụng của giao diện** và **tính hữu dụng của dữ liệu**.

### 6.5. Lớp E — Tác vụ đầu-cuối và tính đúng đắn

Một kịch bản hoàn chỉnh cần chứng minh rằng người trực:

1. Tạo/nhận incident ID và gọi đúng owner/IC.
2. Mở được nguồn xác minh ảnh hưởng khách hàng.
3. Mở được runbook và hiểu giới hạn an toàn.
4. Có đúng quyền để **mô phỏng hoặc thực hiện một tác vụ được cho phép**.
5. Ghi người phê duyệt, phạm vi và kết quả thao tác.
6. Xác minh trải nghiệm người dùng, dữ liệu/backlog và các phân đoạn đã bị ảnh hưởng.
7. Thu hồi quyền nếu được nâng, và đồng bộ nhật ký dự phòng vào nguồn chuẩn.

Không phải mọi bài test đều cần gây lỗi production. **Tabletop kết hợp kiểm tra quyền đọc, đường dự phòng và thao tác thử an toàn** có thể đủ để xác nhận nhiều giả định; đánh dấu rõ phần chưa được kiểm chứng trong điều kiện lỗi thực.

## 7. Thiết kế ma trận kiểm thử và tiêu chí PASS/FAIL

### 7.1. Một test case tốt cần những trường nào?

| Trường | Câu hỏi cần được trả lời |
| --- | --- |
| **test_id / version** | Đây là phiên bản nào của tình huống? |
| **mục tiêu tác vụ** | Người trực cần hoàn thành việc gì, không chỉ mở được URL? |
| **failure condition** | Phụ thuộc nào giả lập mất; trạng thái phiên, vùng và mạng ra sao? |
| **đối tượng kiểm tra** | Người trực mới, IC dự phòng, SME, Communications hay vendor liaison? |
| **đường chính / dự phòng** | Đường nào được kỳ vọng còn hoạt động; mức độc lập được chứng minh thế nào? |
| **điều kiện tiên quyết** | Quyền, kênh phê duyệt, thiết bị thử, dữ liệu test và phạm vi an toàn? |
| **các bước quan sát được** | Xác minh reachability, AuthN, AuthZ, dữ liệu, hành động, audit |
| **acceptance criteria** | Điều kiện PASS cụ thể, có giới hạn thời gian phù hợp RTO |
| **stop conditions** | Khi nào dừng để tránh ảnh hưởng khách hàng và bảo mật? |
| **evidence / owner** | Ai lưu bằng chứng, ai xử lý FAIL và kiểm thử lại? |

**Một test case chỉ ghi “backup chat có hoạt động không?” là quá mơ hồ.** Cần định nghĩa: trong giả định SSO không khả dụng, on-call A và IC B có thể mở hội nghị dự phòng, xác nhận người tham gia, trao đổi trạng thái và ghi biên bản trong thời hạn mục tiêu hay không.

### 7.2. Ma trận ví dụ cho một hệ thống thanh toán

| Test ID | Gián đoạn giả lập | Tác vụ cần duy trì | Phép kiểm tra có thể chứng minh | Tiêu chí đạt |
| --- | --- | --- | --- | --- |
| **T01** | SSO không cấp phiên mới | Tìm runbook và gọi IC | Người trực mới dùng đường dự phòng được duyệt | Truy cập đúng tài liệu/đầu mối, không dùng phiên cũ làm bằng chứng duy nhất |
| **T02** | Chat chính không mở | Điều phối nhiều đội | Mở bridge/kênh thay thế, phân công và ghi timeline | Có trạng thái chung, owner và mốc cập nhật |
| **T03** | Dashboard trung tâm mất ingest | Đo impact | Đọc SLI độc lập, synthetic test có kiểm soát | Thấy tuổi dữ liệu, đo đúng hành trình và nhận biết vùng mù |
| **T04** | VPN/bastion chính lỗi | Kiểm tra control path | Truy cập qua phương thức quản trị đã duyệt | Xác thực mạnh, đủ quyền, không mở cổng trái phép |
| **T05** | PAM/JIT lỗi | Có quyền khôi phục trong ngoại lệ | Thử quy trình khẩn theo vai trò và điều kiện | Có phê duyệt/ủy quyền, audit, phạm vi, thu hồi được |
| **T06** | Region A lỗi | Tiếp tục điều phối và xem telemetry | Công cụ điều phối/quan sát ngoài vùng lỗi | Liên kết và dữ liệu còn dùng được theo phạm vi đã ghi |
| **T07** | Cloud console lỗi | Đánh giá phương án control path | So sánh API/CLI hoặc đường thay thế và phụ thuộc thật | Không tuyên bố PASS nếu backend control plane cùng lỗi |
| **T08** | Incident tracker lỗi | Giữ timeline | Mẫu ghi chép dự phòng, thử nhập bù | Không mất người quyết định, timestamp hay nguồn chứng cứ |
| **T09** | Paging vendor lỗi | Gọi người trực cần thiết | Dùng tuyến liên lạc dự phòng được kiểm soát | Đúng người xác nhận và chuyển giao trách nhiệm |
| **T10** | SSO + logging cùng lỗi | Khôi phục có kiểm soát | Tabletop giới hạn thao tác và ghi chứng cứ bù | Biết thao tác nào được phép, thao tác nào phải hoãn |

Ma trận là **ví dụ**. Không nên ký duyệt “khả năng sẵn sàng” nếu chỉ thực hiện T01 nhưng các nhánh có nguy cơ lớn khác vẫn **NOT TESTED**.

### 7.3. Quy tắc chấm trạng thái

- **PASS:** Hoàn thành tác vụ theo điều kiện kiểm thử, có bằng chứng đủ để tái hiện và không vi phạm điều kiện an toàn.
- **PASS WITH LIMITATIONS:** Hoàn thành một phần chức năng nhưng có giới hạn được đánh giá/chấp thuận, ví dụ chỉ đọc được metric tổng hợp thay vì trace chi tiết.
- **FAIL:** Không đạt điều kiện tối thiểu, sử dụng đường không được phép hoặc không thể kiểm chứng kết quả.
- **BLOCKED:** Chưa thể thử do điều kiện bên ngoài (chưa có tài khoản thử, vendor không hỗ trợ), có owner và kế hoạch xử lý.
- **NOT TESTED:** Chưa có bằng chứng; **không** tự tính là PASS.

Mỗi kết quả phải kèm ngày, môi trường, danh tính vai trò người thử, trạng thái các phụ thuộc, phiên bản runbook và đường dẫn chứng cứ. **PASS ở staging không tương đương chứng minh production khi SSO production lỗi**; ghi mức độ tương đồng và giới hạn suy rộng.

## 8. An toàn khi diễn tập và giới hạn của fault injection

Mục tiêu của bài học là **xác minh khả năng ứng phó**, không tạo thêm incident thật. Phương pháp diễn tập cần tỷ lệ với rủi ro.

### 8.1. Các mức diễn tập

| Mức | Cách tiến hành | Phù hợp để xác minh | Giới hạn |
| --- | --- | --- | --- |
| **Tabletop** | Giả lập kịch bản và quyết định bằng lời/tài liệu | Điều kiện kích hoạt, vai trò, chuyển cấp, quy trình fallback | Không chứng minh dịch vụ/kết nối thật hoạt động |
| **Walkthrough** | Người trực thực sự tìm tài liệu, gọi route test, mở kênh thử | Discoverability, quyền đọc, link, handoff | Chưa xác minh khôi phục trong tình huống lỗi thật |
| **Non-destructive technical test** | Truy vấn read-only, test identity/route trong sandbox hoặc phạm vi an toàn | AuthN/AuthZ, API/query, audit, quyền tạm thời | Có thể khác production và phụ thuộc thực |
| **Controlled game day** | Giả lập suy giảm với phạm vi/giới hạn được duyệt | Quan sát hành vi của quy trình và công cụ khi điều kiện thay đổi | Cần chuẩn bị kỹ, người giám sát, tiêu chí dừng |
| **Production resilience exercise** | Kiểm thử hạ tầng production với ràng buộc nghiêm ngặt | Một số giả định quan trọng chỉ có thể chứng minh trong môi trường thật | Rủi ro cao, cần phê duyệt, canary, rollback và giám sát liên tục |

**Không tự ý ngắt SSO/VPN, tắt audit, xóa chứng thực hay phá hoại telemetry production để thử.** Có thể dùng mô phỏng mạng, môi trường test, phương thức kiểm tra read-only, fault injection ở phạm vi được duyệt và tabletop cho các bước không an toàn.

### 8.2. Trước khi chạy một game day

1. Có **người sở hữu bài test, người duyệt và người giám sát**, liên hệ khẩn ngoài hệ thống bị giả lập lỗi.
2. Xác định rõ **blast radius được phép**, hệ thống, region, người dùng giả lập, thời gian và những tài nguyên tuyệt đối không chạm tới.
3. Nêu **giả thuyết** và đầu ra quan sát được, không chỉ “thử cho biết”.
4. Kiểm tra alert/incident thật không bị bỏ lỡ hoặc bị suppression ngoài ý muốn.
5. Chuẩn bị cách **dừng test, hoàn tác và xác nhận trạng thái bình thường**.
6. Bảo đảm các thao tác với dữ liệu thanh toán, quyền riêng tư hoặc an ninh có người có thẩm quyền và quy trình riêng.
7. Thông báo trước cho các bên liên quan theo chính sách; không tạo nhầm lẫn với sự cố thật.
8. Chỉ dùng **tài khoản thử và dữ liệu thử** khi có thể; không đặt secrets thực vào tài liệu test.

### 8.3. Điều kiện dừng

Dừng bài thử khi xảy ra một trong các tình huống:

- SLI người dùng suy giảm vượt phạm vi được duyệt hoặc ảnh hưởng sang region/tenant thật không dự kiến;
- Không còn cách quan sát và khôi phục an toàn;
- Xuất hiện rủi ro mất dữ liệu, giao dịch trùng hoặc truy cập vượt quyền;
- Logging/cảnh báo an ninh ngừng hoạt động ngoài điều kiện test;
- Người giám sát hoặc người có quyền ra lệnh dừng không còn liên lạc được;
- Có incident production độc lập xảy ra, cần trả nguồn lực cho ứng phó thực.

**Bằng chứng một bài test đã dừng an toàn** quan trọng không kém PASS của chức năng. Ghi trạng thái cuối, quyền đã thu hồi, tài nguyên đã hoàn tác và bất kỳ tác động nào còn tồn.

## 9. Bài thử cụ thể: SSO gián đoạn

### 9.1. Mục tiêu

Chứng minh rằng một người trực **không có phiên SSO sẵn từ trước** vẫn có thể tham gia xử lý incident đăng nhập production: tìm owner/IC, xem runbook, truy cập nguồn dữ liệu ảnh hưởng, sử dụng một đường khôi phục được ủy quyền và ghi lại hoạt động.

**Không cần cố tình làm hỏng SSO thật.** Có thể diễn tập giới hạn tình huống bằng tài khoản/thí nghiệm hoặc môi trường kiểm thử phù hợp; ghi chính xác bước nào chỉ được mô phỏng.

### 9.2. Các phép kiểm tra

| Bước | Tác vụ | Bằng chứng đạt | Dấu hiệu FAIL |
| --- | --- | --- | --- |
| **1** | Người trực không dùng session cũ, tìm hồ sơ khẩn | Truy cập được bản chỉ mục trong phạm vi cho phép | Chỉ mở được do tab SSO đã đăng nhập sẵn |
| **2** | Gọi người trực dự phòng hoặc IC | Có xác nhận và thời điểm nhận việc | Danh bạ dự phòng nằm sau chính SSO hỏng |
| **3** | Thiết lập kênh điều phối | Bridge/kênh thay thế có host và người tham gia | Link có nhưng mọi người phải qua IdP hỏng |
| **4** | Đọc runbook đã xác minh | Biết phiên bản, giới hạn và người phê duyệt | Bản offline cũ không có điều kiện an toàn |
| **5** | Xác minh impact | Có nguồn chỉ số đủ mới, thể hiện độ trễ dữ liệu | Dashboard tải giao diện nhưng metric đóng băng |
| **6** | Kiểm tra quyền khôi phục | Trình diễn luồng AuthN và scope đã duyệt, ưu tiên read-only | Đòi dùng mật khẩu dùng chung, bỏ MFA hoặc cấp root vô hạn |
| **7** | Ghi audit và kết thúc thử | Có request/session reference, người thực hiện, kết quả, revoke | Mở phiên đặc quyền xong không kiểm tra thu hồi |
| **8** | Tái nhập trạng thái | Timeline phản ánh những gì làm được/chưa thử | Báo cáo “khôi phục được” dù chưa kiểm tra control path |

**Kết quả phải ghi hai chiều:** công cụ nào vẫn dùng được, công cụ nào không; phương án backup nào hoạt động, phương án nào phụ thuộc vòng. Nếu quyền emergency access chỉ được kiểm tra trong sandbox, ghi **TESTED IN SANDBOX**, không thay bằng tuyên bố chắc chắn rằng production đã được kiểm chứng.

### 9.3. Câu hỏi vận hành

- Khi session cũ hết hạn, đường dự phòng có còn hoạt động?
- Nếu người giữ chứng thực khẩn nghỉ hoặc mất thiết bị, có secondary custody/approver hợp lệ?
- Audit có thể ghi độc lập với IdP đang lỗi không, hoặc có kiểm soát bù được chấp thuận?
- Người trực có biết **điều kiện kích hoạt** break-glass thay vì coi nó như lối tắt?
- Sau khi SSO phục hồi, cách trở về đường thường và thu hồi quyền đặc biệt ra sao?

## 10. Bài thử cụ thể: Mất khả năng quan sát

### 10.1. Khi dashboard xanh không có nghĩa là dịch vụ khỏe

Hệ thống metrics có thể mất ingest, log collector bị cô lập hoặc trace sampling không đại diện cho traffic. Trong những trường hợp này, cần kiểm tra **sức khỏe của chính hệ thống quan sát**:

| Kiểm tra | Nội dung |
| --- | --- |
| **Freshness** | Timestamp mới nhất của dữ liệu, độ trễ thu thập và độ trễ query |
| **Coverage** | Region, cluster, version, service và nhóm người dùng nào có số liệu |
| **Integrity** | Metric có bị ghi trùng, thiếu dữ liệu, thay đổi mẫu số hay drop sample không |
| **Independent signal** | Synthetic test, edge logs, kết quả nghiệp vụ, phản ánh người dùng hoặc metric từ hệ thống khác |
| **Actionability** | Dữ liệu đủ để phân cấp ảnh hưởng và kiểm tra hiệu quả biện pháp không |

**Không đặt cảnh báo chỉ trên dữ liệu của chính hệ thống đang có thể bị mất.** Khi giám sát bị suy giảm, cần có một tín hiệu sức khỏe của pipeline hoặc kiểm thử độc lập đủ để phát hiện vùng mù.

### 10.2. Chọn phép kiểm chứng thay thế theo mục tiêu

| Cần xác minh | Nguồn dự phòng khả dĩ | Điều không thể suy ra |
| --- | --- | --- |
| Người dùng mở được trang | Synthetic HTTP/client journey từ điểm độc lập | HTTP 200 không chứng minh thanh toán/tạo đơn đúng |
| Hành trình tạo đơn thành công | Giao dịch tổng hợp an toàn và số liệu nghiệp vụ | Một giao dịch test không đại diện mọi region/tenant |
| Nhiều vùng bị ảnh hưởng? | Edge hoặc load balancer metrics phân vùng | Không thấy lỗi ở edge chưa chứng minh backend/data đúng |
| Job nền đang chạy? | Broker age/lag, số sự kiện hoàn tất, kiểm tra business outcome | Queue còn consumer không đồng nghĩa không mất hoặc lặp sự kiện |
| Dữ liệu nhất quán? | Đối soát có kiểm soát, kiểm tra bản ghi đã cam kết | API báo thành công chưa chứng minh không có giao dịch trùng |

Một bài diễn tập mất observability cần yêu cầu người trực nói rõ **có thể kết luận điều gì, điều gì vẫn chưa biết**. Nếu không còn nguồn tin cậy để xác nhận an toàn của một thay đổi nguy cơ cao, phải chuyển cấp hoặc tạm dừng theo chính sách.

## 11. Bài thử cụ thể: Mất mạng quản trị hoặc control plane

### 11.1. Những đường đi dễ bị nhầm

Giả sử cloud console không mở được. Người trực thử CLI và CLI báo lỗi API tương tự. **Đây không phải hai đường điều khiển độc lập** nếu cùng backend control plane. Một đường fallback phải được kiểm tra từ **thiết bị, định danh, mạng, API đến quyền**.

Trong một hệ thống Kubernetes:

- Workload có thể đang phục vụ traffic, nhưng không thể tạo pod mới nếu control plane không hoạt động.
- Đường kết nối trực tiếp tới node có thể không được cho phép hoặc tăng rủi ro an ninh; không tự biến nó thành giải pháp khẩn.
- GitOps runner có thể đang nằm trong chính cluster hoặc phụ thuộc cloud API bị lỗi.
- Cấu hình rollback có thể dùng được nhưng dữ liệu mới đã migration khiến phiên bản cũ không an toàn.

### 11.2. Kiểm thử có kiểm soát

1. Chọn một **tác vụ rõ**: quan sát trạng thái deploy hoặc diễn tập rollback trong sandbox.
2. Vẽ chuỗi phụ thuộc của console, API/CLI, GitOps/CI và đường phê duyệt.
3. Kiểm tra khi mất DNS hoặc VPN chính, đường điều khiển được phép nào còn truy cập?
4. Kiểm tra quyền read-only trước và quyền thực thi theo runbook trong phạm vi test.
5. Đánh giá nếu control plane chính mất, **biện pháp suy giảm khác** (giảm tải qua edge độc lập, tạm dừng phát hành, chuyển hướng traffic đã chuẩn bị) có khả thi hay không.
6. Xác nhận mọi phương án có **giới hạn an toàn, tính nhất quán dữ liệu và phép kiểm chứng**.

Một số kịch bản có thể **không có phương án thao tác kỹ thuật an toàn** khi backend quản lý của nhà cung cấp mất. Khi đó kết quả đúng là ghi **giới hạn đã biết**, kích hoạt liên hệ vendor, điều phối ảnh hưởng và tập trung tránh làm sự cố lan rộng, thay vì tự nhận “luôn có đường dự phòng”.

## 12. Bài thử cụ thể: Công cụ phối hợp và nhật ký không hoạt động

### 12.1. Kịch bản

Trong major incident, chat chính bị gián đoạn, conference bridge bị chặn do cùng SSO, còn incident tracker không ghi được sự kiện. Các đội kỹ thuật vẫn có quyền quan sát và thao tác.

**Mục tiêu:** Duy trì một **người điều phối được xác nhận**, một **kênh liên lạc thay thế**, một **nguồn trạng thái tạm thời** và một **timeline không mất mốc**.

### 12.2. Thực hành chuyển kênh

| Bước | Hành động | Điều phải xác minh |
| --- | --- | --- |
| **1** | IC hoặc duty coordinator xác nhận công cụ chính lỗi | Có bằng chứng và thời điểm, không chỉ do một người không vào được |
| **2** | Kích hoạt bridge/kênh thay thế đã chuẩn bị | Host dự phòng, danh sách người cần có, quyền tham gia phù hợp |
| **3** | Công bố kênh chính mới theo đường liên hệ được duyệt | Primary/backup và nhóm phụ thuộc đều nhận, ACK/tiếp nhận |
| **4** | Scribe mở mẫu nhật ký dự phòng được kiểm soát | Có incident ID, timestamp offset, vai trò và nguồn bằng chứng |
| **5** | Tiếp tục điều phối quyết định | Thay đổi production có owner, phê duyệt, kết quả và rủi ro |
| **6** | Công cụ chính khôi phục, đối chiếu nhập bù | Không mất dòng timeline; ghi thời điểm gốc và thời điểm nhập bù |
| **7** | Chốt một nguồn chính, đóng đường tạm | Người tham gia biết dùng kênh nào, dữ liệu nhạy cảm được bảo vệ |

**Sai lầm phổ biến:** Mỗi đội tạo một tài liệu timeline tạm khác nhau rồi không ai biết bản nào chuẩn. Cần một **Scribe hoặc người được giao quyền** chịu trách nhiệm thu thập, nhập bù, giải quyết sự kiện trùng và lưu bản gốc theo chính sách.

### 12.3. Mẫu nhật ký dự phòng

~~~markdown
# Incident tạm: INC-EXAMPLE-2026-31

Nguồn ghi tạm: bản được phê duyệt khi tracker chính không hoạt động
Thời điểm bắt đầu: 2026-11-20T02:20:00+07:00
IC: Vai trò duty-incident-commander
Scribe: Người ghi được phân công
Kênh điều phối hiện tại: bridge dự phòng đã phê duyệt
Severity: SEV-2 tạm thời; cần đánh giá lại theo ảnh hưởng
Impact đã biết: người dùng đăng nhập ở region A thất bại
Những điều chưa biết: phạm vi theo tenant, thời điểm bắt đầu chính xác

## Timeline
| Occurred at | Recorded at | Loại | Nội dung | Owner | Bằng chứng |
| --- | --- | --- | --- | --- | --- |
| 02:14 ICT | 02:21 ICT | Observation | Login success giảm | On-call | SLI nguồn B |
| 02:18 ICT | 02:21 ICT | Decision | Tuyên bố incident | IC | Policy record |
| 02:24 ICT | 02:24 ICT | Action | Chuyển bridge dự phòng | Coordinator | Kênh test ID |

## Các việc còn mở
| Việc | Người nhận | Mốc phản hồi | Rủi ro |
| --- | --- | --- | --- |
| Kiểm tra quyền khôi phục | IAM on-call | 02:30 ICT | Không mở quyền rộng |
| Xác minh ảnh hưởng người dùng | Identity on-call | 02:30 ICT | Dữ liệu region chưa đầy đủ |

Nhập bù vào incident tracker sau khi công cụ chính khôi phục; giữ timestamp gốc.
~~~

Mẫu không chứa secrets hay dữ liệu cá nhân. Nếu phải tạm ghi offline, cần bảo vệ thiết bị/tệp và chuyển vào kho đúng quyền. **Ghi tạm không tương đương audit API đầy đủ**; phải nêu rõ giới hạn nguồn chứng cứ.

## 13. Giữ kiểm soát an ninh trong chế độ khẩn

Khả năng truy cập công cụ là điều kiện khôi phục, nhưng không được đạt bằng cách tạo một điểm yếu không kiểm soát.

### 13.1. Các kiểm soát phải được chứng minh

| Rủi ro | Điều cần kiểm thử |
| --- | --- |
| **Tài khoản khẩn không có người quản lý** | Có owner, approver dự phòng và đường custody rõ |
| **Dùng chung chứng thực** | Có thể xác định người thực sự sử dụng và không chuyển token qua chat |
| **Mất xác thực mạnh** | Còn phương thức AuthN độc lập, đủ an toàn và đã đăng ký |
| **Quyền vượt phạm vi** | Role chỉ đủ tài nguyên/khả năng cần thiết hoặc có kiểm soát bù được phê duyệt |
| **Không có audit** | Có log trực tiếp hoặc cơ chế chứng cứ bù cùng quy trình nhập/đối chiếu |
| **Không thu hồi quyền** | Có cách đóng phiên, revoke và rotate khi policy yêu cầu |
| **Runbook dự phòng chứa bí mật** | Snapshot được bảo vệ, tài liệu không chứa mật khẩu/OTP/khóa API |
| **Vendor tham gia kênh rộng** | Có quyền theo mục đích và phạm vi, bridge riêng nếu cần |

**Không thực hiện kiểm thử bằng việc phát tán thông tin đăng nhập thật hoặc cố vượt MFA.** Với break-glass, diễn tập phải do IAM/Security và owner cho phép; tốt nhất kiểm tra read-only hoặc trong môi trường an toàn với cơ chế tương đương.

### 13.2. Khi công cụ ghi audit cũng lỗi

Chính sách phải định nghĩa:

- Những thao tác nào **không được làm** nếu thiếu khả năng truy vết tối thiểu.
- Những hành động phục hồi thiết yếu nào có **ủy quyền trước và kiểm soát bù**.
- Ai ghi bằng chứng bổ sung, timestamp, người làm, tài nguyên và kết quả.
- Khi telemetry/audit trở lại, ai đối chiếu sự kiện để phát hiện khác biệt.
- Thời hạn hậu kiểm, thu hồi quyền và xử lý phát hiện bất thường.

Không ghi kết luận “không có thay đổi bất thường” nếu trong thời gian đó audit hoàn toàn không có dữ liệu. Ghi **mức chắc chắn thực tế** và các khoảng trống còn lại.

## 14. Bản ghi kiểm thử và bằng chứng nghiệm thu

### 14.1. Một bản ghi có cấu trúc

YAML sau là **định dạng minh họa**, không phải schema bắt buộc của hệ thống quản lý game day.

~~~yaml
test_id: access-when-sso-down-001
title: Kiem tra bo cong cu ung pho khi SSO khong cap session moi
version: "1.0-example"
owner_team: reliability-operations
reviewers:
  - identity-platform
  - security-iam
  - incident-command

scope:
  environment: controlled-test
  impacted_dependency: corporate-sso
  assumption: new_sessions_cannot_be_created
  existing_sessions: not_used_as_success_evidence
  critical_user_journey: user-login

tasks:
  - id: discover
    expected: find_runbook_and_oncall_without_primary_wiki
    evidence_required: true
  - id: coordinate
    expected: incident_bridge_and_owner_handoff_work
    evidence_required: true
  - id: observe
    expected: read_fresh_independent_user_impact_signal
    evidence_required: true
  - id: authorize
    expected: follow_approved_emergency_access_process
    evidence_required: true
  - id: recover
    expected: simulate_authorized_safe_recovery_action
    evidence_required: true
  - id: close
    expected: revoke_access_and_reconcile_timeline
    evidence_required: true

safety:
  destructive_actions_allowed: false
  production_outage_injection_allowed: false
  customer_data_allowed: false
  stop_on_unexpected_impact: true
  manual_abort_owner: exercise-controller

acceptance:
  must_have:
    - authorized_identity_and_correct_scope
    - documented_independent_contact_path
    - fresh_user_impact_evidence
    - incident_record_or_controlled_fallback
    - verified_access_reversal
  outcome_values:
    - PASS
    - PASS_WITH_LIMITATIONS
    - FAIL
    - BLOCKED
    - NOT_TESTED

result:
  status: NOT_TESTED
  tested_at: null
  observed_limitations: []
  evidence_refs: []
  follow_up_owner: null
  follow_up_due: null
~~~

Các trường như **independent contact path** và **fresh user impact evidence** chỉ được đánh dấu đạt khi **thử thực tế theo điều kiện đã mô tả**, không chỉ vì có liên kết trong tài liệu.

### 14.2. Ví dụ bảng kết quả

| ID | Kết quả giả định | Bằng chứng | Giới hạn / hành động |
| --- | --- | --- | --- |
| T01 — SSO lỗi | **FAIL** | Người trực mới không mở được runbook vì snapshot dự phòng nằm sau SSO | Tạo đường đọc dự phòng có kiểm soát và chạy lại |
| T02 — Chat lỗi | **PASS** | IC và hai đội tham gia bridge thay thế, timeline được ghi | Kiểm tra lại quyền host định kỳ |
| T03 — Metrics lỗi | **PASS WITH LIMITATIONS** | Synthetic login hoạt động nhưng không có dữ liệu về một nhóm tenant | Bổ sung nguồn đo cho phân đoạn bị thiếu |
| T05 — PAM lỗi | **BLOCKED** | Chưa có tài khoản thử được IAM duyệt | IAM owner chuẩn bị bài thử có giới hạn và chốt lịch |
| T08 — Tracker lỗi | **PASS** | Nhật ký tạm được nhập bù, mốc sự kiện còn nguyên | Kiểm tra audit của bản nhập bù |

Đây là **kết quả ví dụ**, không chứng nhận một hệ thống thật. Cần giữ dữ liệu FAIL/BLOCKED/NOT TESTED và quản lý action item, không ẩn chúng khỏi báo cáo readiness.

## 15. Diễn tập tích hợp: một sự cố làm sản phẩm và công cụ cùng suy giảm

### 15.1. Bối cảnh

Nền tảng đặt lịch khám gồm Appointment API, Identity, Slot Database, Payment Adapter, Notification Worker và một dashboard tập trung. **Identity production** dùng chung với SSO nội bộ. Lúc 09:05 tại region A, người dùng đăng nhập thất bại tăng. Người trực nhận được page trên điện thoại nhưng:

- Dashboard và incident tracker yêu cầu đăng nhập lại qua SSO.
- Trang runbook nằm trên wiki cùng IdP.
- Cloud console yêu cầu SSO và JIT từ PAM nội bộ.
- Công cụ synthetic ở một region khác vẫn phát được tín hiệu, nhưng chưa đo toàn bộ tenant.
- Một kênh họp dự phòng tồn tại, song người trực mới chưa từng thử đăng nhập/được mời.

### 15.2. Vai trò và kịch bản inject

| Inject | Thời điểm bài tập | Câu hỏi buộc phải trả lời |
| --- | --- | --- |
| **A — Báo động** | 09:05 | Alert còn đến đúng primary/backup không; ai nhận điều phối ban đầu? |
| **B — Mất phiên mới** | 09:07 | Người trực mới không có session cũ sẽ lấy runbook ở đâu? |
| **C — Kênh chat không mở** | 09:09 | Ai kích hoạt bridge thay thế, ai là host/host dự phòng và Scribe? |
| **D — Số liệu chưa đầy đủ** | 09:12 | SLI nào vẫn đáng tin; tenant/region nào là vùng mù? |
| **E — PAM không cấp JIT** | 09:15 | Đường quyền khẩn có thỏa điều kiện và độc lập với SSO không? |
| **F — Đề xuất failover** | 09:18 | Dữ liệu vùng dự phòng có sẵn sàng? Ai phê duyệt, điều kiện dừng? |
| **G — Tracker khôi phục** | 09:25 | Ai nhập bù nhật ký, giữ thời điểm gốc, xử lý những dòng trùng? |
| **H — SLI phục hồi** | 09:33 | Người dùng đã đăng nhập lại được chưa; còn session/token lỗi hay backlog? |
| **I — Đóng phiên khẩn** | 09:40 | Quyền đặc biệt đã revoke/rotate theo policy và audit đầy đủ chưa? |

Các mốc và tỷ lệ trong bài tập là giả định. Không cần tạo lỗi thực trên hệ thống y tế/production để hoàn thành bài; có thể dùng tabletop kết hợp tài khoản thử, công cụ dự phòng và truy vấn an toàn.

### 15.3. Kết quả mong đợi

Một nhóm hoàn thành tốt sẽ:

1. Tuyên bố hoặc đánh giá incident theo **tác động người dùng**, không vì không mở được một dashboard mà tự suy severity.
2. Giữ **một IC, một kênh chính, một nơi ghi timeline**, kể cả khi chuyển công cụ.
3. Dùng nguồn telemetry độc lập nhưng **ghi vùng mù** và yêu cầu kiểm chứng bổ sung.
4. Không tự coi CLI hay break-glass là phương án an toàn khi chưa kiểm thử quyền, backend và audit.
5. Chọn phương án giảm thiểu phù hợp runbook, ràng buộc dữ liệu và thẩm quyền.
6. Xác nhận đăng nhập người dùng đầu-cuối, không chỉ endpoint healthcheck.
7. Thu hồi quyền đặc biệt, nhập bù nhật ký, báo cáo hạn chế và giao owner cải tiến.

### 15.4. Ví dụ kết luận diễn tập

> **Phạm vi đã thử:** Lỗi tạo phiên SSO mới trong môi trường kiểm soát. Pager và bridge dự phòng hoạt động; người trực mới truy cập runbook dự phòng thành công. Dữ liệu synthetic đủ kiểm chứng luồng đăng nhập mẫu nhưng chưa bao phủ tenant doanh nghiệp. Đường JIT chưa được thử khi PAM thật gián đoạn; do đó năng lực control path được xếp **NOT TESTED** cho kịch bản này. IAM chịu trách nhiệm thiết kế bài thử tiếp theo; nhóm observability bổ sung phép đo tenant. Không có thay đổi production được thực hiện.

Một kết luận **có giới hạn minh bạch** hữu ích hơn một chứng nhận “hệ thống dự phòng hoạt động 100%” thiếu bằng chứng.

## 16. Chỉ số sẵn sàng và báo cáo cho Incident Command

### 16.1. Chỉ số định lượng

| Chỉ số | Định nghĩa tham khảo | Điều cần tránh |
| --- | --- | --- |
| **Critical-task coverage** | Số tác vụ ứng phó tối thiểu có đường kiểm thử đạt / tổng tác vụ quan trọng | Đếm số công cụ thay vì tác vụ |
| **Independent-path coverage** | Tác vụ có đường thay thế đã xác nhận không cùng điểm lỗi theo kịch bản / tổng tác vụ cần backup | Tin rằng khác vendor tức là độc lập |
| **Time to first usable signal** | Từ khi phát hiện/tuyên bố tới lúc có nguồn đo impact đủ mới | Chỉ đo thời gian mở dashboard |
| **Time to coordination** | Từ tuyên bố đến khi IC/owner có một trạng thái chung và kênh hoạt động | Tính lúc tạo phòng nhưng không ai vào được |
| **Time to authorized action** | Từ lúc xác định nhu cầu thao tác tới khi người có quyền và dữ kiện đủ an toàn để hành động | Đề cao tốc độ bằng mọi giá, bỏ audit |
| **Fallback test pass rate** | Bài test đạt theo mục tiêu / bài test đã thực hiện, tách rõ NOT TESTED | Loại FAIL khỏi mẫu số hoặc gộp PASS có giới hạn |
| **Stale-data detection** | Lần mất ingest được người trực nhận biết đúng / tổng tình huống thử | Mặc định dashboard có trang tải là khỏe |
| **Audit and revoke completion** | Phiên khẩn có audit/thu hồi được xác minh / tổng phiên được mở | Coi đóng incident là đã đóng session |
| **Handoff fidelity** | Các mốc/việc quan trọng được giữ đúng khi chuyển kênh/ca | Chỉ kiểm tra danh sách người tham dự |
| **Time to restore tools** | Thời gian phục hồi chức năng công cụ vận hành đã suy giảm | Nhầm phục hồi công cụ với phục hồi người dùng |

**Time to authorized action** phải báo cùng với **độ đúng quyền, kết quả kiểm chứng và giới hạn an toàn**, tránh tạo động lực mở sẵn quyền cao nhất để đạt KPI nhanh.

### 16.2. Cách báo cáo readiness

Một báo cáo ngắn cho owner và IC nên có:

- **Nhóm dịch vụ/hành trình và môi trường** được thử.
- **Kịch bản mất phụ thuộc** và giả định điều kiện.
- **Các tác vụ PASS, PASS WITH LIMITATIONS, FAIL, BLOCKED, NOT TESTED**.
- **Thời điểm kiểm thử và bằng chứng** (không công bố bí mật).
- **Khoảng trống lớn nhất ảnh hưởng khả năng khôi phục**, mức tác động và các biện pháp tạm thời.
- **Action item có owner, hạn, điều kiện nghiệm thu lại**.

Không nên báo “đã kiểm thử DR” nếu thực tế chỉ thử link runbook. Khả năng truy cập công cụ là **một lớp của readiness**, không thay thế thử nghiệm failover, khôi phục dữ liệu, bảo đảm tính đúng đắn hoặc quyền truyền thông.

## 17. Duy trì kết quả sau mỗi thay đổi

Khả năng truy cập dự phòng có thể hỏng sau một thay đổi tưởng như nhỏ: bật SSO mới cho một wiki, chuyển tài khoản owner, đổi nhà cung cấp paging, thay cấu hình VPN hoặc đổi region lưu log. Vì vậy cần quy tắc **kiểm thử lại theo sự kiện**.

| Thay đổi | Nguy cơ mới | Bài kiểm tra cần thực hiện |
| --- | --- | --- |
| Đổi IdP/MFA/PAM | Đường khẩn phụ thuộc xác thực mới | Không dùng session cũ, thử tài khoản/đường dự phòng |
| Chuyển wiki/runbook | Offline snapshot lỗi thời, link không mở | Tìm tài liệu theo service ID và kiểm tra phiên bản |
| Thay alert route/on-call | Page đến nhầm người hoặc không ACK | Page test, backup, route khi công cụ chính lỗi |
| Chuyển cloud region | Công cụ/telemetry cùng nằm trong vùng lỗi | Kiểm tra failure domain và quyền tại vùng dự phòng |
| Đổi log collector/metrics | Mất hoặc trễ dữ liệu mà không rõ | Freshness, independent signal, synthetic journey |
| Thêm phương thức thanh toán | Kịch bản recovery cần dữ liệu/đội mới | Kiểm thử đối soát, quyền và phụ thuộc vendor |
| Đổi CI/CD hoặc GitOps | Khôi phục rollback phụ thuộc runner mới | Thử đường thao tác, quyền, audit và phiên bản |
| Thay đổi quyền/nhân sự | Không ai được phê duyệt hoặc giữ tài khoản khẩn | Kiểm tra role, approver dự phòng, custody và revoke |

Ngoài kiểm thử theo thay đổi, đội có thể thực hiện **tabletop định kỳ và diễn tập kỹ thuật theo mức rủi ro**. Lịch 30/90/180 ngày nếu được dùng chỉ là ví dụ; chu kỳ thật dựa trên tốc độ thay đổi, hậu quả gián đoạn và yêu cầu quản trị.

Sau incident hoặc game day:

1. So sánh **đường dự kiến trên sơ đồ** với **đường thực sự dùng được**.
2. Xác định điểm chậm do tìm công cụ, AuthN, AuthZ, dữ liệu trễ, thiếu phê duyệt hay thiếu người.
3. Tách **lỗi quan sát** khỏi **thiếu khả năng thao tác** và **quy trình chuyển cấp**.
4. Viết postmortem không đổ lỗi; không quy kết cá nhân vì một bước chỉ có trên giấy.
5. Giao hành động cải tiến, cập nhật runbook/ma trận test, rồi **kiểm tra lại đúng kịch bản đã FAIL**.

## 18. Sai lầm phổ biến

1. **Chỉ thử mở URL:** Không kiểm tra xác thực, quyền, dữ liệu mới và khả năng hành động. Cần thử theo tác vụ đầu-cuối.
2. **Dùng phiên đăng nhập cũ để chứng minh SSO dự phòng:** Khi session hết hạn, người trực mới có thể vẫn bị khóa. Phải thử đúng điều kiện mất phiên mới.
3. **Gọi CLI là phương án thay thế cho cloud console:** Nếu cùng API/control plane, lỗi vẫn xảy ra. Phân tích backend và failure domain.
4. **Cho rằng hai sản phẩm khác hãng luôn độc lập:** Có thể dùng chung DNS, cloud region hoặc IdP. Kiểm tra chuỗi phụ thuộc thực.
5. **Tài liệu dự phòng không có người cập nhật:** Link vẫn tồn tại nhưng lệnh và điều kiện an toàn đã cũ. Ghi phiên bản, owner và chu kỳ review.
6. **Dùng tài khoản admin thường trực để tránh chậm phê duyệt:** Tăng rủi ro bị chiếm quyền và thao tác nhầm. Dùng quyền tối thiểu, JIT hoặc break-glass được kiểm soát.
7. **Nhầm giao diện có số liệu với số liệu đủ mới:** Kết luận khôi phục từ metric đứng yên. Đo freshness, coverage và independent signal.
8. **Chỉ diễn tập failover ứng dụng mà không thử đường phê duyệt:** Trong incident, không ai có quyền thực thi. Thử cả identity, quyền và audit.
9. **Cố thử outage production không kiểm soát:** Tạo tác động khách hàng và làm mất khả năng khôi phục. Chọn mức test phù hợp, có stop condition.
10. **Dùng bridge dự phòng nhưng không có nhật ký:** Quyết định bị mất khi công cụ chính phục hồi. Có Scribe, timestamp và nhập bù.
11. **Không thu hồi quyền sau bài test:** Phiên khẩn vẫn mở, tạo bề mặt tấn công. Cần kiểm tra revoke và rotation theo policy.
12. **Đánh dấu PASS cho các bước chưa thử:** Tạo cảm giác an toàn giả. Dùng BLOCKED/NOT TESTED và owner kế hoạch thử tiếp.
13. **Chỉ kiểm tra tài khoản của kiến trúc sư hệ thống:** Người trực mới hoặc ca cuối tuần có quyền khác. Dùng persona/ca đại diện.
14. **Chỉ đo khả dụng của công cụ, không đo outcome người dùng:** Có thể làm việc được trên console nhưng không khôi phục dịch vụ. Phải xác nhận SLI, dữ liệu và backlog.
15. **Quy lỗi cá nhân vì quy trình khẩn không dùng được:** Làm người trực ngại báo khoảng trống. Cải thiện kiến trúc, tài liệu, đào tạo và quyền dự phòng.

## 19. Bài tập thực hành

**Bối cảnh:** Một nền tảng bán vé có dịch vụ Login, Booking, Payment Adapter, Ticket Issuer và Notification Worker. Đội DevOps có pager, chat, incident tracker, dashboard, wiki runbook, hệ thống CI/CD, cloud console, PAM và vault. Các công cụ đều đăng nhập qua SSO; dashboard còn phụ thuộc collector ở region A; CI runner nằm ở cluster ứng dụng; Ticket Issuer dùng KMS để ký vé.

Trong một chiến dịch bán vé, giả sử xảy ra các sự kiện:

- **A:** Login và SSO nội bộ cùng lỗi; ca trực mới chưa có session cũ.
- **B:** Collector metric region A dừng, dashboard vẫn hiển thị dữ liệu trước đó.
- **C:** CI runner không chạy được vì cluster cần khôi phục cũng đang lỗi.
- **D:** Pager vendor hoạt động chập chờn; một người trực đã ACK nhưng không vào được PAM.
- **E:** KMS không phục vụ yêu cầu ký vé; backend Booking vẫn trả HTTP 202 Accepted.
- **F:** Chat và tracker khôi phục sau 20 phút dùng cầu họp/nhật ký tạm.

**Yêu cầu:**

1. Vẽ **đồ thị phụ thuộc** của ít nhất tám công cụ/nguồn vận hành. Đánh dấu điểm lỗi chung và quan hệ vòng.
2. Lập bảng **tác vụ tối thiểu → đường chính → đường dự phòng → owner → bằng chứng kiểm tra** cho paging, runbook, telemetry, thao tác khôi phục và nhật ký.
3. Viết ba test case có **failure condition, persona, steps, acceptance criteria, stop condition và evidence** cho A, B và C.
4. Giải thích tại sao một phiên SSO đã đăng nhập từ hôm trước **không chứng minh** đường truy cập khẩn ở A đạt yêu cầu.
5. Với B, đề xuất hai nguồn tín hiệu khác có thể kiểm tra sức khỏe thật và cách nhận biết giới hạn dữ liệu.
6. Với C, cho biết vì sao thử “rollback bằng CLI” có thể vẫn thất bại; nêu điều kiện để ghi **FAIL hoặc NOT TESTED** thay vì hứa có phương án khôi phục.
7. Với D, phân biệt **đã ACK**, **đã tiếp nhận điều tra**, **đã có quyền** và **đã thực hiện biện pháp**; thiết kế tuyến chuyển cấp hợp lệ.
8. Với E, xác định tiêu chí kết quả người dùng cuối cùng: vé có được phát hành/ký hợp lệ trong thời hạn hay không, không chỉ có HTTP 202.
9. Với F, trình bày cách **nhập bù timeline, giữ mốc thời gian gốc và kiểm tra bản ghi trùng**.
10. Xây dựng tabletop 30 phút có inject, người chủ trì, người ghi, phạm vi an toàn và ba hành động cải tiến có owner/hạn/nghiệm thu lại.

**Gợi ý đối chiếu:**

- Bằng chứng truy cập công cụ phải đi tới mức **dữ liệu đúng và thao tác có thể kiểm chứng**, không dừng ở đăng nhập.
- SSO và CI runner đặt trong cùng miền lỗi với sản phẩm là **common-mode dependency** cần xử lý ngay từ thiết kế.
- Khi chưa kiểm chứng CLI/runner/permission trong bối cảnh control plane hỏng, không được đánh dấu PASS.
- Nếu hệ thống ký vé không hoạt động thì luồng “vé hợp lệ được phát hành” chưa thành công dù API đã chấp nhận yêu cầu.
- Khi phải dùng quyền khẩn, cơ chế AuthN/AuthZ, phê duyệt, audit, revoke và quyền dữ liệu vẫn có hiệu lực.
- Nếu mất một nguồn metric, phải ghi vùng mù và **không tuyên bố đã khôi phục hoàn toàn** chỉ vì dashboard còn xanh.

## 20. Checklist nghiệm thu khả năng truy cập công cụ khi gián đoạn

- [ ] Xác định được **tác vụ ứng phó tối thiểu** theo hành trình người dùng và rủi ro dịch vụ.
- [ ] Mỗi tác vụ có **đường chính, đường dự phòng, owner và điều kiện kích hoạt**.
- [ ] Đã vẽ **phụ thuộc giữa SSO, DNS, VPN, PAM, vault, cloud control plane, observability, pager, chat, tracker và runbook**.
- [ ] Đã nhận diện **common-mode failure** và xác minh mức độc lập thật của đường dự phòng.
- [ ] Người trực mới có thể **tìm đúng tài liệu và danh bạ** khi không có phiên đăng nhập cũ.
- [ ] Có phép kiểm tra **kết nối, xác thực, đủ quyền, dữ liệu còn mới, tác vụ hữu dụng và audit**.
- [ ] Đường truy cập khẩn tuân theo **phê duyệt, xác thực mạnh, scope, thời hạn, giám sát và thu hồi**; không chia sẻ secrets.
- [ ] Có khả năng **gọi primary/backup và IC**, mở kênh/bridge dự phòng nếu hệ thống phối hợp chính lỗi.
- [ ] Có nguồn quan sát thay thế để đánh giá **ảnh hưởng người dùng và tính đúng đắn kết quả**, nêu rõ các vùng mù.
- [ ] Không coi **CLI, công cụ thứ hai hoặc snapshot runbook** là độc lập nếu vẫn dùng chung hạ tầng lỗi.
- [ ] Bài test có **mục tiêu, giả định, phạm vi, role, acceptance criteria, stop condition và bằng chứng**.
- [ ] Diễn tập không gây gián đoạn ngoài phạm vi phê duyệt; có **người ra lệnh dừng và phương án hoàn tác**.
- [ ] Kết quả được ghi trung thực thành **PASS, PASS WITH LIMITATIONS, FAIL, BLOCKED hoặc NOT TESTED**.
- [ ] Có mẫu **nhật ký dự phòng**, người ghi, timestamp có timezone và quy trình nhập bù khi công cụ chính trở lại.
- [ ] Sau kiểm thử, các **quyền/tài khoản/phiên đặc biệt** được thu hồi và hậu kiểm đúng chính sách.
- [ ] Tiêu chí khôi phục không chỉ là công cụ hoạt động lại mà còn là **hành trình người dùng, dữ liệu, queue/backlog và phân đoạn ảnh hưởng**.
- [ ] Có lịch kiểm thử theo thay đổi và theo rủi ro; action item có **owner, hạn và bước nghiệm thu lại**.
- [ ] Các phát hiện được đưa vào **runbook, bản đồ phụ thuộc, chính sách ứng phó và postmortem không đổ lỗi**.

**Ghi nhớ:** Sự sẵn sàng không được chứng minh bằng số công cụ dự phòng hay số tài khoản quản trị đã tạo. Nó được chứng minh khi, **trong một tình huống gián đoạn đã mô tả rõ**, đội vẫn có thể **phát hiện → gọi người → phối hợp → đọc dữ kiện đáng tin → có quyền hợp lệ → giảm thiểu an toàn → xác minh khôi phục → lưu chứng cứ và thu hồi quyền**. Những giới hạn chưa kiểm thử phải được công khai để Incident Command ra quyết định dựa trên thực tế thay vì một cảm giác an toàn giả.
