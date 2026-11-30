# Phân biệt snapshot, replication và backup độc lập trên Alibaba Cloud

## 1. Mục tiêu bài học và tình huống vận hành

Trong mô-đun **CLOUD_PROVIDERS_ALIBABA**, người học thiết kế và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản, RAM, VPC, ECS, OSS, cơ sở dữ liệu đến container, serverless, sự kiện, giám sát, khả năng mở rộng và kiểm soát chi phí. Bài thuộc chương **Sao lưu và khôi phục**, tập trung vào ba kỹ thuật thường bị dùng lẫn nhau khi bảo vệ dữ liệu:

- **Snapshot**: lưu trạng thái dữ liệu tại một thời điểm.
- **Replication**: duy trì một hoặc nhiều bản sao thông qua việc đồng bộ các thay đổi.
- **Backup độc lập**: tạo các điểm khôi phục có lịch sử, quyền quản lý và vòng đời lưu trữ được thiết kế tách khỏi nguồn sản xuất, ở mức đủ để chịu được những lỗi đã xác định.

Sau bài học, người học có thể:

1. Phân biệt mục tiêu, cơ chế, RPO/RTO, điểm yếu và chi phí của snapshot, replication và backup độc lập.
2. Nhận biết sự khác nhau giữa **ECS disk snapshot**, **ECS asynchronous replication**, **OSS cross-region replication (CRR)**, **RDS data/log backup** và **Cloud Backup**.
3. Giải thích tại sao **bản sao đang đồng bộ** không tự giúp khôi phục dữ liệu ở thời điểm trước khi bị xóa, ghi sai hay mã hóa bởi ransomware.
4. Xác định mức **độc lập thực tế** của dữ liệu khôi phục: quyền xóa, khóa KMS, account/region, backup vault, chính sách giữ lại, độ trễ đồng bộ và khả năng restore.
5. Chọn phương án bảo vệ phù hợp theo **Recovery Point Objective (RPO)**, **Recovery Time Objective (RTO)**, loại sự cố và ngân sách.
6. Thiết kế một kế hoạch gồm backup policy, replication/DR, kiểm tra phục hồi, giám sát và runbook, không lệ thuộc vào giả định “có bản sao là an toàn”.

**Tình huống xuyên suốt:** hệ thống bán hàng dùng Java Spring Boot `order-service` trên ECS hoặc ACK, lưu đơn hàng trong **ApsaraDB RDS MySQL**, hóa đơn/ảnh sản phẩm ở **Object Storage Service (OSS)** và tệp xử lý tạm trên **ESSD cloud disk**. Doanh nghiệp gặp ba tình huống khác nhau:

- 10:05: một nhân viên xóa nhầm `invoice-123.pdf` khỏi OSS.
- 10:07: ứng dụng lỗi ghi đè hàng loạt bản ghi đơn hàng.
- 10:09: một vùng (region) không khả dụng, cần chuyển dịch vụ sang vùng khác.

Một cơ chế đơn lẻ thường không giải quyết đồng thời cả ba. Việc lựa chọn phải bắt đầu từ **cách lỗi lan truyền**, không bắt đầu từ tên một sản phẩm.

## 2. Định nghĩa chính xác ba cơ chế

### 2.1. Snapshot: ảnh trạng thái tại thời điểm T

Snapshot lưu một **điểm khôi phục** của tài nguyên tại thời điểm xác định. Với ECS, snapshot thường ở mức **block storage**: phản ánh các block đã ghi của cloud disk tại thời điểm tạo snapshot. Những snapshot đầu có thể là full baseline, các snapshot sau sử dụng cơ chế incremental; bản snapshot vẫn đại diện cho một trạng thái khôi phục tại thời điểm đó.

```text
Trục thời gian của một ECS disk
08:00 ---------- 09:00 ---------- 10:00 ---------- 11:00
    S1              S2              S3
                                     ^
                       phục hồi về dữ liệu tại 10:00
```

**Điểm mạnh:** tạo recovery point tương đối nhanh, hữu ích trước patch, thay cấu hình, rollback disk hoặc tạo disk/instance thử nghiệm. **Giới hạn:** snapshot không tự bảo đảm dữ liệu ứng dụng nhất quán, không tự bảo vệ trước lỗi cả region nếu vẫn ở region nguồn, và không thay một bản sao có vòng đời/quyền độc lập.

**Crash-consistent** nghĩa là dữ liệu đang nằm trong bộ đệm RAM chưa ghi xuống disk không được đưa vào snapshot; tương tự trạng thái máy tắt đột ngột. Với database cần có thể áp dụng **application-consistent snapshot**, tạm dừng ghi, flush, phối hợp quiesce ứng dụng hoặc dùng tính năng nhất quán do nền tảng hỗ trợ. Một snapshot đúng về block vẫn có thể chứa database cần recovery bằng WAL/binlog/redo log.

### 2.2. Replication: đồng bộ trạng thái hoặc các thay đổi

Replication duy trì bản sao tại vị trí khác, thường là zone/region khác hoặc một hệ thống secondary. Có hai cách tổng quát:

- **Synchronous replication:** việc ghi được coi là hoàn tất sau khi các thành phần theo cam kết đồng bộ xác nhận; giảm khoảng cách dữ liệu nhưng có chi phí latency và giới hạn khoảng cách/khả năng sẵn sàng.
- **Asynchronous replication:** nguồn xác nhận ghi trước, phần thay đổi được chuyển đến bản sao sau; **replication lag** tạo cửa sổ dữ liệu chưa kịp đồng bộ.

Các ví dụ Alibaba Cloud được nhắc trong bài — **ECS disk asynchronous replication** và **OSS CRR** — là cơ chế **bất đồng bộ**. Không áp một cam kết RPO/RTO của sản phẩm này cho sản phẩm khác.

```mermaid
sequenceDiagram
  participant App as order-service
  participant Primary as Primary DB / disk / bucket
  participant Replica as Secondary site
  App->>Primary: Ghi trạng thái mới
  Primary-->>App: Xác nhận theo cơ chế nguồn
  Primary-->>Replica: Đồng bộ thay đổi (có thể trễ)
  Note over Primary,Replica: Nếu lỗi/xóa sai được nhân bản, replica cũng có thể sai
```

**Điểm mạnh:** bản sao sẵn sàng hơn cho DR/failover, giảm thời gian phải chuyển/khôi phục lượng dữ liệu lớn trong thảm họa vùng. **Giới hạn:** sửa sai hay xóa nhầm có thể lan sang đích; không mặc nhiên có lịch sử đa thời điểm, giữ lại dài hạn hay chống ransomware.

### 2.3. Backup độc lập: tập điểm khôi phục tách rủi ro

Trong bài này, **backup độc lập** là **mục tiêu kiến trúc**, không phải tên một tính năng duy nhất của Alibaba Cloud. Tính “độc lập” cần được đánh giá theo ít nhất bốn chiều:

1. **Khôi phục theo thời điểm:** tồn tại các recovery points trước thời điểm hỏng logic, xóa nhầm hay bị mã độc sửa dữ liệu; không chỉ có bản sao mới nhất.
2. **Vòng đời:** retention, delete policy, immutable/WORM hoặc backup lock không bị một tác vụ dọn production tùy tiện xóa theo.
3. **Phạm vi quyền:** principal quản lý app/DB/OSS không tự có quyền thay/xóa tất cả backups; dùng role riêng, phê duyệt và audit.
4. **Failure domain:** dữ liệu được bảo vệ trước sự cố zone/region/account mà doanh nghiệp yêu cầu; backup cần có key và quyền giải mã để restore.

**Tính độc lập là một phổ, không phải cờ bật/tắt.** Ví dụ Cloud Backup **ECS Instance Backup** quản lý chính sách khôi phục theo instance nhưng **sử dụng ECS snapshots làm nền tảng**; không nên mô tả nó như một bản backup vật lý hoàn toàn độc lập với dịch vụ snapshot. Ngược lại, **ECS File Backup** và **OSS Backup** có thể lưu điểm backup vào backup vault với retention/lifecycle riêng, nhưng vẫn cần kiểm tra quyền, region, key, loại dữ liệu được hỗ trợ và khả năng khôi phục. Muốn độc lập trước **mất toàn bộ account**, một vault ở cùng account chưa đủ nếu cùng root principal có quyền xóa hoặc vô hiệu hóa mọi thành phần.

### 2.4. Bảng so sánh tổng quan

| Tiêu chí | Snapshot | Replication | Backup độc lập |
| --- | --- | --- | --- |
| Mục tiêu chính | Quay về trạng thái tài nguyên tại T | Có bản sao cho continuity/DR | Giữ nhiều recovery points chống xóa, hỏng, tấn công |
| Cơ chế | Chụp trạng thái theo đợt | Chuyển thay đổi liên tục/định kỳ | Chạy backup theo policy, lưu lịch sử và retention |
| RPO thường phụ thuộc | Lịch snapshot và lần chụp thành công cuối | Độ trễ đồng bộ, cam kết sản phẩm | Lịch backup/log backup và điểm phục hồi cuối |
| RTO thường phụ thuộc | Tốc độ tạo disk/restore và khởi động dịch vụ | Failover, chuyển traffic, kiểm tra dữ liệu | Tìm recovery point, tải/restore, replay logs, app validation |
| Khôi phục một lỗi logic cũ | Có nếu snapshot cũ còn | **Không chắc**; lỗi có thể đã được sao chép | Có nếu tồn tại recovery point trước sự cố |
| Bảo vệ mất region | Không tự có nếu snapshot chỉ ở region nguồn | Có nếu secondary ở region khác và đã thử failover | Có nếu backup/keys/restore được đặt ở failure domain khác |
| Chống xóa bởi tài khoản bị chiếm | Hạn chế nếu cùng quyền xóa snapshot | Hạn chế nếu xóa được đồng bộ hoặc cả hai đầu | Tốt hơn khi phân quyền và immutability phù hợp |
| Backup history dài hạn | Theo retention snapshots | Thường không phải mục tiêu | Là khả năng cốt lõi |
| Chi phí chính | Snapshot storage, cross-region copy | Đĩa/bucket đích, transfer, replication service | Backup policy/vault/storage/restore/egress |
| Ví dụ Alibaba Cloud | ECS snapshots, RDS snapshot backup | ECS async disk replication, OSS CRR, DB read replica | Cloud Backup file/OSS backup, backup vault, RDS data+log backup có retention riêng |

Bảng mô tả **chức năng**, không bảo đảm mọi sản phẩm có cùng SLA, kiểu replication, phạm vi mã hóa hoặc chi phí.

## 3. RPO và RTO là hai trục quyết định

**RPO (Recovery Point Objective)** là lượng dữ liệu chấp nhận mất tính theo thời gian; hỏi: *khi phục hồi, dữ liệu phải mới tới mức nào?*

**RTO (Recovery Time Objective)** là thời gian tối đa chấp nhận để dịch vụ khôi phục; hỏi: *phải phục vụ trở lại sau bao lâu?*

```text
Dữ liệu được khôi phục tới 10:00
Sự cố xảy ra             10:17
Dịch vụ phục hồi hoạt động 10:49

Mất dữ liệu theo thời gian (thực tế) ≈ 17 phút
Thời gian phục hồi dịch vụ thực tế    ≈ 32 phút

RPO mục tiêu và RTO mục tiêu là ngưỡng đã thỏa thuận, cần đo kiểm.
```

Đây là phép tính **minh họa**, không phải cam kết của Alibaba Cloud. Trên thực tế:

- Snapshot mỗi 60 phút có thể khiến mất dữ liệu gần một giờ nếu sự cố ngay trước snapshot tiếp theo; thời gian hoàn tất job và thất bại có thể làm khoảng cách lớn hơn.
- Replication async có thể có độ trễ ngắn nhưng khi tắc nghẽn/gián đoạn mạng thì lag tăng; phải đo age of last replicated point.
- RDS MySQL với **data backup + log backup/PITR** có thể phục hồi tới một thời điểm cụ thể trong retention nếu log chain còn đầy đủ và tính năng hỗ trợ; thời gian restore vẫn phụ thuộc kích thước DB, vùng và cấu hình.
- Backup có RPO tốt nhưng RTO kém nếu restore 5 TB dữ liệu rồi tái lập index/hạ tầng mất nhiều giờ.
- Replication có RTO thấp sau failover nhưng không giúp lấy lại phiên bản dữ liệu trước một lệnh `DELETE` đã lan truyền.

### 3.1. Chọn theo nghiệp vụ, không chọn theo tên công nghệ

| Dữ liệu/tác vụ | Ví dụ RPO mục tiêu | Ví dụ RTO mục tiêu | Hướng thiết kế |
| --- | --- | --- | --- |
| Đơn hàng và thanh toán | Rất thấp, theo SLA doanh nghiệp | Hàng chục phút đến vài giờ tùy mục tiêu | RDS HA/DR phù hợp **và** backup + logs/PITR |
| Hóa đơn OSS | Tùy chu kỳ xuất hóa đơn và yêu cầu pháp lý | Theo SLO tải hóa đơn | OSS versioning/CRR **và** backup history/retention |
| File tạm có thể tạo lại | Chấp nhận mất | Phục hồi bằng tái xử lý | Có thể không cần backup dài hạn |
| Cấu hình ứng dụng/IaC | Theo mỗi commit | Tự triển khai lại được | Git được bảo vệ, backup secrets và state riêng |
| ECS host boot disk | Theo thay đổi cấu hình | Thường cần khởi động lại nhanh | Golden image, snapshots và recovery plan |
| Lịch sử audit/compliance | Không mất những sự kiện bắt buộc | Khôi phục có thể chậm hơn | Retention bất biến, phân quyền độc lập, kiểm tra toàn vẹn |

Các giá trị ở bảng là **định hướng định tính**, không được coi là yêu cầu mặc định. Doanh nghiệp phải xác định RPO/RTO riêng cho mỗi luồng nghiệp vụ, bao gồm tính nhất quán giữa DB, OSS và hàng đợi sự kiện.

## 4. Điều gì xảy ra trong từng loại sự cố?

| Sự cố | Snapshot | Replica/CRR | Backup có lịch sử độc lập |
| --- | --- | --- | --- |
| ECS disk bị hỏng logic trước patch | Snapshot trước patch có thể rollback disk | Sai thay đổi có thể sang secondary | Chọn recovery point trước patch |
| Xóa một OSS object | Cơ chế ECS snapshot không áp dụng | Nếu replication copy delete, đích cũng xóa | Restore phiên bản/backup trước khi xóa |
| OSS object bị ghi đè bằng ciphertext | Không có snapshot OSS tương ứng | Ciphertext mới có thể lan đến đích | Chọn phiên bản trước mã hóa/backup sạch |
| RDS database bị `DROP TABLE` | Snapshot/data backup trước lỗi có thể hữu ích | Replica thường nhận DDL xóa | Restore backup + logs đến trước sự cố |
| Mất cả Availability Zone | Snapshot ở vùng sẵn sàng theo đặc tính dịch vụ, cần phục hồi compute | Secondary ở zone khác có thể failover | Backup/restore ở zone khác khi có hạ tầng |
| Mất toàn region | Snapshot chỉ ở region nguồn không đủ | Cross-region replica có thể phục vụ khi failover | Cross-region backup + IAM/KMS + DR runbook |
| Credential cloud bị chiếm | Snapshot cùng quyền có thể bị xóa | Replica cùng principal có thể bị xóa/sửa | Giảm blast radius bằng account/role/immutability tách biệt |
| CMK bị disable/delete | Disk/snapshot mã hóa có thể không đọc được | Bản sao mã hóa cũng cần key hợp lệ | Backup mã hóa cũng cần key có thể phục hồi |

**Kết luận thiết kế:** để chống cả **regional disaster** và **logical corruption/ransomware**, thường cần **replication cho tính sẵn sàng** kết hợp **backup có thời điểm lưu, quyền và retention độc lập**. Snapshot gần release vẫn rất hữu ích cho sửa lỗi nhanh, nhưng không thể thay các lớp còn lại.

## 5. ECS snapshot: lựa chọn nhanh cho disk và thay đổi hệ điều hành

### 5.1. Cơ chế và phạm vi

Alibaba Cloud **ECS Snapshot** tạo điểm chụp cho system disk hoặc data disk. Có thể tạo **manual snapshot**, **automatic snapshot policy**, snapshot groups nhất quán giữa nhiều disk và copy snapshot sang region khác.

Tài liệu ECS cập nhật **29/10/2026** nêu snapshot single disk mặc định là **crash-consistent**: chỉ gồm dữ liệu đã ghi xuống disk, **không gồm dữ liệu còn trong memory**. Nếu database/file system yêu cầu tính nhất quán ở tầng ứng dụng, cần snapshot theo chế độ application-consistent hoặc phối hợp quiesce/flush theo hỗ trợ.

#### Ví dụ trước khi cập nhật Spring Boot

1. Xác nhận ECS instance, disk ID, region, môi trường, file/config cần giữ và thời gian thay đổi.
2. Kiểm tra application còn ghi vào disk nào: system disk, data disk, local disk, mounted NAS hay OSS.
3. Với dữ liệu đang được ghi, phối hợp flush/quiesce hoặc snapshot consistency group theo đúng khả năng hỗ trợ.
4. Trong **ECS Console → Snapshots**, tạo snapshot cho disk phù hợp, ghi lại snapshot ID và thời điểm hoàn thành.
5. Kiểm tra trạng thái `Available` trước khi tiến hành cập nhật nguy hiểm.
6. Khi rollback, cân nhắc tạo **disk mới từ snapshot** để kiểm chứng trước, hoặc dùng rollback trực tiếp có kế hoạch downtime/backup phần ghi mới.

```mermaid
flowchart LR
  Disk["ECS system/data disk"] --> S0["Snapshot S0 trước thay đổi"]
  Disk --> Patch["Patch / Deploy"]
  Patch -->|"Thành công"| Keep["Tiếp tục, giữ S0 theo retention"]
  Patch -->|"Lỗi"| Verify["Tạo disk test từ S0 + verify"]
  Verify --> Recovery["Thay disk / rollback có kiểm soát"]
```

**Lưu ý:** snapshot disk không tự chứa dữ liệu ở RDS/OSS; tạo snapshot ECS trước release không có nghĩa DB giao dịch cũng được chụp tại cùng một thời điểm. Với nhiều disk của cùng một ứng dụng, dùng snapshot-consistent group phù hợp thay vì chụp từng disk ở các thời điểm không đồng bộ.

### 5.2. Incremental snapshot và lịch sử

ECS snapshot có cơ chế lưu trữ incremental để tối ưu dung lượng và thời gian. Tuy nhiên **xóa một snapshot cần hiểu cơ chế dữ liệu phụ thuộc** do dịch vụ quản lý; không tự suy từ “incremental” rằng snapshot mới sẽ vô dụng chỉ vì snapshot cũ bị xóa. Dịch vụ snapshot quản lý quan hệ block theo cơ chế của nó; người dùng phải tuân thủ retention và không xóa bản được chỉ định cho compliance.

Thực hành:

- Dùng **automatic snapshot policy** theo RPO của disk, không trông chờ người vận hành nhớ bấm nút.
- Cấu hình retention theo nhu cầu; kiểm tra snapshot phải thực sự tạo thành công, không chỉ policy đang bật.
- Cân nhắc bảo vệ những snapshots quan trọng khỏi xóa vô tình bằng chính sách quyền và cơ chế được hỗ trợ.
- Theo dõi chi phí snapshot lưu trữ; full/copy/cross-region copy có cách tính khác nhau.

### 5.3. Copy snapshot sang region khác không đồng nghĩa thành backup độc lập tuyệt đối

Alibaba Cloud hỗ trợ **Copy Snapshot** cùng vùng hoặc xuyên vùng để phục hồi ngoài region. Snapshot copy có ID mới, **retention và tags của source không tự copy**, cần thiết lập ở đích và cấp quyền KMS đúng.

Tài liệu chính thức cập nhật **23/10/2026** lưu ý: snapshot copy mới **không dùng trực tiếp để rollback source disk**; thay vào đó tạo **disk** từ bản copy ở đích hoặc theo workflow phù hợp. Với encrypted snapshot, phải chọn cơ chế encrypted copy và key hợp lệ; người không có quyền decrypt key không thể phục hồi chỉ vì snapshot đã được sao chép.

Tính độc lập vẫn cần kiểm:

- Có ở **region khác** không?
- Có do **principal/role khác** quản lý không?
- Người xóa source snapshot có thể xóa destination snapshot không?
- Key của bản copy có thể bị xóa bởi cùng một người không?
- Đã thử **create disk + mount + verify** trên môi trường DR chưa?

### 5.4. Trường hợp snapshot không nên làm lớp duy nhất

- Database có nhiều transaction: snapshot crash-consistent chưa đủ thay backup DB có logs/PITR.
- Nhiều ECS chạy cùng dịch vụ: snapshot không thay kiến trúc HA/Auto Scaling và cấu hình triển khai.
- Cần khôi phục **một file** nhỏ: ECS File Backup có khả năng restore ở mức file thuận tiện hơn.
- Cần bảo vệ dữ liệu trước tài khoản bị chiếm: snapshot trong cùng account/key domain có thể bị xóa.
- Cần tuân thủ lưu lịch sử nhiều năm: snapshot thường xuyên và chỉ trong một region chưa tự cung cấp quyền/vòng đời compliance mong muốn.

## 6. ECS asynchronous replication: giảm thời gian phục hồi sau mất zone/region

**ECS Disk Disaster Recovery** có **asynchronous replication** giữa primary ESSD và secondary ESSD ở zone hoặc region khác. Với nhiều disk liên quan, có **replication pair-consistent group** để quản lý và đồng bộ các pair theo một điểm nhất quán phù hợp.

```mermaid
flowchart LR
  A["Primary ECS/disk – Zone A"] -->|"Asynchronous replication"| B["Secondary disk – Zone/Region B"]
  A -->|"Crash/region outage"| F["Failover decision"]
  F --> B
  B -->|"Attach / Recover service"| DR["DR ECS + app"]
  DR -->|"Sau khi nguồn ổn"| Reverse["Reverse replication có kiểm soát"]
```

Tài liệu ECS **24/10/2026** mô tả **RPO mặc định 15 phút** cho cơ chế async replication; hiểu đây là mục tiêu/cấu hình của **dịch vụ disk replication đó**, không phải cam kết 15 phút cho cả ứng dụng hoặc cho OSS/RDS. Khả năng phục hồi hệ thống còn phụ thuộc việc khởi động ECS, đồng bộ app configs, RDS/OSS/event, DNS, load balancer và thực thi failover.

**Điểm yếu so với backup:**

- Dữ liệu ghi sai được replicate; secondary có thể chứa lỗi logic tương tự.
- Nếu secondary chỉ giữ bản gần nhất thì không chọn được mốc trước khi lỗi.
- Chuyển đổi đồng thời cả hai đầu hoặc failback không có quy trình có thể gây **split-brain** (hai nơi cùng nhận write).
- Secondary disk không tự chứng minh Java app, DB, OSS và external dependencies tương thích trên DR site.

**Runbook failover tối thiểu:**

1. Xác định nguồn không phục vụ và thời điểm replica last-synced; tính lượng dữ liệu có thể chưa copy.
2. Cô lập hoặc bảo đảm **primary không còn nhận writes** trước khi secondary được bật ghi; tránh split-brain.
3. Chuyển secondary sang trạng thái có thể đọc/ghi theo quy trình sản phẩm.
4. Gắn disk cho ECS DR, khôi phục cấu hình mạng, IAM/RAM, secrets, service discovery.
5. Chạy kiểm tra filesystem/application integrity, traffic smoke test và dữ liệu gần thời điểm failover.
6. Cắt ALB/DNS/traffic theo runbook; đo RTO thực tế.
7. Khi primary khôi phục, quyết định reverse replication/failback sau khi đã chọn **nguồn sự thật mới** và xử lý các writes phát sinh tại DR site.

Không thực hiện failover thử nghiệm khi production còn ghi lên primary mà chưa xác nhận cơ chế cô lập/DR testing được dịch vụ hỗ trợ.

## 7. OSS CRR và versioning: bản sao dữ liệu khác backup lịch sử

### 7.1. Cross-region replication hoạt động thế nào?

**OSS Cross-Region Replication (CRR)** tự động **bất đồng bộ** đồng bộ các thao tác đối tượng từ source bucket sang destination bucket tại region khác, với RAM role cho phép OSS thực hiện replication. Tùy rule, hệ thống có thể sao chép **creation, update, deletion**, hoặc chỉ **additions/modifications** để hạn chế lan truyền xóa.

```mermaid
flowchart LR
  App["Ứng dụng / uploader"] --> Src["OSS source bucket – Region A"]
  Src -->|"CRR async"| Dst["OSS destination bucket – Region B"]
  Dst --> Consumer["DR application / read access"]
  Src -. "Delete/overwrite tùy replication rule" .-> Dst
  Src --> Backup["Cloud Backup policy → backup vault"]
  Backup --> Hist["Historical recovery points + retention"]
```

Điểm khác biệt:

- **Bản sao CRR** nhằm giữ dữ liệu đích gần dữ liệu nguồn, phù hợp phục vụ khi mất region.
- **OSS Versioning** lưu nhiều phiên bản của cùng một object; xóa object thường tạo **delete marker** nếu versioning được bật, nên phiên bản cũ có thể phục hồi.
- **Cloud Backup OSS Backup** tạo các điểm backup có lịch và policy riêng (với phạm vi storage class được hỗ trợ).

### 7.2. Delete propagation là cấu hình quan trọng

Theo tài liệu OSS cập nhật **27/08/2026**:

| Cấu hình replication | Khi source xóa `invoice-123.pdf` | Ý nghĩa |
| --- | --- | --- |
| **Replicate delete operations: Yes** (không bật versioning) | Destination cũng xóa object | Đồng nhất dataset, **không tự bảo vệ accidental deletion** |
| **Replicate delete operations: No** | Destination giữ object đã sao chép | Giúp tránh đồng bộ thao tác xóa, nhưng update sai vẫn có thể lan |
| **Replicate delete marker** (bật versioning) | Destination nhận delete marker, GET hiện hành có thể 404 | Có thể còn historical versions nếu chưa bị xóa vĩnh viễn |
| **Do not replicate delete markers** | Source xóa logic, destination không tạo delete marker đó | Phù hợp nhiều kịch bản DR; vẫn phải kiểm tra version history |
| **Replicate permanent version deletion** | Version tương ứng ở đích bị xóa vĩnh viễn | Rủi ro lớn nếu người dùng xóa nhầm version |
| **Do not replicate permanent version deletion** | Version đích không bị xóa theo thao tác đó | Tách nguy cơ xóa phiên bản, cần policy retention riêng |

**Lưu ý:** cấu hình versioning, lịch sử replication và delete markers có nhiều tổ hợp; không chỉ nhìn một cờ “Replication Enabled”. Trước khi bật CRR cho dữ liệu đang có, quyết định có **replicate historical data** không, vì việc copy dữ liệu cũ có thể ghi đè object cùng tên ở destination; nên dùng versioning tại hai bucket và kiểm tra namespace/owner.

Ngay cả khi tắt đồng bộ xóa, **ghi đè nội dung độc hại vẫn có thể được sao chép** vì đó là thao tác modify. Một backup có retention độc lập mới cung cấp một tuyến khôi phục có thể chọn thời điểm trước khi nội dung sai được ghi.

### 7.3. Versioning không tự tạo ranh giới độc lập

Với OSS Versioning, upload cùng key tạo version mới và giữ bản cũ; một request xóa thông thường có thể tạo delete marker. Có thể khôi phục bằng cách **copy version lịch sử thành version hiện hành**, hoặc xử lý delete marker phù hợp.

Nhưng:

- Người có quyền `oss:DeleteObjectVersion` có thể **xóa vĩnh viễn version cụ thể**.
- Lifecycle `NoncurrentVersionExpiration` có thể xóa các phiên bản cũ sau thời gian cấu hình.
- Cùng principal có thể thay policy/versioning hoặc xóa nhiều dữ liệu nếu quyền quá rộng.
- Tất cả phiên bản vẫn thuộc cùng phạm vi bucket/account/region, không tự bảo vệ sự cố mất toàn region.
- Mỗi phiên bản được tính phí lưu trữ; retention dài cần cân bằng compliance với chi phí.

Đối với lưu trữ cần WORM, đánh giá **OSS Object Lock** hoặc **Cloud Backup Immutable Backup** theo điều kiện của từng sản phẩm; không coi OSS Versioning là một cơ chế bất biến tương đương.

### 7.4. Mô phỏng xóa nhầm object

Giả sử source bucket có `invoices/invoice-123.pdf`:

1. Bật versioning trên bucket test; bật CRR sang bucket test khác region với rule đã đọc kỹ.
2. Upload version A của file giả, xác nhận destination đã nhận nội dung; ghi source/destination version IDs.
3. Upload version B, đo thời gian destination nhận update.
4. Xóa object **không chỉ định version ID** trong source bucket test.
5. Xem GET hiện hành ở hai bucket, danh sách delete markers/versions và replication logs.
6. Khôi phục A qua **copy historical version** và kiểm tra checksum.
7. Nếu có Cloud Backup OSS, khôi phục từ recovery point trước khi xóa vào một prefix/bucket thử nghiệm để so sánh.

Chỉ chạy trên bucket giả lập do bạn quản lý. Không thử xóa version thật của hóa đơn để chứng minh backup.

## 8. Cloud Backup: backup quản lý theo policy và những giới hạn thực tế

**Alibaba Cloud Cloud Backup** là dịch vụ sao lưu và khôi phục, cung cấp backup policy, backup vault, khả năng phục hồi và quản trị dữ liệu cho nhiều nguồn, bao gồm ECS files, ECS instances, NAS, OSS, cơ sở dữ liệu tự quản và một số hạ tầng khác.

### 8.1. Phân biệt các chế độ Cloud Backup

| Chế độ | Cơ chế bảo vệ chính | Điểm cần lưu ý |
| --- | --- | --- |
| **ECS File Backup** | Backup file/folder qua client vào backup vault | Phục hồi theo file/recovery point; có software/storage fee và điều kiện client |
| **ECS Instance Backup** | Backup instance **dựa trên ECS snapshots** | Được Cloud Backup điều phối chính sách, restore/clone instance; không tách hoàn toàn khỏi snapshot backend |
| **ECS Database Backup** | Backup DB tự quản trên ECS theo cơ chế được hỗ trợ | Cần biết engine/version, consistency và log-chain |
| **OSS Backup** | Backup OSS objects thuộc loại lưu trữ được hỗ trợ vào vault | Phạm vi object class/ACL có giới hạn; kiểm tra điểm backup thật |
| **NAS/On-premises backup** | Backup từ nguồn file/VM khác vào vault | Khả năng agent, bandwidth, encryption và restore khác nhau |

**Cảnh báo quan trọng:** `Cloud Backup ECS Instance Backup` **không cần tự tạo vault như file backup** ở cách triển khai hiện hành; nó sử dụng ECS Snapshot service, có thể tính **Cloud Backup software usage fee** và **snapshot storage/replication fees**. Vì thế cần gọi chính xác **backup được điều phối** thay vì tự động coi nó là “bản copy độc lập khỏi snapshot”.

Tài liệu ECS backup cập nhật **11–14/08–10/2026** nêu khả năng backup instance theo điểm và khôi phục cả instance/disk; giới hạn với **local disks**. Nếu dữ liệu nằm trên local disk, cần phương án bảo vệ file hoặc database riêng, không kỳ vọng instance snapshot tự bao gồm.

### 8.2. OSS Backup có giới hạn loại object

Theo tài liệu **Cloud Backup OSS Backup** hiện hành:

- Cloud Backup chỉ hỗ trợ bucket/object trong các storage class **Standard** và **Infrequent Access (IA)**; các object thuộc Archive, Cold Archive, Deep Cold Archive không được hỗ trợ bởi luồng backup này.
- Khi restore một object IA, object có thể được restore thành **Standard**.
- **Object ACL không được Cloud Backup sao lưu/khôi phục**; sau restore cần áp lại bucket/object access policy theo thiết kế.
- Backup plan miễn phí dùng thử (nếu kích hoạt theo mẫu trên console) có thể tự dừng khi hết thời gian thử nghiệm; phải kiểm tra trạng thái lịch backup và chính sách thanh toán.

Không tuyên bố “đã bật OSS Backup là tất cả buckets/versions/ACLs đã an toàn” trước khi kiểm kê object class, số object, recovery points và thử tải một file sau restore.

### 8.3. Backup vault, retention và immutability

Với các kiểu backup dùng vault, nên quản lý:

- **Backup policy:** nguồn nào, lịch chạy, retention, full/incremental, archive theo nhu cầu.
- **Vault:** nơi giữ recovery points, quyền truy cập, loại vault, region, encryption/key và khả năng copy cross-region.
- **Restore permissions:** role nào chỉ được xem/list/restore; role nào có quyền delete hoặc sửa policy.
- **Backup health:** latest successful backup, age of latest recovery point, failed jobs, dung lượng, chi phí và restore test.

**Cloud Backup Immutable Backup** dựa trên nguyên tắc **WORM (write once, read many)**. Tài liệu cập nhật **21/06/2026** nêu: sau khi bật ở loại vault/policy được hỗ trợ, các backup points không thể sửa/xóa trong retention, kể cả người có quyền thông thường; **không thể tắt** tính năng sau khi bật.

Những giới hạn cần kiểm tra:

1. Không phải mọi vault và policy đều hỗ trợ immutable; một số loại vault trial/backup class bị loại trừ.
2. Với **ECS Instance Backup Policy**, tính bất biến áp dụng cho **backup points mới**, không tự lock các điểm cũ.
3. Với **general/database vault** đủ điều kiện, bật immutable có thể lock cả điểm cũ và mới theo tài liệu.
4. Cần lựa chọn retention cẩn thận: không thể xóa sớm để giảm chi phí khi đã lock, nhưng sau khi hết hạn dữ liệu vẫn có thể tự động bị xóa.
5. Nếu dùng encryption CMK do doanh nghiệp quản lý, vẫn phải giữ key khả dụng suốt retention và cả giai đoạn phục hồi.

**Immutable không phải backup độc lập hoàn hảo.** Nó giảm rủi ro xóa/chỉnh sửa, nhưng chưa tự bảo đảm dữ liệu không bị ghi sai *trước khi backup*, chưa giải quyết lỗi cấu hình nguồn, key loss, region outage hoặc không có restore pipeline.

## 9. RDS MySQL: replication/HA khác data backup, log backup và PITR

### 9.1. HA và read replica

Một RDS MySQL instance có thể dùng **High-availability Edition**, replicas hoặc cơ chế failover/đọc tùy edition. **Bản sao database** hỗ trợ high availability/scale read. Nhưng SQL hợp lệ, chẳng hạn:

```sql
-- Chỉ là ví dụ sai sót có thể xảy ra; KHÔNG chạy trên dữ liệu thật.
DELETE FROM shopdb.orders WHERE created_at < '2026-11-01';
```

có thể được truyền tới replica theo replication. Nếu điều kiện WHERE sai, replica có thể mất dữ liệu cùng nguồn. **DB replica không phải một bản backup lịch sử**.

### 9.2. Data backup và log backup

ApsaraDB RDS for MySQL cung cấp:

- **Data backup**: khôi phục về một điểm backup, tùy cấu hình có thể là physical, logical hoặc snapshot-based.
- **Log backup**: lưu các thay đổi trong binlog/log chain để hỗ trợ **point-in-time recovery (PITR)** trong cửa sổ giữ backup, khi engine và cấu hình đáp ứng điều kiện.
- **Manual backup**: tạo mốc trước migration, major release hoặc thao tác rủi ro.
- **Cross-region backup**: sao chép backup datasets sang region khác theo hỗ trợ; không tự thay chính sách backup nguồn.

```mermaid
flowchart TD
  RDS["RDS MySQL primary"] --> Data["Full / data backup tại T0"]
  RDS --> Logs["Continuous / incremental log backups"]
  Data --> Recovery["Restore vào instance phù hợp"]
  Logs --> Recovery
  Recovery --> Target["Recovery point T* giữa các lần data backup"]
  Data --> Cross["Cross-region backup copy nếu bật"]
  Logs --> Cross
```

Ví dụ:

```text
02:00  Data backup thành công
02:00–10:04  Log backups liên tục và còn trong retention
10:05  DROP TABLE do thao tác nhầm
10:06  Phát hiện sự cố

Điểm khôi phục mong muốn: 10:04:59 (trước lệnh DROP)
Cách thực hiện: restore dữ liệu tại mốc phù hợp bằng data + logs/PITR
                 vào instance tách biệt; xác minh và hòa giải giao dịch.
```

Điều kiện là log chain thực sự đủ và PITR được hỗ trợ/bật. Nếu chỉ có backup dữ liệu lúc 02:00 mà không có log phù hợp, RPO thực tế có thể mất các thay đổi sau 02:00.

**Không coi việc restore là nút Undo database.** Nếu sau 10:05 khách hàng đã tạo đơn hàng mới, dùng DB phục hồi trước 10:05 làm production ngay có nguy cơ mất đơn mới. Thực hành tốt là restore tới **instance mới/cô lập**, xác định dữ liệu bị mất và **hòa giải** với những thay đổi hợp lệ phát sinh sau sự cố.

### 9.3. Cross-region backup không đồng nghĩa DB replica

Theo tài liệu RDS MySQL cập nhật **16/09/2026**, **cross-region backup**:

- Không bật mặc định; phải cấu hình nguồn, region đích, backup retention và tùy chọn cross-region log backup.
- Dựa trên việc sao chép các backup của chính sách mặc định; **không tạo một lịch data backup độc lập**.
- Có thời gian sao chép, network lag và giới hạn tuyến giữa các regions.
- Có cách restore khác nhau theo instance type/cloud disk, edition và TDE.
- Không nên coi bản copy là sẵn sàng phục vụ traffic ngay; vẫn cần thời gian khởi tạo/restore database, network và ứng dụng.

Trang tài liệu có các điều kiện restore phụ thuộc loại disk, TDE và vùng; trước khi dựa vào cross-region copy cho DR, **phải thử khôi phục theo đúng tổ hợp instance đang dùng**.

### 9.4. Sao lưu DB độc lập hơn như thế nào?

Nếu mục tiêu giảm phụ thuộc vào một instance hoặc quyền admin trong cùng môi trường, có thể bổ sung:

- Database backup có lịch và retention riêng, được quản lý bởi **Cloud Backup/Database Backup** theo nguồn/engine hỗ trợ.
- Logical export như `mysqldump` vào nơi lưu trữ tách quyền, có kiểm soát và kiểm thử import/consistency; chỉ chọn khi phù hợp kích thước DB và RPO.
- Backup/copy sang region/account khác theo chính sách và khả năng sản phẩm, dùng quyền/keys tách biệt.

Một **logical dump** ở OSS cùng account nhưng bucket có quyền xóa tràn lan **chưa độc lập đủ** trước compromise. Một **cross-region backup** dưới cùng policy có thể giảm rủi ro mất region, nhưng không tự tăng khả năng chống việc cùng administrator vô hiệu hóa mọi backup. Cần kiến trúc quyền, retention, immutability và drills.

## 10. Đánh giá mức độc lập bằng các failure domains

### 10.1. Năm chiều kiểm chứng

```text
Dữ liệu có backup, nhưng:
  [ ] Bản copy nằm khác fault domain (AZ/region/account theo mục tiêu)?
  [ ] Source admin có quyền xóa/disable backup hoặc KMS key không?
  [ ] Backup giữ nhiều thời điểm trước sự cố logic không?
  [ ] Tài khoản/region/key đích vẫn dùng được khi nguồn bị chiếm hoặc outage?
  [ ] Restore test đã chạy đến mức dịch vụ hoạt động với dữ liệu đúng chưa?
```

Nếu câu trả lời nào là **không**, ghi rõ **rủi ro còn lại** và kế hoạch giảm thiểu. Không dùng tính từ “độc lập” như một lời bảo đảm tuyệt đối.

### 10.2. Mô hình 3-2-1-1-0 trong cloud

Một nguyên tắc thiết kế hữu ích là **3-2-1-1-0**:

- **3**: có ít nhất ba bản/cấp dữ liệu để khôi phục trong phạm vi thiết kế (gồm dữ liệu sản xuất).
- **2**: có hai cơ chế hoặc failure domains độc lập phù hợp, thay vì tất cả bản chỉ phụ thuộc vào một chuỗi xóa.
- **1**: một bản ở ngoài site/region nguy cơ cao.
- **1**: một bản **immutable** hoặc offline/logically air-gapped theo khả năng sản phẩm.
- **0**: không có lỗi **chưa xử lý trong kết quả xác minh backup/restore** (mục tiêu kiểm soát, không phải khẳng định hệ thống không bao giờ lỗi).

Trong cloud, “hai loại media” truyền thống có thể được diễn giải thận trọng thành **hai failure domains hoặc cơ chế phục hồi**; không được tùy tiện tuyên bố hai object trong cùng bucket đáp ứng mục tiêu này.

Ví dụ áp dụng cho hệ thống `order-service`:

```mermaid
flowchart TB
  App["Spring Boot order-service"] --> RDS["RDS MySQL primary – Region A"]
  App --> OSS["OSS invoices – Region A"]
  App --> ECS["ECS app/data disk – Region A"]
  RDS --> HA["RDS HA/read replica theo edition"]
  RDS --> RDSBackup["Data + log backups / PITR"]
  RDSBackup --> CR["Cross-region backup nếu hỗ trợ"]
  OSS --> CRR["OSS CRR – Region B"]
  OSS --> OSSBackup["OSS Cloud Backup → vault/recovery points"]
  ECS --> Snap["ECS snapshots + copy Region B"]
  ECS --> FileBackup["ECS File Backup / vault nếu cần file-level restore"]
  OSSBackup --> Protect["Retention + IAM isolation + immutable nếu đủ điều kiện"]
  FileBackup --> Protect
  CR --> DR["Isolated DR restore test"]
  CRR --> DR
  Protect --> DR
  Snap --> DR
```

Bản này có nhiều lớp bổ trợ. Không nhất thiết kích hoạt mọi tính năng cho mọi tài nguyên: chọn theo giá trị dữ liệu, chi phí và rủi ro. Riêng **RDS** không thể chỉ dùng ECS snapshot của host ứng dụng để bảo vệ DB managed; **OSS** không được bảo vệ bởi snapshot của ECS.

## 11. Thiết kế chính sách theo ba workload thực tế

### 11.1. Workload A – Order database cần PITR

**Yêu cầu mẫu:** mất dữ liệu tối đa chấp nhận được ngắn (do nghiệp vụ quyết định), có thể khôi phục vài giờ, phải giữ bằng chứng tài chính theo retention.

Thiết kế gợi ý:

1. Cấu hình RDS MySQL data backup và log backup/PITR trong cửa sổ giữ dữ liệu phù hợp.
2. Dùng RDS HA/replica theo SLA để cải thiện continuity, không dùng replica thay backup.
3. Nếu cần DR ngoài region, bật cross-region backup khi engine/region/edition hỗ trợ; kiểm tra điều kiện cross-region log backups.
4. Bảo vệ backup permissions, key management, giữ audit và backup retention.
5. Lên lịch **restore-to-new-instance drill** hàng tháng/quý theo độ quan trọng; dùng dữ liệu kiểm thử hoặc dữ liệu đã che/mask hợp pháp.
6. Sau restore, chạy consistency test dữ liệu, số đơn hàng, payment events và outbox records.

### 11.2. Workload B – OSS invoices cần chống xóa nhầm

**Yêu cầu mẫu:** truy cập nhanh cho khách hàng tại region B khi A gặp sự cố, nhưng vẫn phải phục hồi một hóa đơn trước khi bị ghi đè.

Thiết kế gợi ý:

1. OSS bucket ở region A có private access và versioning.
2. CRR sang region B, chọn delete/delete-marker policy theo threat model, không vô điều kiện replicate permanent deletions.
3. Dùng Cloud Backup OSS Backup cho các object classes được hỗ trợ, giữ recovery points theo compliance.
4. Nếu cần bất biến, dùng khả năng WORM/immutable thực sự phù hợp loại vault/bucket và kỳ retention.
5. Phân quyền: app role có quyền upload/download nghiệp vụ, không mặc nhiên được xóa historical versions và vault backups.
6. Tập thử khôi phục object từ version cũ **và** từ backup vault vào prefix/bucket staging, so checksum và ACL sau restore.

### 11.3. Workload C – ECS application server có thể tái tạo

**Yêu cầu mẫu:** host Java Spring Boot không lưu dữ liệu khách hàng dài hạn trên local disk; deploy lại được từ image và IaC.

Thiết kế gợi ý:

1. Đặt app artifact và manifests trong registry/Git được bảo vệ, secrets ở kho phù hợp.
2. Chụp ECS system/data disk snapshots trước các thay đổi OS/rủi ro cao, tự động snapshot nếu cần RPO ở mức disk.
3. Nếu có state file quan trọng, dùng **ECS File Backup** cho file-level restore và vault phù hợp.
4. Nếu yêu cầu DR host-level nhanh, cân nhắc ECS async replication/Cloud Backup ECS Instance Backup nhưng kiểm tra đúng chi phí và failure domain.
5. Cấp KMS keys, RAM roles, cấu hình mạng và script bootstrap có thể tái tạo ở region DR.

**Khi app stateless:** đôi khi dựng mới instance từ IaC và khôi phục RDS/OSS mới là đường DR hợp lý hơn sao chép toàn bộ disk. Tuy nhiên phải kiểm tra session files, uploaded files, scheduled jobs và logs trước khi gọi app là stateless.

### 11.4. Bảng policy minh họa

| Nguồn | Khôi phục nhanh | Backup lịch sử | Vùng lưu tối thiểu | Kiểm tra |
| --- | --- | --- | --- | --- |
| RDS orders | RDS HA/replica phù hợp | Data+log/PITR, cross-region backup | Theo RTO/RPO và quy định dữ liệu | Restore đến mốc ngay trước lỗi giả lập |
| OSS invoices | CRR sang region khác nếu cần | Versioning + Cloud Backup OSS (đúng storage class) | Region nguồn + vùng DR/vault phù hợp | Restore version cũ, verify hash/ACL |
| ECS disk | Snapshot / instance backup | ECS File Backup nếu cần file-level | Snapshot region + offsite copy theo risk | Tạo disk từ snapshot; restore file test |
| IaC/secret metadata | Repo/registry redundancy | Backup repo/state, key escrow theo chính sách | Khác failure domain khi cần | Rebuild environment từ đầu |
| Audit log | Log service sẵn sàng | Immutable retention/archive theo yêu cầu | Không cùng đường xóa với app | Truy vấn được thời gian sự cố |

Các lựa chọn ở bảng cần được tinh chỉnh theo **giới hạn chính sách backup, key management và vùng khả dụng** của từng tài khoản Alibaba Cloud.

## 12. Quy trình triển khai và nghiệm thu backup/DR

### 12.1. Tiền kiểm: lập danh mục tài sản

Tạo bảng từ tài nguyên thật:

| Trường cần ghi | Ví dụ dữ liệu |
| --- | --- |
| Asset ID | ECS DiskId / OSS bucket / RDS InstanceId |
| Account / Region / AZ | Prod account, Region A, Zone A |
| Owner và nghiệp vụ | order-service, invoices, finance |
| Loại state | transactional DB, immutable documents, regenerate-able cache |
| RPO / RTO mục tiêu | Do owner nghiệp vụ phê duyệt |
| Cơ chế | snapshot / CRR / vault backup / PITR |
| Recovery point cuối | Timestamp chính xác đã kiểm tra |
| Retention | Policy và thời gian giữ bản thực tế |
| Key và principal | KMS key ID, role có thể restore |
| Vị trí DR và phụ thuộc | Region B, VPC, DNS, registry, secrets |
| Lần restore test gần nhất | Ngày, kết quả và thời gian phục hồi |

Không đánh giá bằng “Enabled” một lần rồi bỏ qua. Mỗi đêm/tuần phải kiểm tra **recency của recovery point**, số job thất bại và sự tồn tại của tài nguyên backup.

### 12.2. Các lớp nghiệm thu

1. **Policy check:** nguồn thật đã liên kết đúng lịch backup/replication chưa?
2. **Recovery point check:** có backup point hoàn tất đúng giờ, đủ loại dữ liệu, không còn lỗi không xử lý?
3. **Integrity check:** checksum/file count và khả năng giải mã bằng role được cấp quyền.
4. **Restore check:** tạo mới ECS disk, OSS file/bucket hoặc RDS instance test và chạy kiểm tra chức năng.
5. **Security check:** app production không có quyền xóa backup vault/immutable copies, IAM audit và KMS key khả dụng.
6. **DR switch check:** DNS, ALB, IAM, VPC, secrets, container registry và service dependencies hoạt động ở site đích.
7. **Evidence:** lưu ticket/restore ID, kết quả SQL/HTTP, timestamp và thời gian phục hồi thực tế.

**Nghiệm thu cuối là ứng dụng khôi phục đúng dữ liệu**, không chỉ backup job trả `Success`. Database restore có thể xong nhưng ALB routing/secret/payment API ở DR site sai, làm RTO vượt mục tiêu.

## 13. Runbook khôi phục theo từng loại sự cố

### 13.1. Xóa nhầm một OSS object

**Mục tiêu:** trả lại hóa đơn đã xóa mà không tác động các hóa đơn khác.

1. Xác định bucket, region, object key, thời điểm xóa và khả năng key đó còn version history.
2. Nếu versioning bật: liệt kê versions/delete markers, kiểm tra version trước sự cố, **copy version lịch sử thành version mới** trong bucket/prefix test.
3. Nếu không còn version: tìm recovery point gần nhất trong Cloud Backup OSS Backup (nếu có), xác định storage class có được hỗ trợ.
4. Khôi phục vào **prefix/bucket staging** trước, kiểm tra nội dung/hash, mã hóa, ACL, metadata và quyền truy cập.
5. Chuyển bản đúng vào vị trí production bằng thao tác có audit, xác minh ứng dụng Spring Boot tải được.
6. Kiểm tra liệu CRR đã replicate thao tác xóa không; điều chỉnh delete policy nếu đây là lỗ hổng thiết kế.

Không xóa delete marker hoặc historical version trên production khi chưa hiểu hậu quả; phục hồi bằng copy thường an toàn hơn.

### 13.2. ECS bị lỗi sau cập nhật phần mềm

**Mục tiêu:** khôi phục disk/instance mà hạn chế mất dữ liệu mới.

1. Dừng hoặc cô lập instance hỏng nếu tiếp tục ghi có thể làm dữ liệu thêm sai; xác định app state nằm ở disk hay RDS/OSS.
2. Chọn ECS snapshot/Cloud Backup recovery point **trước khi lỗi**; ghi DiskId/SnapshotId, encryption status.
3. Ưu tiên **tạo disk/instance test từ snapshot** và mount/read-only để kiểm tra, thay vì rollback đè ngay dữ liệu production.
4. Kiểm tra filesystem và bản ghi ứng dụng; nếu là Java service stateless, cân nhắc deploy lại từ image thay vì rollback toàn OS.
5. Thực hiện cutover hoặc rollback theo quy trình sản phẩm, theo dõi ALB health/ARMS 5xx.
6. Hòa giải các file/transactions được tạo sau recovery point nếu có; lưu bằng chứng kết quả.

**Chú ý:** rollback disk sẽ ghi đè dữ liệu hiện tại trên disk khi thao tác áp dụng, có thể làm mất các writes sau snapshot. Cần giữ bản hiện tại hoặc tạo snapshot bổ sung nếu phù hợp.

### 13.3. RDS bị xóa/sửa sai dữ liệu

**Mục tiêu:** lấy lại bảng/rows đúng mà không làm mất giao dịch hợp lệ mới.

1. Ghi lại thời điểm sai và RDS engine/instance, dừng job gây lỗi; bảo vệ binlog/log backup.
2. Xác định recovery point trước lỗi, kiểm tra PITR hoặc backup chain trong retention.
3. Restore vào **new instance** cô lập hoặc môi trường phục hồi phù hợp với RDS tính năng đang dùng.
4. Kiểm tra checksum, row count, dữ liệu nghiệp vụ, khóa chính/foreign keys và schema.
5. Nếu production tiếp tục nhận giao dịch sau lỗi, viết kế hoạch **reconcile** dữ liệu; không đổi thẳng connection string sang bản cũ gây mất đơn.
6. Thực hiện repair/forward fix hoặc cutover có kiểm soát, giữ audit và xác minh RPO/RTO.

RDS MySQL có nhiều phương thức restore tùy engine/disk; không tự động overwrite source instance nếu phương thức restore sản phẩm tạo instance mới. Kế hoạch phải kiểm chứng endpoint, account, timezone và application compatibility sau restore.

### 13.4. Mất region và chuyển qua DR site

**Mục tiêu:** duy trì service ở region B.

1. Xác nhận incident và nguồn sự thật; quyết định failover theo owner/on-call, không tự khởi động hai writable databases thiếu fencing.
2. Kiểm tra secondary/last replicated time hoặc recovery point ngoài region nguồn; tính **data loss window**.
3. Khởi tạo/khôi phục RDS, OSS, ECS/ACK services ở region B theo thứ tự phụ thuộc.
4. Phân quyền RAM/KMS và kết nối VPC/ALB/DNS/registry/secrets; kiểm tra external callbacks và payment webhooks.
5. Chạy functional smoke test, đối chiếu số đơn/hóa đơn, metrics p95/error rate.
6. Chuyển traffic, giám sát và cập nhật trạng thái incident.
7. Khi region A ổn lại, lập **failback plan** có reconciliation và chống split-brain.

Một secondary disk có dữ liệu được đồng bộ chưa chắc đáp ứng RTO toàn ứng dụng nếu còn phải dựng lại network, cluster, database hoặc các integrations.

## 14. Kiểm thử khôi phục: bài học từ một timeline cụ thể

Giả sử:

```text
09:00  ECS snapshot S9, RDS data backup D9
09:50  OSS hóa đơn A được tạo
10:00  RDS log backup vẫn hoạt động; OSS CRR đã đồng bộ A
10:05  User xóa hóa đơn A (theo policy có propagate delete)
10:07  Bug ghi sai 300 rows trong RDS
10:09  Primary region không truy cập được

Các mục tiêu khác nhau:
- Khôi phục hóa đơn A: cần version/backup trước 10:05
- Khôi phục 300 rows đúng: cần RDS PITR trước 10:07 rồi reconcile
- Khởi chạy app ở region B: cần CRR/replica + infra/identity/route
```

| Câu hỏi | Trả lời thiết kế |
| --- | --- |
| Có thể dùng ECS S9 để phục hồi hóa đơn OSS không? | Không; snapshot của ECS disk không bao gồm object nằm trong OSS |
| CRR ở B có chắc còn A không? | Không nếu delete được replicate và không có version/recovery point phù hợp |
| RDS replica có thể giúp khôi phục 300 rows không? | Không bảo đảm vì update sai có thể đã lan tới replica |
| RDS log backup có thể giúp không? | Có nếu PITR được bật/hỗ trợ, logs đủ và restore về mốc trước bug |
| Mất vùng A có làm backup ở B vô dụng không? | Không nhất thiết; phải có backup/keys/permissions/restore infrastructure tại B |
| Có thể phục hồi toàn hệ thống chỉ với một snapshot 09:00 không? | Không bảo đảm; DB/OSS/RDS/Event có các thời điểm và cơ chế riêng |

### 14.1. Sai lầm khi chọn "bản mới nhất"

Sau ransomware hoặc xóa nhầm, **bản mới nhất có thể đã hỏng**. Ưu tiên xác định **last known good recovery point** bằng bằng chứng: timestamps, app logs, SQL consistency, checksum, object version và mẫu nghiệp vụ.

Trong restore runbook nên có:

- **Incident timestamp** và timezone cố định (UTC).
- **Timestamps của recovery points** đã hoàn tất chứ không chỉ thời gian backup bắt đầu.
- Kết quả **integrity check** trước khi promote.
- Người duyệt khi có nguy cơ ghi đè/mất giao dịch.
- Phương án khôi phục **một phần** đối với rows/objects thay vì restore cả hệ thống nếu có thể.

## 15. Bảo mật và chống ransomware trong kiến trúc backup

### 15.1. Tách quyền tạo dữ liệu và xóa dữ liệu phục hồi

Áp dụng RAM least privilege:

| Role | Nhu cầu | Không nên được phép |
| --- | --- | --- |
| `order-service` | Đọc/ghi đơn hàng, upload/download OSS theo prefix | Xóa mọi snapshot/vault, `kms:ScheduleKeyDeletion`, quản lý backup policy |
| `backup-operator` | Tạo/kiểm tra job backup và restore test | Sửa application data production không cần thiết |
| `security-auditor` | Xem cấu hình/ActionTrail/log | Ghi đè hoặc xóa recovery points |
| `DR-operator` | Khôi phục theo runbook và change approval | Tự xoá độc lập tất cả backup để giải phóng chi phí |
| `key-admin` | Quản lý KMS lifecycle theo quy trình | Mặc nhiên đọc plaintext tất cả dữ liệu |

**Một lỗi thường gặp:** source account root/administrator có thể thay cả backup policy, xóa snapshot, đổi retention và disable CMK. Backup tại region khác nhưng cùng quyền admin **chưa đủ** chống account compromise. Cần giới hạn quyền quản trị, tách account/role khi khả năng sản phẩm cho phép, MFA, approval và backup immutability phù hợp.

### 15.2. Immutability và retention

- **OSS Object Lock/WORM** áp dụng cho objects theo điều kiện hỗ trợ của OSS; chính sách lưu giữ phải xét loại bucket và trạng thái versioning.
- **Cloud Backup Immutable Backup** lock backup points của vault/policy được hỗ trợ; phạm vi, đối tượng cũ/mới và thời gian giữ khác nhau.
- Không tăng retention hoặc bật immutable trên production mà chưa dự toán chi phí, vì có cấu hình **không thể tắt** trong thời hạn.
- Bảo vệ **KMS keys** lâu hơn hoặc ít nhất suốt thời gian mọi recovery point cần được giải mã; thu hồi key có thể làm cả backup bất khả dụng.

### 15.3. Quan sát và cảnh báo

Tập trung vào cảnh báo có hành động cụ thể:

- Backup job thất bại hoặc **latest restore point age** vượt ngưỡng RPO.
- CRR/async replication **lag** vượt ngân sách, source/destination không khỏe.
- Thay đổi/chặn backup policy hoặc retention ngoài maintenance window.
- Snapshot/vault bị xóa, Cloud Backup immutable không còn được áp trên resource mới theo kỳ vọng.
- KMS key `Disabled/PendingDeletion` hoặc lỗi `AccessDenied` khi thử restore.
- CloudMonitor/ARMS cho thấy dữ liệu/traffic phục hồi nhưng ứng dụng 5xx hoặc DB errors bất thường.

Dùng **ActionTrail** để điều tra thao tác API, CloudMonitor/ARMS để đo tác động, SLS/backup logs để theo dõi job, và một dashboard trạng thái backup riêng. Không chỉ đặt alarm CPU cho máy và mặc định dữ liệu đã được bảo vệ.

## 16. Chi phí và những đánh đổi kỹ thuật

| Thành phần | Chi phí chính | Cách kiểm soát |
| --- | --- | --- |
| ECS snapshots | Dung lượng snapshot và thời gian giữ | Incremental policy, retention theo tier, archive khi phù hợp |
| Copy snapshot xuyên region | Transfer + snapshot storage đích + KMS nếu CMK | Copy bản thiết yếu, lifecycle/chi phí đích riêng |
| ECS async replication | Replication service, bandwidth/data volume và secondary disk | Chọn dữ liệu thật sự cần DR nhanh |
| OSS CRR | Request, storage đích, transfer/acceleration | Filter scope, chính sách xóa, giám sát lag |
| OSS versioning | Mọi version đều chiếm storage | Lifecycle phù hợp nhưng không xóa trước retention |
| Cloud Backup ECS File/OSS | Software/backup-vault storage, restore/traffic tùy tính năng | Policy phù hợp dữ liệu, storage tier và restore drills |
| Cloud Backup ECS Instance | Cloud Backup usage + ECS snapshot storage/replication | Tránh chồng lặp hai scheduler gây snapshot dư |
| RDS data/log backup | Backup storage, cross-region transfer/storage, restore instance | Retention theo RPO/compliance, tối ưu backup window |
| Immutable/WORM | Dung lượng giữ đủ retention, khó xóa sớm | Thẩm định thời hạn trước khi bật, budget alerts |
| DR site | ECS/ACK/RDS/ALB/DNS/keys sẵn sàng hoặc dựng khi cần | Chọn active-active, warm standby hay cold standby theo RTO |

**Sai khác về chi phí cốt lõi:** replication giữ một trạng thái gần mới nhất nhưng cần duy trì đích; backup giữ nhiều mốc có thể dùng storage tăng theo số điểm và retention. Không nên cắt toàn bộ backup vì đã có replica, hoặc sao lưu mọi file tạm với cùng chính sách như dữ liệu tài chính.

Tài liệu giá thay đổi theo region, edition và loại dịch vụ. Hãy dự toán **giá sau khi tính bản sao, giao thông giữa regions, KMS, backup vault, thời gian restore và tài nguyên chạy thử**, không chỉ giá tạo một snapshot đầu tiên.

## 17. Bài thực hành: chọn đúng cơ chế khi xảy ra ba sự cố

### 17.1. Môi trường lab

Sử dụng **tài nguyên thử nghiệm** thuộc quyền quản lý:

- Một ECS Linux có ESSD data disk chứa file giả `/data/orders-export.csv`.
- Hai OSS buckets `shop-invoice-lab-a` và `shop-invoice-lab-b` ở các regions được hỗ trợ CRR; chứa một file PDF giả.
- Một RDS MySQL **staging** với bảng `shopdb.orders` chỉ có dữ liệu mẫu, backup/data logs theo khả năng cho phép.
- Cloud Backup được kích hoạt để dùng ECS File Backup hoặc OSS Backup nếu gói/khu vực cho phép.
- RAM roles/KMS keys thuộc môi trường test, không thao tác lên khách hàng thật.

Các tên resource chỉ là placeholder, không phải tài nguyên đã được tạo.

### 17.2. Phần A – Phân biệt snapshot và file backup

1. Tạo file giả trên ECS disk; ghi checksum, ví dụ `sha256sum /data/orders-export.csv` trong Linux.
2. Tạo ECS disk snapshot S1, chờ `Available` và ghi timestamp/snapshot ID.
3. Sửa file giả rồi tạo snapshot S2, ghi checksum mới.
4. Tạo disk test từ S1/S2 theo điều kiện snapshot, mount và đối chiếu dữ liệu ở từng mốc.
5. Nếu dùng Cloud Backup ECS File Backup, tạo policy với retention ngắn cho lab và thử restore **một file** vào thư mục test.
6. So sánh **thời gian khôi phục** của một file qua ECS File Backup với tạo disk từ snapshot.

Không rollback đè disk đang chạy để “thử”, tránh làm mất những thay đổi sau S1.

### 17.3. Phần B – OSS CRR và khả năng khôi phục khi xóa

1. Tạo bucket source/destination test theo region và quyền được cho phép; bật versioning source.
2. Cấu hình CRR với cách xử lý delete markers/versions đã ghi lại; xác định có copy historical data hay không.
3. Upload file giả `invoice-123.pdf`, chờ đến khi destination thấy object; đo replication lag.
4. Sửa và xóa object source bằng thao tác test không chỉ định version ID.
5. Kiểm tra bản hiện hành, versions và delete markers tại hai buckets; giải thích theo rule đang dùng.
6. Khôi phục từ **historical version**; nếu có OSS Backup, thử khôi phục recovery point độc lập vào bucket/prefix staging.
7. Đối chiếu hash của bản được khôi phục với bản gốc; kiểm tra ACL sau restore.

**Câu hỏi bắt buộc:** nếu CRR đồng bộ cả delete và permanent version deletion, liệu bản sao ở region khác có giúp khôi phục sau khi attacker xóa dữ liệu ở source không?

### 17.4. Phần C – RDS backup và PITR

1. Tạo dữ liệu giả với `INSERT`; ghi timestamp UTC và row count.
2. Kiểm tra data backup policy và log backup/PITR của instance lab; xác nhận retention.
3. Tạo manual data backup (nếu môi trường cho phép), chờ hoàn tất.
4. Ghi thêm các rows giả và một thao tác sai trong **bảng thử nghiệm** mà lab đã cho phép.
5. Restore sang **instance mới/cô lập** tại điểm trước thao tác sai nếu PITR được hỗ trợ.
6. So sánh rows đúng tại recovery point và rows mới ở production lab; ghi các bước reconcile.
7. Ước lượng RPO/RTO thực tế, dung lượng backup và chi phí restore instance.

Không chạy `DROP TABLE` hoặc `DELETE` trên database production. Thử trên bảng giả/instance được tạo riêng cho lab.

### 17.5. Phần D – Thiết kế DR tổng hợp

Vẽ sơ đồ kết nối giữa:

- RDS HA/replication, data+log backup và cross-region backup.
- OSS source/versioning/CRR và Cloud Backup OSS Backup.
- ECS snapshots + cross-region copy hoặc async replication.
- Ứng dụng Spring Boot, ALB, DNS, VPC, RAM, KMS và nơi lưu secrets ở DR site.

Đánh dấu trên sơ đồ hai tuyến: **failover nhanh** khi mất region, và **chọn recovery point cũ** khi dữ liệu bị ghi sai. Hai tuyến phải có kiểm tra riêng; một bản sao mới nhất không được dùng thay bản lịch sử.

### 17.6. Tiêu chí hoàn thành

| Hạng mục | Đạt khi |
| --- | --- |
| Khái niệm | Phân biệt đúng snapshot, replication, independent backup và RPO/RTO |
| ECS | Có snapshot S1/S2 hoặc giải thích được crash consistency và restore disk |
| OSS | Chứng minh cấu hình delete propagation, historical versions và khả năng khôi phục |
| RDS | Giải thích đúng data backup, logs/PITR và khác biệt so với HA/read replica |
| Độc lập | Xác định được quyền xóa, KMS key, retention, account/region của backups |
| Quan sát | Có recovery point age, lag, failed backup và restore test evidence |
| Kịch bản sự cố | Chọn tuyến DR khi outage và tuyến recovery lịch sử khi lỗi logic |
| Chi phí | Phân biệt storage/transfer/vault/replication/restore costs |
| Hậu kiểm | Tải file/checksum và truy vấn dữ liệu sau restore thành công |

### 17.7. Câu hỏi tự kiểm tra

1. Snapshot crash-consistent khác application-consistent ở điểm nào?
2. Vì sao snapshot ECS system disk không bảo vệ object hóa đơn nằm trong OSS?
3. Replication bất đồng bộ có RPO phụ thuộc yếu tố nào? Vì sao replica có thể nhận lệnh xóa sai?
4. Nếu OSS CRR **replicate delete marker**, điều gì xảy ra khi ứng dụng GET object ở destination?
5. OSS Versioning có ngăn tuyệt đối principal có `DeleteObjectVersion` xóa dữ liệu không?
6. Vì sao Cloud Backup ECS Instance Backup vẫn có phụ thuộc vào ECS Snapshot Service?
7. Cloud Backup OSS Backup không hỗ trợ những storage classes nào theo tài liệu hiện hành?
8. Một backup vault có immutable có bảo đảm khôi phục được khi CMK đã bị xóa không?
9. Vì sao RDS read replica không thay PITR khi bị `DROP TABLE`?
10. Tại sao RDS cross-region backup không tương đương database secondary sẵn sàng nhận traffic?
11. Nếu đã backup data lúc 02:00 nhưng log backup ngừng từ 07:00, có phục hồi tới 09:59 được không?
12. Tại sao restore toàn RDS về 10:04 có thể làm mất giao dịch hợp lệ phát sinh sau 10:04?
13. Khi failover ECS disk giữa regions, làm sao tránh split-brain?
14. Một snapshot copy ở region B còn bị admin cùng account xóa được, đó là rủi ro độc lập nào?
15. “Restore job completed” có đủ để chứng minh RTO của `order-service` đạt không?
16. Khi nào nên chọn chỉ backup file thay vì snapshot toàn instance?
17. Lợi ích và chi phí của retention dài với OSS Versioning và immutable backup là gì?
18. Muốn giảm nguy cơ ransomware phá backup, cần kiểm soát những principal/permissions nào?

## 18. Các sai lầm thường gặp

**Sai lầm 1 – “Có replica là có backup”.** Replica đồng bộ thay đổi, kể cả xóa nhầm hoặc ciphertext độc hại. Cần bản lịch sử có retention.

**Sai lầm 2 – “Snapshot mỗi giờ nghĩa là RPO chắc chắn 60 phút”.** Snapshot có thể thất bại/chưa hoàn tất; crash consistency hoặc dữ liệu ứng dụng ở nguồn khác khiến điểm khôi phục thực tế không như mong đợi.

**Sai lầm 3 – “Cross-region copy nghĩa là độc lập mọi rủi ro”.** Cùng account admin, KMS key hoặc chính sách xóa vẫn có thể là điểm lỗi chung.

**Sai lầm 4 – “Cloud Backup luôn tạo bản sao ngoài snapshot”.** ECS Instance Backup dùng snapshot service; ECS File Backup và OSS Backup có cơ chế/vault và giới hạn riêng.

**Sai lầm 5 – “OSS versioning là WORM”.** Người có quyền xóa version cụ thể hoặc lifecycle xóa noncurrent versions có thể làm mất lịch sử.

**Sai lầm 6 – “Có backup RDS tức là phục hồi tới bất kỳ giây nào”.** Cần log backups/PITR được hỗ trợ và còn trong retention; một data backup đơn lẻ chỉ cung cấp mốc backup đó.

**Sai lầm 7 – “Backup immutable nhưng key có thể xóa cho đỡ phí”.** Khi KMS key cần cho decrypt không khả dụng, các backup mã hóa vẫn có thể không dùng được.

**Sai lầm 8 – “Restore thành công là ứng dụng phục hồi”.** Cần cả mạng, DNS, IAM, ALB, SSL certificates, secrets, database grants, application validation và kết nối các hệ thống liên quan.

**Sai lầm 9 – “Tất cả loại OSS object đều có thể dùng Cloud Backup OSS Backup”.** Có giới hạn storage classes và ACL, phải đọc đúng phạm vi hỗ trợ.

**Sai lầm 10 – “Chuyển lưu lượng sang secondary trước rồi tính chuyện fencing”.** Hai nơi cùng writable có thể gây split-brain và xung đột dữ liệu.

**Sai lầm 11 – “Tăng retention không cần dự toán”.** Versions, snapshots, vault và DR replication đều có chi phí; immutable lock có thể ngăn xóa sớm.

**Sai lầm 12 – “Một script restore duy nhất áp dụng cho mọi region/engine”.** RDS engine, disk type, KMS key, đường backup/cross-region và edition có giới hạn riêng.

## 19. Tài liệu tham khảo chính thức Alibaba Cloud

Các liên kết dưới đây dùng để kiểm tra khả năng sản phẩm, region, edition và chính sách cập nhật. Tên menu và điều kiện hỗ trợ có thể thay đổi:

1. [ECS – Manually create a snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-snapshot) – mặc định crash-consistent, application consistency.
2. [ECS – Snapshot overview](https://www.alibabacloud.com/help/en/ecs/user-guide/snapshot-overview) – snapshot points, policies, copy và chi phí.
3. [ECS – Copy a snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/copy-a-snapshot) – cross-region copy, encryption, limitations và retention.
4. [ECS – Create an automatic snapshot policy](https://www.alibabacloud.com/help/en/ecs/user-guide/create-an-automatic-snapshot-policy-1) – lịch snapshot.
5. [ECS – Disk disaster recovery overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-8/) – asynchronous replication, pair-consistent groups, RPO.
6. [ECS – Create replication pair](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-replication-pair) – primary/secondary disks và kích hoạt.
7. [OSS – Cross-region replication within same account](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-with-the-same-account) – lịch sử, delete marker và delete propagation.
8. [OSS – Versioning overview](https://www.alibabacloud.com/help/en/oss/user-guide/overview-78) – versioning, recovery và lifecycle.
9. [OSS – Manage versioned objects](https://www.alibabacloud.com/help/en/oss/user-guide/manage-objects-in-a-versioning-enabled-bucket) – restore historical versions và delete markers.
10. [OSS – Data protection overview](https://www.alibabacloud.com/help/en/oss/user-guide/data-protection-overview) – CRR, versioning, bảo vệ dữ liệu.
11. [Cloud Backup – What is Cloud Backup?](https://www.alibabacloud.com/help/en/cloud-backup/product-overview/what-is-hbr) – backup vault và nguồn dữ liệu.
12. [Cloud Backup – ECS backup overview](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/ecs-backup-overview) – ECS instance/file/database modes.
13. [Cloud Backup – ECS Instance Backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-ecs-instances) – snapshot-based instance backups và fees.
14. [Cloud Backup – OSS backup overview](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/oss-backup-overview) – giới hạn storage class và ACL.
15. [Cloud Backup – Immutable backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/immutable-backup) – WORM, policy và giới hạn loại vault.
16. [Cloud Backup – Manage backup vaults](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/manage-storage-vaults) – retention, vault permissions và lifecycle.
17. [RDS MySQL – Backup and restoration overview](https://www.alibabacloud.com/help/en/rds/support/backup-and-restoration-4) – data backup, log backups và restore.
18. [RDS MySQL – Log backup](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-log-backup-feature) – PITR và retention.
19. [RDS MySQL – Cross-region backup](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-cross-region-backup-feature-of-an-apsaradb-rds-for-mysql-instance) – backup copy sang region và giới hạn.
20. [RDS MySQL – Restore data across regions](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-the-data-of-an-apsaradb-rds-for-mysql-instance-across-regions) – các điều kiện restore.
21. [RDS MySQL – Backup guide](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/backup-guide) – logical, physical và snapshot backups.

**Điểm cốt lõi:** **snapshot** giữ một trạng thái tại thời điểm T, **replication** duy trì bản sao phục vụ continuity/DR, còn **backup độc lập** cần nhiều recovery points cùng các ranh giới về retention, quyền, region/account, KMS và khả năng restore. Thiết kế vững chắc phải kết hợp cơ chế đúng với từng loại sự cố và **thường xuyên chứng minh bằng một lần khôi phục thật**.

