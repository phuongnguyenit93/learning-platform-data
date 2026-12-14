# Khai báo FROM và cố định đầu vào có thể kiểm chứng

Trong một Dockerfile, câu lệnh `FROM` quyết định **image hoặc stage nào là nền cho các lệnh build tiếp theo**. Nếu image nguồn thay đổi mà nhóm phát triển không nhận biết, kết quả build có thể khác dù source code và Dockerfile trong Git hoàn toàn giống nhau. Đây không chỉ là vấn đề tái lập build: image nền mang theo runtime, thư viện, chứng chỉ gốc (CA), tài khoản mặc định và những thành phần có thể chứa lỗ hổng hoặc bị thay đổi ngoài ý muốn.

Bài thuộc chương **Dockerfile an toàn** của học phần **DEVSECOPS_CONTAINER_SECURITY**, hướng tới bảo mật container từ thiết kế và build image, vulnerability scanning, SBOM, registry cho tới giới hạn đặc quyền Linux, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Nội dung tập trung vào **khai báo `FROM` có nguồn gốc rõ ràng, pin đúng artifact và kiểm chứng những đầu vào quyết định kết quả build**; đồng thời giải thích giới hạn của digest, chữ ký và tính tái lập trong thực tế.

> **Nguyên tắc chính:** *Resolve một đầu vào thành danh tính artifact cụ thể → xác minh danh tính/nguồn/phạm vi tin cậy của artifact → dùng chính artifact đã xác minh trong build → lưu bằng chứng để đối chiếu khi phát hành và triển khai.* Việc chỉ viết `:stable`, `:latest` hoặc thậm chí một digest không được xác minh **không** tự chứng minh rằng image đáng tin.

Các repository, image và digest placeholder trong bài dùng để giảng giải, không đại diện artifact thật. Không đưa lệnh có `<DIGEST_...>` vào pipeline khi chưa thay bằng giá trị hợp lệ lấy từ nguồn đã được cho phép và kiểm chứng. Mọi thao tác registry/build thử nghiệm cần thực hiện trong môi trường được ủy quyền.

## Mục tiêu học tập

Sau khi hoàn thành, người học có thể:

1. Giải thích chính xác `FROM`, tag, digest, OCI image manifest/index, platform và quan hệ giữa base image với từng stage của Dockerfile.
2. Phân tích vì sao tag mutable, `ARG` trong `FROM`, multi-stage build, build context và registry mirror có thể khiến đầu vào được kiểm tra khác đầu vào thực sự được dùng.
3. Viết Dockerfile dùng nguồn base được phép, pin digest và quản lý builder/runtime stage riêng; biết trường hợp `FROM scratch` không có digest upstream để pin.
4. Xác minh publisher, chữ ký, provenance/attestation, SBOM và vulnerability scan **gắn đúng digest/platform**, không chỉ tên repository.
5. Giải thích giới hạn của pin digest: định danh nội dung nhưng không bảo đảm source đáng tin, không tự cập nhật CVE và không làm toàn bộ build trở nên tái lập bit-for-bit.
6. Thiết kế CI gate theo thứ tự resolve → verify → pin → build → inspect → attest → deploy; giữ được quy trình nâng digest và rollback có kiểm soát.
7. Thực hành review một Dockerfile có `FROM` thiếu kiểm soát, đề xuất cách sửa và lập bảng bằng chứng cho cả builder lẫn runtime.

## 1. `FROM` chính xác làm gì?

Dockerfile thường gồm nhiều instruction, và `FROM` khởi tạo một **build stage** mới từ một image tham chiếu, một stage trước đó, hoặc `scratch`. Các instruction như `RUN`, `COPY`, `USER`, `WORKDIR`, `CMD` tác động tới stage đang xây dựng.

~~~dockerfile
# Ví dụ khái niệm: tag dùng để dễ đọc, CHƯA ĐỦ để release có thể kiểm chứng.
FROM python:3.12-slim
WORKDIR /app
COPY app.py /app/app.py
USER 10001:10001
CMD ["python", "/app/app.py"]
~~~

Ở đây, `python:3.12-slim` là **tham chiếu tới base image**, không phải mô tả bất biến của filesystem. Nó có thể trỏ tới một OCI index hoặc image manifest khác nhau ở các lần resolve. Khi publisher cập nhật runtime hoặc bản vá trong cùng tag, kết quả pull có thể đổi.

### 1.1. Các dạng tham chiếu quan trọng

| Dạng `FROM` | Ví dụ minh họa | Điều cần hiểu |
| --- | --- | --- |
| Tên không có tag tường minh | `FROM example/runtime` | Thường dùng tag mặc định do Docker quy định (ví dụ `latest`), không bảo đảm bất biến |
| Tên với tag | `FROM example/runtime:3.12` | Tag có thể đổi đích; cần resolve digest |
| Tên với digest | `FROM example/runtime@sha256:<DIGEST>` | Artifact được xác định bằng digest; phải kiểm tra source và platform |
| Tag kèm digest | `FROM example/runtime:3.12@sha256:<DIGEST>` | Tag giúp diễn giải version, digest quyết định artifact được tham chiếu |
| Stage trước | `FROM build AS package` | Dùng output của stage `build`; nguồn ban đầu của stage đó vẫn phải được kiểm soát |
| Image trống | `FROM scratch` | Không có package/OS base; những binary/file copy vào vẫn là đầu vào cần xác minh |
| Platform rõ ràng | `FROM --platform=$BUILDPLATFORM ...` | Chọn platform theo các build args tự động khi builder hỗ trợ |

**Chú ý:** `FROM build AS package` có thể hợp lệ khi `build` đã được đặt tên ở stage trước. Không nhầm tên stage với repository bên ngoài. Hãy dùng tên stage rõ, tránh trùng với repository có thể được resolve ngoài ý muốn.

### 1.2. Khái niệm “đầu vào” rộng hơn dòng `FROM`

Ở mức tối thiểu, kết quả build chịu ảnh hưởng bởi:

- Image nguồn và **digest** dùng ở mọi stage.
- Target platform và builder platform (OS/architecture/variant).
- Dockerfile frontend, builder/runtime version và các build options.
- Build context: source code, file local, symlink, quyền/mode, file bị loại bởi `.dockerignore`.
- Dependencies tải trong `RUN` (apt/apk/dnf, npm/pip/Maven/Go modules, remote curl/wget...), lockfile và repository snapshot.
- `ARG`, `ENV`, source epoch/timestamp, locale/timezone và những nguồn biến động khác.
- Build cache và các tác vụ phát sinh dữ liệu ngẫu nhiên hoặc phụ thuộc thời gian.
- Credentials/secret mounts và mạng mà builder được phép truy cập.

Bài học ưu tiên **`FROM` và chuỗi tin cậy của base image**, nhưng để đạt mục tiêu “đầu vào có thể kiểm chứng”, cần nhận diện các nguồn còn lại. Một base được pin rất tốt vẫn không làm artifact cuối tái lập nếu `RUN curl ... | sh` lấy script không pin hoặc package manager luôn tải bản mới.

### 1.3. Quan hệ giữa Dockerfile và image thực tế

~~~mermaid
flowchart TD
    DF["Dockerfile: FROM + stages"]
    REF["Tên registry/repository:tag"]
    RES["Resolve tag tới OCI digest"]
    V["Verify publisher, signature, provenance, policy"]
    P["Pin base index/manifest digest + platform"]
    B["Build từ input được duyệt"]
    FIN["Final image digest"]
    ADM["Registry/admission kiểm chứng final digest"]
    RUN["Workload đang chạy"]
    DF --> REF --> RES --> V --> P --> B --> FIN --> ADM --> RUN
    UP["Theo dõi advisory/rebuild base"] -.-> RES
~~~

Trong pipeline thực, tag có thể chỉ dùng để **tìm bản cập nhật**, còn digest là tham chiếu được lưu trong Git/lock metadata hoặc manifest phát hành. Quan trọng là builder phải thật sự sử dụng đúng artifact đã được policy xác minh, không chỉ ghi digest trong báo cáo.

## 2. Threat model: điều gì xảy ra nếu `FROM` không được kiểm soát?

Vì base image thường được tự động tải từ registry và chạy trong quá trình build/runtime, đường cung ứng có nhiều bên và nhiều điểm biến động.

| Điểm tin cậy | Rủi ro có điều kiện | Tài sản có thể bị ảnh hưởng | Kiểm soát ưu tiên |
| --- | --- | --- | --- |
| Registry/repository | Chọn nhầm namespace, typosquatting hoặc publisher giả | Build pipeline, final image | Allowlist đường repository đầy đủ, xác minh publisher |
| Publisher account | Tài khoản push/tag bị chiếm | Base image và mọi downstream build | IAM, chữ ký theo danh tính đã duyệt, audit |
| Tag | Mutable tag đổi digest sau kiểm tra | Đầu vào build không khớp kết quả scan | Pin digest đã verify; kiểm tra build materials |
| Multi-platform index | Manifest cho kiến trúc khác có thành phần khác | Container trên amd64/arm64 | Kiểm tra index và từng platform được deploy |
| Builder stage | Base compiler/toolchain không tin cậy | Binary/artifact được đưa vào runtime | Xác minh cả builder base và dependency toolchain |
| `RUN` remote fetch | Tải script/package không pin hoặc từ nguồn khác | Filesystem và code cuối | Lockfile, hash, snapshot/allowlist, kiểm soát egress |
| CI secrets | Build stage có thể đọc credential ký/push/deploy | Registry và hệ thống liên quan | Secret mounts scoped, tách PR/release, token ngắn hạn |
| Registry mirror/cache | Mirror không đồng bộ hoặc thay image metadata | Resolve/pull khác artifact mong muốn | Digest match, verify trước promote, retention |
| Workload runtime | Quyền Pod quá rộng khiến sự cố image lan sang node | Secrets, API, host, dữ liệu ứng dụng | Non-root, capabilities, seccomp, MAC, volumes và RBAC |

### 2.1. Một kịch bản thay đổi tag

Giả sử CI scan `registry.example.test/approved/python:3.12` lúc 09:00, ghi kết quả “đã chấp thuận”, nhưng lúc 10:00 build mới pull theo cùng tag. Nếu publisher hoặc mirror đã chuyển tag sang digest khác trong khoảng thời gian đó, **image được scan và image được build có thể khác nhau**. Việc này có thể là cập nhật hợp lệ hoặc thao tác không được phép; sự sai khác tự nó đã làm hỏng bằng chứng release.

**Điều kiện để tránh:** resolve đúng digest một lần, verify digest đó, build từ digest đó; ghi lại subject digest của attestation và image thực tế đã dùng. Không có bước này, “đã scan tag” là bằng chứng yếu cho một bản build cụ thể.

### 2.2. Rủi ro không chỉ đến từ attacker

Ngay cả khi không có tấn công:

- Publisher phát hành bản vá dẫn đến base khác trong cùng tag, làm thay đổi hành vi ứng dụng.
- Mirror phục vụ tag cũ, khiến pipeline dùng package chưa vá.
- Bản `linux/arm64` có package/ABI khác bản `linux/amd64`.
- Developer đổi `ARG BASE_IMAGE` ở CI nhưng Dockerfile review chỉ hiện một giá trị mặc định.
- Cache che khuất sự thay đổi dependency; hai builder có cache khác nhau cho output khác.

Vì vậy kiểm soát `FROM` vừa là **kiểm soát chuỗi cung ứng** vừa là **quản trị thay đổi kỹ thuật**.

## 3. Cú pháp `FROM` và ngữ nghĩa thực hành

### 3.1. Cấu trúc tổng quát

~~~dockerfile
# MẪU CÚ PHÁP — không phải các tham chiếu có thể pull trực tiếp.
FROM [--platform=<platform>] <image-reference> [AS <stage-name>]
~~~

Trong đó:

- `image-reference` là tên image, tag hoặc digest của artifact được dùng làm nền.
- `AS <stage-name>` tạo tên stage để `COPY --from` hoặc `FROM` stage sau có thể tham chiếu; nên đặt tên dễ hiểu, không trùng lẫn với image repository.
- `--platform` yêu cầu một platform theo công cụ/builder hỗ trợ.
- Mỗi `FROM` **khởi tạo một stage mới**; trạng thái thay đổi ở stage trước không mặc định được giữ nếu stage mới bắt đầu từ một base độc lập.
- Một Dockerfile có thể có nhiều `FROM`; chỉ kiểm soát dòng cuối là thiếu.

### 3.2. Tên repository đầy đủ giúp ngăn nhầm nguồn

So sánh:

~~~dockerfile
# Chỉ là tên ngắn, có thể phụ thuộc default registry/namespace của engine.
FROM node:22-slim

# Tham chiếu đầy đủ hơn đến repository thuộc registry doanh nghiệp.
# Chưa có digest, vì vậy vẫn chưa cố định nội dung.
FROM registry.example.test/platform/node-runtime:22-slim
~~~

Tên ngắn giúp phát triển nhanh nhưng thiếu một phần dữ liệu về registry host và publisher. Tổ chức nên chuẩn hóa **đường đầy đủ được phê duyệt**, owner repository, điều kiện import/mirror và policy được kiểm tra tại CI. Một registry nội bộ có thể chứa artifact nhập từ upstream; điều đó không tự làm upstream đáng tin.

### 3.3. `scratch` là ngoại lệ có chủ đích

`FROM scratch` khởi tạo một image trống, không có hệ điều hành hoặc userspace package mặc định để resolve/pin. Tuy nhiên:

1. Binary được `COPY` vào có thể đã build từ compiler/dependency không tin cậy.
2. Dynamic binary có thể thiếu loader/shared library và không chạy được.
3. Một ứng dụng TLS có thể cần CA certificates; DNS/timezone/user lookup có yêu cầu riêng.
4. Metadata `USER`, file permissions, volumes, secrets và runtime security policy vẫn quan trọng.

Không áp một quy tắc máy móc “mọi dòng FROM đều phải có `@sha256`” cho `scratch`; policy nên kiểm tra **các stage có base từ registry** và **nguồn binary được copy**.

### 3.4. Dockerfile frontend và phiên bản builder

Một Dockerfile có thể khai báo frontend bằng dòng `# syntax=...` để chọn bộ phân tích/tính năng Dockerfile tương ứng khi dùng BuildKit. Frontend này cũng là thành phần build có nguồn gốc và phiên bản. Nếu tổ chức sử dụng frontend riêng hoặc phiên bản nổi động, hãy xác minh publisher, version/digest theo cơ chế frontend/builder thực sự hỗ trợ; tránh giả định mọi builder xử lý mọi directive như nhau.

Các tùy chọn như mount secrets, cache mounts, heredoc và build checks phụ thuộc frontend/builder version. **Pin base image không tự pin công cụ diễn giải Dockerfile**; cần quản lý version builder, cấu hình CI và policy cho phép.

## 4. Tag và digest: cố định cái gì, theo cách nào?

### 4.1. Tag có thể đổi nội dung

Một reference:

~~~text
registry.example.test/platform/python-runtime:3.12
~~~

có tag `3.12`. Publisher có thể cập nhật tag sang manifest/index mới để phát hành bản vá. Tag không phải định danh mật mã bất biến; `latest`, `stable`, tag major/minor hay ngay cả một số tag bản vá đều cần được coi là **mutable trừ khi policy registry bảo đảm khác và được kiểm chứng**.

Tag hữu ích để theo dõi release stream nhưng không đủ để xác định image “đã kiểm tra ở lần build này”.

### 4.2. Digest là định danh nội dung

Reference theo digest:

~~~text
registry.example.test/platform/python-runtime@sha256:<64_HEX_DIGEST_DA_XAC_MINH>
~~~

Đây là **mẫu minh họa chưa phải giá trị hợp lệ**. Một digest SHA-256 hợp lệ có 64 chữ số hexadecimal sau `sha256:` và phải đến từ artifact thực tế đã kiểm tra. Digest nhận dạng nội dung của OCI manifest/index tương ứng, giúp phát hiện việc chuyển sang một object khác.

**Không đồng nhất ba khái niệm:**

- **Integrity / identity:** digest giúp xác định chính xác object đã hash.
- **Authenticity / provenance:** signature, publisher identity, builder attestation và trust policy giúp đánh giá ai xuất bản/tạo object.
- **Security posture:** SBOM, CVE, hỗ trợ bản vá, runtime quyền tối thiểu và kiểm thử ứng dụng giúp đánh giá mức rủi ro.

Một image có digest hợp lệ vẫn có thể là image độc hại hoặc chứa thư viện lỗi thời. Pin digest là điều kiện **rất quan trọng nhưng không đủ**.

### 4.3. Ghi tag cùng digest

~~~dockerfile
# MẪU: thay <DIGEST_DA_XAC_MINH> bằng SHA-256 thực lấy từ registry.
FROM registry.example.test/platform/python-runtime:3.12@sha256:<DIGEST_DA_XAC_MINH>
~~~

Tag giúp người review hiểu version dự kiến, digest là đối tượng được yêu cầu pull theo semantics công cụ. Tuy nhiên giữ tag cùng digest **không làm digest tự nâng cấp** khi publisher cập nhật tag. Tổ chức cần quy trình đề xuất digest mới theo lịch hoặc cảnh báo CVE.

### 4.4. Pin một lần và bỏ quên là phản tác dụng

Chốt một digest trong nhiều tháng giúp tránh thay đổi bất ngờ, nhưng base image đó không tự được vá khi xuất hiện CVE mới. Cách an toàn là:

1. Theo dõi advisory và release của nhánh OS/runtime còn hỗ trợ.
2. Đề xuất digest mới kèm diff về thành phần, tag, platform, publisher, signature và provenance.
3. Scan/triage CVE trên digest mới, xác nhận license và các điều kiện bắt buộc.
4. Build + test ứng dụng với digest mới.
5. Triển khai canary/rollout theo policy và ghi lại final digest.
6. Giữ artifact cũ phục vụ điều tra/rollback có kiểm soát, tránh rollback về image đã bị cấm.

**Pin + quy trình cập nhật** là một cặp kiểm soát. “Không bao giờ thay digest” không phải chính sách vá lỗi hiệu quả.

## 5. OCI image index, image manifest và platform: cùng digest có chạy giống nhau không?

### 5.1. Một tag có thể trỏ tới image index

Registry có thể lưu một **OCI image index** (hoặc Docker manifest list) trỏ tới nhiều **image manifests**, mỗi manifest dành cho nền tảng như `linux/amd64` hoặc `linux/arm64`. Một image manifest lại tham chiếu đến config và layer digests. Việc pull tag đa nền tảng thường giải quyết tham chiếu index rồi chọn child manifest phù hợp node/builder.

~~~mermaid
flowchart TD
    TAG["Repo:3.12"]
    INDEX["OCI index digest: sha256:index..."]
    AMD["linux/amd64 manifest digest"]
    ARM["linux/arm64 manifest digest"]
    CFG1["AMD64 config + layers"]
    CFG2["ARM64 config + layers"]
    TAG --> INDEX
    INDEX --> AMD --> CFG1
    INDEX --> ARM --> CFG2
~~~

Sơ đồ là **cấu trúc khái niệm**, chuỗi `sha256:index...` không phải hash hợp lệ. Index có thể chứa platform entries khác, annotations hoặc các đối tượng phụ thuộc chuẩn/registry, vì vậy cần đọc cấu trúc thật trước khi kết luận.

### 5.2. Index digest và platform digest khác nhau

| Đối tượng | Digest gắn với | Bằng chứng cần trong release |
| --- | --- | --- |
| OCI index/manifest list | Danh sách descriptors, platform và các thông tin của index | Index digest, những platform được phép |
| Platform image manifest | Các descriptors của config và layers cho một platform | Manifest digest của từng platform target |
| Image config | Entrypoint/Cmd, env, history, rootfs metadata và thuộc tính image | Config digest và thông tin runtime được review |
| Layer | Nội dung một lớp filesystem được tham chiếu | Layer digest, nếu cần phân tích nội dung/lịch sử |

Pin **index digest** có thể cố định tập manifest trỏ tới các platform. Trên `amd64` và `arm64`, runtime vẫn chọn **hai child manifests khác nhau**, với package hoặc binary khác nhau. Pin index không đồng nghĩa mọi platform có filesystem giống nhau.

Khi yêu cầu bảo mật khác nhau theo platform, cần thu thập SBOM, scan, provenance và thử nghiệm tương ứng cho **từng target**. Đừng chấp nhận báo cáo scanner chỉ kiểm tra amd64 làm bằng chứng cho arm64.

### 5.3. Không nhầm `BUILDPLATFORM` và `TARGETPLATFORM`

BuildKit hỗ trợ các automatic platform args trong môi trường phù hợp:

- `BUILDPLATFORM`: nền tảng của builder/build node nơi công cụ chạy.
- `TARGETPLATFORM`: nền tảng mà kết quả build hướng tới.
- `TARGETOS`, `TARGETARCH`, `TARGETVARIANT`: các thành phần mục tiêu.

Ví dụ muốn build ứng dụng Go cho arm64 trên builder amd64, **compiler stage** có thể chạy trên build platform, còn **runtime stage** theo target platform. Nếu nhầm hai giá trị, bạn có thể build đúng một binary nhưng copy vào runtime image của kiến trúc khác, hoặc yêu cầu emulation không có sẵn.

### 5.4. Quan sát platform/digest của reference

Trong môi trường có Docker Buildx và quyền truy cập registry, có thể dùng:

~~~sh
# Image reference phải thuộc allowlist thực tế của tổ chức.
docker buildx imagetools inspect \
  registry.example.test/platform/runtime:3.12
~~~

Đầu ra (tùy phiên bản công cụ/registry) giúp xem media type, digest và các manifest platform. Chỉ thao tác trên nguồn được phép; output có thể chứa registry path/annotations nội bộ.

Khi quyết định pin, ghi riêng:

1. Reference ban đầu dùng để tìm update.
2. **Index digest** và thông tin platform nếu image là đa nền tảng.
3. **Manifest digest** được triển khai trên từng platform liên quan.
4. Kết quả signature/provenance/scan gắn với subject nào.
5. Buildx/runtime chọn target platform ra sao.

### 5.5. Một điểm tinh tế của việc verify chữ ký trên index

Một publisher có thể ký index digest, manifest digest hoặc nhiều đối tượng theo quy trình của họ. Kiểm chứng chữ ký **trên index** cho thấy signer đã ký index đó theo chính sách xác minh; các descriptors được index trỏ tới cũng được ràng buộc bởi hash. Tuy nhiên SBOM/provenance đính kèm có thể mô tả chỉ một platform hoặc toàn bộ image family. Vì thế kiểm tra **subject, phạm vi metadata và platform** trước khi cho phép deploy.

Không mặc định signature trên tag, index hay một manifest tự chứng minh tất cả package của mọi kiến trúc đã được scan đầy đủ.

## 6. `ARG` trong `FROM`: linh hoạt nhưng phải kiểm soát đầu vào build

### 6.1. Global ARG có thể thay đổi base image

Dockerfile hỗ trợ khai báo `ARG` trước `FROM` để dùng trong `FROM`. Đây là cách tham số hóa base, hữu ích khi build nhiều phiên bản. Nhưng nếu giá trị `ARG` lấy trực tiếp từ job variable hoặc user input không được kiểm soát, **Dockerfile trong Git không phản ánh đầy đủ image được dùng**.

~~~dockerfile
# MẪU cấu hình, chưa kiểm chứng reference.
ARG BASE_IMAGE=registry.example.test/platform/python-runtime:3.12
FROM ${BASE_IMAGE} AS runtime
WORKDIR /app
COPY app.py /app/app.py
USER 10001:10001
CMD ["python", "/app/app.py"]
~~~

Một lệnh build có thể ghi đè:

~~~sh
# Chỉ minh họa cơ chế override, không phải lệnh CI production.
docker build --build-arg BASE_IMAGE=another-registry.example.test/other/runtime:edge .
~~~

**Vấn đề:** nếu pipeline chỉ review giá trị mặc định nhưng cho phép override tùy ý, một artifact ngoài allowlist có thể đi vào `FROM`. Kiểm soát phải áp cho **giá trị effective của `BASE_IMAGE` sau khi resolve**, không chỉ text trong Dockerfile.

### 6.2. Dùng `ARG` một cách có thể kiểm chứng

Một quy trình tốt:

1. CI định nghĩa danh sách tên registry/repository được phép.
2. Job resolve tag/digest cho từng base reference và target platform.
3. Policy kiểm tra signer, provenance, EOL, SBOM/CVE đối với digest đã resolve.
4. Chỉ những giá trị digest đã được phê duyệt mới được truyền vào build.
5. Build output attestation/log ghi lại giá trị **sau resolve** và materials thực tế.
6. Bước release xác minh final artifact được build từ chính những materials đã duyệt.

Ví dụ **mẫu cấu trúc**:

~~~dockerfile
# CI cấp một digest đã được verify; giá trị mặc định chỉ phục vụ kiểm thử.
ARG APPROVED_BASE
FROM ${APPROVED_BASE} AS runtime
WORKDIR /app
COPY app.py /app/app.py
USER 10001:10001
CMD ["python", "/app/app.py"]
~~~

Dockerfile như trên **không thể build nếu `APPROVED_BASE` trống hoặc sai reference**; CI phải cung cấp giá trị hợp lệ. Đây là điểm thuận lợi để yêu cầu gate, nhưng bản thân tên biến `APPROVED_BASE` **không chứng minh CI đã verify**. Cần policy cưỡng chế và log/attestation.

### 6.3. Scope của `ARG` dễ gây hiểu nhầm

- `ARG` khai báo **trước `FROM`** thuộc global scope để các lệnh `FROM` tham chiếu; để sử dụng giá trị trong `RUN` của một stage, có thể cần khai báo lại `ARG` trong stage.
- `ARG` khai báo trong một stage có scope khác, với cơ chế thừa kế theo quan hệ stage được builder hỗ trợ.
- Các automatic platform args như `BUILDPLATFORM`/`TARGETPLATFORM` được builder cung cấp trong global scope khi hỗ trợ, nhưng để dùng `TARGETOS` hoặc `TARGETARCH` trong `RUN`, thường cần khai báo `ARG TARGETOS TARGETARCH` tại stage.
- Build args có thể xuất hiện trong metadata/history/provenance tùy cách sử dụng. **Không truyền secret qua `ARG`**; không nên xem tên arg là bảo vệ bí mật.

### 6.4. Ví dụ multi-platform với stage builder và runtime

Mẫu Go sau minh họa phân biệt build và target platform. **Các digests là placeholder**, cần thay bằng object được verify cho kiến trúc tương ứng; phần builder có thể dùng một artifact/index đa kiến trúc.

~~~dockerfile
# CI phải thay digest bằng giá trị thật, bảo đảm builder và runtime hợp lệ.
ARG GO_BUILDER=registry.example.test/approved/go-builder@sha256:<BUILDER_DIGEST>
ARG RUNTIME=registry.example.test/approved/static-runtime@sha256:<RUNTIME_DIGEST>

FROM --platform=$BUILDPLATFORM ${GO_BUILDER} AS build
ARG TARGETOS
ARG TARGETARCH
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=${TARGETOS} GOARCH=${TARGETARCH} \
    go build -trimpath -o /out/server ./cmd/server

# Nếu bỏ --platform, stage final thường kế thừa target platform của build.
FROM ${RUNTIME} AS final
WORKDIR /app
COPY --from=build --chown=10001:10001 /out/server /app/server
USER 10001:10001
ENTRYPOINT ["/app/server"]
~~~

**Không chạy nguyên trạng**: tất cả registry/digest là giả định, `go.mod`, source và binary phải tồn tại. Với `CGO_ENABLED=0` cần test DNS, chứng chỉ TLS, timezone và chức năng thực tế; một số ứng dụng Go không thể tắt CGO một cách đơn giản. Nếu `RUNTIME_DIGEST` là manifest chỉ cho amd64 mà target là arm64, build/pull có thể thất bại hoặc platform không phù hợp. Với index đa platform, phải bảo đảm **đã verify mọi target manifest**.

### 6.5. Build args không nên quyết định trust policy

Tránh những quy trình kiểu:

~~~text
IF CI_BUILD_ARG_TRUSTED=true:
  skip image verification
~~~

Đó là đặt quyết định security gate vào một input mà job có thể chỉnh. Policy nên nằm ở **pipeline step hoặc service đáng tin**, nhận artifacts làm subject và có quyền thực thi riêng, không để script từ pull request tự đánh dấu PASS. Các secrets ký/push/deploy cũng không được trao cho build của mã không tin cậy chỉ vì nó có `FROM` được pin.

## 7. Multi-stage build: mỗi `FROM` tạo thêm đầu vào tin cậy

### 7.1. Runtime image nhỏ vẫn có thể chứa output từ builder không đáng tin

Multi-stage build tách toolchain với runtime:

~~~dockerfile
# MINH HỌA: hai base khác nhau đều cần resolve/verify/pin.
FROM registry.example.test/approved/go-builder@sha256:<BUILDER_DIGEST> AS build
WORKDIR /src
COPY . .
RUN go build -o /out/server ./cmd/server

FROM registry.example.test/approved/runtime@sha256:<RUNTIME_DIGEST> AS final
COPY --from=build /out/server /app/server
USER 10001:10001
ENTRYPOINT ["/app/server"]
~~~

Vì compiler, script và dependency trong builder stage có thể ảnh hưởng nội dung `/out/server`, **builder base là supply-chain input quan trọng ngang với runtime base**. Việc không copy toàn bộ toolchain vào final stage **không loại bỏ** khả năng builder bị thay đổi/chèn logic vào artifact.

### 7.2. Quy tắc kiểm kê tất cả nguồn image

Trong một Dockerfile có nhiều stage, hãy lập danh sách:

| Dòng | Nguồn | Có cần verify/pin? | Vì sao? |
| --- | --- | --- | --- |
| `FROM registry/.../builder ... AS build` | External image | **Có** | Compiler/toolchain có thể tác động output |
| `FROM registry/.../runtime ... AS final` | External image | **Có** | Filesystem/runtime được kế thừa |
| `FROM build AS tools` | Stage đã đặt tên | Xem nguồn và đầu vào stage `build` | Không phát sinh external base mới, nhưng phụ thuộc builder |
| `COPY --from=build ...` | Stage nội bộ | Xem đường provenance của stage | Binary hoặc file được copy có thể bị ảnh hưởng bởi stage |
| `COPY --from=registry/.../assets ...` | Image bên ngoài làm nguồn copy | **Có** | Dữ liệu/binary được đưa từ artifact riêng |
| `FROM scratch` | Nền trống | Không có upstream digest cho `scratch` | Cần kiểm tra nguồn file/binary được copy vào |

Đừng chỉ tìm chuỗi `FROM` rồi kết luận mọi image input đã kiểm soát. `COPY --from=<external-image>` cũng có thể pull một image khác để lấy artifact; tùy cú pháp, named contexts hoặc các tính năng builder có thể thêm input nguồn khác. Cần phân tích **dependency graph build thật**.

### 7.3. Tên stage rõ ràng giúp ngăn nhầm lẫn

~~~dockerfile
# Tên stage là build-tools, không trùng các tên image phổ biến.
FROM registry.example.test/approved/toolchain@sha256:<BUILD_DIGEST> AS build-tools
# ... thực hiện build ...

FROM registry.example.test/approved/runtime@sha256:<RUN_DIGEST> AS runtime
COPY --from=build-tools /out/app /app/app
~~~

Nếu đánh sai tên stage trong `COPY --from`, một số công cụ có thể thử coi chuỗi là reference image bên ngoài thay vì stage dự kiến. Với policy cần chặt chẽ, lint và kiểm tra graph đầu vào trước khi build, dùng tên stage rõ, pin external copy sources và không để sai tên dẫn tới pull image không được phép.

### 7.4. Build stage không copy sang final vẫn là yếu tố an toàn

Một stage phục vụ kiểm thử hoặc generate code có thể không xuất hiện như layer trong image cuối, nhưng nội dung của nó có thể ảnh hưởng build pipeline, test results, generated artifacts hoặc secrets. Không thể khẳng định stage đó không liên quan rủi ro chỉ vì nó không có trong final filesystem.

Tương tự, `--target final` có thể khiến một số stage không được build tùy dependency graph và builder. Cần ghi build target và builder thực tế, thay vì giả định mọi stage trong Dockerfile luôn chạy như nhau.

## 8. Ngoài `FROM`: những đầu vào làm mất tính tái lập

### 8.1. Remote downloads trong `RUN`

Đây là ví dụ **không nên dùng trong release nếu thiếu kiểm soát**:

~~~dockerfile
# ANTI-PATTERN: URL có thể đổi nội dung, script được thực thi ngay.
RUN curl -fsSL https://downloads.example.test/install.sh | sh
~~~

Rủi ro:

- Script ở URL thay đổi nhưng Dockerfile không đổi.
- Source/host bị thay, redirect hoặc credential repository bị chiếm.
- Không có hash/signature/provenance của script đã chạy.
- Script có thể tải phụ thuộc mới, ghi file vào layer và tiếp cận build secrets/network.

Cách tốt hơn là dùng **package nguồn được cho phép, version cụ thể và kiểm tra hash/chữ ký phù hợp**, có audit. Nếu cần download trực tiếp, lưu SHA-256 kỳ vọng trong cấu hình được review, xác minh file trước khi chạy và kiểm soát endpoint/TLS/redirect; hash chỉ xác nhận nội dung, vẫn cần biết **ai phát hành** nội dung đó. Không dùng lệnh tải script từ nguồn không tin cậy chỉ để làm ví dụ thực hành.

### 8.2. Package manager và mutable repository

~~~dockerfile
# Ví dụ khái niệm; package version không được pin, repository thay theo thời gian.
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*
~~~

Dù base pin digest, `apt-get update` có thể tải metadata hiện tại từ repository và `install` chọn version mới tại thời điểm build. Để kiểm soát:

- Dùng repository được phép, xác thực package metadata/signatures.
- Chọn package version/constraints phù hợp hoặc repository snapshot nếu tổ chức yêu cầu tái lập mạnh.
- Ghi **snapshot identifier, dependency versions và build environment**.
- Có quy trình update snapshot/version để nhận bản vá; snapshot cũ không tự an toàn.
- Kiểm soát mạng và đảm bảo package được kiểm tra theo chính sách.

Pin tất cả version thủ công có thể khó vận hành và không tự xử lý transitive dependencies. Tùy hệ sinh thái, lockfile/snapshot/repository mirror và provenance build giúp có bằng chứng đầy đủ hơn.

### 8.3. Language dependencies cũng phải khóa

| Hệ sinh thái | Cơ chế thường gặp | Cần kiểm tra thêm |
| --- | --- | --- |
| Python | Lockfile/constraints, wheel hashes theo quy trình hỗ trợ | Index nguồn, wheel platform/ABI, transitive deps, hashes |
| Node.js | `package-lock.json` hoặc lockfile package manager, chế độ cài từ lock | Registry URL, integrity hashes, postinstall scripts |
| Go | `go.mod`/`go.sum`, checksum database hoặc proxy được tin | Module path/version, replace directives, private modules |
| Java/Maven/Gradle | Dependency lock/verification, repository pin và plugin versions | Artifacts, plugins, repository policies, transitive dependencies |
| .NET | Packages lock file và restore locked mode khi áp dụng | NuGet sources, transitive packages, runtime ID |
| OS packages | Version constraints/snapshot và signed repository | Backport, index thời điểm, support/EOL |

Chỉ dùng bản base digest không đủ nếu pipeline cho phép các package bên ngoài thay đổi ở mỗi `RUN`.

### 8.4. Build context và `.dockerignore`

Các file được `COPY` hoặc `ADD` vào image đến từ build context hoặc nguồn được khai báo. Nếu context chứa `.env`, private key, token, source nội bộ, file test và build output không cần, chúng có thể vô tình đi vào image/layer. `.dockerignore` giúp giới hạn nội dung context gửi cho builder, nhưng **cần review đúng file và semantics của công cụ**, không coi ignore là phương án quản lý secret hoàn chỉnh.

Đặc biệt:

- Không đưa secret vào image bằng `COPY` rồi xóa ở layer sau; layer cũ có thể vẫn chứa dữ liệu.
- Không truyền secret qua `ARG`/`ENV` vì metadata/history/provenance/log có thể lộ tùy cách sử dụng.
- Sử dụng secret mount của BuildKit hoặc cơ chế build được phê duyệt; không ghi nội dung secret vào filesystem output.
- Tách quyền pull base, build, push final image và ký phát hành; tránh đưa signing key vào build step chạy mã chưa tin cậy.

### 8.5. Hash, signature và lockfile kiểm soát các câu hỏi khác nhau

| Bằng chứng | Trả lời | Chưa trả lời |
| --- | --- | --- |
| SHA-256 của file/OCI manifest | Byte nội dung có đúng bản kỳ vọng không? | Ai xuất bản và có độc hại không? |
| Chữ ký của publisher được tin | Subject được ký bởi đúng danh tính/khóa theo policy không? | Mã có lỗ hổng hoặc logic không an toàn không? |
| Provenance/attestation | Builder/source/materials nào được khai báo, liên kết artifact ra sao? | Build có hoàn toàn tái lập và không bị compromise không? |
| Lockfile | Versions/hashes của nhiều dependency có được ghi cố định không? | Registry nguồn còn đáng tin, script package có an toàn không? |
| SBOM và scan | Thành phần/lỗ hổng nào được nhận diện trong phạm vi công cụ? | Mọi bug, mọi package ẩn hoặc mọi đường khai thác đã được tìm thấy không? |

Một bản build “có thể kiểm chứng” cần kết hợp những bằng chứng thích hợp theo rủi ro, không chỉ một file SHA.

## 9. Xác minh nguồn `FROM`: publisher, chữ ký, provenance, SBOM và CVE

### 9.1. Bốn câu hỏi phải trả lời cho mỗi external base

Sau khi resolve một tham chiếu trong `FROM` thành digest, cần tách những kiểm chứng:

1. **Nguồn nào?** Registry/repository và publisher identity có thuộc danh sách cho phép không?
2. **Artifact nào?** Digest có khớp manifest hoặc index dùng trong build và platform mục tiêu không?
3. **Ai tạo/ký?** Signature/provenance có xác nhận đúng signer, builder, source, workflow, subject digest theo trust policy không?
4. **Rủi ro nội dung?** OS/runtime còn hỗ trợ không; SBOM, scan, license, khả năng chạy non-root và tính tương thích đã được đánh giá chưa?

Một bước verify “thành công” chỉ trả lời những điều được policy cấu hình để kiểm tra. Nếu policy chấp nhận mọi signer từ một issuer lớn thay vì đúng identity/workflow của publisher, chữ ký hợp lệ của bên khác cũng có thể qua gate.

### 9.2. Danh tính publisher khác với tên repository

Những dấu hiệu như nhãn `official`/`verified publisher` trên một registry có thể hỗ trợ đánh giá, nhưng phạm vi nhãn phụ thuộc chương trình của registry. Cần xác minh:

- Publisher được chỉ ra bởi tài liệu upstream đáng tin và quyền sở hữu repository thực.
- Đường registry/repository **đầy đủ**, không chỉ tên image cuối.
- Quyền push, đổi tag, chuyển sở hữu repository và retention.
- Lịch phát hành, advisories, kênh báo cáo lỗ hổng và EOL của tag/runtime.
- Có cách xác nhận artifact bị thu hồi hoặc key signing bị lộ không?

Image có nhãn chính thức vẫn có thể chứa CVE hoặc tag đã EOL. Registry private cũng không tự biến image bên trong thành đáng tin.

### 9.3. Chữ ký image bảo đảm điều gì?

Một cơ chế ký artifact OCI (chẳng hạn công cụ trong hệ sinh thái Sigstore/cosign) có thể ràng buộc chữ ký với subject digest. Khi xác minh:

| Nội dung | Yêu cầu |
| --- | --- |
| Subject | Chữ ký gắn đúng digest của artifact được duyệt |
| Identity | Signer key/certificate/identity là của publisher hoặc CI được phép |
| Trust root | Khóa/certificate chain/OIDC issuer hoặc cơ chế phù hợp được cấu hình có chủ đích |
| Scope | Đúng registry, repository, workflow, environment hoặc release stream theo policy |
| Tình trạng | Có quy trình rotate/revoke khi key/identity mất tin cậy |

Ví dụ câu lệnh **chỉ là khung cấu trúc**, không thể chạy với các placeholder:

~~~sh
cosign verify \
  --certificate-identity="https://example.test/publisher/repo/.github/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer="https://token.actions.githubusercontent.com" \
  "registry.example.test/approved/runtime@sha256:<DIGEST_DA_XAC_MINH>"
~~~

Chỉ dùng lựa chọn certificate identity/OIDC issuer này **khi publisher thật dùng cơ chế tương ứng**; nếu họ ký bằng khóa riêng, cần trust root và tùy chọn xác minh phù hợp. Không bịa issuer/identity, không chấp nhận policy wildcard quá rộng và không nhầm chữ ký có hiệu lực với kết luận image không có lỗ hổng.

### 9.4. Build provenance và chuỗi materials

Provenance/attestation có thể mô tả:

- **Subject:** artifact digest được tạo.
- **Builder identity:** hệ thống và workflow thực hiện build.
- **Source:** repository, commit, ref được đưa vào build.
- **Materials:** base image, toolchain, dependencies hoặc các input theo phạm vi dữ liệu được thu thập.
- **Build invocation:** tham số, target platform và môi trường theo schema/tính năng được hỗ trợ.

Các định dạng/phương pháp như SLSA/in-toto có thể giúp chuẩn hóa chứng cứ. Tuy nhiên **attestation là tuyên bố có nguồn**, không phải phép màu chứng minh mọi byte đã được tạo trong một môi trường tuyệt đối an toàn. Cần xác minh signer/builder đáng tin, subject digest, source và phần thông tin materials có đủ cho mục tiêu chính sách.

Ví dụ với final image, câu hỏi là: *“Build này thực sự đã dùng base digest nào?”* Nếu attestation không ghi materials cần thiết, phải bổ sung cơ chế ghi/kiểm chứng từ builder hoặc pipeline đáng tin, không tự suy ra chỉ từ Dockerfile text.

### 9.5. SBOM và CVE cũng phải ràng buộc đúng artifact

SBOM ở định dạng như SPDX/CycloneDX có thể liệt kê thành phần theo phạm vi công cụ. Đối với `FROM`, nên có SBOM của base artifact và final image (khi policy yêu cầu) và kết quả scan liên kết **đúng digest/platform**.

| Chứng cứ | Câu hỏi cần trả lời |
| --- | --- |
| Base SBOM | Base đang dùng chứa package/library nào, metadata đáng tin đến đâu? |
| Final SBOM | Có thêm package/runtime dependency sau `RUN`, `COPY` và cài ngôn ngữ không? |
| CVE scan | Các package nào được nhận diện có advisory và mức độ ảnh hưởng nào? |
| Vendor advisory | Distro/runtime có backport fix dù version upstream trông cũ không? |
| VEX/triage | Có bằng chứng package không bị ảnh hưởng trong ngữ cảnh artifact không? |
| CVE remediation | Có fix, deadline, owner hoặc ngoại lệ được phê duyệt không? |

**Số CVE thấp không tự động là image đáng tin:** có thể scanner không nhận diện được OS package hoặc binary, thiếu advisory cập nhật hay platform khác chưa được quét. Ngược lại một CVE được báo có thể đã có backport fix trong distro; phải xem advisory của vendor và trạng thái package.

### 9.6. Scan thay đổi theo thời gian dù digest không đổi

Digest xác định nội dung, nhưng cơ sở dữ liệu CVE/advisory thay đổi hàng ngày. Một artifact đã quét tháng trước có thể xuất hiện CVE mới hôm nay. Do đó cần:

- Ghi scanner/tool version và thời điểm dữ liệu vulnerability được cập nhật.
- Re-scan artifact được lưu trữ và đang deploy theo policy.
- Theo dõi release và thông báo bản vá từ upstream publisher.
- Thực hiện pull request cập nhật digest khi có bản vá phù hợp.
- Không coi scan PASS cũ là giấy phép vĩnh viễn.

## 10. CI gate: resolve → verify → build đúng digest → attest → deploy

### 10.1. Kiến trúc luồng phát hành

~~~mermaid
flowchart TD
    SRC["Source code + Dockerfile"]
    PARSE["Parse mọi FROM, ARG, external COPY"]
    RESOLVE["Resolve image references + platform"]
    VERIFY["Allowlist, signature, provenance"]
    SCAN["SBOM, CVE, EOL, compatibility"]
    PASS{"Tất cả mandatory gates PASS?"}
    BLOCK["Block + issue/exception có owner"]
    LOCK["Pin digests đã duyệt trong build"]
    BUILD["Build trong builder được kiểm soát"]
    MATERIAL["Đối chiếu actual materials, source, target platform"]
    FINAL["Scan, attest, sign final image digest"]
    ADMIT["Admission/registry policy"]
    RUN["Runtime inventory + monitoring"]
    SRC --> PARSE --> RESOLVE --> VERIFY --> SCAN --> PASS
    PASS -->|Không| BLOCK
    PASS -->|Có| LOCK --> BUILD --> MATERIAL --> FINAL --> ADMIT --> RUN
~~~

**Phải xác định nguồn tin cậy của kết quả gate:** một script từ pull request không tin cậy có thể in “PASSED” mà không kiểm tra gì. Policy verification nên do job/service được bảo vệ thực thi, không cho người sửa source tự bỏ qua. Signing identity và registry release credential phải được tách khỏi job không tin cậy.

### 10.2. Mandatory gates có thể kiểm toán

| Gate | Tiêu chí PASS | Không đạt thì xử lý |
| --- | --- | --- |
| Repository | Registry + namespace thuộc allowlist; owner rõ | Chặn hoặc yêu cầu review nguồn mới |
| Digest | Reference resolve được thành digest và platform rõ ràng | Chặn không dùng tag mutable trực tiếp |
| Publisher trust | Signature/identity hợp lệ theo policy khi yêu cầu | Chặn, kiểm tra đúng trust root/identity |
| Build provenance | Builder/source/subject theo yêu cầu được xác minh | Chặn hoặc ngoại lệ có thời hạn |
| SBOM/scan | Bằng chứng đúng digest/platform; CVE được triage | Chặn mức không chấp nhận hoặc tạo ngoại lệ theo policy |
| Lifecycle | Base OS/runtime còn kênh hỗ trợ | Nâng base hoặc chọn nguồn khác |
| License/policy | License/tuân thủ không vi phạm | Chặn phát hành |
| Builder/runtime | Mọi external image của graph được kiểm tra | Chặn khi còn stage ngoại lệ chưa duyệt |
| Actual materials | Input builder thực sự dùng khớp approved digests | Chặn release, điều tra resolver/cache |
| Final artifact | Final digest được scan/sign/attest, provenance ràng buộc source | Không promote/deploy |

Một gate thiếu bằng chứng phải mang trạng thái **CHƯA XÁC MINH**, không tự đặt PASS. Đối với ngoại lệ cần nêu lý do, tài sản chịu rủi ro, người phê duyệt, thời hạn và biện pháp bù; tránh ngoại lệ vô hạn hoặc áp chung toàn registry.

### 10.3. Pseudocode của cơ chế kiểm chứng

Đây là **thuật toán khái niệm**, không phải API có sẵn trong một công cụ:

~~~text
INPUT: reviewed Dockerfile, effective build args, target platforms, trusted policy

sources = parse_external_image_sources(Dockerfile, build_args)
sources += parse_external_copy_and_named_context_sources(...)

for source in sources:
    resolved = registry.resolve(source, target_platforms)
    require approved_registry_and_repository(resolved)
    require resolved.digest is valid
    require platform_coverage_matches_targets(resolved)
    verify_signer_identity_and_subject(resolved, trusted_policy)
    verify_provenance_builder_source_subject(resolved, trusted_policy)
    verify_sbom_scan_eol_license_according_to_policy(resolved)
    record approved digest, platform, evidence id and source role

build = trusted_builder.build(
    Dockerfile,
    resolved_and_approved_image_references,
    reviewed_source_commit,
    locked_dependencies,
    approved_build_environment
)

require build.actual_materials match approved_materials
require build.source_commit and target_platform match request

final_digest = build.final_artifact_digest
scan_final_image(final_digest)
generate_or_verify_final_sbom_and_attestation(final_digest)
sign_final_artifact_with_trusted_release_identity(final_digest)
publish_and_deploy_only_approved_digest(final_digest)
~~~

Trong thực tế phải xử lý cả tên stage, automatic platform args, Dockerfile frontend, registry redirects, build context, cache, remote downloads và policies của CI/builder. Không dùng parser text đơn giản chỉ tìm `FROM` để quyết định PASS nếu nó không hiểu đúng Dockerfile syntax và external inputs.

### 10.4. Giảm khoảng trống giữa kiểm tra và sử dụng (TOCTOU)

**Time of check vs time of use** là rủi ro khi một job verify `repo:tag` nhưng job build lại pull `repo:tag` ở thời điểm khác. Giải pháp là:

1. Resolve tag → digest trong bước tin cậy.
2. Verify/scan đúng digest và platform đó.
3. Pass **digest reference** vào Dockerfile/build thay vì tag đã kiểm tra.
4. Sau build, đối chiếu thực tế materials/provenance với approval record.
5. Nếu mismatch, không ký/promote final image.

Chỉ bảo đảm tag “immutable” tại registry là một kiểm soát bổ sung, không nên thay việc ghi digest vào release metadata. Mỗi image trong graph cũng cần qua cùng quy trình, gồm builder image và external `COPY --from`.

### 10.5. Ví dụ về tính cưỡng chế của policy

Không đủ:

~~~text
CI output: "Image was scanned: python:3.12"
Dockerfile later: "FROM python:3.12"
release: approved
~~~

Có thể kiểm toán hơn:

~~~text
Approved source: registry.example.test/approved/python-runtime
Resolved index digest: sha256:<64_HEX_GIA_DINH>
Target platform: linux/amd64
Platform manifest digest: sha256:<64_HEX_GIA_DINH_KHAC>
Signer policy: verified under trusted identity rule
SBOM/scan: stored as evidence bound to digest and date
Builder materials: matched approved reference
Final artifact: sha256:<FINAL_DIGEST_DA_XAC_MINH>
Release/admission: final digest and attestation verified
~~~

Các chuỗi hash là placeholder và **không được dùng như kết quả kiểm tra thật**. Hệ thống CI cần lưu evidence ID, identity và timestamp, bảo vệ logs khỏi lộ repository tokens hoặc thông tin nhạy cảm.

### 10.6. Đừng chỉ ký final image rồi coi đã giải quyết nguồn `FROM`

Chữ ký final image của CI chứng minh CI (hoặc signer tương ứng) ký một output; nó **không tự chứng minh** CI đã chọn base an toàn. Nếu CI ký bất cứ image nào nó build, kể cả từ nguồn không cho phép, chính sách ký sẽ xác nhận sai một quy trình không an toàn.

Vì thế cần policy riêng cho:

- **Input trust:** đúng base/external image sources, digests, signer/provenance.
- **Build trust:** đúng source commit, builder identity, dependency locks, CI permissions.
- **Output trust:** final image digest, SBOM/scan, provenance, signing identity.
- **Deployment trust:** admission kiểm tra đúng final digest, không chỉ tag hoặc chữ ký bất kỳ.

## 11. Review Dockerfile: lint kiểm tra được gì và bỏ sót gì?

Static lint hữu ích để phát hiện lỗi trước build, nhưng không nên thay thế **kiểm chứng artifact sau khi resolve**. Chẳng hạn, linter có thể phát hiện `FROM` thiếu tag/digest, biến `ARG` chưa khai báo hoặc Dockerfile dùng cấu hình rõ ràng rủi ro. Nó thường không thể tự kết luận signer/provenance của registry, nội dung của tag hoặc phiên bản package vừa được tải.

### 11.1. Các nhóm quy tắc nên có

| Nhóm kiểm tra | Ví dụ phát hiện | Cần bổ sung |
| --- | --- | --- |
| Cú pháp `FROM` | Reference rỗng/sai, stage name không phù hợp | Kiểm tra resolve thực tế |
| Nguồn registry | Image từ domain/repository ngoài allowlist | Xác thực owner/publisher |
| Digest pinning | External reference chỉ dùng tag | Chọn đúng digest, index/platform |
| Global `ARG` | `FROM` lấy giá trị có thể override không bị hạn chế | Kiểm tra effective args do CI truyền |
| Multi-stage | Builder/runtime stages hoặc external `COPY --from` chưa pin | Kiểm chứng toàn bộ graph |
| Platform | Hard-coded platform trái chính sách, target mismatch | Test trên target node, scan từng manifest |
| Secret hygiene | Secret trong `ARG`/`ENV`, `COPY` nhạy cảm | Quản lý secret mount và review build context |
| Mutable network input | `RUN curl`, package install không version/snapshot | Hash/signature/lockfile hoặc repository policy |
| Runtime mặc định | `USER root`, file writable, shell không cần | Test non-root, rootfs read-only và Pod security |
| Toolchain | Dockerfile frontend/builder không được kiểm soát | Kiểm tra builder identity/version/provenance |

### 11.2. Các công cụ kiểm tra phổ biến

Một hệ thống có thể dùng Docker Build checks, Hadolint, Trivy config, OPA/Rego, Conftest hoặc policy engine nội bộ, tùy phiên bản và môi trường. Không nên giả định mọi rule có sẵn hoặc giống nhau. Ví dụ, một số phiên bản BuildKit/Buildx hỗ trợ kiểm tra Dockerfile mà không thực hiện toàn bộ build:

~~~sh
# Chạy trong repo/lab được phép; có thể cần frontend/build setup tương thích.
docker buildx build --check .
~~~

Mục tiêu là phát hiện vấn đề cú pháp/chất lượng trong Dockerfile. **Không thể coi lệnh PASS là đã verify signature hoặc CVE của base.** Công cụ có thể truy cập nguồn từ xa tùy cách kiểm tra/config, nên tuân thủ egress/credential policy.

### 11.3. Vì sao grep `FROM` không đủ?

Dockerfile có thể có:

- `ARG` được truyền từ CI và thay mọi reference.
- `FROM` dùng tên của stage trước.
- `COPY --from` dùng image ngoài, không có dòng `FROM` bổ sung.
- Named contexts, Dockerfile frontend hoặc lệnh build lựa chọn target cụ thể.
- Platform args làm thay đổi artifact được chọn.
- Line continuation, directive, comments và cú pháp mới của frontend.

Một pipeline dùng `grep '^FROM ' Dockerfile` có thể bỏ sót dấu cách, chữ thường, biến và external image references. Kiểm soát tin cậy cần **Dockerfile parser phù hợp builder** hoặc metadata đầu vào do builder đáng tin cung cấp, cùng đối chiếu artifact sau build.

### 11.4. Review lệnh build, không chỉ Dockerfile

Lệnh CI còn có thể thay đổi:

| Tham số/chức năng | Tại sao liên quan? |
| --- | --- |
| `--build-arg` | Có thể override base image hoặc version phụ thuộc |
| `--platform` | Chọn image manifest, toolchain và artifact output khác |
| `--target` | Quyết định stage nào được xây dựng và xuất ra |
| `--build-context` hoặc named context tương đương | Có thể thêm input từ image/repository ngoài |
| `--secret`/`--ssh` | Cấp danh tính/secret cho build; phải quản lý trust boundary |
| `--no-cache` và cache sources | Thay trạng thái tái sử dụng kết quả các bước |
| `--pull` khi phù hợp | Có thể yêu cầu kiểm tra/pull base mới theo reference; không thay digest pin |
| Remote builder | Builder khác machine/credential/network so với CI runner |
| Provenance/SBOM attestation | Có thể bổ sung chứng cứ, nhưng nội dung và chủ thể ký phải được xác minh |

Nếu CI có quyền sửa `BASE_IMAGE` mà security gate chỉ xem Dockerfile đã commit, **đó là kiểm soát chỉ trên giấy**. Review phải bao gồm template build, workflow permissions và output thực tế.

## 12. “Tái lập build” có nhiều cấp độ — đừng hứa quá mức

### 12.1. Ba mục tiêu cần phân biệt

| Mục tiêu | Câu hỏi | Ví dụ bằng chứng |
| --- | --- | --- |
| **Cố định artifact đầu vào** | Những digests, versions và source nào được sử dụng? | Base/reference lock, dependency hashes, build materials |
| **Có thể kiểm chứng quy trình** | Builder/CI nào, source commit và build args nào tạo output? | Signed provenance/attestation và CI audit |
| **Tái lập bit-for-bit** | Lặp lại với input/environment tương đương có tạo đúng byte/digest final không? | Independent rebuild và đối chiếu output |

Pin `FROM` digest chủ yếu hỗ trợ mục tiêu đầu tiên. Nếu package manager dùng repository mutable, build ghi timestamp/random IDs, compiler/toolchain khác phiên bản hoặc compression không ổn định, final image digest vẫn có thể khác giữa hai lần build. Vì vậy **digest pinning không tự làm build reproducible bit-for-bit**.

### 12.2. Các biến làm output thay đổi

- **Timestamps:** file trong context, archive, generated code, image metadata, thời gian build.
- **Ordering:** sắp xếp file, filesystem metadata, hash map iteration, thứ tự input.
- **Toolchain:** compiler, linker, package manager, Dockerfile frontend, BuildKit version.
- **Platform:** architecture/OS/variant, C compiler ABI hoặc CPU target.
- **Network:** remote URL và package metadata thay đổi theo thời điểm.
- **Cache:** một số cache chứa output từ môi trường khác, có thể bị nhiễm độc nếu thiếu trust/isolation.
- **Environment:** locale, timezone, umask, build args, source epoch, permission bits.
- **Compression:** image layer encoding hoặc cách exporter tạo manifest/layer có thể khác khi thay toolchain.

Những yếu tố này không nhất thiết đều là lỗ hổng bảo mật, nhưng làm yếu khả năng đối chiếu “đã kiểm tra những byte nào”.

### 12.3. Giảm nguồn biến động có kiểm soát

Khi yêu cầu tái lập cao:

1. Pin base manifests/index và platform, pin builder/toolchain theo policy.
2. Ghi dependency locks, package versions và repository snapshots khi phù hợp.
3. Kiểm soát dữ liệu source commit, các file vào context, generated files và timestamps.
4. Định nghĩa những biến môi trường ảnh hưởng output, tránh dựa vào trạng thái máy developer.
5. Dùng builder/CI được phân quyền và kiểm toán, tránh cache từ principal không tin cậy.
6. Có independent rebuild hoặc comparison test theo mức cần thiết.
7. Lưu provenance để giải thích input khi digest output khác.

Một số công cụ build hỗ trợ các cơ chế như `SOURCE_DATE_EPOCH` để giúp xử lý thời gian trong điều kiện tương thích; **chúng không tự loại bỏ mọi nguồn nondeterminism**. Cần test thực tế và kiểm tra artifact cuối.

### 12.4. Tái lập và cập nhật bảo mật không đối nghịch

Giữ mọi dependency cố định mãi có thể tái lập output cũ nhưng duy trì CVE. Phương án cân bằng:

- **Mỗi release** dùng một tập input bất biến có thể kiểm chứng.
- **Giữa các release** có quy trình nâng digest, dependency lock và toolchain.
- Mỗi thay đổi chạy lại trust verification, tests và SBOM/CVE triage.
- Lưu lịch sử release để biết artifact nào đang chạy và khả năng rollback theo policy.

Tái lập là một năng lực **giải thích và xác minh thay đổi**, không phải lý do trì hoãn bản vá.

## 13. Ví dụ Dockerfile: từ anti-pattern đến thiết kế kiểm chứng được

### 13.1. Dockerfile có nhiều đầu vào không cố định

Đây là ví dụ **để review, không khuyến nghị chạy**:

~~~dockerfile
# ANTI-PATTERN — không dùng cho release.
FROM golang:latest AS builder
WORKDIR /src
COPY . .
RUN go mod download
RUN curl -fsSL https://downloads.example.test/setup.sh | sh
RUN go build -o /out/app ./cmd/app

FROM alpine:latest
COPY --from=builder /out/app /app
CMD ["/app"]
~~~

Các lỗ hổng về tính kiểm chứng:

1. `golang:latest` và `alpine:latest` không chỉ rõ publisher registry path cũng như digest.
2. Hai tag có thể thay đổi độc lập giữa các lần build.
3. Builder và runtime có thể khác platform/ABI; binary Go có thể vẫn cần libc nếu CGO bật.
4. Remote script thay đổi không có hash/signature, chạy trong build.
5. `COPY . .` có thể mang file không cần hoặc secret trong context.
6. Không có bằng chứng rằng dependencies đã khóa/versioned theo chính sách.
7. Chưa biết danh tính user chạy final container; có thể là root tùy base.
8. Không có nguồn provenance/SBOM/scan và evidence kiểm soát release.

### 13.2. Mẫu Dockerfile có input explicit

Ví dụ dưới dùng **hai base references** được CI cung cấp sau khi resolve/verify/pin, tách compiler với runtime và chạy non-root. **Không runnable cho tới khi có digests thật**:

~~~dockerfile
# CI policy phải cung cấp hai image references đầy đủ theo digest.
ARG BUILDER_BASE
ARG RUNTIME_BASE

FROM --platform=$BUILDPLATFORM ${BUILDER_BASE} AS build
ARG TARGETOS
ARG TARGETARCH
WORKDIR /src

# Chỉ copy dependency metadata trước để hỗ trợ cache theo nhu cầu.
COPY go.mod go.sum ./
RUN go mod download

# Build context phải đã được giới hạn và review.
COPY . .
RUN CGO_ENABLED=0 GOOS=${TARGETOS} GOARCH=${TARGETARCH} \
    go build -trimpath -o /out/app ./cmd/app

FROM ${RUNTIME_BASE} AS runtime
WORKDIR /app
COPY --from=build --chown=10001:10001 /out/app /app/app
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["/app/app"]
~~~

Các điều kiện đi kèm:

- CI chọn nguồn, digest và platform của **builder + runtime**, verify cả hai.
- `go.mod`/`go.sum` và repository module được quản lý; nếu có `replace` hoặc private module phải kiểm tra nguồn.
- `CGO_ENABLED=0` chỉ phù hợp một số ứng dụng. Phải thử native dependencies, DNS, CA và OS behavior.
- Runtime base cần có file/CA/timezone/app config theo nhu cầu; không nên tắt xác minh TLS để bù thiếu file.
- File `/app/app` thực thi được theo quyền của UID 10001; image/Pod hoạt động với rootfs read-only và volume tối thiểu.
- Không copy private key, token hoặc build cache vào runtime stage.
- Build materials thực phải khớp hai digest được phê duyệt; final image được scan/attest/sign riêng.

### 13.3. Dòng `FROM` rõ ràng hơn trong Dockerfile đã promote

Khi team chọn lưu digests trực tiếp vào Git thay vì inject qua build args, một bản đã review có thể trông như:

~~~dockerfile
# KHUNG: thay placeholder sau khi verify artifact thực.
FROM registry.example.test/approved/go-builder:1.24@sha256:<BUILDER_DIGEST_THAT>
AS build
~~~

**Cảnh báo cú pháp:** đoạn trên cố ý chỉ mô tả ý định và được xuống dòng cho dễ đọc; trong Dockerfile thật, `AS build` phải nằm **cùng logical instruction với `FROM`** (hoặc dùng cú pháp line continuation hợp lệ), ví dụ:

~~~dockerfile
# CÚ PHÁP MẪU, digest còn là placeholder chưa hợp lệ.
FROM registry.example.test/approved/go-builder:1.24@sha256:<BUILDER_DIGEST_THAT> AS build
~~~

Việc giữ trực tiếp digest trong Dockerfile giúp code review thấy thay đổi artifact, nhưng có thể gây nhiều commit khi nâng bản vá. Dùng `ARG` digest từ hệ thống lock/CI cũng hợp lý nếu **effective value được kiểm chứng, bất biến trong job và lưu trong provenance**. Điều quan trọng là tính cưỡng chế, không phải chỉ vị trí đặt chuỗi hash.

### 13.4. Đánh giá thay đổi theo pull request

Một PR đổi:

~~~text
- base A: sha256:<DIGEST_CU>
+ base A: sha256:<DIGEST_MOI>
~~~

cần kèm:

- Source/publisher và lý do cập nhật.
- Platform manifests đã thay đổi; index digest cũ và mới.
- Chữ ký/provenance đúng artifact mới.
- SBOM diff, CVE fixed/introduced, package/runtime version changes.
- Test compatibility, image size và startup/resource metrics theo ứng dụng.
- Thời gian rollout, rollback policy và người phê duyệt.

Không yêu cầu review từng byte layer bằng tay; yêu cầu **bằng chứng có thể truy lại** để thay đổi digest không trở thành một chuỗi hex vô nghĩa.

## 14. Bài thực hành A — Audit `FROM` của một Dockerfile nhiều stage

### 14.1. Bối cảnh

Nhóm đang chuẩn bị release dịch vụ `orders-api` lên Kubernetes với hai kiến trúc `linux/amd64` và `linux/arm64`. Ứng dụng được build bằng Go; CI có quyền tải image từ registry đã cho phép nhưng **không được** truy cập Docker socket của node production. Nhiệm vụ của người học là **review cấu hình và lập kế hoạch xác minh**, không chạy image chưa tin cậy.

Dockerfile sau là dữ liệu mô phỏng:

~~~dockerfile
# MẪU CHƯA AN TOÀN ĐỂ PHÂN TÍCH.
ARG GO_BASE=golang:latest
FROM ${GO_BASE} AS compiler
WORKDIR /work
COPY . .
RUN go build -o /out/orders ./cmd/orders

FROM alpine:latest AS production
COPY --from=compiler /out/orders /usr/local/bin/orders
COPY --from=registry.example.test/assets/ca-bundle:stable /etc/ssl/certs /etc/ssl/certs
CMD ["orders"]
~~~

Các giả định cần ghi rõ: image `assets/ca-bundle` chỉ là repository minh họa, có thể không tồn tại; lệnh `COPY --from` với external image là tính năng của builder khi hỗ trợ. Không pull thử các nguồn không được cho phép.

### 14.2. Nhiệm vụ phân tích

**Bước 1:** liệt kê tất cả image inputs và cách chúng xuất hiện:

| ID | Nguồn | Kiểu tham chiếu | Rủi ro cần xác minh |
| --- | --- | --- | --- |
| IN-01 | Giá trị effective của `GO_BASE` trong `FROM` | Tag có thể override | Nguồn compiler và pipeline args |
| IN-02 | `alpine:latest` | Tag mutable, tên ngắn | Registry/repository thực, OS support, runtime compatibility |
| IN-03 | `registry.example.test/assets/ca-bundle:stable` | External `COPY --from` | Publisher/identity, digest và nội dung CA |
| IN-04 | Build context `COPY . .` | File local source/context | Secret không mong muốn, generated output, source commit |
| IN-05 | Go dependencies khi build | Module/network sources | `go.mod`/`go.sum`, source và registry/proxy |

**Bước 2:** xác định target platform của compiler stage và production stage. Lệnh build thực tế có `--platform` không? Go binary có tương thích runtime Alpine/musl không? Một binary được build không kiểm soát `CGO_ENABLED` có thể dựa vào libc. Không giả định build đúng chỉ vì `go build` kết thúc thành công.

**Bước 3:** thiết kế gate với ít nhất năm điều kiện:

- Registry/repository cho phép.
- Digest và platform manifests của cả ba external images.
- Chữ ký/provenance từ publisher/builder theo policy.
- SBOM, CVE/EOL, license và các thay đổi CA/runtime.
- Dependencies và build context được quản lý.
- `USER` non-root, filesystem permissions và tương thích Pod security.

**Bước 4:** viết phiên bản Dockerfile **ở mức cấu trúc** với ba external image refs pinned theo digest, tên stage rõ và build args do CI kiểm soát. Không cần tạo chuỗi hash giả như thể có thật.

**Bước 5:** ghi nguồn bằng chứng và khoảng trống. Nếu không có registry access, ghi `CHƯA XÁC MINH` cho signer, digest hoặc SBOM — **không tự điền PASS**.

### 14.3. Câu trả lời định hướng

Điểm dễ bỏ sót là **IN-03**: external `COPY --from` cũng có thể tải nội dung image bên ngoài dù Dockerfile chỉ có hai dòng `FROM`. Điểm thứ hai là `GO_BASE` có thể bị CI override mà người review không thấy trong Dockerfile. Điểm thứ ba là build cho hai architectures cần test và kiểm chứng manifests/dependencies của cả hai platform.

Một bản sửa tốt không chỉ thay `latest` bằng một tag version ngắn; nó phải ghi hoặc inject **reference theo digest đã xác minh**, giới hạn source và đối chiếu build materials của output.

## 15. Bài thực hành B — Tạo hồ sơ kiểm chứng digest cho một base

### 15.1. Chuẩn bị và nguyên tắc an toàn

Chỉ lựa chọn image thuộc allowlist và có quyền đọc registry. Nếu không có môi trường Docker, hoàn thành bài bằng **mẫu hồ sơ và quy trình**; không cần cài daemon, thay quyền socket hoặc tạo container privileged.

Phân biệt **một thao tác đọc metadata** với **kết luận về độ tin cậy**:

- Xem manifest hoặc digest là bằng chứng artifact identity.
- Verify chữ ký là bằng chứng signer theo trust policy.
- Đọc provenance là bằng chứng quá trình được khai báo.
- SBOM/scan là bằng chứng thành phần/lỗ hổng tại thời điểm đó.
- Chạy test thực tế là bằng chứng compatibility, không phải chứng minh tuyệt đối không có lỗ hổng.

### 15.2. Kiểm tra manifest/index và platform

Trên máy có Docker Buildx và quyền registry phù hợp:

~~~sh
# Không dùng image ngoài allowlist; thay bằng repository được phép thật.
docker buildx imagetools inspect \
  registry.example.test/approved/go-builder:1.24
~~~

Ghi digest của image index nếu có, các platform được liệt kê và manifest digest dành cho `linux/amd64`, `linux/arm64`. Tùy công cụ/registry, output có thể là danh sách manifest hoặc thông tin rút gọn; nếu chưa đủ, cần dùng OCI inspector được phê duyệt. **Không tự suy ra index và child manifest là một digest.**

### 15.3. Verify theo subject và identity

Nếu tổ chức yêu cầu signature/provenance, thực hiện qua công cụ được ủy quyền theo profile thực của publisher; ví dụ dạng lệnh:

~~~sh
# MẪU: phải thay digest, signer identity, issuer bằng giá trị thật.
cosign verify \
  --certificate-identity="<DANH_TINH_PUBLISHER_DA_PHE_DUYET>" \
  --certificate-oidc-issuer="<ISSUER_DA_PHE_DUYET>" \
  "registry.example.test/approved/go-builder@sha256:<DIGEST_DA_XAC_MINH>"
~~~

Với cơ chế key-based, dùng trust key/certificate tương ứng thay vì identity-based options. Ghi công cụ/phiên bản, trust policy, subject digest, signer/issuer và kết quả. Chữ ký có hiệu lực của một signer không được phép **không** tương đương PASS.

### 15.4. Lấy SBOM/scan dưới đúng digest

Trong môi trường có công cụ được phê duyệt:

~~~sh
# Chỉ là khuôn mẫu, không thể chạy cho tới khi thay digest.
syft "registry.example.test/approved/go-builder@sha256:<DIGEST_DA_XAC_MINH>" \
  -o cyclonedx-json

trivy image \
  "registry.example.test/approved/go-builder@sha256:<DIGEST_DA_XAC_MINH>"
~~~

Công cụ có thể truy cập registry hoặc advisory database và cần credential mạng. Không xuất các bản SBOM chứa tên package nội bộ, registry token hoặc file nhạy cảm ra nơi không được phép. Ghi thời điểm database và phạm vi scanner; xem **fix availability, vendor advisories, EOL và khả năng khai thác** thay vì chỉ đếm CVE.

### 15.5. Mẫu phiếu bằng chứng để nộp

| Trường | Giá trị phải ghi | Trạng thái |
| --- | --- | --- |
| Tên đầy đủ | Registry/repository được phê duyệt | PASS/FAIL/CHƯA |
| Publisher identity | Chủ thể phát hành, nguồn tài liệu | PASS/FAIL/CHƯA |
| Tag discovery | Version/tag dùng để tìm release | Thông tin |
| Resolved digest | OCI index hoặc manifest digest thực | PASS/FAIL/CHƯA |
| Platform | OS/arch/variant của artifact dùng | PASS/FAIL/CHƯA |
| Signer | Key/cert/identity, trust policy và subject | PASS/FAIL/CHƯA |
| Provenance | Builder/source/materials, mức độ đầy đủ | PASS/FAIL/CHƯA |
| SBOM | Định dạng, nguồn, scope, subject digest | PASS/FAIL/CHƯA |
| CVE/EOL | Scan date, remediation, support status | PASS/FAIL/CHƯA |
| Compatible | ABI, CA, non-root, runtime security test | PASS/FAIL/CHƯA |
| Approved input | Digest nào sẽ được builder dùng | PASS/FAIL/CHƯA |
| Owner/expiry | Người chịu trách nhiệm, lần review tới | PASS/FAIL/CHƯA |

Một dòng ghi `CHƯA` có thể là kết quả đúng nếu người học không có quyền kiểm tra; mục tiêu là **phân biệt dữ liệu đã đo với giả định**, không làm giả chứng cứ.

### 15.6. Quan sát image đã có ở local (tùy chọn)

Nếu image được cung cấp sẵn trong local store và user được phép đọc metadata:

~~~sh
# Lệnh kiểm tra các trường hẹp, không in toàn bộ ENV.
docker image inspect \
  registry.example.test/approved/go-builder:1.24 \
  --format 'Id={{.Id}} OS={{.Os}} Architecture={{.Architecture}}'
~~~

**Không nhầm `.Id` với registry manifest digest**: Docker image ID thường là config digest của image cục bộ, trong khi `repo@sha256:...` có thể là index hoặc manifest digest. Nếu cần chứng minh artifact đã pull, phải dùng repository digests/registry manifest và build metadata đúng platform, không so sánh các loại hash không cùng object.

### 15.7. Kết quả đạt yêu cầu

Một bài thực hành đầy đủ cần:

1. Reference của một image được phép và source identity.
2. Ít nhất một digest với **loại object** được ghi rõ (index/manifest/config).
3. Platform mục tiêu và cách chọn manifest.
4. Trust policy để verify signer/provenance hoặc ghi rõ thiếu bằng chứng.
5. Kết quả SBOM/CVE/EOL hay kế hoạch lấy dữ liệu có owner.
6. Một kế hoạch bảo đảm build dùng đúng digest đã duyệt, có cách kiểm tra sau build.

## 16. Bài tập tình huống: thay đổi base digest trong release khẩn cấp

### 16.1. Tình huống

Dịch vụ `billing-api` đang chạy final image **F1**, được build từ base digest **B1**. Một advisory có độ ảnh hưởng cao liên quan package trong B1 được công bố. Publisher phát hành artifact **B2** trên cùng nhánh runtime. CI chạy qua các bước scan/verify và muốn đưa B2 vào Dockerfile.

Ba lựa chọn:

- **Phương án A:** đổi tag `:stable` trong Dockerfile và build ngay, không ghi digest.
- **Phương án B:** resolve tag mới thành B2, verify signer/provenance, scan SBOM/CVE, pin digest B2 rồi build/test/publish F2.
- **Phương án C:** giữ B1 do đã pin và ký; chờ tới đợt release bình thường mà không triage advisory.

### 16.2. Phân tích

**Phương án B** là quy trình có bằng chứng hơn, với điều kiện B2 thật sự đúng publisher, đúng platform, có bản vá phù hợp và ứng dụng qua kiểm thử. **Phương án A** có nguy cơ TOCTOU giữa scan và build. **Phương án C** duy trì digest cũ có thể đang bị ảnh hưởng và thiếu quyết định quản lý rủi ro.

Tuy vậy B2 không tự động “hoàn toàn an toàn”. Cần xem:

- Advisory đã được fix trong bản package nào, có backport không?
- B2 thay package nào, có thay đổi libc/CA/runtime behavior không?
- Builder/runtime stages nào cũng cần cập nhật?
- Final F2 có SBOM/scan mới, provenance materials ghi B2 và chữ ký final không?
- Pod đang chạy đã thực sự chuyển sang F2 hay Deployment vẫn dùng F1?
- Nếu F2 lỗi chức năng, rollback có đưa CVE trở lại không; có biện pháp bù không?

### 16.3. Mẫu quyết định ngắn

| Hạng mục | Bằng chứng bắt buộc |
| --- | --- |
| Advisory | Package ảnh hưởng, fix source, mức độ rủi ro theo workload |
| B2 identity | Registry/repository, digest/index/platform, publisher |
| B2 trust | Signature, provenance, SBOM/scan, EOL |
| Build F2 | Source commit, builder identity, materials chứa B2 |
| Testing | Unit/integration, TLS, non-root, platform, performance/canary |
| Deployment | Final digest F2, admission PASS, runtime imageID/reference đúng |
| Exception | Nếu chưa fix: owner, deadline, kiểm soát bù, kế hoạch theo dõi |
| Recovery | Artifact retention, rollback có xét rủi ro CVE |

**Bài tập:** đóng vai reviewer và viết một quyết định GO/NO-GO có ba nguồn chứng cứ, một điều kiện chặn và một phương án phục hồi. Không mặc định GO chỉ vì builder báo thành công.

## 17. Những đường đe dọa và ứng phó khi input `FROM` mất độ tin cậy

### 17.1. Kịch bản A — Namespace giả mạo được dùng làm base

**Bối cảnh:** người phát triển nhập tên image gần giống repository của publisher uy tín, nhưng registry/namespace thuộc bên khác.

- **Điểm vào:** lệnh `FROM` hoặc giá trị `ARG BASE_IMAGE` được đề xuất trong PR.
- **Điều kiện:** pipeline không kiểm tra registry/repository allowlist và signer identity cụ thể; quá tin tên image hoặc số lượt tải.
- **Hậu quả:** code/package không đáng tin có thể được đưa vào build hoặc chạy khi tạo container; tác động tùy quyền CI và Pod.
- **Bằng chứng cần thu:** commit Dockerfile, effective build args, registry ownership, resolved digest, signature, provenance, SBOM và job logs.
- **Kiểm soát:** allowlist đầy đủ; verify đúng publisher identity và source; chính sách tách PR không tin cậy khỏi release signer.

**Không đủ:** chỉ thay bằng một tag có tên quen thuộc rồi tiếp tục deploy. Phải xác định artifact **thực tế đã được dùng** trong các bản build trước đó và phạm vi ảnh hưởng.

### 17.2. Kịch bản B — Tag mutable đổi sau bước verify

**Bối cảnh:** tag hợp lệ chuyển sang digest khác giữa scan và build. Đây có thể là cập nhật bình thường hoặc thao tác không được phép.

- **Điểm vào:** tag trong `FROM`, `COPY --from` hoặc dynamic `ARG`.
- **Điều kiện:** scan reference theo tag, build cũng kéo tag mà không khóa digest.
- **Ảnh hưởng:** release chứa artifact không có chứng cứ đã qua gate tương ứng.
- **Bằng chứng:** digest ở hai thời điểm, registry audit, build input materials, final provenance.
- **Kiểm soát:** resolve → verify → pin → build cùng digest, reject mismatch trước signing/promotion.

### 17.3. Kịch bản C — Builder stage bị thay nhưng runtime stage đã pin

**Bối cảnh:** compiler image có tag `stable`, runtime image pin digest được ký. Team chỉ scan final runtime base.

- **Điểm vào:** quyền thay builder image, compiler, script build hoặc dependency repo.
- **Điều kiện:** builder không được verify và có khả năng sửa output được copy vào final.
- **Ảnh hưởng:** binary cuối có thể thay đổi dù runtime layers trông tối giản; secrets build có thể bị tác động.
- **Bằng chứng:** digests của mọi stage, compiler/build tool versions, provenance, source commit, CI job permissions.
- **Kiểm soát:** mọi external images (builder, final, external copy) đi qua gates; build isolated; final attestation ghi đủ materials.

### 17.4. Kịch bản D — Multi-architecture kiểm tra thiếu một platform

**Bối cảnh:** publisher có image index chứa `amd64` và `arm64`. Scanner chỉ quét `amd64` nhưng ứng dụng chạy trên node `arm64`.

- **Điểm vào:** policy chấp nhận chung index digest mà không xác định platform scope của SBOM/scan.
- **Điều kiện:** child manifests khác package hoặc ABI; report được gắn không đủ phạm vi.
- **Ảnh hưởng:** một platform chạy thành phần chưa đánh giá hoặc không tương thích.
- **Bằng chứng:** OCI index descriptors, child manifests, SBOM/scan cho từng target, node architecture, runtime image reference.
- **Kiểm soát:** liệt kê target platforms, verify/scan đúng scope và test trên node đại diện.

### 17.5. Kịch bản E — Digest cũ vẫn có chữ ký hợp lệ

**Bối cảnh:** image đã pin và ký từ lâu, nhưng mới có advisory nghiêm trọng hoặc OS đã EOL.

- **Điểm vào:** không có quy trình re-scan hoặc cập nhật digest.
- **Điều kiện:** thành phần bị ảnh hưởng hiện diện và có đường khai thác phù hợp workload.
- **Ảnh hưởng:** lỗ hổng được giữ trong final image/Pod đang chạy, dù integrity vẫn đúng.
- **Bằng chứng:** SBOM, CVE/advisory, distro backport status, deployment final digest và base materials.
- **Kiểm soát:** theo dõi CVE theo thời gian, tạo update PR có test, remediation owner/deadline và chặn bản cũ theo policy.

### 17.6. Kịch bản F — Registry mirror nhập nhầm base

**Bối cảnh:** mirror nội bộ có repository mang tên `approved` nhưng việc import không kiểm tra origin/signature; nhiều user có quyền ghi tag.

- **Điểm vào:** import/push từ nguồn ngoài allowlist hoặc thay tag trong mirror.
- **Điều kiện:** pipeline chỉ tin domain mirror, không ràng buộc upstream signer/digest và nguồn nhập.
- **Ảnh hưởng:** nhiều nhóm ứng dụng có thể build từ nguồn không được phê duyệt.
- **Bằng chứng:** registry audit, map upstream → mirror, digests, replication logs, IAM, signatures/attestations.
- **Kiểm soát:** verify trước mirror/promote, tách staging với approved, giảm quyền push và giữ đầy đủ chứng cứ OCI.

### 17.7. Quy trình ứng phó khi base được đánh dấu không tin cậy

Khi có thông báo key publisher lộ, repository bị thay owner, xuất hiện image độc hại, hoặc base có CVE đang bị khai thác:

1. **Nhận diện sự kiện:** loại nguy cơ, thời điểm, publisher/repository, digests và platforms có liên quan.
2. **Khoanh inventory:** tìm mọi final image có build materials từ những base digests đó; map tới registry, cluster, Pod, node và owner.
3. **Bảo toàn bằng chứng:** Dockerfiles/source commits, effective build args, OCI manifests, signatures, provenance, SBOM, scan records, CI/registry logs, runtime telemetry.
4. **Chặn release mới:** tạm ngừng promote base/final artifact nghi ngờ, siết allowlist/admission nếu đủ cơ sở; ghi ngoại lệ vận hành cần thiết.
5. **Đánh giá phạm vi:** xem binary/package có thể đã chạy ở build hay runtime, CI credential/secret nào có thể đã tiếp cận, quyền Pod/host ra sao.
6. **Khôi phục nguồn tin cậy:** xác định base khác hoặc bản đã được publisher sửa, verify nguồn và digest, rebuild từ builder đáng tin, sinh chứng cứ mới.
7. **Thu hồi credential khi cần:** registry tokens, CI secrets, signing identity, workload tokens có thể đã lộ; điều tra ảnh hưởng downstream.
8. **Rollout có kiểm soát:** xác minh final digest mới, canary và tình trạng ứng dụng; loại bỏ dần workload dùng artifact bị cấm.
9. **Theo dõi hậu quả:** nếu có dấu hiệu compromise runtime/host, phối hợp SOC/SRE để điều tra node, volume, image và secrets, không chỉ thay `FROM`.
10. **Rút kinh nghiệm:** sửa policy verification, mirror, IAM, cache, CI isolation và inventory để ngăn tái diễn.

Không xóa registry tags/digests hoặc log điều tra trước khi bảo toàn chứng cứ theo quy trình. Cũng không kết luận sự cố đã kết thúc chỉ vì Dockerfile mới có một digest khác; những container đang chạy và credential đã bị tác động vẫn cần xử lý.

## 18. Khắc phục sự cố khi pin `FROM` và kiểm chứng đầu vào

### 18.1. Bảng chẩn đoán thường gặp

| Triệu chứng | Giả thuyết cần kiểm tra | Cách xử lý có kiểm soát |
| --- | --- | --- |
| `manifest unknown` sau khi pin | Digest sai, artifact bị xóa, registry mirror thiếu object hoặc media type khác | Kiểm tra đúng repository/digest/retention, không fallback sang tag mutable |
| `no match for platform` | Digest là manifest của kiến trúc khác, index không có target | Xem OCI index/child manifests và `--platform`, chọn artifact được phép |
| Base build được trên máy dev nhưng lỗi CI | Builder/target platform khác, ARG override, cache hoặc registry endpoint khác | So sánh effective build args, builder version, platform và material digests |
| Signature verify fail | Subject khác, identity/issuer sai, chữ ký không được mirror giữ, trust root đổi | Kiểm tra publisher policy và digest, không bỏ verify để build cho kịp |
| Provenance có signer đúng nhưng source lạ | Builder/source/materials khác release dự kiến | Tạm chặn, điều tra workflow và attestation subject |
| SBOM không thấy package mong đợi | Tool chưa nhận diện, platform khác, artifact khác hoặc scope thiếu | Kiểm tra scan target và tool coverage, không tuyên bố “không tồn tại” |
| Scan theo cùng digest cho kết quả khác ngày trước | CVE database/advisory cập nhật, tool thay đổi | So sánh thời điểm/database/version, triage lại |
| Build bị lỗi sau nâng base | Runtime/library/CA/ABI, UID, entrypoint, package changes | Test chức năng, xem diff SBOM/config, rollback có xét CVE |
| Có `FROM` pinned nhưng build output không ổn định | Timestamps, `RUN` remote dependency, frontend/builder/cache | Kiểm tra toàn bộ inputs và environment, không quy lỗi cho digest |
| `COPY --from` tải image ngoài dự kiến | Sai tên stage, external image source, named context | Kiểm tra graph, đặt tên stage rõ và pin external reference |
| CI báo verify PASS nhưng attestation materials khác | TOCTOU, resolver/cache, build args hoặc metadata thiếu | Chặn final promotion, so sánh actual sources và sửa gate |
| Kéo image trên node mới thất bại | Digest đã bị xóa, quyền registry thiếu, platform không sẵn | Kiểm tra retention, IAM, mirror replication, không dùng tag khác bất ngờ |

### 18.2. Đừng “sửa lỗi” bằng cách nới rộng trust boundary

Những phản ứng kém an toàn:

- Thay `@sha256:<...>` bằng `:latest` vì không pull được digest.
- Tắt signature verification khi signer mismatch mà chưa xác minh publisher.
- Cho phép mọi registry hoặc mọi publisher khi repository cần không qua gate.
- Vô hiệu hóa TLS certificate validation để truy cập mirror.
- Dùng `--privileged` hoặc mount Docker socket host để debug một lỗi build thông thường.
- In registry token hoặc private signing key vào log để “kiểm tra”.
- Bỏ qua scan do image distroless không có package manager.

Cách xử lý đúng là **xác định lớp gây lỗi**: reference/digest, registry IAM, network/TLS, platform, builder support, signature policy, provenance, compatibility hoặc dependency. Sau đó sửa cấu hình nhỏ nhất, thử ở lab/canary và giữ bằng chứng.

### 18.3. Ba câu kết luận có mức chắc chắn khác nhau

- **Đã quan sát:** “Dòng `FROM` của release F2 sử dụng reference theo digest B2; metadata build xác nhận material là B2 tại thời điểm tạo F2.” Đây là phát biểu về artifact input, không tự chứng minh B2 an toàn.
- **Đã kiểm chứng theo policy:** “Chữ ký gắn với B2 được verify theo trust policy của publisher X, provenance có builder/source cho phép.” Cần ghi công cụ, phiên bản và bằng chứng.
- **Giả thuyết cần kiểm tra:** “Lỗi ứng dụng sau nâng base có thể liên quan thay đổi libc/CA.” Cần dựa trên log, diff, test và platform thực tế, không kết luận từ việc digest đổi.

## 19. Những hiểu nhầm thường gặp

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Tag `latest` luôn là bản vá mới nhất và an toàn nhất.” | Tag là tên do publisher quản lý; không bảo đảm EOL, version hoặc quy trình phát hành. |
| “Tag có version cụ thể thì chắc chắn immutable.” | Version tag vẫn có thể đổi digest nếu registry cho phép; phải resolve và pin. |
| “Pin digest là đủ để tin base image.” | Digest xác nhận nội dung; còn publisher identity, signature/provenance, CVE và support. |
| “Có chữ ký là không thể chứa mã độc.” | Chữ ký gắn artifact với signer; signer hoặc pipeline vẫn có thể bị chiếm hoặc ký nội dung lỗi. |
| “Scan PASS theo tag là bằng chứng release đã an toàn.” | Nếu tag đổi, scan có thể không khớp artifact được build; phải gắn kết quả với digest. |
| “Cùng index digest nghĩa là mọi architecture có cùng package.” | Index có thể chứa child manifests khác theo platform. |
| “Docker image ID bằng registry digest.” | Image ID thường là config digest; registry manifest/index digest có thể khác object. |
| “Base runtime được pin, builder image không cần.” | Builder có thể sửa binary hoặc dependency copy vào final image. |
| “Chỉ cần scan các dòng `FROM`.” | `COPY --from` từ external image, named contexts và dynamic ARG cũng có thể tải artifact. |
| “`ARG BASE_IMAGE` trong Git luôn phản ánh base thật.” | CI có thể override; phải kiểm tra effective build args/materials. |
| “`FROM scratch` đã loại mọi rủi ro supply chain.” | Binary, compiler, source, CA/secret và runtime vẫn cần kiểm chứng. |
| “Distroless đồng nghĩa không có CVE.” | Ít công cụ không bảo đảm không có thư viện lỗi hoặc scanner nhìn thấy hết. |
| “Digest pin sẽ tự nhận bản vá.” | Digest cố định, cần chủ động nâng khi có fix và re-scan theo thời gian. |
| “Cùng Dockerfile/digest base thì final image luôn bit-for-bit giống nhau.” | `RUN` dependencies, timestamp, platform, builder, cache và metadata có thể khác. |
| “Đã ký final image thì đầu vào FROM tự đáng tin.” | Signing output không thay input verification. |
| “Registry mirror nội bộ tự bảo đảm origin.” | Cần trace upstream, IAM, signature, digest, replication và retention. |
| “Dockerfile frontend không phải supply-chain input.” | Frontend/builder là công cụ giải thích Dockerfile, cần version/trust policy. |
| “Thêm `--pull` làm build từ artifact đã verify.” | `--pull` liên quan kiểm tra/pull base mới, không thay việc dùng digest đã duyệt. |
| “Không thấy CVE là không có lỗ hổng.” | Scanner có thể bỏ sót artifact/platform hoặc advisory chưa cập nhật. |
| “Đổi tag khi xảy ra incident là đủ.” | Phải map base → final → Pod và điều tra CI, registry, runtime, credential. |

## 20. Câu hỏi ôn tập có giải thích

**1. Câu lệnh `FROM` xác định điều gì trong Dockerfile?**  
Nó bắt đầu một build stage mới từ một image reference, stage trước hoặc `scratch`, làm nền cho các instruction tiếp theo. Nhiều `FROM` nghĩa là có nhiều stage và có thể có nhiều nguồn base cần kiểm chứng.

**2. `FROM python:3.12-slim` có đủ để tái lập build không?**  
Không. Tag có thể đổi nội dung, và các dependency trong `RUN`/context/toolchain cũng có thể thay đổi. Cần resolve/pin digest và quản lý các input khác.

**3. `FROM image@sha256:...` chứng minh điều gì?**  
Nó yêu cầu object có digest tương ứng, hỗ trợ xác định nội dung. Nó không tự chứng minh publisher đáng tin, package đã được vá hoặc runtime an toàn.

**4. Tại sao tag kèm digest không tự được cập nhật bảo mật?**  
Vì digest cố định artifact đã chọn; khi publisher chuyển tag sang digest mới, Dockerfile vẫn tham chiếu digest cũ đến khi được cập nhật.

**5. Hai node amd64 và arm64 dùng cùng image index digest có nhận cùng layer không?**  
Không nhất thiết. Index trỏ tới manifests/layers khác theo target platform; cần scan và test platform thực tế.

**6. `BUILDPLATFORM` và `TARGETPLATFORM` khác nhau ở đâu?**  
BUILDPLATFORM là nền tảng nơi builder thực thi; TARGETPLATFORM là mục tiêu của artifact xuất ra. Builder stage có thể chạy ở BUILDPLATFORM và cross-compile cho TARGETPLATFORM khi toolchain hỗ trợ.

**7. Tại sao `ARG BASE_IMAGE` cần review cùng workflow CI?**  
Giá trị có thể bị override ở build time; giá trị Dockerfile mặc định không bảo đảm effective input. CI phải kiểm tra ref/digest thật mà builder dùng.

**8. Multi-stage build chỉ copy binary sang runtime thì builder có cần xác minh không?**  
Có. Builder/compiler và dependencies có thể ảnh hưởng binary; runtime stage sạch không chứng minh quá trình tạo binary đáng tin.

**9. Khi `COPY --from` tham chiếu một image bên ngoài thì có khác với stage nội bộ?**  
Có. External source có thể kéo image riêng cần pin/verify; stage nội bộ cần truy về chuỗi nguồn của nó. Review graph giúp phân biệt.

**10. Vì sao chỉ pin `FROM` không ngăn mọi biến động do `apt-get update`?**  
Vì repository metadata và package versions có thể đổi theo thời gian. Cần version constraints, signed sources, snapshot hoặc quy trình dependency update thích hợp.

**11. Chữ ký theo một OIDC issuer lớn có đủ chứng minh image đến từ đúng publisher không?**  
Không. Cần ràng buộc certificate identity/workflow và subject digest với publisher được phép; issuer đơn lẻ có thể quá rộng.

**12. Provenance có chứng minh build tái lập bit-for-bit không?**  
Không tự động. Provenance mô tả nguồn/quy trình/build materials theo mức độ thu thập; muốn chứng minh tái lập cần independent rebuild/comparison trong điều kiện được kiểm soát.

**13. Tại sao CVE scan theo cùng digest vẫn cần chạy lại?**  
Vì advisory database và thông tin lỗ hổng được cập nhật liên tục, trong khi image digest giữ nguyên. Trạng thái rủi ro có thể đổi mà artifact không đổi.

**14. Docker image ID và OCI manifest digest có phải luôn giống nhau?**  
Không. Image ID thường liên quan config object, còn registry digest có thể là image manifest hoặc multi-platform index. Phải ghi loại object đang so sánh.

**15. Khi verify tag vào buổi sáng rồi build từ tag vào buổi chiều, rủi ro là gì?**  
TOCTOU: tag có thể đổi digest. Nên resolve, verify và build từ cùng reference theo digest, sau đó đối chiếu materials.

**16. Có nên dùng `FROM scratch` để tránh mọi việc kiểm tra nguồn không?**  
Không. Scratch không mang upstream base, nhưng binary/toolchain/dependencies và mọi file được copy vẫn phải kiểm soát; đồng thời cần test CA, DNS, runtime permissions và platform.

**17. `docker buildx build --check` PASS có chứng minh signature của base hợp lệ không?**  
Không. Build checks chủ yếu phát hiện vấn đề Dockerfile theo khả năng của builder; cần công cụ xác minh cryptographic artifact và trust policy riêng.

**18. Vì sao registry mirror không thể là bằng chứng tin cậy duy nhất?**  
Mirror có thể import image từ nguồn không đáng tin hoặc giữ tag cũ; cần upstream provenance, digest, signature, IAM, retention và audit.

**19. Nếu digest mới gây lỗi ứng dụng nhưng digest cũ chứa CVE nặng, xử lý ra sao?**  
Đánh giá rủi ro/khả năng bị khai thác và mức ảnh hưởng, tìm bản fix/alternative base, kiểm thử canary và cân nhắc biện pháp bù; rollback phải tuân theo security policy, không chọn chỉ vì khôi phục chức năng.

**20. Khi base image bị nghi xâm phạm, bằng chứng nào giúp xác định những workload ảnh hưởng?**  
Quan hệ base digest và platform → build materials/provenance → final image digest → registry/deployment → Pod đang chạy; kết hợp SBOM, CVE, signatures, logs và owner.

## 21. Checklist `FROM` có thể kiểm chứng trước release

### 21.1. Mỗi nguồn image bên ngoài

- **Nguồn đúng:** registry/repository đầy đủ nằm trong allowlist; publisher identity có bằng chứng.
- **Artifact rõ:** reference theo digest được duyệt, phân biệt index và manifest; target platforms đã liệt kê.
- **Signer:** signature được verify theo khóa/identity, issuer và subject digest thực, nếu policy yêu cầu.
- **Provenance:** builder, source, commit, materials và subject digest đúng chính sách.
- **SBOM/CVE:** quét đúng digest/platform, advisory hiện hành và các phát hiện đã triage theo mức rủi ro.
- **Vòng đời:** OS/runtime, tag/release stream và các package quan trọng còn kênh bảo trì.
- **Tương thích:** libc, CA, timezone, CPU architecture, user/permissions và runtime settings được thử nghiệm.
- **Theo dõi cập nhật:** có owner, lịch/cảnh báo upstream và quy trình PR nâng digest.

### 21.2. Toàn bộ Dockerfile/build

- **Multi-stage:** đã liệt kê mọi `FROM`, builder/runtime và `COPY --from` external sources.
- **ARG:** effective build args được kiểm tra, không có override base ngoài policy.
- **Platform:** BUILDPLATFORM/TARGETPLATFORM/TARGETOS/TARGETARCH đúng mục tiêu, scan tất cả platform phát hành.
- **Build context:** source commit, `.dockerignore`, symlinks, file mode và generated artifacts được quản lý.
- **Dependencies:** package manager, lockfiles, repository snapshots/hashes và remote download có chính sách.
- **Secrets:** không đưa secrets vào `ARG`/`ENV`/layers/logs; build secret mounts có phạm vi và vòng đời đúng.
- **Toolchain:** builder identity/version, Dockerfile frontend và cache sources được review.
- **Runtime:** image cuối không có toolchain/credential ngoài nhu cầu; ứng dụng chạy non-root, Pod dùng seccomp/LSM/capabilities phù hợp.
- **Build evidence:** materials thực được đối chiếu với những digests đã duyệt; mismatch chặn release.
- **Final artifact:** final digest có SBOM/scan/provenance/signature đúng source và build đã kiểm chứng.
- **Admission:** registry/Kubernetes policy xác minh final digest/identity, không chỉ tin tên tag.
- **Khả năng khôi phục:** artifact retention, canary/rollback và runbook sự cố chuỗi cung ứng được duy trì.

### 21.3. Mẫu tuyên bố kiểm chứng chuẩn

> “Release của service `orders-api` đã chọn base builder và runtime qua repository allowlist. Mỗi input được resolve thành digest theo đúng platform, kiểm tra danh tính publisher/attestation theo policy và scan theo thời điểm được ghi lại. Builder sử dụng các digests đã phê duyệt; provenance final artifact được đối chiếu với source commit và materials; final image được ký và triển khai bằng digest. Các ngoại lệ còn mở có owner và thời hạn.”

Đây là **mẫu báo cáo**, không phải tuyên bố rằng một hệ thống cụ thể đã vượt qua các gate. Khi áp dụng thật, cần gắn evidence IDs, timestamps, repository/digest/platform cụ thể và kết quả thực tế.

### Tổng kết

**`FROM` là điểm đặt niềm tin đầu tiên của một build stage, nhưng không phải điểm cuối của chuỗi cung ứng.** Tag giúp tìm phiên bản; digest xác định artifact; chữ ký/provenance giúp kiểm tra danh tính và quá trình; SBOM/CVE/support/compatibility giúp đánh giá rủi ro. Dockerfile đa stage, `ARG`, platform, external `COPY`, package repositories và builder đều có thể thêm đầu vào phải kiểm soát.

Thiết kế Dockerfile an toàn không chỉ là viết `@sha256`. Đó là quy trình **xác minh đúng nguồn → chọn đúng platform → dùng đúng digest → kiểm tra mọi input bổ sung → ký và triển khai đúng final artifact → cập nhật có kiểm soát**. Khi pipeline giữ được bằng chứng từ `FROM` tới Pod đang chạy, nhóm DevSecOps có thể vá lỗi nhanh hơn, phát hiện supply-chain drift và hạn chế tác động của một image nguồn không đáng tin lên ứng dụng và host.
