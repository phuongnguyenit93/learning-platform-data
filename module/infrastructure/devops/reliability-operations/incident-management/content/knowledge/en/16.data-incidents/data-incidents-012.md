# Phân biệt khôi phục dịch vụ với hoàn tất khôi phục dữ liệu

Một dịch vụ có thể nhận request trở lại, health check xanh và người dùng đăng nhập được trong khi dữ liệu vẫn còn thiếu, cũ, trùng hoặc chưa được đối soát. Ngược lại, dữ liệu có thể đã được khôi phục và xác minh trên một môi trường cô lập nhưng dịch vụ vẫn chưa thể mở vì routing, quyền truy cập, capacity hoặc dependency chưa sẵn sàng. Hai trạng thái này liên quan chặt chẽ nhưng không đồng nghĩa.

Trong quản lý sự cố, nếu tuyên bố incident đã resolved ngay khi API trả 200, đội có thể bỏ sót giao dịch đã ACK nhưng chưa xuất hiện, payment đã capture ở đối tác, event chưa được phát lại hoặc dữ liệu tenant chưa được xác minh. Nếu chờ mọi dữ liệu phụ và báo cáo hoàn tất mới cho phép bất kỳ hành trình nào hoạt động, tổ chức có thể kéo dài outage không cần thiết. Cần xác định rõ **mức dịch vụ nào đã phục hồi**, **dữ liệu nào đã được chứng minh đúng**, **phần nào còn bất định** và **ai chịu trách nhiệm cho phần tồn dư**.

Bài thuộc chương **Sự cố dữ liệu** của module **DEVOPS_INCIDENT_MANAGEMENT**. Bài hướng dẫn cách phân biệt service restoration với data recovery completion; tổ chức hai workstream có phối hợp; mở lại dịch vụ theo mức an toàn; đánh giá completeness, correctness, durability và freshness; quản lý giao dịch chưa rõ trạng thái; phân loại dữ liệu đã restore, rebuild, reconstruct, unknown hoặc accepted loss; xác nhận recovery gates; truyền thông chính xác; bàn giao monitoring và đóng incident có căn cứ.

> **Nguyên tắc:** Khôi phục dịch vụ là chứng minh một hành trình được phép hoạt động với mức rủi ro đã chấp thuận. Hoàn tất khôi phục dữ liệu là chứng minh dữ liệu thuộc phạm vi đã xác định đạt các tiêu chí integrity, completeness, consistency và freshness đã cam kết. **Có thể mở một phần dịch vụ trước khi toàn bộ data recovery hoàn tất, nhưng phải ghi rõ phạm vi, giới hạn, rủi ro, owner và điều kiện dừng.**

Các mức severity, thời gian, dữ liệu và ví dụ trong bài là minh họa. Chúng không thay thế SLO, RPO/RTO, policy dữ liệu, nghĩa vụ pháp lý hoặc quyền phê duyệt của tổ chức. Mọi quyết định mở ghi, replay, repair, chấp nhận mất dữ liệu hay tuyên bố resolved phải theo thẩm quyền và có evidence/decision log.

## 1. Hai kết quả khác nhau: dịch vụ hoạt động và dữ liệu đáng tin cậy

### 1.1. Service restoration là gì?

Service restoration là đưa một hoặc nhiều hành trình dịch vụ trở lại mức hoạt động được định nghĩa. Phạm vi có thể là toàn bộ dịch vụ hoặc chế độ degraded có kiểm soát.

Bằng chứng thường gồm ingress, routing, authentication và authorization hoạt động; API hoặc worker xử lý được loại request được cho phép; database/dependency đáp ứng theo mức cần thiết; SLI như availability, latency, error rate trở lại ngưỡng; capacity, queue, connection pool và storage ổn định; user journey được kiểm tra end-to-end; giới hạn degraded mode được công bố cho người dùng và support.

Service restoration trả lời: **Người dùng có thể thực hiện hành trình nào ngay lúc này, trong điều kiện nào và với giới hạn gì?**

### 1.2. Data recovery completion là gì?

Data recovery completion là kết luận rằng dữ liệu thuộc phạm vi incident đã được khôi phục hoặc tái dựng, kiểm tra theo contract và xử lý các sai lệch cần thiết.

Bằng chứng thường gồm source of truth và recovery point đã được xác định; backup/replication/event lineage đủ tin cậy; giao dịch đã ACK và giao dịch uncertain được phân loại; key sets, versions, relationships và business invariants đạt; payment, object storage, queue, CDC và downstream được đối soát; missing, duplicate, mismatch, unknown và accepted loss được ghi rõ; thao tác repair/replay có audit và kiểm tra sau thao tác; phần chưa hoàn tất có owner, hạn và trigger tái escalation.

Data recovery completion trả lời: **Dữ liệu nào đã được xác minh, theo tiêu chí nào, còn phần nào chưa biết hoặc được chấp nhận rủi ro?**

### 1.3. Bảng phân biệt

| Khía cạnh | Service restoration | Data recovery completion |
|---|---|---|
| Trọng tâm | Khả năng phục vụ hành trình | Tính đúng, đủ và có thể tin cậy của dữ liệu |
| Chỉ số | Availability, latency, error rate, successful journey | Completeness, accuracy, consistency, durability, freshness |
| Bằng chứng | Health, synthetic test, canary, route, capacity | Recovery point, key/version comparison, ledger, invariants |
| Phạm vi | Có thể mở một số chức năng | Cần xác định tenant, bảng, event, transaction và thời gian |
| Rủi ro chính | Outage tái diễn hoặc degraded mode gây lỗi | Mất/trùng/sai dữ liệu, side effect, audit không đầy đủ |
| Chủ trì | IC và service/application/platform owner | Data owner, DBA, reconciliation lead, business owner |
| Trạng thái kết thúc | Hành trình được phép hoạt động ổn định | Data scope đạt tiêu chí hoặc residual risk được chấp thuận |

Một service có thể được khôi phục một phần trong khi data recovery vẫn đang diễn ra. Nhưng không được diễn đạt một trạng thái thành trạng thái còn lại.

## 2. Mô hình hai workstream trong cùng incident

### 2.1. Chia trách nhiệm, giữ một Incident Commander

Một incident lớn thường cần hai luồng công việc chạy song song:

- **Service restoration workstream:** khống chế lỗi, khôi phục hạ tầng, route traffic, mở degraded mode, xác minh user journey và ổn định SLI.
- **Data recovery workstream:** bảo toàn chứng cứ, chọn recovery point, restore/replay, reconciliation, sửa dữ liệu, xác nhận business invariants và quản lý residual data risk.

Incident Commander (IC) điều phối cả hai, duy trì một timeline và một decision log. Mỗi workstream có lead riêng và cập nhật trạng thái theo cùng nhịp.

```mermaid
flowchart TD
    IC["Incident Commander"] --> S["Service restoration lead"]
    IC --> D["Data recovery lead"]
    S --> S1["Containment / capacity / routing"]
    S --> S2["Degraded mode / canary / user journeys"]
    S --> S3["Service SLI / stability"]
    D --> D1["Preserve evidence / choose recovery point"]
    D --> D2["Restore / replay / reconciliation"]
    D --> D3["Integrity / completeness / residual risk"]
    S1 --> G["Joint recovery decision gates"]
    S2 --> G
    S3 --> G
    D1 --> G
    D2 --> G
    D3 --> G
    G --> H["Monitoring / handoff / resolution"]
```

Hai workstream không có nghĩa hai incident độc lập. Một thay đổi ở service có thể tạo thêm dữ liệu; một repair dữ liệu có thể làm thay đổi hành vi service. IC phải giữ một bức tranh chung.

### 2.2. Không để một workstream tự tuyên bố hoàn tất cho cả hai

Service lead có thể xác nhận API, routing và user journey đã đạt tiêu chí. Data lead có thể xác nhận một tập bảng/tenant đã đối soát. IC dùng hai kết quả này để quyết định chuyển trạng thái incident theo policy.

Ví dụ:

- Service: checkout đã hoạt động ở chế độ chỉ đọc lịch sử và tạo đơn mới qua queue bền vững.
- Data: giao dịch trong cửa sổ outage còn 12 payment intent uncertain; chưa thể kết luận ledger đầy đủ.

Cách báo đúng là **checkout đã phục hồi có giới hạn; đối soát 12 payment intent vẫn mở**. Không báo “toàn bộ dữ liệu đã khôi phục”.

### 2.3. Trạng thái nên được theo dõi riêng

| Service state | Data state | Ý nghĩa |
|---|---|---|
| Down | At risk | Outage và dữ liệu có thể bị ảnh hưởng |
| Degraded | Investigating | Một số hành trình hoạt động; data scope đang xác định |
| Restored with limits | Recovering | Service có thể dùng; restore/replay/reconciliation đang tiếp tục |
| Stable | Partially verified | SLI ổn định; một số miền dữ liệu đã xác minh |
| Stable | Residual reconciliation | Service ổn định; còn giao dịch/consumer/tenant cần xử lý |
| Restored | Verified for defined scope | Dịch vụ và phạm vi dữ liệu xác định đều đạt |
| Restored | Unknown/accepted risk | Service hoạt động nhưng còn khoảng trống chứng cứ được quản lý |

Không ép cả hai trạng thái vào một nhãn xanh/đỏ. Ghi rõ state, scope, confidence, owner và next review.

## 3. Vì sao service có thể hoạt động khi dữ liệu chưa hoàn tất?

### 3.1. Service chỉ dùng một phần dữ liệu

Một API có thể phục vụ login và đọc hồ sơ trong khi payment ledger hoặc analytics chưa được đối soát. Hành trình hoạt động không chứng minh mọi miền dữ liệu đã đúng.

### 3.2. Cache và read model có thể che giấu lỗi dữ liệu

Cache có thể trả giá trị cũ nhưng hợp lệ trong một cửa sổ ngắn; search index có thể chưa rebuild; dashboard có thể vẫn hiển thị dữ liệu trước incident. Health check không nhất thiết đọc source of truth.

### 3.3. Eventual consistency

CDC hoặc queue có thể cần thời gian để bắt kịp. Nếu freshness nằm trong contract, service có thể hoạt động với nhãn dữ liệu stale và giới hạn rõ. Nếu event bị skip hoặc vượt freshness SLO, đó là vấn đề dữ liệu cần xử lý.

### 3.4. External side effects không nằm trong DB

Payment provider có thể đã capture, email đã gửi hoặc shipment đã tạo dù database restore quay về trước giao dịch. Service có thể hoạt động trong khi side effects vẫn cần reconciliation.

### 3.5. Dữ liệu mới được tạo trong degraded mode

Nếu service cho phép nhận ghi mới vào queue bền vững, những ý định mới cần được liên kết với recovery point cũ. Khi mở lại database, phải xác định thứ tự replay và tránh trùng với giao dịch đã tồn tại ở nguồn cũ.

## 4. Vì sao dữ liệu có thể khôi phục nhưng service vẫn chưa thể mở?

Các ví dụ phổ biến:

- Database đã restore nhưng application version không tương thích schema;
- Data integrity đạt nhưng DNS/proxy/connection pool chưa trỏ đúng;
- Credentials, KMS key, certificate hoặc authorization chưa sẵn sàng;
- Queue/CDC có backlog lớn và mở traffic sẽ gây overload;
- Capacity của database/volume chưa đủ tải production;
- Read path hoạt động nhưng write path chưa có fencing hoặc transaction boundary;
- Payment/object/identity dependency chưa xác minh;
- Security containment chưa cho phép kết nối lại;
- Synthetic test chưa đạt hoặc user journey còn lỗi.

Đây là lý do cần hai bộ recovery gates. **Data integrity đạt không tự cấp quyền mở service**, cũng như service health xanh không chứng minh data integrity.

## 5. Phân cấp trạng thái service restoration

### 5.1. Bốn mức service state minh họa

| Mức | Mô tả | Hành động được phép |
|---|---|---|
| **S0 — Unavailable** | Hành trình không đáp ứng | Containment, thông báo, recovery preparation |
| **S1 — Degraded** | Một số hành trình hoạt động với giới hạn | Read-only, queue, giới hạn tenant/feature theo policy |
| **S2 — Restored with guardrails** | Hành trình ưu tiên hoạt động, có canary/giới hạn tải | Mở dần theo stop condition và monitoring |
| **S3 — Stable service** | SLI và user journey ổn định theo cửa sổ đã định nghĩa | Handoff vận hành và tiếp tục data workstream |

Đây là mô hình minh họa; tổ chức phải ánh xạ với severity và service state nội bộ.

### 5.2. Định nghĩa hành trình được phục hồi

Không ghi “service restored” nếu chỉ một endpoint hoạt động. Nêu rõ hành trình: login, xem lịch sử, tạo đơn, thanh toán, hoàn tiền, tải tệp; phạm vi tenant, region, customer segment; chế độ read-only, write-queued, limited write hoặc normal; dữ liệu freshness real-time, delayed hoặc snapshot as-of time; hạn chế chức năng, quota, retry, manual review; stop trigger duplicate, mismatch, SLI breach, queue age; owner và thời điểm review.

### 5.3. Read-only không phải trạng thái vô hại

Read-only có thể vẫn gây hiểu nhầm nếu hiển thị số dư, tồn kho hoặc quyền đã stale. Cần chỉ rõ thời điểm dữ liệu, không cho người dùng suy ra số liệu hiện tại khi chưa được xác minh, và không cung cấp thao tác quyết định dựa trên snapshot cũ nếu nghiệp vụ không cho phép.

## 6. Phân cấp trạng thái data recovery

### 6.1. Các trạng thái dữ liệu nên tách biệt

| Data state | Ý nghĩa | Bằng chứng/việc cần làm |
|---|---|---|
| **At risk** | Có thể bị ảnh hưởng nhưng phạm vi chưa rõ | Bảo toàn log, backup, audit, xác định blast radius |
| **Recovering** | Đang restore, replay hoặc rebuild | Ghi recovery point, input manifest, owner và tiến độ |
| **Technically restored** | Database/storage đã mở và qua kiểm tra kỹ thuật cơ bản | Schema, permissions, index, engine/recovery state |
| **Partially verified** | Một phần scope đã đối soát | Ghi tenant/bảng/transaction đã so và coverage |
| **Reconstructed** | Dữ liệu được dựng lại từ ledger/event/partner | Ghi nguồn, phương pháp, version và phê duyệt |
| **Verified for scope** | Phạm vi xác định đạt completeness/correctness/invariants | Evidence, cutoff, confidence và người xác minh |
| **Residual/unknown** | Còn phần thiếu chứng cứ hoặc chưa xử lý | Owner, deadline, impact, trigger tái escalation |
| **Accepted loss/risk** | Phần mất hoặc bất định được chấp nhận theo thẩm quyền | Business approval, impact, remediation/notice |

Không dùng technically restored thay cho verified for scope. Không chuyển unknown thành accepted loss chỉ để đóng incident; phải có người có thẩm quyền chấp nhận.

### 6.2. Khôi phục dữ liệu có thể gồm nhiều phương pháp

- Restore từ backup/PITR;
- Rebuild projection/index/cache;
- Replay event có idempotency;
- Reconstruct từ ledger hoặc nguồn độc lập;
- Reconcile với payment provider/đối tác;
- Selective repair có allowlist và version guard;
- Manual review hoặc compensation theo nghiệp vụ.

Ghi phương pháp cho từng data domain. Một số domain có thể verified trong khi domain khác vẫn recovering.

### 6.3. Phân biệt complete với acceptable

Có thể có residual data issue không ngăn service hoạt động, nhưng tổ chức phải ghi phạm vi và số lượng/giá trị bị ảnh hưởng; tác động đến khách hàng, tài chính, compliance và báo cáo; tại sao không thể hoàn tất ngay; rủi ro còn lại; người có quyền chấp nhận; kế hoạch khắc phục và deadline; điều kiện tái mở incident.

**Accepted risk không đồng nghĩa data fully recovered.** Hai trạng thái này cần được báo cáo riêng.

## 7. Định nghĩa data recovery completion theo phạm vi

### 7.1. Mỗi miền dữ liệu cần một contract hoàn tất

| Miền | Ví dụ tiêu chí hoàn tất |
|---|---|
| **Orders** | Key set đầy đủ tới cutoff; lifecycle state hợp lệ; không duplicate order ngoài contract |
| **Payments/ledger** | Intent, capture, refund, ledger entry và provider reference đối soát; uncertain transactions được xử lý |
| **Inventory** | Reservation, shipment, on-hand và allocation khớp quy tắc |
| **Customer/profile** | Owner/tenant đúng; các update đã ACK được xác minh |
| **Object/file** | Metadata, object ID, version, hash/size và retention khớp |
| **Identity/access** | Quyền cấp/thu hồi và policy version đúng; không khôi phục quyền đã revoke |
| **CDC/search/cache** | Checkpoint, event sequence, freshness và sink state đạt contract |
| **Analytics/reporting** | Cutoff, late events, transform version và reconciliation với source transaction rõ |

Tiêu chí phải do data/business owner xác nhận. Không có một ngưỡng completeness chung cho mọi dữ liệu.

### 7.2. Phân biệt complete với acceptable

Có thể có residual data issue không ngăn service hoạt động, nhưng tổ chức phải ghi phạm vi và số lượng/giá trị bị ảnh hưởng; tác động đến khách hàng, tài chính, compliance và báo cáo; tại sao không thể hoàn tất ngay; rủi ro còn lại; người có quyền chấp nhận; kế hoạch khắc phục và deadline; điều kiện tái mở incident.

**Accepted risk không đồng nghĩa data fully recovered.** Hai trạng thái này cần được báo cáo riêng.

### 7.3. Không lấy tỷ lệ trung bình che miền trọng yếu

99,99% record khớp có thể vẫn để sót một giao dịch thanh toán giá trị cao, một tenant quan trọng hoặc một quyền truy cập bị khôi phục sai. Báo cáo theo số lượng phải đi cùng mức trọng yếu và hậu quả.

## 8. RPO/RTO không thay thế tiêu chí integrity

### 8.1. RPO nói về điểm dữ liệu; integrity nói về tính đúng

RPO là mục tiêu về lượng dữ liệu có thể mất theo thời gian trong kịch bản xác định. Nó không chứng minh mọi transaction đã ACK đều tồn tại, cũng không chứng minh dữ liệu được phục hồi không bị corruption.

Ví dụ recovery point nằm trong RPO 15 phút nhưng một payment đã ACK trước mốc đó lại không xuất hiện. Về thời gian, target có thể đạt; về durability/business correctness, vẫn có mismatch cần điều tra.

### 8.2. RTO nói về thời gian service; data completion có thể lâu hơn

Nếu RTO được định nghĩa theo hành trình ưu tiên, service có thể đạt RTO khi mở degraded mode và vẫn cần nhiều giờ đối soát ledger hoặc CDC. Điều đó chỉ hợp lệ nếu định nghĩa RTO và service scope cho phép.

Không sửa định nghĩa RTO sau incident để biến một lần miss thành pass. Ghi actual RTO theo contract và báo riêng thời điểm data recovery completion.

### 8.3. Bốn mốc thời gian cần ghi

- **T_service_restored:** thời điểm hành trình đạt tiêu chí service restoration;
- **T_data_verified:** thời điểm data scope bắt buộc đạt validation;
- **T_residual_closed:** thời điểm phần residual được khắc phục hoặc chấp nhận chính thức;
- **T_incident_resolved:** thời điểm IC/approver đóng incident theo policy.

Các mốc có thể khác nhau. Nếu data residual được chuyển thành problem/follow-up work, ghi liên kết, owner và thời hạn.

## 9. Xác nhận service restoration

### 9.1. Technical gates

- Ingress, DNS, proxy, service discovery và certificate đúng;
- Authentication/authorization và secrets hoạt động;
- App/DB version tương thích;
- Database role, pool và connection budget đúng;
- Queue, worker, CDC và scheduler ở trạng thái đã phê duyệt;
- CPU, memory, I/O, storage, network và capacity ổn định;
- Không còn writer cũ hoặc route bypass ngoài thiết kế;
- Monitoring, logs, traces và alert có coverage.

### 9.2. User journey gates

Synthetic test phải phản ánh hành trình thực tế và có kiểm soát side effect: login và quyền truy cập; đọc dữ liệu có hiển thị freshness/cutoff đúng; tạo request/đơn ở chế độ được phép; read-after-write theo contract; payment hoặc thao tác nhạy cảm chỉ thử qua test/sandbox đã phê duyệt; upload/download file nếu thuộc scope; support/admin workflow và audit.

Một health endpoint trả 200 không thay thế end-to-end journey.

### 9.3. Stability window

Chọn cửa sổ theo traffic, loại workload và policy. Theo dõi latency, error, saturation, queue age, retry, storage, replication, cache hit và customer signals. Không đặt một số phút chung cho mọi dịch vụ.

Nếu service chỉ ổn định khi tải thấp, chưa thể kết luận đã phục hồi về capacity bình thường.

## 10. Xác nhận data recovery

### 10.1. Technical data gates

- Backup chain, WAL/log lineage và recovery point hợp lệ;
- Database/schema/extension/permissions đúng;
- Index, constraint và integrity checks đạt;
- Replication/CDC có checkpoint, sequence và DLQ được kiểm tra;
- Key/tenant mapping và partition coverage đúng;
- Snapshot consistency và cutoff rõ;
- Audit/transaction evidence được bảo toàn.

### 10.2. Business data gates

- Key-set completeness và duplicate checks;
- Version/order/sequence hợp lệ;
- Business invariants đạt;
- Payment/order/inventory/identity/object references được đối soát;
- Giao dịch ACK và uncertain có kết quả phân loại;
- External side effects có owner xử lý;
- Phần unknown/lost/reconstructed được ghi và phê duyệt;
- User-visible data phản ánh đúng trạng thái và freshness.

### 10.3. Coverage và confidence

Ghi theo tenant, bảng, partition, thời gian, transaction class, event stream, object version và business invariant. Mỗi kết luận cần source, consistency point, phương pháp, số lượng expected/compared/mismatch/unknown, telemetry freshness và verifier.

Không nói “100% data recovered” nếu chưa định nghĩa mẫu số và chưa bao phủ mọi data domain trong scope.

## 11. Quản lý ghi mới trong lúc data recovery còn mở

### 11.1. Các chế độ có thể dùng

| Chế độ | Khi phù hợp | Điều kiện |
|---|---|---|
| **Read-only** | Write path chưa an toàn | Dữ liệu đọc có freshness label; không cho hành động phụ thuộc giá trị stale |
| **Durable write queue** | Có thể nhận ý định nhưng DB chính chưa sẵn sàng | Queue bền vững, idempotency, quota, ordering và replay plan |
| **Limited writes** | Một số hành trình/domain đã được xác minh | Allowlist operation/tenant, guardrails và reconciliation |
| **Normal writes** | Source, writer và data contract đã đạt gate | Single writer, backup, monitoring và end-to-end validation |
| **Manual processing** | Khối lượng nhỏ, nghiệp vụ có thể kiểm soát | Audit, dual control, reconciliation và giới hạn rõ |

Không mở ghi chỉ vì người dùng cần service ngay. Xem xét dữ liệu mới sẽ nhập vào đâu, thứ tự với recovery point và cách tránh duplicate.

### 11.2. Liên kết queue mới với recovery point

Nếu service nhận request vào queue trong khi database restore, cần lưu business intent ID, idempotency key, received timestamp, schema version và thứ tự. Khi replay queue, so với transaction đã tồn tại ở nguồn cũ/đối tác để không xử lý hai lần.

### 11.3. Không cho hai writer hoạt động không kiểm soát

Trước khi mở write path, xác minh writer cũ bị fence, endpoint mới là nguồn chuẩn, jobs/workers/proxy route đúng và các credential bypass được xử lý. DNS flip hoặc pod restart không tự chứng minh fencing.

## 12. Xử lý giao dịch uncertain và side effects

### 12.1. Phân loại transaction

| Trạng thái | Ý nghĩa | Xử lý |
|---|---|---|
| **Confirmed committed** | Có bằng chứng commit/ledger/provider | Phải hiện diện hoặc có kế hoạch reconcile được duyệt |
| **Confirmed failed before commit** | Có bằng chứng rollback/từ chối trước effect | Không replay như success |
| **Uncertain** | Timeout/reset hoặc thiếu ACK/receipt | Kiểm tra transaction ID, idempotency key, provider |
| **Reconstructed** | Dựng lại từ event/ledger/đối tác | Kiểm tra thứ tự, version, side effects |
| **Accepted loss** | Mất dữ liệu được chấp nhận theo policy | Ghi impact, approver, notice và remediation |

### 12.2. Side effects ngoài database

Payment capture, refund, email/SMS, shipment, webhook, entitlement và file upload không tự rollback khi database được restore. Với từng side effect, xác định provider reference, trạng thái, owner, action đã xảy ra, action pending và phương án no-op/reversal/compensation/replay.

Không retry payment chỉ vì local DB không có row. Không gửi lại email hoặc shipment nếu chưa biết lần đầu đã hoàn tất chưa.

### 12.3. Reconciliation sau khi service đã mở

Data workstream có thể tiếp tục sau khi service restored, nhưng cần theo dõi transaction IDs còn uncertain; DLQ và queue backlog; event bị skip/duplicate; payment/partner settlement; object metadata và object existence; tenant/permission mismatches; cache/search/report freshness; manual actions đã thực hiện trong degraded mode.

Đặt cadence và owner. Nếu phát hiện mismatch vượt ngưỡng hoặc ảnh hưởng trọng yếu, tái mở/escalate incident theo policy.

## 13. Chỉ số cần theo dõi riêng

### 13.1. Service metrics

- Availability theo hành trình và tenant;
- Latency p50/p95/p99;
- Error rate và timeout;
- Saturation: CPU, memory, I/O, connections;
- Queue age/backlog và retry rate;
- Successful synthetic/user journey;
- Degraded feature/traffic share;
- Support contacts và customer impact.

### 13.2. Data metrics

- Expected vs compared key count;
- Missing/extra/duplicate/value/version mismatch;
- Transaction ACK/uncertain/reconstructed;
- Recovery point và achieved RPO;
- CDC/replication watermark, DLQ, skipped events;
- Business invariant violations;
- Object missing/hash mismatch;
- Coverage/confidence theo domain;
- Residual unknown/lost/accepted risk;
- Data freshness theo contract.

### 13.3. Không trộn hai dashboard thành một tín hiệu

Một dashboard tổng hợp có thể hiển thị hai nhóm chỉ số cạnh nhau, nhưng không nên lấy service availability làm proxy cho data integrity hoặc lấy data validation pass làm proxy cho service readiness.

## 14. PostgreSQL: truy vấn đọc để theo dõi hai trạng thái

Các ví dụ là SQL đọc trên snapshot/view giám sát được cấp quyền. Tên bảng/cột giả định. Cần giới hạn phạm vi và tài nguyên; không chạy full scan trên production đang quá tải.

### 14.1. Tiến độ data recovery theo domain

```sql
SELECT
    data_domain,
    recovery_state,
    COUNT(*) AS work_items,
    MAX(updated_at) AS latest_update
FROM recovery_work_items
GROUP BY data_domain, recovery_state
ORDER BY data_domain, recovery_state;
```

Bảng minh họa. Nếu mỗi work item có trọng số khác nhau, COUNT không đại diện phần trăm hoàn tất; cần tính theo scope/criticality.

### 14.2. Các giao dịch còn uncertain

```sql
SELECT
    domain_name,
    COUNT(*) AS uncertain_count,
    MIN(first_seen_at) AS oldest_uncertain,
    MAX(last_checked_at) AS latest_check
FROM transaction_reconciliation_snapshot
WHERE reconciliation_state = 'UNCERTAIN'
GROUP BY domain_name
ORDER BY uncertain_count DESC;
```

Không chỉ đếm; các giao dịch trọng yếu cần được ưu tiên theo value, customer impact và nghĩa vụ.

### 14.3. Service journey theo chế độ vận hành

```sql
SELECT
    journey_name,
    operating_mode,
    success_count,
    failure_count,
    observed_at
FROM service_journey_status_snapshot
ORDER BY observed_at DESC, journey_name;
```

Dữ liệu snapshot cần đi cùng SLI/telemetry chính thức. Không coi bảng trạng thái là bằng chứng độc lập nếu nó được cập nhật bởi chính thành phần đang lỗi.

### 14.4. Data mismatch theo phân loại

```sql
SELECT
    data_domain,
    mismatch_type,
    COUNT(*) AS mismatch_count,
    MAX(detected_at) AS latest_detected
FROM reconciliation_findings
WHERE finding_status IN ('OPEN', 'UNDER_REVIEW')
GROUP BY data_domain, mismatch_type
ORDER BY data_domain, mismatch_count DESC;
```

Query này chỉ hiển thị findings đã ghi nhận; không phát hiện mismatch ngoài coverage. Báo cáo cần expected scope và coverage denominator.

## 15. Incident Command, vai trò và quyền quyết định

### 15.1. Phân vai

| Vai trò | Trách nhiệm |
|---|---|
| **Incident Commander (IC)** | Severity, ưu tiên, điều phối hai workstream, quyết định state/handoff theo policy |
| **Service Restoration Lead** | Hạ tầng, routing, capacity, degraded mode, SLI và user journeys |
| **Data Recovery Lead** | Recovery point, restore/replay, reconciliation, coverage và residual data risk |
| **Database/Platform Owner** | Writer authority, backup/replication, schema, storage và technical integrity |
| **Data/Business Owner** | Source of truth, invariants, transaction acceptance, data loss/risk approval |
| **Application/Integration Owner** | Idempotency, queue, CDC, side effects, client behavior và compatibility |
| **Security/Privacy Owner** | Access, tenant isolation, key, audit và notification obligations |
| **Communications Lead/Scribe** | Decision log, status update, known/unknown và handoff |

### 15.2. Quyết định cần ghi riêng

- Service có được mở read-only, limited write hay normal write;
- Hành trình/tenant nào nằm trong scope mở lại;
- Recovery point và RPO trade-off;
- Data domain nào verified, partial, unknown hoặc accepted loss;
- Giao dịch nào được replay/repair/compensate;
- Ai chấp nhận residual risk;
- Khi nào chuyển monitoring và khi nào incident resolved;
- Điều kiện tái mở/escalation.

IC không tự thay thế business/data owner trong việc chấp nhận mất dữ liệu hoặc sai lệch nghiệp vụ.

### 15.3. Decision log tối thiểu

Mỗi quyết định cần timestamp/timezone, evidence ID, phạm vi, state trước/sau, lựa chọn và trade-off, người đề xuất/phê duyệt/thực thi/xác minh, điều kiện dừng, next review và người nhận handoff.

## 16. Truyền thông: không gọi service restored là data recovered

### 16.1. Cách diễn đạt

| Không nên nói | Nên nói |
|---|---|
| “Hệ thống đã phục hồi hoàn toàn” khi chỉ API hoạt động | “Các hành trình A/B đã hoạt động trở lại; đối soát dữ liệu domain C vẫn tiếp tục” |
| “Dữ liệu an toàn vì database healthy” | “Database đã qua health check; completeness và business reconciliation đang được xác minh” |
| “RPO đạt nên không mất dữ liệu” | “Recovery point nằm trong target RPO; các giao dịch ACK/uncertain vẫn được đối chiếu” |
| “Đã xử lý xong queue” | “Queue đã xử lý tới watermark; đang kiểm tra DLQ, duplicate và business effects” |
| “Incident resolved” khi còn unknown không có owner | “Service ổn định; residual data findings còn mở với owner và thời hạn” |
| “Chưa thấy lỗi” | “Trong phạm vi đã kiểm tra chưa thấy mismatch; coverage và phần chưa xác minh được nêu rõ” |

### 16.2. Mẫu cập nhật nội bộ

> **16:20 ICT — INC-DATA-RECOVERY-EXAMPLE — Service restored with limits**
>
> **Service:** Login, xem lịch sử và tạo yêu cầu mới qua durable queue đã hoạt động ở hai region. Payment capture vẫn bị giới hạn; latency và error rate nằm trong ngưỡng canary.
>
> **Data:** Database đã restore và qua technical validation. Order domain đã đối soát tới cutoff 15:45 ICT; payment domain còn 7 transaction uncertain; object storage còn 23 metadata reference cần xác minh.
>
> **Rủi ro:** Không có kết luận toàn bộ dữ liệu đã phục hồi. Giao dịch payment uncertain chưa được retry/capture lại.
>
> **Hành động:** Data owner và payment owner đối soát 7 transaction; storage owner xác minh 23 object; service lead theo dõi canary và queue age.
>
> **Trạng thái:** Service restoration đạt cho các hành trình được liệt kê; data recovery vẫn in progress cho các domain còn lại.
>
> **Cập nhật tiếp:** Sau khi có kết quả transaction reconciliation và object verification.

### 16.3. Thông báo khách hàng

Nêu chức năng nào đã hoạt động, chức năng nào còn giới hạn, dữ liệu nào có thể chậm/chưa xác minh nếu điều đó ảnh hưởng người dùng, hành động an toàn họ nên thực hiện theo hướng dẫn đã duyệt và thời điểm cập nhật tiếp. Không công bố chi tiết dữ liệu nhạy cảm hoặc khẳng định không mất dữ liệu khi chưa có bằng chứng.

## 17. Bàn giao khi service ổn định nhưng data workstream còn mở

### 17.1. Handoff record

Một handoff đủ dùng cần incident ID và liên kết timeline/decision log; service state, hành trình/tenant/region đã mở; degraded mode và giới hạn còn hiệu lực; data state theo từng domain; recovery point/cutoff và RPO thực tế đã xác minh; danh sách transaction/record/object uncertain; findings đã xác minh, findings đang điều tra; owner, deadline, next review và escalation trigger; monitoring dashboard/alert và kênh liên lạc; điều kiện quay lại incident bridge; người nhận bàn giao xác nhận.

### 17.2. Handoff không phải đóng việc

Service operations có thể tiếp quản việc giữ SLI và guardrails. Data owner tiếp tục reconciliation, repair và business sign-off. Problem management theo dõi remediation dài hạn. Mỗi việc cần một owner cụ thể, không chỉ ghi “Data team follow up”.

### 17.3. Khi nào phải tái mở incident?

- Mismatch ảnh hưởng payment, balance, access hoặc dữ liệu trọng yếu;
- Duplicate external side effect hoặc transaction ACK bị thiếu;
- Data recovery phát hiện blast radius lớn hơn dự kiến;
- Service degraded mode gây lỗi hoặc vượt ngưỡng;
- Queue replay tạo dữ liệu mới sai;
- Writer cũ hoặc stale consumer tiếp tục ghi;
- Residual risk không được owner nhận hoặc deadline/trigger bị vi phạm.

## 18. Tám tình huống để luyện phân biệt hai trạng thái

### Tình huống A — API xanh nhưng payment chưa đối soát

**Quan sát:** Checkout endpoint trả 200, đơn mới được tạo; 15 payment intent trước outage còn timeout và provider status chưa rõ.

**Service state:** Có thể restored with limits nếu checkout không capture trùng và payment flow được giới hạn theo policy.

**Data state:** Payment domain chưa verified; 15 intent uncertain.

**Quyết định:** Không retry capture tự động. Payment owner đối soát provider reference, ledger và idempotency; IC thông báo chính xác phạm vi service.

### Tình huống B — Database đã restore nhưng routing chưa sẵn sàng

**Quan sát:** Recovery target qua technical và business validation; DNS/proxy vẫn trỏ endpoint cũ.

**Service state:** Chưa restored.

**Data state:** Có thể verified for defined scope.

**Quyết định:** Service lead hoàn tất route/canary gates; giữ data target ổn định, không nhầm data completion với service readiness.

### Tình huống C — Read-only hoạt động nhưng số dư có thể stale

**Quan sát:** Người dùng xem được số dư snapshot; ledger reconciliation còn backlog.

**Service state:** Degraded/read-only nếu policy cho phép hiển thị as-of timestamp và không cho quyết định giao dịch dựa trên số liệu stale.

**Data state:** Partially verified hoặc recovering.

**Quyết định:** Hiển thị freshness rõ, giới hạn thao tác, ưu tiên đối soát ledger.

### Tình huống D — Queue nhận request mới trong lúc restore

**Quan sát:** API nhận 2.000 intent vào durable queue; database restore tới cutoff trước outage.

**Service state:** Có thể restored in queued-write mode nếu queue bền vững và UX rõ.

**Data state:** Chưa complete cho tới khi replay queue theo thứ tự, idempotency và so với nguồn cũ.

**Quyết định:** Giữ manifest/sequence, kiểm tra duplicate trước khi apply; theo dõi queue age và customer status.

### Tình huống E — Data verified nhưng service capacity chưa đủ

**Quan sát:** Order/ledger/object đã đối soát; database target chưa đủ IOPS cho peak traffic.

**Service state:** Degraded hoặc unavailable theo hành trình.

**Data state:** Verified for scope.

**Quyết định:** Infrastructure owner tăng capacity hoặc giới hạn traffic; không mở rộng chỉ vì data gate đạt.

### Tình huống F — Search index stale nhưng transaction DB đúng

**Quan sát:** Database và ledger đúng; search index còn thiếu event sau cutoff.

**Service state:** Có thể mở giao dịch nếu hành trình không phụ thuộc search hoặc search được gắn nhãn stale/giới hạn.

**Data state:** Transaction domain verified; search projection recovering.

**Quyết định:** Rebuild projection side-effect-free, giữ freshness alert và không gọi toàn bộ data recovery complete nếu search nằm trong scope bắt buộc.

### Tình huống G — 99,99% khớp nhưng một giao dịch high-value unknown

**Quan sát:** Hầu hết records đã khớp; một payment lớn chưa xác định được capture status.

**Service state:** Có thể hoạt động ở mức được policy cho phép.

**Data state:** Payment domain chưa verified; residual high-impact unknown.

**Quyết định:** Escalate business/finance owner; không dùng tỷ lệ trung bình để che rủi ro.

### Tình huống H — Service ổn định, residual được chuyển sang problem management

**Quan sát:** Hành trình ưu tiên ổn định; dữ liệu báo cáo analytics còn thiếu một khoảng không ảnh hưởng giao dịch và có nguồn rebuild.

**Service state:** Stable.

**Data state:** Transaction domains verified; analytics residual có owner và plan.

**Quyết định:** Chỉ chuyển residual nếu policy cho phép, owner nhận việc, deadline/trigger rõ và thông điệp không gọi analytics đã hoàn tất.

## 19. Diễn tập và postmortem không đổ lỗi

### 19.1. Sáu bài tabletop

**Bài tập A — API xanh, ledger chưa đối soát.** Nhóm phải viết status update tách service state và data state, quyết định chức năng nào có thể mở.

**Bài tập B — Data restore xong nhưng service route lỗi.** Nhóm xác định service gates còn thiếu, giữ data target an toàn và không tuyên bố service restored.

**Bài tập C — Degraded mode tạo queue mới.** Nhóm lập manifest, idempotency, ordering và cách reconcile request trong queue với transaction nguồn cũ.

**Bài tập D — Một payment high-value unknown trong coverage 99,99%.** Nhóm phân tầng rủi ro, xác định approver và cách truyền thông.

**Bài tập E — Search stale nhưng transaction DB đúng.** Nhóm xác định service journey phụ thuộc search, freshness label, rebuild plan và data completion scope.

**Bài tập F — Service operations nhận bàn giao khi data workstream còn mở.** Nhóm tạo handoff record, owner/deadline, alert và trigger tái mở incident.

### 19.2. Câu hỏi postmortem

- Vì sao health check hoặc API success bị dùng làm bằng chứng data recovery?
- Service restoration criteria có định nghĩa theo journey, mode và tenant không?
- Data completion criteria có source of truth, cutoff, coverage và invariants?
- Hai workstream có lead và cadence rõ không?
- Giao dịch ACK/uncertain và external side effects có được phân loại?
- Degraded mode có tạo thêm dữ liệu hoặc queue chưa được kiểm soát?
- Người dùng có biết dữ liệu stale/chưa xác minh?
- Residual unknown có owner, deadline và escalation trigger?
- RPO/RTO target có được báo riêng với achieved values?
- Handoff có người nhận xác nhận và dashboard/alert?
- Khi nào incident được chuyển monitoring, resolved hoặc reopened?
- Có dashboard tách service SLI và data integrity signals?

Hành động cải tiến nên có owner, deadline và tiêu chí nghiệm thu: service/data status model, recovery gates theo domain, dashboard hai workstream, degraded-mode contract, transaction reconciliation automation, data freshness alerts, handoff template, residual-risk policy và tabletop định kỳ. Mục tiêu là cải thiện hệ thống/quy trình, không quy lỗi cho cá nhân.

## 20. Checklist phân biệt service restoration và data recovery completion

- [ ] Đã xác định rõ **service state** và **data state** riêng.
- [ ] Có Incident Commander điều phối hai workstream với lead và cadence rõ.
- [ ] Service restoration định nghĩa theo hành trình, tenant, region và operating mode.
- [ ] Technical gates gồm routing, auth, dependency, capacity, writer và observability.
- [ ] User journey được kiểm tra; health endpoint đơn lẻ không được dùng làm bằng chứng.
- [ ] Degraded/read-only/queued-write mode có giới hạn, freshness label và stop conditions.
- [ ] Data recovery có source of truth, recovery point, cutoff và scope.
- [ ] Completeness, accuracy, consistency, durability, uniqueness và freshness được kiểm tra theo domain.
- [ ] Giao dịch ACK/uncertain, external side effects và queue mới được đối soát.
- [ ] Missing/duplicate/mismatch/unknown/reconstructed/accepted loss được phân loại.
- [ ] RPO và RTO được báo riêng với data integrity và data completion time.
- [ ] Không tuyên bố toàn bộ data recovered khi mới đạt technical restore hoặc service health.
- [ ] Residual risk có impact, approver, owner, deadline và trigger.
- [ ] Dashboard service metrics và data metrics được theo dõi riêng.
- [ ] Handoff có người nhận, work items, monitoring và điều kiện tái mở.
- [ ] Incident closure dựa trên policy, recovery gates và residual-risk acceptance.
- [ ] Truyền thông phân biệt hành trình đã mở với dữ liệu đã xác minh.
- [ ] Postmortem tạo cải tiến có owner và tiêu chí nghiệm thu.

**Ghi nhớ:** Service restored nghĩa là những hành trình được chỉ định đã hoạt động trong điều kiện được chấp thuận. Data recovered nghĩa là phạm vi dữ liệu được chỉ định đã qua kiểm tra completeness, correctness, consistency và các bất biến nghiệp vụ. Có thể mở dịch vụ có giới hạn trong khi đối soát tiếp, nhưng phải tách trạng thái, minh bạch unknown, giao owner và giữ trigger tái escalation. Chỉ tuyên bố từng kết quả khi có đúng loại bằng chứng cho kết quả đó.
