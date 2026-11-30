# Tạo và gán blob store cho repository

> **Chương:** Lưu trữ. **Học phần:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS` — vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact Maven, npm, Docker qua hosted/proxy/group repository, CI/CD và chính sách lưu giữ.

## 1. Mục tiêu và bài toán thực tế

Một công ty đang dùng Nexus Repository để phát hành thư viện Java nội bộ và cache phụ thuộc từ Maven Central. Khi đội backend bắt đầu đẩy Docker image lớn, filesystem chứa dữ liệu Nexus tăng nhanh. Đội vận hành muốn đưa release Maven vào một vùng lưu trữ được backup dài hạn, tách image Docker sang volume đủ dung lượng, và giữ cache có vòng đời ngắn ở vùng khác.

Muốn thực hiện đúng, cần biết cách **tạo blob store**, **gán repository sử dụng blob store đó**, **xác nhận dữ liệu đã đi đúng nơi**, và **bảo vệ metadata đi kèm**. Chỉ tạo blob store mới chưa làm các repository hiện hữu sử dụng nó; chỉ chọn blob store trong một group repository cũng không tự di chuyển nội dung của các member.

Sau bài học, người học sẽ:

1. Phân biệt repository, component, asset, blob store, database và blob store group.
2. Chuẩn bị nơi lưu file blob store với filesystem bền vững, đủ dung lượng và đúng quyền hệ điều hành.
3. Tạo file blob store bằng Nexus UI, gán cho Maven hosted và mở rộng sang npm/Docker/proxy/group.
4. Kiểm tra publish/consume, soft quota, cleanup, backup và khả năng khôi phục.
5. Nhận biết giới hạn khi đổi blob store của repository đã có dữ liệu và chọn quy trình migration được hỗ trợ.

Đường dẫn, hostname và số liệu dưới đây là **ví dụ của lab tự quản lý**, cần điều chỉnh theo version, edition, OS và kiến trúc thực tế.

## 2. Blob store đóng vai trò gì?

**Repository** là cấu hình Nexus dùng để nhận/phục vụ nội dung theo định dạng (Maven, npm, Docker...) và loại (hosted, proxy, group), đồng thời áp dụng quyền, endpoint, chính sách. **Blob store** là tầng lưu các binary large object (blob): JAR, POM, npm tarball, Docker layer, index và một số tệp metadata do repository tạo. **Database** lưu cấu hình và metadata liên kết repository, component, asset với blob vật lý.

```mermaid
flowchart LR
    CI["CI publisher / Client"] --> R["Repository Maven/npm/Docker"]
    R --> DB["Database: cấu hình và metadata"]
    R --> BS["Blob store: dữ liệu binary"]
    BS --> S["Filesystem / Object storage"]
    CON["Consumer / Runtime"] --> R
```

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| Hosted repository | `maven-releases` | Nhận artifact do pipeline publish |
| Proxy repository | `maven-central-proxy` | Tải/cache dependency từ upstream |
| Group repository | `maven-public` | Tạo endpoint đọc hợp nhất các kho cùng format |
| File blob store | `bs-maven-release` | Lưu bytes tại `/srv/nexus-blobs/maven-release` |
| Blob store group | Nhóm các file/object blob stores | Điều phối nơi ghi vật lý theo fill policy, khác group repository |
| Database | PostgreSQL/H2 theo kiến trúc được hỗ trợ | Lưu metadata và đường tham chiếu tới blob |

**Một repository** được cấu hình sử dụng **một blob store hoặc một blob store group**. **Nhiều repository có thể dùng chung một blob store**. Ví dụ `maven-releases` và `npm-hosted` có thể chia sẻ `default`, nhưng việc tách store có ích khi chính sách retention, backup hoặc dự báo tăng trưởng khác nhau.

Tên và cấu trúc tệp bên trong blob store do Nexus quản lý, có thể được làm mờ/đổi tên. Đừng tìm một tệp tên `pricing-core-1.4.2.jar` trong thư mục blob rồi kết luận không lưu thành công; hãy kiểm chứng qua UI/API repository và checksum artifact tải về. Không tự sửa, di chuyển hay xóa file nội bộ của store.

## 3. Chọn loại blob store và mô hình phân tách

### 3.1. File, cloud object storage và blob store group

| Loại | Trường hợp phù hợp | Điều cần kiểm tra |
| --- | --- | --- |
| **File-based** | Lab, một instance VM hoặc hạ tầng filesystem do đội vận hành quản lý | Mount bền vững, UID/GID, ACL, I/O, dung lượng, backup |
| **S3** | Nexus chạy trong AWS và cần dịch vụ lưu trữ đối tượng | Edition/entitlement, bucket, region, IAM, KMS, latency và chính sách phục hồi |
| **Azure / Google Cloud** | Nexus chạy trong hệ sinh thái cloud tương ứng | Hỗ trợ theo phiên bản/edition, quyền cloud identity và tính sẵn sàng |
| **Blob store group** | Dùng nhiều vùng lưu trữ phía dưới một định danh | Edition/entitlement, fill policy, thay đổi thành viên, hiệu năng và tác vụ bảo trì |

Sonatype khuyên đặt nơi chứa blob có **độ trễ thấp** so với Nexus. Với self-hosted, blob store mặc định `default` thường đặt dưới `$data-dir` của Nexus. Để giảm nguy cơ artifact làm đầy filesystem chứa log/database và đơn giản hóa một số quy trình backup, Sonatype khuyến nghị **tách blob store ra ngoài `$data-dir`** khi triển khai phù hợp. Đó phải là storage có tính bền vững, không phải một thư mục trống trên ổ tạm.

**Cảnh báo về object storage:** Không đặt Nexus chạy on-premises trỏ tới object store ở xa làm kho chính chỉ vì API hỗ trợ. Sonatype khuyến nghị dùng cloud object storage khi Nexus chạy trong cùng môi trường cloud để tránh độ trễ và rủi ro vận hành. Đối với tính năng thương mại hoặc HA, cần kiểm tra feature matrix và tài liệu của phiên bản đang triển khai.

### 3.2. Ví dụ phân tách theo vòng đời

| Blob store | Repository dự kiến | Lý do |
| --- | --- | --- |
| `bs-release` | `maven-releases` | Release khó thay thế, cần backup và rollback lâu dài |
| `bs-dev-cache` | `maven-snapshots`, `maven-central-proxy`, `npmjs-proxy` | Snapshot/cache có thể có chu kỳ dọn ngắn hơn |
| `bs-npm-internal` | `npm-hosted` | Package nội bộ có retention và chủ sở hữu riêng |
| `bs-docker` | `docker-hosted` | Docker image/layer lớn và tăng nhanh theo lịch phát hành |

Đây là **thiết kế minh họa**. Không bắt buộc mỗi repository một blob store. Sonatype lưu ý có quá nhiều blob store cũng ảnh hưởng hiệu năng và vận hành do truy vấn, cleanup, indexing cần xử lý theo từng store. Chỉ phân tách khi có lý do về dung lượng, vùng sự cố, tuân thủ hoặc backup; ghi tài liệu ánh xạ từ repository sang store.

## 4. Chuẩn bị filesystem và quyền truy cập

Trong lab Linux, giả sử Nexus chạy bằng OS account `nexus` và chúng ta muốn đặt blob store trên volume đã mount tại `/srv/nexus-blobs`.

**Trước khi thay đổi hệ thống**, xác nhận: mount là storage bền vững; không chứa dữ liệu dùng chung; backup hoạt động; tài khoản Nexus có quyền truy cập; khả năng đọc/ghi theo UID/GID thực tế; dung lượng trống đủ cho tăng trưởng. Đối với Docker/Kubernetes, phải phân biệt host path, path trong container và UID container.

Sau khi quản trị viên xác minh volume, có thể chuẩn bị **một thư mục mới riêng cho lab**:

```bash
sudo install -d -o nexus -g nexus -m 0750 /srv/nexus-blobs/maven-release

id nexus
namei -l /srv/nexus-blobs/maven-release
df -h /srv/nexus-blobs/maven-release
findmnt -T /srv/nexus-blobs/maven-release -o TARGET,SOURCE,FSTYPE,OPTIONS

# Dùng đúng account chạy Nexus trên host
sudo -u nexus test -r /srv/nexus-blobs/maven-release
sudo -u nexus test -w /srv/nexus-blobs/maven-release
```

Lệnh `test` trả exit code `0` khi có quyền. Quyền đọc/ghi tại thư mục cuối không đủ nếu các thư mục cha thiếu quyền `x` để traverse. Không dùng `chmod -R 777` và không `chown -R` trên mọi file của `$data-dir` để sửa nhanh. Với volume dùng SELinux, ACL hoặc NFS, kiểm tra nhãn, `root_squash` và chính sách mount.

**Nexus chạy trong container:** File blob store phải được cấu hình bằng **đường dẫn nhìn từ trong container**. Nếu mount host `/srv/nexus-blobs` vào container thành `/nexus-blob-vol`, form Nexus phải chọn `/nexus-blob-vol/maven-release`. Image Docker Nexus chính thức thường dùng UID 200; quyền volume cần tương thích UID/GID thực tế, không mặc định là user `nexus` trên host. Đối với Kubernetes cần PVC, storage class và quyền truy cập theo Pod/CSI.

### Tính dung lượng trước khi tạo

Số liệu minh họa: doanh nghiệp có 200 GiB artifact hiện tại, tăng khoảng 20 GiB/tháng, mong muốn dự trù 12 tháng và 30% khoảng trống cho vận hành. Nhu cầu sơ bộ khoảng `(200 + 20 × 12) / 0,7 ≈ 629 GiB`. Đây chỉ là phép tính lập kế hoạch, chưa tính hệ số nhân bản, retention thực tế, blob tạm, backend object storage hoặc tăng tải bất thường. Cần đối chiếu thông số sử dụng và SLO thực tế rồi mới mua/cấp volume.

## 5. Tạo file blob store trong Nexus UI

### 5.1. Nexus One UI

1. Đăng nhập với tài khoản có **quyền quản trị blob store**.
2. Vào **Settings → Blob Stores**, chọn **Create Blob Store**.
3. Ở bước **Select Type**, chọn **File** và **Continue**.
4. Ở bước **Basic Configuration**, đặt `Name = bs-maven-release` và `Path = /srv/nexus-blobs/maven-release`; nhập đường dẫn thực tế mà tiến trình Nexus nhìn thấy.
5. Hoàn thành các bước khác được UI hiển thị cho loại store đã chọn. Với File, không cần khai báo S3 credential hoặc Global Distribution.
6. Ở **Advanced**, có thể chọn **Soft Quota** để cảnh báo dung lượng; chọn **Create Blob Store**.
7. Mở lại bản ghi vừa tạo, kiểm tra **Name**, **Type**, **Path**, trạng thái và quota.

### 5.2. Classic UI

1. Vào **Settings → Repositories → Blob Stores**.
2. Chọn **Create Blob Store**, **Type = File**.
3. Điền `Name = bs-maven-release`, `Path = /srv/nexus-blobs/maven-release`.
4. Cấu hình **Soft Quota** nếu cần, rồi **Save**.
5. Kiểm tra blob store xuất hiện trong danh sách và có trạng thái phù hợp.

Đường dẫn menu có thể khác một chút giữa phiên bản. Hãy chọn theo nhãn thực tế **Blob Stores**, **File**, **Name**, **Path** và **Soft Quota**. Nếu báo lỗi tạo store, kiểm tra log Nexus, quyền OS account, mount, dung lượng và role của tài khoản đang đăng nhập.

### Soft Quota thực sự có tác dụng gì?

Nexus hỗ trợ:

- **Space Used:** phát cảnh báo khi bytes dùng vượt ngưỡng.
- **Space Remaining:** phát cảnh báo khi dung lượng còn lại thấp hơn ngưỡng.

Ngưỡng được cấu hình theo MB. **Soft quota không chặn đọc hoặc ghi**, vì vậy không dùng nó thay hard limit hoặc cảnh báo disk của hạ tầng. Vi phạm quota có thể xuất hiện trong `WARN` log, trang trạng thái blob stores và API liên quan. Hãy đặt ngưỡng đủ sớm để có thời gian mở rộng dung lượng trước khi disk đầy.

## 6. Gán blob store cho repository mới

Để tạo Maven hosted repository dùng blob store vừa tạo:

1. Mở **Settings → Repositories → Create Repository** (Nexus One UI) hoặc **Settings → Repository → Repositories → Create repository** (Classic UI).
2. Chọn **Maven → Hosted** hoặc recipe **maven2 (hosted)**.
3. Đặt tên `maven-releases-lab` (tránh trùng tên repository đang tồn tại).
4. Chọn **Version policy = Release**, **Deployment policy = Disable redeploy** cho bản phát hành bất biến.
5. Trong trường **Blob Store**, chọn **`bs-maven-release`**.
6. Bật repository **Online** nếu được phép và hoàn tất **Create Repository/Save**.
7. Mở lại repository, xác minh trường **Blob Store** vẫn chỉ đến `bs-maven-release`.

| Thiết lập | Thuộc tầng nào? | Giá trị minh họa |
| --- | --- | --- |
| Repository name | Repository | `maven-releases-lab` |
| Format/type | Repository | Maven hosted |
| Version policy | Repository | Release |
| Deployment policy | Repository | Disable redeploy |
| Blob Store | Ánh xạ repository → lưu trữ | `bs-maven-release` |
| Path của file store | Blob store | `/srv/nexus-blobs/maven-release` |
| Soft Quota | Blob store | Theo dung lượng lab |
| Quyền CI publisher | Nexus RBAC | Chỉ add/edit ở repository được giao |

Chính sách `Disable redeploy` bảo vệ release khỏi ghi đè thông qua thao tác deploy thông thường; không có nghĩa blob store tự làm cho mọi byte bất biến trước quyền delete/admin. Blob store chỉ lưu bytes; repository quản lý định dạng, version policy, upload, download và quyền.

### 6.1. Hosted, proxy và group được gán thế nào?

**Hosted:** nhận artifact từ CI, ví dụ `maven-releases-lab` dùng `bs-maven-release` hoặc `docker-hosted` dùng `bs-docker`.

**Proxy:** cache artifact từ nguồn bên ngoài, ví dụ `maven-central-proxy` dùng `bs-dev-cache`. Khi client tải dependency chưa cache, proxy có thể kéo từ upstream rồi lưu vào store của **proxy**.

**Group repository:** ví dụ `maven-public` có thành viên `maven-releases-lab` và `maven-central-proxy`. Một số format group có trường Blob Store để giữ metadata/asset do chính group tạo; trường đó **không di chuyển hoặc thay thế** blob store của các thành viên.

```text
bs-maven-release  <-- maven-releases-lab (hosted)
bs-dev-cache      <-- maven-central-proxy (proxy)
bs-group-data     <-- maven-public (group; dữ liệu riêng nếu có)

maven-public = [maven-releases-lab, maven-central-proxy]
```

**Blob store group** là khái niệm khác: nó nhóm **nhiều blob stores** thành một nơi ghi logic và dùng fill policy như `Round Robin` hoặc `Write to First`, tùy edition. Đừng nhầm với `maven-public` là **repository group**.

### 6.2. Áp dụng cho npm và Docker

| Repository | Format/type | Blob Store có thể chọn | Bước kiểm chứng |
| --- | --- | --- | --- |
| `npm-hosted` | npm hosted | `bs-npm-internal` | Publish gói nội bộ và chạy `npm ci` từ registry/group phù hợp |
| `npmjs-proxy` | npm proxy | `bs-dev-cache` | Tải phụ thuộc công cộng, xác minh cache tăng |
| `docker-hosted` | Docker hosted | `bs-docker` | Push image, pull lại và đối chiếu image digest |
| `maven-snapshots` | Maven hosted | `bs-dev-cache` | Publish SNAPSHOT và kiểm tra retention riêng |

Docker registry cần routing/TLS/host/cổng tương thích với Docker CLI, khác cú pháp URL Maven/npm. Việc gán blob store không tự cấu hình endpoint Docker cho client.

## 7. Bài thử Maven: publish, download và đối chiếu storage

Giả sử đã tạo `maven-releases-lab`, cấp quyền publisher và user consumer theo nguyên tắc tối thiểu. Producer có `pom.xml` khai báo đích deploy:

```xml
<distributionManagement>
  <repository>
    <id>nexus-release</id>
    <url>https://nexus.example.internal/repository/maven-releases-lab/</url>
  </repository>
</distributionManagement>
```

Tài khoản publisher được cấu hình trong `settings.xml` Maven của CI, với `server.id = nexus-release`. Dùng biến môi trường và secret manager của CI; không commit mật khẩu vào repository. Sau khi kiểm thử:

```bash
mvn -B -s ./ci-settings.xml clean deploy
```

Ví dụ build tạo `com.acme:common-utils:2.0.0`. Sau deploy:

1. Mở **Browse** của `maven-releases-lab`; xác minh JAR/POM và version.
2. Mở cấu hình repository và kiểm tra trường **Blob Store** = `bs-maven-release`.
3. Kiểm tra blob store status/dung lượng trước–sau và log; phát sinh artifact mới có thể làm chỉ số tăng nhưng không nên giả định tăng chính xác bằng kích thước JAR do metadata/overhead.
4. Cho consumer tải từ repository trực tiếp hoặc `maven-public` nếu group đã chứa hosted; đối chiếu checksum/digest với bản phát hành.
5. Thử publish lại **cùng version** với nội dung khác: phải bị từ chối nếu `Disable redeploy` được cấu hình và quyền không có ngoại lệ.

**Điểm cần phân biệt:** Maven nhận đúng artifact chứng minh repository đang phục vụ nội dung. Kiểm tra giao diện cấu hình blob store và tình trạng storage chứng minh **mapping lưu trữ**. Chỉ nhìn đường dẫn Maven không biết binary nằm ở file blob store nào.

## 8. Quan sát, cleanup và backup

### 8.1. Theo dõi trạng thái store

Ngoài soft quota, cần giám sát filesystem và tốc độ tăng trưởng. Đèn trạng thái Blob Stores trong UI không phải lúc nào cũng cập nhật ngay sau khi store mất kết nối; Sonatype ghi nhận một số chỉ báo được cập nhật theo startup. Kết hợp log, metric hệ thống và thử đọc/ghi để đánh giá tình trạng thực.

| Tín hiệu | Nguyên nhân cần kiểm tra | Cách phản ứng |
| --- | --- | --- |
| `Permission denied` trong `nexus.log` | UID/GID, ACL, SELinux, thư mục cha, volume | Kiểm tra đúng path và user runtime |
| Soft quota vượt ngưỡng | Tăng trưởng artifact hoặc dự báo thiếu dung lượng | Xem usage, cleanup, kế hoạch tăng capacity |
| Disk/inode sắp đầy | Volume nhỏ, image/cache tăng, compact chưa chạy | Xử lý trước khi upload lỗi; không xóa blob thủ công |
| Download lỗi sau khi restore | Thiếu hoặc lệch DB/blob store | Khôi phục lại từ backup nhất quán |
| Cache proxy tăng đột biến | Build lặp, traffic tăng hoặc nguồn ngoài thay đổi | Kiểm tra proxy access logs, retention/cleanup |

### 8.2. Cleanup khác với compact

**Cleanup policy** chọn component/asset cần xóa theo điều kiện. Khi bị **soft delete**, blob có thể không còn hiển thị cho client nhưng vẫn chiếm storage. Với file blob store, task **`Admin - Compact blob store`** giúp thu hồi dung lượng theo cơ chế hỗ trợ; lập lịch ngoài giờ cao điểm và chọn đúng store. Backend object storage có thể xử lý vòng đời khác; cần đối chiếu tài liệu theo loại.

Tuyệt đối **không chạy `rm -rf` bên trong thư mục blob store** để thu hồi dung lượng. Database có thể vẫn tham chiếu tới file đã bị xóa, gây lỗi tải và hỏng khả năng phục hồi. Kiểm tra artifact đang được production dùng trước khi áp chính sách retention, nhất là Maven release và Docker digest.

### 8.3. Backup database cùng blob store

Sonatype lưu binary trong blob store nhưng giữ metadata/configuration trong database. **Backup chỉ database hoặc chỉ blob store đều có thể không đủ để phục hồi.** Cần:

1. Ghi sơ đồ repository → blob store → path/bucket → database.
2. Sao lưu DB và vùng blob **gần cùng một thời điểm** bằng quy trình hỗ trợ cho PostgreSQL/H2 và backend lưu trữ.
3. Bảo vệ cấu hình, keys và secrets cần thiết bằng quy trình của tổ chức.
4. Restore vào môi trường tách biệt, thử tải artifact Maven/npm/Docker, so checksum/digest và đo RPO/RTO.

Không coi bản snapshot storage là backup hoàn chỉnh khi chưa kiểm tra tính nhất quán của database và chưa thử phục hồi.

## 9. Đổi blob store của repository đã có dữ liệu

Tạo repository mới và chọn blob store mới là thao tác đơn giản. Nhưng với repository đang lưu nhiều artifact, **đổi store là bài toán migration**. Không sửa trường path hoặc chép thư mục thủ công rồi hy vọng Nexus tìm thấy dữ liệu.

Sonatype cung cấp task **`Admin - Change repository blob store`** cho **licensed Nexus Repository entitlements**; task chuyển các blob của repository sang store mới và duy trì khả năng truy cập trong quá trình di chuyển theo thiết kế. Các điều kiện quan trọng:

- Task cần database H2 hoặc PostgreSQL; không áp dụng OrientDB cũ.
- Support cho proxy từ `3.61.0`, cho group từ `3.65.0` và group yêu cầu PostgreSQL. Với group, task chuyển metadata riêng của group, không chuyển toàn bộ repository thành viên.
- Các release cũ từng gặp vấn đề về tính toàn vẹn khi chạy task; **đọc release notes và advisory của đúng patch trước khi migration**, ưu tiên phiên bản đã vá.
- Task có thể mất thời gian; cần dung lượng dự phòng và theo dõi tiến độ. Tránh chạy đồng thời task xung đột như `Admin - Compact blob store`, repair/reconcile liên quan.
- Không xóa blob store nguồn khi còn repository tham chiếu hoặc task chưa hoàn tất và chưa kiểm chứng.

**Quy trình có kiểm soát:** sao lưu và thử restore → tạo store đích đủ quyền/dung lượng → cấu hình task theo edition/version → chạy trong change window → theo dõi log, dịch vụ và checksum → xác minh mapping đích → chỉ dọn store nguồn sau khi không còn tham chiếu.

Nếu bản Nexus đang dùng không có tính năng migration, cần thiết kế phương án được hỗ trợ như tái phát hành artifact vào repository mới (khi còn nguồn build và quyền quản lý), đổi endpoint consumer có kế hoạch, hoặc chọn edition/phiên bản phù hợp. **Không chỉnh tay database và không di chuyển file blob bằng hệ điều hành** để thay thế quy trình hỗ trợ.

## 10. Những sai lầm và cách kiểm tra

| Sai lầm | Hậu quả | Khắc phục |
| --- | --- | --- |
| Tạo blob store nhưng quên gán repository | Artifact vẫn lưu ở store cũ | Xác minh trường **Blob Store** của từng repository |
| Chọn blob store mới cho group và nghĩ member tự chuyển | Hosted/proxy vẫn dùng store riêng | Kiểm tra từng member, phân biệt group repository và blob store group |
| Nhập host path vào Nexus chạy Docker mà chưa mount | Nexus không thấy path hoặc ghi vào lớp tạm container | Dùng path trong container và volume/PVC bền vững |
| Không cho OS user Nexus ghi thư mục | Upload lỗi 500/permission | Kiểm tra UID/GID, ACL, mount, SELinux, log |
| Coi soft quota là giới hạn cứng | Disk vẫn đầy khi tiếp tục publish | Theo dõi filesystem, cảnh báo và quy trình mở rộng |
| Xóa trực tiếp file blob để tiết kiệm disk | Metadata trỏ tới nội dung đã mất | Dùng cleanup và compact được hỗ trợ |
| Chỉ backup file blobs | Thiếu metadata/quan hệ repository khi restore | Backup DB cùng blob và kiểm tra restore |
| Đổi path của blob store đã dùng mà không migration | Artifact không tải được | Dùng quy trình di chuyển được hỗ trợ |

## 11. Bài thực hành và phiếu nghiệm thu

**Lab:** Nexus Repository 3 self-hosted, quyền quản trị cần thiết, một filesystem bền vững, một Maven project thử nghiệm và hai tài khoản Nexus (publisher/consumer).

Các bước: (1) xác minh volume và OS account; (2) tạo `bs-maven-release` tại `/srv/nexus-blobs/maven-release`; (3) cấu hình soft quota; (4) tạo `maven-releases-lab` dùng blob store mới; (5) publish một release `com.acme:common-utils:2.0.0`; (6) tải lại bằng account chỉ đọc; (7) thử redeploy cùng version; (8) ghi kết quả quan sát và kế hoạch backup.

| ID | Điều kiện PASS | Bằng chứng |
| --- | --- | --- |
| `ST-01` | Blob store đúng tên, loại File, path hợp lệ | Trang Blob Stores và thông tin mount |
| `ST-02` | OS user Nexus ghi được volume, quyền tối thiểu | `id`, `namei`, log Nexus không lỗi permission |
| `ST-03` | Repository trỏ đến đúng store | Trường Blob Store của `maven-releases-lab` |
| `ST-04` | Artifact publish/consume nguyên vẹn | CI logs, version, checksum/digest |
| `ST-05` | Release không bị ghi đè | Kết quả deploy lần hai bị từ chối |
| `ST-06` | Có giám sát/soft quota đúng kỳ vọng | Ngưỡng và nơi quan sát log/status được ghi lại |
| `ST-07` | Có backup cùng metadata | Kế hoạch DB + blob và kết quả restore lab nếu khả thi |

**Câu hỏi tự kiểm tra:** Vì sao tạo store không tự đưa artifact đến đó? Vì sao một group repository có blob store riêng nhưng member vẫn ở store cũ? Soft quota có ngăn đầy đĩa không? Vì sao cần backup DB lẫn blob? Trường hợp nào phải dùng migration chính thức thay vì sửa path?

Kết quả thực hành đạt khi người học **tạo đúng nơi lưu trữ, gán đúng repository, kiểm chứng đường publish/consume và có kế hoạch vận hành/khôi phục dữ liệu**.

## 12. Tài liệu chính thức

- [Sonatype — Storage Guide](https://help.sonatype.com/en/storage-guide.html): khái niệm và quan hệ giữa repository, blob store, database.
- [Sonatype — Blob Stores](https://help.sonatype.com/en/blob-stores.html): thao tác tạo file/S3 blob store, soft quota, group blob stores và lưu ý vận hành.
- [Sonatype — Creating Repositories](https://help.sonatype.com/en/creating-repositories.html) và [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): chọn trường Blob Store khi tạo repository.
- [Sonatype — Blob Store API](https://help.sonatype.com/en/blob-store-api.html) và [REST API Reference](https://help.sonatype.com/en/api-reference.html): quản trị blob store qua API.
- [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html): cleanup, soft delete và compact.
- [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html): backup nhất quán database và blob store.
- [Sonatype — Change Repository Blob Store](https://help.sonatype.com/en/change-repository-blob-store.html): migration blob store cho repository hiện hữu và giới hạn theo phiên bản/edition.
