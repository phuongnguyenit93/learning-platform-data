# Chọn nguồn image đáng tin cậy và kiểm tra cập nhật bảo mật trong Docker Compose

Khi dựng ứng dụng nhiều container bằng Docker Compose, file `compose.yaml` thường chỉ định image cho frontend, API, PostgreSQL, Redis, message broker và công cụ kiểm thử. Mỗi image là một tập hợp chương trình, thư viện, công cụ hệ thống và metadata được đưa vào môi trường chạy. **Một YAML hợp lệ và một container đang `healthy` không chứng minh image đáng tin hoặc không có lỗ hổng bảo mật.** Nếu image đến từ nhầm publisher, dùng tag bị thay đổi âm thầm hoặc chứa thành phần chưa được vá, toàn bộ stack có thể mang rủi ro ngay từ trước khi ứng dụng phục vụ request.

Ví dụ, hai khai báo `image: nginx:stable-alpine` và `image: random-account/nginx:stable-alpine` **không có cùng nguồn tin cậy**. Cả hai có thể cùng chạy Nginx và trả HTTP 200, nhưng khác repository, người phát hành, quy trình cập nhật và khả năng xác minh nguồn gốc. Tương tự, tag `stable-alpine` là một tên **có thể được cập nhật để trỏ sang manifest mới**; một container đã tạo từ image cũ không tự được thay bằng image mới khi registry thay đổi.

Bài này thuộc chương **Bảo mật ứng dụng Compose** của module **DEVOPS_DOCKER_COMPOSE**. Bạn sẽ học cách đánh giá **nguồn image**, **phiên bản/digest**, **chứng cứ provenance/chữ ký**, **SBOM**, **kết quả quét CVE**, **lịch cập nhật**, rồi tổ chức quy trình kiểm tra và cập nhật Compose có thể lặp lại. Lab sử dụng hai Docker Official Images để minh họa việc kiểm kê, pull, kiểm tra digest, chạy smoke test và xác minh một container đã thực sự được tạo từ phiên bản mong muốn.

> **Phạm vi:** đây là hướng dẫn kiểm soát rủi ro supply chain cho development, integration test và CI. Không có một dấu kiểm, scanner hoặc tag nào bảo đảm image “an toàn tuyệt đối”. Các lệnh quét có thể cần công cụ/phần quyền riêng và kết quả CVE thay đổi theo ngày; bài không đưa ra số lượng CVE hiện hành chưa được xác minh.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **Docker Official Image**, image của **Verified Publisher**, image từ **private registry** và image không rõ người duy trì.
2. Kiểm tra tên registry, namespace, repository, publisher và quy trình cập nhật trước khi đưa image vào Compose.
3. Giải thích điểm khác nhau giữa **tag có thể thay đổi**, **image digest bất biến theo nội dung** và **image ID/container ID**.
4. Biết cách đọc metadata của image, kiểm tra manifest nhiều kiến trúc và lưu dấu vết của image đã triển khai.
5. Phân biệt **chữ ký/provenance**, **SBOM** và **quét lỗ hổng**: chúng bổ sung cho nhau chứ không thay thế nhau.
6. Thiết kế chính sách đánh giá CVE theo mức độ, bối cảnh sử dụng, bản vá khả dụng và thời hạn xử lý.
7. Chạy đúng quy trình `pull → xác minh → scan → test → up/recreate → quan sát`, không nhầm cập nhật tag trên registry với cập nhật container đang chạy.
8. Đối chiếu với service có `build:`: cập nhật image nền và rebuild là một quy trình khác với pull image bên ngoài.
9. Dùng Compose cùng healthcheck, network, secrets và volume để giảm phạm vi ảnh hưởng trong lúc cập nhật.
10. Tạo checklist kiểm kê và rollback mà không xóa nhầm dữ liệu PostgreSQL, Redis hoặc RabbitMQ.

**Yêu cầu thực hành:** Docker Engine/Docker Desktop với Docker Compose plugin v2. Lab có thể tải image `docker.io/library/nginx:stable-alpine` và `docker.io/library/alpine:3.22`. Có thể dùng cURL trên host để thử HTTP; nếu không có cURL, container smoke test vẫn kiểm tra được. Các công cụ quét như Docker Scout hoặc Trivy là **tùy chọn, không mặc định có sẵn** trên mọi máy.

## 2. Mô hình đe dọa: image đến từ đâu và mang theo gì?

Một image có thể đưa vào container:

- Base operating-system packages và thư viện native.
- Runtime như Java, Python, Node.js hoặc .NET.
- Dependencies cấp ứng dụng: Python packages, npm modules, JAR files, binary bên thứ ba.
- Script khởi động, entrypoint, healthcheck và công cụ dòng lệnh.
- Người dùng mặc định, capabilities và các file có thể chứa credential nếu build sai.
- Metadata về nguồn build, revision, tags và manifest; có thể có hoặc không có attestations/signatures/SBOM.

### 2.1. Đường đi của rủi ro

```mermaid
flowchart LR
    S["Mã nguồn / dependencies"] --> B["Build image"]
    B --> R["Registry / publisher"]
    R --> P["Compose pull"]
    P --> C["Container chạy"]
    V["Scanner / SBOM / signature policy"] -. kiểm tra .-> R
    V -. kiểm tra .-> P
    C --> O["Ứng dụng và dữ liệu"]
```

Rủi ro có thể nằm ở **mỗi đoạn**:

| Vị trí | Rủi ro minh họa | Kiểm soát tương ứng |
| --- | --- | --- |
| Chọn tên image | Dùng nhầm repository giả mạo, typosquatting | Kiểm tra registry/namespace/publisher từ nguồn chính thức |
| Build từ source | Dependency độc hại hoặc token bị chép vào layer | Dependency pinning, review, secrets đúng cách, build provenance |
| Registry | Tag bị thay nội dung, tài khoản phát hành bị xâm nhập | Digest pinning, quyền publish tối thiểu, chữ ký và kiểm tra danh tính |
| Image đã phát hành | OS/library có CVE, ứng dụng lộ cổng quản trị | SBOM, scanner, bản vá, đánh giá tác động |
| Runtime | Container chạy quyền cao, mount Docker socket hoặc secrets rộng | User/capability/network/mount hạn chế, runtime monitoring |
| Cập nhật | Pull được image mới nhưng không recreate container | Quy trình `pull` + `up` + smoke/rollback |
| Dữ liệu | Dùng `down -v` để “nâng cấp sạch” rồi mất DB | Tách lifecycle container/image và named volumes, backup trước migration |

**Nguyên tắc:** tin cậy nguồn cung cấp image và kiểm tra lỗ hổng là **hai bài toán độc lập**. Image đúng publisher vẫn có thể có CVE, còn một scan không tìm thấy CVE không xác thực được nguồn gốc publisher.

## 3. Phân loại nguồn image: uy tín không chỉ nằm ở tên gọi

### 3.1. Docker Official Images

Ví dụ:

```yaml
services:
  web:
    image: docker.io/library/nginx:stable-alpine

  db:
    image: docker.io/library/postgres:16-alpine
```

Trong Docker Hub, các image Official thường nằm dưới namespace `library/`, ví dụ tên rút gọn `nginx:stable-alpine` được hiểu trong ngữ cảnh Docker Hub là `docker.io/library/nginx:stable-alpine`.

Ưu điểm thường thấy:

- Danh tính repository rõ và được phân phối theo chương trình Docker Official Images.
- Có tài liệu image, hướng dẫn dùng và quy trình phát hành/duy trì công khai ở mức tương ứng.
- Thường có nhiều biến thể như `alpine`, `slim` hoặc theo major/minor version.

Nhưng **Official không đồng nghĩa không có CVE**. Cần kiểm tra tag, lịch cập nhật, base OS, phiên bản ứng dụng và chính sách bảo trì. Không chọn image chỉ vì có chữ “official” ở phần mô tả do người khác tự viết.

### 3.2. Verified Publisher và image từ nhà cung cấp

Một nhà cung cấp phần mềm có thể có Docker Hub **Verified Publisher** hoặc chương trình nội dung đáng tin của registry. Dấu xác minh publisher là một **tín hiệu danh tính của publisher trong hệ sinh thái đó**, không phải cam kết rằng:

- Mọi bản phát hành đều đã được pentest.
- Không có lỗ hổng Critical/High.
- Source được build tái lập hoàn toàn.
- Image nào cũng có chữ ký hoặc SBOM.
- Các tag không bị cập nhật.

Hãy đối chiếu tên namespace/repository từ **website/tài liệu chính thức của chính nhà cung cấp**, không dựa duy nhất vào tên image nghe quen.

### 3.3. Private registry và mirror của tổ chức

Ví dụ mang tính minh họa:

```yaml
services:
  api:
    image: registry.example.internal/platform/api:1.8.4
```

Registry nội bộ có thể giúp kiểm soát nguồn, quyền push/pull, image đã quét và bản phát hành được phê duyệt. Tuy nhiên nó chỉ thật sự đáng tin khi tổ chức quản lý:

- Ai được publish, overwrite hoặc delete tag?
- Registry mirror lấy image từ nguồn nào?
- Image có được xác minh digest/chữ ký và quét trước khi nhập không?
- Có retention, audit, access policy và khả năng rollback không?
- Container runtime có cơ chế chỉ cho phép image đã được phê duyệt không?

**Private không tự đồng nghĩa an toàn.** Một private registry bị cấu hình quyền sai hoặc mirror image không rõ nguồn vẫn là rủi ro.

### 3.4. Repository cộng đồng/không rõ maintainer

Không phải image cộng đồng nào cũng nguy hiểm, nhưng cần yêu cầu bằng chứng nhiều hơn nếu image đóng vai trò nhạy cảm:

- Link tài liệu chính thức từ website sản phẩm đến repository image.
- Lịch phát hành và cách xử lý security advisory.
- Source Dockerfile/build workflow và khả năng truy vết commit.
- Tình trạng hỗ trợ của base OS/runtime và version đang dùng.
- Chữ ký, attestations và SBOM nếu có.
- Cách tác giả phản hồi vulnerability disclosure.

**Tránh các dấu hiệu cảnh báo:** repository được đặt tên gần giống official nhưng khác namespace; image ít thông tin, không có maintainer rõ; tag `latest` lâu không cập nhật; image yêu cầu `privileged` hoặc mount Docker socket dù chức năng không cần.

### 3.5. Ma trận chọn nguồn cho các service thường gặp

| Service | Nguồn ưu tiên để bắt đầu đánh giá | Cần kiểm tra thêm |
| --- | --- | --- |
| PostgreSQL | Official/nhà cung cấp DB uy tín | Major version, bản vá minor, đường dẫn PGDATA, migration/backup |
| Redis | Official/vendor uy tín | Version, ACL/auth/TLS, cấu hình persistence và hỗ trợ |
| RabbitMQ | Official/vendor uy tín | Version, plugin enabled, Erlang runtime, upgrade/migration guide |
| Nginx | Official/vendor uy tín | Nhánh stable/mainline, OS variant, module cần dùng |
| Ứng dụng API nội bộ | CI build từ repository được kiểm soát | Base image, dependencies, provenance, SBOM, signature/digest |
| Tool test/migration | Publisher được xác minh và bản phát hành pin | Privilege, quyền truy cập DB/secret, không dùng image lạ cho job đặc quyền |

**Không suy “càng ít package càng chắc chắn an toàn”.** Image tối giản giảm attack surface nhưng có thể thiếu shell, certs hoặc healthcheck tools; điều quan trọng là **đúng mục đích, được duy trì, kiểm chứng được và cập nhật kịp thời**.

## 4. Tag, digest và image ID: ba định danh dễ nhầm

Một tham chiếu image có thể có tag hoặc digest.

```text
docker.io/library/nginx:stable-alpine
│         │       │     └── tag (có thể được publisher cập nhật)
│         │       └──────── repository
│         └──────────────── namespace
└────────────────────────── registry

docker.io/library/nginx@sha256:<digest-da-kiem-tra>
                       └── digest nội dung/manifest
```

Trong ví dụ có `<digest-da-kiem-tra>`, đó là **placeholder**, không phải lệnh dùng được cho đến khi thay bằng digest thật đã xác minh.

### 4.1. Tag có thể thay đổi

```yaml
services:
  web:
    image: nginx:stable-alpine
```

Một tag có thể trỏ tới manifest khác sau khi maintainer xuất bản bản mới. Điều này tốt để phân phối security fixes, nhưng ảnh hưởng tính tái tạo:

- Hai người pull cùng tag ở **hai thời điểm** có thể nhận image khác nhau.
- Một runner CI dùng cache cũ và runner khác vừa pull mới có thể chạy khác phiên bản dù YAML giống hệt.
- Lệnh `docker compose restart web` **không tự thay image** của container hiện hữu khi registry cập nhật tag.

Tag theo phiên bản cụ thể như `1.2.3` có thể giảm độ rộng thay đổi, nhưng **tag vẫn là tham chiếu có thể bị retag** nếu registry/publisher cho phép. Không đánh đồng version tag với immutability.

### 4.2. Digest xác định nội dung được tham chiếu

Ví dụ **chỉ minh họa cấu trúc, không thể chạy khi còn placeholder**:

```yaml
services:
  web:
    image: "docker.io/library/nginx@sha256:<digest-manifest-da-xac-minh>"
```

Digest dạng `sha256:...` gắn với nội dung manifest/image index. Khi dùng digest hợp lệ và registry cung cấp nội dung khớp, triển khai không tự chuyển sang bản khác chỉ vì tag đã được cập nhật.

**Đánh đổi:** image pin digest **không tự nhận security fixes**. Bạn phải có quy trình tìm bản digest mới, scan, kiểm thử rồi sửa Compose/lock file một cách có kiểm soát.

### 4.3. Image ID không giống container ID hoặc registry digest

| Thành phần | Ví dụ dạng | Ý nghĩa |
| --- | --- | --- |
| Tag | `nginx:stable-alpine` | Tên tham chiếu mutable trong registry |
| Manifest/index digest | `sha256:...` của registry manifest | Khóa xác định nội dung manifest/index được kéo |
| Local image ID | `sha256:...` trong `docker image inspect .Id` | Định danh image config cục bộ, không phải container |
| Container ID | ID từ `docker compose ps -q web` | Định danh một container đã tạo |
| Container `.Image` | Image ID nội dung container sử dụng | Hữu ích để đối chiếu trước/sau cập nhật |
| Container `.Config.Image` | Reference lúc tạo container | Có thể vẫn là tag cũ, không chứng minh registry tag hiện trỏ tới gì |

Không dùng `docker inspect .Config.Image` để kết luận container đã chạy digest mới: tag string có thể y nguyên trong khi nội dung đã đổi.

### 4.4. Image đa kiến trúc: xem đúng digest nào

Một tag có thể trỏ đến **multi-platform image index** chứa các manifest riêng cho `linux/amd64`, `linux/arm64` và nền tảng khác.

Kiểm tra metadata registry:

```bash
docker buildx imagetools inspect docker.io/library/nginx:stable-alpine
```

Công cụ này giúp nhìn thấy digest của index/manifest và các platform trong danh sách, nếu Docker Buildx đã được cài và registry truy cập được.

**Phân biệt:** digest của **image index** không nhất thiết giống digest của manifest theo platform hay local image ID. Khi tạo một reference pin cho CI triển khai nhiều kiến trúc, phải biết mình pin **index** hay **manifest một platform**. Nếu pin manifest chỉ dành cho một kiến trúc, lệnh pull trên kiến trúc khác có thể không dùng được.

### 4.5. Quyết định dùng tag hay digest

| Tình huống | Cách thường phù hợp |
| --- | --- |
| Lab học hoặc thử tính năng nhanh | Tag phiên bản/nhánh đã được đánh giá, chấp nhận khả năng thay đổi |
| CI kiểm thử tính tương thích với bản vá mới | Pull tag đã chọn theo lịch và ghi nhận digest thực tế |
| Release cần tái tạo, rollback chính xác | **Pin digest đã xác minh** cùng policy cập nhật |
| Nhiều kiến trúc CPU | Pin đúng index/manifest và test các platform |
| Image tự build trong tổ chức | Publish immutable tag/digest, provenance/SBOM/signature theo quy trình |
| Cần nhận security fix thường xuyên | Duy trì automation đề xuất **digest mới** rồi review/scan/test trước khi áp dụng |

**Bảo mật không phải “pin một lần rồi quên”.** Immutability giúp tái tạo nhưng vẫn cần lịch kiểm tra lỗ hổng và chủ động nâng digest.

## 5. Những bằng chứng cần xem ngoài tag

Để chọn image một cách có cơ sở, đừng đặt niềm tin vào một nhãn đơn lẻ.

### 5.1. Danh tính publisher và nguồn build

Cần đối chiếu:

- Website sản phẩm xác nhận tên registry/repository.
- Repository source và phiên bản release/tag khớp với sản phẩm.
- Dockerfile/build workflow hợp lý, không kéo binary từ địa chỉ lạ không kiểm tra.
- Metadata labels về revision/source nếu có, nhưng **label do người build tự ghi không phải bằng chứng mật mã**.
- Chuỗi phê duyệt image trong tổ chức: ai được phép import/publish/quản lý signing key.

**Không coi số lượt pull là chữ ký xác minh.** Một image phổ biến có thể được nhiều người dùng nhưng vẫn có CVE hoặc sai cấu hình.

### 5.2. Chữ ký image và provenance

Chữ ký số giúp liên hệ artifact/digest với danh tính hoặc khóa được tin cậy **nếu** bạn có chính sách xác minh đúng khóa/danh tính và registry có cung cấp chữ ký tương ứng.

Ví dụ **tùy chọn, cần thay bằng digest và public key thật do tổ chức phê duyệt**:

```bash
cosign verify \
  --key ./trusted-publisher.pub \
  registry.example.internal/platform/api@sha256:<verified-digest>
```

Không tự tạo niềm tin bằng cách tải public key từ cùng một URL không được xác thực với artifact đang kiểm tra. Cũng không mặc định mọi Docker Official Image đều có chữ ký tương thích với câu lệnh Cosign trong ví dụ.

Với keyless signing/provenance, cần xác minh **đúng danh tính issuer/workflow/repository mong đợi**, không chỉ thấy có một chữ ký hợp lệ của **ai đó**. Chi tiết tùy registry, hệ thống CI và chính sách supply chain của tổ chức.

**Phân biệt:**

- **Signature:** artifact có được ký theo một danh tính/khóa tin cậy?
- **Provenance/attestation:** artifact được tạo **bởi quy trình nào**, từ source/revision/runner nào theo dữ liệu đã ký?
- **Policy:** tổ chức có **chấp nhận danh tính, quy trình và digest đó** không?

Một chữ ký không tự chứng minh dependencies không chứa lỗ hổng.

### 5.3. SBOM: bảng kê các thành phần

**Software Bill of Materials (SBOM)** liệt kê các package/component và version mà công cụ có thể nhận diện trong image: thư viện OS, runtime, ngôn ngữ ứng dụng, metadata phụ thuộc.

SBOM giúp:

- Biết image dùng phiên bản OpenSSL, glibc/musl, package Python/npm/JAR nào.
- Đối chiếu advisory khi xuất hiện CVE mới.
- So sánh thành phần giữa digest cũ và digest mới.
- Lưu dấu vết khi audit hoặc điều tra sự cố supply chain.

Tuy nhiên, SBOM có thể **thiếu thành phần**, đặc biệt với binary đóng gói đặc biệt, file tự copy hoặc dependency được tải khi container chạy. **Có SBOM** không đồng nghĩa SBOM hoàn chỉnh, được ký hoặc có nội dung an toàn.

Nếu có Docker Scout CLI:

```bash
docker scout sbom docker.io/library/nginx:stable-alpine
```

Lệnh mang tính minh họa: tính khả dụng phụ thuộc Docker Scout plugin, plan/cấu hình và khả năng truy cập registry. Có thể dùng công cụ SBOM khác đã được tổ chức phê duyệt. **Không ép mọi máy chạy lab phải cài scanner để mới kiểm chứng được Compose.**

## 6. Quét lỗ hổng bảo mật: đọc kết quả như thế nào?

Vulnerability scanner thường so sánh packages/versions trong image với cơ sở dữ liệu advisory. Kết quả có thể thay đổi khi phát hành CVE mới hoặc khi bản sửa được cung cấp, **dù digest image không đổi**.

### 6.1. Quét bằng công cụ có sẵn trong tổ chức

Ví dụ Docker Scout, nếu CLI/plugin khả dụng:

```bash
docker scout cves docker.io/library/nginx:stable-alpine
```

Ví dụ Trivy, nếu Trivy CLI đã được cài và được phép dùng:

```bash
trivy image docker.io/library/nginx:stable-alpine
```

Một ví dụ **chính sách CI** là yêu cầu exit code khác 0 khi scanner phát hiện vấn đề thuộc mức đã quy định:

```bash
# Chỉ chạy khi Trivy đã được cài và quy tắc gate đã được phê duyệt.
trivy image \
  --severity HIGH,CRITICAL \
  --exit-code 1 \
  docker.io/library/nginx:stable-alpine
```

**Cảnh báo:** ví dụ dùng tag vì dễ đọc. Với pipeline release nghiêm ngặt, **scan đúng digest đã chọn để triển khai**, tránh tag chuyển sang nội dung khác giữa lần scan và lần deploy. Không sao chép một lệnh scanner rồi tuyên bố “đạt chuẩn” khi chưa xác định scanner version, database advisory, scope và chính sách ngoại lệ.

### 6.2. Đọc CVE theo ngữ cảnh

| Dữ liệu từ scanner | Câu hỏi cần trả lời |
| --- | --- |
| CVE/advisory ID | Vấn đề áp dụng cho package/component nào? |
| Mức severity/CVSS | Có tương ứng mức ưu tiên của tổ chức hay không? |
| Affected version | Package hiện có trong image có thuộc khoảng ảnh hưởng? |
| Fixed version | Đã có bản sửa chưa? Phải đổi package, base image hay runtime? |
| Installed path/layer | Component tồn tại ở runtime hay chỉ trong build stage? |
| Exploitability/exposure | Code có được gọi và bị truy cập qua bề mặt tấn công đó không? |
| Image digest/platform | Kết quả scan có đúng bản sẽ deploy và đúng OS/CPU không? |
| False positive/exception | Có bằng chứng được ghi nhận và hạn hết hiệu lực của ngoại lệ không? |

### 6.3. Không xử lý chỉ bằng số lượng CVE

Một image có nhiều CVE mức thấp không nhất thiết ưu tiên hơn image có một CVE nghiêm trọng có khả năng khai thác trực tiếp từ Internet. Ngược lại, không có CVE trong báo cáo **không chứng minh code an toàn**: scanner có thể bỏ sót package hoặc chưa có advisory.

Một quyết định có cơ sở nên xét:

1. **Severity và tính khai thác thực tế**, bao gồm exposure của service.
2. **Bản vá khả dụng** và nhánh phần mềm được vendor hỗ trợ.
3. **Thời hạn sửa** theo chính sách tổ chức.
4. **Ảnh hưởng vận hành** khi nâng version (schema, API compatibility, performance).
5. **Bằng chứng ngoại lệ** nếu phải tạm chấp nhận rủi ro.
6. **Ngày scan và digest/platform** để kết quả có thể đối chiếu.

### 6.4. Mẫu sổ theo dõi cập nhật

| Service | Image ref hiện dùng | Digest hiện triển khai | Scan ngày | Rủi ro cần xử lý | Digest ứng viên | Kết quả test |
| --- | --- | --- | --- | --- | --- | --- |
| `frontend` | `nginx:<tag>` | `sha256:<current>` | Ngày chạy scan | Advisory nếu có | `sha256:<candidate>` | pending |
| `api` | `registry/team/api:<tag>` | `sha256:<current>` | Ngày chạy scan | Runtime/app dependencies | `sha256:<candidate>` | pending |
| `db` | `postgres:<tag>` | `sha256:<current>` | Ngày chạy scan | DB/OS CVEs | `sha256:<candidate>` | cần migration check |
| `queue` | `rabbitmq:<tag>` | `sha256:<current>` | Ngày chạy scan | Broker/runtime plugins | `sha256:<candidate>` | cần broker check |

Các giá trị trong bảng là **placeholders**, không phải advisory hoặc digest có thật. Mục đích là tạo quy trình review được, không giả số liệu hiện hành.

## 7. Quy trình cập nhật: registry, local image và container đang chạy

Ba trạng thái này không tự đồng bộ với nhau:

```mermaid
flowchart TD
    R["Registry: tag trỏ manifest hiện tại"] -->|"docker compose pull"| L["Image đã tải vào Docker Engine"]
    L -->|"docker compose up -d"| C["Container mới được tạo/recreate"]
    C --> T["Healthcheck + smoke/integration tests"]
    T -->|"PASS"| A["Ghi nhận digest + theo dõi"]
    T -->|"FAIL"| B["Rollback digest/image + phục hồi nếu cần"]
```

### 7.1. docker compose pull chỉ cập nhật image cục bộ

```bash
docker compose pull web
```

Lệnh này tải image cho service `web` vào image store, theo reference đã khai. **Nó không tự thay container đang chạy.** Container cũ có thể tiếp tục dùng image ID cũ ngay cả khi tag cục bộ đã cập nhật.

Cần áp dụng:

```bash
docker compose up -d web
```

Compose đối chiếu trạng thái/cấu hình và thường recreate container khi image thay đổi. Nếu cần chắc chắn thử một vòng tạo lại trong lab, có thể dùng `--force-recreate` sau khi đánh giá tác động, nhưng không phải bước mặc định cho mọi dịch vụ có dữ liệu.

### 7.2. restart không lấy bản image mới

```bash
# Không phải lệnh cập nhật phiên bản image:
docker compose restart web
```

`restart` chỉ restart container đã tạo; nó không thay thế nội dung image nền bằng bản tag vừa được pull. Muốn đổi phiên bản, phải có image mới trong store và **recreate** service.

### 7.3. Pin digest cần sửa reference có chủ đích

Nếu Compose dùng:

```yaml
services:
  web:
    image: "docker.io/library/nginx@sha256:<digest-da-phe-duyet>"
```

thì `docker compose pull` sẽ cố dùng **chính digest đã pin**, không tự “nhảy sang bản vá”. Quy trình cập nhật là: tìm **candidate digest** từ nguồn đáng tin → xác minh → scan → test → sửa file/policy → `up` để dùng digest mới.

### 7.4. Image có build: là một đường cập nhật khác

Với image API do nhóm tự build:

```yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: registry.example.internal/team/api:1.8.4
```

Có hai loại cập nhật cần tách:

- **Base image trong Dockerfile** được cập nhật bằng thay tag/digest hoặc kéo phiên bản mới, rồi **build lại**. Chạy `docker compose pull api` không tự build lại source code.
- **Image đã publish trên registry** có thể `pull` về, nhưng nếu bạn chọn build local lại, nguồn chạy cuối cùng phụ thuộc quy trình build/up và tag dùng.

Ví dụ khi **Dockerfile và source thực sự đã tồn tại**:

```bash
docker compose build --pull api
docker compose up -d api
```

`build --pull` yêu cầu thử lấy base image mới hơn nếu có, nhưng nếu Dockerfile đã **pin một digest cũ**, lệnh này **không tự thay digest trong Dockerfile**. Nâng cấp có kiểm soát đòi sửa bản pin. Khi yêu cầu reproducibility cao, lưu digest của image được build/push và dùng chính bản đó trong deployment.

**Đừng lạm dụng `--no-cache`.** Build lại không dùng cache có thể hữu ích khi debug nguồn build nhưng không phải cơ chế tự động vá mọi lỗ hổng; phiên bản base/dependency vẫn có thể cũ hoặc bị pin.

### 7.5. Cẩn trọng với tags tự cập nhật

Bạn có thể thấy cấu hình Compose hoặc pipeline đặt pull policy để luôn tìm image mới. Điều đó làm giảm nguy cơ chạy nhầm cache cũ ở môi trường học, nhưng với release cần review, **tự pull mutable tag rồi triển khai ngay** có thể tạo drift hoặc nhận update chưa qua kiểm thử.

**Khuyến nghị vận hành:** cập nhật theo **bản ứng viên được phê duyệt**, quét và chạy integration test, ghi digest rồi triển khai; automation nên tạo đề xuất cập nhật hơn là âm thầm thay image có đặc quyền.

## 8. Kết hợp kiểm soát image với phòng thủ runtime

Nguồn image tốt không xóa nhu cầu hardening Compose. Ngược lại, một service chạy ít đặc quyền vẫn có thể bị tấn công qua dependency cũ.

### 8.1. Những lớp bảo vệ bổ sung

| Lớp | Ví dụ Compose/hệ thống | Không thay thế điều gì? |
| --- | --- | --- |
| Chọn publisher | Registry/namespace cho phép | Không thay CVE scan |
| Pin digest | `image: repo@sha256:...` | Không tự áp bản vá |
| Signature/provenance | Xác minh người build và workflow | Không thay kiểm thử bảo mật ứng dụng |
| SBOM/scan | Biết packages và advisory | Không tự đảm bảo signature hoặc runtime an toàn |
| Network | Chỉ publish frontend, DB nội bộ | Không thay auth/TLS |
| Runtime permissions | Non-root, drop capabilities, read-only mounts tùy image | Không thay cập nhật image |
| Secrets | Compose secrets hoặc secret manager | Không thay rotation/quyền cấp phép |
| Healthcheck | Kiểm tra readiness | Không phát hiện mọi CVE hoặc provenance |
| Backup | Volume snapshot/backup theo sản phẩm | Không thay patching và rollback image |

Một Compose model có thể cân nhắc, **nếu ứng dụng tương thích**:

```yaml
services:
  api:
    image: registry.example.internal/team/api:1.8.4
    read_only: true
    tmpfs:
      - /tmp
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
```

Đây là **mẫu hardening**, không phải ví dụ runnable độc lập (image private là placeholder). Một số ứng dụng cần ghi cache, PID file hoặc thư mục runtime, nên phải kiểm tra tương thích trước khi bật `read_only`. Không tự coi cấu hình này là bằng chứng image đã được scan/ký.

### 8.2. Không giải quyết CVE bằng quyền root hoặc privileged

Khi nâng image mới dẫn tới lỗi quyền file, **đừng sửa nhanh bằng `privileged: true`**, mount Docker socket hoặc chạy tất cả bằng root. Điều tra UID/GID, filesystem ownership, quyền volume và hành vi entrypoint của image mới.

Nếu cập nhật cần thay đổi đường dẫn dữ liệu, phải kiểm tra kỹ trên volume thử nghiệm; **không xóa volume** chỉ để ứng dụng khởi động dễ hơn.

## 9. Lab runnable: kiểm kê và cập nhật hai image được chọn rõ nguồn

Lab kiểm tra một Nginx service với index tĩnh và một container Alpine làm smoke test. Cả hai dùng tên đầy đủ `docker.io/library/...` để làm rõ nguồn official trên Docker Hub. Phần thực hành dùng **tag** để dễ pull; phần sau hướng dẫn chuyển sang digest pin cho release.

### 9.1. Cấu trúc

Tạo thư mục riêng:

```text
trusted-image-lab/
├── compose.yaml
└── site/
    └── index.html
```

Tạo `site/index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Trusted image lab</title>
</head>
<body>
  <h1>trusted-image-lab</h1>
  <p>Kiểm tra nguồn image, digest và vòng đời container.</p>
</body>
</html>
```

Trang đơn giản, không có token/cookie hoặc nội dung nhạy cảm.

### 9.2. File compose.yaml đầy đủ

```yaml
name: trusted-image-lab

services:
  web:
    image: docker.io/library/nginx:stable-alpine
    ports:
      - "127.0.0.1:8088:80"
    volumes:
      - type: bind
        source: ./site/index.html
        target: /usr/share/nginx/html/index.html
        read_only: true
        bind:
          create_host_path: false
    healthcheck:
      test:
        - CMD-SHELL
        - "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  smoke:
    image: docker.io/library/alpine:3.22
    profiles: ["test"]
    depends_on:
      web:
        condition: service_healthy
    command:
      - sh
      - -ec
      - "wget -q -O - http://web:80/ | grep -F 'trusted-image-lab'"
```

**Vì sao cấu hình này có ý nghĩa bảo mật?**

- Hai image khai **registry/namespace tường minh**, dễ kiểm tra publisher thay vì đoán tên rút gọn.
- Chỉ `web` publish port, giới hạn tại `127.0.0.1` trên host.
- File HTML là **bind mount read-only** và không chứa secrets.
- `bind.create_host_path: false` yêu cầu file đầu vào có thật; giúp tránh lỗi mount sai loại khi quên tạo `index.html`.
- `healthcheck` kiểm tra Nginx có phục vụ HTTP nội bộ, **không đánh giá CVE hoặc signature**.
- `smoke` là service theo profile `test`; gọi đích danh bằng `docker compose run --rm smoke` khi cần.
- `web` và `smoke` dùng Docker network mặc định của project, nên smoke truy cập `web:80` mà **không cần host port**.
- Alpine 3.22 là **một tag ví dụ cho lab**, không phải tuyên bố đây là nhánh mới nhất/an toàn nhất ở mọi thời điểm. Khi làm việc thật, phải tra cứu hỗ trợ và bản vá hiện hành.

### 9.3. Preflight và kiểm kê image trước khi chạy

Đứng trong thư mục `trusted-image-lab`:

```bash
docker compose version
docker compose config --quiet
docker compose config --images
```

Kiểm tra các reference được khai. Danh sách có thể phụ thuộc việc Compose xét profile, nhưng **phải hiểu cả hai image trong YAML**, kể cả image của service tùy chọn như smoke.

Đối chiếu bằng tài liệu chính thức của Nginx và Docker Official Images. Không pull image gần giống tên `nginx` từ namespace không rõ nguồn chỉ vì được gợi ý từ một trang tìm kiếm.

### 9.4. Pull có chủ đích và kiểm tra metadata

```bash
docker compose pull web
docker image inspect docker.io/library/nginx:stable-alpine \
  --format '{{.Id}}'
docker image inspect docker.io/library/nginx:stable-alpine \
  --format '{{range .RepoDigests}}{{println .}}{{end}}'
```

Trên PowerShell, viết mỗi lệnh trên một dòng hoặc dùng dấu xuống dòng phù hợp với PowerShell, không sao chép dấu `\` cuối dòng của shell POSIX.

**Kết quả mong đợi:** image tồn tại cục bộ, có image ID, thường có một hay nhiều RepoDigests. Không có digest cố định nào được đưa sẵn trong bài vì registry có thể đã phát hành bản khác.

Tiếp tục kiểm tra thông tin manifest trên registry:

```bash
docker buildx imagetools inspect docker.io/library/nginx:stable-alpine
```

**Cách đọc:**

1. Xem repository thật thuộc `docker.io/library/nginx`.
2. Xem digest của index/manifest và những platform được hỗ trợ.
3. Ghi lại digest/metadata **thực tế tại thời điểm pull**.
4. Không nhầm `.Id` với digest manifest trên registry.
5. Không coi `RepoDigests` là chữ ký nhà phát hành hay chứng nhận không có CVE.

### 9.5. Quét image trước khi khởi động (tùy công cụ)

Nếu máy có Docker Scout:

```bash
docker scout cves docker.io/library/nginx:stable-alpine
```

Hoặc nếu công cụ được tổ chức sử dụng là Trivy:

```bash
trivy image docker.io/library/nginx:stable-alpine
```

**Không bắt buộc cài cả hai.** Nếu scanner chưa được cài hoặc không có quyền truy cập, ghi nhận `SCAN=NOT_RUN` thay vì kết luận `NO_VULNERABILITIES`. Lab Compose vẫn có thể chạy, nhưng quyết định nâng image cho môi trường thực cần tuân thủ policy của đội.

### 9.6. Khởi động service và kiểm tra HTTP

```bash
docker compose up -d --wait web
docker compose ps
```

Kỳ vọng `web` chuyển sang `healthy`. Từ máy host:

```bash
curl -fsS http://127.0.0.1:8088/
```

Response chứa chuỗi:

```text
trusted-image-lab
```

Nếu host cài PowerShell có alias `curl`, dùng `curl.exe -fsS http://127.0.0.1:8088/`. Nếu port 8088 bị chiếm, đổi phần **host port** trong `ports` rồi `docker compose up -d web`; không đổi cổng container 80 của Nginx khi chưa sửa healthcheck.

### 9.7. Smoke test bằng image Alpine thứ hai

```bash
docker compose run --rm smoke
```

Lệnh `smoke` gọi HTTP tới `http://web:80/` trong **Docker network**, tìm chuỗi xác nhận và thoát `0` nếu kiểm tra thành công. Nếu lỗi DNS, Nginx chưa healthy hoặc nội dung index không đúng, test trả non-zero.

Với service có profile, việc nhắm đích trực tiếp bằng `run --rm smoke` **khác** với bật toàn bộ profile `test` cho `up`. Không cần publish một cổng riêng cho smoke.

### 9.8. Ghi lại image mà container thực tế đang chạy

Lấy container ID đang chạy:

```bash
docker compose ps -q web
```

Dùng **ID thật** của output trên (không gõ dấu ngoặc nhọn vào lệnh):

```bash
docker inspect <WEB_CONTAINER_ID> \
  --format '{{.Config.Image}}'
docker inspect <WEB_CONTAINER_ID> \
  --format '{{.Image}}'
```

Kết quả thứ nhất thường là reference lúc tạo container, kết quả thứ hai là **local image ID** container dùng. Ghi lại trước khi cập nhật để có bằng chứng kỹ thuật.

**Chú ý:** scan một tag vừa được pull và xem image ID trong container là hai việc khác nhau. Để bảo đảm chính xác artifact đã scan là artifact được triển khai, nên làm việc theo **digest được phê duyệt** trong pipeline release.

### 9.9. Mô phỏng chu kỳ cập nhật đúng cách

Ở thời điểm sau đó, khi publisher phát hành bản mới dưới tag đang dùng:

```bash
# 1. Kéo reference từ registry theo đúng service.
docker compose pull web

# 2. Kiểm tra lại image ID và digests vừa tải.
docker image inspect docker.io/library/nginx:stable-alpine \
  --format '{{.Id}}'

# 3. Quét/đánh giá bản ứng viên theo policy trước khi deploy.
#    Chạy scanner được tổ chức phê duyệt, nếu có.

# 4. Áp dụng image ứng viên nếu đã được phê duyệt.
docker compose up -d web

# 5. Kiểm tra sau cập nhật.
docker compose ps
docker compose run --rm smoke
```

Nếu publisher **chưa thay đổi image**, image ID có thể không đổi; đó không phải lỗi. Nếu đã pull bản mới nhưng container vẫn dùng image ID cũ, kiểm tra lệnh `up`, tên project, service được chọn và trạng thái recreate.

**Không coi `docker compose restart web` là bước áp dụng image mới.**

### 9.10. Dọn lab an toàn

```bash
docker compose down
```

Lab không khai named volume. Không cần `down -v`. Trong một stack ứng dụng nhiều tầng thật, **tuyệt đối không dùng `down -v` để cập nhật Nginx/API** vì cờ đó có thể xóa dữ liệu PostgreSQL/Redis/RabbitMQ nằm trong named volumes của project.

## 10. Chuyển từ tag sang digest pin trong release

Sau khi đã xác minh nguồn, scan, chạy smoke/integration test và xác nhận image index/manifest phù hợp, thay reference của service:

```yaml
services:
  web:
    # THAY placeholder bằng digest thực tế đã được xác minh.
    image: "docker.io/library/nginx@sha256:<verified-manifest-or-index-digest>"
```

Đây là **mẫu cấu hình chưa runnable** vì `<verified-manifest-or-index-digest>` là placeholder. Không tự chế một chuỗi hex bất kỳ, và không copy digest từ tag khác/platform khác.

### 10.1. Quy trình đề xuất cho một PR cập nhật image

1. **Phát hiện candidate:** registry/vendor phát hành tag/digest/bản vá mới.
2. **Xác minh nguồn:** publisher và artifact thuộc allowlist; signature/provenance nếu policy yêu cầu.
3. **Gắn định danh:** lưu candidate index/manifest digest đúng kiến trúc.
4. **SBOM + scan:** lấy danh sách thành phần và advisory của **chính candidate digest**.
5. **Đánh giá thay đổi:** release notes, breaking changes, OS/runtime, CVEs được sửa hoặc mới xuất hiện.
6. **Cập nhật file:** đổi tag/digest trong Compose hoặc source Dockerfile/lock file.
7. **Test:** `config --quiet`, pull/build, startup health, API smoke, integration test, DB migration compatibility nếu có.
8. **Phê duyệt:** reviewer và CI ghi lại digest đã kiểm tra.
9. **Triển khai:** dùng artifact đã duyệt, đối chiếu container image ID/digest.
10. **Theo dõi + rollback:** xác minh log/metrics; nếu lỗi, đưa về digest trước theo kế hoạch, không xóa dữ liệu.

### 10.2. Ví dụ change log không chứa dữ liệu nhạy cảm

```text
Service: frontend
Source: docker.io/library/nginx
Previous digest: sha256:<digest-cu>
Candidate digest: sha256:<digest-moi>
Publisher/source verification: PASS
SBOM captured: YES
Vulnerability scan: PASS/APPROVED_EXCEPTION/FAIL
Platforms tested: linux/amd64, linux/arm64 (nếu ứng dụng cần)
Smoke/integration test: PASS
Approved by: team/reviewer
Rollback reference: sha256:<digest-cu>
```

Tất cả digest trên là **placeholders**. Chỉ ghi `PASS` sau khi kiểm tra thật; một scanner không chạy phải ghi `NOT_RUN`, không được viết `PASS`.

### 10.3. Vì sao digest giúp rollback nhưng chưa đủ?

Nếu image mới có lỗi, bạn có thể chỉ định lại **digest cũ còn truy cập được** và recreate container. Nhưng:

- Image cũ có thể đã bị registry xóa do retention policy.
- Bản mới có thể đã **migration database schema** khiến binary cũ không còn tương thích.
- Cấu hình/secrets/env có thể đã thay cùng release.
- Queue messages hoặc cache format có thể thay đổi.
- Một image cũ có thể chứa CVE khiến rollback trở thành một **ngoại lệ bảo mật có giới hạn thời gian**, không phải trạng thái lâu dài.

Vì vậy chuẩn bị rollback cùng lúc với kế hoạch update, bao gồm backup/restore và migration strategy nếu tác động tới dữ liệu.

## 11. Kịch bản thực tế cho ứng dụng Compose nhiều tầng

### 11.1. Chỉ cập nhật frontend Nginx

Với stack gồm `frontend`, `api`, `db`, `cache`, `queue`:

- Kiểm tra Nginx publisher/tag/digest.
- Scan image ứng viên và kiểm tra cấu hình Nginx còn tương thích.
- Pull image ứng viên, recreate **frontend**.
- Test frontend → API proxy, static assets, HTTP headers, TLS nếu có.
- Giữ nguyên named volumes của DB/broker.

Không cần xóa database hay rebuild API khi chỉ sửa CVE trong Nginx, trừ khi có thay đổi phụ thuộc liên quan cần test lại.

### 11.2. Cập nhật image API do tổ chức build

Cần kiểm tra **cả image base và ứng dụng**:

- Dockerfile `FROM` có pin digest/nhánh còn được hỗ trợ?
- Python/npm/JAR dependencies có lock đúng phiên bản?
- Build workflow có dùng secrets an toàn và không chép token vào layer?
- Image được publish dưới digest/immutable tag nào?
- Scanner có nhìn thấy dependencies cấp ứng dụng không?
- Healthcheck và integration test có dùng đúng API schema mới?
- Signature/provenance có gắn đúng workflow/commit được duyệt?

Một API được build lại từ source cũ và base mới có thể khắc phục OS CVE nhưng vẫn giữ lỗ hổng trong package ứng dụng. **Không gộp hai loại cập nhật thành một kết luận “đã vá hết”.**

### 11.3. Cập nhật PostgreSQL, Redis hoặc RabbitMQ

Image mới có thể liên quan trực tiếp đến **data format/compatibility**:

| Service | Những điều nên xác nhận trước |
| --- | --- |
| PostgreSQL | Major/minor version, extension compatibility, PGDATA, migration và backup/restore |
| Redis | RDB/AOF compatibility, client protocol, ACL/auth, persistence và cluster mode |
| RabbitMQ | Broker/Erlang version, plugin, queue type, data store, quorum migration và rolling upgrade policy |

**Đừng chỉ thay tag rồi dùng `down -v` nếu container không lên.** Volume chứa trạng thái bền vững; sự cố nâng version phải được xử lý theo quy trình riêng của sản phẩm, có bản sao dữ liệu/rollback đã kiểm thử.

### 11.4. Cập nhật image test runner/migration tool

Một image `test` có profile riêng không chạy thường xuyên vẫn là phần của supply chain. Nếu nó có quyền đọc secrets hoặc kết nối DB với quyền cao, việc chọn đúng publisher và pin version càng quan trọng.

Kiểm soát:

- Không cho tool không tin cậy mount `/var/run/docker.sock`.
- Không truyền credential production vào test job của pull request không được tin cậy.
- Tách project name của CI job để tránh volume/network collision.
- Chạy scanner và audit những image thuộc profiles được bật theo workflow, không bỏ qua chỉ vì service không chạy mặc định.

## 12. Đưa kiểm tra image vào CI mà không gây false confidence

Một CI policy thực tế không chỉ có bước “scan tất cả rồi fail nếu thấy bất kỳ CVE nào”. Nó phải mô tả **artifact nào** được scan và **mức rủi ro nào** chặn release.

### 12.1. Luồng kiểm tra đề xuất

```mermaid
flowchart TD
    A["Đề xuất image/tag/digest mới"] --> B["Kiểm tra publisher/allowlist"]
    B --> C["Xác minh signature/provenance nếu có policy"]
    C --> D["Scan SBOM/CVE cho candidate digest"]
    D --> E{"Đạt policy bảo mật?"}
    E -->|Không| R["Chặn release hoặc xin ngoại lệ có hạn"]
    E -->|Có| F["Compose config + startup + integration test"]
    F --> G{"Test PASS?"}
    G -->|Không| H["Điều tra / rollback candidate"]
    G -->|Có| I["Duyệt + ghi digest + deploy"]
```

### 12.2. Ví dụ các bước dòng lệnh

Giả sử pipeline đã có tool scanner được quản lý và **không có credential nhạy cảm trong output**:

```bash
# 1. Kiểm tra Compose model.
docker compose config --quiet

# 2. Xem danh sách image khai trong mô hình.
docker compose config --images

# 3. Pull theo service đã được phê duyệt.
docker compose pull web

# 4. Xác minh metadata/digest theo policy.
docker buildx imagetools inspect docker.io/library/nginx:stable-alpine

# 5. Scanner phải chạy với reference/digest thực sự đã chọn.
# trivy image --severity HIGH,CRITICAL --exit-code 1 <approved-ref>

# 6. Khi bảo mật PASS, dựng stack và chạy smoke.
docker compose up -d --wait web
docker compose run --rm smoke

# 7. Dọn container/network thuộc project CI disposable.
docker compose down
```

**Đây là khung quy trình**, không phải pipeline bảo mật “đạt chứng nhận” vì dòng scanner minh họa đang được comment và chưa có bước kiểm tra chữ ký. Trong CI thật, hãy triển khai kiểm soát cụ thể bằng tool/policy đã phê duyệt và **fail closed** khi thiếu bằng chứng bắt buộc.

### 12.3. Chặn release đúng cách

| Điều kiện | Hành động khuyến nghị |
| --- | --- |
| Repository không nằm trong allowlist | Chặn; xác minh nguồn trước |
| Digest không khớp artifact đã phê duyệt | Chặn; xác định nguyên nhân và pull lại đúng ref |
| Chữ ký/danh tính bắt buộc nhưng xác minh thất bại | Chặn; không bỏ kiểm tra cho qua |
| Scanner không chạy được | Ghi `NOT_RUN`; policy nghiêm ngặt có thể chặn release |
| CVE vượt threshold | Chặn hoặc yêu cầu ngoại lệ có owner, lý do và ngày hết hạn |
| Không có bản vá nhưng ảnh hưởng ít/khó khai thác | Đánh giá compensating controls, không tự coi là vô hại |
| Smoke/integration test fail | Chặn; không deploy chỉ vì scan PASS |
| Bản vá buộc nâng DB major | Yêu cầu kế hoạch migration, backup/restore, rollback riêng |

**Tránh TOCTOU** (*time-of-check to time-of-use*): scan `:latest` lúc 09:00 rồi pull `:latest` lúc 10:00 có thể không còn là cùng artifact. Pin và triển khai theo digest đã kiểm tra.

### 12.4. Lịch kiểm tra bản vá

Không nên chỉ scan vào ngày phát hành image. Khi một CVE mới được công bố sau đó, image cũ đang chạy **vẫn có thể trở thành đối tượng ảnh hưởng**.

Một nhóm có thể tổ chức:

- **Khi có PR thay image/base/dependency:** scan candidate.
- **Theo lịch định kỳ:** scan lại digests đang triển khai với advisory database mới.
- **Khi có cảnh báo critical liên quan:** ưu tiên xác định affected services và khắc phục.
- **Sau triển khai:** ghi digest thực tế, tiếp tục theo dõi advisory.
- **Khi hết hỗ trợ upstream:** lập kế hoạch chuyển nhánh trước khi không còn security fixes.

Thời hạn cụ thể phải theo risk policy của tổ chức; không có một SLA chung áp dụng cho mọi ứng dụng và mọi CVE.

## 13. Troubleshooting khi chọn image hoặc cập nhật bảo mật

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `manifest unknown` khi pull | Sai tag, sai repository hoặc digest không tồn tại | Kiểm tra tên registry/namespace và reference từ nguồn chính thức |
| `pull access denied` / 401 | Private registry cần auth hoặc thiếu quyền | Kiểm tra quyền pull và credential an toàn; không paste token vào logs |
| Image gần giống official nhưng namespace lạ | Typosquatting hoặc mirror không được phê duyệt | Đối chiếu publisher từ website/tài liệu chính thức |
| Cùng tag nhưng CI chạy khác bản | Tag mutable, cache/pull thời điểm khác nhau | Ghi digest, pin artifact cho release |
| `docker compose pull` đã tải bản mới, container vẫn cũ | Chưa recreate sau pull | Chạy `up -d SERVICE`, kiểm tra container image ID |
| `docker compose restart` không cập nhật | Restart container hiện hữu | Dùng pull/build rồi up/recreate |
| Pin digest rồi không thấy security fix mới | Pin cố định nên không nhảy sang digest mới | Đề xuất/thẩm định digest mới, cập nhật Compose |
| Digest từ máy ARM không dùng được trên AMD64 | Pin sai platform manifest | Xác định index/manifest/platform bằng imagetools |
| `docker scout` hoặc `trivy` không tồn tại | Scanner không được cài hoặc quyền/plan không có | Ghi NOT_RUN, dùng tool được tổ chức phê duyệt |
| Scanner thấy CVE khác tuần trước | Advisory database cập nhật | Ghi ngày scan, image digest, đánh giá CVE thực sự |
| Scan PASS nhưng ứng dụng lỗi runtime | Scan không chứng minh tương thích ứng dụng | Chạy healthcheck, smoke/integration test và logs |
| Signature verify fail | Sai trusted identity/key, thiếu attestation hoặc artifact khác | Kiểm tra policy và nguồn khóa; không tắt verify tùy tiện |
| Chữ ký hợp lệ nhưng image có lỗ hổng | Signature chỉ xác nhận artifact/danh tính | Vẫn phải scan và vá |
| SBOM không có package thực tế | Công cụ không nhận dạng hoặc metadata thiếu | Dùng công cụ bổ sung, review build/source |
| Base image đã vá nhưng app vẫn bị CVE | Package ứng dụng chưa cập nhật | Update dependency, rebuild, scan cả app |
| Update PostgreSQL làm DB không lên | Major version/data format/extension không tương thích | Theo migration guide, backup, không xóa PGDATA |
| Nginx healthcheck xanh nhưng API 502 | Frontend sống, upstream API/proxy có lỗi | Xem Nginx config, service DNS, API health/log |
| Image chạy với quyền root sau cập nhật | Entrypoint/user/permissions thay đổi | Review cấu hình runtime; không dùng privileged để sửa vội |
| CI lộ registry token trong log | Script in URL/credential/env | Thu hồi token, scrub logs, dùng credential store/secrets đúng cách |
| Cleanup làm mất dữ liệu | `down -v` xóa named volume | Tách lifecycle image khỏi data, backup và phục hồi theo quy trình |

### 13.1. Điều tra khi image được cập nhật mà container không thay

Thực hiện theo thứ tự:

1. Xác nhận đúng thư mục, project và file Compose đã dùng.
2. Xem `docker compose config --quiet` để phát hiện cấu hình sai.
3. Xem `docker compose config --images` để biết image reference trong model.
4. Pull lại đúng service/registry nếu chính sách cho phép.
5. Xem `docker image inspect` và `docker buildx imagetools inspect`, không nhầm ID với digest.
6. Chạy `docker compose up -d SERVICE` để đối chiếu image/config với container.
7. Lấy `docker compose ps -q SERVICE` rồi inspect `.Image` của container mới.
8. Chạy smoke/integration tests và theo dõi health/log.
9. Nếu lỗi, rollback **đúng digest cũ** theo kế hoạch; không dùng `down -v`.

### 13.2. Không in output nhạy cảm khi xin hỗ trợ

Không gửi nguyên văn:

- Docker config đã nội suy có password/API token.
- `docker inspect` chứa environment/secrets metadata.
- `docker login` credential, registry auth configuration.
- Build logs chứa token hoặc secret bị dùng sai.
- Private key dùng ký image.

Chỉ chia sẻ registry/repository **không nhạy cảm**, digest, service name, error code, trạng thái health và log đã được làm sạch. Nếu credential đã lộ, phải thu hồi/rotation tại hệ thống cấp phát.

## 14. Bài tập tình huống

### 14.1. Tình huống A — image “na ná” chính thức

Một PR đổi:

```yaml
image: docker.io/library/nginx:stable-alpine
```

thành:

```yaml
image: randomaccount/nginx:stable-alpine
```

Lý do trong PR: “Image chạy nhanh hơn và cùng chức năng”.

**Cách đánh giá:** yêu cầu xác minh publisher, source, Dockerfile, provenance, SBOM, scan, quyền runtime và lý do dùng repository khác. **Chạy thành công không phải bằng chứng tin cậy.** Nếu không có bằng chứng phù hợp, giữ nguồn đã được phê duyệt.

### 14.2. Tình huống B — security fix đã phát hành nhưng hệ thống vẫn cũ

Registry tag `nginx:stable-alpine` đã trỏ tới bản mới; máy host vừa chạy `docker compose pull web`. Người vận hành chỉ chạy `docker compose restart web` và tuyên bố đã cập nhật.

**Cách đánh giá:** sai. Pull không thay container, restart chỉ chạy lại container cũ. Cần `docker compose up -d web` để áp dụng image và inspect image ID/digest container, sau đó test.

### 14.3. Tình huống C — image pin digest nhưng có CVE

Ứng dụng dùng `image: repo@sha256:...` suốt sáu tháng. Lần scan định kỳ mới phát hiện một CVE có bản sửa.

**Cách đánh giá:** pin digest giúp tái tạo, **không** tự vá. Chọn candidate digest mới từ publisher tin cậy, xác minh/quét/test rồi cập nhật file để triển khai.

### 14.4. Tình huống D — scanner không tìm thấy CVE

Một image được scanner báo 0 finding. Có thể cấp quyền mount Docker socket và chạy `privileged: true` không?

**Cách đánh giá:** không. Scanner không đánh giá đầy đủ mọi rủi ro runtime hoặc danh tính publisher. Quyền Docker socket/privileged cần được đánh giá riêng; đa số frontend/API không cần.

### 14.5. Tình huống E — cập nhật DB nhưng schema/volume cũ

Một bản PostgreSQL major mới không mở được data directory từ version cũ. Đồng nghiệp đề nghị `docker compose down -v`.

**Cách đánh giá:** từ chối trên dữ liệu cần giữ. Kiểm tra version compatibility, migration/backup và hướng dẫn nâng cấp chính thức. `down -v` có thể xóa dữ liệu chứ không giải quyết đúng migration.

## 15. Câu hỏi tự kiểm tra và đáp án

**Câu 1.** Hai image có cùng phần tên `nginx` nhưng khác namespace có nhất thiết cùng publisher không?

**Đáp án:** Không. Registry/namespace/repository là một phần định danh nguồn. Phải đối chiếu với nhà phát hành chính thức.

**Câu 2.** Docker Official Image có bảo đảm không chứa CVE không?

**Đáp án:** Không. Official là tín hiệu về nguồn/quy trình phát hành, không phải lời bảo đảm không có lỗ hổng.

**Câu 3.** Verified Publisher khác với việc image đã được ký bằng khóa được tổ chức tin cậy như thế nào?

**Đáp án:** Verified Publisher nói về danh tính publisher trong chương trình registry; chữ ký hợp lệ theo policy gắn artifact/digest với một danh tính/khóa tin cậy. Hai cơ chế không tương đương.

**Câu 4.** Vì sao `nginx:stable-alpine` có thể tạo ra hai image khác nhau trên hai CI run?

**Đáp án:** Tag mutable có thể trỏ sang manifest mới giữa hai thời điểm pull hoặc mỗi runner dùng cache khác.

**Câu 5.** Digest pin có lợi ích và giới hạn gì?

**Đáp án:** Nó giúp tham chiếu đúng nội dung/manifest đã chọn, thuận lợi cho reproducibility/rollback; nhưng không tự nhận bản vá mới.

**Câu 6.** Local image ID và registry manifest digest có luôn là một chuỗi giống nhau không?

**Đáp án:** Không. Chúng nhận diện các đối tượng khác nhau. Cần xem platform/index/manifest và metadata phù hợp.

**Câu 7.** `docker buildx imagetools inspect` có tự xác minh chữ ký image không?

**Đáp án:** Không. Nó cho thông tin manifest/platform từ registry; signature/provenance cần bước xác minh riêng theo chính sách.

**Câu 8.** SBOM có thay thế vulnerability scan không?

**Đáp án:** Không. SBOM là inventory component; scanner đối chiếu phiên bản với advisory và vẫn có thể thiếu thông tin hoặc finding.

**Câu 9.** Scanner trả 0 finding có chứng minh image an toàn tuyệt đối không?

**Đáp án:** Không. Có thể chưa có advisory hoặc scanner bỏ sót package/code path; cần các lớp kiểm soát khác.

**Câu 10.** `docker compose pull web` có tự thay container `web` đang chạy không?

**Đáp án:** Không. Nó cập nhật image cục bộ; cần `up`/recreate để container dùng image mới.

**Câu 11.** Vì sao `docker compose restart web` không phải lệnh cập nhật image?

**Đáp án:** Vì nó restart container đã tạo chứ không chọn lại image mới cho container.

**Câu 12.** Dockerfile `FROM base@sha256:...` đã pin. Chạy `docker compose build --pull api` có tự nâng base sang digest vá lỗi không?

**Đáp án:** Không. Cần thay bản pin base theo quy trình review, rebuild và kiểm thử.

**Câu 13.** Có nên scan tag vào buổi sáng rồi triển khai tag đó buổi chiều mà không cố định digest không?

**Đáp án:** Không nên. Tag có thể thay giữa thời điểm kiểm tra và triển khai; scan/deploy theo digest đã được xác minh để tránh TOCTOU.

**Câu 14.** Update frontend image có cần `docker compose down -v` không?

**Đáp án:** Không. `down -v` có thể xóa named volumes của database/broker; cập nhật frontend nên giới hạn phạm vi service và kiểm tra tương thích.

**Câu 15.** Một image ký đúng nhưng chứa lỗ hổng Critical có khả năng khai thác. Có được deploy chỉ vì signature pass không?

**Đáp án:** Không. Xác minh nguồn và đánh giá CVE là hai gate khác nhau; release phải đáp ứng cả hai theo policy.

**Câu 16.** Nếu scanner chưa được cài, nên ghi `SCAN=PASS` hay `SCAN=NOT_RUN`?

**Đáp án:** `NOT_RUN`. Một bước chưa thực hiện không thể xem là đạt yêu cầu bảo mật.

**Câu 17.** Vì sao phải kiểm tra platform khi pin multi-architecture image?

**Đáp án:** Index có thể tham chiếu manifest cho nhiều CPU/OS; pin sai manifest có thể không chạy được trên platform khác.

**Câu 18.** Một image là official nhưng yêu cầu chạy privileged để hoạt động, bạn nên làm gì?

**Đáp án:** Điều tra nhu cầu thực sự, phạm vi quyền và phương án giảm privilege. Official không tự hợp thức hóa quyền runtime quá rộng.

**Câu 19.** Vì sao image test runner/migration job cũng cần đánh giá nguồn?

**Đáp án:** Nó có thể nhận quyền kết nối DB, credentials hoặc filesystem đặc quyền dù không chạy mặc định, nên là một mắt xích supply chain quan trọng.

**Câu 20.** Ngoài CVE scan, cần làm gì trước khi cập nhật PostgreSQL/RabbitMQ?

**Đáp án:** Kiểm tra release notes, compatibility dữ liệu, backup/restore, migration, plugin, healthcheck, integration test và rollback strategy.

## 16. Checklist phê duyệt image và bản cập nhật

### Nguồn và artifact

- [ ] Registry, namespace và repository đã được xác minh từ nguồn chính thức/allowlist.
- [ ] Publisher/maintainer có danh tính và chính sách cập nhật rõ.
- [ ] Không có dấu hiệu typosquatting hoặc phụ thuộc vào image không rõ nguồn.
- [ ] Tag/version đang dùng còn được hỗ trợ; không coi `latest` là “mới nhất và an toàn nhất”.
- [ ] Đã ghi digest thực tế của candidate và platform cần triển khai.
- [ ] Đã phân biệt image index digest, platform manifest digest và local image ID.
- [ ] Chữ ký/provenance đã được xác minh nếu tổ chức yêu cầu; khóa/danh tính tin cậy đúng policy.
- [ ] SBOM có sẵn hoặc có bước tạo inventory; biết giới hạn bao phủ.

### Lỗ hổng và quyết định nâng cấp

- [ ] Scan trên **đúng digest/platform** dự kiến triển khai, có ngày và tool version.
- [ ] CVE findings được phân loại theo severity, exposure và fixed version.
- [ ] Không xem `0 CVE` là bằng chứng an toàn tuyệt đối.
- [ ] Nếu scanner không chạy, trạng thái là `NOT_RUN`, không phải `PASS`.
- [ ] Ngoại lệ bảo mật có owner, lý do, biện pháp giảm thiểu và ngày hết hạn.
- [ ] Đã đọc release notes và nhận diện breaking changes.
- [ ] Với image tự build, đã kiểm tra cả base OS và dependencies ứng dụng.
- [ ] Không lưu secrets trong Dockerfile/image layers hoặc log build.

### Compose, test và dữ liệu

- [ ] `docker compose config --quiet` PASS với đúng tập file/profile.
- [ ] Các image refs trong Compose khớp với artifact đã phê duyệt.
- [ ] `pull/build` và `up/recreate` được thực hiện theo đúng thứ tự; không chỉ `restart`.
- [ ] Đã kiểm tra image ID của container **thực sự đang chạy** sau deploy.
- [ ] Healthcheck và smoke/integration test PASS sau cập nhật.
- [ ] Host ports, network, user/capabilities và mounts không mở rộng đặc quyền ngoài ý muốn.
- [ ] Secrets dùng cơ chế cấp phát/rotation phù hợp, không in credential vào `config`/log.
- [ ] PostgreSQL/Redis/RabbitMQ volumes được giữ đúng nguồn và có backup khi cần.
- [ ] Không sử dụng `down -v` để áp dụng một image update.
- [ ] Digest cũ, rollback path và migration strategy đã được ghi nhận.
- [ ] Có lịch scan lại digests đang chạy khi xuất hiện advisory mới.

## 17. Tổng kết

- **Nguồn image đáng tin** bắt đầu từ việc xác định đúng registry, publisher, namespace, repository và quy trình build/phát hành. Official/Verified Publisher là tín hiệu hữu ích nhưng không thay đánh giá bảo mật.
- **Tag là tham chiếu có thể thay đổi**; **digest giúp xác định nội dung** nhưng không tự nhận security fixes. Cần định kỳ tìm và kiểm thử digest mới.
- **Image ID/container ID/manifest digest khác nhau**; với multi-platform image phải chọn đúng index/manifest cho môi trường chạy.
- **Signature/provenance**, **SBOM** và **vulnerability scanner** phục vụ các mục đích khác nhau; kết hợp chúng mới tạo được chuỗi kiểm chứng tốt hơn.
- **Một kết quả scan không có CVE không phải chứng nhận an toàn tuyệt đối.** Phải xét độ bao phủ, thời điểm, advisory và khả năng khai thác.
- **`docker compose pull` cập nhật image cục bộ**, **`docker compose up -d` áp dụng image/config cho container**, còn **`restart` chỉ chạy lại container cũ**.
- Với image tự build, cập nhật **base image và dependencies** rồi rebuild; một digest được pin trong Dockerfile cần **được đổi có chủ đích**.
- **Cập nhật image phải qua kiểm tra tương thích và integration test**, đặc biệt với DB/broker chứa dữ liệu bền vững.
- **Không xóa named volumes để “sửa image cũ”.** Dữ liệu và image có vòng đời khác nhau; rollback còn cần kế hoạch migration/backup.
- **CI nên scan artifact sẽ triển khai, lưu digest, giữ bằng chứng policy và fail closed khi thiếu kiểm tra bắt buộc**, tránh scan một tag rồi deploy nội dung khác.

### Tài liệu chính thức để đọc thêm

- [Docker Docs — Docker Hub](https://docs.docker.com/docker-hub/)
- [Docker Docs — Docker Official Images](https://docs.docker.com/docker-hub/image-library/trusted-content/)
- [Docker Docs — Compose services: image](https://docs.docker.com/reference/compose-file/services/#image)
- [Docker Docs — docker compose pull](https://docs.docker.com/reference/cli/docker/compose/pull/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker compose build](https://docs.docker.com/reference/cli/docker/compose/build/)
- [Docker Docs — docker buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/)
- [Docker Docs — Build best practices](https://docs.docker.com/build/building/best-practices/)
- [Docker Docs — Docker Scout](https://docs.docker.com/scout/)
- [Docker Docs — Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Sigstore — Cosign documentation](https://docs.sigstore.dev/cosign/)
- [Trivy — Container image scanning](https://trivy.dev/latest/docs/target/container_image/)

Chọn đúng image là bước đầu của bảo mật chuỗi cung ứng. Một quy trình đáng tin cậy phải giải thích được **ai phát hành image, artifact nào thực sự được tải và chạy, thành phần nào có rủi ro, bản vá nào đã được kiểm thử và làm sao quay về trạng thái trước khi phát sinh sự cố**. Khi dùng Compose để dựng ứng dụng nhiều container, những kiểm tra này cần được thực hiện nhất quán cho **tất cả service**, kể cả database, cache, message broker và công cụ test chỉ bật theo profile.
