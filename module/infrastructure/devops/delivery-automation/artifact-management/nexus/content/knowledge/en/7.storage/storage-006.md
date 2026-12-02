# Đặt ngưỡng theo dõi và cảnh báo dung lượng

> **Chương:** Lưu trữ
> **Học phần:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`
> **Bối cảnh:** Sonatype Nexus Repository lưu trữ và phân phối artifact Maven, npm, Docker trong chuỗi build, release và triển khai. Ngưỡng dung lượng cần phản ánh không chỉ ổ đĩa chứa artifact mà cả database, dữ liệu tạm, log, blob store bên ngoài và tốc độ tăng theo lịch CI/CD.

## 1. Mục tiêu bài học

Sau bài này, người học có thể:

1. Lập bản đồ những vị trí Nexus dùng để lưu trữ và xác định **đơn vị tài nguyên thực sự có thể đầy**.
2. Phân biệt số liệu **đã sử dụng**, **có thể ghi thêm**, **inode**, **dung lượng logic của blob store**, **quota** và **chi phí lưu trữ**.
3. Thiết kế ít nhất ba lớp cảnh báo: **ngưỡng tuyệt đối**, **ngưỡng phần trăm** và **dự báo thời gian tới giới hạn**.
4. Tạo các ví dụ kiểm tra thủ công và cảnh báo bằng hệ thống giám sát như Prometheus/Alertmanager, Kubernetes hoặc nền tảng tương đương.
5. Xây dựng runbook khi có cảnh báo warning/critical, sử dụng cleanup và compact đúng thứ tự, giữ artifact phục vụ phát hành và rollback.
6. Kiểm thử cảnh báo, người nhận, quy trình escalation và khả năng phục hồi mà không phải đợi sự cố đầy đĩa thật.

> **Nguyên tắc:** Cảnh báo đủ sớm để còn thời gian hành động. Nếu chỉ báo động ở mức 99% đã sử dụng, thao tác dọn dẹp, snapshot, tăng volume hoặc khôi phục dịch vụ có thể không còn đủ thời gian thực hiện.

## 2. Vì sao Nexus cần theo dõi dung lượng chủ động?

Trong một Nexus Repository đang phục vụ nhiều pipeline, dung lượng có thể tăng từ các nguồn rất khác nhau:

- Maven hosted giữ các bản `.jar`, `.pom` và metadata của sản phẩm nội bộ; các bản release cũ có thể còn được giữ để rollback.
- Maven/npm proxy cache những dependency mà nhiều build tải từ upstream; cache tăng khi các dự án chuyển version hoặc thêm công cụ.
- Docker hosted/proxy giữ manifests, layers và những image tag; cùng một tag không đồng nghĩa chỉ có một tệp.
- Database hoặc metadata store có thể tăng theo số component/asset, task, cấu hình và lịch sử vận hành.
- File log, GC log, heap dump khi JVM gặp lỗi, tệp tải lên chưa hoàn thành, dữ liệu tạm và backup tại chỗ cũng chiếm storage.
- Snapshot hệ thống tệp hoặc cơ chế retention ở object storage có thể giữ dữ liệu sau khi Nexus đánh dấu xóa.

**Hậu quả khi storage đầy** có thể gồm thất bại upload/publish, lỗi đọc/ghi metadata, task cleanup không chạy được, dịch vụ chậm hoặc không khởi động. Tài liệu yêu cầu hệ thống của Sonatype nêu rằng Nexus phải có **ít nhất 4 GB dung lượng đĩa khả dụng**; khi còn dưới mức này, database có thể chuyển sang chế độ chỉ đọc. Ngưỡng 4 GB là **mức sàn cần kiểm tra theo phiên bản**, không phải ngưỡng vận hành an toàn cho một instance có hàng trăm gigabyte hoặc terabyte artifact.

### Ví dụ tác động đến CI/CD

Giả sử nhóm phát triển đã được cấp quyền push image tới `docker-hosted`. Build và kiểm thử đều thành công, nhưng lúc `docker push` Nexus hết dung lượng blob store. CI báo lỗi upload; quá trình release bị dừng và pipeline khác có thể gặp lỗi tương tự. Nếu alert warning đã xuất hiện từ trước vài ngày, đội vận hành có thể mở rộng storage hoặc xử lý retention đúng chính sách trong cửa sổ bảo trì.

## 3. Phải biết nơi nào có thể đầy

Một ngưỡng trên `/` (root filesystem) của VM có thể hoàn toàn bỏ sót việc `/srv/nexus-blobs` được mount trên volume riêng. Trên Kubernetes, node còn nhiều dung lượng không có nghĩa PVC của Nexus còn trống. Với blob store dùng object storage, dung lượng logic, quota, số object hoặc ngân sách chi phí có thể nằm ngoài filesystem của pod.

| Lớp lưu trữ | Ví dụ vị trí | Chỉ số cần giám sát | Rủi ro khi bỏ qua |
| --- | --- | --- | --- |
| **Data directory** | `$NEXUS_DATA`, `/nexus-data` | Available bytes, used %, inode, tốc độ tăng, I/O | Database/metadata/log không ghi được |
| **File blob store** | `/nexus-data/blobs` hoặc volume riêng | Available bytes trên filesystem thực, inode, dung lượng blob được Nexus báo, trạng thái blob store | Build không publish/download được artifact |
| **Embedded database** | Dữ liệu cục bộ trong data directory tùy phiên bản | Disk free, write latency, DB errors, file growth | Mất khả năng ghi metadata, read-only |
| **Database ngoài** | PostgreSQL tự quản lý hoặc dịch vụ managed | Free storage/quota, tăng trưởng DB/WAL, IOPS, connection health | Nexus không thể cập nhật metadata |
| **Object blob store ngoài** | Bucket hoặc dịch vụ object storage được edition hỗ trợ | Dung lượng/bytes, object count, quota/cost, request errors, lifecycle status | Chi phí vượt hạn mức hoặc lỗi object API |
| **Log/tmp/heap dump** | `$NEXUS_DATA/log`, thư mục tạm JVM | Free bytes, log growth, dump size, inode | Log/dump làm đầy filesystem chia sẻ |
| **Filesystem chứa backup/snapshot** | Volume hoặc bucket backup riêng | Backup capacity, retention, snapshot age, thành công/thất bại | Không giữ đủ bản sao hoặc ảnh hưởng dữ liệu đang chạy |
| **Container/host/Kubernetes** | Docker volume, PVC/PV, node ephemeral storage | PVC usable bytes, volume expansion, node ephemeral storage | Pod bị evict, OOM/I/O errors hoặc mount read-only |

### 3.1. Phân biệt repository và blob store

Một **repository** là nơi client Maven/npm/Docker tải hoặc publish theo endpoint logic; **blob store** giữ dữ liệu nhị phân và các file liên quan phía storage. Nhiều repository có thể cùng sử dụng **một blob store**, và nhiều blob store có thể cùng nằm trên **một filesystem**.

Do đó:

- Không cộng `Available Space` của hai blob store cùng dùng một ổ đĩa để suy ra tổng dung lượng còn lại.
- Không chỉ tạo một alert theo tên repository; phải biết **backend dùng chung** của hosted/proxy và nơi có khả năng hết dung lượng.
- Group repository là endpoint kết hợp các member cùng format; nó không tự mang ý nghĩa có thêm một bản sao vật lý của mọi artifact.
- File blob store và object blob store có metric/chi phí khác nhau; không mặc định `df` của pod cho biết dung lượng còn lại của bucket.

### 3.2. Xác nhận đường dẫn và quyền

Trước khi đặt alert, xác định chính xác data directory của tiến trình và các đường dẫn blob store được cấu hình trong Nexus. Tham khảo **Settings → Repositories → Blob Stores** ở giao diện Classic, hoặc đường dẫn tương đương của phiên bản hiện tại. Ghi rõ blob store nào thuộc filesystem/PVC nào, database nằm ở đâu, và có backend ngoài hay không.

Sơ đồ kiểm kê mẫu:

```mermaid
flowchart TB
    CI["CI/CD: Maven, npm, Docker"] --> NX["Nexus Repository"]
    NX --> HOST["Hosted repositories"]
    NX --> PROXY["Proxy repositories"]
    HOST --> STORE_A["Blob store A: PVC /nexus-data"]
    PROXY --> STORE_A
    NX --> DB["Metadata/database: volume hoặc DB ngoài"]
    NX --> LOG["Log, tmp, heap dump"]
    NX --> STORE_B["Blob store B: object storage tùy edition"]
    MON["Metrics, log, quota, alerts"] --> STORE_A
    MON --> DB
    MON --> LOG
    MON --> STORE_B
```

Đây là ví dụ mô hình, không khẳng định mọi triển khai Nexus có object storage hay database ngoài.

## 4. Chọn đúng chỉ số và đơn vị

### 4.1. Dung lượng trống hữu dụng

Với filesystem, bộ chỉ số thường dùng gồm:

- **Total / size (GiB hoặc bytes):** tổng dung lượng filesystem.
- **Available (GiB hoặc bytes):** dung lượng tiến trình không đặc quyền còn có thể sử dụng, có thể thấp hơn `free` vì reserved blocks hoặc quota.
- **Used percentage (%):** phần trăm đã sử dụng được hệ thống giám sát tính nhất quán theo filesystem; nên ghi rõ cách tính.
- **Inodes free (%):** số lượng file có thể tạo thêm; có thể hết inode trước khi hết bytes.
- **Growth rate (GiB/ngày):** mức thay đổi dung lượng hữu dụng hoặc mức sử dụng qua thời gian.
- **Days to safety limit (ngày):** số ngày dự đoán tới ngưỡng cần hành động, có tính tới vùng dự phòng.

Một công thức phù hợp khi lấy dữ liệu từ exporter filesystem:

\[
\text{AvailablePct}=100\times\frac{\text{AvailableBytes}}{\text{SizeBytes}}
\]

\[
\text{UsedOrUnavailablePct}=100-\text{AvailablePct}
\]

Chỉ số thứ hai **bao gồm phần không khả dụng cho tiến trình**, có thể khác `Used%` hiển thị trong một số công cụ. Nên ưu tiên alert theo **available bytes** khi lo Nexus hết khả năng ghi, bởi đây là tài nguyên thực tế mà tiến trình cần.

**Đơn vị:** 1 GiB = \(2^{30}\) bytes; 1 GB = \(10^9\) bytes. Sonatype có trường soft quota nhập đơn vị MB; phải kiểm tra đơn vị hiển thị khi quy đổi để tránh đặt sai ngưỡng.

### 4.2. Inode và số lượng object

File blob store có thể chứa rất nhiều file nhỏ, metadata và cấu trúc thư mục. Nếu filesystem hết inode, upload vẫn có thể lỗi dù hiển thị còn hàng chục gigabyte. Vì vậy cần cảnh báo `inodes_free / inodes_total` nếu backend/OS hỗ trợ.

Đối với S3/object storage, không có phép ánh xạ trực tiếp sang inode hay `df -h`. Cần đo số object, số bytes, tỷ lệ lỗi, chi phí, quota/cấp dịch vụ và kiểm tra trạng thái backend từ provider và Nexus.

### 4.3. Soft quota của Nexus khác giới hạn vật lý

**Soft quota** trong cấu hình blob store có thể được đặt theo:

- **Space Used:** cảnh báo khi số bytes đã dùng vượt ngưỡng đã đặt.
- **Space Remaining:** cảnh báo khi dung lượng còn lại giảm xuống dưới ngưỡng.

Theo tài liệu Sonatype, vi phạm soft quota được ghi thành cảnh báo trong log, hiển thị trong trạng thái Blob Stores và có thể lấy qua API được hỗ trợ. **Soft quota không chặn thao tác đọc/ghi.** Vì thế phải bổ sung cảnh báo từ host/PVC/provider và quy trình tiếp nhận cảnh báo thay vì coi soft quota là cơ chế hard limit.

Ngoài ra, trạng thái/usage trên giao diện blob store không nhất thiết cập nhật theo thời gian thực: dữ liệu hiển thị có thể mang tính xấp xỉ hoặc được cập nhật theo cơ chế của phiên bản. Với tình huống mất kết nối sau startup, chỉ nhìn một biểu tượng trạng thái xanh có thể không đủ; cần quan sát lỗi thực tế và metric backend.

## 5. Thiết kế ngưỡng warning, critical và ngưỡng tuyệt đối

Không có một tỷ lệ an toàn chung cho mọi Nexus. Volume 100 GiB và volume 100 TiB không nên có chung một cách phản ứng chỉ dựa trên `80%`; tốc độ tăng theo ngày và thời gian mở rộng storage có thể khác rất lớn.

Bảng sau là **đề xuất khởi đầu cho môi trường học tập hoặc hệ thống mới chưa có dữ liệu baseline**; phải hiệu chỉnh sau khi theo dõi workload và xác nhận tài liệu phiên bản:

| Điều kiện giám sát | Warning / cần xử lý có kế hoạch | Critical / cần phản ứng ưu tiên | Ghi chú |
| --- | --- | --- | --- |
| Filesystem/PVC **dung lượng còn có thể ghi** | ≤ **20%** | ≤ **10%** | Đồng thời xét **GiB tuyệt đối**, không chỉ % |
| Filesystem/PVC **inode còn lại** | ≤ **15%** | ≤ **5%** | Áp dụng nơi có inode metric |
| Dự báo thời gian tới **ngưỡng dự phòng** | ≤ **14 ngày** | ≤ **7 ngày** | Cần dữ liệu tăng trưởng đủ tin cậy |
| Dung lượng trống tuyệt đối | Dưới **mức dự phòng vận hành** do đội đặt | Dưới mức tối thiểu được version hỗ trợ hoặc ngưỡng còn đủ cho tác vụ khẩn cấp | Tài liệu Sonatype nêu sàn 4 GB; không chọn 4 GB làm ngưỡng warning duy nhất |
| Blob store soft quota | Tiệm cận/vi phạm quota đã phê duyệt | Tiếp tục tăng nhanh, hoặc backend không thể ghi | Soft quota bản thân chỉ cảnh báo |
| Disk/volume hoặc backend **không truy cập được** | Cảnh báo ngay khi lặp lại có xác nhận | Không thể ghi/upload hoặc DB bị read-only | Alert lỗi khả dụng cần độc lập với alert % |
| Tốc độ tăng bất thường | Tăng vượt baseline tại giờ/ngày phát hành | Có thể vượt ngưỡng trước khi đội vận hành can thiệp | Bắt event build lại hàng loạt/Docker image burst |

### 5.1. Dùng kết hợp hai ngưỡng: % và GiB

Ví dụ:

- Volume nhỏ còn 8 GiB nhưng tỷ lệ free 12%: vẫn phải cảnh báo khẩn nếu phần dự phòng cần 15 GiB.
- Volume lớn còn 500 GiB với free 8%: phần trăm đã critical nhưng 500 GiB có thể còn đủ nhiều ngày; vẫn điều tra để xác định tốc độ tăng và giới hạn mở rộng.
- File metadata/DB nằm trên ổ riêng còn 6 GiB: nguy hiểm hơn con số free của blob volume dù repository UI vẫn mở bình thường.

Nên có cảnh báo **mức phần trăm**, **mức tuyệt đối dự phòng** và **sự kiện không thể ghi** cho từng tài nguyên quan trọng. Đối với database cục bộ, luôn kiểm tra sàn dung lượng tối thiểu mà Sonatype yêu cầu cho phiên bản đang dùng.

### 5.2. Tính tới thời gian xử lý thật

Ngưỡng warning phải đến trước tổng thời gian:

\[
T_{\text{hành động}}=T_{\text{phát hiện}}+T_{\text{phân tích}}+T_{\text{phê duyệt}}+T_{\text{mở rộng/dọn}}+T_{\text{dự phòng}}
\]

Ví dụ môi trường production cần 2 ngày phê duyệt mở rộng storage, 1 ngày triển khai và 2 ngày dự phòng khi gặp sự cố. Một ngưỡng dự báo warning trước 3 ngày là **quá muộn**; mục tiêu 14 ngày sẽ hợp lý hơn để khởi động quy trình trước.

### 5.3. Tránh cảnh báo liên tục

Không alert từng giây khi biểu đồ dao động quanh 20%:

- Dùng điều kiện duy trì trong **10–15 phút** với warning thông thường.
- Dùng thời gian ngắn hơn cho critical nếu tính năng/độ tin cậy của backend yêu cầu.
- Dùng hysteresis trong chính sách: sau khi warning free ≤20%, chỉ xác nhận khôi phục khi free phục hồi ổn định, ví dụ >23%.
- Dedupe khi cùng một filesystem vừa vi phạm ngưỡng warning vừa critical: gửi severity cao nhất; nhóm cùng resource để không spam.
- Nếu metric ngừng cập nhật, cần alert **no data/exporter down** riêng; không mặc định “không có metric = storage ổn”.

## 6. Dự báo dung lượng thay vì chỉ nhìn phần trăm

### 6.1. Công thức thời gian còn lại

Cho:

- \(C\): tổng dung lượng có thể dùng của volume.
- \(U\): mức đang sử dụng.
- \(F=C-U\): dung lượng còn có thể ghi, nếu hệ thống có reserved blocks/quota thì lấy số đo `AvailableBytes` thực tế làm \(F\).
- \(R\): lượng dự phòng phải giữ theo chính sách.
- \(G\): tốc độ tăng dung lượng dùng mỗi ngày (GiB/ngày), tính trên dữ liệu đã lọc nhiễu.

Nếu \(G>0\):

\[
T_{\text{tới dự phòng}}=\frac{\max(F-R,0)}{G}
\]

Nếu \(G\le0\), **không dùng công thức chia** và không kết luận “không bao giờ đầy”; cần quan sát nhu cầu tăng đột biến theo lịch release và giới hạn quota khác.

### 6.2. Ví dụ tính toán

Giả sử blob filesystem có dung lượng có thể dùng 1.000 GiB. Đầu tuần đã dùng 600 GiB; sau 7 ngày là 660 GiB. Hiện còn 340 GiB. Đội vận hành muốn luôn giữ dự phòng 150 GiB.

Tốc độ tăng trung bình:

\[
G=(660-600)/7\approx8{,}57\;\text{GiB/ngày}
\]

Thời gian tới mức dự phòng:

\[
T=(340-150)/8{,}57\approx22{,}2\;\text{ngày}
\]

Ở mức tăng này, chưa vi phạm ngưỡng dự báo warning **14 ngày**. Nhưng nếu tuần release kế tiếp tăng tới **30 GiB/ngày**:

\[
T=(340-150)/30\approx6{,}3\;\text{ngày}
\]

Dù dung lượng hiện mới dùng 66%, quy tắc **critical khi dự báo ≤7 ngày** đã có ý nghĩa. Chỉ dựa trên quy tắc “used ≥90%” sẽ phát hiện muộn.

### 6.3. Chọn khoảng đo đúng với workload

- **Cửa sổ 24 giờ:** nhạy với burst, hữu ích nhận diện release lớn nhưng dễ báo nhầm do cleanup hoặc backup.
- **Cửa sổ 7 ngày:** phản ánh nhịp công việc trong tuần và nhiều job CI định kỳ.
- **Cửa sổ 30 ngày:** quan sát xu hướng dài hạn, hỗ trợ mua thêm storage/quy hoạch ngân sách.

Nên hiển thị ít nhất hai cửa sổ, kèm những mốc deploy hoặc cleanup lớn để giải thích đồ thị. Nếu cleanup vừa chạy làm usage giảm mạnh, phép ngoại suy tuyến tính thuần túy có thể dự báo quá lạc quan; khi đó kiểm tra tốc độ nạp artifact trước cleanup và lịch phát hành tương lai.

### 6.4. Cần chú ý đến bản sao và snapshot

Nếu storage hỗ trợ snapshot/backup cùng volume hoặc object versioning, dùng được bao nhiêu dung lượng còn tùy vùng dành cho snapshot và chính sách của provider. Việc xóa một artifact khỏi UI Nexus chưa chắc làm bytes trên backend giảm ngay. Đồ thị dự báo nên bám **số available của nơi thực sự có thể đầy**, đồng thời theo dõi số blob đã soft-delete, chi phí backup và cơ chế thu hồi phù hợp.

## 7. Quan sát trên Linux/VM

### 7.1. Kiểm tra nhanh đường dẫn và dung lượng

Các câu lệnh dưới đây chỉ đọc, với ví dụ volume Nexus tại `/srv/nexus-data`. Thay đường dẫn theo cài đặt thực tế.

```bash
# Kiểm tra mount point, tổng và dung lượng có thể dùng.
df -h /srv/nexus-data

# Kiểm tra inode trên cùng filesystem.
df -i /srv/nexus-data

# Xác nhận filesystem thực tế của đường dẫn.
findmnt -T /srv/nexus-data

# Kiểm tra trạng thái dữ liệu/log: chỉ đọc, không xóa.
ls -ld /srv/nexus-data /srv/nexus-data/log
```

Nếu hệ thống là Docker, lấy đường dẫn volume thực từ `docker inspect` trước khi dùng `df` trên host. Nếu dữ liệu có file blob store ngoài data dir, phải đo **từng mount thực tế**.

Lệnh `du -sh` có thể giúp ước lượng dung lượng thư mục nhưng có thể tạo I/O lớn trên blob store chứa hàng triệu file; không dùng vòng quét đệ quy liên tục làm metric production. Thông thường, metric filesystem lấy từ OS/exporter hiệu quả hơn.

### 7.2. Kiểm tra từ Nexus

Ở phần quản trị Blob Stores:

1. Ghi tên từng blob store và repository nào dùng nó.
2. Ghi **type**, **path**, **used size**, **available space** và **soft quota** nếu UI/phiên bản hiển thị.
3. Xác nhận các blob store cùng thiết bị hay khác thiết bị, có nhóm blob store hoặc cloud backend.
4. Quan sát log warning soft quota và lỗi I/O bên cạnh metric OS.
5. Ghi timestamp của số liệu; không mặc định UI phản ánh ngay mọi lỗi runtime.

Nexus có thể phát hành metric/API khác nhau theo phiên bản và edition; kiểm tra tài liệu hiện hành trước khi viết exporter tự động, tránh hardcode endpoint không tồn tại.

## 8. Theo dõi trong Docker và Kubernetes

### 8.1. Docker named volume hoặc bind mount

Nếu Docker container được khởi chạy với `--mount source=nexus-data,target=/nexus-data`, dữ liệu nằm trên Docker volume của host. Để quan sát nguồn:

```bash
# Đọc mount thật của container, không dump toàn bộ env/secret.
docker inspect nexus \
  --format '{{range .Mounts}}{{println .Source " -> " .Destination}}{{end}}'

# Đọc dung lượng và inode bên trong container nếu image có tiện ích df.
docker exec nexus sh -c 'df -h /nexus-data; df -i /nexus-data'
```

Cũng cần theo dõi filesystem của host chứa Docker volume. Một volume có thể nằm trên thiết bị riêng; kiểm tra metadata của volume và mountpoint. Đừng suy ra overlay filesystem của container chính là nơi blob data được lưu.

### 8.2. Kubernetes PVC

Khi Nexus chạy trong pod, có thể đo qua kubelet metrics (nếu CSI driver/kubelet/exporter hỗ trợ):

- `kubelet_volume_stats_capacity_bytes`: tổng dung lượng PVC.
- `kubelet_volume_stats_available_bytes`: dung lượng còn có thể ghi.
- `kubelet_volume_stats_used_bytes`: số bytes đã sử dụng.
- `kubelet_volume_stats_inodes_free` / `kubelet_volume_stats_inodes`: inode nếu backend cung cấp.

Các metric trên không phải lúc nào cũng có: một số CSI driver hoặc object storage plugin không công bố, hoặc cấu hình scrape kubelet chưa bật. Khi thiếu, dùng exporter backend, metric của cloud provider hoặc giải pháp tương đương. Cần theo dõi thêm `PersistentVolumeClaim` status, node ephemeral storage và events như `FailedMount` hay `Evicted`.

Lệnh quan sát cơ bản:

```bash
kubectl -n artifacts get pvc
kubectl -n artifacts describe pod nexus-0
kubectl -n artifacts logs nexus-0 --tail=100
```

`artifacts` và `nexus-0` là placeholder. PVC `Bound` không bảo đảm còn đủ dung lượng; node khỏe không chứng minh blob bucket còn trong quota.

## 9. Ví dụ cảnh báo với Prometheus và Alertmanager

Ví dụ này giả định đã triển khai **node_exporter** trên Linux và Prometheus đã scrape metric của filesystem Nexus. Đường dẫn `/srv/nexus-data` chỉ minh họa; với nhiều host hoặc nhiều filesystem, phải thêm bộ lọc `instance`/`job`/label thích hợp.

### 9.1. Query phần trăm dung lượng còn có thể ghi

```promql
100 * (
  node_filesystem_avail_bytes{mountpoint="/srv/nexus-data"}
  /
  node_filesystem_size_bytes{mountpoint="/srv/nexus-data"}
)
```

Query này trả về **% available**; mức 20 nghĩa là còn 20%, tương đương 80% không khả dụng cho tiến trình. Tránh đặt tên dashboard là `used_percent` nếu bản chất biểu đồ đang là available.

### 9.2. Ví dụ recording/alert rules

```yaml
groups:
  - name: nexus-storage
    rules:
      - alert: NexusStorageLowWarning
        expr: |
          100 * (
            node_filesystem_avail_bytes{mountpoint="/srv/nexus-data"}
            /
            node_filesystem_size_bytes{mountpoint="/srv/nexus-data"}
          ) <= 20
        for: 15m
        labels:
          severity: warning
          service: nexus
        annotations:
          summary: "Volume dữ liệu Nexus còn dưới 20%"
          description: "Kiểm tra dung lượng trống và tốc độ tăng trên volume Nexus."

      - alert: NexusStorageLowCritical
        expr: |
          100 * (
            node_filesystem_avail_bytes{mountpoint="/srv/nexus-data"}
            /
            node_filesystem_size_bytes{mountpoint="/srv/nexus-data"}
          ) <= 10
        for: 5m
        labels:
          severity: critical
          service: nexus
        annotations:
          summary: "Volume dữ liệu Nexus còn dưới 10%"
          description: "Kích hoạt runbook mở rộng storage hoặc giảm ghi."

      - alert: NexusStorageBelowAbsoluteFloor
        expr: |
          node_filesystem_avail_bytes{mountpoint="/srv/nexus-data"}
          < 4 * 1024 * 1024 * 1024
        for: 2m
        labels:
          severity: critical
          service: nexus
        annotations:
          summary: "Volume dữ liệu Nexus còn dưới 4 GiB"
          description: "Rà soát yêu cầu dung lượng tối thiểu theo phiên bản, kiểm tra DB read-only."

      - alert: NexusStorageInodesLow
        expr: |
          100 * (
            node_filesystem_files_free{mountpoint="/srv/nexus-data"}
            /
            node_filesystem_files{mountpoint="/srv/nexus-data"}
          ) <= 15
        for: 15m
        labels:
          severity: warning
          service: nexus
        annotations:
          summary: "Volume dữ liệu Nexus thiếu inode"
          description: "Kiểm tra số inode còn lại và tốc độ tạo file."
```

Đây là **mẫu cảnh báo tối thiểu**, cần điều chỉnh theo filesystem thực tế, lượng dữ liệu, phiên bản node_exporter, nhãn metric và quy trình cảnh báo của tổ chức. Ngưỡng tuyệt đối 4 GiB chỉ minh họa **mức sàn từ tài liệu yêu cầu hệ thống**, không phải kế hoạch đủ an toàn; nên đặt thêm ngưỡng dự phòng thực tế cao hơn.

Trong Alertmanager cần thiết lập routing theo severity, nhóm cảnh báo theo `instance`/`mountpoint` hoặc nhãn tài nguyên, dedup và escalation đúng đội trực. Mẫu trên chưa có route/receiver; riêng việc viết rule **không tự gửi được thông báo**.

### 9.3. Cảnh báo dự báo gần đầy

Prometheus có hàm `predict_linear` dự đoán giá trị của chuỗi thời gian theo hồi quy tuyến tính. Ví dụ dự báo available bytes sau 7 ngày từ dữ liệu 7 ngày trước:

```promql
predict_linear(
  node_filesystem_avail_bytes{mountpoint="/srv/nexus-data"}[7d],
  7 * 24 * 3600
) < 0
```

Điều kiện này cảnh báo nếu mô hình dự đoán available dưới 0 trong vòng 7 ngày. **Nó khác mô hình dự báo tới vùng dự phòng** đã nêu ở phần 6. Muốn dự báo tới vùng dự phòng 150 GiB, thay `0` bằng `150 * 1024 * 1024 * 1024`, nhưng phải cấu hình chuẩn giá trị đó cho volume đang xét.

Chỉ dùng forecast khi Prometheus thực sự có lịch sử đủ 7 ngày, chuỗi không bị reset hoặc thay đổi mount không mong muốn. Xem lại tác động của các đợt cleanup lớn, tăng volume, Docker tag churn và giờ cao điểm; coi forecast là **tín hiệu quyết định**, không phải tiên đoán chắc chắn.

### 9.4. Quy tắc alert trên PVC

Nếu kubelet đã công bố metric PVC và nhãn `namespace`, `persistentvolumeclaim` khớp với môi trường:

```promql
100 * (
  kubelet_volume_stats_available_bytes{
    namespace="artifacts",
    persistentvolumeclaim="nexus-data"
  }
  /
  kubelet_volume_stats_capacity_bytes{
    namespace="artifacts",
    persistentvolumeclaim="nexus-data"
  }
) < 20
```

Thêm `for` và routing tương tự node-exporter trong `PrometheusRule` (nếu dùng Prometheus Operator). Nếu PVC được mở rộng, metric capacity mới chỉ xuất hiện sau khi hệ thống lưu trữ và filesystem hoàn tất quá trình mở rộng. Không coi PVC có quota lớn là đã mở rộng thành công cho tới khi `available` thực tế tăng.

## 10. Phối hợp alert giữa Nexus và monitoring ngoài

Một bộ giám sát đáng tin cậy nên có **hai nguồn tín hiệu độc lập**:

1. **Nexus-level:** soft quota violation, blob store health, lỗi publish/download, task cleanup/compaction, log cảnh báo read/write hoặc disk.
2. **Storage/backend-level:** filesystem free, inode, PVC, database free/quota, cloud object storage errors, volume I/O và các metric container/host.

Hai nguồn bổ sung cho nhau. Nếu Nexus tê liệt vì hết disk, bản thân API Nexus có thể không trả lời; alert chỉ dựa vào API Nexus có thể mất tín hiệu. Ngược lại, host còn dung lượng nhưng blob store S3 bị từ chối ghi do quyền/quota sẽ không được phát hiện bằng `df`.

### 10.1. Đặt soft quota thực dụng

Giả sử có blob store `docker-internal` đang sử dụng 600 GiB trên storage dự kiến cấp 900 GiB. Quy trình đặt soft quota:

1. Xác định backend, dung lượng thực dùng và dung lượng khả dụng.
2. Tính ngưỡng warning theo kế hoạch tăng trưởng và dự phòng, ví dụ **Space Used = 720 GiB** để bắt đầu xử lý.
3. Khi nhập trên UI, đổi sang đúng **MB** mà form/phiên bản yêu cầu; lưu lại đơn vị đã dùng.
4. Kiểm tra log WARN, status và API cảnh báo hoạt động, đồng thời thiết lập cảnh báo free bytes từ filesystem/PVC.
5. Theo dõi khi đổi quota hoặc mở rộng storage; tránh để quota cũ phát cảnh báo sai hoặc tạo cảm giác yên tâm giả.

Soft quota chỉ phát hiện vượt ngưỡng cấu hình, **không phải hard cap** và không đảm bảo quota phản ánh chính xác free bytes của ổ đĩa dùng chung.

### 10.2. Khả năng mất metric cũng cần cảnh báo

Nếu pod Nexus hoặc node_exporter mất kết nối, grafana có thể chỉ hiển thị khoảng trống không dữ liệu. Một chiến lược giám sát đầy đủ cần phân biệt:

- **Volume thực sự còn nhiều dung lượng**.
- **Storage báo đầy**.
- **Hệ thống không thu được metric**.
- **Storage backend không truy cập được**.

Sử dụng alert `up == 0` với exporter liên quan, alert thiếu chuỗi metric hoặc kiểm tra trực tiếp hệ thống lưu trữ nếu phù hợp. Gán người xử lý theo trách nhiệm hạ tầng và Nexus để tránh cảnh báo bị bỏ qua.

## 11. Cleanup, compaction và khả năng thu hồi dung lượng

Khi alert xuất hiện, phản ứng an toàn phụ thuộc vào việc hiểu **xóa logic** khác với **thu hồi bytes**. Trong Nexus, các cleanup policy thường xác định component đủ điều kiện xóa; các task sau đó đánh dấu dữ liệu không còn được dùng. Dung lượng vật lý có thể chỉ giảm sau tác vụ **Admin - Compact blob store** hoặc cơ chế lifecycle/garbage collection của backend.

```mermaid
flowchart LR
    POL["Cleanup policy: chọn thành phần"] --> TASK["Cleanup task"]
    TASK --> SOFT["Đánh dấu xóa / soft delete"]
    SOFT --> COMPACT["Compact blob store hoặc cơ chế backend hỗ trợ"]
    COMPACT --> FREE["Thu hồi dung lượng vật lý"]
    FREE --> METRIC["Quan sát available bytes thực tế"]
```

### 11.1. Ưu tiên bảo vệ bản release

| Dữ liệu | Chiến lược gợi ý | Rủi ro nếu dọn sai |
| --- | --- | --- |
| Hosted release Maven/npm | Giữ theo quy định release, audit và rollback | Mất bản có thể đang được triển khai |
| Hosted snapshot | Có thể giữ ngắn hơn dựa trên số phiên bản/tuổi | Mất môi trường phát triển cần tái hiện |
| Docker image production | Bảo vệ digest/manifest/layer đang được deploy hoặc cần rollback | Rollback thất bại dù tag trông còn tồn tại |
| Proxy cache Maven/npm | Giữ các dependency quan trọng; cleanup cache ít dùng theo nhu cầu | Phải tải lại từ upstream, mất tính sẵn sàng nếu upstream lỗi |
| Docker proxy layers/manifests | Phân tích quan hệ layer/tag/digest và task riêng của Docker | Xóa nhầm layer/manifest được image khác dùng |
| Log và heap dump | Rotation/retention ngoài cơ chế cleanup artifact | Mất log điều tra hoặc làm đầy disk |

**Đặc thù Docker:** manifest tham chiếu bằng digest có thể không có tag. Sonatype có cảnh báo riêng về tác vụ dọn Docker manifest/image không sử dụng: cần thận trọng để không xóa nội dung mà CD vẫn pull theo digest. Trước khi làm cleanup diện rộng, đối chiếu danh sách image đang chạy, manifest/digest và yêu cầu rollback.

### 11.2. Không “dọn nhanh” bằng cách xóa file trong blob store

Nexus quản lý mapping giữa metadata và blobs, đồng thời áp dụng trạng thái soft-delete. Xóa trực tiếp các file trong `blobs/` hoặc sửa database bằng tay có thể làm xuất hiện metadata chỉ tới blob không tồn tại. Những tác vụ repair/compaction phải thực hiện theo tài liệu phiên bản/edition và trong điều kiện được hỗ trợ.

Nếu hệ thống đã gần đầy:

1. Xác nhận **tài nguyên nào** đầy: root, data, blob store, DB, tmp/log, PVC, object backend.
2. Kiểm tra chính sách đang có và trạng thái scheduled task, ưu tiên phương án mở rộng storage nếu có thể.
3. Nếu cleanup được phép, đánh giá artifact bị tác động và yêu cầu rollback; thực hiện qua UI/API/task được hỗ trợ.
4. Theo dõi soft-delete và thời điểm compaction/lifecycle giải phóng bytes; không kết luận thành công khi UI chỉ báo component đã biến mất.
5. Xác minh Maven/npm download và Docker pull/push trên một artifact đã biết sau thay đổi.

Tài liệu Sonatype lưu ý cleanup policy và compact phải được lên lịch/cấu hình phù hợp; việc xóa thành phần theo policy không tự đảm bảo hệ thống thu hồi disk ngay. Tùy object backend và phiên bản, thời gian hard-delete có thể khác nhau.

## 12. Runbook khi nhận cảnh báo

### 12.1. Severity: warning

**Ví dụ điều kiện:** available ≤20% hoặc dự báo còn ≤14 ngày trước khi chạm mức dự phòng.

Người trực:

1. Xác nhận alert thuộc **instance/mount/PVC/blob store nào**, metric mới nhất và có đang nhận dữ liệu hay không.
2. Ghi lại used/free GiB, free %, inode %, growth rate 1/7/30 ngày và thay đổi gần đây.
3. Khoanh vùng loại dữ liệu tăng: hosted release, proxy cache, Docker tag/layer, log, tmp, database, backup/snapshot.
4. Xem kế hoạch phát hành CI/CD, lộ trình mở rộng volume và thời gian mua/cấp storage.
5. Xác nhận cleanup/retention hiện hành cùng đội sở hữu artifact; lập công việc có deadline trước khi critical.
6. Ghi kết quả phân tích vào incident/capacity ticket, kèm biểu đồ và người nhận bước tiếp theo.

### 12.2. Severity: critical

**Ví dụ điều kiện:** available ≤10%, dự báo ≤7 ngày hoặc dung lượng tuyệt đối thấp dưới mức an toàn đã phê duyệt.

Người trực:

1. Xác minh tình trạng đọc/ghi Nexus, database và blob store; phân biệt cảnh báo capacity với lỗi không truy cập được backend.
2. Thông báo đầu mối vận hành Nexus, storage/platform và nhóm release; đưa ra tác động với CI/CD.
3. Nếu write path đang lỗi, cân nhắc **tạm ngừng các pipeline publish/upload không thiết yếu** theo quy trình thay đổi/sự cố để giảm áp lực; giữ khả năng đọc/triển khai khi có thể.
4. Ưu tiên mở rộng storage hoặc xử lý nguồn tăng trưởng rõ ràng; chỉ cleanup sau khi kiểm tra retention, bản rollback và trạng thái backup.
5. Theo dõi thời gian cần để compaction/garbage collection trả dung lượng thật; tránh chạy nhiều task đòi I/O cao cùng thời điểm trên storage đang quá tải.
6. Xác minh lại health, publish/download Maven/npm/Docker và mức free sau thay đổi; đóng sự cố khi alert đã phục hồi ổn định.

### 12.3. Nếu đã hết disk hoặc Nexus chuyển read-only

Không dùng câu lệnh `rm -rf` trên blob/database và không sửa metadata thủ công. Tập trung xác định filesystem/backend đầy, thu thập log/metric trước khi mất, đánh giá backup nhất quán, và dùng quy trình khẩn cấp của Sonatype cho database/blob store out-of-space theo phiên bản đang dùng. Trong một số tình huống, phải tăng dung lượng trước để Nexus và các task phục hồi có thể hoạt động.

**Lưu ý:** vừa tăng PVC hoặc ổ đĩa ở tầng hạ tầng chưa chắc filesystem bên trong đã mở rộng; cần xác nhận cả volume và filesystem resize hoàn tất rồi mới cho phép pipeline publish trở lại.

## 13. Bảng phân loại sự cố theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Kiểm tra ưu tiên | Hành động an toàn |
| --- | --- | --- | --- |
| Nexus UI mở nhưng Maven publish báo lỗi | Blob store hết chỗ, permission, DB read-only | Lỗi HTTP/log, filesystem, blob state, database | Mở rộng hoặc xử lý backend, thử publish lại sau kiểm tra |
| Docker push layer lớn thất bại | Blob volume nhỏ, temp upload tăng, reverse proxy size/timeout | Disk + temp, quota, proxy logs, task trạng thái | Tách lỗi storage với HTTP `413`/`502` trước khi chỉnh |
| Disk free thấp nhưng `Blob Store Used Size` không lớn | Log/heap dump, DB, backup, snapshot hoặc mount khác cùng filesystem | `df`, thư mục được phép quan sát, backup/snapshot inventory | Dọn theo chính sách tương ứng, không xóa blob thô |
| UI blob store báo còn nhiều space nhưng OS gần đầy | Một ổ bị nhiều blob store/thành phần dùng chung, số liệu UI chậm cập nhật | Map backend, mount, metric OS và timestamp | Chuyển alert chính sang resource vật lý và kiểm tra UI |
| `df` còn nhiều bytes nhưng upload lỗi `No space left` | Hết inode, quota hoặc filesystem read-only | `df -i`, quota, mount status, kernel logs | Xử lý inode/quota/FS theo runbook |
| PVC `Bound` nhưng upload lỗi | PVC hết chỗ, mount read-only, CSI/backend lỗi | kubelet stats, pod events, CSI logs | Kiểm tra backend, mở rộng/khôi phục phù hợp |
| Đã chạy cleanup nhưng free bytes không tăng | Soft-delete chưa compact, object lifecycle còn giữ | Task history, backend metrics, storage recovery | Theo dõi compact/GC theo phiên bản |
| DB ngoài thiếu dung lượng | Database/WAL/backup tăng, plan DB nhỏ | DB disk/quota, transaction/log, backend events | Mở rộng database, phối hợp DBA; không xóa WAL thủ công |
| Alert mất đột ngột lúc Nexus lỗi | Exporter down, thiếu metric, rule chọn sai label | `up`, scrape errors, status pod/host | Khôi phục observability, không coi mất alert là bình thường |
| Volume vừa được mở rộng nhưng alert còn | File system chưa resize, metric cache/label sai | `df`, PVC capacity/available, scrape timestamp | Xác minh resize, cập nhật rule/label và dữ liệu |
| Chi phí object storage tăng dù local disk ổn | Blob ngoài, versioning, multipart uploads/lifecycle | Provider bytes/object count, billing, lifecycle | Điều chỉnh chính sách backend được hỗ trợ và forecast cost |

## 14. Đoạn thực hành xây dựng cảnh báo

**Bối cảnh lab:** Một Nexus self-hosted có hosted Maven, npm proxy và Docker hosted cùng dùng blob store dạng file trên `/srv/nexus-data`. Hệ thống có thể cung cấp metric filesystem qua node_exporter hoặc công cụ tương đương. Không thực hiện thao tác gây đầy đĩa production.

### Phần A — Kiểm kê

Tạo bảng cho môi trường lab:

| Tài nguyên | Mount/PVC/backend | Tổng GiB | Available GiB | Free % | Inode free % | Chủ sở hữu |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Data/metadata | Điền từ thực tế | ... | ... | ... | ... | ... |
| File blob store | Điền từ thực tế | ... | ... | ... | ... | ... |
| Database ngoài (nếu có) | Điền từ thực tế | ... | ... | ... | N/A | ... |
| Object blob store (nếu có) | Điền từ provider | ... | ... | ... | N/A | ... |

Ghi chú những tài nguyên **cùng một filesystem** để tránh đếm hai lần và xác định rule có label trỏ đúng resource.

### Phần B — Xây dựng quy tắc

Đặt warning free ≤20%, critical free ≤10%, inode warning ≤15% và forecast warning ≤14 ngày, critical ≤7 ngày. Bổ sung ngưỡng **GiB dự phòng** do đội chịu trách nhiệm chọn từ nhu cầu write path và thời gian mở rộng storage.

Ghi rõ từng rule: tên metric, đơn vị, cửa sổ quan sát, `for`, nhóm nhận cảnh báo và hành động mong đợi. Nếu công cụ không có một metric, ghi **N/A kèm nguồn thay thế** thay vì giả định giá trị bằng 0.

### Phần C — Kiểm thử không gây hại dữ liệu

- **Kiểm thử rule:** dùng kiểm thử đơn vị cho alert rule, dữ liệu giả lập hoặc sửa ngưỡng tạm thời trên môi trường lab để tạo notification, sau đó khôi phục ngưỡng đúng.
- **Kiểm thử route:** kiểm tra cảnh báo đến đúng đội qua kênh đã thiết lập, có link dashboard/runbook và resource ID.
- **Kiểm thử forecast:** cung cấp dữ liệu tăng đều và dữ liệu có cleanup đột ngột để xem cảnh báo có bị nhiễu.
- **Kiểm thử no data:** giả lập mất một nguồn metric trong môi trường lab, xác minh hệ thống báo mất giám sát.
- **Kiểm thử phục hồi:** khi chỉ số trở về trạng thái an toàn đủ lâu, kiểm tra thông báo resolved và ticket.

Không tăng dữ liệu bằng cách liên tục tạo artifact giả hàng trăm gigabyte trên production. Không xóa file trực tiếp trong blob store để “kiểm thử cleanup”.

### Phần D — Báo cáo kết quả

Một báo cáo lab đạt yêu cầu trả lời được:

1. Những filesystem/PVC/bucket nào thực sự chứa state của Nexus?
2. Blob store nào dùng chung ổ đĩa, và tổng dung lượng có bị tính trùng không?
3. Alert warning và critical đã đến đúng người, đúng resource, trong bao lâu?
4. Khi ngừng nhận metric, có cảnh báo riêng không?
5. Khi disk đầy giả lập, runbook ưu tiên bước nào trước để bảo vệ artifact release/rollback?

## 15. Tình huống thực tế

### Tình huống 1: Dung lượng còn 30% nhưng chuẩn bị đầy trong ba ngày

Nexus Docker hosted có free 30% nhưng CI đang tái build nhiều image lớn, mỗi ngày tăng 120 GiB. Năng lực mở rộng volume cần 5 ngày. Ngưỡng phần trăm warning là 20%.

**Phân tích:** chỉ alert ở 20% có thể quá chậm. Cần tính days-to-safety-limit, tạo alert khi số ngày ≤lead time + dự phòng. Đội trực ưu tiên kiểm tra release burst, retention image và mở rộng storage sớm. Phải bảo vệ digest bản production và rollback trước khi cleanup.

### Tình huống 2: Hai blob store cùng nằm trên một volume

Blob store `maven-cache` và `docker-images` báo available 100 GiB và 100 GiB. Nhóm vận hành cộng lại thành 200 GiB, đặt ngưỡng báo động ở mức 30 GiB và dự đoán còn đủ một tháng.

**Phân tích:** nếu hai blob store cùng một filesystem, 100 GiB là **dung lượng trống của cùng tài nguyên**, không phải hai phần độc lập. Phải map nguồn backend và đặt alert theo một filesystem để không cộng trùng; có thể thêm chỉ số sử dụng per blob store để quy trách nhiệm tiêu thụ.

### Tình huống 3: Cleanup đã chạy nhưng cảnh báo vẫn critical

Quản trị viên áp cleanup policy xóa nhiều bản snapshot và Docker tag cũ. UI không còn hiển thị component, nhưng `df` chỉ tăng 1 GiB, vẫn dưới 10% free.

**Phân tích:** cleanup có thể chỉ soft-delete. Phải kiểm tra task history và khả năng compact blob store/garbage collection theo backend, đồng thời xem Docker manifest/layer còn được tham chiếu và storage provider có giữ objects theo lifecycle hay không. Không tự xóa tệp blob để ép free bytes.

### Tình huống 4: Metadata database chuyển read-only

File blob store đặt trên volume 3 TiB mới dùng 40%, nhưng data directory chứa database nằm trên volume 30 GiB và còn 2 GiB. Build Maven gặp lỗi metadata, sau đó Nexus không ghi được.

**Phân tích:** dashboard chỉ theo dõi blob volume đã bỏ sót database/data filesystem. Cần có alert tuyệt đối và dự báo riêng cho từng tài nguyên, kể cả volume nhỏ. Xác định DB lỗi, bảo vệ backup, mở rộng storage phù hợp và làm theo runbook của Sonatype cho sự cố out-of-disk.

## 16. Checklist vận hành

- [ ] Đã ghi lại đường dẫn `NEXUS_DATA`, blob store file/object, database nội bộ/bên ngoài, log/tmp và vị trí backup.
- [ ] Mỗi filesystem/PVC/backend có owner, giám sát available bytes và dữ liệu lịch sử có timestamp.
- [ ] Có cảnh báo inode với backend có inode; có cảnh báo quota/errors cho object storage và DB ngoài.
- [ ] Có cả ngưỡng **phần trăm**, **GiB tuyệt đối** và **ngày tới ngưỡng dự phòng**; phù hợp thời gian khắc phục.
- [ ] Không cộng trùng available space khi nhiều blob store dùng cùng một filesystem.
- [ ] Có cảnh báo độc lập cho storage write failure và mất metric/exporter.
- [ ] Các cảnh báo warning/critical được định tuyến, dedupe và escalation tới đúng đội trực.
- [ ] Soft quota Nexus được cấu hình và kiểm tra log/API; hiểu rõ quota **không chặn ghi**.
- [ ] Đã lập retention cho Maven/npm, snapshot, Docker tags/manifests và bản release/rollback.
- [ ] Cleanup và compact/lifecycle được dùng đúng thứ tự, kiểm chứng **bytes thực tế được thu hồi**.
- [ ] Không xóa trực tiếp metadata/database/blob và không dùng `rm -rf` trên data store khi có cảnh báo.
- [ ] Đã kiểm thử alert, route, resolved, no-data và runbook trong môi trường lab.
- [ ] Có kế hoạch nâng dung lượng, snapshot/backup nhất quán và thử restore artifact mẫu.

## 17. Tài liệu tham khảo

Đối chiếu các nguồn chính thức theo **phiên bản Nexus Repository và edition thực tế** trước khi thay đổi cấu hình production:

1. [Sonatype — System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): yêu cầu dung lượng tối thiểu và vai trò của data/application directory.
2. [Sonatype — Blob Stores](https://help.sonatype.com/en/blob-stores.html): blob store path, used/available, trạng thái và soft quota (Space Used/Space Remaining).
3. [Sonatype — Storage Guide](https://help.sonatype.com/en/storage-guide.html): file/object blob store và quan hệ giữa repository với blob store.
4. [Sonatype — Storage Planning](https://help.sonatype.com/en/storage-planning.html): dự trù kích thước, overhead per component, các blob store chia sẻ backend.
5. [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html): cleanup, soft-delete, compaction và lưu ý Docker.
6. [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html): tác vụ cleanup unused blobs, compact và các tác vụ bảo trì.
7. [Sonatype — Keeping Disk Usage Low](https://help.sonatype.com/en/keeping-disk-usage-low.html): hướng xử lý khi storage dùng nhiều và truy vấn thành phần có thể dọn.
8. [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `predict_linear`; [Prometheus alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/).
9. [Kubernetes — Metrics for Kubernetes System Components](https://kubernetes.io/docs/concepts/cluster-administration/system-metrics/): số liệu kubelet/PVC tùy driver và monitoring stack.

## 18. Kết luận

Đặt ngưỡng dung lượng cho Nexus cần dựa trên **tài nguyên vật lý và backend đang phục vụ dữ liệu**, không chỉ một con số phần trăm trên màn hình repository. Theo dõi filesystem/PVC, inode, database và object storage riêng; kết hợp ngưỡng available %, GiB dự phòng và dự báo tốc độ tăng. Thiết kế alert đến đúng người, có ngưỡng tránh nhiễu, có nguồn metric dự phòng và runbook xử lý an toàn.

Trong chuỗi CI/CD, thời gian hành động còn lại quan trọng hơn việc storage đã “đầy bao nhiêu phần trăm”. Cảnh báo sớm giúp chủ động mở rộng storage, bảo vệ artifact đã được duyệt, duy trì khả năng tải dependency và rollback, đồng thời tránh phải xử lý sự cố bằng thao tác xóa dữ liệu thiếu kiểm soát.
