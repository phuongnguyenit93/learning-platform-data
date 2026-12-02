# Luồng CI tạo image, kiểm thử và xuất bản artifact

Một luồng Continuous Integration (CI) tốt biến thay đổi source code thành artifact có thể kiểm chứng, truy vết và triển khai lặp lại. Với ứng dụng chạy trên Kubernetes, artifact thường là container image theo chuẩn OCI; đi kèm có thể là SBOM, kết quả kiểm thử, build provenance và chữ ký số. CI cần xác nhận source hợp lệ, tạo image, kiểm thử chính image sẽ phát hành, kiểm tra lỗ hổng và chính sách, sau đó xuất bản image theo định danh bất biến.

Luồng này kết nối trực tiếp với vòng đời workload trên cluster. Deployment chỉ nên tham chiếu image đã được build và xác minh; staging và production nên dùng cùng một digest để tránh tình trạng mỗi môi trường vô tình chạy một lần build khác nhau. Nếu image được build lại giữa các môi trường, dù cùng source tag, base image hoặc dependency có thể đã thay đổi và tạo ra artifact khác.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần hiểu cách tổ chức pipeline CI từ commit đến artifact, cách kiểm thử image và manifest Kubernetes, cách quản lý registry/credentials, cũng như cách bàn giao artifact đã xác minh cho quy trình triển khai.

## 1. CI nằm ở đâu trong quy trình phát hành?

CI tự động kiểm tra thay đổi code khi có pull request, merge hoặc tạo release. Mục tiêu là phát hiện lỗi sớm và tạo artifact có thể tái lập. Continuous Delivery/Deployment (CD) tiếp nhận artifact đã được CI xác minh, sau đó triển khai lên môi trường đích theo policy.

~~~mermaid
flowchart TD
    A["Commit / Pull request"] --> B["Lint, format, static checks"]
    B --> C["Unit tests và dependency checks"]
    C --> D["Build container image ứng viên"]
    D --> E["Smoke / integration test image"]
    E --> F["Scan image và tạo SBOM"]
    F --> G["Provenance + signature + policy gate"]
    G --> H{"Được phép phát hành?"}
    H -->|"Không"| I["Fail pipeline, lưu báo cáo"]
    H -->|"Có"| J["Publish immutable artifact"]
    J --> K["Ghi digest và metadata"]
    K --> L["CD deploy cùng digest lên staging"]
    L --> M["Acceptance / approval"]
    M --> N["Promote cùng digest lên production"]
~~~

Các bước có thể chạy song song khi không phụ thuộc nhau. Ví dụ lint và unit tests có thể chạy đồng thời; image scan chỉ chạy sau khi image được build; publish release chỉ chạy khi các gate bắt buộc đều thành công.

### 1.1. Source, build artifact và release artifact

Cần phân biệt ba đối tượng:

- **Source revision:** commit hoặc tag Git xác định chính xác mã nguồn đầu vào.
- **Build artifact:** image OCI được tạo từ source, base image, dependency và build configuration.
- **Release artifact:** image đã qua kiểm thử, policy gate và được xuất bản với digest cùng metadata cần thiết.

Một commit có thể tạo nhiều artifact nếu build theo kiến trúc CPU, build argument hoặc cấu hình khác nhau. Ngược lại, một image digest có thể được tham chiếu bởi nhiều tag hoặc môi trường. Vì vậy, commit SHA giúp truy nguồn; digest giúp xác định nội dung image thực tế.

### 1.2. CI không nên có quyền triển khai production mặc định

Pipeline kiểm tra pull request thường chạy code do contributor gửi lên. Nếu pipeline đó có quyền đọc production secrets, ghi registry release hoặc triển khai cluster, mã độc trong pull request có thể đánh cắp credentials.

| Pipeline / identity | Quyền phù hợp |
|---|---|
| Pull request từ nhánh nội bộ | Checkout, lint, test, build tạm; không có production secrets. |
| Pull request từ fork | Kiểm tra source trong môi trường hạn chế; không cấp secret có quyền ghi. |
| Merge vào protected branch | Build candidate và ghi vào candidate repository theo quyền giới hạn. |
| Release tag hoặc protected workflow | Publish/promote artifact đã qua gate; ký và tạo attestation. |
| CD deployment identity | Chỉ cập nhật workload ở namespace/cluster được cấp quyền. |

Không đưa token dài hạn vào log hoặc build argument. Ưu tiên OIDC/workload identity và credentials ngắn hạn; chỉ cấp quyền đọc/ghi đúng repository, namespace hoặc môi trường cần thiết.

## 2. Xác định trigger và quy tắc chạy pipeline

Pipeline cần chạy ở thời điểm có ý nghĩa và gắn với một revision cụ thể.

Các trigger phổ biến:

- Pull request: kiểm tra code, unit tests, policy và manifest.
- Push vào protected branch: build candidate cho commit đã merge.
- Tag release: xác nhận phiên bản và xuất bản artifact.
- Lịch định kỳ: quét lại dependency hoặc image đã phát hành khi có advisory mới.
- Manual approval: cho phép bước promote sang production khi đáp ứng điều kiện tổ chức.

Không nên chỉ dùng tên nhánh làm bằng chứng tin cậy. Cần kiểm tra workflow có thực sự chạy từ protected branch/tag và người nào được quyền tạo hoặc sửa tag. Một tag có thể bị di chuyển nếu Git server không bảo vệ tag; registry tag cũng có thể bị ghi đè nếu không bật immutability.

### 2.1. Pull request và fork

Pull request từ fork có thể chứa code tùy ý. Không chạy script do contributor kiểm soát trong job có secret production. Nếu cần integration test, dùng runner cô lập, quyền mạng giới hạn và credentials chỉ đọc hoặc token dùng một lần.

Với pipeline chạy sau khi merge, kiểm tra lại đúng commit đã được review. Không lấy artifact từ một workflow không đáng tin cậy chỉ vì tên branch hoặc tag trùng khớp.

### 2.2. Tránh pipeline lặp và build không cần thiết

Một thay đổi chỉ sửa tài liệu có thể không cần build image. Có thể dùng path filters hoặc rule để chỉ chạy job liên quan. Tuy nhiên, path filter cần bao gồm Dockerfile, lockfile, build scripts, base image configuration và các file ảnh hưởng artifact.

Khi một job bị retry, cần giữ cùng source revision và build inputs. Nếu dependency hoặc base image dùng tag thay đổi, retry có thể tạo image khác dù commit không đổi.

## 3. Chuẩn bị build context và Dockerfile

Build context là tập file được gửi cho builder. Context quá rộng có thể làm build chậm và vô tình đưa file nhạy cảm vào image. Dùng .dockerignore để loại bỏ những file không cần thiết:

~~~text
.git
.github
.env
.env.*
*.pem
*.key
node_modules
coverage
tmp
dist
*.log
~~~

Danh sách thực tế phải phù hợp dự án. Không loại bỏ file mà build cần, và không xem .dockerignore là cơ chế quản lý secret duy nhất.

### 3.1. Multi-stage build

Multi-stage build tách môi trường compile/test khỏi image runtime. Image cuối chỉ chứa binary hoặc package cần chạy, giúp giảm kích thước và bề mặt tấn công.

Ví dụ minh họa cho ứng dụng Node.js:

~~~dockerfile
FROM node:22-alpine AS build
WORKDIR /src

COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build
RUN npm prune --omit=dev

FROM node:22-alpine AS runtime
ENV NODE_ENV=production
WORKDIR /app

COPY --from=build --chown=node:node /src/package.json ./
COPY --from=build --chown=node:node /src/node_modules ./node_modules
COPY --from=build --chown=node:node /src/dist ./dist

USER node
EXPOSE 8080
CMD ["node", "dist/server.js"]
~~~

Đây là ví dụ cần điều chỉnh theo cấu trúc ứng dụng. Nếu build tạo native module, runtime image phải có thư viện hệ thống tương thích. Nên pin base image theo digest khi cần tái lập chặt chẽ, cập nhật base image theo quy trình bảo mật và tránh dùng tag trôi nổi như latest trong production.

### 3.2. Dependency phải được khóa và truy vết

Dùng lockfile và chế độ cài đặt tái lập như npm ci, pip install theo hash/lock, hoặc công cụ tương đương. Không để build tự chọn phiên bản dependency mới nhất ngoài dự kiến.

Cần lưu thông tin:

- Commit SHA và Git repository.
- Phiên bản builder và build tooling.
- Base image digest.
- Lockfile và dependency versions.
- Build arguments không nhạy cảm.
- Target architecture và platform.
- Thời điểm build và danh tính pipeline.

Nếu build cần credentials để tải package riêng, dùng secret mount của BuildKit hoặc cơ chế secret của builder. Không truyền password/token qua ARG hoặc ENV vì chúng có thể xuất hiện trong metadata hoặc image layer.

## 4. Kiểm tra source trước khi build

Các bước kiểm tra source thường gồm:

| Kiểm tra | Mục tiêu | Ví dụ |
|---|---|---|
| Formatting/lint | Chuẩn hóa code và phát hiện lỗi tĩnh. | ESLint, Ruff, golangci-lint. |
| Type/static analysis | Phát hiện lỗi kiểu và một số lỗi logic trước runtime. | TypeScript compiler, mypy, staticcheck. |
| Unit tests | Kiểm tra đơn vị nhỏ và logic nghiệp vụ. | Jest, pytest, go test. |
| Dependency policy | Phát hiện dependency lỗi thời, license hoặc advisory. | Lockfile audit, SCA scanner. |
| Secret scanning | Phát hiện token/key vô tình commit. | Secret scanner trong CI. |
| Manifest validation | Phát hiện YAML Kubernetes sai schema hoặc policy. | kubeconform, server-side dry-run phù hợp. |

Unit tests thường chạy trước build image để phản hồi nhanh. Tuy nhiên, chúng không thay thế việc test image cuối; image có thể thiếu file, sai user, sai entrypoint hoặc thiếu thư viện runtime dù unit tests thành công.

### 4.1. Test không được phụ thuộc môi trường ngầm

Test cần khai báo dependency và fixture rõ ràng. Nếu test gọi database hoặc message broker, pipeline nên khởi tạo service container/ephemeral dependency có phiên bản cố định và dọn dẹp sau job.

Không dùng dữ liệu production hoặc credentials production trong test. Dữ liệu kiểm thử cần có thể tái tạo và không chứa thông tin cá nhân thật nếu không có cơ chế bảo vệ phù hợp.

### 4.2. Test failure phải làm pipeline thất bại

Không biến test failure thành cảnh báo không chặn phát hành nếu đó là gate bắt buộc. Tránh dùng lệnh kiểu ignore errors hoặc script luôn exit 0 để pipeline xanh giả.

Nếu có flaky test, cần phân loại, ghi nhận owner và thời hạn khắc phục. Retry có thể giúp phân biệt lỗi không ổn định, nhưng không nên retry vô hạn cho đến khi một lần chạy tình cờ thành công.

## 5. Build container image một cách tái lập

Build nên dùng source revision cụ thể, dependency lockfile và base image được kiểm soát. Builder cần có version và cấu hình rõ ràng.

Ví dụ build image ứng viên bằng Docker Buildx:

~~~bash
IMAGE="registry.example.com/team/catalog"
REVISION="$(git rev-parse HEAD)"
CANDIDATE_TAG="candidate-$REVISION"

docker buildx build \
  --platform linux/amd64 \
  --tag "$IMAGE:$CANDIDATE_TAG" \
  --push \
  --metadata-file build-metadata.json \
  --provenance=mode=max \
  --sbom=true \
  .
~~~

Ví dụ này giả định CI đã đăng nhập registry bằng credentials có quyền ghi vào repository candidate. File build-metadata.json có thể chứa trường containerimage.digest để pipeline ghi digest đầy đủ vào image-digest.txt và chuyển cho job verify. Tùy phiên bản Buildx và registry, cách xuất provenance/SBOM và lưu digest có thể khác; cần kiểm tra output của builder và xác nhận attestation thực sự được lưu, không chỉ bật một flag rồi mặc định chúng đã được publish.

### 5.1. Build candidate trước khi phát hành

Một pattern an toàn là push image vào repository candidate/private trước, sau đó test và scan đúng digest. Candidate không được xem là release và không được cluster production tự động pull.

Ưu điểm:

- Có thể pull chính image để smoke/integration test.
- Scan image cuối thay vì chỉ scan source hoặc Dockerfile.
- Lưu digest ngay sau build.
- Khi test thất bại, candidate không được promote.
- Không phải build lại sau khi đã kiểm thử.

Nếu tổ chức yêu cầu chỉ publish sau khi test, có thể build image vào OCI archive hoặc local builder, test image đó rồi push chính artifact đã tạo. Cần bảo đảm bước push không build lại image khác. Với multi-platform image, test từng platform hoặc kiểm tra manifest/index và runtime tương ứng.

### 5.2. Build một lần, tránh phụ thuộc tag mutable

Không dùng tag latest làm định danh release. Tag có thể bị ghi đè hoặc trỏ sang image khác; digest là định danh content-addressed của manifest.

Một reference có dạng:

~~~text
registry.example.com/team/catalog:git-a1b2c3d
registry.example.com/team/catalog:v2.4.1
registry.example.com/team/catalog@sha256:0123456789abcdef...
~~~

Digest thực tế dài đầy đủ theo chuẩn hash. Khi pipeline hoàn tất build, cần lưu digest từ output builder hoặc registry API. Không tự tạo digest từ tên tag hay commit SHA.

### 5.3. Multi-architecture image

Nếu cluster có node amd64 và arm64, image cần chứa manifest list/image index với platform tương ứng. Buildx có thể build nhiều platform:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag "$IMAGE:$CANDIDATE_TAG" \
  --push \
  .
~~~

Digest của image index đại diện tập manifest platform. Khi Pod chạy trên node, runtime chọn manifest phù hợp với architecture. Cần kiểm thử image cho từng kiến trúc; một binary chỉ build cho amd64 có thể khiến container không khởi động trên arm64.

## 6. Kiểm thử chính image được build

Sau build, CI nên pull và chạy image theo digest candidate. Kiểm tra này phát hiện lỗi chỉ xuất hiện khi đóng gói:

- Entrypoint hoặc command sai.
- Thiếu file runtime hoặc certificate.
- UID/GID không có quyền đọc/ghi cần thiết.
- Port không lắng nghe như mong đợi.
- Health endpoint không hoạt động.
- Runtime dependency hoặc shared library bị thiếu.
- Image không chạy trên architecture đích.

Ví dụ:

~~~bash
docker pull "$IMAGE@$DIGEST"

docker run --rm \
  --name catalog-smoke \
  -p 18080:8080 \
  "$IMAGE@$DIGEST"
~~~

Sau khi container chạy, CI gọi health endpoint hoặc test script riêng. Lệnh trên chỉ minh họa khởi chạy; pipeline thực tế cần chạy container ở background, chờ readiness, gửi request kiểm tra rồi dừng container và thu logs khi thất bại.

### 6.1. Smoke test và integration test

Smoke test kiểm tra những điều kiện tối thiểu: process khởi động, health endpoint trả kết quả mong đợi, config bắt buộc được nạp và ứng dụng có thể xử lý một request đơn giản.

Integration test kiểm tra tương tác giữa nhiều thành phần, ví dụ:

- API kết nối database và thực hiện transaction thử.
- Worker nhận và xác nhận message từ broker thử nghiệm.
- Service gọi dependency giả lập hoặc sandbox.
- Ứng dụng xử lý timeout, retry và lỗi dependency theo dự kiến.

Không để test gọi endpoint production hoặc gửi email/thanh toán thật. Dùng mock, sandbox hoặc ephemeral service.

### 6.2. Kiểm thử trong Kubernetes tạm thời

Một số hành vi chỉ xuất hiện khi chạy trong Kubernetes: securityContext, Service DNS, ConfigMap/Secret mount, readiness/liveness probe, NetworkPolicy và resource requests/limits.

CI có thể tạo cluster ephemeral bằng công cụ như kind hoặc môi trường integration chuyên dụng, deploy manifest/Helm chart, chạy test, thu logs/events rồi xóa môi trường. Cần giữ phiên bản Kubernetes test tương thích với cluster mục tiêu.

~~~bash
kubectl apply --dry-run=client -f k8s/
kubectl apply --dry-run=server -f k8s/
~~~

Client-side dry-run chủ yếu kiểm tra cấu trúc phía client. Server-side dry-run gửi request tới API server để kiểm tra schema/admission trong cluster tương ứng; nó cần quyền và môi trường phù hợp. Không thay thế integration test thực tế.

## 7. Quét lỗ hổng và chính sách image

Image cuối có thể chứa package hệ điều hành, thư viện ứng dụng, runtime và binary. Scan source hoặc lockfile không phát hiện được mọi package được đưa vào image. Vì vậy, cần quét image đã build theo digest.

Các nhóm kiểm tra:

- OS packages và CVE.
- Application dependencies.
- Secret hoặc private key vô tình nằm trong layer.
- License và policy sử dụng dependency.
- Image configuration: user, exposed port, entrypoint và metadata.
- Base image có nằm trong danh sách được phê duyệt không.

Ví dụ dùng Trivy:

~~~bash
trivy image \
  --severity HIGH,CRITICAL \
  --exit-code 1 \
  "$IMAGE@$DIGEST"
~~~

Cú pháp và policy cụ thể cần được kiểm tra theo phiên bản scanner. Pipeline nên lưu report dạng JSON/SARIF hoặc định dạng mà hệ thống security dashboard tiếp nhận.

### 7.1. Đặt ngưỡng chặn rõ ràng

Không phải mọi CVE đều có thể khai thác trong ngữ cảnh ứng dụng. Policy có thể xét severity, exploitability, package có được load/runtime sử dụng hay không, network exposure và ngoại lệ đã được phê duyệt.

Nếu có ngoại lệ:

- Ghi CVE/package và image digest bị ảnh hưởng.
- Ghi lý do kỹ thuật và đánh giá rủi ro.
- Có owner chịu trách nhiệm.
- Có thời hạn hết hiệu lực và kế hoạch cập nhật.
- Không dùng ngoại lệ chung cho mọi image hoặc mọi repository.

Không nên tự động bỏ qua mọi finding để pipeline luôn xanh. Cũng không nên dừng phát hành chỉ vì một finding không liên quan mà không có quy trình phân loại và quyết định rủi ro.

## 8. Tạo SBOM, provenance và chữ ký

Image digest xác định nội dung image, nhưng một hệ thống cung ứng phần mềm cần thêm bằng chứng về thành phần và nguồn gốc.

### 8.1. SBOM

Software Bill of Materials (SBOM) liệt kê các thành phần phần mềm trong artifact: package, phiên bản, quan hệ dependency và thông tin license tùy định dạng.

Định dạng phổ biến gồm SPDX và CycloneDX. SBOM có thể được tạo từ source/lockfile và từ image cuối; mỗi cách có góc nhìn khác nhau. Với container image, nên lưu SBOM gắn với digest của image được phát hành.

SBOM giúp:

- Tìm image bị ảnh hưởng khi có CVE mới.
- Kiểm tra package và license.
- Hỗ trợ audit và inventory.
- So sánh dependency giữa các phiên bản.
- Truy vết thành phần được đóng gói.

SBOM không chứng minh image an toàn. Nó là danh mục thành phần; cần kết hợp vulnerability scanning và policy.

### 8.2. Build provenance

Provenance mô tả artifact được tạo ra như thế nào: source repository/revision, builder, build workflow, parameters và materials đầu vào. Attestation có thể liên kết provenance với digest của image.

Provenance hữu ích để trả lời:

- Image này được build từ repository nào?
- Commit nào là đầu vào?
- Workflow và builder nào tạo artifact?
- Base image và dependency materials nào được sử dụng?
- Có phải build từ pipeline được tin cậy không?

Một file JSON do pipeline tự ghi không tự động trở thành provenance đáng tin cậy. Cần định dạng attestation, danh tính builder và chữ ký được hệ thống xác minh.

### 8.3. Chữ ký image

Chữ ký số gắn với digest giúp consumer xác minh artifact đến từ identity được tin cậy và nội dung không bị thay đổi. Có thể dùng Cosign hoặc hệ thống signing tương đương.

Ví dụ minh họa:

~~~bash
cosign sign --yes "$IMAGE@$DIGEST"
cosign verify \
  --certificate-identity-regexp "https://github.com/example-org/example-repo/" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com" \
  "$IMAGE@$DIGEST"
~~~

Các tham số identity và issuer phải khớp hệ thống CI/OIDC thực tế. Không sao chép mẫu identity rồi dùng nguyên trạng trong production. Quyền ký nên được giới hạn cho workflow release được bảo vệ; pull request không tin cậy không được dùng signing identity.

### 8.4. Attestation và xác minh ở phía triển khai

SBOM và provenance có thể được lưu như OCI artifact/attestation liên kết với image digest. CD hoặc admission policy có thể yêu cầu:

- Image được ký bởi identity tin cậy.
- Provenance xuất phát từ repository và workflow được cho phép.
- Source revision nằm trong protected branch/tag.
- SBOM và scan report tồn tại.
- Image không vi phạm policy bảo mật.

Kubernetes không tự xác minh mọi chữ ký OCI chỉ vì manifest có image digest. Cần admission controller hoặc policy integration được cài đặt và cấu hình để thực thi xác minh trước khi Pod được chấp nhận.

## 9. Xuất bản artifact lên registry

Container registry lưu trữ OCI image manifest, layers và có thể lưu artifact liên quan như SBOM, signature hoặc attestation. Registry cần có chính sách truy cập, retention và immutability.

Các bước publish thường gồm:

1. Xác thực với registry bằng credentials ngắn hạn.
2. Push image candidate hoặc release image.
3. Lấy digest do builder/registry trả về.
4. Pull lại image bằng digest và xác minh có thể truy cập.
5. Publish hoặc gắn attestation/SBOM/chữ ký.
6. Lưu metadata và kết quả gate vào hệ thống release.
7. Chỉ cho CD sử dụng digest đã được chấp nhận.

### 9.1. Tag dễ đọc, digest mới là định danh nội dung

Có thể đặt tag theo commit SHA hoặc version:

~~~text
registry.example.com/team/catalog:git-a1b2c3d
registry.example.com/team/catalog:v2.4.1
registry.example.com/team/catalog@sha256:...
~~~

Tag hữu ích cho người đọc và tìm kiếm. Tuy nhiên, tag có thể thay đổi nếu registry cho phép ghi đè. Digest là định danh content-addressed của manifest hoặc image index và phù hợp để pin trong production manifest.

Một registry có thể bật immutable tags cho release repository. Dù vậy, nên lưu digest riêng và deploy bằng digest thay vì chỉ dựa vào tag.

### 9.2. Không publish từ pull request vào release repository

Pull request có thể chạy code chưa được tin cậy. Candidate build từ PR nên nằm trong namespace/repository tách biệt, có retention ngắn và quyền ghi hạn chế. Release repository chỉ nhận artifact từ protected workflow.

Có thể tách:

- Candidate repository cho build/test.
- Release repository cho image đã qua policy.
- Production repository hoặc mirror chỉ đọc cho cluster production nếu cần phân vùng quyền.

Cấu trúc repository phụ thuộc registry và mô hình tổ chức; mục tiêu là giới hạn blast radius nếu credentials candidate bị lộ.

### 9.3. Registry authentication và pull secret

CI dùng credentials để push; node/kubelet dùng credentials để pull private image. Hai quyền này nên tách riêng:

- CI push identity: chỉ ghi repository cần build.
- CD identity: chỉ cập nhật workload và metadata triển khai.
- Node image pull identity: chỉ đọc repository mà workload cần.

Trong Kubernetes có thể dùng imagePullSecrets hoặc cơ chế workload/node identity do nền tảng hỗ trợ. Không nhúng registry password vào image hoặc source repository. Secret phải được bảo vệ, rotate và giới hạn namespace.

## 10. Promotion: cùng một digest qua các môi trường

Sau khi artifact đã được test và ký, staging và production nên chạy cùng digest. Promotion là thay đổi trạng thái tin cậy hoặc quyền sử dụng artifact, không phải build lại từ source.

~~~mermaid
flowchart LR
    A["Source commit"] --> B["Build candidate"]
    B --> C["Candidate digest"]
    C --> D["Tests + scan + SBOM"]
    D --> E["Sign + attest"]
    E --> F["Accepted release digest"]
    F --> G["Deploy staging"]
    G --> H["Acceptance"]
    H --> I["Deploy production"]
~~~

Ví dụ:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: staging
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/team/catalog@sha256:0123456789abcdef...
          ports:
            - containerPort: 8080
~~~

Digest trong ví dụ được rút gọn để minh họa; manifest thực tế phải dùng digest đầy đủ. Production manifest nên tham chiếu cùng digest đã chạy ở staging, trừ khi có quyết định build artifact mới và chạy lại toàn bộ verification.

Nếu cần copy image sang registry khác, dùng công cụ registry-aware giữ nguyên manifest/index và các platform layers. Sau khi copy, xác minh digest đích; một số thao tác retag/copy hoặc registry conversion có thể tạo manifest digest khác. Attestation và signature cũng cần được sao chép hoặc tái phát hành theo quy trình được hỗ trợ.

### 10.1. Cấu hình môi trường không nên làm thay đổi image

Staging và production có thể khác ConfigMap, Secret, replica, resource requests, network policy và endpoint dependency. Các khác biệt này nên được quản lý như cấu hình triển khai, không nên tạo image riêng cho mỗi môi trường chỉ để nhúng URL hoặc credentials.

Giữ image bất biến giúp rollback và audit rõ ràng. Không bake secret hoặc production configuration vào image layer.

### 10.2. Rollback là quay lại artifact đã biết

Khi release mới gây lỗi, rollback nên tham chiếu digest trước đó đã được xác minh. Không dựa vào tag latest hoặc rebuild source cũ vì base image/dependency có thể đã thay đổi.

Cần lưu release history: digest, commit, cấu hình triển khai, thời điểm và người/phê duyệt. Rollback image không tự rollback schema database hoặc dữ liệu; migration cần chiến lược tương thích ngược.

## 11. Ví dụ pipeline CI tổng thể

Mẫu dưới đây là cấu trúc pipeline trung lập nhà cung cấp. Tên job và cú pháp phụ thuộc CI engine, nhưng thứ tự gate và dữ liệu bàn giao nên được giữ nhất quán.

~~~yaml
stages:
  - validate
  - test
  - build-candidate
  - verify-image
  - publish

validate-source:
  stage: validate
  script:
    - ./ci/lint.sh
    - ./ci/check-manifests.sh

unit-tests:
  stage: test
  script:
    - ./ci/unit-tests.sh
    - ./ci/dependency-audit.sh

build-candidate:
  stage: build-candidate
  needs:
    - validate-source
    - unit-tests
  script:
    - ./ci/build-and-push-candidate.sh
  artifacts:
    paths:
      - image-digest.txt
      - build-metadata.json

verify-image:
  stage: verify-image
  needs:
    - build-candidate
  script:
    - ./ci/smoke-test-by-digest.sh
    - ./ci/integration-test-by-digest.sh
    - ./ci/scan-image-by-digest.sh
    - ./ci/generate-sbom.sh
    - ./ci/verify-policy.sh
  artifacts:
    paths:
      - sbom.spdx.json
      - scan-report.json
      - test-report/

publish-release:
  stage: publish
  needs:
    - build-candidate
    - verify-image
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./ci/sign-and-attest.sh
    - ./ci/promote-digest.sh
    - ./ci/write-release-metadata.sh
~~~

Đây là pseudocode có chủ đích; biến CI_COMMIT_REF_PROTECTED và cấu trúc artifacts là ví dụ theo một số CI platform, không phải cú pháp dùng chung. Khi chuyển sang GitHub Actions, GitLab CI hoặc Jenkins, cần ánh xạ needs/dependencies, artifact passing, protected ref và OIDC permissions theo nền tảng thực tế.

### 11.1. Artifact cần truyền giữa các job

Build job nên xuất ít nhất:

- Image repository.
- Full image digest.
- Source commit SHA.
- Build metadata/provenance reference.
- Platform/architecture.
- Builder version và thời điểm build.

Verify job nhận digest từ build job và dùng chính digest đó cho pull, smoke test, integration test và scan. Không tự dựng lại image reference từ tag nếu digest đã có.

Publish job cần kiểm tra gate thành công, protected source và policy. Nó ký/promote đúng digest đã được verify. Không build lại image trong publish job.

### 11.2. Lưu test reports và scan reports

Pipeline nên giữ test reports, coverage, scan report và SBOM theo retention phù hợp. Artifact logs không nên chứa credentials, secret hoặc dữ liệu production.

Khi job thất bại, lưu report cần thiết để debug. Tuy nhiên, không publish image thất bại vào release repository chỉ để tiện kiểm tra; candidate repository có thể giữ artifact tạm với quyền hạn và retention riêng.

## 12. Tối ưu tốc độ mà vẫn giữ tính tin cậy

CI chậm làm giảm tần suất phản hồi và khuyến khích developer bỏ qua test. Có thể tối ưu bằng:

- Cache package manager và build layers.
- Chạy lint/unit tests song song.
- Chỉ build image khi thay đổi ảnh hưởng artifact.
- Tách test nhanh và integration test dài.
- Dùng runner phù hợp CPU/memory/network.
- Giữ dependency mirror gần runner.
- Dùng BuildKit cache theo nhánh và trust boundary.
- Tái sử dụng test service đã được khởi tạo trong job khi phù hợp.

Cache chỉ là dữ liệu tăng tốc, không phải bằng chứng artifact đã được xác minh. Cache từ pull request không tin cậy không nên được dùng để ghi đè cache release nếu có thể làm thay đổi build output. Không cache secret hoặc token.

### 12.1. Reproducible build và deterministic output

Một build tái lập cố gắng tạo cùng output từ cùng inputs. Tính tái lập có thể bị ảnh hưởng bởi:

- Base image tag thay đổi.
- Dependency không pin version.
- Thời gian build hoặc file timestamp được nhúng.
- Build script tải binary từ URL mutable.
- Architecture hoặc compiler version khác.
- Build argument hoặc environment variable khác.
- File không được version control nhưng lọt vào build context.

Không phải mọi build đều tạo digest giống nhau dù source giống nhau. Khi chưa bảo đảm deterministic build, vẫn cần lưu provenance đầy đủ và dùng digest của artifact thực tế làm định danh phát hành.

## 13. Quản lý lỗi và retry trong pipeline

Mỗi job cần có timeout, log và điều kiện retry phù hợp.

| Lỗi | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Unit test fail | Regression trong code hoặc test fixture. | Sửa source/test; không publish release. |
| Build fail | Dockerfile, dependency, builder hoặc build context sai. | Xem log build, lockfile và base image. |
| Registry push denied | Credential hết hạn hoặc thiếu quyền repository. | Kiểm tra identity và quyền ghi đúng scope. |
| Smoke test fail | Entrypoint, config, port hoặc runtime dependency sai. | Chạy image theo digest và thu logs. |
| Image scan fail | Finding vượt policy hoặc scanner không lấy được DB. | Phân loại finding; phân biệt policy violation với scanner outage. |
| SBOM missing | Tool lỗi hoặc artifact không được truyền giữa job. | Kiểm tra job dependency và artifact path. |
| Signature verify fail | Sai identity/issuer, digest khác hoặc attestation không tồn tại. | Đối chiếu digest, OIDC identity và registry artifact. |
| Promote fail | Digest không tồn tại ở đích hoặc quyền copy thiếu. | Kiểm tra registry, manifest platform và permissions. |
| Deploy pull error | Cluster thiếu pull credentials hoặc registry network lỗi. | Kiểm tra imagePullSecret, node identity và registry reachability. |

Không retry vô hạn lỗi xác định như test fail hoặc policy deny. Retry chỉ phù hợp với lỗi tạm thời như registry/network timeout và phải có backoff, giới hạn số lần.

### 13.1. Phân biệt lỗi pipeline và lỗi ứng dụng

Nếu scan job không tải được vulnerability database, điều đó khác với image có CVE vượt ngưỡng. Nếu registry timeout, điều đó khác với credentials bị từ chối. Pipeline cần trả trạng thái và log đủ rõ để operator không bỏ qua security gate chỉ vì hạ tầng CI đang lỗi.

Đối với gate bảo mật bắt buộc, nếu không thể xác minh do scanner hoặc signature service unavailable, policy có thể fail closed và chờ khôi phục. Nếu tổ chức có chế độ break-glass, cần approval, audit, scope và expiry rõ ràng.

## 14. Bàn giao artifact cho Kubernetes

CI nên xuất một release record mà CD có thể đọc. Một record đơn giản có thể chứa:

~~~yaml
release:
  service: catalog-api
  source:
    repository: https://example.com/team/catalog
    revision: a1b2c3d4
  image:
    repository: registry.example.com/team/catalog
    digest: sha256:0123456789abcdef...
    platforms:
      - linux/amd64
      - linux/arm64
  verification:
    unitTests: passed
    integrationTests: passed
    vulnerabilityPolicy: passed
    sbom: sbom.spdx.json
    signature: verified
  build:
    workflow: protected-release
    builder: buildx
~~~

Đây là cấu trúc minh họa, không phải Kubernetes API. Release record cần lưu digest đầy đủ, source revision và liên kết đến reports/attestations. Không đưa credentials hoặc secrets vào record.

CD có thể dùng release record để cập nhật Helm values, Kustomize image reference hoặc Deployment manifest. Cần có policy xác minh digest và signature trước khi áp dụng.

### 14.1. GitOps và image update

Trong mô hình GitOps, CI không nhất thiết có quyền truy cập cluster. CI cập nhật image digest trong repository cấu hình; GitOps controller phát hiện thay đổi và đồng bộ desired state.

Luồng này tách quyền:

- CI build/test/sign/publish image.
- Release automation tạo commit cập nhật digest.
- GitOps controller đọc cấu hình đã review và triển khai.
- Admission policy xác minh image identity/signature.
- Monitoring xác nhận rollout và health.

Không để CI có quyền cluster-admin chỉ để cập nhật một Deployment. Dùng service identity có scope nhỏ hoặc GitOps để giảm quyền trực tiếp.

### 14.2. Rollout và readiness sau deploy

CI thành công không đảm bảo ứng dụng production sẽ hoạt động tốt. Sau khi CD cập nhật digest, cần kiểm tra:

- Deployment rollout hoàn tất.
- Pod được schedule và image pull thành công.
- Startup/readiness probe đạt.
- Service/EndpointSlice có backend Ready.
- Error rate, latency và business metrics nằm trong ngưỡng.
- HPA và resource usage không bất thường.
- Không có crash loop hoặc OOM.

Nếu rollout không đạt, CD có thể dừng rollout, rollback digest hoặc chuyển traffic về phiên bản ổn định theo chiến lược đã định.

## 15. Bảo mật credentials và quyền pipeline

Pipeline là một workload có quyền truy cập source, registry và đôi khi cả cluster. Cần xem pipeline như một thành phần production có threat model riêng.

Các nguyên tắc:

- Dùng token ngắn hạn qua OIDC khi nền tảng hỗ trợ.
- Không lưu credentials trong source, Dockerfile hoặc image layer.
- Tách token pull và push.
- Chỉ protected branch/release workflow có quyền ký hoặc publish.
- Giới hạn runner network access.
- Không chạy code pull request không tin cậy trong runner có secret.
- Rotate credentials và thu hồi ngay khi nghi ngờ bị lộ.
- Giữ audit log cho push, delete, retag, sign và promotion.
- Bảo vệ workflow file và action/plugin dependency.
- Pin action/tool theo version hoặc digest đã review.

Nếu dùng self-hosted runner, runner có thể giữ filesystem, process hoặc credential residue giữa job. Nên dùng runner ephemeral hoặc reset môi trường sau job; tránh chạy PR không tin cậy trên runner chứa secret hoặc kết nối vào mạng quản trị.

## 16. Registry retention và vòng đời artifact

Registry cần policy retention rõ ràng:

- Candidate image có thời hạn ngắn nếu không được promote.
- Release image được giữ theo chính sách rollback và audit.
- Không xóa digest đang được workload hoặc release record tham chiếu.
- Dọn tag cũ nhưng bảo đảm digest cần thiết vẫn có thể pull.
- Lưu SBOM, signature và provenance tương ứng với release.
- Theo dõi storage usage và image pull latency.
- Xác minh backup/replication nếu registry là dependency quan trọng.

Xóa tag không phải lúc nào cũng xóa manifest/layer ngay; garbage collection phụ thuộc registry. Ngược lại, garbage collection có thể làm mất image không còn được tham chiếu nếu retention policy sai. Cần kiểm thử quy trình dọn dẹp trên candidate repository trước.

## 17. Những lỗi thiết kế thường gặp

- **Build lại image cho staging và production:** hai môi trường có thể chạy artifact khác nhau dù cùng source tag.
- **Dùng latest trong Deployment:** khó xác định image thực tế và rollback không đáng tin cậy.
- **Chỉ test source:** không phát hiện lỗi đóng gói, entrypoint, filesystem hoặc runtime dependency.
- **Scan lockfile nhưng không scan image:** bỏ sót package hệ điều hành hoặc binary trong final image.
- **Publish trước khi test và dùng chung repository:** image chưa xác minh có thể bị consumer production kéo nhầm.
- **Không lưu digest:** tag bị ghi đè khiến release không còn truy vết chắc chắn.
- **Đưa secret vào ARG/ENV:** secret có thể rò qua metadata hoặc image layer.
- **Dùng CI token quyền rộng:** một job bị chiếm có thể ghi/xóa image hoặc triển khai workload ngoài phạm vi.
- **Ký image từ pull request không tin cậy:** attacker có thể tạo artifact được xem là đáng tin.
- **Tin rằng SBOM chứng minh image an toàn:** SBOM chỉ mô tả thành phần, cần scan và policy.
- **Cho rằng Kubernetes tự verify chữ ký:** cần admission integration hoặc policy controller.
- **Retry test vô hạn:** che giấu flaky test và tạo pipeline xanh giả.
- **Không kiểm thử từng architecture:** image multi-arch có thể chạy được trên một node pool nhưng lỗi trên node pool khác.
- **Không giữ report/provenance:** khó điều tra nguồn gốc và đánh giá ảnh hưởng CVE.
- **Dùng candidate artifact cho production:** bỏ qua bước promote và release gate.
- **Registry cleanup xóa digest đang chạy:** Pod mới hoặc rollback không pull được image.

## 18. Checklist thiết kế CI cho container workload

- [ ] Pipeline gắn với commit SHA và protected ref rõ ràng.
- [ ] Pull request không có quyền truy cập production secrets.
- [ ] Lint, static analysis và unit tests chạy trước publish.
- [ ] Dependency được khóa và build context được kiểm soát.
- [ ] Dockerfile dùng multi-stage và không nhúng secrets.
- [ ] Base image được quản lý phiên bản/digest.
- [ ] Image candidate được build một lần và có digest đầy đủ.
- [ ] Smoke/integration tests chạy trên chính image digest đó.
- [ ] Manifest Kubernetes được validate theo cluster target.
- [ ] Image scan có policy và report lưu lại.
- [ ] SBOM được tạo cho artifact được phát hành.
- [ ] Provenance gắn source revision, builder và build inputs.
- [ ] Chữ ký được tạo bằng identity tin cậy.
- [ ] Release repository chỉ nhận artifact đã qua gate.
- [ ] Staging và production dùng cùng digest.
- [ ] CD/GitOps chỉ có quyền cần thiết.
- [ ] Admission policy xác minh image theo yêu cầu.
- [ ] Registry retention giữ artifact cần cho rollback.
- [ ] Rollout health được kiểm tra sau deployment.
- [ ] Có runbook xử lý lỗi build, scan, signing, registry và rollout.

## 19. Câu hỏi tự kiểm tra

1. CI và CD khác nhau ở mục tiêu và quyền truy cập như thế nào?
2. Vì sao pipeline pull request không nên có production secrets?
3. Source revision, build artifact và release artifact khác nhau ra sao?
4. Build context và .dockerignore ảnh hưởng bảo mật image như thế nào?
5. Multi-stage build giúp giảm kích thước và bề mặt tấn công ra sao?
6. Vì sao cần kiểm thử chính image đã build thay vì chỉ chạy unit tests?
7. Digest khác tag image như thế nào và vì sao production nên pin digest?
8. Candidate repository giúp tách image chưa xác minh khỏi release như thế nào?
9. SBOM, provenance và signature trả lời ba câu hỏi nào?
10. Vì sao SBOM không tự chứng minh image an toàn?
11. Làm thế nào đảm bảo staging và production chạy cùng artifact?
12. Khi copy image giữa registry, cần xác minh những gì?
13. Kubernetes cần thành phần nào để enforce chữ ký image trước khi Pod được chấp nhận?
14. Vì sao CI không nên có cluster-admin chỉ để cập nhật Deployment?
15. Registry retention có thể ảnh hưởng rollback và rescheduling như thế nào?

Luồng CI tạo image, kiểm thử và xuất bản artifact cần bảo đảm mọi bước gắn với cùng source revision và image digest. Source checks phát hiện lỗi sớm; image tests xác minh gói triển khai thực tế; scan, SBOM, provenance và signature tạo bằng chứng về thành phần và nguồn gốc; registry lưu artifact bất biến; CD triển khai đúng digest đã được chấp nhận. Khi quyền pipeline được giới hạn, artifact được truy vết và promotion không build lại image, quy trình phát hành workload Kubernetes trở nên nhất quán và dễ kiểm soát hơn.

