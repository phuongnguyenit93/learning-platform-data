# Đối chiếu SBOM với thành phần thực tế trong image

## 1. Một SBOM hợp lệ chưa chắc mô tả đúng image

Một nhóm DevSecOps vừa tạo Software Bill of Materials (SBOM) cho image của dịch vụ API. File SPDX JSON hợp lệ, có hàng trăm package và đã được lưu cùng bản phát hành. Tuy nhiên, người kiểm tra phát hiện ba dấu hiệu bất thường:

1. SBOM được tạo từ `package-lock.json` của repository, nhưng image cuối chạy trên một Linux base khác với môi trường phát triển.
2. Image chứa một binary tải ở bước `RUN`; binary này không xuất hiện trong lockfile.
3. SBOM được gắn với tag `api:stable`, còn Kubernetes hiện chạy một digest khác sau lần cập nhật tag gần nhất.

Trong tình huống này, **có SBOM** không đồng nghĩa **đã kiểm kê đúng các thành phần thực tế nằm trong artifact được phát hành**. Một SBOM có thể đúng cú pháp nhưng sai đối tượng, sai thời điểm, thiếu package, thừa dependencies chỉ phục vụ build hoặc chứa version không khớp với image.

Bài học thuộc chương **Kiểm kê thành phần** của module **DEVSECOPS_CONTAINER_SECURITY**, tập trung vào một năng lực khó nhưng thiết yếu: **kiểm chứng SBOM bằng những bằng chứng độc lập lấy từ chính OCI image**. Đây là cầu nối từ thiết kế image, build và quản trị SBOM sang quét CVE, kiểm soát registry, bảo vệ Pod/Kubernetes, giám sát runtime và ứng phó sự cố chuỗi cung ứng.

**Nguyên tắc cốt lõi:** Đối chiếu SBOM không phải chỉ đếm số dòng JSON hay so tên package bằng chuỗi. Phải xác nhận **đúng artifact, đúng platform, đúng phạm vi**, rồi giải thích được **mỗi chênh lệch** giữa SBOM và các nguồn bằng chứng trong image.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích phạm vi SBOM và các loại nguồn bằng chứng để đối chiếu với image.
2. Phân biệt image digest, index digest, manifest digest, config/image ID và mutable tag.
3. Kiểm tra package inventory trong hệ điều hành, thư viện ngôn ngữ, binary, archive và image metadata.
4. Xây bảng đối chiếu theo tên/version/package type/PURL/architecture thay vì so tên thuần túy.
5. Phân loại chênh lệch thành **missing, extra, version mismatch, identity mismatch, scope mismatch, uncertain**.
6. Phát hiện sai lệch do multi-stage build, image đa kiến trúc, deleted layers, package manager database và công cụ scanner.
7. Thực hành với image lab không chứa bí mật, kết hợp Syft, Docker và công cụ đọc package database.
8. Xây CI gate có kiểm soát, xử lý ngoại lệ, cập nhật bằng chứng và đối chiếu với image thực chạy trong Kubernetes.

## 2. Xác định đối tượng trước khi đối chiếu

### 2.1. “Image thực tế” nghĩa là image nào?

Container image thường được mô tả theo OCI bằng manifest hoặc index, image configuration và các filesystem layer blobs. Tên như `registry.example.org/team/api:stable` chỉ là **reference**; tag có thể thay đổi qua những lần push.

Một release nhiều kiến trúc có thể được tổ chức như sau:

~~~mermaid
flowchart TD
    T["Tag api:stable"] --> IDX["OCI image index digest I"]
    IDX --> A["linux/amd64 manifest digest A"]
    IDX --> B["linux/arm64 manifest digest B"]
    A --> L1["Layers/config amd64"]
    B --> L2["Layers/config arm64"]
    L1 --> S1["SBOM amd64"]
    L2 --> S2["SBOM arm64"]
    IDX -.-> E["Release evidence: index + subject mapping"]
~~~

Nếu pipeline tạo SBOM cho A nhưng workload chạy B, hai bộ thành phần có thể khác vì kiến trúc, cách build, package revision hoặc base image. Do đó phải xác định:

- Registry/repository và loại reference.
- **Image index digest** nếu có.
- **Platform manifest digest** cần phân tích.
- `os/architecture/variant` nếu áp dụng.
- Image configuration ID và layer digests khi điều tra sâu.
- Build ID, commit, Dockerfile target và thời điểm tạo SBOM.

### 2.2. Phân biệt những loại digest thường bị nhầm

| Định danh | Nó mô tả gì? | Vai trò trong đối chiếu |
|---|---|---|
| Tag | Bí danh có thể di chuyển | Phục vụ UX, không đủ để khóa kết quả kiểm định |
| Index digest | Object chọn nhiều platform manifests | Định danh release multi-platform |
| Manifest digest | Descriptor cho config và layers của một platform | Subject cụ thể để scan image |
| Config digest / Docker image ID | Nội dung cấu hình image | Hỗ trợ nhận dạng local image; **không tự bằng registry manifest digest** |
| Layer blob digest | Nội dung một blob được phân phối | Điều tra filesystem diffs, deleted files |
| `rootfs.diff_ids` | Digest layer diff chưa nén | Không nhất thiết bằng blob digest trong manifest |

Không đổi nhãn tùy tiện: một trường `imageID` của runtime có thể được trình bày với prefix hoặc đối tượng khác loại digest đang ghi ở PodSpec. Cần ghi rõ **loại object** chứ không chỉ copy 64 ký tự hash rồi coi là khớp.

### 2.3. Ghi “khế ước kiểm định”

Trước khi chạy tool, nhóm nên thống nhất một phiếu:

~~~yaml
# PSEUDO-RECORD: ví dụ mô hình, không phải cấu hình cho phần mềm cụ thể.
verification_target:
  repository: registry.example.org/team/api
  requested_reference: release-2026-placeholder
  index_digest: sha256:REPLACE_WITH_VERIFIED_INDEX_DIGEST
  platform: linux/amd64
  manifest_digest: sha256:REPLACE_WITH_VERIFIED_MANIFEST_DIGEST
  build_id: REPLACE_WITH_APPROVED_CI_RUN
  source_commit: REPLACE_WITH_COMMIT_SHA
  final_stage: runtime
  inventory_scope: final_merged_filesystem
  generator: approved-sbom-tool
  generator_version: REPLACE_WITH_TOOL_VERSION
~~~

Mọi digest và thông tin trong ví dụ là **placeholder**, không phải giá trị có thể chạy. Trong thực tế cần lấy chúng từ build output/registry và xác minh độc lập. Đừng dùng một object khác cho bước scan, bước báo cáo và bước deploy.

## 3. Những nguồn nào được dùng làm bằng chứng “thành phần thực tế”?

Không có một lệnh đơn lẻ tạo ra “sự thật tuyệt đối” về tất cả thành phần trong mọi container image. Cần **tam giác hóa nhiều nguồn độc lập**:

| Nguồn kiểm tra | Thấy được | Không thấy chắc chắn |
|---|---|---|
| Package database của OS | Các package do apk/dpkg/rpm quản lý, version, revision | Binary cài thủ công; file package đã bị thay ngoài package manager |
| Language package metadata | npm/pip/JAR/Go/Rust/.NET packages nếu metadata còn | Vendored/minified/static embedded code thiếu metadata |
| Filesystem cuối (merged rootfs) | File, binary, shared libraries, archive đang có trong image | Files đã bị whiteout ở layer mới; runtime mounts |
| OCI layer-by-layer | Files trong layer cũ, kể cả path bị xóa ở layer sau | Ý nghĩa thực thi của một binary hoặc dữ liệu chỉ đến từ runtime |
| Source lockfiles | Declared/resolved dependencies ở source | Runtime OS/base packages, compiled output thực tế |
| Image config/history | Env, labels, command và dấu vết build | Không liệt kê chắc chắn nội dung mọi file/layer |
| Build provenance | Toolchain, source, builder, inputs theo mức công bố | Không tự chứng minh SBOM đầy đủ hay builder đáng tin |
| Registry/index metadata | Manifest, platform, descriptors và attestations | Nội dung từng package nếu không phân tích layers |
| Runtime/Kubernetes inventory | Container image references/imageIDs thực chạy | Không thay thế kiểm kê package của image |

**Đừng lấy một nguồn làm tiêu chuẩn tuyệt đối rồi dùng nguồn ấy tự chấm kết quả của chính nó.** Ví dụ scanner A lấy package list từ apk database, rồi ta kiểm tra kết quả A bằng lại cùng dữ liệu apk database: phép so sánh này hữu ích để xác nhận parser, nhưng không phát hiện binary ngoài hệ thống quản lý package.

### 3.1. Hệ điều hành, thư viện và ứng dụng là ba lớp khác nhau

Một image Java có thể chứa:

1. Package OS (ví dụ `libc`, `ca-certificates`) do distro quản lý.
2. JVM/runtime với nhiều module.
3. JAR ứng dụng có dependencies lồng bên trong.
4. Binary/script tiện ích được `COPY` hoặc tải về mà không cài qua package manager.

Nếu SBOM chỉ liệt kê package OS thì chưa chứng minh toàn bộ ứng dụng đã được kiểm kê. Nếu SBOM chỉ đọc `pom.xml` thì cũng chưa chứng minh OS layer đã được kiểm kê.

### 3.2. “Có file” không phải lúc nào cũng “có package”

Một file `/app/healthcheck.sh` được `COPY` vào image là thành phần thực tế của filesystem nhưng không nhất thiết xuất hiện như một **package entry** trong SBOM. Có thể cần một **file inventory** riêng hoặc thêm application component với identity/hash theo chính sách. Ngược lại, package database có thể liệt kê package dù file nào đó của package bị xóa sau cài đặt.

Vì vậy kiểm định nên tách:

- **Package identity completeness:** đủ package có metadata nhận diện?
- **Artifact/file coverage:** file/binary quan trọng được khai báo/định danh ở đâu?
- **Provenance coverage:** nguồn và cách tạo/copy thành phần có bằng chứng không?

## 4. Phân biệt “hiện diện”, “được đăng ký” và “có thể khai thác”

Giả sử apk database ghi package `example-lib` version X, nhưng một file `libexample.so` trong rootfs đã bị ghi đè bởi bản custom. Khi đó:

- Package manager vẫn có thể báo **X đã được cài**.
- Bytes của file hiện diện có thể **không còn giống** version X do package manager cung cấp.
- SBOM dựa vào package database có thể ghi X hoàn toàn hợp lý theo nguồn, nhưng **chưa đủ chứng minh binary thực tế tương ứng X**.
- CVE scanner cần nhiều ngữ cảnh: distro advisory, binary identity, runtime usage, build origin và mức độ phơi lộ.

Tương tự, một package tồn tại trong image không tự có nghĩa vulnerability của nó khai thác được trong workload. Nhưng **“không dùng đến” cũng không phải lý do bỏ package khỏi SBOM**; SBOM ghi inventory, phân tích exploitability/VEX là một lớp khác.

### 4.1. Bốn loại câu khẳng định

| Câu khẳng định | Bằng chứng phù hợp |
|---|---|
| Package P version V **được package manager ghi nhận** | Database/metadata OS hoặc language |
| Binary F **thực sự có trong filesystem image** | File listing/hash từ đúng image rootfs |
| Binary F **được tạo từ source/dependency S** | Build provenance, checksums, reproducible build/forensic evidence |
| Lỗ hổng C **ảnh hưởng workload đang chạy** | Package/advisory match + runtime/config/reachability analysis |

Đối chiếu SBOM chủ yếu củng cố hai khẳng định đầu và hỗ trợ khẳng định thứ ba; **không thể tự chứng minh toàn bộ khẳng định thứ tư**.

## 5. Chuẩn hóa danh tính package trước khi so

### 5.1. Tên trùng nhau chưa chắc là cùng package

`openssl` trong distro Debian, Alpine và một language package cùng tên có thể không có cùng semantics. Ngay trong Linux, một package có namespace, release, architecture và vendor patch level khác nhau.

Không dùng mỗi chuỗi `name` làm khóa duy nhất. Một khóa so sánh thực dụng có thể gồm:

~~~text
package identity candidate =
  ecosystem / package-manager
  + namespace or distribution
  + name (normalized)
  + version and revision
  + architecture or platform
  + qualifiers / source / PURL (nếu có)
~~~

**PURL (Package URL)** là một cách định danh rất hữu ích nhưng không phải mọi thành phần đều có PURL, và một PURL không tự xác thực nguồn build hay hashes. Khi package không có định danh chuẩn, đánh dấu **identity uncertain** thay vì ép khớp.

### 5.2. Version và release khác nhau

| Hệ | Đặc điểm cần giữ | Sai lầm thường gặp |
|---|---|---|
| Alpine/apk | Version có revision distro như `-r0` | Cắt revision rồi cho rằng đã cùng bản |
| Debian/dpkg | Epoch/upstream/debian revision có thể quan trọng | Chỉ so upstream version |
| RPM | Name, epoch, version, release, architecture | Bỏ release và architecture |
| npm | SemVer và dependency resolution trong installed tree | Cho rằng mọi package trong lockfile nằm trong production image |
| Python | Distribution metadata, wheel versions, editable installs | Nhầm import/module name với package distribution name |
| Maven/Gradle | Group/artifact/version/classifier, shading | Chỉ so artifact name, bỏ group/classifier |
| Go | Module versions và replacement/vendor info | Tưởng mọi module trong go.mod đều được link vào executable |
| C/C++ | Binary, SONAME, shared/static linkage | Khẳng định version từ filename mà không kiểm tra |

Tính tương đương version phải do **quy tắc đúng hệ sinh thái** xác định. Với distro backport, một version có vẻ cũ theo upstream vẫn có thể đã nhận security patch từ vendor.

### 5.3. Quan hệ giữa package và file cần kiểm chứng

Một database có thể chứa bản ghi package, trong khi file đã bị thao tác thủ công. Khi nghi ngờ:

1. Đọc package database.
2. Kiểm tra file paths package được khai báo sở hữu.
3. Kiểm tra file thực tế và checksums nếu có dữ liệu đáng tin.
4. So provenance của custom file hoặc bước `COPY`/`RUN`.
5. Ghi kết quả riêng: **package metadata match** và **file integrity match**.

Không chạy chương trình nghi vấn chỉ để hỏi `--version` trên host production. Nên ưu tiên phân tích tĩnh trong sandbox và công cụ do tổ chức phê duyệt.

## 6. Lập bảng reconciliation: missing, extra, mismatch

### 6.1. Mô hình tập hợp

Gọi:

- **A** là các package identities được rút từ SBOM cho digest/platform D.
- **B** là package identities quan sát được từ những nguồn bằng chứng độc lập trong chính image D.

Nếu đã chuẩn hóa **trên cùng phạm vi**, ta có:

~~~text
Matched = A ∩ B
Only in SBOM = A − B
Only in evidence = B − A
~~~

Nhưng so sánh tập hợp chỉ là khởi đầu. Một record không khớp có thể do tên khác, package type khác, version mismatch, scanner bỏ sót hoặc package chỉ có ở build stage. Phải **phân loại nguyên nhân** trước khi quyết định fail.

### 6.2. Bảng phân loại chênh lệch

| Trạng thái | Ý nghĩa ban đầu | Cần làm |
|---|---|---|
| `MATCH_EXACT` | Cùng package identity/version/scope | Lưu evidence, xem xét file integrity khi có rủi ro |
| `MATCH_EQUIVALENT` | Khác cách biểu diễn nhưng tương đương theo rule rõ | Ghi normalization rule và nguồn |
| `SBOM_ONLY` | Có trong SBOM, nguồn B chưa thấy | Kiểm tra dev/build-only, static/bundled hoặc metadata thiếu |
| `IMAGE_ONLY` | Có trong image B, SBOM không nhận ra | Triage ưu tiên: tool coverage, custom package, archive/binary |
| `VERSION_MISMATCH` | Cùng identity nhưng version/release khác | Kiểm tra digest, platform, stale SBOM, distro revisions |
| `IDENTITY_AMBIGUOUS` | Không đủ metadata để match chắc chắn | Lưu uncertainty, thu thêm provenance/hash |
| `SCOPE_MISMATCH` | Một bên là source/builder/layer cũ, bên kia final rootfs | Tách đúng phạm vi rồi so lại |
| `EVIDENCE_CONFLICT` | Package DB và bytes file mâu thuẫn | Kiểm tra file tampering, custom patch, integrity |

Không dùng `SBOM_ONLY` một cách mặc định như “SBOM sai”. Ví dụ một SBOM source có test-only package nhưng runtime image không cài là chênh lệch **scope**, không phải bằng chứng scanner lỗi.

### 6.3. Bảng mẫu một image giả

| Thành phần | SBOM ghi | Bằng chứng image | Kết luận |
|---|---|---|---|
| `busybox` | Alpine package với revision V1 | apk database cùng revision V1 | `MATCH_EXACT` |
| `ca-certificates` | Version V2 | apk database version V3 | `VERSION_MISMATCH`; kiểm tra digest/tool |
| `private-client` | Không có | `/usr/local/bin/private-client` tồn tại | `IMAGE_ONLY` ở mức file; phải truy nguồn |
| `test-framework` | npm dev dependency | Không hiện trong final filesystem | `SCOPE_MISMATCH` nếu SBOM nguồn là source |
| `static-crypto-lib` | Không có | Chỉ có thể nhúng trong ELF | `IDENTITY_AMBIGUOUS`; cần binary/build analysis |

Giá trị V1/V2/V3 chỉ minh họa, không phải tên version thật của Alpine. Dấu vết file đơn lẻ là lý do điều tra, **không đủ tự kết luận một package cụ thể đã được cài**.

### 6.4. Mức độ ưu tiên xử lý

Không phải mọi mismatch có cùng mức độ nghiêm trọng. Đề xuất:

- **Chặn release (theo policy):** sai digest, SBOM không đọc được, component nghi độc hại chưa giải thích, version conflict ở package trọng yếu, scanner thiếu phạm vi platform bắt buộc.
- **Triage có thời hạn:** package chưa định danh, source/build-only discrepancy, metadata bị rút gọn nhưng có nguồn thay thế đáng tin.
- **Chấp thuận có căn cứ:** khác biệt do alias chuẩn, version scheme có quy tắc tương đương, thành phần không thuộc scope được khai báo rõ.

Những tiêu chí này cần owner và rule cụ thể của tổ chức, không áp đặt mọi mismatch đều là lỗ hổng.

## 7. OS package database: nguồn đối chiếu hữu ích nhưng không tuyệt đối

### 7.1. Alpine và apk

Trong image Alpine có `apk` và database package được giữ lại, lệnh:

~~~bash
# Chỉ với container lab được phép chạy.
apk info
apk info -v
~~~

có thể liệt kê tên và package version/revision được cài. Alpine package database thường ở khu vực như `/lib/apk/db/installed`, nhưng đường dẫn và khả năng truy cập cần được xác minh trên image cụ thể. Không cần chỉnh sửa database chỉ để kiểm tra.

### 7.2. Debian/Ubuntu và dpkg

Ví dụ trong image có dpkg tools:

~~~bash
dpkg-query -W
~~~

Kết quả thường chứa package và version theo hệ Debian. Với multiarch, package architecture và trạng thái cài đặt rất quan trọng. Một danh sách từ `dpkg-query` khác một SBOM package-by-package chưa chắc do tool sai; cần kiểm tra những entry có trạng thái chưa cài hoàn chỉnh, virtual packages hoặc architecture qualifiers.

### 7.3. RPM-based distributions

Trong image có rpm tool:

~~~bash
rpm -qa
~~~

Khi xây bảng đối chiếu, cần xét **epoch/version/release/architecture**. Không cắt revision để so hời hợt với upstream version.

### 7.4. Distroless và scratch

Một số final images không có shell hoặc package manager CLI, nhưng vẫn có package metadata, language runtime hoặc binary được copy từ builder. Một số khác (ví dụ `scratch`) gần như không có thông tin package OS.

**Không cài shell/công cụ vào final image chỉ để đối chiếu:** làm vậy thay đổi artifact đang đánh giá. Thay vào đó dùng scanner ngoài container đọc OCI image/archive, phân tích package databases nếu có, hoặc bổ sung **source/toolchain SBOM và binary provenance**.

### 7.5. Package-manager inventory và filesystem integrity

Một package được ghi “installed” trong database có thể không còn đủ file sau khi Dockerfile `RUN rm` thủ công. Ngược lại, file copy từ stage khác có thể không có package DB entry. Cần nhìn cả hai chiều:

- **Installed inventory:** package manager nói gì?
- **Observable files:** file nào thực sự có trong final image?
- **Ownership:** file thuộc package nào theo metadata?
- **Integrity:** checksum hoặc provenance có chứng minh file chưa bị thay không?

Không gộp các câu trả lời thành một boolean “package exists”.

## 8. Language dependencies: từ manifest đến byte trong final image

### 8.1. Node.js

`package-lock.json` có thể chứa dependency cho development/test và optional packages. Một production image chạy `npm ci --omit=dev` có thể không có tất cả package trong lockfile.

Đối chiếu đúng:

1. Xác định `node_modules` thực sự được copy/cài vào final stage hay bundle được build.
2. Xem `package.json` và metadata trong các package được cài.
3. Phân biệt prod vs dev/optional/peer dependency.
4. Nếu ứng dụng bundle/minify code, kết hợp SBOM từ source/lockfile và build provenance; không khẳng định mọi dependency còn nguyên thư mục package.

### 8.2. Python

`requirements.txt` liệt kê yêu cầu; final image có thể chứa installed distributions dưới `site-packages` cùng `.dist-info`/`.egg-info`, wheels hoặc binaries. Một module import name không nhất thiết trùng package distribution name.

Khi đối chiếu:

- Đọc metadata distributions (nếu hiện diện).
- So normalized distribution name/version với SBOM Python packages.
- Nhận diện editable installs, vendored code hoặc wheel tự xây.
- Xác minh platform-specific wheels/native extensions.

Không chạy `pip freeze` trên host khác rồi coi kết quả là inventory của image production.

### 8.3. Java, Maven/Gradle và JAR

Một fat/uber JAR có thể đóng nhiều dependencies vào một archive hoặc shade/relocate classes. Đọc `pom.xml`/Gradle lockfile không chứng minh mọi dependency vẫn tồn tại dưới dạng JAR riêng.

Cần:

- Kiểm tra archive layers và nested JARs khi tool hỗ trợ.
- Đối chiếu group/artifact/version, classifier và shaded contents.
- Gắn JAR application với output digest và build provenance.
- Ghi nhận giới hạn khi metadata bị loại.

### 8.4. Go, Rust và C/C++

Một static Go binary có thể chứa nhiều module nhưng không có `node_modules` hoặc OS package manager entry. Rust/C/C++ tương tự với linking static hoặc vendored libraries. Cách đối chiếu có thể cần:

- Module manifest + lock/vendor metadata.
- Build-info có trong binary nếu còn và công cụ hỗ trợ.
- Symbol/library identifiers, ELF dependencies và hashes.
- Reproducible build hoặc provenance từ toolchain đáng tin.

Đối với code đã tối ưu hoặc strip symbols, có những thành phần **không thể chứng minh đầy đủ chỉ từ image cuối**. Ghi rõ mức độ chắc chắn thay vì tự gán package/version.

## 9. Kiểm tra file, binary và thư viện ngoài package manager

### 9.1. Những đường vào image thường bị SBOM bỏ sót

Một Dockerfile có thể:

~~~dockerfile
# Cú pháp minh họa; nguồn thực phải được phê duyệt.
COPY ./out/custom-helper /usr/local/bin/custom-helper
COPY ./vendor/bundle.dat /opt/app/bundle.dat
~~~

Hai file hiện diện trong final filesystem; nhưng nếu thiếu metadata package, scanner không nhất thiết tạo package entry cho chúng.

Các dấu hiệu cần kiểm tra:

- Executables trong `/usr/local/bin`, `/opt`, `/app` hoặc custom paths.
- Shared libraries `*.so`, dynamic loader requirements.
- Archives `.jar`, `.war`, `.whl`, `.zip`, `.tar` trong runtime.
- Source maps, bundled JS/CSS, WASM modules.
- Shell scripts tải qua `RUN curl` hoặc `ADD` URL.
- Model/data assets có rủi ro supply-chain riêng dù không phải package.

### 9.2. File inventory và SBOM bổ sung nhau

**File inventory** có thể ghi path, file type, size, hash và ownership. **SBOM** mô tả package/component identity và quan hệ. Nếu một file executable không có package ID, không tự tạo PURL từ tên file; đánh dấu **unmanaged artifact** và yêu cầu:

- Nguồn tải và publisher.
- Hash/checksum hoặc signature.
- Build step sinh ra file.
- Source commit/release reference.
- Người sở hữu và quy trình cập nhật.

### 9.3. Kiểm tra binary an toàn

Không nhất thiết chạy executable không đáng tin để đọc version. Có thể dùng những công cụ phân tích tĩnh đã được phép trong sandbox, kiểm tra định dạng ELF/PE/Mach-O, metadata build hoặc hash. **Không giải nén archive không tin cậy bằng đường dẫn tùy ý trên host production**; tar/zip có thể chứa path nguy hiểm.

Các chuỗi được tìm thấy bằng `strings` có thể chỉ là dấu vết, không phải bằng chứng xác thực version; cần đối chiếu nguồn và hash.

## 10. Merged filesystem và historical layers: phải nói rõ phạm vi

### 10.1. Một file bị xóa ở layer sau

~~~dockerfile
# CHỈ MINH HỌA — không dùng secret thật.
FROM alpine:3.20
RUN printf 'LAB_ONLY_NOT_A_SECRET\n' > /tmp/marker.txt
RUN rm /tmp/marker.txt
~~~

Container cuối có thể không thấy `/tmp/marker.txt`, nhưng blob của layer trước vẫn có thể giữ bytes file. Cơ chế whiteout ở layer trên che path khỏi góc nhìn cuối chứ không ghi đè blob bất biến của lớp dưới.

### 10.2. Hai inventory có mục đích khác nhau

| Phạm vi | Câu hỏi | Cần khi nào? |
|---|---|---|
| **Final merged rootfs SBOM** | Package nào được nhận diện trong filesystem image cuối? | Runtime vulnerability triage, release inventory |
| **All-layers inspection** | File/package có tồn tại trong bất kỳ historical layer nào? | Secret/data leakage, supply-chain forensic, retention |
| **Builder/cache inventory** | Build toolchain/intermediate artifacts còn ở đâu? | Build security, cache governance |

Không mặc định một scanner chạy trên image quét cả deleted layers. Phải kiểm tra chính xác mode/scanner scope. Một package chỉ từng xuất hiện trong layer rồi bị gỡ không tự còn là runtime executable; tuy nhiên **bytes trong layer có thể vẫn bị tải/phân tích**. Không gộp hai loại rủi ro.

### 10.3. History khác với layer contents

`docker image history --no-trunc` có thể cho thấy lệnh tạo và xóa file, nhưng không chứng minh mọi bytes đã được nhận diện. Một history entry metadata có thể không tạo filesystem layer. Kiểm định SBOM phải có **file/package evidence**, không dựa vào số history rows.

## 11. Base image, multi-stage và sự khác nhau giữa builder/final

### 11.1. Phạm vi được kế thừa

Một final image có thể kế thừa layers của base runtime và chỉ copy artifact từ builder stage. Các packages như compiler, package manager hoặc test tools của builder không nhất thiết tồn tại trong final filesystem.

~~~mermaid
flowchart LR
    SRC["Source + build context"] --> B["Builder image/stage"]
    TOOL["Compiler & toolchain"] --> B
    B --> O["Approved output /out/app"]
    BASE["Runtime base image layers"] --> F["Final image"]
    O --> F
    B -.-> CACHE["Builder/cache provenance"]
    F --> S["Final image SBOM"]
    B -.-> T["Builder/toolchain inventory"]
~~~

So SBOM final với danh sách package của builder mà không điều chỉnh scope sẽ tạo rất nhiều `SBOM_ONLY` hoặc `IMAGE_ONLY` sai nghĩa.

### 11.2. Cần hai kiểu kiểm soát

- **Runtime inventory:** những component thực sự còn trong final image và có thể hiện diện ở workload.
- **Build supply-chain inventory:** những toolchain/intermediate inputs được dùng để tạo artifact, kể cả khi không còn trong final image.

Đặc biệt với compiler bị compromise, final image SBOM hoàn toàn “sạch” không bảo đảm binary đã build đúng. Phải đánh giá builder provenance, cache/IAM và integrity riêng.

### 11.3. Distro packages có thể được backport

Nếu version string của package OS trông cũ, không suy rằng image chưa được vá. Distro vendor có thể backport patch và tăng release/revision. Khi đối chiếu CVE, dùng đúng distro package metadata và official advisory, không chỉ upstream SemVer.

## 12. Multi-platform: kiểm đúng từng image manifest

### 12.1. Vì sao một SBOM không đủ cho cả index?

Ví dụ build:

~~~bash
# Cú pháp minh họa, cần registry/builder được phép:
docker buildx build --platform linux/amd64,linux/arm64 \
  -t registry.example.org/team/api:training --push .
~~~

Output có thể là index trỏ đến hai manifests, mỗi manifest có layers/binaries khác. Một số package versions và native libraries có thể khác theo architecture.

**Cần chính sách rõ**:

1. Inventory index-level release.
2. Lấy danh sách platform manifests và digests thực.
3. Quét/gắn SBOM theo mỗi platform được phát hành.
4. Xác minh index/child manifest relation.
5. Đối chiếu với những nền tảng thực sự được chạy trên Kubernetes nodes.

### 12.2. Không đồng nhất “cùng tag” với “cùng component set”

Ngay cả khi hai platforms được build cùng commit và Dockerfile, compiler output và OS packages không bắt buộc byte-identical hoặc version-identical. Mỗi manifest cần SBOM/coverage phù hợp.

### 12.3. Kết quả scanner phải ghi platform

Một report tốt có các trường:

~~~text
Release index digest: verified sha256 value
Child manifest digest: verified sha256 value
OS/architecture: linux/arm64
SBOM generator/version: ...
Inventory scope: final merged filesystem
Known limitations: ...
Verification status: PASS/FAIL/REVIEW
~~~

Không tự lấy tên thư mục `arm64` trong source thay cho platform được ghi trong registry manifest.

## 13. Một quy trình kiểm chứng có thể tái lập

### 13.1. Chuỗi công việc

~~~mermaid
flowchart TD
    I["Input: verified digest + platform"] --> SB["Read SBOM + subject/schema"]
    I --> FS["Inspect actual image files/package DB"]
    I --> B["Inspect build provenance + context"]
    SB --> N["Normalize component identities"]
    FS --> N2["Normalize observed evidence"]
    N --> CMP["Reconcile component-by-component"]
    N2 --> CMP
    B -.-> CMP
    CMP --> TRI["Classify missing/extra/version/scope"]
    TRI --> G{"CI policy pass?"}
    G -->|"Yes"| OK["Approve digest + archive evidence"]
    G -->|"No"| FIX["Investigate, rebuild/rescan or exception"]
~~~

### 13.2. Quy trình từng bước

1. **Khóa đích:** xác định repository, digest, manifest/index, platform và build run.
2. **Đọc SBOM:** kiểm tra SPDX/CycloneDX version, producer, subject, thời gian, generator warnings.
3. **Xác minh integrity/trust:** nếu là attestation, kiểm tra subject, signature/builder identity theo policy; nếu file rời, có binding audit được.
4. **Thu thập evidence:** OS package database, language metadata, file/binary inventory, lịch sử các build steps liên quan.
5. **Chuẩn hóa:** package manager, distro, name/version/revision, PURL, architecture, confidence.
6. **Đối chiếu:** tìm exact/equivalent matches và các nhóm chênh lệch.
7. **Giải thích:** kiểm tra scope (source/builder/final), scanner limitation, build drift và file integrity.
8. **Ra quyết định:** theo gate, owner, severity và exception expiry.
9. **Lưu lại:** digest, platform, SBOM hashes, evidence, tool versions, mismatches và triage.
10. **Đối chiếu runtime:** xác định workload thực sự đang chạy đúng image có inventory đã xác minh.

### 13.3. Những bằng chứng không nên thiếu

| Evidence | Lý do |
|---|---|
| Manifest/index digest + platform | Chống scan nhầm tag/platform |
| SBOM file hash/attestation reference | Chống đổi tài liệu không kiểm soát |
| Generator/version/schema | Diễn giải khả năng nhận diện và tính tương thích |
| Package database snapshot hoặc bản ghi nguồn được phép | Đối chiếu independent metadata |
| File inventory/hash của binary trọng yếu | Phát hiện component không do package manager quản lý |
| Build provenance, base digest, source commit | Giải thích nguồn phần mềm |
| Mismatch table có classification | Chứng minh xử lý chênh lệch có căn cứ |
| Exception/owner/expiry | Quản trị trường hợp chưa thể kết luận |
| Deployment imageID/digest | Kết nối kiểm định với production |

**Không đưa raw secrets, private key, image tar nhạy cảm hoặc CI env dump vào ticket**. Nên lưu evidence đã redacted ở nơi phân quyền đúng.

## 14. Lab A — Đối chiếu SBOM với apk database của chính image

### 14.1. Mục tiêu và điều kiện

Lab quan sát một package thực tế theo **hai nguồn**: file SPDX JSON được Syft sinh từ image và danh sách packages do apk đọc trong container cùng image.

Điều kiện:

- Môi trường lab được phép dùng Docker Engine/BuildKit và Syft từ nguồn đã được phê duyệt.
- Có công cụ `jq` để xem JSON và shell tương thích Bash.
- Base `alpine:3.20` là ví dụ học thuật; môi trường production phải thay bằng base image digest đã xác minh và còn được hỗ trợ.
- Không push image lab, không đưa credential hoặc dữ liệu khách hàng vào Dockerfile.
- Nếu không có runtime Docker, đọc như bài tập phân tích và không giả vờ có kết quả.

### 14.2. Tạo thư mục tạm và Dockerfile

~~~bash
LAB_DIR="$(mktemp -d)"
chmod 700 "$LAB_DIR"

cat > "$LAB_DIR/Dockerfile" <<'DOCKERFILE'
FROM alpine:3.20
LABEL org.example.training="sbom-reconciliation"
RUN mkdir -p /opt/training \
 && printf 'LAB_MARKER_NOT_A_SECRET\n' > /opt/training/marker.txt
USER 10001:10001
CMD ["sh", "-c", "cat /opt/training/marker.txt"]
DOCKERFILE

cat > "$LAB_DIR/.dockerignore" <<'IGNORE'
.git
.env
**/.env
**/.env.*
*.pem
*.key
sbom*.json
IGNORE
~~~

Marker chỉ là dữ liệu giả để thử file inventory. Nó **không phải package** và không cần xuất hiện trong danh sách `packages` của SBOM.

### 14.3. Build image một lần

~~~bash
docker build --progress=plain \
  -t local/sbom-reconcile-006:lab "$LAB_DIR"

docker image inspect local/sbom-reconcile-006:lab \
  --format 'Local image ID={{.Id}}'
~~~

Đây là **local image ID/config digest**, không được đặt nhãn là registry manifest digest. Vì không push nên lab chưa có bằng chứng registry digest.

### 14.4. Tạo SBOM SPDX JSON từ đúng image

~~~bash
syft docker:local/sbom-reconcile-006:lab \
  --output "spdx-json=$LAB_DIR/sbom.spdx.json"

# Kiểm tra parse và cấu trúc cơ bản, không thay schema validation đầy đủ:
jq -e '.spdxVersion and (.packages | type == "array")' \
  "$LAB_DIR/sbom.spdx.json"

# Chỉ xem một số package identities; trong lab không có dữ liệu nhạy cảm.
jq -r '.packages[]? | [.name, (.versionInfo // "")] | @tsv' \
  "$LAB_DIR/sbom.spdx.json" | head -n 30
~~~

Nếu Syft version hiện tại không nhận source syntax hoặc output syntax, đối chiếu help/tài liệu của bản đang dùng; không tự sửa output rồi coi là kết quả tool chính thức.

### 14.5. Đọc danh sách package bằng apk từ cùng image

~~~bash
docker run --rm --network none --read-only \
  --cap-drop ALL --security-opt no-new-privileges \
  local/sbom-reconcile-006:lab apk info -v
~~~

Dockerfile sử dụng Alpine có `apk`; trên image khác không được giả định package manager vẫn có. Lệnh chạy image lab riêng với network bị tắt và đặc quyền giảm. Đừng thực hiện `docker run` với image không tin cậy chỉ để lấy metadata; với image nghi vấn nên trích xuất và phân tích ngoài container trong sandbox thích hợp.

### 14.6. Chọn một package để đối chiếu thủ công

Ví dụ một số bản Alpine thường có `busybox`; hãy kiểm tra package thực có tồn tại trước khi kết luận. Nếu có:

~~~bash
# Lệnh thứ nhất đọc OS package DB:
docker run --rm --network none --read-only \
  --cap-drop ALL --security-opt no-new-privileges \
  local/sbom-reconcile-006:lab apk info -v busybox

# Lệnh thứ hai đọc SPDX JSON do Syft tạo:
jq -r '.packages[]? | select(.name == "busybox") |
  [.name, (.versionInfo // "")] | @tsv' \
  "$LAB_DIR/sbom.spdx.json"
~~~

Ghi:

| Trường | Giá trị thực tế cần điền |
|---|---|
| Image reference | `local/sbom-reconcile-006:lab` |
| Local image ID trước scan | Lấy từ `docker image inspect` |
| Package đối chiếu | `busybox` nếu có, nếu không chọn package khác |
| Distro/package database name & version | Output từ apk |
| SBOM package name & version | Output từ SPDX JSON |
| Exact/equivalent match? | PASS/REVIEW/FAIL kèm lý do |
| Scanner version và cảnh báo | Output công cụ |

**Không đặt giả định rằng hai output phải giống từng byte.** Apk có thể ghép name-version, còn SBOM tách name và versionInfo; cần chuẩn hóa. Nếu không thấy package trong SBOM, kiểm tra scanner output/warnings và source/digest trước khi coi là thiếu.

### 14.7. Kiểm tra file marker riêng

~~~bash
docker run --rm --network none --read-only \
  --cap-drop ALL --security-opt no-new-privileges \
  local/sbom-reconcile-006:lab \
  sh -c 'test -r /opt/training/marker.txt && cat /opt/training/marker.txt'
~~~

Marker hiện diện trong final rootfs nhưng thường **không có package metadata**. Đây là bằng chứng thực nghiệm rằng **file inventory** và **package SBOM** không đồng nhất.

### 14.8. Kiểm tra tránh tag drift ngay trong lab

~~~bash
docker image inspect local/sbom-reconcile-006:lab \
  --format 'Local image ID after scanning={{.Id}}'
~~~

Nếu image ID thay đổi giữa hai thời điểm do tag bị build lại, kết quả SBOM và package DB có thể đang nói về hai objects khác nhau. Trong lab riêng, nên giữ tag không bị job khác sửa và ghi hai ID để nhận biết race.

### 14.9. Dọn chỉ đúng các file lab

~~~bash
docker image rm local/sbom-reconcile-006:lab
printf 'LAB_DIR=%s\n' "$LAB_DIR"
ls -la "$LAB_DIR"
# Chỉ sau khi xác minh LAB_DIR đúng thư mục tạm riêng của bài này:
rm -f -- "$LAB_DIR/Dockerfile" "$LAB_DIR/.dockerignore" \
  "$LAB_DIR/sbom.spdx.json"
rmdir -- "$LAB_DIR"
~~~

Nếu biến `LAB_DIR` trống, trỏ sai hoặc thư mục chứa dữ liệu khác, **không chạy phần dọn**. Không dùng `docker system prune` hay `docker image prune -a` trên host dùng chung.

## 15. Lab B — Đối chiếu SBOM với filesystem mà package DB không mô tả

### 15.1. Mục tiêu

Lab này minh họa lỗi suy luận phổ biến: “Nếu SBOM package list không có một file thì file không nằm trong image”. Thực tế, **file có thể hiện diện nhưng không được quản lý bởi package manager**.

### 15.2. Dockerfile có ứng dụng shell nhỏ

~~~dockerfile
# LAB ONLY, không chứa dữ liệu nhạy cảm.
FROM alpine:3.20
WORKDIR /app
RUN printf '#!/bin/sh\necho LAB_HELPER_ONLY\n' > /usr/local/bin/training-helper \
 && chmod 755 /usr/local/bin/training-helper
USER 10001:10001
CMD ["/usr/local/bin/training-helper"]
~~~

Nếu đây là Dockerfile lab được phép sử dụng, build và tạo SBOM bằng quy trình của Lab A.

### 15.3. Hai bài kiểm tra độc lập

**Quan sát file:**

~~~bash
# IMAGE_REF là image lab có Dockerfile trên.
docker run --rm --network none --read-only \
  --cap-drop ALL --security-opt no-new-privileges \
  IMAGE_REF sh -c 'test -x /usr/local/bin/training-helper && echo FILE_PRESENT'
~~~

**Quan sát package list:**

~~~bash
syft docker:IMAGE_REF --output spdx-json=lab-b.spdx.json
jq -r '.packages[]?.name' lab-b.spdx.json | head -n 30
~~~

Kết quả có thể cho thấy helper tồn tại ở filesystem, nhưng **không có package tên `training-helper`** trong SPDX package list. Nếu scanner có cơ chế file/artefact catalog khác, ghi nhận đúng output, không ép nó phải vắng mặt.

### 15.4. Kết luận cần viết

File custom nên được quản lý ở đâu?

- File inventory có `path` và `hash`.
- Application component trong SBOM nếu tool/format/policy hỗ trợ mô tả hợp lệ.
- Provenance ghi Dockerfile/build step/source của file.
- Policy xác minh nguồn và cập nhật/thu hồi file.

**Không tự tạo một package version vô căn cứ** từ nội dung `echo LAB_HELPER_ONLY` chỉ để tăng số package trong SBOM.

## 16. Lab C — Phân biệt multi-stage builder và final runtime

### 16.1. Bài toán

Trong build thực, các compiler/test tools thường chỉ ở stage builder. Đối chiếu một SBOM final với builder image sẽ cho danh sách thừa/thiếu giả.

Ví dụ:

~~~dockerfile
FROM alpine:3.20 AS builder
WORKDIR /build
RUN mkdir -p /out \
 && printf 'OUTPUT_FROM_BUILDER_LAB\n' > /out/app.txt \
 && printf 'INTERMEDIATE_BUILD_FILE\n' > /build/intermediate.txt

FROM alpine:3.20 AS runtime
WORKDIR /app
COPY --from=builder /out/app.txt /app/app.txt
USER 10001:10001
CMD ["sh", "-c", "cat /app/app.txt"]
~~~

### 16.2. Build từng target trong lab riêng

~~~bash
docker build --target builder \
  -t local/reconcile-builder-006:lab .

docker build --target runtime \
  -t local/reconcile-runtime-006:lab .

syft docker:local/reconcile-builder-006:lab \
  --output spdx-json=builder.spdx.json

syft docker:local/reconcile-runtime-006:lab \
  --output spdx-json=runtime.spdx.json
~~~

Các lệnh giả định thực hiện tại directory lab chứa Dockerfile tương ứng. Không chạy trên một source repository khác mà không xác định context/được phép.

### 16.3. Quan sát đúng và sai

- File `/build/intermediate.txt` chỉ được tạo trong builder stage, không được copy sang final.
- File `/app/app.txt` có ở final stage do `COPY --from=builder`.
- Hai stages cùng Alpine base nên **package lists có thể tương đồng**; khác biệt hai file marker không bắt buộc hiện trong SBOM package list.
- Nếu builder cài compiler/dependency mới, package inventory của builder có thể nhiều hơn final, nhưng không thể áp kết quả đó làm runtime inventory.

**Câu hỏi:** nếu một compiler trong builder có CVE, có nên xóa finding vì compiler không còn ở final image? Không. Cần phân loại thành **build supply-chain risk** chứ không tự gọi là **runtime package CVE**.

### 16.4. Bài tập mở rộng có điều kiện

Trong lab có network và registry packages được duyệt, người học có thể cài **một package build-only** như compiler hoặc `curl` trong builder stage rồi scan lại hai targets. Điều này giúp thấy khác biệt package rõ hơn, nhưng chỉ thực hiện nếu repo/package version được kiểm soát và môi trường lab cho phép. Không bắt buộc để hoàn thành bài chính.

## 17. Lab D — Reconciliation trên bảng dữ liệu giả, không cần Docker

### 17.1. Dữ liệu mẫu

Giả sử SBOM và package evidence cho **cùng một image giả** như sau:

**SBOM input (giản lược):**

| Ecosystem | Name | Version |
|---|---|---|
| alpine | busybox | 1.36.1-rX |
| alpine | libssl3 | 3.2.1-rX |
| npm | express | 4.19.0 |
| npm | dev-test-tool | 2.0.0 |

**Image evidence input:**

| Nguồn | Name | Version |
|---|---|---|
| apk DB | busybox | 1.36.1-rX |
| apk DB | libssl3 | 3.2.2-rY |
| installed Node metadata | express | 4.19.0 |
| unmanaged file | /usr/local/bin/custom-agent | unknown |

Các versions có ký tự `rX/rY` chỉ là **dữ liệu giả**, không phải package versions thực tế được xác minh trên Alpine.

### 17.2. Kết quả đối chiếu mong đợi

| Thành phần | Phân loại ban đầu | Bước kiểm tra tiếp |
|---|---|---|
| busybox | `MATCH_EXACT` | Kiểm tra distro/package identity và evidence |
| libssl3 | `VERSION_MISMATCH` | Xác minh digest, stale SBOM, distro revision |
| express | `MATCH_EXACT` theo metadata | Xem package thực trong final image hay bundled |
| dev-test-tool | `SBOM_ONLY` hoặc `SCOPE_MISMATCH` | Kiểm tra SBOM có lẫn source/dev dependencies không |
| custom-agent | `IMAGE_ONLY` ở mức file | Tìm nguồn, binary identity/hash, provenance |

### 17.3. Câu hỏi nâng cao

1. Nếu `dev-test-tool` chỉ tồn tại trong source lockfile và final image không cài, đây là lỗi SBOM hay khác phạm vi?
2. Nếu file `custom-agent` chỉ là script shell, có nhất thiết tạo package PURL không?
3. Nếu `libssl3` đã nhận bản vá backport thì version upstream có đủ để xét CVE không?
4. Nếu bảng SBOM thực ra thuộc `linux/amd64` còn evidence thuộc `linux/arm64`, có nên phân loại tất cả là version mismatch không?
5. Vì sao không dùng `MATCH_EXACT` chỉ dựa vào một trường `name`?

**Gợi ý:** luôn sửa scope/digest/platform trước khi so; chỉ chấp nhận tương đương nếu có normalization rule và nguồn đáng tin.

## 18. Lab E — Đối chiếu SBOM với image thực chạy trong Kubernetes

### 18.1. Mục tiêu

Điều tra không kết thúc ở registry. Một Pod có thể tiếp tục chạy **digest cũ** do rollout chưa hoàn tất, node cache hoặc rollback. Cần đối chiếu SBOM đã xác minh với imageIDs thực tế của application, init containers và sidecars.

Không cần tạo hay thay đổi workload trong lab này; các lệnh dưới đây **chỉ đọc** đối tượng trong namespace mà người học đã có quyền.

### 18.2. Lệnh quan sát

~~~bash
# Thay namespace và label selector bằng giá trị được cấp quyền.
kubectl -n training get deployments -o wide
kubectl -n training get pods -l app=example-api -o wide
kubectl -n training get pods -l app=example-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.containerStatuses[*]}{.name}{"="}{.imageID}{" "}{end}{"\n"}{end}'

# Khi có init containers, cần kiểm tra thêm status của chúng:
kubectl -n training get pods -l app=example-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.initContainerStatuses[*]}{.name}{"="}{.imageID}{" "}{end}{"\n"}{end}'
~~~

Nếu lệnh không trả thông tin, có thể namespace/selector sai, Pod chưa có status, hoặc quyền bị hạn chế; **không tự kết luận cluster không chạy image**.

### 18.3. Bảng liên kết

| Nguồn | Trường |
|---|---|
| CI build | Git commit, run ID, output index/manifest digest |
| SBOM | Subject digest, platform, generator, package inventory |
| Registry | Tag→index/manifest mapping và retention |
| Deployment/PodSpec | Image reference được khai báo |
| Running Pod | Container name, imageID thực tế, node architecture |
| Vulnerability result | Component finding gắn digest/platform |

Giá trị `imageID` có thể trỏ object và định dạng khác index digest trong PodSpec. Hãy phân giải **platform manifest** và loại digest thay vì chỉ so chuỗi một cách máy móc.

### 18.4. Tình huống cần xử lý

- App container có verified digest, sidecar không có SBOM → **coverage gap của cả Pod**.
- Một replica còn chạy old digest trong rollout → chưa kết luận deployment đã hoàn tất.
- Pod manifest dùng tag, runtime đã pull digest khác lần trước → cần cơ chế inventory theo digest thực tế.
- Runtime imageID đúng digest nhưng SBOM thiếu package → vấn đề inventory còn tồn tại, không được che giấu bởi deployment correctness.

## 19. Đánh giá độ phủ: metrics, confidence và chất lượng bằng chứng

### 19.1. Không có “100% completeness” chỉ bằng một scanner

Một công cụ có thể phát hiện tất cả packages từ apk DB, nhưng bỏ sót binary copy thủ công. Scanner khác tìm binary nhưng không thể định danh version. Vì vậy **chất lượng SBOM** có nhiều chiều:

- Đúng target digest/platform.
- Định dạng và schema hợp lệ.
- Package manager records được nhận diện.
- Language dependencies được nhận diện.
- Binary/archive và bundled code được khảo sát.
- Relationships/dependency graph đầy đủ theo mục tiêu.
- Unknown/uncertain components được ghi nhận.
- Provenance và nguồn nhận diện có thể giải thích.

### 19.2. Đo matching rate đúng mẫu số

Một cách đo **chỉ trong tập package có ground truth xác minh được**:

~~~text
Observed package match rate =
  số identity/version matches được xác nhận
  -------------------------------------------------
  số observed package identities trong tập kiểm thử
~~~

Ví dụ nếu có 18 package records thuộc tập apk DB được kiểm chứng độc lập, SBOM khớp 17, ta có `17/18` trong **tập mẫu này**. Con số đó **không phải độ phủ của toàn image**, không chứng minh static binary được nhận diện. Có thể ghi thêm số `IMAGE_ONLY`, `SBOM_ONLY`, `VERSION_MISMATCH` theo loại.

### 19.3. False positive và false negative

- **False negative:** component thật có trong phạm vi, tool bỏ sót hoặc định danh không chính xác.
- **False positive:** tool báo component không có trong phạm vi final image hoặc nhận dạng một file nhầm package.
- **Ambiguous:** không đủ bằng chứng để kết luận có/không. Không ép mọi ambiguity thành false positive để đạt KPI.

Với image không có package DB, một danh sách package rỗng có thể là **vấn đề coverage**, không chắc là “không có software”.

### 19.4. Đánh giá theo profile

| Image profile | Evidence bổ sung nên xem |
|---|---|
| Alpine package image | apk DB, filesystem paths, package revisions |
| Debian/Ubuntu | dpkg status/installed records, distro revisions |
| UBI/RHEL/RPM | RPM database, architecture/release |
| Java service | OS packages, JAR archive/nested dependencies |
| Node/TypeScript bundle | Source lockfile, installed metadata, bundled output |
| Python wheel app | Installed distribution metadata, wheel origins |
| Static Go binary | Build info/module/source SBOM và provenance |
| Distroless/minimal | Scanner đọc OCI filesystem bên ngoài, source/binary evidence |
| Multi-platform | Separate child manifests và platform-specific inventories |

Không áp một thang package-count duy nhất cho tất cả các profile.

## 20. Xây một CI gate kiểm tra SBOM thay vì chỉ tạo SBOM

### 20.1. Pipeline lý tưởng

~~~mermaid
flowchart TD
    C["Source + reviewed Dockerfile"] --> BUILD["Build one immutable release artifact"]
    BUILD --> D["Capture manifest/index digest + platforms"]
    D --> SBOM["Generate/verify SBOM for exact image"]
    D --> OBS["Observe OS DB + language + binary evidence"]
    SBOM --> REC["Normalize and reconcile"]
    OBS --> REC
    REC --> TRI["Classify exceptions, severity and coverage"]
    TRI --> POLICY{"Quality and security gates pass?"}
    POLICY -->|"Yes"| PROM["Sign/approve/promote same digest"]
    POLICY -->|"No"| BLOCK["Quarantine/rebuild/review"]
    PROM --> DEP["Deploy by digest, verify runtime imageIDs"]
~~~

**Một output image, một subject identity nhất quán.** Nếu pipeline rebuild sau SBOM generation, tạo digest mới, phải chạy lại các gate và evidence binding. Không chuyển SBOM của A sang B chỉ vì cả hai cùng tag.

### 20.2. Chính sách kiểm định đề xuất

~~~yaml
# PSEUDO-POLICY minh họa, KHÔNG phải file có thể apply vào CI/Kubernetes.
sbom_reconciliation_policy:
  subject:
    require_manifest_digest: true
    require_platform: true
    reject_tag_only_attestation: true
    verify_image_id_and_digest_types: true
  sbom:
    allowed_formats: [spdx-json, cyclonedx-json]
    validate_schema_and_generator: true
    verify_subject_digest: true
    record_detection_limitations: true
  observations:
    use_os_package_database_when_available: true
    inspect_language_metadata: true
    inspect_custom_binaries_and_archives: true
    distinguish_rootfs_and_historical_layers: true
    verify_all_published_platforms: true
  reconciliation:
    normalize_per_ecosystem: true
    classify_missing_and_extra: true
    classify_version_and_scope_mismatch: true
    require_evidence_for_equivalent_versions: true
    require_owner_and_expiry_for_exceptions: true
  release:
    fail_on_subject_mismatch: true
    fail_on_unreviewed_critical_unknown_component: true
    retain_redacted_evidence: true
    promote_exact_approved_digest: true
~~~

Những key này là **mô hình quản trị**, không phải schema của một sản phẩm cụ thể. Chuyển thành rules có tests và owners phù hợp CI platform, scanner, registry và admission controller của tổ chức.

### 20.3. Những gate nên chặn ngay

| Tình huống | Quyết định mặc định đề xuất | Lý do |
|---|---|---|
| SBOM subject digest sai | BLOCK | Không biết inventory thuộc image đang phát hành |
| SBOM không đọc được/không có | BLOCK nếu release policy yêu cầu | Không có evidence có thể kiểm chứng |
| Chỉ scan amd64 nhưng release có arm64 | BLOCK hoặc tách platform chưa được approve | Coverage chưa đủ |
| Package trọng yếu version mismatch chưa giải thích | BLOCK/REVIEW theo risk policy | Có khả năng stale inventory/CVE triage sai |
| File executable từ nguồn không xác định | REVIEW/BLOCK theo mức rủi ro | Có thể là unmanaged software |
| Builder-only dependency vắng final SBOM | Không tự BLOCK | Cần xử lý ở builder supply-chain policy riêng |
| File marker không nằm trong package list | Không tự BLOCK | SBOM package inventory không phải toàn bộ file listing |
| Khác biệt chuẩn hóa alias có evidence | PASS sau ghi rule | Chênh lệch không phản ánh sai inventory |

### 20.4. Scanner phải được tin cậy như một phần của pipeline

Xác minh:

- Tool distribution/installer và checksum/signature.
- Version pinning và chính sách update.
- Cấu hình catalogers, excluded paths và layer scope.
- Logging để không ghi raw secrets.
- Quyền của builder, cache, registry và artifact store.
- Report/attestation subject được xác minh.

Nếu scanner bị compromise, bản SBOM “hợp lệ” vẫn có thể cố ý bỏ package hoặc thêm dữ liệu sai.

## 21. SBOM attestation, signature và provenance: kiểm tra ba loại bằng chứng

### 21.1. SBOM không tự xác thực mình

Một file SBOM chứa package names là nội dung để phân tích. Để tin tưởng nguồn evidence, cần biết **ai tạo**, **từ artifact nào**, **bằng toolchain nào**, và **có bị đổi không**.

| Evidence | Trả lời | Không tự chứng minh |
|---|---|---|
| SBOM | Package/component inventory | Mọi packages đã được nhận diện |
| SBOM attestation | Inventory được liên kết với subject theo statement | Subject/signature được verify nếu chưa kiểm tra |
| Provenance | Build được tạo từ inputs, builder và process nào | Build không chứa backdoor |
| Signature | Danh tính nào ký image/evidence theo trust policy | Contents không có CVE/secret |
| CVE scan | Advisories liên quan tới inventory | Runtime exploitability trong mọi trường hợp |
| Runtime inventory | Digest nào đang được chạy | Package list đã đầy đủ |

### 21.2. Vấn đề “SBOM đúng cú pháp nhưng sai subject”

Giả sử attestation ghi subject digest A, nhưng CD deploy digest B. Không thể lấy chữ ký hợp lệ của statement A để chứng minh B đã được kiểm kê. Gate phải kiểm tra identity bindings.

Khi registry dùng index với nhiều child manifests, cần rõ quan hệ attestation tới index hay từng manifest/platform. Một attestation có subject index không tự nói rõ cataloger đã quét **mọi** platform; phải xem scan scope và evidence kèm theo.

### 21.3. Lưu report trong nơi có phân quyền

SBOM có thể tiết lộ private package names, đường dẫn nội bộ, image layers và version. Không công bố full report ra public nếu chưa có chính sách chia sẻ. Một báo cáo mismatch có thể cần giữ hashes, path và nguồn, nhưng **không đính kèm raw credentials, binary độc hại hoặc sensitive image tar** vào PR mở.

## 22. SBOM và quét CVE: chênh lệch gây sai lệch rủi ro thế nào?

### 22.1. Thiếu package → bỏ sót advisory

Nếu một thư viện thật có trong final image nhưng không có trong SBOM, truy vấn CVE dựa hoàn toàn vào SBOM có thể không phát hiện lỗ hổng liên quan. Không được cho rằng “không có finding” nghĩa an toàn khi inventory quality chưa đạt.

### 22.2. Thừa package → gây nhiễu

Nếu SBOM nguồn liệt kê test-only dependency không có trong final image, CVE scanner có thể tạo alert không phản ánh attack surface của runtime. Vẫn có thể là vấn đề **build supply chain**, nhưng cần phân loại đúng môi trường.

### 22.3. Version mismatch → nhầm trạng thái vá

Ví dụ SBOM ghi version cũ trong khi image đã cài version distro mới có bản vá; hoặc ngược lại. Phải kiểm tra full package revision và vendor advisory, cùng digest. Nếu scanner dùng upstream-only mapping, cần xử lý backports và VEX/exception đúng nguồn; không xóa finding thiếu căn cứ.

### 22.4. Runtime reachability khác inventory

Một package được SBOM ghi đúng vẫn có thể:

- Không được gọi trong đường thực thi đang chạy.
- Chỉ có ở runtime nhưng path bị ngăn bằng permissions/LSM.
- Được gọi qua plugin hoặc dynamic loading.
- Bị phơi lộ qua network endpoint quan trọng.

Reachability/exploitability phụ thuộc ngữ cảnh thực tế; **không xóa package khỏi SBOM** vì cho rằng nó không được dùng. Nếu dùng VEX, statement phải có issuer, rationale, scope, expiry/review và subject chính xác.

## 23. Triage khi SBOM và image mâu thuẫn

### 23.1. Bước 1: không sửa SBOM theo phỏng đoán

Khi có mismatch, hành động sai là mở JSON rồi sửa version cho bằng database, hoặc xóa component không tìm thấy. Làm vậy phá nguồn gốc chứng cứ và có thể che giấu lỗ hổng.

Ưu tiên:

1. Xác minh SBOM có đúng digest/platform/build không.
2. Xác minh nguồn evidence độc lập có đúng image không.
3. Kiểm tra cả hai tools và versions, scope, warnings.
4. Phân loại mismatch với thông tin package ecosystem.
5. Nếu package thực sự bị bỏ sót, thay/cấu hình generator hoặc thêm **bản inventory bổ sung có provenance**; không sửa tay kết quả gốc rồi gọi là do tool sinh.

### 23.2. Bước 2: đánh giá nguyên nhân kỹ thuật

| Nguyên nhân có thể | Dấu hiệu | Hành động |
|---|---|---|
| Stale SBOM | SBOM build timestamp/subject khác image | Regenerate trên đúng digest và gate lại |
| Wrong platform | OS/arch hoặc child digest không khớp | Chọn đúng manifest, scan platform khác |
| Source-vs-image mix | Dev/test packages chỉ ở SBOM | Tách scope rồi so |
| Scanner package cataloger thiếu | DB có package nhưng SBOM không | Bật/đổi cataloger, report tool issue |
| Missing package DB | Distroless/static image không có DB | Bổ sung source/binary/provenance analysis |
| Package rename/alias | PURL/name khác, version logic tương đương | Xây normalization rule có evidence |
| Distro backport | Full release khác upstream mapping | Tham chiếu vendor advisory |
| File overwritten | DB ghi package nhưng hash/file khác | Điều tra Dockerfile, integrity, tampering |
| Unmanaged download | Binary từ curl/ADD/COPY không có package entry | Xác minh origin/hash và bổ sung component evidence |
| Malicious pipeline | Digest drift, evidence giả, publisher lạ | Incident response, kiểm tra builder/cache/registry |

### 23.3. Bước 3: phản hồi khi có rủi ro supply-chain

Nếu xuất hiện unmanaged executable không giải thích được, sai subject digest hoặc dấu hiệu evidence bị giả mạo:

- Chặn promotion/deploy theo policy.
- Đóng băng/giữ bằng chứng scan và registry manifests.
- Xác minh CI identity, build logs, cache inputs, base image digest và commit.
- Kiểm tra registry audit/pull/push events và các bản mirror.
- Nếu có dấu hiệu credential bị lộ, rotate/revoke theo runbook.
- Rebuild từ clean inputs bằng builder đáng tin; tạo SBOM và verify digest mới.
- Kiểm tra runtime workloads đã chuyển sang digest được duyệt.

Không giải nén hay chạy binary nghi vấn trên máy production để “kiểm thử nhanh”.

## 24. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “SBOM parse JSON thành công thì chính xác.” | Hợp schema khác với đúng artifact và đầy đủ thành phần. |
| “SBOM của source chính là SBOM của container image.” | Runtime OS/base packages và compiled output có thể khác. |
| “Cùng tag nghĩa cùng image.” | Tag mutable; phải ghi digest. |
| “Local Docker image ID luôn là registry manifest digest.” | Image ID thường liên quan config; manifest/index digest là object khác. |
| “Một SBOM amd64 đủ cho index nhiều nền tảng.” | Các manifests có thể có package sets khác. |
| “Package manager database là sự thật tuyệt đối.” | File có thể bị thay hoặc copy ngoài package manager. |
| “Mọi file executable phải có một package entry.” | File inventory và package inventory khác nhau. |
| “Không thấy package trong SBOM nghĩa nó không tồn tại.” | Scanner có thể bỏ sót hoặc thiếu metadata. |
| “SBOM nhiều package hơn chắc chắn tốt hơn.” | Có thể lẫn dev/build dependencies và duplicates. |
| “Builder packages có CVE tức production đang chạy chúng.” | Tách build supply-chain risk và final runtime inventory. |
| “Một package bị gỡ ở layer mới vẫn là runtime component.” | Final filesystem khác historical layer contents; rủi ro dữ liệu còn tồn tại riêng. |
| “Distroless không có shell nên không thể quét SBOM.” | Dùng scanner đọc image filesystem/metadata bên ngoài. |
| “SBOM đã ký nghĩa hoàn toàn không có backdoor.” | Signature chứng minh identity/integrity theo trust policy, không bảo đảm nội dung an toàn. |
| “Scanner khác kết quả là một bên chắc chắn sai.” | Scope/catalogers và normalization có thể khác, cần phân tích. |
| “Có CVE mới phải rebuild mới xem ảnh hưởng.” | Có thể đánh giá lại SBOM đúng digest với vulnerability intelligence mới, rồi patch khi cần. |
| “PodSpec ghi digest nên mọi container trong Pod đều được kiểm kê.” | Cần kiểm tra init, sidecar, actual imageIDs và SBOM cho mỗi image. |

## 25. Bài tập tình huống tổng hợp

### Tình huống 1 — Package xuất hiện trong apk DB nhưng mất khỏi SBOM

Image final có package `libxml2` trong apk DB; scanner không báo package này.

**Xử lý:** xác minh cùng digest/platform, đọc scanner warnings/cataloger support, kiểm tra bản ghi package và normalization. Nếu đúng là missing, chặn theo policy, cập nhật scanner/cấu hình hoặc tạo evidence bổ sung.

### Tình huống 2 — SBOM chứa một npm dev dependency không có trong image

Pipeline dùng SBOM từ `package-lock.json` rồi gọi là final image SBOM.

**Xử lý:** đây là khác phạm vi. Tạo SBOM từ image cuối, giữ source SBOM riêng, không đánh đồng phần mềm dùng để build với runtime packages.

### Tình huống 3 — Binary được COPY vào /usr/local/bin

SBOM hợp lệ, apk database không có package tương ứng, nhưng filesystem có `custom-helper`.

**Xử lý:** không mặc định scanner lỗi; đây có thể là unmanaged artifact. Cần file hash, build provenance, source, publisher và có thể component declaration bổ sung theo policy.

### Tình huống 4 — Đã ký SBOM cho digest A nhưng CD chạy digest B

Signature verify thành công, nhưng subject không khớp.

**Xử lý:** không chấp nhận. Hệ thống phải kiểm tra subject/image digest, chặn B và tạo/đính kèm evidence đúng B.

### Tình huống 5 — Scanner báo ít packages với scratch image

Final image gồm một static Go binary; SBOM có vài mục hoặc không nhận được package OS.

**Xử lý:** không kết luận image “không có dependency”. Bổ sung source module SBOM, Go build information/binary inspection và provenance, ghi gap của scanner.

### Tình huống 6 — Multiarch release chỉ quét một nền tảng

Phát hành `amd64` và `arm64`, nhưng SBOM được sinh trên laptop `amd64`.

**Xử lý:** quét/đối chiếu các manifests tương ứng và liên kết với release index. Không nội suy package set giữa architectures.

### Tình huống 7 — Package database nói X nhưng file hash khác

Một library thuộc package X bị thay bởi lệnh `COPY` trong Dockerfile.

**Xử lý:** phân loại `EVIDENCE_CONFLICT`, điều tra nguồn file, integrity và build steps; có thể cần SBOM component cho custom binary và xem lại CVE matching.

### Tình huống 8 — Rootfs không có file, layer cũ còn có

Một file cấu hình chứa token đã bị xóa trong Dockerfile stage cuối.

**Xử lý:** phân biệt runtime inventory và historical layer leakage. Rotate/revoke secret nếu có thể lộ, rebuild sạch, kiểm tra registry/caches/mirrors; không coi file biến mất là đã thu hồi dữ liệu.

### Tình huống 9 — Vulnerability scan không phát hiện gì

Scanner cho zero findings nhưng file executable không được định danh.

**Xử lý:** thiếu thông tin inventory; zero findings không chứng minh không có CVE. Bổ sung artifact/binary analysis và nguồn tin cậy.

### Tình huống 10 — Rollback về digest cũ

Production rollback sang digest đã từng được phê duyệt nhưng SBOM và risk exception quá hạn.

**Xử lý:** kiểm tra lại SBOM và vulnerability intelligence hiện tại; xác minh policy cho digest cũ, không coi approval trước đây có hiệu lực vô thời hạn.

### Tình huống 11 — Sidecar image ngoài phạm vi

SBOM của app đã verify, sidecar không có SBOM.

**Xử lý:** hoàn thiện workload inventory và gate cho mọi container images được triển khai, kể cả init containers.

### Tình huống 12 — Hai scanner báo khác nhau

Syft báo package P; scanner thứ hai không báo, dù cùng image digest.

**Xử lý:** so tool versions, nguồn dữ liệu, catalogers, scan scope, package namespace, PURL, platform và warnings. Không tự đặt một kết quả làm ground truth tuyệt đối.

### Câu hỏi nhanh

1. SBOM có thể đúng cú pháp nhưng sai đối tượng không? **Có**, nếu tag/digest/platform không khớp.
2. Một file shell script tự tạo có bắt buộc xuất hiện là package SPDX không? **Không**; cần phân biệt file và package.
3. apk DB có chứng minh mọi binary file còn nguyên như bản cài không? **Không**; cần integrity evidence.
4. Có thể so package của builder stage trực tiếp với final SBOM không? **Không**, nếu không điều chỉnh scope.
5. Có nên sửa JSON SBOM thủ công để khớp version theo phỏng đoán không? **Không**.
6. Package trong image nhưng không có SBOM ảnh hưởng gì tới CVE scanning? **Có nguy cơ false negative**.
7. Vì sao phải biết scanner quét historical layers hay merged rootfs? **Hai phạm vi và mục đích đánh giá khác nhau**.
8. Có thể dùng SBOM đúng digest để đánh giá CVE mới mà chưa rebuild không? **Có**, nếu coverage phù hợp.
9. Khi runtime imageID khác string index digest, có luôn là drift không? **Không**; kiểm tra loại object/platform manifest.
10. Một SBOM được ký có tự trở thành danh sách thành phần đầy đủ không? **Không**.

## 26. Checklist đối chiếu SBOM trước khi release

### Phạm vi và artifact identity

- [ ] Đã ghi repo, index/manifest digest, platform và build run chính xác.
- [ ] Phân biệt tag, image ID, config digest, manifest digest và index digest.
- [ ] SBOM subject trỏ đúng artifact đã build và sẽ được deploy.
- [ ] Với multi-platform, có inventory/validation cho mọi child manifest được phát hành.
- [ ] Không dùng hai build outputs khác nhau cho bước SBOM và release mà chưa so digest.

### SBOM validity và trust

- [ ] SPDX/CycloneDX schema được kiểm tra đúng phiên bản.
- [ ] Generator, version, scan timestamp và warnings được lưu.
- [ ] Attestation/signature/provenance được xác minh theo policy nếu bắt buộc.
- [ ] Report được lưu với hash, subject binding và quyền truy cập phù hợp.
- [ ] Không có secrets/raw sensitive paths bị công bố ngoài phạm vi cho phép.

### Kiểm tra thành phần thực tế

- [ ] Đã xem OS package database khi có (apk/dpkg/rpm) và ghi distro revision.
- [ ] Đã kiểm tra language package metadata và nguồn source/lockfile thích hợp.
- [ ] Có khảo sát custom binaries/archives/paths không do package manager quản lý.
- [ ] Với static/bundled code, có nguồn chứng minh bổ sung và coverage note.
- [ ] Đã phân biệt file inventory, package inventory và provenance.
- [ ] Khi nghi file bị thay, đã kiểm tra integrity/hash và build steps.
- [ ] Đã tách final runtime rootfs khỏi historical layers và builder cache.

### Reconciliation và quyết định

- [ ] Package identities được chuẩn hóa theo ecosystem, namespace, version/revision, architecture.
- [ ] Mọi `SBOM_ONLY`, `IMAGE_ONLY`, `VERSION_MISMATCH` có classification và evidence.
- [ ] Alias/tương đương version có normalization rule được review.
- [ ] Unknown components có owner, mức độ rủi ro và hạn xử lý.
- [ ] CI gate không pass chỉ vì có file SBOM mà thiếu subject/content validation.
- [ ] Exception có người duyệt, lý do, phạm vi, expiry và review.
- [ ] Không sửa SBOM gốc theo phỏng đoán để che mismatch.

### Deployment và vận hành

- [ ] Registry chứa artifact/evidence có thể đọc lại và được quản lý retention.
- [ ] CD deploy chính digest đã đạt gate, không âm thầm rebuild/retag.
- [ ] Kubernetes imageIDs của app, init và sidecars được đối chiếu với inventory.
- [ ] Có khả năng tra cứu SBOM theo digest khi CVE mới được công bố.
- [ ] Vẫn thực thi non-root, capabilities, seccomp/LSM, secrets và runtime monitoring.
- [ ] Có runbook triage khi inventory mismatch hoặc nghi supply-chain compromise.

## 27. Bài tập đánh giá chất lượng báo cáo

Một bài thực hành không chỉ nộp hai danh sách package. Báo cáo nên có:

| Tiêu chí | Đạt khi |
|---|---|
| Identity | Ghi đúng local image ID, registry digest nếu có, platform và loại object |
| Khả năng tái lập | Có Dockerfile lab, tool version và lệnh chỉ đọc được dùng |
| SBOM | File SPDX/CycloneDX thật do generator tạo, không viết tay dữ liệu giả thành file chuẩn |
| Package evidence | Có output package database/metadata từ đúng image |
| File evidence | Có ví dụ file tồn tại nhưng không nhất thiết là package |
| Normalization | Nêu rule so package name/version/revision/ecosystem |
| Classification | Ghi match/mismatch và giải thích từng trường hợp đáng kể |
| Completeness | Nêu package/binary/profile nào scanner chưa thể chứng minh |
| Security | Không dùng token thật, không chạy image không tin cậy trên host production |
| Kết luận | PASS/REVIEW/BLOCK theo policy, có evidence, owner và xử lý tiếp |

Một báo cáo tốt nói được cả **điều đã được chứng minh** và **điều chưa thể kiểm chứng**. Ví dụ: “busybox match với apk database của local image ID X” là kết luận có phạm vi; “SBOM nhận diện 100% software trong tất cả image cùng tag” là kết luận vượt quá bằng chứng lab.

## 28. Tài liệu tham khảo

Các công cụ và cú pháp có thể thay đổi theo phiên bản; khi triển khai cần đối chiếu tài liệu hiện hành được tổ chức phê duyệt:

1. [OCI Image Specification](https://github.com/opencontainers/image-spec) — manifests, indexes, configs, layers, digests và whiteouts.
2. [SPDX Specifications](https://spdx.dev/specifications/) — định danh package, document và relationships.
3. [CycloneDX Specification](https://cyclonedx.org/specification/) — component identities, dependencies và BOM metadata.
4. [Package URL specification](https://github.com/package-url/purl-spec) — chuẩn PURL và qualifiers.
5. [Anchore Syft](https://github.com/anchore/syft) — tạo SBOM từ image, packages, scanner/catalo­ger và output formats.
6. [Syft documentation](https://oss.anchore.com/docs/) — image source, catalogers, phạm vi layers và output syntax theo version.
7. [Docker — Build attestations](https://docs.docker.com/build/metadata/attestations/) — SBOM/provenance và các giới hạn lưu trữ.
8. [Docker — Image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/) — image config và local identity.
9. [Docker — Image history](https://docs.docker.com/reference/cli/docker/image/history/) — build history và CreatedBy metadata.
10. [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/) — builder/final scopes.
11. [Docker — Buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/) — image index, manifest descriptors và platforms.
12. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — image references, tags, digests và pull behavior.
13. [Kubernetes — Pods](https://kubernetes.io/docs/concepts/workloads/pods/) — containers, init containers và workload.
14. [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — runtime hardening bổ sung.
15. [OpenSSF SLSA](https://slsa.dev/) — build provenance, trust và supply-chain integrity.
16. [Sigstore/Cosign documentation](https://docs.sigstore.dev/) — verifying signatures/attestations với identity policy.
17. [CISA — SBOM resources](https://www.cisa.gov/sbom) — nguyên tắc quản trị SBOM và phần mềm trong chuỗi cung ứng.

## 29. Tổng kết: kiểm kê có giá trị khi đối chiếu được với bytes đang chạy

**Đối chiếu SBOM với thành phần thực tế trong image** không phải bài toán “so hai danh sách package và yêu cầu bằng nhau tuyệt đối”. Đó là quá trình xây dựng bằng chứng có phạm vi, kết hợp **package databases, language metadata, image filesystem, binary/archive analysis, OCI digest và build provenance** để trả lời có cơ sở:

1. **Đúng đối tượng chưa?** SBOM và nguồn kiểm tra có cùng image digest, platform, stage và thời điểm phát hành không?
2. **Đúng phạm vi chưa?** Source dependencies, builder tools, final rootfs và historical layers là những lớp khác nhau; không trộn chúng.
3. **Đúng danh tính chưa?** Package name/version/revision, distro, PURL, architecture và vendor patches có được chuẩn hóa hợp lệ không?
4. **Có chỗ mù chưa?** File copy thủ công, static binaries, shaded archives, package DB bị thay hoặc multiarch chưa scan phải được ghi nhận.
5. **Có thể tin và vận hành không?** SBOM subject/signature/provenance và CI gate có được xác minh; workload Kubernetes có chạy đúng digest đã kiểm định không?

Trong **DEVSECOPS_CONTAINER_SECURITY**, mục tiêu cuối cùng là **biến SBOM từ một file được xuất tự động thành chứng cứ kiểm kê có thể kiểm tra, giải thích sai lệch, phục vụ triage CVE và hỗ trợ ứng phó sự cố trên chính container images đang được phân phối và vận hành**.
