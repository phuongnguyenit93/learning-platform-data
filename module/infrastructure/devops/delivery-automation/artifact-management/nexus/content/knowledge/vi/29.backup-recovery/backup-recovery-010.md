# Diễn tập phục hồi và ghi lại bằng chứng kiểm chứng

## 1. Mục tiêu và bối cảnh

Backup chỉ có giá trị vận hành khi tổ chức chứng minh có thể khôi phục dữ liệu và đưa dịch vụ trở lại trạng thái sử dụng được. Một job báo success hoặc một snapshot tồn tại trong storage console chưa chứng minh Nexus Repository có thể khởi động, đọc metadata, truy xuất artifact và phục vụ developer/CI sau sự cố.

Restore drill là hoạt động có kế hoạch để thử một phần hoặc toàn bộ quy trình phục hồi trong điều kiện kiểm soát. Kết quả phải có bằng chứng trả lời được:
- Có tìm được recovery point đúng và đọc được bản backup không?
- Database metadata và blob store có khôi phục nhất quán không?
- Nexus có khởi động, mở repository và phục vụ client được không?
- Artifact tải về có đúng byte đã phát hành, đúng digest không?
- RPO/RTO thực tế có đáp ứng mục tiêu không?
- Credential, certificate, role, network và automation cần thiết có sẵn không?
- Người trực có thể thực hiện runbook khi operator chính vắng mặt không?

Bài này hướng dẫn thiết kế restore drill cho Sonatype Nexus Repository, từ chuẩn bị, dựng môi trường cô lập, phục hồi metadata/blob/config, kiểm thử chức năng, đo RPO/RTO đến lưu evidence và theo dõi hành động khắc phục.

**Phạm vi:** Thứ tự, công cụ và cách phục hồi phụ thuộc Nexus version/edition, database architecture, blob store backend và hạ tầng triển khai. Tuân theo tài liệu backup/restore được hỗ trợ cho đúng version. Các tên môi trường và schema dưới đây là ví dụ điều phối, không thay procedure chính thức. Không thử restore bằng cách ghi đè production hoặc cho hai Nexus instance cùng ghi một database/blob store.

## 2. Restore drill kiểm chứng điều gì?

Nên kiểm chứng theo nhiều lớp, không chỉ xác nhận tiến trình restore kết thúc:

| Lớp | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| Backup readability | Bản backup có tồn tại, đọc và giải mã được? | Backup ID, checksum/integrity, key access |
| Recovery consistency | DB và blob store có cùng recovery point? | Backup manifest, timestamp, inventory |
| Infrastructure | Host, volume, network, DNS và storage sẵn sàng? | Provisioning log, health check |
| Application | Nexus khởi động và health ổn định? | Startup log, health endpoint/UI |
| Repository | Repository, format, group membership và permission đúng? | Repository inventory, test identity |
| Artifact integrity | File/image tải được có digest đã biết? | Download result, SHA-256/manifest digest |
| Consumer workflow | Maven/npm/NuGet/Docker/Raw dùng được? | Client logs, smoke-test output |
| Security | TLS, identity, role và secret references hoạt động? | Certificate/role checks |
| Recovery objective | RPO/RTO nằm trong mục tiêu? | Timeline, measured RPO/RTO |
| Operational readiness | Người trực thực hiện được runbook? | Checklist, approver, action log |

Restore drill là bằng chứng về recovery capability tại thời điểm diễn tập, không bảo đảm mọi kịch bản tương lai đều thành công. Ghi rõ giới hạn về dung lượng, failure domain, version và phạm vi đã thử.

## 3. Phân loại loại diễn tập

| Loại drill | Nội dung | Mục tiêu |
| --- | --- | --- |
| Backup integrity check | Đọc manifest, kiểm checksum, giải mã mẫu | Phát hiện backup hỏng hoặc thiếu key |
| Single-artifact recovery | Lấy lại artifact từ backup/retention source | Kiểm path, metadata và byte |
| Component/repository recovery | Phục hồi phạm vi repo/dataset được hỗ trợ | Kiểm quan hệ component/assets |
| Full isolated restore | Phục hồi Nexus vào môi trường độc lập | Kiểm chứng end-to-end |
| Infrastructure snapshot rollback | Dựng volume/VM từ snapshot đã phối hợp | Kiểm rollback hạ tầng |
| Replica failover | Chuyển sang site/replica | Kiểm lag và availability |
| Tabletop exercise | Mô phỏng quyết định, phân công và escalation | Kiểm runbook/communication |
| Ransomware/deletion scenario | Chọn recovery point lịch sử sạch | Kiểm quyền vault và recovery |

Snapshot rollback và replica failover có mục tiêu riêng; không gọi chúng là full independent-backup restore nếu chưa đọc từ backup vault độc lập. Tabletop chỉ kiểm quyết định/quy trình, không thay kiểm chứng kỹ thuật.

### 3.1. Tần suất

Tần suất phụ thuộc RPO/RTO, mức độ quan trọng, thay đổi hạ tầng và policy. Ví dụ: kiểm manifest/checksum theo mỗi backup hoặc lịch ngắn; diễn tập artifact/repository recovery theo quý; full isolated restore theo chu kỳ tổ chức; tabletop sau thay đổi lớn; rehearsal sau Nexus/DB/blob backend upgrade hoặc migration. Các mốc này là ví dụ, cần gắn owner và ngày diễn tập kế tiếp.

## 4. Xác định scope và tiêu chí thành công

Trước drill, xác định:
- Nexus instance, version/edition và deployment topology.
- Repository/format cần kiểm chứng.
- Database engine/version và backup mechanism.
- Blob store type, location và backup/replication method.
- Application configuration, certificate/key references và identity integration.
- Recovery point được chọn.
- Artifact/operation phải có sau restore.
- RPO/RTO và giới hạn chấp nhận được.
- Người điều hành, người phê duyệt và người quan sát.

Chọn artifact mẫu có chủ đích:
- Maven release gồm POM, JAR và classifier nếu có.
- npm package tarball và version metadata.
- NuGet package cùng source/version.
- Docker/OCI manifest/index và platform image.
- Raw release bundle, SBOM, signature và checksum.
- Proxy-cached dependency quan trọng nếu cần kiểm build reproducibility.

Tạo inventory trước drill từ release manifest hoặc nguồn kiểm kê tin cậy. Ghi coordinates/path/digest, repository và owner. Không chỉ chọn artifact dễ tải nhất.

### 4.1. Pass/fail criteria phải đo được

Ví dụ tiêu chí:
- Recovery point được xác định và manifest hợp lệ.
- DB và blob set thuộc cùng recovery procedure/recovery point theo tài liệu Nexus.
- Nexus khởi động trong thời gian quy định, không có lỗi consistency nghiêm trọng.
- Repository bắt buộc xuất hiện.
- Artifact mẫu tải thành công và digest khớp baseline độc lập.
- Read/write test chỉ chạy ở repository thử nghiệm với identity giới hạn.
- TLS/auth/role và consumer smoke tests đạt.
- Measured RPO/RTO không vượt objective.
- Evidence pack đầy đủ và không chứa secret.

Tiêu chí như “Nexus trông có vẻ ổn” không đủ để đánh dấu pass.

## 5. Chuẩn bị trước diễn tập

### 5.1. Tạo change và drill record

Mở change/drill record chứa mục tiêu, scope, ngày/giờ/timezone, service owner, drill lead, DB/storage operator, security observer, approver, Nexus/DB/blob versions, RPO/RTO mục tiêu, backup ID, recovery point, môi trường restore, test cases, stop condition và rollback plan.

### 5.2. Kiểm backup set

Trước khi cấp hạ tầng:
1. Chọn recovery point phù hợp scenario.
2. Xác minh database backup có thể đọc/giải mã.
3. Xác minh blob store backup/snapshot/object versions có đủ.
4. Kiểm config, certificate/keystore và secret references.
5. Kiểm Nexus version/upgrade path tương thích.
6. Đối chiếu backup manifest và integrity checks.
7. Kiểm destination account/role còn truy cập được.
8. Kiểm retention/immutability không bị thay ngoài ý muốn.

Không ghi credential, private key hoặc token vào evidence pack. Ghi reference, key ID hoặc secret version theo inventory được phép.

### 5.3. Chuẩn bị môi trường cô lập

Tạo môi trường restore tách production:
- Host/VM/container và storage riêng.
- Database instance riêng.
- Blob store destination riêng hoặc source read-only theo procedure.
- DNS/hostname nội bộ, không nhận traffic consumer production.
- Firewall ngăn restore instance gọi endpoint publish thật.
- TLS certificate/test CA phù hợp.
- Secret/test identity quyền tối thiểu.
- Capacity đủ restore và chạy test.
- Monitoring/logging có thể quan sát.

Không để test instance gửi webhook/email, chạy integration ngoài ý muốn hoặc publish artifact vào production. Chặn egress tới endpoint nhạy cảm nếu không cần.

## 6. Chọn recovery point và đo RPO

RPO là lượng dữ liệu có thể chấp nhận mất, thường diễn đạt bằng thời gian giữa thời điểm sự cố giả định và recovery point được khôi phục.

Ghi:
- T0: thời điểm sự cố giả định.
- Tbackup: timestamp của recovery point được chọn.
- Tlast: thời điểm ghi dữ liệu thành công gần nhất trước T0 được xác minh độc lập.
- Mốc publish/repository change quan trọng nhất có thể bị mất.

RPO có thể ước lượng bằng khoảng T0 − Tbackup, nhưng phải xét tính nhất quán database/blob store. Nếu backup metadata và blob store không khớp recovery point, không thể chỉ lấy timestamp mới hơn để tuyên bố RPO.

```text
Incident simulation (T0):       10:00
Selected coordinated backup:    09:30
Expected RPO:                   <= 60 minutes
Estimated data gap:             30 minutes
```

Giá trị chỉ minh họa. Xác minh artifact được publish gần Tbackup có trong bản restore và digest đúng. Ghi dữ liệu nào có thể mất, không chỉ số phút.

## 7. Thực hiện restore theo procedure được hỗ trợ

Các bước dưới đây là luồng điều phối ở mức cao. Thứ tự chính xác theo Nexus version, database engine và blob store backend:

1. Freeze scope và xác nhận môi trường đích cô lập.
2. Ghi backup ID, recovery point và checksum/integrity result.
3. Provision database/storage tương thích.
4. Restore database theo procedure được hỗ trợ.
5. Restore hoặc attach blob store theo procedure backend/Nexus.
6. Khôi phục cấu hình Nexus và reference tới secret/certificate/key.
7. Kiểm owner/permission filesystem, DB connection và storage access.
8. Start Nexus theo thứ tự tài liệu.
9. Chờ startup/health ổn định và ghi timestamp.
10. Kiểm log lỗi, task state và repository inventory.
11. Không chuyển traffic trước khi smoke test và approver pass.

Không copy file database đang hoạt động như file thông thường, không gắn blob store nguồn vào hai writer và không sửa DB/blob trực tiếp nếu restore báo inconsistency.

### 7.1. Timeline để đo RTO

| Mốc | Timestamp | Duration |
| --- | --- | --- |
| Incident/drill start | T0 | 0 |
| Decision/approval | T1 | T1 − T0 |
| Infrastructure ready | T2 | T2 − T1 |
| Database restore complete | T3 | T3 − T2 |
| Blob restore/attach complete | T4 | T4 − T3 |
| Nexus startup healthy | T5 | T5 − T4 |
| Repository/artifact tests pass | T6 | T6 − T5 |
| Service declared recoverable | T7 | T7 − T0 |

RTO thực tế thường tính từ lúc bắt đầu incident/drill theo định nghĩa tổ chức đến khi service trở lại mức chức năng đã thỏa thuận, không chỉ đến khi process Nexus chuyển sang running.

Phân biệt thời gian chờ approval, provisioning, data transfer, startup và validation. Điều này cho biết phần nào có thể tự động hóa hoặc chuẩn bị trước.

## 8. Kiểm tra sau restore

### 8.1. Database và Nexus health

Kiểm Nexus startup log và health status, DB connectivity/health qua công cụ được hỗ trợ, repository count/configuration, component/asset inventory mẫu, task scheduler/history và lỗi migration/consistency. Xác nhận không có node khác cùng ghi vào recovery storage.

Không truy vấn bảng nội bộ hoặc tự chạy repair SQL để làm xanh kết quả. Lỗi cần xử lý theo vendor-supported recovery procedure.

### 8.2. Blob store và artifact bytes

Kiểm:
- Blob store connected và đủ capacity.
- Repository asset URL truy xuất được.
- Artifact tải đủ bytes, không phải HTML login/error page.
- SHA-256/digest khớp release manifest độc lập.
- Docker/OCI manifest/index digest và layers cần thiết đọc được.
- SBOM, signature, provenance và checksum sidecar còn liên hệ đúng artifact.
- Không có missing blob hoặc metadata reference error.

Chọn mẫu cũ/mới, lớn/nhỏ và nhiều format. Một file Raw tải được không chứng minh Maven metadata hoặc Docker manifest cũng đúng.

### 8.3. Consumer smoke tests

Dùng test identity/runner:
- Maven: resolve exact coordinates/POM/JAR.
- npm: fetch exact package version và kiểm integrity.
- NuGet: restore exact version từ feed.
- Docker/OCI: login, pull exact digest và inspect manifest.
- Raw: tải full path và verify checksum.

Không publish production version trong drill. Nếu cần test write, dùng hosted test repository/path riêng và cleanup sau khi ghi evidence. Kiểm credential read không thể write nếu policy yêu cầu.

## 9. Kiểm tra security và vận hành

Restore có thể khởi động được nhưng cấu hình security thiếu hoặc sai. Kiểm TLS endpoint/certificate chain/hostname/truststore, authentication realm/identity provider, role/privilege/service account, secret reference/credential provider, firewall/proxy/DNS/egress, admin break-glass, audit log, task schedule, monitoring và alert routing.

Không chép credential production vào evidence. Với drill cô lập, ưu tiên test secret riêng. Nếu cần xác minh secret reference production, thực hiện theo quy trình kiểm soát và không hiển thị giá trị.

## 10. Phân biệt drill snapshot, replication và independent backup

| Cơ chế | Drill cần làm | Không được suy diễn |
| --- | --- | --- |
| Infrastructure snapshot | Attach/restore snapshot vào môi trường mới, kiểm consistency | Không chứng minh backup vault độc lập |
| Replication | Failover, đo lag, kiểm data sau chuyển | Không chứng minh phục hồi trạng thái trước delete/corruption |
| Independent backup | Restore từ vault/account riêng vào môi trường cô lập | Không chứng minh replica failover đạt SLA |
| File/object versioning | Chọn version cũ, restore object và kiểm hash | Không tự chứng minh DB/blob set đồng bộ |

Ghi recovery point, account/storage domain, quyền truy cập và mục tiêu cụ thể. Không gộp kết quả drill khác nhau thành một trạng thái backup tested chung.

## 11. Evidence pack cần lưu

Mỗi drill tạo bộ evidence có cấu trúc, đặt trong hệ thống lưu trữ được kiểm soát:

| Evidence | Nội dung tối thiểu |
| --- | --- |
| Drill record | ID, scope, owner, date/time, scenario |
| Backup manifest | Backup ID, Nexus/DB/blob versions, recovery point, destination reference |
| Integrity report | Checksum/signature/immutability checks và kết quả |
| Timeline | Timestamp từng bước, duration, measured RPO/RTO |
| Environment record | Restore target, network isolation, capacity, config version |
| Restore logs | Tool output, Nexus startup/task logs đã redaction |
| Repository inventory | Repository/format/component mẫu trước và sau |
| Artifact verification | Coordinates/path/digest expected vs actual |
| Client test reports | Maven/npm/NuGet/Docker/Raw smoke-test result |
| Security checks | TLS, auth, role, secret reference và access evidence |
| Issues/actions | Pass/fail, blocker, owner, due date, retest |
| Approval | Technical owner, drill lead và sign-off |

Evidence cần timestamp đồng bộ, request/job ID và link log gốc theo access policy. Redact password, token, cookie, private key, PII và internal data không cần thiết.

### 11.1. Mẫu evidence record

```yaml
drill:
  id: nexus-restore-drill-2026-11-30-01
  scenario: independent-backup-full-restore
  started_at: "2026-11-30T02:00:00Z"
  completed_at: "2026-11-30T05:15:00Z"
  nexus_version: "recorded-version"
  database_version: "recorded-version"
  blob_backend: "recorded-backend"
  recovery_point: "2026-11-30T01:30:00Z"
  measured_rpo_minutes: 30
  measured_rto_minutes: 195
  results:
    database_health: PASS
    blob_access: PASS
    repository_inventory: PASS
    artifact_digest_checks: PASS
    client_smoke_tests: PASS
    security_checks: PASS
  evidence:
    manifest: "controlled-evidence-store/ref"
    logs: "controlled-evidence-store/ref"
  open_actions: []
  approved_by: "service-owner"
```

Schema là ví dụ nội bộ, không phải định dạng chuẩn Nexus. Timestamp, version, digest và kết quả phải lấy từ drill thực tế; không dùng giá trị minh họa để báo cáo.

### 11.2. Integrity evidence

Với mỗi artifact mẫu, lưu exact coordinates/path/image digest, repository nguồn, expected checksum và nguồn độc lập, actual checksum sau restore, thuật toán hash, kết quả compare, tool/version và thời điểm/người chạy kiểm tra.

Chỉ lưu output của công cụ tính hash mà không có baseline độc lập không đủ chứng minh artifact đúng.

## 12. Pass, fail và điều kiện dừng

### 12.1. Pass

Drill chỉ pass khi tất cả criterion bắt buộc trong scope đạt, evidence đầy đủ, measured RPO/RTO trong mục tiêu và technical owner sign-off.

Có thể có partial pass nếu một lớp ngoài scope chưa được thử; phải ghi rõ, không suy diễn sang full recovery capability.

### 12.2. Fail

Ví dụ fail:
- Không đọc/giải mã được backup.
- DB và blob không khớp recovery point.
- Nexus không khởi động hoặc repository metadata lỗi.
- Artifact thiếu hoặc digest không khớp.
- Client không restore/pull được format quan trọng.
- TLS/auth/role khiến consumer không sử dụng được.
- RPO/RTO vượt mục tiêu.
- Evidence thiếu timestamp/backup ID hoặc chứa secret.
- Không thực hiện được bước critical khi operator chính vắng mặt.

Không đổi fail thành pass bằng cách bỏ qua test case sau khi thấy lỗi. Ghi defect/action và tổ chức retest.

### 12.3. Stop conditions

Dừng drill nếu restore target có nguy cơ route traffic production; restore process định ghi lên production DB/blob; hai writer có thể cùng sửa storage; backup integrity/key không xác minh được; dữ liệu nhạy cảm xuất hiện trong môi trường không được phê duyệt; resource/network test có nguy cơ ảnh hưởng production; hoặc không xác định được nguồn/recovery point/quyền hợp lệ.

Stop, isolate và ghi tình trạng trước khi tiếp tục với recovery point hoặc phương án khác.

## 13. Các tình huống diễn tập mẫu

### 13.1. Xóa nhầm release

Mô phỏng một release component bị xóa khỏi repository test:
1. Nhận diện exact coordinates/path/digest.
2. Chọn recovery point trước thời điểm xóa.
3. Restore trong môi trường cô lập hoặc dùng recovery method được hỗ trợ.
4. Xác minh metadata, asset và checksum.
5. Kiểm consumer resolve/download.
6. Ghi RPO/RTO và evidence.

Không xóa release thật để tạo tình huống.

### 13.2. Blob store unavailable

Mô phỏng storage endpoint/credential test không khả dụng hoặc dùng sandbox:
- Kiểm alert và health signal.
- Chọn snapshot/replica/independent backup theo mục tiêu.
- Khôi phục blob content trên target riêng.
- Kiểm object/asset read và digest.
- Ghi giới hạn capacity/network.

Không ngắt storage production để diễn tập khi chưa có change được phê duyệt.

### 13.3. Site outage

Mô phỏng mất site bằng restore backup vào recovery site/sandbox:
- Provision network/DNS/storage.
- Restore database và blob store cùng recovery point.
- Khởi động Nexus.
- Chạy smoke tests và đo thời gian.
- Xác minh consumer endpoint và certificate.
- Ghi dependency thủ công còn thiếu.

Nếu chỉ restore vào cùng region/account, không tuyên bố đã chứng minh DR cross-region.

### 13.4. Ransomware hoặc xóa backup

Dùng tabletop hoặc lab riêng để kiểm:
- Production credential không có quyền xóa immutable vault.
- Recovery operator truy cập backup bằng identity tách biệt.
- Chọn recovery point trước corruption.
- Verify key/manifest và artifact digest.
- Audit retention override và deletion event.

Không mô phỏng ransomware bằng mã độc trong hệ thống thật. Mục tiêu là kiểm access boundary và quy trình phục hồi.

## 14. Cleanup môi trường drill và bảo vệ dữ liệu

Kết thúc diễn tập:
1. Chặn client/test traffic và xác nhận không còn active restore operation.
2. Thu hồi test credential/token theo quy trình.
3. Xóa DNS/temporary route và firewall rule không còn dùng.
4. Giữ snapshot/evidence môi trường chỉ khi policy cho phép.
5. Xóa dữ liệu restore theo approval và data-handling policy.
6. Bảo vệ evidence/log theo retention riêng.
7. Kiểm không có secret/test artifact trong workspace/cache.
8. Xác nhận production không bị thay đổi.
9. Đóng change/drill record sau sign-off.

Không xóa backup source sau khi drill thành công. Không để bản restore không kiểm soát chứa dữ liệu production tồn tại lâu hơn cần thiết.

## 15. Lessons learned và cải tiến

Sau drill, review với operator, owner, security và consumer đại diện:
- Step nào tốn thời gian nhất?
- Có phụ thuộc người hoặc credential duy nhất không?
- Backup manifest có đủ để chọn đúng set?
- Database/blob consistency có khó chứng minh?
- Restore script/runbook có thiếu bước?
- Artifact digest nào không có baseline?
- Consumer test có bỏ sót format?
- RPO/RTO có khả thi khi dữ liệu tăng?
- Alert có phát hiện backup stale/failure?
- Evidence có dùng được cho auditor/reviewer?

Mỗi finding cần action cụ thể, owner, due date, priority và retest criteria. Ví dụ: tự động tạo manifest; thêm checksum inventory; tách vault identity khỏi Nexus admin; chuẩn hóa DNS/certificate recovery; benchmark blob restore throughput; bổ sung image digest verification; giảm thao tác thủ công; điều chỉnh RPO/RTO hoặc capacity khi evidence cho thấy mục tiêu không thực tế.

## 16. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
| --- | --- | --- |
| Backup tồn tại nhưng không mở được | Object lỗi, key thiếu, quyền vault sai | Integrity report, KMS/key reference, access log |
| Nexus khởi động nhưng repository thiếu | DB/config/restore version mismatch | Repository inventory, startup log |
| Repository thấy component nhưng download lỗi | Blob content thiếu hoặc không đồng bộ | Blob health, reference, digest |
| Download được nhưng checksum khác | Sai recovery point, overwrite hoặc corruption | Baseline độc lập, manifest, source |
| Restore vượt RTO | Data volume, network/storage throughput, provisioning chậm | Timeline từng stage, benchmark |
| RPO vượt mục tiêu | Backup cadence/replication lag không đáp ứng | Recovery point và publish evidence |
| Maven/npm/NuGet client 401 | Realm, secret reference hoặc role thiếu | Test identity, auth config, audit |
| Docker pull fail | Connector, token realm hoặc manifest/layer thiếu | Endpoint, challenge, digest, storage |
| TLS handshake fail | Certificate/SAN/truststore/DNS sai | Chain, hostname, expiry, time sync |
| Restore task dừng giữa chừng | Capacity, I/O, permission hoặc procedure sai | Tool/Nexus/DB/storage logs |
| Metadata có nhưng SBOM/signature thiếu | Backup scope bỏ companion assets | Backup manifest và repository inventory |
| Restore environment gọi production | Route/credential không cô lập | Stop drill, firewall/DNS/secret mapping |

### 16.1. Runbook khi drill thất bại

1. Gắn trạng thái fail và giữ evidence đã redaction.
2. Dừng traffic và cô lập target.
3. Ghi bước, timestamp, error và recovery point.
4. Phân loại lỗi: backup read, DB, blob, application, security hay client.
5. Kiểm backup manifest và consistency trước khi thử lại.
6. Chọn recovery point khác nếu có căn cứ; không đổi expected checksum.
7. Tham chiếu vendor-supported recovery procedure.
8. Tạo action với owner/due date và retest scope.
9. Không đánh dấu full restore capability đạt khi còn critical blocker.
10. Báo service owner/incident lead theo escalation.

## 17. Checklist nghiệm thu restore drill

- [ ] Có drill ID, scenario, scope, owner, approver và change record.
- [ ] Nexus/DB/blob backend versions và topology được ghi lại.
- [ ] Backup ID, recovery point, integrity và key access được xác minh.
- [ ] Restore environment cô lập, không ghi lên production.
- [ ] DB và blob store phục hồi theo supported procedure và recovery point tương thích.
- [ ] Config, identity, TLS, secret references và storage access hoạt động.
- [ ] Nexus startup/health và repository inventory đạt.
- [ ] Artifact mẫu Maven/npm/NuGet/Docker/Raw tải được theo scope.
- [ ] Checksum/digest so với baseline độc lập và khớp.
- [ ] Consumer smoke tests hoàn thành bằng identity giới hạn.
- [ ] Read/write permission và security checks đạt.
- [ ] RPO/RTO đo từ timeline thực tế.
- [ ] Evidence pack có manifest, logs, results, approvals và redaction.
- [ ] Pass/fail/partial-pass có criterion rõ và owner ký.
- [ ] Cleanup target/test credentials/routes được thực hiện.
- [ ] Finding có owner, due date và retest plan.
- [ ] Ngày drill tiếp theo được lên lịch theo policy.

## 18. Kết luận

Restore drill biến backup thành bằng chứng có thể kiểm chứng. Một lần diễn tập tốt phải chọn recovery point rõ ràng, dựng môi trường cô lập, khôi phục database và blob store theo procedure Nexus được hỗ trợ, khởi động dịch vụ, kiểm tra repository/client và xác minh digest artifact bằng baseline độc lập. RPO/RTO phải đo theo timeline thực tế, không chỉ lấy từ cấu hình hoặc thời gian copy dữ liệu.

Hãy lưu evidence pack gồm backup manifest, version, recovery point, logs đã redaction, kết quả health/client/integrity, timeline, approval và hành động khắc phục. Phân biệt rõ drill snapshot, replica failover và independent-backup restore; mỗi loại chứng minh một năng lực khác nhau. Khi diễn tập được lặp lại, lỗi được theo dõi tới lúc retest và runbook được cập nhật, đội vận hành có bằng chứng rằng Nexus có thể được phục hồi khi sự cố thật xảy ra.

