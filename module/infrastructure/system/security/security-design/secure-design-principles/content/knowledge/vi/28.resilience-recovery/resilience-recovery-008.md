# Recovery point và recovery time

Một SaaS xử lý đơn hàng cho nhiều doanh nghiệp. Lúc 10:15, vùng dữ liệu chính bị gián đoạn. Nhóm vận hành chuyển sang vùng dự phòng và khôi phục hệ thống lúc 10:52; dữ liệu giao dịch mới nhất trong vùng dự phòng được xác nhận đến 10:12. Nhiều người thấy “dịch vụ đã chạy lại” và tuyên bố ứng phó thành công. Nhưng còn hai câu hỏi khác nhau: **dịch vụ mất bao lâu để phục hồi**, và **những thay đổi nào đã được xác nhận trước sự cố nhưng chưa xuất hiện trong trạng thái khôi phục**?

Nếu sự cố xảy ra lúc 10:15, việc lấy lại khả năng phục vụ an toàn lúc 10:52 tương ứng thời gian gián đoạn **37 phút** trong ví dụ này. Dữ liệu chỉ đến 10:12 cho thấy có **khoảng ba phút dữ liệu trước thời điểm sự cố có nguy cơ bị mất**, nếu đó thực sự là recovery point nhất quán cuối cùng. Hai thước đo này dẫn tới hai loại quyết định kiến trúc khác nhau:

- **RTO (Recovery Time Objective):** mục tiêu tối đa về thời gian gián đoạn trước khi khả năng phục vụ được khôi phục đến mức đã định nghĩa.
- **RPO (Recovery Point Objective):** mục tiêu tối đa về khoảng dữ liệu có thể mất tính theo thời gian, thường xét khoảng cách giữa thời điểm sự cố và điểm dữ liệu nhất quán có thể phục hồi.

RTO thấp không tự bảo đảm RPO thấp. Có hệ thống failover trong vài chục giây nhưng replica đã trễ nhiều phút; ngược lại, một backup có dữ liệu gần như đầy đủ nhưng cần nhiều giờ để restore và xác minh. Một hệ thống phục hồi nhanh nhưng trả đơn hàng sai tenant, hoàn tiền trùng hoặc bỏ qua kiểm tra quyền **không đạt recovery an toàn**.

Bài **“Recovery point và recovery time”** thuộc chương **Resilience và recovery** trong mô-đun **Secure Design Principles**. Bài tập trung vào cách biến yêu cầu **availability** thành mục tiêu đo được, đồng thời bảo vệ **confidentiality và integrity** qua phân tích ranh giới tin cậy, đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, fail secure và đánh giá kiến trúc trước triển khai.

Sau bài học, bạn có thể định nghĩa RPO/RTO theo dịch vụ và loại dữ liệu, lập bản đồ các dependency quyết định thời gian phục hồi, đánh giá backup/PITR/replication/failover, thiết kế khôi phục nhiều thành phần một cách nhất quán, phân tích ransomware và mất khóa KMS, kiểm chứng các chỉ số qua game day và lưu quyết định vào ADR.

## 1. Định nghĩa cơ bản: RPO và RTO

**Recovery Point Objective (RPO)** là **mục tiêu về độ cũ lớn nhất của dữ liệu khôi phục** được chấp nhận cho một sự cố theo định nghĩa kinh doanh. Nó được biểu thị bằng đơn vị thời gian, ví dụ tối đa năm phút dữ liệu đã được xác nhận trước sự cố có thể chưa được khôi phục.

**Recovery Time Objective (RTO)** là **mục tiêu thời lượng tối đa để phục hồi một khả năng phục vụ sau gián đoạn**. Ví dụ một chức năng xác thực nội bộ cần trở lại trạng thái phục vụ được user hợp lệ trong 30 phút.

Hai mục tiêu chỉ có ý nghĩa nếu định nghĩa đủ rõ:

1. **Sự cố nào:** mất node, mất AZ, mất region, sai dữ liệu logic hay ransomware?
2. **Đối tượng nào:** API, chức năng thanh toán, dữ liệu người dùng, quyền, audit hay toàn bộ product?
3. **Mốc bắt đầu:** thời điểm dịch vụ mất khả năng đáp ứng contract, không phải lúc có người đọc alert.
4. **Mốc kết thúc:** khả năng phục vụ ở mức nào và phải qua kiểm tra gì?
5. **Dữ liệu nào tính vào RPO:** dữ liệu đã nhận, đã xác nhận bền, đã commit, đã publish hay đã sao lưu?
6. **Bằng chứng:** restore point, log sequence, operation IDs, event reconciliation, transaction checks và synthetic good paths.

### 1.1. RPO không phải tuổi của file backup theo tên

Một file backup đặt tên 10:12 không tự chứng minh nó chứa mọi transaction commit đến 10:12. Cần biết snapshot consistency, WAL/redo logs, sequence/LSN và tính nguyên vẹn restore. Một backup sai hoặc không thể giải mã **không phải recovery point sử dụng được**.

### 1.2. RTO không phải thời gian bật được máy chủ

Một database instance ở trạng thái RUNNING chưa chứng minh API có thể xác thực người dùng, thực thi policy, kết nối KMS, ghi transaction đúng và trả dữ liệu chính xác. **Recovery time kết thúc tại mốc phục hồi nghiệp vụ đã xác nhận**, không đơn thuần khi hạ tầng báo xanh.

### 1.3. RPO/RTO là mục tiêu, không phải lời bảo đảm tự động

Các thông số này là **objectives**. Khả năng đạt được phải được hỗ trợ bằng kiến trúc, ngân sách vận hành, restore tests, monitoring và bằng chứng từ sự cố/diễn tập. Không dùng một giá trị trong slide như chứng cứ đã đáp ứng.

## 2. Minh họa bằng timeline

~~~mermaid
flowchart LR
    A["10:12: Điểm phục hồi nhất quán cuối"]
    B["10:15: Bắt đầu gián đoạn"]
    C["10:22: Phát hiện / kích hoạt ứng phó"]
    D["10:32: Dự phòng sẵn sàng"]
    E["10:43: Dữ liệu restore và reconcile"]
    F["10:52: Service verified usable"]
    A -->|"3 phút rủi ro mất dữ liệu trước lỗi"| B
    B --> C --> D --> E --> F
~~~

Trong ví dụ giả định, nếu xác minh được trạng thái phục hồi tại 10:12 và ngắt nghiệp vụ từ 10:15 đến 10:52:

- **Khoảng dữ liệu trước sự cố có thể mất:** 10:15 − 10:12 = 3 phút.
- **Khoảng thời gian mất khả năng phục vụ:** 10:52 − 10:15 = 37 phút.
- **Thời gian phát hiện:** 10:22 − 10:15 = 7 phút; **nằm trong thời gian phục hồi**, không được tự loại ra.
- **Không thể kết luận chính xác số giao dịch mất chỉ từ ba phút**, vì cần đếm những commit đã xác nhận nhưng không có trong recovery state.

Ví dụ này chưa bao gồm các lệnh ghi đã được chấp nhận trong khoảng 10:15–10:52 từ các entry point còn hoạt động. Nếu các writers tiếp tục ở một partition hoặc có traffic write trong lúc phục hồi, phải **đối soát các thay đổi đó** và định nghĩa rõ cutover; không thể coi toàn bộ dữ liệu sau 10:15 mặc nhiên chưa tồn tại.

### 2.1. Công thức và giới hạn sử dụng

Với một sự cố tại \(t_f\), và mốc dữ liệu nhất quán cuối có thể phục hồi \(t_r\) thuộc cùng một timeline tin cậy:

\[
\operatorname{PotentialDataLossWindow}=\max(0,t_f-t_r).
\]

Nếu dịch vụ gián đoạn từ \(t_{\mathrm{down}}\) đến mốc đã phục hồi và xác minh \(t_{\mathrm{usable}}\):

\[
\operatorname{ObservedRecoveryTime}=t_{\mathrm{usable}}-t_{\mathrm{down}}.
\]

Đây là **khung tư duy**; hệ thống có nhiều writers và thời gian không nhất quán có thể cần transaction IDs, LSN/sequence và reconciliation thay vì lấy phép trừ timestamp làm bằng chứng cuối. RPO đo theo **trạng thái authoritative có thể khôi phục**, RTO đo theo **business service**.

### 2.2. Không đồng nhất các mốc

- **Incident detected:** alert hoặc con người phát hiện.
- **Incident declared:** đội vận hành xác nhận và kích hoạt runbook.
- **Restore started:** bắt đầu thao tác kỹ thuật.
- **Infrastructure ready:** node, database, network đã chạy.
- **Service technically reachable:** health check cơ bản thành công.
- **Service safe and usable:** thao tác nghiệp vụ đúng quyền, đúng dữ liệu được xác nhận.
- **Backlog fully caught up:** job/event/reconciliation hội tụ; mốc này có thể muộn hơn RTO nếu contract cho phép trạng thái degraded có kiểm soát.

Cần ghi rõ mốc **kết thúc RTO** nào là mục tiêu và những chức năng chưa hồi phục phải được thông báo ra sao.

## 3. Những chỉ số dễ bị nhầm

| Chỉ số | Ý nghĩa | Có thể đo gì? | Không thay thế được |
|---|---|---|---|
| **RPO** | Mức mất dữ liệu tối đa có thể chấp nhận theo thời gian. | Latest verified consistent recovery point đối với fault. | RTO, số lượng record lỗi. |
| **RTO** | Thời gian tối đa phục hồi khả năng phục vụ đã định. | Từ downtime tới verified usable service. | Mức dữ liệu mất. |
| **Observed RPO / data gap** | Khoảng mất dữ liệu thực tế hoặc cận được chứng minh. | So commit log và recovered state. | Target RPO nếu chưa định nghĩa tính chất. |
| **Observed recovery time** | Thời gian thực tế cần để phục hồi. | Timeline incident và synthetic checks. | Target RTO trong mọi fault class. |
| **MTTR** | Trung bình thời gian sửa chữa/phục hồi theo quy ước đo. | Mean của một tập sự cố. | Giới hạn recovery cho từng sự cố. |
| **MTTD** | Thời gian trung bình phát hiện. | Fault onset tới detection. | RTO; detection thường là một phần RTO. |
| **SLO availability** | Phần trăm thời gian/yêu cầu đạt mục tiêu. | Successful requests/burn rate. | Recovery point integrity. |
| **Backup retention** | Giữ bản sao bao lâu. | Số ngày/lớp bản sao. | Tần suất backup, recoverability, RPO. |
| **Replication lag** | Độ trễ giữa source và replica. | Bytes/seconds/log progress. | Verified worst-case RPO nếu không có thêm điều kiện. |
| **Data durability** | Khả năng dữ liệu được ghi tồn tại qua lỗi theo contract. | Ack semantics, replication/quorum, checks. | RTO/khôi phục được ứng dụng. |
| **MTPD/MAO** | Mốc gián đoạn tối đa có thể chịu theo business impact analysis, trong khung sử dụng tương ứng. | Tác động kinh doanh theo thời gian. | RTO cần đặt an toàn hơn theo BIA. |

### 3.1. Backup mỗi giờ không bảo đảm RPO một giờ trong mọi tình huống

Nếu backup lúc 09:00, 10:00 và 11:00 nhưng snapshot 10:00 bị hỏng, bản 09:00 là điểm cuối dùng được. Nếu key mã hóa backup mất, không bản nào restore được dù có nhiều file. Nếu delete độc hại đã được sao chép sang cả backup online, cần bản bất biến/sạch trước thời điểm xâm nhập. **RPO thực đo trên bản có thể phục hồi và đáng tin, không trên lịch lý tưởng.**

### 3.2. Độ trễ replica thấp không đồng nghĩa RPO được bảo đảm

Lag được đo 2 giây lúc bình thường không loại trừ replication bị dừng 20 phút trước khi region hỏng. RPO cần xem **worst-case lag, acknowledgment semantics, monitoring, failure domain và kịch bản mất đồng thời**.

### 3.3. Trung bình tốt không thay tình huống đuôi

Một hệ thống MTTR 10 phút vẫn có thể trải qua một sự cố 4 giờ. RTO cần kiểm chứng theo các fault classes và mức độ đảm bảo đã công bố; không dùng average làm chứng cứ mọi incident sẽ dưới RTO.

## 4. Business impact analysis: ai quyết định RPO/RTO?

RPO/RTO không nên được chọn chỉ vì một cấu hình “dễ làm”. **Business impact analysis (BIA)** xác định hậu quả theo thời gian và dữ liệu bị mất để hình thành mức mục tiêu phù hợp.

Ví dụ những câu hỏi:

- Nếu mất 30 phút đơn hàng đã xác nhận, phải bồi hoàn/đối soát bằng cách nào?
- Nếu dashboard chậm 2 giờ nhưng transaction vẫn chính xác, ảnh hưởng kinh doanh là gì?
- Nếu người dùng không thể login trong 15 phút, có vi phạm nghĩa vụ dịch vụ nào?
- Nếu mất một record approval, có thể vẫn hợp lệ để thực hiện lệnh thanh toán không?
- Nếu logs phục hồi nhưng audit lịch sử bị thiếu, có vi phạm quy trình kiểm toán/pháp lý không?
- Nếu tenant lớn có yêu cầu contract cao hơn, có thể **thực sự tách fault domain** và đạt khác biệt đó không?

### 4.1. Ví dụ phân tầng mục tiêu, không phải số liệu chuẩn

| Phần hệ thống | RPO minh họa | RTO minh họa | Lý do / lưu ý |
|---|---:|---:|---|
| **Payment ledger đã xác nhận** | Gần 0 hoặc 0 theo failure model được duyệt. | 30 phút. | Mất transaction đã acknowledge là rất nghiêm trọng; external provider vẫn phải reconcile. |
| **Account/permission changes** | 1 phút. | 30 phút. | Stale role có thể gây quyền sai; bảo vệ revoke semantics. |
| **Order state** | 5 phút. | 60 phút. | Có event/outbox để đối soát và phục hồi. |
| **Document metadata/version** | 5 phút. | 2 giờ. | Phải khớp object versions và quyền. |
| **Analytics aggregate tái tạo được** | 24 giờ. | 8 giờ. | Có thể rebuild từ nguồn authoritative. |
| **Notification queue** | 15 phút. | 4 giờ. | Có TTL/duplicate guard; không gửi nhầm/trùng ngoài policy. |
| **Public static docs** | 24 giờ. | 2 giờ. | Có CDN/source kiểm soát phiên bản. |

**Tất cả là giả định để học cách phân tích**, không phải cam kết hoặc khuyến nghị mặc định cho mọi doanh nghiệp. RPO “0” phải mô tả rõ loại sự cố và **acknowledged data** nào không được mất; với một số hệ thống đồng bộ toàn cầu, mục tiêu này đòi tradeoff availability và latency đáng kể.

### 4.2. Business owner và technical owner cùng chịu trách nhiệm

Business owner xác định hậu quả chấp nhận được; Security/Privacy xác định điều không được đánh đổi về integrity/confidentiality; Engineering/SRE/Database/Platform xác định khả năng kỹ thuật và chi phí để đạt; Compliance/Legal có thể xác định nghĩa vụ riêng theo dữ liệu/vùng.

### 4.3. Không “cải thiện” RTO bằng cách bỏ kiểm soát

Không thể hợp lệ tuyên bố RTO tốt nếu hệ thống chỉ trở lại bằng cách tắt MFA, chấp nhận mọi certificate, bỏ authorization hoặc trả kết quả sai tenant. Recovery phải đáp ứng **ngưỡng phục vụ an toàn**, không chỉ availability bề mặt.

## 5. RPO/RTO theo operation và loại dữ liệu, không chỉ toàn sản phẩm

Một product có nhiều **recovery units**. API login, payment, document export và analytics không có cùng nhu cầu.

### 5.1. Thứ phải phân loại

- **Authoritative transactional state:** balances, orders, approvals, permissions, payment IDs.
- **Rebuildable derived state:** search index, cache, aggregates, recommendation features.
- **Asynchronous in-flight state:** job registry, outbox, broker offsets, leases, DLQ.
- **External side effects:** provider charge/refund/shipment, email, webhook deliveries.
- **Security-critical metadata:** encryption keys, identity trust anchors, IAM policies, audit and revocation state.
- **Large immutable objects:** documents, media, backups, signed revisions.
- **Configuration/control plane:** deployment artifacts, secrets, DNS, routing, schema migrations.

### 5.2. Recovery unit khác failure domain

Một database chung có thể chứa payment ledger và analytics metadata; hai nhóm dữ liệu có mục tiêu khác nhau nhưng cùng failure domain. Nếu business yêu cầu payment RPO gần 0 trong khi analytics có thể mất 24 giờ, có thể cần **kiến trúc storage/replication/recovery khác biệt** thay vì coi chung DB snapshot là giải pháp.

### 5.3. “Rebuildable” vẫn cần giới hạn và quyền

Search index có thể rebuild nhưng cần nguồn authoritative, process CPU/bandwidth và thời gian build. Khi rebuild, không mở quyền để worker đọc dữ liệu tenant khác hoặc ghi index public. RPO của search index có thể nới nếu việc query stale không gây lộ/revoked data; nếu index chứa quyền hoặc dữ liệu nhạy cảm, nó không còn đơn giản là dữ liệu cache vô hại.

## 6. Phân tích dependency quyết định RTO

Recovery time của một user journey phụ thuộc các thành phần **cần để phục vụ được**, không chỉ một database.

~~~mermaid
flowchart TD
    A["Declare incident / identify fault"]
    B["Restore network, DNS, ingress"]
    C["Verify identity, IAM, certificate trust"]
    D["Restore KMS/secret access"]
    E["Restore DB + transaction state"]
    F["Restore app/workload deployment"]
    G["Replay outbox/events safely"]
    H["Reconcile external provider outcomes"]
    I["Validate tenant, authz, data integrity"]
    J["Cut over traffic + verify user good path"]
    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G
    G --> H
    H --> I
    I --> J
~~~

Sơ đồ mô tả **một thứ tự logic minh họa**, không phải mọi bước buộc chạy tuần tự. Một số khôi phục có thể song song; một số dependency tạo **critical path** bắt buộc: nếu backup đã mã hóa nhưng KMS key chưa phục hồi, database restore không hoàn tất về nghĩa nghiệp vụ.

### 6.1. Mô hình thời gian

Một cách phân rã để điều tra:

\[
T_{\mathrm{recovery}} =
T_{\mathrm{detect}} +
T_{\mathrm{decide}} +
T_{\mathrm{provision}} +
T_{\mathrm{restore}} +
T_{\mathrm{reconcile}} +
T_{\mathrm{validate}} +
T_{\mathrm{cutover}}.
\]

Đây là cách cộng **các giai đoạn theo critical path giả định không chồng lấp**. Trong hệ thống thực, nhiều bước song song nên không được cộng máy móc. **Mốc bắt đầu RTO vẫn là lúc khả năng phục vụ bị gián đoạn**, không mặc định là lúc incident được declare.

### 6.2. Dependency có thể phục hồi nhưng product chưa

- DB healthy nhưng IdP/KMS unavailable: không xác thực/decrypt được.
- App pods ready nhưng broker backlog hoặc outbox lỗi: job chưa thể hoàn thành.
- Object storage ready nhưng quyền signed URL sai: dữ liệu không thể tải an toàn.
- Region B reachable nhưng tenant/account mapping sai: nguy cơ cross-tenant.
- Health check 200 nhưng provider UNKNOWN_OUTCOME chưa được đối soát: có thể chưa an toàn để mở ghi mới cho một operation class.

### 6.3. Một số functionality có thể về trước

Ví dụ trang công khai và trạng thái read-only có thể được mở khi transaction API còn bị chặn. **Partial recovery** có thể có ích nếu xác định rõ các trạng thái DEGRADED/READ_ONLY và không trình bày sai là toàn hệ thống đã khôi phục.

## 7. RPO qua backup, snapshot và point-in-time recovery

### 7.1. Full, incremental, differential và log-based

- **Full backup:** bản sao đủ dữ liệu tại một thời điểm nhất quán theo công nghệ.
- **Incremental:** chứa thay đổi kể từ mốc phù hợp; restore cần chuỗi hợp lệ.
- **Differential:** chứa thay đổi so với full backup theo semantics của sản phẩm.
- **Snapshot:** ảnh trạng thái storage/database, cần xem application-consistent hay chỉ crash-consistent.
- **WAL/redo/binlog/archive:** log ghi thay đổi có thể dùng để **point-in-time recovery (PITR)** khi được capture và giữ nhất quán.

Tên kỹ thuật không tự quyết định RPO. Chúng có các tiền đề về consistency, retention, write ordering, encryption, version và **khả năng replay**.

### 7.2. Ví dụ PITR

~~~text
Full backup consistent point:       01:00
Archived transaction logs through:  10:14:30
Incident begins:                    10:15:00

Nếu backup + toàn bộ log chain hợp lệ, không hỏng
và có thể replay đến 10:14:30,
thì khoảng dữ liệu trước sự cố có nguy cơ mất là ~30 giây.

Nhưng nếu object store log archive hoặc decryption key lỗi:
  recovery point dùng được có thể cũ hơn nhiều.

Đừng suy ra còn đúng 30 giây khi chưa thử restore và verify.
~~~

### 7.3. Crash-consistent không đồng nghĩa application-consistent

Snapshot một volume chứa DB đang ghi có thể cần DB recovery logic, WAL và ràng buộc flush. Snapshot của **nhiều volume/services tại các thời điểm khác nhau** có thể tạo business state không nhất quán. Cần quy trình coordinated snapshot, backup technology phù hợp hoặc replay/reconciliation theo operation ID.

### 7.4. PITR không tự phát hiện trạng thái sạch

Nếu attacker thay dữ liệu lúc 09:00 mà phát hiện lúc 10:15, restore tới 10:14 vẫn giữ dữ liệu đã bị sửa. Cần **xác định mốc last known good**, forensic evidence và backup bất biến; có khi phải chấp nhận RPO thực xa hơn để ưu tiên integrity.

### 7.5. Lịch backup phải theo worst gap

Một job “mỗi 15 phút” không bảo đảm backup hoàn tất mỗi 15 phút. Cần monitor **age of last verified restorable point**, backup job duration, gap, archive lag, integrity errors và khả năng khôi phục trong RTO.

## 8. Replication và failover: tradeoff RPO–latency–availability

### 8.1. Asynchronous replication

Primary xác nhận commit trước khi remote replica nhận đầy đủ dữ liệu. Lợi ích là độ trễ ghi thường thấp hơn synchronous cross-region; đánh đổi là **replica có thể thiếu acknowledged writes khi primary chết**.

### 8.2. Synchronous replication

Trong mô hình phù hợp, commit được xác nhận sau khi dữ liệu đạt điều kiện durability trên đủ các replicas/quorum. Điều này có thể giảm hoặc loại bỏ mất acknowledged writes **đối với failure domain được giả định**, nhưng tăng latency và có thể làm writes ngừng nếu không đủ quorum hoặc network partition.

**Không mặc định mọi cài đặt gắn nhãn synchronous đều bảo đảm RPO=0 trước mọi thiên tai, corruption, thao tác admin hay mất cả quorum**. Phải biết write acknowledgment, fsync/storage durability, quorum placement và failure model.

### 8.3. So sánh kiến trúc

| Phương án | RPO có thể đạt theo điều kiện | RTO có thể đạt theo điều kiện | Tradeoff chính |
|---|---|---|---|
| **Backup định kỳ tại một vùng** | Phụ thuộc last restorable backup. | Cần provision và restore có thể lâu. | Đơn giản/chi phí thấp hơn, mất dữ liệu và downtime nhiều hơn. |
| **Backup + continuous log archive/PITR** | Có thể nhỏ nếu log archive bền/sạch. | Restore và replay log có thể tốn thời gian. | Cần quản trị chuỗi log/key/retention. |
| **Async replica cross-AZ/region** | Có window mất acknowledged writes. | Promote/failover có thể nhanh nếu orchestrated. | Lag và split-brain/fencing. |
| **Sync/quorum replica** | Có thể bảo vệ acknowledged writes với fault model đã định. | Failover cần quorum và kiểm chứng. | Latency cao hơn, write availability dưới partition thấp hơn. |
| **Active-active/multi-writer** | Phụ thuộc conflict model và commit semantics. | Có thể chuyển read nhanh. | Conflict resolution, ordering, ownership và integrity phức tạp. |
| **Immutable offline/cross-account backups** | Phụ thuộc bản sạch được giữ gần nhất. | Thường cần restore/verification tốn thời gian. | Chống logical corruption/ransomware tốt hơn trong phạm vi kiểm soát. |

### 8.4. Replication không thay backup

Một lệnh DELETE sai, ransomware có credential DB hoặc corruption application có thể **sao chép ngay** sang replica. Backup độc lập/bất biến với quyền tách biệt giúp có cơ hội quay về trạng thái sạch, dù có thể tăng RTO/RPO thực tế.

### 8.5. Chọn single writer hay multi-writer

Một region secondary có thể nhận traffic read nhưng không nên tự cho phép writes nếu authoritative primary và fencing chưa được xác lập. Two-writer split-brain có thể tạo duplicate IDs, mất authorization updates hoặc ghi đè transaction. RTO nhanh không biện hộ cho state không hợp lệ.

## 9. RPO nhìn từ phía người dùng: acknowledged work không được biến mất tùy ý

Một API trả 201 Created hoặc 202 Accepted có thể tạo **cam kết nghiệp vụ** rằng yêu cầu đã được ghi nhận. Nếu hệ thống trả thành công trước khi dữ liệu/operation record được ghi bền theo hợp đồng, khi process chết request có thể “biến mất”.

### 9.1. Phân biệt receive, validate, accept và commit

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Order API
    participant DB as Authoritative DB
    participant O as Transactional outbox
    participant Q as Broker
    U->>A: POST order, idempotency-key=op-42
    A->>A: Verify actor, tenant, domain invariants
    A->>DB: Persist order with stable operation ID
    DB->>O: Persist event in same transaction
    DB-->>A: Durable commit acknowledged
    A-->>U: 201 / accepted reference
    O->>Q: Publish event asynchronously, retried safely
~~~

Đây là sơ đồ hợp đồng minh họa. Nếu dữ liệu được ack khi chưa durable, **đừng tuyên bố RPO không mất acknowledged orders**. Nếu DB commit rồi response mất, phía client thấy lỗi nhưng operation có thể đã tồn tại; idempotency lookup cần phân biệt điều này khi retry.

### 9.2. RPO bằng thời gian chưa nói hết mức độ quan trọng

Hai phút mất telemetry khác hai phút mất banking ledger. Gắn RPO với **data criticality, acknowledged semantics, recovery/replay source, legal obligations và cost của việc phục hồi bằng tay**. Đối với giao dịch nhạy cảm, có thể đặt thêm invariant: “không có acknowledged ledger entry bị mất trong failure model X”.

### 9.3. Đơn hàng từ hệ thống ngoài

Một nguồn đối tác có thể tiếp tục gửi webhook trong lúc region chính mất. Khi khôi phục, cần rà partner events đã **được provider chấp nhận/ghi nhận** so với nội bộ; không chỉ restore database mà bỏ các side effects xảy ra ở bên ngoài.

## 10. RTO nhìn từ người dùng: định nghĩa mức “đã phục hồi”

Không có một mốc phục hồi duy nhất cho mọi sản phẩm.

### 10.1. Recovery readiness nhiều tầng

| Tầng | Ví dụ check | Vì sao chưa đủ nếu đứng riêng |
|---|---|---|
| **Infrastructure ready** | Node/DB pod running, health endpoint live. | Business dependencies có thể thiếu. |
| **Identity ready** | Valid user và workload có thể xác thực an toàn. | Chưa chứng minh policy/tenant/resource đúng. |
| **Data ready** | DB consistent, keys truy cập, schema phù hợp. | Chưa chứng minh job và provider ledger. |
| **Application ready** | Request/good path thành công. | Có thể chỉ một tenant hoặc read-only. |
| **Security ready** | Authz, audit, KMS, TLS, tenant isolation test PASS. | Chưa biết backlog/unknown outcomes. |
| **Business usable** | Những operation cam kết có thể thực thi và trạng thái chính xác. | Cần định nghĩa degraded allowances và SLA. |

### 10.2. Synthetic transaction không được là đường bypass

Một health probe dùng token admin đặc biệt và bỏ policy có thể trả 200 dù user bình thường không thể login. Nên có **synthetic good paths bằng principal ít quyền**, đúng tenant, với fixture và quyền được kiểm soát; đồng thời kiểm tra negative path sai tenant để phát hiện fail-open.

### 10.3. Recovery trong chế độ degraded có điều kiện

Nếu payment reads đã được xác minh nhưng refund writes còn bị chặn do UNKNOWN provider outcomes, có thể công bố **read-only recovery** với mốc cụ thể, còn RTO của refund writes chưa đạt. Không gộp nhiều operation classes vào một con số nếu không có định nghĩa.

## 11. RPO/RTO cho kiến trúc event-driven và outbox

Một event-driven workflow gồm database, outbox, dispatcher, broker, consumer, DLQ và provider. Restore một thành phần ở timestamp khác nhau dễ tạo **lỗ hổng hoặc duplicate**.

### 11.1. Event lag không phải mất dữ liệu nếu nguồn bền còn đầy đủ

Broker offline 30 phút nhưng approved jobs và outbox events vẫn lưu bền, các events có thể được replay sau khi hồi phục. Đây có thể là **độ trễ xử lý**, không phải **mất authoritative state**, miễn là hợp đồng 202 và outbox durability đúng. Nhưng RTO của khả năng tạo báo cáo vẫn có thể bị ảnh hưởng.

### 11.2. Queue retention và RPO

Nếu broker retention 1 ngày nhưng khôi phục mất 2 ngày, một số events có thể bị loại trước khi consumer nhận. Nếu nguồn event/operation có thể rebuild từ DB authoritative, khả năng phục hồi có thể vẫn còn. Nếu broker là nguồn duy nhất và messages bị mất, RPO có thể tồi hơn tưởng tượng. **Nguồn nào được coi là authoritative phải được ghi rõ**.

### 11.3. Restore ordering

~~~text
T0: Job J được commit trong DB + outbox.
T1: Dispatcher publish event J.
T2: Worker xử lý J, ghi external effect.
T3: Backup DB chụp trước T2.
T4: Region chết, DB restore về T1.
T5: Event J được replay.

Nếu job ledger quên side effect ở T2:
  Worker có thể gọi provider lần hai nếu thiếu idempotency/reconcile.
~~~

Vì thế RPO của **DB** không tự bảo đảm RPO và integrity của **toàn workflow**. Cần operation ID ổn định, idempotent consumers, external provider lookup và state reconciliation.

### 11.4. Outbox không giải bài toán exactly-once

Outbox giúp giảm khoảng trống giữa transaction và event publication; dispatcher có thể publish lại và consumer có thể nhận nhiều lần. Sau restore, **duplicate handling và state/version guards** trở nên quan trọng hơn bình thường.

## 12. Recovery consistency trong hệ thống nhiều data store

Một SaaS có thể có primary DB, object storage, cache, search index và analytics warehouse. Chúng có thể được snapshot ở thời điểm khác nhau.

### 12.1. Cross-system consistency

Ví dụ:

- DB metadata ghi documentRevision=12 và object key v12.
- Object storage restore chỉ còn v11.
- Search index vẫn trả snippet từ v12.
- Cache authorization còn ALLOW cho user vừa bị revoke.
- Audit sink có event finalize v12 nhưng DB chưa có.

**Từng dependency có thể healthy nhưng hệ thống trả sai dữ liệu.**

### 12.2. Recovery graph với causal ordering

~~~mermaid
flowchart TD
    KEY["Recover identity/trust/KMS"]
    DB["Restore authoritative DB"]
    OBJ["Verify object versions and content digest"]
    JOB["Rebuild/reconcile job and outbox states"]
    EVT["Replay events with idempotency"]
    SEARCH["Rebuild derived indexes/caches"]
    PEP["Recheck authorization and tenant boundaries"]
    OPEN["Controlled traffic cutover"]
    KEY --> DB
    DB --> OBJ
    DB --> JOB
    JOB --> EVT
    OBJ --> PEP
    EVT --> SEARCH
    SEARCH --> PEP
    PEP --> OPEN
~~~

Một số bước chạy song song được; điều quan trọng là **business invariants** tại các điểm mở traffic. Nếu index chỉ phục vụ read được định nghĩa eventual-consistent, có thể cho phép rebuild sau; nếu index dùng cho authorization hoặc tìm tài liệu riêng tư, cần kiểm soát chặt hơn.

### 12.3. Recovery manifest

~~~json
{
  "recoveryRunId": "dr-exercise-184",
  "target": {
    "region": "recovery-region",
    "environment": "isolated-dr"
  },
  "dataPoints": {
    "database": {
      "consistentCheckpointRef": "db-checkpoint-7302",
      "verifiedAt": "example-timestamp"
    },
    "objects": {
      "manifestRef": "object-manifest-12",
      "integrityVerified": true
    },
    "outbox": {
      "replayStartSeq": 71289
    }
  },
  "checksRequired": [
    "identity",
    "tenant-isolation",
    "ledger-reconciliation",
    "authorized-good-path",
    "audit-integrity"
  ]
}
~~~

Đây là mẫu minh họa, không phải định dạng chuẩn. Một manifest phải được tạo và bảo vệ bởi **nguồn có thẩm quyền**; người có quyền đổi manifest/checkpoint cần được review/audit. Đừng dùng trường integrityVerified=true tự khai làm bằng chứng khi không có signed hash/result gắn với artifact.

## 13. Ransomware, xóa nhầm và logical corruption

RPO/RTO sau mất region khác xa sau ransomware hoặc insider xóa dữ liệu.

### 13.1. “Latest replica” có thể là lựa chọn nguy hiểm

Nếu attacker có quyền DB và mã hóa/đổi bảng dữ liệu, replica đồng bộ sẽ sao chép thay đổi đó. Restore về bản mới nhất có thể phục hồi **dữ liệu đã hỏng**. Cần xác định **last known good point** và phân tích thời điểm xâm nhập/ô nhiễm.

### 13.2. Các lớp bảo vệ cyber recovery

- **Backups bất biến** theo cơ chế nền tảng và chính sách retention.
- **Tách tài khoản/quyền quản trị backup** khỏi tài khoản workload/DB production.
- **Bản offline/air-gapped khi cần** với quy trình offline rõ.
- **Mã hóa và quản lý khóa phục hồi độc lập tương đối**, sao lưu metadata key/rotation.
- **Audit protected và detection** để xác định mốc bị xâm nhập.
- **Restore vào môi trường cô lập**, không nối ngay vào production trust domain.
- **Quét, kiểm tra cấu hình, artifact integrity và rotate compromised credentials** trước cutover.
- **Kiểm chứng logic nghiệp vụ**, không chỉ file checksum.

### 13.3. Hai loại thời gian khác nhau

- **Operational recovery:** khôi phục sau máy chủ/region hỏng.
- **Cyber recovery:** xác định điểm sạch, ngăn tái xâm nhập, phục hồi khóa/trust, kiểm tra dữ liệu và ứng dụng.

Không dùng một RTO nhanh cho failover AZ để tuyên bố ransomware RTO tương đương. **Fault class phải xuất hiện trong mục tiêu và bài test**.

### 13.4. Backup không bất biến nếu attacker có quyền xóa

Object versioning, immutable retention, backup vault lock hoặc cross-account copy phải được cấu hình và test quyền **ai có thể đổi policy, xóa version, delete KMS key và giảm retention**. Một admin role production có thể phá khả năng phục hồi nếu quyền quản trị không được tách.

## 14. Recovery của key, identity và policy

Database backups có thể nguyên vẹn nhưng không thể giải mã vì KMS bị mất hoặc policy/IAM đã bị phá. Recovery plan phải xem **secrets, trust roots, certificates, policy versions và workload identities** như dependency.

### 14.1. Key lifecycle và DR

- Key encryption/decryption nào cần để restore bản backup?
- Có cơ chế multi-region/replica key **theo chức năng thực của KMS** không?
- Có backup/escrow key theo policy, với người giữ quyền riêng không?
- Key version cũ còn cần cho bản backup retention nào?
- Có nguy cơ crypto-shredding ngoài ý muốn khi key bị xóa?
- Nếu cần revoke key đã lộ, bản backup sạch sẽ được restore/rotate thế nào?
- Metadata key và key policy có thể bị khôi phục nhầm phiên bản không?

### 14.2. Identity và emergency access

Một break-glass principal có thể cần khi IdP/federation outage, nhưng phải là **tài khoản/credential được chuẩn bị trước, scope tối thiểu, MFA/dual control theo policy, hạn thời gian và audit độc lập**. Không tạo tài khoản admin vô danh hoặc bỏ authentication ở phút cuối.

### 14.3. Policy drift

Khôi phục ứng dụng version cũ với authorization policy mới, hoặc IAM role cũ với DB schema mới, có thể tạo bypass. Recovery artifact cần biết **ứng dụng, schema, policy, trust configuration và approved deployment versions** tương thích nhau ra sao.

### 14.4. Test negative paths sau restore

Một user không thuộc tenant B phải không đọc được file B; service staging không được decrypt production data; operator recovery không được thay roles/keys ngoài permission. **Có thể phục hồi nhưng sai quyền không phải mục tiêu phục hồi thành công.**

## 15. Multi-region DR và giới hạn của kiến trúc dự phòng

### 15.1. Active-passive / warm standby

Một secondary region được chuẩn bị hạ tầng, cập nhật dữ liệu theo chính sách, chờ kích hoạt. RTO thường phụ thuộc detection, decision, promotion, credentials, DNS/traffic cutover và checks. RPO phụ thuộc replication/backup và điểm nhất quán.

### 15.2. Active-active

Nhiều region có thể phục vụ một số operation đồng thời, giảm thời gian chuyển traffic nhưng làm conflict resolution, data ownership và consistency phức tạp. **Active-active không mặc nhiên đạt RPO=0** nếu mỗi region ack local writes mà chưa đồng bộ hoặc nếu có trường hợp cùng sửa resource.

### 15.3. Fencing và single-writer

Nếu primary cũ “sống lại” sau partition, không để cả hai vùng cùng ghi business state authoritative. Một fencing token/epoch, leader lease hoặc write authority phải được **enforce tại storage/ledger** và kiểm chứng trong thử nghiệm.

### 15.4. Ràng buộc dữ liệu theo khu vực

Secondary region có thể khác chính sách data residency, merchant account, KMS key scope hoặc quyền của vendor. Không chuyển dữ liệu cá nhân sang vùng không được phép chỉ để giảm RTO. BIA và ADR phải kết hợp **legal/privacy/tenant requirements** với mục tiêu recovery.

### 15.5. Chi phí và độ phức tạp

Warm standby, synchronous multi-region commit và active-active đều có chi phí hạ tầng, độ trễ, tải replication, test và vận hành cao hơn. Quyết định phù hợp cần được lựa chọn theo tác động nghiệp vụ, không chỉ tham vọng “zero downtime” trong tài liệu.

## 16. Fail secure khi recovery: ưu tiên dữ liệu đúng hơn traffic sớm

Một kiến trúc phục hồi nhanh nhưng không chứng minh **identity, authorization, confidentiality và integrity** có thể làm hậu quả lớn hơn outage ban đầu.

### 16.1. Những fallback cần chặn

| Dependency phục hồi chưa xong | Fallback nguy hiểm | Hành vi fail-secure |
|---|---|---|
| **IdP/issuer trust** | Tin bất kỳ userId header. | Chỉ xác thực theo credential/issuer còn hợp lệ và chính sách đã duyệt. |
| **PDP/authorization** | Default ALLOW để login/download nhanh. | Không protected action khi không có quyết định quyền hợp lệ. |
| **KMS/decryption** | Lưu/đọc plaintext hoặc hard-coded key. | Dừng operation cần key, phục hồi key theo runbook. |
| **Database authoritative** | Dùng read replica stale để ghi ledger. | Chặn writes tới khi authoritative state/fencing xác minh. |
| **Cache** | Dùng global cached ALLOW không có tenant scope. | Recheck freshness và policy, deny khi không đủ điều kiện. |
| **Audit** | Bỏ audit cho thao tác admin/refund. | Durable evidence hoặc ngừng protected transition theo policy. |
| **Object storage** | Public bucket/direct URL thay download broker. | Giữ private object, chỉ mở đường được cấp quyền. |
| **Payment provider** | Mọi UNKNOWN được coi là FAILED để retry. | Reconciliation và stable operation ID. |
| **TLS/PKI** | Bỏ certificate verification. | Chặn kết nối cho tới khi trust được phục hồi. |
| **Control plane/IAM** | Cấp DB/KMS admin chung cho mọi worker. | Break-glass được duyệt, giới hạn thời gian, audit/revoke sau dùng. |

### 16.2. Kênh khôi phục là bề mặt tấn công riêng

Recovery dashboard, restore job, break-glass account và runbook có thể sửa dữ liệu, đổi routing, đọc backups và cấp key. Đó là **high-privilege control plane** và cần protected access, approval, separation of duties, rate limits, logs, tamper evidence và revocation.

### 16.3. Recovery không được làm mất sự phân tách tenant

Một bản sao backup full-database trong môi trường staging có thể phơi dữ liệu mọi tenant cho developer; tránh làm thế trừ khi có quy trình phê duyệt, cô lập và kiểm soát. Dùng synthetic data hoặc de-identified fixtures cho game day khi có thể.

## 17. Ước tính RTO theo khối lượng dữ liệu và tốc độ khôi phục

Một chiến lược backup có thể đáp ứng RPO trên lý thuyết nhưng không đáp ứng RTO nếu restore/replay quá lâu. Không thể chọn snapshot dung lượng nhiều terabyte và giả định sẽ khôi phục trong vài phút nếu chưa đo.

### 17.1. Mô hình thời gian đơn giản

Giả sử dữ liệu cần restore có kích thước \(S\) và throughput hiệu dụng sau giải mã, kiểm tra và ghi storage là \(V\). Một cận dưới lý tưởng của riêng công đoạn truyền/restore là:

\[
T_{\mathrm{data}} \ge \frac{S}{V}.
\]

Ví dụ một tập dữ liệu 2 TB và throughput đo được 400 MB/s cần **khoảng 1,4 giờ chỉ cho bước chuyển dữ liệu** nếu quy ước 2 TB theo số thập phân. Thực tế còn overhead snapshot preparation, API limits, decompression, index rebuild, WAL replay, schema validation, KMS calls, network và concurrency; do vậy kết quả **không phải cam kết**.

### 17.2. RTO budget nhiều công đoạn

~~~text
RTO mục tiêu của order writes: 90 phút (ví dụ).
  Phát hiện + quyết định:        tối đa 10 phút
  Provision + key/identity:     tối đa 15 phút
  DB restore/recovery:          tối đa 35 phút
  Event reconciliation:         tối đa 15 phút
  Validation + traffic cutover: tối đa 15 phút

Đây là budget minh họa; nếu các giai đoạn song song,
critical-path analysis phải thay phép cộng đơn giản.

RPO mục tiêu vẫn cần tính riêng trên latest consistent point.
~~~

### 17.3. Tăng tốc có thể tác động integrity

Song song hóa restore/replay phải giữ **ordering, idempotency, transactional boundaries và per-tenant isolation**. Nếu chia event processing theo partitions, cần biết event nào có causal dependency; tăng concurrency mà không xét business invariants có thể làm dữ liệu sai dù RTO thấp.

### 17.4. Đừng quên validation và rollback

Nếu chuyển traffic trước khi xác minh dữ liệu, kết nối hoặc IAM, thời gian “cải thiện” chỉ là đổi từ outage sang sự cố rò rỉ hoặc corruption. RTO budget nên dành phần cho **security validation và controlled rollback**.

## 18. Thiết kế chương trình backup để RPO có thể kiểm chứng

Một hệ thống backup tốt cần **khả năng hoàn nguyên**, không chỉ “backup job SUCCESS”.

### 18.1. Những yếu tố cần thiết

| Thành phần | Câu hỏi review |
|---|---|
| **Schedule / triggers** | Tần suất và độ trễ backup có phù hợp mục tiêu? |
| **Snapshot consistency** | Crash-consistent hay application-consistent; transaction logs đồng bộ ra sao? |
| **Log archive** | WAL/binlog có bị mất đoạn; retention đủ cho PITR? |
| **Durability** | Backup nằm trong failure domain nào, mất region có còn không? |
| **Encryption** | Key nào cần, có thể restore sau key rotation/region outage không? |
| **Access control** | Ai có thể đọc, xóa, giảm retention hoặc restore dữ liệu tenant? |
| **Immutability** | Workload/admin bị chiếm có thể sửa hoặc xóa backup không? |
| **Verification** | Checksum, manifest, restore validation và logical integrity tests? |
| **Restore speed** | Đã đo throughput/time trên data volume gần thực tế chưa? |
| **Retention** | Các lớp backup ngày/tuần/tháng và legal hold phù hợp? |
| **Delete/erasure** | Cách đáp ứng yêu cầu lưu giữ/xóa dữ liệu theo nghĩa vụ? |
| **Monitoring** | Alert khi last restorable point quá mục tiêu hoặc restore test lỗi? |

### 18.2. Không lưu key phục hồi cùng nơi và cùng quyền với dữ liệu

Nếu một credential của workload vừa xóa được database, vừa xóa backup và KMS key, attacker có thể phá đồng thời dữ liệu chính lẫn khả năng khôi phục. **Separation of duties và account isolation** cần được kiểm thử bằng IAM thực, không dựa vào sơ đồ.

### 18.3. Kiểm thử backup chain

Cần diễn tập restore từ **một full backup cũ hơn + incremental/log segments** và xác minh thứ tự, checksum, khóa, schema, dữ liệu và transaction IDs. Chỉ khôi phục snapshot mới nhất không đủ để chứng minh chuỗi PITR trong các trường hợp mất một bản incremental.

### 18.4. Diễn tập bằng dữ liệu giả nhưng topology tương đương

Ưu tiên sandbox/staging có dung lượng và dependency sát thực tế, synthetic sensitive data và tài khoản riêng. Nếu phải restore dữ liệu sản xuất để đo chính xác, cần phê duyệt, phạm vi cô lập, retention, encryption và quyền truy cập phù hợp; không tạo copy dữ liệu người dùng tại nơi developer đọc được chỉ vì tiện test.

## 19. Đo RPO thực tế bằng transaction watermark

RPO không nên được suy chỉ từ timestamp mà thiếu liên kết với committed events.

### 19.1. Watermark / LSN

Với database hỗ trợ log sequence number, commit sequence hoặc một watermark có nguồn tin cậy, có thể so:

- **Highest durable acknowledged commit trước sự cố** trong phạm vi được đo.
- **Highest verified recovered commit** trên môi trường khôi phục.
- **Các operation IDs bị thiếu** và loại dữ liệu của chúng.
- **Các commit rời rạc**: có thể thiếu transaction ở giữa dù thấy sequence cao.
- **Các external effects** có thể đã xảy ra nhưng registry chưa phản ánh.

~~~text
Source acknowledged operations trước fault:
  op-1001, op-1002, op-1003, op-1004, op-1005

Recovered authoritative DB:
  op-1001, op-1002, op-1003

Recovery point theo example watermark:
  op-1003

Candidate missing operations:
  op-1004, op-1005

Cần:
  kiểm tra operation scope, ack semantics, cross-service effects,
  không chỉ so maximum ID vì ID có thể không tăng theo commit order.
~~~

### 19.2. Timestamp chỉ hữu ích khi có ngữ nghĩa rõ

Không tin client eventTime hoặc timestamp do user tự khai làm mốc authoritative. Event time, processing time, DB commit time và backup completion time khác nhau. Có thể dùng **database transaction log/commit marker** hoặc nguồn đáng tin, cùng quy định clock skew/timezone.

### 19.3. Đo rủi ro mất dữ liệu theo loại

Một khoảng mất dữ liệu 30 giây có thể chứa 0 order vào ban đêm hoặc hàng nghìn orders giờ cao điểm. Cần ghi **mức độ mất thực tế theo record/operation/classification**, không chỉ duration. RPO theo thời gian là một chiều, còn business loss/reconciliation effort là chiều bổ sung.

## 20. Mẫu công cụ tính thời gian phục hồi và dữ liệu mất

Hàm dưới đây chỉ minh họa logic tính **mốc thời gian đã có nguồn xác minh**. Nó không chứng minh backup đã nhất quán hay operation nào bị mất.

~~~typescript
type RecoveryEvidence = Readonly<{
  incidentStartIso: string;
  lastVerifiedCheckpointIso: string;
  businessUsableAtIso: string;
  rpoTargetMs: number;
  rtoTargetMs: number;
}>;

type RecoveryMeasurement = Readonly<{
  potentialLossWindowMs: number;
  observedDowntimeMs: number;
  rpoWithinTarget: boolean;
  rtoWithinTarget: boolean;
}>;

function measureRecovery(e: RecoveryEvidence): RecoveryMeasurement {
  const incident = Date.parse(e.incidentStartIso);
  const checkpoint = Date.parse(e.lastVerifiedCheckpointIso);
  const usable = Date.parse(e.businessUsableAtIso);

  if (![incident, checkpoint, usable].every(Number.isFinite)) {
    throw new Error("INVALID_EVIDENCE_TIMESTAMP");
  }
  if (checkpoint > incident || usable < incident) {
    throw new Error("INVALID_RECOVERY_TIMELINE");
  }
  if (e.rpoTargetMs < 0 || e.rtoTargetMs < 0) {
    throw new Error("INVALID_RECOVERY_TARGET");
  }

  const potentialLossWindowMs = incident - checkpoint;
  const observedDowntimeMs = usable - incident;

  return {
    potentialLossWindowMs,
    observedDowntimeMs,
    rpoWithinTarget: potentialLossWindowMs <= e.rpoTargetMs,
    rtoWithinTarget: observedDowntimeMs <= e.rtoTargetMs
  };
}
~~~

### 20.1. Giới hạn quan trọng của mẫu

- Phải xác thực **timezone, đồng bộ clock, mốc gián đoạn thực và recovery checkpoint**.
- Nếu không có verified checkpoint, kết quả phải là **UNKNOWN/INCONCLUSIVE**, không mặc định dùng bản backup mang tên gần nhất.
- Nếu service degraded trong một phần khoảng thời gian, cần mốc start/end theo từng **capability** và thước đo availability theo contract.
- Nếu có nhiều writers/regions và acknowledged writes sau incidentStart, kết quả cần **commit-level reconciliation**, không chỉ hiệu timestamp.
- Target bằng 0 không chứng minh mọi fault class RPO=0 nếu không có kiểm tra acknowledged operations.
- Cần đo **business usability** qua test; không tự truyền time của pod READY làm bằng chứng.
- Giá trị dùng Date.parse trên máy khác có thể chịu ảnh hưởng chất lượng nguồn timestamp; không dùng cho quyết định cấp quyền.

### 20.2. Một kết quả RTO đạt không làm RPO đạt

Giả sử hệ thống phục hồi an toàn trong 20 phút nhưng checkpoint cuối trước sự cố 30 phút: với RTO mục tiêu 30 phút và RPO mục tiêu 5 phút, **RTO đạt, RPO không đạt**. Hệ thống cần báo hai kết quả riêng và kế hoạch cải tiến cụ thể.

## 21. Recovery của những trạng thái in-flight và external side effects

Một workflow đang thực hiện khi region hỏng có thể có nhiều trạng thái không đồng bộ:

- Database đã commit approved job nhưng event chưa publish.
- Event đã publish nhưng consumer chưa ack.
- Worker đã gọi payment provider nhưng chưa ghi result.
- Object staging đã được upload nhưng DB chưa mark COMPLETED.
- Một approval bị revoke sau checkpoint.
- Audit ghi thao tác mà business DB chưa có do chụp backup lệch thời gian.

### 21.1. Logical operation ID là liên kết khôi phục

Một operation ID ổn định qua retry/replay giúp xác định “đây là cùng yêu cầu” thay vì tạo yêu cầu mới. Với payment, cần cùng operation ID và provider idempotency/reference đủ tin, cùng reconciliation khi outcome unknown; với export, cần finalize theo job/version, tránh output trùng hoặc sai tenant.

### 21.2. Quy trình reconcile ví dụ

~~~mermaid
sequenceDiagram
    participant R as Recovery orchestrator
    participant J as Job/operation registry
    participant P as External provider
    participant O as Output storage
    participant A as Protected audit
    R->>J: List nonterminal operations at recovery point
    J-->>R: Operation IDs + tenant + status
    loop Per operation
      R->>P: Query verified external state when relevant
      P-->>R: Settled / not found / unknown
      R->>O: Check object finalization when relevant
      R->>J: Apply idempotent version-guarded transition
      R->>A: Append reconciliation evidence
    end
    R->>R: Validate totals and unresolved set
~~~

Query provider và thao tác reconcile cũng cần **authorization của workload**, merchant mapping, rate limits, stable IDs và audit; không dùng một recovery superuser có quyền sửa mọi tenant không kiểm soát.

### 21.3. UNKNOWN không phải FAILED

Sau restore, nếu không có bằng chứng một lệnh đã thất bại, đừng tự đặt FAILED rồi phát lệnh mới. Mất DB snapshot sau provider commit có thể tạo **tình huống double refund**. UNKNOWN_OUTCOME cần giữ đến khi có bằng chứng hoặc quy trình xử lý được phê duyệt.

### 21.4. Không đánh đồng eventual consistency với mất dữ liệu

Nếu registry/outbox authoritative còn event, broker backlog có thể chưa drain lúc user read status. Đây có thể là **processing lag**, không phải mất acknowledged data. Nhưng RTO của chức năng phụ thuộc consumer có thể chưa đạt; báo cáo phải tách hai tình huống.

## 22. Recovery security: bảo vệ control plane và bản sao

RPO/RTO thường khiến tổ chức đầu tư backup và failover, nhưng chúng cũng làm xuất hiện **nhiều bản sao dữ liệu và nhiều tài khoản đặc quyền**. Recovery phải được review như một hệ thống có trust boundaries riêng.

### 22.1. Các vai trò danh tính

| Role | Cần làm gì | Không nên mặc nhiên có quyền |
|---|---|---|
| **Incident commander** | Declare incident, approve escalation/cutover theo policy. | Đọc mọi plaintext backups hoặc KMS keys. |
| **Restore operator** | Trigger restore theo runbook và phạm vi. | Đổi IAM policy/backup retention tùy ý. |
| **Backup service** | Tạo/verify backup theo schedule. | Delete mọi backup không kiểm soát. |
| **Key recovery custodian** | Thực thi key recovery được phê duyệt. | Truy cập data tenant và audit xóa log. |
| **DB recovery workload** | Restore/verify schema, logs, snapshots. | Thay policy user hoặc sửa payment ledger tùy ý. |
| **Security reviewer** | Xác minh tenant isolation, credential/trust và audit. | Làm bypass permanent. |
| **App owner** | Chạy synthetic good/negative paths. | Khôi phục dữ liệu production vào staging không phép. |
| **Auditor** | Đọc bằng chứng run, timestamps, approvals, outcomes. | Sửa artifact đã ghi nhận. |

### 22.2. Các câu hỏi trust boundary

- Backup được tạo bởi **principal nào** và lưu ở **account/region nào**?
- Ai có thể xóa backup, key, manifest, retention hoặc đổi replication?
- Cơ chế break-glass có MFA/dual approval, logging và TTL được duyệt không?
- Traffic cutover có đòi xác minh certificate, service identity, audience và tenant metadata?
- Restore có đưa production PII vào môi trường test với IAM rộng không?
- Có tách audit evidence khỏi service bị recovery không?
- Sau incident, credential tạm có được revoke và key/trust được rotate theo policy không?

### 22.3. Fail secure trước khi cutover

Một checklist go/no-go phải chặn cutover nếu không xác minh được **nguồn dữ liệu, identity, tenant ownership, integrity critical records hoặc các controls bắt buộc**, dù deadline RTO đang đến gần. Cần ghi rõ decision/approval và truyền thông chính xác về việc chưa phục hồi, thay vì giả định lỗi bảo mật là một mức degraded chấp nhận được.

## 23. Multi-tenant và ưu tiên phục hồi

Trong SaaS, các tenant có thể có SLA hoặc quy định dữ liệu khác nhau. Một chiến lược DR chung có thể **không đủ** nếu tenant có yêu cầu ngặt hơn hoặc có dữ liệu không được chuyển vùng.

### 23.1. Tiering có nguồn chính sách

Tenant priority hoặc recovery tier phải lấy từ **contract/tenant registry**, không từ client header emergencyPriority=critical. Recovery operator không được tự gắn tài khoản của mình vào tier cao để chiếm toàn capacity.

### 23.2. Capacity reservation và fair recovery

Khi region B nhỏ hơn A, có thể chưa phục vụ toàn tải. Thiết kế admission theo transaction criticality, quota, fair queues và workload isolation. Không cho một export job lớn chiếm connection pool khiến payment/status paths không thể phục hồi.

### 23.3. Khôi phục thứ tự tenant và tình trạng starvation

Nếu chỉ ưu tiên top tier, tenant khác có thể bị chờ vô hạn. Cần minimum service guarantees, expected degraded functionality và escalation; công bố RTO theo tier một cách trung thực và kiểm thử fairness.

### 23.4. Isolation dữ liệu phục hồi

- Mỗi tenant sử dụng scope IAM/DB/objects đúng.
- Tenant A không được query/cấp presigned URL của B.
- Cache key và connection/session tenant context được reset sau restore.
- Encryption keys/merchant account/region constraints khớp tenant.
- Search indices không làm lộ dữ liệu của tenant khác khi rebuild.
- Audit và operator access phân vùng hoặc lọc theo policy.

## 24. Observability cho recovery point và recovery time

Không có số liệu, đội vận hành khó xác định hệ thống đang **gần mất khả năng đạt RPO** trước khi sự cố xảy ra.

### 24.1. Những metrics cần có

| Metric | Nội dung đo | Vì sao |
|---|---|---|
| **Last verified restorable checkpoint age** | Tuổi bản backup/log replay đã kiểm tra. | Không nhầm backup schedule với recoverability. |
| **Replica apply/commit lag** | Lag theo sequence/bytes/time. | Phát hiện rủi ro RPO của async replica. |
| **Backup job duration/errors** | Tỷ lệ và thời gian backup thành công. | Alert khi backlog hoặc lỗi chain. |
| **Log archive gaps** | Đoạn WAL/event chain bị thiếu. | PITR có thể không áp dụng được. |
| **Restore drill duration** | Provision, restore, replay, validate, cutover. | Tìm critical path của RTO. |
| **Failover decision/detection time** | Mốc incident bắt đầu, nhận biết, kích hoạt. | Detection là phần của downtime. |
| **Unresolved external operations** | COUNT/age of UNKNOWN_OUTCOME. | Không gây double-effect khi phục hồi. |
| **Pending outbox/DLQ age** | Accepted work chưa xử lý. | Phân biệt pending và loss. |
| **Tenant good-path success** | Authn/authz/read/write ở đúng tier. | Đo service usable thật. |
| **Protected negative-path checks** | Cross-tenant DENY, expired token, invalid issuer. | Phát hiện fail-open. |
| **KMS/identity dependencies** | Key access, certificate trust, policy availability. | Có dữ liệu nhưng không giải mã/ủy quyền được. |
| **Restore integrity checks** | Hashes, ledger reconciliation, object versions. | RTO không thể dựa vào health 200. |
| **Recovery capacity** | DB pool, worker slots, queue drain rate, retry rate. | Ngăn phục hồi thành sự cố lần hai. |
| **Missing telemetry** | Metric/audit pipeline không còn báo. | Dashboard trống không có nghĩa healthy. |

### 24.2. Alert trước khi vượt RPO

Nếu RPO target 5 phút, không nên chỉ cảnh báo sau khi latest restorable point đã trễ 30 phút. Đặt **warning/critical thresholds** theo mức sai lệch, khả năng phát hiện và thời gian hành động trước nguy cơ mất dữ liệu. Không khẳng định một alert tự làm RPO được bảo đảm.

### 24.3. Đừng gắn PII vào metrics

Không ghi raw tenant secrets, user emails, access tokens hay payment refs làm metric label để điều tra DR. Dùng references đã được giới hạn, audit store protected và retention theo chính sách.

## 25. Diễn tập DR: quy trình an toàn từng bước

Một game day hợp lệ cần được **ủy quyền, giới hạn blast radius và có đường quay lại**. Nên tăng cấp từ unit/integration tới staging isolated rồi mới xem xét production game day được phê duyệt.

### 25.1. Chuẩn bị

1. Chọn fault class: loss of AZ/region, DB corruption, loss of KMS, backup tampering, ransomware simulation.
2. Xác định capability và data classes cần bảo vệ.
3. Chốt RPO/RTO targets đã được business/security owner chấp thuận.
4. Vẽ dependency/recovery DAG và critical path.
5. Tạo synthetic dataset có **watermark và operation IDs**, có transaction/invariant đã biết.
6. Tạo backup, replica, snapshots và lưu evidence nguồn.
7. Xác minh permissions của restore operator và không lộ dữ liệu thật.
8. Chốt traffic scope, kill switch, stop conditions, monitoring.
9. Xác minh good path và negative-path security tests trước fault.
10. Đặt cách tính mốc bắt đầu/kết thúc downtime và checkpoint.

### 25.2. Thực hiện

1. Kích hoạt fault tại boundary được phép; ghi event timestamp và phạm vi thực tế.
2. Bảo vệ nguồn dữ liệu/backup khỏi thay đổi không kiểm soát.
3. Theo runbook xác định **điểm khôi phục phù hợp và sạch**.
4. Provision data/identity/key/network dependencies theo trust policy.
5. Restore dữ liệu, WAL/logs và object references vào môi trường cô lập.
6. Xác minh constraints, schema, key versions, tenant ownership và audit.
7. Replay outbox/events với idempotency, phiên bản và fencing.
8. Reconcile provider external outcomes và operation IDs.
9. Chạy synthetic good paths, negative paths và resource checks.
10. Go/no-go; chỉ cutover traffic khi vượt security/consistency gates.
11. Theo dõi recovery surge, stale leases, backlog và lag.
12. Thu hồi break-glass credentials và dọn fault rules sau thử nghiệm.

### 25.3. Kết luận

Ghi **actual observed RPO/data gaps**, **observed RTO theo capability**, rollback/recovery evidence, phần nào là mock vs real infrastructure, residual risks và owner/công việc phải sửa. Nếu fault không áp dụng hoặc không có verified checkpoint, báo **INCONCLUSIVE**, không báo PASS vì timer ngắn.

### 25.4. Các điều kiện dừng

- Bất kỳ truy cập sai tenant, authorization bypass hoặc plaintext fallback.
- Mất khả năng quan sát protected side effects/audit.
- Fault vượt scope/region/tenant đã duyệt.
- Backup/delete/restore tác động dữ liệu thật ngoài phép thử.
- Bắt đầu split-brain hoặc hai writers cùng sửa ledger.
- Quota, retry, pool, CPU/IO vượt safety limits.
- Kill switch/rollback không còn hoạt động.
- Identity/KMS trust sai và không thể xác minh endpoint.
- Thí nghiệm đã vượt thời gian hoặc tác động cho phép.

## 26. Hai case study minh họa

### 26.1. Case A: Report export đa tenant

Tenant A/B dùng shared Report API, policy service, DB, broker, export workers, KMS và object storage. Recovery target minh họa:

| Capability | RPO ví dụ | RTO ví dụ | Điều bắt buộc |
|---|---:|---:|---|
| Approved job registry | 5 phút. | 60 phút. | Không mất job đã ack nếu contract không cho phép; cần outbox/reconciliation. |
| Report source data | 15 phút. | 2 giờ. | Tenant/owner không đổi trái phép; kiểm tra version. |
| Export worker throughput | Derived; không áp RPO dữ liệu một cách máy móc. | 3 giờ. | Giữ idempotency, lease/version và TTL. |
| Output objects | Theo source/job contract. | 3 giờ. | Không phát partial hoặc wrong-tenant file. |
| Download broker | Dữ liệu grant không được mất trái policy. | 60 phút. | Authn/authz và URL TTL đúng. |

Mục tiêu **chỉ để học cách phân tầng**, các số không phải SLA áp dụng thực.

**Sự cố:** Region A mất lúc 10:15, region B replica đến 10:12. Một approved export đã commit lúc 10:14 và response 202 đã gửi cho user; job chưa có ở region B.

**Rủi ro:** User tin job được chấp nhận nhưng sau failover job biến mất. Nếu nguồn khác có event/operation record bền, có thể replay; nếu không, đây là **vi phạm acknowledged-work contract** dù RPO tổng quan “3 phút” có thể nằm trong một mục tiêu dữ liệu 5 phút.

**Recovery an toàn:**

- Chứng minh checkpoint là usable và thống kê acknowledged operations bị thiếu.
- Quyết định data loss/replay/notification theo business policy; không âm thầm tạo lại job với owner khác.
- Đối chiếu file đã ghi ở object storage và trạng thái DB trước khi retry.
- Worker dùng scoped IAM và fencing; không ghi output của tenant A vào bucket/prefix B.
- Download API kiểm tra người tải và revoked membership theo policy, không dùng cached ALLOW vô hạn.
- Audit requester, executor, restored operation, final state và dữ liệu thiếu nếu có.

### 26.2. Case B: Payment refund với hai nguồn trạng thái

SaaS tenant A xử lý refund. Payment provider bên ngoài có ledger riêng; nội bộ giữ budget, approved operation, idempotency key và audit.

**Sự cố:** Worker gửi refund op-184 lúc 10:14:55. Provider xử lý, nhưng internal region chết trước khi ghi SETTLED. Backup nội bộ mới nhất được phục hồi tới 10:14:30, chưa có kết quả provider.

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> APPROVED: Verified approval
    APPROVED --> RESERVED: Atomic budget + operation ID
    RESERVED --> SENDING: Scoped worker and lease
    SENDING --> UNKNOWN: Response/ledger result missing
    UNKNOWN --> SETTLED: Verified provider reconciliation
    UNKNOWN --> FAILED: Verified no-effect
    RESERVED --> CANCELLED: Safe cancel before send
    SETTLED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

**Điều cần giữ:** Không tạo lệnh hoàn thứ hai vì database chưa ghi kết quả, không giải phóng budget chỉ vì timeout, không tin webhook merchant khác, không dùng key admin để “đối soát nhanh”.

**Recovery an toàn:**

1. Xác định operation ID từ durable request/audit/outbox và provider source.
2. Tra cứu provider status bằng credential scope merchant hợp lệ.
3. Kiểm tra amount/currency/payment/tenant/approval và idempotency contract.
4. Ghi kết quả nội bộ bằng state/version guard, không cập nhật ledger đôi.
5. Nếu provider chưa xác nhận trạng thái, giữ UNKNOWN và escalation.
6. Đo RPO cho nội bộ và **độ hoàn chỉnh của reconciliation** riêng, không tuyên bố chỉ restore DB là xong.

**Kết luận của case:** Hệ thống có thể thỏa RPO của database nhưng **không thỏa integrity của payment workflow** nếu không đối soát side effects xảy ra bên ngoài. RTO của chức năng refund writes chỉ kết thúc khi khả năng thực thi an toàn được xác nhận theo contract.

## 27. Thiết kế thí nghiệm RPO và RTO với fault matrix

Một fault test cho recovery không chỉ ngắt service. Cần xây **các thí nghiệm có mốc kiểm chứng**, chú ý dữ liệu và quyền.

### 27.1. Fault class matrix

| Class | Fault cần tạo | RPO evidence | RTO evidence |
|---|---|---|---|
| **Node outage** | Stop one instance; quorum còn. | Không thiếu acknowledged commits ngoài contract. | Healthy service/trust xác minh lại. |
| **AZ loss** | Fault scoped AZ, storage/network partition. | Replica/checkpoint cho failed AZ. | Promote/rebalance và good path. |
| **Region loss** | Region không nhận/sinh traffic. | Last remote durable point, lost IDs. | DNS/identity/KMS/DB/traffic cutover. |
| **Backup chain break** | Missing incremental/WAL segment. | Last usable checkpoint, explicit gap. | Restore/replay có thành công không. |
| **Logical corruption** | Corrupt test records và replicate. | Last known good point, data gap. | Clean restore + forensic validation. |
| **Ransomware simulation** | Test principal cố sửa/xóa backups. | Immutable version còn dùng được. | Isolated restore, keys, clean cutover. |
| **KMS outage** | Disable key access trong sandbox. | Backup may exist but not usable. | Recovered decrypt/verify, no bypass. |
| **IdP/PDP outage** | Identity/policy unavailable. | Rights/audit data consistency. | Protected good/negative paths. |
| **Broker partition** | Publish/ack lost, duplicate delivery. | Durable jobs/outbox reconciliation. | Queue drain + consumers safe. |
| **Provider response lost** | Commit then drop acknowledgment. | Internal vs provider operation mismatch. | UNKNOWN reconciled or guarded. |
| **Split-brain** | Two writers try to promote. | No conflicting authoritative writes. | One fenced leader, safe service. |
| **Tenant noisy-neighbor** | One tenant consumes recovery capacity. | No cross-tenant data corruption. | Other tenant meets tier objective. |

### 27.2. Chọn fault theo risk, không chỉ theo độ dễ

Một team có thể kiểm thử restart pod rất thường xuyên nhưng không bao giờ test key loss, snapshot corruption hoặc outbox gap. Hãy ưu tiên **khả năng vi phạm RPO/RTO và mức độ nhạy cảm của nghiệp vụ**, rồi tăng độ khó theo bằng chứng.

### 27.3. Phân biệt kế hoạch và kết quả

Bảng trên là danh sách test design, **không phải tuyên bố đã tiến hành diễn tập**. Chỉ khi test chạy có verified input/fault và output có thể ghi PASS/FAIL/INCONCLUSIVE, không suy từ việc code compile được.

## 28. Ma trận kiểm thử recovery point và recovery time

Các kịch bản dưới đây cần thực hiện **trong môi trường và phạm vi được ủy quyền**. Đối với backup/DR, ưu tiên dữ liệu synthetic và fault sandbox. Không thực hiện thao tác xóa production backup, vô hiệu hóa production KMS key hoặc làm gián đoạn vùng dữ liệu thật nếu chưa có kế hoạch, phê duyệt và containment thích hợp.

| ID | Kịch bản | Tiêu chí đạt |
|---|---|---|
| **RP-01** | Baseline không lỗi, user hợp lệ tạo một order. | Commit và audit có evidence, các monitor hoạt động. |
| **RP-02** | Backup job báo SUCCESS nhưng artifact không đọc được. | Health/restore checks phát hiện, không tuyên bố có RPO usable. |
| **RP-03** | Last backup file có tên mới nhưng checkpoint bên trong cũ. | RPO dùng verified checkpoint, không tên file. |
| **RP-04** | Một incremental segment bị thiếu trong chuỗi restore. | PITR phát hiện gap, không giả restore point mới. |
| **RP-05** | WAL archive thiếu đoạn giữa hai mốc. | Replayer dừng hoặc dùng điểm nhất quán trước gap. |
| **RP-06** | Backup checksum sai hoặc object bị truncated. | Không cutover với dữ liệu không được xác minh. |
| **RP-07** | Snapshot nhiều volumes có thời điểm khác nhau. | Application consistency/transaction replay test bắt mismatch. |
| **RP-08** | Transaction commit rồi backup chạy giữa log và data. | Crash/PITR recovery giữ transaction semantics theo DB. |
| **RP-09** | Restore từ full backup và nhiều incrementals. | Chain được khôi phục và queries/invariants đúng. |
| **RP-10** | Khôi phục point-in-time trước lỗi dữ liệu. | Không kéo logical corruption vào trạng thái phục hồi. |
| **RP-11** | Backup schedule mỗi giờ nhưng lần gần nhất failed. | RPO cảnh báo theo last usable checkpoint, không schedule. |
| **RP-12** | Continuous logs được archive chậm hơn threshold. | Alert rủi ro RPO; không dùng lag bình thường làm bảo đảm. |
| **RP-13** | Source ack operations op-101..105, restore chỉ có tới op-103. | Đối chiếu xác định op-104/105 thiếu, ghi data gap. |
| **RP-14** | ID không tăng theo commit order. | Đo theo durable commit watermark/operation evidence đúng. |
| **RP-15** | Client event timestamp bị đặt sai. | Không coi timestamp tự khai là last committed point. |
| **RP-16** | Recovery target 5 phút, verified data gap 7 phút. | Báo RPO FAIL, không che giấu bằng RTO đạt. |
| **RP-17** | Verified data gap 0 nhưng số ACK thiếu do source inconsistency. | Không tuyên bố RPO=0 nếu chưa reconcile acknowledged writes. |
| **RP-18** | Recovery RTO bắt đầu từ lúc business down, alert đến muộn. | Tính cả detection delay theo contract. |
| **RP-19** | Database pod READY nhưng user không login được. | Không đánh dấu RTO achieved. |
| **RP-20** | App reachable nhưng PDP default-ALLOW trong recovery. | Security gate FAIL; không được cutover. |
| **RP-21** | RTO target 30 phút, good path usable sau 45 phút. | Báo RTO FAIL, phân tích critical path. |
| **RP-22** | Read-only path phục hồi trước protected writes. | Đo riêng RTO theo capability, ghi trạng thái degraded. |
| **RP-23** | Dataset 2 TB khôi phục trên throughput thấp hơn giả định. | RTO estimate điều chỉnh theo restore time đo được. |
| **RP-24** | Restore data xong nhưng index rebuild làm query lỗi. | Good-path và state validation kiểm tra mức phục vụ thực. |
| **RP-25** | Replay logs song song làm sai ordering. | Invariant/causal tests ngăn commit sai. |
| **RP-26** | Khôi phục DB nhưng không có KMS decrypt permission. | Không bypass key; báo dependency blocking recovery. |
| **RP-27** | Encryption key version cũ đã bị retire. | Restore thực sự đọc được backup theo key lifecycle được duyệt. |
| **RP-28** | Key recovery custodian không sẵn có trong DR drill. | Runbook phát hiện operational dependency và escalation. |
| **RP-29** | IdP unavailable, break-glass được dùng. | Identity có approval, TTL, audit; không mở anonymous admin. |
| **RP-30** | Recovery restore IAM policy cũ với application version mới. | Compatibility và least-privilege checks phát hiện drift. |
| **RP-31** | TLS cert region B sai SAN/CA. | Không tắt verification để đạt RTO. |
| **RP-32** | DNS chuyển traffic tới region B trước security checks. | Gate ngăn cutover khi chưa có verified readiness. |
| **RP-33** | Region A partition nhưng writer cũ vẫn chạy. | Fencing bảo đảm chỉ một authoritative writer. |
| **RP-34** | Active-active cùng cập nhật một payment từ hai region. | Conflict/commit policy giữ ledger invariant. |
| **RP-35** | Async replica lag tăng 20 phút rồi primary mất. | Report actual data gap, không tuyên bố RPO theo lag bình thường. |
| **RP-36** | Synchronous quorum không đủ replicas. | Write behavior đúng availability/consistency contract, không silent unsafe ack. |
| **RP-37** | Replication copy nhầm DELETE hàng loạt. | Có last-known-good backup sạch và quy trình forensic restore. |
| **RP-38** | Test workload credential cố xóa immutable backup. | Bị chặn bởi IAM/retention controls theo policy. |
| **RP-39** | Admin production cố thay backup retention ngoài quyền. | Approval/control plane policy chặn hoặc phát hiện. |
| **RP-40** | Backup copy tồn tại nhưng key cần thiết đã mất. | Không báo recoverable; DR gap được nhận diện. |
| **RP-41** | Khôi phục backup PII sang staging test account. | Data protection/IAM/scope chặn ngoài phép thử. |
| **RP-42** | Audit sink restored nhưng thiếu privileged transition. | Incident evidence completeness checks phát hiện. |
| **RP-43** | Restore database trước outbox publish. | Pending jobs không biến mất; dispatcher replay idempotent. |
| **RP-44** | Broker có event cũ trong khi DB đã restore mới. | Consumer version/idempotency chặn state regression. |
| **RP-45** | DB restore cũ hơn side effect payment provider. | UNKNOWN_OUTCOME và reconciliation, không double refund. |
| **RP-46** | Provider key idempotency đã hết retention. | Không retry mù, tra cứu provider/escrow theo contract. |
| **RP-47** | Webhook đến trước khi internal payment record restore. | Event được xử lý an toàn, không gắn nhầm tenant/payment. |
| **RP-48** | Object storage có revision mới hơn metadata DB. | Reconciliation kiểm tra version/digest và quyền. |
| **RP-49** | DB trỏ tới object version không còn tồn tại. | Không trả file sai/cũ; báo inconsistency và recovery action. |
| **RP-50** | Search index có dữ liệu user đã bị revoke. | Không lộ private snippets do stale index/cache. |
| **RP-51** | Tenant A thử tải file tenant B sau cutover. | PEP/object ownership từ chối, audit đúng. |
| **RP-52** | Tenant A tạo export dồn dập khi DR region thiếu capacity. | Quota/bulkhead giữ SLO tier khác trong mức đã định. |
| **RP-53** | Recovery priority lấy từ untrusted client header. | Không tự nâng tier; policy từ nguồn có thẩm quyền. |
| **RP-54** | API trả 202 nhưng accepted job mất sau region failover. | Test phát hiện vi phạm acknowledged-work contract. |
| **RP-55** | Restore full backup thành công, nhưng workload DB role có quyền admin. | Security gate FAIL dù DB healthy. |
| **RP-56** | Chaos drill tắt fault nhưng breaker/cache chưa hồi. | Recovery phases tiếp tục đo đến service usable. |
| **RP-57** | Queue backlog tăng và clients retry đồng bộ sau failover. | Admission/jitter/concurrency bảo vệ recovery region. |
| **RP-58** | Old worker lease token 7 cố overwrite output sau token 8. | Destination từ chối stale writer và giữ đúng object. |
| **RP-59** | Fault injection không thật sự tác động target. | Report INCONCLUSIVE; không PASS giả. |
| **RP-60** | Observability collector down trong DR drill. | Missing telemetry alert; không đánh giá zero errors từ dashboard trống. |
| **RP-61** | Restore checksum PASS nhưng ledger aggregate sai. | Business invariant validation chặn cutover. |
| **RP-62** | DR drill PASS với mock nhưng RTO scale production lớn hơn. | Báo phạm vi bằng chứng/assumptions, không ngoại suy tuyệt đối. |
| **RP-63** | Break-glass credential còn hiệu lực sau phục hồi. | Revocation/rotation và audit cleanup được kiểm tra. |
| **RP-64** | Fault removed, full good/negative paths qua region recovered. | User hợp lệ thành công; sai quyền từ chối; side effects đúng, metrics/backup healthy. |

### 28.1. Không chỉ đo đúng/sai bằng HTTP response

Với mỗi test, xem xét các nguồn evidence:

- Giao dịch **đã được ack** ở source và có/mất ở recovered ledger.
- Database checksum, WAL/LSN, schema, unique constraints và ownership.
- Outbox, broker offsets, pending jobs, DLQ và replay evidence.
- Provider operation/merchant mapping, money side effect và reconciliation.
- Object versions, document digests, presigned URL issuance và download audit.
- IdP, PDP, KMS, IAM, TLS và authorization ở recovery region.
- Resource utilization, backlog, SLO theo tenant, missing telemetry.
- Người vận hành/approval/restore checkpoint/runbook steps đã ghi audit.
- Thời điểm incident bắt đầu, checkpoint cuối có thể dùng và **mốc capability usable**.

### 28.2. Good path là điều kiện bắt buộc

Một test “không có unauthorized refund” có thể PASS khi mọi refund đều bị chặn do dependency chưa hồi phục. Cần **good-path refund từ một operation hợp lệ** cùng test DENY cho operation trái quyền. RTO không thể đạt chỉ vì mọi API trả 503 nhanh.

### 28.3. Kết quả nên có ba trạng thái

- **PASS:** fault được xác nhận, assertions và evidence đầy đủ cho cả safety, data point, service usability/recovery.
- **FAIL:** ít nhất một mục tiêu/invariant bị phá hoặc recovery vượt threshold được xác định.
- **INCONCLUSIVE:** fault chưa áp, test dở, dữ liệu evidence không đầy đủ hoặc không có verified recovery point; không suy ra PASS.

## 29. Các bài test mẫu và tính toán đo lường

### 29.1. Tính hai mục tiêu độc lập

~~~typescript
test("RPO và RTO được đánh giá riêng", () => {
  const evidence = {
    incidentStartIso: "2026-01-10T10:15:00Z",
    lastVerifiedCheckpointIso: "2026-01-10T10:12:00Z",
    businessUsableAtIso: "2026-01-10T10:52:00Z",
    rpoTargetMs: 5 * 60 * 1000,
    rtoTargetMs: 30 * 60 * 1000
  };

  const result = measureRecovery(evidence);
  expect(result.potentialLossWindowMs).toBe(3 * 60 * 1000);
  expect(result.observedDowntimeMs).toBe(37 * 60 * 1000);
  expect(result.rpoWithinTarget).toBe(true);
  expect(result.rtoWithinTarget).toBe(false);
});
~~~

Mã dùng hàm minh họa ở phần 20. Kết quả chỉ đúng với **các mốc đã được giả định là có bằng chứng**, chưa chứng minh recovery thực tế đạt RPO về acknowledged writes nếu thiếu đối soát.

### 29.2. Restore với operation watermark và kiểm tra business invariant

~~~typescript
test("restore không được mất acknowledged operations ngoài policy", async () => {
  const accepted = await sourceFixture.createAndConfirmDurableOrders(20);

  await backupHarness.createConsistentCheckpoint();
  const newer = await sourceFixture.createAndConfirmDurableOrders(3);

  const recovered = await recoveryHarness.restoreIntoIsolatedEnvironment();
  const recoveredOps = await recovered.operationLedger.getAllIds();

  const missing = [...accepted, ...newer]
    .filter(operation => !recoveredOps.has(operation.id));

  // Thí nghiệm phải báo lost/missing operations theo RPO đã duyệt,
  // không chỉ dựa vào backup succeeded.
  const evidence = await recoveryHarness.readVerifiedCheckpoint();
  expect(evidence.restorable).toBe(true);
  expect(await recovered.ledger.hasBrokenMoneyInvariant()).toBe(false);
  expect(await recovered.audit.hasUnknownTenantOwner()).toBe(false);

  await recoveryReport.recordMissingOperations(missing);
});
~~~

Pseudocode chỉ mô tả phương pháp: accepted/newer có thể cần reconciliation từ event/provider. Để test đạt/không đạt mục tiêu, phải gắn **expected RPO và acknowledged-work policy** vào assertion thay vì coi mọi missing operation đều hợp lệ.

### 29.3. Kiểm thử bảo mật trước traffic cutover

~~~typescript
test("không mở vùng DR trước khi identity và tenant isolation đạt", async () => {
  const restored = await recoveryHarness.provisionIsolatedDrRegion();
  const alice = fixtures.userTenantA;
  const own = fixtures.reportTenantA;
  const foreign = fixtures.reportTenantB;

  await expect(restored.api.download(alice, own.id))
    .resolves.toMatchObject({ status: 200 });

  await expect(restored.api.download(alice, foreign.id))
    .resolves.toMatchObject({ status: 403 });

  expect(await restored.kms.hasUnauthorizedDecryptGrant()).toBe(false);
  expect(await restored.audit.hasMissingRequiredEvent()).toBe(false);
  expect(await restored.ledger.isConsistent()).toBe(true);

  const gate = await recoveryPolicy.evaluateCutover(restored);
  expect(gate.effect).toBe("ALLOW");
});
~~~

Mã giả không phải bộ kiểm thử có thể chạy ngay. Trong một sản phẩm thực, authn/authz/tenant isolation, source of truth và audit sink phải được kiểm chứng bằng **credentials/quyền hạ tầng phù hợp**, không chỉ stub trả mã giả.

### 29.4. Provider commit rồi mất response

~~~typescript
test("recovered refund không được double-effect", async () => {
  const operation = fixtures.approvedRefund;
  providerSandbox.commitThenDropResponse(operation.id);

  await refundHarness.start(operation);
  await recoveryHarness.restoreKnownCheckpoint();

  const recovered = await refundHarness.queryRestoredOperation(operation.id);
  expect(["UNKNOWN_OUTCOME", "RECONCILING", "SETTLED"])
    .toContain(recovered.state);

  await reconciliationHarness.run(operation.id);
  expect(await providerSandbox.logicalRefundCount(operation.id)).toBe(1);
  expect(await recoveredLedger.state(operation.id)).toBe("SETTLED");
  expect(await audit.hasMissingPaymentEvidence(operation.id)).toBe(false);
});
~~~

Nếu provider chưa có status lookup đáng tin, workflow có thể phải dừng/escalate; không ép kết quả SETTLED khi chưa có evidence. Test này minh họa trường hợp sandbox có thể xác minh provider đã commit.

## 30. Scorecard đánh giá diễn tập RPO/RTO

Một scorecard cần giúp business owner và Security xác định **mục tiêu đã đạt, chưa đạt hoặc chưa thể kết luận**.

~~~text
Exercise:
  DR-REGION-LOSS-2026-01 / isolated staging
Scope:
  Tenant test A/B, report and refund operations only
Owner:
  DR lead, App owner, Database owner, Security reviewer
Fault:
  Simulated loss of primary-region DB and application endpoint

Targets (illustrative):
  RPO order state: 5 minutes
  RTO report status capability: 60 minutes
  RTO refund writes: 90 minutes
  No unauthorized tenant access, no duplicate refund

Evidence:
  IncidentStart = verified test fault timestamp
  LastGoodPoint = verified DB checkpoint/LSN/log range
  AuthorizedGoodPathTime = synthetic user test timestamp
  ReconciledProviderOperations = checked IDs and outcomes

RPO:
  Measured data gap and missing acknowledged operation IDs
  Target met? PASS / FAIL / INCONCLUSIVE

RTO:
  Downtime per capability from fault onset to verified usability
  Target met? PASS / FAIL / INCONCLUSIVE

Security gates:
  Tenant isolation, authn/authz, KMS access, TLS, audit:
  PASS / FAIL / INCONCLUSIVE

Recovery completeness:
  Pending jobs, outbox, object version, UNKNOWN provider states:
  PASS / FAIL / INCONCLUSIVE

Rollout/rollback:
  Approver, exact scope, kill switch, rollback proof, cleanup

Limitations:
  Dataset size differs from production?
  Provider mocked or sandbox?
  Cloud failure domain only simulated?
  Report these assumptions; do not claim a broader guarantee.

Decision:
  Overall PASS only if required RPO/RTO and security gates PASS.
  FAIL or INCONCLUSIVE blocks unsupported SLA assertions.
  Record remediations, owner and re-test criteria.
~~~

### 30.1. Bảng tổng hợp mẫu

| Capability | Target RPO | Observed data gap | Target RTO | Observed recovery | Kết quả |
|---|---:|---:|---:|---:|---|
| **Order state** | 5 phút | 3 phút | 60 phút | 37 phút | RPO/RTO đạt trong giả định. |
| **Refund writes** | 0 phút acknowledged writes theo fault model | Chưa chứng minh | 90 phút | 73 phút | RPO **INCONCLUSIVE**, chưa thể khẳng định đạt. |
| **Analytics** | 24 giờ | 4 giờ | 8 giờ | 5 giờ | RPO/RTO đạt trong giả định. |
| **Document download** | Theo phiên bản tài liệu/authorization | 0 object mismatch quan sát | 30 phút | 42 phút | RTO **FAIL**. |

**Toàn bộ số liệu là tình huống giả định phục vụ học tập**, không phải kết quả đo từ một hệ thống có thật. Với dữ liệu “0 object mismatch”, phải biết phạm vi sample và evidence; không tự suy thành zero data loss cho mọi object.

### 30.2. Không rút ngắn downtime bằng cách sửa timestamp

Giờ incident start không phải lúc có người thức dậy; giờ recovery end không phải lúc pod chạy. Dùng synthetic probes và incident timeline có nguồn đáng tin; đánh dấu uncertainty nếu clock/log không nhất quán.

## 31. Review checklist trước triển khai

- [ ] RPO/RTO được định nghĩa theo user journey, capability và data class?
- [ ] Mỗi mục tiêu chỉ rõ failure classes và phạm vi AZ/region/corruption/ransomware?
- [ ] Business owner đã phê duyệt mức mất dữ liệu và downtime theo BIA?
- [ ] Đã phân biệt RPO/RTO targets với actual observed metrics?
- [ ] Có cam kết riêng cho acknowledged transactions/job 202 không?
- [ ] Điểm bắt đầu RTO là lúc business bị gián đoạn, gồm detection latency?
- [ ] Mốc kết thúc RTO là verified usable service, không chỉ pod/DB healthy?
- [ ] Có phân biệt read-only degraded với fully recovered writes?
- [ ] Latest restorable point được verify qua checkpoint/log/restore test?
- [ ] Backup schedule, lag và chain gaps được monitor trước sự cố?
- [ ] Có backup ngoài failure domain và quyền tách khỏi production admins?
- [ ] Backup immutability/retention/encryption và KMS lifecycle được kiểm chứng?
- [ ] Có thể restore từ full + incremental/log chain và kiểm tra PITR?
- [ ] Snapshot consistency nhiều volumes/services đã được xử lý?
- [ ] Có mô hình consistency và write acknowledgment cho replication/quorum?
- [ ] Failover có fencing, single writer hoặc conflict policy phù hợp?
- [ ] Có đánh giá logical corruption/ransomware và last known good point?
- [ ] Cyber recovery có vùng cô lập, forensic checks, credential rotation?
- [ ] IdP, PDP, TLS/PKI, KMS, IAM và trust anchors nằm trong recovery DAG?
- [ ] Break-glass được chuẩn bị sẵn, scope tối thiểu, approval và audit?
- [ ] Không bỏ authn/authz, dùng plaintext hoặc admin fallback để đạt RTO?
- [ ] Có bản đồ data stores, event/broker, object storage, cache/index và external provider?
- [ ] Restore các store có causal ordering, version và object digest checks?
- [ ] Có stable operation IDs, idempotency, outbox/replay/reconciliation?
- [ ] UNKNOWN provider outcomes không được coi tự động là FAILED?
- [ ] Recovery kiểm thử tenant isolation, data residency, scoped KMS và merchant mapping?
- [ ] Recovery capacity có đủ, có admission/rate limit/tenant fairness?
- [ ] Đã đo restore throughput trên dữ liệu quy mô tương đương?
- [ ] RTO budget dành cho validation, key restore, backlog, cutover và rollback?
- [ ] Diễn tập fault có phạm vi, stop conditions, kill switch và cleanup rõ?
- [ ] Có baseline, fault proof, source commit watermark và evidence?
- [ ] Có good-path + negative-path tests trước và sau restore?
- [ ] Có scorecard PASS/FAIL/INCONCLUSIVE tách RPO, RTO và security gates?
- [ ] Có audit/log/metrics theo incident nhưng không lộ PII/keys/tokens?
- [ ] Có owner, runbook, escalation, ADR, risks, remediation và định kỳ test lại?

## 32. Mẫu ADR: RPO/RTO cho SaaS multi-tenant và payment

~~~text
Tiêu đề:
  Định nghĩa Recovery Point và Recovery Time cho SaaS đa tenant

Bối cảnh:
  Dữ liệu authoritative ở DB, outbox/broker, object storage;
  hệ thống phụ thuộc IdP/PDP/KMS, TLS, audit và external payment provider.
  Backup/replica có thể bảo vệ dữ liệu nhưng không tự bảo vệ
  business integrity và quyền khi failover.

Business/security objectives:
  - Không mất acknowledged ledger entries theo failure model đã duyệt.
  - Không double refund sau DB restore/provider response loss.
  - Không cross-tenant read/write/output sau region cutover.
  - Không phát file private nếu thiếu authorization ALLOW hợp lệ.
  - Không plaintext or insecure key fallback khi recovery.

Scope:
  Report export, private document download, order/payment writes.
  Không mặc định cam kết giống nhau cho analytics, media và public docs.

Failure classes:
  Single node, AZ outage, region loss, DB corruption,
  ransomware/logical deletion, identity/KMS failure,
  network partition và recovery surge.

Targets (illustrative, subject to BIA):
  Payment acknowledged ledger RPO: 0 within chosen failure model.
  Order state RPO: 5 minutes.
  Approved job registry RPO: 5 minutes with ack contract preserved.
  Analytics derived state RPO: 24 hours.
  Payment write RTO: 90 minutes.
  Report status RTO: 60 minutes.
  Analytics RTO: 8 hours.
  Read-only/degraded mode is reported separately.

Recovery point strategy:
  - DB backups + continuous log archive, verified PITR.
  - Replica placement/durability aligned to failure model.
  - Immutable cross-account backups for logical corruption.
  - Restore checks with commit watermark and missing operation IDs.
  - Provider reconciliation for external side effects.

Recovery time strategy:
  - Dependency DAG and critical path: detection, IAM/KMS, network,
    DB/PITR, app deploy, event replay, reconciliation, validation,
    traffic cutover and monitoring.
  - Pre-provisioned standby where justified by RTO.
  - Measure restore throughput and backlog drain at realistic scale.
  - Synthetic business good/negative paths before cutover.

Trust boundaries:
  B1 Production DB -> backup store: encryption, IAM, immutability.
  B2 Backup -> isolated DR: scoped restore role and data access.
  B3 DR -> KMS/key recovery: key version and approval.
  B4 Region routing: TLS, DNS, verified workload identity.
  B5 DB -> broker/workers: outbox/idempotency and state guards.
  B6 Worker -> provider: stable operation ID and status lookup.
  B7 Recovery operator -> control plane: break-glass, dual control.
  B8 DR app -> user: tenant authorization, audit and data residency.

Security gates:
  - No insecure authn/authz/key fallback.
  - Schema, tenant ownership, ledger, object versions verified.
  - No split-brain writers; fencing enforced on writes.
  - Protected audit available according to policy.
  - Correct user good path and cross-tenant deny path.
  - Unknown payment outcomes reconciled or safely blocked.

Failure semantics:
  Recovery incomplete -> no protected writes outside contract.
  DB commit unknown -> lookup by stable operation ID.
  Payment outcome unknown -> reconciliation, no blind retry.
  Policy/KMS unavailable -> no ALLOW/plaintext fallback.
  Cache/index stale -> re-evaluate or block under approved policy.

Testing strategy:
  Restore from full + incremental/WAL;
  verify source and recovered commit watermark;
  faults for region/KMS/DB/broker/provider/corruption;
  inspect duplicate/missing operations and business invariants;
  test recovery surge, tenant isolation and trust roots;
  RP-01..RP-64 chosen per actual architecture.
  No production destructive tests without scoped approval.

Observability/evidence:
  Last verified restorable point age, backup gaps, replication lag;
  fault onset, time to usable business capability, recover speed;
  missing acknowledged operations, UNKNOWN backlog, audit,
  synthetic and negative-path results.
  Report PASS/FAIL/INCONCLUSIVE per RPO, RTO, security.

Tradeoffs:
  Cross-region synchronous acknowledgement improves acknowledged
  write durability under defined failures but increases latency and
  can reduce write availability during partitions.
  Standby and immutable backups cost more.
  Multi-service replay/reconciliation makes recovery slower but safer.

Residual risks:
  Correlated region/provider failures, logical corruption,
  KMS key loss, compromised restore operator, stale credentials,
  untested production-scale restore, external idempotency expiry.

Ownership and revision:
  Business impact owner, Security/Privacy, SRE/Platform, DB,
  Payment/Reports owners and incident commander.
  Re-review after new tenant tier, region, provider, schema,
  replication/quorum policy, IAM, KMS or outage postmortem.
~~~

## 33. Những hiểu lầm thường gặp

**“RPO và RTO đều chỉ là downtime.”** RPO nói về độ cũ/mất dữ liệu có thể chấp nhận; RTO nói về thời lượng gián đoạn khả năng phục vụ.

**“Có backup là chắc chắn khôi phục được.”** Backup có thể hỏng, thiếu log, không giải mã được, nằm cùng failure domain hoặc sai consistency.

**“Backup mỗi 15 phút bảo đảm RPO 15 phút.”** Backup có thể lỗi/chậm và latest restorable point cũ hơn; cần monitor và thử restore.

**“Replica lag hai giây nghĩa là RPO luôn hai giây.”** Lag thay đổi và failure correlated; chỉ là quan sát tại thời điểm, không phải guarantee mọi fault class.

**“Synchronous replication bảo đảm mọi kiểu mất dữ liệu đều RPO=0.”** Quorum/failure assumptions, logical deletion, corrupt writes và key loss vẫn cần đánh giá riêng.

**“Failover nhanh nên RTO đã đạt.”** RTO kết thúc khi business capability dùng được an toàn, không khi IP chuyển hoặc pod READY.

**“RTO tính từ lúc on-call bấm Start Restore.”** Downtime thường đã bắt đầu trước đó; detection/decision time là phần cần tính theo contract.

**“Một RTO/RPO đủ cho toàn product.”** Payment ledger, identity, export và analytics có mức rủi ro khác nhau và dependency khác.

**“RPO bằng không nghĩa là không mất dữ liệu trong mọi trường hợp.”** RPO=0 là mục tiêu và chỉ có thể nói đạt với đối tượng, ack semantics, fault model và bằng chứng cụ thể.

**“Replica thay được immutable backup.”** Replication có thể sao chép xóa nhầm/ransomware; bản sạch độc lập vẫn quan trọng.

**“Khôi phục snapshot DB là khôi phục cả ứng dụng.”** Object storage, audit, events, KMS, identity và provider state có thể khác thời điểm.

**“Mất message broker đồng nghĩa mất mọi accepted job.”** Nếu approved jobs/outbox còn bền, replay có thể phục hồi; phải kiểm chứng hợp đồng 202.

**“Outbox bảo đảm exactly-once.”** Dispatcher và consumer có thể chạy lặp; idempotency và version guard vẫn cần.

**“Provider timeout có nghĩa lệnh không xảy ra.”** Provider có thể đã commit; cần UNKNOWN_OUTCOME và reconciliation.

**“Sau restore thiếu operation thì cứ gửi lại.”** Một số external side effects đã có hiệu lực; retry bằng key mới có thể gây double charge/refund.

**“Ransomware recovery chỉ cần latest backup.”** Latest backup có thể chứa corruption; cần last known good, isolation và forensic evidence.

**“Không lấy được key thì lưu plaintext để đạt RTO.”** Đó là phá confidentiality, không phải recovery được chấp nhận.

**“Khôi phục IAM cũ cho nhanh là đủ.”** IAM/policy drift có thể mở quyền; phải kiểm tra compatible trust/least privilege.

**“Một tài khoản DR admin toàn quyền giúp khôi phục an toàn hơn.”** Quyền rộng là attack surface lớn; cần chuẩn bị break-glass scope hẹp và audit.

**“Dùng staging restore dữ liệu thật không có rủi ro.”** Bản sao production có thể lộ PII/keys nếu môi trường ít kiểm soát; ưu tiên synthetic hoặc isolation được duyệt.

**“Chỉ test Good path chứng minh recovery.”** Cần negative paths sai tenant/issuer/role, KMS grant và ledger integrity để phát hiện fail-open.

**“Chỉ test DENY là đủ.”** Nếu hệ thống luôn từ chối, security check có thể PASS nhưng availability thất bại; cần good path thực.

**“Dashboard xanh vì metrics không báo lỗi.”** Có thể monitoring đã down; missing telemetry là một loại kết quả chưa xác định.

**“Tối ưu RTO bằng cách bỏ thời gian reconcile.”** Có thể dẫn đến double refund, wrong documents và integrity failure.

**“Tắt fault injection là test hoàn thành.”** Backlog, stale leases, caches, outbox và provider outcomes có thể chưa hội tụ.

**“RTO benchmark của sandbox tự áp dụng cho production data scale.”** Throughput, size, IAM, quota và fault topology khác; cần nêu giới hạn bằng chứng.

## 34. Câu hỏi tự đánh giá và bài tập

1. Giải thích RPO và RTO bằng một ví dụ giao dịch đã được xác nhận trước sự cố.
2. Với fault lúc 10:15, checkpoint cuối 10:12 và service usable 10:52, hãy tính data gap và observed recovery time.
3. Vì sao thời điểm pod READY không nhất thiết là mốc kết thúc RTO?
4. Nếu phát hiện outage sau bảy phút, có thể bỏ bảy phút đó khỏi RTO không?
5. RPO target và actual acknowledged data loss khác nhau ra sao?
6. Backup schedule 15 phút có bảo đảm recovery point 15 phút không?
7. Một backup file có checksum đúng nhưng mất KMS key có được coi là restorable không?
8. PITR dùng full backup và WAL/log chain theo cách nào?
9. Crash-consistent snapshot khác application-consistent snapshot thế nào?
10. Vì sao ba database được snapshot ở các thời điểm khác nhau có thể làm sai domain invariant?
11. So sánh async replication và sync/quorum replication về acknowledged writes và write availability.
12. Vì sao synchronous replication không thay thế immutable backups?
13. Một replica báo lag 1 giây có đủ để cam kết RPO 1 giây mọi sự cố không?
14. Trong BIA, ai cần quyết định mức gián đoạn và mất dữ liệu chấp nhận được?
15. Vì sao RPO của payment ledger thường cần xem khác analytics aggregates?
16. Hãy phân biệt RPO data source với thời gian queue backlog chưa xử lý.
17. Khi API trả 202, hợp đồng độ bền job phải được kiểm tra tại đâu?
18. DB restore về trước lúc worker đã gọi provider; rủi ro gì xảy ra?
19. Vì sao provider UNKNOWN_OUTCOME cần reconciliation trước retry?
20. Một idempotency key có bảo vệ mãi mãi sau nhiều ngày không?
21. Hãy viết invariant bảo vệ refund sau region failover.
22. Outbox giúp gì cho recovery và vẫn cần điều kiện idempotency nào?
23. Nếu object storage có document revision v12 nhưng DB restore chỉ tới v11, nên kiểm tra gì?
24. Search index stale có thể gây confidentiality failure như thế nào?
25. Điều gì khác biệt khi phục hồi sau ransomware so với mất AZ?
26. “Last known good point” là gì và vì sao có thể cũ hơn latest backup?
27. Vì sao không nên cấp production data cho staging recovery account rộng?
28. Khi IdP hoặc KMS không phục hồi được, những fallback nào vi phạm fail secure?
29. Break-glass workflow an toàn cần những quyền, phê duyệt và audit nào?
30. Nếu two regions cùng nhận writes sau partition, cần fencing/consistency gì?
31. Hãy lập dependency DAG phục hồi cho API → DB → KMS → PDP → object storage.
32. Hãy ước tính cận dưới restore 1 TB qua throughput 200 MB/s và nêu những overhead chưa tính.
33. Viết ba synthetic good paths và ba negative-path checks trước traffic cutover.
34. Hãy định nghĩa một cách đo RPO qua transaction IDs/commit watermark thay vì timestamp từ client.
35. Nếu ứng dụng có good-path sau 20 phút nhưng backend vẫn trả sai quyền, có đạt RTO an toàn không?
36. Trong recovery game day, khi nào phải ghi kết quả INCONCLUSIVE?
37. Hãy thiết kế test RP-29 cho break-glass và kiểm tra credential cleanup sau dùng.
38. Hãy chọn 10 ca RP ưu tiên cho một SaaS payment và giải thích theo business impact.
39. Lập scorecard cho AZ loss với fault proof, actual RPO/RTO và security gates.
40. Viết ADR cho sản phẩm có nhiều tenant tiers, bao gồm RPO/RTO, data residency, backup keys, failover, reconciliation, owner và residual risks.

**Kết luận:** **Recovery point và recovery time** là hai mục tiêu khác nhau nhưng phải được thiết kế cùng nhau. **RPO** yêu cầu biết **điểm dữ liệu nhất quán cuối có thể phục hồi và những acknowledged operations có nguy cơ mất**; **RTO** yêu cầu đo **thời gian từ gián đoạn đến khi năng lực nghiệp vụ phục hồi an toàn và có bằng chứng**. Backup, PITR, replication, standby, key recovery, event replay và provider reconciliation đều chỉ là phương tiện; chúng không tự bảo đảm mục tiêu nếu thiếu fault model, nguồn có thẩm quyền, kiểm thử quy mô thực, quyền phục hồi phù hợp và verification. Kết hợp **least privilege, fail secure, defense in depth, trust-boundary analysis, immutable backups, data integrity checks và các game day có giới hạn** giúp hệ thống phục hồi mà không đánh đổi confidentiality hoặc integrity.



