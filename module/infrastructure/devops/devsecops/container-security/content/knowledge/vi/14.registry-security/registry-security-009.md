# Chính sách lưu giữ, xóa và thu gom dữ liệu image

> **Chương:** Bảo vệ registry  
> **Bài học:** Chính sách lưu giữ, xóa và thu gom dữ liệu image  
> **Phạm vi module:** `DEVSECOPS_CONTAINER_SECURITY` — bảo vệ container xuyên suốt từ thiết kế/build image, quét lỗ hổng, tạo SBOM, phân phối qua registry đến triển khai workload. Bài này tập trung vào **vòng đời dữ liệu trong registry**: giữ đủ artifact để xác minh, triển khai và khôi phục; xóa đúng đối tượng khi hết thời hạn; thu gom blob an toàn và có thể kiểm toán.

## 1. Vì sao retention và garbage collection là vấn đề bảo mật?

Registry chứa nhiều hơn vài tag như `latest` hoặc `v1.2.0`: nó lưu manifest, image index đa kiến trúc, cấu hình image, layer, cache và đôi khi cả chữ ký, SBOM, provenance hoặc các OCI artifact khác. Một chính sách chỉ dựa vào “xóa image cũ hơn 30 ngày” có thể gây hai hậu quả trái chiều:

- **Giữ quá nhiều:** image chứa lỗ hổng, secret vô tình lọt vào layer, base image cũ, artifact chưa được kiểm duyệt và token/metadata nhạy cảm tồn tại lâu hơn cần thiết. Dung lượng tăng khiến backup, replication, quét bảo mật và phục hồi chậm hơn; truy cập trái phép có nhiều dữ liệu để khai thác.
- **Xóa quá sớm hoặc xóa sai:** Pod mới không pull được image, node khởi động lại mất cache, rollback thất bại, image theo digest không còn, chữ ký/SBOM không truy xuất được hoặc bằng chứng phục vụ điều tra bị mất. Thao tác xóa manifest có thể khiến nhiều tag cùng tham chiếu một digest bị ảnh hưởng.

**Mục tiêu là quản lý vòng đời có kiểm soát**, không phải chỉ giảm số GB: dữ liệu còn cần sử dụng phải được bảo vệ; dữ liệu hết hạn phải được xóa theo chính sách, có bước đối chiếu và có khả năng chứng minh kết quả.

Sau bài học, người học có thể:

1. Phân biệt tag, digest, manifest, image index, blob và artifact tham chiếu khi đánh giá khả năng xóa.
2. Giải thích khác nhau giữa **bỏ tag**, **xóa manifest** và **garbage collection (GC)** ở backend lưu trữ.
3. Thiết kế chính sách retention theo môi trường, tuổi đời, mức tin cậy, trạng thái triển khai, rollback, bằng chứng và yêu cầu giữ dữ liệu.
4. Thực hiện quy trình inventory → dry-run/preview → phê duyệt → xóa → GC → kiểm chứng → phục hồi.
5. Chạy lab trên registry cô lập; kiểm tra rằng image cần giữ còn pull được và chỉ dữ liệu không thể tới qua tham chiếu hợp lệ mới được thu gom.
6. Kiểm tra quyền xóa, audit, quota, điều kiện đồng bộ/replication và ảnh hưởng lên Kubernetes.

**Điều kiện:** đã biết Docker/OCI image, registry, tag, digest và Docker CLI cơ bản. Lab dùng Docker Engine trên Linux và `curl`; không cần quyền trên registry sản xuất. Mọi phiên bản/tag và thời hạn bên dưới chỉ là **ví dụ đào tạo**, phải điều chỉnh theo nhà cung cấp, SLO, luật và quy trình của tổ chức.

## 2. Registry thực sự lưu những gì?

### 2.1. Tag là tên tham chiếu; digest là định danh nội dung

Một repository như `registry.example.invalid/platform/payments` có thể có các tag `pr-184`, `main-9f83ca1`, `v2.7.3` và `prod`. Tag là nhãn có thể thay đổi nếu registry không bật immutability. Ngược lại, digest dạng `sha256:...` xác định nội dung của một manifest cụ thể theo thuật toán băm.

Ví dụ:

```text
registry.example.invalid/platform/payments:v2.7.3
    └── tag trỏ tới manifest hoặc OCI image index

registry.example.invalid/platform/payments@sha256:abc123...
    └── tham chiếu theo digest của đối tượng manifest/index

Không suy ra:
  "đã xóa tag v2.7.3" == "đã giải phóng mọi layer của v2.7.3"
  "tag prod vẫn tồn tại" == "mọi nền tảng/đối tượng con vẫn đầy đủ"
```

Lệnh triển khai dùng `image@sha256:...` có tính bất biến về nội dung tốt hơn tag có thể ghi đè. Tuy nhiên **digest pinning không ngăn registry xóa manifest**. Registry phải giữ digest đang được workload, release hoặc hệ thống rollback tham chiếu.

### 2.2. Quan hệ manifest, index và blob

Một OCI image manifest thường tham chiếu một configuration blob cùng các layer blob. Một **image index / Docker manifest list** có thể tham chiếu nhiều manifest con cho `linux/amd64`, `linux/arm64` và nền tảng khác. Các blob có thể được **dùng chung** giữa nhiều manifest và tag.

```mermaid
flowchart TD
    T1["tag: v2.7.3"] --> I["OCI index @sha256:I"]
    T2["tag: prod"] --> I
    I --> M1["Manifest amd64 @sha256:M1"]
    I --> M2["Manifest arm64 @sha256:M2"]
    M1 --> C1["Config blob C1"]
    M1 --> L1["Layer L1 (dùng chung)"]
    M2 --> C2["Config blob C2"]
    M2 --> L1
    M2 --> L2["Layer L2"]
    S["SBOM / signature / provenance"] -. "Quan hệ subject/referrer" .-> I
```

**Hàm ý:** Xóa một tag chưa chắc giải phóng byte nào nếu tag khác còn trỏ đến cùng manifest/index. Xóa index mà không xem manifest con có thể làm hỏng khả năng pull đa kiến trúc. Xóa layer dùng chung một cách thủ công có thể phá hỏng các image vẫn còn hợp lệ.

Một số registry hỗ trợ **OCI referrers** cho chữ ký, SBOM, vulnerability report, provenance và artifact khác gắn với digest của image. Cách lưu, truy vấn và dọn các đối tượng này phụ thuộc registry. Không giả định rằng xóa image sẽ tự dọn đúng mọi referrer, hoặc rằng một referrer vẫn tìm thấy được sau khi subject đã bị xóa.

### 2.3. Khái niệm dùng trong chính sách

| Khái niệm | Ví dụ | Ý nghĩa với retention |
| --- | --- | --- |
| Repository | `team/orders-api` | Phạm vi phân quyền, quota và chính sách |
| Tag | `pr-184`, `v2.7.3` | Tên có thể đổi; một digest có thể có nhiều tag |
| Manifest digest | `sha256:…` | Định danh nội dung cần giữ khi deployment hoặc artifact tham chiếu |
| Image index | Manifest đa nền tảng | Cần giữ quan hệ với toàn bộ child manifests |
| Blob | Config/layer | Chỉ thu gom khi **không còn reachable** từ nội dung được giữ, theo cơ chế nhà cung cấp |
| OCI referrer | SBOM, chữ ký, provenance | Có thể phụ thuộc subject digest; cần policy giữ/xóa phối hợp |
| Image cache / registry build cache | Cache manifest, cache layer | Có vòng đời riêng; có thể chứa dữ liệu không mong muốn |
| Soft delete/tombstone | Dấu xóa logic | Không đồng nghĩa đã giải phóng byte hoặc đã hết trong backup |
| GC / storage reclamation | Quét và xóa blob không còn tham chiếu | Có thể chạy nền, theo lịch, hoặc cần thủ tục riêng |

## 3. Phân biệt bỏ tag, xóa manifest và thu gom dữ liệu

| Thao tác | Tác động logic | Tác động dung lượng | Cần đặc biệt chú ý |
| --- | --- | --- | --- |
| **Xóa tag / unlink tag** | Bỏ tên tham chiếu tới manifest/index | Thường chưa thu hồi blob ngay | Tag khác hoặc digest trực tiếp vẫn có thể tham chiếu cùng object |
| **Xóa manifest theo digest** | Loại đối tượng manifest/index khỏi registry theo semantics của sản phẩm | Blob có thể vẫn còn trong backend | Có thể ảnh hưởng **mọi tag cùng digest**, index con và referrers |
| **Hết hạn theo retention policy** | Bộ điều khiển chọn artifact/tag đủ điều kiện và thực hiện xóa theo logic sản phẩm | Không nhất thiết thu hồi storage tức thì | Phải hiểu biểu thức AND/OR, các ngoại lệ và thứ tự ưu tiên |
| **Garbage collection** | Xác định và thu gom dữ liệu không còn được giữ | Giải phóng storage vật lý sau các điều kiện cần thiết | Rủi ro race nếu có push/upload/xóa đồng thời |
| **Xóa bản sao/backup** | Xóa dữ liệu khỏi vùng sao lưu hoặc replication | Phụ thuộc vòng đời backup/replica | Cần tuân thủ giữ bằng chứng, thời hạn backup và yêu cầu pháp lý |

**Điểm cốt lõi:** “manifest đã xóa”, “image không pull được”, “dung lượng đã giảm” và “đã xóa mọi bản sao của secret từng nằm trong layer” là **bốn nhận định khác nhau**. Có thể xảy ra việc API trả 404 nhưng blob chưa GC, replica vẫn có dữ liệu, snapshot object storage vẫn lưu, hoặc node Kubernetes còn image cache.

Nhiều **managed registries** quản lý cleanup backend nội bộ; người dùng chỉ cấu hình lifecycle policy và theo dõi kết quả. Ngược lại, **Docker Distribution tự vận hành** có thể yêu cầu bật quyền delete và GC riêng. Không chạy lệnh GC của Distribution trên storage của Harbor, ECR, ACR, Artifact Registry hoặc một sản phẩm khác khi chưa có tài liệu vận hành phù hợp.

## 4. Mô hình đe dọa: vì sao xóa image cần phân quyền và kiểm chứng?

Một danh sách rủi ro thường gặp:

| Tình huống | Đường dẫn rủi ro | Hậu quả |
| --- | --- | --- |
| CI PR được quyền xóa | Token của job có `delete` trên repository phát hành | Phá hoại image production, gián đoạn deploy/rollback |
| Retention quá rộng | Regex/prefix nhầm, quên ngoại lệ `release` | Xóa image còn được triển khai hoặc đang chờ phát hành |
| Xóa manifest chia sẻ | Hai tag cùng một digest; thao tác xóa bằng digest | Nhiều tag mất khả năng pull |
| GC chạy khi push | Mark/sweep quan sát trạng thái trung gian | Blob mới upload bị xem là mồ côi và xóa sai, tùy implementation |
| Registry object store chia sẻ | Dọn trực tiếp key/blob từ backend thay vì API registry | Phá quan hệ tham chiếu, khó phục hồi |
| Artifact signing/SBOM bị dọn | Cleanup không xét subject/referrers và retention bằng chứng | Gián đoạn xác minh chuỗi cung ứng và điều tra |
| Backup chưa bao phủ | Xóa object duy nhất, bản sao không có hoặc bị lỗi | Không thể phục hồi image digest cần thiết |
| Image có secret trong layer | Chỉ xóa tag, không kiểm tra replica, cache, backup | Secret tiếp tục tồn tại ở nơi khác |

Quyền **delete manifest/tag**, **sửa policy retention**, **chạy GC**, **xóa backup** và **quản lý repository** cần tách khỏi quyền push/pull thông thường. Đặc biệt, job build chạy mã chưa tin cậy không được tự động nhận credential cho phép xóa hoặc đổi chính sách registry.

## 5. Thiết kế chính sách lưu giữ dựa trên nguồn gốc và nhu cầu vận hành

### 5.1. Hỏi “ai còn dùng image?” trước khi hỏi “bao nhiêu ngày?”

Thông tin cần thu thập cho mỗi digest:

1. **Nguồn tạo:** CI run, commit, branch/tag Git, build definition, base image, thời điểm push.
2. **Độ tin cậy:** build thử PR, nhánh phát triển, staging, bản release được phê duyệt, image bên thứ ba.
3. **Trạng thái sử dụng:** Kubernetes Deployment/StatefulSet/DaemonSet/Job/CronJob, chart/manifest GitOps, release đã phát hành, cluster/region khác, air-gapped mirror.
4. **Nhu cầu khôi phục:** phiên bản đang chạy, N phiên bản rollback, mục tiêu RTO/RPO, bản golden image.
5. **Bằng chứng và chính sách:** image được ký, SBOM, provenance, kết quả scan, legal hold, incident hold, yêu cầu audit hoặc lưu trữ có thời hạn.
6. **Khả năng thay thế:** có thể tái tạo chính xác theo digest và dependency không? Có bản sao được kiểm chứng không? “Có source code” **không đồng nghĩa** có thể dựng lại đúng image cũ.
7. **Quan hệ dữ liệu:** các tag trỏ cùng digest, image index và child manifests, OCI referrers, cache manifest, nội dung dùng chung.

Dữ liệu “last pulled” hữu ích nếu registry ghi nhận đáng tin cậy, nhưng **không phải nguồn duy nhất để quyết định xóa**: workload có thể chạy lâu mà không pull lại; cluster ở mạng tách biệt có thể dùng bản mirror; node vẫn đang cache image cho đến khi bị thay thế.

### 5.2. Ma trận retention ví dụ

| Phân loại artifact | Chính sách minh họa | Điều kiện bảo vệ bổ sung |
| --- | --- | --- |
| PR / preview image | Giữ 7–14 ngày sau khi PR đóng; tối đa một số lượng bản mới | Nếu đang dùng trong môi trường test chạy dài, phải đăng ký ngoại lệ có TTL |
| Feature branch | Giữ 30 ngày và ít nhất 5 build gần nhất mỗi nhánh đang hoạt động | Không áp dụng nếu digest đã được thăng hạng làm release |
| Nhánh `main` / tích hợp | Giữ 90 ngày hoặc 30 bản gần nhất | Tránh xóa digest đang được staging và quá trình điều tra sử dụng |
| Staging | Giữ các bản đang chạy và 5–10 bản rollback | Giữ ít nhất qua chu kỳ kiểm thử và rollout |
| Production / release | Giữ bản đang triển khai, bản rollback đã phê duyệt, và lịch sử theo quy định | Digest ký và bằng chứng liên quan phải còn được truy xuất đến khi hết hạn |
| SBOM, provenance, chữ ký | Giữ tương ứng với artifact và yêu cầu audit | Một số bằng chứng cần giữ độc lập sau khi image bị xóa |
| Image thuộc sự cố, legal hold | Không tự xóa khi chưa có quyết định giải tỏa | Giới hạn người sửa trạng thái hold; lưu chứng cứ bất biến nếu cần |
| Cache build | TTL và quota riêng, ngắn hơn bản release | Không làm hỏng build reproducibility hoặc lộ secret từ cache |

Các mốc ngày và số lượng ở đây chỉ là **đầu vào thảo luận**. Chính sách thực tế phải dựa trên nhịp phát hành, dung lượng, quy định lưu trữ, thời gian rollback và khả năng phục hồi.

### 5.3. Quy tắc “giữ nếu còn một lý do hợp lệ”

Một cách diễn đạt an toàn cho review:

```text
KEEP(digest) = đang triển khai ở bất kỳ cluster/region nào
            OR nằm trong danh sách rollback được phê duyệt
            OR thuộc release/tag bất biến cần giữ
            OR thuộc retention window chưa hết
            OR nằm trong N bản gần nhất cần bảo vệ
            OR được tham chiếu bởi artifact được giữ theo policy
            OR có legal hold / security hold / audit hold
            OR phụ thuộc cần thiết của OCI index còn được giữ

ELIGIBLE_FOR_DELETE(digest) =
    NOT KEEP(digest)
    AND đã hết grace period
    AND đã đối chiếu mọi tag/referrer/cluster/replica liên quan
    AND bản preview/approval phù hợp được ghi nhận
```

Đây là **logic thiết kế**, không phải ngôn ngữ policy của một registry cụ thể. Một số sản phẩm áp dụng điều kiện khác nhau (chọn tag theo thời gian push, số lượng, tên, retention rule, priority). Phải kiểm chứng semantics thực tế bằng preview trước khi áp dụng.

**Lưu ý về thời gian:** `pushedAt`, `lastUpdatedAt`, thời điểm gán tag, thời điểm manifest được tạo và `lastPulledAt` có thể khác nhau. Nếu tag `prod` được đẩy lại hôm nay để trỏ tới digest tạo từ sáu tháng trước, retention theo tuổi tag và theo tuổi manifest có thể cho kết quả khác. Chính sách phải ghi rõ “tuổi của đối tượng nào”.

## 6. Xác định tập image đang được sử dụng trong Kubernetes và pipeline

Xem các image khai báo trong Pod templates của các workload phổ biến, bằng thao tác **chỉ đọc**:

```bash
# Thực hiện với kubeconfig có quyền list phù hợp, theo từng cluster/context.
kubectl get deployments,statefulsets,daemonsets -A \
  -o custom-columns='NAMESPACE:.metadata.namespace,KIND:.kind,NAME:.metadata.name,IMAGES:.spec.template.spec.containers[*].image'

kubectl get cronjobs -A \
  -o custom-columns='NAMESPACE:.metadata.namespace,NAME:.metadata.name,IMAGES:.spec.jobTemplate.spec.template.spec.containers[*].image'

kubectl get pods -A \
  -o custom-columns='NAMESPACE:.metadata.namespace,NAME:.metadata.name,IMAGES:.spec.containers[*].image'
```

Đây là dữ liệu **khởi đầu**, chưa đầy đủ: cần xem cả `initContainers`, `ephemeralContainers`, Job đang hoạt động hoặc đã lên lịch, GitOps desired state, chart phiên bản rollback, image dùng bởi hệ thống khác và các cluster/region chưa truy vấn. Các trường `image` có thể là tag; muốn biết digest thực tế cần đối chiếu image ID/status và registry, không giả định tag hiện tại vẫn trỏ tới digest được pull trước đây.

Ví dụ kiểm tra runtime digest của Pod đã chạy:

```bash
kubectl -n "$NS" get pod "$POD" \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.imageID}{"\n"}{end}'
```

Giá trị `imageID` phản ánh cách container runtime báo nội dung đã dùng; cần chuẩn hóa để so khớp digest của manifest/index đúng loại. Với image đa kiến trúc, digest index do manifest triển khai trỏ tới có thể **khác** digest manifest theo nền tảng mà runtime báo.

**Hồ sơ usage hoàn chỉnh** nên đối chiếu registry với: build metadata, Git releases, inventory từ nhiều cluster, deployment controller, lịch sử rollout, môi trường disaster recovery, mirror và artifact security đang gắn subject digest.

## 7. Bảo vệ tag, digest và bằng chứng chuỗi cung ứng

### 7.1. Immutable tag cho bản phát hành

Tag `v2.7.3` hoặc `release-2026-12` nên được bảo vệ khỏi việc ghi đè tùy chính sách. Một tag mutable kiểu `latest` hoặc `main` hữu ích cho thử nghiệm nhưng không đủ xác nhận nội dung cụ thể đã được triển khai.

**Mẫu luồng phát hành:**

1. CI build image, quét CVE và secret, tạo SBOM/provenance, ký theo policy.
2. Ghi digest thực tế và commit/CI run ID vào release record.
3. Promote image đã kiểm định bằng digest, không dựng một image “tưởng là giống” mà không kiểm tra.
4. Gắn tag release bất biến nếu registry hỗ trợ; deployment pin digest.
5. Đưa digest vào tập protected cho đến hết thời gian rollout, rollback và audit.

**Không dùng danh sách tag làm nguồn duy nhất của tập protected.** Trong một số hệ thống release record và workload pin digest, còn tag đã bị thay đổi hoặc không tồn tại.

### 7.2. SBOM, chữ ký và provenance cũng có vòng đời

Một OCI artifact có thể ký hoặc chứng thực subject digest. Nếu xóa subject:

- Workload không thể pull subject để kiểm tra, kể cả chữ ký vẫn còn.
- Một số công cụ không truy xuất được referrer khi thiếu subject, hoặc registry có cách quản lý khác nhau.
- Dữ liệu audit có thể phải được giữ bên ngoài registry theo quy định.

Thiết kế policy phải trả lời: **giữ referrer cùng subject bao lâu**, **giữ bản sao bằng chứng ở đâu khi subject hết hạn**, **xóa orphan referrer sau grace period nào**, và **ai xác nhận dữ liệu không thuộc legal hold**. Tránh quét toàn bộ “untagged manifest” và xóa ngay: child manifests của index, referrers và cache có thể không mang tag nhưng vẫn cần thiết.

## 8. Thu gom dữ liệu: thuật toán và điều kiện an toàn

### 8.1. Hiểu mark-and-sweep ở mức khái niệm

Một cơ chế GC kiểu mark-and-sweep thường có hai pha:

1. **Mark:** bắt đầu từ đối tượng được giữ (manifest/index hoặc các reference hợp lệ), duyệt đồ thị liên kết đến child manifest, config và layer để đánh dấu reachable.
2. **Sweep:** xác định các blob không còn reachable và đủ điều kiện, rồi xóa khỏi backend theo semantics implementation.

```mermaid
flowchart LR
    A["Tập tham chiếu cần giữ"] --> B["Mark: đi theo mọi tham chiếu"]
    B --> C["Reachable manifests / configs / layers"]
    D["Tập blob backend"] --> E["So sánh tập reachable"]
    C --> E
    E --> F["Blob còn được tham chiếu: GIỮ"]
    E --> G["Blob mồ côi đủ điều kiện: XÓA"]
    G --> H["Kiểm chứng + audit + reclaimed bytes"]
```

**Cùng một blob có thể phục vụ nhiều image.** Nếu còn ít nhất một manifest hợp lệ cần blob đó thì không được xóa blob chỉ vì một image cũ vừa hết hạn. Registry tự vận hành có thể có cơ chế liên kết cross-repository và metadata riêng; không tự xóa file/đối tượng bằng thao tác `rm`, lệnh object-storage delete hoặc dựa vào tên file.

### 8.2. Rủi ro race khi GC chạy đồng thời với push

Giả sử client đã upload các layer nhưng chưa commit manifest, GC nhìn thấy blob chưa được manifest tham chiếu và coi chúng là mồ côi. Nếu GC xóa blob trước khi manifest được commit, push có thể thất bại hoặc image bị thiếu nội dung. Mức độ rủi ro phụ thuộc giải pháp và phiên bản registry.

Với **Docker Distribution tự quản** sử dụng GC offline, trình tự an toàn là tạm dừng tác vụ ghi hoặc đưa registry vào chế độ chỉ đọc theo hướng dẫn phiên bản đang chạy, chờ upload đang diễn ra kết thúc, sau đó chạy GC và xác minh trước khi mở ghi lại.

Với Harbor hoặc managed registry, dùng cơ chế **GC được sản phẩm hỗ trợ**, lịch chạy, queue và khả năng đồng bộ riêng; không tự áp đặt cách stop registry theo ví dụ Distribution.

### 8.3. Garbage collection và object storage

Đối với backend S3/GCS/Azure Blob hoặc storage phân tán:

- Metadata registry, object version, replication, lifecycle policy của bucket và backup có thể tạo các mốc giải phóng dung lượng khác nhau.
- Xóa logic qua API registry **không bảo đảm** object version hoặc snapshot đã bị xóa.
- Eventual consistency, lag replication hoặc controller đang retry có thể khiến kết quả đo storage lệch theo thời gian.
- Quy tắc lifecycle của bucket không nên tự xóa blob trực tiếp dựa trên tuổi object nếu registry còn tham chiếu nó.

Mục tiêu đo phù hợp là **dữ liệu không còn reachable sau thời hạn kiểm chứng và dung lượng vật lý giảm theo semantics hệ thống**, không phải “ngay sau DELETE tất cả GB biến mất”.

## 9. Quy trình vận hành an toàn (SOP) cho retention, deletion và GC

### Giai đoạn 1 — Inventory và lập danh sách ứng viên

Thu thập ít nhất các trường: registry/repository, tag, manifest digest, media type, thời điểm push/update, kích thước logic, chủ sở hữu, nguồn CI, trạng thái scan, chữ ký/SBOM/provenance, deployment hiện tại, rollback, replica, legal hold và lý do dự kiến xóa.

**Đừng lập danh sách chỉ bằng regex tên tag.** Ví dụ `pr-123` có thể đã được promote sang `v2.7.3`; hai tag cùng digest không được tính như hai image độc lập cho mục đích thu gom storage.

### Giai đoạn 2 — Preview / dry-run và xác thực

Chạy chức năng **preview** của registry nếu có, hoặc tự tính danh sách ứng viên rồi so chéo với deployment/release inventory. Lưu báo cáo chứa digest, những tag liên quan, lý do, số bytes **ước tính**, chính sách và ngày hiệu lực; không đưa secret vào báo cáo.

Đặt các invariant:

- Không digest nào trong trạng thái deployed, rollback hoặc hold được đưa vào danh sách xóa.
- Không xóa index mà child manifest còn phục vụ một artifact được bảo vệ; không xóa child manifest khi index vẫn cần nó.
- Mọi tag trỏ tới một digest bị xóa đã được chủ sở hữu chấp thuận, hoặc dùng thao tác unlink tag nếu phù hợp.
- Không xóa referrer cần giữ cùng artifact, và không coi untagged đồng nghĩa với unused.
- Có bản sao/khả năng phục hồi **đã được kiểm chứng** cho image được phép phục hồi, không chỉ lời hứa rằng “backup có”.
- Có kế hoạch dừng, theo dõi và rollback/restore theo giới hạn sản phẩm.

### Giai đoạn 3 — Grace period và phê duyệt

Dùng thời gian chờ để cluster/owner phát hiện và phản hồi. Ví dụ: sau khi hết retention, giữ thêm 7 ngày ở trạng thái “candidate” trước khi xóa; thông báo danh sách cho chủ sở hữu, quản trị registry, vận hành cluster và nhóm bảo mật. Không thay thế yêu cầu pháp lý bằng mốc grace mặc định.

Đối với bản phát hành, image thuộc điều tra hoặc hệ thống quan trọng, có thể cần người phê duyệt thứ hai và bản ghi change/ticket. Mỗi phê duyệt gắn với **digest và tập tag cụ thể**, tránh trường hợp tag được retarget giữa lúc preview và delete (TOCTOU).

### Giai đoạn 4 — Xóa theo API/cơ chế hỗ trợ

- Dùng API quản trị hoặc registry UI được hỗ trợ để unlink tag/delete manifest/expire artifact.
- Trước khi xóa, xác minh digest và các reference **lại một lần**; nếu có thay đổi kể từ preview, hủy/đánh giá lại.
- Giới hạn tốc độ và làm theo từng đợt nhỏ; giữ audit của ai/điều gì/khi nào/lý do.
- Không chạy câu lệnh xóa trên endpoint mặc định, wildcard hoặc toàn registry.
- Với môi trường đa vùng/replication, hiểu rõ xóa được nhân bản hay không và có thể tạo lại tag cũ do lag hay không.

### Giai đoạn 5 — Thu gom storage

Chỉ thực hiện nếu sản phẩm yêu cầu và có hỗ trợ. Với registry cần GC offline, dừng hoạt động ghi, đợi tác vụ đang chạy và thực hiện dry-run trên cùng backend, sau đó GC theo runbook được thử nghiệm. Theo dõi thời gian chạy, hiệu năng, error, số blob dự kiến xóa và dung lượng reclaimed.

### Giai đoạn 6 — Kiểm chứng và đóng thay đổi

- Pull theo **digest** một số image đại diện đang triển khai, một bản rollback và image đa kiến trúc cần giữ.
- Kiểm tra pull/resolve manifest, index, chữ ký, SBOM, provenance theo policy.
- Xác minh image dự kiến xóa không còn truy cập được theo cơ chế của registry, sau khi accounting replication/TTL.
- Đối chiếu số bản ghi xóa, lỗi API, số blob reclaimed thực tế so với dự kiến.
- Nếu phát hiện ảnh hưởng, dừng các đợt kế tiếp, khôi phục từ bản sao đáng tin và điều tra nguyên nhân.

## 10. Thực hành A — Lập quyết định retention từ một inventory mô phỏng

**Mục tiêu:** diễn tập duyệt danh sách trước khi đụng vào registry. Bảng giả định sau dùng policy: PR giữ 14 ngày; `main` giữ 90 ngày hoặc 20 build gần nhất; bản đang chạy, rollback và legal hold luôn được bảo vệ; image index phải giữ đầy đủ manifest con.

| ID | Tag / Digest rút gọn | Tuổi | Tình trạng | Quyết định đề xuất |
| --- | --- | --- | --- | --- |
| A | `pr-101@sha256:A` | 30 ngày | PR đóng, không còn người dùng, không hold | Ứng viên xóa sau grace và preview |
| B | `main-c42@sha256:B` | 120 ngày | Thuộc 20 build gần nhất | **Giữ** theo điều kiện số lượng |
| C | `v2.7.3@sha256:C` | 210 ngày | Production đang chạy và dùng làm rollback | **Giữ** bất kể tuổi |
| D | `test-old@sha256:D` | 200 ngày | Có legal hold đang điều tra | **Giữ** đến khi giải tỏa |
| E | `pr-109@sha256:C` | 45 ngày | Cùng digest với release C | Chỉ cân nhắc gỡ tag PR; **không xóa manifest C** |
| F | Manifest `arm64@sha256:F` | 210 ngày | Child của index C, không có tag riêng | **Giữ** vì index C cần |
| G | SBOM `sha256:G` | 210 ngày | Referrer của release C | **Giữ** theo chính sách evidence |
| H | `pr-110@sha256:H` | 20 ngày | PR đóng, không có reference, đã qua grace | Ứng viên xóa nếu xác thực lại không dùng |

**Bài tập:** giả sử A và H có cùng layer nền với C. Sau khi xóa manifest A/H, có được xóa blob layer đó không? **Không**, vì C vẫn tham chiếu. Ngược lại, một layer riêng chỉ còn dùng bởi A/H có thể được thu gom khi GC xác nhận không còn reference.

**Câu hỏi review:** Nếu E bị xóa qua thao tác “delete manifest by digest”, điều gì xảy ra? **Nguy cơ xóa cả C**, do E và C chỉ là hai tag trỏ cùng digest. Cần dùng thao tác xóa tag được sản phẩm hỗ trợ, hoặc giữ nguyên nếu không có cách unlink an toàn.

## 11. Thực hành B — Xóa manifest và GC trên registry Docker Distribution cô lập

Lab minh họa quan hệ giữa **delete logic** và **reclaim storage**. Chỉ sử dụng một Docker Engine trên **máy/VM thử nghiệm**, không chạy lệnh này trên registry thật. Các lệnh giả định có Docker CLI, `curl` và shell Bash trên Linux, có quyền chạy Docker Engine, mạng có thể pull image public. Không dùng hostname registry chung của đội.

### 11.1. Tạo registry riêng với volume riêng

```bash
LAB_REGISTRY=registry-retention-lab
LAB_VOLUME=registry-retention-lab-data
LAB_API=http://127.0.0.1:5005
LAB_REPO=demo/image

docker volume create "$LAB_VOLUME"

docker run -d \
  --name "$LAB_REGISTRY" \
  -p 127.0.0.1:5005:5000 \
  -e REGISTRY_STORAGE_DELETE_ENABLED=true \
  -v "$LAB_VOLUME":/var/lib/registry \
  registry:2

curl -fsS "$LAB_API/v2/"
```

**Giới hạn:** image `registry:2` đại diện cho Docker Distribution v2 truyền thống; cờ GC ở lab áp dụng cho phiên bản này, không áp dụng cho mọi registry. Trên một số máy dùng Docker Desktop hoặc có proxy/daemon remote, địa chỉ `127.0.0.1` có thể cần điều chỉnh nhưng phải giữ giới hạn tới lab riêng. Production nên pin digest của image registry sau khi kiểm định.

### 11.2. Push hai image khác nội dung

```bash
docker pull alpine:3.20
docker pull alpine:3.21

docker tag alpine:3.20 127.0.0.1:5005/demo/image:old
docker tag alpine:3.21 127.0.0.1:5005/demo/image:keep

docker push 127.0.0.1:5005/demo/image:old
docker push 127.0.0.1:5005/demo/image:keep

curl -fsS "$LAB_API/v2/$LAB_REPO/tags/list"
```

**Kỳ vọng:** API liệt kê `old` và `keep`. Hai tag này phải trỏ tới **hai digest khác nhau** để việc xóa chỉ tác động image `old`. Không suy đoán từ tên tag: kiểm chứng ở bước sau.

### 11.3. Lấy digest qua API HEAD với Accept phù hợp

Registry có thể trả manifest dạng Docker schema 2, OCI manifest hoặc OCI index. Header `Accept` giúp chọn media type mong muốn, tránh trường hợp digest nhận được không đúng manifest cần xóa.

```bash
ACCEPT='application/vnd.oci.image.index.v1+json, application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.list.v2+json, application/vnd.docker.distribution.manifest.v2+json'

OLD_DIGEST="$(curl -fsSI -H "Accept: $ACCEPT" \
  "$LAB_API/v2/$LAB_REPO/manifests/old" |
  tr -d '\r' |
  awk -F': ' 'tolower($1)=="docker-content-digest" {print $2}')"

KEEP_DIGEST="$(curl -fsSI -H "Accept: $ACCEPT" \
  "$LAB_API/v2/$LAB_REPO/manifests/keep" |
  tr -d '\r' |
  awk -F': ' 'tolower($1)=="docker-content-digest" {print $2}')"

printf 'OLD_DIGEST=%s\nKEEP_DIGEST=%s\n' "$OLD_DIGEST" "$KEEP_DIGEST"

test -n "$OLD_DIGEST"
test -n "$KEEP_DIGEST"
test "$OLD_DIGEST" != "$KEEP_DIGEST"
```

Nếu bất kỳ `test` nào thất bại, **dừng lab trước khi DELETE**. Với image index đa kiến trúc, kiểm tra thêm index và các child manifests; bài lab này chỉ minh họa thao tác xóa một manifest độc lập.

### 11.4. Xóa manifest cũ bằng digest và quan sát

Chỉ khi đã xác nhận endpoint lab `127.0.0.1:5005`, repository `demo/image`, digest khác nhau và không có workload khác sử dụng:

```bash
test "$LAB_API" = "http://127.0.0.1:5005"
test "$LAB_REPO" = "demo/image"
test -n "$OLD_DIGEST"
test "$OLD_DIGEST" != "$KEEP_DIGEST"

curl -i -X DELETE \
  "$LAB_API/v2/$LAB_REPO/manifests/$OLD_DIGEST"

# Image cần giữ vẫn phải còn truy xuất được.
curl -fsSI -H "Accept: $ACCEPT" \
  "$LAB_API/v2/$LAB_REPO/manifests/$KEEP_DIGEST"
```

Ở Docker Distribution v2 đã bật delete, yêu cầu hợp lệ thường trả trạng thái HTTP `202 Accepted`. Cần xem **trạng thái thực tế** thay vì coi việc gọi `curl` thành công là chắc chắn xóa được. Với các registry khác, xóa theo tag hay digest có thể yêu cầu API quyền quản trị riêng.

Sau DELETE, image cũ có thể không còn pull được, nhưng nhiều blob vẫn còn trong volume. Đó là hành vi bình thường trước GC. Không tự xóa file trong Docker volume.

### 11.5. Chạy dry-run GC khi registry đã dừng

Bài lab dùng cách **offline** để tránh push song song. Không có job nào khác sử dụng registry lab này.

```bash
docker stop "$LAB_REGISTRY"

docker run --rm \
  --entrypoint /bin/registry \
  -v "$LAB_VOLUME":/var/lib/registry \
  registry:2 \
  garbage-collect --dry-run /etc/docker/registry/config.yml
```

Đọc danh sách blob dự kiến thu gom trong output. Nếu output chỉ ra object của `keep`, hoặc không chắc các reference đã được bảo vệ, **không chạy bước xóa thật**; điều tra và khôi phục/trình bày nguyên nhân trước.

Sau khi kiểm tra dry-run và đảm bảo **đây là volume lab riêng**, chạy GC:

```bash
docker run --rm \
  --entrypoint /bin/registry \
  -v "$LAB_VOLUME":/var/lib/registry \
  registry:2 \
  garbage-collect /etc/docker/registry/config.yml

docker start "$LAB_REGISTRY"

curl -fsS "$LAB_API/v2/"
docker pull 127.0.0.1:5005/demo/image:keep
```

**Điều cần quan sát:**

- Trước GC, DELETE manifest không đồng nghĩa đã giải phóng layer.
- Sau GC, những blob không reachable mới có thể bị thu gom. Kích thước giải phóng không bằng tổng kích thước image nếu các layer được chia sẻ.
- Image `keep` vẫn phải pull được; nếu không, coi lab **FAILED**, giữ nguyên dữ liệu lab để phân tích.
- Nếu `old` vẫn hiện trong tag-list do cơ chế lưu metadata/reference cụ thể, không dùng danh sách tag đơn lẻ để kết luận dung lượng hoặc khả năng pull; xác thực HEAD/GET thực tế và log.
- Có thể so sánh mức dùng disk của volume trước/sau bằng công cụ container phù hợp, nhưng số bytes trên backend còn phụ thuộc filesystem và metadata.

### 11.6. Dọn lab sau khi đã xác minh

Chỉ dọn registry và volume có tên **chính xác** như trong lab, sau khi chắc chắn không dùng cho mục đích nào khác:

```bash
test "$LAB_REGISTRY" = "registry-retention-lab"
test "$LAB_VOLUME" = "registry-retention-lab-data"

docker rm -f "$LAB_REGISTRY"
docker volume rm "$LAB_VOLUME"
```

Không dùng `docker system prune -a --volumes` để dọn lab; lệnh đó có thể ảnh hưởng image/volume của ứng dụng khác trên máy. Không chạy lab trên host đang chứa môi trường sản xuất hoặc runner chia sẻ.

## 12. Ví dụ chính sách managed registry: Amazon ECR

Một lifecycle policy đơn giản trên **Amazon ECR private repository** có thể hết hạn các image **untagged** được push cách đây hơn 30 ngày. Đây là ví dụ JSON của quy tắc lifecycle, **không phải chỉ thị áp dụng ngay lên repository thật**:

```json
{
  "rules": [
    {
      "rulePriority": 1,
      "description": "Expire untagged images older than 30 days (lab example)",
      "selection": {
        "tagStatus": "untagged",
        "countType": "sinceImagePushed",
        "countUnit": "days",
        "countNumber": 30
      },
      "action": {
        "type": "expire"
      }
    }
  ]
}
```

**Giải nghĩa:** ECR chọn image không có tag theo thời gian push, hết hạn những đối tượng được đánh giá phù hợp. Rule này **không tự chứng minh** untagged image không còn được workload sử dụng: Kubernetes có thể pin digest, artifact khác có thể tham chiếu digest, bản phát hành có thể có vai trò rollback dù tag bị gỡ. Chính sách thực tế phải bổ sung lớp kiểm chứng và bảo vệ ngoài tag nếu cần.

Quy trình trước khi bật:

1. Làm inventory theo repository; so sánh với digest của các cluster, hệ thống release, SBOM/signature và ngoại lệ.
2. Dùng **lifecycle policy preview** hoặc tính năng tương đương do ECR cung cấp; ghi lại image được chọn và lý do.
3. Kiểm chứng quyền sửa policy và quyền xóa chỉ dành cho vai trò quản trị được phê duyệt, tách khỏi CI build.
4. Theo dõi event/audit, số image bị expire và khả năng pull lại digest đang được giữ.
5. Hiểu ECR tự quản backend reclamation; **không chạy Distribution garbage-collect** trên ECR.

Harbor, Azure Container Registry, Google Artifact Registry, GitHub Container Registry và các registry khác có **API, retention semantics và GC riêng**. Khi áp dụng, cần đọc tài liệu đúng sản phẩm/phiên bản và thử trên repository không quan trọng trước.

## 13. Bảo mật quyền xóa và thay đổi policy

Quyền registry thường có nhiều mức:

| Vai trò | Quyền nên có | Không nên mặc định có |
| --- | --- | --- |
| Workload runtime | Pull image cần chạy | Delete, sửa retention, quản trị registry |
| CI build từ PR | Push vào repository thử nghiệm khi cần, token ngắn hạn | Delete/push vào release hoặc sửa tag bất biến |
| CI release | Push/promote artifact phát hành đã duyệt | Quản lý retention/GC toàn registry |
| Registry operator | Thiết lập policy, preview, điều phối GC theo quy trình | Dùng token quyền cao trong job build chưa tin cậy |
| Security/compliance | Audit, đặt/giải tỏa hold theo phân quyền | Xóa thủ công không ghi lý do và bằng chứng |
| Backup/DR operator | Backup và restore theo quy trình | Dùng chung tài khoản publish không kiểm soát |

Kiểm soát cần có:

- RBAC hoặc IAM theo repository và hành động; token ngắn hạn, lưu trong kho bí mật, không gắn vào Dockerfile/CI log.
- Bảo vệ tag release khỏi ghi đè; hạn chế quyền xóa manifest theo digest và chỉnh lifecycle policy.
- Xác thực đa yếu tố cho tài khoản quản trị nếu nền tảng hỗ trợ; mọi thay đổi policy có audit.
- Phê duyệt theo digest và danh sách manifest/tags; giữ ID change request và bản preview.
- Không cho pipeline PR tự thao tác xóa registry, dù CI job có thể build image.
- Khóa nút emergency stop hoặc khả năng tạm dừng cleanup khi lỗi pull/rollback tăng cao.

## 14. Khả năng phục hồi: image đã xóa có lấy lại được không?

### 14.1. Không dựa vào local cache của node

Kubernetes có thể khởi động Pod thành công ở một node **đã cache image** ngay sau khi registry mất image. Nhưng Pod trên node mới, pod rescheduled hoặc workload dùng `imagePullPolicy: Always` có thể thất bại. Cả `IfNotPresent` lẫn `Always` không phải cơ chế lưu trữ/backup image.

Giữ một image trong registry đủ lâu để hỗ trợ **rescheduling, autoscaling, disaster recovery, blue/green, canary, rollout và rollback**. Một digest đang được cluster khác, registry mirror hoặc air-gapped deploy dùng cũng cần có thỏa thuận retention rõ ràng.

### 14.2. Backup và restore phải kiểm tra cả metadata

Tùy sản phẩm, backup cần bao gồm:

- Manifest/index, config/layer blobs, tag links, artifact/referrer links.
- Metadata quản trị: project/repository, policy, role, immutable-tag rules, audit hoặc dữ liệu cấu hình cần khôi phục.
- Khóa mã hóa, chính sách KMS, storage credentials và quan hệ replication phù hợp.
- Dấu mốc backup nhất quán đủ để bảo đảm manifest được khôi phục không chỉ trỏ tới blob đã thiếu.

**Bài kiểm tra DR thực tế:** chọn một image phát hành giả lập trên registry lab → xác nhận digest → sao lưu bằng cách do sản phẩm hỗ trợ → xóa theo quy trình test → restore vào môi trường cô lập → pull theo digest trên hai nền tảng nếu là multiarch → xác thực chữ ký, SBOM và provenance. Chỉ khi kết quả hợp lệ mới có thể khẳng định khả năng phục hồi cho loại artifact ấy.

Khôi phục dữ liệu cũ có thể vô tình đưa lại image dễ tổn thương hoặc bí mật đã bị thu hồi. Vì vậy, **restore phải đi qua kiểm soát bảo mật và tái đánh giá quyền**, không tự động promote mọi tag đã khôi phục thành production.

### 14.3. Phục hồi khi xóa nhầm

1. **Dừng** tác vụ retention/GC kế tiếp và chặn hoạt động có thể ghi đè dữ liệu.
2. Ghi nhận digest, tags, thời điểm, log delete, identity thực hiện và vùng/replica bị ảnh hưởng.
3. Đối chiếu cluster/release inventory để biết workload nào chưa thể pull hoặc rollback.
4. Dùng backup/replica hoặc image source đáng tin để khôi phục **đúng digest**; nếu build lại tạo digest khác, phải đánh giá/tái phê duyệt artifact đó.
5. Kiểm tra image pull, scan, ký, SBOM và vận hành workload; thu hồi token hoặc sửa policy nếu sự cố do lạm quyền.
6. Phân tích nguyên nhân (rule sai, lỗi preview, TOCTOU, race GC, quyền quá rộng) rồi mới mở lại cleanup.

## 15. Quan sát, số đo và cảnh báo

Không đánh giá retention chỉ bằng “xóa được bao nhiêu image”. Một bộ chỉ số có thể bao gồm:

| Nhóm | Chỉ số quan sát | Tình huống cần cảnh báo |
| --- | --- | --- |
| Lưu trữ | Logical bytes, physical bytes, object count, tốc độ tăng trưởng, quota | Quota sắp đầy hoặc cleanup không thu hồi dữ liệu |
| Policy | Số candidate, số protected, số hold, số bị từ chối sau preview | Candidate tăng đột biến sau thay đổi rule |
| Delete | Số tag/manifest đã xóa, mã lỗi, retry, ai thực hiện | Đợt xóa vượt ngưỡng hoặc chạm digest được dùng |
| GC | Thời gian chạy, blob/bytes reclaimed, dry-run mismatch, error | GC chạy khi có writer hoặc số blob bất thường |
| Availability | Pull 401/403/404/5xx, manifest unknown, blob unknown | Tăng lỗi pull sau retention/GC |
| Supply chain | Kiểm tra chữ ký/SBOM/provenance sau cleanup | Image giữ lại mất referrer cần thiết |
| DR | Lần thử restore gần nhất, thời gian restore, digest match | Không khôi phục đúng digest, thiếu platform manifest |
| Audit | Policy change, privileged delete, không có approval | Role không phù hợp thực hiện delete |

**Ngưỡng và SLO** phải điều chỉnh theo thực tế. Nếu không có độ tin cậy về `lastPullTime`, không chọn việc “không có pull 30 ngày” làm điều kiện xóa duy nhất. Có thể ưu tiên **negative signal**: digest không còn xuất hiện trong deployment/rollback/hold/release inventory.

## 16. Các lỗi vận hành thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra có kiểm soát |
| --- | --- | --- |
| Xóa tag rồi nhưng dung lượng không giảm | Blob còn được manifest khác dùng hoặc GC chưa chạy | So manifest digest và reference, xem báo cáo GC/lifecycle |
| API DELETE trả 405/UNSUPPORTED | Registry không cho delete hoặc endpoint/phương thức sai | Xác minh quyền, loại sản phẩm và tính năng deletion |
| Xóa `old` ảnh hưởng `prod` | Hai tag cùng manifest digest | Kiểm tra tag-to-digest trước khi xóa; sử dụng unlink tag nếu được hỗ trợ |
| Sau GC push/pull hỏng | GC race, blob được xóa khi đang upload hoặc metadata không nhất quán | Dừng GC, thu log, kiểm tra registry read-only/writers, restore |
| Image `amd64` pull được nhưng `arm64` lỗi | Index/child manifest hoặc blob của nền tảng khác bị xóa | Kiểm tra manifest/index và pull đa kiến trúc từ môi trường test |
| Image release còn nhưng chữ ký/SBOM biến mất | Referrer/subject bị cleanup theo rule khác | So chính sách artifact, OCI referrer discovery và backup evidence |
| Retention xóa image của cluster “không hoạt động” | Chỉ inventory một cluster hoặc chỉ dùng last-pull | Bổ sung multi-cluster/DR/GitOps inventories |
| Delete thành công nhưng object vẫn tồn tại trong backup | Versioned object storage hoặc snapshot có TTL riêng | Kiểm tra lifecycle bản sao, chính sách lưu giữ và legal hold |
| Cleanup chậm hoặc hết memory | Repository quá lớn, GC traversal tốn tài nguyên | Đo metrics, dùng maintenance window/cơ chế được vendor hỗ trợ |
| Restore xong digest thay đổi | Rebuild thay vì restore đúng artifact, thiếu manifest metadata | So digest gốc, đánh giá lại chữ ký và release record |

## 17. Tình huống phân tích

### Tình huống A — Chỉ giữ 10 tag gần nhất

Một repository dùng tag `main-<commit>` và tag release bất biến. Policy “giữ 10 tag mới nhất” xóa một image production đang chạy vì ít được cập nhật.

**Hướng xử lý:** tách nguồn production/rollback thành tập protected được kiểm chứng; giữ tag release bất biến và pin digest; dùng tuổi/số lượng cho nhóm build thử riêng.

### Tình huống B — Xóa tất cả manifest không có tag

Một index multiarch có tag `v3.0.0` nhưng child manifests không có tag riêng. Tác vụ dọn xóa mọi untagged manifest.

**Hướng xử lý:** không xem tag là toàn bộ đồ thị tham chiếu. Cần giữ child manifests của index và referrer đúng policy. Dùng GC/retention theo cơ chế registry hỗ trợ, có preview.

### Tình huống C — Muốn xóa image đã lộ secret ngay lập tức

Một layer chứa credential sản xuất. Người vận hành xóa tag `v2.1.0` và tuyên bố secret đã được xử lý.

**Hướng xử lý:** **thu hồi/rotate secret ngay**, truy vết việc phát tán tới image layers, registry replica, cache, CI artifact, node và backup. Dùng chính sách xóa có kiểm soát để loại image; giữ bằng chứng điều tra ở nơi phù hợp, không phá log/audit. Xóa tag không thể vô hiệu hóa credential đã lộ.

### Tình huống D — Chạy GC hàng ngày trong lúc builder push

Một registry tự quản triển khai GC offline mỗi đêm nhưng build chạy 24/7. Sau cleanup bắt đầu xuất hiện lỗi `blob unknown`.

**Hướng xử lý:** dừng đợt GC, điều tra race giữa upload và mark/sweep, đảm bảo maintenance/read-only hoặc dùng cơ chế GC online được sản phẩm hỗ trợ; kiểm chứng data integrity trước khi bật lại.

### Tình huống E — Digest đã xóa nhưng vẫn có Pod đang chạy

Đội vận hành cho rằng hệ thống an toàn vì Pod đang chạy bình thường; sau sự cố node mất và Pod lên node mới thì pull image thất bại.

**Hướng xử lý:** inventory digest theo workload thực tế và release records; bảo vệ các digest đang chạy kể cả khi không còn tag. Không coi cache node là bản sao DR.

### Tình huống F — Tăng dung lượng sau khi đã xóa hàng nghìn tags

Quản trị viên xóa hàng nghìn tag cũ nhưng storage dùng vẫn tăng.

**Hướng xử lý:** phân biệt tag count, unique manifest, shared layer, unreferenced blob và physical bytes; xem replication/versioning/backup, thời điểm GC và delay backend. Cân nhắc giảm dữ liệu cache, giữ toàn bộ digest có lý do rõ ràng.

## 18. Checklist trước khi áp dụng ở registry thật

### Thiết kế và inventory

- [ ] Đã thống nhất owner, repository, SLA/SLO, retention window, số bản rollback và thời gian grace.
- [ ] Có inventory từ **tất cả** cluster, namespace, region, GitOps/release records, DR/mirror và artifact referrers.
- [ ] Đã phân biệt tag, manifest digest, image index, platform manifests và blob dùng chung.
- [ ] Digest deployed, rollback, legal hold, evidence/forensic đều được bảo vệ.
- [ ] Có chính sách riêng cho PR, feature, main, staging, release, cache và SBOM/signature/provenance.
- [ ] Biết rõ chính sách dựa trên tuổi tag, tuổi push, cập nhật manifest hay pull-time.

### Xóa và GC

- [ ] Đã chạy preview/dry-run, lưu danh sách digest/tags và thông tin người phê duyệt.
- [ ] Danh sách được xác thực lại ngay trước thao tác xóa; có cơ chế dừng nếu reference đổi.
- [ ] Quyền delete, policy edit và GC tách khỏi quyền CI push/pull.
- [ ] Có grace period và thông báo chủ sở hữu; không xóa dữ liệu đang trong hold.
- [ ] Dùng đúng API/GC của sản phẩm, không xóa trực tiếp storage backend.
- [ ] Nếu cần GC offline, đã dừng writes/upload và có maintenance window thích hợp.
- [ ] Đã thử trên repository lab, gồm image đa kiến trúc và artifact security nếu hệ thống có hỗ trợ.
- [ ] Không nhầm xóa tag với xóa manifest hoặc giải phóng byte vật lý.

### Xác minh và phục hồi

- [ ] Sau cleanup, pull được image đang chạy và bản rollback **theo digest** ở các platform cần thiết.
- [ ] Chữ ký, SBOM, provenance và referrer cần giữ vẫn truy xuất được.
- [ ] Đã đo logical/physical bytes, GC result, audit events và lỗi pull.
- [ ] Backup/restore được thử với digest gốc, manifest/index và metadata cần thiết.
- [ ] Có runbook khôi phục, kiểm soát sự cố và tạm dừng cleanup.
- [ ] Có bước thu hồi credential và rà soát bản sao nếu image bị lộ secret.

## 19. Tự kiểm tra kiến thức

1. Một image có ba tag cùng trỏ đến một manifest. Xóa một tag có chắc giải phóng dung lượng không?
2. Vì sao image index `linux/amd64`/`linux/arm64` có thể bị phá hỏng khi xóa các manifest không có tag?
3. Vì sao phải lấy digest triển khai từ nhiều cluster và release inventory trước khi xóa?
4. Vì sao image đã xóa tag có thể vẫn tồn tại trong registry backend hoặc backup?
5. Khác biệt giữa một đối tượng **eligible for delete** và một blob **eligible for GC** là gì?
6. Thao tác nào cần làm đầu tiên khi phát hiện secret lộ qua layer image: chỉ xóa tag hay thu hồi secret?
7. Vì sao không nên chạy GC offline song song với quá trình push?
8. Nếu chỉ xem số lượng tag bị xóa mà không xem reclaimed bytes và lỗi pull, còn thiếu bằng chứng gì?

**Đáp án gợi ý:** (1) không, còn tag khác hoặc blob dùng chung; (2) child manifests không tag vẫn được index tham chiếu; (3) để giữ image đang chạy và rollback; (4) delete logic khác GC và lifecycle bản sao; (5) manifest/tag cần xóa theo policy khác blob không còn reachable; (6) thu hồi/rotate credential và điều tra, đồng thời xử lý artifact theo quy trình; (7) tránh race upload/mark/sweep; (8) tác động thật lên backend, availability và tính toàn vẹn artifact.

## 20. Ghi nhớ

**Retention trả lời “cái gì phải giữ và vì sao”; deletion trả lời “đối tượng tham chiếu nào có thể xóa”; garbage collection trả lời “blob nào thực sự không còn được dùng”.** Ba việc liên quan nhưng không đồng nhất. Trong quy trình DevSecOps, image theo digest, bản rollback, chữ ký, SBOM, provenance và tài liệu điều tra đều có thể là dữ liệu cần bảo vệ. Một chính sách registry tốt phải có inventory đa môi trường, ràng buộc quyền, preview, grace period, kiểm chứng pull và khả năng restore; chỉ sau đó mới thu gom storage bằng cơ chế được sản phẩm hỗ trợ.
