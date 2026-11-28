# Container scan: quét và kiểm chứng bảo mật container

> Chương: Validation và testing  
> Đề bài: Container scan

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích phạm vi và giới hạn của việc quét bảo mật container image, cấu hình build và workload đang chạy.
- Xác định các lớp rủi ro trong image: hệ điều hành nền, package, thư viện ứng dụng, binary, secret, cấu hình và metadata.
- Tổ chức quét image trong quy trình build, registry, triển khai và vận hành.
- Đọc kết quả scanner, đánh giá mức độ ảnh hưởng theo bối cảnh và xác minh false positive hoặc bản vá backport.
- Thiết lập ngưỡng chặn phát hành, ngoại lệ có thời hạn và quy trình khắc phục.
- Kiểm chứng rằng image đã quét chính là image được triển khai, đồng thời lưu lại bằng chứng và SBOM.

## 1. Container scan là gì?

Container scan là hoạt động phân tích image, các thành phần bên trong image và một số cấu hình liên quan để phát hiện rủi ro bảo mật trước hoặc trong khi workload được triển khai. Tùy công cụ và chế độ quét, kết quả có thể bao gồm lỗ hổng trong package hệ điều hành, thư viện ứng dụng, binary, secret bị lộ, cấu hình image không an toàn, giấy phép phần mềm và thông tin thành phần phục vụ kiểm kê.

Container thường được phân phối dưới dạng image bất biến theo digest. Một image có thể chứa nhiều lớp filesystem, package do nhà cung cấp hệ điều hành quản lý, dependency được cài đặt từ package manager của ngôn ngữ, binary được biên dịch và file do nhóm phát triển thêm. Mỗi thành phần có vòng đời cập nhật và cách nhận diện lỗ hổng khác nhau.

Quét container giúp nhóm phát hiện thành phần dễ bị tấn công trước khi image đi vào production. Nó cũng hỗ trợ kiểm kê phần mềm, ưu tiên vá lỗi, chứng minh quy trình kiểm soát và theo dõi thay đổi giữa các lần build.

Container scan không chứng minh ứng dụng hoàn toàn an toàn. Scanner có thể không phát hiện lỗi logic, lỗi authorization, cấu hình runtime sai, lỗ hổng chỉ xuất hiện khi một chức năng được kích hoạt hoặc hành vi độc hại chưa có chữ ký. Vì vậy, cần kết hợp quét image với kiểm tra cấu hình, kiểm thử ứng dụng, kiểm soát triển khai và giám sát runtime.

## 2. Những gì cần quét

Phạm vi quét nên bao gồm toàn bộ chuỗi tạo và sử dụng container, không chỉ image cuối cùng.

| Đối tượng | Nội dung cần kiểm tra | Ví dụ rủi ro |
|---|---|---|
| Base image | Hệ điều hành, package mặc định, tuổi image, nguồn phát hành | Image nền hết hỗ trợ hoặc có CVE nghiêm trọng |
| OS packages | Package và phiên bản được cài qua apt, apk, dnf hoặc công cụ tương đương | Thư viện hệ thống có lỗ hổng đã công bố |
| Application dependencies | Package npm, pip, Maven, NuGet, Go modules và dependency khác | Thư viện ứng dụng dễ bị khai thác |
| Binary và file | Thành phần nhúng, runtime, executable, file không rõ nguồn | Binary cũ, thành phần không được kiểm kê |
| Secrets | Token, private key, mật khẩu, credential và khóa API | Secret bị lưu trong image hoặc layer |
| Image configuration | User, entrypoint, command, exposed port, metadata | Container chạy bằng root hoặc cấu hình bất thường |
| Build definition | Dockerfile, build context, script, manifest | Cài package không cố định phiên bản, tải artifact không xác minh |
| Orchestration | Pod, Deployment, Job, Helm chart và policy | Privileged container, hostPath hoặc quyền service account quá rộng |
| Registry và artifact | Tag, digest, chữ ký, provenance và quyền truy cập | Image bị thay thế hoặc không xác minh được nguồn gốc |
| Runtime workload | Image đang chạy, drift, process, mount và quyền thực tế | Workload chạy image cũ hoặc có cấu hình khác mong đợi |

Cần phân biệt image scan với runtime security monitoring. Image scan phân tích artifact ở một thời điểm. Runtime monitoring quan sát tiến trình, system call, network, file access và hành vi khi container đang chạy. Hai hoạt động bổ sung cho nhau nhưng không thay thế nhau.

## 3. Xây dựng inventory image và chủ sở hữu

Trước khi quét, lập danh sách image đang được build, lưu trong registry và triển khai. Một image không có owner hoặc không rõ nguồn gốc rất khó được vá và thu hồi đúng lúc.

Mỗi bản ghi inventory nên có:

| Trường | Nội dung |
|---|---|
| Image name | Registry, repository và tên image |
| Tag | Tag phục vụ con người tham chiếu |
| Digest | Định danh bất biến của manifest hoặc image index |
| Owner | Nhóm chịu trách nhiệm ứng dụng và image |
| Base image | Image nền, nhà cung cấp và phiên bản |
| Build pipeline | Workflow hoặc hệ thống tạo artifact |
| Source revision | Commit hoặc phiên bản mã nguồn |
| Target environment | Dev, test, staging hoặc production |
| Platforms | Kiến trúc được build, ví dụ amd64 hoặc arm64 |
| Scan status | Công cụ, thời điểm quét, database scanner và kết quả |
| SBOM | Vị trí, định dạng và digest của danh mục thành phần |
| Exception | Lý do, owner phê duyệt, biện pháp giảm thiểu và ngày hết hạn |

Không dựa vào tag như `latest` để nhận diện artifact. Tag có thể được di chuyển sang digest khác. Báo cáo scan cần gắn với digest để nhóm chứng minh chính xác image nào đã được kiểm tra.

Đối chiếu inventory với registry, cấu hình pipeline và workload đang chạy. Những image không còn được sử dụng cần được xác nhận với owner trước khi xóa; những image không rõ owner cần được phân loại và xử lý theo quy trình quản lý tài sản.

## 4. Các loại phát hiện trong container scan

### Lỗ hổng package và thư viện

Scanner đối chiếu tên package, phiên bản và dữ liệu nhận diện thành phần với cơ sở dữ liệu lỗ hổng. Kết quả có thể chỉ ra CVE, mức độ nghiêm trọng, phiên bản bị ảnh hưởng và phiên bản đã sửa nếu có.

Một CVE trong image không đồng nghĩa chắc chắn ứng dụng đang khai thác được lỗ hổng đó. Cần xem xét package có được cài đặt, có được gọi trong runtime, chức năng liên quan có được bật, đường truy cập có thể tới được và môi trường có biện pháp giảm thiểu hay không.

### Secret bị lộ

Secret scanner tìm chuỗi có hình dạng giống credential như API token, private key, password hoặc access key. Phát hiện cần được xử lý như một sự cố tiềm tàng: xác minh nguồn, đánh giá khả năng đã được sử dụng và xoay vòng hoặc thu hồi secret.

Xóa secret khỏi filesystem ở layer cuối không đảm bảo secret biến mất khỏi image. Nếu secret từng được ghi trong một layer trước đó, dữ liệu vẫn có thể tồn tại trong layer lịch sử. Cần loại bỏ nguồn secret khỏi build context, làm mới image từ quy trình sạch và xoay vòng credential đã lộ.

### Cấu hình image và Dockerfile

Một số công cụ kiểm tra cấu hình image hoặc file build để tìm dấu hiệu như:

- Chạy tiến trình bằng root khi không cần.
- Dùng image nền không rõ nguồn hoặc đã hết hỗ trợ.
- Dùng tag thay cho digest trong môi trường cần tái lập.
- Cài công cụ build hoặc package không cần thiết vào image runtime.
- Tải script từ internet và thực thi mà không xác minh nguồn hoặc checksum.
- Không khai báo user, health check hoặc cấu hình cần thiết.
- Copy toàn bộ build context khiến file thừa hoặc secret bị đưa vào image.

Không phải mọi cảnh báo cấu hình đều có cùng mức rủi ro. Cần đối chiếu với cách container được triển khai và yêu cầu vận hành.

### Malware và thành phần không mong muốn

Một số scanner có khả năng dò file hoặc chữ ký malware. Khả năng này phụ thuộc engine, bộ chữ ký và loại artifact. Kết quả sạch không có nghĩa image không chứa mã độc mới hoặc hành vi bất thường. Cần lấy image từ nguồn tin cậy, xác minh chữ ký và theo dõi hành vi runtime.

## 5. Quy trình quét image có thể tái lập

Một quy trình tốt cần xác định được input, phiên bản công cụ, dữ liệu nhận diện, cấu hình policy và digest của artifact.

Quy trình tham khảo:

1. Build image từ commit và build context đã xác định.
2. Ghi lại base image, dependency lockfile, build arguments không nhạy cảm và digest đầu ra.
3. Quét image ngay sau build.
4. Sinh SBOM và lưu báo cáo scan gắn với digest.
5. Đánh giá phát hiện theo policy và bối cảnh triển khai.
6. Chặn phát hành nếu vi phạm ngưỡng đã thống nhất.
7. Ký image và các attestation phù hợp sau khi đạt điều kiện phát hành.
8. Đẩy artifact đã kiểm tra vào registry.
9. Triển khai đúng digest đã được phê duyệt.
10. Quét lại khi có CVE mới hoặc khi image thay đổi; theo dõi image đang chạy.

Quét cần diễn ra đủ sớm để nhà phát triển sửa lỗi trong cùng vòng đời build. Đồng thời, registry và production inventory cần được quét lại vì cơ sở dữ liệu CVE thay đổi sau khi image được phát hành.

## 6. Ví dụ sử dụng scanner

Các ví dụ dưới đây minh họa cách dùng Trivy trong pipeline. Cần kiểm tra phiên bản công cụ, cấu hình tổ chức và cú pháp đúng với bản đang cài trước khi đưa vào pipeline thực tế.

### Quét image

```bash
trivy image --scanners vuln,secret registry.example.com/team/report-api:1.8.2
```

Lệnh này yêu cầu quét lỗ hổng và secret trong image được chỉ định. Dùng digest thay cho tag khi cần đảm bảo báo cáo gắn với artifact bất biến:

```bash
trivy image registry.example.com/team/report-api@sha256:REPLACE_WITH_DIGEST
```

Giá trị digest trong ví dụ phải được pipeline lấy từ kết quả build hoặc registry. Không chép nguyên chuỗi placeholder vào lệnh thực tế.

### Giới hạn mức độ nghiêm trọng

```bash
trivy image --severity HIGH,CRITICAL registry.example.com/team/report-api:1.8.2
```

Lọc kết quả giúp tập trung vào mức độ nghiêm trọng cao, nhưng không nên xóa bỏ báo cáo đầy đủ. Cần giữ toàn bộ kết quả để theo dõi xu hướng, phát hiện mới và đánh giá lại khi bối cảnh thay đổi.

### Quét cấu hình IaC và Kubernetes

```bash
trivy config --severity HIGH,CRITICAL ./deploy
```

Thư mục được quét nên chứa các file cấu hình thực tế như Dockerfile, Kubernetes manifest, Helm chart hoặc Terraform theo loại hỗ trợ của phiên bản scanner. Xác minh các file có được nhận diện và phân tích hay không; một thư mục không được parser hỗ trợ không thể được xem là đã kiểm tra đầy đủ.

### Sinh SBOM

```bash
syft registry.example.com/team/report-api:1.8.2 -o cyclonedx-json=sbom.cdx.json
```

SBOM (Software Bill of Materials) liệt kê các thành phần phần mềm được nhận diện trong artifact. Nó hỗ trợ đối chiếu CVE, kiểm kê dependency và phản ứng khi một thư viện mới bị công bố lỗ hổng.

SBOM không phải chứng nhận image an toàn. Độ đầy đủ phụ thuộc scanner, metadata package, binary và khả năng nhận diện thành phần. Cần lưu định dạng, phiên bản công cụ, thời điểm tạo và digest image tương ứng.

## 7. Đánh giá kết quả và mức độ rủi ro

Không chỉ sắp xếp theo điểm CVSS. Ưu tiên xử lý cần kết hợp nhiều yếu tố:

- Mức độ nghiêm trọng và loại lỗ hổng.
- Có exploit công khai hoặc dấu hiệu khai thác thực tế hay không.
- Thành phần có nằm trong đường thực thi hoặc có thể truy cập từ bên ngoài không.
- Service có quyền truy cập dữ liệu nhạy cảm hoặc quyền đặc biệt không.
- Workload có được expose ra internet hoặc mạng không tin cậy không.
- Có bản vá, bản cập nhật hoặc biện pháp giảm thiểu khả thi không.
- Image đang ở môi trường nào và có bao nhiêu workload sử dụng digest đó.
- Thời gian tồn tại của phát hiện và SLA khắc phục theo chính sách.

Ví dụ, một lỗ hổng nghiêm trọng trong thư viện được gọi qua endpoint công khai cần ưu tiên cao hơn một lỗ hổng trong công cụ build không tồn tại trong image runtime. Tuy nhiên, công cụ build vẫn có thể tạo rủi ro cho pipeline nếu bị khai thác trong quá trình build; không được bỏ qua chỉ vì nó không chạy trong production container.

### Hiểu đúng kết quả scanner

| Trường hợp | Cách đánh giá |
|---|---|
| CVE có bản vá | Xác định phiên bản sửa, nâng cấp và quét lại |
| CVE chưa có bản vá | Đánh giá khả năng khai thác, giảm thiểu, owner và thời hạn |
| Package bị nhận diện sai | Kiểm tra metadata, file và cách scanner nhận diện; gửi bằng chứng để hiệu chỉnh |
| Distro đã backport bản vá | Đối chiếu advisory chính thức của nhà phân phối, phiên bản release và trạng thái package |
| Dependency không được dùng | Xác minh đường thực thi và khả năng kích hoạt; cân nhắc loại bỏ nếu không cần |
| Secret bị phát hiện | Xác minh an toàn, thu hồi/xoay vòng và loại bỏ khỏi nguồn build |
| Image không có package inventory | Xác định scanner có hỗ trợ hệ điều hành hoặc định dạng đó không; bổ sung SBOM và kiểm tra khác |

Một số nhà phân phối backport bản vá mà không đổi phiên bản upstream theo cách scanner mong đợi. Trong trường hợp này, không tự đánh dấu false positive chỉ dựa trên số phiên bản. Dùng advisory của nhà phân phối, package release, changelog và bằng chứng kỹ thuật. Lưu lý do suppression cùng người phê duyệt.

## 8. Chính sách chặn phát hành

Policy scan cần xác định điều kiện pass/fail trước khi pipeline chạy. Ví dụ, tổ chức có thể chặn phát hành khi:

- Có secret thật hoặc private key trong image.
- Có lỗ hổng Critical với bản vá khả dụng vượt quá ngưỡng chấp nhận.
- Image dùng base image hết hỗ trợ hoặc nguồn không được phê duyệt.
- Thiếu owner, SBOM hoặc bằng chứng nguồn gốc theo yêu cầu.
- Image có cấu hình vi phạm baseline bắt buộc.
- Kết quả scan không gắn được với digest artifact sắp triển khai.

Policy cần nêu rõ loại phát hiện, mức độ, điều kiện áp dụng, SLA, người có quyền phê duyệt ngoại lệ và cách hết hạn ngoại lệ. Tránh đặt một ngưỡng chung cho mọi loại workload nếu dữ liệu, mức độ phơi lộ và yêu cầu vận hành khác nhau.

Không nên chặn phát hành chỉ vì mọi cảnh báo Medium đều xuất hiện mà không có quy trình ưu tiên; điều này có thể tạo quá nhiều ngoại lệ và làm giảm hiệu quả kiểm soát. Ngược lại, không được dùng ngưỡng cao để bỏ qua secret hoặc cấu hình có khả năng gây tác động trực tiếp.

## 9. Tích hợp vào CI/CD

Pipeline nên quét artifact sau khi build và trước khi phát hành. Báo cáo cần được lưu như artifact của pipeline và liên kết với commit, build ID, image digest, phiên bản scanner và database.

Ví dụ quy trình dạng logic:

```yaml
stages:
  - build
  - scan
  - package-evidence
  - release

scan-image:
  stage: scan
  script:
    - trivy image --scanners vuln,secret "$IMAGE_DIGEST"
    - trivy config ./deploy
  allow_failure: false

create-sbom:
  stage: package-evidence
  script:
    - syft "$IMAGE_DIGEST" -o cyclonedx-json=sbom.cdx.json
  artifacts:
    paths:
      - sbom.cdx.json
```

Đây là YAML minh họa theo phong cách pipeline; tên stage, biến môi trường, cách truyền digest và cú pháp artifacts phải được điều chỉnh cho hệ thống CI/CD thực tế. Một lệnh scanner trả mã thành công không tự động chứng minh policy đạt nếu công cụ được cấu hình chỉ xuất báo cáo mà không đặt exit code theo ngưỡng. Cần kiểm tra rõ cơ chế exit code, báo cáo và bước quyết định phát hành.

Pipeline cần:

- Dùng runner và scanner được cập nhật, có nguồn cài đặt tin cậy.
- Cập nhật vulnerability database có kiểm soát và lưu phiên bản hoặc thời điểm cập nhật.
- Tránh in token registry hoặc secret vào log.
- Dùng quyền registry tối thiểu cho pull/push.
- Lưu báo cáo và SBOM với thời hạn lưu phù hợp.
- Không cho phép job scan bị bỏ qua âm thầm.
- Dùng digest để liên kết kết quả scan với artifact.
- Giữ kết quả scan đầy đủ kể cả khi policy gate chỉ chặn một số phát hiện.

## 10. Quét registry và image đã phát hành

Một image sạch tại thời điểm build có thể xuất hiện cảnh báo mới khi CVE được công bố sau đó. Vì vậy, cần quét lại các image còn được lưu hoặc đang được triển khai.

Quy trình registry nên:

1. Thu thập danh sách repository, tag, digest và thời điểm push.
2. Xác định digest nào đang được triển khai ở từng môi trường.
3. Quét lại image khi vulnerability database thay đổi hoặc theo lịch.
4. Đối chiếu phát hiện mới với SLA và mức độ phơi lộ.
5. Tạo ticket cho owner và theo dõi đến khi có bản vá hoặc ngoại lệ.
6. Xóa hoặc cách ly image cũ theo chính sách retention và quy trình ứng phó.
7. Kiểm tra quyền push, pull, overwrite tag và xóa artifact.

Không giả định registry scan tự động bao phủ mọi repository hoặc mọi kiến trúc. Kiểm tra trạng thái scan, lỗi parser, image không được hỗ trợ và các digest bị bỏ sót.

## 11. Base image và giảm bề mặt tấn công

Base image ảnh hưởng trực tiếp đến số package, công cụ và thư viện tồn tại trong image cuối. Chọn image nhỏ, tối giản và được duy trì có thể giảm số thành phần cần kiểm kê, nhưng image nhỏ không tự động an toàn.

Thực hành tốt:

- Chọn base image từ nhà cung cấp được phê duyệt và có chính sách cập nhật rõ.
- Ưu tiên phiên bản còn hỗ trợ bảo mật.
- Pin digest khi cần tái lập build và chống thay đổi tag ngoài dự kiến.
- Cập nhật base image theo lịch và khi có advisory quan trọng.
- Dùng multi-stage build để tách toolchain khỏi image runtime.
- Chỉ copy artifact và file runtime cần thiết vào stage cuối.
- Dọn package cache và file tạm trong cùng layer phù hợp; hiểu rằng xóa ở layer sau không xóa dữ liệu ở layer trước.
- Không cài compiler, shell, package manager hoặc debug tool trong image runtime nếu không cần.
- Dùng distroless hoặc image tối giản khi ứng dụng và quy trình vận hành hỗ trợ.

Ví dụ Dockerfile multi-stage:

```dockerfile
FROM golang:1.23 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -o /out/report-api ./cmd/server

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/report-api /report-api
USER nonroot:nonroot
ENTRYPOINT ["/report-api"]
```

Ví dụ chỉ minh họa mẫu multi-stage; cần xác minh tag và digest base image, tương thích runtime, chứng thư CA, timezone, user và yêu cầu thư viện động. Image distroless có ít công cụ debug, do đó phải chuẩn bị logging, health check và phương thức chẩn đoán bên ngoài container.

## 12. Quét secret trong build context và image layer

Secret có thể đi vào image từ nhiều nguồn: file .env, credential trong repository, file cấu hình, build argument, biến môi trường, log build hoặc file được copy nhầm.

Biện pháp phòng ngừa:

- Dùng `.dockerignore` để loại trừ file không cần thiết khỏi build context.
- Không đưa secret vào Dockerfile bằng `ARG` hoặc `ENV` như một phương thức lưu trữ bí mật.
- Dùng BuildKit secret mount hoặc cơ chế secret của builder để cấp secret tạm thời trong bước build khi thực sự cần.
- Không copy thư mục home hoặc toàn bộ repository vào image runtime.
- Kiểm tra mọi layer và build artifact bằng scanner phù hợp.
- Xoay vòng secret đã từng được commit, ghi vào layer hoặc xuất hiện trong log.
- Tách secret runtime khỏi image; cấp qua secret manager hoặc orchestrator có kiểm soát.

Ví dụ `.dockerignore`:

```text
.git
.env
.env.*
*.pem
*.key
secrets/
coverage/
node_modules/
tmp/
```

Danh sách này cần điều chỉnh theo dự án. Không loại trừ nhầm file cần thiết cho build, và không xem .dockerignore là biện pháp duy nhất: secret có thể được đưa vào image qua script hoặc artifact khác.

## 13. Kiểm tra cấu hình khi triển khai

Image scan không thể xác nhận mọi cấu hình Pod hoặc container runtime. Cần quét manifest và kiểm tra admission policy để phát hiện cấu hình làm tăng quyền hoặc mở rộng đường tấn công.

Các cấu hình nên rà soát:

- Container chạy bằng UID không đặc quyền khi có thể.
- `allowPrivilegeEscalation: false`.
- Bỏ Linux capabilities không cần thiết.
- Dùng seccomp profile phù hợp.
- Root filesystem chỉ đọc nếu ứng dụng hỗ trợ.
- Không bật privileged mode nếu không có lý do được phê duyệt.
- Hạn chế hostPath, hostNetwork, hostPID và hostIPC.
- Không mount Docker/container runtime socket vào workload thông thường.
- Giới hạn service account và token tự động mount.
- Thiết lập resource requests/limits và probe phù hợp.
- Hạn chế ingress/egress bằng network policy.

Ví dụ Pod security context:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-api
  namespace: reporting
spec:
  automountServiceAccountToken: false
  containers:
    - name: api
      image: registry.example.com/team/report-api@sha256:REPLACE_WITH_DIGEST
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
        seccompProfile:
          type: RuntimeDefault
```

Đây là ví dụ baseline; thay digest bằng giá trị thực và điều chỉnh volume, user, port cùng quyền theo ứng dụng. Cấu hình cần được kiểm thử trong cluster có policy tương ứng. Scanner manifest không chứng minh admission controller đã áp dụng policy hoặc workload thực tế không bị thay đổi sau triển khai.

## 14. SBOM, chữ ký và provenance

SBOM cung cấp danh sách thành phần của artifact. Nó giúp tổ chức trả lời câu hỏi image nào chứa package bị ảnh hưởng khi có lỗ hổng mới. Định dạng phổ biến gồm SPDX và CycloneDX.

Một hồ sơ phát hành container có thể gắn kết:

- Image digest.
- SBOM và digest của SBOM.
- Báo cáo scan.
- Commit hoặc source revision.
- Build pipeline và builder identity.
- Base image và dependency metadata.
- Chữ ký artifact.
- Provenance/attestation về quy trình tạo artifact.
- Quyết định policy và ngoại lệ đã được phê duyệt.

Chữ ký xác minh nguồn gốc và tính toàn vẹn theo trust policy. Nó không chứng minh nội dung không có lỗ hổng. Provenance mô tả cách artifact được tạo; chất lượng bằng chứng phụ thuộc builder, identity và việc xác minh attestation.

Khi triển khai, admission controller hoặc hệ thống release có thể xác minh chữ ký, provenance và digest được phê duyệt. Không chỉ kiểm tra chữ ký tồn tại; cần xác minh identity người ký, nguồn build, policy và artifact digest khớp với image được chạy.

## 15. Kiểm chứng image được triển khai

Một rủi ro thường gặp là quét một tag nhưng triển khai tag đó sau khi registry đã trỏ sang digest khác. Khi đó, bằng chứng scan không còn chứng minh artifact đang chạy đã được kiểm tra.

Để bảo đảm tính liên tục:

1. Build image và lấy digest từ kết quả build hoặc registry.
2. Quét đúng digest.
3. Lưu report, SBOM và policy decision gắn với digest.
4. Ký artifact hoặc tạo attestation theo quy trình.
5. Release chỉ chấp nhận digest đã qua policy.
6. Manifest triển khai tham chiếu digest, không dựa vào tag có thể thay đổi.
7. Sau triển khai, đối chiếu imageID/digest từ workload với digest đã được phê duyệt.
8. Theo dõi drift và thay đổi ngoài pipeline.

Đối với image multi-architecture, phân biệt image index digest và digest của manifest theo platform. Cần biết scanner đã quét index, từng platform hay chỉ một manifest. Đảm bảo kiến trúc thực tế của node chạy đúng biến thể đã được kiểm tra.

## 16. Xử lý phát hiện và ngoại lệ

Khi scanner phát hiện vấn đề, quy trình xử lý cần có owner, mức ưu tiên, hạn khắc phục và bằng chứng đóng.

| Loại phát hiện | Hành động |
|---|---|
| Critical/High có bản vá | Nâng cấp package hoặc base image, build lại, quét lại và xác minh digest |
| Chưa có bản vá | Đánh giá exploitability, giới hạn exposure, áp dụng mitigation và đặt thời hạn rà soát |
| Secret bị lộ | Thu hồi/xoay vòng, kiểm tra log sử dụng, loại bỏ khỏi nguồn và build lại |
| Cấu hình không an toàn | Sửa Dockerfile/manifest, kiểm thử tương thích và quét lại |
| False positive có bằng chứng | Lưu advisory hoặc bằng chứng package, tạo suppression có owner và hạn rà soát |
| Image không còn dùng | Xác minh không có workload phụ thuộc, sau đó retire theo quy trình |
| Image không rõ nguồn | Cách ly, xác minh nguồn và provenance trước khi sử dụng |

Ngoại lệ cần ghi rõ CVE hoặc rule, digest ảnh hưởng, lý do, đánh giá khả năng khai thác, biện pháp giảm thiểu, người phê duyệt và ngày hết hạn. Không suppression toàn bộ package hoặc repository nếu chỉ một phiên bản hoặc một digest có vấn đề.

Không xóa phát hiện khỏi lịch sử chỉ để làm dashboard xanh. Báo cáo nên phân biệt phát hiện mới, đang xử lý, đã khắc phục, đã xác minh false positive và ngoại lệ còn hiệu lực.

## 17. Kiểm thử hiệu quả của quy trình scan

Cần kiểm thử chính scanner và policy gate để xác nhận chúng phát hiện đúng loại vấn đề, trả trạng thái phù hợp và không cho artifact không đạt đi tiếp.

Các bài kiểm thử có thể thực hiện trong repository hoặc registry thử nghiệm:

- Dùng image kiểm thử có package dễ bị tổn thương đã biết và xác nhận scanner báo đúng CVE.
- Dùng fixture chứa chuỗi secret giả lập, không phải credential thật, để kiểm tra secret detection.
- Dùng Dockerfile/manifest cố ý vi phạm baseline để xác nhận misconfiguration scanner nhận diện.
- Tạo image sạch để xác nhận pipeline không chặn nhầm.
- Thay digest sau bước scan trong môi trường thử nghiệm để xác nhận release gate phát hiện mismatch.
- Mô phỏng scanner không truy cập được database hoặc registry để xác nhận pipeline fail closed theo policy.
- Kiểm tra report có gắn đúng commit, digest, scanner version và thời điểm database.
- Kiểm tra suppression hết hạn được kích hoạt lại.

Không đưa secret thật hoặc malware thật vào môi trường kiểm thử. Dùng fixture được thiết kế riêng và kiểm soát quyền truy cập.

### Ma trận kiểm thử

| Tình huống | Kết quả mong đợi |
|---|---|
| Image có CVE vượt ngưỡng policy | Pipeline chặn release |
| Image có secret giả lập | Phát hiện được, không phát hành |
| Image đạt policy | Pipeline tiếp tục |
| Scanner hoặc vulnerability DB không sẵn sàng | Pipeline báo lỗi rõ và xử lý theo fail policy |
| Tag trỏ sang digest khác sau scan | Release từ chối digest không khớp |
| Image multi-arch | Báo cáo nêu rõ platform đã quét |
| CVE có advisory backport | Có quy trình xác minh và bằng chứng |
| Suppression hết hạn | Phát hiện được đánh giá lại |
| Image đang chạy khác digest được duyệt | Tạo cảnh báo drift hoặc vi phạm policy |

## 18. Chỉ số theo dõi

Một số chỉ số giúp đánh giá chất lượng chương trình container scanning:

- Tỷ lệ image production có owner và digest được kiểm kê.
- Tỷ lệ image đang chạy đã được quét trong cửa sổ thời gian quy định.
- Tỷ lệ image có SBOM gắn với digest.
- Số phát hiện Critical/High còn mở và tuổi trung bình của phát hiện.
- Thời gian trung bình từ lúc công bố CVE đến lúc xác định image bị ảnh hưởng.
- Thời gian từ phát hiện đến khi image đã vá được triển khai.
- Tỷ lệ ngoại lệ quá hạn hoặc thiếu owner.
- Tỷ lệ release có report, SBOM, chữ ký và provenance hợp lệ theo policy.
- Tỷ lệ workload thực tế chạy đúng digest đã được phê duyệt.
- Tỷ lệ scan lỗi hoặc image không được scanner nhận diện.

Không dùng tỷ lệ image “sạch” làm chỉ số duy nhất. Một tổ chức có thể có kết quả sạch giả tạo nếu scanner không hỗ trợ image, database không cập nhật, scan bị bỏ qua hoặc policy suppression quá rộng.

## 19. Tình huống minh họa: phát hiện CVE trong image API

Nhóm phát triển phát hành `report-api` phiên bản 1.8.2. Pipeline quét image theo tag và báo một package hệ điều hành có CVE mức High. Image được triển khai trên Kubernetes ở staging và production.

**Điều tra**

- Xác định digest của image đã build và digest đang chạy.
- Kiểm tra package, phiên bản, base image và advisory của nhà phân phối.
- Xác minh scanner database và thời điểm quét.
- Xem package có bản vá hoặc bản cập nhật base image không.
- Kiểm tra endpoint và quyền của workload để đánh giá mức phơi lộ.

**Khắc phục**

- Cập nhật base image hoặc package lên phiên bản đã sửa.
- Build lại image từ nguồn đã xác định.
- Quét lại đúng digest mới.
- Sinh SBOM và lưu report.
- Kiểm tra policy gate đạt.
- Ký artifact theo quy trình.
- Triển khai digest mới và xác minh imageID trên Pod.
- Theo dõi lỗi ứng dụng và trạng thái rollout.

Nếu nhà phân phối xác nhận đã backport bản vá nhưng scanner vẫn cảnh báo theo phiên bản upstream, nhóm lưu advisory và bằng chứng package release, review suppression có thời hạn và tiếp tục theo dõi cập nhật dữ liệu scanner. Không bỏ qua cảnh báo chỉ vì phiên bản hiển thị có vẻ khác.

## 20. Lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ quét image khi build | CVE mới xuất hiện sau phát hành không được phát hiện | Quét lại registry và inventory workload |
| Chỉ quét tag | Kết quả không gắn chắc chắn với artifact | Gắn report với digest |
| Bỏ qua secret trong layer cũ | Credential có thể vẫn tồn tại trong image | Xóa khỏi nguồn, build lại và xoay vòng |
| Chỉ dựa vào CVSS | Ưu tiên không phản ánh exposure và exploitability | Kết hợp bối cảnh, exploit, quyền và dữ liệu |
| Suppress quá rộng | Che khuất phát hiện mới hoặc image khác | Scope suppression theo rule/digest và có hạn |
| Không kiểm tra scanner lỗi | Pipeline có thể phát hành khi không thực sự quét | Định nghĩa fail policy và quan sát exit code |
| Quét một platform | Bỏ sót biến thể image đang chạy | Quét từng platform hoặc xác minh coverage |
| Chỉ scan image, bỏ manifest | Workload có thể chạy privileged hoặc mount host | Quét IaC và kiểm tra admission/runtime |
| Tin rằng image nhỏ luôn an toàn | Vẫn có thể có package hoặc binary dễ bị tấn công | Quét và kiểm kê như mọi image khác |
| Không lưu SBOM | Khó tìm image bị ảnh hưởng khi có CVE mới | Sinh, lưu và liên kết SBOM với digest |
| Không đối chiếu image runtime | Workload có thể chạy artifact khác báo cáo | Kiểm tra imageID và drift |
| Không có owner | Phát hiện không được xử lý đến hạn | Gắn owner trong inventory và ticket |

## 21. Checklist triển khai

### Inventory và phạm vi

- [ ] Có inventory image, owner, repository, tag và digest.
- [ ] Xác định base image, kiến trúc và môi trường triển khai.
- [ ] Bao gồm OS package, application dependency, binary và secret.
- [ ] Quét Dockerfile, build context và manifest triển khai.
- [ ] Phân biệt image scan với runtime monitoring.

### Công cụ và pipeline

- [ ] Scanner và vulnerability database có nguồn tin cậy và được cập nhật.
- [ ] Scan gắn với digest bất biến.
- [ ] Pipeline xử lý rõ exit code và lỗi scanner.
- [ ] Có policy gate cho secret và phát hiện vượt ngưỡng.
- [ ] Có SBOM và báo cáo lưu cùng artifact.
- [ ] Có chữ ký/provenance và xác minh theo trust policy nếu được yêu cầu.
- [ ] Không để secret xuất hiện trong build log hoặc image layer.

### Xử lý và vận hành

- [ ] Phát hiện có owner, SLA và bằng chứng khắc phục.
- [ ] Ngoại lệ có phạm vi, người duyệt và ngày hết hạn.
- [ ] Registry được quét lại khi có CVE mới.
- [ ] Workload đang chạy được đối chiếu với digest đã duyệt.
- [ ] Có kiểm thử scanner, policy gate và mismatch digest.
- [ ] Có quy trình retire image cũ hoặc không rõ nguồn.
- [ ] Có theo dõi drift và báo cáo định kỳ.

## 22. Bài tập thực hành

**Bài tập 1: Quét image thử nghiệm**

Chọn một image ứng dụng trong môi trường học tập. Quét package và secret, lưu báo cáo cùng digest. Ghi lại scanner version, thời điểm cập nhật database và các giới hạn coverage.

**Bài tập 2: Đọc và ưu tiên phát hiện**

Chọn ba phát hiện khác nhau. Với mỗi phát hiện, ghi CVE hoặc rule, package, phiên bản, mức độ, khả năng khai thác, exposure, bản vá và hành động ưu tiên. Phân biệt phát hiện có bản vá với trường hợp cần mitigation.

**Bài tập 3: Kiểm tra Dockerfile**

Rà soát base image, user, package cài đặt, build context, secret và multi-stage build. Đề xuất thay đổi để giảm thành phần runtime và loại bỏ file không cần thiết.

**Bài tập 4: Kiểm thử policy gate**

Dùng fixture hoặc image kiểm thử được phê duyệt để tạo tình huống pass, fail, scanner unavailable và digest mismatch. Xác nhận pipeline trả trạng thái đúng và lưu đủ bằng chứng.

**Bài tập 5: Truy vết CVE**

Giả lập một CVE mới được công bố trong package phổ biến. Dùng SBOM hoặc inventory để tìm image bị ảnh hưởng, xác định workload đang chạy, owner, phương án vá và bằng chứng xác minh sau triển khai.

**Tiêu chí hoàn thành**

Người học hoàn thành khi có thể quét một image theo digest, giải thích kết quả, phân biệt giới hạn scanner, tạo SBOM, đánh giá phát hiện theo bối cảnh, thiết kế policy gate và xác minh workload chạy đúng artifact đã được kiểm tra.

## Thuật ngữ

- **Container image:** Artifact bất biến được dùng làm mẫu để tạo container.
- **Layer:** Lớp filesystem trong cấu trúc image.
- **Digest:** Định danh nội dung dựa trên hash, dùng để tham chiếu artifact bất biến.
- **CVE:** Mã định danh công khai cho một lỗ hổng đã được ghi nhận.
- **SBOM:** Danh mục thành phần phần mềm có trong artifact.
- **Provenance:** Bằng chứng mô tả nguồn và quy trình tạo artifact.
- **Attestation:** Tuyên bố có cấu trúc kèm bằng chứng về một thuộc tính hoặc bước trong quy trình.
- **Image registry:** Kho lưu trữ và phân phối container image.
- **Multi-stage build:** Cách build dùng nhiều stage để tách công cụ build khỏi image runtime.
- **Backport:** Đưa bản sửa bảo mật vào nhánh phiên bản được nhà phân phối duy trì.
- **False positive:** Cảnh báo không phản ánh lỗ hổng thực tế trong artifact hoặc bối cảnh đã kiểm tra.
- **Runtime monitoring:** Quan sát hành vi của workload khi container đang chạy.

Container scan có giá trị khi kết quả gắn với đúng digest, được đánh giá theo bối cảnh và dẫn tới hành động có owner. Kết hợp inventory, SBOM, policy gate, xác minh nguồn gốc và kiểm tra workload đang chạy giúp nhóm phát hiện sớm thành phần rủi ro và kiểm soát việc đưa image vào môi trường production.

