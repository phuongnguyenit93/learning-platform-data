# Vòng đời cloud disk và chính sách giữ dữ liệu khi xóa ECS

## 1. Bài toán: xóa máy chủ nhưng không được xóa nhầm dữ liệu

Trong một hệ thống thương mại điện tử chạy trên **Alibaba Cloud**, một Elastic Compute Service (ECS) có thể được tạo để chạy ứng dụng Spring Boot, xử lý ảnh sản phẩm hoặc thực hiện tác vụ hàng đợi. Khi triển khai phiên bản mới, mở rộng/thu hẹp bằng Auto Scaling hoặc giải thể môi trường thử nghiệm, đội vận hành phải **release ECS** để dừng chi phí. Vấn đề là: **dữ liệu trên các ổ đĩa gắn với ECS có tự mất theo máy không?**

Không có một câu trả lời chung. Kết quả phụ thuộc loại đĩa, cách tạo đĩa, trạng thái gắn, thuộc tính **Release Disk with Instance** và thuộc tính **Delete Automatic Snapshots While Releasing Disk**. Xóa máy mà không kiểm tra các thuộc tính này có thể gây hai hậu quả trái ngược:

- **Mất dữ liệu cần giữ:** system disk, data disk và một số automatic snapshot bị xóa cùng ECS.
- **Tiếp tục bị tính phí:** ECS đã bị release nhưng data disk, snapshot hoặc tài nguyên độc lập vẫn được giữ và tiếp tục phát sinh hóa đơn.

Bài học thuộc chương **Lưu trữ khối và tệp** của module **CLOUD_PROVIDERS_ALIBABA**. Trong phạm vi xây dựng và vận hành ứng dụng Alibaba Cloud từ RAM, VPC, ECS, OSS, database đến container, serverless, xử lý sự kiện, bảo mật, mở rộng, giám sát và kiểm soát chi phí, bạn cần hiểu rõ vòng đời lưu trữ để thay ECS mà không làm mất dữ liệu nghiệp vụ.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt cloud disk **system**, **data**, local disk, OSS và NAS theo vòng đời và mục đích sử dụng.
2. Giải thích **Stop**, **Detach**, **Release Disk**, **Release Instance**, **Replace System Disk** và **Re-initialize**.
3. Dự đoán số phận của từng disk/snapshot khi xóa ECS từ thuộc tính thực tế thay vì mặc định theo cảm tính.
4. Thiết kế chính sách giữ dữ liệu (**retention**) theo phân loại dữ liệu và yêu cầu **RPO/RTO**.
5. Sử dụng snapshot thủ công, automatic snapshot policy, bản sao và phương án khôi phục theo cách an toàn.
6. Lập runbook trước/sau khi release ECS, kiểm soát RAM, mã hóa và chi phí tài nguyên mồ côi.
7. Thực hành tháo/gắn data disk, tạo bản sao từ snapshot và nghiệm thu quy trình bằng môi trường sandbox.

**Nguyên tắc cốt lõi:** *giữ disk*, *giữ snapshot* và *giữ được ứng dụng hoạt động* là ba kết quả khác nhau. Không tuyên bố dữ liệu đã an toàn chỉ vì đã bật một ô chọn trong console.

## 2. Phân biệt loại lưu trữ trước khi xem vòng đời

| Loại lưu trữ | Gắn với ECS như thế nào? | Vòng đời liên quan ECS | Tình huống phù hợp |
| --- | --- | --- | --- |
| **Cloud disk – system disk** | Được tạo cùng ECS; chứa OS, boot và cấu hình | Mặc định release cùng ECS; có thể cấu hình giữ lại thành data disk | OS, runtime, file hệ thống |
| **Cloud disk – data disk** | Có thể tạo cùng ECS hoặc tạo riêng rồi attach | Có thuộc tính release/retain riêng; có thể detach và gắn vào ECS khác theo điều kiện | Dữ liệu ứng dụng, file cần giữ, volume nghiệp vụ |
| **Local disk / local storage** | Thuộc hạ tầng ECS/instance family hỗ trợ | Không phải cloud disk có thể detach độc lập; có nguy cơ mất dữ liệu khi ECS release | Cache, dữ liệu tạm, workload thiết kế chấp nhận mất |
| **Elastic ephemeral disk** | Lưu trữ khối tạm theo sản phẩm/instance hỗ trợ | Không dùng như cloud disk bền vững, không hỗ trợ ECS disk snapshots theo tài liệu | Scratch space, xử lý tạm |
| **OSS** | Object storage qua API/SDK, không phải block device gắn như cloud disk | Không tự mất chỉ vì ECS dùng nó bị release; lifecycle do bucket/policy riêng quản lý | Ảnh, tài liệu, backup file, static assets |
| **Apsara File Storage NAS** | File system dùng giao thức chia sẻ, có thể mount từ nhiều ECS tùy cấu hình | Vòng đời file system độc lập với một ECS cụ thể | File chia sẻ, thư mục dùng chung, workload cần POSIX |

**Cloud disk là block storage**, không phải thư mục chia sẻ mặc định. Một đĩa trống cần được gắn, phân vùng/tạo file system khi phù hợp rồi mount trong OS. NAS là file storage được quản lý riêng; OSS là object storage có API và mô hình bảo mật/lifecycle riêng. Chuyển dữ liệu bền vững khỏi system disk có thể giảm rủi ro khi ECS bị thay thế, nhưng **data disk cũng có thể bị release cùng ECS** nếu thuộc tính được bật.

### 2.1. System disk và data disk khác nhau về quyền thao tác

- Mỗi ECS có một **system disk** để boot; được tạo và gắn tự động. Theo mô hình ECS thông thường, system disk **không thể được release độc lập** như data disk.
- **Data disk** được tạo cùng ECS hoặc tạo riêng; có thể detach khi đáp ứng điều kiện trạng thái/billing, và release độc lập khi đã **Unattached**.
- Các cloud disk hỗ trợ các thao tác snapshot tùy loại; **local disk** và **elastic ephemeral disk** không hỗ trợ cloud disk snapshot theo tài liệu ECS.
- Cloud disk phổ biến chỉ attach tới ECS **cùng Availability Zone**, ngoại trừ loại zone-redundant được sản phẩm cho phép. Việc cùng Region chưa đủ để attach bất kỳ cloud disk vào bất kỳ ECS.

## 3. Từ tạo đến xóa: các trạng thái và thao tác

~~~mermaid
flowchart TD
    C["Tạo ECS + system disk"] --> A["Running / Stopped"]
    D["Tạo data disk riêng hoặc cùng ECS"] --> AT["Attached / In Use"]
    A --> RE["Reboot: ECS giữ tài nguyên"]
    A --> ST["Stop: ECS còn tồn tại"]
    A --> RI["Re-initialize / Replace OS: nguy cơ mất dữ liệu disk"]
    A --> RELEASE["Release ECS"]
    AT --> U["Unmount OS + Detach → Unattached"]
    U --> NEW["Attach sang ECS khác (đúng điều kiện)"]
    U --> DEL["Release data disk → dữ liệu bị xóa"]
    RELEASE --> SYS{"System disk: Release with instance?"}
    SYS -->|Bật| SYSDEL["System disk bị release"]
    SYS -->|Tắt| SYSKEEP["System disk giữ lại dưới dạng data disk"]
    RELEASE --> DATA{"Data disk còn attached: Release with instance?"}
    DATA -->|Bật| DATADEL["Data disk bị release"]
    DATA -->|Tắt| DATAKEEP["Data disk được giữ, tách khỏi ECS"]
~~~

Sơ đồ mô tả đường đi thông thường của một ECS và cloud disk; **không** áp dụng nguyên xi cho multi-attach, subscription chưa chuyển đổi hoặc disk loại đặc biệt. Snapshot là một lớp tài nguyên riêng và được xét ở mục 5.

| Thao tác | ECS còn tồn tại? | Dữ liệu cloud disk | Khi nào dùng? |
| --- | --- | --- | --- |
| **Reboot** | Có | Giữ nguyên trong trường hợp bình thường | Khởi động lại OS/app |
| **Stop** | Có, có thể Start lại | Cloud disk vẫn gắn; không phải thao tác xóa | Bảo trì/tạm ngừng máy |
| **Detach data disk** | Có | Disk tồn tại, chuyển **Unattached**, dữ liệu giữ lại nếu detach an toàn | Chuyển volume sang ECS khác |
| **Re-initialize disk** | Có | Đưa disk về trạng thái gốc; **xóa các thay đổi kể từ lúc tạo** | Reset khi đã có backup và được phê duyệt |
| **Replace system disk/OS** | Có | System disk cũ bị release, dữ liệu trên đó mất nếu không backup | Cài lại/chuyển OS theo quy trình |
| **Release data disk** | ECS có thể còn | **Xóa hẳn dữ liệu trên data disk** | Dọn volume không cần |
| **Release ECS** | **Không** | System/data disk bị release hoặc được giữ theo cờ cấu hình | Xóa máy vĩnh viễn |

**Stop không phải Release.** Stopped ECS vẫn tồn tại và không nên được xem là đã xóa thông tin nhạy cảm. Phí sau khi stop còn phụ thuộc billing method, chế độ stop, cloud disk, EIP và dịch vụ liên quan; không suy rằng stop sẽ miễn mọi chi phí.

## 4. Thuộc tính quyết định số phận disk khi release ECS

Tại **ECS Console → Block Storage → Disks/Cloud Disks**, mỗi cloud disk có các thuộc tính quan trọng. Tên hiển thị có thể thay đổi theo phiên bản giao diện:

- **Release Disk with Instance**: disk có bị release khi **ECS gắn với nó** được release hay không.
- **Delete Automatic Snapshots While Releasing Disk**: khi chính **disk đó** bị release, automatic snapshots của disk có bị xóa cùng hay không.

Hai tùy chọn này **độc lập**: tắt release-disk-with-instance giúp giữ disk, còn tắt delete-auto-snapshots giúp giữ automatic snapshots sau khi **disk đã thật sự** bị release, theo hạn lưu/quota.

### 4.1. Mặc định theo loại và cách tạo đĩa

| Disk / cách tạo | Mặc định **Release Disk with Instance** | Khi ECS release và cấu hình không đổi |
| --- | --- | --- |
| **System disk** tạo cùng ECS | **Bật** | System disk bị release |
| **Data disk** được tạo **cùng ECS** | **Bật** | Data disk đang attached bị release cùng ECS |
| **Data disk pay-as-you-go** tạo **riêng** rồi attach | **Tắt** | Data disk được giữ lại, tiếp tục phát sinh phí |
| **Data disk các trường hợp khác** | Theo mặc định sản phẩm thường bật; kiểm tra disk thật | Không đoán từ tên volume; mở thuộc tính trước khi release |

Nguồn: Alibaba Cloud **Release a cloud disk**, cập nhật 22/10/2026. Mặc định là điểm xuất phát, **không phải chứng cứ về cấu hình đang chạy**: người vận hành có thể đã đổi thuộc tính sau khi tạo, hoặc IaC/automation đã chọn khác.

### 4.2. Bật/tắt cờ trên system disk

- **Bật:** khi release ECS, system disk bị release; dữ liệu OS, file trong `/root`, `/home`, log cục bộ, mã nguồn và cấu hình lưu trên disk đó có thể mất.
- **Tắt:** khi release ECS, system disk được **detach và giữ lại thành data disk**; phải tính phí data disk theo **pay-as-you-go**, và không thể khởi động lại ECS đã bị xóa từ chính instance ID cũ.
- Để khôi phục ứng dụng từ disk hệ điều hành cũ, có thể cần tạo ECS mới và gắn đĩa giữ lại để **đọc/copy dữ liệu**, hoặc dùng image/backup để tạo máy mới. Đừng mặc định disk giữ lại lập tức trở thành OS boot của ECS khác.

**Góc cạnh ít người chú ý:** nếu một system disk đã detach và được gắn như data disk sang ECS khác, thuộc tính release-with-instance có thể vẫn quy chiếu về **ECS gốc**. Nếu ECS gốc bị release trong khi cờ vẫn bật, disk có thể bị release dù đang gắn trên máy khác. Vì vậy phải xác minh **nguồn gốc và thuộc tính thật của disk**, không chỉ ECS hiện đang attach. Đây là trường hợp cần đọc tài liệu **Attach a data disk** trước khi thao tác.

### 4.3. Bật/tắt cờ trên data disk

- **Bật** và data disk **đang attached**: release ECS làm data disk bị release. Đây là hành vi phù hợp với đĩa dữ liệu **tạm/thay thế được**, nhưng nguy hiểm với dữ liệu độc nhất.
- **Tắt** và data disk **đang attached**: khi ECS bị release, disk vẫn tồn tại, thông thường được giữ ở trạng thái **Unattached** và có thể attach vào ECS khác theo điều kiện sản phẩm.
- Nếu data disk đã **Unattached** trước khi release ECS, việc release ECS không tự release disk đó, dù trước đó có cờ tự release.
- Khi giữ data disk vốn thuộc billing **subscription**, tài liệu nêu disk được chuyển sang **pay-as-you-go** khi instance release; khi giữ data disk pay-as-you-go thì tiếp tục pay-as-you-go. Kiểm tra chi phí và điều kiện billing tại Region/tài khoản cụ thể.
- Disk bật **multi-attach** không thể cấu hình tùy chọn release-with-instance theo cơ chế thông thường; cần kiểm tra loại disk và quan hệ nhiều host trước khi gỡ.

**Không dùng cờ giữ disk để thay cho backup**: nếu xóa nhầm file trước khi release ECS, data disk được giữ cũng chứa dữ liệu đã bị xóa.

## 5. Automatic snapshots và manual snapshots sống ra sao?

Snapshot là bản ghi dữ liệu disk tại một thời điểm, được quản lý **tách khỏi ECS**. Có hai nhóm:

1. **Manual snapshot:** tạo bởi người vận hành hoặc API có chủ đích; theo tài liệu ECS, **disk release không tự xóa manual snapshot**. Tuy nhiên manual snapshot vẫn có thể bị xóa theo **retention cấu hình** hoặc thao tác riêng.
2. **Automatic snapshot:** tạo theo **automatic snapshot policy**; có lịch, retention và quota. Khi release disk, có thể bị xóa **ngay lập tức** nếu thuộc tính **Delete Automatic Snapshots While Releasing Disk** được bật, kể cả chưa hết hạn lưu.

### 5.1. Ma trận quyết định hai thuộc tính

Giả sử data disk đang attached vào ECS và không có ngoại lệ multi-attach:

| Release Disk with Instance | Delete Automatic Snapshots While Releasing Disk | Kết quả khi release ECS |
| --- | --- | --- |
| **Bật** | **Bật** | Disk bị release; **automatic snapshots** bị xóa cùng disk; **manual snapshots** không tự xóa theo thao tác này |
| **Bật** | **Tắt** | Disk bị release; automatic snapshots tiếp tục tồn tại theo retention/quota; manual snapshots không tự xóa |
| **Tắt** | **Bật** | Disk được giữ → **chưa có sự kiện release disk**, nên cờ xóa snapshot chưa kích hoạt; vẫn cần xem retention/quota |
| **Tắt** | **Tắt** | Disk được giữ; snapshots được giữ theo chính sách retention/quota |

**Cực kỳ quan trọng:** ô **Delete Automatic Snapshots While Releasing Disk = Tắt** không có nghĩa snapshot giữ vĩnh viễn. Automatic snapshot vẫn có thể bị xóa khi hết hạn, bị xóa thủ công hoặc bị loại sớm khi đạt quota; bật retention “permanent” trên policy cũng cần xét giới hạn số snapshot.

### 5.2. Hình dung hai lớp vòng đời

~~~mermaid
flowchart TD
    E["Release ECS"] --> D{"Disk có bị release không?"}
    D -->|Không| KEEP["Disk còn: dữ liệu + phí"]
    D -->|Có| DELETE["Dữ liệu disk mất"]
    DELETE --> F{"Delete Automatic Snapshots While Releasing Disk?"}
    F -->|Bật| AUTO_DEL["Automatic snapshots xóa cùng disk"]
    F -->|Tắt| AUTO_KEEP["Automatic snapshots theo retention/quota"]
    DELETE --> MANUAL["Manual snapshots không tự xóa do disk release"]
    KEEP --> RET["Snapshots vẫn có lịch hết hạn/quota riêng"]
    MANUAL --> EXP["Manual snapshots vẫn có thể hết retention nếu cấu hình"]
~~~

### 5.3. Vài ví dụ phân tích

**Ví dụ 1 – ECS web không lưu dữ liệu nghiệp vụ:** system disk release-with-instance bật; data disk chứa cache bật release-with-instance; automatic snapshots có thể không cần cho cache. ECS bị thay → hai disk bị xóa, ứng dụng lấy lại state từ Redis/OSS/RDS.

**Ví dụ 2 – ECS chứa tài liệu chưa chuyển sang OSS:** data disk pay-as-you-go tạo riêng có release-with-instance **tắt**; xóa ECS → disk còn và tính phí. Nếu đã tạo manual snapshot hợp lệ, có thêm điểm khôi phục khi disk bị xóa nhầm về sau.

**Ví dụ 3 – Backup tưởng còn nhưng biến mất:** data disk bật cả release-with-instance lẫn delete-automatic-snapshots; automatic snapshot policy đặt retention 30 ngày. Release ECS → disk **và các automatic snapshots liên quan** bị xóa ngay, **không đợi đủ 30 ngày**. Cần tắt tùy chọn xóa snapshots trước khi release disk hoặc tạo manual snapshot phù hợp và xác minh trạng thái sẵn sàng.

**Ví dụ 4 – Giữ system disk để điều tra:** tắt release-with-instance của system disk trước khi release ECS; disk còn lại dưới dạng data disk tính phí. Đội an ninh gắn disk vào ECS điều tra trong AZ phù hợp, ưu tiên chỉ đọc hoặc snapshot/bản sao để bảo toàn bằng chứng.

## 6. Sự khác biệt giữa snapshot, backup ứng dụng và image

| Cơ chế | Chứa gì? | Mạnh ở đâu? | Hạn chế |
| --- | --- | --- | --- |
| **Disk snapshot** | Ảnh chụp trạng thái khối dữ liệu tại một thời điểm | Khôi phục nhanh/nhân bản disk | Không tự bảo đảm nhất quán ứng dụng hay khôi phục xuyên Region |
| **Automatic snapshot policy** | Lịch tạo và giữ snapshot | Giảm phụ thuộc thao tác thủ công | Có quota, retention, và nguy cơ xóa theo disk nếu cờ bật |
| **Snapshot-consistent group** | Điểm nhất quán giữa nhiều cloud disk hỗ trợ | Tránh sai lệch thời điểm giữa nhiều volume | Cần loại disk/điều kiện hỗ trợ; không mặc nhiên bảo đảm ứng dụng nhất quán |
| **Application backup** | Dump/backup theo cơ chế của database/app | Phù hợp point-in-time recovery, transaction và consistency | Cần workflow riêng và kiểm thử restore |
| **Custom image** | Ảnh hệ điều hành/khả năng tạo ECS mới theo cấu hình | Dựng lại máy có runtime chuẩn | Không thay thế backup database, OSS hay retention volume |
| **Cross-region snapshot copy** | Bản snapshot được sao chép sang Region khác | Tăng khả năng phục hồi khi lỗi cả Region | Chi phí copy + lưu trữ và quy tắc mã hóa/khôi phục |

Cloud disk snapshot thường là **crash-consistent**, chỉ chứa những khối đã ghi xuống disk; dữ liệu đang nằm trong bộ nhớ ứng dụng hoặc buffer chưa flush có thể không có. Với database tự vận hành trên ECS, cần quiesce/flush phù hợp hoặc dùng backup nhất quán nghiệp vụ rồi xác minh khả năng restore.

**RDS không được bảo vệ chỉ nhờ snapshot cloud disk của ECS.** RDS là dịch vụ database có mô hình backup/retention riêng; backend ECS chỉ chứa application code và connection config. Với OSS và NAS cũng phải thiết kế chính sách độc lập theo dịch vụ.

## 7. Thiết kế retention từ dữ liệu nghiệp vụ

Trước khi chọn cờ release, phân loại dữ liệu:

| Phân loại | Ví dụ | Cách đặt dữ liệu | Chính sách nên đánh giá |
| --- | --- | --- | --- |
| **Ephemeral / tái tạo được** | Cache build, temp unzip, artifact tải lại được | System disk hoặc disk tạm | Release cùng ECS; không nhất thiết giữ snapshot |
| **Application runtime** | OS, JDK, agent, cấu hình triển khai từ IaC | System disk / custom image | Immutable image, backup trước thay OS khi cần |
| **Dữ liệu người dùng** | File upload, tài liệu, hợp đồng | OSS/NAS hoặc data disk có retention rõ | Chính sách backup, quyền, mã hóa, retention theo dữ liệu |
| **Dữ liệu giao dịch** | Đơn hàng, thanh toán, trạng thái giao dịch | RDS/database HA phù hợp; không lưu độc nhất trên ECS | Backup ứng dụng + khôi phục theo RPO/RTO |
| **Nhật ký kiểm toán** | Audit log, truy cập, sự kiện bảo mật | SLS/OSS đích tập trung | Không phụ thuộc vòng đời ECS; retention đúng quy định |
| **Dữ liệu pháp lý/evidence** | Bản chụp phục vụ điều tra | Snapshot/backup được quản lý, kiểm soát truy cập | Thời hạn, bất biến, phê duyệt xóa và chain of custody |

**RPO** (*Recovery Point Objective*) là lượng dữ liệu tối đa có thể mất tính theo thời gian; **RTO** (*Recovery Time Objective*) là thời gian phục hồi mục tiêu. Ví dụ, snapshot mỗi 24 giờ không đáp ứng nhu cầu chỉ mất tối đa 15 phút dữ liệu, dù disk được giữ sau khi ECS bị release.

### 7.1. Một chính sách minh họa

~~~yaml
# Ví dụ chính sách nội bộ; KHÔNG phải file cấu hình API Alibaba Cloud.
workloads:
  - name: shop-web
    data_class: ephemeral
    system_disk: release_with_instance
    data_disk: none
    backup: versioned_image_and_external_logs
    retention_owner: platform-team
  - name: shop-report-generator
    data_class: recoverable
    system_disk: release_with_instance
    data_disk: retain_after_instance
    backup: daily_snapshot_plus_oss_export
    snapshot_retention_days: 14
    retention_owner: analytics-team
  - name: shop-db-on-ecs-legacy
    data_class: critical
    system_disk: release_with_instance_after_review
    data_disk: retain_and_backup
    backup: application_consistent_plus_offsite_copy
    rpo_minutes: 15
    rto_minutes: 60
    retention_owner: database-team
~~~

Các mục ở trên chỉ minh họa tư duy thiết kế. Không nên cam kết RPO 15 phút bằng “daily snapshot”; database legacy phải có cơ chế backup/log shipping/PITR đủ dày và **restore test** để chứng minh RPO/RTO.

## 8. Runbook trước khi release ECS có dữ liệu

**Tuyệt đối không dùng “Release ECS” làm bước đầu tiên.** Với production, yêu cầu phiếu thay đổi được phê duyệt và lịch bảo trì phù hợp.

### Giai đoạn A – Khảo sát và khóa thay đổi

1. **Định danh chính xác**: Region, account, instance ID, resource group, môi trường, owner và lý do xóa. Tên máy có thể trùng; dùng ID.
2. **Kiểm kê mọi disk**: system/data/local; disk ID, category, billing, size, AZ, mountpoint, filesystem, encrypted hay không; ghi các cờ *Release Disk with Instance* và *Delete Automatic Snapshots While Releasing Disk*.
3. **Phân loại dữ liệu**: xác định thư mục có dữ liệu độc nhất; rà DB, file upload, logs, secret, queue state, cron output. Hỏi chủ dữ liệu khi còn nghi ngờ.
4. **Kiểm tra dependency**: ALB server group, Auto Scaling, RAM role, EIP, DNS, ApsaraDB/RDS, OSS, NAS, backup jobs. Release một node có thể khiến Auto Scaling tự tạo máy thay thế.
5. **Xác nhận RPO/RTO và retention**: quyền truy cập snapshot, thời hạn lưu, quota, khu vực lưu và bản sao khác Region nếu cần.

### Giai đoạn B – Tạo bằng chứng có thể khôi phục

6. **Backup thích hợp**: tạo manual snapshot cho disk cần giữ; với nhiều disk/database, đảm bảo application consistency và chọn snapshot group/backup app theo yêu cầu.
7. **Xác minh snapshot**: trạng thái **Accomplished/Completed** (theo UI/API), snapshot ID, source disk ID, timestamp, encryption/key, retention; không chỉ nhìn thông báo “submit thành công”.
8. **Kiểm thử phục hồi** khi dữ liệu quan trọng: tạo **data disk mới từ snapshot** trong sandbox, mount đọc và xác minh checksum/mẫu dữ liệu; với DB kiểm tra backup + replay và quyền truy cập.
9. **Điều chỉnh disk flags**: chỉ tắt Release Disk with Instance đối với disk cần giữ; với automatic snapshot còn cần giữ sau disk release, tắt Delete Automatic Snapshots While Releasing Disk và kiểm tra retention/quota. Ghi ảnh/diff thuộc tính.
10. **Chặn ghi mới**: với ứng dụng có giao dịch, đưa node ra ALB, drain request, ngừng worker/cron, flush dữ liệu và xác nhận trạng thái ổn định trước khi detach/release.

### Giai đoạn C – Release có kiểm soát

11. **Review tác động**: tệp cấu hình hiện tại và kết quả dự kiến của **từng disk ID**; hai người kiểm tra đối với dữ liệu production nhạy cảm.
12. **Thực hiện release ECS** trên đúng instance (now/scheduled theo yêu cầu và billing). Không lặp lại thao tác nếu API trả lỗi mạng khi chưa xác minh trạng thái cuối.
13. **Kiểm tra hậu kỳ**: instance không còn, disk cần giữ tồn tại trạng thái phù hợp, snapshot dự kiến còn, phí pay-as-you-go và tài nguyên mồ côi được ghi nhận.
14. **Đưa dữ liệu về nơi đích**: attach disk giữ lại đúng AZ hoặc restore từ snapshot; kiểm tra quyền, checksum, mount, dịch vụ đọc dữ liệu; sau đó release disk trung gian khi không cần.
15. **Đóng change**: cập nhật asset inventory, sơ đồ dependency, retention owner, kế hoạch xóa cuối cùng và cảnh báo hóa đơn.

Nếu bất kỳ snapshot/backup quan trọng nào chưa sẵn sàng, hoặc không xác định được owner của một disk chứa dữ liệu, **dừng release và báo BLOCKER vận hành**; không bỏ qua để đạt mục tiêu giảm chi phí.

## 9. Thao tác an toàn với data disk ở cấp OS

Khi **detach** disk, thao tác cloud chỉ là nửa sau. Trước đó phải làm sạch ghi dữ liệu và **unmount** trong hệ điều hành để tránh hỏng filesystem.

### 9.1. Linux: kiểm tra không phá hủy dữ liệu

Các lệnh sau chỉ dùng để **quan sát** trên ECS có quyền, không thực hiện format hay release:

~~~bash
# Kiểm tra các disk và filesystem hiện có; tên /dev/vd* chỉ là ví dụ.
lsblk -o NAME,SIZE,FSTYPE,UUID,MOUNTPOINTS,TYPE
df -hT
findmnt
sudo blkid

# Xem process đang dùng một mountpoint ví dụ:
sudo fuser -vm /mnt/data
~~~

Khi đã xác minh đúng disk ID ↔ thiết bị OS ↔ mountpoint, dừng ghi từ ứng dụng và dịch vụ liên quan. Với thao tác **được phê duyệt**, quy trình Linux thường là:

~~~bash
# Chỉ áp dụng sau khi xác nhận /mnt/data đúng dữ liệu muốn tháo.
sudo sync
sudo umount /mnt/data

# Phải không còn mountpoint trước khi bấm Detach trong console.
findmnt /mnt/data
~~~

**Không chạy `mkfs`, `fdisk` xóa partition, `wipefs`, `dd` hoặc re-initialize** trên disk đang có dữ liệu muốn giữ. Đặc biệt, một data disk đã được tạo từ snapshot **đã có filesystem**: format lại sẽ phá hủy dữ liệu vừa khôi phục.

Với **Windows**, thực hiện quiesce ứng dụng, đưa disk sang **Offline** trong Disk Management nếu đúng loại và điều kiện, rồi detach tại ECS Console. Subscription disk có thể phải chuyển sang pay-as-you-go trước khi detach; local disk không thể detach theo quy trình cloud disk.

### 9.2. Detach, Attached và Unattached

- `Attached/In Use`: disk còn được một ECS sử dụng; kiểm tra quan hệ với ECS/volume ở OS.
- `Unattached`: disk đã tách, **vẫn tính phí** nếu pay-as-you-go; có thể attach sang ECS khác trong điều kiện sản phẩm.
- `Release Disk` từ console thường chỉ cho **data disk Unattached**. Releasing xóa dữ liệu vĩnh viễn; không làm trên disk có owner chưa xác minh.
- ECS console có thể gắn tag `acs:ecs:lastAttachedInstance` cho disk detach, giúp truy dấu ECS gốc. Không dùng tag đó thay cho thông tin owner/billing quan trọng.

Disk không tự “chuyển Region” khi detach. Để dùng ở AZ/Region khác, xem zone-redundant disk, snapshot tạo disk tại AZ phù hợp hoặc copy snapshot liên Region được sản phẩm hỗ trợ.

## 10. Snapshot: tạo, giữ, xóa và nhất quán dữ liệu

### 10.1. Manual snapshot trước thay đổi lớn

Trên **ECS Console → Block Storage → Disks → Create Snapshot**, chọn **đúng disk ID**, đặt tên có ý nghĩa (ví dụ `pre-release-shop-report-2026-11`), chọn retention, tài nguyên/nhãn và tạo snapshot. Đợi snapshot hoàn tất.

Trường hợp thường cần manual snapshot:

- Trước khi **release ECS** có dữ liệu không thể tái tạo.
- Trước khi **replace OS/system disk**.
- Trước khi re-initialize hoặc thay đổi filesystem/partition có rủi ro.
- Trước khi migrate database/app ở volume do doanh nghiệp tự quản lý.

**Snapshot của system disk cũ không thể rollback trực tiếp system disk mới** sau khi OS đã bị replace, vì disk ID thay đổi. Trong tình huống đó, tạo data disk mới từ snapshot để lấy dữ liệu, hoặc xây image/backup thích hợp.

### 10.2. Automatic snapshot policy

Một chính sách tự động có thể định nghĩa:

- **Schedule**: ngày trong tuần, giờ trong ngày; tránh thời điểm đỉnh tải khi phù hợp.
- **Retention**: số ngày hoặc giữ liên tục theo tùy chọn sản phẩm; có thể vượt quota.
- **Disk association**: bind theo disk hoặc gắn với ECS/tag theo cơ chế được hỗ trợ để giảm bỏ sót disk mới.
- **Cross-region replication** (tùy chọn): copy snapshot sang Region khác; kiểm tra giới hạn, phí truyền và phí lưu trữ.
- **Tính nhất quán**: snapshot thường crash-consistent, có thể dùng snapshot-consistent group cho ESSD hỗ trợ, nhưng vẫn cần kiểm tra application consistency.

Một chính sách tự động **không mặc nhiên tồn tại cho mọi ECS**. Theo tài liệu, ECS không tự backup cloud disk chỉ vì đã tạo instance. Cần xác minh policy đã được apply, lần tạo gần nhất thành công và retention thực tế.

### 10.3. Những thời điểm snapshot có thể biến mất

| Sự kiện | Manual snapshot | Automatic snapshot |
| --- | --- | --- |
| Release disk | **Không tự xóa vì disk release** | Bị xóa nếu bật *Delete Automatic Snapshots While Releasing Disk* |
| Hết retention riêng | Có thể tự xóa theo thời hạn được chọn | Tự xóa theo retention policy |
| Quota snapshot của disk đầy | Không tự xóa manual theo cơ chế oldest-auto | Hệ thống có thể loại automatic snapshot cũ nhất |
| Xóa thủ công bằng API/console | Có thể xóa theo quyền/quan hệ resource | Có thể xóa; policy vẫn có thể tạo snapshot lần sau |
| Replace system disk | Manual snapshot cũ còn, nhưng không rollback disk ID mới | Có thể bị xóa theo flag khi disk cũ release |

Với **cross-region snapshot copy**, kiểm tra **bản copy thực sự hoàn tất** và có retention phù hợp ở Region đích; đừng suy rằng bật checkbox replication đồng nghĩa có một bản khôi phục sẵn.

## 11. Khôi phục sau khi disk/ECS bị release

### 11.1. Nếu disk còn tồn tại

1. Lọc **Region, Resource Group, Disk ID** trên ECS → Block Storage → Disks.
2. Xác nhận disk ở trạng thái **Unattached** và không có tác vụ snapshot/attach đang chạy.
3. Chọn ECS mục tiêu ở **cùng AZ** với disk (trừ loại zone-redundant được hỗ trợ); kiểm tra instance family, quota, RAM và SG.
4. Attach **như data disk**, không nhầm với system disk hiện tại.
5. Trên ECS, dùng `lsblk`, `blkid`, `findmnt` hoặc Disk Management để nhận diện đúng volume; **không initialize/format** disk có dữ liệu.
6. Mount đọc hoặc chỉ đọc trong điều tra quan trọng, kiểm tra dữ liệu và ứng dụng; cập nhật `fstab` theo UUID khi cần và kiểm tra boot.

Nếu disk có mã hóa bằng **KMS key**, phải còn quyền sử dụng khóa và khóa ở trạng thái hợp lệ. Việc giữ ciphertext nhưng mất quyền/khóa giải mã có thể khiến dữ liệu không thể khôi phục.

### 11.2. Nếu disk đã bị release nhưng snapshot còn

Không thể “gọi lại” disk ID đã release. Luồng khôi phục phổ biến:

~~~mermaid
flowchart LR
    SNAP["Snapshot còn hợp lệ"] --> NEWDISK["Create data disk from snapshot"]
    NEWDISK --> ECS["Attach vào ECS hỗ trợ trong AZ phù hợp"]
    ECS --> VERIFY["Mount an toàn + kiểm tra checksum/app"]
    VERIFY --> RESTORE["Khôi phục data vào dịch vụ mới / app"]
~~~

Đối với snapshot chứa data disk, tạo **disk mới từ snapshot**, attach và kiểm tra. Snapshot được tạo từ **system disk cũ** cũng có thể là nguồn phục hồi tệp bằng cách tạo một disk mới rồi gắn như data disk; cần kiểm tra điều kiện từng loại snapshot và bản sao. Hãy giữ nguyên nguồn snapshot đến khi khôi phục được xác minh.

**Phân biệt rollback và tạo disk mới:**

- **Rollback disk bằng snapshot** chỉ áp dụng cho **chính disk gốc** mà snapshot được tạo từ đó, có điều kiện trạng thái và có thể xóa các thay đổi sau snapshot.
- **Create disk from snapshot** tạo **một disk ID mới**, phù hợp khi disk gốc đã bị release hoặc muốn clone vào môi trường test.
- Snapshot đã copy hoặc chia sẻ có giới hạn đối với rollback disk gốc; theo tài liệu ECS, shared snapshots và snapshot copies không dùng để rollback trực tiếp.

### 11.3. Nếu disk và mọi bản backup đều mất

ECS release là thao tác **không thể đảo ngược** đối với chính instance. Nếu disk bị release và mọi bản snapshot/backup hữu dụng cũng đã mất, không được hứa có thể phục hồi dữ liệu bằng cách tạo ECS tên cũ. Cần kiểm tra bản sao ở OSS, RDS backup, image, NAS, vùng dự phòng, nguồn dữ liệu upstream hoặc bản backup ngoài Alibaba Cloud. Nếu không có, ghi nhận sự cố mất dữ liệu và đánh giá tác động.

## 12. Chiến lược cho Auto Scaling và ECS thay thế thường xuyên

Trong mô hình **ESS/Auto Scaling**, instance có thể bị release khi scale-in hoặc instance refresh. Nếu các ECS trong nhóm có dữ liệu chỉ nằm trên disk cục bộ, thay một instance có thể làm mất dữ liệu mà không có thao tác “Delete” thủ công từ người vận hành.

Thiết kế khuyến nghị:

1. **System disk bất biến**: chạy OS và ứng dụng theo image, phát hành version; không coi system disk là nguồn dữ liệu nghiệp vụ bền vững.
2. **Session/shared data ra ngoài**: Redis/session store, RDS, OSS hoặc NAS tùy kiểu dữ liệu và nhất quán cần thiết.
3. **Data disk độc lập** chỉ dùng khi có quy trình gắn/gỡ và owner/retention rõ. Không tự động cho mỗi ECS trong scaling group giữ disk vô thời hạn khi instance bị thay.
4. **Logs ngoài instance**: gửi SLS/OSS trước khi node rời pool; không dựa vào `/var/log` để lưu bằng chứng kiểm toán.
5. **Scale-in lifecycle hook**: nếu workload ghi dữ liệu quan trọng, cần dừng nhận job mới, flush/checkpoint và xác nhận trước khi ECS bị release.
6. **Theo dõi orphan disks/snapshots**: scaling group hoạt động hàng tuần có thể tạo nhiều đĩa retained và snapshot không còn chủ sở hữu.

Nếu workload cần volume bền vững riêng theo node, phải thiết kế cơ chế ánh xạ disk ID ↔ logical workload, attach an toàn và dữ liệu giữa các bản sao. Đừng giả định ESS tự attach lại một retained disk cũ cho ECS mới theo ý định nghiệp vụ nếu chưa cấu hình workflow tương ứng.

## 13. Bảo mật và kiểm soát xóa dữ liệu

| Lớp | Biện pháp đề xuất |
| --- | --- |
| **RAM least privilege** | Phân biệt vai trò xem disk, tạo snapshot, sửa thuộc tính, release ECS và release disk; không dùng root AccessKey |
| **Approval** | Hai người phê duyệt production, nhất là khi bật release-with-instance hoặc delete-auto-snapshots |
| **Release protection** | Bật bảo vệ release cho ECS cần bảo vệ khỏi thao tác ngoài ý muốn; hiểu giới hạn và quy trình thay đổi |
| **MFA / Control Policy** | Yêu cầu MFA hoặc guardrail cấm xóa một số tài nguyên theo hỗ trợ Resource Directory/RAM |
| **Encryption** | Dùng cloud disk/snapshot encryption; kiểm soát KMS key và audit quyền sử dụng key |
| **Audit** | ActionTrail/CloudMonitor alert cho thao tác rủi ro: DeleteInstance, DeleteDisk, ModifyDiskAttribute, DeleteSnapshot theo khả năng sự kiện |
| **Data retention** | Nhãn owner, data-class, expiration; chính sách retention không quá ngắn hoặc giữ vô thời hạn vô lý |
| **Incident response** | Có quy trình giữ snapshot chứng cứ, kiểm tra checksum, không sửa dữ liệu nguồn khi điều tra |
| **Billing hygiene** | Báo cáo cloud disk Unattached, snapshot mồ côi và EIP còn phí theo account/Region |

**Mã hóa không thay backup.** Nếu KMS key bị disable/xóa hoặc quyền truy cập bị thu hồi, disk/snapshot được mã hóa có thể trở thành không đọc được. Cần có kế hoạch bảo vệ key tương xứng với retention và nghĩa vụ khôi phục.

**Xóa để tuân thủ:** đối với dữ liệu cá nhân/hợp đồng, quyết định giữ hoặc hủy dữ liệu phải dựa vào chính sách lưu trữ, pháp luật và owner. “Release ECS” không đảm bảo mọi bản sao snapshot, OSS backup, log và bản copy liên Region đã được xóa. Ngược lại, xóa snapshot sớm có thể vi phạm retention.

## 14. Tài nguyên còn phí sau khi ECS biến mất

Việc release ECS có thể dừng phần tính phí compute nhưng các tài nguyên độc lập vẫn tiếp tục được tính tiền.

| Tài nguyên | Vì sao còn phí? | Cách xử lý |
| --- | --- | --- |
| **Retained data disk** | Disk vẫn tồn tại pay-as-you-go dù Unattached | Gán owner, kế hoạch attach/backup hoặc release được duyệt |
| **Retained system disk** | Chuyển thành data disk pay-as-you-go sau khi ECS release | Đánh giá nhu cầu forensic/restore, đặt hạn xóa |
| **Manual snapshot** | Giữ theo retention/thao tác riêng | Theo dõi phí và expire đúng chính sách |
| **Automatic snapshot** | Nếu không bị xóa cùng disk, tiếp tục lưu tới hết retention/quota | Kiểm tra policy và chi phí snapshot storage |
| **Cross-region snapshot copy** | Bản sao tại Region đích tính phí lưu và có thể phí replication | Kiểm tra cả source/destination |
| **EIP, OSS, NAS, RDS, logs** | Tài nguyên độc lập với một ECS | Rà owner, dependency và policy; không xóa mù quáng |

Mô hình TCO tham khảo, **không phải công thức tính cước chính thức**:

~~~text
monthly_cost_after_instance_release ≈
    sum(retained_cloud_disk_capacity_cost)
  + sum(snapshot_storage_cost_by_region_and_retention)
  + snapshot_replication_and_archive_related_costs
  + independent_EIP_OSS_NAS_RDS_log_resources
~~~

**Ví dụ:** một ECS đã bị release nhưng giữ một data disk 500 GiB, snapshot manual 200 GiB dữ liệu hiệu dụng và các bản tự động 14 ngày. Công ty phải tiếp tục thanh toán những tài nguyên còn lưu (cách tính snapshot thực tế có thể theo block dữ liệu duy nhất và loại snapshot); không thể suy ra chi phí chính xác bằng cách cộng đơn giản dung lượng file.

Đối với cloud disk giữ lâu mà ít truy cập, có thể cân nhắc snapshot/backup hoặc phương án lưu trữ phù hợp rồi release disk, **sau khi kiểm thử restore** và đối chiếu thời gian phục hồi. Không tối ưu chi phí bằng cách xóa bản phục hồi duy nhất.

## 15. Thực hành 1 – Quan sát thuộc tính trước khi xóa ECS (không phá dữ liệu)

**Môi trường:** tài khoản sandbox có quyền đọc ECS/Disks/Snapshots. Không release bất kỳ tài nguyên production nào trong bài này.

### 15.1. Điều tra trên console

1. Mở **ECS Console → Instances**, chọn đúng Region/Resource Group và ghi instance ID.
2. Vào tab **Block Storage** để liệt kê system disk, data disk; mở trang chi tiết từng disk ID.
3. Với mỗi disk, ghi lại: loại, category, size, AZ, disk state, billing, owner tag và hai thuộc tính **Release Disk with Instance** / **Delete Automatic Snapshots While Releasing Disk**.
4. Mở **Snapshots** và tìm theo disk ID; ghi snapshot ID, manual/automatic, thời gian, trạng thái, retention và Region.
5. Tra các automatic snapshot policies đang apply cho disk; ghi job gần nhất có thành công không.
6. Lập bảng dự đoán các tài nguyên **bị xóa / được giữ / tiếp tục tính phí** khi ECS release.

### 15.2. Ví dụ câu lệnh CLI chỉ đọc

~~~bash
# Chỉ là lệnh tra cứu khi Alibaba Cloud CLI đã được cấu hình đúng quyền.
# Thay ví dụ bằng Region và instance/disk ID thật trong sandbox.
aliyun ecs DescribeDisks --RegionId ap-southeast-1 --InstanceId i-example123
aliyun ecs DescribeSnapshots --RegionId ap-southeast-1 --DiskId d-example123
~~~

Khi dùng CLI thật, kiểm tra **RAM principal/account** trong profile, nội dung trả về và tài liệu phiên bản API. Đừng in AccessKey Secret/STS token vào log hoặc công cụ phân tích chung. Các lệnh trên là mẫu không phá hủy; không có kết quả cloud thật được giả định.

### 15.3. Mẫu báo cáo kiểm kê

| Disk ID | Loại/cách tạo | Attached? | Release with ECS | Delete automatic snapshot with disk | Kết quả dự kiến |
| --- | --- | --- | --- | --- | --- |
| `d-os-example` | System | Có | Bật | Tắt | Disk bị release; snapshots còn theo retention |
| `d-temp-example` | Data tạo cùng ECS | Có | Bật | Bật | Disk + automatic snapshots bị release |
| `d-data-example` | Data payg tạo riêng | Có | Tắt | Tắt | Disk giữ, tính phí; snapshots theo policy |
| `d-archive-example` | Data từng attached | Không | Bật | Bật | ECS release **không ảnh hưởng** disk đã Unattached |

Những kết quả này dựa trên giả định mỗi disk có cờ như trong bảng. Nếu data disk được tạo theo cơ chế khác, xác nhận trạng thái thực tế chứ không áp dụng máy móc.

## 16. Thực hành 2 – Phục hồi bản sao mà không xóa ECS

Để chứng minh khả năng khôi phục mà không gây rủi ro:

1. Trong sandbox, tạo data disk nhỏ mới và gắn với ECS thử nghiệm; **chỉ format disk mới trống đã được định danh chắc chắn**.
2. Tạo một file vô hại như `/mnt/lab/retention-test.txt` với nội dung version `v1`; ghi checksum.
3. Quiesce dữ liệu phù hợp, **tạo manual snapshot** và chờ trạng thái hoàn tất.
4. Sửa file thử thành `v2` trên disk gốc.
5. Tạo **data disk mới từ snapshot**; attach vào ECS test trong AZ được hỗ trợ. **Không format lại disk được tạo từ snapshot.**
6. Mount bản sao read-only nếu có thể, kiểm tra file là `v1`, so checksum; xác nhận disk gốc vẫn là `v2`.
7. Unmount an toàn, detach disk bản sao, dọn tài nguyên lab sau khi đã ghi kết quả và đúng quy trình phê duyệt.

Ví dụ lệnh đọc xác nhận sau khi mount:

~~~bash
# Không ghi/format; đường dẫn mount chỉ là ví dụ đã mount bởi người vận hành.
cat /mnt/restore/retention-test.txt
sha256sum /mnt/restore/retention-test.txt
findmnt /mnt/restore
~~~

**Tiêu chí:** chứng minh snapshot có thể khôi phục nội dung tại thời điểm chụp, biết disk ID mới khác disk gốc, và quan sát được chi phí disk/snapshot phát sinh trong thời gian lab.

## 17. Case study: thay ECS ứng dụng trong nền tảng bán hàng

**Bối cảnh giả định:** một cửa hàng vận hành API Spring Boot trên ECS. Upload ảnh sản phẩm được lưu ở OSS; đơn hàng nằm trong RDS. ECS có system disk 80 GiB và data disk 200 GiB chứa các báo cáo CSV xuất trong ngày. Nhóm DevOps muốn release ECS cũ sau khi tạo ECS mới.

### 17.1. Tình huống rủi ro

- **System disk**: release-with-instance bật; dữ liệu hệ điều hành mất sau release. Chấp nhận được nếu app/image/version, secret và logs đã được quản lý ngoài ECS.
- **Data disk báo cáo**: nếu tạo cùng ECS nên có thể release-with-instance mặc định bật. Xóa ECS mà không đổi cờ làm báo cáo trong ngày mất.
- **Automatic snapshots**: nếu data disk bật delete-automatic-snapshots-with-disk, các snapshot có thể bị xóa ngay cả khi retention policy còn 14 ngày.
- **OSS/RDS**: không bị xóa do release một ECS này, nhưng cần xác nhận data thực sự đã được lưu đúng nơi, không chỉ lưu file đệm ở `/tmp` hoặc disk riêng.

### 17.2. Phương án triển khai

1. Tắt ghi báo cáo trên ECS cũ, chờ các job đang chạy hoàn tất hoặc chuyển job sang ECS mới.
2. Đưa báo cáo CSV sang **OSS** theo prefix và quyền được duyệt; kiểm tra checksum/mức đầy đủ, lifecycle/retention của bucket.
3. Tạo **manual snapshot** của data disk và chờ hoàn tất; áp dụng retention phù hợp nhu cầu khôi phục.
4. Nếu còn cần giữ data disk để đối soát, **tắt release-with-instance** của data disk; đảm bảo automatic snapshot không bị xóa ngoài ý muốn và có owner chi phí.
5. Gỡ ECS cũ khỏi ALB/worker group an toàn; kiểm tra ECS mới hoạt động và không phụ thuộc disk cũ.
6. Release ECS cũ theo change plan; đối chiếu disk/snapshot còn, RDS/OSS vẫn phục vụ, và tài nguyên nào tiếp tục tính phí.
7. Sau khi hoàn tất đối soát, dùng change riêng để quyết định release data disk retained. Không xóa cả manual snapshot và OSS copy nếu chưa có bản backup được chấp thuận.

### 17.3. Ma trận nghiệm thu

| Trường hợp | Kỳ vọng |
| --- | --- |
| ECS cũ đã release | Không còn instance ID cũ; user traffic chuyển qua ECS mới |
| System disk đã bật release-with-instance | Disk không còn; còn image/backup nếu được yêu cầu |
| Data disk cũ đã tắt release-with-instance | Disk còn dưới dạng Unattached, có owner và chi phí |
| Snapshot manual | Còn và có trạng thái/retention hợp lệ |
| Automatic snapshot có cờ xóa tắt | Còn theo retention/quota, không tự biến mất vì release disk |
| Báo cáo trên OSS | Kiểm tra số file, checksum, quyền truy cập từ ECS mới |
| RDS | Dữ liệu đơn hàng truy cập bình thường qua endpoint/credential mới |
| Tài chính | Có dự toán phí retained disk/snapshot và ngày review xóa |

## 18. Các lỗi thường gặp và cách điều tra

| Hiện tượng | Nguyên nhân có thể | Việc cần làm |
| --- | --- | --- |
| Release ECS xong không thấy data disk | Thuộc tính release-with-instance đang bật | Tìm snapshot/backup còn, kiểm tra audit; không giả định disk khôi phục được |
| ECS đã xóa nhưng hóa đơn disk còn | Disk giữ ở Unattached hoặc system disk giữ thành data disk | Lọc disk ID/owner, xác minh và quyết định giữ/xóa |
| Không thấy automatic snapshot sau khi release | Bật delete-auto-snapshots-with-disk hoặc hết retention/quota | Xem cờ, policy, event/audit và snapshot listing |
| Manual snapshot còn nhưng không rollback được | Snapshot thuộc **disk gốc đã release** hoặc disk ID đã thay | Tạo disk mới từ snapshot thay vì rollback |
| Attach disk retained bị từ chối | Khác AZ, loại disk/instance không tương thích, billing/quota | So Region/AZ, category, trạng thái và quyền |
| Attach được nhưng dữ liệu trống | Đã format/reinitialize nhầm disk hoặc mount sai volume | Dừng ghi, xác minh UUID/partition, đối chiếu snapshot |
| Filesystem lỗi sau detach | Chưa umount/quiesce, còn process ghi dữ liệu | Khôi phục từ snapshot, thay quy trình detach |
| Snapshot không chứa transaction mới nhất | Snapshot crash-consistent, dữ liệu còn trong buffer | App-consistent backup, quiesce và kiểm thử restore |
| Tắt delete-auto-snapshots nhưng snapshots vẫn mất | Hết retention, quota, xóa thủ công | Kiểm tra cả ba nguyên nhân |
| Disk mã hóa vẫn còn nhưng không đọc được | KMS key bị disable/xóa, thiếu quyền | Kiểm tra key state/permissions; khôi phục từ bản backup hợp lệ |
| Release bị khóa | Release protection, subscription còn hạn hoặc quyền RAM | Kiểm tra chính sách và phê duyệt, không bypass guardrail |
| Auto Scaling release ECS bất ngờ | Scale-in hoặc instance refresh | Tách state khỏi node, cấu hình lifecycle hook/backup |
| Còn phí EIP/log/snapshot dù ECS hết | Tài nguyên được tính phí độc lập | Rà inventory và billing theo Region/account |

### 18.1. Lưu ý về sự cố đã xảy ra

Khi nghi có xóa nhầm dữ liệu, **không tự động tạo thêm disk/format/rollback ngay**. Thu chứng cứ disk ID, snapshot ID, tài khoản, Region, thời điểm UTC, Change ID và lịch sử thao tác. Xác định có source backup nào chưa bị ghi đè; phục hồi vào **môi trường tách biệt** trước khi cho ứng dụng dùng. Nếu dữ liệu nhạy cảm hoặc có yêu cầu điều tra, phối hợp đội bảo mật và owner.

## 19. Checklist quyết định trước khi bấm Release ECS

- [ ] Đúng Region, account, resource group và ECS instance ID.
- [ ] Có phê duyệt thay đổi và người chịu trách nhiệm dữ liệu.
- [ ] Đã phân loại system/data/local disk, mountpoint, dữ liệu trên từng disk.
- [ ] Đã chụp lại trạng thái `Release Disk with Instance` của **từng disk**.
- [ ] Đã chụp lại `Delete Automatic Snapshots While Releasing Disk`.
- [ ] Đã kiểm tra manual/automatic snapshots, retention, quota và Region của bản copy.
- [ ] Backup/snapshot quan trọng đã **hoàn tất** và có **restore test** theo mức RPO/RTO.
- [ ] Đã xác nhận dữ liệu không chỉ tồn tại trên system disk hoặc local disk.
- [ ] Ứng dụng đã drain/quiesce, đồng bộ/log/cron/queue được xử lý an toàn.
- [ ] Đã tắt release-with-instance đối với disk cần giữ; có kế hoạch tính phí/expire.
- [ ] Đã kiểm tra KMS key và quyền đọc bản khôi phục mã hóa.
- [ ] Đã kiểm tra Auto Scaling, ALB, DNS, OSS, RDS, NAS, EIP và log liên quan.
- [ ] Sau release có bước kiểm tra disk/snapshot còn, chi phí và ứng dụng mới hoạt động.
- [ ] Có rollback/recovery plan hợp lệ; không dựa vào việc “undelete” ECS.

## 20. Câu hỏi tự kiểm tra

**1. Xóa ECS có luôn xóa data disk không?** Không. Điều đó phụ thuộc cờ **Release Disk with Instance**, trạng thái attached và loại disk. Data disk pay-as-you-go tạo riêng mặc định thường không được release theo ECS.

**2. System disk mặc định thế nào?** Release cùng ECS. Nếu tắt cờ release-with-instance trước khi release, system disk có thể được giữ thành **data disk pay-as-you-go**.

**3. Tắt Release Disk with Instance có giữ được snapshot vĩnh viễn không?** Không. Disk còn, nhưng snapshot vẫn có retention, quota và quyền xóa riêng.

**4. Disk bị release nhưng manual snapshot còn thì khôi phục bằng cách nào?** Tạo **disk mới từ snapshot**, attach/mount theo điều kiện rồi sao chép/khôi phục dữ liệu; không rollback một disk ID đã mất.

**5. Automatic snapshot policy đặt 30 ngày thì có chắc snapshot tồn tại 30 ngày sau khi disk release không?** Không. Nếu disk bật **Delete Automatic Snapshots While Releasing Disk**, snapshot bị xóa cùng disk dù chưa hết hạn.

**6. Vì sao stop ECS không tương đương release?** Stop giữ ECS/disk để start lại; release xóa vĩnh viễn ECS và các disk được cấu hình release cùng.

**7. Vì sao snapshot không nhất thiết bảo vệ được mọi transaction database?** Snapshot thường crash-consistent; dữ liệu chưa flush hoặc trạng thái nhiều disk có thể không nhất quán ở mức ứng dụng.

**8. Cloud disk Unattached có tiếp tục tính phí không?** Có thể có, đặc biệt data disk pay-as-you-go. Cần kiểm tra billing và chỉ release khi đã hết yêu cầu giữ.

**9. Có thể lấy snapshot của system disk cũ để rollback system disk mới sau khi thay OS không?** Không trực tiếp. Cần tạo disk mới từ snapshot và lấy dữ liệu hoặc dùng phương án backup/image tương thích.

**10. ECS trong Auto Scaling có phù hợp để lưu dữ liệu đơn hàng duy nhất không?** Không. Node có thể bị release; nên lưu dữ liệu đơn hàng trong RDS/backup nghiệp vụ và dùng ECS như compute có thể thay thế.

## 21. Tài liệu tham khảo Alibaba Cloud

Các nguồn chính thức sau là cơ sở cho hành vi cloud disk, thuộc tính release và snapshot. **Luôn kiểm tra tài liệu theo Region, billing method và loại disk hiện hành** trước khi thay đổi production.

1. [ECS – Release a cloud disk](https://www.alibabacloud.com/help/en/ecs/user-guide/release-a-disk) – mặc định, thao tác và ảnh hưởng của Release Disk with Instance; cập nhật 22/10/2026.
2. [ECS – Release an instance](https://www.alibabacloud.com/help/en/ecs/user-guide/release-an-instance) – rủi ro dữ liệu khi release ECS, Stop vs Release, chi phí còn lại; cập nhật 16/09/2026.
3. [ECS – Create and use cloud disks](https://www.alibabacloud.com/help/en/ecs/user-guide/quickly-create-and-use-disks/) – vòng đời system/data disk.
4. [ECS – Detach a data disk](https://www.alibabacloud.com/help/en/ecs/user-guide/detach-a-data-disk/) – quiesce, unmount và detach an toàn.
5. [ECS – Attach a data disk](https://www.alibabacloud.com/help/en/ecs/user-guide/attach-a-data-disk) – điều kiện AZ, thuộc tính release với instance và disk gốc.
6. [ECS – Automatic snapshot policy](https://www.alibabacloud.com/help/en/ecs/user-guide/automatically-create-snapshots/) – lịch, retention, quota, xóa snapshot tự động.
7. [ECS – Create automatic snapshot policy](https://www.alibabacloud.com/help/en/ecs/user-guide/create-an-automatic-snapshot-policy-1) – cấu hình policy, copy liên Region và chi phí.
8. [ECS – Configure automatic snapshots for a disk](https://www.alibabacloud.com/help/en/ecs/user-guide/configure-multiple-automatic-snapshot-policies-for-a-cloud-disk-whitelist) – cơ chế xóa automatic snapshots khi release disk.
9. [ECS – Snapshot overview](https://www.alibabacloud.com/help/en/ecs/user-guide/snapshot-overview/) – giới hạn, crash consistency và các tình huống khôi phục.
10. [ECS – Create a snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-snapshot) – manual snapshot, retention.
11. [ECS – Create a data disk from a snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-cloud-disk-using-a-snapshot) – nhân bản/khôi phục disk từ snapshot.
12. [ECS – Roll back a disk from a snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/roll-back-a-disk-by-using-a-snapshot) – chỉ rollback disk gốc, khác tạo disk mới.
13. [ECS – Replace system disk (OS)](https://www.alibabacloud.com/help/en/ecs/user-guide/replace-the-operating-system-of-an-instance-1) – disk ID đổi và dữ liệu OS cũ bị xóa.
14. [ECS – Data protection and recovery FAQ](https://www.alibabacloud.com/help/en/ecs/data-protection-and-recovery-faqs) – manual/automatic snapshot và rủi ro disk release.
15. [ECS – Disk encryption](https://www.alibabacloud.com/help/en/ecs/user-guide/encryption-overview) – KMS key, disk/snapshot encryption và tác động khi mất khóa.
16. [ECS – Disk attachment, initialization and release FAQ](https://www.alibabacloud.com/help/en/ecs/disk-attachment-initialization-and-release-faqs) – giới hạn billing/attach và retention sau xóa.

**Tổng kết:** **Release ECS là xóa máy, không phải một chính sách sao lưu dữ liệu**. Trước mọi thao tác, hãy lập bảng **ECS ID → Disk ID → Release-with-instance → Delete-auto-snapshots-with-disk → Retention → Owner → Phí → Restore plan**. Chỉ khi đã biết chính xác dữ liệu nào bị mất, dữ liệu nào được giữ và đã kiểm thử khôi phục thì việc xóa ECS mới có thể được coi là một thay đổi vận hành có kiểm soát.
