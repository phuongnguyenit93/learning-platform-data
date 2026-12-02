# Kiểm tra manifest, lớp image và dung lượng lưu trữ

> **Chương:** Container. **Học phần:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành, gồm hosted/proxy/group repository, Maven, npm, Docker registry, CI/CD, lưu trữ, quyền và xử lý sự cố.

## 1. Bài toán: vì sao dung lượng image không giống số liệu bạn nhìn thấy?

Một nhóm vận hành Nexus Repository có hàng trăm Docker tag. Dashboard báo component tăng nhanh, filesystem blob store gần đầy, trong khi lệnh docker image ls trên một máy developer lại hiển thị tổng dung lượng thấp hơn. Nhóm cần trả lời:

- Một tag Docker đại diện cho component hay cho một layer?
- Manifest và manifest list chứa thông tin gì? Digest của tag có giống digest manifest cho từng kiến trúc không?
- Nhiều image có thể chia sẻ layer không? Nếu có, tính dung lượng thế nào để không cộng trùng?
- Làm sao kiểm tra asset trong Nexus và đối chiếu với image đang chạy?
- Cleanup policy xóa tag, manifest hay layer? Điều gì xảy ra với image chỉ được pull bằng digest?

**Điểm cốt lõi:** phải tách riêng **component/tag**, **manifest**, **layer blob** và **dung lượng lưu trữ vật lý**. Mỗi đối tượng có vai trò và cách đếm khác nhau. Đếm tag không cho biết dung lượng; cộng layer size trong mọi manifest có thể đếm trùng; nhìn docker image ls cũng không phải số liệu dung lượng blob store trên Nexus.

Sau bài này, người học có thể:

1. Đọc cấu trúc Docker/OCI manifest, image index/manifest list, config và layer digest.
2. Truy vấn tag, manifest, digest và platform bằng Docker CLI/Registry API.
3. Xem components/assets của Docker repository trong Nexus và xác định layer dùng chung.
4. Ước lượng logical size và đo physical usage của blob store đúng cách.
5. Thiết kế cleanup/retention không xóa nhầm manifest hoặc layer đang được sử dụng.
6. Tạo báo cáo dung lượng theo repository, image, tag, digest và thời điểm.

Ví dụ dùng Nexus host nexus.example.internal, Docker repository docker-hosted, image team-payment/payment-api:1.8.0. Endpoint/path/port thực tế tùy connector và path-based routing của Nexus.

## 2. Mô hình thành phần: tag → manifest → config và layer

Docker image được phân phối qua registry không phải một file đơn. Registry lưu manifest và các blob được manifest tham chiếu. Một manifest schema 2/OCI image manifest thường mô tả:

- **Config descriptor:** trỏ tới JSON config chứa kiến trúc, OS, entrypoint, environment, history và cấu hình runtime.
- **Layer descriptors:** danh sách digest, media type và kích thước từng layer.
- **Manifest digest:** digest của nội dung manifest; thay đổi nội dung manifest tạo digest khác.
- **Tag:** bí danh có thể thay đổi, trỏ tới manifest.

```mermaid
flowchart TD
    T["Tag: 1.8.0"] --> M["Image manifest"]
    M --> C["Config blob"]
    M --> L1["Layer: base OS"]
    M --> L2["Layer: runtime"]
    M --> L3["Layer: application"]
    T2["Tag: 1.8.1"] --> M2["Manifest 1.8.1"]
    M2 --> C2["Config blob"]
    M2 --> L1
    M2 --> L2
    M2 --> L4["Layer: app update"]
```

Trong ví dụ, hai manifest cùng tham chiếu layer base OS và runtime. Registry có thể lưu mỗi blob layer duy nhất trong repository dù nhiều manifest sử dụng nó. Layer là phần chiếm dung lượng đáng kể; tag và manifest thường nhỏ hơn nhiều.

### 2.1. Nexus định nghĩa component và asset

Theo mô hình Nexus:

- **Docker component** được định nghĩa bởi một **tagged manifest**. Tag và layer không được tính như component độc lập.
- **Tag** là asset/alias trỏ tới manifest; tên tag tham gia vào danh tính component.
- **Manifest** là asset metadata liệt kê config/layer descriptors.
- **Layer** là binary blob được nhiều manifest có thể tham chiếu; một layer dùng chung được lưu một lần trong repository.
- **Config** là blob chứa metadata cấu hình image; không nên bỏ qua khi kiểm tra asset.

| Trường hợp | Component Nexus tính |
| --- | ---: |
| Push 3 tag, mỗi tag trỏ manifest riêng | 3 |
| Push 3 tag cùng trỏ một manifest | 1 |
| 3 manifest dùng chung 8 layer và có 2 layer riêng | Component count do manifest/tag quyết định; layer không cộng vào component count |

Điều này giải thích vì sao số component không tỷ lệ thuận với dung lượng blob. Một image có thể chứa nhiều layer lớn nhưng chỉ được tính một component. Ngược lại, nhiều tag khác nhau có thể tạo nhiều component dù phần lớn layer đã tồn tại. <https://help.sonatype.com/en/nexus-repository-component-definitions.html>

## 3. Manifest đơn và manifest list đa kiến trúc

### 3.1. Image manifest đơn

Một manifest cho một platform thường chứa schema/media type, config descriptor và danh sách layer descriptor. Dưới đây là ví dụ rút gọn theo dạng OCI:

```json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.manifest.v1+json",
  "config": {
    "mediaType": "application/vnd.oci.image.config.v1+json",
    "digest": "sha256:1111111111111111111111111111111111111111111111111111111111111111",
    "size": 7024
  },
  "layers": [
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:2222222222222222222222222222222222222222222222222222222222222222",
      "size": 28100432
    },
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:3333333333333333333333333333333333333333333333333333333333333333",
      "size": 8419234
    }
  ]
}
```

Digest ở đây là ví dụ, không phải digest thật. Trường size trong descriptor là kích thước blob được registry mô tả theo media representation; khi tính tổng phải phân biệt compressed layer bytes với dung lượng giải nén hoặc phần runtime hiển thị.

### 3.2. Manifest list / OCI image index

Một tag đa nền tảng có thể trỏ tới **image index** (OCI) hoặc **manifest list** (Docker). Index chứa descriptor của manifest con theo platform như linux/amd64 và linux/arm64. Mỗi platform manifest lại tham chiếu config và layer riêng; một số layer có thể được chia sẻ nếu nội dung giống nhau.

```mermaid
flowchart TD
    TAG["Tag: payment-api:1.8.0"] --> IDX["OCI index / Docker manifest list"]
    IDX --> AMD["Manifest linux/amd64"]
    IDX --> ARM["Manifest linux/arm64"]
    AMD --> AC["amd64 config"]
    AMD --> AL["amd64 layers"]
    ARM --> RC["arm64 config"]
    ARM --> RL["arm64 layers"]
```

Digest ở index đại diện cho **toàn bộ index**, còn digest của từng manifest con là định danh platform tương ứng. Do đó:

- docker pull image:tag chọn manifest phù hợp platform client.
- Một node amd64 pull thành công không chứng minh node arm64 có thể pull khi upstream mất kết nối.
- Báo cáo dung lượng image đa kiến trúc phải tính các manifest/platform cần thiết và loại layer trùng theo digest.
- Release record nên ghi index digest cùng platform digest quan trọng nếu có triển khai đa nền tảng.

Docker mô tả rõ manifest list/index là đối tượng cấp cao tham chiếu các platform-specific manifest digest. <https://docs.docker.com/dhi/explore/security-concepts/digests>

## 4. Tag, digest và nội dung bất biến

Tag như latest, 1.8, 1.8.0 là tên dễ đọc; tùy policy registry, tag có thể được chuyển sang manifest khác khi push lại. Digest sha256 được tính trên bytes nội dung của manifest hoặc index; digest thay đổi khi nội dung tương ứng thay đổi.

| Tham chiếu | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Tag | payment-api:1.8.0 | Bí danh để registry phân giải manifest |
| Manifest digest | payment-api@sha256:abc... | Định danh manifest cụ thể |
| Index digest | payment-api@sha256:def... | Định danh manifest list đa nền tảng |
| Platform manifest digest | payment-api@sha256:789... | Định danh image cụ thể cho một platform |
| Layer digest | sha256:222... | Định danh blob layer |

Trong production, giữ cả **tag phát hành** và **digest đã phê duyệt**. Tag giúp người vận hành nhận diện phiên bản; digest giúp hệ thống triển khai xác định đúng nội dung. Không mặc định tag là immutable chỉ vì tag có dạng semantic version; cần policy và quyền publish ngăn redeploy.

## 5. Xem manifest và digest bằng Docker CLI

Các lệnh sau cần Docker CLI/Buildx tương ứng, registry routing hoạt động và tài khoản có quyền đọc. Ví dụ dùng path-based routing:

```bash
docker login nexus.example.internal

docker buildx imagetools inspect \
  nexus.example.internal/docker-hosted/team-payment/payment-api:1.8.0
```

imagetools inspect hiển thị media type, digest và manifest theo platform cho image multi-platform. Nếu chỉ cần pull một platform:

```bash
docker pull --platform=linux/amd64 \
  nexus.example.internal/docker-hosted/team-payment/payment-api:1.8.0

docker image inspect \
  nexus.example.internal/docker-hosted/team-payment/payment-api:1.8.0 \
  --format '{{json .RepoDigests}}'
```

Lặp lại với --platform=linux/arm64 nếu tổ chức triển khai kiến trúc đó và image có manifest tương ứng. Nếu Nexus dùng connector port hoặc subdomain thay cho path-based routing, thay image reference theo URL thực tế; không ghép đường dẫn /repository/docker-hosted/ kiểu Maven vào Docker reference khi chưa xác minh routing.

### 5.1. Kiểm tra bằng Registry HTTP API V2

Registry API có endpoint manifest:

`GET /v2/<name>/manifests/<reference>`

Trong đó reference có thể là tag hoặc digest. Header Accept ảnh hưởng media type manifest registry trả về. Để kiểm tra image index/manifest list, yêu cầu các media type tương ứng:

```bash
curl --fail --silent --show-error \
  -H 'Accept: application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.list.v2+json, application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json' \
  https://nexus.example.internal/v2/docker-hosted/team-payment/payment-api/manifests/1.8.0
```

Lệnh minh họa cho môi trường anonymous-read hoặc đã cấu hình authentication header phù hợp. Với registry yêu cầu token, cần thực hiện Docker Registry authentication challenge/token flow; không hardcode bearer token vào lịch sử shell. curl trực tiếp path-based API cũng phụ thuộc cấu hình Docker connector/host mapping của Nexus. <https://docs.docker.com/reference/api/registry/latest/operations/GetImageManifest/>

Header Docker-Content-Digest có thể giúp đối chiếu digest manifest trả về. Khi cần lưu manifest để phân tích:

```bash
curl --fail --silent --show-error \
  -H 'Accept: application/vnd.oci.image.manifest.v1+json, application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.v2+json, application/vnd.docker.distribution.manifest.list.v2+json' \
  -D manifest.headers \
  -o manifest.json \
  https://nexus.example.internal/v2/docker-hosted/team-payment/payment-api/manifests/1.8.0

grep -i 'Docker-Content-Digest' manifest.headers
```

Không sửa manifest.json rồi xem digest cũ là còn hợp lệ; digest gắn với đúng bytes representation. Nếu media type/serialization thay đổi, digest tương ứng cũng có thể khác.

## 6. Kiểm tra components và assets trong Nexus

Trong Nexus UI:

1. Vào **Search → Docker** (nhãn/menu có thể khác giữa UI versions).
2. Chọn repository Docker cần kiểm tra, ví dụ docker-hosted.
3. Tìm image name và component/tag tương ứng.
4. Mở component để xem danh sách asset: manifest, config/layer hoặc asset metadata liên quan.
5. Chọn từng asset để xem summary, file size, checksum và đường dẫn do Nexus hiển thị.
6. Đối chiếu tên tag, manifest digest và layer descriptors với kết quả từ Docker CLI/Registry API.

**Component count không đếm layer.** Nếu UI hiển thị ba component cho ba tag, điều đó không có nghĩa Nexus lưu ba bản riêng của mọi layer. Một layer giống nhau theo digest có thể được nhiều manifest tham chiếu mà chỉ được lưu một lần trong repository. <https://help.sonatype.com/en/repository-manager-concepts.html>

### 6.1. Phân biệt Browse/Search với dữ liệu registry

Search/Browse hữu ích để quan sát component, nhưng trong hệ thống lớn:

- Search index/Browse node có thể trễ so với upload hoặc cleanup; không dùng kết quả search rỗng làm bằng chứng duy nhất rằng manifest không tồn tại.
- Kiểm tra trực tiếp hosted repository và thử docker pull bằng tài khoản consumer.
- Nếu lỗi, lưu response status, request ID, thời gian và log Nexus liên quan.
- Không đọc/sửa/xóa file blob trực tiếp trên filesystem để xác minh layer; Nexus quản lý metadata và blob references.

## 7. Tính dung lượng: logical size và physical size

### 7.1. Tổng size trong manifest là ước lượng logical bytes

Với một manifest đơn, có thể cộng size config và layers để ước lượng nội dung image tham chiếu:

```text
logical_size(image) ≈ config.size + sum(layer.size)
```

Đây là **tổng size theo descriptor**. Nó hữu ích để ước lượng dữ liệu của một image, nhưng không phản ánh chính xác dung lượng tăng thêm của blob store khi push image vào Nexus.

### 7.2. Physical size phải loại phần layer dùng chung

Giả sử:

| Image | Layer digest | Kích thước descriptor | Ghi chú |
| --- | --- | ---: | --- |
| payment-api:1.8.0 | sha256:baseA | 120 MiB | Layer nền |
| payment-api:1.8.0 | sha256:runtimeB | 35 MiB | Runtime |
| payment-api:1.8.0 | sha256:appC | 28 MiB | Application |
| order-api:2.3.0 | sha256:baseA | 120 MiB | Dùng chung |
| order-api:2.3.0 | sha256:runtimeB | 35 MiB | Dùng chung |
| order-api:2.3.0 | sha256:appD | 22 MiB | Application khác |

Tổng layer size theo từng manifest là 360 MiB. Nhưng tổng **unique layer payload** chỉ là:

`120 + 35 + 28 + 22 = 205 MiB`

Chênh lệch 155 MiB là phần bị cộng trùng. Các số này chỉ minh họa thuật toán dedup, không phải benchmark Nexus.

Đối với nhiều manifest, ước tính đúng hơn như sau:

1. Thu thập descriptor digest và size từ tất cả manifest/index trong phạm vi.
2. Hợp nhất theo **digest blob** (config và layer cần tính riêng theo loại).
3. Chỉ cộng một lần cho mỗi blob digest duy nhất.
4. Đối chiếu với dung lượng blob store và lưu ý metadata, upload tạm, blob soft-deleted, compression/backend overhead và các format khác dùng chung store.

### 7.3. Tách các số đo

| Số đo | Cách lấy | Trả lời câu hỏi |
| --- | --- | --- |
| Component count | Nexus Search/Browse hoặc API phù hợp | Có bao nhiêu tagged manifest/component? |
| Asset count | Mở component hoặc liệt kê asset | Manifest/config/layer asset nào được tham chiếu? |
| Descriptor size | Manifest JSON | Image khai báo các blob kích thước bao nhiêu? |
| Unique digest sum | Tổng hợp digest blob duy nhất | Payload theo manifest sau khi loại duplicate là bao nhiêu? |
| Repository/store usage | Nexus blob store UI/metrics hoặc backend usage | Storage vật lý đang sử dụng bao nhiêu? |
| Filesystem usage | df, công cụ hạ tầng hoặc storage metrics | Volume/backend còn trống bao nhiêu? |
| Docker local image size | docker image ls, docker image inspect | Runtime local hiển thị dung lượng ra sao? |

Các số trên **không thể thay thế lẫn nhau**. docker image ls phản ánh local engine, cách tính layer/virtual size và cache của node; Nexus blob store phản ánh dữ liệu server-side, có dedup và metadata của repository. Hai số chênh nhau là bình thường. <https://help.sonatype.com/en/repository-manager-concepts.html>

## 8. Vì sao cộng size của nhiều manifest thường làm sai báo cáo?

Nexus lưu layer duy nhất trong repository dù nhiều manifest tham chiếu cùng layer. Nếu cộng size mọi layer trong mỗi manifest, layer dùng chung sẽ bị đếm nhiều lần. Ngoài ra:

- Image index có thể chứa manifest theo nhiều platform; cộng size index và mọi manifest con tùy tiện có thể đếm lặp.
- Manifest có config.size và layers[].size; không bỏ config khi báo cáo full payload.
- Một digest có thể được nhiều tag/manifest tham chiếu.
- Cùng nội dung layer nhưng media type/representation khác có thể có digest khác; dựa vào digest thực, không dựa tên layer.
- Blob tạm của upload chưa hoàn tất và blob soft-deleted có thể ảnh hưởng physical usage, dù không xuất hiện như component active.
- Blob store có thể chứa nhiều repository/format nếu được chia sẻ; usage không chỉ thuộc một image.

### 8.1. Tổng hợp unique layer bytes bằng jq

Khi đã có manifest JSON của các image trong lab, trích descriptor layer và tính unique theo digest:

```bash
jq -r '
  .layers[]? |
  [.digest, (.size | tostring)] |
  @tsv
' manifest.json
```

Với các manifest đã lưu thành nhiều file JSON trong manifests/:

```bash
find manifests -name '*.json' -print0 |
  xargs -0 -r jq -r '
    .layers[]? |
    [.digest, (.size | tostring)] |
    @tsv
  ' |
  sort -k1,1 |
  awk -F '\t' '!seen[$1]++ { total += $2 } END { printf "unique_layer_bytes=%0.f\n", total }'
```

Đây là phép tổng hợp **logical layer bytes** từ các manifest đã chuẩn bị. Nó chưa tính config blob, chưa tự tải manifest con của index và không đo trực tiếp blob store. Với OCI index/manifest list, trước hết trích trường manifests[].digest, gọi registry lấy từng manifest theo digest, lưu JSON đó rồi chạy unique-layer aggregation. Không tính layer list của index vì index không chứa layer descriptors trực tiếp.

Nếu cùng một digest xuất hiện với hai size khác nhau, dừng và điều tra; digest của cùng bytes phải nhất quán. Không âm thầm chọn một giá trị.

## 9. Theo dõi dung lượng blob store và xu hướng tăng trưởng

### 9.1. Đo từ Nexus và hạ tầng

Mở **Settings → Blob Stores** để kiểm tra usage/quota/trạng thái của blob store mà docker-hosted sử dụng. Nếu store được chia sẻ, số liệu là mức dùng chung, không phải riêng Docker. Trong repository/component view, kiểm tra size asset khi phân tích một image.

Nexus có Metrics API và thông tin hệ thống để tích hợp monitoring; đường dẫn API/tên metric tùy phiên bản. Mở REST API/metrics của instance trước khi viết exporter, tránh hardcode metric không có trong bản đang chạy. Đồng thời theo dõi filesystem hoặc object storage ở tầng hạ tầng.

Ví dụ Linux chỉ đọc:

```bash
df -h /srv/nexus-data
df -i /srv/nexus-data
findmnt -T /srv/nexus-data
```

Không áp dụng du -sh lên thư mục nội bộ blob để chia dung lượng cho từng Docker image nếu Nexus không cung cấp mapping được hỗ trợ. Tên file blob không phải tên manifest/layer rõ nghĩa; truy cập hoặc xóa chúng có thể phá quan hệ metadata/blob.

### 9.2. Báo cáo tăng trưởng

| Metric | Ý nghĩa vận hành | Cách phân tích |
| --- | --- | --- |
| Blob store usage (bytes) | Physical usage tổng | Delta ngày/tuần và dự báo ngày đầy |
| Filesystem free bytes / inode | Dư địa backend file | Cảnh báo trước ngưỡng cạn |
| Docker component count | Số tagged manifest | Tách theo repository/image/tag |
| Unique manifest count | Số digest manifest khác nhau | Nhận biết tag trỏ cùng nội dung |
| Unique layer digest count | Số blob layer khác nhau | Nhận diện layer được tái sử dụng |
| Asset size distribution | Kích thước layer/config | Tìm image/layer bất thường lớn |
| Upload temporary files | Upload chưa hoàn tất | Theo dõi push lỗi, runner timeout |
| Soft-deleted data | Blob không còn active nhưng chưa reclaim | Đối chiếu cleanup/compact |

Nên có inventory gắn owner/team, repository, image name, tag, index digest và release date. Nếu thiếu owner, cleanup policy dễ xóa nhầm image đang cần rollback.

### 9.3. Dự báo capacity

Không dùng component count × average image size để tính dung lượng vì layer được dùng chung. Mô hình tốt hơn:

`Projected usage = current physical usage + expected new unique blobs - reclaimed blobs + growth buffer`

Ước tính new unique blobs dựa trên digest chưa tồn tại trong repository; dự trù metadata, image multi-platform, upload tạm, thời gian lưu phiên bản và tốc độ giải phóng blob. Blob store dùng chung nhiều format cần tính theo tổng tải.

**Ví dụ giả định:** blob store hiện 1.2 TiB, trung bình mỗi tuần thêm 45 GiB unique layer/config, cleanup reclaim trung bình 15 GiB/tuần. Tăng ròng khoảng 30 GiB/tuần, gần 120 GiB trong bốn tuần. Số này chỉ minh họa lập kế hoạch; phải dùng trend metrics và lịch release thực tế.

## 10. Cleanup: tag, manifest và layer có vòng đời liên kết

Docker cleanup cần cấu hình theo quan hệ tham chiếu:

1. **Docker - Delete incomplete uploads:** soft-delete upload tạm chưa hoàn tất trong temporary storage sau độ tuổi cấu hình. Dành cho upload bị restart/gián đoạn.
2. **Admin - Cleanup repositories using their associated policies:** áp cleanup policy để soft-delete component/tag cũ phù hợp điều kiện.
3. **Docker - Delete unused manifests and images:** soft-delete manifest/layer không còn được tag/manifest nào tham chiếu; có thể dọn blob orphan sau bước cleanup component.
4. **Admin - Compact blob store:** với file blob store, task compact xử lý reclaim hard-deleted storage sau soft-delete theo cơ chế Nexus.

Các bước không đồng nghĩa mọi backend hoạt động giống nhau; tham khảo task/cleanup tương ứng blob store đang dùng. <https://help.sonatype.com/en/cleanup-policies.html>

### 10.1. Cảnh báo: digest-only image

Sonatype cảnh báo task **Docker - Delete unused manifests and images** có thể xóa manifest/layer được tham chiếu bằng digest nếu chúng không được tag tham chiếu. Ví dụ:

```bash
docker pull nexus.example.internal/docker-hosted/team-payment/payment-api@sha256:0123456789abcdef
```

Digest reference không tạo tag reference. Nếu không có tag nào trỏ manifest đó, task GC có thể xem manifest/layer là không còn được tham chiếu và dọn chúng. Ở hosted repository, mất dữ liệu này có thể không khôi phục được từ upstream. <https://help.sonatype.com/en/tasks.html>

**Cách phòng ngừa:**

- Gắn tag bền vững cho image/digest còn cần triển khai hoặc rollback.
- Duy trì inventory digest đang chạy và digest còn trong cửa sổ rollback.
- Chạy Docker GC sau khi đánh giá tag/manifest reference và có phê duyệt retention.
- Kiểm tra pull bằng digest sau cleanup trong lab.
- Không dựa vào local cache của node để kết luận registry còn giữ image.

### 10.2. Age in Hours khi dọn upload dang dở

Task **Docker - Delete incomplete uploads** có tham số **Age in Hours** để chọn độ tuổi tối thiểu của file upload chưa hoàn tất trước soft-delete. Đặt ngưỡng quá thấp có thể tác động upload dài nhưng đang diễn ra; đặt quá cao làm file tạm chiếm dung lượng lâu. Dựa trên kích thước image, băng thông, timeout và thời gian push lớn nhất.

Không dùng task dọn incomplete uploads để xử lý layer/manifest đã publish; hai nhóm dữ liệu có vòng đời khác nhau. <https://help.sonatype.com/en/tasks.html>

## 11. Kiểm tra image sau cleanup và bảo đảm khả năng rollback

Một quy trình kiểm chứng sau cleanup nên gồm:

1. Chọn tag đang chạy production và digest release cần rollback.
2. Xác minh tag/digest trên Nexus hosted bằng Docker CLI hoặc Registry API.
3. Pull từ Docker daemon mới, không dựa vào image local có sẵn.
4. Với multi-platform image, pull hoặc inspect từng platform được hỗ trợ.
5. So digest manifest/index với release record.
6. Đối chiếu log cleanup task và inventory tag/digest đã giữ.

Ví dụ:

```bash
docker buildx imagetools inspect \
  nexus.example.internal/docker-hosted/team-payment/payment-api:1.8.0

docker pull \
  nexus.example.internal/docker-hosted/team-payment/payment-api:1.8.0
```

Nếu tổ chức deploy digest-only, bảo đảm digest còn được tham chiếu bởi tag được retention bảo vệ hoặc có cơ chế lưu trữ khác được thiết kế và kiểm thử. Backup blob store/database không thay việc kiểm soát cleanup hằng ngày; cleanup policy tốt cũng không thay backup/restore.

## 12. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
| --- | --- | --- |
| Nexus component count thấp nhưng blob store lớn | Một component có nhiều layer lớn; layer không được tính là component | Xem asset size và blob store usage |
| Tổng layer size trong manifest lớn hơn usage store | Nhiều manifest chia sẻ layer; tổng manifest đã cộng trùng | Tổng hợp unique digest, so physical usage |
| docker image ls lớn hơn/nhỏ hơn Nexus usage | Khác cách tính local expanded/shared layers với server compressed/unique blobs | So cùng image/digest, không so tổng local với repository |
| Tag có nhưng image pull lỗi | Manifest/layer thiếu, routing/auth/connector sai hoặc storage inconsistency | GET manifest, kiểm tra digest, pull daemon mới và đọc log |
| amd64 pull được, arm64 lỗi | Index thiếu platform hoặc platform-specific manifest/layer chưa có | imagetools inspect, đọc manifest con |
| Docker tag trỏ digest khác release record | Tag bị cập nhật/redeploy hoặc pipeline khác push trùng | Dừng deploy, xác minh owner/build, pin digest |
| Disk vẫn lớn sau cleanup policy | Cleanup soft-delete; chưa compact hoặc blob còn reference | Xem task cleanup, unused blobs và compact |
| Docker GC làm mất image rollback | Image chỉ được tham chiếu bằng digest, không có tag | Kiểm tra backup, bổ sung tag/retention và sửa policy |
| Incomplete uploads tăng | Runner/network timeout, registry routing hoặc push gián đoạn | Kiểm tra push logs, Age in Hours và backend |
| Layer giống nhau nhưng vẫn chiếm thêm | Digest không trùng do bytes/encoding khác, hoặc layer ở repository khác | So digest/media type và repository boundary |
| API trả manifest media type không mong muốn | Header Accept hoặc client negotiation khác | Gửi Accept phù hợp OCI/Docker schema |
| Search không thấy component mới ngay | Browse/search index có độ trễ hoặc filter sai | Kiểm tra repository trực tiếp và thử pull/GET |

### Quy trình điều tra nhanh

1. Lấy image reference đầy đủ: registry host, repository name, tag/digest, platform.
2. Xác nhận endpoint Docker routing/TLS/auth.
3. Đọc manifest và digest, xác định đơn hay multi-platform.
4. Đối chiếu descriptor/config/layer asset trên Nexus.
5. Kiểm tra logical descriptor bytes và unique digest bytes.
6. Đo physical blob store/backend usage.
7. Xem cleanup/incomplete upload/compact task và thời điểm chạy.
8. Xác minh pull từ daemon sạch, ghi kết quả digest.

Không sửa trực tiếp blob store filesystem, không xóa layer theo tên, không tắt Docker GC/cleanup toàn cục mà không đánh giá capacity và retention.

## 13. Bài thực hành: kiểm kê manifest, layer và dung lượng

**Bối cảnh lab:** Nexus Repository 3 có Docker hosted docker-hosted, blob store có metrics/usage, Docker client/Buildx và hai image demo:

- team-demo/api:1.0.0 và team-demo/api:1.0.1 chia sẻ base layer.
- Một image multi-platform có linux/amd64 và linux/arm64.
- Có tài khoản consumer read và publisher write riêng.

### Thực hiện

1. **Ghi inventory:** lưu repository, image name, tag, owner, ngày publish, digest và release record.
2. **Inspect:** dùng docker buildx imagetools inspect để lấy index digest và platform manifest.
3. **Pull:** pull từng platform vào daemon lab; dùng docker image inspect để lưu RepoDigests.
4. **Lấy manifest:** gọi Registry API GET với Accept media types phù hợp và lưu header/body vào thư mục lab.
5. **Đọc descriptors:** ghi config digest/size, từng layer digest/size và platform.
6. **Tính unique bytes:** tổng hợp theo digest cho tập manifest; so với tổng descriptor bytes để chỉ ra phần được chia sẻ.
7. **Xem Nexus:** Search → Docker, mở từng component, liệt kê assets, kích thước và checksum.
8. **Đo store:** ghi usage/quota từ Blob Stores và free space backend; ghi thời điểm đo.
9. **Mô phỏng cleanup:** trên lab riêng, tạo incomplete upload đủ tuổi và quan sát task Docker - Delete incomplete uploads; không chạy trên production.
10. **Kiểm tra digest-only:** publish/pull image theo digest và đánh giá tác động của task Docker - Delete unused manifests and images; không thực thi GC trên image cần giữ.
11. **Viết báo cáo:** component count, manifest count, unique layer count, descriptor bytes, physical usage, shared layer savings và release digest đã giữ.

### Phiếu nghiệm thu

| Mã | Điều kiện PASS | Bằng chứng |
| --- | --- | --- |
| CTR-01 | Phân biệt component/tag/manifest/config/layer | Sơ đồ và giải thích đúng |
| CTR-02 | Xác định digest tag và platform manifest | Output Buildx/Registry API |
| CTR-03 | Liệt kê asset theo component trong Nexus | UI/API và size/checksum |
| CTR-04 | Tính unique layer bytes không đếm trùng | Bảng digest → size và phép tổng |
| CTR-05 | Phân biệt descriptor size với physical usage | Metrics Blob Store/backend có timestamp |
| CTR-06 | Nhận diện multi-platform image | Index và hai platform manifest |
| CTR-07 | Hiểu tác động cleanup tag/manifest/layer | Runbook, task config và kiểm tra lab |
| CTR-08 | Bảo vệ digest-only image cần rollback | Inventory/tag reference và quyết định retention |
| CTR-09 | Consumer pull được image sau lab cleanup | Pull từ daemon mới, digest khớp |

**Câu hỏi tự kiểm tra:** Vì sao Nexus đếm một Docker component theo tagged manifest thay vì mỗi layer? Vì sao ba tag cùng trỏ một manifest có thể được tính là một component? Tại sao tổng layer size từ mọi manifest lớn hơn storage thực? Digest của image index khác digest manifest linux/amd64 như thế nào? Vì sao docker image ls không thể dùng trực tiếp để báo cáo dung lượng Nexus? Task nào dọn incomplete upload và task nào xóa unused manifests/images? Vì sao image chỉ được tham chiếu bằng digest có thể bị cleanup? Cần lưu trường nào để chứng minh image đang chạy giống image đã phê duyệt?

Người học đạt yêu cầu khi lập được inventory Docker có manifest/platform digest, tính unique layer payload, đối chiếu đúng dung lượng blob store và bảo vệ image cần rollback trước cleanup.

## 14. Tài liệu tham khảo chính thức

- [Sonatype — How Components are Defined within Nexus Repository](https://help.sonatype.com/en/nexus-repository-component-definitions.html): Docker component là tagged manifest; tags/layers không tính là component; layer được chia sẻ và lưu một lần.
- [Sonatype — Repository Manager Concepts](https://help.sonatype.com/en/repository-manager-concepts.html): tag, manifest, layer, asset size, shared layers và Docker image space consumption.
- [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html): Docker cleanup, soft delete, unused blobs và compact.
- [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html): incomplete uploads, cleanup tags/manifests/images và cảnh báo digest-only images.
- [Docker — Get image manifest](https://docs.docker.com/reference/api/registry/latest/operations/GetImageManifest/): Registry API, tag/digest reference, Accept media types.
- [Docker — Image digests](https://docs.docker.com/dhi/explore/security-concepts/digests): manifest list/index, platform manifests và digest.
- [Sonatype — Nexus Repository 3.91.0–3.91.3 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-91-0-release-notes.html): cải tiến Docker GC, manifest/tag integrity và hỗ trợ format.
