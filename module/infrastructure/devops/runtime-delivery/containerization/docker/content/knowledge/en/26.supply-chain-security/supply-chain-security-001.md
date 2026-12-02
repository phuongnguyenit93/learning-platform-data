# Đánh giá nguồn image và nhà xuất bản

Một nhóm triển khai API bằng Docker Compose và tìm thấy hai image có mô tả gần giống nhau: `nginx` và `some-user/nginx-custom`. Image thứ hai quảng cáo “nhẹ hơn, chạy nhanh hơn” và có nhiều lượt tải. Có thể chọn image thứ hai chỉ nhờ số lượt tải và tên gần giống một dự án nổi tiếng không? **Không.** Image là mã và dữ liệu mà container runtime sẽ sử dụng để tạo tiến trình. Nếu nguồn không đáng tin, image có thể chứa chương trình đã bị thay đổi, dependency độc hại, backdoor, cấu hình yếu, hoặc một phiên bản không còn được vá lỗ hổng.

Trong chuỗi cung ứng Docker, câu hỏi không chỉ là **“image này chạy được không?”**, mà còn là:

- **Ai chịu trách nhiệm xuất bản?** Tài khoản/tổ chức ở registry có thực sự thuộc dự án hoặc nhà cung cấp được kỳ vọng không?
- **Image được xây dựng từ đâu?** Source, commit, Dockerfile, dependencies, CI/builder và các bước phát hành có thể kiểm chứng đến mức nào?
- **Đối tượng nào đã được kiểm tra?** Tag có thể dịch chuyển; cần xác định artifact bằng digest, kiểm tra chữ ký/attestation khi có và đúng trust policy.
- **Image còn được duy trì và phù hợp không?** Lifecycle của runtime/OS, bản vá, CVE, SBOM, kiến trúc CPU, license và lịch phát hành.
- **Rủi ro còn lại được kiểm soát thế nào?** Quyền container, network, secrets, giám sát, cập nhật và khả năng rollback.

Bài nằm trong chương **An toàn chuỗi cung ứng** của module Docker, liên hệ trực tiếp tới Docker Engine, image/layer, Dockerfile, BuildKit, registry, Compose, giới hạn tài nguyên và bảo mật runtime. Mục tiêu là học một **quy trình đánh giá nguồn image và nhà xuất bản có bằng chứng**, phân biệt uy tín/định danh với bảo đảm an toàn, sử dụng công cụ Docker để kiểm tra metadata mà không phải chạy image lạ, và ghi được quyết định cho phép, từ chối hoặc cần kiểm tra thêm trước khi dùng image cho hệ thống.

> **Nguyên tắc:** “Official”, “Verified”, nhiều lượt pull, có chữ ký, có digest và “không thấy CVE” là **những tín hiệu khác nhau**. Không tín hiệu đơn lẻ nào bảo đảm image an toàn tuyệt đối. Một nguồn đáng tin phải được xác minh bằng **định danh, quy trình phát hành, artifact cụ thể và chính sách quản trị rủi ro**.

## 1. Image là một điểm tiếp nhận rủi ro vào hệ thống

### 1.1. Vì sao chọn image khác với tải một thư viện thông thường?

Một Docker/OCI image có thể chứa:

- Filesystem layers: OS packages, JRE/Node/Python runtime, thư viện, binary, shell script.
- Image config: `ENTRYPOINT`, `CMD`, `ENV`, `USER`, working directory, exposed ports, labels, healthcheck.
- Có thể có script khởi động, chương trình chạy dưới UID root hoặc tool chỉnh quyền/volume.
- Các dependency lồng nhau và gói được tải trong lúc build.
- Metadata của một hoặc nhiều kiến trúc (`amd64`, `arm64`), mỗi kiến trúc có thể mang nội dung khác nhau.

Khi chạy container, Docker Engine không “xác thực rằng tác giả là người tốt” chỉ vì image được tải thành công. Image tạo tiến trình với quyền và mount/network mà bạn cấp. Một image nguy hiểm kết hợp `--privileged`, Docker socket hoặc volume chứa credential có thể gây hậu quả lớn.

~~~mermaid
flowchart LR
    P["Publisher / owner"] --> S["Source + dependencies"]
    S --> CI["Build pipeline / BuildKit"]
    CI --> A["Image artifact + digest"]
    A --> R["Registry + repository + tag"]
    R --> D["Pull + policy verification"]
    D --> C["Container runtime"]
    C --> H["Host / VM / network / volumes"]
    ADV["Attacker: account, CI, dependency, tag"] -.-> P
    ADV -.-> S
    ADV -.-> CI
    ADV -.-> R
~~~

Chuỗi tin cậy này có nhiều điểm có thể bị tấn công: giả mạo tài khoản publisher, phụ thuộc bị chiếm quyền, CI runner bị xâm nhập, registry credentials bị lộ, tag bị thay đổi, hay người vận hành chọn nhầm image.

### 1.2. Những rủi ro thường gặp

| Rủi ro | Cơ chế | Cách giảm thiểu chính |
|---|---|---|
| **Typosquatting** | Repository/namespace có tên gần giống dự án nổi tiếng | So chính xác registry, namespace, liên kết từ website chính thức |
| **Publisher impersonation** | Tài khoản giả dùng logo, README, tên gần giống vendor | Xác minh ownership ngoài registry và định danh nhà xuất bản |
| **Account takeover** | Token/MFA của publisher bị lộ; attacker push image mới | MFA, quyền publish tối thiểu, audit và chữ ký/identity policy |
| **Mutable tag** | `:latest` hoặc `:1` bị trỏ sang digest khác | Pin digest, giám sát thay đổi và quy trình update rõ ràng |
| **Compromised build** | CI/builder/secret bị chiếm; artifact khác source được công bố | Provenance, attestation, builder identity, separation of duties |
| **Malicious dependency** | Package/base image hoặc script tải từ nguồn độc hại | Lock/pin, SBOM, kiểm soát nguồn gói, vulnerability/malware checks |
| **Stale image** | Không còn cập nhật base, gói, runtime | Lifecycle policy, lịch kiểm tra và deadline cập nhật |
| **Excessive runtime privilege** | Image chạy root, yêu cầu host mounts/capabilities quá rộng | Least privilege, non-root, read-only rootfs, network isolation |
| **Inadequate incident response** | Không biết các service dùng digest bị thu hồi | Inventory digest → deployment và kế hoạch rollback/rotate |

**Đánh giá image trước khi chạy** làm giảm xác suất đưa artifact không phù hợp vào môi trường, nhưng không thay thế kiểm soát khi container đã hoạt động.

## 2. Đọc chính xác định danh image: registry, namespace, repository, tag, digest

### 2.1. Cấu trúc tham chiếu

Một image reference có thể có dạng:

~~~text
[registry/][namespace/]repository[:tag]
[registry/][namespace/]repository@sha256:<digest>
~~~

Ví dụ:

~~~text
nginx:1.27
docker.io/library/nginx:1.27
docker.io/example-team/api:2.4.0
ghcr.io/example-org/api:2.4.0
registry.example.internal/platform/api:2.4.0
~~~

Các tên tổ chức `example-team`, `example-org` và domain `example.internal` chỉ là ví dụ cấu trúc, **không phải những publisher đã được xác minh**.

Trong Docker CLI truyền thống, tên rút gọn `nginx:1.27` thường được hiểu là repository `nginx` trong namespace `library` của Docker Hub, tức `docker.io/library/nginx:1.27`. Tuy nhiên, **không nên suy ngược** rằng mọi image có tên `nginx` ở một registry hoặc namespace khác đều là Docker Official Image.

### 2.2. Ba khái niệm dễ nhầm

| Khái niệm | Ví dụ | Nó xác định điều gì? | Nó **không** chứng minh |
|---|---|---|---|
| **Registry hostname** | `docker.io`, `ghcr.io` | Nơi lưu và phân phối OCI artifacts | Người xuất bản là vendor mong đợi |
| **Namespace/repository** | `library/nginx`, `team/api` | Đường dẫn/tên artifact trong registry | Code không độc hại; ownership được xác minh độc lập |
| **Tag** | `1.27`, `stable`, `latest` | Bí danh thường do publisher quản lý | Nội dung luôn bất biến |
| **Digest** | `sha256:<64 hex characters>` | Định danh nội dung của manifest hoặc index theo hash | Nội dung được tạo bởi nhà xuất bản uy tín |
| **Image ID** | `sha256:...` trong `docker image inspect .Id` | Thường là digest của image configuration object | Luôn là registry manifest/index digest |

Một tag có thể trỏ tới image/manifest mới. Digest gắn với **nội dung được băm**, nhưng nếu attacker khiến người vận hành **chấp nhận một digest độc hại** ngay từ đầu thì hash đúng vẫn không biến image đó thành đáng tin.

### 2.3. Vì sao nên viết registry và namespace đầy đủ?

Thay vì:

~~~yaml
services:
  gateway:
    image: nginx:1.27
~~~

ở tài liệu lựa chọn nguồn, ghi tường minh:

~~~yaml
services:
  gateway:
    image: docker.io/library/nginx:1.27
~~~

Cách ghi đầy đủ giảm nhầm lẫn khi kiểm kê nguồn. Nhưng production cần **kiểm tra lifecycle phiên bản và pin digest đã phê duyệt**, không coi riêng tag `1.27` là đảm bảo còn được hỗ trợ hoặc an toàn tại thời điểm triển khai.

Đừng “chuẩn hóa” tên không rõ nguồn bằng cách thêm `docker.io/library/` theo phỏng đoán; phải biết image thực đến từ đâu.

## 3. Phân biệt loại nhà xuất bản và tín hiệu tin cậy

### 3.1. Docker Official Images

Docker Hub có chương trình **Docker Official Images**, trong đó nhiều image cơ sở hoặc phần mềm phổ biến được duy trì theo quy trình hợp tác giữa cộng đồng, upstream/vendor và dự án Docker Official Images. Những image này thường được phân phối dưới namespace `library` của Docker Hub và có chỉ báo **Docker Official Image** trong giao diện tương ứng.

Ví dụ tham chiếu để **học cách nhận diện**, không phải khuyến nghị phiên bản mới nhất:

~~~text
docker.io/library/alpine
docker.io/library/nginx
docker.io/library/postgres
~~~

Điều cần làm là kiểm tra **repository cụ thể** và trang nguồn của nó, không chỉ nhận ra tên chung. Một Docker Official Image có thể có nhiều tag, biến thể base, kiến trúc và mức hỗ trợ/lifecycle khác nhau.

**Official không có nghĩa “không có CVE”, “không cần cập nhật” hay “dùng root là an toàn”.** Bạn vẫn phải đánh giá artifact/digest cụ thể, cấu hình vận hành, lỗ hổng và lịch cập nhật.

### 3.2. Docker Verified Publisher

Docker Hub cũng có danh mục **Verified Publisher** cho những tổ chức đã được xác minh danh tính theo cơ chế của nền tảng. Một badge như vậy là **bằng chứng về mối liên hệ của tổ chức với danh tính publisher theo chính sách nền tảng**, không phải lời bảo đảm độc lập rằng:

- Mọi image/tag của tổ chức đều đã được audit mã nguồn.
- Mọi bản phát hành không có lỗ hổng nghiêm trọng.
- Một digest được ký bằng danh tính mà bạn đã phê duyệt.
- Publisher không thể bị compromise sau khi được xác minh.

Nhà cung cấp có thể phát hành image đáng tin cậy ở registry riêng, Docker Hub hoặc registry khác. **Đánh giá một nhà xuất bản ở đúng registry/namespace và repository**, không tự áp dụng badge từ tài khoản A sang tài khoản B có tên giống.

### 3.3. Community images và hình thức bảo trợ khác

Một image cộng đồng **không tự là nguy hiểm**, và một image từ tổ chức lớn **không tự là an toàn**. Tuy nhiên, image community không có liên kết publisher rõ cần được đánh giá kỹ hơn.

Các tín hiệu như lượt pull, số sao, mô tả “production ready”, Docker Sponsored Open Source hoặc một danh hiệu trên registry có thể hữu ích để **tìm kiếm ứng viên**, nhưng không thay thế việc xác minh danh tính, quy trình build, lifecycle và chính sách cập nhật. Các chương trình/badge có thể thay đổi theo nền tảng và phiên bản giao diện.

### 3.4. Registry khác Docker Hub thì kiểm tra thế nào?

Ở GHCR, Amazon ECR, Google Artifact Registry, Azure Container Registry hoặc registry nội bộ, không giả định có cùng badge “Official” hay “Verified Publisher” của Docker Hub.

Thay vào đó, tìm:

1. Website hoặc documentation **chính thức** của dự án/vendor liên kết tới đúng registry/repository.
2. Quyền sở hữu organization/namespace và ai được phép push.
3. Source repository và CI release pipeline liên kết đúng artifact.
4. Metadata/bằng chứng ký, provenance, SBOM, audit log có thể kiểm chứng.
5. Policy của tổ chức về allowed registries, IAM, network và mirror.

**“Image được đặt trong registry nội bộ” không đủ chứng minh an toàn**: nó có thể là một bản mirror được nhập từ nguồn không đáng tin nếu không có quy trình kiểm tra/duyệt nguồn gốc.

## 4. Kiểm tra tính xác thực nhà xuất bản trước khi pull hoặc run

### 4.1. Bắt đầu từ nguồn bạn đã tin cậy

Không nên dùng kết quả search đầu tiên làm nguồn quyết định. Quy trình nên bắt đầu từ:

- Website chính thức hoặc tài liệu phát hành của software/vendor.
- Tổ chức Git/source repository được upstream liên kết.
- Trang registry mà upstream **chỉ định rõ** là nơi phát hành.
- Tài liệu về các tên image/namespace hợp lệ, tag, nền tảng và chính sách hỗ trợ.

Đặc biệt với dự án open source, hãy theo cả chiều:

**Website chính thức → trang container image → registry/repository**, sau đó đối chiếu **registry description → website/source repository**.

Mối liên hệ hai chiều làm giảm nhầm lẫn, nhưng không đủ một mình khi website/CI/registry có thể cùng bị compromise; với workload quan trọng cần thêm ký và provenance.

### 4.2. Những dấu hiệu giả mạo

Ví dụ cấu trúc tên **giả định**, không khẳng định một repository cụ thể là độc hại:

~~~text
docker.io/library/example-service          # ví dụ namespace đã được duyệt
docker.io/example-servlce/example-service  # chữ l thay chữ i
docker.io/example-team-official/service     # thêm "official" vào tên
example-registry.invalid/example/service   # registry lạ
~~~

Khi kiểm tra, nhìn **từng ký tự**, hostname, namespace, repository và publisher. Logo giống nhau, README copy từ upstream hoặc một tag `latest` không phải bằng chứng ownership.

Cẩn trọng hơn với:

- Domain gần giống vendor, ký tự Unicode dễ nhìn nhầm.
- Documentation trỏ qua URL shortener/trang download không chính thức.
- Image yêu cầu cấp `--privileged` hoặc mount Docker socket mà không có lý do rõ ràng.
- Image khuyến nghị tải script từ URL lạ rồi chạy với `sh` lúc startup.
- README cung cấp credential mẫu thật hoặc gợi ý vô hiệu hóa TLS/security policy.
- Đường link source không còn truy cập được hoặc dẫn tới một commit không liên quan release.

### 4.3. Thực hành xác minh identity

| Câu hỏi | Bằng chứng mạnh hơn | Bằng chứng yếu hoặc dễ giả |
|---|---|---|
| Publisher là ai? | Website/directory chính thức liên kết đúng repository; tổ chức registry được xác minh | Tên giống vendor, logo giống |
| Ai có quyền phát hành? | Release policy, IAM/audit, danh tính build/publisher | “Maintained by experts” |
| Image từ source nào? | Commit và build provenance có thể verify | Nhãn `org.opencontainers.image.source` tự khai báo |
| Version có tương ứng release? | Release note, tag/digest mapping, artifact attestation | Một tag đẹp như `stable` |
| Có được duy trì? | Lịch update, response to advisories, hỗ trợ phiên bản | Tổng lượt tải tích lũy |
| Có sửa kịp CVE? | Đánh giá CVE theo digest, advisory/vá cụ thể, SLA | Một lần scan xanh trong quá khứ |

## 5. Dấu hiệu năng lực và kỷ luật duy trì của publisher

### 5.1. Ownership, chính sách và trách nhiệm

Một publisher được đánh giá nghiêm túc nên có thông tin rõ về:

- Đơn vị/cộng đồng chịu trách nhiệm và kênh liên hệ bảo mật.
- Repo source chính thức và quy tắc chấp nhận contributor.
- Quy trình phát hành: ai approve, ai push, cách version hóa và giữ tag/digest.
- Thời hạn hỗ trợ bản OS/runtime, chính sách cập nhật base image.
- Thời gian phản hồi/vá lỗ hổng, quy trình disclosure/incident.
- Cách công bố breaking changes, CVEs, image migrations, việc thu hồi release.
- Kiến trúc hỗ trợ, license, điều khoản sử dụng và export/regulatory requirements nếu áp dụng.

Nếu người xuất bản không công bố hết, đó là một **khoảng trống bằng chứng cần cân nhắc**, không nhất thiết chứng minh gian lận. Mức bằng chứng cần thiết tăng theo mức nhạy cảm của hệ thống.

### 5.2. “Vừa push” có đồng nghĩa đã cập nhật bản vá không?

**Không.** Timestamp “last updated” trên registry có thể là lần push/tag/mirror, không chứng minh dependency đã được nâng cấp. Ngược lại, image không push hôm qua vẫn có thể an toàn hơn image vừa push nhưng chứa library bị lỗi.

Cần đối chiếu:

1. Source commit/bản phát hành cụ thể.
2. Base image và package versions.
3. SBOM/bằng chứng build và advisory của OS/vendor.
4. Kết quả scanning có thời điểm, scope rõ ràng.
5. Chính sách hỗ trợ runtime, ví dụ JDK LTS và distro EOL.
6. Lịch sử xử lý các CVE quan trọng.

Một tag có tên `secure`, `minimal`, `hardened` hay `production` vẫn chỉ là **tên do publisher chọn** nếu không có chứng cứ và định nghĩa bảo mật kèm theo.

### 5.3. Một số câu hỏi khi đánh giá image Java

Với API Java theo mục tiêu module:

- Image dùng JDK hay JRE ở runtime? Có tách builder khỏi runtime bằng multi-stage build không?
- Phiên bản JDK có còn được vendor hỗ trợ và cập nhật bảo mật không?
- Image base có package manager/shell không cần thiết không? Có lý do giữ chúng không?
- Có source, Dockerfile, lockfile, SBOM và digest của bản release không?
- Entrypoint có tải code/script từ Internet khi container start không?
- Runtime có chạy root, yêu cầu capabilities/volume mount quá mức cần thiết không?
- Publisher có lịch vá OpenSSL, glibc/musl, CA certificates, JDK và package khác không?

**Image “ít package hơn” thường giúp giảm bề mặt, nhưng không bảo đảm an toàn hơn** nếu không được bảo trì, thiếu CA certificate đúng cách hoặc làm khó việc cập nhật khẩn cấp.

## 6. Tính toàn vẹn bằng digest: cần nhưng chưa đủ

### 6.1. Tag có thể thay đổi, digest ràng buộc nội dung

Ví dụ minh họa:

~~~text
registry.example.com/team/api:2.4.0
registry.example.com/team/api@sha256:REPLACE_WITH_ACTUAL_DIGEST
~~~

Đường dẫn và digest bên trên **không phải artifact thật**. Digest SHA-256 của OCI manifest hoặc image index là giá trị hash nội dung. Nếu registry trả về manifest không khớp digest đã yêu cầu, client có cơ chế kiểm tra tính toàn vẹn tương ứng thay vì âm thầm chấp nhận nội dung khác.

Nhưng:

- Digest cho biết **nội dung nào**, không cho biết **ai đã tạo nội dung đó**.
- Digest có thể của một **OCI index/manifest list đa kiến trúc** hoặc một **platform-specific manifest**, hai cấp không đồng nhất.
- `docker image inspect .Id` thường là **image configuration digest**, không nhất thiết bằng manifest/index digest ghi trong registry reference.
- Một publisher bị xâm nhập có thể ký hoặc đưa ra một artifact độc hại; cần xác minh identity và provenance theo policy.

### 6.2. Đa kiến trúc và lựa chọn artifact

Một tag như `docker.io/library/alpine:3.21` có thể tham chiếu image index chứa các platform khác nhau, ví dụ `linux/amd64` và `linux/arm64`. Khi pull, Docker thường chọn biến thể phù hợp host/`--platform`.

~~~mermaid
flowchart TD
    TAG["Tag: example/api:2.4.0"] --> IDX["OCI image index digest"]
    IDX --> AMD["linux/amd64 manifest digest"]
    IDX --> ARM["linux/arm64 manifest digest"]
    AMD --> CONFIG1["Image config + layers amd64"]
    ARM --> CONFIG2["Image config + layers arm64"]
~~~

Vì vậy khi kiểm chứng signature/SBOM/provenance, cần biết metadata gắn với **index** hay **manifest platform cụ thể**. Một scan của `linux/amd64` không tự chứng minh biến thể `linux/arm64` được đánh giá đầy đủ.

### 6.3. Pin digest trong Compose

Ví dụ **mẫu cần thay digest hợp lệ trước khi dùng**:

~~~yaml
services:
  api:
    image: "registry.example.com/team/api@sha256:REPLACE_WITH_REAL_64_HEX_DIGEST"
    read_only: true
    cap_drop:
      - ALL
~~~

Pin digest giúp tránh tag âm thầm dịch chuyển trong lúc triển khai. Tuy nhiên:

- Nếu digest chưa được nguồn tin cậy/phê duyệt, pin sai artifact chỉ **cố định sai lầm**.
- Tính bất biến khiến cập nhật bảo mật không tự vào production; phải có **quy trình đề xuất, verify, test và đổi digest**.
- Runtime constraints trong ví dụ cần test app thực; không mặc định mọi image chạy được với read-only/cap-drop-all.
- Khi repository bị xóa hoặc registry mất khả năng phục vụ, pin digest không tự bảo đảm artifact luôn có sẵn; cân nhắc retention và mirror đã kiểm chứng.

### 6.4. Cần ghi lại những digest nào?

Với workload cần kiểm soát chặt:

| Định danh | Ghi ở đâu? | Vì sao? |
|---|---|---|
| Source commit | Release record/CI | Liên hệ source → build |
| Registry/repository đầy đủ | Manifest triển khai/inventory | Phân biệt đúng publisher |
| Tag dùng cho con người | Release record | Theo dõi version dễ hiểu |
| Digest được phê duyệt | Deployment manifest/lockfile | Khóa nội dung được triển khai |
| Platform được deploy | Inventory/CI | Xác định manifest và dependency cụ thể |
| Signature/provenance identity | Verification report | Chứng minh nguồn phát hành theo trust policy |
| SBOM reference | Artifact inventory | Biết package/dependency để truy vết CVE |
| Thời điểm approval/expiration | Security record | Biết cần kiểm tra lại khi nào |

## 7. Chữ ký và attestation: xác minh **ai** phát hành và **cách** build

### 7.1. Signature, digest và provenance khác nhau

- **Digest:** khóa định danh nội dung artifact bằng hash.
- **Digital signature:** chứng cứ mật mã rằng một bên sở hữu khóa/identity nhất định đã ký một nội dung hoặc statement liên quan.
- **Attestation:** một statement về artifact, ví dụ nó được build ở workflow nào, từ source commit nào, bằng builder nào; có thể được ký.
- **Provenance:** thông tin về nguồn và quá trình tạo artifact; cần có cơ chế đối chiếu/kiểm chứng trước khi tin.

Ba lớp này bổ trợ, không thay thế nhau. Một image có hash hợp lệ vẫn có thể do attacker tạo. Một chữ ký hợp lệ từ **khóa không thuộc publisher đã duyệt** cũng không đạt chính sách. Một provenance statement tự khai báo không có bằng chứng về builder/source cũng không nên được tin ngang một attestation được ký bởi identity đáng tin.

### 7.2. Chọn trust anchor trước khi chạy verify

Khi dùng cơ chế như Sigstore Cosign hoặc Notation/Notary Project, cần xác định:

1. **Ai được phép ký image này?** Vendor/team/CI organization cụ thể.
2. **Public key hoặc keyless identity nào được tin cậy?** Khóa lấy qua kênh xác thực, hoặc OIDC issuer và certificate identity được kiểm soát.
3. **Subject của chữ ký là artifact nào?** Digest manifest/index đúng version/platform.
4. **Attestation nào bắt buộc?** Provenance, SBOM, builder identity, source repository, workflow/ref.
5. **Verification fail thì làm gì?** **Chặn deploy** hoặc quy trình ngoại lệ đã phê duyệt; không âm thầm bỏ kiểm tra.
6. **Rotation/revocation** của khóa/identity và công bố compromise được xử lý thế nào?

Không được tạo policy kiểu “chấp nhận bất kỳ chữ ký nào có thể verify bằng khóa mà registry trả về cùng image”. Nếu attacker kiểm soát registry/artifact và cả vị trí cung cấp khóa, họ có thể đưa **artifact và khóa của chính họ**.

### 7.3. Ví dụ lệnh Cosign dưới dạng mẫu

Ví dụ **chỉ để minh họa syntax**, không thể chạy nguyên văn vì file khóa/digest chưa tồn tại:

~~~bash
# Dùng public key publisher đã lấy qua kênh được xác thực.
IMAGE_REF='registry.example.com/team/api@sha256:REPLACE_WITH_64_HEX_DIGEST'
cosign verify --key ./trusted-publisher.pub "$IMAGE_REF"
~~~

Với mô hình **keyless signing**, chính sách thường cần ràng buộc issuer và certificate identity của pipeline được phép (ví dụ identity workflow CI cụ thể), đồng thời xác minh chứng cứ tương ứng:

~~~bash
# MẪU: các giá trị identity/issuer phải lấy từ policy đã phê duyệt.
cosign verify \
  --certificate-identity "EXPECTED_WORKFLOW_IDENTITY" \
  --certificate-oidc-issuer "EXPECTED_OIDC_ISSUER" \
  "$IMAGE_REF"
~~~

**Không thực thi trên sản phẩm thật với identity placeholder.** Cú pháp/flag cụ thể phụ thuộc phiên bản Cosign, hình thức ký và nơi lưu signature; phải đối chiếu tài liệu publisher và công cụ được tổ chức chuẩn hóa.

### 7.4. Vì sao “verify thành công” vẫn chưa phải điểm kết thúc?

Sau khi chữ ký đạt, vẫn cần hỏi:

- Có ký đúng **digest** được triển khai, không phải một tag có thể thay đổi không?
- Identity đã được policy phê duyệt trước khi nhìn thấy chữ ký chưa?
- Có source commit/release workflow đúng kỳ vọng không?
- Build pipeline có kiểm soát dependency, builder và quyền push không?
- Ký lúc release nào, key có bị thu hồi/compromise không?
- Image và dependency có còn được vá bảo mật không?

**Signature xác thực một quan hệ ký**, không phải tự động chứng minh artifact không độc hại hay không chứa CVE.

### 7.5. SLSA và provenance

SLSA cung cấp khung đánh giá mức độ bảo vệ chuỗi build và provenance. Khi xem provenance, tìm những yếu tố như:

| Thành phần | Câu hỏi cần kiểm chứng |
|---|---|
| Source repository | Có đúng repo tổ chức đã phê duyệt? |
| Commit / ref | Có tương ứng release thực và review được? |
| Builder identity | Ai/công cụ nào thực hiện build, có được tin cậy? |
| Workflow / build definition | Có dùng pipeline kiểm soát hoặc bị thay bằng workflow cá nhân? |
| Build inputs / dependencies | Có khóa version và kiểm soát nguồn? |
| Artifact subject | Digest trong attestation có khớp artifact sắp deploy? |
| Signature / issuer | Identity có khớp allowlist/trust policy? |

Không gán một “SLSA level” chỉ dựa trên README nói “built with CI” hoặc một file JSON provenance không được xác minh nguồn phát hành.

## 8. SBOM và vulnerability scanning: bằng chứng về **thành phần**, không phải tác giả

### 8.1. SBOM là gì?

**Software Bill of Materials (SBOM)** là danh mục các thành phần phần mềm trong artifact, thường ở định dạng như **SPDX** hoặc **CycloneDX**. Với Docker image, SBOM có thể mô tả:

- OS packages (apk/apt/rpm, tùy distro).
- JRE/JDK và thư viện.
- Java Maven/Gradle dependencies, Python wheels, npm packages.
- Binary/native libraries và các package bổ sung.
- Version/license/source relationship khi công cụ có thể nhận diện.

SBOM cho phép truy vấn “Những deployment đang dùng package X/version Y?” khi xuất hiện advisory mới. **SBOM không tự chứng minh package an toàn**; nó là inventory với độ bao phủ phụ thuộc cách tạo và nguồn dữ liệu.

### 8.2. Scan CVE cần xét bối cảnh

Một trình quét như Docker Scout hoặc công cụ được tổ chức phê duyệt có thể so dependency/package versions với cơ sở dữ liệu lỗ hổng. Kết quả cần được đánh giá theo:

| Yếu tố | Vì sao quan trọng? |
|---|---|
| **Digest/architecture thực** | Scan nhầm tag/platform có thể không đại diện deployment |
| **Độ mới vulnerability database** | CVE mới có thể xuất hiện sau lần scan gần nhất |
| **Bản vá vendor/backport** | Version string có thể không phản ánh patch đã backport |
| **Reachability/exploitability** | Có package vulnerable không đồng nghĩa đường khai thác luôn reachable |
| **Runtime exposure** | Port/mount/user/capabilities ảnh hưởng mức độ nghiêm trọng thực |
| **Fixed version và EOL** | Không thể vá đầy đủ nếu runtime/distro hết hỗ trợ |
| **False positive/false negative** | Scanner có giới hạn nhận diện package và mapping CVE |

**Một lần scan “0 Critical” không chứng minh publisher đáng tin**, và **một CVE có mặt không tự là bằng chứng image độc hại**. Cần chính sách severity, exploitability, fix availability, thời hạn remediation và ngoại lệ có lý do.

### 8.3. Scan và verify phải theo artifact đã phê duyệt

Trong môi trường có Docker Scout CLI/plugin được cài và cho phép dùng, lệnh minh họa:

~~~bash
# Chỉ chạy trên image đã được tổ chức chấp thuận để phân tích.
docker scout cves docker.io/library/alpine:3.21
~~~

`docker scout` không phải subcommand có sẵn ở mọi bản Docker Engine/Compose. Nó có thể cần plugin, kết nối mạng/đăng nhập và thay đổi theo gói sản phẩm. Nếu không có, dùng scanner đã được công ty phê duyệt, không cài công cụ không rõ nguồn ngay trên host production.

Sau khi scan tag, cần **lưu digest resolved lúc scan** để kết quả khớp artifact deploy. Với bản nhiều architecture, đánh giá từng platform cần vận hành.

### 8.4. SBOM tự khai báo và SBOM có attestation khác nhau

Một file SBOM tải từ README hoặc được publisher gắn vào registry có thể hữu ích nhưng có thể bị thay đổi. Nếu policy yêu cầu tính xác thực, cần kiểm tra attestation/signature gắn đúng subject digest và issuer.

Ngay cả SBOM đã ký cũng có thể **thiếu thành phần** nếu generator không phát hiện static binary, vendored code hoặc runtime dependency. Trust publisher và scan/SBOM là những kiểm tra **độc lập bổ sung**.

## 9. Phân loại mức độ tin cậy và điều kiện từ chối

### 9.1. Gating trước khi chấm điểm

Trước khi xếp hạng image theo điểm, đặt các **điều kiện bắt buộc**. Ví dụ với image production xử lý dữ liệu nhạy cảm:

1. Registry/repository nằm trong allowlist hoặc đã được phê duyệt ngoại lệ.
2. Publisher identity có thể xác minh độc lập và gắn đúng namespace.
3. Có version/digest cụ thể, không triển khai từ tag mutable không được kiểm soát.
4. Có bằng chứng về maintenance và hỗ trợ patch trong thời gian sử dụng.
5. Image không chứa lỗ hổng vượt ngưỡng policy mà không có remediation/exception.
6. Yêu cầu runtime privilege/mount/network không vượt threat model.
7. Có quy trình kiểm tra, log và phản ứng nếu digest bị thu hồi.
8. Các chứng cứ bắt buộc như signature/attestation/SBOM có thể verify nếu chính sách đòi hỏi.

**Nếu một điều kiện bắt buộc không đạt, điểm tổng cao cũng không được dùng để bỏ qua**. Chẳng hạn image có 100 triệu pull nhưng publisher identity không xác minh được vẫn không nên tự động vào production nhạy cảm.

### 9.2. Ma trận đánh giá ứng viên

| Tiêu chí | Bằng chứng mong muốn | Trạng thái đánh giá |
|---|---|---|
| Registry và namespace | Nằm trong allowlist, chính tả chính xác | Đạt / thiếu / không đạt |
| Publisher identity | Liên kết từ official website, xác minh organization | Đạt / thiếu / không đạt |
| Source và release | Repo/commit/release link khớp image | Đạt / thiếu / không đạt |
| Signed digest | Verify signature theo trust anchor đã phê duyệt | Đạt / thiếu / không đạt / không bắt buộc |
| Provenance | Builder/workflow/source đáng tin, subject đúng digest | Đạt / thiếu / không đạt / không bắt buộc |
| SBOM và scan | Quét đúng digest/platform; xử lý CVE theo policy | Đạt / thiếu / không đạt |
| Maintenance | Release/vulnerability response, support window | Đạt / thiếu / không đạt |
| Runtime behavior | Không yêu cầu quyền/mount bất thường, app phù hợp | Đạt / thiếu / không đạt |
| License và sử dụng | Phù hợp policy pháp lý/sử dụng thương mại | Đạt / thiếu / không đạt |
| Incident/rollback | Có người chịu trách nhiệm và kế hoạch ứng phó | Đạt / thiếu / không đạt |

Với môi trường ít nhạy cảm, tổ chức có thể quy định ít điều kiện bắt buộc hơn; với workload điều khiển hạ tầng hoặc chứa dữ liệu khách hàng, chính sách phải chặt hơn. Đây là **khung ra quyết định**, không phải chứng nhận an toàn.

### 9.3. Ba kết quả khả thi

- **APPROVED:** bằng chứng đáp ứng policy; pin digest và ghi phiên bản được duyệt.
- **HOLD / NEEDS EVIDENCE:** có khoảng trống quan trọng; chưa pull/run ở môi trường nhạy cảm, yêu cầu tài liệu/kiểm chứng.
- **REJECTED:** vi phạm hard gate, nguồn giả mạo, yêu cầu đặc quyền không chấp nhận được hoặc publisher bị thu hồi trust mà chưa giải quyết.

Không chuyển từ “không tìm thấy bằng chứng” thành “chắc chắn độc hại”; cũng không tự hạ kết luận “không tìm thấy dấu hiệu xấu” thành “đủ tin cậy”.

## 10. Lab A — Phân tích metadata từ một image phổ biến, không chạy container

Lab dùng `docker.io/library/alpine:3.21` làm **ví dụ kỹ thuật về cách đọc reference và manifest**. Tag này chỉ phục vụ thực hành, **không khẳng định đây là phiên bản Alpine nên chọn cho production ở thời điểm hiện tại**. Với hệ thống thật, chọn bản còn hỗ trợ và đã được security team duyệt.

**Điều kiện:** Docker CLI, Docker Buildx plugin có hỗ trợ `imagetools`, mạng/registry access để xem metadata (nếu chưa có cache), quyền thao tác trong môi trường học. Không cần `docker run`, không chạy script của image, không cấp `--privileged`.

### 10.1. Xác nhận đúng context và công cụ

~~~bash
docker context show
docker version
docker buildx version
~~~

Nếu Buildx không có, bạn có thể quan sát thông tin qua registry UI/CLI được tổ chức phê duyệt, nhưng **không cài ngẫu nhiên plugin từ nguồn lạ** để làm bài lab.

### 10.2. Xem manifest/index ở registry

~~~bash
docker buildx imagetools inspect docker.io/library/alpine:3.21
~~~

Lệnh này truy vấn metadata artifact tại registry; nó **không chạy chương trình chứa trong image**. Output thường cho biết tham chiếu, digest và các platform tương ứng nếu image đa kiến trúc.

Ghi lại:

~~~text
Full reference: docker.io/library/alpine:3.21
Publisher source: kiểm tra thủ công tại website/registry chính thức
Top-level manifest/index digest: ghi giá trị thật từ output
Platforms: liệt kê platform xuất hiện
Đã thực thi image? Không
~~~

Đừng gán digest ngẫu nhiên. Mỗi bài thực hành phải dùng giá trị thực do registry trả về tại thời điểm quan sát và xác minh nguồn repository trước.

### 10.3. Kiểm tra source/publisher thủ công

Mở trang registry của image bằng trình duyệt và làm các bước:

1. Đối chiếu registry `docker.io` và namespace `library`.
2. Kiểm tra chỉ báo Docker Official Image nếu nền tảng hiển thị.
3. Từ trang nguồn/documentation của Docker Official Images, xác minh liên kết tới repo upstream/chính sách build.
4. Tìm các tag và biến thể được hỗ trợ, thời gian/cadence update và EOL của distro.
5. Ghi **URL nguồn chính thức** và **thời điểm kiểm tra** vào review record.
6. Không suy từ tổng lượt pull rằng version `3.21` chắc chắn không có CVE.

Không cần đăng nhập vào website mạo danh hoặc nhập Docker registry token vào các trang kiểm tra không được phê duyệt.

### 10.4. Khi nào có thể pull?

**Chỉ sau khi đã xem xét nguồn và được phép dùng Docker Engine lab**, bạn có thể tải image để đọc metadata cục bộ:

~~~bash
docker pull docker.io/library/alpine:3.21
docker image inspect docker.io/library/alpine:3.21 \
  --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}}'
docker image inspect docker.io/library/alpine:3.21 \
  --format 'repo_digests={{json .RepoDigests}}'
~~~

`docker pull` tải nội dung image; nó **không tự thực thi ENTRYPOINT/CMD**. Dù vậy, việc tải image lạ vẫn tiêu tốn network/disk và có rủi ro supply chain/client riêng. **Không pull image chưa được phê duyệt vào host production chỉ để xem thử**.

Đừng so sánh máy móc `.Id` với digest của image index. `.Id` thường là image config digest; `RepoDigests` phản ánh các tham chiếu repository/digest được ghi nhận cục bộ tùy image store và cách pull.

### 10.5. Đọc metadata nhưng không nhầm với chứng nhận

~~~bash
docker image inspect docker.io/library/alpine:3.21 \
  --format 'user={{.Config.User}}'
docker image inspect docker.io/library/alpine:3.21 \
  --format 'entrypoint={{json .Config.Entrypoint}} cmd={{json .Config.Cmd}}'
docker image inspect docker.io/library/alpine:3.21 \
  --format 'labels={{json .Config.Labels}}'
~~~

Những trường này giúp biết **image khai báo gì**, không chứng minh image an toàn hoặc rằng publisher identity đã được verify. Labels như `org.opencontainers.image.source` có thể được **người build tự khai báo**. Cần kiểm chứng bằng nguồn độc lập hoặc attestation được ký theo trust policy.

## 11. Lab B — Đóng băng reference bằng digest và kiểm tra Compose model

Lab này minh họa quyết định deployment, **không thực thi image mới**. Mục tiêu là ngăn nhầm tag mutable với artifact đã duyệt.

### 11.1. Một bản Compose dễ bị tag drift

~~~yaml
services:
  api:
    image: registry.example.com/team/api:latest
    restart: unless-stopped
~~~

Nếu publisher hoặc attacker cập nhật tag `latest`, deploy sau có thể dùng nội dung khác so với lần trước. `docker compose config` chỉ xác nhận **model đã resolve**, không tự xác thực publisher hay kiểm tra chữ ký.

### 11.2. Dùng biến image reference đã được phê duyệt

~~~yaml
services:
  api:
    image: "${APP_IMAGE:?APP_IMAGE must be set}"
    restart: unless-stopped
~~~

Trong quy trình triển khai, `APP_IMAGE` phải chứa reference với **registry/repository và digest đã duyệt**, ví dụ mẫu:

~~~text
APP_IMAGE=registry.example.com/team/api@sha256:REPLACE_WITH_REAL_64_HEX_DIGEST
~~~

Không chạy file Compose này đến khi có image thật đã được phê duyệt. Cú pháp `:?` giúp lỗi khi biến thiếu hoặc rỗng, **nhưng không tự kiểm tra digest hợp lệ, publisher, chữ ký hay CVE**.

### 11.3. Kiểm tra dạng digest trong CI

Một kiểm tra cấu trúc tối thiểu bằng shell POSIX/GNU grep (minh họa):

~~~bash
# APP_IMAGE đã được CI cấp từ release record tin cậy.
if ! printf '%s\n' "$APP_IMAGE" |
  grep -Eq '@sha256:[0-9a-f]{64}$'; then
  echo "Rejected: image reference must end in a sha256 digest" >&2
  exit 1
fi
~~~

Lệnh này **chỉ xác thực định dạng**, không kiểm tra digest tồn tại hoặc nguồn an toàn. Bước **quan trọng hơn** phải xác minh đúng registry/namespace trong allowlist, signature/attestation identity, policy về SBOM/CVE, platform và approval record.

### 11.4. Render Compose model trước khi deploy

~~~bash
# Chỉ chạy sau khi APP_IMAGE đã được cấp đúng trong môi trường job.
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config --images
~~~

`config --images` in image references theo Compose model, không pull và không thực thi application. Chỉ khi kiểm tra bảo mật độc lập đã **PASS**, job deploy mới được phép thực hiện thao tác kéo image/tạo container.

**Kết luận lab:** pin digest làm artifact rõ ràng, không thay được bước **chọn đúng publisher và kiểm tra chính digest đó**.

## 12. Lab C — So sánh hai ứng viên theo bảng bằng chứng

Bài này có thể làm chỉ bằng tài liệu và metadata trên registry, **không pull/run image**. Giả sử hệ thống cần web gateway và có hai ứng viên *giả định*:

- **Ứng viên A:** repository được liên kết từ website chính thức của phần mềm, có lịch phát hành, maintainer rõ, source/CI và digest.
- **Ứng viên B:** repository tên gần giống, README sao chép, nhiều lượt tải nhưng không có bằng chứng tổ chức sở hữu; giới thiệu rằng “nên chạy privileged để tránh lỗi”.

### 12.1. Ghi bản đánh giá

~~~text
Review ID: IMG-REVIEW-EXAMPLE
Ngày kiểm tra: [ngày thực tế]
Phần mềm / use case: Web gateway trên môi trường staging
Ứng viên: [registry/namespace/repository:tag]
Nguồn chỉ dẫn từ upstream: [URL và cách xác nhận]
Publisher / owner: [tổ chức, kênh xác thực]
Bằng chứng release/source: [repo/commit/workflow]
Digest/index/platform: [giá trị thật]
Signature và identity policy: [đạt / thiếu / không bắt buộc]
SBOM/scan/advisory: [thời điểm, scope và kết quả]
Runtime user/caps/mount yêu cầu: [đánh giá]
Maintenance/EOL: [cửa sổ hỗ trợ và bản vá]
Quyết định: APPROVED / HOLD / REJECTED
Lý do và điều kiện: [giải thích cụ thể]
Người duyệt / ngày rà soát lại: [được phân quyền]
~~~

Bản ghi trong bài là template, **không phải giấy phê duyệt cho bất cứ image thật nào**.

### 12.2. Quyết định mẫu

| Bằng chứng | A | B |
|---|---|---|
| Identity qua upstream | Có thể xác minh | Thiếu |
| Source/release mapping | Có | Không rõ |
| Bằng chứng digest | Có | Chỉ tag mutable |
| Signature/provenance | Có thể kiểm tra theo policy hoặc đã đặt điều kiện bổ sung | Không có bằng chứng |
| Quyền runtime | Không đòi đặc quyền bất thường | Yêu cầu privileged thiếu lý do |
| Kết quả ban đầu | **HOLD/APPROVE có điều kiện sau review CVE** | **REJECT/HOLD theo hard gate về identity/quyền** |

**Không đánh giá A chắc chắn an toàn chỉ vì có source repo.** Vẫn cần scan đúng digest, kiểm tra support window, policy và dữ liệu thực tế. Với B, chưa biết publisher **không đồng nghĩa có bằng chứng mã độc**, nhưng là lý do đủ mạnh để không dùng trong production nhạy cảm.

### 12.3. Nếu một image community là lựa chọn duy nhất

Có thể cần đánh giá ngoại lệ với trách nhiệm rõ ràng:

1. Tìm source và upstream license/security policy.
2. Kiểm tra người duy trì, lịch commit, provenance/builder và quyền release.
3. **Tự build từ source đã review** bằng pipeline đáng tin nếu khả thi; kiểm soát dependencies/base image.
4. Sinh SBOM, scan CVEs/malware bằng công cụ được duyệt.
5. Ký image nội bộ, ghi digest/source commit và provenance của **bản build nội bộ**.
6. Test chức năng và giới hạn runtime quyền/mount/network.
7. Quy định owner, deadline, trigger thay thế và kiểm tra định kỳ.

Tự rebuild vẫn có thể kéo dependency độc hại nếu nguồn và lockfile không kiểm soát; nó là **một cơ chế tăng khả năng kiểm soát**, không tự bảo đảm an toàn.

## 13. Tích hợp gate đánh giá publisher vào CI/CD

### 13.1. Quy trình triển khai có kiểm chứng

~~~mermaid
flowchart TD
    REQUEST["Đề xuất image reference"] --> ID["Đối chiếu registry + publisher identity"]
    ID --> GATE{"Identity và source hợp lệ?"}
    GATE -->|"Không"| REJECT["Từ chối / yêu cầu bằng chứng"]
    GATE -->|"Có"| META["Lấy digest/platform + metadata"]
    META --> SIGN["Verify signature + provenance theo policy"]
    SIGN --> CVE["Kiểm tra SBOM, CVE, license, EOL"]
    CVE --> RISK{"Đạt risk policy?"}
    RISK -->|"Không"| HOLD["HOLD / ngoại lệ có phê duyệt"]
    RISK -->|"Có"| PIN["Ghi digest vào release record"]
    PIN --> TEST["Test runtime hardening + smoke"]
    TEST --> DEPLOY["Compose deploy bằng digest"]
    DEPLOY --> OBS["Theo dõi health, SBOM, advisory, incident"]
~~~

Đây là **quy trình kiến trúc**, không phải chức năng tự động sẵn có trong một lần `docker compose up`. Cần triển khai các bước bằng CI, registry controls, policy engine và công cụ verifier/scanner được tổ chức chọn.

### 13.2. Quy tắc mẫu cho production

| Kiểm soát | Ví dụ policy | Ghi chú |
|---|---|---|
| Allowed registries | Chỉ registry nội bộ và một số public registry được phê duyệt | Registry nội bộ vẫn phải kiểm nguồn mirror |
| Allowed publishers | Danh sách tổ chức/namespace đã xác minh | Tên và ownership phải được review định kỳ |
| Tag/digest | Yêu cầu digest có approval record | Không dựa chỉ vào `latest` |
| Signer identity | Key hoặc OIDC identity cụ thể, được review | Không tin key tùy ý đi cùng image |
| Provenance | Source repo, builder, workflow khớp policy | Không tin provenance tự khai báo không xác thực |
| CVE threshold | Deadline fix/exception theo severity và exploitability | Scan đúng digest/platform và mới |
| EOL | Runtime/OS còn hỗ trợ trong thời gian sử dụng | Có lịch nâng cấp trước deadline |
| Runtime hardening | Non-root, giới hạn mounts, caps, network theo nhu cầu | Không phải kiểm tra thay thế supply chain |
| Revalidation | Khi có CVE/incident, đổi owner/tag/digest hoặc đến hạn review | “Approved” không phải vĩnh viễn |

### 13.3. Không nhầm xác thực registry với xác thực publisher

Đăng nhập registry bằng `docker login` xác thực **client được phép truy cập repository**; nó không tự chứng minh rằng image bạn pull được phát hành bởi nhà cung cấp mong đợi.

Ví dụ:

~~~bash
docker login registry.example.com
docker pull registry.example.com/team/api:2.4.0
~~~

Hai lệnh trên chỉ thể hiện khả năng truy cập registry và nhận image theo reference/policy. Chúng **không tự thực hiện signature/provenance verification theo publisher trust policy**.

Tương tự, một số registry có malware scanning hoặc content retention; cần đọc tài liệu về **cụ thể loại scan, thời điểm, cấu hình và enforcement** trước khi cho rằng mọi image trong registry đều đã qua gate.

### 13.4. Deploy bằng digest vẫn cần kiểm tra runtime

Sau khi gate đạt và chạy một bản image đã được duyệt:

~~~bash
docker compose ps
docker compose images
docker compose config --images
~~~

Đối chiếu image reference/digest của release record với container thực sự chạy, đồng thời xác nhận:

- Healthcheck/readiness hoạt động.
- User không-root và capabilities tối thiểu khi app hỗ trợ.
- Không có Docker socket/host mounts không cần thiết.
- Secret được cấp ngoài image, log không in credential.
- Resource limits, network, volume và grace stop phù hợp.
- Có artifact/digest cũ và quy trình rollback khi cần.

Image có publisher đáng tin vẫn có thể nguy hiểm nếu bạn chạy nó với quyền quá rộng.

## 14. Lưu ý về mirror, cache và registry nội bộ

### 14.1. Một image mirror không tự có nguồn gốc đáng tin

Một nhóm có thể mirror image từ Docker Hub vào registry nội bộ để giảm phụ thuộc mạng, kiểm soát pull và giữ artifact:

~~~text
Nguồn: docker.io/library/example:version
Đích: registry.internal.example/base/example:version
~~~

Đường dẫn minh họa không chỉ ra image thật. Khi mirror:

1. Xác minh source publisher/repository và digest ban đầu.
2. Xác minh signature/attestation theo policy **trước khi nhập**.
3. Ghi lại source reference, source digest, target digest và biến đổi nếu có.
4. Kiểm tra attestation/signatures có được giữ lại/di chuyển hay cần tái ký theo quy trình nội bộ.
5. Scan đúng artifact cuối ở registry đích.
6. Cấm đường push ngoài pipeline vào namespace mirror được tin cậy.

**Tên namespace “base” hoặc “trusted” trong registry nội bộ không đủ làm trust anchor.** Các image mirror từng được duyệt cần được kiểm tra lại khi xuất hiện CVE/compromise mới.

### 14.2. Rebuild khác mirror

- **Mirror/copy OCI artifact:** thường chuyển artifact đã có từ registry nguồn sang đích; phải kiểm tra content/digest, platform và metadata.
- **Rebuild from source:** tạo artifact mới bằng một pipeline khác; digest có thể khác; cần provenance/SBOM/signature **mới**.
- **Rebase/update packages:** nội dung image thay đổi; phải scan/test/sign lại artifact mới.

Đừng giữ nguyên tuyên bố “đã ký bởi upstream” cho một **image đã bị rebuild hoặc thay nội dung**, trừ khi có chứng cứ được verify cho chính digest mới.

### 14.3. Cache không làm tag an toàn

Local image cache hoặc registry proxy cache có thể giúp pull nhanh, nhưng có thể khiến người vận hành tiếp tục dùng artifact cũ hoặc nhầm tag đã đổi. Khi cần cập nhật:

- Xác nhận digest đích trong release record.
- Kiểm tra registry và cache đang trả về artifact nào.
- Không dùng `docker system prune -a --volumes` để “làm mới nguồn” một cách mù quáng.
- Không bỏ digest pin để tránh lỗi cache; điều tra cache/registry đúng lớp.

## 15. Ứng phó khi publisher hoặc image bị compromise

### 15.1. Các tín hiệu cần kích hoạt đánh giá lại

Một approval image cần được xem xét lại khi:

- Nhà xuất bản công bố lộ token/key, tài khoản hoặc registry bị xâm nhập.
- Signature key bị thu hồi hoặc signing identity không còn được tin cậy.
- Tag đã được phê duyệt trỏ sang digest mới ngoài quy trình release.
- Có CVE nghiêm trọng ảnh hưởng dependency của digest đang deploy.
- Maintainer đổi ownership, source repo bị chuyển hoặc release pipeline thay đổi lớn.
- Image bị xóa/thu hồi, publisher ngừng bảo trì hoặc OS/runtime EOL.
- Có dấu hiệu runtime không phù hợp: outbound bất thường, file write lạ, yêu cầu quyền cao.

### 15.2. Quy trình xử lý

1. **Xác định phạm vi:** inventory những service/host/pipeline dùng registry/repository, tag, **digest** và platform.
2. **Ngừng rollout mới** của digest bị nghi ngờ cho đến khi đánh giá.
3. **Bảo toàn bằng chứng:** logs, release records, signatures/provenance, SBOM, timeline, thông tin CI/registry audit theo policy.
4. **Đánh giá tác động:** container đã chạy với user, mounts, network, secrets nào? Những credential nào có thể bị lộ?
5. **Cô lập/khắc phục:** hạn chế network/identity nếu cần; thay artifact tin cậy, patch dependency hoặc rollback theo kế hoạch.
6. **Rotate credentials** khi có khả năng bị lộ; không chỉ pull một image mới rồi coi mọi rủi ro đã biến mất.
7. **Xác minh sau thay đổi:** đúng digest được duyệt, health, log, runtime limits và absence of suspicious behavior theo khả năng.
8. **Cập nhật policy:** cấm/tạm chặn source/digest nếu cần, review trust anchor, rút kinh nghiệm.

**Không xóa toàn bộ images/volumes hoặc chạy prune trên host chung như bước đầu tiên.** Điều đó có thể phá dữ liệu và bằng chứng phục vụ điều tra.

### 15.3. Nếu digest bị thu hồi thì pin digest còn tác dụng gì?

Pin digest vẫn có ích: nó cho biết **đúng artifact nào** đã được triển khai để xác định ảnh hưởng, rollback và so sánh. Nhưng digest pin không tự thu hồi một container đang chạy hoặc vá lỗ hổng; bạn cần **cơ chế revalidation và deployment update**.

### 15.4. Khi nào cần đổi publisher?

Nếu publisher không còn support, có vi phạm trust policy hoặc nguồn gốc không thể xác minh, có thể chuyển sang:

- Image chính thức của upstream/vendor khác được kiểm chứng.
- Image base được tổ chức tự xây và ký từ source/dependency được duyệt.
- Registry nội bộ với pipeline kiểm chứng/quy trình duy trì riêng.

Chuyển publisher có thể thay entrypoint, UID/GID, filesystem layout, package manager, volume ownership, CA certificates và application config. **Cần kiểm thử chức năng và dữ liệu**, không chỉ thay tên image trong Compose.

## 16. Những nhầm lẫn thường gặp khi xem metadata và chứng chỉ

| Dấu hiệu / câu hỏi | Suy luận sai | Cách hiểu đúng |
|---|---|---|
| Docker Hub có nhiều lượt pull | “Image chắc chắn an toàn” | Chỉ là tín hiệu phổ biến; cần identity, provenance, CVE |
| Image có badge Verified Publisher | “Tất cả tag đã được audit” | Badge xác nhận publisher theo chương trình của nền tảng, không đánh giá mọi artifact |
| Image tên `official-xyz` | “Đây là Docker Official Image” | Tên tự đặt; xem registry/namespace và chỉ báo chính thức |
| Reference dùng `sha256` | “Publisher đã được xác minh” | Hash chứng minh nội dung, không chứng minh tác giả |
| Signature hợp lệ | “Mọi người ký đều được tin” | Phải khớp trusted key/identity/issuer của policy |
| Có provenance JSON | “Chắc chắn build từ source đó” | Cần verify signer, subject digest, builder/workflow |
| Có SBOM | “Không có dependency độc hại” | SBOM là inventory, có thể thiếu và không xác nhận ý định |
| Scan báo 0 Critical | “Không còn rủi ro” | Database có thể thiếu CVE, sai platform, lỗi logic/zero-day |
| Image được cập nhật hôm nay | “Đã vá mọi package” | Cần kiểm patch/advisory và artifact cụ thể |
| Image gọn/distroless | “Không thể bị khai thác” | Giảm bề mặt nhưng vẫn cần cập nhật và runtime controls |
| Publisher ở registry nội bộ | “Chắc chắn nguồn nội bộ tin cậy” | Mirror/push pipeline có thể nhập artifact xấu |
| `docker login` thành công | “Publisher là vendor chính thức” | Chỉ xác thực người truy cập registry |
| `docker inspect .Config.Labels` có source URL | “Source đã verify” | Label self-reported; đối chiếu attestation độc lập |
| `docker image inspect .Id` khác digest từ registry | “Image bị giả mạo” | Có thể đang so config digest với manifest/index digest |
| `docker compose up` thành công | “Đã qua security policy” | Compose không tự kiểm tất cả identity/signature/CVE |
| Pull mà không run | “Hoàn toàn không có rủi ro” | Chưa thực thi app, nhưng vẫn tiêu thụ tài nguyên và có client/storage attack surface |
| Tag bất biến theo policy nội bộ | “Không cần digest” | Cần bằng chứng enforcement, audit và khóa artifact rõ ràng |
| Rebuild nội bộ từ public source | “Bảo đảm không có mã độc” | Cần kiểm source, dependency, builder và kết quả build |

## 17. Kiểm soát runtime vẫn quan trọng sau khi chọn đúng nguồn

Đánh giá publisher giúp chọn **artifact có khả năng tin cậy hơn**. Khi chạy, cần kiểm soát **những gì process được làm**.

### 17.1. Ví dụ một số cấu hình giảm quyền

~~~yaml
services:
  api:
    image: "${APP_IMAGE:?APP_IMAGE must be an approved digest}"
    user: "10001:10001"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,nodev,noexec,size=32m
    pids_limit: 128
    mem_limit: 512m
    stop_grace_period: 30s
~~~

**Đây là mẫu policy**, không phải một Compose service có thể áp dụng cho mọi image. Nếu ứng dụng yêu cầu thư mục ghi khác, privileged port hoặc volume, phải thiết kế và kiểm thử. Việc giảm quyền có thể giới hạn hậu quả nếu image có lỗi, nhưng **không thay việc kiểm publisher/source**.

### 17.2. Tránh ngoại lệ không có giới hạn

Nếu image README yêu cầu:

~~~bash
# VÍ DỤ cần xem xét rủi ro, KHÔNG chạy theo quán tính:
docker run --privileged -v /var/run/docker.sock:/var/run/docker.sock IMAGE
~~~

cần hỏi vì sao nó cần điều khiển Docker host và có cách khác không. Với ứng dụng web/worker thông thường, yêu cầu này là một **red flag lớn** trong đánh giá nhà xuất bản và thiết kế runtime.

Không dùng `--privileged` để sửa lỗi install, bind port, log hay file ownership thông thường. Bảo mật nguồn và bảo mật runtime là hai tuyến phòng thủ bổ sung.

### 17.3. Secrets không được đưa vào image

Dockerfile `ARG`/`ENV`, shell history, container inspect và build provenance/log có thể làm lộ credential nếu dùng không đúng. Với BuildKit, dùng secret mounts khi cần credential trong build; khi runtime, dùng Compose secrets/secret manager có quyền phù hợp. Publisher tốt vẫn có thể vô tình phát hành image chứa secret; kiểm tra secret scanning và response policy khi cần.

## 18. Checklist ra quyết định trước khi chọn Docker image

- [ ] Đã xác định đúng **registry/namespace/repository** và software/version cần dùng.
- [ ] Đã đối chiếu namespace từ website/documentation chính thức của upstream/vendor.
- [ ] Đã phân biệt Docker Official Images, Verified Publisher, community/mirror theo tín hiệu thật.
- [ ] Đã kiểm tra ownership, release policy, security contact và thời gian duy trì.
- [ ] Đã ghi lại tag **và digest** của artifact cần deploy, gồm platform liên quan.
- [ ] Đã xác định signature/trust anchor/attestation policy nếu bắt buộc.
- [ ] Đã verify source commit, builder/workflow và subject digest khi có provenance.
- [ ] Đã có SBOM/scan đúng artifact, xử lý CVE và xác nhận runtime/base OS còn hỗ trợ.
- [ ] Đã đánh giá license, compatibility và yêu cầu runtime privileges/mounts/network.
- [ ] Đã ghi người duyệt, ngoại lệ, thời hạn review và cách xử lý khi publisher compromise.
- [ ] Đã chặn tag drift/ngoài allowlist trong pipeline, không dựa chỉ vào README hoặc lượt pull.
- [ ] Đã kiểm tra image signature/digest trước khi **tạo container**, không chỉ sau khi chạy.
- [ ] Đã thiết kế update/revalidation vì pin digest không tự vá bảo mật.
- [ ] Đã chuẩn bị rollback/incident response, inventory deployment và rotation credential.
- [ ] Không pull/run image chưa được duyệt trên host có dữ liệu quan trọng.

Nếu thiếu thông tin cần cho hard gate, trạng thái nên là **HOLD** thay vì tự động APPROVED.

## 19. Bài tập tổng hợp và tự đánh giá

**Tình huống:** một nhóm vận hành Java API trên Docker Compose. CI dùng base image được tải từ Docker Hub và đưa artifact vào registry nội bộ. Nhà phát triển đề xuất chuyển sang một image khác vì nhỏ hơn 40% và có nhiều lượt pull. Publisher mới không có liên kết rõ từ upstream, chỉ có tag `latest`, không có provenance được verify và README yêu cầu chạy container với `--privileged` để cấu hình network. Hệ thống xử lý dữ liệu khách hàng, dùng cả `linux/amd64` và `linux/arm64`.

### 19.1. Nhiệm vụ thực hành

| Bước | Minh chứng cần tạo | Câu hỏi cần giải thích |
|---|---|---|
| 1 | Phân tích cấu trúc reference đầy đủ | Registry, namespace, repository, tag/digest là gì? |
| 2 | Đối chiếu publisher từ upstream website | Làm sao biết repository thuộc vendor thật? |
| 3 | Phân biệt Official/Verified/community | Badge đảm bảo điều gì và không đảm bảo điều gì? |
| 4 | Xem manifest/index bằng `imagetools inspect` | Những platform nào tồn tại? Digest index khác manifest ở đâu? |
| 5 | Xem Docker image metadata khi nguồn đã được duyệt | `.Id`, `RepoDigests` và labels có ý nghĩa gì? |
| 6 | Thiết kế yêu cầu verify chữ ký | Public key/OIDC identity nào được phép ký image? |
| 7 | Đề xuất policy provenance | Commit, builder, workflow, subject digest cần khớp gì? |
| 8 | Đánh giá SBOM/CVE/EOL | Vì sao “0 Critical” không thay xác thực publisher? |
| 9 | Đánh giá yêu cầu `--privileged` | Có nên cấp quyền rộng để dùng image nhỏ hơn không? |
| 10 | Đề xuất release gate đa kiến trúc | Cần kiểm tra `amd64`/`arm64` riêng thế nào? |
| 11 | Thiết kế mirror nội bộ | Làm sao giữ source digest và provenance của artifact? |
| 12 | Ghi quyết định APPROVED/HOLD/REJECTED | Bằng chứng nào còn thiếu hoặc vi phạm hard gate? |
| 13 | Lập kế hoạch thay image/rollback | Có ảnh hưởng file layout, UID/GID, volume và database không? |
| 14 | Xây lịch revalidation | Những sự kiện nào làm approval không còn hiệu lực? |

### 19.2. Câu hỏi tự kiểm tra nhanh

- **Chỉ nhìn lượt pull có thể tin một image không?** Không; đó không phải xác minh publisher hoặc security quality.
- **Docker Official Images có đồng nghĩa không có CVE không?** Không; phải đánh giá phiên bản/digest cụ thể.
- **Verified Publisher badge chứng minh điều gì?** Danh tính tổ chức theo chương trình registry, không tự chứng nhận mọi tag an toàn.
- **Một namespace có chữ `official` có đương nhiên là Docker Official Image không?** Không; phải đối chiếu chỉ báo và nguồn chính thức.
- **Tag `latest` có phải digest bất biến không?** Không; tag có thể trỏ sang artifact khác.
- **Pin digest có bảo đảm publisher đúng không?** Không; digest chỉ xác định nội dung.
- **`docker image inspect .Id` có luôn bằng registry manifest digest không?** Không; thường là image configuration digest.
- **Signature verify thành công với khóa bất kỳ có đủ không?** Không; khóa/identity phải nằm trong allowlist/trust policy.
- **Provenance không được ký có đủ chứng minh pipeline không bị giả mạo không?** Không; cần bằng chứng và xác minh nguồn.
- **SBOM có chứng minh code không độc hại không?** Không; nó mô tả thành phần và có thể thiếu.
- **Scan “0 Critical” có nghĩa không còn lỗ hổng không?** Không; có giới hạn dữ liệu, scope, thời gian và zero-day.
- **Registry nội bộ có đồng nghĩa mọi image đã qua kiểm duyệt không?** Không; cần policy nhập/mirror và audit.
- **Pull image có làm chạy ứng dụng của image ngay không?** Không, nhưng vẫn cần cân nhắc nguồn, dung lượng và client/host risk.
- **Đánh giá theo `linux/amd64` có tự bao phủ `linux/arm64` không?** Không; có thể khác packages/layers.
- **Chữ ký có thay CVE scanning không?** Không; các kiểm soát trả lời câu hỏi khác nhau.
- **Image community có phải bị cấm tuyệt đối không?** Không; phụ thuộc bằng chứng và chính sách rủi ro.
- **Image yêu cầu Docker socket/privileged có nên được chấp nhận ngay không?** Không; đó là tín hiệu cần review threat model nghiêm ngặt.
- **Approval của một digest có hiệu lực vĩnh viễn không?** Không; phải revalidate khi có CVE, compromise hoặc hết support.
- **Phát hiện publisher compromise cần làm gì ngoài pull lại image?** Xác định deployment/digest bị ảnh hưởng, cô lập, kiểm tra log, rotate credentials và khôi phục theo incident plan.
- **Điều quan trọng nhất khi chọn image là gì?** Có bằng chứng kiểm chứng được về **nguồn, publisher, artifact cụ thể và khả năng cập nhật/ứng phó rủi ro**.

**Kết luận:** **Đánh giá nguồn Docker image và nhà xuất bản là thiết lập chuỗi tin cậy từ registry/namespace, danh tính publisher, source và pipeline build tới digest được triển khai.** Docker Official Image hoặc Verified Publisher là những tín hiệu quan trọng nhưng không thay thế signature/provenance, SBOM/CVE, lifecycle và kiểm soát runtime. Hãy bắt đầu từ tài liệu upstream, kiểm tra đúng artifact/platform, áp dụng policy với các hard gate rõ ràng, ghi quyết định có bằng chứng và liên tục revalidate. Nhờ vậy Dockerfile, BuildKit, registry và Docker Compose có thể vận hành trên những image có nguồn gốc được quản lý, thay vì đặt niềm tin vào tên gọi hoặc mức độ phổ biến.

## Tài liệu tham khảo

- [Docker Docs — Trusted content on Docker Hub](https://docs.docker.com/docker-hub/image-library/trusted-content/): các chương trình nội dung đáng tin và dấu hiệu publisher trên Docker Hub.
- [Docker Official Images — nguồn định nghĩa và metadata](https://github.com/docker-library/official-images): tập tin định nghĩa, thông tin duy trì và liên kết nguồn của nhiều Docker Official Images.
- [Docker Docs — Building best practices](https://docs.docker.com/build/building/best-practices/): pin base image/digest và quản lý build.
- [Docker Docs — Docker Scout](https://docs.docker.com/scout/): kiểm tra thành phần, rủi ro và chính sách chuỗi cung ứng theo công cụ/phạm vi hỗ trợ.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) và [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): manifest/index, artifact representation và distribution.
- [Sigstore Cosign — Verify signatures](https://docs.sigstore.dev/cosign/verifying/verify/): xác thực chữ ký bằng key hoặc certificate identity theo mô hình đã chọn.
- [Notary Project](https://notaryproject.dev/docs/): công cụ và mô hình chữ ký OCI với Notation.
- [SLSA](https://slsa.dev/): khung đánh giá bảo vệ chuỗi cung ứng và build provenance.
- [SPDX](https://spdx.dev/) và [CycloneDX](https://cyclonedx.org/): các chuẩn SBOM.
- [Docker Docs — Compose file reference](https://docs.docker.com/reference/compose-file/services/): cấu hình reference image và hardening runtime theo service.

Chức năng registry, badge và cách lưu chữ ký/attestation có thể thay đổi theo nền tảng, phiên bản Docker/Buildx và hình thức ký. Với hệ thống thật, áp dụng phiên bản tài liệu của vendor đang dùng và **xác minh trên chính digest, platform, repository cùng identity đã được phê duyệt**, thay vì suy ra mức độ tin cậy chỉ từ một tên image.
