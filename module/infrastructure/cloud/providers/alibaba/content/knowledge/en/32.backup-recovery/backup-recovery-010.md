# Quản lý retention, chi phí backup và bằng chứng khôi phục

> **Chương:** Sao lưu và khôi phục  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Bối cảnh:** Vận hành ứng dụng trên Alibaba Cloud sử dụng tài khoản/RAM, VPC, ECS, OSS, ApsaraDB RDS, container và dịch vụ liên quan; thiết kế hạ tầng an toàn, mở rộng, có giám sát, kiểm soát chi phí và khả năng phục hồi.

## 1. Mục tiêu học tập

Kết thúc bài học, người học có thể:

1. Phân biệt **lịch sao lưu (backup schedule)**, **retention**, **recovery point**, **immutable backup**, **archive tier** và **thời điểm phục hồi có thể dùng được**.
2. Xác định **RPO, RTO**, mức độ ưu tiên phục hồi và nghĩa vụ lưu giữ theo từng loại dữ liệu.
3. Thiết kế retention theo ngày/tuần/tháng, bảo đảm tồn tại các điểm khôi phục cần thiết mà không tích lũy vô hạn.
4. Giải thích cách tính phí đối với **Cloud Backup vault**, **ECS snapshot**, **RDS backup**, **OSS versioning/lifecycle** và **bản sao liên region**.
5. Thiết lập giám sát backup job, đánh giá trạng thái `Completed` so với `Partially Completed`, và cảnh báo khi không có bản sao hợp lệ.
6. Xây dựng **restore drill** an toàn, có xác minh nội dung dữ liệu, quyền truy cập, tính nhất quán và thời gian phục hồi.
7. Thu thập **bằng chứng khôi phục** phục vụ vận hành, audit và cải tiến runbook mà không làm lộ dữ liệu khách hàng.
8. Rà soát bản backup sau khi xóa hoặc giải phóng tài nguyên để tránh phí ẩn và mất khả năng phục hồi.

**Tình huống xuyên suốt:** Shop bán hàng viết Spring Boot, chạy trên ECS/ACK sau ALB; đơn hàng trong ApsaraDB RDS MySQL, ảnh đính kèm trong OSS, tài liệu vận hành trên NAS, log trong SLS. Một lỗi triển khai hoặc thao tác nhầm có thể làm mất đơn hàng, ảnh giao hàng và cấu hình. Nhóm cần biết **giữ backup bao lâu**, **hóa đơn đến từ đâu** và **bằng chứng nào chứng minh vẫn khôi phục được checkout**.

## 2. Các thuật ngữ phải hiểu trước khi chọn retention

| Khái niệm | Câu hỏi thực tế | Ví dụ |
| --- | --- | --- |
| **Backup job** | Tác vụ có chạy và hoàn tất không? | Backup lúc 01:00, trạng thái Completed |
| **Recovery point** | Có thể phục hồi trạng thái ở mốc nào? | Mốc 01:00 ngày 29/11 |
| **Retention period** | Giữ recovery point hoặc backup set bao lâu? | 30 ngày, tính từ lúc backup hoàn tất theo chính sách |
| **Backup frequency** | Khoảng cách giữa các lần tạo bản sao? | Mỗi 24 giờ |
| **RPO** | Tối đa cho phép mất bao nhiêu dữ liệu tính theo thời gian? | 15 phút giao dịch |
| **RTO** | Tối đa chấp nhận chậm phục vụ lại bao lâu? | 60 phút |
| **Restore drill** | Đã thử khôi phục và kiểm tra ứng dụng chưa? | Khôi phục RDS vào instance test, chạy smoke test |
| **Archive** | Backup nào chuyển sang lớp lưu rẻ hơn, phục hồi chậm hơn? | Bản 90 ngày không phục vụ khôi phục gấp |
| **Immutable backup** | Có bảo vệ bản sao khỏi sửa/xóa trước hạn không? | Backup Lock hoặc OSS WORM khi được hỗ trợ |
| **Recovery evidence** | Có thể chứng minh khôi phục đạt RPO/RTO không? | Job ID, timestamp, test kết quả, người phê duyệt |

**Retention không phải RPO.** Giữ 365 ngày bản sao chỉ được tạo **mỗi tuần** vẫn có thể mất gần một tuần dữ liệu khi sự cố xảy ra ngay trước lần backup kế tiếp.

**Backup job Completed không phải restore test PASS.** Tác vụ có thể sao lưu đúng dữ liệu sai, không kèm cấu hình, chứa corruption đã tồn tại, không giải mã được do thiếu khóa hoặc thiếu thời gian dựng lại ứng dụng.

### 2.1. Ví dụ kết hợp RPO, RTO và retention

| Dữ liệu | RPO giả định | RTO giả định | Retention gợi ý để thiết kế |
| --- | --- | --- | --- |
| RDS đơn hàng | 15 phút | 60 phút | PITR ngắn hạn nếu hỗ trợ; backup ngày và bản dài hạn theo nghĩa vụ |
| Ảnh khách tải lên OSS | 24 giờ hoặc thấp hơn theo nhu cầu | 4 giờ | Versioning + backup theo lịch, giữ theo chính sách |
| Cấu hình triển khai | Mức commit gần nhất | 30 phút | Git + backup repo/cấu hình, secret references |
| NAS tài liệu nội bộ | 24 giờ | 1 ngày | Backup ngày và các bản tháng |
| Log kiểm toán | Theo quy định audit | Theo yêu cầu điều tra | Retention riêng trong SLS/OSS, bảo vệ sửa/xóa |

Tất cả mốc thời gian là **yêu cầu ví dụ**. Phải kiểm chứng tính khả thi theo sản phẩm, edition, region, tốc độ backup/restore, độ lớn dữ liệu và năng lực đội trực.

## 3. Backup khác HA, replication và archive

~~~mermaid
flowchart LR
    A["Ứng dụng shop"] --> DB["RDS primary"]
    A --> OSS["OSS nguồn"]
    DB --> HA["HA replica / failover"]
    DB --> B1["Backup + log/PITR"]
    OSS --> V["Versioning"]
    OSS --> B2["Cloud Backup vault"]
    B1 --> T["Restore drill trong môi trường tách biệt"]
    B2 --> T
    V -. "Khôi phục một phiên bản" .-> T
    HA -. "Khả dụng, không phải lịch sử xóa nhầm" .-> DB
~~~

- **HA / Multi-AZ** giúp tiếp tục phục vụ khi một node hoặc AZ lỗi; xóa nhầm hoặc câu lệnh sai có thể ảnh hưởng cả primary và replica.
- **Replication** sao chép thay đổi, có thể tiếp tục sao chép cả thao tác xóa hoặc corruption. Dùng riêng replication không thay backup lịch sử.
- **Backup** lưu một hoặc nhiều recovery points để tái tạo dữ liệu ở mốc trước đó.
- **Archive** tối ưu lưu lâu và ít đọc, thường đánh đổi bằng độ trễ/tác vụ rehydrate và phí retrieval.
- **Versioning** giữ các phiên bản trước của object, có ích để khôi phục nhầm xóa/ghi đè; nó không mặc định bảo vệ mọi hỏng hóc ở cả tài khoản hoặc mọi region.

Một thiết kế thường kết hợp **HA để giảm downtime**, **backup/PITR để khôi phục dữ liệu theo thời điểm**, **bản sao độc lập/immutable để phòng sự cố diện rộng hoặc tấn công**.

## 4. Kiểm kê đầy đủ các nguồn backup

Trước khi chỉnh retention, lập **backup inventory**. Không chỉ liệt kê tên tác vụ; phải đối chiếu dữ liệu gốc và nơi bản sao được giữ.

| Trường | Phải ghi gì? |
| --- | --- |
| Source ID | RDS instance, ECS disk, OSS bucket, NAS file system, Tablestore table |
| Owner | Người chịu trách nhiệm dữ liệu và người trực |
| Criticality | Phân loại bảo mật/toàn vẹn/khả dụng |
| Source region | Region, AZ, account, VPC |
| Backup mechanism | RDS backup/PITR, ECS snapshot, Cloud Backup, OSS versioning... |
| Backup location | Vault/instance/region, replication destination |
| Schedule | Giờ và tần suất chạy, timezone |
| Retention | Số ngày hoặc bộ quy tắc daily/weekly/monthly, trường hợp ngoại lệ |
| Recovery objective | RPO/RTO, thứ tự khôi phục dịch vụ |
| Restore destination | Môi trường tách biệt, tài nguyên và quota dự kiến |
| Encryption | KMS key/permission, trạng thái mã hóa |
| Last valid point | Recovery point gần nhất hoàn tất và có thể truy cập |
| Last successful drill | Thời điểm, job ID, test kết quả, RPO/RTO đo được |
| Cost center | Tag, resource group, billing owner |
| Legal hold / immutable | Có cấm xóa trước hạn không? Ai phê duyệt? |

**Mẫu inventory** do đội vận hành thiết kế:

~~~yaml
# Hồ sơ kiểm kê nội bộ, không phải cấu hình API Alibaba Cloud.
dataset: "shop-orders-prod"
owner: "commerce-platform"
source:
  service: "ApsaraDB RDS for MySQL"
  region: "<approved-region>"
  instance_id: "<rds-instance-id>"
policy:
  backup: "full + log backup/PITR if supported"
  desired_rpo: "15m"
  desired_rto: "60m"
  retention: "30-day operational + monthly archive where approved"
recovery:
  destination: "isolated recovery VPC"
  last_drill_id: "<restore-drill-id>"
security:
  encrypted: true
  key_owner: "security-platform"
  restore_role: "restricted-recovery-role"
cost:
  owner: "commerce"
  budget_reference: "<budget-id>"
~~~

### 4.1. Những bản sao dễ bỏ sót

- Snapshot **thủ công** của ECS có thể tồn tại sau khi instance/disk bị xóa.
- RDS backup của **instance đã giải phóng** có thể tiếp tục phát sinh phí.
- Backup vault **đã dừng lịch** nhưng còn backup points vẫn tiêu tốn storage.
- OSS có **previous versions**, delete markers, replication destination và archive copies.
- Snapshot phục vụ ECS custom image hoặc launch template có thể vẫn là dependency.
- File export, bản tải về, dữ liệu test từ production và thư mục tạm khi diễn tập restore cũng cần retention và xóa an toàn.

## 5. Thiết kế chính sách retention theo rủi ro và nghĩa vụ lưu giữ

Không đặt 365 ngày chỉ vì đó là giá trị “có vẻ an toàn”. Hỏi theo thứ tự:

1. **Khôi phục vận hành:** cần quay lại bao nhiêu ngày sau khi lỗi được phát hiện?
2. **Phòng mất dữ liệu:** tối đa mất bao nhiêu phút/giờ; cần log backup/PITR hay chỉ backup ngày?
3. **Sự cố an ninh:** cần phiên bản sạch trước thời điểm xâm nhập được phát hiện muộn không?
4. **Pháp lý/hợp đồng:** có quy định giữ tối thiểu, legal hold hoặc nghĩa vụ xóa khi hết mục đích không?
5. **Chi phí/khả dụng:** dữ liệu nào cần phục hồi tức thì, dữ liệu nào chấp nhận đợi archive?
6. **Phụ thuộc:** backup app có đủ để restore RDS, OSS, secret, DNS, network, IAM và schema nhất quán không?

**Retention là quyết định của data owner và người chịu trách nhiệm tuân thủ**, không phải riêng kỹ sư chỉnh ngày trong console.

### 5.1. GFS (Grandfather–Father–Son) như một mô hình học tập

GFS tổ chức nhiều lớp điểm khôi phục có thời hạn khác nhau:

| Lớp | Ví dụ tần suất | Ví dụ giữ | Mục đích |
| --- | --- | --- | --- |
| **Son / Daily** | Mỗi ngày | 14–30 ngày | Khôi phục xóa nhầm/lỗi triển khai gần đây |
| **Father / Weekly** | Bản đại diện mỗi tuần | 8–12 tuần | Sự cố được phát hiện sau vài tuần |
| **Grandfather / Monthly** | Bản đại diện mỗi tháng | 12 tháng | Mốc lịch sử/audit hoặc điều tra dài hơn |
| **Special / Annual** | Mốc năm nếu có nghĩa vụ | Theo chính sách | Lưu hồ sơ lâu dài |

Bảng chỉ là **mẫu kiến trúc**, không phải retention bắt buộc hoặc tính năng áp dụng y hệt cho mọi dịch vụ. Mỗi loại backup có thể sử dụng lịch riêng, special retention hoặc bản sao xuất/lưu được duyệt.

**Không cộng máy móc “30 + 12×7 + 12×30” rồi suy ra đúng số bản sao vật lý.** Các bản full/incremental có khối dữ liệu dùng chung, deduplication, đồng thời chính sách theo tuần/tháng có thể chọn một recovery point chung. Cần đọc số lượng và dung lượng thực ở console.

### 5.2. Mẫu ma trận chính sách

| Nhóm dữ liệu | Retention ngắn hạn | Dài hạn | Điều kiện xóa |
| --- | --- | --- | --- |
| Đơn hàng RDS | RDS backup + log/PITR theo khả năng | Bản lưu dài hơn khi cần | Hết nghĩa vụ, restore drill đạt, có phê duyệt |
| Tệp NAS hoạt động | Cloud Backup theo ngày | Bản tháng có chọn lọc | Không còn tác vụ/pháp lý phụ thuộc |
| ECS system/data disk | Snapshot trước thay đổi + theo lịch | Golden image/snapshot đã test theo nhu cầu | Không còn instance/Auto Scaling/DR phụ thuộc |
| OSS ảnh khách | Versioning + backup thích hợp | Archive nếu ít đọc, đủ điều kiện | Đã kiểm tra previous versions/replica/hold |
| Log SLS | Retention theo điều tra/bảo mật | Export được phê duyệt nếu cần | Theo chính sách và chủ sở hữu |

Lưu dữ liệu “vĩnh viễn” không phải phương án mặc định: tăng chi phí, rủi ro lộ dữ liệu và khó tuân thủ xóa dữ liệu. Ngược lại, một policy xóa quá sớm có thể làm mất điểm phục hồi chưa kịp kiểm thử.

## 6. Cloud Backup: Policy Center, vault và lifecycle

Alibaba Cloud **Cloud Backup** quản lý sao lưu nhiều nguồn như file ECS, NAS, OSS, Tablestore, backup ECS instance và một số hệ thống khác. Các nhóm nguồn, vùng khả dụng và chức năng thay đổi theo **data source/region/policy type**.

Theo tài liệu `Cloud Backup → Backup → Policy Center`, một chính sách thường xác định:

- **Execution Plan:** thời điểm bắt đầu, tần suất và lịch chạy.
- **Lifecycle / Retention Period:** thời gian giữ recovery point, thường tính từ lúc backup hoàn tất.
- **Special Retention:** có thể giữ bản tuần/tháng/năm lâu hơn theo hỗ trợ chính sách.
- **Automatic Archive:** chuyển backup đến archive tier sau số ngày nhất định.
- **Backup Vault / Encryption:** nơi lưu, loại vault, cách mã hóa.
- **Replication Policy:** có sao chép liên region hay không.
- **Data Security:** Backup Lock/Immutable Backup và một số tùy chọn kiểm tra backup point nếu phù hợp.
- **Resource association:** áp chính sách cho những nguồn/tag đúng phạm vi.

**Cần kiểm tra tính khả dụng theo từng nguồn:** không phải mọi backup type đều hỗ trợ permanent retention, archive, special retention hay replication giống nhau. Đặc biệt, tài liệu Policy Center nêu **ECS instance backup không được cấu hình giữ vĩnh viễn**.

### 6.1. Ví dụ chính sách 210 ngày

Một mẫu kiến trúc cho nguồn có hỗ trợ archive:

~~~text
Sao lưu hàng ngày
  │
  ├─ Ngày 0–29: lưu Standard tier để restore nhanh
  │
  ├─ Sau ngày 30: chuyển bản đủ điều kiện sang Archive tier
  │
  └─ Đến ngày 210: hết hạn tổng retention
      (180 ngày lưu trong Archive tier)
~~~

Tài liệu Cloud Backup yêu cầu phần thời gian ở **archive tier ít nhất 60 ngày**; do đó **total retention ≥ days-before-archive + 60 ngày** khi áp dụng tính năng. Với bài toán cần khôi phục trong 30 phút, phải đánh giá cẩn thận việc chuyển **recovery point cuối cùng** sang archive: bước rehydrate có thể làm vượt RTO.

**Một bản archive không đồng nghĩa bản có thể restore ngay.** Cần lập hai mục tiêu riêng: có bản sao lịch sử và có bản sao hot/standard phục vụ ứng cứu nhanh.

### 6.2. Keep At Least One Backup và các giới hạn

Tài liệu Cloud Backup đề cập tùy chọn **Keep At Least One Backup Version** ở nhiều chính sách nhằm tránh không còn recovery point khi các bản cũ hết hạn. Dù vậy, không nên coi một tùy chọn này đủ để đạt mục tiêu RPO: một bản giữ lại có thể quá cũ, thiếu dữ liệu hoặc không restore được.

Theo dõi ít nhất:

- **Tuổi của backup point hợp lệ mới nhất**.
- **Số lượng backup point còn trong khoảng RPO/retention**.
- **Tình trạng run của lịch mới**.
- **Kết quả restore drill** và điểm lỗi lặp lại.

### 6.3. Backup Lock / immutable backup

Cloud Backup hỗ trợ **Backup Lock/Immutable Backup** theo loại nguồn/chính sách/vault. Với vault bảo vệ bất biến, dữ liệu được bảo vệ không thể xóa trước khi hết hạn theo cơ chế đã bật. Một số tính năng **không thể tắt sau khi bật**. Tài liệu cũng lưu ý **ECS instance backup points chỉ được khóa từ chu kỳ backup sau khi bật**, không áp dụng hồi tố cho điểm đã tạo.

Vì vậy trước khi bật:

1. Xác nhận đúng **đối tượng, region, nguồn, quyền và thời hạn**.
2. Xác nhận dữ liệu không bị ràng buộc bởi nghĩa vụ xóa sớm mâu thuẫn.
3. Chọn retention phù hợp; **không thử trên production** khi chưa hiểu tác động bất biến và phí.
4. Có người phê duyệt và lưu bằng chứng cấu hình.
5. Thử restore backup point được khóa trong môi trường độc lập, tránh thay đổi hoặc xóa nguồn.

**Immutable là biện pháp bảo vệ chống xóa/sửa, không xác nhận bản backup không bị corruption trước lúc tạo.** Vẫn cần kiểm tra nội dung sau restore.

## 7. ECS: retention snapshot và những khoản phí cần lưu ý

ECS cloud disk snapshot giúp khôi phục dữ liệu đĩa tại một mốc thời gian. Tài liệu Alibaba Cloud ghi **ECS không tự sao lưu dữ liệu cloud disk chỉ vì instance đang chạy**; cần tạo snapshot theo lịch hoặc bằng dịch vụ phù hợp.

### 7.1. Automatic Snapshot Policy

Trên **ECS Console → Storage & Snapshots → Automatic Snapshot Policies** (đường dẫn có thể thay đổi theo console):

1. Chọn **region** và đúng disk hoặc nhóm disk/instance.
2. Tạo policy với thời điểm/tần suất, retention và các tùy chọn liên vùng nếu cần.
3. Gắn policy vào đĩa hoặc cơ chế liên kết theo tag được hỗ trợ.
4. Kiểm tra lịch tạo snapshot thực tế, trạng thái hoàn tất và điểm khôi phục mới nhất.
5. Xem phí ở **Snapshots → Snapshot Size** hoặc Billing để đánh giá dung lượng thực.
6. Xác minh tác động của tùy chọn **Delete Automatic Snapshots While Releasing Disk**.

**Lưu ý quan trọng:** Khi chỉnh retention của policy, theo tài liệu ECS 09–10/2026, giá trị mới áp dụng cho **snapshot được tạo sau đó**; các snapshot cũ có thể giữ thời gian cũ. Đừng dự đoán phí sẽ giảm ngay sau khi đổi policy 30 ngày thành 7 ngày.

### 7.2. Snapshot không phải lúc nào cũng application-consistent

Snapshot mặc định của cloud disk phản ánh dữ liệu đã ghi xuống disk (**crash-consistent**), không bảo đảm trạng thái transaction trong bộ nhớ hay dữ liệu nhiều disk/DB đồng nhất theo nghiệp vụ.

Đối với RDS hoặc ứng dụng có transaction, cần:

- Sử dụng **backup cơ sở dữ liệu được sản phẩm hỗ trợ** thay cho chỉ snapshot OS disk.
- Với ECS tự chạy DB: xác minh phương pháp quiesce/flush, consistent snapshot group, backup agent và log DB khi thích hợp.
- Khôi phục thử và chạy integrity/transaction checks sau khi dựng lại.
- Không thay đổi production data để “thử restore” nếu có thể restore vào tài nguyên mới.

### 7.3. Phí snapshot

Chi phí ECS snapshot dựa trên **dung lượng snapshot lưu trữ thực**, **loại Standard/Archive**, **thời gian giữ**, **region** và tùy chọn liên region; các bản sau có thể tận dụng dữ liệu khối không thay đổi thay vì lưu lại toàn bộ theo mô hình riêng lẻ.

Cần chú ý:

- Tạo policy không có phí riêng, nhưng snapshot được tạo **có thể bị tính phí lưu trữ**.
- Snapshot copy sang region khác có **phí truyền và dung lượng tại đích**.
- Archive snapshot có thời gian lưu tối thiểu và **early deletion fee** nếu xóa trước hạn; tài liệu ECS 2026 nêu tối thiểu 60 ngày đối với Archive tier.
- Một số gói/SCU có thể bù **phí Standard snapshot storage** trong phạm vi cho phép, không mặc định bù phí replication traffic.
- Manual snapshots có thể vẫn tồn tại sau khi xóa disk; automatic snapshots phụ thuộc tùy chọn xóa cùng disk.

**Không xóa snapshot chỉ vì disk đã giải phóng**: xác minh image, backup, khôi phục và nghĩa vụ giữ trước khi xóa.

## 8. RDS: backup retention, PITR và phí sau khi giải phóng instance

Với **ApsaraDB RDS for MySQL**, tài liệu 2026 cho biết **data backup mặc định bật** và không thể tắt hoàn toàn theo kiểu “không sao lưu gì”. Chính sách thường giữ ít nhất 7 ngày; lịch tự động tối thiểu hai lần/tuần, nhưng giới hạn thực tế tùy engine/edition/storage type. Không áp dụng các số này một cách máy móc cho PostgreSQL, SQL Server, PolarDB hoặc mọi bản RDS khác.

### 8.1. Data backup khác log backup

| Thành phần | Tác dụng | Hạn chế |
| --- | --- | --- |
| **Data/full backup** | Khôi phục về thời điểm có backup set | Không tự cho phép về từng phút nếu thiếu log |
| **Log backup** | Áp dụng bản ghi thay đổi sau full backup khi phục hồi | Cần cấu hình/giữ đủ log và phụ thuộc tính năng |
| **PITR** | Khôi phục đến thời điểm cụ thể trong dải được hỗ trợ | Chỉ khi các điều kiện backup/log/edition đáp ứng |
| **Manual backup** | Mốc bảo vệ trước migration/DDL | Phải kiểm tra retention và ảnh hưởng tài nguyên |
| **Backup của instance đã xóa** | Khôi phục khi instance nguồn không còn | Có chính sách riêng và có thể phát sinh phí |

Theo tài liệu RDS MySQL, nếu **tắt log backup**, không thể giả định khôi phục tới từng phút mà chỉ có thể khôi phục theo điểm data backup có sẵn. Một thay đổi retention data backup/log backup có thể làm mất các mốc cần cho PITR; trước khi chỉnh phải xem **available restoration time range** trên console.

### 8.2. Backup giữ sau khi RDS MySQL bị release

Đây là nguồn **phí bị bỏ quên** thường gặp.

Theo tài liệu chính thức cập nhật 28/10/2026:

- RDS MySQL **cloud-disk instance mua từ 01/02/2024 trở đi** có chính sách backup sau release mặc định **Latest** (giữ bản đã hoàn tất mới nhất) trong phạm vi tính năng hỗ trợ.
- Backup giữ lại được lưu **miễn phí 7 ngày đầu sau release**; từ ngày tiếp theo có phí lưu trữ theo lượng dữ liệu và thời gian.
- Các tùy chọn retention sau release gồm **Latest / All / Do Not Retain**.
- Thay vì chọn một số ngày cố định, cơ chế này có thể giữ lâu cho đến khi người dùng thay đổi chính sách hoặc xóa bản sao.
- Có thể kiểm tra tại **RDS Console → Backups → Backups for Deleted Instances**.
- Có loại instance/edition không hỗ trợ tính năng và **default** khác, chẳng hạn một số local SSD instances.

**Bài học FinOps:** xóa RDS instance **không chắc dừng mọi khoản phí backup**. Trước khi release phải quyết định có giữ bản cuối để rollback/migration không; sau release phải kiểm tra billing và backup inventory.

### 8.3. Phục hồi RDS và bằng chứng cần lấy

Khôi phục một bản data backup hoặc thời điểm PITR thường cần **tạo instance clone/temporary mới** trong quy trình hỗ trợ thay vì ghi đè ngay nguồn. Với RDS MySQL, tài liệu mô tả restore sang instance mới, sau đó kiểm tra tính toàn vẹn dữ liệu.

Một restore drill đạt yêu cầu nên ghi:

- Source instance ID, engine/edition và region.
- Data backup set ID / restore time point được chọn.
- Clone/temporary destination ID và cấu hình kiểm soát truy cập.
- Thời gian từ bắt đầu đến **ứng dụng có thể dùng dữ liệu**.
- Integrity checks: schema, count được ước lượng, checksum hoặc bản ghi kiểm thử đã chuẩn bị.
- Kết quả đăng nhập/checkout mô phỏng, quyền và kết nối.
- Chi phí instance mới, backup/traffic và kế hoạch cleanup sau diễn tập.

Không dùng `RDS restore succeeded` làm bằng chứng duy nhất nếu ứng dụng Spring Boot không khởi động, secret KMS không giải mã được hoặc dữ liệu không đúng tại mốc yêu cầu.

## 9. OSS: versioning, lifecycle, backup và Object Lock

Trong OSS, cần phân biệt **bản hiện hành**, **bản cũ (noncurrent version)**, **delete marker**, **bản backup Cloud Backup** và **replica CRR**.

### 9.1. Versioning giúp gì và tính phí gì?

Khi bucket bật versioning:

- Ghi đè object tạo **phiên bản mới**, bản trước vẫn còn.
- Xóa thông thường có thể tạo **delete marker**, chưa xóa vật lý phiên bản trước.
- Có thể khôi phục một phiên bản bằng cách sao chép version cũ thành current version.
- Các phiên bản current và noncurrent đều có thể **tính phí dung lượng**.
- Xóa **vĩnh viễn một version theo version ID** là hành động khác với đặt delete marker; có thể không phục hồi được.

**Không coi OSS versioning là cơ chế backup độc lập toàn diện.** Nếu cùng account bị chiếm quyền hoặc mọi version bị xóa/khóa chính sách sai, bạn vẫn có thể mất dữ liệu. Có thể kết hợp Cloud Backup OSS, chính sách immutability và replication được thiết kế có chủ đích.

### 9.2. Lifecycle quản lý current/noncurrent

Một bucket versioning cần chính sách riêng cho:

| Đối tượng | Mục tiêu | Hành động cẩn trọng |
| --- | --- | --- |
| Current version | Dữ liệu đang dùng | Không xóa trước thời hạn nghiệp vụ |
| Noncurrent versions | Lịch sử ghi đè/xóa | Chuyển lớp hoặc hết hạn theo chính sách |
| Delete markers | Dấu object bị xóa | Dọn có kiểm soát để không nhầm phục hồi |
| Replicated versions | Bản ở vùng/đích khác | Chính sách độc lập và điều kiện cross-border |
| Legal-hold/WORM object | Bản bị khóa không được xóa sớm | Không cấu hình lifecycle xung đột |

Alibaba Cloud ghi rõ: lifecycle expiration của **current version** trong bucket versioning có thể tạo **delete marker** chứ không xóa toàn bộ lịch sử. Ngược lại, expiration của **noncurrent version** có thể **xóa vĩnh viễn version đó**.

Vì vậy một policy “xóa sau 30 ngày” phải nói rõ **30 ngày của bản hiện hành hay 30 ngày tính từ khi trở thành bản cũ** và tương thích với nhu cầu phục hồi.

### 9.3. WORM retention và Backup Lock khác nhau

OSS có **Bucket-level WORM retention policy (BucketWorm)** giúp chống sửa/xóa object trong thời hạn đã khóa. Theo tài liệu OSS 2026, việc **lock** là quyết định khó hoặc không thể đảo ngược trong thời hạn bảo vệ; phải hiểu tương tác với versioning và lifecycle.

Cloud Backup lại có cơ chế **Backup Lock** gắn với backup vault/backup points theo sản phẩm. Không dùng hai tên này thay thế cho nhau hoặc giả định bảo vệ ở nguồn OSS tự động áp dụng cho vault Cloud Backup.

Chỉ bật WORM khi:
1. Data owner và bộ phận tuân thủ xác nhận nghĩa vụ lưu.
2. Hiểu retention, phạm vi bucket/object, chính sách có thể khóa.
3. Đã tính phí lưu dữ liệu không thể xóa trước hạn.
4. Có lộ trình giải quyết yêu cầu xóa dữ liệu/ngoại lệ.
5. Đã kiểm thử trên bucket thử với dữ liệu giả.

### 9.4. Cold/Archive storage và thời gian khôi phục

OSS có lớp Standard, Infrequent Access, Archive, Cold Archive, Deep Cold Archive. Các lớp ít truy cập có thể có phí truy xuất, phí thời gian lưu tối thiểu và độ trễ restore. Theo tài liệu OSS 2026, thời gian lưu tối thiểu thường **30 ngày IA; 60 ngày Archive; 180 ngày Cold/Deep Cold**.

Một bản cần phục hồi **checkout trong 1 giờ** không nên chỉ tồn tại ở lớp phải rehydrate nhiều giờ. Có thể dùng chiến lược hot recovery points ngắn hạn và cold archive cho nhu cầu lưu lâu được phê duyệt.

## 10. Cloud Backup cho OSS, NAS, file ECS và nguồn khác

Không phải tất cả dữ liệu trong một workload nằm trong RDS và ECS system disk. Có thể cần sao lưu:

- **ECS files**: file cấu hình hoặc tài liệu không nằm trong managed database.
- **Apsara File Storage NAS**: file dùng chung giữa nhiều ECS/Pod.
- **OSS objects**: đối tượng cần bản sao có recovery point độc lập.
- **Tablestore tables**: dữ liệu NoSQL theo nguồn hỗ trợ.
- **ECS instances**: toàn instance hoặc tập disk có mục tiêu bảo vệ.
- **ACK persistent data**: đánh giá loại volume/storage và dịch vụ backup hỗ trợ; không coi container image là backup của PersistentVolume.

Cloud Backup có thể dùng **backup vault** chứa dữ liệu nén/deduplicated; riêng **ECS instance backup** có mô hình lưu trữ/phí snapshot khác với file backup trong vault.

### 10.1. Khi nào chọn Cloud Backup thay vì snapshot/versioning riêng?

| Nhu cầu | Lựa chọn cần đánh giá |
| --- | --- |
| Khôi phục một tệp đã xóa từ ECS/NAS | Cloud Backup file/NAS, có chọn đường dẫn đích |
| Khôi phục cả đĩa ECS về điểm trước | ECS snapshot hoặc Cloud Backup ECS instance |
| Khôi phục object phiên bản trước | OSS versioning, hoặc Cloud Backup OSS theo chính sách |
| Phục hồi RDS tới thời điểm | RDS data + log backup/PITR |
| Độc lập hơn với nguồn ở cùng region | Cloud Backup vault và replication theo khả năng |
| Chống xóa backup cố ý/nhầm | Immutable Backup, OSS WORM hoặc kiểm soát tách quyền đúng sản phẩm |

**Không sao lưu trùng mọi dữ liệu mà không tính giá trị phục hồi.** Ví dụ nếu RDS managed backup đủ yêu cầu RPO/RTO, một bản backup filesystem chứa cùng DB files nhưng không nhất quán có thể chỉ tăng phí và tạo cảm giác an toàn giả.

## 11. Mô hình chi phí backup và cách lập ngân sách

Bản backup gây chi phí tại **nhiều lớp**, không chỉ “GB lưu trữ”.

### 11.1. Bảng nguồn phí

| Nguồn phí | Tác nhân | Hướng kiểm soát |
| --- | --- | --- |
| Cloud Backup Standard vault | Dung lượng sau deduplication/compression, thời gian lưu | Dự báo retention, xem usage theo vault |
| Cloud Backup software/client | Số ECS/file client hoặc nguồn được bảo vệ theo loại | Rà soát agent, client và plan không còn cần |
| Cloud Backup Archive tier | Dung lượng archive, retrieval, tối thiểu tính phí | Chỉ archive bản ít phục hồi, kiểm tra RTO |
| Cloud Backup cross-region | Storage vault đích + traffic replication | Chỉ bật nơi có DR/residency yêu cầu |
| ECS snapshot | GB snapshot thực x thời gian x region/tier | Rà soát disk/snapshot cũ, retention, archive |
| ECS snapshot replication | Traffic + storage tại region đích | Kiểm tra phương án DR và số region |
| RDS backups | Backup storage vượt quota, backup/log đặc thù | Điều chỉnh policy trong giới hạn, theo dõi billing |
| RDS released-instance backups | Backup giữ sau release | Rà soát mục Deleted Instance Backups |
| OSS versioning | Tất cả current/noncurrent versions | Lifecycle có xét version, tránh bản cũ tích lũy |
| OSS request/replication/retrieval | Request, copy, egress, restore | Đánh giá phương án sao chép và restore drill |
| KMS/audit/monitoring | Khóa, API, lưu log và events | Phân quyền, retention log và theo dõi usage |
| Restore drill | ECS/RDS clone, disk, traffic và nhân sự | Dọn đích test đúng lúc, kiểm soát lab budget |

Theo tài liệu Cloud Backup billing 2026: **dừng một backup plan không xóa backup đã có**, nên phí storage có thể tiếp tục; một số phí software usage cũng còn nếu dữ liệu backup của client còn được giữ. Gói mua trước không nhất thiết bù các khoản **cross-region replication traffic, archival fees hoặc ECS snapshots**. Phải kiểm tra đúng **billing item**, không chỉ tổng hóa đơn Cloud Backup.

### 11.2. Công thức ước lượng đơn giản

Đối với dịch vụ tính storage theo dung lượng/thời gian:

~~~text
Estimated storage cost
  ≈ average billable GB × regional unit price (per GB-month)
    × fraction of month

Total backup cost
  ≈ storage + software/client + replication traffic
    + archive/retrieval + restore resources
    + OSS requests + KMS/log/other service charges
~~~

**Minh họa tính toán, KHÔNG dùng làm giá Alibaba Cloud:**

- Dung lượng trung bình sau dedup/compression: **500 GB**.
- Đơn giá giả định để học toán: **USD 0,025/GB-tháng**.
- Mô hình hóa một tháng trọn vẹn: **500 × 0,025 = USD 12,50** cho phần storage giả định.
- Nếu có bản sao đích trung bình **200 GB** với cùng đơn giá giả định, thêm **USD 5,00** storage đích; **chưa tính traffic, phần mềm, archive và VAT**.

Dữ liệu thực phải lấy từ **usage/billing của từng region, loại nguồn và thời gian**. Không nhân dung lượng database thô với số bản full rồi kết luận chính xác phí khi backend sử dụng incremental, dedup hoặc snapshot block sharing.

### 11.3. Phí do giữ dài hơn không nhất thiết tăng tuyến tính

- **Incremental change rate**: dữ liệu thay đổi nhiều làm snapshot versions lớn.
- **Full/incremental chain**: xóa một recovery point không nhất thiết giải phóng toàn bộ dung lượng vì khối dữ liệu còn được điểm khác tham chiếu.
- **Versioning**: object bị cập nhật liên tục giữ thêm nhiều phiên bản.
- **Archive minimum duration**: xóa sớm có thể phát sinh phí thời hạn tối thiểu.
- **RDS log/PITR**: giữ được khoảng restore liên tục đòi hỏi backup/log đủ.
- **Replication**: cùng dữ liệu có thể tạo hai kho tính phí độc lập.

Cách tối ưu đúng là đo **backup volume, change rate, retention, restore frequency và hóa đơn thực** trước khi thay chính sách.

## 12. FinOps cho backup: quan sát, budget và ngăn phí ẩn

### 12.1. Phân bổ trách nhiệm chi phí

Mỗi source/vault/snapshot nên có metadata nội bộ:

~~~yaml
# Tag/cost allocation mẫu do tổ chức định nghĩa.
application: shop-api
environment: production
owner: commerce-platform
cost_center: shop-operations
data_classification: confidential
retention_policy_id: SHOP-BACKUP-PROD-001
review_cycle: monthly
restore_owner: sre-oncall
~~~

Tag có ích nhưng khả năng gắn/billing allocation phụ thuộc loại resource; nơi không có tag hãy dùng instance IDs, billing export hoặc mapping inventory.

### 12.2. Checklist rà soát hóa đơn hàng tháng

1. Mở **Billing / Cost Management** và lọc theo account, sản phẩm, region, resource, billing item.
2. Đối chiếu với **Cloud Backup vault usage** và ECS Snapshots/Snapshot Size.
3. Kiểm tra **RDS Backups for Deleted Instances**: có bản còn phí sau khi xóa DB không?
4. Kiểm tra backup plan bị tạm dừng, nguồn không còn tồn tại nhưng **backup data vẫn giữ**.
5. Kiểm tra **cross-region replica** và vùng đích; có đủ lý do DR/cư trú dữ liệu không?
6. Kiểm tra OSS noncurrent versions, delete markers, WORM/hold và archive tiers.
7. Kiểm tra retention đã thay đổi gần đây có tác động **chỉ tới bản mới** hay đã bao phủ bản cũ.
8. Xác định backup points **đã hết mục đích** nhưng chưa thể xóa do legal hold/Backup Lock; phân biệt khoản phí cần thiết với waste.
9. Lập đề xuất giảm phí **kèm tác động tới RPO/RTO/retention** và người phê duyệt.
10. Thiết lập ngân sách/cảnh báo chi phí, theo dõi xu hướng thay vì chỉ nhìn hóa đơn tháng hiện tại.

### 12.3. KPI FinOps hợp lý

| Chỉ số | Ý nghĩa |
| --- | --- |
| Backup spend / service / month | Chi phí bảo vệ mỗi ứng dụng |
| Storage growth per week | Dung lượng backup tăng đều hay bất thường |
| Cross-region spend | Phí copy/vault đích so với kế hoạch DR |
| Cost per valid recovery point | Liên hệ phí với số điểm còn thực sự có ích |
| Unowned backup spend | Chi phí backup chưa gắn owner |
| Expired/unneeded backup candidates | Điểm hết mục đích nhưng còn tồn tại |
| Restore drill cost | Chi phí xác thực khả năng phục hồi |
| Percentage with successful restore drill | Hiệu quả bảo vệ thực tế |

**Không tối ưu một chỉ số đơn lẻ.** Giảm phí xuống 0 bằng cách xóa tất cả backups tạo rủi ro không thể chấp nhận cho hệ thống nhận đơn hàng.

## 13. “Bằng chứng khôi phục” là gì?

Bằng chứng khôi phục là tập dữ kiện xác minh rằng **đã dựng lại dữ liệu và ứng dụng đến trạng thái được chấp nhận** bằng một recovery point. Nó phải phân biệt **tác vụ chạy**, **dữ liệu khôi phục**, **ứng dụng chạy** và **mục tiêu thời gian**.

### 13.1. Năm mức bằng chứng

| Mức | Bằng chứng | Giới hạn |
| --- | --- | --- |
| **E0: Job scheduled** | Policy tồn tại, lần kế tiếp được lên lịch | Chưa chứng minh backup đã chạy |
| **E1: Backup completed** | Job ID, recovery point ID, status Completed | Chưa chứng minh nội dung dùng được |
| **E2: Restore completed** | Restore job ID, destination, trạng thái Completed | Chưa chứng minh dữ liệu/ứng dụng đúng |
| **E3: Data verified** | Hash/checksum, row/sample, schema và quyền truy cập đạt | Chưa chắc toàn bộ luồng nghiệp vụ có thể hoạt động |
| **E4: Service verified** | Smoke/E2E và RPO/RTO đo được; owner duyệt | Bằng chứng mạnh nhất của một drill cụ thể |

Nên đặt mục tiêu **E4 cho dịch vụ quan trọng** và yêu cầu E2/E3 tùy dữ liệu. Một biên bản chỉ chụp màn hình “Backup Success” chưa đạt tiêu chí khôi phục ứng dụng.

### 13.2. Hồ sơ restore drill mẫu

~~~yaml
# Evidence record mẫu; không phải API Alibaba Cloud.
drill_id: "DRILL-SHOP-2026-11"
scope:
  application: "shop-checkout"
  dataset: "orders-db"
  source_region: "<approved-region>"
  recovery_destination: "isolated-drill-vpc"
backup:
  product: "ApsaraDB RDS for MySQL"
  recovery_point_id: "<backup-set-or-restore-time>"
  backup_completed_at_utc: "2026-11-29T00:15:00Z"
execution:
  started_at_utc: "2026-11-29T03:00:00Z"
  service_ready_at_utc: "2026-11-29T03:42:00Z"
  elapsed_minutes: 42
verification:
  schema_version: "V18"
  sample_records_checked: 100
  known_test_order_present: true
  integrity_check: "PASS"
  application_smoke: "PASS"
  network_and_permissions: "PASS"
  rpo_check: "Requires incident reference time; not inferred from drill runtime"
outcome:
  measured_rto_minutes: 42
  expected_rto_minutes: 60
  evidence_result: "PASS_WITH_SCOPE_NOTES"
  approver_role: "data-owner"
  cleanup_completed: true
references:
  restore_job_id: "<job-id>"
  dashboard_ref: "<internal-reference>"
  runbook_version: "<git-commit>"
~~~

**Ví dụ RTO 42 phút không tự chứng minh RPO 15 phút.** Để đo RPO, phải so sánh **mốc dữ liệu cuối cùng khôi phục được** với **thời điểm sự cố giả lập/thời điểm cần khôi phục**.

### 13.3. Những loại bằng chứng cần giữ

- **Đầu vào:** source ID, policy version, region, backup set/point ID, checksum mốc thử nếu có.
- **Thực thi:** job ID, người khởi tạo, thời điểm, status và danh sách lỗi/skip.
- **Kết quả:** destination, số lượng file/row, hash hoặc integrity checks, schema và loại dữ liệu.
- **Khả dụng:** API/readiness/checkout dry-run, kết quả nghiệp vụ và quyền truy cập.
- **Thời gian:** start, restore ready, traffic restored, calculated RTO/RPO theo ngữ cảnh.
- **Bảo mật:** key/secret reference (không phải giá trị), kiểm soát quyền môi trường phục hồi.
- **Chi phí và cleanup:** resource được tạo, thời điểm xóa và chi phí ước lượng.
- **Phê duyệt:** owner nhận xét scope giới hạn, vấn đề chưa giải quyết, thời hạn sửa và lịch drill lại.

Không chụp màn hình có dữ liệu PII/secret; dùng ID, kết quả hash, synthetic record, bản báo cáo được kiểm soát quyền. Audit log phải giữ đủ lâu theo chính sách, nhưng không để quyền đọc bằng chứng đồng nghĩa quyền đọc toàn bộ backup.

## 14. Kiểm thử restore an toàn: từ backup point đến hệ thống hoạt động

### 14.1. Quy trình chung

~~~mermaid
flowchart TD
    A["Chọn nguồn và recovery point"] --> B["Kiểm tra backup job, retention, encryption"]
    B --> C["Chuẩn bị restore destination riêng"]
    C --> D["Khôi phục qua tính năng của dịch vụ"]
    D --> E{"Restore job Completed?"}
    E -->|"Không"| F["Phân tích Failed/Partially Completed"]
    F --> G["Sửa nguyên nhân, chạy lại drill"]
    E -->|"Có"| H["Kiểm tra hash/schema/row và quyền"]
    H --> I["Khởi động ứng dụng test, smoke/E2E"]
    I --> J["Đo RTO/RPO, lưu bằng chứng"]
    J --> K["Phê duyệt và cleanup môi trường drill"]
~~~

**Nguyên tắc an toàn:** Mặc định restore sang **instance/bucket/path mới trong môi trường test tách biệt**, dùng dữ liệu giả hoặc kiểm soát chặt dữ liệu sản xuất. Không ghi đè production trong bài lab.

### 14.2. ECS files — kiểm tra từng tệp

Cloud Backup có thao tác phục hồi ECS files và tab **Restore Jobs** cho trạng thái tác vụ. Theo tài liệu 2026:

- `Completed (100%)` nghĩa là restore job hoàn thành; người vận hành vẫn cần truy cập destination để **xác nhận tệp**.
- `Partially Completed` yêu cầu xem danh sách file lỗi/skip, không được coi là PASS toàn bộ.
- `Failed` cần kiểm tra cấu hình, client status, log và mã lỗi.

Một bài restore drill file nên:

1. Tạo tệp test có nội dung **không nhạy cảm**, ghi SHA-256 và thuộc tính.
2. Chọn một backup point chứa tệp đó.
3. Restore vào **directory/instance test**, không ghi đè thư mục gốc.
4. Đối chiếu số lượng file, hash, quyền đọc, owner và mốc thời gian khi cần.
5. Kiểm tra phần mềm có thể đọc dữ liệu phục hồi.
6. Lưu job ID, trạng thái và bằng chứng; dọn dữ liệu test theo chính sách.

### 14.3. RDS — kiểm tra consistency theo nghiệp vụ

Sau khi restore RDS MySQL vào clone test:

1. Kiểm tra instance engine/edition/schema và tài khoản truy cập.
2. Kiểm tra **một bản ghi tổng hợp** và các **bản ghi test có ID dự kiến** thay vì dump toàn DB.
3. Nếu có PITR, chứng minh bản ghi trước mốc cần phục hồi tồn tại, bản ghi sau mốc được giả lập đúng kỳ vọng.
4. Chạy ứng dụng Spring Boot ở môi trường tách biệt với secret test và DB clone.
5. Thử luồng đọc sản phẩm/đơn hàng và checkout dry-run không phát sinh thanh toán thật.
6. Đo thời gian đến khi ứng dụng phục vụ request hợp lệ, không chỉ thời gian restore instance tạo xong.

### 14.4. OSS — kiểm tra version ID và checksum

Với bucket bật versioning:

1. Chọn object giả lập, ghi **object key, version ID, size, checksum tự tính**.
2. Tạo phiên bản mới hoặc delete marker trên **bucket test**.
3. Khôi phục phiên bản cũ bằng thao tác đúng trong console/API.
4. Tải object test hoặc đọc qua đường truy cập được ủy quyền; kiểm tra SHA-256 so với mốc gốc.
5. Xác nhận chính sách retention/lifecycle không làm mất version cần dùng.
6. Xóa dữ liệu test đúng quy trình sau drill, lưu kết quả nhưng không công bố object private.

**Không sử dụng ETag như bằng chứng SHA-256 tổng quát.** Với multipart upload hoặc cách mã hóa/copy khác nhau, ETag không nhất thiết là MD5 của toàn bộ nội dung. Hãy tính/đối chiếu hash phù hợp trên dữ liệu kiểm thử.

## 15. Backup dữ liệu ứng dụng nhiều dịch vụ cần kiểm tra điểm cắt

Shop sử dụng RDS cho đơn hàng và OSS cho ảnh chứng từ. Nếu phục hồi RDS đến 03:00 nhưng OSS tới 02:00, bản ghi đơn hàng có thể tham chiếu object **chưa tồn tại tại thời điểm OSS được khôi phục**. Ngược lại, có object không còn bản ghi tương ứng.

### 15.1. Thiết kế “consistency window” cho hệ thống

~~~mermaid
sequenceDiagram
    participant App as Shop API
    participant DB as RDS Orders
    participant OBJ as OSS Attachments
    participant BK as Backup Systems
    App->>DB: Ghi order + attachment reference
    App->>OBJ: Tải chứng từ
    DB-->>BK: Data/log backup point at tDB
    OBJ-->>BK: Object backup point at tOSS
    BK-->>App: Restore trial at selected points
    App->>DB: Verify referential IDs
    App->>OBJ: Verify referenced object versions
~~~

Để bảo vệ tính nhất quán:

- Xác định **source of truth** và thứ tự ghi. Với upload, có thể ghi object trước, tạo order reference sau hoặc sử dụng trạng thái trung gian.
- Nếu hai sản phẩm không có snapshot giao dịch phân tán, phải thiết kế **quy tắc chọn recovery points tương thích** và quy trình reconcile.
- Ghi **object version ID** cho liên kết quan trọng khi ứng dụng cần khôi phục chính xác một bản.
- Chạy kiểm tra **orphan records/orphan objects** sau restore.
- Dùng idempotency và cơ chế retry để xử lý giao dịch chưa hoàn tất trước sự cố.
- Kiểm tra backup của **IAM/secret references, DNS, ALB, mạng/VPC và cấu hình deploy** bằng IaC, tránh chỉ khôi phục dữ liệu rồi không đưa dịch vụ hoạt động.

### 15.2. Thứ tự khôi phục mẫu

1. Thiết lập VPC, Security Group, RAM role và KMS key/permission cần thiết.
2. Khôi phục RDS vào instance an toàn và chọn recovery point theo RPO.
3. Khôi phục OSS objects/versions hoặc cung cấp bucket đúng mốc.
4. Khởi động ECS/ACK workloads ở môi trường recovery, cấu hình các endpoint mới.
5. Chạy DB integrity, object reference checks, smoke/E2E an toàn.
6. Kiểm tra traffic routing, certificate, DNS nếu phải chuyển production.
7. Ghi trạng thái, người duyệt, RTO/RPO thực đạt và mốc quay lại hoạt động.

**KMS key hỏng hoặc không có quyền decrypt có thể làm backup không sử dụng được** dù bản sao còn nguyên. Khóa và quyền cần là thành phần bắt buộc của recovery plan.

## 16. Bảo vệ backup trước xóa nhầm và ransomware

Retention dài có ý nghĩa rất ít nếu người tấn công có quyền xóa toàn bộ bản sao. Một chiến lược phù hợp nên cân nhắc:

1. **Phân tách nhiệm vụ**: người sửa dữ liệu production không mặc định được xóa backup hoặc thay retention.
2. **RAM least privilege/STS/MFA**: giới hạn danh tính và thời hạn phiên nhạy cảm.
3. **Immutable/Backup Lock/WORM** trên sản phẩm hỗ trợ, sau khi đã kiểm tra hệ quả và chi phí.
4. **Backup vùng hoặc tài khoản độc lập** khi yêu cầu rủi ro cao; cross-region cần phê duyệt residency và chi phí.
5. **KMS key governance**: không cho xóa/vô hiệu hóa khóa trái phép; thử decrypt trong recovery.
6. **Audit/alerts**: thay backup policy, xóa snapshot, thay role, thất bại backup, bất thường dung lượng.
7. **Restoration testing**: thử bản từ trước thời điểm nhiễm, xác minh không khôi phục mã độc/quyền cấu hình nguy hiểm.
8. **Giữ một số điểm sạch khác nhau theo thời gian** để không bị “đè” bởi các bản sao đã chứa corruption.

Một mô hình **3-2-1** có thể dùng làm nguyên tắc thảo luận (ba bản sao, hai phương tiện/miền lỗi khác nhau, một bản tách biệt), nhưng trên cloud cần định nghĩa **failure domain và quyền quản trị** cụ thể; ba bản sao trong cùng account với cùng quyền xóa không tự bảo đảm độc lập trước tấn công.

## 17. Cảnh báo backup phải theo cả tuổi điểm khôi phục và khả năng restore

### 17.1. Nguồn giám sát

| Nguồn | Điều cần kiểm tra |
| --- | --- |
| **Cloud Backup Jobs / Policy Center** | Lịch, Completed/Partially Completed/Failed, client status |
| **CloudMonitor Event Center** | Backup job events thuộc nhóm nguồn hỗ trợ, thời điểm và mức lỗi |
| **RDS Backup Management** | Data/log backup mới nhất, available PITR range, tăng storage |
| **ECS Snapshots** | Snapshot mới, retention và dung lượng, policy còn áp đúng disk |
| **OSS Lifecycle/Versioning** | Số phiên bản, rule chuyển lớp/xóa, chênh lệch storage |
| **Billing / Cost Management** | Backup spend theo region, backup sau release, cross-region |
| **SLS / ActionTrail** | Thay đổi chính sách, hành động cấp quyền/xóa dữ liệu |
| **Restore drill records** | Drill gần nhất, lỗi chưa sửa và RTO/RPO đo được |

Theo tài liệu Cloud Backup `Monitoring and alerting` 2026, CloudMonitor Event Center báo system events cho **một số loại backup source** như NAS, OSS, Tablestore và ECS files. Không mặc định mọi loại backup hay ECS instance backup đều xuất đúng cùng sự kiện. Cần đối chiếu trang Cloud Backup, tài khoản, region và loại nguồn thực tế.

### 17.2. Rule cảnh báo ví dụ

| Severity | Điều kiện minh họa | Hành động |
| --- | --- | --- |
| Critical | Không có recovery point hợp lệ trong cửa sổ đáp ứng RPO | Xác minh policy/agent và tạo phương án khôi phục |
| Critical | Backup job fail liên tiếp cho RDS/nguồn quan trọng | On-call kiểm tra lỗi, quyền, quota và storage |
| Warning | Cloud Backup job `Partially Completed` | Xem danh sách file/record thiếu, không coi PASS |
| Warning | Restore drill quá hạn hoặc kết quả FAIL | Lên lịch drill lại sau khi sửa runbook |
| Warning | Chi phí snapshot/vault tăng vượt budget | Rà soát change rate/retention/replicas |
| Operational | Backup plan bị pause, agent disconnected | Kiểm tra trạng thái, quyền và cảnh báo người chịu trách nhiệm |
| Governance | Thay đổi retention/Backup Lock không có change approval | Điều tra audit trail, kiểm tra blast radius |

**Một job “Completed” nhưng bản mới nhất đã cách 10 ngày** không thể đáp ứng RPO 24 giờ. Nên giám sát **last restorable point age**, không chỉ success rate của vài job đã ghi nhận.

## 18. Quy trình thay đổi hoặc rút ngắn retention an toàn

Rút ngắn retention có thể xóa mất các bản phục hồi mà ứng dụng hoặc nghĩa vụ pháp lý còn cần. Quy trình nên có:

1. Kiểm kê source, recovery points, expiry, vault, archive, replica và cost.
2. Xác nhận **data owner, RPO/RTO, legal hold và lịch restore drill**.
3. So sánh đề xuất mới với **mốc khôi phục còn cần**; dự báo điểm nào hết hạn trước.
4. Xác định liệu thay policy áp dụng **hồi tố** hay chỉ cho recovery points mới theo sản phẩm; không giả định mọi dịch vụ giống nhau.
5. Kiểm tra tác động **immutable/retention minimum**: không thể xóa sớm dù thay policy.
6. Chuẩn bị **backout plan** và bằng chứng backup gần nhất đã restore thành công.
7. Thay bằng quyền RAM phù hợp qua change ticket.
8. Kiểm tra sau thay: lịch mới, recovery point mới, cảnh báo và hóa đơn vài chu kỳ.
9. Ghi lại retention thực tế của bản cũ và bản mới trong inventory.

### 18.1. Khi muốn dừng phí backup

**Không đồng nhất các hành động sau:**

| Thao tác | Tác động |
| --- | --- |
| **Pause backup plan** | Có thể ngăn bản mới, bản cũ vẫn tính storage |
| **Uninstall backup client** | Không chắc dừng software usage nếu còn dữ liệu liên quan |
| **Release ECS instance/disk** | Snapshot manual/automatic còn hay mất tùy loại và policy |
| **Release RDS MySQL** | Backup sau release có thể giữ và tính phí sau 7 ngày |
| **Disable OSS lifecycle** | Bản cũ vẫn còn và tiếp tục tính phí |
| **Delete backup vault/points** | Có thể mất dữ liệu không thể cứu; bị chặn nếu immutable |
| **Delete KMS key** | Có thể khiến backup mã hóa không thể khôi phục |

**Không xóa dữ liệu đang phục vụ recovery chỉ để tối ưu một dòng billing.** Thực hiện sau khi xác minh thay thế, retention, DR và phê duyệt.

## 19. Tình huống thực tế: backup xanh nhưng không thể khôi phục

**Bối cảnh:** Shop có Cloud Backup file ECS và RDS backup. Dashboard hiển thị toàn bộ job đêm `Completed`. Sau cập nhật, ứng dụng trả HTTP 500 cho checkout; đội trực cần phục hồi trước 1 giờ.

**Diễn tiến giả lập:**

1. Cloud Backup ECS files restore vào instance mới và báo **Completed (100%)**, nhưng file config chứa endpoint RDS cũ.
2. RDS clone được tạo từ backup, song log backup đã bị giảm retention nên chỉ khôi phục đến bản data backup cách 24 giờ; **RPO 15 phút không đạt**.
3. Ứng dụng cần credential từ KMS nhưng recovery role thiếu quyền sử dụng key. Service không khởi động sau khi restore.
4. Khi giải quyết được các quyền và endpoint, app chạy nhưng những order tạo sau mốc DB backup không tồn tại trong clone; cần nghiệp vụ quyết định phương án reconcile.
5. Đội vận hành kết luận **backup job PASS** nhưng **restore objective FAIL**, không đóng sự cố bằng status của job backup.

**Cải tiến sau diễn tập:**

- Giám sát available PITR range và độ tuổi point mới nhất.
- Đảm bảo recovery role và KMS key có quy trình khẩn cấp được kiểm thử.
- Lưu config revision, restore runbook và cách đổi endpoint.
- Chạy thử recovery theo luồng checkout định kỳ.
- Đặt trạng thái báo cáo **E4 PASS/FAIL** thay vì chỉ số job success.
- Dự trù chi phí RDS clone/Cloud Backup restore drill để không bỏ qua kiểm thử vì sợ phí nhỏ.

## 20. Bài thực hành: retention review và restore drill không phá dữ liệu

**Điều kiện:** Sử dụng dữ liệu giả, môi trường lab hoặc chỉ đọc console nếu không được cấp quyền. Không tạo backup/restore production, không thay retention/Backup Lock/WORM trên dữ liệu thật khi chưa có phê duyệt.

### Phần A — Phân loại và thiết kế retention

Hãy chọn ít nhất bốn nguồn: RDS orders, OSS attachments, ECS data disk, NAS documents.

1. Tạo inventory gồm owner, region, kích thước giả định, change rate, RPO/RTO.
2. Thiết kế retention Daily/Weekly/Monthly hoặc cách tương đương **có lý do**.
3. Với nguồn cho phép, quyết định bản nào Standard, bản nào Archive; giải thích nguy cơ RTO.
4. Ghi những bản phải giữ vì legal hold/restore drill/rollback.
5. Xác định một nguồn cần PITR và nói rõ vì sao data backup hằng ngày không đủ.

### Phần B — Rà soát console (read-only)

1. Cloud Backup: mở **Policy Center**, xem schedule, retention, special retention, vault và Backup Lock ở region lab.
2. ECS: mở **Snapshots/Automatic Snapshot Policies**, xem snapshot size, expiry và lựa chọn xóa cùng disk.
3. RDS: xem **Backup Management**, available restoration time range; nếu có quyền, xem **Backups for Deleted Instances** trên tài khoản lab.
4. OSS: xem versioning, current/noncurrent versions và lifecycle rule; không xóa dữ liệu hoặc bật WORM trên bucket dùng chung.
5. Billing: xem tên sản phẩm, billing item, region, phí lưu trữ và phí replication; lập bảng dự báo.

### Phần C — Restore file hoặc object giả lập

Nếu có quyền trên môi trường lab:

1. Tạo một tệp nhỏ có nội dung ví dụ `ORDER-TEST-001`; ghi SHA-256 bằng công cụ nội bộ.
2. Chạy backup theo dịch vụ hỗ trợ hoặc chờ recovery point có dữ liệu.
3. Khôi phục vào **path/bucket mới**, không ghi đè nguồn.
4. Đối chiếu hash/size và kiểm tra quyền đọc.
5. Lưu job ID, recovery point, thời điểm bắt đầu/kết thúc và các lỗi.
6. Xóa dữ liệu thử đúng quy trình; không xóa backup point nếu đã có điều kiện bất biến hoặc hold.

Ví dụ ghi SHA-256 trên máy Linux lab:

~~~bash
printf '%s\n' 'ORDER-TEST-001' > synthetic-order.txt
sha256sum synthetic-order.txt
~~~

Lệnh là **ví dụ xử lý tệp kiểm thử cục bộ**. Không dùng đường dẫn chứa dữ liệu thật hoặc ghi đè file khác. Nếu phục hồi từ backup, tính lại SHA-256 trên tệp đích và so với kết quả gốc.

### Phần D — Dự toán chi phí và báo cáo

Báo cáo nên có:

| Thành phần | Yêu cầu ghi |
| --- | --- |
| Dataset/source | ID và owner (không chứa PII) |
| Backup policy | Schedule, retention, vault/region |
| Điểm khôi phục | Recovery point ID và timestamp |
| Giám sát | Last point age, tình trạng job |
| Kiểm tra dữ liệu | File hash hoặc kiểm tra bản ghi giả |
| RPO/RTO | Mục tiêu và đo được, nêu rõ phần chưa chứng minh |
| Chi phí | Storage, replication, software, restore, archive |
| An toàn | RAM/KMS/immutable/retention, môi trường cô lập |
| Kết luận | PASS/FAIL/PARTIAL và hành động khắc phục |

**Tiêu chí đạt:** Người học không kết luận chỉ dựa vào job Completed; giải thích được khác nhau giữa backup và replication; dự toán đầy đủ các nguồn phí; khôi phục được dữ liệu test và đo thời gian; hiểu hậu quả xóa backup hoặc giải phóng RDS/ECS; có bằng chứng sạch không lộ thông tin thật.

## 21. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chọn retention bằng một số ngày tùy ý | Chi phí cao hoặc mất lịch sử quan trọng | Gắn với owner, RPO/RTO và nghĩa vụ |
| Cho rằng retention 1 năm bảo đảm RPO 15 phút | Khoảng cách tạo bản backup quá dài | Phân biệt frequency, log/PITR và retention |
| Job Completed = restore PASS | Bản sao thiếu dữ liệu/secret/config | Restore drill, hash, DB và business checks |
| Chỉ backup ECS disk cho RDS managed | Không đảm bảo recovery DB đúng mốc | Dùng backup RDS/PITR được hỗ trợ |
| Dừng backup plan rồi nghĩ phí bằng 0 | Vault vẫn chứa bản và tính storage | Rà soát backup points và billing item |
| Xóa RDS MySQL nhưng bỏ backup post-release | Phí sau thời gian miễn phí | Xem Backups for Deleted Instances |
| Giảm retention ECS policy và nghĩ snapshot cũ đổi ngay | Phí không giảm như dự báo | Kiểm tra expiry từng snapshot |
| Bật Backup Lock/WORM mà chưa thử | Không thể xóa sớm, tăng phí và xung đột pháp lý | Phê duyệt, thử lab, hiểu tính bất biến |
| Chỉ giữ bản archive cho dữ liệu RTO ngắn | Rehydrate quá lâu | Duy trì Standard/hot points cần thiết |
| Dùng OSS lifecycle chỉ cho current versions | Noncurrent versions tích lũy phí | Thiết kế lifecycle riêng cho versioning |
| Xóa noncurrent version không kiểm tra | Mất điểm khôi phục vĩnh viễn | Kiểm tra restore need, legal hold |
| Giả định replication bảo vệ khỏi xóa nhầm | Delete/corruption có thể lan sang replica | Backup lịch sử, policy xóa có kiểm soát |
| Bỏ phí traffic/đích DR | Hóa đơn tăng ngoài dự toán | Tách storage nguồn/đích và transfer |
| Thiếu KMS key/restore role | Backup mã hóa không giải mã được | Diễn tập quyền và key dependencies |
| Chỉ phục hồi dữ liệu, quên config/route | Ứng dụng vẫn không chạy | Restore checklist end-to-end |
| Dùng dữ liệu khách thật cho lab công khai | Rò dữ liệu cá nhân | Synthetic data, VPC/role cô lập |
| Chỉ đo thời gian job restore xong | RTO không phản ánh thời gian dịch vụ hoạt động | Đo đến khi business smoke PASS |
| Không phân công data owner | Không ai phê duyệt retention hoặc cleanup | Inventory và change process |
| Lưu screenshot có PII trong audit | Tạo bản sao dữ liệu nhạy cảm mới | Bằng chứng đã che dữ liệu và giới hạn quyền |

## 22. Câu hỏi tự kiểm tra

1. RPO và retention khác nhau thế nào? Vì sao backup ngày giữ 365 ngày không đủ cho RPO 15 phút?
2. Mức bằng chứng E1 (Backup Completed) khác E4 (Service Verified) ra sao?
3. Cloud Backup vault đang giữ dữ liệu, nhưng plan đã pause. Hóa đơn storage có nhất thiết dừng không?
4. Vì sao một chính sách ECS snapshot mới có thể không giảm ngay dung lượng đã dùng?
5. ECS snapshot được tạo khi ứng dụng đang chạy có mặc nhiên application-consistent không?
6. Với RDS MySQL, điều kiện nào giúp PITR tới mốc cụ thể thay vì chỉ về mốc full backup?
7. RDS MySQL cloud-disk instance tạo sau 01/02/2024 bị release; tại sao vẫn có thể có hóa đơn backup?
8. Trong OSS versioning, xóa current object và xóa một version theo ID có tác động gì khác nhau?
9. Khi chuyển backup sang archive, cần xem điều gì ngoài giá/GB?
10. Backup Lock và OSS BucketWorm có bảo vệ cùng loại đối tượng và áp dụng mặc định như nhau không?
11. Vì sao cross-region replication có thể tăng chi phí và cần phê duyệt vị trí dữ liệu?
12. Phép đo nào thể hiện RTO thật của ứng dụng: lúc job clone RDS Completed hay lúc checkout phục hồi hoạt động?
13. Một backup được restore thành công nhưng key KMS không thể sử dụng; có thể kết luận đã sẵn sàng phục hồi không?
14. Vì sao checksum file test hữu ích nhưng chưa đủ để khẳng định nghiệp vụ nhất quán trên RDS + OSS?
15. Những trường nào phải có trong hồ sơ restore drill để người kiểm toán có thể kiểm tra lại kết quả?
16. Tại sao không nên xóa mọi điểm backup đã cũ nếu đang có legal hold?
17. Làm sao xác định backup spend tăng do change rate hay do đã bật bản sao region khác?
18. “Có 3 bản backup” có bảo đảm bảo vệ khỏi ransomware nếu cùng danh tính có thể xóa hết không?
19. Trạng thái `Partially Completed` của Cloud Backup ECS files nên xử lý thế nào?
20. Sau một restore drill, cần dọn những tài nguyên nào để không phát sinh phí dài hạn?

**Gợi ý:** (1) Retention là thời gian giữ, RPO là mức mất dữ liệu cho phép; cần tần suất/log đủ. (2) E4 đã kiểm tra dữ liệu, ứng dụng và thời gian. (3) Không. (4) Policy thường chỉ áp cho snapshot mới. (5) Không. (6) Log backup và dải PITR hợp lệ. (7) Có thể giữ Latest, miễn phí 7 ngày rồi tính phí. (8) Delete marker khác xóa vĩnh viễn version. (9) Rehydrate, phí retrieval, lưu tối thiểu, RTO. (10) Không. (11) Storage đích + traffic + residency. (12) Khi nghiệp vụ chạy lại. (13) Không. (14) Còn referential consistency và config. (15) Source/point, times, job, checks, approver, cleanup. (16) Ràng buộc giữ. (17) Phân tích usage theo snapshot/vault/region/replication. (18) Không. (19) Kiểm tra file lỗi, khôi phục lại. (20) Clone RDS/ECS/disk, bucket/path lab, backup thử nếu không có hold và nguồn phụ trợ.

## 23. Tài liệu tham khảo chính thức

Tài liệu dưới đây được đối chiếu từ **Alibaba Cloud Documentation Center** (2026). Khi vận hành cần xác nhận **engine/edition/region, giới hạn theo tài khoản, cấu hình đã kích hoạt và bảng giá tại thời điểm sử dụng**; chính sách tham khảo không phải quy định mặc định áp dụng cho mọi nguồn dữ liệu.

1. [Cloud Backup — Backup policies / Policy Center](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/manage-backup-policies) — execution plan, retention, special retention, archive, backup lock và replication.
2. [Cloud Backup — Basic concepts](https://www.alibabacloud.com/help/en/cloud-backup/product-overview/basic-concepts) — backup point, vault, restore job và retention.
3. [Cloud Backup — Billing methods and billable items](https://www.alibabacloud.com/help/en/cloud-backup/product-overview/billing-methods-and-billable-items) — các thành phần phí storage, software, replication, archive và restore.
4. [Cloud Backup — Cross-region backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/cross-region-backup) — vault sao chép, phí và bảo vệ bản sao.
5. [Cloud Backup — Monitoring and alerting](https://www.alibabacloud.com/help/en/cloud-backup/security-and-compliance/monitoring-and-logging) — CloudMonitor events và alert job.
6. [Cloud Backup — Restore files to ECS](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/restore-files-to-an-ecs-instance) — job Completed, Failed và Partially Completed.
7. [ECS — Automatic snapshot policies](https://www.alibabacloud.com/help/en/ecs/user-guide/create-an-automatic-snapshot-policy-1) — lịch và retention, copy liên region, quy tắc khi disk release.
8. [ECS — Optimize snapshot costs](https://www.alibabacloud.com/help/en/ecs/user-guide/reduce-snapshot-fees) — giảm phí snapshot và lưu ý rủi ro xóa.
9. [ECS — Snapshot billing](https://www.alibabacloud.com/help/en/ecs/snapshots-1) — snapshot size, thời gian lưu, archive và phí.
10. [ECS — Snapshot overview](https://www.alibabacloud.com/help/en/ecs/user-guide/snapshot-overview) — đặc tính phục hồi, tính nhất quán và giới hạn.
11. [RDS MySQL — Automatic and manual backups](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/full-backup) — retention, lịch full backup và tính phí theo quota.
12. [RDS — Backup and restoration](https://www.alibabacloud.com/help/en/rds/support/backup-and-restoration-4) — data/log backup và khôi phục theo thời điểm.
13. [RDS MySQL — Long-term backup retention](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/retain-the-backup-files-of-an-apsaradb-rds-for-mysql-instance-for-a-long-period-of-time) — giữ lâu và sau release.
14. [RDS MySQL — Retain backups after release](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-backup-retention-policies-for-released-instances) — Latest/All/Do Not Retain và phí sau 7 ngày.
15. [RDS — Log backup and PITR](https://www.alibabacloud.com/help/en/rds/support/use-the-log-backup-feature) — thời gian giữ log và dải phục hồi.
16. [OSS — Versioning](https://www.alibabacloud.com/help/en/oss/user-guide/overview-78) — current/noncurrent versions và phí.
17. [OSS — Lifecycle for object versions](https://www.alibabacloud.com/help/en/oss/user-guide/configure-lifecycle-rules-to-manage-object-versions) — delete marker và xóa noncurrent versions.
18. [OSS — Manage versioned objects](https://www.alibabacloud.com/help/en/oss/user-guide/manage-objects-in-a-versioning-enabled-bucket) — xem và restore lịch sử.
19. [OSS — Bucket-level WORM retention](https://www.alibabacloud.com/help/en/oss/user-guide/oss-retention-policies) — retention bất biến và ảnh hưởng versioning.
20. [OSS — Storage duration minimum billing](https://www.alibabacloud.com/help/en/oss/billing-method-for-objects-whose-storage-duration-is-less-than-the-minimum-storage-duration) — phí lưu tối thiểu các lớp lạnh.

---

**Ghi nhớ:** Quản lý backup tốt không chỉ là chọn số ngày retention thấp nhất hay bật mọi lựa chọn sao lưu. Một hệ thống có thể được coi là **có khả năng phục hồi được kiểm chứng** khi biết **dữ liệu nào cần giữ, điểm khôi phục nào còn hợp lệ, chi phí từng bản và nơi lưu, quyền/khóa nào cần, restore drill đã chứng minh điều gì và khi nào phải xóa an toàn**.
