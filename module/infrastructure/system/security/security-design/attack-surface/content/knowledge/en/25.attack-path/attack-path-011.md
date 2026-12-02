# Attack path impact

## Mục tiêu bài học

Sau bài này, bạn có thể đánh giá tác động khi một attack path được khai thác thành công; xác định asset và business capability bị ảnh hưởng; phân tích confidentiality, integrity, availability, safety, privacy và nghĩa vụ pháp lý; ước lượng blast radius theo tenant, khách hàng, region và dependency; phân biệt impact với likelihood và exploitability; xây dựng scenario có điều kiện và bằng chứng; đồng thời ưu tiên remediation theo rủi ro thực tế. Bạn cũng sẽ biết cách ghi nhận tác động trực tiếp, gián tiếp và dây chuyền; kiểm tra giả định về quyền, dữ liệu và khả năng khôi phục; và xác minh rằng remediation đã giảm tác động của đường tấn công.

## 1. Attack path impact là gì?

**Attack path impact** là hậu quả có thể xảy ra khi một actor khai thác thành công một chuỗi bước từ starting point qua các component/trust boundary đến asset hoặc business capability. Đánh giá impact trả lời câu hỏi: nếu đường đi này thành công, điều gì có thể bị đọc, thay đổi, ngừng hoạt động, mất kiểm soát hoặc lan sang hệ thống khác?

Một attack path thường có:

- Starting position và entry point.
- Các bước khai thác hoặc trust assumption.
- Component trung gian và identity/permission.
- Asset đích hoặc hành động có thể thực hiện.
- Điều kiện để đạt được tác động.
- Control có thể ngăn, giới hạn hoặc phát hiện.

Impact không chỉ là giá trị của node cuối. Một service bị chiếm có thể cho phép đọc secret, giả mạo identity, thay đổi dữ liệu, phát hành artifact hoặc gọi các service downstream. Tác động có thể xuất hiện ở nhiều asset và tiếp tục lan qua dependency.

Ví dụ, một endpoint import file bị khai thác có thể dẫn đến worker execution. Worker có quyền đọc object storage và gửi event sang billing service. Impact có thể gồm lộ file, giả mạo event, thay đổi trạng thái hóa đơn và ảnh hưởng khách hàng ở nhiều tenant. Đánh giá chỉ ghi “remote code execution trên worker” sẽ chưa phản ánh đầy đủ hậu quả.

## 2. Vì sao cần đánh giá impact theo đường đi?

Một vulnerability hoặc entry point không thể hiện đầy đủ tác động nếu không biết attacker có thể tiếp cận asset nào và với quyền gì.

Đánh giá theo attack path giúp:

- Nối lỗi kỹ thuật với dữ liệu và hoạt động kinh doanh bị ảnh hưởng.
- Nhận diện quyền của component trung gian và khả năng pivot.
- Xác định số tenant, khách hàng, region hoặc service có thể bị tác động.
- Phân biệt một lỗi cô lập với một đường dẫn đến shared control plane.
- Ưu tiên remediation dựa trên hậu quả thực tế thay vì chỉ đếm CVE.
- Xác định control nào giảm impact ngay cả khi entry point chưa thể loại bỏ.
- Lập kế hoạch incident response, containment và recovery.
- Giải thích rủi ro cho owner và người phê duyệt exception.

Một lỗi có exploitability cao nhưng chỉ tác động dữ liệu thử nghiệm có thể có impact thấp hơn đường khó khai thác nhưng dẫn tới signing key, identity provider hoặc production control plane. Ngược lại, asset có tên “critical” không tự chứng minh rằng mọi path đến nó đều có impact tối đa; cần xác định quyền và hành động thực tế.

## 3. Phân biệt impact, likelihood, exploitability và risk

Các yếu tố liên quan nhưng không đồng nghĩa:

- **Impact:** hậu quả nếu attack path thành công.
- **Likelihood:** khả năng scenario xảy ra trong khoảng thời gian hoặc điều kiện đã xác định.
- **Exploitability:** mức độ dễ thực hiện các bước khai thác, xét yêu cầu kỹ năng, quyền, điều kiện và độ tin cậy.
- **Exposure:** mức độ entry point có thể được tiếp cận từ Internet, partner, internal network hoặc privileged channel.
- **Risk:** đánh giá kết hợp khả năng xảy ra và hậu quả, theo phương pháp của tổ chức.

Không nên gộp mọi yếu tố thành một điểm duy nhất mà không giữ lại giải thích. Một risk score có thể hỗ trợ sắp xếp công việc nhưng reviewer cần biết impact, likelihood và confidence riêng.

Một biểu thức khái quát:

\[
Risk \approx Likelihood \times Impact
\]

Đây là mô hình khái niệm, không phải công thức định lượng bắt buộc. Tổ chức có thể dùng ma trận định tính, scoring rubric hoặc phương pháp định lượng; cần công bố cách chấm, trọng số và giới hạn.

## 4. Xác định asset và business capability bị ảnh hưởng

Trước khi chấm impact, liệt kê asset mà path có thể tiếp cận và chức năng nghiệp vụ phụ thuộc vào chúng.

Nhóm asset cần xem xét:

- **Data:** PII, hồ sơ khách hàng, dữ liệu thanh toán, hợp đồng, source code, audit log, backup.
- **Identity:** user account, service account, workload identity, signing key, session và federation trust.
- **Application:** API, web service, worker, admin console, serverless function.
- **Infrastructure:** VM, container, cluster, network, DNS, load balancer và control plane.
- **Storage:** database, object bucket, cache, file share, search index và data warehouse.
- **Supply chain:** source repository, CI runner, artifact, package registry và signing service.
- **Business capability:** payment, order processing, identity lifecycle, tenant provisioning, production release.
- **Recovery capability:** backup, restore credential, key management, DR environment và incident tooling.

Một asset record cho impact assessment nên ghi:

| Trường | Câu hỏi cần trả lời |
|---|---|
| Asset identity | Chính xác tài sản hoặc capability nào bị tác động? |
| Owner | Ai chịu trách nhiệm nghiệp vụ/kỹ thuật? |
| Classification | Dữ liệu có mức nhạy cảm nào? |
| Criticality | Mất C/I/A ảnh hưởng đến dịch vụ ra sao? |
| Tenant/customer scope | Có bao nhiêu tenant hoặc khách hàng liên quan? |
| Dependency | Service nào phụ thuộc asset? |
| Privilege | Attacker có thể đọc, ghi, xóa, ký, cấp quyền hay triển khai? |
| Recovery | Có backup, restore và alternate path không? |
| Evidence | Nguồn nào chứng minh quyền và dependency? |

Không đánh giá impact dựa trên tên asset hoặc CMDB criticality duy nhất. Xác minh dữ liệu thực tế, quyền truy cập, dependency và business owner.

## 5. Các chiều tác động: CIA và hơn thế nữa

### 5.1. Confidentiality

Confidentiality impact xảy ra khi dữ liệu hoặc thông tin bị tiết lộ cho actor không được phép.

Đánh giá:

- Loại dữ liệu: public, internal, confidential, restricted hoặc regulated.
- Số record, user, tenant và thời gian dữ liệu bị truy cập.
- Dữ liệu có thể được export hàng loạt hay chỉ xem từng record?
- Secret/key có thể dùng để tiếp cận asset khác không?
- Log, metadata, aggregate hoặc backup có tiết lộ thông tin nhạy cảm không?
- Dữ liệu có được mã hóa và key có nằm trong cùng attack path không?

Một endpoint chỉ trả metadata có thể làm lộ tenant existence hoặc relationship; một secret có thể không chứa dữ liệu khách hàng nhưng cho phép truy cập database hoặc giả mạo service.

### 5.2. Integrity

Integrity impact xảy ra khi attacker có thể thay đổi dữ liệu, cấu hình, policy, artifact hoặc quyết định nghiệp vụ.

Đánh giá:

- Có thể tạo, sửa, xóa hoặc approve record nào?
- Có thể thay đổi owner, tenant, role, permission hoặc billing state không?
- Có thể sửa artifact, package, image, deployment manifest hoặc signing metadata không?
- Có thể làm sai lệch audit, log, metric hoặc evidence không?
- Có thể thay đổi kết quả thanh toán, hoàn tiền, đơn hàng hoặc entitlement không?
- Có cơ chế transaction, versioning, approval và reconciliation không?

Integrity impact có thể tồn tại dù attacker không đọc được dữ liệu. Ví dụ, sửa routing hoặc DNS có thể chuyển traffic sang endpoint giả; thay đổi IAM policy có thể mở quyền lâu dài.

### 5.3. Availability

Availability impact là khả năng làm gián đoạn hoặc giảm chất lượng dịch vụ, dữ liệu hoặc quy trình khôi phục.

Đánh giá:

- Service hoặc business process nào có thể bị ngừng?
- Số người dùng/tenant/region bị ảnh hưởng?
- Có thể gây DoS, queue backlog, cache stampede hoặc resource exhaustion không?
- Có thể xóa dữ liệu, khóa account, phá backup hoặc làm hỏng control plane không?
- RTO/RPO và phương án failover có đáp ứng được không?
- Phục hồi cần thao tác thủ công, vendor hoặc key nào?

Không chỉ đo availability bằng thời gian downtime. Queue delay, dữ liệu stale, chức năng degraded hoặc không thể phát hành bản vá cũng có thể gây impact đáng kể.

### 5.4. Safety và physical impact

Với hệ thống điều khiển thiết bị, OT, IoT, healthcare hoặc vận hành vật lý, xem xét nguy cơ ảnh hưởng đến con người, thiết bị và môi trường. Chỉ thực hiện đánh giá trong phạm vi domain phù hợp; không suy luận safety impact nếu hệ thống không điều khiển chức năng vật lý.

## 6. Privacy, pháp lý và nghĩa vụ hợp đồng

Một attack path có thể làm lộ hoặc thay đổi dữ liệu cá nhân, dữ liệu tài chính hoặc thông tin được bảo vệ theo hợp đồng.

Đánh giá:

- Data subject và loại dữ liệu liên quan.
- Vị trí lưu trữ, truyền và xử lý dữ liệu.
- Nghĩa vụ thông báo, thời hạn và bên nhận thông báo.
- Hợp đồng với khách hàng, processor, vendor và partner.
- Yêu cầu retention, deletion, residency và audit.
- Khả năng chứng minh phạm vi dữ liệu bị ảnh hưởng.
- Chi phí điều tra, thông báo, hỗ trợ và khắc phục.

Không tự đưa ra kết luận pháp lý chỉ từ sơ đồ kỹ thuật. Ghi lại dữ kiện về loại dữ liệu, số lượng, thời gian và phạm vi; chuyển owner pháp lý/privacy đánh giá nghĩa vụ áp dụng.

## 7. Business impact và quy trình nghiệp vụ

Asset kỹ thuật cần được liên kết với business capability. Một database có thể hỗ trợ thanh toán, định danh, quản lý đơn hàng hoặc vận hành nội bộ; mức impact phụ thuộc vai trò của nó.

Các câu hỏi:

- Quy trình nào dừng hoặc cho kết quả sai nếu asset bị tác động?
- Khách hàng có thể tiếp tục dùng chức năng cốt lõi không?
- Có quy trình manual fallback không và duy trì được bao lâu?
- Sự cố ảnh hưởng doanh thu, fulfillment, customer support hoặc partner settlement ra sao?
- Có thể mất deadline, SLA hoặc nghĩa vụ hợp đồng nào?
- Có ảnh hưởng đến khả năng phát hành, rollback hoặc khôi phục không?

Phân biệt impact kỹ thuật với impact kinh doanh. Ví dụ, một worker có thể bị dừng trong vài phút nhưng nếu nó xử lý hàng đợi giao dịch duy nhất, backlog có thể kéo dài nhiều giờ và ảnh hưởng settlement.

## 8. Direct impact, indirect impact và cascading impact

- **Direct impact:** kết quả trực tiếp tại asset bị khai thác, như đọc bảng customer hoặc xóa object.
- **Indirect impact:** hậu quả thông qua dependency, như service mất khả năng xử lý do credential bị revoke.
- **Cascading impact:** sự cố lan qua nhiều service/region/tenant do shared dependency hoặc retry behavior.
- **Second-order impact:** hậu quả phát sinh sau phản ứng, như rotate nhầm key làm gián đoạn dịch vụ hoặc restore backup chứa dữ liệu cũ.

Ví dụ một shared identity provider bị xâm nhập:

1. Attacker truy cập signing key hoặc cấu hình federation.
2. Token giả được chấp nhận bởi nhiều resource server.
3. Nhiều service tin identity sai.
4. Customer data và admin function bị ảnh hưởng.
5. Incident response phải revoke session, rotate key và xác minh log trên nhiều hệ thống.
6. Việc revoke có thể gây gián đoạn đăng nhập trong lúc khôi phục trust.

Khi mô hình hóa cascade, không mặc định mọi dependency đều bị compromise. Ghi từng điều kiện lan truyền, control và điểm dừng có thể có.

## 9. Blast radius

**Blast radius** là phạm vi tối đa có thể bị ảnh hưởng nếu một node hoặc attack path bị khai thác thành công, theo điều kiện đã xác định.

Đánh giá theo nhiều chiều:

- Số user, tenant và customer.
- Số service, workload và environment.
- Số account, subscription, project và region.
- Số record, file, secret hoặc artifact.
- Số credential/role có thể bị lạm dụng.
- Số downstream system và partner.
- Thời gian attacker có thể duy trì access.
- Khả năng lan sang backup, DR hoặc control plane.

Blast radius không nhất thiết bằng toàn bộ hệ thống có kết nối. Cần tính theo quyền, segmentation, tenant scope và data policy thực tế.

### 9.1. Shared service và tập trung rủi ro

Identity provider, DNS, KMS, secret manager, package registry, CI/CD platform và central logging thường phục vụ nhiều workload. Một sự cố tại shared service có thể ảnh hưởng nhiều attack path. Ghi rõ dependency fan-out, quyền mà service có thể cấp và phương án thay thế.

### 9.2. Cross-tenant impact

Nếu một service có quyền đọc dữ liệu nhiều tenant, xác định liệu attacker có thể chọn tenant tùy ý hay chỉ tenant được cấp trong context. Xem xét shared database, cache, queue, search index và export. Không mặc định một lỗi ở một tenant chỉ ảnh hưởng tenant đó nếu service identity hoặc query scope có quyền rộng.

## 10. Impact theo identity và privilege

Quyền của component trung gian thường quyết định impact lớn hơn quyền của actor ban đầu.

Ghi lại:

- Principal và credential tại từng chặng.
- Permission cụ thể và resource scope.
- Có quyền assume role, impersonate hoặc delegate không?
- Có thể đọc secret, signing key hoặc token khác không?
- Có thể tạo identity, cấp role hoặc thay đổi trust policy không?
- Có thể deploy code, image hoặc configuration không?
- Có quyền truy cập backup, audit hoặc recovery system không?
- Quyền có giới hạn theo tenant, environment hoặc thời gian không?

Một workload chỉ cần đọc một bucket có thể gây impact lớn nếu bucket chứa backup của toàn bộ khách hàng. Một service account có quyền `*` trên cloud project có thể mở đường tới nhiều asset khác dù entry point ban đầu chỉ là một API nghiệp vụ.

## 11. Data impact và phạm vi dữ liệu

Khi attack path dẫn đến data store, cần xác định chính xác khả năng truy cập:

- Đọc một object, một row, một tenant hay toàn bộ dataset?
- Ghi field nào, thay đổi trạng thái nào hoặc xóa được gì?
- Có thể export/stream dữ liệu hàng loạt không?
- Có thể truy cập index, replica, cache hoặc backup không?
- Có thể sửa audit trail hoặc xóa evidence không?
- Dữ liệu có được tokenization, masking hoặc encryption không?
- Key decryption có reachable qua cùng path không?

Ước lượng số record nên dựa trên query scope, permission và data inventory. Nếu chưa biết chính xác, ghi khoảng ước lượng, giả định và confidence; không đưa ra con số chính xác giả tạo.

## 12. Integrity impact đối với software supply chain

Attack path qua repository, runner, registry hoặc deployment có thể tác động đến nhiều consumer.

Đánh giá:

- Có thể sửa source code hoặc workflow không?
- Có thể lấy token/secret của build runner không?
- Có thể phát hành package/image giả hoặc thay digest không?
- Có thể giả mạo provenance/signature không?
- Có thể bypass review, approval hoặc deployment gate không?
- Artifact có được dùng bởi bao nhiêu service/tenant?
- Có thể duy trì persistence qua release mới hoặc cache không?

Một package bị compromise có thể ảnh hưởng downstream consumers vượt xa repository gốc. Cần liên kết artifact lineage, provenance và deployment inventory để ước lượng blast radius.

## 13. Availability impact và recovery capability

Đánh giá availability phải bao gồm cách khôi phục, không chỉ cách service fail.

Ghi nhận:

- Service criticality và dependency chain.
- RTO/RPO theo business owner.
- Backup frequency, integrity và isolation.
- Restore test gần nhất.
- Dependency vào KMS, identity provider, DNS hoặc vendor.
- Capacity và failover region.
- Queue retention, retry và DLQ.
- Khả năng rollback hoặc redeploy artifact tin cậy.
- Quyền truy cập recovery account và break-glass process.

Backup không có giá trị phục hồi nếu attacker cũng có thể xóa backup hoặc chiếm credential restore. Một attack path tới backup control plane có thể làm impact availability tăng mạnh.

## 14. Thời gian, persistence và detection window

Impact có thể tăng theo thời gian attacker duy trì quyền truy cập.

Đánh giá:

- Credential/token tồn tại bao lâu?
- Có thể tạo persistence như account, key, webhook hoặc scheduled task không?
- Log/audit có thể bị sửa hoặc tắt không?
- Alert phát hiện trong bao lâu?
- Có thể exfiltrate dữ liệu theo batch nhỏ để tránh threshold không?
- Revocation có propagate đến mọi region/service không?
- Có cơ chế xác minh attacker đã bị loại bỏ hoàn toàn không?

Phân biệt thời gian access tối đa theo cấu hình với thời gian access thực tế đã quan sát. Nếu không có bằng chứng về persistence, không khẳng định attacker đã duy trì lâu dài; mô tả khả năng và điều kiện.

## 15. Scenario analysis

Một scenario tốt mô tả điều kiện, hành động và hậu quả cụ thể.

Khung mô tả:

1. Starting actor/position.
2. Entry point và exposure.
3. Vulnerability/misconfiguration/trust assumption.
4. Component và identity trung gian.
5. Permission và asset có thể tiếp cận.
6. Hành động attacker có thể thực hiện.
7. Direct impact.
8. Indirect/cascading impact.
9. Control hiện có và điểm dừng.
10. Evidence, confidence và giả định còn thiếu.

Ví dụ ngắn:

```text
Starting point: unauthenticated Internet client
Entry point: document preview API
Weakness: archive parser accepts crafted input
Intermediate asset: preview worker
Identity: worker role can read tenant document bucket
Target: stored documents and preview output
Direct impact: unauthorized document access
Possible cascade: worker token reaches shared metadata service
Impact boundary: depends on bucket scope and metadata restrictions
Evidence needed: parser version, worker IAM, bucket policy, runtime logs
```

Scenario cần nêu rõ “có thể” khi còn giả định. Chỉ dùng “đã xảy ra” khi có evidence incident hoặc test được phê duyệt xác nhận.

## 16. Attack path impact matrix

Có thể đánh giá từng chiều theo thang định tính, ví dụ Low/Moderate/High/Critical. Mô tả tiêu chí cho từng mức để các team chấm nhất quán.

| Chiều | Low | Moderate | High | Critical |
|---|---|---|---|---|
| Confidentiality | Nội dung public/ít nhạy cảm | Dữ liệu nội bộ giới hạn | Dữ liệu khách hàng/nhạy cảm đáng kể | Khối lượng lớn dữ liệu restricted hoặc secret nền tảng |
| Integrity | Thay đổi không quan trọng, dễ khôi phục | Thay đổi một nhóm record có kiểm soát | Giao dịch/quyền/cấu hình quan trọng | Trust root, signing key, IAM/control plane hoặc ledger cốt lõi |
| Availability | Chức năng phụ bị gián đoạn ngắn | Một service/nhóm user bị ảnh hưởng | Business-critical service hoặc nhiều tenant | Nền tảng cốt lõi/đa region hoặc recovery bị phá vỡ |
| Privacy/legal | Không có dữ liệu cá nhân đáng kể | Phạm vi hạn chế, nghĩa vụ thấp | Nhiều data subject hoặc nghĩa vụ thông báo | Quy mô lớn, dữ liệu đặc biệt hoặc nghĩa vụ nghiêm trọng |
| Blast radius | Một component cô lập | Một service/tenant | Nhiều service/tenant | Shared control plane hoặc nhiều account/region |
| Recovery | Khôi phục tự động nhanh | Cần thao tác có kế hoạch | Khôi phục kéo dài hoặc phụ thuộc vendor | Không có restore tin cậy hoặc trust root bị mất |

Bảng này là ví dụ để xây dựng rubric. Tổ chức cần điều chỉnh theo ngành, dữ liệu, nghĩa vụ và tolerance. Không dùng nhãn Critical nếu không có tiêu chí và evidence phù hợp.

## 17. Tổng hợp impact mà không che mất chi tiết

Có thể tổng hợp một mức impact tổng thể sau khi chấm từng chiều. Một số phương pháp:

- Lấy mức cao nhất khi một chiều có hậu quả không thể chấp nhận.
- Dùng trọng số theo business criticality và regulatory obligation.
- Dùng scenario-based scoring để xem các điều kiện có thể xảy ra cùng lúc.
- Dùng quantitative estimate khi có dữ liệu đáng tin về downtime, record count hoặc financial exposure.

Không lấy trung bình đơn giản nếu nó làm giảm một chiều cực kỳ nghiêm trọng. Ví dụ, availability thấp không bù được confidentiality critical trong một sự cố rò rỉ dữ liệu lớn.

Ghi cả mức tổng hợp và từng chiều. Nếu reviewer thay đổi mức impact, cần ghi lý do, evidence và owner phê duyệt.

## 18. Ước lượng định lượng và giới hạn

Khi dữ liệu đủ tin cậy, có thể ước lượng:

- Số tenant/customer bị ảnh hưởng.
- Số record/file có thể truy cập.
- Số service/region bị gián đoạn.
- Downtime hoặc backlog duration.
- Chi phí phục hồi, hỗ trợ và vận hành.
- Financial transaction value có thể bị thay đổi.
- Thời gian cần để rotate credential và rebuild trust.

Ghi nguồn, khoảng thời gian, giả định và khoảng bất định. Ví dụ, “tối đa 12 tenant theo IAM scope đã quan sát” có ý nghĩa hơn một con số không có nguồn. Không nhân một giá trị tài chính giả định với toàn bộ khách hàng khi chưa chứng minh đường đi tới dữ liệu hoặc giao dịch đó.

## 19. Likelihood và exploitability của path

Impact cần được xem cùng khả năng path được khai thác.

Yếu tố likelihood/exploitability:

- Entry point public hay cần account/partner identity?
- Attacker cần quyền hoặc tương tác trước đó nào?
- Lỗ hổng có exploit công khai hoặc khai thác thực tế không?
- Điều kiện kỹ thuật có ổn định và lặp lại được không?
- Có cần vượt nhiều control độc lập không?
- Có phụ thuộc race condition, timing hoặc cấu hình hiếm không?
- Có detection, rate limit hoặc approval làm giảm khả năng thành công không?
- Attacker có thể đạt được credential/starting position với chi phí nào?

Không nhầm “impact Critical” với “risk Critical”. Một path có impact lớn nhưng likelihood thấp vẫn cần quản lý; một path có likelihood cao và impact vừa phải cũng có thể cần ưu tiên sớm.

## 20. Confidence và evidence

Mỗi kết luận impact cần có mức confidence và evidence.

Nguồn evidence:

- IAM policy, role trust và effective permission.
- Database query scope, RLS, bucket policy và cache key.
- Network route, firewall, security group và flow log.
- API route, middleware, code path và test report.
- Queue producer/consumer configuration.
- Data classification, owner record và dependency inventory.
- Backup/restore test, RTO/RPO và business impact analysis.
- Incident record hoặc threat intelligence đã được xác minh.

Phân loại confidence:

- **Confirmed:** quyền, data path hoặc impact được chứng minh trong scope.
- **Strongly supported:** nhiều nguồn độc lập hỗ trợ nhưng còn một số điều kiện chưa test.
- **Hypothesis:** scenario hợp lý nhưng cần xác minh quyền hoặc dependency.
- **Disproved:** bằng chứng cho thấy một điều kiện quan trọng không tồn tại trong scope hiện tại.

Confidence không thay thế severity. Impact cao, confidence thấp nên tạo hành động xác minh; không tự động hạ xuống Low chỉ vì chưa có test exploit.

## 21. Controls có thể giảm impact

Không phải lúc nào cũng có thể đóng entry point ngay. Có thể giảm impact bằng cách giới hạn quyền và phạm vi asset mà path có thể tiếp cận.

### 21.1. Least privilege

- Giới hạn service identity theo đúng resource và action.
- Tách read, write, delete, export, admin và deploy permission.
- Dùng credential ngắn hạn, audience và scope hẹp.
- Giảm quyền wildcard và cross-account trust.
- Tách runtime identity khỏi build/deploy identity.

### 21.2. Segmentation và isolation

- Tách management plane, data plane và build plane.
- Giới hạn east-west traffic theo dependency.
- Tách tenant data/cache/storage theo policy.
- Hạn chế egress và metadata/control-plane access.
- Giới hạn blast radius theo account, namespace và region.

### 21.3. Data minimization

- Chỉ cấp data field cần thiết cho service.
- Mask/tokenize dữ liệu khi phù hợp.
- Giới hạn bulk export và query volume.
- Tách secret khỏi application data.
- Giảm retention và xóa dữ liệu không còn cần.

### 21.4. Resilience và recovery

- Backup bất biến hoặc tách quyền xóa.
- Restore test và recovery account riêng.
- Rate limit, circuit breaker và queue quota.
- Redundant service và failover có kiểm soát.
- Runbook revoke credential, isolate workload và rebuild trust.

### 21.5. Detection và response

- Audit data access và privilege change.
- Alert cho bulk export, unusual tenant access và role escalation.
- Theo dõi key/credential use và deployment provenance.
- Giữ log ở hệ thống tách biệt quyền sửa.
- Diễn tập containment và recovery cho shared asset.

Control giảm impact cần được kiểm tra trên đường đi thực tế. Ví dụ, giới hạn quyền của worker chỉ có tác dụng nếu worker không thể lấy credential khác hoặc gọi một service có quyền rộng thay mặt nó.

## 22. Attack path và control failure

Khi đánh giá impact, xem xét các control có thể bị vượt qua hoặc cùng phụ thuộc vào một root of trust.

Ví dụ:

- WAF và gateway cùng dựa trên một route config bị thay đổi.
- Nhiều service dùng chung một signing key.
- Backup và production dùng chung admin identity.
- Logging và application cùng dùng một credential có thể xóa audit.
- Tenant filter ở API nhưng cache/data export không có tenant scope.
- Approval pipeline bị bypass bởi service account có quyền deploy trực tiếp.

Nếu nhiều control cùng phụ thuộc một identity hoặc control plane, không nên tính chúng là lớp bảo vệ độc lập. Ghi shared dependency và phân tích failure scenario.

## 23. Ví dụ: attack path từ file import đến dữ liệu khách hàng

Một SaaS nhận file import qua public API. API lưu file vào object storage và gửi event cho worker. Worker parse file, đọc mapping từ database và ghi kết quả vào tenant data store. Worker identity có quyền đọc bucket dùng chung và truy cập một secret để gọi database.

Scenario impact:

1. Attacker gửi archive được chế tạo qua entry point upload.
2. Parser có thể bị khai thác nếu validation/decompression không an toàn.
3. Worker execution context bị kiểm soát.
4. Attacker có thể sử dụng quyền của worker để đọc file trong bucket hoặc gọi downstream service.
5. Nếu worker role không giới hạn tenant, dữ liệu nhiều tenant có thể bị ảnh hưởng.
6. Nếu secret có quyền database rộng, attacker có thể đọc hoặc sửa nhiều record.

Phân tích impact:

- **Confidentiality:** file import và customer record có thể bị đọc.
- **Integrity:** dữ liệu import hoặc trạng thái record có thể bị sửa.
- **Availability:** worker/queue có thể bị làm quá tải hoặc làm backlog tăng.
- **Privacy/legal:** có thể liên quan dữ liệu cá nhân của nhiều tenant.
- **Blast radius:** phụ thuộc bucket policy, worker role, tenant filter và database credential.
- **Recovery:** cần revoke worker credential, isolate queue, xác minh data integrity và reprocess job an toàn.

Các giả định cần xác minh: parser có vulnerability thực tế không; worker chạy với quyền gì; secret scope ra sao; database có tenant isolation không; audit có thể chứng minh record nào đã bị đọc/sửa không. Không kết luận toàn bộ customer database đã bị lộ nếu chưa có evidence.

Remediation có thể gồm sandbox parser, giới hạn file size/decompression, tách worker theo tenant hoặc job scope, giảm quyền bucket/database, short-lived identity, kiểm tra event provenance và alert cho truy cập bất thường.

## 24. Ví dụ: CI/CD path đến production signing key

Một workflow chạy cho pull request và dùng runner có thể truy cập secret để ký artifact. Nếu untrusted contribution có thể thực thi code trong job có secret, attacker có thể lấy signing key hoặc tạo artifact giả. Artifact được deployment pipeline tin cậy có thể lan đến nhiều production service.

Impact cần đánh giá:

- Signing key có ký mọi artifact hay chỉ một project?
- Có thể phát hành artifact cho bao nhiêu consumer?
- Deployment có kiểm tra provenance, digest và signer identity không?
- Có thể thu hồi key và xác định artifact đã ký bởi key đó không?
- Có thể rebuild/re-sign và redeploy trong thời gian nào?
- Audit có liên kết commit, build run, artifact và deployment không?

Tác động có thể là integrity compromise diện rộng, persistence qua release và chi phí khôi phục trust. Nếu key chỉ có scope cho test artifact và deployment gate độc lập xác minh provenance, blast radius có thể thấp hơn. Cần chứng minh scope thực tế.

## 25. Ví dụ: attack path qua shared identity provider

Một identity provider cấp token cho nhiều API. Nếu attacker có thể thay đổi application registration hoặc signing configuration, nhiều resource server có thể tin token không phù hợp.

Impact có thể gồm:

- Giả mạo user hoặc workload principal.
- Truy cập dữ liệu nhiều tenant theo permission của identity.
- Thay đổi role/claim mapping.
- Bypass audit attribution nếu subject bị giả mạo.
- Gián đoạn đăng nhập khi phải revoke key hoặc disable federation.
- Khó khôi phục trust nếu nhiều service cache JWKS/token state.

Các control cần xem xét gồm admin MFA, privileged role separation, approval cho signing key/config change, key rotation, issuer/audience validation, token lifetime, audit độc lập và recovery procedure. Đánh giá riêng quyền quản trị IdP với quyền sử dụng token tại resource server.

## 26. Ưu tiên attack path theo impact

Một bảng ưu tiên có thể gồm:

| Path | Impact chính | Likelihood/exploitability | Confidence | Ưu tiên gợi ý |
|---|---|---|---|---|
| Public API → worker → shared secret → customer DB | Confidentiality cao, cross-tenant | Tùy parser và worker role | Cần xác minh quyền DB | Cao nếu quyền rộng được xác nhận |
| PR workflow → runner → signing key → production artifact | Integrity và supply chain | Tùy trigger/secret exposure | Dựa trên workflow/IAM evidence | Cao nếu untrusted code thấy key |
| Internal admin route → tenant export | Privacy và data exposure | Cần privileged identity | Có thể xác minh qua policy | Cao theo dữ liệu/export scope |
| Public static page → isolated content bucket | Impact thấp nếu thật sự tách biệt | Dễ tiếp cận nhưng ít quyền | Cần xác minh bucket policy | Thấp đến vừa |

Bảng chỉ minh họa cách suy luận, không phải đánh giá một hệ thống cụ thể. Ưu tiên cuối cùng cần theo rubric của tổ chức và owner review.

## 27. Ghi nhận finding impact

Một finding nên ghi:

- Path ID và starting position.
- Entry point, exposure và vulnerability/trust assumption.
- Component, identity và permission tại mỗi chặng.
- Asset đích, business capability và owner.
- CIA/privacy/safety/business impact.
- Direct, indirect và cascading impact.
- Tenant/customer/region blast radius.
- Recovery dependency, RTO/RPO và persistence window.
- Likelihood, exploitability và confidence tách riêng.
- Evidence, giả định và điều kiện chưa xác minh.
- Existing control, control gap và remediation option.
- Priority, owner, due date và retest result.

| Finding pattern | Impact cần làm rõ | Bằng chứng quan trọng |
|---|---|---|
| Public route → shared database | Data scope, tenant count, read/write | IAM/query policy, route auth, DB scope |
| Workload → cloud control plane | Permission, account/region, secret access | Workload identity, role trust, audit |
| CI runner → signing key | Artifact consumers, trust root, recovery | Workflow trigger, secret scope, signer policy |
| Queue → privileged worker | Business side effect, replay, cross-tenant | Producer auth, worker role, event schema |
| Backup control path | Restore capability, data loss, recovery | Backup IAM, immutability, restore test |

Không ghi “toàn hệ thống bị compromise” nếu evidence chỉ chứng minh một service hoặc một tenant. Ghi phạm vi xác nhận và phần còn là giả thuyết.

## 28. Kiểm thử impact có kiểm soát

Kiểm thử cần xác định path, asset, data class, test identity và side effect được phép. Ưu tiên config review, synthetic data và sandbox; tránh gây tác động thật để chứng minh một scenario có thể xảy ra.

Quy trình tham khảo:

1. Xác nhận scope, owner và starting position.
2. Lập danh sách asset và business capability có thể bị ảnh hưởng.
3. Xác minh quyền của từng component bằng policy/config review.
4. Dùng test tenant/resource để kiểm tra data scope và cross-tenant boundary.
5. Dùng canary secret hoặc marker không có quyền thực tế để kiểm tra secret access path.
6. Kiểm tra giới hạn read/write/delete/export trong môi trường test.
7. Đo queue backlog, rate limit hoặc failover bằng tải được phê duyệt.
8. Kiểm tra backup/restore trong môi trường recovery test.
9. Kiểm tra detection, audit và containment signal.
10. Ghi bằng chứng, thời điểm và điều kiện test.
11. Dọn artifact, revoke test credential và khôi phục môi trường.
12. Cập nhật impact, confidence và remediation theo kết quả.

Không thực hiện data exfiltration thật, thay đổi ledger production, xóa backup hoặc phát hành artifact giả trên production. Có thể xác minh khả năng bằng quyền cấu hình, test fixture và canary control.

## 29. Remediation và xác minh impact reduction

Sau remediation, không chỉ kiểm tra vulnerability đã được vá. Cần đánh giá lại toàn bộ path và asset impact.

Các câu hỏi retest:

- Entry point còn tồn tại và có cùng exposure không?
- Attacker còn đạt được starting position tương tự không?
- Trust boundary có enforce đúng không?
- Component trung gian còn giữ privilege rộng không?
- Asset đích còn reachable qua path thay thế không?
- Tenant/data scope có được giới hạn không?
- Detection và containment có hoạt động không?
- Blast radius đã giảm hay chỉ đổi sang dependency khác?
- Recovery có thể thực hiện độc lập với compromised identity không?

Một remediation tốt có thể giảm impact dù không loại bỏ hoàn toàn path, ví dụ tách worker theo tenant, giới hạn quyền bucket và loại secret dùng chung. Ghi rõ mức impact trước/sau, evidence và risk còn lại.

## 30. Theo dõi thay đổi có thể làm impact tăng

Impact có thể thay đổi dù vulnerability không đổi, vì asset, quyền hoặc dependency thay đổi.

Theo dõi:

- Dữ liệu mới được đưa vào asset hoặc thay đổi classification.
- Service identity được cấp thêm permission.
- Một service chuyển từ single-tenant sang shared multi-tenant.
- API/worker mới có quyền gọi asset cũ.
- Shared secret hoặc signing key được dùng bởi nhiều consumer hơn.
- CI/CD pipeline thêm production deployment capability.
- Backup, logging hoặc recovery control bị thay đổi.
- Thêm region, account, partner hoặc third-party dependency.
- RTO/RPO, SLA và business criticality thay đổi.
- Detection coverage hoặc response capability suy giảm.

Khi một shared asset tăng số consumer, cần xem lại blast radius của mọi attack path liên quan. Khi quyền được thu hẹp hoặc segmentation tốt hơn, có thể cập nhật impact nhưng phải giữ lịch sử và bằng chứng.

## 31. Metrics và governance

Metrics hữu ích:

- Số attack path confirmed đến asset critical.
- Tỷ lệ path có impact theo CIA/privacy/business được ghi đủ.
- Tỷ lệ path có blast radius và recovery assessment.
- Số path có shared identity hoặc control-plane dependency.
- Thời gian từ path discovery đến impact review.
- Thời gian remediation và retest.
- Tỷ lệ impact assessment có evidence/owner review.
- Số giả định impact chưa được xác minh quá hạn.
- Số exception có impact cao và ngày hết hạn.
- Mức giảm tenant/service/account scope sau remediation.

Governance nên quy định ai phê duyệt impact, ai chấp nhận risk, thời điểm review lại và cách xử lý khi asset critical không có owner. Với impact liên quan privacy, safety hoặc nghĩa vụ pháp lý, cần owner chuyên môn tham gia.

## 32. Những hiểu lầm thường gặp

- **“Impact là CVSS score.”** CVSS là một nguồn đánh giá vulnerability; impact còn phụ thuộc asset, quyền, tenant và business process.
- **“Impact Critical nghĩa risk chắc chắn Critical.”** Likelihood, exploitability và confidence cần được xem riêng.
- **“Asset cuối cùng quyết định toàn bộ impact.”** Component trung gian, shared dependency và cascade cũng quan trọng.
- **“Không đọc được dữ liệu thì không có impact.”** Attacker có thể sửa, xóa, ký, cấp quyền hoặc làm gián đoạn dịch vụ.
- **“Một tenant bị ảnh hưởng nghĩa chỉ một tenant.”** Service identity hoặc shared cache có thể mở rộng phạm vi.
- **“Backup có nghĩa khôi phục được.”** Backup có thể bị xóa, bị sửa hoặc phụ thuộc credential đã compromise.
- **“Không có log nghĩa không có exfiltration.”** Logging có thể thiếu, bị tắt hoặc không ghi loại hoạt động đó.
- **“Shared service chỉ là dependency vận hành.”** Nó có thể là trust root và điểm tập trung blast radius.
- **“Remediation ở node đầu tiên xóa mọi path.”** Có thể còn alternative entry point hoặc downstream route.
- **“Một con số chính xác tốt hơn một khoảng.”** Ước lượng không có evidence tạo độ chính xác giả.
- **“Impact không đổi khi hệ thống mở rộng.”** Thêm tenant, quyền hoặc consumer có thể làm blast radius tăng.

## 33. Checklist attack path impact review

- [ ] Starting position, entry point và toàn bộ các bước của path đã rõ chưa?
- [ ] Asset đích và business capability liên quan đã được xác định chưa?
- [ ] Owner và data classification của asset đã được xác minh chưa?
- [ ] Confidentiality, integrity và availability đã được đánh giá riêng chưa?
- [ ] Privacy, legal, contract hoặc safety impact có liên quan không?
- [ ] Direct, indirect, cascading và second-order impact đã được xem xét chưa?
- [ ] Blast radius theo tenant, customer, service, account và region đã rõ chưa?
- [ ] Quyền của identity/component trung gian đã được xác minh chưa?
- [ ] Data scope, read/write/delete/export và secret access có evidence không?
- [ ] Recovery dependency, backup integrity, RTO/RPO và restore capability đã được đánh giá chưa?
- [ ] Likelihood, exploitability, exposure, impact và confidence được tách riêng chưa?
- [ ] Giả định và điều kiện chưa xác minh được ghi rõ chưa?
- [ ] Shared dependency và control failure đã được xem xét chưa?
- [ ] Remediation có giảm impact hoặc blast radius trên path thực tế không?
- [ ] Retest có kiểm tra alternative path và control enforcement không?
- [ ] Impact assessment có owner review, evidence và thời điểm cập nhật không?
- [ ] Metrics và change monitoring có phát hiện impact drift không?

## Kết luận

Đánh giá attack path impact cần đi từ starting position qua từng component, identity và trust boundary đến asset và business capability bị ảnh hưởng. Hãy xem xét riêng confidentiality, integrity, availability, privacy, safety, business continuity và recovery; đồng thời tính đến direct, cascading impact và blast radius theo tenant, service, account và region. Khi tách impact khỏi likelihood, exploitability và confidence, gắn kết luận với evidence và đánh giá lại sau remediation, tổ chức có thể ưu tiên đúng đường tấn công và chứng minh mức rủi ro đã giảm.
