# Chính sách lưu giữ image và giới hạn của việc chỉ xóa tag

## 1. Mục tiêu và tình huống vận hành

Một registry chứa các Docker image của ứng dụng có thể tăng dung lượng nhanh khi mỗi commit, pull request và lần triển khai đều đẩy thêm image. Đội vận hành bắt đầu xóa những tag cũ để tiết kiệm dung lượng, nhưng sau đó phát hiện: hóa đơn lưu trữ không giảm ngay; một số bản phát hành không còn kéo lại được để rollback; hoặc image đang chạy vẫn hoạt động nhưng khi tạo container mới thì pull thất bại.

Vấn đề xuất phát từ việc **tag không phải toàn bộ image**. Một image được lưu trong registry thông qua các tài liệu manifest, image configuration và các blob/layer được định danh theo nội dung. Tag chủ yếu là **tên tham chiếu có thể thay đổi** trỏ tới manifest hoặc image index. Xóa tag, xóa manifest, xóa blob không còn tham chiếu và dọn storage là những việc liên quan nhưng **không đồng nghĩa**.

Bài thuộc chương **Registry** của module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**. Chủ đề gắn với kiến trúc Docker Engine, image, BuildKit/Buildx, Compose, bảo mật chuỗi cung ứng, tối ưu bản dựng và vận hành image theo vòng đời phát triển đến production.

Sau bài học, bạn có thể:

- Mô tả quan hệ **repository – tag – manifest/OCI image index – config – layer/blob – digest**.
- Giải thích vì sao **xóa một tag** có thể chỉ làm mất tên truy cập chứ chưa giải phóng storage, và vì sao xóa sai manifest có thể ảnh hưởng nhiều tag.
- Phân biệt việc xóa **image/tag ở Docker Engine local** với xóa tham chiếu/manifest trong **registry từ xa**.
- Thiết kế retention policy theo môi trường, tuổi, số bản build, trạng thái triển khai, release và yêu cầu tuân thủ.
- Bảo vệ image theo **digest** phục vụ deploy, rollback, điều tra sự cố, SBOM, chữ ký và attestation.
- Hiểu cơ chế **garbage collection (GC)**, chia sẻ layer, trì hoãn thu hồi dung lượng và khác biệt giữa các registry.
- Thực hiện các phép kiểm tra an toàn trước/sau khi dọn, tránh xóa nhầm artifact đang được sử dụng.
- Xử lý tình huống “đã xóa tag nhưng dung lượng không giảm”, “pull theo digest lỗi” và “retention làm hỏng multi-platform image”.

## 2. Image thực sự được lưu thế nào trong registry?

### 2.1 Mô hình tham chiếu

Registry lưu các nội dung mà client phân giải qua repository và reference. Một tham chiếu như `registry.example.com/team/api:1.4.2` gồm:

- **Registry**: `registry.example.com`, máy chủ/dịch vụ phân phối artifact.
- **Repository**: `team/api`, nhóm tên quản lý image trong registry.
- **Tag**: `1.4.2`, tên dễ đọc trỏ đến một manifest hoặc index tại thời điểm truy vấn.
- **Digest**: mã băm nội dung, ví dụ có dạng `sha256:...`, dùng để định danh manifest, index hoặc blob theo đúng đối tượng.
- **Image manifest**: mô tả image configuration và các filesystem layers.
- **Image index/manifest list**: chỉ đến nhiều manifest (thường theo platform) và có thể thêm descriptor cho artifact/attestation tùy cấu trúc.

```mermaid
flowchart TD
    T1["Tag: team/api:1.4.2"] --> IDX["OCI image index (digest A)"]
    T2["Tag: team/api:stable"] --> IDX
    IDX --> AMD["Manifest linux/amd64 (digest B)"]
    IDX --> ARM["Manifest linux/arm64 (digest C)"]
    AMD --> C1["Config AMD64"]
    AMD --> L1["Layer blob chung"]
    AMD --> L2["Layer blob AMD64"]
    ARM --> C2["Config ARM64"]
    ARM --> L1
    ARM --> L3["Layer blob ARM64"]
    SB["SBOM / chữ ký / attestation"] -.->|"Quan hệ artifact/referrer tùy registry"| IDX
```

Sơ đồ chỉ thể hiện một khả năng. Hai tag `1.4.2` và `stable` có thể cùng trỏ tới **một index digest**; image AMD64 và ARM64 có manifest riêng; một số layer giống nội dung có thể dùng chung digest.

**Xóa tag `stable` không tự tạo ra lệnh xóa layer blob chung**. Nếu `1.4.2` vẫn tham chiếu index, nội dung thuộc đường tham chiếu đó cần tiếp tục khả dụng. Ngược lại, xóa một manifest hoặc index bằng một API có tác động rộng có thể làm nhiều tên hoặc tham chiếu khác không còn dùng được, tùy cách registry quản lý dữ liệu.

### 2.2 Một image có nhiều loại digest

| Đối tượng | Digest dùng để định danh | Vai trò khi giữ/xóa |
| --- | --- | --- |
| OCI image index / Docker manifest list | Digest của tài liệu index/list | Khóa tập manifest con và metadata của tham chiếu multi-platform |
| Manifest của một platform | Digest của manifest cụ thể | Trỏ tới config và các layers của platform đó |
| Image config | Digest của tài liệu config | Mô tả cấu hình và đặc tính image |
| Layer/blob | Digest của nội dung blob | Dữ liệu filesystem có thể được nhiều manifest chia sẻ |
| Artifact/SBOM/attestation | Digest của artifact manifest và các blob liên quan | Bằng chứng an ninh/chất lượng có vòng đời liên quan image |

Digest của **index** không bằng digest của manifest AMD64, cũng không bằng digest của từng layer. Trong một quy trình đa nền tảng, pin digest của manifest AMD64 không thay thế việc pin **index digest** nếu muốn cùng một tham chiếu tự chọn cả AMD64 và ARM64.

### 2.3 Tag là tên, không phải bản sao đầy đủ

Một registry có thể gắn nhiều tag cho cùng manifest hoặc index; vì vậy số lượng tag **không bằng** số lượng bộ layers độc lập.

Ví dụ logic:

```text
team/api:1.4.2  ─┐
team/api:stable ─┼──> sha256:<index-digest>
team/api:prod   ─┘
```

Ở đây, ba tag có thể chỉ đến đúng một artifact. Nếu xóa một tag, hai tag còn lại vẫn trỏ tới artifact. Ngược lại, xóa một **manifest/index theo digest** tại một registry có thể ảnh hưởng tất cả tag liên quan đến digest đó. Không áp dụng giả định “xóa một tag chỉ xóa một bản sao dữ liệu” khi lên kế hoạch lưu trữ.

### 2.4 Content-addressable storage và deduplication

Các blobs được định danh bằng digest. Registry có thể tránh lưu nhiều bản trùng nội dung theo các cơ chế chia sẻ/deduplication của sản phẩm, storage backend hoặc phạm vi repository. Hai image khác nhau dùng chung base image có thể tham chiếu các blob giống nhau.

Điều này dẫn đến ba hệ quả:

1. **Thêm một tag** cho cùng digest thường không tạo thêm toàn bộ layers.
2. **Xóa một tag hoặc một manifest** chưa chắc giải phóng layer nếu nơi khác vẫn tham chiếu nội dung đó.
3. **Dung lượng tính phí** có thể dựa trên logic riêng của dịch vụ, gồm blob storage, retention, replication, soft-delete hoặc snapshot, không đồng nhất số byte hiển thị bởi `docker image ls`.

Không mặc định mọi registry có cách chia sẻ blob, cách tính phí hay phạm vi GC giống nhau.

## 3. Xóa tag, xóa manifest và xóa blob: ba hành động khác nhau

### 3.1 Xóa tag hoặc bỏ liên kết tag (untag)

Ở những registry hỗ trợ xóa từng tag riêng, thao tác này có thể gỡ **tên tham chiếu** khỏi repository. Manifest/index mà tag từng trỏ tới có thể:

- Vẫn được một tag khác trong cùng repository tham chiếu.
- Vẫn còn truy cập được theo digest nếu sản phẩm tiếp tục giữ nội dung.
- Chuyển sang trạng thái không còn tag hoặc bị đánh dấu chờ chính sách dọn.
- Được áp dụng soft-delete, thời gian chờ hoặc tác vụ GC tùy registry.

**Không thể khẳng định một quy tắc chung rằng xóa tag luôn giữ hoặc luôn xóa manifest.** Phải đọc tài liệu và kiểm thử hành vi của registry đang dùng: Docker Hub, GitHub Container Registry, GitLab Container Registry, Harbor, Amazon ECR, Azure Container Registry, Google Artifact Registry, Docker Distribution tự vận hành... có các mô hình API, retention và storage lifecycle khác nhau.

Một thao tác xóa tag thành công chỉ chứng minh hành động trên **reference/tag** theo ngữ nghĩa của dịch vụ đó; chưa chứng minh số byte storage thực tế đã được reclaim.

### 3.2 Xóa manifest hoặc image version

Một số sản phẩm có thao tác “delete image version”, “delete digest” hoặc “delete manifest”. Tác động có thể rộng hơn xóa một tag:

- Manifest bị xóa có thể là mục tiêu của **nhiều tag**.
- Nếu xóa **index đa nền tảng**, tham chiếu multi-platform có thể ngừng phân giải dù một số manifest con/blob còn tồn tại.
- Nếu xóa một manifest con, index hiện còn tham chiếu digest đó có thể trở nên **không đầy đủ hoặc không pull được** trên platform tương ứng.
- Nếu artifact bị xóa còn là mục tiêu của chữ ký/SBOM/attestation, dữ liệu bằng chứng có thể bị mồ côi hoặc bị dọn theo chính sách sản phẩm.

Nhiều API registry không phân biệt rõ trong UI giữa “xóa tag” và “xóa version/digest”. Trước khi nhấn Delete phải xác định **đối tượng xóa thực tế**, không chỉ dựa trên nhãn nút bấm.

### 3.3 Xóa blob và thu hồi storage

Blob/layer có thể vẫn tồn tại khi đã không còn manifest đang được giữ tham chiếu đến nó. Việc thu hồi những blob không còn được dùng thường cần cơ chế **garbage collection**, lifecycle task hoặc quy trình dọn storage của registry.

Khái niệm **reachable** thường biểu thị nội dung còn nằm trên một đường tham chiếu được giữ lại (tag, manifest, index, artifact hoặc metadata theo quy tắc sản phẩm); **unreferenced** là nội dung không còn thuộc tập cần giữ theo cách registry xác định.

Chỉ có registry/backend mới có đủ thông tin để quyết định blob nào được thu hồi an toàn. Không tự xóa file trong storage backend bằng lệnh filesystem khi chưa theo đúng quy trình hỗ trợ của sản phẩm: có thể làm hỏng registry, phá image khác đang chia sẻ blob hoặc lệch trạng thái metadata.

### 3.4 Vì sao một lệnh `docker image rm` không xóa registry?

```bash
docker image rm my-app:old
```

Lệnh trên tác động đến **image store ở Docker Engine mà CLI đang kết nối**. Nó không gửi yêu cầu xóa tag `my-app:old` trên registry từ xa chỉ vì image có nguồn gốc từ registry đó.

Phân biệt:

| Thao tác | Nơi bị ảnh hưởng | Điều không tự xảy ra |
| --- | --- | --- |
| `docker image rm ...` | Image/tag/metadata ở Docker Engine local hoặc Engine remote theo context | Không xóa tag/manifest trên registry từ xa |
| `docker system prune` | Nhiều đối tượng không dùng ở Engine đích, theo tùy chọn | Không là cơ chế retention của registry; có nguy cơ ảnh hưởng workload/cache |
| Xóa tag qua giao diện/API registry | Tên tham chiếu ở registry, theo ngữ nghĩa sản phẩm | Không chắc xóa blob hay giảm storage ngay |
| Xóa digest/version trên registry | Manifest/index và quan hệ liên quan theo API sản phẩm | Không bảo đảm chỉ ảnh hưởng một tag |
| Registry GC | Blob/artifact không còn được giữ theo graph/chính sách registry | Không phải lệnh dọn container đang chạy trên host |

Nếu CLI đang dùng Docker context từ xa, `docker image rm` ảnh hưởng **Engine từ xa**, chứ không mặc nhiên là laptop. Cần kiểm tra `docker context show` trước khi thao tác.

## 4. Khi nào xóa tag thật sự giải phóng dung lượng?

Hãy xem ba trường hợp:

### Trường hợp A — Hai tag cùng một digest

```text
api:1.4.2  ─┐
api:stable ──┴──> manifest/index A --> blobs B, C, D
```

Xóa `api:stable` thường không giúp reclaim các blob B, C, D vì `api:1.4.2` vẫn cần manifest/index A. Việc giảm số tag có thể cải thiện quản lý tên nhưng không nhất thiết giảm bytes.

### Trường hợp B — Tag cuối của một version bị gỡ

```text
api:old --> manifest/index X --> blobs P, Q, R
api:new --> manifest/index Y --> blobs P, Q, S
```

Giả sử không còn tag/digest/metadata nào phải giữ X theo chính sách registry. Sau khi X bị loại khỏi tập giữ lại và GC thực thi, blob R **có thể** được reclaim; blob P và Q **cần giữ** vì image mới vẫn tham chiếu.

Do đó, mức dung lượng thu hồi không bằng kích thước toàn bộ image `api:old`. Nó phụ thuộc **phần nội dung không còn được tham chiếu**, chính sách GC và cơ chế lưu trữ.

### Trường hợp C — Image không còn tag nhưng deployment pin digest

```text
Deployment: api@sha256:<digest-cu>
Tag api:old --> digest-cu
```

Nếu hệ thống đang triển khai bằng digest, gỡ tag `api:old` có thể không làm container đang chạy dừng lại. Tuy nhiên, một node mới hoặc đợt scale-out sau này cần **pull theo digest**; registry có thể cho phép hoặc từ chối tùy manifest còn được giữ.

**Lưu ý đặc biệt:** “image đang chạy vẫn hoạt động sau khi xóa tag” không chứng minh rollback, disaster recovery hoặc tạo instance mới sẽ thành công. Content đã được tải về node hiện tại có thể còn ở local store trong khi registry không còn artifact cần pull.

## 5. Registry garbage collection: tại sao dung lượng không giảm ngay?

Một hệ thống registry thường cần xác định tập nội dung còn được giữ, sau đó thu hồi dữ liệu không còn sử dụng. Cơ chế thực tế có thể là **mark-and-sweep**, asynchronous cleanup, background jobs, lifecycle service hoặc cách dọn riêng của nhà cung cấp.

```mermaid
flowchart LR
    RET["Retention chọn candidate"] --> GUARD["Kiểm tra protected references"]
    GUARD --> DEL["Untag / delete version theo API được hỗ trợ"]
    DEL --> WAIT["Soft delete, grace period hoặc lịch GC"]
    WAIT --> MARK["Registry xác định blob còn được giữ"]
    MARK --> SWEEP["Reclaim nội dung đủ điều kiện"]
    SWEEP --> MET["Đo bytes thực tế và khả năng pull"]
```

### 5.1 Các lý do storage chưa giảm

- **Tag khác còn trỏ cùng digest**: chưa có nội dung nào thực sự không còn tham chiếu.
- **Các image khác chia sẻ layer**: base image và thư viện chung vẫn cần blobs đó.
- **Registry trì hoãn GC**: thao tác xóa chỉ đánh dấu trạng thái chờ dọn.
- **Soft-delete hoặc retention window**: dữ liệu còn được giữ để khôi phục theo chính sách.
- **Artifacts/attestations/caches**: manifest hoặc blob liên quan vẫn được một đối tượng khác tham chiếu.
- **Replication, backup, snapshot hoặc chính sách backend**: dữ liệu chưa được thu hồi ở tất cả các bản sao hoặc đang tính vào billing.
- **Bộ nhớ đệm/độ trễ thống kê**: dashboard dung lượng không cập nhật tức thì.
- **Quota/cách tính dung lượng khác nhau**: logical size, physical used bytes và billable bytes có thể khác.

Không được kết luận GC hỏng chỉ vì xóa tag xong mà biểu đồ chưa giảm trong vài phút.

### 5.2 Registry tự vận hành và registry được quản lý

Với registry tự vận hành dựa trên Docker Distribution, việc xóa manifest và chạy garbage collection có các yêu cầu riêng về cấu hình, quyền và tính nhất quán. Một số chế độ dọn truyền thống yêu cầu **ngăn ghi mới hoặc vận hành ở trạng thái bảo trì/read-only** trong lúc GC để tránh dữ liệu mới bị xóa nhầm. Có phiên bản/cấu hình hỗ trợ các chiến lược khác.

Với dịch vụ managed registry, nhà cung cấp thường tự quản lý GC, API xóa, lịch soft-delete và thống kê dung lượng; người dùng **không có quyền** chạy lệnh GC trực tiếp lên backend.

**Quy tắc vận hành:** không sao chép một lệnh GC từ hướng dẫn của registry khác rồi chạy trên production. Hãy kiểm tra **sản phẩm, phiên bản, storage backend, replication, backup, chế độ đọc/ghi và hướng dẫn chính thức** trước khi thực hiện.

### 5.3 Số đo dung lượng nào đáng tin?

| Số đo | Nói lên điều gì | Không khẳng định |
| --- | --- | --- |
| Số tag trong repository | Bao nhiêu tên tham chiếu đang được quản lý | Tổng bytes lưu trữ thực |
| Số manifest/version | Bao nhiêu artifact records hoặc manifest versions | Số blob duy nhất |
| Tổng size hiển thị theo image | Dung lượng logic của các manifest/layer ở góc nhìn công cụ | Bytes vật lý sau dedup/GC |
| Registry used storage | Dung lượng lưu trữ theo chỉ số provider/backend | Tổng dung lượng tính phí khi có snapshot/replica |
| Billable storage | Số liệu dùng cho tính phí theo nhà cung cấp | Quy mô dữ liệu hiện có theo mỗi node triển khai |
| Kết quả pull theo digest | Artifact vẫn truy xuất được hay không | Khả năng registry có thể khôi phục mọi phiên bản cũ |

Để đánh giá hiệu quả retention, ghi số liệu **trước/sau theo cửa sổ đủ dài**, đồng thời xác minh các digest cần bảo vệ vẫn pull được.

## 6. Xây chính sách lưu giữ theo mục tiêu vận hành

Retention policy là tập các quy tắc xác định **artifact nào phải giữ, artifact nào có thể loại và khi nào được thực hiện**. Quy tắc tốt cần rõ môi trường và rủi ro; không đơn giản là “xóa mọi tag quá 30 ngày”.

Các mục tiêu thường có:

- Kiểm soát chi phí storage và số lượng artifact do CI sinh.
- Giữ đủ phiên bản để rollback khi triển khai lỗi.
- Đảm bảo bản production/staging đang dùng có thể được pull lại khi node thay thế hoặc scale out.
- Bảo tồn evidence phục vụ incident response, provenance, SBOM, chữ ký, kiểm toán và tuân thủ.
- Loại artifact thử nghiệm bị bỏ quên hoặc hết vòng đời.
- Tránh ghi đè/xóa nhầm tag phát hành quan trọng.

### 6.1 Ma trận retention minh họa

Đây là **ví dụ chính sách tham khảo**, không phải thời hạn chuẩn chung bắt buộc:

| Nhóm artifact | Quy tắc minh họa | Điều kiện bảo vệ |
| --- | --- | --- |
| PR/feature branch | Xem xét xóa sau 7–14 ngày hoặc sau khi PR đóng | Giữ nếu còn được dùng bởi test/incident hoặc được đánh dấu ngoại lệ |
| Development CI | Giữ 20–50 bản gần nhất, kèm TTL theo nhu cầu | Không xóa digest đang chạy ở dev cần tái tạo |
| Integration/staging | Giữ 30–90 ngày hoặc đủ các đợt kiểm thử gần đây | Bảo vệ bản đang kiểm thử và candidate chờ promote |
| Production releases | Giữ ít nhất các bản đang chạy và tập rollback đã quy định | Bảo vệ release được phê duyệt, digest đang deploy và bằng chứng liên quan |
| Security/incident snapshot | Giữ tới khi hoàn tất điều tra hoặc hết yêu cầu pháp lý | Legal hold, audit và chủ sở hữu xác nhận |
| Base image nội bộ | Dựa trên hỗ trợ/upstream và dependency của các image con | Không dọn bản nền còn cần cho tái lập/rollback theo chính sách |
| Build cache artifact | TTL/ngưỡng dung lượng riêng cho cache | Phân biệt cache với image phát hành và kiểm soát quyền |

Các con số cần được xác định bằng **RTO/RPO, nhu cầu rollback, tốc độ phát hành, dung lượng, ràng buộc pháp lý và độ tin cậy của nguồn upstream**. Không coi 7 hay 30 ngày là quy tắc bảo mật mặc định đúng cho mọi tổ chức.

### 6.2 Quy tắc giữ theo số lượng và thời gian

Hai kiểu quy tắc phổ biến:

- **Keep last N:** giữ N phiên bản mới nhất theo tiêu chí thứ tự do registry hỗ trợ.
- **Expire older than X:** đưa vào diện xét dọn các artifact vượt quá một mốc tuổi.

Phải định nghĩa rõ “mới nhất” dựa trên timestamp nào: thời điểm push, thời điểm manifest được tạo, thời điểm tag được cập nhật, lần pull gần nhất hoặc dấu thời gian riêng của pipeline. **Last pulled** không phải thước đo đáng tin độc lập cho trạng thái sử dụng, bởi cache node, cơ chế pull policy và thiếu log có thể làm dữ liệu sai lệch.

Một image production ít được pull trong nhiều tháng **vẫn có thể cực kỳ quan trọng** cho khôi phục sau thảm họa. Không xóa chỉ vì ít pull.

### 6.3 Bảo vệ bằng nhãn, tag và danh sách digest

Có thể tổ chức tên image theo mục đích, ví dụ:

```text
team/api:pr-381-a91e2b4
team/api:commit-a91e2b4
team/api:release-1.4.2
team/api:staging
team/api:stable
```

- Tag PR/commit dễ nhận diện artifact ngắn hạn, nhưng chính sách cần xác minh PR/commit có còn tham chiếu active hay không.
- Tag `release-*` có thể được bảo vệ, tốt nhất đi cùng chính sách immutable tag và release record.
- Tag `staging`/`stable` thường là con trỏ di động. Chúng giúp người dùng tham chiếu thuận tiện nhưng không thay bản ghi digest bất biến.
- Một **allowlist digest** dựa trên deployment đang chạy, release được phê duyệt và rollback set thường đáng tin hơn việc chỉ xem regex tên tag.

**Không dùng regex đơn giản làm lớp bảo vệ duy nhất**. Một digest production có thể không mang tag `prod-*` trong registry sau khi promote hoặc deploy theo digest.

## 7. Xác định image nào đang được dùng trước khi xóa

### 7.1 Image đang chạy không đồng nghĩa image còn tag

Khi container đã tạo, Docker Engine giữ dữ liệu image cần cho container chạy. Việc registry xóa tag không yêu cầu container đang chạy lập tức dừng. Nhưng các tình huống sau có thể cần pull lại từ registry:

1. Node mới tham gia cluster hoặc một replica mới được tạo.
2. Workload bị reschedule từ node A sang node B.
3. Một node bị xóa cache/image store do vận hành hoặc bị mất disk.
4. Rollback cần tạo lại phiên bản cũ.
5. Disaster recovery cần dựng lại hạ tầng từ định nghĩa triển khai.
6. Image đang pin digest được pull lại để verify/chạy scan.

Vì vậy, **đang chạy** chỉ là một phần của điều kiện giữ. Cần biết **artifact có thể tái phân phối** cho tất cả trường hợp phục hồi đã cam kết.

### 7.2 Thu thập danh sách cần giữ

Nguồn dữ liệu nên kết hợp:

| Nguồn | Thông tin quan trọng | Giới hạn |
| --- | --- | --- |
| Deployment manifests / Compose | Image reference được định nghĩa cho service | Tag có thể đã thay đổi nội dung từ lúc deploy |
| Docker Engine inspect | Image ID và thông tin runtime trên từng host | Image ID/config digest không phải lúc nào trùng manifest digest registry |
| Registry/API metadata | Tag hiện trỏ digest nào, repository, manifest/index và trạng thái | Không biết mọi nơi artifact đang được sử dụng |
| CI/CD release records | Commit, build outputs, index digest, các stage đã phê duyệt | Cần bảo đảm ghi nhận chính xác và không bị ghi đè |
| Inventory đa node/cluster | Phiên bản thực sự đang chạy và các digest pinned | Không bao quát tất cả rollback artifact |
| Incident/Compliance inventory | Những artifact có legal hold hoặc cần chứng cứ | Có thể được quản lý ngoài pipeline |
| Security attestations/signatures | Bằng chứng gắn với image digest | Phải xác minh liên hệ digest và chính sách lưu giữ |

Không lấy `docker image inspect .Id` trên một host rồi mặc định đó là **registry manifest/index digest**. Image ID của Docker thường liên quan image configuration, trong khi `RepoDigests` hoặc kết quả inspect registry cung cấp góc nhìn khác. Để xây allowlist, dùng **registry digest** từ quá trình push/promotion hoặc truy vấn registry.

### 7.3 Multi-platform cần bảo vệ đúng cấp index

Trong release AMD64 + ARM64:

```text
team/api:1.4.2
  -> index digest I
      -> amd64 manifest digest A
      -> arm64 manifest digest B
```

Nếu cần giữ bản phát hành cho cả hai nền tảng, hãy bảo vệ **index I và các artifact reachable cần thiết**, không chỉ một manifest AMD64. Xóa nhầm B có thể làm node ARM64 không thể pull, dù CI trên AMD64 vẫn chạy bình thường.

Khi index có SBOM/provenance/attestation descriptors hoặc các artifact tham chiếu ngoài graph chính, cần kiểm tra và bảo vệ chúng theo mô hình registry/sản phẩm đang dùng.

## 8. Thiết kế guardrails để không xóa nhầm

Một quy trình dọn image an toàn nên có nhiều lớp bảo vệ:

1. **Inventory:** liệt kê repository, tags, manifests/digests, platforms, kích thước và trạng thái quản lý.
2. **Protected set:** xác định digest của các bản đang chạy, bản rollback, bản đã phê duyệt và artifact có hold.
3. **Candidate selection:** tìm artifact quá tuổi/vượt số lượng **sau khi loại protected set**, không chỉ dùng pattern tag.
4. **Dependency graph:** kiểm tra tag khác cùng digest, multi-platform index, chữ ký, SBOM, OCI referrers và artifact liên quan.
5. **Dry-run/report:** tạo bảng đề xuất xóa kèm lý do, digest, số tag và người duyệt; không xóa ở lần chạy thử.
6. **Grace period:** thông báo/đánh dấu ứng viên trước khi xóa, cho phép nhóm sở hữu giữ lại hoặc khiếu nại.
7. **Approval:** yêu cầu phê duyệt cho production, shared base hoặc dữ liệu bị ràng buộc.
8. **Delete qua API được hỗ trợ:** thực hiện đúng phạm vi (tag hoặc manifest) với quyền tối thiểu.
9. **Verify:** xác nhận các digest được bảo vệ vẫn truy xuất được từ registry và triển khai mới/rollback thử được.
10. **GC/metrics:** chờ backend hoàn tất thu hồi theo chính sách, so logical/physical/billable storage.
11. **Audit:** lưu người/yêu cầu/phê duyệt, candidate set, thao tác và kết quả, kể cả các lỗi một phần.

Đây là một chuỗi nghiệp vụ, không yêu cầu viết script trực tiếp sửa storage backend. Khi registry có retention engine, hãy ánh xạ guardrails này vào khả năng thực tế của sản phẩm và đặt báo cáo xem trước.

### 8.1 Đừng dùng `latest` hay thứ tự tag để suy ra an toàn

Tag `latest` chỉ là một tên tham chiếu, không đảm bảo mới nhất hoặc đủ an toàn để rollback. Ngược lại, bản rollback ổn định có thể có tag `release-1.2.0` rất cũ nhưng vẫn phải giữ theo yêu cầu RTO.

Một policy chỉ giữ 10 tag mới nhất có thể xóa cả phiên bản duy nhất đã vượt kiểm thử nghiêm ngặt trong khi 10 bản mới là build thử nghiệm. Nên tách lớp artifact theo trạng thái phê duyệt và mục đích sử dụng.

### 8.2 Tag immutability và ngăn ghi đè

Trong registry hỗ trợ immutable tags, có thể cấm cập nhật tên `release-1.4.2` sau khi phát hành. Cách này giảm nguy cơ tag trôi đến digest khác và giúp truy vết tốt hơn.

Tuy nhiên:

- **Immutable tag** không tự bảo đảm tag không bị xóa bởi tài khoản có quyền phù hợp, trừ khi sản phẩm cung cấp chính sách chặn xóa rõ ràng.
- Tag bất biến vẫn có thể trỏ đến image có lỗ hổng hoặc bản phát hành lỗi.
- Có thể cần quyền quản trị khẩn cấp để thu hồi image độc hại; phải định nghĩa quy trình đặc biệt có audit.
- Tag `stable` được thiết kế di động không nên trộn cùng chính sách bất biến dành cho tag phiên bản.

## 9. Retention của image đa kiến trúc và artifact bảo mật

### 9.1 Index, manifest con và blob chia sẻ

Một tag đa nền tảng có thể trỏ index được dùng chung bởi nhiều tag. Khi xóa tag đó, phải cân nhắc:

- Có tag khác còn trỏ index không?
- Index còn dùng bởi deployment pin digest hoặc rollback record không?
- Manifest AMD64/ARM64 còn được index khác tham chiếu không?
- Layer chung có được những image khác sử dụng không?
- Image store và registry còn cung cấp đúng platform sau thao tác dọn không?

Không định nghĩa GC theo cách “xóa một layer nếu không thấy tag trực tiếp mang tên nó”. Layer không mang tag theo cách đó; phải dựa trên manifest/index graph và quy tắc giữ hợp lệ.

### 9.2 Chữ ký, SBOM và OCI referrers

Trong pipeline bảo mật chuỗi cung ứng, image có thể đi kèm:

- **SBOM** mô tả package/dependency dùng để kiểm tra thành phần phần mềm.
- **Signature** chứng minh artifact/digest được ký bởi danh tính hoặc khóa theo chính sách.
- **Provenance/attestation** ghi nguồn, builder và thông tin quá trình phát hành.
- **Scan report** cùng lịch sử kết quả đánh giá.
- **OCI referrers** hoặc cơ chế lưu trữ artifact riêng liên kết evidence với digest.

Những artifact này có **vòng đời lưu giữ liên quan nhưng không phải lúc nào chung ngữ nghĩa xóa**. Một số registry GC có cơ chế hiểu tham chiếu artifact; một số dùng tag hoặc đường dẫn riêng; một số quản lý referrer ở hệ thống khác.

Nếu xóa index manifest nhưng vẫn giữ một signature mang subject digest cũ, có thể còn bằng chứng nhưng không còn nội dung image để khôi phục. Ngược lại, GC không cẩn thận có thể xóa bằng chứng dù image vẫn còn. Policy cần **giữ và xóa theo tập liên quan**, được xác minh theo registry/chuỗi công cụ thực tế.

### 9.3 Bảo mật không đồng nghĩa giữ tất cả mãi mãi

Image chứa lỗ hổng nghiêm trọng hoặc vi phạm policy không nên tiếp tục được phép deploy chỉ vì cần giữ phục vụ điều tra. Có thể **chặn triển khai, thu hồi quyền pull thông thường hoặc cách ly** mà vẫn lưu artifact trong khu vực bằng chứng có kiểm soát nếu cần.

Tách hai khái niệm:

- **Khả dụng để triển khai:** ai được phép pull/run image này trong production.
- **Bắt buộc lưu làm bằng chứng:** có cần bảo quản artifact gốc, scan report và provenance để điều tra hay tuân thủ không.

Một policy bảo mật tốt không buộc “xóa ngay mọi thứ bị cấm” nếu điều đó phá bằng chứng đang được giữ hợp lệ.

## 10. Quy trình kiểm tra an toàn trước khi xóa

### 10.1 Chọn đúng Docker Engine và registry

Trước khi làm bất kỳ thao tác nào, xác nhận nơi bạn đang kiểm tra:

```bash
docker context show
docker version
docker info
```

Lệnh `docker context show` cho biết CLI đang chọn Engine nào. Engine này có thể là host từ xa; **nó không xác định quyền hoặc cấu hình retention của registry**. Registry đích phải được xác minh riêng qua URL/repository và hệ thống quản trị.

Chỉ thực hiện thao tác xóa trong registry thuộc quyền quản lý và đã có kế hoạch giữ dữ liệu.

### 10.2 Xem manifest/index mà không làm thay đổi registry

Khi đã có quyền pull hoặc public repository:

```bash
docker buildx imagetools inspect registry.example.com/team/api:1.4.2
docker buildx imagetools inspect --raw registry.example.com/team/api:1.4.2
```

Đây là **tham chiếu minh họa**, không phải registry thật được thiết lập cho bài học. Lệnh đọc metadata; nó giúp xác định tham chiếu hiện có trỏ tới manifest đơn hay index đa nền tảng, platform và digest có liên quan.

Ghi nhận:

- Repository/tag được kiểm tra.
- Index/manifest digest mà tag đang phân giải.
- Danh sách platform và các manifest con nếu có.
- Thời điểm kiểm tra cùng tên môi trường và pipeline liên quan.
- Protected set và lý do giữ từng digest.

### 10.3 So sánh hai tag có thật sự là hai phiên bản dữ liệu không?

Ví dụ có `team/api:release-1.4.2` và `team/api:stable`:

```bash
docker buildx imagetools inspect registry.example.com/team/api:release-1.4.2
docker buildx imagetools inspect registry.example.com/team/api:stable
```

Nếu digest ở cấp root giống nhau, hai tag có thể đang trỏ cùng một manifest/index. Xóa một tag thường không làm mất dữ liệu cần cho tag còn lại, theo cách registry hỗ trợ, nhưng không được suy ra từ đó rằng storage đã giảm.

Nếu digest khác nhau, tiếp tục xem graph và nhu cầu giữ; không mặc định hai digest khác nhau nghĩa là toàn bộ layer data tách biệt.

### 10.4 Registry API: đọc digest trước khi quyết định

Registry Distribution API thường cung cấp các yêu cầu đọc manifest theo dạng:

```http
HEAD /v2/team/api/manifests/1.4.2 HTTP/1.1
Host: registry.example.com
Accept: application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.list.v2+json, application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json
Authorization: Bearer <access-token-duoc-cap-hop-le>
```

Đây là **ví dụ cấu trúc HTTP**, không phải request nên gửi nguyên văn; token là placeholder. Khi thành công và registry hỗ trợ, response có thể chứa header `Docker-Content-Digest` với digest của manifest/index theo media type được trả về. Một số registry yêu cầu đăng nhập/token scope phù hợp hoặc xử lý content negotiation khác nhau.

**Đừng xóa theo digest chỉ vì vừa lấy được digest bằng HEAD.** Phải xác định đó là root index hay child manifest và các tag/digest còn được dùng trước khi ra quyết định.

### 10.5 Delete API có thể xóa rộng hơn một tag

Trong nhiều triển khai Docker Distribution Registry HTTP API v2, thao tác xóa **manifest theo digest** có đường dẫn khái niệm:

```http
DELETE /v2/team/api/manifests/sha256:<digest-manifest-hoac-index>
```

Đây **không phải hướng dẫn thực thi trực tiếp**: digest giả, registry có thể không hỗ trợ hoặc yêu cầu cấu hình cho phép delete, còn sản phẩm khác có cách xóa tag/version riêng. Xóa bằng digest là thao tác có thể phá vỡ nhiều tag hoặc index mà bạn không định xóa.

Không thể suy ra một registry hỗ trợ xóa tag bằng việc gửi yêu cầu DELETE tới tên tag. Trong một số API, xóa manifest chỉ hỗ trợ **digest**, trong khi sản phẩm managed cung cấp endpoint hoặc giao diện quản trị để xóa một **tag** riêng.

Cần xác minh tài liệu sản phẩm/phiên bản và dùng quyền tối thiểu; trước khi xóa thật phải có candidate report, protected digest list, cơ chế khôi phục hoặc phương án thay thế nếu cần.

## 11. Thực hành A — Quan sát giới hạn của việc xóa tag ở local image store

**Mục tiêu:** hiểu rằng nhiều tag có thể cùng chỉ tới một image ID và xóa một tag không có nghĩa đã xóa nội dung; sau đó phân biệt kết quả với registry từ xa. Bài này chỉ tác động **Docker Engine thử nghiệm** bằng các tag có tiền tố `retention-lab-010`, không thao tác xóa registry.

### Bước 1 — Kiểm tra Engine và tên image lab

```bash
docker context show
docker version
docker image ls --filter reference='retention-lab-010:*'
```

Nếu image đã có cùng tên trong Engine dùng chung, **không ghi đè hoặc xóa chúng**; hãy chọn một tiền tố lab riêng. Lưu ý CLI có thể đang trỏ Engine từ xa.

### Bước 2 — Pull một image nền công khai để học

```bash
docker pull alpine:3.21
docker image inspect --format '{{.Id}}' alpine:3.21
```

Yêu cầu registry truy cập được và Docker Engine có quyền pull. Image nền chỉ phục vụ ví dụ, không phải artifact do bạn sở hữu trong registry.

### Bước 3 — Tạo hai tag local cho cùng nội dung

```bash
docker tag alpine:3.21 retention-lab-010:release
docker tag alpine:3.21 retention-lab-010:old
docker image ls --filter reference='retention-lab-010:*'
docker image inspect --format '{{.Id}}' retention-lab-010:release
docker image inspect --format '{{.Id}}' retention-lab-010:old
```

Hai tag lab này thường cùng cho ra **image ID** vì bạn vừa tạo hai tên local cho một image đã có. Việc gắn tag không copy lại toàn bộ blob layer trong local image store.

### Bước 4 — Chỉ bỏ một tag lab

```bash
docker image rm retention-lab-010:old
docker image inspect --format '{{.Id}}' retention-lab-010:release
docker image ls --filter reference='retention-lab-010:*'
```

Tag `:old` không còn xuất hiện ở local image store sau khi bỏ liên kết thành công, nhưng `:release` và `alpine:3.21` có thể vẫn cùng trỏ image nội dung đó.

**Giới hạn của bài lab:** việc `docker image rm` bỏ tag local **không phải bằng chứng về hành vi API xóa tag trên Docker Hub, ECR, ACR hoặc một registry khác**. Các registry có retention/GC và billing semantics riêng.

### Bước 5 — Dọn duy nhất tag lab còn lại

```bash
docker image rm retention-lab-010:release
```

Không cần xóa `alpine:3.21` hoặc chạy `docker system prune`. Nếu image đang được container nào đó sử dụng hoặc lệnh trả lỗi, kiểm tra trước rồi chỉ thực hiện cleanup được phép.

**Quan sát cần ghi lại:** image ID của hai tag trước khi xóa; danh sách tag sau khi bỏ một tag; lý do không thể kết luận dung lượng registry giảm từ bài thực hành local này.

## 12. Thực hành B — Thiết kế một báo cáo retention trước khi xóa thật

**Mục tiêu:** học cách quyết định candidate và protected references mà **không thực thi lệnh xóa**. Giả sử một repository `team/api` có dữ liệu kiểm kê giả lập:

| Tag | Root digest giả định | Ngày push giả định | Mục đích |
| --- | --- | --- | --- |
| `release-1.4.2` | `D4` | 15/11 | Đang chạy production |
| `stable` | `D4` | 16/11 | Alias production |
| `release-1.4.1` | `D3` | 01/11 | Rollback được phê duyệt |
| `staging` | `D5` | 26/11 | Đang kiểm thử |
| `pr-317-a1` | `D1` | 01/10 | PR đã đóng |
| `pr-341-b2` | `D2` | 10/11 | PR đã đóng |
| `pr-399-c3` | `D6` | 28/11 | PR đang mở |

Các giá trị `D1` đến `D6` **không phải digest hợp lệ**, chỉ là ký hiệu để thực hành logic. Giả sử ngày đánh giá là 30/11, chính sách PR đóng quá 14 ngày là ứng viên dọn; release production và rollback phải giữ.

### Bước 1 — Tạo protected set

Từ deploy/release/test/hold inventory, đánh dấu:

- `D4`: production active và tag stable.
- `D3`: bản rollback được phê duyệt.
- `D5`: staging đang kiểm thử.
- `D6`: PR còn mở, cần cho kiểm thử.

Chỉ vì `D3` cũ hơn 14 ngày không khiến nó đủ điều kiện xóa: nó thuộc lớp release rollback, không thuộc lớp PR ephemeral.

### Bước 2 — Tạo candidate set

`D1` và `D2` là **ứng viên** dựa vào tuổi và PR đã đóng, nhưng trước khi xóa cần xác minh:

- Không còn deployment/incident job nào tham chiếu theo digest đó.
- Không có legal hold hoặc bảo lưu ngoại lệ.
- Không còn tag khác trỏ vào cùng digest mà policy yêu cầu giữ.
- Không có image index/referrer/signature/attestation cần bảo toàn không thể tách.
- Có cơ chế khôi phục hoặc chấp nhận mất khả năng pull khi GC hoàn thành.

### Bước 3 — Báo cáo dry-run

```text
Retention plan (DRY RUN ONLY)
Repository: team/api
Policy: PR closed > 14 days, exclude protected digests
Keep: D3, D4, D5, D6
Candidates: D1, D2
Proposed action: review tag/version deletion semantics of registry
Deletion executed: NO
Validation: active/rollback/staging references must remain pullable
```

Trong sản phẩm thực, báo cáo nên có **digest đầy đủ, platform, artifact references, chủ sở hữu, nguồn kiểm kê, ngày giờ, người duyệt và lý do loại trừ**; không dùng một quy tắc ngày tháng duy nhất làm bằng chứng xóa an toàn.

### Bước 4 — Nghiệm thu sau khi có quyền thực hiện

Nếu tổ chức thật sự áp dụng dọn sau phê duyệt, hãy đo:

- Các tag/manifest candidate đã được xử lý theo ngữ nghĩa registry chưa?
- `D3`/`D4`/`D5`/`D6` còn pull được bằng tham chiếu được phê duyệt không?
- Có còn đủ AMD64/ARM64 cho release đa nền tảng không?
- Chữ ký/SBOM/attestation cần giữ có còn truy xuất và xác thực được không?
- Storage giảm **sau khi** GC/retention backend hoàn tất theo lịch không?
- Audit log ghi nhận đúng tác nhân, phạm vi và kết quả không?

## 13. Retention automation trong CI/CD

Một pipeline retention thường tách thành hai công việc: **báo cáo ứng viên** và **xóa sau khi đủ điều kiện**. Đừng cho một job được quyền xóa production chạy ngay mỗi khi push code.

```mermaid
flowchart TD
    SCHED["Lịch kiểm kê định kỳ"] --> INV["Registry inventory + CI/deploy inventory"]
    INV --> POLICY["Áp retention rule theo môi trường"]
    POLICY --> PROTECTED["Loại protected/rollback/legal-hold digests"]
    PROTECTED --> PREVIEW["Dry-run: manifest/index, tag, size, reason"]
    PREVIEW --> APPROVE{"Được phê duyệt?"}
    APPROVE -->|"Không"| KEEP["Giữ nguyên, ghi audit"]
    APPROVE -->|"Có"| DELETE["Delete qua API registry có hỗ trợ"]
    DELETE --> VERIFY["Verify pull by digest và evidence"]
    VERIFY --> GC["Đợi GC/soft-delete và kiểm tra storage"]
    GC --> AUDIT["Lưu báo cáo, số liệu và lỗi"]
```

### 13.1 Policy-as-code minh họa

Đây là **cấu trúc YAML giả định cho thảo luận**, không phải cấu hình dùng được ngay của ECR, ACR, Harbor, GitLab hay bất kỳ sản phẩm nào:

```yaml
policy: example-only
repository: team/api
rules:
  - name: keep-active-and-rollback
    action: protect
    source: deployment-and-release-inventory
  - name: remove-expired-pr-artifacts
    action: candidate
    tag_pattern: "^pr-"
    pr_status: closed
    older_than_days: 14
    exclude_protected_digests: true
  - name: keep-security-evidence
    action: protect-related-artifacts
    include: [sbom, signature, provenance, legal-hold]
execution:
  dry_run: true
  approval_required: true
  grace_period_days: 7
  verify_protected_pulls: true
```

Mục đích của ví dụ là thể hiện các điều kiện cần có. Muốn áp dụng, phải chuyển chúng sang schema/khả năng chính thức của registry và hệ thống triển khai. Một số sản phẩm không hỗ trợ bảo vệ digest hay PR status trực tiếp, khi đó bộ điều phối phải kiểm tra thêm trước khi gọi delete API.

### 13.2 Vấn đề race condition

Giữa lúc tạo báo cáo và lúc xóa, tag `stable` có thể được cập nhật, deployment có thể được rollback hoặc PR có thể mở lại. Vì vậy:

- Xác minh lại **digest và trạng thái protected set** ngay trước xóa.
- Không xóa theo tag mutable nếu chưa kiểm tra nó còn trỏ đúng digest dự kiến.
- Dùng cơ chế concurrency lock/transaction/conditional delete khi registry cho phép.
- Hạn chế quyền xóa và không chạy nhiều retention job tranh nhau trên cùng repository.
- Ghi nhận kết quả xóa từng artifact và xử lý thất bại một phần có chủ đích.

Một pipeline có dry-run từ hôm qua **không được mặc định** xóa tập ứng viên đó hôm nay mà không kiểm tra lại.

### 13.3 Tách quyền quản lý tag và quyền xóa manifest

Nhóm phát hành có thể cần quyền push tag phiên bản, nhưng không nhất thiết có quyền xóa mọi manifest của repository production. Ngược lại, retention automation cần quyền xóa có kiểm soát, không nên giữ token quản trị toàn registry trong CI job không đáng tin.

Áp dụng nguyên tắc quyền tối thiểu, short-lived credentials khi phù hợp, phân tách môi trường và audit mọi thao tác nhạy cảm. Việc quản lý quyền registry là một phần của bảo mật chuỗi cung ứng, không chỉ là vấn đề tối ưu storage.

## 14. Xóa sai có thể ảnh hưởng triển khai như thế nào?

### 14.1 Rollback khi bản cũ không còn trên registry

Giả sử production đang ở version `1.4.2` và cần quay lại `1.4.1`. Nếu policy đã xóa manifest/index của `1.4.1`, node đang có cached layers có thể chạy, nhưng node mới không thể pull, dẫn tới rollback không nhất quán.

Phòng tránh: giữ **index digest đã được phê duyệt** cho mọi rollback version trong cửa sổ hỗ trợ; định kỳ thử pull trên môi trường sạch, không dựa vào cache node cũ.

### 14.2 Chỉ AMD64 còn pull được

Một release đa kiến trúc được bảo vệ bằng một quy tắc chỉ giữ **child manifest AMD64**. Một bước dọn sau đó loại index hoặc manifest ARM64. CI chạy trên AMD64 vẫn thành công, nhưng triển khai sang ARM64 lỗi.

Phòng tránh: inventory và protect index/manifest graph theo tập platform phải hỗ trợ; kiểm tra cả hai platform với `imagetools inspect` và smoke test tương ứng.

### 14.3 Signature không còn khớp artifact

Chữ ký gắn với digest của index `I1`. Sau khi index được tạo lại với manifest con mới, nó có digest `I2`, nhưng pipeline chỉ giữ chữ ký cho `I1`. Việc xác minh `I2` có thể thất bại hoặc không có bằng chứng theo policy.

Phòng tránh: phát hành, ký và lưu chứng cứ theo **artifact thực tế**; tạo lại attestation/chữ ký khi có digest mới, không tự suy diễn bằng tên tag giống nhau.

### 14.4 Xóa tag nhưng hóa đơn không giảm

Nếu các versions chia sẻ phần lớn layers, sau khi xóa một số tag thì logical tag count giảm nhưng physical blob usage ít thay đổi. Nếu registry còn soft-delete/replication, chênh lệch có thể kéo dài.

Phòng tránh: đo storage theo nhà cung cấp, xác nhận GC policy, tập reachable blobs và thời gian cập nhật số liệu. Không xóa thêm các image quan trọng chỉ để ép dashboard giảm tức thời.

## 15. Bảng chẩn đoán sự cố

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Đã xóa tag nhưng storage không giảm | Còn tag chung digest, blob chia sẻ, GC chậm, soft-delete | Xem root digest, manifest graph, lifecycle và metric sau thời gian phù hợp |
| Không pull được theo tag sau dọn | Tag bị gỡ hoặc đổi; registry auth lỗi | Phân biệt 404/401/403, xác minh repo và digest release |
| Tag bị xóa nhưng pull theo digest vẫn thành công | Manifest còn được registry giữ và cho phép truy cập | Không coi đó là cam kết lưu giữ vĩnh viễn; kiểm tra policy |
| Pull theo digest lỗi dù container cũ vẫn chạy | Registry đã mất manifest hoặc quyền pull; host cũ còn cache | Kiểm tra release record, bản sao/backup và phương án phục hồi |
| Nhiều tag biến mất sau thao tác xóa một digest | Các tag cùng trỏ một manifest; delete API có hiệu lực rộng | Điều tra graph, audit và semantics của registry, khôi phục theo khả năng |
| `docker image rm` thành công nhưng tag registry còn | Chỉ xóa ở Engine local/remote Docker context | Dùng giao diện/API registry được cấp quyền nếu cần xóa tag trên registry |
| Retention xóa bản production ít pull | Rule theo last-pull/age không biết active deployment | Bảo vệ digest theo deploy/release inventory |
| Multi-platform image thiếu ARM64 sau cleanup | Xóa child manifest/index hoặc tag bị ghi đè | Kiểm tra index và các child digests, republish đúng artifact đã test |
| Khôi phục tag trùng tên nhưng digest khác | Tag mutable, phát hành lại không khóa digest | Dùng digest được xác minh và release record đáng tin |
| Chữ ký/SBOM báo missing | Evidence bị xóa, referrer không được giữ hoặc digest thay | Xem artifact graph, policy retention và quy trình ký/attest |
| GC báo lỗi hoặc storage không nhất quán | Registry version/backend, concurrent write, thiếu quyền | Tạm ngừng tự động dọn; làm theo quy trình bảo trì/backup của sản phẩm |
| Hóa đơn tăng dù image count giảm | Replicas, snapshots, storage metrics, orphaned blobs hoặc cache | Đối chiếu billable storage theo backend/provider, không chỉ đếm tag |
| Job dọn chọn nhầm repository | Sai namespace, environment, credentials hoặc pattern | Thêm allowlist repo, dry-run, approval và scope token |
| Retention chạy song song làm kết quả bất định | Race khi tag thay đổi hoặc hai jobs xóa chồng | Lock, recheck digest trước delete, audit và idempotent logic |
| Registry không hỗ trợ xóa tag bằng API chuẩn | Sản phẩm yêu cầu xóa digest hoặc API riêng | Kiểm tra tài liệu provider; không suy từ Docker Engine CLI |
| Các node sau deploy không thống nhất phiên bản | Tag được tái sử dụng/ghi đè, pull policy/cache khác | Pin release digest, kiểm tra resolved digest trên từng node |

### 15.1 Quy trình điều tra gọn

Khi thấy một lần dọn registry gây lỗi triển khai:

1. Xác nhận **registry, repository, environment và tài khoản** vừa thao tác.
2. Đối chiếu **tag trước/sau** và root manifest/index digest từ lịch sử/CI release records.
3. Kiểm tra artifact còn truy cập được theo **digest** hay không; phân biệt thiếu quyền và thiếu dữ liệu.
4. Với multi-platform, xem manifest con và các nền tảng được yêu cầu.
5. Kiểm tra deployment đang chạy, rollback set và những node có/không có image cache.
6. Tra audit deletion và chính sách GC/soft-delete; không dọn thêm bằng tay khi chưa hiểu tác động.
7. Thực hiện khôi phục bằng bản sao/artifact đã xác minh khi khả thi, rồi kiểm tra lại pull và chạy trên môi trường sạch.
8. Sửa policy guardrails và thử dry-run trước lần dọn tiếp theo.

## 16. Checklist trước và sau mỗi đợt dọn registry

### Trước khi xóa

- [ ] Đã xác minh đúng registry, repository, môi trường và phạm vi quyền.
- [ ] Có inventory tag, root digest, platform và các artifact liên quan.
- [ ] Có protected set từ active deployments, rollback releases và legal holds.
- [ ] Đã phân biệt thao tác sẽ xóa **tag** hay **manifest/index/version**.
- [ ] Đã kiểm tra tag đồng digest và blob/manifest được chia sẻ.
- [ ] Đã đánh giá OCI referrers, SBOM, provenance, signature và scan evidence.
- [ ] Đã có dry-run, người sở hữu review và phê duyệt thích hợp.
- [ ] Đã có grace period và phương án khôi phục/backup đúng yêu cầu.
- [ ] Đã ngăn race khi tag thay đổi hoặc nhiều job chạy cùng lúc.
- [ ] Đã biết khi nào storage được GC và số đo nào sẽ dùng để nghiệm thu.

### Sau khi xóa

- [ ] Những digest **được bảo vệ** vẫn pull được từ registry.
- [ ] Các release đa nền tảng còn đầy đủ manifest cần thiết.
- [ ] Test tạo container mới và rollback theo phạm vi đã cam kết đạt.
- [ ] Bằng chứng chữ ký/SBOM/provenance cần giữ vẫn xác thực được.
- [ ] Audit ghi được candidate, hành động, tác nhân và kết quả.
- [ ] Không có job nào ghi lại tag đã cố ý dọn theo cách gây nhầm lẫn.
- [ ] Theo dõi GC, physical/billable storage sau thời gian cập nhật thích hợp.
- [ ] Ghi nhận các trường hợp soft-delete, lỗi một phần và điều chỉnh policy.

## 17. Câu hỏi tự kiểm tra

1. **Tag trong registry có chứa nguyên bộ image layers không?** Không. Tag thường tham chiếu manifest/index; các blob/config/layers được định danh theo digest.
2. **Xóa một tag có chắc tiết kiệm dung lượng không?** Không. Manifest/blob có thể còn được tag hoặc image khác tham chiếu, và GC có thể chưa chạy.
3. **Hai tag khác tên có thể trỏ cùng digest không?** Có. Vì vậy số tag không bằng số tập blobs độc lập.
4. **Vì sao xóa một manifest theo digest có thể nguy hiểm hơn chỉ untag?** Nó có thể ảnh hưởng nhiều tag và các tham chiếu phụ thuộc, tùy registry.
5. **`docker image rm` có xóa tag trong registry từ xa không?** Không; nó thao tác trên Docker Engine image store theo context.
6. **Một container đang chạy sau khi xóa tag có chứng minh rollback sẽ thành công không?** Không. Node mới cần pull lại image/manifest phù hợp.
7. **GC là gì?** Cơ chế registry xác định và thu hồi dữ liệu đủ điều kiện không còn được giữ theo graph/chính sách.
8. **Vì sao blob chung không được xóa khi một image cũ bị loại?** Image khác vẫn có thể tham chiếu tới cùng digest blob.
9. **Policy “xóa mọi image quá 30 ngày” sai ở đâu?** Nó có thể xóa bản đang chạy, rollback hoặc legal-hold artifact nếu không có ngoại lệ.
10. **Last-pull time có chắc xác định image còn dùng không?** Không. Node cache, pull policy và dữ liệu log có thể làm nhận định sai.
11. **Nên bảo vệ digest nào trong release đa nền tảng?** Index digest và các manifest/blob cần thiết của các platform yêu cầu, cùng evidence liên quan.
12. **Nếu xóa index AMD64/ARM64 nhưng giữ child manifest AMD64, có thể gặp lỗi gì?** Một tag multi-platform không còn đầy đủ, ARM64 không pull được hoặc tham chiếu root thất bại.
13. **Khi xóa tag, chữ ký và SBOM có tự được giữ/xóa đúng không?** Không thể mặc định; phụ thuộc mô hình artifact/referrers và registry.
14. **Có thể suy ra từ số image trong `docker image ls` rằng registry đang chiếm bao nhiêu bytes không?** Không. Local engine store và registry backend khác nhau.
15. **Tại sao cần dry-run và recheck trước delete?** Để tránh xóa nhầm, xử lý tag đã đổi và các deployment mới được cập nhật trong khoảng chờ.
16. **Immutable tag có đồng nghĩa không thể bị xóa không?** Không nhất thiết. Đó là chính sách chống ghi đè; chính sách chặn xóa là vấn đề riêng.
17. **Retention nên phân loại image PR và production giống nhau không?** Không. Mục đích, thời gian sống, cổng phê duyệt và yêu cầu rollback khác nhau.
18. **Làm sao đánh giá retention thành công?** Không chỉ nhìn số tag giảm; còn phải bảo đảm artifact cần giữ vẫn pull/run được, evidence hợp lệ và storage/billing giảm theo kỳ vọng sau GC.
19. **Một bản image bị phát hiện có lỗ hổng nghiêm trọng có nên xóa ngay khỏi mọi nơi không?** Không mặc định. Cần chặn deploy và xử lý incident; có thể phải lưu artifact cách ly làm bằng chứng.
20. **Vì sao không tự xóa blob trong storage backend?** Có thể phá các manifest/image dùng chung và làm lệch metadata; phải theo quy trình registry hỗ trợ.

**Ghi nhớ:** **Tag chỉ là một lớp tham chiếu trong registry**, không phải bản sao dữ liệu image. Việc xóa tag có thể làm mất tên phiên bản nhưng **không tự bảo đảm xóa manifest hay thu hồi layer storage**. Chính sách lưu giữ an toàn phải được thiết kế dựa trên **digest, graph tham chiếu, active deployments, rollback, multi-platform, SBOM/chữ ký, GC và cơ chế riêng của registry**. Chỉ xóa sau khi có inventory, dry-run, protected set, phê duyệt và kế hoạch kiểm chứng/khôi phục.

