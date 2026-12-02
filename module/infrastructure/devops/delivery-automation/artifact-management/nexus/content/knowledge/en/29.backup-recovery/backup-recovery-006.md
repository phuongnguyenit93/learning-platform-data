# Phân biệt snapshot hạ tầng, sao chép lưu trữ và bản sao lưu độc lập

## 1. Mục tiêu và bối cảnh

Nexus Repository lưu metadata và nội dung artifact trên các thành phần lưu trữ khác nhau. Khi cần khôi phục sau lỗi host, lỗi volume, xóa nhầm, hỏng dữ liệu hoặc ransomware, đội vận hành phải biết bản sao hiện có thực sự phục hồi được điều gì.

Ba cơ chế thường được gọi chung là “backup” nhưng có mục tiêu và giới hạn khác nhau:

- **Snapshot hạ tầng:** ghi lại trạng thái volume, disk, VM hoặc hệ thống tại một thời điểm để rollback nhanh về trạng thái đó.
- **Sao chép lưu trữ (replication/mirroring):** duy trì bản sao dữ liệu ở storage khác hoặc site khác để tăng availability và giảm rủi ro mất dữ liệu khi một storage/node gặp sự cố.
- **Bản sao lưu độc lập (independent backup):** tạo bản lưu có vòng đời, quyền truy cập và failure domain tách khỏi hệ thống đang chạy; có thể giữ phiên bản lịch sử và phục hồi ngay cả khi nguồn bị xóa, hỏng hoặc bị chiếm quyền.

Không cơ chế nào tự động thay thế hai cơ chế còn lại. Snapshot có thể quay lại nhanh nhưng thường chia sẻ hạ tầng/quyền quản trị với nguồn. Replication có thể làm dữ liệu sẵn sàng ở nơi khác nhưng thường truyền cả thay đổi xấu, lệnh xóa hoặc mã hóa. Backup độc lập bảo vệ lịch sử và recovery path, nhưng chỉ có giá trị khi restore đã được thử.

Bài này đặt các cơ chế trên vào bối cảnh Sonatype Nexus Repository: metadata/database, blob store, cấu hình, identity/secrets, repository formats, RPO/RTO và diễn tập phục hồi.

**Phạm vi:** Cách backup database, snapshot, replication, object storage versioning, blob store và restore phụ thuộc Nexus Repository version/edition, database architecture, blob store backend và nền tảng hạ tầng. Kiểm tra tài liệu đúng phiên bản và quy trình được Sonatype hỗ trợ. Không tự copy database đang hoạt động hoặc sửa blob/database trực tiếp để tạo bản backup ad hoc.

## 2. Ba cơ chế khác nhau theo failure domain

| Tiêu chí | Snapshot hạ tầng | Replication/mirroring | Backup độc lập |
| --- | --- | --- | --- |
| Mục tiêu chính | Rollback/clone nhanh về trạng thái tại thời điểm | Availability và bản sao gần nguồn | Khôi phục lịch sử sau mất dữ liệu/thảm họa |
| Độ mới | Theo lịch hoặc sự kiện snapshot | Gần realtime hoặc theo chu kỳ | Theo lịch backup và retention |
| Lịch sử | Có thể chỉ giữ ít snapshot | Thường ưu tiên trạng thái mới nhất hoặc lịch sử giới hạn | Giữ nhiều recovery point theo policy |
| Failure domain | Thường cùng account/region/storage control plane | Có thể khác node/site nhưng vẫn cùng identity/control plane | Cần tách quyền, vị trí và control plane khi có thể |
| Xóa nhầm | Snapshot trước thao tác có thể giúp rollback | Delete có thể replicate sang đích | Có thể phục hồi từ recovery point trước khi xóa |
| Ransomware | Snapshot online có thể bị attacker xóa/mã hóa | Replication có thể nhân bản dữ liệu đã mã hóa | Bản immutable/offline với quyền riêng có thể còn an toàn |
| Phục hồi | Thường nhanh ở mức volume/VM | Failover hoặc chuyển endpoint | Restore có kiểm soát, có thể lâu hơn |
| Kiểm chứng | Boot/attach và kiểm tra consistency | Failover và kiểm tra lag/consistency | Restore drill end-to-end và đối chiếu dữ liệu |

Một hệ thống bền vững thường dùng nhiều lớp: snapshot hỗ trợ thao tác nhanh, replication hỗ trợ continuity và backup độc lập bảo vệ khả năng phục hồi lịch sử.

### 2.1. Failure domain cần được tách

Một bản sao chỉ thực sự độc lập khi không cùng chịu một sự cố với hệ thống chính. Hãy xem xét:
- Cloud account/subscription hoặc tenant.
- Region/availability zone/site.
- Storage account/bucket/project.
- IAM/administrator group và credential.
- Network route và control plane.
- KMS/encryption key và quyền xóa key.
- Backup catalog, retention policy và deletion protection.

Hai bucket trong cùng account, dùng cùng admin credential và cùng policy xóa có thể vẫn bị một sự cố quản trị hoặc tài khoản bị chiếm quyền ảnh hưởng đồng thời.

## 3. Snapshot hạ tầng là gì?

Snapshot thường ghi lại trạng thái block volume, filesystem, VM disk hoặc storage object theo cơ chế của hạ tầng. Nó hữu ích để:
- Quay lại trạng thái trước một thay đổi lớn.
- Clone môi trường để điều tra hoặc thử upgrade.
- Phục hồi nhanh volume bị lỗi thao tác.
- Tạo recovery point ngắn hạn trước migration hoặc maintenance.

Snapshot không tự chứng minh ứng dụng đã ở trạng thái nhất quán. Một snapshot volume trong khi database đang ghi có thể chỉ đạt crash-consistent state; database cần recovery journal khi khởi động. Nếu metadata database và blob store nằm ở các volume/backend khác nhau, snapshot không đồng bộ có thể tạo hai mốc thời gian khác nhau.

### 3.1. Crash-consistent và application-consistent

- **Crash-consistent:** tương tự trạng thái sau khi máy bị mất điện đột ngột. Filesystem/storage có thể nhất quán ở cấp block, nhưng ứng dụng vẫn cần recovery.
- **Application-consistent:** ứng dụng hoặc quy trình backup đã flush/quiesce dữ liệu để snapshot phản ánh trạng thái có thể phục hồi theo thiết kế.
- **Coordinated multi-volume snapshot:** nhiều volume được snapshot tại cùng một recovery point hoặc qua cơ chế freeze/quiesce phù hợp; tính năng này tùy nền tảng.

Đối với Nexus, không chỉ snapshot volume chứa blob store mà quên database/config. Metadata có thể tham chiếu asset chưa được snapshot hoặc bản database có metadata của blob chưa tồn tại ở storage snapshot. Cần một quy trình được hỗ trợ để đồng bộ các thành phần.

### 3.2. Snapshot không phải bản lưu lịch sử dài hạn mặc định

Snapshot thường phụ thuộc storage account, subscription, IAM và control plane của nguồn. Attacker có quyền quản trị đủ lớn có thể xóa cả volume và snapshot. Retention snapshot quá dài cũng tạo chi phí và khó kiểm soát quan hệ giữa snapshot, backup và source.

Dùng snapshot cho mục tiêu rollback nhanh với retention ngắn, có owner và lịch kiểm tra. Bản cần bảo vệ trước tài khoản nguồn bị xâm nhập phải được chuyển/giữ trong backup domain độc lập theo policy.

## 4. Replication và mirroring là gì?

Replication duy trì bản sao dữ liệu từ nguồn sang đích. Tùy công nghệ, replication có thể:
- Đồng bộ (synchronous) hoặc bất đồng bộ (asynchronous).
- Theo block, file, object hoặc application layer.
- One-way hoặc multi-way.
- Gần realtime hoặc theo batch.
- Giữ trạng thái mới nhất hoặc có version/history.

Replication có giá trị cho availability: khi storage/site nguồn hỏng, hệ thống có thể chuyển sang bản sao đích nếu dữ liệu và ứng dụng được cấu hình để failover.

### 4.1. Replication có thể nhân bản lỗi

Nếu người dùng xóa nhầm artifact, replication có thể truyền thao tác xóa sang đích. Nếu ransomware mã hóa dữ liệu nguồn, bản mã hóa có thể được replicate. Nếu application ghi metadata sai, replica có thể nhận dữ liệu sai giống nguồn.

Vì vậy, replication không đảm bảo có thể quay về trạng thái trước sự cố. Kết hợp versioning/point-in-time history hoặc backup độc lập có retention và deletion protection.

### 4.2. Replication lag và consistency

Với asynchronous replication, dữ liệu đích có thể chậm hơn nguồn. Ghi nhận:
- Replication lag theo thời gian/bytes/objects.
- Queue/backlog và lỗi truyền.
- Retry và throttling.
- Consistency giữa metadata và blob.
- Trạng thái failover/reverse replication.
- Khả năng đọc dữ liệu sau khi failover.

RPO khi dùng replica phụ thuộc lag thực tế ở thời điểm sự cố, không phải chỉ con số cấu hình. Một replica lag 20 phút có thể làm mất những publish mới nhất khi failover.

## 5. Backup độc lập là gì?

Backup độc lập là recovery copy được quản lý theo policy riêng và có thể tồn tại khi hệ thống nguồn bị hỏng hoặc bị chiếm quyền. Đặc điểm nên có:
- Destination khác failure domain hoặc account quản trị.
- Credential backup khác credential quản trị Nexus/source.
- Quyền write-only/append-only hoặc cơ chế tách quyền xóa nếu nền tảng hỗ trợ.
- Retention/versioning và immutable/WORM control phù hợp.
- Encryption in transit và at rest; key management không phụ thuộc hoàn toàn nguồn.
- Backup catalog/manifest đủ để biết dữ liệu, thời điểm và version.
- Integrity check và restore drill định kỳ.

Không gọi một thư mục copy trong cùng volume Nexus là backup độc lập. Cũng không coi export được lưu ở cùng filesystem rồi bị xóa cùng nguồn là bản bảo vệ thảm họa.

### 5.1. Backup phải có thể phục hồi

Backup job báo thành công chỉ chứng minh dữ liệu đã được ghi theo tiêu chí của job. Nó chưa chứng minh:
- File/object backup đọc được.
- Database và blob store có cùng recovery point.
- Encryption key còn dùng được.
- Catalog và restore instructions còn tồn tại.
- Nexus version tương thích dữ liệu backup.
- Role/config/secrets cần thiết để khởi động service có thể được khôi phục.
- Artifact tải xuống sau restore có digest đúng.

Giá trị thực của backup được xác nhận khi khôi phục vào môi trường cô lập, khởi động Nexus, kiểm tra repository và download artifact đại diện.

## 6. Các thành phần Nexus cần bảo vệ

Một recovery plan Nexus cần inventory các thành phần liên quan:

| Thành phần | Nội dung | Rủi ro nếu thiếu |
| --- | --- | --- |
| Database/metadata | Component, asset, repository metadata và quan hệ | Nexus không biết artifact/asset hoặc metadata lệch |
| Blob store | Byte nội dung Maven/npm/Docker/Raw và format khác | Metadata tồn tại nhưng download lỗi/mất dữ liệu |
| Application configuration | Repository config, storage references, keystore/config tùy triển khai | Nexus khởi động sai hoặc không tìm thấy storage |
| Security/identity integration | Realm, role mapping, external auth references | Không đăng nhập hoặc quyền sai sau restore |
| TLS/certificate references | Certificate, truststore, key theo policy | Client/proxy kết nối thất bại |
| Secrets and encryption keys | Credential/keys do tổ chức quản lý | Không giải mã hoặc không kết nối backend |
| Operational records | Backup manifest, version, restore steps, change records | Không biết khôi phục thứ tự nào |

Không phải mọi thành phần đều được backup theo cùng một công cụ. Một số secret không nên export nguyên dạng vào backup chung; cần inventory và quy trình cấp lại an toàn. Giữ config template và reference tới secret manager nếu phù hợp.

## 7. Database và blob store phải khớp recovery point

Nexus metadata và blob content có quan hệ tham chiếu. Phục hồi database từ thời điểm T1 nhưng blob store từ T2 có thể tạo trạng thái không nhất quán:
- Database chứa asset record nhưng blob bytes chưa tồn tại ở snapshot.
- Blob store có bytes mà database không còn tham chiếu.
- Repository/component metadata không tương ứng với nội dung thực.
- Task đang chạy dở làm thay đổi dữ liệu trong lúc snapshot.

Vì vậy, backup/restore cần tuân thủ procedure cụ thể của Nexus version và loại database/blob store. Xác định cách sản phẩm hỗ trợ backup online/offline, quiesce, snapshot phối hợp hoặc export/backup tương ứng. Nếu cần dừng/quiesce service, thực hiện qua change window và runbook được phê duyệt.

### 7.1. Không tự tạo consistency bằng copy file đang mở

Tránh:
- Copy thư mục database đang có transaction hoạt động như file thông thường.
- Copy một phần blob store vào thời điểm khác với database.
- Snapshot từng volume rời rạc mà không biết consistency group.
- Dùng database dump tự phát không theo engine/vendor procedure.
- Sửa database hoặc blob store trực tiếp khi restore chưa hoàn tất.

Dùng cơ chế được hỗ trợ và ghi lại thời điểm bắt đầu/kết thúc, Nexus version, database version, blob backend, task đang chạy và recovery point.

## 8. So sánh snapshot, replication và backup trong các tình huống

| Sự cố | Snapshot | Replication | Backup độc lập |
| --- | --- | --- | --- |
| Host/volume hỏng | Khôi phục volume nhanh nếu snapshot còn nguyên | Chuyển sang replica nếu thiết kế hỗ trợ | Restore sang storage mới |
| Xóa nhầm component | Quay về snapshot trước thao tác nếu có | Delete có thể đã replicate | Khôi phục recovery point trước khi xóa |
| Ransomware chiếm quyền nguồn | Snapshot online có thể bị ảnh hưởng | Dữ liệu mã hóa có thể replicate | Immutable/offline copy có cơ hội còn nguyên |
| Region/site outage | Snapshot cùng region có thể không truy cập | Replica site khác hỗ trợ failover | Restore ở site khác |
| Corruption phát hiện muộn | Snapshot cũ có thể còn nếu retention đủ | Corruption có thể đã truyền | Chọn recovery point lịch sử sạch |
| Upgrade lỗi | Rollback snapshot phù hợp có thể nhanh | Replica không tự cung cấp rollback version | Restore bản trước theo quy trình |
| Auditor yêu cầu lịch sử | Snapshot retention thường hạn chế | Mirror không phải archive | Backup policy có thể giữ lịch sử theo yêu cầu |

Không có cơ chế nào tự động giải quyết mọi trường hợp. Thiết kế dựa vào threat model, RPO/RTO và khả năng kiểm chứng.

## 9. Đặt RPO và RTO cho Nexus

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, thường diễn đạt bằng thời gian.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ về mức có thể sử dụng.

Ví dụ giả định:
- RPO 1 giờ: recovery point gần nhất không cũ hơn một giờ trong điều kiện vận hành bình thường.
- RTO 4 giờ: mục tiêu phục hồi repository service trong bốn giờ sau khi kích hoạt DR.

Các giá trị này chỉ là ví dụ. Nexus production có thể cần RPO/RTO khác theo SLA, tần suất publish, kích thước blob store, database, network và quy trình approval.

### 9.1. RPO/RTO cần tính toàn bộ chuỗi

Không chỉ tính thời gian copy bytes. RTO thực tế gồm:
- Phát hiện và quyết định declare incident.
- Cấp hạ tầng/storage/database.
- Restore database và blob store.
- Khôi phục cấu hình, secrets/certificate references.
- Start Nexus và kiểm health.
- Reconcile/verify repository metadata.
- Smoke test download/publish.
- Chuyển DNS/load balancer/client endpoint.
- Thông báo và mở quyền consumer.

RPO phải xét database và blob store đồng thời. Nếu DB backup mỗi giờ nhưng blob backup mỗi ngày, recovery point toàn dịch vụ có thể bị giới hạn bởi thành phần chậm hơn hoặc không tương thích.

## 10. Thiết kế backup topology nhiều lớp

Một topology mẫu:

```mermaid
flowchart TD
    N["Nexus production"] --> S["Coordinated infrastructure snapshots"]
    N --> R["Storage replication to recovery site"]
    N --> B["Independent backup workflow"]
    S --> Q["Fast rollback / clone"]
    R --> F["Failover copy"]
    B --> I["Isolated immutable backup vault"]
    I --> T["Restore drill environment"]
    T --> V["Verify DB + blob + artifact digests"]
```

Các lớp có thể gồm:
- Snapshot ngắn hạn trước maintenance/upgrade.
- Replication cho continuity nếu yêu cầu availability cao.
- Independent backup theo lịch với retention và khóa xóa tách biệt.
- Restore environment định kỳ để kiểm chứng.

Không để cả ba lớp dùng chung một credential admin hoặc chung một bucket/volume chỉ đổi folder. Phân tách account, role, key, network và approval phù hợp.

## 11. Quy tắc bảo vệ bản backup độc lập

Thiết kế backup domain với:
- Tài khoản/role backup riêng, không có quyền quản trị Nexus.
- Tách người tạo backup khỏi người được phép xóa/expire backup.
- Immutable retention/object lock hoặc offline copy nếu backend và policy hỗ trợ.
- Versioning và delete protection; kiểm behavior thực tế khi object được overwrite/delete.
- Encryption at rest/in transit và key recovery được diễn tập.
- Backup catalog/manifest lưu ở vị trí khác.
- Alert khi backup bị xóa, retention thay đổi hoặc job không chạy.
- Network egress/access hạn chế từ Nexus production sang vault.
- Review access định kỳ và MFA/approval cho thao tác phá hủy.

Immutable/object lock không phải checkbox chung cho mọi storage backend. Xác minh mode, retention behavior, API compatibility với backup software và cách legal hold/privileged deletion hoạt động. Nếu không hỗ trợ, dùng offline copy hoặc control khác được phê duyệt.

### 11.1. 3-2-1 như một điểm khởi đầu

Một cách lập kế hoạch phổ biến:
- Có nhiều bản sao dữ liệu.
- Dùng ít nhất hai loại storage hoặc failure domain khác nhau.
- Có ít nhất một bản sao tách vị trí/offline/immutable theo threat model.

Con số cụ thể cần theo policy tổ chức. Quan trọng là kiểm tra các bản copy không cùng bị xóa bởi một credential, một lỗi automation hoặc một sự cố site.

## 12. Quy trình backup vận hành

Một runbook backup cho Nexus nên:
1. Xác nhận Nexus version/edition, database architecture và blob backend.
2. Kiểm tra health, disk headroom, task đang chạy và maintenance window.
3. Chọn procedure backup được hỗ trợ cho version/DB/blob store.
4. Đồng bộ recovery point của metadata và blob content.
5. Backup config/reference cần thiết và version information.
6. Tạo manifest gồm backup ID, thời gian, version, source, database/blob set, checksum và encryption key reference (không lưu secret).
7. Copy sang independent backup destination.
8. Xác minh object/file size, checksum hoặc integrity check.
9. Kiểm retention/immutability và quyền truy cập.
10. Ghi kết quả vào catalog và gửi alert nếu bất kỳ phần nào thất bại.

Ví dụ manifest khái niệm:

```yaml
backup_id: nexus-prod-2026-11-30T020000Z
nexus_version: "<recorded-version>"
database:
  backup_id: "<database-backup-reference>"
blob_stores:
  - name: default
    backup_id: "<blob-backup-reference>"
recovery_point: "2026-11-30T02:00:00Z"
integrity:
  manifest_sha256: "<computed-value>"
destination: "independent-backup-vault"
restore_test: "pending"
```

Manifest trên là ví dụ do tổ chức thiết kế, không phải schema Nexus chuẩn. Chỉ đánh dấu backup hoàn chỉnh khi tất cả thành phần bắt buộc đã thành công và recovery point tương thích.

## 13. Quy trình restore và thứ tự phục hồi

Restore phải thực hiện trong môi trường recovery được kiểm soát, tránh ghi đè production hoặc tạo hai Nexus instance cùng ghi vào một storage.

Quy trình tổng quát:
1. Declare incident và chọn recovery point theo RPO.
2. Cấp host/network/storage/database phù hợp với Nexus version.
3. Chọn đúng bộ backup metadata và blob store cùng recovery point.
4. Khôi phục database theo procedure của engine/version.
5. Khôi phục/attach blob store theo procedure backend.
6. Khôi phục application configuration và secret references.
7. Xác minh quyền file/storage/network và database connectivity.
8. Khởi động Nexus theo thứ tự tài liệu yêu cầu.
9. Kiểm application health, repository listing và task state.
10. Download artifact đại diện và so digest với release manifest.
11. Kiểm Maven/npm/NuGet/Docker/Raw client theo endpoint.
12. Chuyển traffic khi approver xác nhận và ghi recovery event.

Thứ tự chính xác giữa database, blob store và application phụ thuộc quy trình restore được hỗ trợ. Danh sách này là checklist điều phối, không phải chỉ dẫn thay thế tài liệu recovery của Nexus version cụ thể.

### 13.1. Kiểm tra sau restore

Kiểm tra tối thiểu:
- Nexus khởi động và health ổn định.
- Database không báo recovery/consistency error.
- Blob store mounted/accessible và đủ dung lượng.
- Repository configuration và group membership đúng.
- Role/realm/service account hoạt động.
- Artifact mẫu tải được qua consumer endpoint.
- Checksum/digest khớp manifest độc lập.
- CI read/publish thử ở repository test đúng scope.
- Task scheduler và monitoring hoạt động.
- Không có duplicate writer hoặc endpoint cũ tiếp tục nhận traffic.

Một dashboard xanh không thay thế kiểm chứng byte artifact. Chọn mẫu theo format và kích thước, gồm artifact gần nhất và artifact lịch sử cần giữ.

## 14. Diễn tập restore và bằng chứng

Backup chỉ được xem là đáng tin sau khi restore test. Lập lịch diễn tập:
- Restore một artifact đơn lẻ từ backup nếu quy trình cho phép.
- Restore toàn bộ Nexus vào môi trường cô lập.
- Test failover sang replica/site khác.
- Test phục hồi sau xóa nhầm.
- Test lấy bản trước khi có corruption hoặc retention event.
- Test quyền truy cập backup vault và key recovery khi người quản trị nguồn không khả dụng.

Ghi lại:
- Backup ID và recovery point.
- Nexus/DB/blob backend versions.
- RPO thực tế và RTO thực tế.
- Các bước thủ công và thời gian chờ.
- Lỗi gặp phải và correction.
- Artifact digest trước/sau restore.
- Approver và người tham gia.
- Bài học và ngày diễn tập tiếp theo.

Không chỉ thử restore file vào cùng máy đang chạy; môi trường isolated giúp phát hiện dependency ẩn vào source account, DNS, secrets, license hoặc network.

## 15. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Snapshot restore nhưng Nexus không mở repository | Database/blob snapshot không cùng recovery point | Kiểm consistency và procedure phối hợp |
| Replica đã chuyển nhưng artifact mới nhất thiếu | Asynchronous lag | Xác định lag tại thời điểm failover và RPO thực |
| Xóa nhầm bị replicate | Replication truyền delete | Dùng version/backup recovery point trước thao tác |
| Backup job xanh nhưng restore lỗi | Chưa test hoặc thiếu config/key/blob | Kiểm manifest và diễn tập end-to-end |
| Metadata có nhưng download 404/500 | Blob content thiếu hoặc sai recovery point | Đối chiếu DB/blob set và digest |
| Blob bytes có nhưng component không hiện | Metadata backup không tương ứng | Restore bộ đồng bộ, không tạo DB bằng tay |
| Backup bị xóa cùng production | Cùng account/credential/control plane | Tách vault identity, immutable/offline copy |
| Object lock không bảo vệ object | Chưa bật đúng mode/retention hoặc role vẫn bypass | Kiểm backend semantics và thử delete |
| Restore chậm vượt RTO | Kích thước data/throughput thấp, thiếu automation | Benchmark restore và chuẩn bị capacity trước |
| Không giải mã được backup | Key/certificate không sẵn hoặc mất quyền | Kiểm key escrow/recovery và quyền |
| Version Nexus khác môi trường restore | Compatibility không được xác nhận | Dùng version/upgrade path được hỗ trợ |
| Backup database và blob hoàn thành lệch giờ | Quy trình không tạo recovery point chung | Phối hợp backup theo hướng dẫn sản phẩm |

### 15.1. Runbook khi nghi bản sao không nhất quán

1. Không chuyển traffic sang bản phục hồi.
2. Ghi backup/snapshot/replication ID và timestamp.
3. Kiểm Nexus, database và blob backend version.
4. Đối chiếu recovery point của database và từng blob store.
5. Khôi phục vào môi trường cô lập để đánh giá.
6. Kiểm DB integrity/health bằng công cụ được hỗ trợ.
7. Kiểm artifact mẫu và checksum từ release manifest độc lập.
8. Chọn recovery point nhất quán khác nếu cần.
9. Không sửa database/blob trực tiếp để làm khớp dữ liệu.
10. Chỉ failover khi technical owner và incident commander xác nhận.

## 16. Chính sách giữ và kiểm soát truy cập

Retention backup cần khác retention artifact trong Nexus. Cleanup policy của repository không được xóa backup vault; lifecycle của object store backup cần được quản lý độc lập.

Ví dụ tier minh họa:
- Snapshot hạ tầng: ngắn hạn để rollback maintenance.
- Replica: giữ current state/lag theo HA design.
- Backup độc lập: daily/weekly/monthly recovery points theo RPO, RTO, legal và cost policy.
- Long-term archive: release/evidence cần giữ lâu theo contract/compliance.

Phân tách role:
- Backup operator: tạo backup, không tự xóa bản immutable.
- Backup custodian: quản retention/delete theo approval.
- Restore operator: đọc và restore vào recovery environment.
- Nexus admin: quản application; không mặc định có quyền xóa backup vault.
- Security/auditor: xem audit evidence theo scope.

Kiểm tra định kỳ quyền delete, retention override, key disable và khả năng đăng nhập bằng identity break-glass. Bảo vệ backup manifest/catalog như một tài sản quan trọng.

## 17. Checklist nghiệm thu

- [ ] Đã lập sơ đồ database, blob store, config, proxy và storage dependencies.
- [ ] Snapshot, replication và backup được phân biệt rõ theo mục tiêu/failure domain.
- [ ] Snapshot có consistency model được ghi rõ (crash/application/coordinated).
- [ ] Database và blob store có recovery point tương thích.
- [ ] Replication lag và delete/corruption propagation được theo dõi.
- [ ] Có backup độc lập ở account/site/control plane tách biệt phù hợp.
- [ ] Backup vault có retention, access separation và deletion protection/immutability khi hỗ trợ.
- [ ] Encryption key và credential recovery có owner/runbook.
- [ ] Backup manifest ghi version, recovery point, thành phần và integrity.
- [ ] Backup status không chỉ dựa trên exit code của job.
- [ ] Có restore test định kỳ vào môi trường cô lập.
- [ ] Restore kiểm Nexus, DB, blob, config, identity và sample artifact checksum.
- [ ] RPO/RTO được đo qua diễn tập, không chỉ đặt trên giấy.
- [ ] Có quy trình failover và rollback DNS/traffic.
- [ ] Alert cho backup failure, stale backup, replication lag và retention change.
- [ ] Có runbook xóa nhầm, corruption, ransomware và site outage.

## 18. Kết luận

Snapshot hạ tầng, replication và backup độc lập phục vụ ba nhu cầu khác nhau. Snapshot hỗ trợ rollback nhanh nhưng thường nằm trong failure domain của nguồn; replication cải thiện availability nhưng có thể nhân bản xóa nhầm hoặc dữ liệu bị mã hóa; backup độc lập giữ recovery point lịch sử trong một miền quản trị tách biệt và cần được kiểm chứng bằng restore.

Với Nexus Repository, database metadata và blob content phải khớp cùng recovery point, đồng thời cần bảo vệ cấu hình và các phụ thuộc như identity, certificate, secret reference và storage key. Hãy đặt RPO/RTO theo yêu cầu thực tế, phân tách quyền backup, giữ manifest/integrity evidence và diễn tập phục hồi end-to-end. Chỉ khi restore thực sự khởi động được Nexus và tải ra artifact có digest đúng, tổ chức mới có bằng chứng rằng chiến lược bảo vệ dữ liệu hoạt động.

