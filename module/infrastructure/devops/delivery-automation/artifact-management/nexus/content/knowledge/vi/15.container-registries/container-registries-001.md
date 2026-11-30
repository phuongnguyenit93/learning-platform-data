# Xác định phạm vi hỗ trợ Docker và OCI theo phiên bản Nexus Repository

## 1. Mục tiêu bài học

**Sonatype Nexus Repository** có thể lưu và phân phối container image trong chuỗi build và phát hành. Khi khảo sát một instance, câu hỏi “Nexus có hỗ trợ Docker/OCI không?” chưa đủ chính xác. Cần tách ba lớp: **Docker Registry API**, **OCI image compatibility trong Docker repository**, và **native OCI repository format**.

Bài học thuộc chương **Container**; mục tiêu là xác định phạm vi hỗ trợ theo phiên bản, chọn đúng loại repository và kiểm chứng bằng client phù hợp. Nội dung gắn với nhiệm vụ vận hành Nexus: quản lý Hosted/Proxy/Group, kiểm soát quyền truy cập, định tuyến registry, lưu trữ, CI/CD, nâng cấp và xử lý sự cố.

Sau bài học, bạn có thể:

1. Xác định Nexus version/build, edition và deployment self-hosted hay Cloud.
2. Phân biệt Docker Registry API, OCI image support và native OCI format; hiểu các mốc 3.71, 3.83, 3.94 và 3.99.
3. Chọn Docker hoặc OCI Hosted/Proxy/Group theo workflow và khả năng client.
4. Xác định routing path-based, port connector hoặc subdomain, TLS và Bearer token authentication.
5. Kiểm tra manifest, multi-architecture image, layer và OCI artifact/referrer.
6. Lập kế hoạch nâng cấp/migration/regression test mà không làm hỏng manifest, blob hoặc quyền truy cập.

> **Mốc tài liệu:** 30/11/2026. Các ngưỡng phiên bản bên dưới dựa trên tài liệu Sonatype hiện hành tại thời điểm này. Hãy đối chiếu release notes của đúng build và edition trước khi triển khai production.

## 2. Bản đồ phiên bản: Docker và OCI không phải một mốc duy nhất

| Nexus Repository | Khả năng được công bố | Cách hiểu đúng |
|---|---|---|
| Nexus Repository 3 trước 3.71 | Docker repository và Docker Registry API V1/V2 theo khả năng của bản tương ứng | Có thể quản lý Docker image; không suy ra đã hỗ trợ đầy đủ OCI image |
| **3.71.0 trở lên** | **Docker repository hỗ trợ OCI Image Specification 1.0.0 và 1.0.1** | OCI image có thể hoạt động qua Docker repository trong giới hạn tương thích; đây chưa phải native OCI repository |
| **3.83.0 trở lên** | **Path-based routing cho Docker repository** | Có thêm định tuyến tên repository trong path; không phải mốc bắt đầu hỗ trợ Docker |
| **3.94.0 trở lên** | **Native OCI repository format** với Hosted, Proxy, Group | Có thể quản lý OCI images và artifact qua format OCI riêng, theo OCI Distribution Specification |
| **3.94.0 trở lên** | OCI 1.1 Referrers API và supply-chain metadata theo tài liệu OCI | Hỗ trợ signatures, SBOM, attestations và artifact liên kết với image; cần test đúng edition/build |
| **Từ 3.99** | Tài liệu OCI nêu OCI Group có thể được cấu hình như **writable repository** | Mốc tương lai so với dòng 3.98.x mới nhất ngày 30/11/2026; không giả định 3.94–3.98 có chức năng này |

### 2.1. Ba kết luận phải ghi riêng

**A — Docker Registry API.** Nexus hỗ trợ Docker client theo Registry API V1/V2. V2 là giao thức hiện đại được Docker Hub và phần lớn registry sử dụng. V1 có thể được bật làm fallback cho một số client/search workflow cũ. Đây là khả năng của Docker repository configuration.

**B — OCI images qua Docker repository.** Tài liệu Docker Registry của Sonatype ghi Docker repositories hỗ trợ **OCI Specification 1.0.0 và 1.0.1 từ Nexus 3.71**. Đây là khả năng tương thích image manifest/media type trong Docker format. Nó **không tự cung cấp** native OCI artifact/referrer workflow.

**C — Native OCI repository.** Sonatype công bố **OCI repositories mới trong 3.94.0**. Native format triển khai OCI Distribution Specification; cho phép dùng Hosted/Proxy/Group với OCI-compatible tools và artifact ngoài image. Nếu yêu cầu lưu SBOM, signature hoặc attestation dạng OCI artifact, phải xem khả năng này thay vì chỉ dựa vào Docker format.

Nguồn đối chiếu: [Docker Registry](https://help.sonatype.com/en/docker-registry.html), [OCI Repositories](https://help.sonatype.com/en/oci-repositories.html), [Nexus 3.94.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-94-0-release-notes.html).

## 3. Phân biệt Docker image, OCI image và OCI artifact

| Đối tượng | Chuẩn/giao thức | Ví dụ | Cách Nexus có thể quản lý |
|---|---|---|---|
| Docker image | Docker Registry HTTP API V2; Docker image manifest | Image team/api:1.2.3, config và layers | Docker Hosted/Proxy/Group |
| OCI image | OCI Image Specification; OCI Distribution | Manifest, config, layers | Docker repository có OCI image compatibility từ 3.71; native OCI từ 3.94 |
| OCI image index | OCI Image Index / Docker manifest list | Một tag phục vụ linux/amd64 và linux/arm64 | Kiểm tra index và từng platform |
| OCI artifact | OCI Distribution và artifact metadata | Helm chart, SBOM, signature, attestation | Native OCI repository từ 3.94 |
| OCI referrer | OCI 1.1 Referrers API | SBOM/signature liên kết với subject image digest | Native OCI feature; xác minh endpoint/referrer discovery |

Một **OCI image vẫn là container image**, nhưng một **OCI artifact không nhất thiết là image có thể chạy bằng docker run**. Ví dụ Helm chart có thể được lưu theo OCI; SBOM và attestation có thể được phát hành thành artifact liên kết với image digest; ORAS có thể push/pull artifact tổng quát theo OCI Distribution.

**Docker format tương thích OCI image** không có nghĩa nó hỗ trợ mọi loại OCI artifact, media type, referrer và supply-chain relationship. Khi yêu cầu vượt quá image manifest/layer cơ bản, hãy xác minh native OCI format.

### 3.1. Từ image tag tới digest

Tag như `team/api:1.2.3` là tham chiếu dễ đọc và có thể thay đổi nếu deployment policy cho phép. Digest như `sha256:...` nhận diện nội dung manifest theo bytes. Để kiểm chứng một bản phát hành, lưu:

- Registry host và image path.
- Tag được phát hành.
- Manifest digest và, nếu có, image index digest.
- Platform đã kiểm thử.
- CI build ID, commit, provenance và thời điểm publish.

Không dùng riêng tag `latest` để chứng minh một deploy tái lập được. Với release production, ưu tiên digest đã được kiểm tra hoặc tag bất biến theo chính sách.

## 4. Ma trận phạm vi Docker và OCI theo tính năng

| Tính năng | Docker repository trước 3.71 | Docker repository từ 3.71 | Native OCI từ 3.94 |
|---|:---:|:---:|:---:|
| Docker Registry API V1/V2 | Có theo cấu hình | Có theo cấu hình | Dùng OCI Distribution API; client tương thích có thể tương tác |
| Docker Hosted/Proxy/Group | Có | Có | OCI có Hosted/Proxy/Group riêng |
| OCI image 1.0.0/1.0.1 qua Docker format | Không suy ra | **Có** | Thuộc OCI image handling |
| Multi-architecture images | Kiểm tra theo bản/client | Hỗ trợ manifest lists theo tài liệu Docker | Hỗ trợ OCI image indexes |
| OCI artifact không phải image | Không giả định | Không được bảo đảm chỉ bởi image compatibility | **Mục tiêu của native OCI** |
| OCI 1.1 Referrers API | Không | Không suy ra từ Docker image support | Có theo tài liệu OCI native format |
| SBOM/signature/attestation dạng OCI artifact | Không nên giả định | Không nên giả định | Có thể lưu và phân phối qua native OCI |
| Podman/Helm/ORAS/Cosign/Syft/Crane/Skopeo | Kiểm tra API/format từng tool | Không suy ra hỗ trợ toàn bộ workflow | Được liệt kê là OCI-compatible tools |
| OCI repository recipe riêng | Không | Không | **Có từ 3.94.0** |
| OCI Group writable | Không áp dụng | Không áp dụng | Tài liệu ghi bắt đầu từ **3.99**; không áp dụng cho 3.94–3.98 |

Đây là ma trận **khả năng sản phẩm**, không thay cho kiểm tra instance. Một tính năng có trong release notes có thể còn phụ thuộc edition, license, Cloud/self-hosted, quyền, routing và client. Đặc biệt, không dùng khả năng OCI Group writable được nêu cho 3.99 để thiết kế production trên 3.98.x.

## 5. Xác định version, edition và loại deployment trước khi kết luận

| Dữ liệu | Nơi kiểm tra | Vì sao quan trọng |
|---|---|---|
| Nexus version/build | About/System Information hoặc trang trạng thái instance | Đối chiếu mốc 3.71, 3.83, 3.94, 3.99 |
| Edition/license | Administration/License hoặc trang sản phẩm | OCI availability phụ thuộc edition/deployment |
| Self-hosted hay Cloud | Hợp đồng và cấu hình instance | Cloud và self-hosted khác routing/auth |
| Docker repositories | Repository list/API | Xác định format Docker và type hiện có |
| OCI repositories | Create Repository/API khi version hỗ trợ | Phân biệt native OCI với Docker format |
| Routing mode | Path, connector port, subdomain, reverse proxy | Quyết định URL client |
| Security realms/auth | Security → Realms và repository config | Docker/OCI cần Bearer challenge/token phù hợp |
| Client/tool versions | docker, podman, helm, oras --version | Client có thể không hỗ trợ media type/API cần dùng |

### 5.1. Kiểm tra version từ UI

Đăng nhập bằng tài khoản quản trị được ủy quyền, mở About/System Information hoặc mục version tương ứng. Tên menu có thể khác giữa Classic UI và Nexus One UI. Ghi **full build**, không chỉ ghi “Nexus 3”.

Nexus One UI là trải nghiệm mặc định ở dòng 3.98.x, nhưng chuyển giao diện không tự đổi format repository hoặc data. Khi hướng dẫn menu cũ không giống UI mới, đối chiếu tài liệu theo release và API/Swagger trên server.

### 5.2. Liệt kê repository hiện có qua REST API

Nexus Repository 3 thường cung cấp endpoint liệt kê repository:

```bash
export NEXUS_URL='https://nexus.example.internal'
export NEXUS_USER='repository-auditor'

curl --fail --silent --show-error \
  --user "$NEXUS_USER" \
  "$NEXUS_URL/service/rest/v1/repositories" |
  jq -r '.[] | [.name, .format, .type, (.online | tostring), .url] | @tsv'
```

Đầu ra minh họa:

```text
docker-hosted      docker   hosted   true   https://nexus.example.internal/repository/docker-hosted/
docker-hub-proxy   docker   proxy    true   https://nexus.example.internal/repository/docker-hub-proxy/
docker-all         docker   group    true   https://nexus.example.internal/repository/docker-all/
oci-images         oci      hosted   true   https://nexus.example.internal/repository/oci-images/
oci-upstream       oci      proxy    true   https://nexus.example.internal/repository/oci-upstream/
oci-all            oci      group    true   https://nexus.example.internal/repository/oci-all/
```

Ví dụ trên không phải output của instance thật. Nếu API trả về `format=docker` và `format=oci`, đây là hai loại repository riêng. Endpoint chỉ cho biết **repository đang tồn tại**, không chứng minh toàn bộ type có thể tạo hoặc client push/pull thành công.

### 5.3. Kiểm tra khả năng tạo type

Mở **Settings → Repositories → Create Repository**, chọn format và xem type được cung cấp. Trên bản trước 3.94, không thấy native `oci` recipe phù hợp với mốc tính năng. Trên 3.94+, nếu format không xuất hiện, kiểm tra build/edition/license, Cloud/self-hosted, privilege quản trị và UI/API đúng phiên bản.

Không tạo repository bằng cách giả lập payload API của bản mới trên server cũ. Dùng tài liệu Swagger của chính instance và khả năng được công bố cho build hiện tại.

## 6. Docker repository: Hosted, Proxy và Group

Docker format đã có trước mốc native OCI. Ba type phục vụ các hướng dữ liệu khác nhau:

| Type | Tác dụng | Ví dụ | Hành động client |
|---|---|---|---|
| **Hosted** | Lưu image do tổ chức/CI publish | docker-releases | docker push và docker pull |
| **Proxy** | Cache image từ registry upstream | docker-hub-proxy | docker pull; Nexus truy cập remote khi cần |
| **Group** | Gom Hosted + Proxy thành endpoint consume | docker-public | Thường dùng docker pull |

Hosted thường là đích publish nội bộ; Proxy cache Docker Hub, ECR hoặc registry khác; Group cung cấp URL tải chung cho developer và cluster. Đừng suy rằng Group có thể push chỉ vì nó chứa Hosted. Mô hình phổ biến là **push vào Hosted, pull qua Group**.

### 6.1. Docker Hosted

Hosted lưu image do đội phát triển hoặc pipeline tạo:

1. Tạo Docker Hosted repository.
2. Chọn blob store đủ capacity; xác định deployment policy và khả năng redeploy tag.
3. Chọn routing mode và connector phù hợp.
4. Cấp role push cho CI và role pull cho consumer.
5. Thử push image canary, ghi digest, rồi pull lại bằng danh tính chỉ đọc.

Sonatype mô tả Docker Hosted như private registry. Docker client có thể push/pull trực tiếp hoặc thông qua Docker Group. Một số cấu hình có tùy chọn **Disable redeploy** và **Allow redeploy only on latest tag**. Kiểm tra ý nghĩa chính xác trên build đang dùng; không để tag production bị ghi đè ngoài quy trình release.

### 6.2. Docker Proxy

Với Docker Hub, remote storage phổ biến là:

```text
https://registry-1.docker.io
```

Chọn Docker index phù hợp (Use Docker Hub hoặc custom index), cấu hình remote credentials nếu upstream private và thiết lập outbound network/TLS. Proxy tới Amazon ECR hoặc registry private có yêu cầu credential riêng; tài liệu 3.94.x công bố hỗ trợ proxy private Amazon ECR bằng Docker repositories. Kiểm tra đúng feature/version thay vì sao chép cấu hình Docker Hub.

Proxy không biến image upstream thành artifact do tổ chức sở hữu. Khi dùng image third-party trong production, ghi lại nguồn, digest, license/security result và chính sách cập nhật.

### 6.3. Docker Group

Group gom nhiều member cùng Docker format:

```text
docker-public
  ├── docker-hosted
  └── docker-hub-proxy
```

Thứ tự member có thể ảnh hưởng image trùng tên và nguồn client nhận được. Nếu Hosted và Proxy cùng chứa team/api:1.2.3, cần xác định ưu tiên và digest rõ ràng. Tránh để public upstream cung cấp cùng namespace với image nội bộ.

## 7. Docker Registry API và định tuyến

Docker client dùng Registry API qua endpoint /v2/. Docker có quy tắc tên registry, namespace và image path riêng; không thể coi đường URL Docker giống URL artifact Maven.

| Phương pháp | Cách hoạt động | Mốc/điều kiện |
|---|---|---|
| **Path-based routing** | Tên repository nằm trong image path | **New in 3.83.0** |
| **Port connector** | Mỗi Docker repository/group có host port riêng | Cần connector, firewall và TLS |
| **Subdomain routing** | Subdomain xác định repository | DNS/TLS/reverse proxy phải route đúng |
| **Reverse proxy redirects** | Reverse proxy map hostname/path tới connector | Phải kiểm tra header, redirect và TLS |

Tài liệu Sonatype ghi **Nexus Repository Cloud chỉ hỗ trợ path-based routing**; self-hosted hỗ trợ path-based, subdomain và port routing tùy cấu hình. Không copy cách định tuyến self-hosted bằng port sang Cloud.

### 7.1. Path-based routing

Ví dụ URL:

```text
registry.example.internal/repository/docker-public/team/api:1.2.3
```

Lệnh minh họa cho instance đã bật path-based routing:

```bash
docker login registry.example.internal
docker pull registry.example.internal/repository/docker-public/library/alpine:3.20
docker tag local-api:1.2.3 registry.example.internal/repository/docker-hosted/team/api:1.2.3
docker push registry.example.internal/repository/docker-hosted/team/api:1.2.3
```

Hosted push và Group pull được thể hiện riêng. URL này không áp dụng cho mọi instance.

### 7.2. Port connector hoặc subdomain

Ví dụ:

```text
docker-public.example.internal:18443/team/api:1.2.3
docker-hosted.example.internal/team/api:1.2.3
```

Khi dùng connector, Docker client thấy host và port là registry. Không thêm /repository/docker-hosted/ nếu routing mode không yêu cầu path này. Reverse proxy, certificate SAN, DNS, port exposure và WWW-Authenticate header phải nhất quán. Docker daemon có thể cache credential theo registry host/port; docker login sai hostname là nguyên nhân thường gặp của lỗi xác thực.

### 7.3. Path routing không phải thay đổi format

Mốc 3.83 bổ sung cách truy cập Docker repository qua path. Nó **không tạo native OCI format**, không thay thế Docker Registry API, cũng không đổi ý nghĩa Hosted/Proxy/Group. Khi chuyển từ port/subdomain sang path-based, tạo repository/Group mới hoặc cutover có kế hoạch theo hướng dẫn Sonatype; không trộn các kiểu routing trong cùng cấu hình client nếu sản phẩm không hỗ trợ.

## 8. Docker authentication, TLS và quyền push/pull

Docker client thường thực hiện Bearer-token authentication:

1. Client gọi registry endpoint.
2. Registry có thể trả 401 Unauthorized cùng WWW-Authenticate challenge.
3. Client truy cập token service theo challenge và xin token scope phù hợp.
4. Client retry request tới registry với Bearer token.

Vì vậy, **401 đầu tiên tại /v2/ có thể là challenge hợp lệ**, không phải lỗi đăng nhập cuối cùng. Dùng Docker client thật để kiểm tra; không chỉ gọi curl /v2/ rồi kết luận.

Đối với Docker repository, **Docker Bearer Token Realm** cần được enable khi sử dụng xác thực Docker client. Cấp quyền:

| Vai trò | Hành động | Quyền dự kiến |
|---|---|---|
| Developer/cluster | Pull image từ Group | read/browse theo repository và policy |
| CI build | Push image vào Hosted | add/edit phù hợp trên Hosted |
| Release bot | Publish tag release | Scoped write và policy immutability |
| Auditor | Xem image metadata | Read-only |
| Nexus admin | Quản trị repository/realm | Chỉ người vận hành được ủy quyền |

Không cấp nx-admin cho mọi runner. Docker login credential phải lấy từ secret manager, không commit vào Dockerfile, compose file, shell history hoặc build log.

### 8.1. TLS

- Dùng HTTPS với chứng chỉ mà Docker daemon/Podman tin cậy.
- SAN phải khớp hostname registry và port/path route thực tế.
- Nếu dùng private CA, phân phối CA qua cơ chế quản trị OS/container runtime; không tắt TLS validation trong production.
- Không dựa vào --insecure-registry để bỏ qua cấu hình chứng chỉ; Sonatype cảnh báo flag này có thể gây implementation issues và không được hỗ trợ như một cách xử lý TLS.
- Nếu reverse proxy terminate TLS, bảo đảm upstream scheme, host, forwarded headers và challenge URL đúng endpoint công khai.

### 8.2. Kiểm thử Docker read/write

Ví dụ với registry canary đã cấu hình:

```bash
docker login registry.example.internal
docker pull registry.example.internal/repository/docker-public/library/alpine:3.20
docker tag local-test:1.0 registry.example.internal/repository/docker-hosted/team/cache-test:1.0
docker push registry.example.internal/repository/docker-hosted/team/cache-test:1.0
docker pull registry.example.internal/repository/docker-public/team/cache-test:1.0
```

Lệnh push chỉ chạy trên Hosted thử nghiệm được phép. Sau push, lưu digest và xác minh qua Group. Thử bằng user chỉ đọc: pull phải thành công, push phải bị từ chối.

## 9. Native OCI repository từ Nexus 3.94.0

Từ **3.94.0**, Nexus bổ sung **OCI repository format riêng**. Tài liệu Sonatype mô tả việc triển khai OCI Distribution Specification và hỗ trợ Hosted/Proxy/Group cùng OCI-compatible tools như Docker, Podman, Helm, ORAS, Cosign, Syft, Crane và Skopeo.

Native OCI hữu ích khi nhu cầu vượt khỏi lưu image:

- Proxy image/artifact từ OCI registry bên ngoài.
- Hosted image/artifact do developer và CI publish.
- Group expose nhiều Hosted/Proxy qua một endpoint.
- Lưu Helm charts, SBOM, signature, attestation và OCI artifacts khác.
- Hỗ trợ multi-architecture image index.
- Referrers API giúp discover artifact gắn với subject image.
- Tag immutability bảo vệ tag Hosted khỏi bị ghi bằng nội dung khác theo policy.

### 9.1. Ba type native OCI

| Type | Vai trò | Ví dụ |
|---|---|---|
| **OCI Hosted** | Lưu nội dung OCI do tổ chức publish | oci-releases |
| **OCI Proxy** | Cache từ OCI registry remote | oci-upstream |
| **OCI Group** | Gộp Hosted và Proxy thành endpoint | oci-public |

Nexus OCI Hosted có thể áp dụng immutability cho tag. OCI Group đưa nhiều kho tới một URL; nhưng **khả năng writable OCI Group chỉ được tài liệu nêu bắt đầu ở 3.99**. Với 3.94–3.98, mô hình tiêu chuẩn vẫn là publish vào Hosted và consume qua Group. Không cấu hình CI push qua Group trên bản cũ nếu documentation không xác nhận.

### 9.2. Edition và deployment

Tài liệu OCI ghi native OCI có trong **Community và Pro self-hosted**, và Nexus Repository Cloud:

| Triển khai | Routing | Authentication |
|---|---|---|
| Self-hosted | Path-based, subdomain và port routing theo cấu hình | User token, username/password; anonymous có thể bật theo policy |
| Nexus Repository Cloud | **Path-based routing** | **Mọi client access yêu cầu authentication** |

Kiểm tra hợp đồng/edition và Create Repository trên instance thực tế, không suy từ license của một môi trường khác.

### 9.3. OCI Distribution và Referrers API

OCI client giao tiếp qua Distribution API, thường bắt đầu từ /v2/. OCI 1.1 Referrers API cho phép khám phá artifact liên kết với một subject digest:

```text
Image subject:
  registry.example/team/api@sha256:<manifest-digest>

Referrer artifacts:
  SBOM
  Signature
  Attestation
```

Referrer không thay thế image layers. Nó bổ sung artifact gắn với digest của image. Kiểm thử phải xác nhận:

1. Image manifest và digest có thể đọc được.
2. Artifact referrer được publish với đúng subject digest.
3. Client gọi referrers discovery endpoint và tìm được artifact.
4. Signature/attestation thực sự verify được theo trust policy; việc thấy artifact trong Nexus chưa chứng minh chữ ký hợp lệ.

Nếu chỉ dùng Docker CLI và chạy docker pull, bạn mới kiểm tra một phần luồng image, chưa chứng minh SBOM/signature/referrer workflow.

## 10. Kết nối OCI-compatible client

OCI client sử dụng registry endpoint và Bearer-token handshake. Client thường tự thực hiện challenge sau khi đăng nhập; credential được lưu trong Docker config hoặc file auth của tool. Trong runner cô lập, dùng tài khoản/token có quyền tối thiểu và không in file cấu hình auth ra log.

### 10.1. Podman

Podman có thể đăng nhập và pull image từ OCI registry:

```bash
podman login registry.example.internal
podman pull registry.example.internal/oci-public/team/api:1.2.3
podman image inspect registry.example.internal/oci-public/team/api:1.2.3
```

Đường dẫn chỉ là ví dụ path-based; dùng routing mode đã cấu hình. Đối với Cloud, endpoint phải là path-based và client phải xác thực. Lưu digest từ inspect để so sánh với build manifest.

### 10.2. ORAS

ORAS phù hợp cho artifact OCI không nhất thiết là container image. Ví dụ:

```bash
oras login registry.example.internal
oras push registry.example.internal/oci-hosted/team/release-bundle:1.0.0 \
  ./sbom.spdx.json:application/spdx+json \
  ./release-notes.txt:text/plain
oras pull registry.example.internal/oci-hosted/team/release-bundle:1.0.0
```

Đây là ví dụ concept; media type, tên artifact, quyền và CLI version phải khớp workflow. Với Nexus native OCI, xác minh Create Hosted OCI, upload/pull qua API, rồi kiểm tra asset/referrer trong UI/API thích hợp. Không kỳ vọng lệnh ORAS hoạt động đúng với Docker repository cũ chỉ vì server chấp nhận OCI image manifest.

### 10.3. Helm OCI chart

Helm có thể lưu chart trong OCI registry:

```bash
helm registry login registry.example.internal
helm push ./payments-1.2.3.tgz oci://registry.example.internal/oci-hosted/helm
helm pull oci://registry.example.internal/oci-public/helm/payments --version 1.2.3
```

Tên repo/path minh họa. Chart phải được package và target namespace/path đúng quy tắc Helm OCI. Helm OCI chart là artifact OCI; không coi nó là Docker image có thể chạy.

### 10.4. Cosign và Syft

Trong pipeline supply chain, công cụ như Cosign có thể ký image theo digest; Syft có thể tạo SBOM. Native OCI repository hỗ trợ lưu/discover supply-chain artifacts theo khả năng OCI 1.1:

```bash
# Ví dụ tạo SBOM từ image digest trong CI.
syft registry.example.internal/oci-public/team/api@sha256:<digest> \
  -o spdx-json=sbom.spdx.json

# Ví dụ kiểm tra chữ ký theo public key/trust policy đã được phân phối.
cosign verify --key cosign.pub \
  registry.example.internal/oci-public/team/api@sha256:<digest>
```

Các lệnh tùy version Cosign/Syft và cấu hình keyless/key-based của tổ chức. Nếu Cosign ký/publish referrer, cần đảm bảo registry endpoint và API referrers tương thích. Một file SBOM có thể được upload như artifact, nhưng để được khám phá tự động như **referrer gắn với subject image**, phải dùng quy trình OCI referrer thích hợp. Chỉ tải được image bằng Docker không chứng minh điều đó.

### 10.5. Skopeo và Crane

Skopeo/Crane có thể copy hoặc inspect image giữa registry. Đây là công cụ hữu ích cho migration/canary:

```bash
skopeo inspect docker://registry.example.internal/oci-public/team/api:1.2.3

crane digest registry.example.internal/oci-public/team/api:1.2.3
```

Kiểm tra tool version, media type và auth config. Khi chuyển image từ registry cũ sang mới, so sánh manifest digest theo đúng manifest/platform; một thao tác convert media type hoặc copy multi-arch index có thể làm digest thay đổi hợp lệ nhưng phải có biên bản.

## 11. Kiểm tra multi-architecture image

Một image tag có thể trỏ tới manifest đơn cho một platform hoặc **manifest list/image index** chứa nhiều platform. Với Kubernetes cluster khác kiến trúc, một tag chung cần chứa manifest đúng cho từng node.

| Thành phần | Câu hỏi kiểm tra |
|---|---|
| OCI index/Docker manifest list | Tag trả về index hay chỉ manifest đơn? |
| Platform descriptor | Có linux/amd64, linux/arm64 hoặc platform tổ chức cần không? |
| Child manifest | Mỗi platform có manifest hợp lệ không? |
| Layer blobs | Mỗi child manifest tham chiếu layer có thể tải không? |
| Digest | Index digest và child manifest digest có đúng với release record không? |
| Client/runtime | Docker, Podman, containerd/CRI-O có chọn đúng platform không? |

Ví dụ inspect manifest với Docker CLI:

```bash
docker manifest inspect registry.example.internal/repository/docker-public/team/api:1.2.3
```

Output minh họa có thể chứa platform:

```json
{
  "manifests": [
    {
      "platform": {"architecture": "amd64", "os": "linux"},
      "digest": "sha256:<amd64-manifest-digest>"
    },
    {
      "platform": {"architecture": "arm64", "os": "linux"},
      "digest": "sha256:<arm64-manifest-digest>"
    }
  ]
}
```

Với OCI index, dùng công cụ hỗ trợ OCI để inspect tương ứng. Một pull trên máy amd64 thành công chưa chứng minh arm64 manifest và layers được cache/serve. Test tối thiểu từng platform quan trọng bằng runner hoặc builder phù hợp.

## 12. Docker và OCI repository routing: các khác biệt cần xác minh

| Chủ đề | Docker repository | Native OCI repository |
|---|---|---|
| API | Docker Registry API V1/V2 | OCI Distribution Specification |
| Image compatibility | OCI image 1.0.0/1.0.1 từ 3.71 theo Docker repository docs | OCI images trong native OCI workflow |
| Routing | Path-based từ 3.83, port connector, subdomain trên self-hosted | Path-based, port và subdomain trên self-hosted; Cloud path-based |
| Client | Docker CLI/daemon, một số OCI-compatible clients tùy use case | Docker, Podman, Helm, ORAS, Cosign, Syft, Crane, Skopeo |
| Non-image artifacts | Không giả định | Helm, SBOM, signatures, attestations và artifact khác |
| Group writable | Không giả định; phụ thuộc format/feature | Tài liệu nêu từ 3.99; kiểm tra version |
| Auth | Docker Bearer Token Realm và registry auth flow | OCI bearer-token handshake, user token/username/password |

**Không trộn hai định tuyến một cách tùy tiện.** Một host/path có thể được reverse proxy map tới Docker Group nhưng không map tới OCI Group. Ghi rõ hostname, port, repository type và format trong tài liệu vận hành.

### 12.1. Ví dụ phân tách endpoint trong kiến trúc

```text
Docker:
  push: registry.example.internal/repository/docker-hosted/team/api:1.2.3
  pull: registry.example.internal/repository/docker-public/team/api:1.2.3

OCI:
  push: registry.example.internal/oci-hosted/team/sbom:1.2.3
  pull: registry.example.internal/oci-public/team/sbom:1.2.3
```

Các URL là quy ước minh họa. URL thực tế phụ thuộc path-based/port/subdomain routing, reverse proxy và Nexus edition. Không copy path minh họa mà chưa tạo repository/connector và chưa kiểm tra endpoint.

## 13. Migration và upgrade: tránh coi OCI native là đổi nhãn Docker

Nâng từ phiên bản cũ lên 3.94+ không tự biến Docker repository thành native OCI repository. **Docker và OCI là các format khác nhau**; migration cần xác định mục tiêu, dữ liệu, routing và consumer.

### 13.1. Khảo sát trước migration

1. Ghi Nexus version/build, edition, database, deployment type và topology.
2. Liệt kê Docker Hosted/Proxy/Group, connector, remote URL, member order, blob store, permission, deployment policy và tag usage.
3. Xác định image nào chỉ cần Docker Registry workflow; image nào cần OCI referrers/SBOM/signatures hoặc Helm OCI.
4. Thu thập image digest, tag, manifest/index, platform và dữ liệu cần giữ.
5. Lập danh sách consumer: Docker Engine, Kubernetes/containerd, Podman, Helm, ORAS, Cosign, scanner và mirror khác.
6. Đọc release notes của cả bản hiện tại và bản target, phần Known Issues/Upgrade Guidance.
7. Xác nhận edition/license và khả năng native OCI trên target.

### 13.2. Tạo OCI repository song song trên staging

Không ghi đè Docker Hosted/Proxy để “chuyển thành OCI”. Trên staging:

- Tạo OCI Hosted, OCI Proxy và OCI Group theo nhu cầu.
- Cấu hình route/TLS/auth/roles.
- Copy một số image và artifact canary; giữ digest/manifest metadata.
- Thử Docker/Podman pull image, Helm pull chart, ORAS pull artifact, Cosign/Syft referrer flows.
- Kiểm tra multi-arch, signature verification và Group member order.
- So sánh bytes, digest, metadata và quyền giữa hệ thống cũ/mới.

Migration có thể dùng Skopeo, Crane, ORAS hoặc công cụ được hỗ trợ để copy. Xác nhận command bảo toàn manifest list/index, annotations, media type, referrers và artifact association theo yêu cầu. Một số công cụ có chế độ convert schema/media type; ghi nhận nếu digest thay đổi.

### 13.3. Cutover và rollback

1. Chọn cửa sổ release, xác định source of truth và freeze push trong khoảng cutover nếu cần.
2. Đồng bộ bản cuối, kiểm tra manifest/digest, tags, permissions và policy.
3. Cập nhật Kubernetes image references, Helm registry URLs, CI push targets và client configuration.
4. Rollout canary workloads trước, theo dõi pull latency, 401/403/404, image digest và node platform.
5. Sau khi đạt ngưỡng, chuyển consumer theo đợt; giữ đường Docker cũ theo thời hạn đã thống nhất.
6. Nếu rollback, trả client về endpoint cũ; không xóa OCI repository/blobs trong lúc điều tra.

Nâng cấp Nexus có thể cần database migration; không hạ version bằng cách chép ngược thư mục data hoặc database. Thực hiện rollback theo tài liệu Sonatype của đúng release và bản backup nhất quán.

## 14. Kiểm thử theo phiên bản: quy trình quyết định

| Bước | Câu hỏi | Bằng chứng |
|---|---|---|
| 1. Version | Build có phải từ 3.71, 3.83 hay 3.94 trở lên? | About/System Information và release notes |
| 2. Edition | Có hỗ trợ feature trong license/deployment này không? | License/Feature Matrix và UI Create Repository |
| 3. Format | Đang dùng Docker hay OCI? | Repository API/UI và format field |
| 4. Type | Hosted, Proxy, Group có xuất hiện không? | Create Repository và repository list |
| 5. Routing | Client URL dùng path, port hay subdomain? | Repository configuration, DNS, ingress/reverse proxy |
| 6. Auth | Bearer challenge/token có hợp lệ không? | docker login/OCI client, realm, role |
| 7. Protocol | API/media type/client workflow có phù hợp không? | Registry/OCI request, client output, server logs |
| 8. Data | Digest, index, layers, referrers có nhất quán không? | Manifest inspect, digest, SBOM/signature verification |
| 9. Policy | Tag immutability, cleanup, retention và permission đúng không? | Repository policy và negative tests |
| 10. Release gate | Đã có consumer smoke test cho mọi platform/tool? | CI report, deployment evidence, approval |

### 14.1. Bộ smoke test tối thiểu cho Docker

- Login bằng user được phép.
- Pull một image đã cache và một image cold từ Proxy.
- Push một image canary vào Hosted.
- Pull canary qua Group.
- Dùng user chỉ đọc thử push và xác nhận bị từ chối.
- Kiểm tra digest, manifest list và platform cần thiết.
- Test TLS, DNS, port/path route và Bearer challenge.

### 14.2. Bộ smoke test tối thiểu cho native OCI

- Tạo/kiểm tra OCI Hosted, Proxy và Group trên Nexus 3.94+.
- Push/pull image với OCI-compatible client.
- Push/pull một OCI artifact không phải image bằng ORAS hoặc công cụ phù hợp.
- Kiểm tra Helm chart nếu workload cần.
- Kiểm tra Referrers API, SBOM và signature/attestation association.
- Verify signature theo trust policy; không chỉ đếm object.
- Test multi-architecture image index.
- Kiểm tra Group read path; nếu cần Group write, xác nhận bản đủ mới (mốc tài liệu 3.99).

## 15. Chẩn đoán lỗi phổ biến

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
|---|---|---|
| Không thấy OCI format trong Create Repository | Nexus trước 3.94, edition/deployment hoặc quyền | Xác minh build, edition, release notes và admin privilege |
| Docker pull được nhưng ORAS push artifact lỗi | Docker repository chỉ có OCI image compatibility, chưa có native OCI artifact workflow | Kiểm tra OCI format từ 3.94 và endpoint đúng |
| OCI Group không nhận push | Version chưa có writable Group hoặc workflow không hỗ trợ | Dùng OCI Hosted; xác minh mốc 3.99 trên build tương lai |
| Docker client trả 401 tại /v2/ | Bearer challenge hoặc auth chưa hoàn tất | Xem WWW-Authenticate, Docker Bearer Token Realm, token service và client login |
| Push nhận 403 | Thiếu add/edit, deployment policy hoặc repository scope | Kiểm tra role trên đúng Hosted |
| Pull nhận 404 | Sai path/route/tag, Group thiếu member hoặc tag chưa publish | Kiểm tra repository format, routing, member và manifest |
| Pull từ Cloud qua port connector lỗi | Cloud chỉ hỗ trợ path-based routing | Chuyển endpoint sang path-based |
| Docker login thành công nhưng push sai repo | Host/port hoặc route không trỏ đúng connector | Xác minh image reference và routing mode |
| Multi-arch image chỉ chạy trên amd64 | Index thiếu arm64 hoặc layer/manifest platform lỗi | Inspect index và test từng architecture |
| Image tag hiện nhưng digest sai | Mutable tag, upstream/member conflict hoặc redeploy | So manifest digest, Group order, immutability |
| SBOM có upload nhưng không thấy qua Referrers | Artifact không được gắn subject digest đúng cách hoặc dùng Docker repo | Kiểm tra OCI 1.1 Referrers API và native OCI workflow |
| Cosign verify thất bại | Signature không đúng digest/key/identity/trust policy | So subject digest, key/identity và provenance |
| Docker V1 search/client lỗi | V1 fallback chưa bật hoặc client cũ | Bật V1 chỉ khi cần; ưu tiên client V2 hiện đại |
| TLS handshake/PKIX lỗi | CA không trust, SAN sai, reverse proxy route sai | Sửa certificate chain và hostname; không bỏ TLS verify |
| Upgrade xong Browse có image nhưng pull hỏng | Route, permissions, tag/manifest metadata hoặc format behavior đổi | Chạy Docker regression, xem release notes và server logs |
| OCI feature có trong docs nhưng không dùng được | Chưa đúng edition/build, authentication hoặc routing | Xác minh bằng instance, không suy từ tài liệu marketing |

Phân biệt status: 401 đầu tiên có thể là challenge; 403 thường là permission; 404 có thể là sai path/tag; 429 có thể do rate limit; 5xx có thể là service/upstream. Ghi request ID, endpoint đã che secret, Nexus build, client version và digest. Không ghi token, Docker config auth hoặc header Authorization.

## 16. Bài thực hành: chọn Docker hay native OCI

**Bối cảnh:** tổ chức hiện chạy Nexus 3.88.x self-hosted. Các team dùng Docker để pull image từ Docker Hub Proxy và push image vào Docker Hosted. Nhóm Platform muốn bổ sung SBOM và signature gắn với image digest, đồng thời dùng Helm chart OCI và Podman. Họ đang cân nhắc nâng cấp lên dòng 3.94+.

### Nhiệm vụ A — xác định phạm vi phiên bản

1. 3.88.x có path-based routing Docker theo mốc 3.83 không?
2. 3.88.x có hỗ trợ OCI image specification 1.0.0/1.0.1 qua Docker repository theo mốc 3.71 không?
3. 3.88.x có native OCI repository format không?
4. Tại sao Docker pull thành công ở 3.88.x chưa chứng minh được OCI Referrers API/SBOM workflow?
5. Trên 3.94.x, có thể tạo OCI Hosted/Proxy/Group không?
6. Có nên giả định OCI Group writable trên 3.98.x không?

### Nhiệm vụ B — thiết kế kiến trúc

Đề xuất:

- Giữ Docker Hosted/Proxy/Group cho các workload Docker hiện có trong thời gian chuyển tiếp.
- Nâng staging lên bản hỗ trợ native OCI, sau đó tạo OCI Hosted/Proxy/Group riêng.
- Chọn registry URL/routing phù hợp self-hosted; cấu hình TLS và Bearer token.
- Dùng OCI Hosted cho CI push theo workflow chuẩn; Group cho consumer pull.
- Chọn ORAS/Helm/Cosign/Syft để kiểm tra các artifact OCI, không chỉ dùng Docker CLI.

### Nhiệm vụ C — kiểm chứng

1. Publish một image multi-arch canary và lưu index digest.
2. Pull bằng Docker và Podman từ Group.
3. Publish một OCI SBOM artifact gắn với subject digest.
4. Kiểm tra Referrers API có discover được artifact không.
5. Verify signature theo public key/trust policy.
6. Pull Helm chart OCI bằng Helm.
7. Thử role âm tính: user chỉ đọc không được push.
8. Ghi kết quả theo từng version, format và client.

### Nhiệm vụ D — đánh giá kết quả

Giả sử:

| Test | Kết quả | Kết luận |
|---|---|---|
| Docker pull trên 3.88 | PASS | Docker workflow hiện tại hoạt động |
| OCI image manifest qua Docker format 3.88 | PASS | Phù hợp OCI image compatibility mốc 3.71 |
| ORAS push SBOM lên Docker Hosted 3.88 | FAIL | Không chứng minh native OCI artifact capability |
| ORAS push/pull trên OCI Hosted 3.94 | PASS | Native OCI path hoạt động cho artifact đó |
| OCI Group push trên 3.98 | FAIL | Không kỳ vọng writable Group trước mốc tài liệu 3.99 |
| Cosign verify | FAIL | Cần điều tra signature/key/subject digest, không thể kết luận do repository ngay |

**Đáp án định hướng:** 3.88 có Docker API và hỗ trợ OCI image 1.0.0/1.0.1 qua Docker format; native OCI mới từ 3.94. Một test Docker pull không chứng minh OCI 1.1 Referrers/SBOM. Với 3.94–3.98, push vào OCI Hosted và pull qua Group; writable OCI Group cần xác minh từ 3.99 trở lên.

**Tiêu chí đạt:** người học nêu đúng mốc, phân biệt image compatibility với artifact/referrer support, chọn endpoint và client đúng, kiểm tra digest và quyền, có kế hoạch rollout/rollback.

## 17. Mẫu biên bản xác định phạm vi hỗ trợ

| Trường | Giá trị cần ghi |
|---|---|
| Môi trường | Staging/Production, region/node |
| Nexus version/build | Full version |
| Edition/deployment | Community/Pro; Self-hosted/Cloud |
| Docker format | Có/Không; Hosted/Proxy/Group khả dụng |
| Docker API | V1/V2 config và client test |
| OCI image qua Docker | Có/Không; kiểm tra spec/client |
| Native OCI format | Có/Không; mốc 3.94+ |
| OCI type | Hosted/Proxy/Group hiện có |
| OCI Group writable | Không áp dụng / có theo build đã xác minh; không suy trước 3.99 |
| Routing | Path/Port/Subdomain; URL đã che thông tin nhạy cảm |
| Auth/TLS | Realm, role, certificate/CA và client login |
| Image evidence | Tag, digest, manifest/index, platforms |
| OCI artifact evidence | Media type, subject digest, referrer list, signature/SBOM |
| Clients | Docker/Podman/Helm/ORAS/Cosign/Syft versions |
| Regression | Pull/push, negative permissions, multi-arch, cold/warm proxy |
| Rollback | Endpoint cũ, cutover, owner và thời hạn giữ |
| Kết luận | Supported / Partially supported / Not supported / Not verified |

### Checklist production

- [ ] Đã ghi full Nexus version/build, edition và deployment type.
- [ ] Phân biệt Docker Registry API với OCI image compatibility và native OCI format.
- [ ] Đối chiếu mốc 3.71, 3.83 và 3.94 với release notes của instance.
- [ ] Không giả định native OCI Group writable trước mốc 3.99.
- [ ] Đã xác minh Docker/OCI Hosted, Proxy, Group trong UI/API Create Repository.
- [ ] Routing mode, hostname/port, TLS, reverse proxy và challenge URL nhất quán.
- [ ] Docker Bearer Token Realm và OCI authentication hoạt động với role tối thiểu.
- [ ] Push vào Hosted và pull qua Group được kiểm thử bằng client thật.
- [ ] Multi-architecture index và từng platform được xác minh.
- [ ] OCI artifact/referrers/SBOM/signature được test riêng nếu use case cần.
- [ ] Signature được verify theo trust policy, không chỉ kiểm tra file tồn tại.
- [ ] Đã xem tag immutability, retention, cleanup và backup.
- [ ] Đã đọc Known Issues/Upgrade Guidance và có rollback/migration plan.
- [ ] Biên bản lưu version, endpoint, digest, tool version và evidence không chứa secret.

## 18. Tài liệu tham khảo chính thức

1. [Sonatype — Docker Registry](https://help.sonatype.com/en/docker-registry.html): Docker Registry API V1/V2, routing, OCI image specification 1.0.0/1.0.1 trong Docker repository từ 3.71.
2. [Sonatype — OCI Repositories](https://help.sonatype.com/en/oci-repositories.html): native OCI format, OCI Distribution, Hosted/Proxy/Group, edition, Referrers API và routing.
3. [Sonatype — Configure OCI Repository](https://help.sonatype.com/en/configure-oci-repository.html): OCI client authentication, /v2 endpoint và Bearer handshake.
4. [Sonatype — Create OCI Repository](https://help.sonatype.com/en/create-oci-repository.html): tạo native OCI Hosted/Proxy/Group.
5. [Sonatype — Proxy Repository for Docker](https://help.sonatype.com/en/proxy-repository-for-docker.html): cấu hình Docker Proxy và Docker Hub upstream.
6. [Sonatype — Hosted Repository for Docker](https://help.sonatype.com/en/hosted-repository-for-docker.html): push/pull, deployment policy và redeploy tag.
7. [Sonatype — Grouping Docker Repositories](https://help.sonatype.com/en/grouping-docker-repositories.html): Docker Group members và endpoint.
8. [Sonatype — Nexus Repository 3.94.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-94-0-release-notes.html): native OCI format, Docker management/performance và connector improvements.
9. [Sonatype — 2026 Self-Hosted Release Notes](https://help.sonatype.com/en/nexus-repository-2026-release-notes.html): release timeline, edition và Known Issues/Upgrade Guidance.
10. [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): registry API và referrer discovery.
11. [OCI Image Specification](https://github.com/opencontainers/image-spec): manifest, config, layers và image index.
12. [Docker Registry HTTP API V2](https://distribution.github.io/distribution/spec/api/): Docker Registry endpoints và authentication flow.

**Ghi nhớ:** Nexus hỗ trợ Docker Registry API từ các bản Docker repository cũ; Docker repository hỗ trợ OCI image specification 1.0.0/1.0.1 từ **3.71**; path-based Docker routing xuất hiện từ **3.83**; còn **native OCI repository format bắt đầu từ 3.94** với Hosted/Proxy/Group và supply-chain artifact capabilities. Hãy ghi riêng ba kết luận này, kiểm tra edition/deployment/client/routing, và dùng đúng test Docker hoặc OCI để chứng minh phạm vi hỗ trợ trên instance thực tế.
