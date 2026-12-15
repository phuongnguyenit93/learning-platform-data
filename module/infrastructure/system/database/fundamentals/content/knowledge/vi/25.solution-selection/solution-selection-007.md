# Dịch vụ được quản lý và tự vận hành: phân chia trách nhiệm

Một nhóm phát triển cần triển khai PostgreSQL cho hệ thống bán hàng. Nhóm có thể chọn dịch vụ cơ sở dữ liệu được quản lý (managed database/DBaaS), nơi nhà cung cấp vận hành phần lớn hạ tầng và một phần hoạt động DBMS; hoặc tự cài đặt PostgreSQL trên máy ảo, máy chủ vật lý hay Kubernetes và chịu trách nhiệm vận hành. Cả hai cách đều có thể đáp ứng nghiệp vụ, nhưng phân chia trách nhiệm, quyền kiểm soát, chi phí và rủi ro rất khác nhau.

Điểm quan trọng khi lựa chọn là xác định **ai chịu trách nhiệm cho từng lớp công việc**: phần cứng, hệ điều hành, DBMS, backup, khôi phục, bảo mật, dữ liệu, truy vấn, giám sát và ứng phó sự cố. Một dịch vụ được gọi là “managed” không có nghĩa nhà cung cấp chịu trách nhiệm cho mọi thứ. Khách hàng vẫn phải cấu hình dịch vụ đúng, bảo vệ danh tính và dữ liệu, kiểm tra khả năng khôi phục, tối ưu ứng dụng và đáp ứng yêu cầu nghiệp vụ.

Bài học này thuộc chương **Lựa chọn giải pháp** của học phần **DATABASE_FUNDAMENTALS**. Trong phạm vi học phần xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa, ràng buộc, chuẩn hóa, SQL, giao dịch, truy cập đồng thời, chỉ mục và kho dữ liệu, bài học giúp người học đánh giá cách triển khai và vận hành DBMS theo năng lực, yêu cầu kỹ thuật và trách nhiệm của tổ chức.

Ví dụ tập trung vào cơ sở dữ liệu quan hệ như PostgreSQL và dịch vụ DBaaS nói chung. Tính năng cụ thể thay đổi theo nhà cung cấp, engine, phiên bản, khu vực, gói dịch vụ và hợp đồng. Luôn kiểm tra tài liệu và điều khoản của dịch vụ đang cân nhắc trước khi đưa ra cam kết.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt managed database, DBaaS, self-managed trên IaaS, tự vận hành on-premises và database trên Kubernetes.
2. Giải thích mô hình shared responsibility và xác định ranh giới trách nhiệm của nhà cung cấp, khách hàng và nhóm ứng dụng.
3. Lập ma trận trách nhiệm cho hạ tầng, DBMS, dữ liệu, backup, bảo mật, giám sát và khôi phục.
4. Phân biệt SLA, SLO, RTO và RPO khi đánh giá tính sẵn sàng và khả năng phục hồi.
5. Đánh giá HA, replication, backup, point-in-time recovery và kiểm thử restore.
6. So sánh quyền kiểm soát, khả năng tùy biến, tương thích, hiệu năng và giới hạn dịch vụ.
7. Ước tính tổng chi phí sở hữu (TCO), bao gồm hạ tầng, license, nhân lực, vận hành, hỗ trợ và chi phí sự cố.
8. Xác định các yêu cầu về bảo mật, tuân thủ, residency, encryption, identity và audit.
9. Đánh giá rủi ro lock-in, khả năng di chuyển dữ liệu và kế hoạch thoát nhà cung cấp.
10. Đưa ra lựa chọn dựa trên yêu cầu nghiệp vụ, năng lực đội ngũ và mức rủi ro chấp nhận được.

## 2. Các mô hình triển khai cơ sở dữ liệu

### 2.1. Managed database / DBaaS

Managed database là dịch vụ trong đó nhà cung cấp chịu trách nhiệm vận hành một phần hoặc phần lớn nền tảng cơ sở dữ liệu. Khách hàng tạo instance/cluster, chọn cấu hình, thiết lập mạng và danh tính, tạo schema, cấp quyền, nạp dữ liệu và sử dụng endpoint do dịch vụ cung cấp.

Tùy dịch vụ, nhà cung cấp có thể đảm nhiệm:

- Cấp phát máy chủ, storage và networking nền.
- Cài đặt DBMS và quản lý một số bản vá.
- Theo dõi sức khỏe hạ tầng và thay thế phần cứng lỗi.
- Cung cấp backup tự động và khả năng khôi phục theo cấu hình.
- Cung cấp HA/failover, replica và monitoring tích hợp.
- Cung cấp encryption, key integration và audit ở lớp nền tảng.

Khách hàng thường vẫn phải:

- Chọn đúng engine, phiên bản, cấu hình và khu vực.
- Thiết lập mạng, private access, firewall/security group và identity.
- Quản lý database, schema, role, privilege và dữ liệu.
- Bảo vệ credential, cấu hình ứng dụng và truy vấn.
- Chọn backup retention, kiểm tra restore và xác định RPO/RTO.
- Giám sát workload, tối ưu index/query và xử lý lỗi ứng dụng.
- Kiểm tra chi phí, giới hạn dịch vụ và điều kiện hợp đồng.

Mức độ quản lý không giống nhau giữa các dịch vụ. Có dịch vụ cho phép truy cập một phần cấu hình DBMS; có dịch vụ giới hạn extension, quyền superuser, file system, tham số hoặc thao tác quản trị.

### 2.2. Self-managed trên IaaS

IaaS cung cấp máy ảo, storage, network và các tài nguyên hạ tầng. Tổ chức tự cài đặt và vận hành DBMS trên các tài nguyên đó.

Nhà cung cấp IaaS thường chịu trách nhiệm cho trung tâm dữ liệu, máy chủ vật lý, hypervisor và một phần mạng/storage nền. Khách hàng chịu trách nhiệm cho:

- Hệ điều hành guest và hardening.
- Cài đặt, cấu hình, vá lỗi DBMS.
- Tài khoản hệ điều hành, database roles và secrets.
- Backup, restore, replication và failover.
- Monitoring, capacity planning và incident response.
- Thiết kế HA/DR và diễn tập khôi phục.

Self-managed trên cloud vẫn sử dụng hạ tầng của nhà cung cấp cloud; nó không đồng nghĩa tổ chức sở hữu trung tâm dữ liệu. Ranh giới trách nhiệm nằm ở lớp dịch vụ IaaS và những gì tổ chức tự cài đặt phía trên.

### 2.3. Tự vận hành on-premises

Với on-premises, tổ chức vận hành database trong trung tâm dữ liệu hoặc máy chủ thuộc quyền kiểm soát của mình. Tùy mô hình, tổ chức có thể chịu trách nhiệm cả:

- Phòng máy, điện, làm mát và kiểm soát vật lý.
- Máy chủ, firmware, storage, network và hệ điều hành.
- DBMS, backup media, replication và DR site.
- Nhân sự trực vận hành, bảo mật vật lý và quy trình thay thế thiết bị.

Một số tổ chức thuê colocation hoặc dịch vụ quản trị một phần. Vì vậy cần mô tả đúng hợp đồng thực tế thay vì mặc định mọi lớp đều do nội bộ đảm nhiệm.

### 2.4. Database trên Kubernetes

Database có thể chạy trong container và được quản lý bằng operator hoặc hệ thống orchestration. Kubernetes giúp tự động hóa triển khai, scheduling, health check và quản lý tài nguyên; nhưng **không tự biến database thành dịch vụ managed hoàn chỉnh**.

Nhóm vận hành vẫn phải hiểu:

- Persistent volume, storage class, latency và durability.
- StatefulSet/operator và cơ chế failover của DBMS.
- Replication, quorum, fencing và split-brain.
- Backup nhất quán và restore độc lập với cluster.
- Upgrade DBMS, operator và Kubernetes.
- Network policy, secrets, RBAC và node failure.

Một operator có thể tự động hóa nhiều tác vụ nhưng không thay thế trách nhiệm thiết kế, kiểm thử và trực vận hành. Cần phân biệt “được tự động hóa” với “có bên khác chịu trách nhiệm”.

### 2.5. So sánh khái quát

| Mô hình | Ai quản lý DBMS? | Quyền kiểm soát | Gánh nặng vận hành nội bộ |
|---|---|---|---|
| Managed DBaaS | Nhà cung cấp quản lý nhiều hoạt động DBMS theo dịch vụ | Theo API, engine và giới hạn dịch vụ | Thường thấp hơn ở hạ tầng/DBMS, vẫn cao ở dữ liệu và ứng dụng |
| Self-managed trên IaaS | Khách hàng | Cao ở OS và DBMS trong phạm vi IaaS | Cao |
| On-premises | Khách hàng hoặc nhà thầu được thuê | Có thể rất cao, kể cả phần cứng/vật lý | Cao, gồm cả trung tâm dữ liệu nếu tự vận hành |
| Kubernetes tự quản lý | Khách hàng và operator | Cao nhưng chịu giới hạn của platform | Cao, cần kỹ năng DBMS và platform |

Không có mô hình nào luôn tốt nhất. Quyết định phụ thuộc mức kiểm soát cần thiết, năng lực đội ngũ, rủi ro, ngân sách và khả năng đáp ứng yêu cầu dịch vụ.

## 3. Mô hình shared responsibility

### 3.1. Nguyên tắc

**Shared responsibility** là cách phân chia công việc và trách nhiệm giữa nhà cung cấp dịch vụ với khách hàng. Nhà cung cấp có thể bảo vệ và vận hành nền tảng; khách hàng vẫn chịu trách nhiệm về cách sử dụng nền tảng, cấu hình, danh tính, dữ liệu và ứng dụng.

Phạm vi nhà cung cấp quản lý càng cao thì khách hàng thường càng ít phải quản trị hạ tầng bên dưới. Tuy nhiên, trách nhiệm không biến mất; nó chuyển sang các lớp cấu hình và sử dụng dịch vụ.

Ví dụ:

- Nhà cung cấp có thể vận hành backup engine, nhưng khách hàng phải chọn retention phù hợp, hiểu giới hạn PITR và thử khôi phục.
- Nhà cung cấp có thể mã hóa storage mặc định, nhưng khách hàng phải quản lý quyền truy cập, key policy và dữ liệu được phép lưu.
- Nhà cung cấp có thể tự failover sang node dự phòng, nhưng khách hàng phải bảo đảm ứng dụng reconnect, retry an toàn và chấp nhận thời gian gián đoạn theo thiết kế.
- Nhà cung cấp có thể vá DBMS, nhưng khách hàng phải kiểm thử tương thích ứng dụng và lập kế hoạch cho thay đổi version.

### 3.2. Trách nhiệm không chỉ có hai bên

Trong tổ chức thực tế thường có nhiều nhóm:

- **Cloud/provider team:** hạ tầng, dịch vụ DBaaS, hỗ trợ và SLA của nền tảng.
- **Database/platform team:** cấu hình DBMS, schema, capacity, backup, monitoring và vận hành.
- **Application team:** truy vấn, transaction, connection pool, retry và xử lý lỗi nghiệp vụ.
- **Security team:** chính sách identity, key, network, audit và tuân thủ.
- **Data owner:** mục đích sử dụng, phân loại, retention, quyền truy cập và chất lượng dữ liệu.

Một công việc có thể cần nhiều nhóm phối hợp, nhưng cần chỉ rõ một bên chịu trách nhiệm cuối cùng và bên thực hiện.

### 3.3. Ma trận trách nhiệm tham khảo

| Công việc | Managed DBaaS | Self-managed trên IaaS/on-prem |
|---|---|---|
| Trung tâm dữ liệu, phần cứng vật lý | Nhà cung cấp cloud/DC | Cloud/DC hoặc tổ chức, theo hợp đồng |
| Hypervisor/hạ tầng IaaS | Nhà cung cấp IaaS | Nhà cung cấp IaaS; tổ chức trên on-prem |
| Guest OS | Tùy dịch vụ; thường provider quản lý ở DBaaS | Khách hàng |
| Cài đặt DBMS | Nhà cung cấp | Khách hàng |
| Vá DBMS | Theo lịch/chính sách dịch vụ; khách hàng kiểm thử ứng dụng | Khách hàng |
| Cấu hình instance/parameter | Chia sẻ; provider giới hạn API, khách hàng chọn giá trị | Khách hàng |
| Schema, bảng, index, SQL | Khách hàng | Khách hàng |
| Database roles và privilege | Khách hàng; provider quản lý control plane/service identity | Khách hàng |
| Mạng và private access | Chia sẻ theo dịch vụ | Khách hàng cấu hình trên hạ tầng được cấp |
| Backup engine/storage | Có thể do provider thực hiện | Khách hàng |
| Retention và yêu cầu restore | Khách hàng cấu hình/kiểm tra; provider cung cấp capability | Khách hàng |
| Kiểm thử restore/DR | Khách hàng phải xác minh mục tiêu nghiệp vụ | Khách hàng |
| HA/failover nền tảng | Provider cung cấp nếu được cấu hình/gói hỗ trợ | Khách hàng thiết kế và vận hành |
| Query/index tuning | Khách hàng | Khách hàng |
| Mã ứng dụng và connection pool | Khách hàng | Khách hàng |
| Phân loại dữ liệu và quyền nghiệp vụ | Khách hàng | Khách hàng |
| Incident response | Phối hợp theo phạm vi sự cố | Khách hàng và nhà cung cấp hạ tầng nếu có |

Đây là ma trận định hướng, không phải cam kết hợp đồng. Một dịch vụ DBaaS có thể không tự động backup, không bật HA mặc định hoặc không vá theo lịch khách hàng mong muốn. Phải xác nhận từng mục bằng tài liệu dịch vụ và hợp đồng.

### 3.4. Câu hỏi để tránh khoảng trống trách nhiệm

Với mỗi công việc, hãy hỏi:

1. Ai thực hiện?
2. Ai phê duyệt hoặc chịu trách nhiệm cuối cùng?
3. Ai theo dõi và phát hiện khi công việc không hoàn thành?
4. Ai có quyền thay đổi cấu hình?
5. Ai được thông báo khi có sự cố?
6. Bằng chứng nào chứng minh công việc đã hoàn thành?

Nếu cả provider lẫn khách hàng đều cho rằng bên kia đang chịu trách nhiệm, đó là một khoảng trống cần giải quyết trước production.

### 3.5. RACI cho nhóm vận hành

RACI giúp chuyển ma trận trách nhiệm thành phân công trong tổ chức:

- **R (Responsible):** người/nhóm trực tiếp thực hiện.
- **A (Accountable):** người/nhóm chịu trách nhiệm cuối cùng và phê duyệt kết quả; mỗi hoạt động nên có một A rõ ràng.
- **C (Consulted):** bên cần được tham vấn trước khi quyết định.
- **I (Informed):** bên cần được thông báo.

Ví dụ với một dịch vụ DBaaS:

| Hoạt động | Provider | DB/platform team | App team | Security/data owner |
|---|---|---|---|---|
| Vận hành host và phần cứng | A/R | I | I | I |
| Vá DBMS theo dịch vụ | R | A | C | I |
| Cấu hình network access | C | R | C | A |
| Thiết kế schema và migration | I | C | R | A |
| Cấp quyền dữ liệu | I | R | C | A |
| Đặt retention và RPO/RTO | C | R | C | A |
| Kiểm thử restore | C | R | C | A |
| Query/connection pool tuning | I | C | A/R | I |
| Điều tra lỗi hạ tầng provider | R | A | C | I |
| Điều tra lỗi nghiệp vụ ứng dụng | I | C | R | A |

Ma trận này chỉ là ví dụ. Trong tổ chức nhỏ, một người có thể giữ nhiều vai trò; với self-managed, provider không còn R/A cho các hoạt động DBMS/OS mà khách hàng tự vận hành. Hãy lập RACI thực tế và gắn với hợp đồng, runbook, quyền phê duyệt và lịch trực.

## 4. SLA, SLO, RTO và RPO

### 4.1. SLA – cam kết mức dịch vụ

**Service Level Agreement (SLA)** là cam kết dịch vụ trong hợp đồng hoặc điều khoản nhà cung cấp. SLA có thể quy định tỷ lệ availability, cách đo, phạm vi loại trừ, thời gian thông báo và điều kiện nhận service credit.

Không nên chỉ đọc con số uptime. Cần kiểm tra:

- Availability được đo theo tháng, quý hay kỳ nào?
- Endpoint nào được tính là available?
- Sự cố bảo trì có được loại trừ không?
- Lỗi do cấu hình khách hàng hoặc ứng dụng có bị loại trừ không?
- Có yêu cầu triển khai HA ở nhiều zone hay cấu hình cụ thể không?
- Cách yêu cầu service credit và giới hạn bồi hoàn là gì?

Service credit thường không bù được toàn bộ tổn thất kinh doanh do ngừng dịch vụ.

### 4.2. SLO – mục tiêu nội bộ

**Service Level Objective (SLO)** là mục tiêu chất lượng mà tổ chức đặt ra cho dịch vụ, ví dụ tỷ lệ request đọc thành công, latency percentile hoặc thời gian phục hồi.

SLO của ứng dụng nên tính toàn bộ đường đi: DNS/network, pool acquisition, database endpoint, query, lock wait và xử lý ứng dụng. Một database có SLA cao không đảm bảo API đạt SLO nếu connection pool cạn hoặc query chậm.

### 4.3. RTO và RPO

- **Recovery Time Objective (RTO):** thời gian gián đoạn tối đa mà nghiệp vụ có thể chấp nhận trước khi dịch vụ phải được khôi phục.
- **Recovery Point Objective (RPO):** lượng dữ liệu tối đa có thể chấp nhận mất, thường diễn tả bằng khoảng thời gian dữ liệu.

Ví dụ: RTO 2 giờ và RPO 15 phút nghĩa là tổ chức đặt mục tiêu khôi phục dịch vụ trong tối đa 2 giờ và giới hạn điểm khôi phục không cũ hơn 15 phút so với sự cố, theo cách đo đã thống nhất.

RTO/RPO là mục tiêu nghiệp vụ và kiến trúc; không tự động được bảo đảm chỉ vì chọn managed DB hoặc bật replication.

### 4.4. Availability không đồng nghĩa durability

- **Availability:** dịch vụ có thể được truy cập và xử lý yêu cầu.
- **Durability:** dữ liệu đã commit được bảo vệ khỏi mất mát theo cam kết/thiết kế.
- **Recoverability:** khả năng khôi phục về trạng thái có thể sử dụng sau lỗi.

Một hệ thống có thể tạm unavailable nhưng dữ liệu vẫn an toàn. Một hệ thống có endpoint trả lời được nhưng dữ liệu bị xóa nhầm và không có backup phù hợp thì vẫn thất bại về recoverability.

### 4.5. Đối chiếu SLA với mục tiêu nghiệp vụ

Nếu SLA của provider thấp hơn SLO yêu cầu, cần thêm lớp kiến trúc, nhiều region/provider hoặc chấp nhận thay đổi yêu cầu. Nếu SLA cao hơn mục tiêu nghiệp vụ, dịch vụ có thể đang đắt hơn nhu cầu. Nhưng không so sánh trực tiếp hai con số khi định nghĩa đo availability khác nhau.

## 5. Backup, restore và disaster recovery

### 5.1. Backup tự động không có nghĩa đã sẵn sàng khôi phục

Managed DBaaS có thể cung cấp backup tự động, snapshot và point-in-time recovery (PITR). Tuy nhiên, khách hàng vẫn cần xác minh:

- Backup có được bật và retention có đáp ứng chính sách không?
- Backup bao gồm dữ liệu, cấu hình, encryption key và metadata nào?
- PITR khôi phục được tới độ chính xác nào và có giới hạn thời gian không?
- Có thể restore sang instance/region/account khác không?
- Thời gian restore thực tế với dung lượng dữ liệu hiện tại là bao lâu?
- Ai được phép khởi tạo restore và ai phê duyệt?
- Dữ liệu sau restore được xác minh bằng cách nào?

Backup thành công chỉ là một tín hiệu. Chỉ khi restore và kiểm tra dữ liệu thành công, tổ chức mới có bằng chứng khả năng phục hồi.

### 5.2. Phân biệt backup, snapshot và replication

| Cơ chế | Mục đích | Giới hạn |
|---|---|---|
| Backup | Khôi phục dữ liệu sau mất mát, lỗi logic hoặc sự cố | Cần kiểm tra tính nhất quán, retention và restore time |
| Snapshot | Ghi lại trạng thái storage/database tại một mốc | Có thể phụ thuộc nền tảng và không luôn thay thế backup độc lập |
| Replication | Duy trì bản sao để đọc hoặc chuyển đổi khi node lỗi | Có thể sao chép cả thao tác xóa nhầm hoặc dữ liệu hỏng logic |
| Archive/WAL log | Hỗ trợ PITR hoặc lưu lịch sử thay đổi | Cần base backup, log liên tục và quy trình restore phù hợp |

Replica không phải backup. Nếu một người dùng chạy DELETE nhầm và thao tác được replicate, replica có thể cũng mất dữ liệu. Cần backup có thời điểm trước lỗi và khả năng khôi phục độc lập.

### 5.3. Khách hàng phải xác định chính sách backup

Một chính sách cần nêu:

- Dataset/database nào phải backup.
- Tần suất và retention.
- RPO mục tiêu.
- Bản backup có cần sao chép sang account/region khác không.
- Ai được quyền xóa backup hoặc thay đổi retention.
- Encryption key và quyền truy cập backup.
- Thời gian khôi phục dự kiến.
- Lịch kiểm thử restore và người xác nhận kết quả.

Trong DBaaS, provider có thể thực hiện cơ chế backup nhưng khách hàng thường vẫn quyết định yêu cầu retention, phạm vi khôi phục và kiểm thử quy trình. Hợp đồng và tính năng thực tế mới là căn cứ cuối cùng.

### 5.4. Kiểm thử restore

Một bài kiểm thử restore nên:

1. Chọn backup/PITR point phù hợp.
2. Khôi phục sang môi trường cô lập.
3. Kiểm tra database có thể khởi động và kết nối.
4. Đối chiếu số lượng bản ghi, constraint và checksum nghiệp vụ.
5. Kiểm tra các giao dịch gần thời điểm mục tiêu.
6. Đo thời gian thực tế từ lúc bắt đầu đến khi ứng dụng dùng được.
7. Ghi nhận dữ liệu mất/khôi phục được so với RPO/RTO.
8. Xóa môi trường kiểm thử theo quy trình và lưu bằng chứng.

Không kiểm thử restore trực tiếp bằng cách ghi đè production. Cần bảo vệ môi trường khôi phục khỏi truy cập trái phép và tránh dữ liệu nhạy cảm bị sao chép không kiểm soát.

### 5.5. PITR và mốc khôi phục

PITR cho phép khôi phục database về một thời điểm trong quá khứ trong phạm vi backup và log còn sẵn. Nó hữu ích khi:

- Một migration làm hỏng dữ liệu.
- Một thao tác xóa nhầm đã commit.
- Ứng dụng ghi sai dữ liệu trong một khoảng thời gian.

Khôi phục PITR thường tạo một instance/database mới hoặc một trạng thái phục hồi riêng. Tổ chức cần xác định cách chuyển traffic, đối soát các giao dịch hợp lệ sau mốc khôi phục và tránh mất dữ liệu mới hơn mốc đó.

### 5.6. DR nhiều vùng hoặc nhiều site

Disaster recovery (DR) xử lý sự cố diện rộng như mất một availability zone, region, trung tâm dữ liệu hoặc control plane. Các câu hỏi:

- Bản sao DR ở đâu và độc lập tới mức nào?
- Replication đồng bộ hay bất đồng bộ?
- RPO thực tế khi mất region là bao nhiêu?
- Ai có quyền promote replica?
- DNS/endpoint/secret/route chuyển đổi như thế nào?
- Ứng dụng có thể reconnect và phục hồi pool không?
- Có runbook và người trực quyết định failover/failback không?

Triển khai multi-region làm tăng chi phí, độ phức tạp và yêu cầu nhất quán dữ liệu. Không nên bật chỉ vì “có vẻ an toàn hơn” mà không có RTO/RPO và quy trình kiểm thử cụ thể.

## 6. High availability và replication

### 6.1. HA giải quyết lỗi nào?

High Availability (HA) nhằm giảm thời gian gián đoạn khi một thành phần hoặc node gặp lỗi. Một thiết kế HA có thể dùng:

- Primary và standby.
- Replication đồng bộ hoặc bất đồng bộ.
- Nhiều availability zone.
- Health check, failover controller và endpoint chuyển đổi.
- Cơ chế fencing để ngăn hai node cùng nhận ghi.

Managed DBaaS có thể tự động hóa nhiều phần của HA, nhưng khách hàng phải chọn cấu hình phù hợp và hiểu hành vi failover.

### 6.2. Replication không tự bảo đảm không mất dữ liệu

- **Synchronous replication** có thể chờ replica xác nhận trước khi commit theo cấu hình; tăng độ an toàn nhưng có thể tăng latency và giảm khả năng ghi khi replica không sẵn sàng.
- **Asynchronous replication** thường giảm latency nhưng có thể mất một phần giao dịch đã commit ở primary nếu failover xảy ra trước khi replica nhận đủ WAL/changes.

Không suy luận RPO bằng 0 chỉ từ việc có replica. Cần đọc semantics commit acknowledgment, replication mode và điều kiện failover của DBMS/dịch vụ.

### 6.3. Replica đọc không nhất thiết là standby failover

Read replica có thể phục vụ truy vấn đọc, giảm tải primary. Nó có thể:

- Có replication lag.
- Không nhận ghi.
- Không được cấu hình làm failover target tự động.
- Có quyền truy cập, endpoint và lifecycle riêng.

Nếu ứng dụng đọc từ replica, cần chấp nhận stale read hoặc định tuyến các thao tác cần read-after-write tới primary. Không dùng replica có lag để xác minh một giao dịch vừa commit nếu nghiệp vụ cần kết quả mới nhất.

### 6.4. Trách nhiệm của ứng dụng khi failover

Ngay cả khi provider tự failover, ứng dụng vẫn cần:

- Xử lý connection bị reset hoặc stale.
- Tạo lại connection pool khi endpoint/backend thay đổi.
- Retry lỗi tạm thời theo giới hạn và backoff.
- Không retry mù thao tác ghi khi kết quả commit chưa rõ.
- Dùng idempotency key hoặc transaction ID nghiệp vụ.
- Xử lý query đang chạy bị hủy và transaction cần rollback.
- Theo dõi thời gian phục hồi thực tế.

Database failover thành công không có nghĩa mọi request đang chạy tự động tiếp tục tại đúng vị trí. Ứng dụng phải có logic reconnect và phục hồi.

### 6.5. Kiểm thử failover

Một cuộc diễn tập nên kiểm tra:

1. Kích hoạt failover trong môi trường thử nghiệm hoặc theo quy trình được phê duyệt.
2. Quan sát connection đang mở và lỗi mà ứng dụng nhận.
3. Xác nhận endpoint/primary mới.
4. Kiểm tra pool loại bỏ connection cũ và tạo connection mới.
5. Kiểm tra transaction đang chạy và giao dịch commit không xác định.
6. Đối chiếu dữ liệu, replication lag và RPO.
7. Đo thời gian API phục hồi và so với RTO/SLO.
8. Ghi lại điểm cần cải thiện.

Không diễn tập trên production nếu chưa có kế hoạch, cửa sổ thay đổi và người chịu trách nhiệm.

## 7. Bảo mật và tuân thủ

### 7.1. Mã hóa và quản lý khóa

Managed service có thể cung cấp encryption at rest, TLS in transit và tích hợp key management. Khách hàng cần kiểm tra:

- Encryption có bật mặc định hay phải chọn khi tạo instance?
- Khóa do provider quản lý hay customer-managed key?
- Ai có thể rotate, disable hoặc revoke key?
- Nếu key bị disable, database/backup có thể truy cập không?
- TLS có xác minh server certificate và hostname không?
- Kết nối private có được ưu tiên thay vì public endpoint không?

Customer-managed key tăng quyền kiểm soát nhưng cũng tăng trách nhiệm: mất quyền hoặc disable nhầm key có thể khiến dữ liệu không truy cập được. Cần quy trình rotation, backup key metadata và break-glass phù hợp.

### 7.2. Identity và quyền truy cập

Khách hàng vẫn chịu trách nhiệm thiết kế:

- Database roles theo ứng dụng, người dùng, migration và quản trị.
- Least privilege và separation of duties.
- Secret rotation và lưu trữ credential an toàn.
- MFA/SSO cho control plane và tài khoản quản trị.
- Quyền truy cập nhà cung cấp, nhân sự nội bộ và vendor.
- Audit grant/revoke, đăng nhập và thao tác quản trị.

Quyền quản lý cloud resource không nên mặc nhiên đồng nghĩa quyền đọc dữ liệu trong database; nhưng người có thể snapshot, restore, export hoặc thay key có thể có đường tiếp cận dữ liệu gián tiếp. Phải đánh giá cả control plane và data plane.

### 7.3. Network boundary

Với managed DBaaS, provider vận hành mạng nền nhưng khách hàng thường cấu hình:

- VPC/VNet và subnet.
- Private endpoint hoặc peering.
- Security group/firewall rule.
- DNS và routing.
- TLS và client trust store.
- Network path từ app, worker, admin và hệ thống backup.

Không mở database ra internet chỉ để tiện kết nối. Nếu cần truy cập quản trị, ưu tiên private network, bastion/VPN hoặc cơ chế được tổ chức phê duyệt.

### 7.4. Data governance

Khách hàng chịu trách nhiệm xác định:

- Dữ liệu nào là cá nhân, nhạy cảm, bí mật hoặc dữ liệu tài chính.
- Ai được phép đọc, sửa, export và chia sẻ.
- Mục đích và cơ sở sử dụng dữ liệu.
- Retention, deletion và xử lý yêu cầu chủ thể dữ liệu.
- Dữ liệu nào được sao chép sang region, log, analytics hoặc support bundle.

Provider có thể cung cấp chứng chỉ và kiểm soát nền tảng, nhưng không tự xác định dữ liệu của khách hàng có được phép thu thập hoặc xử lý theo mục đích nghiệp vụ hay không.

### 7.5. Tuân thủ và data residency

Khi có yêu cầu pháp lý hoặc hợp đồng, cần xác minh:

- Region lưu dữ liệu chính, backup và log.
- Vị trí nhân sự hỗ trợ hoặc hệ thống telemetry có thể truy cập dữ liệu.
- Subprocessor và bên thứ ba.
- Thời hạn lưu, xóa và khả năng chứng minh xóa.
- Audit evidence và quyền kiểm toán.
- Chứng chỉ/attestation áp dụng đúng dịch vụ, region và phạm vi nào.

Không suy luận rằng một nhà cung cấp có chứng chỉ chung nghĩa là mọi dịch vụ hoặc mọi cấu hình của khách hàng tự động tuân thủ. Phải xác minh scope, shared controls và phần việc khách hàng cần hoàn thành.

### 7.6. Phân chia bảo mật theo lớp

| Lớp | Managed DBaaS | Khách hàng vẫn phải làm |
|---|---|---|
| Physical security | Provider | Xác minh phạm vi/chứng cứ theo yêu cầu |
| Host/OS hardening | Thường provider | Bảo vệ OS nếu dịch vụ không quản lý lớp này; quản lý client/worker |
| DBMS patching | Theo dịch vụ | Kiểm thử compatibility, chọn maintenance window nếu có |
| Network access | Chia sẻ | Private networking, firewall, route và TLS client |
| Database identity | Nền tảng cung cấp integration | Roles, grants, credential và access review |
| Data classification | Không tự quyết định thay khách hàng | Phân loại, retention, quyền và mục đích |
| Application security | Không thuộc DBaaS | SQL injection, parameter binding, authorization |
| Audit | Có thể cung cấp log nền tảng/DB | Bật, lưu, bảo vệ và review log phù hợp |

## 8. Vá lỗi, nâng cấp và thay đổi dịch vụ

### 8.1. Patching là trách nhiệm chia sẻ

DBMS và hệ điều hành cần được cập nhật để sửa lỗi, xử lý lỗ hổng và duy trì hỗ trợ. Với managed DBaaS, provider thường quản lý phần lớn bản vá nền tảng và DBMS theo lịch dịch vụ. Khách hàng vẫn cần:

- Theo dõi thông báo bảo trì và vòng đời phiên bản.
- Biết thay đổi nào tự động, thay đổi nào cần khách hàng khởi tạo.
- Kiểm thử driver, extension, SQL và ứng dụng với version mới.
- Xác định maintenance window và yêu cầu thông báo.
- Chuẩn bị rollback hoặc restore nếu thay đổi gây lỗi.
- Kiểm tra thời gian downtime, failover và ảnh hưởng connection.

Với self-managed, khách hàng chịu trách nhiệm lập kế hoạch, thử nghiệm, triển khai và xác minh bản vá OS/DBMS. Nếu thuê nhà thầu quản trị, trách nhiệm phải được ghi rõ trong hợp đồng và quy trình change management.

### 8.2. Minor update và major upgrade

Không nên coi mọi cập nhật là giống nhau:

- Minor/maintenance update thường tập trung sửa lỗi và bảo mật, nhưng vẫn có thể ảnh hưởng hành vi.
- Major upgrade có thể thay đổi catalog, planner, extension API, cú pháp, default và cách xử lý dữ liệu.
- OS/kernel/firmware update có thể tác động tới reboot, driver, storage và network.

Trước major upgrade, cần:

1. Đọc release notes và danh sách breaking changes.
2. Kiểm tra extension, driver và công cụ backup tương thích.
3. Restore bản backup gần production vào môi trường test.
4. Chạy migration và regression/performance test.
5. Xác định thời gian downtime và phương án chuyển đổi.
6. Chuẩn bị rollback/forward-fix và tiêu chí dừng.

### 8.3. Maintenance window và quyền trì hoãn

Dịch vụ managed có thể cho phép chọn maintenance window hoặc mức độ tự động áp dụng cập nhật. Một số bản vá khẩn cấp có thể không cho trì hoãn lâu. Khách hàng cần biết:

- Có thể chọn thời điểm hay không?
- Provider thông báo trước bao lâu?
- Có thể trì hoãn bản vá bảo mật tới mức nào?
- Bản cập nhật có reboot/failover không?
- Có thể kiểm soát phiên bản engine trong bao lâu?
- Nếu khách hàng không hành động, điều gì sẽ xảy ra?

Self-managed cho quyền kiểm soát thời điểm cao hơn nhưng cũng khiến khách hàng chịu rủi ro trì hoãn bản vá và phải tự vận hành quy trình cập nhật.

## 9. Vận hành, monitoring và hỗ trợ sự cố

### 9.1. Monitoring nền tảng và monitoring nghiệp vụ

Provider có thể giám sát CPU, storage, host health, replication hoặc trạng thái dịch vụ. Khách hàng vẫn cần quan sát:

- Query latency và throughput.
- Slow query, lock wait, deadlock và transaction dài.
- Connection pool usage và acquisition wait.
- Cache hit, buffer pressure, I/O và index bloat.
- Replication lag và freshness của read replica.
- Backup age, restore test và replication health.
- Error rate của ứng dụng và lỗi nghiệp vụ.

Metric hạ tầng tốt không bảo đảm truy vấn nghiệp vụ đúng hoặc đủ nhanh. Ví dụ CPU thấp nhưng ứng dụng vẫn chậm vì chờ lock hoặc pool hết connection.

### 9.2. Logging và audit

Khách hàng phải xác định log nào cần thu thập:

- Database connection/authentication.
- DDL và thay đổi privilege.
- Query chậm và lỗi truy vấn.
- Audit truy cập dữ liệu nhạy cảm.
- Backup/restore, failover và maintenance.
- Control-plane activity như đổi firewall, key hoặc instance.

Kiểm tra log có chứa SQL parameter, token, email, thông tin cá nhân hoặc dữ liệu bí mật không. Không bật logging toàn bộ nội dung truy vấn một cách tùy tiện nếu có thể làm lộ dữ liệu hoặc tăng chi phí lưu trữ.

### 9.3. Incident response

Trong managed DBaaS, provider có thể điều tra host, storage và lỗi dịch vụ nền. Khách hàng thường phải điều tra:

- Thay đổi ứng dụng hoặc migration gần thời điểm xảy ra lỗi.
- Query plan, transaction và lock contention.
- Credential, privilege và network rule.
- Connection pool, retry storm và timeout.
- Dữ liệu bị sửa/xóa sai và khả năng restore.

Runbook phải chỉ rõ ai mở ticket với provider, ai quyết định failover/restore, ai thông báo nghiệp vụ, ai đánh giá mất dữ liệu và ai phê duyệt đóng sự cố.

### 9.4. Support plan và escalation

Khi đánh giá hỗ trợ, cần hỏi:

- Thời gian phản hồi ban đầu theo mức độ nghiêm trọng.
- Kênh hỗ trợ 24/7 có bao gồm production outage không?
- Có database specialist/on-call engineer không?
- Provider có quyền truy cập telemetry hoặc dữ liệu nào khi hỗ trợ?
- Có quy trình escalation tới engineering không?
- Điều kiện hỗ trợ có phụ thuộc support plan hoặc loại hợp đồng không?

Thời gian phản hồi không giống thời gian giải quyết. Một ticket được phản hồi nhanh vẫn có thể cần nhiều giờ để khôi phục.

### 9.5. Capacity planning

Khách hàng phải dự báo:

- Tăng trưởng dữ liệu và storage.
- Số kết nối đồng thời.
- Read/write throughput và IOPS.
- CPU/memory cho query và maintenance.
- Backup size và thời gian restore.
- Replication bandwidth và lag.
- Tăng trưởng theo mùa hoặc đợt cao điểm.

Managed DBaaS có thể cho phép scale qua API, nhưng scale không phải lúc nào cũng tức thời, không phải cấu hình nào cũng online và chi phí có thể tăng đáng kể. Self-managed có quyền tùy biến sâu hơn nhưng cần lập kế hoạch tài nguyên và triển khai thay đổi.

## 10. Quyền kiểm soát, tương thích và giới hạn kỹ thuật

### 10.1. Quyền quản trị DBMS

Managed service có thể không cấp superuser thực sự. Provider cần giữ quyền trên host/control plane để vận hành dịch vụ. Khách hàng có thể nhận một role quản trị bị giới hạn hoặc một tập API thay thế.

Trước khi chọn, xác minh:

- Có được cài extension cần thiết không?
- Có được dùng custom parameter hoặc preload library không?
- Có quyền truy cập filesystem, replication slot, tablespace hoặc server log không?
- Có thể đổi collation, locale, encoding hoặc cấu hình storage không?
- Có thể dùng logical replication, foreign data wrapper hoặc extension đặc thù không?
- Có giới hạn về connection, database size, object count hoặc query duration không?

Nếu ứng dụng phụ thuộc tính năng không được hỗ trợ, managed service có thể không phù hợp dù chi phí vận hành thấp.

### 10.2. Compatibility với ứng dụng

Kiểm tra:

- Phiên bản DBMS và driver.
- SQL dialect và extension.
- ORM migration behavior.
- Authentication mechanism và TLS.
- Connection pooling/proxy semantics.
- Replication protocol và CDC.
- Encoding, collation, timezone và data type.

Không chỉ kiểm thử một câu SELECT đơn giản. Cần chạy migration, transaction, bulk load, backup/restore, failover và workload gần production.

### 10.3. Performance và workload isolation

Managed DBaaS thường cung cấp cấu hình instance/storage theo các profile được định nghĩa. Khách hàng phải hiểu:

- CPU/memory/storage throughput và IOPS có thể scale riêng hay không.
- Có giới hạn burst/credit hoặc quota không.
- I/O latency có thay đổi theo storage tier không.
- Workload của tenant khác có ảnh hưởng không và dịch vụ cô lập tới mức nào.
- Có read replica, cache hoặc query insight không.
- Scale up/down có gây restart hoặc failover không.

Self-managed có thể điều chỉnh kernel, filesystem, storage layout và DBMS sâu hơn, nhưng phải tự chứng minh cấu hình an toàn và hiệu quả.

### 10.4. Portability

SQL chuẩn giúp giảm phụ thuộc nhưng không bảo đảm di chuyển dễ dàng. Portability còn phụ thuộc:

- Extension và stored procedure.
- Data type và collation đặc thù.
- Backup format và quyền export.
- IAM/authentication và network integration.
- CDC/replication tooling.
- API điều khiển instance và automation.
- Khác biệt HA, replica và PITR giữa nhà cung cấp.

Nếu portability quan trọng, nên ưu tiên tính năng DBMS chuẩn, quản lý schema bằng migration, giữ IaC/configuration dưới version control và thử export/restore sang môi trường đích từ sớm.

## 11. Chi phí và tổng chi phí sở hữu (TCO)

### 11.1. Không chỉ so sánh giá instance

Managed DBaaS có thể tính phí theo:

- Compute/instance size hoặc vCPU/RAM.
- Storage capacity, IOPS và throughput.
- Backup storage và thời gian retention.
- Read replica, HA standby và multi-region.
- Data transfer/egress.
- License hoặc edition.
- Monitoring, log ingestion và support plan.

Self-managed có thể có chi phí:

- VM/bare metal, storage, network và license.
- Backup target, DR site và replication.
- Monitoring, logging, security tooling.
- Nhân sự DBRE/SRE/DBA, on-call và đào tạo.
- Nâng cấp, patching, capacity planning và kiểm thử.
- Downtime, data loss và chi phí khắc phục sự cố.

### 11.2. Công thức TCO

Có thể mô hình hóa tổng chi phí theo kỳ:

~~~text
TCO = C_infra + C_license + C_storage
    + C_backup + C_network + C_support
    + C_labor + C_risk
~~~

Trong đó:

- `C_infra`: compute, VM/máy chủ và tài nguyên nền; tách storage/network nếu đã tính thành dòng riêng.
- `C_license`: license DBMS, extension hoặc phần mềm liên quan.
- `C_storage`: dung lượng, IOPS, throughput và tăng trưởng storage.
- `C_backup`: backup, archive, restore test và DR.
- `C_network`: kết nối, data transfer/egress và mạng dự phòng.
- `C_support`: support plan, hợp đồng nhà thầu và dịch vụ chuyên gia.
- `C_labor`: triển khai, vận hành, on-call, patch và upgrade.
- `C_risk`: chi phí kỳ vọng của outage, mất dữ liệu và sự cố bảo mật.

Đây là mô hình so sánh, không phải công thức kế toán bắt buộc. Cần dùng cùng kỳ đánh giá, cùng workload, cùng yêu cầu HA/DR và cùng mức hỗ trợ để so sánh công bằng.

### 11.3. Chi phí nhân lực thường bị bỏ quên

Self-managed có thể có giá VM thấp nhưng cần người trực và kỹ năng chuyên sâu. Nếu một đội nhỏ phải tự quản trị backup, replication, patch, bảo mật và sự cố ngoài giờ, chi phí nhân lực và rủi ro key-person có thể lớn hơn khoản tiết kiệm hạ tầng.

Managed DBaaS giảm nhiều công việc nền tảng nhưng vẫn cần người thiết kế schema, tuning, phân quyền, backup policy, DR, cost control và xử lý ứng dụng.

### 11.4. Ví dụ cách so sánh

Giả sử hai phương án có cùng workload:

| Khoản mục | Managed DBaaS | Self-managed |
|---|---|---|
| Compute/storage | Giá dịch vụ | VM/server và storage |
| HA standby | Có thể nằm trong gói hoặc tính riêng | Phải cấp node và replication |
| Backup | Dịch vụ cung cấp, có thể tính phí | Tự xây backup target và vận hành |
| Patching | Provider thực hiện theo lịch | Đội nội bộ thực hiện |
| DBA/DBRE labor | Tập trung tuning và dữ liệu | Thêm OS/DBMS/HA/backup/on-call |
| Support | Theo support plan | Nội bộ, vendor hoặc hợp đồng riêng |
| Exit/migration | Có thể phát sinh phí export/egress và chuyển đổi | Phụ thuộc định dạng và hạ tầng đích |

Không điền số tiền giả định khi chưa có báo giá, sizing và lịch vận hành. Hãy lập mô hình bằng giá thực tế của khu vực triển khai, mức HA, storage growth, backup retention và số giờ nhân lực.

### 11.5. Cost governance

Với DBaaS, khách hàng nên đặt:

- Budget và cảnh báo vượt ngân sách.
- Tag/owner cho từng instance.
- Theo dõi storage, IOPS, backup và egress.
- Quy trình scale up/down và tắt môi trường thử nghiệm.
- Review replica và snapshot không còn dùng.
- Dự báo chi phí khi tăng retention hoặc bật multi-region.

Chi phí managed service có thể tăng nhanh nếu cấu hình HA, backup, log hoặc replica không được kiểm soát. Dịch vụ tự quản lý cũng có chi phí ẩn như capacity dư, license và nhân lực.

## 12. Lock-in, portability và kế hoạch thoát

### 12.1. Lock-in là gì?

Vendor lock-in xảy ra khi chi phí hoặc độ khó chuyển khỏi nhà cung cấp tăng cao do phụ thuộc vào API, công cụ, format, dịch vụ tích hợp hoặc kỹ năng riêng.

Các dạng phụ thuộc:

- Proprietary extension hoặc data type.
- Backup/restore format chỉ dùng được trong dịch vụ.
- IAM, network và automation API đặc thù.
- CDC/replication hoặc analytics integration độc quyền.
- Quy trình HA/DR không thể tái tạo ở nền tảng khác.
- Phí egress, thời gian export và giới hạn throughput.

Lock-in không nhất thiết là điều xấu nếu lợi ích dịch vụ lớn hơn chi phí thoát. Điều quan trọng là phải hiểu và chấp nhận có chủ đích.

### 12.2. Thiết kế để giảm chi phí di chuyển

- Dùng SQL và tính năng DBMS phổ biến khi phù hợp.
- Hạn chế extension độc quyền nếu không có lý do nghiệp vụ mạnh.
- Version-control schema migration và IaC.
- Giữ data dictionary, lineage và runbook.
- Kiểm tra export dữ liệu định kỳ.
- Thử restore sang DBMS/hosting khác trong môi trường test.
- Định lượng thời gian, băng thông và chi phí chuyển dữ liệu.
- Lưu credential, encryption key và quyền truy cập theo quy trình có thể chuyển giao.

### 12.3. Exit plan

Một exit plan tối thiểu cần:

1. Xác định trigger chuyển đổi: giá, rủi ro, kết thúc hợp đồng, thay đổi compliance hoặc chiến lược.
2. Chọn nền tảng đích và kiểm tra compatibility.
3. Xác định cách export snapshot, dump, WAL/CDC hoặc bulk data.
4. Chạy migration rehearsal và đo thời gian.
5. Đối chiếu row count, checksum và quy tắc nghiệp vụ.
6. Lập kế hoạch cutover, freeze writes hoặc dual-write có kiểm soát.
7. Đối soát giao dịch phát sinh trong thời gian chuyển đổi.
8. Chuyển traffic, theo dõi và giữ phương án rollback.
9. Thu hồi credential, xóa bản sao theo retention và kết thúc hợp đồng.

Không đợi tới lúc xảy ra tranh chấp hoặc tăng giá mới thử export lần đầu.

## 13. Quy trình lựa chọn giải pháp

### 13.1. Bước 1 – thu thập yêu cầu nghiệp vụ

Xác định:

- Loại dữ liệu và workload: OLTP, reporting, analytics, mixed workload.
- Quy mô hiện tại và tăng trưởng dự kiến.
- Số request, concurrency, read/write ratio và latency target.
- RTO, RPO, availability và thời gian bảo trì chấp nhận được.
- Yêu cầu bảo mật, residency, audit và retention.
- Ngân sách và thời hạn triển khai.
- Thời gian dự kiến sử dụng và khả năng cần di chuyển.

### 13.2. Bước 2 – xác định năng lực đội ngũ

Đánh giá có người đủ năng lực chịu trách nhiệm cho:

- DBMS internals, tuning và query planning.
- OS/storage/network.
- Backup, restore, replication, HA và DR.
- Security, patching và audit.
- On-call, incident response và capacity planning.
- Automation, IaC và upgrade.

Nếu không có người chịu trách nhiệm một lớp quan trọng, self-managed có thể tạo rủi ro vận hành dù đội phát triển có thể cài đặt database thành công.

### 13.3. Bước 3 – xác minh khả năng kỹ thuật

Với mỗi phương án, xác minh:

- Engine/version/extension có tương thích không?
- Có quyền và cấu hình cần thiết không?
- Storage, IOPS, network và connection limit đáp ứng không?
- Backup/restore đáp ứng RPO/RTO không?
- HA/failover có được hỗ trợ và kiểm thử không?
- Driver, ORM, CDC và observability có hoạt động không?
- Có giới hạn dịch vụ ảnh hưởng workload không?

### 13.4. Bước 4 – lập ma trận chấm điểm

Có thể dùng trọng số theo mức quan trọng:

| Tiêu chí | Trọng số ví dụ | Managed DBaaS | Self-managed |
|---|---:|---:|---:|
| Năng lực vận hành nội bộ | 20% | Điểm 1–5 | Điểm 1–5 |
| Bảo mật/tuân thủ | 20% | Điểm 1–5 | Điểm 1–5 |
| HA/DR và khả năng phục hồi | 20% | Điểm 1–5 | Điểm 1–5 |
| Tương thích/quyền kiểm soát | 15% | Điểm 1–5 | Điểm 1–5 |
| TCO | 15% | Điểm 1–5 | Điểm 1–5 |
| Portability/lock-in | 10% | Điểm 1–5 | Điểm 1–5 |

Đây là trọng số minh họa, không phải tiêu chuẩn chung. Tổ chức phải thay trọng số theo rủi ro và ưu tiên của mình. Một tiêu chí bắt buộc như data residency hoặc RPO có thể là điều kiện loại trừ, không nên để điểm tổng cao bù cho việc không đạt yêu cầu bắt buộc.

Có thể tính điểm tổng bằng tổng của trọng số nhân điểm từng tiêu chí, sau khi quy đổi trọng số về cùng thang. Ví dụ, nếu dùng trọng số phần trăm và điểm 1–5:

~~~text
Weighted score = SUM(weight_i * score_i) / 100
~~~

Điểm số hỗ trợ so sánh, không thay thế điều kiện bắt buộc, đánh giá rủi ro và bằng chứng từ PoC.

### 13.5. Bước 5 – thử nghiệm workload gần thực tế

Proof of Concept (PoC) nên chạy:

- Representative schema, index và dữ liệu có kích thước phù hợp.
- Workload đọc/ghi và transaction đồng thời.
- Query plan và latency percentile.
- Connection pool, failover và reconnect.
- Backup/restore, PITR và đo RTO/RPO.
- Monitoring, audit và alert.
- Scale up/down, patch/maintenance nếu môi trường hỗ trợ.
- Export/restore hoặc migration thử để đo portability.

Không chỉ benchmark một câu SELECT hoặc dùng dữ liệu quá nhỏ. Kết quả cần phản ánh workload và giới hạn gần production.

### 13.6. Bước 6 – xác nhận trách nhiệm và ký duyệt

Trước production, cần:

- Ma trận shared responsibility có owner rõ.
- SLA/SLO và RTO/RPO đã được thống nhất.
- Backup/restore và failover runbook được kiểm thử.
- Security review và quyền truy cập được phê duyệt.
- TCO và ngân sách được chấp nhận.
- Exit plan và phương án chuyển đổi được ghi nhận.
- Người trực và kênh escalation đã sẵn sàng.

## 14. Ví dụ chọn giải pháp theo bối cảnh

### 14.1. Startup có đội phát triển nhỏ

Đặc điểm:

- Ít người vận hành database.
- Cần triển khai nhanh.
- Workload phổ biến, không cần extension đặc thù.
- Chấp nhận một số giới hạn quản trị để giảm công vận hành.

Managed DBaaS thường là ứng viên phù hợp vì giảm công việc host/DBMS, cung cấp backup và HA theo cấu hình. Nhóm vẫn cần quản lý role, query, backup policy, restore test, cost alert và ứng dụng khi failover.

### 14.2. Tổ chức có yêu cầu tùy biến sâu

Đặc điểm:

- Cần extension hoặc tham số không được DBaaS hỗ trợ.
- Có đội DBA/SRE trực vận hành.
- Có yêu cầu tích hợp hệ thống nội bộ hoặc kiểm soát OS/storage.

Self-managed trên IaaS hoặc on-premises có thể phù hợp hơn. Đổi lại, tổ chức phải tài trợ cho patching, backup, HA/DR, monitoring, bảo mật và nhân lực vận hành.

### 14.3. Hệ thống dữ liệu nhạy cảm hoặc chịu kiểm soát nghiêm

Không thể kết luận on-premises luôn an toàn hơn hoặc managed cloud luôn tuân thủ hơn. Cần so sánh:

- Data residency và quyền truy cập của provider.
- Customer-managed key và khả năng kiểm soát key.
- Audit evidence và quyền kiểm toán.
- Segregation of duties.
- Backup location, restore và deletion.
- Năng lực vận hành bảo mật thực tế của tổ chức.

Chọn phương án đáp ứng bằng chứng kiểm soát và hợp đồng cụ thể, không dựa vào nhãn “private”, “cloud” hoặc “managed”.

### 14.4. Workload phân tích và báo cáo

Nếu workload chủ yếu đọc, aggregate và chạy batch, có thể chọn managed warehouse/analytics service để giảm công vận hành cluster. Nhưng cần đánh giá ingestion, freshness, concurrency, data egress, lineage, retention và chi phí scan/storage.

Nếu dùng chung OLTP với báo cáo nặng, có thể cần read replica, ETL hoặc data warehouse riêng để tránh truy vấn phân tích ảnh hưởng giao dịch nghiệp vụ.

## 15. Những sai lầm thường gặp

| Sai lầm | Rủi ro | Cách khắc phục |
|---|---|---|
| Nghĩ managed nghĩa là provider chịu mọi trách nhiệm | Bỏ sót cấu hình, quyền dữ liệu, restore và ứng dụng | Dùng shared responsibility matrix và hợp đồng dịch vụ |
| Chọn theo giá instance | Bỏ qua backup, HA, egress, support và nhân lực | So sánh TCO cùng workload và yêu cầu |
| Có backup nhưng chưa thử restore | Không biết thời gian và tính toàn vẹn khi khôi phục | Diễn tập restore định kỳ và ghi bằng chứng |
| Nhầm replica với backup | Xóa nhầm/hỏng logic được replicate | Có backup độc lập và PITR |
| Tin SLA thay cho SLO ứng dụng | API vẫn có thể lỗi do query, pool hoặc network | Đo SLO end-to-end |
| Bật HA nhưng không kiểm thử ứng dụng | Connection đang mở có thể thất bại khi failover | Kiểm thử reconnect, retry và idempotency |
| Không kiểm tra extension/superuser | Workload không chạy được trên managed service | Kiểm tra compatibility trước PoC |
| Để provider tự patch mà không kiểm thử | Driver/extension/app có thể không tương thích | Theo dõi lịch, release note và regression test |
| Chọn self-managed chỉ vì muốn kiểm soát | Đội không đủ người vận hành HA/backup/patch | Đánh giá năng lực và chi phí trực |
| Coi chứng chỉ provider là tuân thủ toàn bộ | Cấu hình và trách nhiệm khách hàng vẫn có thể thiếu | Xem đúng scope và customer controls |
| Không có exit plan | Di chuyển khó và tốn kém khi cần | Thử export/restore và định lượng exit cost |
| Không có owner rõ cho sự cố | Chậm escalation và khôi phục | Runbook, RACI và escalation path |

## 16. Bài tập tự kiểm tra

### Câu 1. Managed không có nghĩa là không còn trách nhiệm

Provider tự động backup database. Khách hàng còn phải làm gì?

**Đáp án:** xác định retention/RPO, quyền truy cập backup, kiểm tra phạm vi PITR, thực hiện restore test, đo RTO và có quy trình chuyển ứng dụng sang bản khôi phục.

### Câu 2. IaaS và DBaaS

Một tổ chức cài PostgreSQL trên VM do cloud provider cấp. Đây có phải managed database không?

**Đáp án:** không nhất thiết. Đây thường là self-managed DBMS trên IaaS: provider quản lý hạ tầng IaaS, khách hàng quản lý guest OS và PostgreSQL.

### Câu 3. Shared responsibility

Ai chịu trách nhiệm cấp quyền SELECT trên bảng khách hàng trong DBaaS?

**Đáp án:** khách hàng/data owner/DBA hoặc nhóm được giao, vì đây là quyền dữ liệu và nghiệp vụ. Provider có thể cung cấp cơ chế identity nhưng không tự quyết định principal nào được đọc bảng.

### Câu 4. SLA và SLO

Database provider đạt SLA nhưng API của ứng dụng không đạt SLO. Vì sao?

**Đáp án:** SLA đo dịch vụ theo định nghĩa hợp đồng; API còn phụ thuộc query, lock, connection pool, network, code và các dịch vụ khác.

### Câu 5. RTO và RPO

Hệ thống có RPO 5 phút và RTO 1 giờ. Hai mục tiêu này mô tả điều gì?

**Đáp án:** giới hạn dữ liệu có thể mất tương đương tối đa 5 phút và mục tiêu khôi phục dịch vụ trong 1 giờ, theo cách đo được thống nhất.

### Câu 6. Replica và backup

Một thao tác DROP TABLE bị replicate sang standby. Vì sao replica không giúp khôi phục bảng?

**Đáp án:** replication sao chép thay đổi hợp lệ từ primary, kể cả thay đổi phá hoại. Cần backup/PITR tại thời điểm trước DROP.

### Câu 7. Failover

Provider đã failover sang primary mới. Ứng dụng cần kiểm tra điều gì?

**Đáp án:** connection cũ, pool reset/reconnect, lỗi transaction, retry an toàn, idempotency và thời gian phục hồi.

### Câu 8. Quyền kiểm soát

Ứng dụng cần extension PostgreSQL mà managed service không hỗ trợ. Nên làm gì?

**Đáp án:** xác minh có phương án thay thế hoặc dịch vụ khác hỗ trợ; nếu extension là bắt buộc, cân nhắc self-managed và tính đủ chi phí vận hành.

### Câu 9. TCO

Vì sao VM tự quản lý có giá thấp hơn DBaaS nhưng tổng chi phí có thể cao hơn?

**Đáp án:** phải cộng nhân lực DBA/SRE, backup, DR, patching, monitoring, bảo mật, support và chi phí rủi ro/sự cố.

### Câu 10. Data residency

Provider có chứng chỉ bảo mật chung. Có thể kết luận dữ liệu của tổ chức được phép lưu ở mọi region của provider không?

**Đáp án:** không. Phải xác minh region, phạm vi chứng chỉ, subprocessor, vị trí backup/log và yêu cầu pháp lý/hợp đồng.

### Câu 11. Lock-in

Nêu ba biện pháp giảm chi phí thoát nhà cung cấp.

**Đáp án:** hạn chế tính năng độc quyền, version-control schema/IaC, kiểm tra export/restore định kỳ, thử migration sang môi trường đích và định lượng egress/exit time.

### Câu 12. Chọn mô hình

Một nhóm nhỏ cần triển khai nhanh, workload PostgreSQL phổ biến, không có DBA trực 24/7. Cần đánh giá phương án nào trước?

**Đáp án:** managed DBaaS là ứng viên nên đánh giá trước vì giảm gánh nặng host/DBMS. Vẫn phải kiểm tra giới hạn extension, backup/restore, HA, security, chi phí và trách nhiệm ứng dụng.

## 17. Ghi nhớ

1. Managed DBaaS, self-managed trên IaaS, on-premises và Kubernetes khác nhau ở ranh giới vận hành; tên gọi không thay thế việc đọc hợp đồng và tính năng cụ thể.
2. Shared responsibility phải chỉ rõ ai thực hiện, ai chịu trách nhiệm cuối cùng, ai phê duyệt và ai xử lý khi lỗi.
3. Provider có thể vận hành backup/HA/patch, nhưng khách hàng vẫn chịu trách nhiệm yêu cầu nghiệp vụ, cấu hình, kiểm thử, quyền dữ liệu và ứng dụng.
4. SLA là cam kết nhà cung cấp; SLO là mục tiêu dịch vụ; RTO/RPO là mục tiêu phục hồi. Availability không đồng nghĩa durability hoặc recoverability.
5. Replica hỗ trợ đọc/failover nhưng không thay backup. Restore test mới cung cấp bằng chứng khả năng khôi phục.
6. Bảo mật gồm cả control plane, data plane, identity, network, key, audit và data governance.
7. Managed service giảm việc vận hành nền tảng nhưng có giới hạn quyền, extension, cấu hình và portability. Self-managed tăng quyền kiểm soát đồng thời tăng trách nhiệm.
8. TCO gồm compute, storage, license, backup, network, support, nhân lực và chi phí rủi ro; không chỉ là giá instance.
9. Lock-in có thể chấp nhận nếu được cân nhắc có chủ đích và có exit plan.
10. Quyết định nên dựa trên yêu cầu, năng lực, PoC, ma trận trách nhiệm và bằng chứng restore/failover, không chỉ dựa vào nhãn dịch vụ.

## 18. Tài liệu tham khảo

1. [AWS – Shared Responsibility Model](https://aws.amazon.com/compliance/shared-responsibility-model/): cách phân chia trách nhiệm giữa cloud provider và khách hàng.
2. [Microsoft – Shared responsibility in the cloud](https://learn.microsoft.com/en-us/azure/security/fundamentals/shared-responsibility): trách nhiệm thay đổi theo IaaS, PaaS và SaaS.
3. [PostgreSQL – Backup and Restore](https://www.postgresql.org/docs/current/backup.html): các phương pháp backup/restore PostgreSQL.
4. [PostgreSQL – High Availability, Load Balancing, and Replication](https://www.postgresql.org/docs/current/high-availability.html): replication và các thành phần HA.
5. [PostgreSQL – Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring.html): theo dõi hoạt động và thống kê DBMS.
6. [NIST – Contingency Planning Guide for Federal Information Systems (SP 800-34)](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final): lập kế hoạch dự phòng và phục hồi hệ thống.

