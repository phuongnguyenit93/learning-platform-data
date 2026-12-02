# Xác định RPO, RTO và phạm vi cần bảo vệ

> **Chương:** Sao lưu và khôi phục  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Bối cảnh:** Thiết kế và vận hành ứng dụng trên Alibaba Cloud với VPC, ECS, OSS, ApsaraDB RDS, ACK, serverless và các dịch vụ tích hợp; chú trọng hạ tầng an toàn, có thể mở rộng, giám sát được và kiểm soát chi phí.
>
> **Ví dụ xuyên suốt:** Nền tảng đặt hàng sử dụng Java/Spring Boot chạy trên Alibaba Cloud Container Service for Kubernetes (ACK), ApsaraDB RDS lưu đơn hàng, OSS lưu hóa đơn, một hàng đợi xử lý sự kiện và hệ thống quan sát vận hành.

## 1. Vì sao phải xác định RPO/RTO trước khi chọn công cụ backup?

Giả sử một thao tác cấu hình nhầm làm mất bảng dữ liệu đơn hàng trong RDS lúc 14:00. Hệ thống có một bản backup lúc 00:00 hôm đó, nhưng việc khôi phục backup mất thêm 3 giờ. Trên bảng điều khiển, backup được đánh dấu **Successful**. Đối với khách hàng, có thể đã mất đến 14 giờ dữ liệu và không thể đặt hàng trong 3 giờ hoặc lâu hơn.

Điều quan trọng không phải chỉ là **có backup hay không**, mà là:

- Hệ thống có thể chấp nhận **mất tối đa bao nhiêu dữ liệu**?
- Hệ thống phải **phục hồi dịch vụ trong bao lâu** kể từ khi sự cố bắt đầu?
- Những loại dữ liệu, cấu hình, danh tính, khóa mã hóa và phụ thuộc nào **bắt buộc phải khôi phục** để người dùng hoàn thành công việc?
- Có thể thực sự đáp ứng các mục tiêu đó với kiến trúc, quyền, băng thông, dung lượng và quy trình vận hành hiện tại hay không?

Ba câu hỏi trên tương ứng với **Recovery Point Objective (RPO)**, **Recovery Time Objective (RTO)** và **recovery scope** (phạm vi cần bảo vệ/khôi phục).

Một doanh nghiệp có thể chọn mức RPO/RTO khác nhau cho các hành trình như đặt hàng, đăng nhập, xem catalog, tải hóa đơn hoặc báo cáo nội bộ. Không nên sao chép một mục tiêu chung cho mọi resource rồi giả định chất lượng phục hồi của toàn bộ sản phẩm sẽ tương đương.

### 1.1. Mục tiêu bài học

Sau bài này, bạn có thể:

1. Giải thích chính xác RPO, RTO, MTPD/MAO và mối quan hệ với SLA/SLO.
2. Thực hiện phân tích tác động kinh doanh (Business Impact Analysis — BIA) để ưu tiên hành trình cần phục hồi.
3. Lập danh mục dữ liệu và dependency map cho ứng dụng Alibaba Cloud.
4. Tính khoảng mất dữ liệu và thời gian khôi phục trên một số kịch bản cụ thể.
5. Chọn backup, point-in-time recovery, replication hoặc high availability theo nhu cầu, không theo quảng cáo tính năng.
6. Xác định scope bao gồm RDS, ECS, OSS, ACK, cấu hình, secret, audit, queue và tài sản ngoài cloud.
7. Lập bảng mục tiêu phục hồi có owner, tier, cách đo, bằng chứng và chu kỳ diễn tập.
8. Nhận biết khoảng trống về tính nhất quán, retention, quyền truy cập, chi phí và khả năng chống ransomware.
9. Tổ chức một bài thực hành mô phỏng phục hồi có bằng chứng nhưng không ảnh hưởng production.

## 2. Định nghĩa RPO, RTO và các thuật ngữ liên quan

### 2.1. RPO: chấp nhận mất dữ liệu đến đâu?

**RPO — Recovery Point Objective** là khoảng thời gian tối đa mà doanh nghiệp chấp nhận mất dữ liệu khi khôi phục sau một sự cố. Nó mô tả điểm dữ liệu cần có sau khi phục hồi so với thời điểm sự cố, không phải thời gian để chạy xong lệnh restore.

Ví dụ:

- Sự cố xảy ra lúc **14:00**.
- RPO được phê duyệt là **15 phút**.
- Điểm phục hồi hợp lệ cần đại diện cho dữ liệu lúc **13:45 hoặc mới hơn**, với điều kiện dữ liệu này nhất quán và có thể dùng được.

Nếu điểm khôi phục cuối hợp lệ là 13:30, khoảng mất dữ liệu tiềm năng là 30 phút, vượt RPO 15 phút.

Với dữ liệu giao dịch, “mới nhất” chưa đủ: bản backup phải **có khả năng phục hồi nhất quán**. Một file copy của DB đang ghi dữ liệu có thể mới nhưng chưa phải điểm khôi phục hợp lệ.

### 2.2. RTO: dịch vụ phải hoạt động lại trước thời điểm nào?

**RTO — Recovery Time Objective** là mục tiêu thời gian tối đa cho phép từ sự cố/gián đoạn được định nghĩa đến khi năng lực dịch vụ được khôi phục đến mức chấp nhận được.

Ví dụ:

- Checkout ngừng hoạt động lúc **14:00**.
- RTO đã thống nhất là **60 phút**.
- Trước **15:00**, hệ thống phải đáp ứng tiêu chí **đặt đơn hợp lệ được chấp nhận, xác nhận, lưu dữ liệu đúng, và phục vụ lưu lượng tối thiểu được yêu cầu**.

Nếu DB đã restore xong lúc 14:35 nhưng DNS, application credentials hoặc kiểm tra nghiệp vụ chưa xong tới 15:20, **RTO đã bị vi phạm**.

**Đừng đo RTO chỉ bằng thời gian chạy restore job.** Cần tính cả phát hiện sự cố, ra quyết định, cấp tài nguyên, restore, đối soát dữ liệu, chuyển traffic và xác nhận người dùng thật có thể sử dụng dịch vụ.

### 2.3. MTPD / MAO và thời gian khôi phục thực tế

- **MTPD (Maximum Tolerable Period of Disruption)** hoặc **MAO (Maximum Acceptable Outage)**: khoảng gián đoạn tối đa tổ chức có thể chịu trước khi tác động trở nên không chấp nhận được. Tên và phương pháp cụ thể tùy framework BCP/DR.
- **RTO** thường được đặt nhỏ hơn giới hạn chấp nhận gián đoạn để có dư địa an toàn.
- **Actual Recovery Time (ART)**: thời gian thực tế đã đo trong sự cố hoặc diễn tập.
- **Actual Recovery Point / achieved RPO**: tuổi dữ liệu bị mất hoặc độ trễ của điểm được khôi phục, đo theo một mốc sự cố rõ ràng.

SLA cung cấp cam kết hợp đồng; SLO là mục tiêu chất lượng nội bộ; RPO/RTO là mục tiêu khôi phục khi có sự cố. Các khái niệm liên quan nhưng không thay thế nhau.

### 2.4. Ví dụ so sánh

| Đại lượng | Câu hỏi | Ví dụ minh họa |
|---|---|---|
| RPO | Có thể mất tối đa bao nhiêu dữ liệu? | Tối đa 15 phút giao dịch |
| RTO | Có thể ngừng dịch vụ tối đa bao lâu? | Checkout phục hồi trong 60 phút |
| MTPD/MAO | Kéo dài bao lâu thì thiệt hại vượt ngưỡng chịu đựng? | Sau 4 giờ không thể tiếp tục hoạt động bình thường |
| Retention | Cần giữ bản sao trong bao lâu? | 30 ngày vận hành, dài hơn theo chính sách |
| Backup frequency | Tạo backup với nhịp nào? | Full backup định kỳ + log/PITR |
| Restore duration | Restore DB riêng mất bao lâu? | Đo được trong từng lần thử |
| Detection time | Phát hiện incident sau bao lâu? | 5 phút từ khi có tín hiệu |
| Data consistency | Dữ liệu khôi phục có hợp lệ không? | Đơn hàng, item và event không mâu thuẫn |

**RPO và RTO độc lập về mặt ý nghĩa.** Một hệ thống có thể đạt RPO gần 0 nhờ replication đồng bộ nhưng RTO vẫn lớn nếu phải điều tra lỗi logic và tái thiết lập ứng dụng; hoặc RTO thấp nhờ chuyển vùng nhanh nhưng dữ liệu ở vùng dự phòng bị trễ.

## 3. Timeline minh họa và cách tính

### 3.1. Trường hợp chỉ có backup định kỳ

~~~mermaid
flowchart LR
    A["13:30<br/>Backup hợp lệ gần nhất"] --> B["13:45<br/>Mục tiêu RPO 15 phút"]
    B --> C["14:00<br/>Sự cố xảy ra"]
    C --> D["14:05<br/>Alert xác nhận"]
    D --> E["14:20<br/>Bắt đầu restore"]
    E --> F["14:50<br/>Restore DB xong"]
    F --> G["15:20<br/>Ứng dụng xác nhận hoạt động"]
~~~

*Trong sơ đồ, các nhãn dùng mốc thời gian giả định; không phải cam kết dịch vụ của Alibaba Cloud.*

Bản backup 13:30 phục hồi cho sự cố 14:00:

\[
\text{Data loss window} = 14{:}00 - 13{:}30 = 30\text{ phút}
\]

Nếu checkout hoạt động lại lúc 15:20:

\[
\text{Actual recovery time} = 15{:}20 - 14{:}00 = 80\text{ phút}
\]

Với RPO **15 phút** và RTO **60 phút**, cả hai mục tiêu đều **không đạt**.

### 3.2. Trường hợp có log backup và PITR

Giả sử nền tảng có dữ liệu full backup và chuỗi transaction logs hợp lệ tới **13:59**. Có thể lựa chọn khôi phục về 13:59, khi engine/edition/tính năng cho phép; khoảng mất dữ liệu lý thuyết chỉ **1 phút**, nhưng quy trình phục hồi có thể mất hơn một giờ.

Điểm phục hồi *gần* sự cố không đủ chứng minh RTO. Phải đo quy trình hoàn chỉnh từ khi người dùng bị ảnh hưởng đến khi dịch vụ hoạt động đúng.

### 3.3. Công thức kế hoạch RTO

Một mô hình cộng tuần tự:

\[
T_{\mathrm{recovery}} =
T_{\mathrm{detect}} +
T_{\mathrm{triage}} +
T_{\mathrm{provision}} +
T_{\mathrm{restore}} +
T_{\mathrm{validate}} +
T_{\mathrm{cutover}}
\]

Ví dụ:

| Hoạt động | Thời gian giả định |
|---|---:|
| Phát hiện | 5 phút |
| Phân loại, quyết định | 10 phút |
| Cấp DB/infra dự phòng | 15 phút |
| Khôi phục dữ liệu | 25 phút |
| Đối soát + smoke test | 10 phút |
| Chuyển traffic/cấu hình | 5 phút |
| **Tổng** | **70 phút** |

Nếu RTO chỉ 60 phút, kế hoạch chưa đủ. Có thể tối ưu bằng **warm standby, tự động hóa, tập dượt, replication hoặc thực hiện tác vụ song song**. Trong thực tế, những bước có thể chạy song song khiến tổng thời gian theo **critical path**, không đơn thuần là cộng tất cả job times. Khi tính, hãy vẽ dependencies và dùng thời gian đo thực tế.

## 4. Backup, high availability, replication và disaster recovery khác nhau

| Cơ chế | Bài toán chính | Không tự bảo đảm |
|---|---|---|
| Backup theo điểm thời gian | Phục hồi sau xóa nhầm, lỗi logic, mã độc | RTO ngắn hoặc mất dữ liệu rất thấp |
| Snapshot | Lưu trạng thái đĩa tại một mốc | Tính nhất quán ứng dụng nếu không phối hợp |
| PITR (point-in-time recovery) | Chọn mốc dữ liệu gần sự cố từ full/log backups | Phục hồi ứng dụng/route/secret nhanh |
| Replication cùng vùng/AZ | Có bản sao cho lỗi node/disk | Tránh xóa nhầm lan sang replica |
| Cross-region replication | Duy trì bản sao vùng khác | RPO bằng 0 hoặc chống lỗi logic được replicate |
| High availability (HA) | Giảm gián đoạn khi component hỏng | Backup dữ liệu lịch sử |
| Warm standby | Có hạ tầng phụ đã chuẩn bị | Tự động failover đúng dữ liệu và quyền |
| Active-active | Nhiều nơi phục vụ đồng thời | Xử lý xung đột ghi và tính nhất quán |
| DR plan / runbook | Khôi phục end-to-end khi sự cố | Đạt RTO nếu chưa diễn tập |

**Backup không phải HA; replication không phải backup.** Ví dụ nếu một câu SQL vô tình xóa dữ liệu, replica DB có thể sao chép ngay lệnh xóa. Phải có điểm phục hồi tách khỏi dòng thay đổi và được giữ đủ lâu.

Với OSS, **cross-region replication (CRR) là bất đồng bộ** và có thể đồng bộ thao tác xóa/ghi đè theo cấu hình. Vì thế CRR giúp có bản sao ở region khác nhưng không thay cho versioning/backup độc lập để phục hồi lỗi logic. ([Tài liệu OSS CRR](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-overview/))

## 5. Bắt đầu từ Business Impact Analysis (BIA)

### 5.1. Đánh giá tác động theo hành trình người dùng

Không bắt đầu bằng danh sách “có bao nhiêu ECS instances”. Bắt đầu bằng những điều hệ thống phục vụ:

- Khách hàng tạo đơn hàng và nhận xác nhận.
- Khách hàng đăng nhập và kiểm tra lịch sử mua.
- Khách hàng tải hóa đơn.
- Kế toán chốt doanh thu hoặc hoàn tiền.
- Nhân viên xử lý vận hành tồn kho.
- Dịch vụ gửi email/SMS hoặc cập nhật search index.

Với mỗi hành trình, phỏng vấn **product owner, data owner, vận hành, pháp chế/compliance và đội kỹ thuật**:

1. Nếu dịch vụ không hoạt động 5 phút, 1 giờ, 4 giờ, 1 ngày thì sao?
2. Có mất tiền, đơn hàng, dữ liệu không thể tái tạo, bằng chứng pháp lý hoặc niềm tin khách hàng không?
3. Những tác vụ nào có thể xử lý thủ công hoặc nhận hàng đợi để làm sau?
4. Mùa cao điểm, kỳ chốt sổ hoặc giờ thanh toán có làm tăng tác động không?
5. Có bắt buộc phục hồi dữ liệu ở đúng region/quốc gia không?
6. Khách hàng/hợp đồng yêu cầu thông báo sự cố hay khôi phục trong thời gian nào?
7. Có thể tạm chạy ở chế độ read-only hoặc degrade một phần hay không?

### 5.2. Bảng BIA minh họa

| Hành trình | Tác động khi ngừng | Chấp nhận mất dữ liệu | RTO đề xuất | RPO đề xuất |
|---|---|---:|---:|---:|
| Đặt đơn hàng | Mất giao dịch/doanh thu, khó đối soát | Rất thấp | 30 phút | 5 phút |
| Cập nhật thanh toán | Mất hoặc trùng trạng thái tài chính | Gần như không chấp nhận mất giao dịch đã xác nhận | 15 phút | Xấp xỉ 0 đối với trạng thái xác nhận |
| Đăng nhập | Không vào được ứng dụng | Cần khôi phục dữ liệu danh tính nhất quán | 60 phút | 15 phút |
| Xem catalog | Không xem được sản phẩm | Có thể tái tạo từ nguồn chính | 4 giờ | 24 giờ |
| Tải hóa đơn | Trễ quyền truy cập tài liệu | Không được mất tài liệu đã phát hành | 4 giờ | Rất thấp / theo nguồn |
| Dashboard phân tích | Trễ báo cáo, không chặn checkout | Có thể tính lại | 24 giờ | 24 giờ |
| Search index | Tìm kiếm bị ảnh hưởng | Có thể reindex | 6 giờ | Theo dữ liệu gốc |

**Đây là mục tiêu giả định phục vụ học tập, không phải tiêu chuẩn Alibaba Cloud.** Mục tiêu “RPO xấp xỉ 0” đặc biệt tốn kém và phải được định nghĩa theo kiến trúc đồng bộ/độ tin cậy của hệ thống giao dịch; không thể suy ra chỉ vì bật backup tự động.

### 5.3. Phân lớp ưu tiên

Một cách phân tier:

- **Tier 0 — Critical:** luồng thanh toán, tạo đơn hoặc dữ liệu không thể mất; cần kế hoạch khôi phục và đối soát mạnh.
- **Tier 1 — High:** đăng nhập, xuất hóa đơn, chức năng phụ thuộc trực tiếp vào khách hàng; có thể cho phép gián đoạn ngắn.
- **Tier 2 — Medium:** báo cáo, indexing hoặc dịch vụ có cách thay thế tạm.
- **Tier 3 — Low:** dữ liệu tổng hợp/tái tạo được, dịch vụ thử nghiệm, cache không phải nguồn chân lý.

Tier là **phân loại ưu tiên**, không tự động ấn định RPO/RTO. Mục tiêu cuối phải được owner phê duyệt và chứng minh bằng diễn tập.

## 6. Phạm vi cần bảo vệ: đừng chỉ ghi tên database

### 6.1. Inventory theo tính chất dữ liệu

| Loại | Ví dụ | Cần backup hay tái tạo? | Câu hỏi bổ sung |
|---|---|---|---|
| Dữ liệu giao dịch chính | RDS orders/payments | Backup/PITR + consistency | Có bản ghi nào đã xác nhận với client? |
| File không thể tái tạo | OSS invoice/source document | Versioning/backup tùy rủi ro | Có retention và quyền phục hồi? |
| Dữ liệu trạng thái phiên | Redis/Tair, session store | Tùy RTO và khả năng tái đăng nhập | Mất session có chấp nhận được? |
| Queue/event backlog | Message queue, outbox, DLQ | Bảo vệ trạng thái/durable replay | Có mất hoặc xử lý trùng sự kiện? |
| Dữ liệu tác vụ nền | Job state, workflow checkpoint | Lưu bền vững, khôi phục trạng thái | Có retry/idempotency? |
| Cache | In-memory cache | Có thể tái tạo, thường không backup | Thời gian warm-up ảnh hưởng RTO? |
| Search index | OpenSearch/Elasticsearch | Snapshot hoặc reindex | Reindex mất bao lâu? |
| Image/artifact | ACR container image | Có provenance và retention | Digest cũ phục vụ rollback có còn? |
| IaC/config | ROS/Terraform, Helm, GitOps | Version control và backup độc lập | Có đủ quyền tái tạo hạ tầng? |
| Secret/crypto keys | KMS, certificate, access credential | Kế hoạch recovery/rotation riêng | Mất khóa có khiến backup vô dụng? |
| Audit/observability | ActionTrail, SLS logs, metrics | Lưu theo retention/tuân thủ | Có yêu cầu điều tra hậu sự cố? |
| Account/DNS/network | RAM, DNS, VPC, ALB, routes | IaC + access recovery runbook | Ai có quyền đổi routing khi khẩn cấp? |
| Cấu hình external | Đối tác thanh toán, webhook, IdP | Tài liệu + quy trình khôi phục | Phụ thuộc dịch vụ ngoài ra sao? |

### 6.2. Source of truth và dữ liệu dẫn xuất

Hãy phân loại:

- **Source of truth:** không có bản gốc nào khác để tái tạo chính xác, ví dụ đơn hàng đã xác nhận trong DB.
- **Derived/rebuildable:** có thể tạo lại từ source of truth, ví dụ search index, cache hoặc báo cáo tổng hợp.
- **Transient:** hàng đợi, session, job đang chạy; có thể mất một phần nếu đã được doanh nghiệp phê duyệt.
- **Compliance record:** dữ liệu pháp lý/audit có yêu cầu lưu riêng và giữ lâu.
- **Secret/key material:** không phải dữ liệu kinh doanh, nhưng thiếu chúng có thể làm mọi hệ thống ngừng hoạt động.

Một dữ liệu “có thể tái tạo” chưa chắc không cần bảo vệ. Nếu reindex hàng chục triệu bản ghi mất hai ngày mà RTO search chỉ 30 phút, bạn vẫn cần snapshot hoặc bản sao gần sẵn sàng.

### 6.3. Data lifecycle và bản sao phụ

Đừng bỏ sót:

- Backup và snapshot trước đó.
- Object versions trong OSS.
- DB replica, reporting database, downstream event consumers.
- SLS logs có chứa payload hoặc PII.
- Dữ liệu staging/test copy từ production.
- Hóa đơn/tệp được gửi cho bên thứ ba.
- Artifact exports, kho dữ liệu và backup ngoài cloud.
- Tài liệu audit phải giữ theo chính sách.

Phạm vi bảo vệ cũng phải phù hợp yêu cầu **xóa dữ liệu, retention và data residency**. Giữ bản sao mãi mãi “để an toàn” có thể làm tăng chi phí và tạo rủi ro tuân thủ.

## 7. Dependency map: phục hồi đúng thứ tự

### 7.1. Ví dụ hệ thống checkout

~~~mermaid
flowchart LR
    USER["Khách hàng"] --> DNS["DNS / ALB / TLS"]
    DNS --> APP["ACK: checkout-api"]
    APP --> DB[("RDS orders")]
    APP --> OBJ[("OSS invoices")]
    APP --> Q["Queue / event bus"]
    Q --> WORK["ACK worker"]
    APP --> IAM["RAM / STS / KMS / Secrets"]
    APP --> CONFIG["Helm / GitOps / service discovery"]
    APP --> OBS["SLS / ARMS / Prometheus"]
    CI["Git + ACR images"] --> APP
~~~

Khôi phục **RDS** không đủ nếu ứng dụng không có image đã ký, không truy xuất được secret, security group chặn kết nối hoặc DNS/ALB vẫn trỏ về địa chỉ cũ.

### 7.2. Các dependency thường bị quên

1. **RAM / quyền phục hồi:** người trực có được tạo instance, đọc backup, dùng key, đổi DNS và cập nhật ACK không?
2. **KMS key:** backup mã hóa có thể không giải mã nếu key bị vô hiệu hóa, chính sách sai hoặc không còn quyền.
3. **Network:** VPC/vSwitch/CIDR, Security Group, NAT, PrivateLink, ALB listener, DNS và chứng chỉ TLS.
4. **Artifact:** ACR registry, container digest, source Git, toolchain, Helm chart và GitOps repository.
5. **Cấu hình ứng dụng:** ConfigMap, external config, migration scripts, feature flags và integration endpoints.
6. **Dữ liệu liên kết:** RDS order IDs, OSS invoice IDs, queue offsets, outbox records và trạng thái thanh toán.
7. **Quan sát vận hành:** alerts, logs, dashboards và khả năng xác nhận dữ liệu/luồng người dùng sau restore.
8. **Con người và liên lạc:** runbook, quyền on-call, phương án khi identity provider hoặc ticketing system gặp sự cố.

Một dependency có thể là **single point of recovery failure** dù nó không lưu dữ liệu người dùng trực tiếp.

### 7.3. Khôi phục theo critical path

~~~mermaid
flowchart TD
    A["Xác nhận incident + chọn recovery point"] --> B["Khôi phục mạng, IAM và KMS access"]
    B --> C["Khôi phục RDS / OSS / queue state"]
    B --> D["Tái tạo ACK/compute + pull artifact"]
    C --> E["Đối soát dữ liệu giữa các hệ"]
    D --> F["Khởi động app / workers"]
    E --> F
    F --> G["Cấu hình ALB/DNS / mở traffic"]
    G --> H["Smoke tests + SLI/SLO xác nhận"]
~~~

Các bước C và D có thể chạy song song khi đáp ứng dependencies. Phải đo **đường dài nhất đến chức năng sẵn sàng**, không chỉ thời gian restore của một DB.

## 8. Chọn ranh giới failure domain

### 8.1. Những kịch bản khác nhau

| Kịch bản | Phạm vi hỏng | Kiểu khôi phục thường phù hợp |
|---|---|---|
| Xóa nhầm một đơn hàng | Bản ghi logic | PITR, table restore hoặc nghiệp vụ đối soát |
| Một Pod Java bị crash | Một workload | ACK self-healing, không cần restore DB |
| Một ECS disk lỗi | Disk/instance | Snapshot/Cloud Backup, thay disk hoặc instance |
| Cấu hình Security Group sai | Network access | Rollback IaC/config, không restore dữ liệu |
| Mất một AZ | Nhiều thành phần cùng AZ | Multi-zone HA/failover nếu đã thiết kế |
| Region ngừng hoạt động | Toàn bộ region | Cross-region DR với dữ liệu, compute, DNS và quyền |
| Ransomware/credential bị lộ | Nhiều bản sao hoặc control plane | Isolation, backup được bảo vệ, key rotation, forensic |
| Người vận hành xóa bucket | Object data/metadata | Versioning, backup, controls chống xóa |
| Release gây schema corruption | App + DB data | PITR/restore và đối soát tương thích schema |
| IdP/DNS bên ngoài hỏng | External dependency | Recovery access và phương án routing dự phòng |

Với một fault domain **AZ**, nhân bản dịch vụ trong cùng AZ không đủ. Với lỗi **logic**, cross-region replication có thể sao chép lỗi nhanh hơn việc đội vận hành phát hiện. Kịch bản phải phù hợp khả năng phục hồi và phương án bảo vệ.

### 8.2. Chọn mục tiêu theo kịch bản

Một hệ thống có thể có:

- RTO **5 phút** cho lỗi Pod đơn lẻ nhờ Kubernetes tự khởi động lại.
- RTO **30 phút** cho một instance DB hỏng nhờ HA/failover.
- RTO **4 giờ** cho mất region nếu cần chuyển sang môi trường DR chưa nóng.
- RPO **0–vài phút** cho lỗi primary DB tùy kiến trúc replication.
- RPO **15 phút** cho khôi phục xóa nhầm bằng PITR.
- RPO **24 giờ** cho báo cáo có thể tính lại.

Các ngưỡng trên **chỉ minh họa**. Không ghi một RPO/RTO duy nhất vào biểu đồ mà bỏ qua loại sự cố được đo.

## 9. Mô hình chọn mức bảo vệ từ RPO và RTO

### 9.1. Bậc năng lực phục hồi

| Nhu cầu | Phương án tham khảo | Ưu điểm | Đánh đổi |
|---|---|---|---|
| RPO theo ngày, RTO nhiều giờ | Daily backups + restore runbook | Chi phí tương đối thấp | Có thể mất dữ liệu và restore lâu |
| RPO theo giờ, RTO vài giờ | Backup dày hơn, automated restore | Dễ quản lý hơn | Tốn backup/storage và vẫn cần kiểm chứng |
| RPO phút, RTO giờ | Full + continuous logs/PITR, IaC recovery | Khôi phục gần thời điểm lỗi | Cần log chain, phối hợp dữ liệu, automation |
| RPO phút, RTO phút | HA/replication + warm standby | Giảm thời gian chuyển dịch vụ | Chi phí, sự phức tạp, rủi ro truyền lỗi |
| RPO gần 0, RTO rất ngắn | Thiết kế đồng bộ/HA và nghiệp vụ chịu lỗi | Chất lượng cao nếu khả thi | Rất tốn kém, tăng độ phức tạp và trade-off độ trễ |

Không suy ra “backup mỗi 15 phút chắc chắn đạt RPO 15 phút”: thời gian thực thi, backup thất bại, consistency và lệch lịch có thể làm điểm phục hồi cũ hơn. Cần giám sát **tuổi recovery point cuối cùng có thể restore**.

### 9.2. Bài toán ngân sách

Khi RPO/RTO càng chặt, hệ thống có thể cần:

- Nhiều backup, storage và retention.
- Log backup/PITR được giữ liên tục.
- Multi-zone hoặc cross-region replication.
- Compute/DB standby đã cấp sẵn.
- Network, NAT, ALB, DNS, certificate và KMS key sẵn ở site DR.
- Test và diễn tập thường xuyên.
- Dung lượng xử lý backlog sau failover.
- Nhân sự trực, tự động hóa và giám sát đa region.

Doanh nghiệp nên so sánh **chi phí biện pháp bảo vệ** với **thiệt hại kỳ vọng do outage hoặc mất dữ liệu**. Không chọn RPO 0 chỉ vì nghe “an toàn nhất” khi tác động không tương xứng; cũng không chọn RPO 24 giờ cho giao dịch tài chính đã cam kết với khách hàng chỉ vì muốn giảm chi phí.

## 10. Mapping khả năng Alibaba Cloud vào yêu cầu bảo vệ

### 10.1. ApsaraDB RDS: backup và point-in-time recovery

Với RDS MySQL, backup dữ liệu và log backup/PITR là những cơ chế quan trọng. Nếu chỉ có backup dữ liệu, bạn thường chỉ khôi phục đến thời điểm có backup. Nếu muốn chọn một thời điểm cụ thể giữa các bản full backup, cần log backup/PITR cùng phạm vi thời gian khôi phục hợp lệ, tùy phiên bản/edition/cấu hình. ([RDS backup](https://www.alibabacloud.com/help/en/rds/support/backup-and-restoration-4); [RDS PITR](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/any-point-in-time-recovery-protection))

Các kiểm tra:

1. Đúng RDS engine, edition, instance, region và chế độ backup.
2. Có đủ **full backup và chuỗi logs liên tục** khi cần PITR.
3. Recovery window đã cấu hình đủ cho tình huống phát hiện muộn.
4. Backup retention và log retention phù hợp nhu cầu phục hồi, không bị hết hạn trước khi phát hiện lỗi.
5. Quyền tạo restore instance, kết nối và đọc KMS key đã được kiểm tra.
6. Thực hành restore tới **instance mới hoặc môi trường cô lập** theo chức năng hỗ trợ; không làm mất dữ liệu nguồn.
7. Kiểm tra database/table-level recovery có sẵn cho edition/storage engine đang dùng hay không.
8. Có quy trình so sánh dữ liệu và chuyển ứng dụng sang DB đã phục hồi.

Tài liệu Alibaba Cloud về **RDS MySQL full restore** nêu quy trình khôi phục tạo instance mới và không ghi đè instance nguồn trong phương án full restore; các chế độ phục hồi theo database/table có giới hạn khác nhau. Cần đối chiếu tài liệu đúng engine/edition trước thao tác. ([RDS MySQL full restore](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-full-data-of-an-apsaradb-rds-for-mysql-instance); [Database/table restore](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-individual-databases-and-tables-of-an-apsaradb-rds-for-mysql-instance))

**Quan trọng:** Log backup/PITR giảm khoảng mất dữ liệu có thể khôi phục, nhưng không tự bảo đảm RTO ngắn. Việc provision DB, apply logs, kiểm tra integrity và chuyển kết nối có thể tốn đáng kể thời gian.

### 10.2. ECS: snapshot, image và Cloud Backup

Alibaba Cloud ECS hỗ trợ snapshot cho cloud disks, image, Cloud Backup và một số giải pháp replication/disaster recovery. Snapshot dùng để phục hồi dữ liệu về mốc trước đó, nhưng không thay thế ứng dụng quiescing hoặc phương thức backup có application consistency khi DB đang ghi dữ liệu. ([Tài liệu ECS DR](https://www.alibabacloud.com/help/en/ecs/user-guide/disaster-recovery-solutions))

**Cloud Backup ECS instance backup** dùng snapshot service để tạo điểm khôi phục, có phương án restore/clone; phạm vi đĩa và loại consistency có giới hạn theo cấu hình và loại disk. **Local disks không nằm trong phạm vi ECS instance backup dạng này**; nếu có dữ liệu cần bảo vệ trên local disk, phải dùng phương án khác phù hợp. ([Cloud Backup ECS](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-ecs-instances); [ECS backup vs snapshot](https://www.alibabacloud.com/help/en/cloud-backup/support/what-are-the-differences-between-ecs-instance-backup-and-the-snapshot-service))

Những câu hỏi bắt buộc:

- Dữ liệu quan trọng nằm trên system disk, data disk, local disk hay NAS?
- Backup policy có bao phủ cả đĩa mới được gắn sau đó không?
- Các disk có cần **group consistency** hoặc ứng dụng quiescing?
- Snapshot phục hồi vào instance cũ hay phải clone instance mới?
- VPC/security group/IP/hostname/agent/config có cần tạo lại không?
- Có bị chặn bởi quyền KMS hoặc policy tài khoản khi restore không?
- Có đang cấu hình đồng thời hai chính sách snapshot chồng nhau gây xung đột không?

Đừng dùng snapshot disk để tuyên bố có backup giao dịch DB nhất quán nếu chưa kiểm chứng cơ chế backup phù hợp với engine.

### 10.3. OSS: versioning, backup và cross-region replication

OSS **Versioning** lưu lại các phiên bản object trước đó khi object bị ghi đè/xóa, giúp khôi phục lỗi thao tác. Các phiên bản cũ vẫn có chi phí lưu trữ và cần lifecycle policy phù hợp. ([Tài liệu OSS Versioning](https://www.alibabacloud.com/help/en/oss/user-guide/overview-78/))

**Cross-region replication** sao chép object bất đồng bộ sang bucket ở region khác, có thể giúp ứng phó lỗi region. Tuy nhiên, replication lag và việc thao tác xóa/ghi đè có được replicate hay không phụ thuộc cấu hình. Đừng coi CRR là bản backup bất biến hoàn toàn độc lập. ([Tài liệu OSS CRR](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-overview/))

Checklist:

- Bucket chứa dữ liệu thật nào là **source of truth**?
- Có bật versioning từ trước khi xảy ra xóa nhầm không?
- Retention của các object versions đủ dài không?
- Có cross-region replica theo yêu cầu data residency không?
- RPO có xem xét replication lag thực tế không?
- Bản sao có thể bị xóa/sửa bởi cùng credential bị xâm phạm không?
- Có chiến lược bảo vệ trước ransomware, quyền DeleteObject và thay bucket policy không?
- Khi restore object cũ, ứng dụng có tham chiếu đúng key, version hoặc metadata cần thiết không?

### 10.4. ACK: stateless workload và stateful volumes

ACK giúp khởi tạo lại Pods hoặc mở rộng số replica nhưng **Kubernetes Deployment/ReplicaSet không phải bản sao dữ liệu**. Cần tách:

- **Stateless:** Java container, manifest, ConfigMap, images và deployment configuration có thể tái tạo từ GitOps, ACR và secret store.
- **Stateful:** PersistentVolume, PVC, databases chạy trong Kubernetes, message state hoặc file upload trên volume cần giải pháp backup đúng storage type/CSI.
- **Cluster control-plane settings:** RBAC, ServiceAccount, NetworkPolicy, CRDs, webhook, admission policy, resource quota và secrets.
- **External dependencies:** RDS, OSS, KMS, DNS, ALB và event services không nằm trong một bản backup cluster thuần túy.

Khi RTO thấp, lưu sẵn image digest, charts/manifests, credentials và capacity ở region/AZ phục hồi; không chờ download hoặc build mới toàn bộ trong lúc incident.

### 10.5. Cloud Backup, NAS và self-managed databases

Cloud Backup có nhiều cách backup tùy workload: ECS instance, file, một số database trên ECS và các dịch vụ lưu trữ được hỗ trợ. Cần chọn đúng tính năng backup, loại agent, vùng, billing và restore destination cho từng loại dữ liệu. ([Cloud Backup ECS overview](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/ecs-backup-overview))

Nếu dùng NAS, không mặc định snapshot ECS chứa nội dung filesystem mạng; nếu dùng DB tự quản lý trên ECS, cần database-aware backup thay vì chỉ copy đĩa khi DB đang ghi. ([Cloud Backup NAS](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-nas-files-use-the-hbr-client-for-ecs-file-backup-to-back-up-smb-file-systems); [ECS file backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-files-from-ecs-instances))

## 11. Xác định RPO/RTO cho hệ thống có nhiều nguồn dữ liệu

### 11.1. Vấn đề nhất quán giữa RDS, OSS và event bus

Một giao dịch đặt hàng có thể tạo:

1. Bản ghi order và order_items trong RDS.
2. Event OrderCreated trong outbox/queue.
3. File hóa đơn trên OSS.
4. Email xác nhận và trạng thái thanh toán ở đối tác.
5. Search index hoặc báo cáo phân tích.

Nếu RDS được restore về 13:55 nhưng OSS còn dữ liệu tới 14:00, trong khi queue bị restore về 13:50, hệ thống có thể gặp:

- Hóa đơn tồn tại nhưng không có order tương ứng.
- Order đã xác nhận nhưng email hoặc event chưa gửi.
- Event cũ được replay gây trùng thao tác.
- Người dùng thanh toán thành công nhưng ứng dụng không có trạng thái.
- Search index chứa dữ liệu không còn tồn tại trong database.

**RPO hệ thống** phải được xét theo sự nhất quán của những thành phần cần thiết để hành trình kinh doanh hoạt động, không lấy RPO nhỏ nhất của từng resource.

### 11.2. Kỹ thuật giảm rủi ro dữ liệu lệch

- **Transactional outbox:** lưu business change và event intent trong cùng giao dịch DB, sau đó phát event có thể replay.
- **Idempotency key:** xử lý event/HTTP retry nhiều lần mà không tạo giao dịch trùng.
- **Reconciliation:** đối soát với provider thanh toán, kho hoặc bản ghi gốc khi phục hồi.
- **Immutable event ID / audit trail:** xác định giao dịch đã được xử lý trước đó.
- **Application-level checkpoint:** ghi mốc/cutover được kiểm chứng cho nhiều hệ thống.
- **Read-only recovery mode:** tạm không chấp nhận writes mới cho tới khi dữ liệu đạt trạng thái nhất quán.
- **Controlled replay:** kiểm soát thứ tự, dead-letter queue và lượng replay sau phục hồi.

Không bật tất cả kỹ thuật cho mọi hệ thống; lựa chọn theo BIA, thiết kế giao dịch và độ phức tạp hợp lý.

### 11.3. Định nghĩa “mất giao dịch” theo trải nghiệm khách hàng

Với thanh toán, có thể không chấp nhận mất một giao dịch đã được xác nhận. RPO ở lớp **trạng thái nghiệp vụ đã xác nhận** vì vậy có thể đòi hỏi đối soát với ledger bên ngoài hoặc log bền vững, ngay cả khi bản DB nội bộ có RPO vài phút.

Hãy ghi rõ RPO áp dụng cho **committed transaction, acknowledged operation, event payload hay file đã phát hành**. Nếu chỉ ghi “RPO = 5 phút” cho một DB, team khác có thể hiểu sai rằng mọi trạng thái thanh toán đều có thể mất 5 phút.

## 12. Ước lượng dung lượng backup và cửa sổ khôi phục

### 12.1. Dữ liệu và tốc độ tăng trưởng

Ví dụ hệ thống có:

| Loại dữ liệu | Dung lượng ban đầu | Tăng trưởng giả định | Đặc điểm |
|---|---:|---:|---|
| RDS orders | 600 GB | 15 GB/ngày | Giao dịch, index, logs |
| OSS invoices | 3 TB | 20 GB/ngày | Nhiều object, retention dài |
| Queue/outbox | 10 GB | Phụ thuộc backlog | Có thể replay/expire |
| Search index | 400 GB | 5 GB/ngày | Có thể reindex |
| App/config | 2 GB | Thấp | Source + artifact từ registry |

Các số trên giả định. Capacity planning nên tính:

- Dung lượng full backup, incremental blocks/logs.
- Dữ liệu phát sinh trong retention.
- Compression/deduplication **nếu** tính năng hỗ trợ.
- Object versions và bản sao cross-region.
- Temporary recovery instance, disk, network egress.
- Băng thông đọc/ghi, IOPS và thời gian provisioning.
- Dung lượng cần để restore **song song** thay vì chờ từng tài nguyên.

### 12.2. Công thức gần đúng cho khối lượng

Với bản sao full \(F\), lượng thay đổi mỗi ngày \(D\), retention \(n\) ngày:

\[
\mathrm{EstimatedBackupStorage}\approx F + nD
\]

Đây chỉ là mô hình sơ bộ **một full và incremental khác biệt**. Dung lượng thực tế phụ thuộc deduplication/compression, lịch full backup, snapshot semantics, metadata, log retention và vùng đích.

Ví dụ \(F=600\,GB\), \(D=15\,GB/ngày\), \(n=30\):

\[
600 + 30\times15 = 1050\,GB
\]

Không dùng kết quả này làm báo giá chính thức cho RDS hoặc Cloud Backup; hãy xem billing model và số liệu đo thực tế theo region/tính năng.

### 12.3. Throughput và RTO

Nếu cần khôi phục 600 GB qua đường dẫn đạt **100 MB/s** thực tế, riêng truyền dữ liệu có thể mất khoảng:

\[
600\times1000/100 = 6000\,s \approx 100\,phút
\]

Ngay cả chưa tính provisioning, apply logs, restore indexes và verification, mô hình này đã không đáp ứng RTO 60 phút. Nếu storage/provider dùng snapshot/clone/instant restore, thời gian có thể khác xa mô hình copy toàn bộ; **phải đo trên hệ thống thực tế**.

Bài học: RTO không thể chốt chỉ bằng một con số mong muốn, mà cần chứng minh về throughput, dependency và thời gian diễn tập.

## 13. Backup frequency, retention và recovery window

### 13.1. RPO khác retention

- **RPO 15 phút**: cho biết có thể mất tối đa 15 phút dữ liệu mới.
- **Retention 30 ngày**: cho biết cần có các điểm khôi phục thuộc phạm vi 30 ngày gần đây.
- **Backup frequency**: bao lâu tạo một backup mới.
- **Recovery window**: khoảng thời gian có thể chọn để restore thực tế, thường phụ thuộc full backup + log chain + retention.

Một dịch vụ có thể backup mỗi 5 phút nhưng chỉ giữ 24 giờ. Nếu phát hiện corruption sau 7 ngày, bạn có thể không có điểm sạch để phục hồi. Ngược lại, giữ backup 1 năm nhưng chỉ backup mỗi tuần sẽ cho độ phủ lịch sử dài mà RPO rất kém.

### 13.2. Chính sách retention theo lớp

Ví dụ minh họa, cần approval từ data owner/compliance:

| Lớp | Retention giả định | Mục đích |
|---|---:|---|
| Log/PITR ngắn hạn | 7–14 ngày | Chọn mốc gần sự cố |
| Backup vận hành | 30 ngày | Lỗi thao tác/ứng dụng phát hiện trong tháng |
| Backup dài hạn | 6–12 tháng | Đối soát, audit hoặc quy trình nghiệp vụ |
| Bản sao DR cross-region | Theo kịch bản region failure | Khôi phục site dự phòng |
| OSS versioning | Theo lifecycle riêng | Phục hồi overwrite/delete |

Các khoảng trên không phải nghĩa vụ pháp lý mặc định. Với dữ liệu cá nhân, chính sách xóa và thời hạn lưu phải đáp ứng quy định hợp lệ, kể cả các bản sao lưu.

### 13.3. Backup protection và anti-ransomware

Ransomware có thể xóa hoặc mã hóa dữ liệu thật rồi sử dụng cùng credential để xóa cả backup. Vì vậy khi rủi ro yêu cầu:

- Quyền xóa backup/vault, thay retention và disable logs được tách khỏi quyền vận hành ứng dụng.
- Bản sao được lưu ở account/region hoặc trust boundary riêng khi kiến trúc hỗ trợ.
- Sử dụng khóa mã hóa và cơ chế immutable/WORM/retention lock **nếu dịch vụ cụ thể hỗ trợ**.
- Có cảnh báo backup job failed, retention thay đổi, quyền RAM bất thường.
- Không chỉ có bản sao đồng bộ vì xóa nhầm có thể đồng bộ nhanh sang destination.
- Có bộ tài liệu khôi phục và break-glass access khi production IAM bị ảnh hưởng.

Không tự khẳng định mọi backup của Alibaba Cloud đều bất biến. Phải xác minh chính sách vault/bucket, thời hạn khóa và các thao tác thực sự bị từ chối.

## 14. Chọn mục tiêu và người sở hữu theo ma trận

### 14.1. Mẫu Recovery Objective Register

| Trường | Ví dụ checkout |
|---|---|
| Service / journey | checkout-api / create order |
| Business owner | Head of commerce |
| Technical owner | Checkout + Platform |
| Data owner | Order data steward |
| Tier | Critical |
| Failure scenario | Xóa nhầm bảng orders trong RDS |
| RPO target | 5 phút (giả định) |
| RTO target | 60 phút (giả định) |
| Recovery unit | RDS orders DB + app + outbox |
| Dependencies | KMS, VPC, RAM, ACR image, queue, ALB |
| Primary region | Region triển khai chính |
| Recovery location | DB restore vào môi trường cô lập hoặc DR region |
| Method | Full backup + log/PITR + application reconciliation |
| Retention | Theo chính sách đã phê duyệt |
| Success criteria | API tạo đơn, dữ liệu nhất quán, không duplicate |
| Test frequency | Hàng quý và khi thay đổi quan trọng (ví dụ) |
| Last test | Timestamp và test report |
| Achieved RPO/RTO | Đo trong diễn tập, không phải con số cấu hình |
| Open gaps | Restore time chưa đạt / mất event backlog |
| Approved by | Business + risk/data owner |

### 14.2. Owner nào quyết định mục tiêu?

- **Business owner** chấp nhận tác động, chọn độ ưu tiên và ngân sách.
- **Data owner/compliance** quyết định yêu cầu lưu, xóa, locality và mức mất dữ liệu.
- **Architecture/platform/DBA** đánh giá khả thi kỹ thuật và phương án triển khai.
- **SRE/on-call** xây dựng automation, monitoring và runbook; thực hiện game day.
- **Security** đánh giá backup protection, quyền, encryption và risk acceptance.
- **Release manager** kiểm tra rủi ro thay đổi và bảo đảm tài liệu DR không quá hạn.

Không để một admin cloud tự đặt RPO/RTO vì dịch vụ hỗ trợ backup “mỗi N giờ”. RPO/RTO xuất phát từ nhu cầu nghiệp vụ rồi mới chọn cloud service, không ngược lại.

## 15. Bước khảo sát thực tế trên Alibaba Cloud

### 15.1. Điều gì cần thu thập?

Với mỗi resource trong phạm vi, ghi:

1. Account alias/region/resource ID.
2. Tên dịch vụ/engine/edition và version.
3. Vị trí dữ liệu, storage type, backup scope.
4. Thời gian **backup thành công gần nhất** và điểm khôi phục hợp lệ mới nhất.
5. Lịch backup, retention, log backup và PITR.
6. Region/AZ lưu bản sao, có replication lag hay không.
7. Quyền RAM/KMS cần để restore; trạng thái key.
8. Khoảng thời gian và dung lượng restore đo từ lần thử gần nhất.
9. Kết quả đối soát dữ liệu và kiểm tra ứng dụng.
10. Người chịu trách nhiệm, ticket mở và ngày thử tiếp theo.

### 15.2. Ví dụ review RDS MySQL

Trong RDS console, chọn đúng instance và xem **Backup and Recovery** hoặc phần chính sách tương ứng với giao diện đang dùng:

- Full/data backup đã bật và có bản thành công.
- Log backups/PITR đáp ứng recovery window.
- Vùng thời gian khôi phục có thể chọn và backup set còn hiệu lực.
- Retention/log retention và khả năng restore vào instance mới.
- KMS encryption/credential và mạng kết nối của restored instance.
- Metrics, failure notifications và audit cần thiết.

Các tính năng chính xác phụ thuộc engine/version/edition. Với RDS MySQL, tài liệu backup nêu log backup/PITR phải có chuỗi hợp lệ khi muốn khôi phục về thời điểm giữa các full backups. ([RDS MySQL full backup](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/full-backup))

### 15.3. Ví dụ review ECS

Xác định disk nào cần snapshot/backup, backup policy và điểm khôi phục. Với instance nhiều disk, kiểm tra consistency yêu cầu. Nếu dựa vào Cloud Backup ECS instance, tìm hiểu phương án restore/clone và giới hạn với local disks. Đừng giả định cloud disk snapshot bao gồm files lưu trên NAS mount. ([Cloud Backup ECS instance](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-ecs-instances); [ECS backup overview](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/ecs-backup-overview))

### 15.4. Ví dụ review OSS

Kiểm tra bucket versioning, object retention/lifecycle, access control, CRR, monitoring lag, storage class và quyền đọc version cũ. Việc một bucket đặt ở nhiều AZ không phải bằng chứng đủ cho yêu cầu DR cross-region.

### 15.5. Tính “backup freshness”

Đo liên tục:

\[
\mathrm{RecoveryPointAge} =
T_{\mathrm{now}} - T_{\mathrm{latest\ usable\ recovery\ point}}
\]

Nếu RPO 15 phút và hệ thống báo điểm gần nhất đã cũ 25 phút, cần cảnh báo dù các backup jobs trước đó đều thành công. Khi không có telemetry hoặc backup không được thử, trạng thái nên là **UNKNOWN/NEEDS_REVIEW**, không coi là PASS.

## 16. Chiến lược recovery theo cấp độ dịch vụ

### 16.1. Tier Critical: đơn hàng/thanhtoán

Yêu cầu thường gặp:

- Full + log/PITR cho dữ liệu giao dịch (nếu engine hỗ trợ).
- HA/replication theo AZ và phương án lỗi region khi BIA yêu cầu.
- Outbox/idempotency/reconciliation để chống mất/trùng event.
- Backup/KMS/credential được bảo vệ độc lập.
- Restore drill và cutover automation với success criteria nghiệp vụ.
- Theo dõi replication lag, backup freshness và failover readiness.

**RPO xấp xỉ 0** không tự đạt được chỉ vì database chạy Multi-AZ. Cần chứng minh write acknowledgement semantics, replication mode, kịch bản failover và trạng thái downstream.

### 16.2. Tier High: hóa đơn, danh tính

- OSS versioning và bảo vệ thao tác xóa khi phù hợp.
- Recovery of object versions, bucket policy, access controls.
- Bản sao cross-region nếu failure domain vùng là yêu cầu.
- Tái tạo IdP/config/secret và quyền ở môi trường khôi phục.
- Negative access tests sau restore: không được làm lộ hóa đơn người khác.

### 16.3. Tier Medium/Low: cache, report, search

- Phân biệt dữ liệu thật và kết quả tính toán.
- Xác nhận thời gian reindex/rebuild có nhỏ hơn RTO.
- Nếu thời gian tái tạo quá dài, dùng snapshot hoặc warm cache.
- Giữ một minimal service mode khi cần (ví dụ read-only catalog).
- Tối ưu backup cost thay vì sao chép cùng một dataset dẫn xuất nhiều lần.

## 17. Thiết kế diễn tập để chứng minh RPO/RTO

### 17.1. Cấu trúc một recovery drill

Một game day hợp lệ có:

1. **Scope:** một service/DB hoặc một hành trình đầy đủ.
2. **Scenario:** xóa nhầm, corrupt dữ liệu, hỏng AZ, mất region, credential bị thu hồi...
3. **Start time:** mốc tính RTO được định nghĩa.
4. **Recovery point target:** mốc dữ liệu cần phục hồi theo RPO.
5. **Isolation:** môi trường lab/staging hoặc restored instance riêng, dữ liệu test.
6. **Execution:** on-call thực hiện runbook không cần người viết runbook đứng bên.
7. **Validation:** data consistency, authentication, API, queue, monitoring.
8. **Measurement:** achieved RPO, actual RTO và các critical-path subtasks.
9. **Evidence:** job IDs, timestamps UTC, logs đã ẩn secrets, test outputs.
10. **Follow-up:** finding, owner, hạn sửa, retest và cập nhật runbook.

### 17.2. Ví dụ timeline diễn tập

~~~text
Tình huống: bảng orders bị xóa logic trong DB lab

14:00  Incident bắt đầu, ghi mốc T0
14:04  Alert và incident declared
14:10  Chốt điểm khôi phục 13:58
14:15  Tạo recovery instance
14:34  DB và transaction logs áp dụng xong
14:40  Rà soát consistency với outbox và payments
14:48  Config checkout-api trỏ tới DB phục hồi
14:55  HTTP smoke tests + business order tests PASS

Achieved data loss window = 14:00 - 13:58 = 2 phút
Actual RTO = 14:55 - 14:00 = 55 phút
~~~

Nếu mục tiêu RPO 5 phút, RTO 60 phút thì tình huống lab này đạt theo số đo, **chỉ trong phạm vi đã diễn tập**. Nó không chứng minh đáp ứng mất region nếu mới chỉ restore một DB lab.

### 17.3. Tiêu chí thành công khi khôi phục

Không chỉ kiểm tra “instance status Running”. Với checkout:

- Hệ thống nhận được request hợp lệ qua ALB/TLS/Ingress.
- Auth/token và quyền người dùng hoạt động đúng.
- Tạo đơn mới không bị trùng, được ghi bền vững.
- Đơn trước mốc dữ liệu mục tiêu tồn tại và đối soát đúng.
- Không có hóa đơn thuộc user khác bị lộ sau restore.
- Queue/outbox có thể replay an toàn, worker xử lý không lặp payment.
- Mức latency/availability đủ tiêu chí được business owner chấp nhận.
- Logs, tracing và alerts hoạt động ở môi trường đã phục hồi.
- Không còn đường kết nối ghi nhầm tới instance cũ nếu cần cô lập.

## 18. Runbook khôi phục với những quyết định quan trọng

### 18.1. Runbook mẫu khung

~~~yaml
recoveryPlan:
  service: checkout-api
  scenario: rds-logical-corruption
  tier: critical
  owner: checkout-platform
  dataOwner: order-data-owner
  rpoTarget: 5m
  rtoTarget: 60m
  scope:
    - orders-rds
    - checkout-api
    - outbox-events
    - invoice-object-references
  prerequisites:
    - readonly-incident-evidence
    - authorized-restore-role
    - kms-key-access
    - healthy-target-vpc
    - approved-recovery-point
  steps:
    - isolate-writes
    - select-verified-recovery-point
    - restore-to-isolated-rds
    - validate-data-and-outbox
    - update-app-config-through-approved-process
    - restore-app-readiness
    - switch-traffic
    - run-business-smoke-tests
    - monitor-slo
  rollback:
    - stop-new-writes
    - revert-routing-if-safe
    - investigate-failure
  evidence:
    - recovery-job-ids
    - timestamps-utc
    - consistency-test-results
    - approval
~~~

Đây là **tài liệu giả lập**, không phải automation có thể chạy trực tiếp. Một runbook thật cần câu lệnh phù hợp tài khoản/region, IAM role cụ thể, cách xác nhận trước mỗi bước gây tác động và phương án rollback có kiểm soát.

### 18.2. Những điểm quyết định không thể bỏ qua

- **Có cần dừng writes?** Nếu tiếp tục cho khách hàng ghi vào DB lỗi hoặc đồng thời hai DB sau failover, có thể gây split-brain.
- **Chọn recovery point nào?** Nếu dữ liệu bị corrupt lúc 13:59, chọn mốc 13:59 có thể vẫn chứa lỗi; phải xác định mốc sạch và bằng chứng.
- **Khôi phục cùng region hay region khác?** Mất region thì restore cùng region không đủ.
- **Ai được đổi DNS/ALB routing?** Quyền break-glass phải sẵn và audit được.
- **Ứng dụng có tương thích schema ở recovery point?** Image mới có thể yêu cầu cột không tồn tại trong backup cũ.
- **Có sự kiện bị replay?** Dùng idempotency, reconciliation và kiểm tra DLQ.
- **Khi nào mở traffic?** Chỉ sau smoke tests và xác nhận dữ liệu/quyền/monitoring.

### 18.3. Phân biệt rollback triển khai và restore dữ liệu

Revert Docker image hoặc GitOps commit chỉ đưa **code/config** về bản trước. Nó không tự phục hồi:

- RDS schema đã migration.
- Dữ liệu đã xóa/ghi nhầm.
- Object trong OSS đã bị overwrite.
- Queue đã xử lý hoặc đã phát event cho đối tác.
- KMS key đã rotate/disable.

Mỗi lớp có lifecycle riêng nên phạm vi backup/restore phải gồm cả các thay đổi không thể đảo ngược chỉ bằng rollback image.

## 19. Monitoring và bằng chứng hiệu quả DR

### 19.1. Những metric nên theo dõi

| Tín hiệu | Ý nghĩa | Kỳ vọng |
|---|---|---|
| Latest usable recovery point age | Độ cũ dữ liệu có thể restore | Nhỏ hơn mức được phép theo RPO với buffer |
| Backup job status/duration | Backup thành công, thời gian kéo dài | Có alert khi fail hoặc quá chậm |
| PITR/log chain health | Có đủ full/log để chọn mốc | Không có gaps làm mất khả năng PITR |
| Replication lag | Độ trễ bản sao | Được đo và có ngưỡng theo RPO |
| Restore test duration | Thời gian phục hồi qua diễn tập | Nhỏ hơn RTO với margin |
| Restore integrity tests | Bản sao có dùng được không | PASS theo business invariant |
| Storage/retention capacity | Sắp hết quota hay backup bị xóa | Có dự báo/alert |
| KMS/IAM access check | Quyền giải mã và restore | Có thể sử dụng khi khẩn cấp |
| Recovery readiness | DNS, ALB, compute standby, image, config | Có khả năng cutover |
| Data reconciliation exceptions | Event bị thiếu/trùng | Có quy trình xử lý |

Nếu không có traffic hoặc không có dữ liệu backup metrics, đừng hiển thị “healthy 100%” bằng cách mặc định 0 lỗi. Đánh dấu **NO DATA/UNKNOWN** và kiểm tra pipeline telemetry.

### 19.2. Bằng chứng cần giữ

- Backup policy và backup job/recovery point IDs.
- Retention/log PITR configuration, region/account, encrypted key references.
- Restore job start/end timestamps.
- Data verification test outputs đã loại dữ liệu cá nhân.
- Alert/incident timeline và hành động phê duyệt.
- Ảnh kiến trúc/recovery runbook revision.
- Achieved RPO/RTO của mỗi lần thử, so với target.
- Open findings cùng owner và deadline.

Không lưu plaintext DB password, RAM AccessKey, private key hoặc dữ liệu khách hàng thật vào báo cáo DR. Kho bằng chứng phải có quyền đọc/ghi và retention phù hợp.

## 20. Rủi ro khó và trade-offs

### 20.1. Backup mới nhưng bị corrupt

Một backup hoàn tất có thể vẫn chứa dữ liệu bị lỗi từ trước. Phải có **restore test và integrity checks**, không chỉ tin trạng thái backup job.

### 20.2. Replication đồng bộ xóa nhầm

Một thao tác xóa sai được đồng bộ sang replica sẽ làm cả primary và standby cùng mất dữ liệu. Cần backup có lịch sử và point-in-time recovery.

### 20.3. Backup retention quá ngắn

Dữ liệu bị thay sai nhiều ngày trước nhưng không ai phát hiện; tất cả điểm phục hồi còn lưu đã chứa lỗi. Chọn recovery window theo **thời gian phát hiện lỗi**, không chỉ RPO ngắn hạn.

### 20.4. Khóa KMS không sẵn

Có encrypted backup nhưng quyền decrypt bị thu hồi hoặc key không khả dụng ở site recovery. Khả năng phục hồi còn phụ thuộc key lifecycle, KMS permissions và data residency.

### 20.5. Dữ liệu đa vùng không nhất quán

Region B đang trễ; API được mở ghi trước khi kết thúc reconciliation khiến order trùng hoặc mất. Cần chiến lược cutover, read-only phase và idempotency.

### 20.6. Runbook chỉ có người viết hiểu

Nếu on-call không thể thực hiện khi tác giả vắng mặt, quy trình chưa đáng tin. Cần game day độc lập và lưu từng bước rõ ràng.

### 20.7. Bản sao nhiều quá tăng chi phí và rủi ro

Giữ mọi snapshot/object version vô hạn sẽ tăng chi phí và bề mặt dữ liệu. Lựa chọn retention theo BIA, compliance, quyền xóa, nhu cầu audit và ngân sách.

### 20.8. Quá tin vào SLA nhà cung cấp

SLA của một thành phần không tương đương với RTO của ứng dụng nhiều tầng. Mất DNS, IAM, network hoặc secret có thể khiến cả hệ thống không hoạt động khi database vẫn khỏe.

## 21. Quy trình xác định RPO, RTO và scope trong dự án mới

Một workflow thực tế:

1. **Lấy danh sách user journeys** và chủ sở hữu nghiệp vụ.
2. **BIA theo nhiều mốc gián đoạn** (phút, giờ, ngày) để xác định mức chịu đựng.
3. **Phân loại dữ liệu**: source of truth, derived, transient, compliance, secret/key.
4. **Xác định failure scenarios**: component, AZ, region, logic corruption, ransomware.
5. **Vẽ dependency map** gồm cloud resources, IAM/KMS/DNS, code/config, queue và external providers.
6. **Đề xuất RPO/RTO cho từng journey và scenario**, kèm business acceptance criteria.
7. **Đánh giá khả thi**: backup frequency, PITR, HA, CRR, warm standby, throughput và IAM.
8. **Ước lượng chi phí** và trade-off theo tier, capacity và retention.
9. **Định nghĩa runbook/backup policy** và monitoring cho recovery point freshness.
10. **Diễn tập restore** ở môi trường cô lập, đo achieved RPO/RTO.
11. **Ghi nhận gaps**, phê duyệt rủi ro tồn dư và phân công cải thiện.
12. **Tái đánh giá** khi tăng dữ liệu, thay kiến trúc, thêm region hoặc thay yêu cầu pháp lý.

~~~mermaid
flowchart TD
    A["BIA: hành trình & tác động"] --> B["Chọn RPO/RTO theo scenario"]
    B --> C["Inventory & dependency map"]
    C --> D["Backup / PITR / HA / DR design"]
    D --> E["Cost / security / data consistency review"]
    E --> F["Create runbook + controls"]
    F --> G["Restore drill & measure actuals"]
    G --> H{"Đạt mục tiêu?"}
    H -- "Không" --> I["Finding / redesign / retest"]
    I --> D
    H -- "Có" --> J["Approve & monitor continuously"]
~~~

## 22. Bài thực hành: thiết kế bảo vệ dữ liệu cho checkout trên Alibaba Cloud

**Bối cảnh lab:** Spring Boot checkout-api chạy trên ACK, orders trong RDS MySQL, hóa đơn trong OSS, events qua hàng đợi và images trên ACR. Người học có tài khoản lab được cấp quyền và **không** dùng dữ liệu thật hoặc gây gián đoạn production.

### Bài A — Thiết lập Business Impact Analysis

Giả định:

- Mỗi phút có 100 thao tác tạo đơn.
- Doanh nghiệp không muốn mất quá 5 phút đơn hàng đã xác nhận.
- Checkout phải phục hồi trong 60 phút.
- Catalog có thể không cập nhật trong 24 giờ.
- Hóa đơn đã phát hành không thể mất mà không có quy trình cấp lại.

Hãy chọn Tier cho từng hành trình, ghi RPO/RTO và người quyết định; phân biệt số request mất với business transaction thực mất.

### Bài B — Inventory và dependency map

Lập bảng ít nhất 10 mục:

~~~text
1. RDS orders DB
2. RDS transaction logs/PITR
3. OSS invoice bucket + object versions
4. ACK checkout-api Deployment/config
5. ACK worker Deployment/config
6. ACR image digest + GitOps manifests
7. RAM role/workload identity
8. KMS key/secret access
9. ALB/DNS/TLS routing
10. Queue/outbox and DLQ
11. SLS/monitoring
12. Backup policies and restore permissions
~~~

Cho từng mục: phân loại dữ liệu, owner, khu vực lưu, cách backup hoặc tái tạo, thời gian restore và mức độ phụ thuộc.

### Bài C — Tính RPO/RTO

Giả định:

~~~text
Incident begins: 14:00
Target RPO: 5 minutes
Target RTO: 60 minutes
Latest valid recovery point: 13:57
Service passes end-to-end checkout test: 14:52

Achieved RPO: 3 minutes
Actual RTO: 52 minutes
Result: both target values met, for this scenario only
~~~

Sau đó thay recovery point thành 13:48 và kết thúc test thành 15:10. Hãy tính lại và nêu hai vi phạm.

**Đáp án:** achieved RPO = 12 phút và actual RTO = 70 phút, cả hai không đạt.

### Bài D — Chọn phương án cho từng dữ liệu

| Asset | Phương án đề xuất để đánh giá |
|---|---|
| Orders RDS | Data backup + log backup/PITR, restore test |
| OSS hóa đơn | Versioning + retention, backup/CRR khi BIA yêu cầu |
| ACK ứng dụng | GitOps manifests + ACR digest + cluster bootstrap |
| Queue/outbox | Persistent events, replay/idempotency và kiểm soát DLQ |
| Search index | Rebuild từ DB, đo thời gian; snapshot nếu quá RTO |
| Secrets | KMS/Secrets Manager, break-glass access và rotation |
| ECS tự quản | Snapshot/Cloud Backup theo disk/file/database cần bảo vệ |

Giải thích từng lựa chọn theo RPO/RTO, nguy cơ logic corruption và chi phí.

### Bài E — Thiết kế drill

1. Tạo dữ liệu đơn hàng và hóa đơn **giả**.
2. Ghi một business checkpoint tại T0 và trạng thái RDS/OSS/event bus.
3. Mô phỏng xóa nhầm trên **bản lab**, không đụng production.
4. Chọn mốc PITR hợp lệ, restore DB vào instance cô lập.
5. Đối soát order/items/outbox và hóa đơn theo ID test.
6. Khởi động ứng dụng lab trỏ tới DB đã restore.
7. Chạy smoke test, negative access test và kiểm tra duplicate event.
8. Ghi start/end timestamps, recovery point và achieved RPO/RTO.
9. Dọn resource lab theo quyền được cấp, xác nhận không còn chi phí ngoài ý muốn.

### Bài F — Bảng report

~~~yaml
drillId: DRILL-CHECKOUT-EXAMPLE
environment: lab
scenario: accidental-rds-table-deletion
target:
  rpoMinutes: 5
  rtoMinutes: 60
measurement:
  incidentUtc: "2026-11-29T07:00:00Z"
  recoveredPointUtc: "2026-11-29T06:57:00Z"
  serviceHealthyUtc: "2026-11-29T07:52:00Z"
  achievedRpoMinutes: 3
  actualRtoMinutes: 52
validation:
  ordersIntegrity: PASS
  outboxReconciliation: PASS
  invoiceReferences: PASS
  checkoutApiSmokeTest: PASS
result: PASS
owner: checkout-platform
notes: "Illustrative values only; not an actual cloud drill"
~~~

### Tiêu chí nghiệm thu

- Có BIA theo hành trình, không chỉ liệt kê resource.
- RPO và RTO được định nghĩa theo mốc và scope đo cụ thể.
- Danh mục có RDS/OSS, ACK, credentials, network, queue, backups và external dependencies.
- Phân biệt backup, HA, replication và PITR.
- Có dependency graph và critical path recovery.
- Chọn policy phù hợp nguồn dữ liệu và chi phí.
- Có kiểm tra consistency sau restore, không chỉ instance Running.
- Có report target vs achieved, owner, gaps và hành động tiếp theo.
- Không có thao tác phá hủy dữ liệu production hoặc lộ secrets.

## 23. Câu hỏi tự kiểm tra

1. RPO và RTO khác nhau ở điểm nào?
2. Sự cố 14:00, điểm restore 13:40. Achieved RPO là bao nhiêu?
3. DB restore xong sau 20 phút nhưng checkout hoạt động lại sau 90 phút. RTO tính theo mốc nào?
4. Backup mỗi 15 phút có chắc chắn đạt RPO 15 phút không? Vì sao?
5. RPO 5 phút có nghĩa phải restore xong trong 5 phút không?
6. Một replica đồng bộ có thay thế được backup lịch sử khi xóa nhầm dữ liệu không?
7. Tại sao CRR OSS bất đồng bộ cần đo replication lag?
8. Versioning OSS giúp phục hồi xóa/overwrite nhưng có thể gây chi phí gì?
9. ECS instance snapshot có tự backup dữ liệu trên local disk hoặc NAS mount không?
10. Vì sao RDS full backup thiếu log backup không đáp ứng PITR giữa các mốc full backup?
11. Nếu RDS và queue phục hồi về hai mốc khác nhau, các rủi ro consistency là gì?
12. Khi nào nên snapshot search index thay vì chỉ reindex từ nguồn?
13. Vì sao mã hóa backup cần đi kèm kế hoạch phục hồi KMS key và quyền decrypt?
14. Retention 30 ngày và RPO 30 phút có nghĩa giống nhau không?
15. Tính năng backup status SUCCESS chứng minh điều gì, chưa chứng minh điều gì?
16. Điều gì cần kiểm tra khi mất nguyên region thay vì mất một ECS instance?
17. Tại sao giữ image digest cũ trên ACR lại có thể ảnh hưởng RTO?
18. Ai phê duyệt RPO/RTO: người viết Terraform hay business/data owner?
19. Vì sao việc diễn tập trong lab chỉ chứng minh những tình huống đã được thử?
20. Làm cách nào giám sát backup freshness và phân biệt NO DATA với PASS?

## 24. Kết luận và checklist

Trước khi chốt chiến lược sao lưu/khôi phục cho hệ thống Alibaba Cloud, hãy trả lời được:

| Câu hỏi | Trạng thái cần có |
|---|---|
| Người dùng cần phục hồi những hành trình nào? | BIA và tier có owner |
| Mức mất dữ liệu tối đa của từng hành trình? | RPO cụ thể, được phê duyệt |
| Mức gián đoạn tối đa chấp nhận? | RTO theo scenario và success criteria |
| Dữ liệu nào là nguồn chân lý? | Inventory được phân loại |
| Hạ tầng, quyền, khóa, DNS, image và queue có trong scope? | Dependency map đủ |
| Điểm khôi phục hợp lệ mới nhất có đạt RPO? | Freshness/PITR hoặc lag metrics |
| Restore + validation + cutover có đạt RTO? | Drill report và critical-path timing |
| Dữ liệu giữa RDS/OSS/queue có nhất quán? | Reconciliation strategy |
| Backup có chống lỗi thao tác/ransomware phù hợp? | Quyền, retention, immutable controls khi hỗ trợ |
| Chi phí và trách nhiệm bảo vệ có được chấp thuận? | Owner, budget, policy |
| Có kế hoạch tái kiểm tra khi hệ thống thay đổi? | Runbook revision và lịch drill |

**Nguyên tắc quan trọng nhất:** RPO và RTO là **cam kết mục tiêu theo tác động kinh doanh**, không phải checkbox “đã bật backup”. Phạm vi cần bảo vệ phải bao gồm cả dữ liệu lẫn toàn bộ dependency giúp người dùng thực hiện công việc; chỉ sau restore drill có số đo và kiểm chứng mới có cơ sở đánh giá khả năng đáp ứng mục tiêu.

## Tài liệu tham khảo

- [Alibaba Cloud ECS — Backup and disaster recovery solutions](https://www.alibabacloud.com/help/en/ecs/user-guide/disaster-recovery-solutions): snapshot, image, Cloud Backup và giải pháp DR cho ECS.
- [Alibaba Cloud Cloud Backup — Back up ECS instances](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-ecs-instances): chính sách backup, phạm vi disk, consistency và giới hạn local disks.
- [Alibaba Cloud Cloud Backup — ECS instance backup vs snapshot service](https://www.alibabacloud.com/help/en/cloud-backup/support/what-are-the-differences-between-ecs-instance-backup-and-the-snapshot-service): phân biệt hai cách bảo vệ ECS.
- [Alibaba Cloud Cloud Backup — ECS backup overview](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/ecs-backup-overview): sao lưu file, instance, database.
- [Alibaba Cloud RDS — Backup and restoration overview](https://www.alibabacloud.com/help/en/rds/support/backup-and-restoration-4): data backup, log backup và restore.
- [Alibaba Cloud RDS MySQL — Restore full data](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-full-data-of-an-apsaradb-rds-for-mysql-instance): restore vào instance mới và điều kiện PITR.
- [Alibaba Cloud RDS MySQL — Configure PITR](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/any-point-in-time-recovery-protection): log backup và recovery time window.
- [Alibaba Cloud OSS — Versioning](https://www.alibabacloud.com/help/en/oss/user-guide/overview-78/): phục hồi object versions sau xóa/ghi đè.
- [Alibaba Cloud OSS — Cross-region replication](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-overview/): replication bất đồng bộ, lag và tác động của thao tác xóa.
- [Alibaba Cloud ACK Documentation](https://www.alibabacloud.com/help/en/ack/): quản lý Kubernetes, storage, networking và workload.
- [Alibaba Cloud KMS Documentation](https://www.alibabacloud.com/help/en/kms/): quyền khóa, mã hóa và quản lý bí mật.
- [Alibaba Cloud Simple Log Service](https://www.alibabacloud.com/help/en/sls/): log để điều tra và đối soát incident.
