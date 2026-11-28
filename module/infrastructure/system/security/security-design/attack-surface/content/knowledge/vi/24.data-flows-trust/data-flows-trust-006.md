# Cross-boundary data flow

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích cross-boundary data flow và phân biệt luồng dữ liệu nội bộ với luồng vượt qua ranh giới tin cậy.
- Xác định trust boundary giữa service, tenant, account, network, cloud, region, data store và tổ chức.
- Mô hình hóa dữ liệu, identity, context và quyền khi đi qua nhiều thành phần.
- Đánh giá rủi ro khi dữ liệu được chia sẻ, chuyển tiếp, sao chép, biến đổi hoặc export.
- Bảo vệ provenance, integrity, confidentiality và tenant isolation trong suốt vòng đời luồng.
- Thiết kế authentication, authorization, encryption, key management và egress control theo từng boundary.
- Kiểm soát identity propagation, delegated access, service account và confused deputy.
- Quản lý schema transformation, data classification, minimization, retention và data residency.
- Phát hiện rủi ro từ replay, duplicate, stale permission, TOCTOU, partial failure và policy drift.
- Thiết lập lineage, audit, monitoring và kiểm thử end-to-end cho cross-boundary data flow.

## 1. Cross-boundary data flow là gì?

**Cross-boundary data flow** là luồng dữ liệu di chuyển qua một hoặc nhiều ranh giới có khác biệt về mức độ tin cậy, quyền kiểm soát, danh tính, chính sách bảo mật hoặc trách nhiệm vận hành. Ranh giới có thể nằm giữa hai service, hai tenant, hai cloud account, hai network zone, hai region, hai tổ chức hoặc giữa hệ thống nội bộ và nhà cung cấp bên ngoài.

Dữ liệu có thể đi qua boundary bằng API call, message/event, file transfer, database replication, ETL, backup, log export, telemetry, object storage sharing hoặc service mesh. Mỗi lần vượt boundary, hệ thống cần xác định dữ liệu nào được phép đi qua, ai có quyền gửi/nhận, dữ liệu có được bảo vệ trong truyền và lưu trữ không, consumer có thể tin điều gì và trách nhiệm kiểm soát thuộc về ai.

Cross-boundary data flow là trọng tâm của **data flow và trust attack surface**. Một hệ thống có thể bảo vệ từng service riêng lẻ nhưng vẫn gặp sự cố khi identity context bị mất, dữ liệu nhạy cảm được chuyển sang vùng có policy yếu hơn hoặc consumer tin metadata do producer tự khai.

### 1.1. Boundary không chỉ là network boundary

Hai service nằm trong cùng VPC vẫn có thể thuộc hai trust domain khác nhau. Hai workload cùng cluster có thể thuộc tenant hoặc team khác nhau. Ngược lại, hai region hoặc cloud account khác nhau có thể được kết nối bằng identity federation và policy chặt chẽ. Cần xác định boundary theo quyền kiểm soát và policy, không chỉ theo sơ đồ mạng.

### 1.2. Vì sao luồng qua boundary nhạy cảm?

- Dữ liệu có thể rời khỏi vùng kiểm soát ban đầu.
- Consumer có thể hiểu sai classification hoặc quyền của producer.
- Identity và tenant context có thể bị mất hoặc bị giả mạo.
- Transform có thể làm thay đổi semantics hoặc loại bỏ metadata bảo mật.
- Bản sao có thể tồn tại lâu hơn dữ liệu nguồn.
- Policy ở destination có thể yếu hơn source.
- Một service trung gian có thể dùng quyền của mình thay mặt caller.
- Failure hoặc retry có thể tạo duplicate, stale data hoặc ghi sai destination.

### 1.3. Phạm vi bài học

Bài học tập trung vào luồng dữ liệu sau khi đã đi vào hệ thống và cách bảo vệ khi dữ liệu đi qua nhiều trust domain. Các nội dung gồm API/service integration, message/event, shared storage, cross-account transfer, tenant-to-tenant sharing, replication, analytics, vendor exchange và data export.

## 2. Phân loại boundary

Cần xác định loại boundary vì mỗi loại có chính sách và cơ chế bảo vệ khác nhau.

| Boundary | Ví dụ | Câu hỏi bảo mật |
|---|---|---|
| Service | API giữa hai microservice | Caller identity và resource scope có được giữ không? |
| Tenant | Dữ liệu tenant A sang tenant B | Có authorization và consent đúng không? |
| Network zone | Internal sang DMZ hoặc Internet | Egress và destination có được kiểm soát không? |
| Cloud account | Account production sang analytics | Role, bucket policy và key scope có đúng không? |
| Organization | Công ty sang vendor/partner | Hợp đồng, purpose và data handling có rõ không? |
| Region/country | Region nội địa sang region khác | Data residency và transfer requirement có được đáp ứng không? |
| Classification | Confidential sang internal/public | Có được phép hạ classification không? |
| Privilege | User context sang service identity | Có confused deputy hoặc privilege amplification không? |

### 2.1. Trust boundary và policy boundary

Trust boundary mô tả nơi giả định tin cậy thay đổi. Policy boundary mô tả nơi một tập quy tắc khác được áp dụng. Hai loại có thể trùng nhau nhưng không bắt buộc. Ví dụ một data lake có thể nằm trong cùng cloud account nhưng có policy truy cập khác với application database.

### 2.2. Boundary map

Với mỗi luồng, vẽ source, intermediary, destination và boundary. Ghi identity, protocol, data classification, encryption, authorization và owner ở từng đoạn. Không chỉ vẽ mũi tên giữa hai hộp mà bỏ qua broker, cache, temporary storage hoặc export job.

### 2.3. Boundary có thể thay đổi

Một service có thể chuyển từ private sang public, tenant mới có thể được onboard, vendor có thể thay region xử lý hoặc data lake có thể được mở cho nhóm mới. Khi policy hoặc topology thay đổi, luồng cũ cần được đánh giá lại.

## 3. Inventory cross-boundary flow

Inventory cần mô tả cả dữ liệu và quyền đi cùng luồng.

### 3.1. Trường thông tin tối thiểu

Với mỗi data flow, ghi:

- Flow ID, owner và mục đích nghiệp vụ.
- Source system, producer identity và source resource.
- Intermediary: gateway, broker, ETL, cache hoặc storage.
- Destination system, consumer identity và destination resource.
- Boundary type và trust level hai phía.
- Data classification, field và record scope.
- Protocol, format, schema và version.
- Authentication, authorization và integrity control.
- Encryption in transit/at rest và key owner.
- Transformation, masking, tokenization hoặc aggregation.
- Retention, replication, backup và deletion behavior.
- Network route, egress policy và region.
- Audit, monitoring, incident owner và review date.

### 3.2. Phát hiện luồng không được khai báo

Tìm các đường truyền dữ liệu ngoài API spec:

- Scheduled export và batch transfer.
- Object storage replication hoặc notification.
- Database link, CDC và read replica.
- Message bridge và cross-account subscription.
- Vendor support bundle hoặc diagnostic upload.
- Analytics SDK, telemetry và crash reporting.
- Backup copy, snapshot và disaster recovery.
- Manual download, spreadsheet và shared folder.
- Service mesh egress và proxy route.
- Admin console export hoặc support impersonation.

### 3.3. Data flow register

Duy trì một register có owner và trạng thái. Luồng mới chỉ được bật sau khi xác định source, destination, purpose, data classification, identity, policy và retention. Luồng đã ngừng cần revoke credential, xóa subscription và xử lý bản sao theo retention.

### 3.4. Không nhầm inventory endpoint với inventory flow

Một API endpoint có thể tạo nhiều data flow tới database, queue, analytics và vendor. Ngược lại, một flow có thể đi qua nhiều endpoint và worker. Inventory cần mô tả quan hệ end-to-end thay vì chỉ liệt kê URL.

## 4. Source, intermediary và destination

Mỗi thành phần trong luồng có vai trò và mức tin cậy riêng.

### 4.1. Source

Xác định ai tạo dữ liệu, nguồn có được xác thực không, dữ liệu có thể bị sửa sau khi tạo không và source có quyền phát dữ liệu loại đó không. Producer identity không thay thế validation nội dung.

### 4.2. Intermediary

Gateway, broker, ETL, cache, proxy và temporary storage có thể đọc, sửa, route hoặc lưu dữ liệu. Chúng cần được đưa vào threat model. Một intermediary có quyền đọc plaintext có thể trở thành điểm rò rỉ hoặc confused deputy.

### 4.3. Destination

Consumer cần xác minh data contract, source identity, tenant context và authorization trước khi sử dụng. Destination phải có access policy, encryption, retention và deletion phù hợp với classification nhận được.

### 4.4. Shared responsibility

Trong cloud hoặc vendor integration, trách nhiệm bảo vệ có thể chia giữa provider và customer. Ghi rõ ai quản lý network, encryption key, access policy, log, backup, deletion và incident notification. Không giả định provider tự chịu trách nhiệm cho mọi bản sao dữ liệu.

## 5. Data classification và policy propagation

Classification cần được duy trì khi dữ liệu đi qua boundary và được biến đổi.

### 5.1. Phân loại dữ liệu

Có thể dùng các mức public, internal, confidential, restricted hoặc hệ phân loại của tổ chức. Ngoài mức tổng thể, có thể gắn nhãn cho field như PII, payment, credential, health, security telemetry hoặc regulated data.

### 5.2. Không tự động hạ classification

Khi dữ liệu được aggregate, mask hoặc tokenization, classification có thể thay đổi nếu có bằng chứng và policy cho phép. Việc copy sang analytics hoặc đổi format không làm dữ liệu trở thành public. Chỉ hạ classification theo quy trình được phê duyệt và xem xét khả năng tái nhận diện.

### 5.3. Policy propagation

Metadata classification, tenant, purpose, retention và sensitivity cần đi cùng data flow hoặc được ánh xạ bằng metadata đáng tin. Consumer không nên phải suy đoán mức bảo vệ từ tên file, topic hoặc bucket.

### 5.4. Field-level policy

Một record có thể chứa field với sensitivity khác nhau. Có thể cần tách field, masking hoặc projection trước khi chuyển sang destination. Không gửi toàn bộ record nếu consumer chỉ cần một phần.

## 6. Identity propagation và delegated access

Một trong những rủi ro lớn nhất của cross-boundary flow là mất hoặc thay đổi identity context.

### 6.1. End-user context

Khi service A gọi service B thay mặt user, cần xác định B có cần biết user gốc hay chỉ cần service identity. Nếu cần delegated access, truyền context bằng token hoặc cơ chế delegation được thiết kế rõ, có audience, scope và lifetime phù hợp.

### 6.2. Service identity

Service-to-service authentication xác minh workload gọi. Nó không tự chứng minh workload được phép đọc mọi resource. Destination vẫn cần authorize principal trên action và resource cụ thể.

### 6.3. Confused deputy

Một service có quyền rộng có thể bị caller lừa dùng quyền đó để truy cập dữ liệu ngoài phạm vi caller. Giữ caller context, kiểm tra delegated permission và giới hạn service identity theo task. Không dùng service account tổng quát để phục vụ mọi tenant.

### 6.4. Token audience và scope

Token dành cho service B không nên được chấp nhận tại service C. Kiểm tra issuer, audience, subject, expiry, scope và delegation chain. Không chuyển tiếp access token nguyên bản tới mọi downstream chỉ vì tiện.

### 6.5. Identity mapping qua tổ chức

Với partner hoặc vendor, ánh xạ identity ngoài vào principal nội bộ theo allowlist và purpose. Không dùng email, username hoặc field trong payload làm bằng chứng identity nếu chưa xác minh qua cơ chế tin cậy.

## 7. Authorization xuyên boundary

Authorization cần được đánh giá ở source, intermediary và destination theo trách nhiệm của từng lớp.

### 7.1. Source authorization

Source chỉ phát dữ liệu mà caller hoặc workload được phép truy cập. Nếu user yêu cầu export, kiểm tra quyền trên tenant, record và field trước khi tạo file.

### 7.2. Destination authorization

Destination xác minh producer được phép ghi vào resource nào. Không tin rằng request đã được authorize ở source thì destination có thể bỏ qua kiểm tra. Policy có thể thay đổi giữa lúc tạo và lúc xử lý.

### 7.3. Tenant boundary

Tenant context phải được xác minh bằng identity hoặc mapping server-side. Không lấy tenant ID từ payload làm authority. Với batch hoặc multi-tenant flow, ghi rõ tenant scope và kiểm tra từng record nếu dataset có thể trộn tenant.

### 7.4. Purpose limitation

Một consumer được phép nhận dữ liệu cho analytics không nhất thiết được phép dùng dữ liệu cho quảng cáo, profiling hoặc mục đích khác. Gắn purpose với flow và enforce ở destination khi có thể.

### 7.5. Least privilege

Giới hạn quyền read, write, publish, subscribe, export, decrypt và administer riêng biệt. Tách identity cho transfer job, consumer và operator. Thu hồi quyền khi flow kết thúc.

## 8. Confidentiality và encryption

Dữ liệu cần được bảo vệ khi di chuyển và khi được lưu ở intermediary hoặc destination.

### 8.1. Encryption in transit

Dùng TLS hoặc cơ chế mã hóa được nền tảng hỗ trợ cho API, broker, database replication và file transfer. Xác minh certificate, hostname, trust chain và protocol version. Không tắt certificate validation để khắc phục lỗi kết nối tạm thời.

### 8.2. Encryption at rest

Mã hóa database, object storage, queue, backup, staging và cache khi classification yêu cầu. Kiểm tra bản sao, snapshot và export có dùng encryption tương đương không.

### 8.3. Key ownership

Xác định ai kiểm soát key, ai có quyền encrypt/decrypt, cách rotation và cách thu hồi. Cross-account flow cần xem key policy có cho phép đúng destination principal hay không. Không chia sẻ một key quản trị rộng cho nhiều tenant hoặc service nếu có thể tách.

### 8.4. End-to-end encryption

Trong một số luồng, intermediary không cần đọc plaintext. Có thể mã hóa ở source và giải mã tại consumer. Đánh giá key distribution, metadata leakage, search/processing requirement và recovery trước khi áp dụng.

### 8.5. Encryption không thay authorization

Một principal có quyền decrypt vẫn có thể đọc toàn bộ dữ liệu. Giới hạn quyền key và resource, audit decrypt event và không dùng encryption như lý do bỏ qua access control.

## 9. Integrity, authenticity và provenance

Dữ liệu qua nhiều intermediary có thể bị thay đổi, replay hoặc gắn nhầm nguồn.

### 9.1. Integrity control

Dùng TLS, checksum, message authentication code hoặc digital signature theo threat model. Checksum phát hiện lỗi truyền tải nhưng không chứng minh nguồn đáng tin nếu attacker có thể thay cả dữ liệu và checksum.

### 9.2. Digital signature

Signature có thể xác minh producer và integrity của payload nếu key được quản lý đúng. Xác minh canonical representation, algorithm, key identity và key status. Xử lý rotation và revoke khi key compromise.

### 9.3. Provenance metadata

Ghi producer, source resource, event ID, timestamp, schema version, transformation, artifact digest và transfer job. Metadata cần được bảo vệ khỏi sửa đổi hoặc được ký/xác minh khi yêu cầu.

### 9.4. Replay protection

Dùng event ID, nonce, timestamp, sequence hoặc idempotency key. Kiểm tra replay window và trạng thái đã xử lý. Không dùng timestamp đơn lẻ nếu clock drift hoặc delayed delivery là bình thường.

### 9.5. Transformation integrity

Khi ETL hoặc service biến đổi dữ liệu, ghi version của transformation và kết quả kiểm tra. Với luồng quan trọng, dùng hash/manifest hoặc reconciliation để xác minh record count và business invariant.

## 10. Data transformation và semantic drift

Dữ liệu thường được biến đổi khi qua boundary: đổi schema, encoding, timezone, field name, precision hoặc business meaning.

### 10.1. Schema mapping

Ghi mapping source-to-target và version. Kiểm tra required field, default, null handling, enum, numeric precision và date/time. Không coi parse thành công là mapping đúng.

### 10.2. Semantic drift

Một field có thể giữ tên nhưng đổi ý nghĩa giữa hệ thống. Ví dụ status code hoặc timestamp được hiểu khác nhau. Contract cần định nghĩa semantics, unit, timezone và state transition.

### 10.3. Data minimization và projection

Chỉ chuyển field cần thiết. Loại bỏ credential, debug field hoặc PII không phục vụ purpose. Mask/tokenize dữ liệu khi destination không cần giá trị gốc.

### 10.4. Reconciliation

So sánh record count, key, checksum, aggregate và business invariant sau transform. Ghi nhận record bị reject hoặc quarantine. Không âm thầm drop dữ liệu mà không có báo cáo và owner.

### 10.5. Transformation code

ETL script, mapping rule và schema converter là code có thể ảnh hưởng confidentiality và integrity. Review source, dependency, permission và release version như các thành phần sản xuất khác.

## 11. Network path và egress control

Cross-boundary data flow cần network route được xác định và giới hạn.

### 11.1. Egress inventory

Ghi destination hostname/resource ID, port, protocol, region, account, service identity và data type. Theo dõi outbound traffic từ workload, proxy, worker và managed integration.

### 11.2. Allowlist

Chỉ cho phép destination cần thiết. Hạn chế wildcard domain, unrestricted Internet egress và dynamic URL do client chọn. Kiểm tra redirect và DNS resolution để tránh destination drift.

### 11.3. Segmentation

Tách application, data, management và integration zone theo policy. Dùng private endpoint hoặc private link khi phù hợp. Network segmentation bổ sung cho identity và authorization, không thay thế chúng.

### 11.4. Proxy và service mesh

Proxy có thể terminate TLS, rewrite header hoặc route traffic. Xác định nơi TLS kết thúc, ai có thể đọc plaintext và metadata nào được forward. Service mesh identity và policy cần được kiểm tra cùng application authorization.

### 11.5. DNS và destination integrity

Theo dõi thay đổi DNS, certificate và endpoint. Một hostname hợp lệ có thể trỏ tới resource khác theo thời gian. Với flow nhạy cảm, pin hoặc validate destination identity theo khả năng nền tảng.

## 12. Cross-tenant và cross-account transfer

Chuyển dữ liệu giữa tenant hoặc account có rủi ro cao vì ownership và policy có thể khác nhau.

### 12.1. Tenant-to-tenant

Xác định ai yêu cầu chia sẻ, tenant nào sở hữu dữ liệu, tenant nào nhận và purpose. Dùng authorization rõ ràng, consent hoặc approval nếu yêu cầu. Không cho consumer tự thay tenant context bằng payload.

### 12.2. Cross-account cloud

Kiểm tra resource policy, role trust, bucket policy, KMS key policy, network path và audit ở cả source lẫn destination. Tránh wildcard principal hoặc quyền decrypt rộng chỉ để transfer thuận tiện.

### 12.3. Account boundary không phải security boundary duy nhất

Hai account cùng một tổ chức vẫn có thể có mức phân loại khác nhau. Ngược lại, cross-account access có thể được kiểm soát bằng identity federation và resource policy. Xác định boundary theo ownership và policy thực tế.

### 12.4. Destination validation

Trước khi transfer, xác minh resource ID, account, region, owner, classification và retention. Không dựa vào display name hoặc URL do operator/client nhập mà không resolve và authorize.

## 13. Cross-organization và third-party sharing

Khi dữ liệu rời tổ chức, tổ chức mất một phần khả năng kiểm soát trực tiếp.

### 13.1. Purpose và data sharing agreement

Xác định purpose, data field, recipient, retention, onward transfer, deletion, incident notification và audit evidence. Không gửi dữ liệu vượt quá phạm vi đã thỏa thuận.

### 13.2. Vendor due diligence

Đánh giá identity, encryption, access control, region, subprocessors, backup, deletion và incident response. Xác định bằng chứng cần nhận và chu kỳ review.

### 13.3. Secure transfer channel

Dùng API, managed file transfer hoặc channel đã phê duyệt. Xác thực recipient, mã hóa file, ký manifest và tránh gửi qua email hoặc shared link công khai nếu dữ liệu nhạy cảm.

### 13.4. Onward transfer

Yêu cầu recipient không chia sẻ tiếp ngoài policy. Nếu có subprocessor, cần inventory và kiểm soát tương ứng. Theo dõi nơi dữ liệu được lưu và xử lý.

### 13.5. End-of-purpose deletion

Khi mục đích kết thúc, revoke access, xóa bản sao theo agreement/retention và nhận bằng chứng nếu cần. Xem cả backup, archive, staging và support export.

## 14. Region, residency và data sovereignty

Luồng dữ liệu qua region hoặc quốc gia có thể chịu yêu cầu pháp lý và hợp đồng khác nhau.

### 14.1. Data location inventory

Ghi region của source, intermediary, backup, log, key và destination. Một service có thể xử lý dữ liệu ở nhiều region dù database chính nằm tại một nơi.

### 14.2. Residency policy

Xác định field/classification nào được phép rời region hoặc country. Enforce ở transfer service và storage policy. Không chỉ dựa vào tên bucket hoặc account.

### 14.3. Replication và failover

Geo-replication, disaster recovery và backup copy cũng là data flow. Xác định data residency, encryption key location, access principal và thời gian lưu ở replica.

### 14.4. Legal hold và deletion

Retention, legal hold và deletion có thể xung đột với replication hoặc backup. Cần policy rõ về xóa ở source/destination, tombstone propagation và thời điểm backup hết hạn.

## 15. Storage, cache, queue và temporary copy

Dữ liệu thường được lưu tạm ở nhiều nơi trong quá trình truyền.

### 15.1. Temporary storage

Temporary file, staging bucket, spool directory và worker workspace có thể giữ plaintext. Giới hạn quyền, encryption, retention và cleanup. Không giả định file tạm tự biến mất khi job kết thúc.

### 15.2. Cache

Cache có thể giữ dữ liệu sau khi quyền bị thu hồi hoặc tenant context thay đổi. Cache key cần bao gồm scope thích hợp; purge khi policy hoặc source data thay đổi. Không dùng shared cache mà thiếu tenant isolation.

### 15.3. Queue và broker

Message retention, dead-letter queue, replay và export đều tạo bản sao. Giới hạn consumer ACL, encryption, retention và payload visibility. Không để broker metadata trở thành nguồn authority duy nhất.

### 15.4. Backup và snapshot

Backup copy cần access policy, key, region, retention và audit tương đương dữ liệu gốc. Restore test cần giữ tenant boundary và classification. Không dùng backup để bypass deletion hoặc data sharing restriction.

### 15.5. Temporary copy inventory

Theo dõi mọi bản sao được tạo bởi transfer, transform, retry, error handling và troubleshooting. Xóa hoặc expire theo policy và ghi nhận completion.

## 16. Consistency, ordering và partial failure

Cross-boundary flow có thể thất bại giữa chừng hoặc cập nhật không đồng thời.

### 16.1. Delivery semantics

Xác định at-most-once, at-least-once hoặc semantics của nền tảng. Không suy luận exactly-once end-to-end chỉ từ broker guarantee. External side effect cần idempotency và reconciliation.

### 16.2. Ordering

Event có thể đến sai thứ tự hoặc bị delay. Dùng sequence/version và business rule để từ chối stale update khi cần. Với partitioned stream, xác định ordering chỉ được đảm bảo trong phạm vi nào.

### 16.3. Partial failure

Source có thể gửi thành công nhưng destination chưa commit; hoặc destination commit nhưng acknowledgment bị mất. Ghi transfer ID, checkpoint và trạng thái từng batch. Có quy trình resume/reconcile.

### 16.4. Idempotency

Dùng stable event ID hoặc idempotency key theo source, destination và operation. Deduplication store phải được bảo vệ và có retention phù hợp với replay window.

### 16.5. Compensation

Một transfer có thể kích hoạt nhiều side effect. Xác định hành động bù trừ khi một bước thất bại. Không giả định xóa bản sao ở destination tự đảo ngược mọi tác động downstream.

## 17. Policy enforcement và data loss prevention

Policy cần được thực thi trên toàn luồng, không chỉ tại source hoặc destination.

### 17.1. Policy decision points

Có thể đặt kiểm soát tại API gateway, data access layer, broker, transfer service, storage policy, DLP engine và destination consumer. Xác định policy nào là authoritative và cách đồng bộ version.

### 17.2. DLP và sensitive data detection

DLP có thể phát hiện pattern như credential, PII hoặc dữ liệu regulated trước khi export. Kết quả có thể dùng để block, quarantine, redact hoặc yêu cầu approval. False positive/negative cần được quản lý.

### 17.3. Policy drift

Source và destination có thể áp dụng policy khác nhau hoặc cập nhật không đồng thời. Theo dõi version, effective date và exception. Khi policy service không khả dụng, quyết định với dữ liệu nhạy cảm nên fail closed hoặc pending.

### 17.4. Data usage control

Một số luồng cần hạn chế purpose, onward transfer, download hoặc retention. Metadata policy có thể giúp consumer áp dụng rule nhưng cần được bảo vệ khỏi sửa đổi.

### 17.5. Exception

Exception cần scope, owner, reason, approval, compensating control và expiry. Không cho phép exception ở source tự động nới policy tại mọi destination.

## 18. Monitoring, audit và lineage xuyên boundary

### 18.1. Audit fields

Ghi:

- Flow ID và boundary crossed.
- Source/destination resource và identity.
- Actor hoặc workload principal.
- Data classification, tenant và purpose.
- Protocol, schema và transformation version.
- Transfer ID, batch/event ID và correlation.
- Bytes/records, thời gian và kết quả.
- Encryption/key reference và policy decision.
- Approval/exception reference.
- Retry, replay, quarantine và deletion event.

Không ghi raw payload hoặc secret nếu không cần.

### 18.2. Monitoring signals

- Egress tới destination chưa được phê duyệt.
- Data volume hoặc record count tăng bất thường.
- Cross-tenant/cross-account transfer ngoài baseline.
- Encryption hoặc certificate failure.
- Signature/provenance mismatch.
- Schema drift và rejected record spike.
- Queue lag, duplicate, replay hoặc partial failure.
- Access/decrypt event từ principal lạ.
- Destination region hoặc resource ID thay đổi.
- Temporary copy vượt retention.

### 18.3. End-to-end correlation

Dùng flow ID, transfer ID và correlation ID xuyên source, intermediary và destination. Không dùng một correlation ID làm secret hoặc quyền truy cập. Bảo đảm log ở các hệ thống có thể liên kết nhưng vẫn tôn trọng data minimization.

### 18.4. Data lineage

Lineage cần trả lời dữ liệu bắt đầu từ đâu, qua transform nào, bản sao ở đâu, ai đã truy cập và consumer cuối là ai. Với data lake hoặc analytics, lineage giúp xác định downstream dataset cần xử lý khi source bị compromise hoặc có yêu cầu deletion.

## 19. Incident response cho cross-boundary flow

Khi phát hiện dữ liệu đi sai destination, bị lộ hoặc bị sửa, cần xử lý cả luồng và các bản sao.

### 19.1. Khoanh vùng

- Xác định flow ID, source, intermediary và destination.
- Xác định data classification, field, tenant và số record.
- Xác định identity, token, key và principal đã dùng.
- Xác định thời gian, volume và các bản sao.
- Kiểm tra downstream consumer và onward transfer.
- Giữ log, manifest, hash, signature và audit evidence.

### 19.2. Ứng phó

1. Dừng hoặc hạn chế flow nếu có thể mà không làm mất evidence.
2. Revoke credential, token hoặc trust relationship liên quan.
3. Chặn destination hoặc network route không được phép.
4. Cô lập/quarantine bản sao dữ liệu và job đang chạy.
5. Xác định dữ liệu đã được đọc, export hoặc chuyển tiếp tiếp chưa.
6. Thông báo owner, security, privacy và vendor theo quy trình.
7. Xóa hoặc thu hồi bản sao theo legal/retention policy.
8. Rotate key và kiểm tra encryption/decrypt access.
9. Khôi phục luồng từ cấu hình và identity đã xác minh.
10. Đối soát dữ liệu source/destination và kiểm tra integrity.
11. Cập nhật inventory, policy và alert.
12. Retest boundary và xác nhận không còn route hoặc credential cũ.

### 19.3. Không chỉ dừng transfer

Dừng một job không xóa bản sao đã được tạo. Cần inventory destination, cache, queue, backup, export và downstream dataset để xác định phạm vi xử lý.

## 20. Kiểm thử cross-boundary data flow có phạm vi

Kiểm thử cần xác định flow, source, destination, identity, data class, tenant, region và giới hạn transfer. Dùng dataset thử nghiệm và destination được phê duyệt; không chuyển dữ liệu production sang môi trường ngoài phạm vi.

| Nhóm | Trường hợp cần xác minh | Kết quả mong đợi |
|---|---|---|
| Inventory | Thêm destination mới | Flow register và owner được cập nhật |
| Identity | Caller context bị mất giữa service | Destination từ chối hoặc dùng delegation hợp lệ |
| Authorization | Principal gửi data ngoài resource scope | Bị từ chối |
| Tenant | Record tenant A tới destination tenant B | Không cross-tenant nếu chưa được phép |
| Classification | Confidential data tới destination public | Block hoặc yêu cầu approval |
| Purpose | Consumer dùng data ngoài purpose | Policy từ chối |
| Encryption | TLS/certificate/key không hợp lệ | Transfer thất bại an toàn |
| Integrity | Payload/manifest bị thay đổi | Signature/hash mismatch được phát hiện |
| Provenance | Metadata source bị giả mạo | Không được coi là trusted |
| Egress | Destination ngoài allowlist | Network/policy chặn |
| Region | Transfer sang region không được phép | Bị từ chối |
| Transformation | Mapping đổi timezone/precision/status | Contract và reconciliation phát hiện |
| Minimization | Field không cần bị gửi | Projection/masking loại bỏ |
| Replay | Transfer/event cũ được phát lại | Idempotency hoặc replay control ngăn side effect |
| Ordering | Event stale đến sau event mới | Version/state check ngăn ghi đè sai |
| Partial failure | Destination commit nhưng ACK mất | Reconciliation không tạo duplicate |
| Cache | Quyền bị thu hồi nhưng cache còn dữ liệu | Cache invalidation/policy được áp dụng |
| Backup | Bản sao backup nằm sai region | Policy phát hiện và chặn |
| Retention | Flow đã kết thúc nhưng temporary copy còn tồn tại | Cleanup/expiry được xác minh |
| Audit | Transfer cross-boundary thành công/thất bại | Source, destination, actor và result được ghi |
| Incident | Destination bị compromise | Có thể dừng flow, revoke trust và truy vết bản sao |

### 20.1. Kiểm thử sau thay đổi

Đánh giá lại khi:

- Thêm hoặc thay source, intermediary hoặc destination.
- Thay cloud account, tenant, region hoặc vendor.
- Thay workload identity, federation hoặc token audience.
- Thay data classification, purpose hoặc sharing agreement.
- Thay schema, transformation, masking hoặc tokenization.
- Thay encryption key, certificate hoặc signature mechanism.
- Thay network route, proxy, egress hoặc private endpoint.
- Thay queue, replication, cache hoặc backup.
- Thay retention, deletion, legal hold hoặc DLP policy.
- Thay retry, replay, checkpoint hoặc consistency model.

Mỗi finding cần gắn flow ID, boundary, source/destination, principal, data class, policy, evidence và kết quả retest.

## 21. Ví dụ: chia sẻ dữ liệu đơn hàng sang analytics account

Một ứng dụng thương mại điện tử lưu đơn hàng trong production account. Analytics team cần dữ liệu để lập báo cáo trong một cloud account riêng. Một transfer job đọc dữ liệu, loại bỏ một số field nhạy cảm, biến đổi schema và ghi vào data lake.

### 21.1. Thiết kế có rủi ro

- Transfer job dùng credential quản trị production database.
- Analytics bucket cho phép nhiều principal đọc.
- Job copy toàn bộ record, bao gồm email và payment reference.
- Tenant ID lấy từ field do producer cung cấp.
- Encryption key được chia sẻ rộng giữa hai account.
- Không ghi transformation version hoặc transfer manifest.
- Destination region không được xác minh.
- Retry có thể tạo duplicate partition.
- Temporary export file không có retention.

Các vấn đề này có thể gây lộ PII, cross-tenant exposure, access quá rộng và khó xác định bản sao khi cần deletion.

### 21.2. Thiết kế an toàn hơn

1. Data owner phê duyệt purpose, field và destination.
2. Source identity chỉ có quyền đọc projection cần thiết.
3. Tenant scope được xác định bằng metadata đáng tin.
4. Transfer job dùng workload identity riêng và short-lived credential.
5. Destination account/resource ID và region được xác minh trước khi chạy.
6. Chỉ export field cần thiết; mask/tokenize identifier nếu phù hợp.
7. TLS và encryption at rest dùng key policy giới hạn cho transfer principal.
8. Manifest ghi flow ID, source snapshot, transformation version, record count và hash.
9. Destination validate schema, provenance và policy trước khi publish dataset.
10. Idempotency key và partition version ngăn duplicate.
11. Audit ghi actor, source/destination, data class, key reference và result.
12. Temporary copy và staging data được expire theo retention.
13. Có lineage để xác định dataset downstream khi source hoặc policy thay đổi.

### 21.3. Data flow tham khảo

~~~text
Production order database
          |
          v
Scoped read identity
          |
          v
Approved field projection
          |
          v
Transform + mask/tokenize
          |
          v
Encrypted transfer + signed manifest
          |
          v
Destination account/region validation
          |
          v
Analytics data lake
          |
          v
Schema + provenance + access policy check
          |
          v
Approved analytics consumers
~~~

### 21.4. Kiểm soát theo lớp

| Lớp | Kiểm soát |
|---|---|
| Governance | Purpose, owner, data sharing approval |
| Source | Read-only projection và tenant scope |
| Identity | Workload identity, short-lived credential |
| Transfer | TLS, signature, manifest và egress allowlist |
| Data | Minimization, masking và classification |
| Destination | Account/region validation, KMS và RBAC |
| Reliability | Idempotency, checkpoint và reconciliation |
| Operations | Audit, lineage, retention và incident response |

## 22. Sai lầm thường gặp

- **Chỉ vẽ network flow:** bỏ qua identity, tenant, purpose và data classification.
- **Tin boundary nội bộ:** service trong cùng network vẫn có thể thuộc trust domain khác.
- **Chỉ authorize ở source:** destination có thể nhận dữ liệu sau khi policy đã thay đổi.
- **Dùng service identity quá rộng:** tạo confused deputy và tăng blast radius.
- **Chuyển tiếp access token nguyên bản:** token có thể có audience/scope không phù hợp với downstream.
- **Coi encryption là đủ:** principal có quyền decrypt vẫn có thể đọc hoặc export dữ liệu.
- **Không inventory intermediary:** cache, broker, staging và temporary file giữ bản sao ngoài dự kiến.
- **Hạ classification khi đổi format:** dữ liệu vẫn nhạy cảm sau khi serialize hoặc copy.
- **Không giới hạn purpose:** dữ liệu được chia sẻ cho một mục đích bị dùng lại cho mục đích khác.
- **Tin metadata do producer tự khai:** tenant/source field có thể bị giả mạo.
- **Không kiểm tra region:** replication và backup có thể đưa dữ liệu ra ngoài vùng cho phép.
- **Giả định exactly-once:** side effect vẫn có thể duplicate khi ACK hoặc checkpoint thất bại.
- **Không xử lý cache sau revoke:** dữ liệu tiếp tục truy cập được sau khi quyền bị thu hồi.
- **Chỉ dừng job khi có incident:** bản sao ở destination, backup và downstream vẫn tồn tại.
- **Không giữ lineage:** không thể xác định ai đã nhận hoặc biến đổi dữ liệu.
- **Exception không hết hạn:** luồng tạm thời trở thành đường chia sẻ vĩnh viễn.

## 23. Checklist rà soát Cross-boundary data flow

- [ ] Mỗi data flow có ID, owner, purpose, source, intermediary và destination.
- [ ] Boundary được phân loại theo service, tenant, network, account, organization, region và data classification.
- [ ] Producer/consumer identity và delegated context được xác minh.
- [ ] Authorization áp dụng ở source và destination theo action/resource/tenant.
- [ ] Confused deputy và token audience/scope được kiểm soát.
- [ ] Data classification, field sensitivity và purpose đi cùng flow.
- [ ] Không tự động hạ classification khi copy, transform hoặc aggregate.
- [ ] Data minimization, masking hoặc tokenization được áp dụng.
- [ ] TLS, certificate validation và encryption at rest được cấu hình.
- [ ] Key owner, decrypt permission, rotation và revoke được xác định.
- [ ] Integrity, signature, checksum và provenance phù hợp với threat model.
- [ ] Schema, transformation version và semantic mapping được quản lý.
- [ ] Egress destination, DNS, proxy và network route có allowlist.
- [ ] Cross-account/tenant/region transfer được phê duyệt và kiểm tra resource ID.
- [ ] Vendor/partner flow có purpose, retention, onward transfer và deletion terms.
- [ ] Cache, queue, staging, temporary file, backup và snapshot được inventory.
- [ ] Replay, duplicate, ordering, partial failure và idempotency có xử lý.
- [ ] Retention, legal hold, deletion và replica cleanup có owner.
- [ ] DLP/policy enforcement có decision point và exception expiry.
- [ ] Audit ghi flow, source, destination, principal, data class và outcome.
- [ ] Lineage/correlation cho phép truy vết source tới downstream consumer.
- [ ] Có alert cho destination drift, egress spike, policy mismatch và integrity failure.
- [ ] Incident response có thể dừng flow, revoke trust và tìm mọi bản sao.
- [ ] Kiểm thử được thực hiện trong phạm vi phê duyệt và sau thay đổi.

## Kết luận

Cross-boundary data flow là nơi dữ liệu, identity và policy đi qua những vùng có mức độ tin cậy hoặc trách nhiệm khác nhau. Bảo vệ luồng cần inventory end-to-end, xác định rõ source/intermediary/destination, giữ provenance, truyền đúng identity context và authorize ở cả hai phía. Encryption, integrity, data minimization, purpose limitation, egress control và key management phải phù hợp với classification và boundary thực tế. Cache, queue, staging, backup và downstream copy đều thuộc vòng đời dữ liệu. Khi retry, partial failure, deletion và incident response được thiết kế cùng lineage và audit, tổ chức có thể chia sẻ dữ liệu đúng mục đích mà vẫn giữ được khả năng kiểm soát và truy vết xuyên suốt.

