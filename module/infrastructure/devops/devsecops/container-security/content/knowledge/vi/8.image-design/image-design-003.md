# Chu kỳ hỗ trợ và chiến lược cập nhật base image

## 1. Mở đầu: image “build thành công” chưa chắc còn an toàn

Một ứng dụng container có thể không thay đổi mã nguồn trong nhiều tháng, nhưng **base image** vẫn già đi. Trong thời gian đó, bản phân phối Linux có thể công bố bản vá thư viện mã hóa, runtime ngôn ngữ có thể chuyển nhánh hỗ trợ, CA certificates có thể cần cập nhật, hoặc image upstream ngừng nhận bản vá. Nếu pipeline chỉ build khi có commit từ lập trình viên, một workload “ổn định” có thể tiếp tục dùng nền tảng đã lỗi thời.

Ngược lại, tự động thay mọi base image bằng tag `latest` không phải giải pháp an toàn. Một bản cập nhật có thể đổi ABI, phiên bản thư viện, kiến trúc, CA store, UID/GID, shell, package manager, chính sách TLS hoặc hành vi ứng dụng. Thay đổi thiếu kiểm thử có thể làm dịch vụ ngừng hoạt động. **Bảo mật và tính sẵn sàng phải được thiết kế như một vòng đời cập nhật có kiểm soát.**

Trong chương **Thiết kế image** của module **DEVSECOPS_CONTAINER_SECURITY**, bài này giúp người học ra quyết định từ lúc chọn base image, tạo SBOM, quét lỗ hổng, bảo vệ registry, giảm đặc quyền Linux đến lúc xây dựng lại, kiểm thử và triển khai workload an toàn trên Docker/Kubernetes.

**Luận điểm cốt lõi:** pin digest giúp xác định *chính xác artifact được dùng*, còn chiến lược cập nhật giúp bảo đảm artifact ấy *tiếp tục nhận sửa lỗi và được thay mới đúng lúc*. Cần cả hai, không chọn một trong hai.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt tuổi của image, vòng đời hỗ trợ của OS, runtime ngôn ngữ và nhà cung cấp image.
2. Xác định “đã hết hỗ trợ” (EOL/EOS), “chỉ hỗ trợ bảo mật”, “extended support” và trách nhiệm của tổ chức.
3. Đọc Dockerfile/OCI metadata để lập danh mục các base image, builder image và dependencies.
4. Giải thích tính chất mutable của tag, immutable-by-content của digest, multi-architecture image index và hệ quả đối với rebuild.
5. Thiết kế chiến lược theo dõi release, CVE, SBOM, rebuild tự động và kiểm thử tương thích.
6. Xây quy trình ưu tiên bản vá, rollout/rollback và ngoại lệ khi chưa nâng cấp được.
7. Đo độ trễ cập nhật, tỷ lệ image hết hỗ trợ và chứng minh thay đổi bằng provenance, digest, logs và kết quả kiểm thử.

## 2. Base image là gì và có bao nhiêu tầng cần quản lý?

Trong Dockerfile, lệnh `FROM` chọn một image làm nền cho một **build stage**. Base image có thể rất nhỏ (chỉ chứa chương trình/runtime và một số file tối thiểu), hoặc là một bản phân phối Linux có package manager, shell và thư viện hệ thống.

Ví dụ:

~~~dockerfile
# Chỉ minh họa: tag và phiên bản phải được chọn theo chính sách hiện hành.
FROM alpine:3.x AS build
# ... build dependencies và compile ...

FROM alpine:3.x AS runtime
# ... copy artifact và chạy ứng dụng ...
~~~

`alpine:3.x` ở đây là ký hiệu **minh họa, không phải tag có thể build thực tế**. Trong Dockerfile phát hành, phải thay bằng release được hỗ trợ và digest đã xác minh.

### 2.1. Các thành phần trong một image

| Thành phần | Vai trò | Vòng đời cần theo dõi |
|---|---|---|
| OS userland | libc, CA certificates, timezone data, công cụ hệ thống | Nhánh phát hành của distro và security advisories |
| Language runtime | JVM, Node.js, Python, .NET, Go runtime nếu có | Lịch hỗ trợ của ngôn ngữ và cách image được đóng gói |
| Package OS | OpenSSL, zlib, curl, busybox, coreutils... | Patch từ distro/vendor; có thể backport mà version không tăng major |
| Package ứng dụng | npm/pip/Maven/NuGet/Ruby gems... | SemVer, CVE, policy dependency của nhóm ứng dụng |
| Compiler/build tools | gcc, clang, linker, build plugins | Chu kỳ hỗ trợ riêng của builder stage |
| OCI metadata | image manifest/index, config, digest, layers | Cần xác minh artifact và provenance tại registry |
| Entrypoint/user | UID/GID, command, filesystem layout | Kiểm tra thay đổi hành vi khi đổi base |
| CI pipeline | Builder, plugin, toolchain, cache | Cũng cần cập nhật và kiểm soát supply chain |

Một image có thể được ghép từ nhiều lớp, nhưng **chỉ thấy tên base image không đủ để hiểu hết phần mềm có thể bị ảnh hưởng**. Cần kết hợp Dockerfile, SBOM và kiểm tra artifact được tạo.

### 2.2. Multi-stage không chỉ có một base image

~~~mermaid
flowchart LR
    B["Builder base<br/>compiler + package tools"] --> A["Artifact được build"]
    A --> F["Final runtime base<br/>OS/runtime tối thiểu"]
    F --> I["OCI image phát hành"]
    I --> R["Registry + digest + attestations"]
    R --> K["Kubernetes workloads"]
    O["Support & security advisories"] -.-> B
    O -.-> F
    S["SBOM + scan + tests"] -.-> I
~~~

Builder stage và final stage có thể có hai vòng đời khác nhau. Một CVE trong compiler của builder không đồng nghĩa binary phát hành chứa package đó; nhưng builder bị xâm nhập vẫn có thể đưa mã độc vào artifact. Vì thế:

- **Final image:** đánh giá bề mặt tấn công, khả năng khai thác và bản vá của runtime/packages.
- **Builder image:** đánh giá nguồn tin cậy, patch, toolchain, CI isolation, quyền secrets và provenance.
- **Build cache:** không xem là nguồn đã được kiểm chứng chỉ vì build lặp lại thành công.

### 2.3. “Base image được hỗ trợ” phải trả lời được những gì?

Không chỉ hỏi “tag này còn tồn tại trong registry không?”. Cần biết:

1. Ai là bên phát hành/vận hành image?
2. Image đó lấy OS/runtime từ nhánh nào?
3. Nhánh có còn nhận security fixes trong giai đoạn sử dụng dự kiến không?
4. Nhà phát hành có cung cấp advisory, release notes và lịch thay thế không?
5. Image được rebuild/publish như thế nào sau bản vá upstream?
6. Có chữ ký, provenance hoặc phương thức xác minh nguồn gốc đủ tin cậy không?
7. Chính sách sử dụng, giấy phép, kiến trúc CPU và bản hỗ trợ cho production ra sao?

Registry còn giữ image nhiều năm **không chứng minh** nhà phát hành tiếp tục bảo trì image đó.

## 3. Vòng đời hỗ trợ: phân biệt các mốc và trách nhiệm

### 3.1. Các trạng thái thường gặp

| Trạng thái | Ý nghĩa thực hành | Hành động |
|---|---|---|
| **Active/standard support** | Nhà cung cấp đang bảo trì nhánh theo chính sách công bố | Theo dõi advisory, cập nhật thường xuyên |
| **Security maintenance** | Có thể chỉ còn nhận security fixes hoặc bản vá hạn chế | Kiểm tra phạm vi bản vá, lên kế hoạch chuyển nhánh |
| **Extended/paid support** | Có thể nhận bản vá trong thỏa thuận riêng và phạm vi hẹp | Xác minh hợp đồng, kênh phân phối và độ phủ package |
| **End of maintenance / EOL / EOS** | Không còn cam kết nhận bản vá thông thường từ nguồn đã chọn | Chặn triển khai mới hoặc có ngoại lệ có thời hạn; nâng cấp |
| **Unknown/undocumented** | Không xác định được người chịu trách nhiệm và chính sách cập nhật | Coi là rủi ro cao, kiểm định hoặc thay nguồn |

“EOL”, “EOS”, “end of security maintenance” và “extended support” không phải lúc nào cũng được các dự án dùng cùng một nghĩa. **Phải đọc tài liệu hỗ trợ của đúng nhà phát hành**; không lấy một ngày chung trên Internet rồi áp cho mọi flavor của image.

### 3.2. Ba đồng hồ hỗ trợ chạy song song

Giả sử image runtime gồm:

- Bản phân phối Linux `D`.
- Language runtime phiên bản major `L`.
- Base image do vendor `V` build.

Image chỉ phù hợp với production khi **tất cả ràng buộc hỗ trợ cần thiết đều còn hiệu lực**: distro có bản vá, runtime còn nhận cập nhật thích hợp, vendor image vẫn phát hành và pipeline thật sự đưa bản vá mới vào artifact.

Ví dụ giả định:

~~~text
OS D:            hỗ trợ bảo mật tới cuối Q4 năm N+2
Runtime L:       hết hỗ trợ vào giữa năm N+1
Vendor image V:  ngừng publish từ đầu năm N+1

Mốc buộc thay image có thể là đầu năm N+1,
không phải cuối Q4 năm N+2.
~~~

Các mốc trên chỉ là **bài toán minh họa**, không phải ngày hỗ trợ của một sản phẩm cụ thể. Phải cập nhật inventory từ nguồn chính thức tại thời điểm quyết định.

### 3.3. Tag còn được publish không đồng nghĩa có security patch

Một số image được publish lại khi OS cập nhật, một số chỉ publish khi ứng dụng/runtime thay đổi, và một số tag đóng băng trong giai đoạn dài. Ngay cả với tag mutable, nhà cung cấp **có thể không cam kết** rebuild ngay khi package của distro nhận bản vá.

Vì thế kiểm tra hai đầu:

1. Upstream/distro có công bố bản vá không?
2. Image digest cụ thể trong registry có thật sự chứa package/binary được vá không?

Nếu upstream đã fix nhưng image vẫn dùng package cũ, cần hỏi vendor hoặc chuyển base/rebuild theo quy trình. Nếu distro backport bản vá nhưng giữ version upstream cũ, scanner có thể báo sai nếu không hiểu package metadata của distro.

## 4. Xây hồ sơ support lifecycle cho từng base image

### 4.1. Inventory là điểm bắt đầu

Một nhóm quản lý hàng chục dịch vụ cần biết **dịch vụ nào phụ thuộc base image nào**, kể cả builder stage, init containers và các image vận hành.

Mỗi bản ghi inventory nên có:

| Thuộc tính | Ví dụ nội dung |
|---|---|
| Repository và owner | `payments-api`; team Payments |
| Build file/stage | `Dockerfile` / stage `runtime` |
| Base image reference | `registry.example/approved/runtime:<tag>@sha256:<digest>` |
| OS/runtime family | Distro D / language runtime L |
| Architecture | `linux/amd64`, `linux/arm64` |
| Support source | Link policy/advisory chính thức, ngày kiểm tra |
| Support deadline | Ngày/ngưỡng rõ ràng, không phải phỏng đoán |
| Build output digest | Digest của image đã phát hành |
| SBOM/scan | Vị trí artifact và thời điểm scan |
| Environment | Dev/staging/production |
| Last rebuilt/pushed | Build timestamp và CI run ID |
| Next review & owner | Lịch nâng cấp, người chịu trách nhiệm |

Digest mẫu trong bảng là **placeholder**, không phải artifact hợp lệ. Không suy ra support status từ tên tag nếu không có nguồn kiểm chứng.

### 4.2. Ai sở hữu rủi ro ở từng lớp?

- **Platform/security:** policy base image cho phép, kiểm tra chữ ký, registry, scanner, khung thời hạn sửa lỗi.
- **Application team:** kiểm thử tương thích, thay đổi Dockerfile, xác nhận ứng dụng hoạt động đúng trên base mới.
- **CI/release engineering:** build reproducibility, cache policy, provenance, promotion và audit trail.
- **SRE/operations:** rollout, telemetry, rollback, bảo đảm không còn replica cũ sau phát hành.
- **Risk owner:** phê duyệt ngoại lệ có thời hạn khi vượt policy.

Tránh mô hình “upstream sẽ tự vá nên team không cần làm gì”. Một bản vá chỉ có ích khi **artifact mới được tạo, kiểm thử và chạy trong môi trường thật**.

## 5. Chọn base image: tối thiểu nhưng phải bảo trì được

### 5.1. Các nhóm image phổ biến

| Loại | Điểm mạnh | Cạm bẫy cần kiểm tra |
|---|---|---|
| Full distro | Tương thích package/diagnostic tương đối rộng | Nhiều package, nhiều bề mặt tấn công và cập nhật |
| Slim/minimal distro | Ít package hơn, vẫn dùng hệ sinh thái distro | Có thể thiếu CA, timezone, debugger, tool cần thiết |
| Alpine/musl-based | Kích thước nhỏ, package ecosystem riêng | Không tương thích hoàn toàn với binary/libc kỳ vọng glibc |
| Distroless | Chỉ runtime tối thiểu, giảm shell/package tools | Khó debug trực tiếp, cần quy trình debug riêng |
| Scratch | Không có userland mặc định | Ứng dụng phải tự cung cấp binary, CA/tz hoặc thành phần thực sự cần |
| Vendor-maintained runtime | Có thể có cam kết bảo trì và advisory rõ | Phải kiểm tra chính sách support, licensing, độ trễ publish và chữ ký |
| Internal approved base | Chuẩn hóa policy, patch và provenance | Team nền tảng phải thực sự sở hữu SLA cập nhật, không trở thành điểm nghẽn |

“Nhỏ hơn” là một đặc tính hữu ích chứ **không phải chứng minh an toàn**. Một image nhỏ nhưng ngừng hỗ trợ có thể nguy hiểm hơn image lớn hơn còn nhận bản vá. Đồng thời một image tối giản có thể không có shell; không vì khó debug mà đưa tool đặc quyền vào production image.

### 5.2. Những tiêu chí lựa chọn

1. **Support window:** phù hợp tuổi thọ dự kiến của ứng dụng và lịch nâng cấp.
2. **Độ tin cậy nguồn:** publisher, signature/provenance, registry, update policy.
3. **Tương thích kỹ thuật:** libc, OpenSSL/TLS, timezone, CA, Java/Python/native extensions.
4. **Kiến trúc:** manifest có các platforms cần chạy không?
5. **Khả năng vá:** có package fix, image mới, thông báo CVE và SLA không?
6. **Phạm vi package:** có loại bỏ tool không cần thiết mà vẫn đủ runtime không?
7. **Giới hạn đặc quyền:** chạy non-root, read-only rootfs, không cần `privileged`/`SYS_ADMIN`.
8. **Tuân thủ:** giấy phép, chính sách cryptography và dữ liệu của tổ chức.
9. **Khả năng quan sát:** logs/metrics/healthcheck khi không có shell trong image.
10. **Chi phí chuyển đổi:** thử nghiệm ABI, performance, cold start, storage và vận hành.

### 5.3. Đừng đánh giá chỉ bằng kích thước và số CVE

Image A có 25 findings và image B có 12 findings không đủ để kết luận B an toàn hơn. Kết quả có thể khác do:

- Scanner không nhận diện một số package trong image B.
- Cơ sở dữ liệu CVE hoặc thời điểm scan khác nhau.
- Các gói bị báo nằm trong builder hay runtime?
- Phạm vi khai thác của package và đường sử dụng thực tế khác nhau.
- Bản vá distro đã backport nhưng version hiển thị chưa đổi.

Chọn image theo **support, khả năng vá, nguồn tin cậy, bề mặt tấn công và policy của workload**, sau đó dùng scanner như một tín hiệu chứ không phải quyết định duy nhất.

## 6. Tag, digest và tính bất biến của artifact

### 6.1. Tag thường có thể thay đổi

Với OCI/Docker registry, một tag như `stable`, `1.x` hoặc `latest` thường là **reference có thể được cập nhật** để trỏ sang manifest/index khác. Một Dockerfile:

~~~dockerfile
FROM example.registry/approved/runtime:stable
~~~

có thể nhận nội dung khác nhau ở những thời điểm build khác nhau, tùy resolution/cache/registry. Đây là lý do không coi tag là khóa định danh phát hành.

### 6.2. Digest xác định nội dung được tham chiếu

Một digest kiểu `sha256:...` là định danh theo nội dung của manifest hoặc image index. Ví dụ minh họa cú pháp:

~~~dockerfile
# MẪU; thay digest giả bằng digest hợp lệ từ registry tin cậy:
FROM example.registry/approved/runtime:release@sha256:<DIGEST_64_HEX>
~~~

Đoạn trên có placeholder `<DIGEST_64_HEX>` nên **không build được cho đến khi thay bằng digest thật**. Khi digest được dùng để tham chiếu, phần digest quyết định object được truy xuất; tag chỉ giúp người đọc nhận biết release. Cần xác minh chữ ký/provenance/registry policy để biết object đó **đáng tin**, bởi digest không tự chứng minh publisher hay chất lượng bảo mật.

### 6.3. Pin digest có thể tạo “security freeze”

Nếu chỉ pin digest mà không có job kiểm tra cập nhật, Dockerfile có thể ổn định hàng năm trên **cùng một artifact chứa package cũ**. Ngược lại, chỉ dùng tag nổi và build tự động có thể làm thay đổi không kiểm soát.

**Mẫu phù hợp:** pin digest + bot/CI theo dõi digest mới của nhánh đã phê duyệt + PR thay đổi digest + scan/SBOM/tests + review + promotion.

~~~mermaid
flowchart LR
    R["Publisher công bố release mới"] --> V["Xác minh publisher + policy support"]
    V --> D["Resolve digest mới"]
    D --> PR["PR cập nhật digest + evidence"]
    PR --> CI["Build sạch + scan + tests"]
    CI --> A{"Pass policy?"}
    A -->|"Không"| X["Chặn / tạo issue"]
    A -->|"Có"| P["Approve + promote image"]
    P --> K["Rollout có kiểm soát"]
    K --> O["Theo dõi và đối chiếu SBOM/digest"]
~~~

### 6.4. Multi-platform image index

Một reference có thể trỏ đến **OCI image index** (hoặc manifest list) chứa nhiều child manifests cho `linux/amd64`, `linux/arm64` và các nền tảng khác. Vì vậy:

- Digest index là định danh của danh sách nhiều platform.
- Digest manifest con định danh một image cụ thể cho platform.
- Cùng một tag có thể resolve thành các binary khác nhau theo platform.
- Một thay đổi của index không nhất thiết đồng nghĩa mọi platform child đã thay; cần kiểm tra chi tiết.

Trong pipeline multi-architecture, phải **scan và test các platform thực sự phát hành**, không chỉ kiểm tra một máy builder chạy `amd64`. Khi đọc log “image digest”, xác định đó là index digest hay platform manifest digest.

## 7. Lịch cập nhật: thường xuyên, theo sự kiện và theo vòng đời

Không có một tần suất chung tối ưu cho mọi image. Một chiến lược hữu ích có **ba kênh cập nhật**:

| Kênh | Tín hiệu kích hoạt | Mục tiêu |
|---|---|---|
| **Theo lịch** | Hàng tuần/hai tuần/tháng theo chính sách | Bắt kịp security/bugfix và giảm tuổi image |
| **Theo sự kiện** | CVE nghiêm trọng, lộ credential, upstream fix, image revoke | Phản ứng kịp thời với rủi ro cụ thể |
| **Theo lifecycle** | OS/runtime vào giai đoạn security-only hoặc gần EOL | Chuyển sang nhánh còn hỗ trợ trước deadline |

### 7.1. Phân biệt ba loại thay đổi

1. **Rebuild cùng release line:** thay digest sang bản vá của cùng nhánh OS/runtime; thường ít rủi ro tương thích hơn nhưng vẫn phải test.
2. **Minor feature update:** bản runtime hoặc distro minor có thay đổi hành vi; cần regression và compatibility review rõ.
3. **Major migration:** đổi distro, libc, runtime major, kiến trúc hoặc mô hình user/CA; cần kế hoạch nâng cấp riêng, canary và rollback.

Đừng áp chiến lược “mỗi khi có bản mới là đổi major ngay” cho mọi dịch vụ. Nhưng cũng đừng trì hoãn major migration đến ngày EOL mới bắt đầu đánh giá.

### 7.2. Tính thời hạn hỗ trợ như một constraint

Với workload dự kiến chạy trong 18 tháng tới, base image nên có support horizon bao trùm thời gian đó **hoặc** kế hoạch nâng cấp định kỳ khả thi. Có thể định nghĩa:

~~~text
next_change_deadline =
  min(OS support deadline,
      runtime support deadline,
      vendor image support deadline,
      organization policy deadline)
~~~

Đây là công thức khái niệm. Một phần hạn dùng có thể không xác định rõ; khi đó cần yêu cầu bằng chứng từ vendor hoặc chọn image có policy minh bạch.

### 7.3. Ưu tiên theo rủi ro thay vì chỉ đếm ngày

Một ứng dụng nhận traffic Internet có thư viện TLS đang bị khai thác thực tế thường cần cập nhật nhanh hơn một job offline ít phơi lộ. Tuy nhiên, không nên tự hạ ưu tiên một CVE vì “chưa thấy exploit” khi package và hành vi thực tế chưa được phân tích.

Khung đánh giá:

- Mức độ nghiêm trọng và bằng chứng exploit đang xảy ra.
- Package có mặt trong runtime image không, có reachable không?
- Workload có public endpoint, egress hay secrets nhạy cảm không?
- Fix đã sẵn có ở distro/vendor image chưa?
- Có biện pháp giảm thiểu ngắn hạn khi chưa nâng cấp được không?
- Tác động và độ phức tạp của rollout, các hạn chế về downtime.

Mọi SLA patching phải là **chính sách do tổ chức phê duyệt**, không tự gán một con số phổ quát.

## 8. Rebuild không tự xảy ra khi upstream image được cập nhật

### 8.1. Khi nào cần rebuild?

Nếu upstream thay đổi base image tag/digest, các image đã build và push trước đó **không tự thay layer**. Kubernetes Pod đang chạy cũng không tự nhận package OS được vá chỉ vì registry vừa publish image mới.

Cần chuỗi:

~~~text
Vendor fixes → new base digest → application image rebuild
→ scans + tests → approved artifact digest
→ registry promotion → new Pod rollout → verify all replicas
~~~

**Image đã phát hành là snapshot theo nội dung.** Chỉnh tag trong Dockerfile mà không chạy pipeline, hoặc build xong nhưng không triển khai, không thay đổi rủi ro của Pod cũ.

### 8.2. Cache và --pull

Docker BuildKit có nhiều lớp cache. Tùy builder và workflow, một tag base được cache có thể không được cập nhật như kỳ vọng. Với Docker build CLI:

~~~bash
# Ví dụ trên môi trường CI/lab; dùng Dockerfile hiện hữu:
docker build --pull -t local/rebuild-check:dev .
~~~

`--pull` yêu cầu kiểm tra/pull base image mới khi build trong điều kiện công cụ hỗ trợ; **không thay thế việc pin digest**, xác minh publisher, provenance hay policy. Nếu Dockerfile pin một digest cũ, `--pull` không tự chọn digest khác.

Không đặt `--no-cache` thành bảo đảm bảo mật tuyệt đối: bỏ cache có thể giúp xác minh dependency resolution, nhưng vẫn phải khóa nguồn và version của packages. Cache an toàn cần quản lý nguồn, scope, quyền đọc/ghi và invalidation khi có sự kiện bảo mật.

### 8.3. Base refresh và dependency refresh khác nhau

Ví dụ Dockerfile cài package từ OS repository:

~~~dockerfile
FROM example.registry/approved/os:release@sha256:<VERIFIED_DIGEST>
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates
~~~

Đây là **template có placeholder**, không dùng trực tiếp. Hai nguồn thay đổi:

- Base digest (snapshot OS packages đã có sẵn trong layer).
- Package repository ở thời điểm lệnh `apt-get` được chạy.

Vì package repository thay đổi, **pin base digest không mặc định cho build bit-for-bit giống nhau** nếu có cài thêm packages không khóa version/snapshot. Chiến lược tái lập build phải quản lý cả repository snapshot, package versions và toolchain khi cần.

## 9. Thiết kế multi-stage để cập nhật có kiểm soát

### 9.1. Tách builder và runtime

Một ứng dụng có thể cần compiler, package manager và build dependencies, nhưng runtime chỉ cần binary/entrypoint và một số thư viện.

Ví dụ cho ứng dụng Go không dùng CGO, với **placeholder phiên bản/digest**:

~~~dockerfile
# TEMPLATE - không chạy nguyên mẫu; cần release/digest hợp lệ.
FROM golang:<SUPPORTED_GO_VERSION>@sha256:<BUILDER_DIGEST> AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -trimpath -o /out/server ./cmd/server

# Static binary phải được xác minh thực sự không cần dynamic libs.
FROM scratch AS runtime
COPY --from=build /out/server /server
USER 10001:10001
ENTRYPOINT ["/server"]
~~~

Đây là mẫu kiến trúc, **không phải Dockerfile có thể build** vì dùng placeholder và giả định dự án có `./cmd/server`. Ngoài ra, static binary có thể vẫn cần CA certificates, timezone data hoặc other runtime assets tùy chức năng. Chọn `scratch` không tự làm ứng dụng an toàn hoặc tương thích mọi môi trường.

### 9.2. Bốn điểm cần kiểm thử khi đổi base

| Điểm | Ví dụ rủi ro | Cách kiểm chứng |
|---|---|---|
| **ABI/libc** | Binary/native module phụ thuộc glibc nhưng image dùng musl | Integration test và kiểm tra dynamic dependencies |
| **Trust store/TLS** | CA bundle thay đổi, certificate verification thất bại | Kết nối thử tới endpoint staging và kiểm tra CA policy |
| **User/file permissions** | Base đổi UID/GID hoặc thư mục mặc định | Test non-root, mount volume, read-only rootfs |
| **Entrypoint/signal** | Process không xử lý SIGTERM, shell khác, thiếu init | Shutdown/readiness/liveness và graceful termination tests |

Các kiểm thử khác: DNS, locale/timezone, crypto policy, FIPS nếu có yêu cầu, IPv6, native libraries, package compatibility và performance.

### 9.3. Builder image vẫn nằm trong supply chain

Compiler có thể thay đổi output, đưa bug vào binary hoặc bị xâm nhập qua nguồn phân phối/toolchain. Vì thế:

- Pin builder image và build tooling theo policy.
- Hạn chế quyền CI secrets và quyền push registry.
- Xác minh image từ registry và chữ ký/identity khi hỗ trợ.
- Thu provenance ghi nhận source commit, builder identity, base digest và các bước build.
- Scan builder image phù hợp rủi ro của pipeline, dù builder package không tồn tại trong final image.

Không suy từ final image “sạch CVE” rằng builder đã đáng tin.

## 10. Quét lỗ hổng: xác minh bản vá thay vì đếm finding

### 10.1. Quét trước và sau thay đổi

Với mỗi đề xuất cập nhật base image:

1. Quét **artifact cũ theo digest** và lưu thời điểm, scanner version/database.
2. Quét **base image ứng viên theo digest** và final image mới sau rebuild.
3. So sánh package inventory, fixed versions, high-priority advisories và reachability khi có dữ liệu.
4. Gắn finding với owner và deadline; không bỏ qua vì “đang theo dõi”.
5. Sau rollout, xác minh **image ID/digest thật trong cluster** khớp bản đã scan.

### 10.2. CVE có thể được backport

Nhiều distro vá lỗi bằng backport trong package release của distro mà không thay version upstream như dự đoán. Scanner chỉ so khớp phiên bản upstream có thể báo nhầm một package đã được distro vá.

Để phân xử:

- Đọc security advisory của distro/vendor tương ứng.
- Xem package version gồm revision của distro, không chỉ tên và upstream version.
- Nếu có VEX (Vulnerability Exploitability eXchange), kiểm tra nó được phát hành bởi bên tin cậy và có đủ bằng chứng.
- Ghi nhận lý do và ngày review lại finding; không xóa dữ liệu scan gốc.

Ngược lại, “package đã cài patch” cũng cần được **xác minh trong image artifact**; không chỉ có thông báo upstream là đủ.

### 10.3. Tránh cài package lên container đang chạy để vá

Sửa package thủ công trong running container phá khả năng tái lập image và dễ mất khi Pod được thay thế. Phương án chuẩn là **rebuild image**, push artifact mới, xác minh provenance, rollout theo deployment controller.

Việc vá nóng trực tiếp trong container có thể xuất hiện trong tình huống khẩn cấp đặc biệt, nhưng phải được quản trị như ứng phó sự cố, không làm quy trình thường xuyên. Luôn khôi phục về artifact đã được duyệt.

## 11. SBOM và provenance để xác định base thực sự có gì

### 11.1. SBOM là danh sách thành phần, không phải lịch hỗ trợ

Software Bill of Materials (SBOM) giúp liệt kê packages, versions, identifiers và quan hệ dependency. Các định dạng phổ biến gồm SPDX và CycloneDX. Nhưng SBOM **không tự chứng minh**:

- Nhà phát hành còn hỗ trợ package.
- Package có exploit hay không.
- Ứng dụng có thực sự gọi vào đường code dễ bị khai thác.
- SBOM đầy đủ 100%, đặc biệt với binary tĩnh/đã tối ưu hoặc package không chuẩn.

Vì vậy inventory base image cần kết hợp SBOM với support policy/vendor advisories và kết quả kiểm tra artifact.

### 11.2. Gắn SBOM với artifact digest

Một SBOM hữu ích cần tham chiếu **image digest cụ thể**, không chỉ một tag có thể đổi. Khi artifact mới được build, cần có SBOM mới hoặc quy trình xác nhận rằng SBOM cũ còn đúng. Không copy SBOM của upstream base rồi coi đó là SBOM hoàn chỉnh của final image vì ứng dụng còn thêm package và binary.

Ví dụ luồng:

~~~mermaid
flowchart TD
    S["Git commit + Dockerfile"] --> B["CI build với base digest đã duyệt"]
    B --> I["Final OCI image digest"]
    I --> SB["Generate SBOM / vulnerability scan"]
    I --> PV["Generate provenance / attestations"]
    SB --> REG["Lưu artifact + evidence ở registry/trust store"]
    PV --> REG
    REG --> AD["Admission/deployment policy"]
    AD --> RU["Runtime: kiểm tra image digest + inventory"]
~~~

### 11.3. Provenance trả lời câu hỏi khác SBOM

**SBOM:** gồm những thành phần phần mềm nào?

**Provenance:** artifact được tạo bởi ai/đâu, với source, builder, input và pipeline nào?

**Chữ ký:** có bằng chứng về identity tin cậy đã xác nhận artifact/attestation hay không, theo trust policy nào?

Cả ba giúp hạn chế rủi ro base image giả mạo, image bị thay hoặc pipeline bị lạm dụng; nhưng không đảm bảo không có lỗ hổng. Phải bảo vệ identity của CI, quyền push và chính sách xác minh ở registry/deployment.

## 12. Pipeline cập nhật base image theo kiểu policy as code

### 12.1. Các bước khuyến nghị

~~~mermaid
flowchart TD
    A["Theo dõi advisory/support + digest upstream"] --> B{"Release hợp lệ / nguồn tin cậy?"}
    B -->|"Không"| X["Từ chối + alert"]
    B -->|"Có"| C["Tạo PR chỉ rõ base digest cũ→mới"]
    C --> D["Kiểm tra Dockerfile/lint/policy"]
    D --> E["Build sạch có provenance"]
    E --> F["SBOM + CVE scan"]
    F --> G["Unit/integration/contract tests"]
    G --> H["Non-root/seccomp/volume/smoke tests"]
    H --> I{"Risk & policy gate pass?"}
    I -->|"Không"| J["Issue/exception có owner và deadline"]
    I -->|"Có"| K["Security/app owner approve theo chính sách"]
    K --> L["Sign/promote digest đã được duyệt"]
    L --> M["Canary/rolling rollout + runtime verification"]
    M --> N["Ghi lại evidence và đóng change"]
~~~

Không nên dựa vào một job tự động có quyền vừa sửa base digest vừa **tự duyệt mọi rủi ro** mà không có chính sách giới hạn. Với bản vá đã thuộc dải nâng cấp an toàn và được test đầy đủ, tổ chức có thể tự động hóa merge/rollout theo ngưỡng đã phê duyệt; với major/EOL migration nên có review chuyên sâu.

### 12.2. Mẫu cấu hình policy giả định

~~~yaml
# Đây là mô hình chính sách quản trị, KHÔNG phải Kubernetes resource.
base_image_policy:
  allowed_registries:
    - registry.example.org/approved
  require_digest_pin: true
  require_supported_os: true
  require_supported_language_runtime: true
  require_image_signature: true
  require_sbom: true
  require_provenance: true
  scan:
    os_packages: true
    language_dependencies: true
    architectures:
      - linux/amd64
      - linux/arm64
  upgrade_channels:
    security: event_driven
    patch: scheduled
    major: reviewed_migration
  exception:
    owner_required: true
    expiry_required: true
    compensating_controls_required: true
~~~

Các khóa YAML chỉ mang tính **thiết kế**, không phải schema chuẩn của một công cụ CI/admission cụ thể. Một hệ thống thật phải mapping chúng sang các rule có thể kiểm thử và enforce ở Git, CI, registry, cluster.

### 12.3. Quy tắc kiểm tra tự động

- Không cho image phát hành dùng `latest` hoặc một tag nổi không được ghim digest khi policy yêu cầu pin.
- Chặn base image từ publisher/registry không được phê duyệt.
- Cảnh báo hoặc chặn nhánh OS/runtime đã EOL theo policy.
- Yêu cầu scan/SBOM/provenance liên kết với **đúng build output digest**.
- Kiểm tra package mới và sự mở rộng capability, user, port, volumes trong image.
- Test deployment security context, readiness, volume permissions và network behavior.
- Không sử dụng bản scan quá cũ làm bằng chứng cho một digest mới.

Pipeline không thể biết support policy chính xác nếu không được cung cấp nguồn dữ liệu đã được duy trì. **Governance data là một dependency của policy as code.**

## 13. Theo dõi release và kích hoạt rebuild tự động

### 13.1. Những nguồn kích hoạt

1. **Vendor/distro advisory:** bản vá mới cho package có mặt trong base.
2. **Registry digest change:** tag thuộc release line được phê duyệt trỏ sang object mới.
3. **Runtime lifecycle notice:** nhánh chuyển sang maintenance hoặc sắp EOL.
4. **Vulnerability intelligence:** CVE mới/đang bị khai thác, VEX hoặc thay đổi đánh giá rủi ro.
5. **Periodic refresh:** khi thời gian từ lần build cuối vượt ngưỡng policy.
6. **CI/build toolchain event:** compiler/build image có lỗ hổng hoặc cần bản vá.
7. **Incident/revocation:** upstream/vendor rút image hoặc phát hiện build compromised.

### 13.2. Không kết luận tag changed = “nên deploy ngay”

Một tag digest thay đổi cần:

- Xác minh đó là tag đúng nhánh và publisher được tin cậy.
- Đọc release notes và package diff.
- Xác minh digest, signature và platform list.
- Rebuild và test đủ coverage; không bỏ qua CI vì “chỉ vá OS”.
- Phân biệt bản vá security-critical với bản nâng major.
- Ghi lại lý do chọn hoặc tạm hoãn.

### 13.3. Schedule không thay event-driven trigger

Một lần rebuild định kỳ mỗi tuần có thể phù hợp với patch thông thường nhưng quá chậm khi xuất hiện lỗ hổng đang bị khai thác. Ngược lại, phản ứng chỉ khi có CVE nghiêm trọng sẽ bỏ qua các bản vá không gắn CVE, CA updates và vấn đề supply chain khác.

Kết hợp: **refresh theo lịch để giảm tuổi image + event-driven job cho thay đổi cấp bách + migration planning cho EOL**.

## 14. Thực hành A — Kiểm kê base image và chính sách hỗ trợ

Lab này **không thay đổi host hay file production**. Dùng Docker CLI đã được phép hoặc tooling tương đương trên workstation/lab; không yêu cầu quyền root cho container.

### 14.1. Xác định các stage trong Dockerfile

Trên một repository lab do người học được phép truy cập:

~~~bash
# Đọc Dockerfile, không chạy build:
grep -nE '^[[:space:]]*FROM[[:space:]]+' Dockerfile
~~~

Lệnh minh họa để quan sát các `FROM` dòng đơn. Một parser Dockerfile chuẩn nên được dùng trong CI để xử lý build arguments, syntax directives, stage names và các cấu trúc phức tạp; regex đơn giản **không đủ** cho policy enforcement production.

Phân loại từng `FROM` thành: builder, runtime hoặc base phụ trợ; ghi owner, tag, digest và support source.

### 14.2. Kiểm tra manifest và platform list

Với một image **được phép truy vấn**:

~~~bash
# Người học thay IMAGE_REF bằng image cụ thể do tổ chức phê duyệt:
docker buildx imagetools inspect IMAGE_REF
~~~

Yêu cầu:

- Ghi registry, tag/digest trả về.
- Ghi đó là index đa kiến trúc hay manifest đơn.
- Kiểm tra các nền tảng thực sự được phát hành.
- Tra support policy chính thức của OS/runtime/vendor tương ứng.

Lệnh `imagetools inspect` cần Docker Buildx phù hợp và quyền truy cập registry; output không tự chứng minh signature/provenance hợp lệ. Nếu registry yêu cầu đăng nhập, sử dụng credential được quản lý, không đưa token vào bài nộp.

### 14.3. Phiếu kiểm kê tối thiểu

| Stage | Reference | Digest | OS/runtime support | Ngày kiểm tra | Rủi ro/việc cần làm |
|---|---|---|---|---|---|
| Builder | Image thực tế từ lab | Digest thật | Nguồn chính thức đã kiểm tra | Theo ngày đo | Có/không cần refresh |
| Final | Image thực tế từ lab | Digest thật | Nguồn chính thức đã kiểm tra | Theo ngày đo | Có/không cần nâng cấp |

Không điền digest giả rồi báo “đã kiểm chứng”. Nếu thiếu dữ liệu hỗ trợ, ghi trạng thái **UNKNOWN** để người sở hữu bổ sung.

## 15. Thực hành B — Quan sát tag và digest mà không thay hệ thống

**Mục tiêu:** thấy sự khác nhau giữa reference theo tag và content digest.

### 15.1. Lệnh đọc registry

~~~bash
docker buildx imagetools inspect IMAGE_REF
docker manifest inspect IMAGE_REF
~~~

Hai lệnh phụ thuộc phiên bản CLI và quyền registry; output có thể trình bày khác nhau. Người học chọn một image từ nguồn tin cậy. Không thử đối với image chứa dữ liệu/credential riêng ngoài phạm vi cho phép.

Trong kết quả:

1. Xác định tag (nếu có).
2. Xác định index/manifest digest.
3. Xác định platforms.
4. Đối chiếu digest từ cùng reference ở hai thời điểm **nếu có dữ liệu lịch sử**.
5. Kiểm tra liệu một digest thay đổi có gắn với security fixes, rebuild metadata hay thay đổi platform không.

**Giới hạn của bài lab:** chỉ inspect tại một thời điểm không chứng minh tag đã từng đổi. Muốn chứng minh, cần hai bản ghi digest có timestamp khác nhau được thu thực tế; không dựng kết quả giả.

### 15.2. Bảng nhận định

| Nhận định | Đúng hay sai? |
|---|---|
| Một tag luôn trỏ tới cùng digest suốt vòng đời | Sai; nhiều registry/tag cho phép thay đổi |
| Digest giúp xác định chính xác object được tham chiếu | Đúng |
| Pin digest bảo đảm artifact không chứa CVE | Sai |
| Index digest và child image manifest digest luôn là cùng một giá trị | Sai |
| Một image đã build tự cập nhật khi upstream tag đổi | Sai |
| Cần verify publisher/signature/provenance song song với digest | Đúng |

## 16. Thực hành C — Phác thảo PR cập nhật base an toàn

Giả sử một dịch vụ dùng approved runtime tag `release-A` và vendor vừa phát hành digest mới trong cùng nhánh. Học viên không cần sửa hệ thống thật; hãy tạo một **đề xuất thay đổi** theo mẫu:

~~~yaml
# MẪU TICKET/PR; không phải API Kubernetes hay schema CI chuẩn.
change_type: base_image_refresh
service: sample-api
environment: staging
base_stage: runtime
previous:
  ref: registry.example.org/approved/runtime:release-A
  digest: "sha256:OLD_DIGEST_PLACEHOLDER"
candidate:
  ref: registry.example.org/approved/runtime:release-A
  digest: "sha256:NEW_DIGEST_PLACEHOLDER"
evidence:
  upstream_release_notes: "link-to-verified-advisory"
  os_runtime_support_checked: true
  package_diff: "link-to-sbom-diff"
  scan_before: "link-to-scan-before"
  scan_after: "link-to-scan-after"
  image_signature_verified: true
  provenance_verified: true
tests:
  unit: pending
  integration: pending
  non_root: pending
  read_only_rootfs: pending
  smoke: pending
  multi_platform: pending
deployment:
  rollout: canary
  rollback_digest: "sha256:LAST_GOOD_DIGEST_PLACEHOLDER"
owner: example-platform-team
approval: pending
~~~

Mọi link/digest/owner trong ví dụ là **giả định**. Không đưa token hoặc secret vào mô tả PR. Một PR đúng phải làm rõ ai đề xuất, image nào đổi, vì sao cần đổi, ảnh hưởng gì, bằng chứng test/scan nào đã tồn tại và điều kiện quay lui.

### 16.1. Review checklist cho PR

- Digest mới trỏ đúng publisher, image family và architecture.
- Nhánh OS/runtime còn được hỗ trợ, có bằng chứng từ nhà phát hành.
- SBOM diff giải thích packages mới, packages bị gỡ và thay đổi phiên bản.
- CVE scan không có finding chặn policy hoặc có ngoại lệ hợp lệ.
- Entrypoint, UID/GID, ports, CA, timezone, libc, volume permissions không bị thay ngoài kỳ vọng.
- CI build dùng build context và secrets đúng chuẩn; provenance đúng commit và builder.
- Dockerfile/manifest/chữ ký/digest được promote nhất quán.
- Test và canary có người chịu trách nhiệm, điều kiện rollback rõ.

## 17. Rollout và rollback: đưa image được vá vào production

### 17.1. Tag mới chưa bảo đảm Pod mới dùng đúng artifact

Kubernetes có cơ chế image pull theo policy của Pod và nội dung reference. Một workload dùng tag mutable có thể tạo tình huống các Pod khởi chạy khác thời điểm dùng digest khác nhau, tùy imagePullPolicy/cache/registry. Để tránh ambiguity, **triển khai bằng digest đã được duyệt** khi chính sách cho phép.

Sau rollout, kiểm tra:

~~~bash
kubectl -n <namespace> rollout status deployment/<deployment>
kubectl -n <namespace> get pods -l app=<app-label> -o wide
kubectl -n <namespace> get pod <pod> -o jsonpath='{.status.containerStatuses[*].imageID}'
~~~

Thay placeholders bằng đối tượng thật có quyền truy cập. `imageID` giúp quan sát image được runtime báo, nhưng format có thể phụ thuộc runtime và mức độ biểu diễn digest/index/manifest. Để chứng minh compliance, cần đối chiếu với artifact được duyệt theo policy và hỗ trợ của runtime.

### 17.2. Canary hoặc rolling rollout

Với service phục vụ traffic:

1. Push image đã test vào registry với digest xác định.
2. Promote bằng quy trình có audit, không rebuild ngầm sau approval.
3. Deploy staging, kiểm tra contract/API/data migration.
4. Canary một phần workload nếu nền tảng có khả năng điều phối traffic.
5. Theo dõi lỗi 4xx/5xx, latency, CPU/RAM, crashes, TLS handshakes, logs và security events.
6. Tăng tỷ lệ phát hành theo ngưỡng SLO; dừng nếu xuất hiện hồi quy.
7. Xác minh **mọi replica** đã dùng digest mới và bản cũ không còn được phục vụ.

Không mặc định rollback image đủ để rollback database schema hoặc dữ liệu. Với migration, cần kế hoạch compatibility hai chiều hoặc phương án khôi phục riêng.

### 17.3. Rollback an toàn trước rủi ro bảo mật

Rollback về digest cũ có thể đưa CVE quay lại. Nếu bản vá khắc phục lỗ hổng đang bị khai thác:

- Ưu tiên fix-forward hoặc rollback sang một bản **đã vá và ổn định** nếu có.
- Nếu phải quay lại bản chưa vá để phục hồi dịch vụ, kích hoạt ngoại lệ sự cố có thời hạn, network controls và giám sát tăng cường.
- Ghi nhận tác động và người chấp thuận rủi ro, không tự động quay về một bản dễ bị khai thác vô hạn.

Đây là điểm cần phối hợp giữa security, application owner và SRE, thay vì giao hoàn toàn cho CD automation.

## 18. Đổi distro hoặc runtime major: quản trị rủi ro tương thích

Chuyển từ base family A sang B có thể là dự án nâng cấp nhỏ hoặc lớn tùy ứng dụng:

| Rủi ro | Ví dụ | Kiểm thử nên có |
|---|---|---|
| libc/ABI | glibc so với musl, native modules | Kiểm tra binary dependencies, integration test |
| TLS/OpenSSL | Cipher policy, CA certificate store | Kết nối TLS, mTLS, chain validation |
| Runtime major | API deprecation, GC hoặc default behavior đổi | Unit/contract/load tests |
| Locale/timezone | Chênh lệch parse/format thời gian | Timezone/locale regression |
| UID/GID | Default user/dirs thay đổi | Non-root, volume ownership, read-only rootfs |
| Shell/toolchain | Shell không có hoặc khác syntax | Entrypoint/build scripts, signal handling |
| Package naming | Package đã rename/remove | Build reproducibility, SBOM diff |
| Network/DNS | Resolver implementation đổi | DNS, IPv6, service discovery |
| Resource use | Memory/cold start thay đổi | Load test và SLO |
| Architecture | Khác CPU instruction/features | Chạy test trên từng platform |

### 18.1. Chuẩn bị trước EOL

Một chiến lược vững cần bắt đầu major migration **trước** hạn hỗ trợ:

- Lập danh sách ứng dụng bị ảnh hưởng.
- Thử build trên nhánh mới trong staging.
- Phân loại lỗi native dependency và compatibility.
- Nâng thư viện ứng dụng nếu cần.
- Rà soát image scan/SBOM/provenance.
- Lập canary và feature flag/rollback khi phù hợp.
- Xác minh không còn workload sử dụng nhánh cũ.

Không giả định “LTS” nghĩa là hỗ trợ vô thời hạn; ngày và phạm vi hỗ trợ phải được kiểm chứng định kỳ.

## 19. Khi base image đã EOL hoặc upstream biến mất

### 19.1. Hành động theo mức ưu tiên

1. Xác nhận chính xác đối tượng EOL: distro, language runtime, image publisher hay cả ba.
2. Kiểm kê tất cả image phát hành và workload đang dùng nhánh đó.
3. Tìm nhánh còn hỗ trợ hoặc vendor có cam kết vá rõ ràng, đảm bảo hợp lệ về quyền sử dụng.
4. Đánh giá CVE và điều kiện khai thác, mức phơi lộ, secrets, tính quan trọng của workload.
5. Lập kế hoạch chuyển nhánh, tests và rollout.
6. Nếu chưa thể chuyển, sử dụng **ngoại lệ rủi ro có thời hạn** và các biện pháp giảm thiểu, không tự gọi image “đã được hỗ trợ” khi không có bằng chứng.

### 19.2. Extended support có thật sự giải quyết?

Chỉ coi extended support là chấp nhận được khi:

- Có hợp đồng/chính sách xác nhận nhánh và packages được cover.
- Có kênh phát hành bản vá thực tế cho base image đang dùng.
- Có quy trình update/rebuild và kiểm chứng artifact.
- Có SLA phù hợp, thời hạn hợp đồng và chủ sở hữu.

Gói hỗ trợ dành cho OS máy chủ **không nhất thiết** áp dụng tự động cho container image của vendor thứ ba. Cần phân biệt hình thức hỗ trợ để tránh cảm giác an toàn giả.

### 19.3. Tạm giảm rủi ro khi không thể vá ngay

Tùy threat model:

- Giảm internet exposure/egress bằng network segmentation.
- Hạn chế quyền process, drop capabilities, seccomp, LSM, read-only rootfs.
- Không mount host filesystem, Docker socket hoặc secrets quá rộng.
- Áp WAF/rate limiting cho đường tấn công được chứng minh khi phù hợp.
- Tăng runtime monitoring và audit; giảm đặc quyền Kubernetes RBAC.
- Cô lập workload lên node pool/sandbox chuyên biệt khi cần.

Các biện pháp này **không biến image EOL thành image đã được vá**. Chúng là giải pháp giảm thiểu có thời hạn trong khi nâng cấp.

## 20. Hồ sơ ngoại lệ khi không thể cập nhật đúng hạn

Một ngoại lệ không nên chỉ là “đã được chấp thuận sử dụng tag cũ”. Nó phải gắn với phạm vi, chứng cứ và expiry.

~~~yaml
# Hồ sơ quản trị minh họa, không phải Kubernetes object.
exception_id: BASE-EX-0042
service: legacy-reporting
owner: reporting-team
environment: production
current_base_ref: "registry.example.org/approved/old-runtime:release@sha256:PLACEHOLDER"
issue: "Runtime branch support deadline exceeded"
evidence:
  vendor_support_policy: "link-to-official-policy"
  image_digest_inventory: "link-to-inventory"
  vulnerability_assessment: "link-to-risk-assessment"
business_justification: "Native dependency upgrade not finished"
compensating_controls:
  - "Restrict ingress and egress"
  - "Run non-root with all capabilities dropped"
  - "Seccomp RuntimeDefault and read-only root filesystem"
  - "No host mounts or service account token where unnecessary"
  - "Enhanced runtime monitoring"
planned_remediation:
  target_base: "Approved supported release"
  owner: "reporting-team"
  due_date: "2027-02-15"
approval:
  risk_owner: "assigned-by-organization"
  status: pending
expiry: "2027-02-15"
~~~

Những định danh/ngày tháng là **minh họa**, không phải một quyết định phê duyệt thật. Với workload ảnh hưởng dữ liệu nhạy cảm hoặc đang bị khai thác, không phải ngoại lệ nào cũng được chấp thuận. Quyền quyết định phải thuộc những vai trò có thẩm quyền theo tổ chức.

### 20.1. Không dùng ngoại lệ làm nơi cất “nợ vô hạn”

Mỗi lần gia hạn phải có:

- Lý do trì hoãn mới và bằng chứng hành động khắc phục đã thực hiện.
- Đánh giá rủi ro cập nhật, không chỉ sao chép phiếu cũ.
- Kế hoạch migration được điều chỉnh và người chịu trách nhiệm.
- Giới hạn thêm nếu threat intelligence thay đổi.
- Quyết định lưu vết và ngày xem xét tiếp theo.

Nếu không có khả năng bảo đảm patch hoặc chặn đường khai thác, phải cân nhắc dừng dịch vụ, thay thế ứng dụng hoặc cô lập mạnh hơn.

## 21. Sự cố base image hoặc supply chain compromise

Trong tình huống nhà phát hành thu hồi image hoặc phát hiện pipeline upstream bị xâm nhập, một lần cập nhật thông thường có thể chưa đủ.

### 21.1. Các bước ứng phó

1. **Xác định phạm vi:** digest/index, platforms, build timestamps, services, environments và registry copies bị ảnh hưởng.
2. **Đối chiếu provenance:** publisher identity, signatures, builder identity, source và các thông báo upstream đáng tin.
3. **Hạn chế phát hành:** tạm chặn digest bị nghi ngờ ở admission/registry theo quy trình incident response.
4. **Cô lập workload rủi ro:** giảm egress, giới hạn credential, đánh giá node/runtime compromise.
5. **Thu thập bằng chứng:** image manifests, SBOM, CI logs, registry events, API audit, runtime telemetry.
6. **Chọn nguồn sạch:** chuyển sang digest đã xác minh hoặc rebuild bằng toolchain/nguồn được tin cậy.
7. **Rotate secrets khi cần:** đánh giá nguy cơ credential từ CI, registry và workload đã bị tiếp cận.
8. **Rollout và xác minh:** kiểm tra mọi Pod/container và kết quả giám sát sau phục hồi.
9. **Post-incident:** cập nhật policy xác minh nguồn gốc, quyền registry và trigger cảnh báo.

### 21.2. Một digest hợp lệ về mặt mật mã vẫn có thể độc hại

Content digest chỉ chứng minh object được tải đúng theo bytes được tham chiếu. Nếu publisher hoặc build pipeline đã bị compromise, object ấy vẫn có thể chứa mã độc. Kết hợp signed provenance, identity policy, review/scan và khả năng thu hồi để quản lý rủi ro.

### 21.3. Registry mirroring và air-gapped environment

Trong môi trường nội bộ hoặc air-gapped, image thường được mirror. Cần:

- Ghi mapping từ upstream digest sang internal reference/digest; kiểm tra object thực tế.
- Theo dõi upstream advisories và bản vá dù không có Internet ở production.
- Có quy trình nhập artifact được phê duyệt, kiểm tra chữ ký/provenance.
- Không cho image cũ tồn tại vô hạn chỉ vì hệ thống không tự pull.
- Tách quyền mirror/push khỏi quyền approve và deploy.

## 22. Đo lường hiệu quả của chiến lược cập nhật

Một chương trình trưởng thành cần chỉ số ngoài “số image đã build”.

| Chỉ số | Cách tính gợi ý | Điều cần tránh |
|---|---|---|
| **Base-image age** | Thời gian từ khi digest/base release được publish đến lúc đo | Không đồng nhất tuổi với mức độ nghiêm trọng |
| **Rebuild latency** | Từ khi fix base sẵn có đến lúc final image mới được build | Chỉ đếm commit, bỏ qua thời gian waiting |
| **Deployment latency** | Từ artifact được duyệt đến lúc toàn bộ replica dùng digest mới | Chỉ xét một Pod canary |
| **EOL exposure** | Số service/digest/workload đang dùng nhánh EOL | Không loại trừ image lỗi chỉ vì scanner chưa báo |
| **Digest pinning coverage** | Tỷ lệ build stages/deployments dùng digest xác định | Chỉ kiểm tra final stage, bỏ qua builder |
| **Verification coverage** | Tỷ lệ artifact có SBOM/provenance/signature được verify | Đếm artifact tồn tại mà chưa xác minh trust |
| **Multi-arch coverage** | Tỷ lệ platforms được scan/test thật | Chỉ kiểm tra amd64 |
| **Exception debt** | Số ngoại lệ EOL/quá hạn, tuổi ngoại lệ | Tự động gia hạn vô hạn |
| **Rollback risk** | Số rollback quay về image có finding chưa được xử lý | Chỉ xem ổn định ứng dụng |

### 22.1. Tránh metric giả

“Không có CVE High” có thể phản ánh scanner chưa phát hiện package, database lỗi thời hoặc thiếu platform. “Build mới mỗi đêm” không chứng minh base digest thực sự thay đổi. “Tag được pull mới” không chứng minh runtime Pod đang dùng bản đã vá.

Hãy báo cáo kèm **digest, timestamp, scanner/database version, policy, support evidence và deployment verification**. Chất lượng bằng chứng quan trọng hơn số liệu đẹp.

## 23. Những hiểu nhầm thường gặp

| Nhận định sai | Thực tế |
|---|---|
| “Dùng `latest` nghĩa là luôn an toàn nhất.” | Tag có thể thay đổi ngoài kiểm soát, phá tương thích và không có nghĩa được hỗ trợ. |
| “Pin digest là không cần cập nhật.” | Pin giúp xác định artifact nhưng có thể đóng băng CVE nếu không tự động refresh. |
| “Upstream vá xong thì các Pod đã chạy tự an toàn.” | Cần rebuild final image, promote, rollout và verify digest. |
| “Image nhẹ nhất luôn ít nguy hiểm nhất.” | Còn phụ thuộc hỗ trợ, packages, khai thác, source và cấu hình. |
| “Multi-stage loại hết rủi ro builder.” | Builder/toolchain vẫn có thể gây supply-chain compromise. |
| “Có SBOM tức image không có lỗ hổng.” | SBOM là inventory, phải kết hợp scan, advisory, provenance và runtime policy. |
| “CVSS High nghĩa là chắc chắn khai thác được với service này.” | Cần đánh giá môi trường/reachability; nhưng không được bỏ qua không có bằng chứng. |
| “Không có CVE nghĩa là base còn được hỗ trợ.” | EOL là trạng thái của vòng đời, không phụ thuộc số finding hiện tại. |
| “Tag cùng tên luôn là cùng image ở mọi kiến trúc.” | Image index có nhiều child manifests; platforms có thể khác. |
| “Build `--pull` sửa mọi vấn đề.” | Không tự đổi digest pin hoặc xác minh provenance và dependencies. |
| “Cài package trực tiếp trong container là cách vá lâu dài.” | Thay đổi mất khi container được thay; phải xây artifact mới. |
| “Rollback luôn an toàn.” | Có thể quay lại CVE cũ; cần quản lý rủi ro và fix-forward nếu cần. |
| “Distro backport bản vá phải tăng upstream version.” | Package revision có thể thay đổi dù upstream version giữ nguyên. |
| “Khi EOL chỉ cần thêm annotation ngoại lệ là xong.” | Cần risk owner, expiry, compensating controls và migration plan. |

## 24. Câu hỏi và tình huống ôn tập

### Tình huống 1 — Tag stable tự đổi

Một Dockerfile dùng `FROM vendor/runtime:stable`. Build hôm thứ Hai và thứ Sáu tạo image digest khác dù commit ứng dụng không đổi.

**Câu hỏi:** Đây có phải bằng chứng ứng dụng đã bị tấn công? Cần sửa gì trong pipeline?

**Gợi ý:** Chưa đủ. Tag có thể mutable và upstream publish bản mới. So sánh manifest/digest, release notes, provenance và SBOM; dùng digest pin và PR cập nhật được test.

### Tình huống 2 — Base đã có bản vá nhưng Pod vẫn báo CVE

Vendor cập nhật base tag, CI build lại và scan thành công, nhưng cluster vẫn còn finding cũ.

**Gợi ý:** Kiểm tra build output digest đã deploy, deployment revision, replica cũ, imageID, sidecar/init containers và scanner scope. Upstream đổi tag không tự làm Pod cũ đổi bytes.

### Tình huống 3 — Scanner báo OpenSSL version cũ

Trong image distro, scanner thấy upstream version giống bản dễ bị ảnh hưởng, nhưng advisory của distro nói đã backport fix vào package revision.

**Gợi ý:** Xác minh release/package revision và advisory chính thức, scan database, trạng thái fixed, evidence VEX nếu có; không tự loại finding mà chưa lưu lý do.

### Tình huống 4 — Chuyển Alpine làm hỏng Python extension

Một nhóm đổi base Debian slim sang Alpine vì image nhẹ hơn. Native extension không hoạt động.

**Gợi ý:** Cân nhắc khác biệt libc (glibc/musl), wheel/binary compatibility; ưu tiên base được hỗ trợ và tương thích, không đánh đổi độ ổn định chỉ để giảm kích thước.

### Tình huống 5 — Base image sắp EOL

OS còn được hỗ trợ đến cuối năm giả định N+1, nhưng runtime major sẽ EOL sau 4 tháng.

**Gợi ý:** Ngưỡng nâng cấp cần xét thành phần hết hỗ trợ sớm nhất. Bắt đầu migration ngay, test runtime mới và không đợi OS EOL.

### Tình huống 6 — Rebuild nhưng không refresh base

Mỗi đêm pipeline build lại final image đã pin digest cũ. Dashboard khoe build age rất thấp.

**Gợi ý:** Rebuild freshness khác base freshness. Cần theo dõi ngày phát hành base digest, advisory và digest refresh; kiểm tra package contents trong SBOM thực tế.

### Tình huống 7 — CVE ở builder stage

Final image đã scan sạch nhưng builder stage dùng compiler image quá cũ.

**Gợi ý:** Builder ảnh hưởng tính tin cậy của artifact, dù package không còn ở runtime. Cần vá builder, giảm CI privileges/secrets, kiểm tra toolchain/provenance.

### Tình huống 8 — Multi-architecture

Image phát hành `amd64` và `arm64`. Pipeline chỉ chạy scan trên `amd64` rồi deploy lên cả hai kiến trúc.

**Gợi ý:** Cần scan/test từng target platform, xác minh index và child manifests; package/binary có thể khác nhau.

### Tình huống 9 — Rollback sau bản vá bảo mật

Canary phiên bản vá CVE làm latency tăng; hệ thống tự rollback sang digest dễ bị khai thác.

**Gợi ý:** Có thể cần fix-forward hoặc bản đã vá khác, kiểm soát giảm rủi ro tạm thời và quyết định chấp nhận rủi ro có thẩm quyền; không giữ rollback vô hạn.

### Tình huống 10 — SBOM không khớp image

SBOM lưu bằng tag, còn tag đã được cập nhật sau thời điểm scan.

**Gợi ý:** SBOM cần gắn đúng digest của artifact và platform. Re-generate/verify evidence cho image được triển khai, không coi tag là định danh bất biến.

### Tình huống 11 — Vendor image biến mất

Registry upstream không còn cung cấp image mà pipeline đã dùng; production đang chạy với bản đã hết hỗ trợ.

**Gợi ý:** Giữ chứng cứ về artifact đang chạy, tìm nguồn/vị trí mirror hợp lệ, xác minh provenance, lập kế hoạch chuyển sang base được hỗ trợ; không tự pull image “tên gần giống” từ publisher lạ.

### Tình huống 12 — Không có shell trong runtime

SRE muốn đổi từ distroless sang image đầy đủ vì khó debug.

**Gợi ý:** Dùng logs, metrics, tracing, ephemeral debug theo policy thay vì mở rộng production runtime không cần thiết; nếu đổi base vẫn phải đánh giá support/compatibility/attack surface.

## 25. Checklist triển khai trong DevSecOps

### Trước khi chọn base

- [ ] Xác định publisher/registry được phê duyệt và nguồn advisory đáng tin.
- [ ] Kiểm tra support lifecycle riêng cho OS, runtime ngôn ngữ và image vendor.
- [ ] Chọn image đáp ứng compatibility và minimum runtime requirements.
- [ ] Đánh giá số lượng package/binary, CA bundle, libc, timezone, native dependencies.
- [ ] Chọn platforms được hỗ trợ và kế hoạch test cho từng kiến trúc.
- [ ] Không coi tag `latest` hoặc image nhỏ là chứng cứ bảo mật.

### Khi viết Dockerfile và build

- [ ] Inventory mọi `FROM`, bao gồm builder và final stage.
- [ ] Pin digest theo chính sách và ghi tên release line dễ hiểu.
- [ ] Không dùng package install mơ hồ nếu cần reproducible build; quản lý repository snapshot/toolchain khi thích hợp.
- [ ] Không nhúng secrets vào Dockerfile/layers/build args; dùng secret mounts của CI/build khi hỗ trợ.
- [ ] Áp multi-stage và giảm build tools trong runtime.
- [ ] Chạy non-root, giảm capabilities, hạn chế shell/debug tooling theo nhu cầu.
- [ ] Scan và tạo SBOM cho final image; review builder supply-chain.
- [ ] Thu provenance/chữ ký và gắn đúng output digest.

### Khi cập nhật

- [ ] Theo dõi advisory, hỗ trợ và digest mới bằng nguồn có thể kiểm chứng.
- [ ] Có lịch refresh và event-driven trigger cho bản vá quan trọng.
- [ ] Đưa thay đổi digest vào PR/version control và yêu cầu evidence.
- [ ] So sánh SBOM/package diff và finding trước/sau.
- [ ] Kiểm tra libc/runtime, TLS, UID/GID, mounts, entrypoint, healthchecks.
- [ ] Chạy unit/integration/security/policy tests trên target architectures.
- [ ] Không tự approve major migration hoặc bỏ qua policy khi thiếu test.

### Khi phát hành

- [ ] Promote artifact theo digest đã test, không rebuild ngầm sau approval.
- [ ] Admission/registry kiểm tra source, signature/provenance, SBOM khi được cấu hình.
- [ ] Deploy canary/rolling với metric và rollback/fix-forward plan.
- [ ] Xác minh imageID của tất cả replica, init containers và sidecars.
- [ ] Theo dõi runtime alerts và exposure sau rollout.
- [ ] Không rollback vô thời hạn về artifact có CVE đang bị khai thác.

### Quản trị vòng đời

- [ ] Inventory support deadline và owner của mọi base image.
- [ ] Bắt đầu major migration trước EOL với buffer đủ cho testing.
- [ ] Ngoại lệ EOL có risk owner, scope, controls, expiry và remediation plan.
- [ ] Theo dõi image age, patch latency, EOL exposure, pinning coverage và multi-arch coverage.
- [ ] Có runbook cho image revoked/compromised và credential rotation.
- [ ] Lưu evidence của digest, release note, scan, SBOM, signature, tests và deployment.

## 26. Tài liệu tham khảo chính thức

Đối chiếu các nguồn dưới đây và chính sách hỗ trợ **đúng phiên bản** tại thời điểm quyết định; lịch hỗ trợ và tính năng công cụ có thể thay đổi.

1. [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `FROM`, multi-stage build và cú pháp build.
2. [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): tách builder và final stage.
3. [Docker — Image best practices](https://docs.docker.com/build/building/best-practices/): base images, rebuild, pin versions/digests và cập nhật.
4. [Docker — Building images](https://docs.docker.com/build/concepts/dockerfile/): layers, cache và cách tổ chức Dockerfile.
5. [Docker — Build attestations](https://docs.docker.com/build/metadata/attestations/): provenance và SBOM trong Buildx.
6. [OCI — Image specification](https://github.com/opencontainers/image-spec): manifest, index, config và content-addressable descriptors.
7. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image references, digest và pull policy.
8. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rollout và quản lý replicas.
9. [Debian — Security information](https://www.debian.org/security/): security advisory và cơ chế hỗ trợ distro.
10. [Ubuntu — Releases](https://ubuntu.com/about/release-cycle): mô hình vòng đời phát hành và phạm vi hỗ trợ.
11. [Alpine Linux — Releases](https://alpinelinux.org/releases/): chính sách phát hành/hỗ trợ theo version.
12. [Node.js — Previous releases](https://nodejs.org/en/about/previous-releases): trạng thái nhánh runtime theo lịch công bố.
13. [Go — Release history](https://go.dev/doc/devel/release): vòng đời và release notes của Go.
14. [CycloneDX Specification](https://cyclonedx.org/specification/): chuẩn biểu diễn SBOM.
15. [SPDX Specification](https://spdx.dev/specifications/): chuẩn mô tả thành phần và dữ liệu licensing.
16. [OpenSSF SLSA](https://slsa.dev/): khái niệm integrity/provenance trong chuỗi cung ứng phần mềm.

## 27. Tổng kết

**Base image có vòng đời độc lập với mã nguồn ứng dụng.** Rủi ro tăng theo tuổi của OS/runtime, khả năng vá của vendor, bề mặt package và cách tổ chức thực sự cập nhật artifact đang chạy.

Chiến lược bền vững cần kết hợp:

1. **Chọn đúng nền tảng:** OS/runtime còn được hỗ trợ, nhà phát hành đáng tin, base tối thiểu nhưng tương thích.
2. **Pin và xác minh:** dùng digest để định danh artifact, đồng thời kiểm tra signature/provenance, SBOM và support policy.
3. **Không để digest thành bản đóng băng:** theo dõi upstream, tạo PR refresh, rebuild/test theo lịch và theo sự kiện bảo mật.
4. **Cập nhật trọn chuỗi:** final image mới phải được scan, promote, rollout và xác minh ở Kubernetes/container runtime.
5. **Quản trị EOL và sự cố:** kế hoạch migration sớm, ngoại lệ có hạn, rollback có đánh giá rủi ro và kịch bản ứng phó supply chain.

Trong **DEVSECOPS_CONTAINER_SECURITY**, thành công không chỉ là “Dockerfile dùng image nhỏ” hay “CI build xanh”, mà là khả năng **chứng minh workload production đang chạy digest nào, digest đó xuất phát từ nguồn nào, có còn được hỗ trợ, đã được kiểm thử ra sao và sẽ được thay thế khi nào**.
