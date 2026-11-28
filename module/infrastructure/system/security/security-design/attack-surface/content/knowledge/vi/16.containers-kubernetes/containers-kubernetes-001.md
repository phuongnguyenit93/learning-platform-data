# Container image

Container image là gói bất biến chứa filesystem và metadata cần thiết để khởi chạy một ứng dụng trong container. Image thường bao gồm executable, thư viện runtime, dependency, file cấu hình mặc định, entrypoint và các lớp filesystem. Một image có thể được build từ source code, base image và nhiều package; sau đó được lưu trong registry và kéo về các môi trường chạy như Docker, Kubernetes hoặc nền tảng container managed.

**Container image** là một tài sản quan trọng trong cloud attack surface và software supply chain. Nếu image chứa lỗ hổng, secret, công cụ không cần thiết hoặc được build từ nguồn không tin cậy, rủi ro có thể lan tới mọi workload sử dụng image đó. Nếu registry, pipeline hoặc cơ chế xác minh image bị xâm phạm, kẻ tấn công có thể đưa nội dung độc hại vào môi trường production mà không cần khai thác trực tiếp ứng dụng đang chạy.

Quản lý image an toàn cần bao phủ toàn bộ vòng đời: chọn base image, kiểm soát build context, viết Dockerfile, quản lý dependency, tạo SBOM và provenance, ký image, lưu trữ trong registry, quét lỗ hổng, phê duyệt promotion, xác minh khi triển khai và thay thế image đã lỗi thời.

## 1. Container image trong kiến trúc container

Container image là mẫu filesystem và metadata mà container runtime dùng để tạo container. Container đang chạy có thêm lớp ghi tạm và trạng thái runtime; image gốc thường được xem là bất biến.

Các khái niệm liên quan:

- **Image:** gói chứa các lớp filesystem và cấu hình khởi chạy.
- **Layer:** một lớp thay đổi filesystem được tham chiếu trong image manifest.
- **Manifest:** mô tả cấu hình image và danh sách layer.
- **Image index/manifest list:** tập hợp manifest cho nhiều kiến trúc hoặc nền tảng.
- **Digest:** định danh nội dung dựa trên hash, thường dùng để tham chiếu chính xác image hoặc manifest.
- **Tag:** tên tham chiếu dễ đọc, có thể được di chuyển sang digest khác nếu registry cho phép.
- **Base image:** image nền mà Dockerfile hoặc build recipe sử dụng.
- **Registry:** nơi lưu, phân phối và kiểm soát quyền truy cập image.
- **Build context:** tập file được cung cấp cho builder trong quá trình build.

Một image có thể được chia sẻ giữa nhiều workload. Điều này giúp triển khai nhất quán nhưng cũng làm một lỗi trong image có phạm vi ảnh hưởng rộng. Cần biết image nào đang được dùng ở đâu, digest nào được triển khai và owner chịu trách nhiệm cập nhật.

### 1.1. Image khác container

| Thuộc tính | Container image | Container đang chạy |
|---|---|---|
| Vai trò | Mẫu để tạo container | Tiến trình và môi trường thực thi |
| Filesystem | Các layer bất biến | Layer image cộng writable layer |
| Cấu hình | Entrypoint, command, user mặc định, metadata | Có thể được override khi chạy |
| Secret | Không nên chứa secret môi trường | Có thể được inject từ secret manager |
| Quyền | Có thể định nghĩa USER mặc định | Runtime có thể override user, capability và security context |
| Mạng | Không tự quyết định network runtime | Được gắn vào network theo cấu hình runtime |

Bảo mật image không thay thế bảo mật runtime. Một image sạch vẫn có thể chạy với quyền root, host mount quá rộng hoặc network policy yếu. Ngược lại, runtime hardening không sửa được secret hoặc lỗ hổng đã đóng gói trong image.

## 2. Cấu trúc và vòng đời image

Một luồng điển hình:

~~~mermaid
flowchart LR
  source["Source repository"] --> build["Trusted build system"]
  base["Approved base image"] --> build
  deps["Dependencies"] --> build
  build --> artifact["Image + SBOM + provenance"]
  artifact --> sign["Sign / attest"]
  sign --> registry["Private registry"]
  registry --> scan["Policy and vulnerability checks"]
  scan --> promote["Approved promotion"]
  promote --> deploy["Kubernetes / container runtime"]
  deploy --> monitor["Runtime inventory and monitoring"]
  monitor --> rebuild["Patch and rebuild"]
  rebuild --> build
~~~

Mỗi giai đoạn có ranh giới tin cậy riêng:

- Source repository có thể bị thay đổi bởi commit hoặc dependency không an toàn.
- Builder có thể bị chiếm quyền hoặc nhận build input không tin cậy.
- Registry có thể bị thay đổi tag, xóa image hoặc cấp quyền pull/push sai.
- Signing system có thể bị lộ khóa hoặc bị dùng để ký image ngoài policy.
- Deployment controller có thể chạy image không được phê duyệt.
- Runtime có thể tiếp tục chạy image cũ dù image mới đã được phát hành.

Do đó, chỉ quét image ở cuối pipeline là chưa đủ. Cần xác minh nguồn gốc, tính toàn vẹn và quyền ở từng bước.

## 3. Chọn base image

Base image quyết định phần lớn filesystem, hệ điều hành, package, thư viện và công cụ ban đầu của image. Base image không phù hợp có thể đưa vào nhiều lỗ hổng hoặc thành phần không cần thiết.

### 3.1. Tiêu chí chọn base image

- Được duy trì và còn trong thời hạn hỗ trợ.
- Có nguồn phát hành đáng tin cậy.
- Có lịch cập nhật và thông báo lỗ hổng rõ ràng.
- Hỗ trợ kiến trúc CPU và runtime cần thiết.
- Có kích thước và tập package phù hợp.
- Có chữ ký hoặc cơ chế xác minh nguồn gốc khi nhà cung cấp hỗ trợ.
- Có thể kiểm kê package và tạo SBOM.
- Phù hợp yêu cầu pháp lý, license và vận hành của tổ chức.

Không chọn image chỉ vì nó nhỏ nhất. Một image rất nhỏ nhưng không được duy trì, không có bản vá hoặc không có bằng chứng nguồn gốc có thể tạo rủi ro lớn hơn một image tối giản được quản lý tốt.

### 3.2. Pin digest thay vì chỉ dùng tag

Tag như latest, stable hoặc 1.2 thuận tiện cho con người nhưng có thể trỏ tới nội dung khác theo thời gian. Nếu build hoặc deployment chỉ tham chiếu tag mutable, cùng một cấu hình có thể kéo về image khác ở các thời điểm khác nhau.

Nên:

- Pin base image bằng digest đã xác minh.
- Ghi rõ tag để đọc hiểu nếu cần, nhưng dùng digest để xác định nội dung.
- Cập nhật digest có chủ đích khi phát hành bản vá.
- Kiểm tra image index và manifest theo kiến trúc được triển khai.
- Lưu digest của image cuối cùng trong release metadata.

Pin digest giúp tái lập chính xác nội dung được tham chiếu, nhưng không tự chứng minh image an toàn. Cần xác minh publisher, chữ ký, provenance và tình trạng lỗ hổng.

### 3.3. Minimal và distroless image

Image tối giản giảm số package, binary và công cụ có thể bị khai thác. Distroless image thường loại bỏ shell, package manager và các công cụ quản trị không cần cho runtime.

Lợi ích:

- Giảm attack surface của filesystem.
- Giảm số package cần theo dõi và vá.
- Giảm khả năng kẻ tấn công dùng công cụ có sẵn sau khi xâm nhập.
- Làm rõ ứng dụng cần những thành phần nào để chạy.

Trade-off:

- Khó debug trực tiếp bên trong container.
- Cần quy trình quan sát, profiling và chẩn đoán bên ngoài image.
- Một số ứng dụng cần thư viện hệ thống hoặc chứng thư CA phải được đưa vào rõ ràng.
- Phải kiểm thử tương thích với entrypoint, locale, timezone và user.

Không nên thêm shell hoặc package manager vào production image chỉ để tiện thao tác. Hãy dùng ephemeral debug container hoặc quy trình chẩn đoán có kiểm soát.

## 4. Dockerfile và build recipe an toàn

Dockerfile hoặc build recipe là mã có khả năng thực thi lệnh, tải dependency, sao chép file và tạo filesystem layer. Nó cần được review như mã nguồn có quyền tác động tới chuỗi cung ứng.

### 4.1. Các chỉ thị quan trọng

| Chỉ thị | Tác dụng | Điểm cần rà soát |
|---|---|---|
| FROM | Chọn base image | Publisher, digest, platform và support status |
| WORKDIR | Chọn thư mục làm việc | Không dùng thư mục có quyền ghi ngoài ý muốn |
| COPY/ADD | Đưa file vào image | Chỉ copy file cần thiết; tránh secret và build artifact không tin cậy |
| RUN | Thực thi lệnh trong build | Package source, script và network access |
| ARG | Nhận giá trị lúc build | Không dùng làm nơi truyền secret |
| ENV | Đặt environment mặc định | Không lưu credential hoặc dữ liệu nhạy cảm |
| USER | Chọn user mặc định | Dùng user không đặc quyền khi có thể |
| ENTRYPOINT/CMD | Xác định chương trình chạy | Executable cố định, argument rõ ràng |
| EXPOSE | Metadata về cổng | Không thay thế network policy hoặc firewall |
| HEALTHCHECK | Khai báo kiểm tra sức khỏe | Không để lộ endpoint quản trị hoặc secret |

### 4.2. Chạy ứng dụng bằng user không đặc quyền

Nếu image không khai báo USER, một số môi trường có thể chạy container bằng root mặc định. Root trong container không đồng nghĩa luôn là root của host, nhưng có thể làm tăng tác động nếu container có capability, mount hoặc runtime misconfiguration.

Nên:

- Tạo user/group riêng cho ứng dụng.
- Dùng UID/GID ổn định, không cần quyền quản trị.
- Chỉ cấp quyền ghi cho thư mục ứng dụng thực sự cần.
- Đặt quyền file và thư mục tối thiểu.
- Tránh chạy package manager hoặc build tool trong runtime image.
- Kiểm tra entrypoint không tự nâng quyền hoặc đổi sang root.

### 4.3. Multi-stage build

Multi-stage build tách môi trường biên dịch khỏi image chạy production. Compiler, SDK, package manager và test tool chỉ nằm trong build stage; runtime stage chỉ nhận artifact cần thiết.

Ví dụ Dockerfile minh họa:

~~~dockerfile
FROM approved-builder@sha256:REPLACE_WITH_VERIFIED_DIGEST AS build
WORKDIR /src
COPY dependency-manifests ./
RUN install-dependencies-from-approved-sources
COPY source/ ./source/
RUN build-application

FROM approved-runtime@sha256:REPLACE_WITH_VERIFIED_DIGEST AS runtime
WORKDIR /app
COPY --from=build --chown=10001:10001 /src/output/ ./
USER 10001:10001
ENTRYPOINT ["/app/service"]
~~~

Các tên image và lệnh ở trên là placeholder mô tả cấu trúc, cần thay bằng builder, runtime và lệnh thực tế của dự án. Multi-stage build không tự bảo đảm artifact an toàn; cần kiểm soát build stage, dependency và output.

### 4.4. Tránh lệnh build không xác định

Các lệnh tải script từ Internet rồi thực thi ngay trong RUN có thể làm build phụ thuộc vào nội dung thay đổi bên ngoài. Nếu upstream bị xâm phạm hoặc tag bị thay, image có thể chứa mã ngoài dự kiến.

Nên:

- Dùng package repository được phê duyệt.
- Pin phiên bản dependency và xác minh checksum/chữ ký theo hệ sinh thái.
- Tránh tải executable từ URL không có kiểm soát.
- Review script cài đặt và build plugin.
- Giới hạn network của builder.
- Lưu log và provenance của build.

## 5. Build context và .dockerignore

Build context là tập file mà builder có thể truy cập trong quá trình build. Nếu context chứa secret, credential, source nội bộ, file tạm hoặc artifact không cần thiết, chúng có thể vô tình bị copy vào image hoặc được truy cập bởi build step.

### 5.1. Giới hạn build context

- Chỉ gửi thư mục và file cần cho build.
- Dùng .dockerignore để loại bỏ secret, local environment, Git metadata, cache, test output và file tạm.
- Không build từ thư mục gốc rộng nếu không cần.
- Kiểm tra context trước khi chạy pipeline.
- Tránh đưa file credential vào workspace của runner.
- Không dùng COPY toàn bộ context nếu chỉ cần một số đường dẫn.

Ví dụ .dockerignore minh họa:

~~~text
.git
.env
.env.*
*.pem
*.key
secrets/
credentials/
node_modules/
coverage/
tmp/
dist/
~~~

Danh sách phải điều chỉnh theo dự án. Không loại bỏ file cần thiết cho build hoặc kiểm thử; cần kiểm tra kết quả thực tế của context.

### 5.2. COPY và ADD

COPY thường dễ dự đoán hơn khi đưa file vào image. ADD có một số hành vi bổ sung tùy builder, vì vậy chỉ dùng khi cần và hiểu rõ cách nó xử lý nguồn. Không dùng archive hoặc URL ngoài như nguồn ADD nếu không có kiểm soát.

Tránh copy:

- File .env và credential.
- SSH key, signing key và cloud credential.
- Log, dump và dữ liệu test có thông tin thật.
- Repository metadata không cần thiết.
- Build cache và toolchain không cần cho runtime.

### 5.3. Kiểm tra layer

Xóa file ở một layer sau không có nghĩa dữ liệu đã biến mất khỏi layer trước. Nếu secret từng được COPY hoặc ghi trong RUN, việc xóa ở lệnh tiếp theo có thể không loại bỏ secret khỏi image history hoặc layer content.

Vì vậy:

- Không ghi secret rồi xóa trong bước sau.
- Tránh lưu dữ liệu tạm hoặc source không cần vào layer.
- Giữ layer ít và có mục đích rõ.
- Dùng multi-stage build để không đưa build artifacts vào runtime.
- Kiểm tra image history và filesystem content.

Nếu secret đã đi vào layer, cần xem image đó là đã lộ secret: thu hồi/rotate credential, build image mới từ nguồn sạch và xóa hoặc hạn chế phân phối image cũ theo quy trình. Không chỉ thêm lệnh rm để xử lý.

## 6. Quản lý secret trong quá trình build

Secret thường cần cho việc tải dependency riêng, ký artifact hoặc truy cập registry. Đưa secret vào ARG, ENV, Dockerfile, source code hoặc build log có thể làm lộ credential.

### 6.1. Những cách truyền secret không an toàn

- Đặt token trong ARG hoặc ENV.
- Ghi password trong RUN command.
- Copy file .npmrc, .pypirc, .netrc hoặc credential file vào image.
- Truyền secret qua command-line argument có thể bị ghi log.
- In environment hoặc package configuration khi debug.
- Để secret trong build cache hoặc artifact trung gian.

### 6.2. Build secret mount

Sử dụng cơ chế secret mount của builder khi có hỗ trợ, ví dụ BuildKit secret mount. Secret chỉ được cung cấp cho bước build cần nó và không được lưu thành layer mặc định nếu sử dụng đúng cách.

Vẫn cần:

- Giới hạn step nào được đọc secret.
- Dùng token có quyền và thời hạn tối thiểu.
- Không in nội dung secret.
- Không để script build sao chép secret vào output.
- Kiểm tra cache và log.
- Thu hồi secret sau khi nghi ngờ bị lộ.

### 6.3. Signing key

Signing key dùng để ký image hoặc attestation có giá trị cao. Không lưu private key trong image, repository hoặc runner dùng chung. Ưu tiên key management service, HSM hoặc keyless signing dựa trên identity và OIDC khi phù hợp.

Chính sách ký cần xác định ai được phép ký, pipeline nào được ký, loại artifact nào được ký và cách thu hồi trust khi key hoặc identity bị xâm phạm.

## 7. Dependency và package hygiene

Image có thể chứa package hệ điều hành, thư viện ngôn ngữ, binary, runtime, font, codec và plugin. Mỗi dependency có thể thêm lỗ hổng, license obligation và nguồn cung ứng cần tin cậy.

### 7.1. Quản lý dependency

- Pin phiên bản dependency trực tiếp và gián tiếp khi hệ sinh thái hỗ trợ.
- Dùng lockfile đã review.
- Xác minh package đến từ registry hoặc repository được phê duyệt.
- Tránh dependency không còn duy trì.
- Loại bỏ package không dùng.
- Kiểm soát post-install script và plugin.
- Theo dõi package trùng tên hoặc nguồn không chính thức.
- Review thay đổi dependency trong pull request.

### 7.2. Dependency confusion và typosquatting

Một build có thể lấy nhầm package công khai trùng tên package nội bộ hoặc package có tên gần giống. Nếu cấu hình registry không rõ, package ngoài có thể được ưu tiên hoặc thay thế dependency mong muốn.

Biện pháp:

- Cấu hình scope và registry nội bộ rõ ràng.
- Không trộn nguồn public/private tùy tiện.
- Dùng namespace và package naming có kiểm soát.
- Xác minh publisher và nguồn package.
- Theo dõi lockfile và package provenance.
- Bảo vệ token publish và quyền ghi registry.

### 7.3. Package manager và build tool

Package manager, compiler và build tool chỉ cần trong build stage nếu runtime không sử dụng chúng. Tách chúng khỏi runtime image để giảm attack surface và tránh việc kẻ tấn công có sẵn công cụ cài thêm package hoặc sửa filesystem sau khi chiếm container.

## 8. Image layer, metadata và filesystem

### 8.1. Layer bất biến

Mỗi layer có thể chứa file được thêm, sửa hoặc xóa. Các layer được kết hợp để tạo filesystem nhìn thấy khi container chạy. Một file đã bị xóa ở layer mới vẫn có thể tồn tại trong layer cũ.

Vì vậy:

- Không ghi secret rồi xóa trong bước sau.
- Tránh lưu dữ liệu tạm hoặc source không cần vào layer.
- Giữ layer ít và có mục đích rõ.
- Dùng multi-stage build để không đưa build artifacts vào runtime.
- Kiểm tra image history và filesystem content.

### 8.2. Image configuration

Image metadata có thể chứa:

- Entrypoint và command.
- User và working directory.
- Environment defaults.
- Exposed port metadata.
- Labels, annotations và build metadata.
- Healthcheck.

Không đưa password, token, URL có credential hoặc thông tin nhạy cảm vào label hay metadata. Metadata có thể được xem bởi người có quyền pull hoặc inspect image.

### 8.3. Quyền file

Kiểm tra owner, group và mode của file trong image. Không để binary hoặc script quan trọng có quyền ghi bởi user chạy ứng dụng nếu không cần. Không để thư mục PATH có thể ghi bởi user không tin cậy. Chỉ cấp quyền executable cho file cần chạy.

## 9. OCI format, digest và tính toàn vẹn

OCI image specification định nghĩa cách đóng gói và phân phối image theo cấu trúc manifest, config và layer. Digest là định danh nội dung, giúp xác định chính xác artifact.

### 9.1. Tag và digest

Tag giúp con người đọc và quản lý release, nhưng có thể bị di chuyển. Digest gắn với nội dung cụ thể và phù hợp để triển khai có thể kiểm chứng.

Nên:

- Ghi digest trong deployment manifest.
- Không dùng latest cho production.
- Bảo vệ tag release khỏi overwrite.
- Kiểm tra digest trước và sau promotion.
- Ghi rõ platform/architecture của image index.
- Lưu mapping giữa source commit, build run, tag và digest.

### 9.2. Multi-architecture image

Một tag có thể trỏ tới image index gồm nhiều manifest cho amd64, arm64 hoặc kiến trúc khác. Cần xác minh tất cả platform được triển khai đều được build và kiểm tra theo cùng policy.

Không nên chỉ scan một kiến trúc rồi giả định các manifest khác tương đương. Registry và deployment runtime có thể chọn manifest theo node architecture.

## 10. SBOM và image vulnerability scanning

SBOM (Software Bill of Materials) là danh sách thành phần phần mềm trong một artifact. SBOM giúp xác định package và phiên bản có mặt trong image, hỗ trợ vulnerability management, license review và incident response.

### 10.1. Nội dung SBOM

SBOM có thể ghi:

- Package và component name.
- Version và package URL (purl) khi có.
- Supplier hoặc publisher.
- Dependency relationship.
- License.
- Hash hoặc định danh component.
- Công cụ và thời điểm tạo SBOM.
- Image digest mà SBOM mô tả.

Các định dạng phổ biến gồm SPDX và CycloneDX. Cần gắn SBOM với đúng digest; một SBOM không có liên kết đáng tin với artifact có thể bị áp dụng nhầm.

### 10.2. Quét lỗ hổng

Scanner có thể so sánh package trong image với vulnerability database. Kết quả cần được đánh giá theo:

- CVE hoặc advisory.
- Phiên bản package thực tế.
- Có bị ảnh hưởng trong cấu hình hiện tại không.
- Package có được load hoặc sử dụng không.
- Có exploit đã biết hoặc dấu hiệu khai thác không.
- Mức độ phơi bày và quyền của workload.
- Có bản vá hoặc cách giảm thiểu không.

Scanner có thể bỏ sót component, nhận diện sai package hoặc báo finding chưa áp dụng được. Không nên coi số lượng CVE là thước đo duy nhất của rủi ro.

### 10.3. Quét nhiều thời điểm

Quét lúc build giúp chặn image có vấn đề trước khi phát hành. Quét định kỳ registry và inventory runtime giúp phát hiện CVE mới được công bố sau khi image đã triển khai.

Một image không có finding tại thời điểm build có thể trở nên dễ bị tấn công khi advisory mới xuất hiện. Cần biết digest nào đang chạy và workload nào cần rebuild hoặc redeploy.

### 10.4. Policy theo mức độ rủi ro

Định nghĩa tiêu chí release:

- Chặn lỗ hổng nghiêm trọng có thể khai thác và có bản vá phù hợp.
- Có quy trình exception với owner, lý do, biện pháp giảm thiểu và thời hạn.
- Không dùng exception vĩnh viễn hoặc áp dụng wildcard cho toàn registry.
- Xem xét package EOL và image không còn được duy trì.
- Xác minh image không chứa secret hoặc dữ liệu nhạy cảm.

## 11. Provenance, attestation và image signing

Image cần bằng chứng về nguồn gốc: được build từ repository nào, commit nào, builder nào, workflow nào, dependency nào và theo quy trình nào.

### 11.1. Provenance

Build provenance có thể mô tả:

- Source repository và revision.
- Builder identity và build service.
- Build parameters và recipe.
- Dependency materials.
- Thời gian và build run.
- Output artifact digest.
- Quan hệ giữa source, build và artifact.

Provenance giúp xác minh image có được tạo từ nguồn và pipeline đã phê duyệt hay không. Chỉ có file provenance không đủ; consumer cần xác minh chữ ký, issuer, subject và policy.

### 11.2. Image signing

Chữ ký giúp xác minh artifact được ký bởi identity hoặc key được tin cậy và nội dung chưa bị thay đổi kể từ khi ký.

Cần xác định:

- Identity hoặc key nào được phép ký.
- Artifact và digest nào được ký.
- Ký ở giai đoạn nào của pipeline.
- Cách lưu và bảo vệ key.
- Cách xác minh chữ ký trước khi deploy.
- Cách thu hồi trust khi key hoặc signer bị xâm phạm.

Chữ ký hợp lệ chỉ chứng minh artifact được signer tin cậy ký theo cơ chế đó; nó không chứng minh code không có lỗ hổng. Cần kết hợp signature, provenance, SBOM, scan và policy.

### 11.3. Admission verification

Ở Kubernetes hoặc nền tảng triển khai, admission policy có thể yêu cầu image:

- Đến từ registry được phép.
- Được tham chiếu bằng digest.
- Có chữ ký hợp lệ.
- Có provenance từ builder được phê duyệt.
- Có SBOM hoặc scan result theo policy.
- Không vi phạm chính sách về base image, user hoặc package.

Policy cần fail closed đối với workload nhạy cảm và có quy trình exception rõ. Cần kiểm thử cả trường hợp thiếu attestation, chữ ký sai và signer không được tin.

## 12. Registry security

Registry là kho lưu trữ và phân phối image. Nếu registry bị xâm phạm, attacker có thể thay artifact, ghi đè tag, đọc image nội bộ hoặc xóa release.

### 12.1. Authentication và authorization

- Bắt buộc xác thực cho push và pull nếu phù hợp với phạm vi registry.
- Tách quyền read, write, delete và administration.
- Dùng identity riêng cho CI builder, release pipeline và workload.
- Hạn chế quyền push vào repository production.
- Không dùng credential registry chung cho mọi team.
- Ưu tiên credential ngắn hạn và workload identity.
- Bảo vệ token và pull secret.

### 12.2. Bảo vệ tag và artifact

- Bật immutable tag cho release nếu registry hỗ trợ.
- Không cho người dùng thông thường xóa digest đã phát hành.
- Tách repository theo môi trường hoặc mức tin cậy.
- Dùng quy trình promotion có phê duyệt.
- Lưu log push, pull, delete và permission change.
- Kiểm soát replication giữa registry.
- Có backup và retention cho artifact quan trọng.

### 12.3. Public registry và nguồn bên ngoài

Không pull image tùy ý từ public registry vào production. Dùng allowlist namespace, publisher hoặc repository đã xác minh. Có thể mirror image đã duyệt vào private registry để quản lý availability, scan và policy.

Mirror không tự xác minh nguồn gốc. Cần giữ digest, signature và provenance gốc hoặc tạo attestation nội bộ sau khi xác minh.

## 13. CI/CD và build system

Builder là một phần nhạy cảm của supply chain vì có quyền đọc source, dependency, secret và tạo artifact được triển khai.

### 13.1. Bảo vệ build runner

- Dùng runner cô lập hoặc ephemeral cho job nhạy cảm.
- Tách build untrusted pull request khỏi job có secret production.
- Không dùng chung workspace giữa job có mức tin cậy khác nhau.
- Giới hạn network egress và quyền truy cập registry.
- Không mount Docker socket hoặc host filesystem rộng cho job không tin cậy.
- Cập nhật builder, plugin và action.
- Bảo vệ token và signing identity.
- Lưu log và provenance bất biến theo policy.

### 13.2. Build cache

Build cache giúp tăng tốc nhưng có thể chứa artifact hoặc dữ liệu nhạy cảm. Nếu cache được chia sẻ giữa project hoặc trust domain, dữ liệu hoặc kết quả build có thể bị truy cập sai phạm vi.

Cần:

- Phân tách cache theo repository, branch hoặc trust domain.
- Không đưa secret vào cache.
- Xác minh nguồn cache và quyền ghi.
- Tránh dùng cache từ job không tin cậy cho release production.
- Có quy trình invalidation khi nghi cache bị poisoning.

### 13.3. Reproducible và hermetic build

Reproducible build giúp tạo cùng artifact từ cùng source và điều kiện được xác định. Hermetic build giới hạn phụ thuộc ngoài môi trường đã khai báo.

Các biện pháp:

- Pin base image và dependency.
- Khóa phiên bản toolchain.
- Kiểm soát network fetch.
- Lưu build parameters và source revision.
- Tránh timestamp hoặc dữ liệu ngẫu nhiên không kiểm soát khi có thể.
- So sánh digest của các lần build độc lập khi quy trình hỗ trợ.

Không phải dự án nào cũng có thể tái lập bit-for-bit ngay lập tức. Có thể bắt đầu bằng việc ghi đầy đủ provenance, pin dependency và giảm các nguồn thay đổi không xác định.

## 14. Promotion và triển khai image

Image nên được build một lần từ source revision đã xác minh, sau đó promote cùng digest qua các môi trường theo quy trình. Rebuild riêng từng môi trường có thể tạo artifact khác nhau và làm suy yếu khả năng truy vết.

### 14.1. Quy trình promotion

1. Build image trong pipeline được phê duyệt.
2. Tạo SBOM, scan result và provenance.
3. Ký image hoặc tạo attestation.
4. Kiểm tra policy và xử lý finding.
5. Đưa digest vào repository/release channel đã duyệt.
6. Promote cùng digest sang staging và production.
7. Admission controller xác minh digest, signature và policy trước khi tạo workload.
8. Ghi deployment revision và workload inventory.

### 14.2. Không triển khai chỉ bằng tag mutable

Manifest production nên tham chiếu digest cụ thể. Nếu dùng tag, cần bảo đảm tag immutable và có cơ chế xác minh digest được phân giải trước khi deploy.

### 14.3. Rollback

Rollback cần dùng digest đã được lưu và xác minh, không dùng tag có thể đã bị di chuyển. Image rollback cũng cần được kiểm tra tình trạng lỗ hổng hiện tại; image cũ có thể không còn an toàn chỉ vì từng chạy ổn định.

## 15. Image lifecycle và vulnerability response

Image có vòng đời từ build, phát hành, sử dụng, cập nhật đến decommission. Một image không nên được giữ trong production chỉ vì chưa có sự cố.

### 15.1. Patch và rebuild

- Theo dõi advisory cho base image, OS package và dependency.
- Xác định workload đang chạy digest bị ảnh hưởng.
- Ưu tiên rebuild từ base image đã vá.
- Chạy lại test, scan và signing.
- Promote image mới theo quy trình.
- Xác minh workload đã pull và chạy digest mới.
- Xóa hoặc hạn chế pull image cũ theo retention policy.

### 15.2. Image EOL

Nếu base image hoặc runtime hết hỗ trợ, cần kế hoạch thay thế. Exception phải có owner, rủi ro, biện pháp giảm thiểu và thời hạn kết thúc.

### 15.3. Thu hồi image

Khi image bị phát hiện chứa secret hoặc mã độc:

- Chặn deployment mới bằng policy.
- Xác định digest và tất cả workload sử dụng.
- Thu hồi credential có thể đã bị lộ.
- Cách ly workload theo quy trình incident response.
- Build và ký image sạch.
- Thay workload bằng digest đã xác minh.
- Xử lý tag, cache và bản sao registry.
- Bảo toàn evidence và audit.

Xóa tag không đảm bảo image biến mất khỏi mọi cache, mirror hoặc node. Cần xác định phạm vi phân phối và cơ chế retention thực tế.

## 16. Image inventory

Inventory giúp liên kết image với source, builder, registry và workload đang chạy.

### 16.1. Trường thông tin nên có

| Trường | Mục đích |
|---|---|
| Image name | Repository và tên image |
| Digest | Định danh nội dung chính xác |
| Tag | Nhãn release hoặc version |
| Platform | OS/architecture |
| Base image | Tên và digest base image |
| Source revision | Repository và commit |
| Build identity | Pipeline, builder và workflow |
| Build time | Thời điểm tạo |
| SBOM reference | Vị trí SBOM gắn với digest |
| Provenance | Attestation và nguồn gốc build |
| Signature | Signer và trạng thái xác minh |
| Scan status | Kết quả và thời điểm scan |
| Vulnerabilities | Finding và exception |
| Registry | Registry/repository và access policy |
| Runtime consumers | Cluster, namespace, workload và environment |
| Owner | Nhóm chịu trách nhiệm |
| Support status | Supported, deprecated hoặc EOL |
| Last reviewed | Ngày rà soát |

Không lưu secret hoặc signing key trong inventory. Lưu metadata, reference và trạng thái kiểm chứng.

### 16.2. Ví dụ bản ghi inventory

~~~yaml
image:
  repository: registry.example.internal/payments/api
  digest: sha256:EXAMPLE_DIGEST
  tag: release-2026.11
  platform:
    os: linux
    architecture: amd64
  base_image:
    repository: approved-runtime
    digest: sha256:APPROVED_BASE_DIGEST
  source:
    repository: payments-api
    revision: VERIFIED_COMMIT
  supply_chain:
    sbom: sbom://payments-api/release-2026.11
    provenance: attestation://payments-api/BUILD_ID
    signature_status: verified
  scan:
    status: passed
    policy_version: container-image-policy-v3
  owner: payments-platform
  support_status: supported
~~~

Các giá trị là placeholder minh họa, không phải digest hoặc artifact thật. Inventory thực tế cần liên kết đúng digest và bằng chứng từ pipeline.

## 17. Kiểm thử bảo mật container image

Kiểm thử cần xác minh cả nội dung image, nguồn gốc build và cách image được sử dụng. Thực hiện trong repository, registry và môi trường được phê duyệt.

### 17.1. Ma trận kiểm thử

| Hạng mục | Tình huống | Kết quả mong đợi |
|---|---|---|
| Base image | Image đến từ nguồn không được duyệt | Build bị chặn |
| Digest pinning | Base image chỉ dùng mutable tag | Policy yêu cầu digest |
| Build context | Context chứa secret hoặc credential | File bị loại khỏi context hoặc build bị chặn |
| Dockerfile | Runtime image chạy bằng root ngoài policy | Build/release bị chặn |
| Layer inspection | Secret xuất hiện trong layer hoặc history | Finding nghiêm trọng và credential được thu hồi |
| Dependency | Package không rõ nguồn hoặc EOL | Bị từ chối hoặc exception có thời hạn |
| Vulnerability | CVE vượt release threshold | Không promote |
| SBOM | SBOM thiếu hoặc không khớp digest | Không đạt policy |
| Provenance | Builder/source không được tin cậy | Không xác minh được artifact |
| Signature | Chữ ký thiếu hoặc signer sai | Admission từ chối |
| Registry | Principal không có quyền push | Push bị từ chối |
| Tag immutability | Release tag bị ghi đè | Registry ngăn thay đổi |
| Promotion | Digest staging khác production ngoài quy trình | Không promote |
| Multi-arch | Manifest cho architecture chưa được kiểm tra | Không deploy platform đó |
| Admission | Workload tham chiếu image ngoài allowlist | Bị từ chối |
| Lifecycle | Workload chạy image EOL hoặc bị thu hồi | Cảnh báo và kế hoạch thay thế |
| Runtime mapping | Không biết workload nào chạy digest nào | Inventory được bổ sung và đối chiếu |

### 17.2. Kiểm tra image filesystem

Kiểm tra:

- User mặc định và quyền file.
- Secret, key, credential và file cấu hình nhạy cảm.
- Package manager, shell, compiler và công cụ không cần.
- Package lỗi thời và dependency không được duy trì.
- File setuid/setgid hoặc executable không cần thiết.
- Thư mục có quyền ghi quá rộng.
- Metadata và label có dữ liệu nhạy cảm.
- Entrypoint và command có hành vi không mong muốn.

### 17.3. Kiểm tra chuỗi cung ứng

Xác minh source revision, build identity, dependency materials, SBOM, provenance và signature liên kết với cùng digest. Thử các trường hợp chữ ký sai, issuer không tin cậy, attestation thiếu hoặc source revision không nằm trong policy.

## 18. Giám sát và ứng phó sự cố image

### 18.1. Sự kiện cần ghi

- Image build, tag, push, pull, delete và promotion.
- Digest, platform và source revision.
- Builder identity và pipeline run.
- SBOM, scan và policy result.
- Signature/attestation creation và verification.
- Admission allow/deny.
- Workload deployment, restart và image change.
- Exception, approval và expiration.
- Registry permission và configuration change.

Log không nên chứa secret hoặc nội dung nhạy cảm trong build context. Cần bảo vệ audit log khỏi sửa/xóa trái phép.

### 18.2. Tín hiệu bất thường

- Image production đến từ repository hoặc publisher mới.
- Release tag bị ghi đè hoặc digest thay đổi ngoài quy trình.
- Push image từ developer workstation hoặc runner không được phê duyệt.
- Image được triển khai nhưng không có signature hoặc provenance.
- Một workload chuyển sang digest không có trong release record.
- Base image EOL hoặc có CVE nghiêm trọng nhưng vẫn chạy.
- Registry có pull/push từ principal hoặc địa chỉ bất thường.
- Build job truy cập secret không cần thiết.
- Image chứa package hoặc executable không có trong SBOM.

### 18.3. Khi nghi image bị xâm phạm

1. Xác định repository, digest, tag, platform và thời điểm phát hành.
2. Chặn image khỏi các lần triển khai mới theo admission/registry policy.
3. Tìm tất cả workload đang dùng digest đó.
4. Bảo toàn image, manifest, layer, provenance, SBOM và build log theo quy trình.
5. Xác định source commit, dependency, builder, runner và signing identity liên quan.
6. Kiểm tra image có chứa secret hoặc mã độc hay không.
7. Thu hồi credential và key có thể bị lộ.
8. Build lại từ nguồn đã xác minh trong builder sạch.
9. Quét, ký và xác minh image mới.
10. Thay workload bằng digest đã phê duyệt.
11. Xử lý tag, cache, mirror và image cũ theo chính sách.
12. Rà soát pipeline, registry permission và admission policy để tìm nguyên nhân.

## 19. Những sai lầm thường gặp

- **Dùng tag mutable trong production:** cùng manifest có thể trỏ tới nội dung khác theo thời gian.
- **Chọn base image không được duy trì:** lỗ hổng không được vá và không có owner.
- **Build từ context quá rộng:** secret và file không cần có thể lọt vào layer.
- **Dùng ARG/ENV cho secret:** credential có thể xuất hiện trong metadata, history hoặc log.
- **Xóa secret ở layer sau:** dữ liệu có thể còn trong layer trước.
- **Chạy runtime bằng root:** tăng tác động khi container bị xâm nhập.
- **Giữ compiler và package manager trong runtime:** mở rộng công cụ và package không cần thiết.
- **Tin scanner là đủ:** bỏ qua provenance, signer, runtime mapping và lỗi chưa được nhận diện.
- **Chỉ scan lúc build:** không phát hiện CVE mới công bố sau khi image triển khai.
- **Không tạo SBOM:** khó xác định image nào bị ảnh hưởng khi dependency có lỗ hổng.
- **Không xác minh signature khi deploy:** image đã ký nhưng vẫn có thể bị thay hoặc đến từ signer không tin cậy.
- **Dùng chung registry credential:** một pipeline bị xâm phạm có thể thay image của nhiều ứng dụng.
- **Không bảo vệ build cache:** dữ liệu hoặc output có thể bị poisoning hoặc rò rỉ.
- **Rebuild khác nhau theo môi trường:** không thể bảo đảm staging đã kiểm tra đúng artifact production chạy.
- **Không biết digest đang chạy:** không thể xác định workload nào cần vá hoặc thu hồi.

## 20. Checklist thiết kế và vận hành

Trước khi phát hành container image, hãy kiểm tra:

- [ ] Base image đến từ publisher được phê duyệt và còn hỗ trợ.
- [ ] Base image và dependency được pin bằng version/digest phù hợp.
- [ ] Build context tối thiểu và có .dockerignore.
- [ ] Không có secret trong source, ARG, ENV, layer, metadata hoặc build log.
- [ ] Dockerfile được review và build step dùng nguồn tin cậy.
- [ ] Multi-stage build tách toolchain khỏi runtime khi phù hợp.
- [ ] Runtime image dùng user không đặc quyền.
- [ ] Filesystem và executable permissions được giới hạn.
- [ ] Package, compiler, shell và công cụ không cần được loại bỏ.
- [ ] Dependency có lockfile, nguồn và phiên bản được quản lý.
- [ ] Builder/runner được cô lập và có quyền tối thiểu.
- [ ] Build cache được phân tách và kiểm soát.
- [ ] SBOM được tạo và gắn với image digest.
- [ ] Provenance ghi source, builder, recipe và materials.
- [ ] Image được ký bằng identity/key được bảo vệ.
- [ ] Registry có authentication, authorization và tag protection.
- [ ] Vulnerability scan có policy, owner và exception có thời hạn.
- [ ] Cùng digest được promote qua các môi trường.
- [ ] Admission policy xác minh registry, digest, signature và provenance.
- [ ] Runtime inventory cho biết workload nào chạy digest nào.
- [ ] Có quy trình patch, rebuild, rollback và thu hồi image.

## 21. Ví dụ thực hành: phát hành image cho API thanh toán

Giả sử một team phát triển API thanh toán chạy trên Kubernetes. Image được build từ repository nội bộ, push vào private registry và triển khai qua pipeline.

### 21.1. Build

1. Pipeline chạy từ branch/revision đã được bảo vệ.
2. Builder ephemeral nhận source và base image đã pin digest.
3. Build context loại trừ file local, .env, credential và output không cần.
4. Dependency được cài từ registry được phê duyệt và theo lockfile.
5. Multi-stage build chỉ đưa binary và runtime dependency cần thiết vào final image.
6. Final image chạy bằng UID không đặc quyền.
7. Build tạo SBOM, provenance và image digest.

### 21.2. Kiểm tra và phát hành

1. Scanner kiểm tra OS package và application dependency.
2. Policy chặn finding vượt ngưỡng hoặc yêu cầu exception có owner.
3. Signing service ký digest và attestation từ pipeline identity được tin cậy.
4. Image được push vào private registry với release tag bất biến.
5. Release record lưu source commit, digest, SBOM, provenance và scan result.
6. Cùng digest được promote từ staging sang production.

### 21.3. Triển khai

1. Deployment manifest tham chiếu image bằng digest.
2. Admission policy xác minh registry, signature, signer và provenance.
3. Kubernetes chạy container bằng non-root security context và giới hạn quyền runtime.
4. Runtime inventory ghi cluster, namespace, workload và digest.
5. Vulnerability monitoring đối chiếu advisory mới với digest đang chạy.

### 21.4. Kiểm thử

- Pipeline từ pull request không tin cậy không thể lấy signing key hoặc deploy role.
- Build context không chứa secret.
- Image không có shell hoặc package manager nếu runtime không cần.
- Image chạy bằng UID không phải root.
- Digest không được phép thay đổi dưới release tag.
- Image thiếu SBOM hoặc signature bị admission từ chối.
- Workload production chạy đúng digest đã qua staging.
- Khi base image có CVE mới, inventory xác định được các workload bị ảnh hưởng.

Ví dụ này cho thấy container image cần được bảo vệ từ lúc build đến khi runtime sử dụng. Việc xác minh cùng digest, provenance và quyền registry giúp giảm nguy cơ artifact bị thay đổi hoặc đưa vào production ngoài quy trình.

## 22. Tự kiểm tra

1. Image khác container đang chạy như thế nào?
2. Vì sao tag mutable kém tin cậy hơn digest khi triển khai production?
3. Build context rộng có thể làm lộ secret theo cách nào?
4. Vì sao xóa secret trong layer sau không loại bỏ secret khỏi image?
5. Multi-stage build giảm attack surface ra sao?
6. SBOM, provenance và signature cung cấp các bằng chứng khác nhau như thế nào?
7. Vì sao cần quét image định kỳ sau khi đã triển khai?
8. Admission policy cần xác minh những thuộc tính nào trước khi chạy image?
9. Làm thế nào để biết workload nào đang chạy digest có lỗ hổng?

Container image là mắt xích quan trọng giữa source code, dependency, build system, registry và workload runtime. Một quy trình an toàn dùng base image được duy trì, build context tối thiểu, Dockerfile có kiểm soát, secret management đúng cách, dependency có nguồn gốc, SBOM/provenance/signature và registry được bảo vệ. Xác minh digest khi promotion và admission, kết hợp inventory runtime, scan liên tục và quy trình rebuild giúp tổ chức giảm nguy cơ image độc hại hoặc lỗi thời đi vào môi trường cloud production.
