# Phối hợp khôi phục từ bản sao lưu theo mục tiêu RPO và RTO

Khôi phục từ bản sao lưu không đơn giản là tìm file backup gần nhất rồi chạy restore. Một bản backup có thể được tạo sau khi dữ liệu đã hỏng, thiếu WAL cần thiết để replay, dùng khóa mã hóa không còn truy cập được, hoặc chứa trạng thái nhất quán ở database nhưng không đồng bộ với event, object storage và các dịch vụ phụ thuộc. Restore xong database cũng chưa có nghĩa người dùng đã quay lại làm việc: ứng dụng có thể chưa tương thích schema, giao dịch sau recovery point chưa được đối soát, CDC còn backlog và cache vẫn hiển thị dữ liệu cũ.

Bài thuộc chương **Sự cố dữ liệu** của module **DEVOPS_INCIDENT_MANAGEMENT**. Mục tiêu là giúp đội ứng cứu điều phối quá trình khôi phục có kiểm soát: xác định tác động và nguồn dữ liệu chuẩn, chọn recovery point phù hợp, đánh giá RPO/RTO, kiểm tra khả năng dùng được của backup chain, dựng môi trường khôi phục cô lập, bảo vệ ghi mới, restore và replay theo kế hoạch, xác minh tính đúng đắn nghiệp vụ, chuyển traffic theo từng bước, truyền thông và bàn giao phần việc tồn dư.

> **Nguyên tắc trung tâm:** Khôi phục thành công khi **dịch vụ phục vụ lại đúng nghiệp vụ với dữ liệu đủ tin cậy**, trong phạm vi RPO/RTO đã được phê duyệt. File backup tồn tại, lệnh restore kết thúc hoặc database mở cổng kết nối chỉ là các mốc kỹ thuật trung gian. Luôn tách **điểm khôi phục**, **tính toàn vẹn dữ liệu**, **quyền ghi**, **khả năng phục vụ** và **xác minh người dùng**.

Các mức SEV, thời gian, tên hệ thống và ví dụ trong bài là minh họa huấn luyện, không phải SLA, lệnh restore hoặc chính sách có hiệu lực. Cú pháp backup/PITR khác nhau theo database engine, version và nhà cung cấp. Mọi restore, failover, replay, thay đổi routing, ghi bù hoặc xử lý dữ liệu phải theo runbook đã được thử nghiệm, đúng thẩm quyền và có decision log. Bài dùng một số ví dụ PostgreSQL chỉ để quan sát trạng thái đọc; không đưa lệnh ghi đè production.

## 1. Phân biệt backup, snapshot, replica và nguồn phục hồi

### 1.1. Những cơ chế này không thay thế lẫn nhau

| Cơ chế | Mục đích | Điểm mạnh | Giới hạn cần biết |
|---|---|---|---|
| **Full backup** | Chụp toàn bộ phạm vi dữ liệu theo định nghĩa công cụ | Có thể làm điểm nền độc lập | Lớn, tốn thời gian và dung lượng; cần kiểm tra consistency và khả năng restore |
| **Incremental backup** | Lưu thay đổi kể từ backup gần nhất theo chuỗi | Tiết kiệm thời gian tạo và dung lượng | Cần đủ chuỗi/phụ thuộc; thiếu một mắt xích có thể không restore được |
| **Differential backup** | Lưu thay đổi kể từ full backup nền | Restore thường cần full + differential gần nhất | Có thể lớn dần; semantics tùy công cụ |
| **Snapshot volume/storage** | Ghi nhận trạng thái volume tại một thời điểm | Có thể tạo nhanh, hỗ trợ clone/restore | Crash-consistent khác application-consistent; phụ thuộc storage và quiesce |
| **WAL/binlog/archive + PITR** | Phục hồi tới một điểm theo thời gian/transaction log | Có thể giảm khoảng mất dữ liệu giữa các backup | Cần base backup đúng, log liên tục, timeline và target point chính xác |
| **Logical dump/export** | Xuất schema và dữ liệu theo đối tượng | Có thể phục hồi chọn bảng/schema, di chuyển phiên bản | Có thể không giữ đủ metadata, permission, sequence, trigger hoặc transaction consistency |
| **Read replica** | Phục vụ đọc hoặc dự phòng vận hành | Có thể chuyển vai trò nhanh | Lỗi logic/xóa nhầm có thể được replicate; replica không tự là backup độc lập |
| **Event log / ledger độc lập** | Lưu ý định nghiệp vụ hoặc sự kiện để tái dựng | Hỗ trợ reconciliation/replay | Không nhất thiết tái tạo được mọi trạng thái DB hoặc side effect |

Một replica đồng bộ vẫn có thể nhân bản **DELETE sai, UPDATE sai hoặc ransomware-encrypted data**. Một snapshot tốt vẫn có thể không có WAL sau snapshot. Một logical dump có thể khôi phục bảng nhưng thiếu sequence state hoặc external objects. Hãy xác định **mục tiêu bảo vệ** trước khi chọn nguồn phục hồi.

### 1.2. Xác định hệ thống nào phải phục hồi cùng nhau

Một hành trình nghiệp vụ có thể dùng database giao dịch, object storage chứa file/hồ sơ, queue/event log/outbox, search index/materialized view, cache/session store, identity/secrets/certificate/key management, schema registry/metadata/config và dịch vụ đối tác/payment provider.

Nếu database được restore về 10:00 nhưng object storage đã nhận file tới 10:15, phải xác định file nào có metadata, file nào mồ côi và cách xử lý. Nếu database trở về trước một event đã phát sang đối tác, có thể cần đối soát side effect. **Recovery point phải được xem ở cấp hành trình và dependency**, không chỉ một database.

### 1.3. Backup không đồng nghĩa với nguồn đúng

Nguồn được chọn cần có bằng chứng về:

- Thời điểm và consistency point;
- Trạng thái trước khi corruption hoặc thao tác phá hủy bắt đầu;
- Phạm vi database/tenant/region;
- Chuỗi backup/WAL/transaction log đầy đủ;
- Khóa mã hóa và quyền giải mã;
- Schema/engine version tương thích;
- Kết quả restore test gần nhất;
- Độ tin cậy của audit/manifest/checksum.

Nếu không xác định được backup nào là known-good, ghi **recovery source unknown** và chuyển cấp cho DBA/data owner. Không mặc định bản gần nhất là bản tốt nhất.

## 2. Hiểu RPO và RTO như cam kết nghiệp vụ

### 2.1. RPO — mất dữ liệu tối đa chấp nhận được

**Recovery Point Objective (RPO)** là khoảng dữ liệu theo thời gian mà tổ chức chấp nhận có thể mất trong một kịch bản gián đoạn, theo chính sách và hợp đồng dịch vụ.

Ví dụ RPO 15 phút nghĩa là kế hoạch phục hồi được thiết kế để giới hạn điểm dữ liệu phục hồi cách thời điểm sự cố không quá 15 phút, trong phạm vi và điều kiện đã định nghĩa. Nó **không có nghĩa chắc chắn mọi giao dịch trong 15 phút đều có thể tái tạo**, cũng không cho phép bỏ qua giao dịch tiền hoặc dữ liệu pháp lý.

Cần phân biệt:

- **Target RPO:** mục tiêu được thiết kế/phê duyệt.
- **Achieved recovery point:** mốc dữ liệu thực tế khôi phục được.
- **Observed data-loss window:** khoảng giữa sự kiện cuối được xác nhận trên nguồn khôi phục và thời điểm cần dữ liệu, theo semantics phù hợp.
- **Uncertain transactions:** giao dịch client timeout hoặc ACK chưa rõ trạng thái, chưa thể phân loại mất/được giữ.
- **Business data loss:** các ý định nghiệp vụ hoặc bản ghi thực sự thiếu/sai sau reconciliation.

Không quy đổi replication lag hoặc backup interval thành RPO đạt được nếu chưa kiểm tra commit semantics, WAL coverage và nguồn dữ liệu.

### 2.2. RTO — thời gian khôi phục dịch vụ

**Recovery Time Objective (RTO)** là thời gian mục tiêu đưa dịch vụ về mức hoạt động đã định nghĩa sau gián đoạn. Phải ghi rõ **đồng hồ bắt đầu ở đâu và dừng khi nào**. Một định nghĩa thực dụng thường tính từ lúc dịch vụ mất khả năng đáp ứng đến khi các hành trình ưu tiên phục hồi và được xác minh theo tiêu chí.

RTO không nên dừng tại file restore kết thúc, database process khởi động, health endpoint trả 200, DNS đổi sang endpoint mới hoặc một query thử thành công. RTO cần tính cả **validation, routing/cutover, kiểm soát ghi, xử lý queue/backlog và xác nhận user journey**, theo phạm vi dịch vụ đã cam kết.

### 2.3. RPO và RTO là hai trục khác nhau

| Tình huống | RPO | RTO |
|---|---|---|
| Backup hàng giờ, restore mất 20 phút | Có thể mất gần một giờ dữ liệu nếu không có log liên tục | Có thể đạt 20 phút nếu các bước còn lại sẵn sàng |
| Backup thường xuyên nhưng khóa giải mã không truy cập được | Recovery point có thể tốt trên giấy | RTO tăng mạnh vì không thể giải mã/restore |
| Replica nhanh nhưng đã replicate dữ liệu bị xóa nhầm | Lag thấp nhưng recovery point có thể không còn known-good | Cần tìm backup trước lỗi và phục hồi/reconcile |
| Restore xong nhưng CDC và đối tác chưa được đối soát | Database có thể đạt recovery point | Dịch vụ end-to-end chưa đạt RTO nếu phụ thuộc đó nằm trong scope |

Không hy sinh correctness để tuyên bố đạt RTO, và không gọi một bản restore “đủ RPO” khi giao dịch đã ACK chưa được kiểm chứng.

## 3. Tính RPO/RTO thực tế từ timeline

### 3.1. Ví dụ tính khoảng RPO

Giả sử sự cố cần khôi phục tại 14:30 ICT. Sau kiểm tra, backup và WAL chain cho phép phục hồi nhất quán tới 14:22 ICT.

```text
incident_reference_time = 14:30
latest_verified_recovery_point = 14:22

observed_recovery_point_gap = 14:30 - 14:22
                             = 8 minutes

target_RPO = 15 minutes

=> 8 minutes is within the target by time,
   provided the recovery point is valid and required commits are accounted for.
```

Đây mới là **khoảng cách theo thời gian**. Cần kiểm tra giao dịch quan trọng đã ACK trước 14:22 có hiện diện; clock skew, transaction commit time và semantics PITR có thể làm phép trừ timestamp không đủ. Nếu một thanh toán đã ACK lúc 14:20 nhưng không xuất hiện trên bản phục hồi, sự cố correctness vẫn tồn tại dù con số 8 phút nằm trong target.

### 3.2. RPO không chỉ là tần suất backup

Một hệ thống backup mỗi 24 giờ nhưng archive WAL liên tục có thể phục hồi gần thời điểm sự cố nếu base backup hợp lệ, WAL/archive đầy đủ liên tục, timeline và target point được chọn đúng, key/catalog/config và công cụ còn dùng được.

Ngược lại backup mỗi 5 phút nhưng không restore được do chain hỏng không có RPO hữu dụng. **RPO thực tế phụ thuộc khả năng phục hồi đã kiểm chứng**, không chỉ lịch chạy.

### 3.3. Phân rã critical path RTO

```mermaid
flowchart LR
    A["Detect / declare"] --> B["Decide recovery point"]
    B --> C["Provision target"]
    C --> D["Restore base + incrementals"]
    D --> E["Replay WAL / logs"]
    E --> F["Technical validation"]
    F --> G["Business reconciliation"]
    G --> H["Approve cutover"]
    H --> I["Route traffic / resume"]
    I --> J["Verify user journeys"]
```

Một số bước có thể chạy song song (ví dụ chuẩn bị hạ tầng, khôi phục secrets, thông báo khách hàng), nhưng các bước phụ thuộc như replay trước validation không thể tùy tiện đảo thứ tự.

RTO nên bao gồm phát hiện/declare và tập hợp đúng owner; quyết định recovery source/point; cấp hạ tầng, dung lượng, network và key; restore base + chuỗi incremental/differential; replay log tới recovery target; khởi động và kiểm tra schema/permissions/index; reconcile transaction, object, queue và downstream; phê duyệt cutover và cập nhật route; theo dõi sau khôi phục, xử lý backlog; thông báo và bàn giao phần tồn dư theo định nghĩa dịch vụ.

### 3.4. Không ước lượng RTO chỉ bằng tốc độ truyền file

Một backup 4 TB có thể transfer trong 40 phút ở băng thông lý thuyết, nhưng restore còn có giải mã, giải nén, ghi random I/O, replay WAL, build index, warm cache, kiểm tra dữ liệu và chuyển traffic. Hãy dùng **thời gian diễn tập đo được** theo loại volume/dataset và workload, cộng khoảng dự phòng được tổ chức phê duyệt.

## 4. Chọn recovery point: mới nhất không phải lúc nào cũng đúng nhất

### 4.1. Xác định thời điểm dữ liệu bắt đầu sai

Cần dựng timeline gồm last known-good transaction, thời điểm đầu tiên có lỗi/ghi sai/xóa nhầm, thời điểm phát hiện, thời điểm containment/freeze, các lần backup/snapshot, WAL/archive hoặc binlog/transaction log coverage, event/CDC và external side effects, các thao tác sửa chữa thử đã thực hiện.

Nếu corruption bắt đầu 09:10 nhưng phát hiện 11:00, backup 10:30 là **mới hơn nhưng đã chứa dữ liệu hỏng**. Recovery point phù hợp có thể phải nằm trước 09:10, sau đó tái dựng các giao dịch hợp lệ sau mốc đó.

### 4.2. Recovery point decision matrix

| Nguồn | Dùng khi | Rủi ro/câu hỏi |
|---|---|---|
| Backup gần nhất trước sự cố | Hư hỏng mới xảy ra và backup known-good | Khoảng mất dữ liệu từ backup tới incident |
| PITR tới ngay trước transaction lỗi | Có log liên tục và thời điểm lỗi xác định | Target point/transaction boundary có chính xác? |
| Snapshot volume | Có consistency guarantee và ứng dụng đã quiesce hoặc crash-consistent được chấp nhận | Nhiều volume có cùng điểm chụp không? |
| Replica/standby | Cần phục vụ nhanh và replica chưa replicate lỗi logic | Có đủ commit đã ACK? Nó có thật sự độc lập không? |
| Backup + event/ledger replay | Cần dựng lại các giao dịch hợp lệ sau recovery point | Event đầy đủ, thứ tự và idempotency có đáng tin? |
| Selective restore/repair | Chỉ một bảng/tenant/object bị ảnh hưởng và có thể cô lập | Quan hệ FK, sequence, transaction và downstream có đồng bộ? |

### 4.3. Chọn mốc trước lỗi nhưng giữ giao dịch hợp lệ

Ví dụ: 09:00 backup nền hoàn tất; 09:00–10:10 WAL liên tục; 10:11 script xóa nhầm một tập customer; 10:12–10:40 các giao dịch hợp lệ khác tiếp tục; 10:40 incident được declare.

Có thể restore tới 10:10:59 (nếu PITR hỗ trợ và mốc được xác minh), sau đó **đối soát/replay có kiểm soát** những giao dịch hợp lệ 10:11–10:40 từ event log hoặc nguồn độc lập. Không thể đơn giản replay toàn bộ WAL sau 10:10 nếu WAL cũng chứa lệnh xóa sai.

### 4.4. Ghi rõ bất định

Nếu không biết chính xác transaction gây lỗi, chọn một recovery point bảo thủ hơn có thể giảm rủi ro giữ dữ liệu sai nhưng làm tăng lượng giao dịch cần phục hồi. IC và data owner phải ghi mốc được chọn và lý do; mốc lỗi sớm nhất/muộn nhất có căn cứ; các transaction có thể bị loại; những nguồn khác có thể tái dựng; RPO mục tiêu và achieved RPO dự kiến; người chấp nhận trade-off theo policy.

Không chọn mốc chỉ để con số RPO “đẹp”.

## 5. Kiểm tra backup chain trước khi restore

### 5.1. Manifest và dependency

Với full/incremental/differential, xác minh:

- Backup ID, loại backup và thời điểm bắt đầu/kết thúc;
- Parent/base backup và toàn bộ mắt xích cần thiết;
- Database/schema/cluster identity, version và extension;
- Snapshot consistency marker hoặc checkpoint;
- WAL/binlog/transaction-log range và không có gap;
- Compression/encryption format và công cụ giải mã;
- Checksum/hash và kết quả verify;
- Catalog/metadata, roles, grants, sequence, config;
- Backup completion status và log cảnh báo;
- Retention/immutability và khả năng đọc từ kho backup.

**Một file tồn tại không chứng minh backup hợp lệ.** Manifest có thể báo complete nhưng restore test mới cho biết chuỗi có dùng được và database khởi động được hay không.

### 5.2. Kiểm tra tính liên tục của log

PITR cần base backup và log cần thiết từ điểm nền tới target. Cần xác minh WAL/binlog segment đã được archive đầy đủ; timeline/branch đúng; không có gap hoặc segment hỏng; archive location và credential còn truy cập; target time/transaction ID được diễn giải đúng; clock/timezone và timestamp semantics; log retention chưa bị xóa theo policy trước khi restore xong.

Nếu thiếu một segment quan trọng, đừng giả định có thể nhảy qua gap. DBA cần xác định điểm cuối phục hồi hợp lệ và tác động RPO.

### 5.3. Khóa mã hóa và quyền truy cập là dependency của backup

Một backup mã hóa nhưng không có key/permission hợp lệ **không phải recovery source khả dụng**. Kiểm tra KMS/HSM key còn active và đúng version; quyền giải mã được cấp cho recovery identity; secret/certificate/credentials có thể truy cập trong môi trường DR; quy trình break-glass và audit; key rotation/retention có giữ version cũ cần thiết; người phê duyệt quyền truy cập và cách thu hồi sau incident.

Không ghi key, password, token hoặc đường dẫn bí mật vào incident record phổ biến rộng.

### 5.4. Immutability và bảo vệ bản tốt

Khi nghi ransomware hoặc thao tác phá hủy, xác định backup có immutable/WORM hoặc retention lock không; bảo vệ quyền quản trị backup tách biệt với production; kiểm tra backup có bị xóa/sửa trong cùng cửa sổ tấn công; lưu log truy cập, manifest và checksum; không kết nối bản restore với mạng/credential production trước khi kiểm tra an toàn theo policy.

Nếu backup bị nghi xâm phạm, cần Security/Privacy và backup platform owner tham gia.

## 6. Restore test: backup chỉ đáng tin khi đã thử khôi phục

### 6.1. Những cấp kiểm thử

| Cấp | Kiểm tra | Điều chứng minh |
|---|---|---|
| **Manifest/checksum** | Metadata, file completeness, checksum | Backup artifact không có lỗi phát hiện được ở bước này |
| **Restore smoke test** | Dựng DB cô lập, mở được database | Chuỗi restore cơ bản hoạt động |
| **Technical validation** | Schema, extensions, indexes, constraints, permissions, recovery state | DB có cấu trúc có thể phục vụ |
| **Data validation** | Counts, keys, checksums, invariants và transaction set | Dữ liệu đạt tiêu chí được định nghĩa |
| **Application validation** | App version tương thích, read/write synthetic journey | Hệ thống thực sự dùng được |
| **DR exercise** | Toàn bộ đội, quyền, thông báo, routing, dependency, thời gian | Tổ chức có thể thực hiện RPO/RTO trong điều kiện gần thực tế |

Một test chỉ kiểm tra checksum **không chứng minh application restore thành công**. Một test khởi động DB **không chứng minh dữ liệu đầy đủ**.

### 6.2. Diễn tập phải đo thời gian thật

Ghi lại thời gian tìm backup và xác định recovery point; thời gian xin quyền/key và provision target; thời gian restore/replay theo kích thước; thời gian validation và reconciliation; thời gian cutover và user journey; thời gian phát hiện các lỗi không dự kiến; điểm nghẽn do người, quyền, tài liệu hoặc phụ thuộc.

Sau mỗi diễn tập, cập nhật capacity model, RPO/RTO achieved và runbook. Không lấy benchmark của môi trường nhỏ hơn làm cam kết production.

## 7. Phối hợp freeze ghi và bảo vệ nguồn dữ liệu hiện tại

### 7.1. Vì sao phải quản lý write path?

Trong khi restore một bản cũ, production có thể vẫn nhận giao dịch mới. Nếu không có kế hoạch, người dùng tiếp tục ghi vào database lỗi; restore target chứa dữ liệu đến 10:00 trong khi source hiện có dữ liệu đến 10:30; cutover làm mất những ghi hợp lệ 10:00–10:30; client retry sau timeout tạo duplicate; worker/CDC tiếp tục phát event dựa trên nhánh cũ; hai database cùng có quyền ghi sau chuyển traffic.

Trước khi cutover cần quyết định **freeze writes, queue writes bền vững, degraded mode hoặc dual-system reconciliation** theo thiết kế và policy.

### 7.2. Freeze và fencing không giống nhau

- **Freeze admission:** không nhận giao dịch mới ở API/ingress.
- **Quiesce/drain:** cho transaction đang chạy hoàn tất hoặc về checkpoint an toàn.
- **Fence writer:** ngăn writer cũ tiếp tục commit ở lớp dữ liệu được bảo vệ.
- **Queue durable writes:** giữ ý định giao dịch bền vững để xử lý sau, nếu semantics được thiết kế.
- **Read-only mode:** cho phép một số đọc nhưng không nhận ghi, cần thông báo stale/freshness.

Tắt scheduler hoặc đổi feature flag không đảm bảo mọi worker, cron, session và connection cũ đã ngừng ghi. Cần xác minh transaction in-flight, lease/epoch và đường bypass.

### 7.3. Bảo toàn nguồn bị sự cố

Trước khi ghi đè, reinitialize hoặc restore, lưu snapshot/volume state hiện tại nếu có thể và được phép; giữ WAL/transaction logs, audit và replication metadata; lưu transaction IDs và request IDs trong cửa sổ nghi ngờ; bảo vệ bản sao/backup tốt; ghi lại cấu hình/role/endpoint và timeline; không xóa nguồn cũ trước khi data owner xác nhận không còn giá trị điều tra/khôi phục.

Nguồn bị sự cố có thể chứa giao dịch hợp lệ sau recovery point; đừng loại bỏ khả năng trích xuất chúng.

## 8. Restore trong môi trường cô lập trước khi cutover

### 8.1. Tại sao không restore đè production ngay?

Restore đè có thể ghi mất dữ liệu hợp lệ sau recovery point; ghi đè bản chứng cứ cần điều tra; làm ứng dụng kết nối vào database đang replay/chưa validate; kích hoạt job/CDC trên dữ liệu chưa hoàn chỉnh; tạo hai writer nếu source cũ vẫn nhận traffic; khiến rollback lần hai khó hơn.

Ưu tiên dựng **recovery target cô lập** với network, identity, secrets và routing kiểm soát được. Nếu tổ chức có quy trình restore tại chỗ đặc biệt, phải tuân theo runbook và các cổng bảo vệ tương đương.

### 8.2. Các thành phần cần chuẩn bị

- Compute/storage capacity phù hợp kích thước và tốc độ I/O;
- Database engine/version/extensions và config tương thích;
- KMS/key access, credentials, certificate và RBAC;
- Network path tới backup archive/WAL và dependencies cần thiết;
- Backup catalog, manifest và recovery target;
- Monitoring/audit có thể quan sát nhưng không lộ dữ liệu;
- Không route production clients vào target trước khi được duyệt;
- Kế hoạch giữ target nếu validation thất bại và dọn dẹp theo policy.

### 8.3. Restore chain theo thứ tự logic

1. Xác nhận backup source và manifest.
2. Provision target có isolation.
3. Restore full/base backup.
4. Áp dụng incremental/differential chain đúng thứ tự.
5. Replay WAL/binlog/transaction log tới recovery target đã chọn.
6. Đưa DB vào trạng thái recovery hoàn tất theo công cụ.
7. Xác minh engine/schema/extensions/permissions.
8. Chạy technical và business validation.
9. Ghi achieved recovery point và RPO.
10. Chỉ sau phê duyệt mới cho phép ứng dụng kết nối/cutover.

Thứ tự và semantics chi tiết phụ thuộc engine. Không sử dụng một lệnh restore chung cho mọi DB.

## 9. PostgreSQL: quan sát trạng thái archive và recovery

Các ví dụ chỉ dùng SELECT/hàm đọc trạng thái, cần phiên bản và quyền phù hợp. Một số dịch vụ managed giới hạn view hoặc thay đổi cột. Chúng là **snapshot**, không phải bằng chứng backup có thể restore hoàn chỉnh.

### 9.1. Tình trạng WAL archiver trên primary

```sql
SELECT
    archived_count,
    last_archived_wal,
    last_archived_time,
    failed_count,
    last_failed_wal,
    last_failed_time,
    stats_reset
FROM pg_stat_archiver;
```

Cần xem **delta giữa hai mốc**, log archive và danh sách WAL thực sự có trong kho. Bộ đếm lỗi tích lũy lớn không chứng minh archiver đang lỗi ngay lúc này; last_archived_time cũ có thể bình thường khi không có WAL mới.

### 9.2. Node đang ở recovery hay đã promote?

```sql
SELECT
    pg_is_in_recovery() AS is_in_recovery,
    pg_last_wal_receive_lsn() AS last_received_lsn,
    pg_last_wal_replay_lsn() AS last_replayed_lsn,
    pg_last_xact_replay_timestamp() AS last_replayed_commit_time;
```

Kết quả chỉ mô tả **node/kết nối hiện tại**. pg_is_in_recovery() = false không chứng minh node là writer duy nhất trong toàn topology. Sau restore hoặc promote, phải kiểm tra control plane, fencing, routing và data contract.

### 9.3. Xem replication state khi node đang primary

```sql
SELECT
    application_name,
    state,
    sync_state,
    sent_lsn,
    flush_lsn,
    replay_lsn,
    replay_lag
FROM pg_stat_replication
ORDER BY application_name;
```

Một standby không xuất hiện có thể đã mất kết nối; replay_lag có thể NULL. Không suy tất cả replica đã bắt kịp hoặc tất cả commit đã được bảo vệ chỉ từ bảng này.

### 9.4. Những gì cần xác minh ngoài SQL

- Backup catalog và WAL archive có đủ chuỗi;
- Target time/timeline có hợp lệ;
- Key/permission giải mã;
- Kết quả restore test;
- Checksum/page validation theo công cụ;
- Transaction IDs và business invariants;
- User journey và downstream.

Không ép database production chạy query nặng hoặc restore test trên nguồn đang lỗi chỉ để lấy bằng chứng.

## 10. Xác minh dữ liệu sau restore: kỹ thuật trước, nghiệp vụ sau

### 10.1. Technical validation

Tùy engine và chính sách, DBA có thể kiểm tra database khởi động đúng version và recovery state; schema/catalog/extensions/roles/grants; tablespace, index validity, constraint state; page/checksum hoặc công cụ integrity phù hợp; sequence/identity state và foreign keys; WAL replay kết thúc đúng target; replication/CDC được cấu hình lại có kiểm soát; không có lỗi I/O, archive hoặc permission mới; backup mới sau recovery được tạo theo kế hoạch.

Một DB mở được không chứng minh mọi bảng, index hoặc quyền truy cập đều đúng.

### 10.2. Business validation

| Miền | Ví dụ bất biến cần kiểm tra |
|---|---|
| Đơn hàng | Tổng trạng thái theo vòng đời hợp lệ; không có đơn trùng ngoài quy tắc |
| Thanh toán | Payment intent, ledger entry, capture/refund và số dư khớp |
| Tồn kho | Reservation, allocation, shipment và on-hand không âm ngoài policy |
| Tài khoản | Số dư, bút toán, quyền sở hữu và tenant isolation |
| Hồ sơ/tệp | Metadata trỏ tới object tồn tại, hash/size đúng |
| Event/CDC | Event ID/sequence đủ, không skip/duplicate ngoài semantics |
| Báo cáo | Cutoff và freshness phù hợp, số liệu đối chiếu nguồn giao dịch |

COUNT bằng nhau không đảm bảo tập key giống nhau; checksum khác nhau có thể do serialization/ordering khác; cần cùng snapshot, chuẩn hóa và phạm vi.

### 10.3. Xác định dữ liệu bị ảnh hưởng và chưa biết

Phân loại:

- **Verified good:** được đối chiếu theo nguồn và tiêu chí xác định;
- **Confirmed bad:** có bằng chứng sai/mất/trùng;
- **Potentially affected:** nằm trong cửa sổ hoặc phạm vi có thể bị ảnh hưởng;
- **Unknown:** không đủ audit/telemetry để kết luận;
- **Reconstructed:** được dựng lại từ event/ledger/đối tác và đã xác minh.

Không gọi phần chưa kiểm tra là verified good. Ghi rõ coverage: số tenant, bảng, partition, entity, thời gian và nguồn chứng cứ.

### 10.4. Validation phải bao gồm app và user journey

Ứng dụng đúng version có thể đọc/ghi schema đã restore; read/write path đúng endpoint và role; login/authorization và tenant isolation; synthetic transaction được thiết kế sẵn, có cleanup/đối soát theo policy; retry/idempotency và side effects; cache/index/search và các consumer; latency, error rate và capacity trong điều kiện tải phù hợp.

Không thực hiện synthetic write tùy tiện trên dữ liệu production; dùng cơ chế kiểm tra đã được phê duyệt.

## 11. Replay và phục hồi giao dịch sau recovery point

### 11.1. Những giao dịch nào cần xử lý?

Nếu restore tới 10:00 trong khi incident được declare lúc 10:30, các giao dịch 10:00–10:30 có thể gồm: đã commit ở DB cũ nhưng không có trong backup/PITR target; client timeout, chưa rõ commit; đã gửi tới đối tác nhưng metadata nội bộ chưa commit; event đã publish nhưng consumer chưa xử lý; request bị từ chối trước commit; giao dịch hợp lệ đã được lưu trong event log hoặc ledger độc lập; giao dịch sai do nguyên nhân incident và **không được replay**.

Cần phân loại từng nhóm theo **transaction ID, idempotency key, event ID, timestamp và business semantics**.

### 11.2. Replay không phải chạy lại toàn bộ request log

Trước khi replay:

1. Chỉ định source of truth và recovery target.
2. Chọn allowlist transaction/event IDs có thể tái dựng.
3. Loại trừ hoặc quarantine thao tác sai đã xác nhận.
4. Kiểm tra thứ tự và phụ thuộc giữa các event.
5. Xác nhận idempotency/deduplication.
6. Chạy dry-run hoặc thử trên target cô lập.
7. Kiểm tra business invariants và side effects.
8. Phê duyệt, chạy theo batch có giới hạn và ghi audit.
9. Đối soát kết quả sau replay.

Một event cũ có thể ghi đè trạng thái mới nếu thiếu version guard. Không dùng last-write-wins làm quy tắc merge mặc định cho giao dịch tài chính hoặc trạng thái có quan hệ nhân quả.

### 11.3. Đối soát external side effects

Database restore không thể tự hoàn tác payment đã capture/refund ở đối tác, email/SMS đã gửi, file đã upload hoặc xóa, lệnh giao nhận đã gửi, quyền truy cập đã cấp, webhook đã phát.

Cần phối hợp owner và đối tác theo policy, dùng transaction reference/idempotency, và phân biệt **reversal**, **compensation** và **replay**. Mỗi hành động bù trừ là một quyết định nghiệp vụ có audit, không phải thao tác kỹ thuật tự động.

## 12. Cutover: chuyển người dùng sang recovery target

### 12.1. Trước khi mở traffic

Recovery target đã qua technical và business validation; một writer hợp lệ, nguồn cũ đã freeze/fence theo thiết kế; DNS/proxy/connection pools/worker endpoints được cập nhật có kiểm soát; secrets, credentials và roles phù hợp; CDC/replication/backup pipeline được khởi tạo lại theo kế hoạch; queue và backlog có retention/capacity; retry policy không tạo duplicate; có canary và trigger dừng mở rộng; IC/approver cấp phép cutover và communications chuẩn bị thông báo.

### 12.2. Mở theo giai đoạn

1. Kiểm tra nội bộ từ môi trường recovery.
2. Canary một nhóm người dùng/tenant/route theo policy.
3. Xác minh write commit, read-after-write và business invariants.
4. Mở rộng từng nhóm, theo dõi latency, error, storage, replication và queue.
5. Tăng tải có kiểm soát tới mức vận hành dự kiến.
6. Xử lý backlog theo thứ tự và giới hạn concurrency.
7. Giữ nguồn cũ cách ly đến khi data owner cho phép xử lý tiếp.

Không chuyển tất cả traffic chỉ vì một canary trả 200; cần kiểm tra **cả correctness và durability**.

### 12.3. Điều kiện dừng cutover

Ghi sai/mất/trùng xuất hiện; storage hoặc I/O error quay lại; target không giữ được commit theo semantics; replication/CDC backlog tăng ngoài giới hạn; app version không tương thích; payment/partner side effects chưa đối soát; telemetry mất freshness hoặc coverage; writer cũ còn khả năng commit.

Khi trigger xuất hiện, dùng hành động đã chuẩn bị: ngừng mở rộng, giữ degraded mode, fence, quay lại route đã được chứng minh hoặc escalate. Không tự động restore lần nữa mà không xem xét dữ liệu phát sinh kể từ cutover.

## 13. Phân biệt phục hồi toàn phần, chọn lọc và dựng lại

| Phương án | Phù hợp khi | Rủi ro |
|---|---|---|
| **Full restore** | Phạm vi lớn, toàn DB/volume không đáng tin | Mất mọi ghi sau recovery point nếu không replay/reconcile |
| **PITR** | Cần trở về trước một thời điểm lỗi và log liên tục | Sai target time, thiếu WAL, timeline không đúng |
| **Selective/table restore** | Một bảng/tenant/object bị ảnh hưởng, có thể cô lập | FK/sequence/trigger/relations và dữ liệu mới bị ghi đè |
| **Logical export/import** | Di chuyển hoặc khôi phục đối tượng có phạm vi | Có thể thiếu metadata/permission/sequence hoặc transaction atomicity |
| **Rebuild projection/index** | Search/cache/read model sai, source chuẩn còn tốt | Tải lớn, backlog, freshness và ordering |
| **Event/ledger reconstruction** | Có event source độc lập, đầy đủ và idempotent | Event có thể thiếu hoặc không chứa toàn bộ trạng thái |

Không chọn phương án theo tốc độ thao tác đơn lẻ. Cần xem **blast radius, RPO, tính toàn vẹn, quan hệ dữ liệu, downtime và khả năng kiểm chứng**.

## 14. Incident Command và phân vai trong backup recovery

### 14.1. Vai trò

| Vai trò | Trách nhiệm |
|---|---|
| **Incident Commander (IC)** | Severity/priority, quyết định recovery workstream, nhịp cập nhật, quyền phê duyệt trong phạm vi và stakeholder |
| **Recovery Lead / DBA** | Chọn recovery point, kiểm tra backup chain, restore/replay, engine state và technical validation |
| **Backup/Storage Owner** | Catalog, retention, immutable storage, volume, capacity, checksum và restore tooling |
| **Security/Key Owner** | KMS/HSM, quyền giải mã, isolation, incident security và audit |
| **Application Owner** | Compatibility, routing, feature flags, connection pools và user journey |
| **Data/Business Owner** | Source of truth, RPO acceptance, invariants, transaction reconciliation và compensation |
| **Infrastructure/Network Owner** | Recovery environment, DNS/proxy/network, capacity và isolation |
| **Communications Lead/Scribe** | Timeline, quyết định, thông báo, unknowns và handoff |

IC không tự chọn recovery point chỉ vì DBA đề xuất. Data/business owner cần xác nhận semantics và tác động; Security/Key owner tham gia khi có rủi ro truy cập hoặc backup bị xâm phạm.

### 14.2. Ma trận quyết định minh họa

| Quyết định | Chủ trì đề xuất | Người cần phê duyệt theo policy |
|---|---|---|
| Chọn recovery point và RPO trade-off | DBA + Data Owner | IC/Business Owner/approver được chỉ định |
| Dựng target cô lập | Recovery/Infrastructure Lead | Owner môi trường và Security khi cần |
| Giải mã backup/restore key | Security/Key Owner | Người được ủy quyền theo quy trình key access |
| Freeze/fence writer | App/DB/Platform Lead | Người có quyền emergency/incident |
| Restore/PITR trên target | DBA/Recovery Lead | Change/recovery approver theo policy |
| Replay giao dịch hoặc sửa dữ liệu | Data Owner + Application Lead | Business/Finance/Security theo loại dữ liệu |
| Cutover traffic | Technical Lead | IC và approver dịch vụ |
| Đóng incident/chuyển monitoring | IC | Theo tiêu chí resolution của tổ chức |

Một người có thể kiêm vai trò trong incident nhỏ, nhưng quyết định, thực thi và xác minh phải truy vết được.

### 14.3. Decision log tối thiểu

Ghi rõ recovery source, backup ID, chain và target point; RPO target, achieved point và phần bất định; RTO start/stop definitions, elapsed time và critical path; phạm vi ảnh hưởng, confirmed/potential/unknown; writer freeze/fencing và transaction in-flight; ai phê duyệt, ai thực hiện, ai xác minh; kết quả technical/business validation; transaction replay/compensation IDs; cutover/canary state, trigger dừng và owner tồn dư.

## 15. Tám tình huống phối hợp recovery

### Tình huống A — Xóa nhầm dữ liệu, backup mới nhất chứa dữ liệu đã xóa

**Quan sát:** Bảng customer bị xóa nhầm lúc 10:11; backup lúc 10:30 đã chứa trạng thái thiếu. WAL/archive có thể liên tục từ backup 09:00.

**Quyết định:** Tìm recovery point ngay trước transaction lỗi, restore target cô lập và kiểm tra WAL chain; không dùng backup 10:30 chỉ vì mới hơn.

**Đối soát:** Các giao dịch hợp lệ sau 10:11 được xác định theo event/ledger và replay có kiểm soát; kiểm tra FK, audit và downstream.

**Khôi phục:** Chứng minh customer set đúng, giao dịch hợp lệ không mất/trùng và RPO achieved được ghi.

### Tình huống B — Backup full có nhưng thiếu incremental segment

**Quan sát:** Restore test phát hiện một incremental trong chain không đọc được hoặc thiếu manifest.

**Quyết định:** Không tiếp tục tuyên bố backup chain dùng được; tìm chain khác hoặc recovery point cũ hơn có đầy đủ dependency, escalate backup owner.

**Đối soát:** So checksum, WAL coverage và transaction range của nguồn thay thế.

**Khôi phục:** Restore test hoàn tất trên target cô lập, RPO thực được tính lại; hành động khắc phục backup pipeline có owner.

### Tình huống C — PITR log có gap

**Quan sát:** Base backup hợp lệ nhưng archive WAL thiếu một segment giữa base và thời điểm mong muốn.

**Quyết định:** DBA xác định điểm cuối phục hồi hợp lệ trước gap hoặc nguồn log khác; không nhảy qua segment và gọi đó là PITR hoàn chỉnh.

**Đối soát:** Xác định giao dịch nằm sau điểm khôi phục, nguồn event/ledger có thể tái dựng và RPO trade-off.

**Khôi phục:** Candidate mở được, transaction set được phân loại và business owner chấp thuận phần thiếu.

### Tình huống D — Backup mã hóa nhưng key version không truy cập

**Quan sát:** File và manifest còn nguyên, nhưng recovery identity không giải mã được do key version đã bị thu hồi/không cấp quyền.

**Quyết định:** Security/Key owner xác minh KMS/HSM, quyền break-glass và audit; không copy key qua kênh chat hoặc tắt mã hóa.

**Đối soát:** Khôi phục quyền giải mã đúng quy trình và thử restore trong môi trường cách ly.

**Khôi phục:** Key access được xác minh, quyền khẩn được thu hồi theo policy và backup restore test thành công.

### Tình huống E — Restore DB thành công nhưng object storage lệch

**Quan sát:** DB metadata phục hồi tới 10:00, object storage chứa file đến 10:20; một số metadata tham chiếu object không còn hoặc object chưa có record.

**Quyết định:** Data owner và storage owner dựng inventory hai phía; không xóa object mồ côi hoặc tạo metadata tự động thiếu kiểm tra.

**Đối soát:** Phân loại orphan objects, missing objects và uploads đang pending theo ID/hash/version.

**Khôi phục:** File/metadata khớp data contract, người dùng tải/xem được đúng object và retention được bảo toàn.

### Tình huống F — Client timeout, restore bỏ mất giao dịch đã commit

**Quan sát:** Request payment timeout trước incident; recovery point nằm trước giao dịch đó, nhưng đối tác có thể đã capture.

**Quyết định:** Giữ tập uncertain transactions, đối soát payment intent/partner reference trước khi replay hoặc charge lại.

**Đối soát:** Chọn capture/reversal/reconciliation theo quy trình nghiệp vụ, idempotency và approval.

**Khôi phục:** Ledger nội bộ, đối tác và trạng thái người dùng khớp; không có charge trùng.

### Tình huống G — RTO sắp vượt vì restore chậm hơn diễn tập

**Quan sát:** Restore 6 TB chậm do throughput volume thấp, trong khi RTO mục tiêu còn 40 phút.

**Quyết định:** IC cập nhật dự báo, ưu tiên các hành trình/phạm vi theo policy, cân nhắc phương án phục vụ degraded nếu đã thiết kế; không bỏ validation để đạt giờ.

**Đối soát:** Theo dõi critical path, capacity, replay và mức độ dữ liệu được xác minh.

**Khôi phục:** Dịch vụ đạt tiêu chí được định nghĩa hoặc thông báo rõ RTO miss; remediation capacity/runbook có owner.

### Tình huống H — Restore target chạy nhưng CDC replay tạo duplicate

**Quan sát:** Sau cutover, consumer đọc lại event đã xử lý trước recovery point, tạo duplicate projection hoặc side effect.

**Quyết định:** Cô lập consumer/route liên quan theo quyền, giữ offset/DLQ và xác định checkpoint tương thích với restored DB.

**Đối soát:** Rebuild projection hoặc replay có idempotency/version guard; đối tác side effect được kiểm tra.

**Khôi phục:** Event set đúng, không còn duplicate, downstream freshness và user journey đạt.

## 16. Truyền thông khi RPO/RTO chưa chắc chắn

### 16.1. Phân biệt mục tiêu và kết quả

| Câu dễ gây hiểu nhầm | Cách diễn đạt có căn cứ |
|---|---|
| “RPO là 15 phút nên chỉ mất 15 phút” | “Mục tiêu RPO là 15 phút; recovery point hiện xác minh được ở 14:22, đang đối soát giao dịch đã ACK trong cửa sổ còn lại” |
| “Backup gần nhất nên dữ liệu an toàn” | “Backup mới nhất có sẵn; đang kiểm tra nó có trước thời điểm corruption và chain có thể restore không” |
| “Restore xong” khi database vừa start | “Database đã khởi động trên target cô lập; validation nghiệp vụ và cutover chưa hoàn tất” |
| “RTO đạt” khi health check xanh | “Health check kỹ thuật thành công; RTO end-to-end được xác nhận sau khi các hành trình ưu tiên phục hồi” |
| “Không mất dữ liệu vì có replica” | “Replica là một nguồn ứng viên; đang kiểm tra lag, commit semantics và khả năng replicate lỗi logic” |
| “Đã replay hết queue” | “Consumer checkpoint đã tiến; đang xác minh completeness, ordering và duplicate theo event IDs” |

### 16.2. Mẫu cập nhật nội bộ

> **14:45 ICT — INC-BACKUP-RECOVERY-EXAMPLE — Đang phục hồi**
>
> **Đã xác nhận:** Database production bị ảnh hưởng bởi thao tác xóa nhầm bắt đầu khoảng 10:11. Recovery target đang được dựng từ backup nền và log được kiểm tra tới 10:10:59.
>
> **RPO:** Mục tiêu theo policy là 15 phút; achieved recovery point tạm xác định trước transaction lỗi. Các giao dịch hợp lệ sau mốc này đang được đối soát, chưa tuyên bố không mất dữ liệu.
>
> **RTO:** Đồng hồ phục hồi end-to-end vẫn chạy; database restore chưa phải mốc dịch vụ hoàn tất.
>
> **Hành động:** DBA hoàn tất technical validation; data owner xác định transaction replay; app owner kiểm tra compatibility; IC giữ cutover gate.
>
> **Cập nhật tiếp:** Sau business invariants, transaction reconciliation và phê duyệt mở traffic.

### 16.3. Thông báo người dùng

Nêu chức năng bị ảnh hưởng, dữ liệu nào có thể chưa cập nhật hoặc cần xác minh, hướng dẫn retry đã được nghiệp vụ phê duyệt, mốc cập nhật tiếp và kênh hỗ trợ. Không công bố recovery point nội bộ hoặc hứa RPO/RTO nếu chưa có bằng chứng. Với dữ liệu tài chính, cá nhân, bảo mật hoặc nghĩa vụ pháp lý, thông điệp phải qua owner tương ứng.

## 17. Hồ sơ runbook và mã giả điều phối

### 17.1. YAML incident record minh họa

Đây là mẫu đào tạo, không phải schema production:

```yaml
incident_id: INC-BACKUP-RECOVERY-EXAMPLE
module: DEVOPS_INCIDENT_MANAGEMENT
state: recovering

impact:
  affected_journey: customer_orders
  affected_regions: [region-a]
  first_known_bad_at: "10:11 ICT"
  incident_reference_time: "10:30 ICT"
  data_integrity_status: suspect
  peak_severity: "Theo policy"

objectives:
  target_rpo: "15 minutes"
  target_rto: "Theo SLO đã phê duyệt"
  achieved_recovery_point: "10:10:59 ICT, pending validation"
  actual_rpo: unknown
  rto_started_at: "Thời điểm dịch vụ bị gián đoạn theo policy"
  rto_stopped_at: pending

backup_source:
  backup_id: "backup-full-0900"
  backup_type: full
  manifest_verified: true
  checksum_verified: true
  encryption_key_access: verified
  incremental_chain: "Không áp dụng trong ví dụ"
  wal_archive_continuity: under_review
  restore_test_reference: "Evidence ID"
  source_known_good: pending

recovery:
  target_environment: isolated-recovery-db
  restore_state: in_progress
  wal_replay_target: "Trước transaction gây lỗi"
  old_writer_fenced: pending
  production_cutover_authorized: false
  acknowledged_transactions: under_reconciliation
  external_side_effects: under_review

roles:
  incident_commander: ic-oncall
  recovery_lead: dba-oncall
  backup_owner: backup-platform
  data_owner: orders-data-owner
  application_owner: orders-oncall
  security_key_owner: security-oncall

validation:
  technical_integrity: pending
  business_invariants: pending
  transaction_reconciliation: pending
  cdc_and_downstream: pending
  user_journey: pending
  cutover_approval: not_granted
```

Trường unknown, pending, not_granted phải được giữ đúng ý nghĩa. Không điền false/0 khi thiếu bằng chứng. Hồ sơ thực cần timestamp tuyệt đối có timezone, ID evidence, quyền truy cập và phê duyệt.

### 17.2. Mã giả recovery gates

```text
impact = assess_user_data_and_business_harm()
source = identify_known_good_backup_and_log_chain()
recovery_point = select_point_before_first_bad_change()

verify_manifest_checksum_encryption_and_log_continuity(source)
verify_rpo_tradeoff_and_authorized_decision(recovery_point)

freeze_or_fence_writers_under_approved_policy()
preserve_current_source_logs_and_uncertain_transactions()

target = provision_isolated_recovery_environment()
restore_base_and_incremental_chain(target, source)
replay_logs_to_approved_recovery_point(target, recovery_point)

if technical_validation_passes(target):
    reconcile_business_data_and_external_side_effects(target)
else:
    keep_target_isolated()
    escalate_recovery_source_or_integrity_problem()

if business_validation_and_user_journeys_pass(target):
    obtain_cutover_approval()
    route_canary_traffic()
    verify_single_writer_and_end_to_end_correctness()
else:
    do_not_open_general_traffic()

record_achieved_rpo_actual_rto_unknowns_and_residual_owners()
```

Mã giả không chứa lệnh restore thực thi, không tự cấp quyền và không thay thế công cụ backup/DB runbook.

## 18. Cổng xác nhận phục hồi

### 18.1. Tám cổng cần kiểm tra

| Cổng | Bằng chứng cần có | Không đủ |
|---|---|---|
| **G1 — Recovery source** | Backup known-good, manifest/checksum, chain và key access hợp lệ | File backup tồn tại |
| **G2 — Recovery point/RPO** | Target point hợp lệ, WAL/log liên tục, transaction ACK được phân loại | Lịch backup hoặc lag metric đơn lẻ |
| **G3 — Technical restore** | DB khởi động, schema/roles/index/constraints và integrity checks đạt | Process Running |
| **G4 — Business correctness** | Invariants, entity sets, transaction IDs, object references đúng | COUNT bằng nhau |
| **G5 — External effects** | Payment/partner/file/event side effects được reconcile | Database row đã restore |
| **G6 — Writer authority** | Một writer hợp lệ, nguồn cũ freeze/fenced, client routes đúng | DNS đổi hoặc health check xanh |
| **G7 — RTO/user journey** | Hành trình ưu tiên hoàn tất và được đo theo định nghĩa RTO | Restore command kết thúc |
| **G8 — Stability/handoff** | Replication, CDC, backlog, backup mới, capacity và residual work có owner | Một synthetic request thành công |

### 18.2. Khi nào chuyển monitoring hoặc đóng incident?

- Chuyển **monitoring** khi tác động chính đã được khống chế và dịch vụ qua các kiểm tra tối thiểu, nhưng còn theo dõi ổn định/backlog theo policy.
- Chỉ **resolved** khi các recovery gates bắt buộc đạt hoặc residual risk được chấp thuận và bàn giao chính thức.
- Ghi **achieved RPO** và **actual RTO** riêng với target.
- Giữ **peak severity** trong lịch sử nếu policy yêu cầu.
- Ghi rõ giao dịch/tenant/object chưa xác minh, owner, hạn và trigger tái escalation.

### 18.3. Trigger tái escalation

Backup chain/checksum/key access có lỗi; restore target có corruption hoặc recovery replay dừng sớm; giao dịch đã ACK không có trên target; RPO vượt mục tiêu hoặc không thể xác định; storage/volume tiếp tục lỗi sau restore; client retry tạo duplicate; CDC/queue/object store không nhất quán; writer cũ vẫn nhận commit; RTO có nguy cơ miss và chưa có kế hoạch degraded mode được duyệt.

## 19. Diễn tập và postmortem không đổ lỗi

### 19.1. Sáu bài tabletop

**Bài tập A — Backup mới nhất chứa dữ liệu hỏng.** Nhóm phải tìm thời điểm first bad transaction, chọn PITR target và xác định giao dịch hợp lệ sau mốc cần replay.

**Bài tập B — WAL archive thiếu một segment.** Full backup còn nhưng PITR không thể tới thời điểm mong muốn. Nhóm xác định recovery point khả thi, RPO thực và thông điệp cho business.

**Bài tập C — Restore target chạy nhưng chưa có key.** Nhóm kiểm tra KMS/HSM access, quyền khẩn và audit, không truyền secret qua chat.

**Bài tập D — Database restored nhưng payment partner đã capture.** Nhóm xây reconciliation theo payment intent/partner reference, xử lý uncertain commit và tránh charge trùng.

**Bài tập E — RTO gần vượt vì I/O restore chậm.** Nhóm tính critical path, chọn hành trình ưu tiên hoặc degraded mode theo policy, không bỏ validation để đạt giờ.

**Bài tập F — CDC replay gây duplicate sau cutover.** Nhóm kiểm tra checkpoint, idempotency, DLQ và downstream side effects trước khi mở rộng traffic.

Đánh giá theo **recovery point reasoning, RPO/RTO, bảo toàn dữ liệu, thẩm quyền, validation, truyền thông và quyết định khi không đủ bằng chứng**.

### 19.2. Câu hỏi postmortem

- Vì sao backup chain không được restore test gần đây?
- Backup catalog có manifest, checksum, encryption key và WAL continuity không?
- RPO có đo theo **commit được xác nhận** hay chỉ theo lịch backup?
- RTO có tính validation, reconciliation, cutover và backlog không?
- Có snapshot đồng bộ cho các volume/service phụ thuộc không?
- Có xác định được first bad transaction và known-good recovery point?
- Quy trình freeze/fence writer và uncertain commit có rõ không?
- Restore target có đủ capacity, network, secret, key và quyền?
- Các transaction sau recovery point có nguồn event/ledger để tái dựng?
- Có idempotency/side-effect reconciliation cho payment, object và partner?
- Người dùng có được thông báo đúng về dữ liệu chưa xác minh?
- Ai sở hữu phần dữ liệu unknown/residual sau khi incident chuyển monitoring?

Đầu ra nên là cải tiến có **owner, hạn và tiêu chí nghiệm thu**: backup restore drill, WAL archive alert, immutable backup, key recovery rehearsal, RPO/RTO dashboard, isolated recovery environment, business validation scripts, uncertain-commit reconciliation, runbook và tabletop định kỳ. Mục tiêu là cải thiện điều kiện hệ thống, không quy lỗi cho cá nhân khi quy trình hoặc quyền chưa được thiết kế đủ.

## 20. Checklist phối hợp khôi phục từ backup theo RPO/RTO

- [ ] Đã xác định **user impact, dữ liệu, tenant/vùng, first bad time và nguồn chuẩn**.
- [ ] Đã phân biệt **backup, snapshot, replica, PITR, logical export và event log**.
- [ ] RPO/RTO target có **định nghĩa start/stop và phạm vi nghiệp vụ** rõ.
- [ ] Đã xác minh **backup manifest, checksum, chain, log continuity, version và key access**.
- [ ] Đã chọn recovery point **trước dữ liệu sai**, không mặc định backup mới nhất là tốt nhất.
- [ ] Đã phân loại transaction **đã ACK, uncertain, failed, external side effect và cần replay**.
- [ ] Đã tính achieved recovery point và RPO thực dự kiến, không chỉ dùng backup interval.
- [ ] Đã tính RTO critical path gồm provision, restore, replay, validation, cutover và user journey.
- [ ] Đã bảo vệ nguồn hiện tại, WAL/audit, backup tốt và transaction evidence.
- [ ] Write path đã được **freeze/quiesce/fence** theo quyền, xác minh in-flight và writer cũ.
- [ ] Recovery target được dựng **cô lập** và không nhận traffic trước khi qua gates.
- [ ] Restore full/incremental/log đúng chain và recovery target; lỗi chain được chuyển cấp.
- [ ] Technical validation gồm schema, permissions, indexes, constraints, integrity và engine state.
- [ ] Business validation gồm key/version, invariants, transaction, object và tenant correctness.
- [ ] External side effects được đối soát với payment/partner/file/event owners.
- [ ] Replay có allowlist, ordering, idempotency, dry-run và phê duyệt; không chạy lại mọi request log.
- [ ] Cutover có single-writer, route, canary, stop triggers và approver.
- [ ] Sau cutover đã xác minh user journey, RPO achieved, actual RTO, CDC/replication và backlog.
- [ ] Truyền thông phân biệt **target với achieved**, known-good với unknown và lần cập nhật tiếp.
- [ ] Residual work có owner/hạn/trigger tái escalation; postmortem và restore drill có lịch.

**Ghi nhớ:** Backup chỉ là một nguồn ứng viên cho đến khi **chain, log, key và restore test** chứng minh có thể dùng. RPO đo khoảng dữ liệu có thể mất; RTO đo thời gian khôi phục dịch vụ theo tiêu chí đã định nghĩa. Chọn recovery point trước lỗi, bảo vệ nguồn hiện tại, restore trên target cô lập, đối soát giao dịch và side effects, rồi chỉ cutover khi **dữ liệu đúng, một writer hợp lệ và người dùng hoàn thành được hành trình**.
