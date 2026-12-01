# Chuỗi công việc từ checkout, kiểm thử, build đến push image

Pipeline phân phối container image biến mã nguồn đã được kiểm soát phiên bản thành một artifact có thể kiểm tra, truy vết và triển khai lặp lại. Một luồng cơ bản gồm checkout đúng commit, cài dependency, kiểm thử source, build image, kiểm tra image, xác thực với registry rồi push image và ghi nhận digest. Mỗi bước cần dùng cùng một revision, lưu bằng chứng và dừng pipeline khi cổng chất lượng hoặc bảo mật không đạt. Nếu build lại sau khi đã kiểm thử, artifact mới có thể khác artifact đã được phê duyệt, vì vậy pipeline cần gắn chặt kết quả kiểm tra với image digest cụ thể.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài này trình bày chuỗi công việc từ checkout, kiểm thử, build đến push image, cùng cách quản lý tag, credential, cache, SBOM và digest trong một quy trình CI/CD.

## 1. Mục tiêu của pipeline image

Pipeline cần tạo ra image đáp ứng các yêu cầu:

- Được build từ đúng commit và đúng nguồn mã đã review.
- Đã qua kiểm tra chất lượng source và kiểm thử cần thiết.
- Được build bằng Dockerfile, dependency và base image có thể truy vết.
- Không đưa secret hoặc file không cần thiết vào build context và image layer.
- Có metadata để liên kết image với source revision và pipeline run.
- Được kiểm tra về chức năng, lỗ hổng và chính sách trước khi phát hành.
- Được push tới đúng repository với quyền tối thiểu.
- Có digest bất biến để nhận diện chính xác artifact đã phát hành.

Pipeline không chỉ là tập hợp lệnh Docker. Nó là chuỗi kiểm soát chất lượng và nguồn gốc artifact, từ lúc lấy source cho tới khi registry lưu image.

## 2. Sơ đồ luồng công việc

~~~text
Git repository
     |
     v
Checkout commit đã xác định
     |
     v
Kiểm tra source và dependency
     |
     v
Unit / integration / static tests
     |
     v
Chuẩn bị build context
     |
     v
Build container image
     |
     v
Smoke test / scan / SBOM / policy
     |
     v
Registry authentication
     |
     v
Push image với tag có thể truy vết
     |
     v
Ghi nhận manifest digest
     |
     v
Promote hoặc deploy đúng digest
~~~

Mỗi bước có đầu vào và đầu ra rõ ràng. Nếu kiểm thử thất bại, pipeline dừng trước bước phát hành. Nếu push thành công, pipeline lưu repository, tag, digest, source commit và build metadata để các bước sau dùng lại.

## 3. Checkout đúng revision

Checkout lấy source code từ Git repository vào workspace của runner. Pipeline phải xác định chính xác revision được build.

Các thông tin nên ghi nhận:

- Repository và project.
- Commit SHA đầy đủ.
- Branch hoặc tag nguồn.
- Pull request/merge request number nếu có.
- Submodule revision nếu repository sử dụng submodule.
- Git LFS objects nếu source có file được quản lý qua LFS.
- Thời điểm checkout và pipeline run ID.

Tránh build từ một branch có thể thay đổi giữa các bước. Nếu pipeline chạy lâu, branch có thể nhận commit mới; commit SHA cố định giúp các bước sau vẫn tham chiếu đúng source.

Ví dụ với Git:

~~~bash
git rev-parse HEAD
git status --short
git submodule status
~~~

Nếu pipeline cần checkout một commit được chỉ định:

~~~bash
git checkout --detach "$CI_COMMIT_SHA"
git rev-parse HEAD
~~~

Tên biến CI phụ thuộc nền tảng. Hãy dùng biến commit SHA do hệ thống CI cung cấp và xác minh giá trị sau checkout.

### 3.1. Kiểm tra workspace

Workspace runner có thể được tái sử dụng hoặc giữ cache từ job trước. Cần bảo đảm file sinh ra từ job cũ không bị đưa nhầm vào build context.

Kiểm tra:

~~~bash
git status --short
git diff --check
~~~

Ưu tiên runner/workspace cô lập theo job hoặc làm sạch theo chính sách CI. Không xóa tùy tiện cache dùng chung trước khi xác định cache nào là dependency cache và cache nào là artifact.

### 3.2. Pull request từ nguồn không tin cậy

Pipeline cho pull request từ fork có thể chạy mã do người ngoài gửi. Không cấp registry write token, signing key, production secret hoặc quyền truy cập deployment cho job kiểm tra mã không tin cậy.

Tách rõ:

- Job kiểm thử pull request: quyền đọc source, không có credential phát hành.
- Job build candidate: chỉ dùng quyền cần thiết và có giới hạn.
- Job release từ branch/tag được bảo vệ: được cấp quyền push hoặc ký image theo policy.

Không để mã tùy ý trong pull request đọc secret của pipeline hoặc ghi đè cache được dùng bởi pipeline phát hành.

## 4. Chuẩn bị dependency và môi trường kiểm thử

Sau checkout, pipeline cài dependency bằng lockfile hoặc cơ chế khóa phiên bản tương ứng.

Ví dụ:

~~~bash
npm ci
~~~

~~~bash
python -m pip install -r requirements.txt
~~~

~~~bash
mvn -B -ntp dependency:go-offline
~~~

Lệnh thực tế phụ thuộc ngôn ngữ và dự án. Nguyên tắc chung:

- Dùng lockfile hoặc dependency version đã khóa.
- Không tải dependency từ nguồn không được tin cậy.
- Cache dependency theo lockfile và nền tảng.
- Không cache secret hoặc credential.
- Ghi lại phiên bản compiler, runtime và package manager.
- Giới hạn quyền truy cập mạng của job nếu không cần tải thêm dữ liệu.

Cache dependency giúp giảm thời gian pipeline, nhưng phải có khóa cache phù hợp. Cache sai key có thể tái sử dụng dependency cũ sau khi lockfile thay đổi.

## 5. Kiểm thử source trước khi build image

Kiểm thử source trước khi build giúp phát hiện lỗi sớm và không tiêu tốn thời gian tạo artifact không hợp lệ.

Các nhóm kiểm tra thường gặp:

| Nhóm | Mục tiêu | Ví dụ |
|---|---|---|
| Format/lint | Phát hiện lỗi định dạng và quy tắc code | ESLint, Ruff, Checkstyle |
| Static analysis | Tìm lỗi hoặc pattern nguy hiểm | Sonar, compiler warnings |
| Unit test | Kiểm tra đơn vị nhỏ | JUnit, pytest, Jest |
| Integration test | Kiểm tra tương tác giữa thành phần | Test với database hoặc broker |
| Dependency audit | Phát hiện dependency có rủi ro | npm audit hoặc công cụ SCA |
| License policy | Kiểm tra license dependency | License scanner |
| Secret scan | Tìm credential bị commit | Gitleaks hoặc scanner tương đương |

Không phải dự án nào cũng cần mọi loại kiểm tra trong mọi commit. Hãy xác định quality gate theo rủi ro, thời gian pipeline và policy của tổ chức.

### 5.1. Unit test và integration test

Ví dụ:

~~~bash
mvn -B test
~~~

~~~bash
npm test -- --ci
~~~

~~~bash
pytest -q
~~~

Test nên trả exit code khác 0 khi thất bại để CI dừng pipeline. Lưu test report và coverage report làm artifact của job nếu hệ thống CI hỗ trợ.

Integration test có thể cần database, message broker hoặc service phụ trợ. Dùng service/container riêng cho job, network riêng và dữ liệu thử nghiệm. Không trỏ integration test vào production database.

### 5.2. Kiểm tra chất lượng và bảo mật source

Trước khi build:

- Chạy linter và static analysis.
- Kiểm tra dependency manifest và lockfile.
- Quét secret trong source và history theo policy.
- Kiểm tra license nếu dự án yêu cầu.
- Xác minh không có file .env, private key hoặc credential trong workspace.

Nếu một kiểm tra được cấu hình là bắt buộc, pipeline không nên tiếp tục build release khi kiểm tra đó thất bại. Ngoại lệ phải được ghi nhận và có người phê duyệt theo quy trình.

## 6. Xác định Dockerfile và build context

Docker build dùng Dockerfile cùng build context. Context là tập file được gửi cho builder; COPY và ADD tham chiếu file trong phạm vi context.

Ví dụ:

~~~bash
docker build -f docker/Dockerfile -t example/api:local .
~~~

Trong lệnh trên:

- Dockerfile nằm ở docker/Dockerfile.
- Build context là thư mục hiện tại.
- Đường dẫn COPY/ADD được tính theo build context.

Pipeline phải cố định working directory và context. Nếu chạy build từ thư mục khác, cùng Dockerfile có thể nhận tập file khác và tạo image khác.

### 6.1. Dùng .dockerignore

File .dockerignore loại bỏ nội dung không cần khỏi build context:

~~~text
.git
.env
.env.*
node_modules
target
dist
coverage
*.log
secrets/
~~~

Điều chỉnh theo dự án. Không ignore file mà Dockerfile cần COPY. Ngược lại, không gửi .git, secret, dependency local hoặc output build cũ nếu chúng không cần cho image.

Build context nhỏ hơn giúp giảm thời gian upload tới builder, giảm cache invalidation và giảm nguy cơ vô tình đưa dữ liệu nhạy cảm vào image.

### 6.2. Dockerfile nhiều stage

Multi-stage build tách môi trường build khỏi runtime image:

~~~dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml .
COPY src ./src
RUN mvn -B -DskipTests package

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /workspace/target/app.jar /app/app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Đây là ví dụ minh họa. Dự án cần điều chỉnh đường dẫn artifact, phiên bản base image và cách chạy test. Nếu test đã chạy ở job trước, vẫn có thể chạy thêm kiểm tra tích hợp hoặc smoke test trên image đã build.

Multi-stage giúp loại compiler và build tools khỏi runtime image, giảm kích thước và bề mặt tấn công. Nó không tự động bảo đảm image an toàn; package runtime, cấu hình user và nguồn base image vẫn cần kiểm soát.

## 7. Khóa base image và dependency

Tag base image có thể thay đổi theo thời gian. Để tái lập build và truy vết, cân nhắc dùng digest:

~~~dockerfile
FROM eclipse-temurin:21-jre@sha256:0123456789abcdef
~~~

Digest minh họa phải được thay bằng digest hợp lệ của image đã xác minh. Cập nhật digest cần đi qua quy trình review và kiểm thử.

Nên:

- Chọn base image tối thiểu nhưng vẫn được nhà phát hành bảo trì.
- Ưu tiên nguồn phát hành chính thức hoặc registry được tổ chức tin cậy.
- Khóa version của compiler, runtime và package quan trọng.
- Cập nhật định kỳ để nhận bản vá.
- Lưu thông tin base image trong build metadata/SBOM.

Không khóa một base image cũ vô thời hạn. Reproducibility phải đi cùng quy trình cập nhật bảo mật.

## 8. Build image trong CI

Docker Buildx hỗ trợ builder BuildKit, cache và build đa kiến trúc.

Build một platform và nạp image vào Docker daemon local:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --tag example/api:ci-test \
  --load \
  .
~~~

Sau đó có thể chạy smoke test trên image local:

~~~bash
docker run --rm example/api:ci-test --version
~~~

Lệnh smoke test cần phù hợp với entrypoint/command của ứng dụng. Không phải ứng dụng nào cũng hỗ trợ tham số --version.

Buildx builder:

~~~bash
docker buildx ls
docker buildx inspect
~~~

Nếu CI dùng builder riêng, xác nhận builder đang active và có platform cần thiết. Builder remote có thể có cache, network và tài nguyên khác với Docker daemon local.

## 9. Gắn metadata cho image

Image nên chứa metadata để truy vết nguồn build:

- Source repository.
- Commit revision.
- Version ứng dụng.
- Build timestamp.
- Tên và phiên bản công cụ build nếu policy yêu cầu.
- URL hoặc identifier của pipeline run.

OCI image annotations/labels thường dùng các khóa như:

- org.opencontainers.image.source
- org.opencontainers.image.revision
- org.opencontainers.image.version
- org.opencontainers.image.created
- org.opencontainers.image.description

Ví dụ:

~~~bash
docker buildx build \
  --label org.opencontainers.image.source=https://git.example.com/team/api \
  --label org.opencontainers.image.revision="$CI_COMMIT_SHA" \
  --label org.opencontainers.image.version="$APP_VERSION" \
  --tag example/api:ci-test \
  --load \
  .
~~~

Tên biến CI phải được ánh xạ theo nền tảng thực tế. Không dùng label để ghi secret hoặc dữ liệu cá nhân. Label là metadata, không thay thế chữ ký hoặc provenance attestation.

## 10. Cache build có kiểm soát

BuildKit hỗ trợ cache để tái sử dụng kết quả build:

~~~bash
docker buildx build \
  --cache-from type=registry,ref=registry.example.com/team/api:buildcache \
  --cache-to type=registry,ref=registry.example.com/team/api:buildcache,mode=max \
  --tag example/api:ci-test \
  --load \
  .
~~~

Cache giúp tăng tốc nhưng cần phân tách:

- Cache của branch/commit không tin cậy.
- Cache của branch được bảo vệ.
- Cache của pipeline release.
- Cache theo platform và builder.

Không cho pipeline từ fork ghi vào cache được pipeline release tin cậy sử dụng. Cache poisoning có thể làm build tin cậy tái sử dụng kết quả do mã không tin cậy tạo ra.

Cache không phải nguồn chân lý của artifact. Khi nghi ngờ cache gây sai khác, chạy build không cache để so sánh:

~~~bash
docker buildx build --no-cache --progress=plain -t example/api:debug --load .
~~~

## 11. Kiểm tra image sau build

Sau build, xác nhận image có trong local daemon:

~~~bash
docker image ls
docker image inspect example/api:ci-test
~~~

Kiểm tra:

- Image ID và platform.
- Entrypoint, Cmd và WorkingDir.
- User mặc định.
- Exposed ports metadata.
- Labels.
- Kích thước image và layers.

Kiểm tra lịch sử layer:

~~~bash
docker history --no-trunc example/api:ci-test
~~~

Không dựa riêng vào docker history để xác định mọi secret đã bị loại bỏ. Secret có thể còn trong layer hoặc build metadata nếu Dockerfile xử lý sai. Cần scan filesystem/layers và kiểm tra quy trình build.

## 12. Smoke test trên image đã build

Smoke test kiểm tra image có thể khởi chạy và thực hiện một thao tác cơ bản. Nó không thay thế unit/integration test nhưng giúp phát hiện lỗi đóng gói:

- Entrypoint hoặc Cmd sai.
- Binary không tồn tại hoặc sai kiến trúc.
- Thiếu shared library.
- File config hoặc asset không được copy.
- UID/GID không có quyền đọc/ghi cần thiết.
- Ứng dụng không bind đúng interface/port.
- Health check command không có trong image.

Ví dụ:

~~~bash
docker run --rm --name api-smoke example/api:ci-test
~~~

Nếu ứng dụng là service chạy nền, dùng timeout hoặc test harness để gửi request kiểm tra. Pipeline cần dọn container test sau khi hoàn tất và lưu log khi test thất bại.

Với ứng dụng cần database, tạo dependency test trong network riêng và dùng dữ liệu thử nghiệm. Không dùng dữ liệu production.

## 13. Kiểm tra cấu hình bảo mật image

Trước push, kiểm tra image theo policy:

- Không chạy process chính bằng root nếu không cần.
- Không có secret hoặc private key trong filesystem/layers.
- Root filesystem và writable paths được thiết kế rõ.
- Capabilities/runtime requirements không vượt nhu cầu.
- Package runtime được nhận diện và có trạng thái vulnerability phù hợp.
- Base image được hỗ trợ và có nguồn tin cậy.
- Không chứa tool/debug package không cần thiết trong production.

Quét image bằng Trivy:

~~~bash
trivy image --scanners vuln,secret,misconfig example/api:ci-test
~~~

Hoặc Grype cho vulnerability:

~~~bash
grype example/api:ci-test
~~~

Tên scanner, nguồn dữ liệu và option phụ thuộc phiên bản. Cần cấu hình severity threshold, ignore policy, database freshness và quy trình exception. Không bỏ qua finding chỉ để pipeline xanh.

## 14. Tạo SBOM cho image

SBOM (Software Bill of Materials) liệt kê các thành phần phần mềm được nhận diện trong artifact. Nó hỗ trợ inventory, vulnerability matching và điều tra chuỗi cung ứng.

Tạo SBOM bằng Syft:

~~~bash
syft example/api:ci-test -o cyclonedx-json > sbom.cdx.json
~~~

Hoặc:

~~~bash
syft example/api:ci-test -o spdx-json > sbom.spdx.json
~~~

Gắn SBOM với:

- Image digest.
- Source commit.
- Pipeline run.
- Thời điểm tạo.
- Phiên bản công cụ.
- Định dạng và schema.

SBOM cần phản ánh đúng artifact được push. Nếu build lại image sau khi tạo SBOM, phải tạo SBOM mới cho digest mới.

SBOM không chứng minh image an toàn và có thể không nhận diện được mọi dependency được vendoring hoặc nhúng tĩnh. Ghi rõ công cụ và giới hạn nhận diện.

## 15. Quality gate trước push

Pipeline có thể đặt các cổng:

| Cổng | Điều kiện đạt | Khi thất bại |
|---|---|---|
| Source validation | Checkout đúng commit, workspace hợp lệ | Dừng pipeline |
| Unit/integration tests | Test bắt buộc thành công | Dừng pipeline |
| Static analysis | Không vi phạm policy bắt buộc | Dừng hoặc yêu cầu review |
| Secret scan | Không có secret chưa xử lý | Dừng, rotate nếu credential đã lộ |
| Image smoke test | Image khởi chạy và test đạt | Dừng phát hành |
| Vulnerability scan | Không vượt ngưỡng policy | Sửa hoặc exception có phê duyệt |
| SBOM generation | Tạo được SBOM cho đúng artifact | Dừng nếu SBOM là yêu cầu bắt buộc |
| Provenance/signing | Có attest/signature theo policy | Không promote nếu policy yêu cầu |

Một số tổ chức cho phép push candidate vào registry staging trước khi scan; repository staging phải có quyền hạn và retention phù hợp. Chỉ promote artifact đã qua gate sang repository/release channel được triển khai.

## 16. Chọn chiến lược tag

Tag giúp con người tham chiếu image, nhưng tag có thể bị di chuyển. Không dùng tag mutable làm định danh duy nhất của artifact.

Các loại tag thường gặp:

| Tag | Mục đích | Đặc tính |
|---|---|---|
| Commit SHA | Gắn image với source revision | Nên bất biến theo policy |
| SemVer | Diễn đạt release như 1.4.2 | Có thể được tái gán nếu registry không khóa |
| Build number | Phân biệt lần chạy pipeline | Hữu ích cho điều tra |
| Branch name | Image thử nghiệm theo nhánh | Thường mutable |
| latest | Tham chiếu mặc định | Mutable, không thích hợp làm định danh release |
| Candidate tag | Kiểm thử trước promote | Chỉ dùng trong staging/quyền giới hạn |

Ví dụ:

~~~text
registry.example.com/team/api:git-a1b2c3d
registry.example.com/team/api:1.4.2
registry.example.com/team/api:build-5821
~~~

Tag commit nên dùng đủ độ dài để tránh va chạm theo policy. Tag release cần được bảo vệ khỏi ghi đè nếu registry hỗ trợ immutable tags.

## 17. Đăng nhập registry bằng credential an toàn

Registry thường yêu cầu xác thực trước khi push. Dùng robot/service account với quyền ghi đúng repository cần thiết.

Đăng nhập qua stdin:

~~~bash
printf '%s' "$CI_REGISTRY_PASSWORD" \
  | docker login "$CI_REGISTRY" \
      --username "$CI_REGISTRY_USER" \
      --password-stdin
~~~

Không truyền password trực tiếp dưới dạng đối số lệnh vì có thể bị lưu trong shell history hoặc process listing. Không ghi credential vào log.

Các nguyên tắc:

- Token chỉ có quyền push vào repository cần thiết.
- Credential có thời hạn và có thể thu hồi.
- Secret được lưu trong CI secret store.
- Job pull request không tin cậy không được nhận push credential.
- Không cache Docker config có credential giữa các job không tin cậy.
- Logout hoặc xóa credential tạm khi runner được tái sử dụng, theo cách triển khai runner.

Docker login có thể lưu credential qua credential helper hoặc Docker config. Cần hiểu cơ chế của runner và bảo vệ thư mục cấu hình Docker.

## 18. Push image lên registry

Với image đã có trong local daemon:

~~~bash
docker tag example/api:ci-test registry.example.com/team/api:git-a1b2c3d
docker push registry.example.com/team/api:git-a1b2c3d
~~~

Sau push, registry lưu manifest và các layer. Nếu layer đã tồn tại, registry có thể không cần truyền lại toàn bộ nội dung.

Kiểm tra image trên registry:

~~~bash
docker pull registry.example.com/team/api:git-a1b2c3d
docker buildx imagetools inspect registry.example.com/team/api:git-a1b2c3d
~~~

Pull lại trong môi trường kiểm tra giúp xác nhận repository, quyền truy cập và artifact có thể được lấy từ registry. Không nhất thiết phải pull lại trên cùng runner nếu đã có cách xác minh manifest/digest đáng tin cậy, nhưng cần có bước xác nhận push thành công.

## 19. Build và push trong cùng lệnh Buildx

Buildx có thể build và push trực tiếp:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:git-a1b2c3d \
  --push \
  .
~~~

Với multi-platform build, Buildx tạo manifest list/index tham chiếu tới image manifest cho từng platform. Registry phải hỗ trợ lưu manifest/index tương ứng.

Khi dùng --push, image không nhất thiết được nạp vào Docker daemon local. Vì vậy, smoke test local theo cách docker run trên image local có thể cần một bước build riêng cho một platform với --load, hoặc test image sau khi push bằng digest từ registry.

Hai cách triển khai thường dùng:

1. Build một platform với --load, chạy smoke test và scan, sau đó tag/push đúng image đã kiểm tra.
2. Build/push candidate lên registry staging, scan/test theo digest, rồi promote cùng digest sang release repository/tag.

Chọn cách phù hợp với multi-platform và chính sách phát hành. Tránh build lại một artifact khác sau khi đã phê duyệt.

## 20. Ghi nhận digest sau push

Digest là định danh nội dung của manifest hoặc image index. Cùng một tag có thể trỏ tới digest khác theo thời gian, nhưng digest đã xác định thì tham chiếu đúng nội dung tương ứng.

Buildx có thể ghi metadata build:

~~~bash
docker buildx build \
  --tag registry.example.com/team/api:git-a1b2c3d \
  --metadata-file build-metadata.json \
  --push \
  .
~~~

Với phiên bản Buildx hỗ trợ, metadata file có thể chứa container image digest. Đọc trường digest bằng công cụ JSON phù hợp và lưu như pipeline artifact. Xác nhận schema/field theo phiên bản Buildx thực tế.

Có thể kiểm tra manifest từ registry:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:git-a1b2c3d
~~~

Ghi lại dạng tham chiếu:

~~~text
registry.example.com/team/api@sha256:<digest>
~~~

Deployment nên tham chiếu digest đã được kiểm tra và phê duyệt, thay vì chỉ dùng tag mutable.

## 21. Multi-platform image

Nếu ứng dụng chạy trên nhiều kiến trúc, pipeline có thể build:

- linux/amd64.
- linux/arm64.
- Các platform khác khi runtime và dependency hỗ trợ.

Ví dụ:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:1.4.2 \
  --push \
  .
~~~

Kiểm tra manifest:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:1.4.2
~~~

Không chỉ kiểm tra rằng manifest có platform. Cần xác minh binary native, package, base image và smoke test trên từng kiến trúc quan trọng.

QEMU/binfmt có thể hỗ trợ emulation cho build, nhưng hiệu năng và tương thích không giống native. Một số thao tác build cần native runner.

## 22. Tạo provenance và ký image

Provenance mô tả cách artifact được tạo: source, builder, tham số build và pipeline identity. Attestation có thể liên kết metadata với digest image.

Chữ ký image giúp bên tiêu thụ xác minh artifact được ký bởi danh tính tin cậy. Có thể dùng Cosign hoặc giải pháp ký/attest của registry và nền tảng.

Ví dụ dạng tham chiếu ký:

~~~bash
cosign sign registry.example.com/team/api@sha256:<digest>
~~~

Lệnh thực tế phụ thuộc phương thức keyless/OIDC hoặc key management được tổ chức cấu hình. Không nhúng private signing key vào image hoặc repository. Chỉ cấp quyền ký cho pipeline phát hành được bảo vệ.

Chữ ký không chứng minh source không có lỗi. Nó chứng minh artifact được ký bởi identity tương ứng và không bị thay đổi sau khi ký, trong phạm vi trust policy.

## 23. Promote artifact mà không build lại

Sau khi candidate đã qua test, scan và policy gate, promote cùng artifact sang release channel.

Nguyên tắc:

- Dùng digest của candidate đã phê duyệt.
- Copy/promote manifest và layers theo cơ chế registry hỗ trợ.
- Gắn release tag tới digest đó.
- Giữ SBOM, provenance và signature gắn với cùng digest.
- Không build lại từ source ở bước promote nếu mục tiêu là phát hành đúng artifact đã kiểm thử.

Ví dụ tham chiếu:

~~~text
Candidate:
registry.example.com/staging/api@sha256:abc...

Release:
registry.example.com/production/api@sha256:abc...
~~~

Digest trong ví dụ chỉ minh họa. Một số registry promotion/copy có thể giữ digest nếu nội dung manifest không đổi; nếu công cụ thay đổi manifest hoặc metadata, cần xác minh digest đích và cập nhật attestation/signature tương ứng.

## 24. Ví dụ chuỗi lệnh CI cho một platform

Đoạn dưới minh họa thứ tự công việc trong job CI Linux. Tên biến CI phải được cung cấp bởi nền tảng; không chạy nguyên mẫu nếu chưa cấu hình các biến và registry.

~~~bash
set -euo pipefail

COMMIT_SHA="$(git rev-parse HEAD)"
IMAGE="registry.example.com/team/api"
LOCAL_TAG="$IMAGE:ci-$COMMIT_SHA"
REMOTE_TAG="$IMAGE:git-$COMMIT_SHA"

# Kiểm tra source
git status --short
mvn -B test

# Build image local để smoke test
docker buildx build \
  --platform linux/amd64 \
  --tag "$LOCAL_TAG" \
  --label org.opencontainers.image.revision="$COMMIT_SHA" \
  --load \
  .

# Smoke test cơ bản
docker run --rm "$LOCAL_TAG" --version

# Scan image và tạo SBOM
trivy image --scanners vuln,secret "$LOCAL_TAG"
syft "$LOCAL_TAG" -o cyclonedx-json > sbom.cdx.json

# Đăng nhập và push đúng image đã kiểm tra
printf '%s' "$CI_REGISTRY_PASSWORD" \
  | docker login registry.example.com \
      --username "$CI_REGISTRY_USER" \
      --password-stdin

docker tag "$LOCAL_TAG" "$REMOTE_TAG"
docker push "$REMOTE_TAG"

# Xác minh artifact trên registry
docker buildx imagetools inspect "$REMOTE_TAG"
~~~

Đây là skeleton minh họa. Tùy ứng dụng, test command có thể cần tham số khác; Trivy cần database và policy phù hợp; SBOM cần được lưu thành artifact; registry variables phải được bảo vệ. Nếu test hoặc scan thất bại, cấu hình CI phải dừng trước bước login/push release.

## 25. Ví dụ pipeline nhiều stage

Một pipeline có thể chia thành các job độc lập:

| Stage | Đầu vào | Đầu ra |
|---|---|---|
| checkout | Repository và commit | Workspace source cố định |
| validate | Workspace | Lint, static analysis, dependency audit |
| test | Source và service test | Test report, coverage |
| build | Source, Dockerfile, base image | Candidate image |
| image-test | Candidate image | Smoke/integration test report |
| scan | Candidate digest | Vulnerability report, SBOM |
| publish | Candidate đã đạt gate | Image tag và digest trên registry |
| attest | Digest đã publish | Signature/provenance nếu policy yêu cầu |

Nếu các stage chạy trên runner khác nhau, cần truyền artifact hoặc digest qua pipeline output. Không dựa vào Docker daemon local của job trước nếu runner không dùng chung daemon.

Một job build có thể lưu OCI archive hoặc push candidate vào registry staging. Cách truyền artifact cần phù hợp kích thước image, bảo mật và khả năng của CI platform.

## 26. Quản lý credential và quyền pipeline

Credential phát hành image là tài sản nhạy cảm. Pipeline cần áp dụng:

- Service account riêng cho từng môi trường hoặc repository.
- Quyền push chỉ ở repository cần thiết.
- Quyền pull riêng với quyền push.
- Credential ngắn hạn nếu registry hỗ trợ.
- Protected variables cho branch/tag release.
- Không cấp secret cho fork hoặc job chạy mã không tin cậy.
- Runner cô lập và giới hạn quyền truy cập Docker daemon.
- Rotation và thu hồi credential khi có sự cố.

Quyền truy cập Docker socket thường tương đương quyền kiểm soát Docker daemon và có thể dẫn tới quyền cao trên host. Không mount socket vào job chỉ để tiện chạy Docker nếu có builder cô lập hoặc BuildKit service phù hợp hơn.

## 27. Bảo vệ builder và cache

Build runner có thể thực thi Dockerfile và script từ repository. Vì vậy:

- Dùng runner riêng cho job không tin cậy và job phát hành.
- Không dùng chung Docker socket host có quyền rộng.
- Giới hạn network egress khi phù hợp.
- Không để build script đọc production secret.
- Tách cache theo trust boundary.
- Cập nhật builder và BuildKit.
- Xóa credential tạm theo lifecycle runner.
- Ghi lại builder identity và version.

Cache là dữ liệu có thể bị ghi. Chỉ import cache từ nguồn phù hợp với mức tin cậy của pipeline. Không coi cache registry là dữ liệu bất biến hoặc mặc nhiên an toàn.

## 28. Xử lý lỗi trong pipeline

| Stage | Lỗi thường gặp | Cách khoanh vùng |
|---|---|---|
| Checkout | Sai commit, submodule/LFS thiếu | Kiểm tra SHA, credentials read và workspace |
| Dependency | Registry timeout, lockfile không khớp | Kiểm tra proxy, package source và lockfile |
| Test | Test fail hoặc service phụ trợ chưa sẵn sàng | Xem report, logs và readiness |
| Build | COPY path sai, base image pull fail, no space | Kiểm tra context, Dockerfile, builder và disk |
| Image test | Entrypoint, permission hoặc platform sai | Chạy container với log/inspect |
| Scan | Database cũ, scanner timeout hoặc policy fail | Kiểm tra database, version và finding |
| Login | Unauthorized hoặc credential hết hạn | Kiểm tra registry, token scope và protected variable |
| Push | Denied, quota, network hoặc manifest error | Kiểm tra repository permission, quota và platform |
| Attest/sign | Identity hoặc key policy không hợp lệ | Kiểm tra OIDC/key service và trust policy |

Pipeline nên giữ log và report đủ để xác định stage đầu tiên thất bại. Không tiếp tục push release sau khi quality gate bắt buộc không đạt.

## 29. Retry và tính idempotent

Một số lỗi mạng có thể retry, nhưng retry vô hạn làm che sự cố và gây tải registry.

Nên:

- Retry có giới hạn và backoff cho lỗi transient.
- Không retry lỗi cấu hình như sai tag hoặc permission.
- Dùng tag commit/build duy nhất để tránh ghi đè.
- Ghi lại pipeline run và digest.
- Có timeout cho checkout, test, build và push.
- Cho phép job chạy lại mà không làm thay đổi artifact đã phát hành.

Nếu push cùng tag nhiều lần, registry policy có thể cho phép ghi đè hoặc từ chối. Immutable tag giúp giảm nguy cơ một tag release trỏ sang nội dung khác.

## 30. Bảo toàn tính nhất quán giữa test và publish

Một rủi ro phổ biến là test image được build trong job A, sau đó job B build lại từ cùng branch rồi push. Dù source commit giống nhau, artifact có thể khác do:

- Base image tag đã thay đổi.
- Dependency chưa khóa version.
- Build timestamp hoặc file generated khác.
- Build arg hoặc environment khác.
- Cache hoặc builder version khác.
- Network dependency trả nội dung khác.

Để giữ tính nhất quán:

1. Build candidate một lần theo commit đã xác định.
2. Gắn tag duy nhất và ghi digest.
3. Test/scan chính digest đó.
4. Promote cùng digest khi gate đạt.
5. Deploy bằng digest.

Nếu bắt buộc rebuild, xem đó là artifact mới và chạy lại các kiểm tra cần thiết.

## 31. Registry repository và retention

Trước khi push, xác nhận:

- Repository/namespace đã tồn tại hoặc có thể tự tạo theo policy.
- Robot account có quyền push đúng repository.
- Registry quota và retention đủ.
- Tag naming không xung đột.
- Repository staging và production có quyền truy cập khác nhau khi cần.
- Image cũ được giữ theo retention policy và yêu cầu rollback.
- Có cơ chế xóa candidate hết hạn mà không xóa release đang được dùng.

Không dùng một credential admin chung cho mọi pipeline. Tách quyền theo team, project và environment.

## 32. Sau push: xác minh và lưu bằng chứng

Sau push, pipeline nên lưu:

- Repository và tag.
- Digest của manifest/image index.
- Platform và digest của từng image manifest nếu multi-platform.
- Source commit SHA.
- Build metadata.
- SBOM.
- Vulnerability scan report.
- Test report.
- Signature/provenance nếu có.
- Pipeline run URL/ID.
- Thời điểm push và registry đích.

Xác minh:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:git-a1b2c3d
~~~

Nếu registry hoặc công cụ cung cấp digest khác với metadata build, điều tra nguyên nhân trước khi promote. Không tự suy digest từ tag hoặc tên image.

## 33. Quy trình promotion và rollback

Sau khi image đã qua gate:

1. Chọn digest candidate đã được phê duyệt.
2. Promote/copy cùng artifact sang release repository hoặc gắn release tag.
3. Xác minh digest đích.
4. Kiểm tra signature và provenance theo trust policy.
5. Cập nhật deployment manifest để dùng digest.
6. Theo dõi health, logs và metrics sau deploy.
7. Lưu digest trước đó để rollback nếu cần.

Rollback nên trỏ về digest đã biết là tốt. Không dựa vào tag latest để khôi phục vì tag có thể đã được di chuyển.

## 34. Checklist pipeline checkout đến push

### Source và kiểm thử

- Đã checkout đúng commit SHA.
- Submodule và LFS đã được lấy đủ nếu dự án dùng.
- Workspace không chứa file cũ hoặc secret ngoài dự kiến.
- Dependency được khóa version và lấy từ nguồn tin cậy.
- Lint, static analysis và test bắt buộc đã đạt.
- Pull request không tin cậy không nhận credential phát hành.

### Build

- Dockerfile và build context đúng.
- .dockerignore loại bỏ secret và file không cần thiết.
- Base image và dependency có version/digest được kiểm soát.
- Buildx builder/platform phù hợp.
- Multi-stage và runtime image được thiết kế phù hợp.
- Image có metadata source revision.
- Cache được phân tách theo trust boundary.

### Image validation

- Image được inspect.
- Smoke/integration test đã chạy trên đúng candidate.
- Vulnerability/secret scan đạt policy.
- SBOM gắn với đúng digest.
- Provenance/signature được tạo nếu policy yêu cầu.

### Registry và push

- Registry/repository đúng.
- Service account có quyền tối thiểu.
- Credential lấy từ secret store và không lộ trong log.
- Tag gắn với commit/release và có policy chống ghi đè.
- Push thành công.
- Digest đã được ghi nhận và xác minh.
- Artifact đã được promote/deploy theo digest, không build lại ngoài quy trình.

## Kết luận

Pipeline image đáng tin cậy cần nối liền checkout, kiểm thử, build, xác thực image và push bằng cùng một source revision và artifact. Checkout commit bất biến, khóa dependency, chạy test, build bằng Dockerfile/context đã kiểm soát, kiểm tra image, tạo SBOM và scan, rồi mới dùng credential tối thiểu để push. Tag giúp tra cứu nhưng digest mới là định danh nội dung cần dùng cho promotion và deployment. Khi lưu digest cùng test report, SBOM, provenance và pipeline metadata, đội vận hành có thể truy vết chính xác image nào được tạo từ commit nào và vì sao artifact đó được phép phát hành.
