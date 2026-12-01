# Tách tạo sản phẩm, triển khai và công bố bản phát hành

## Mục tiêu

Sau bài này, bạn có thể tổ chức pipeline theo ba trách nhiệm riêng: tạo và kiểm thử sản phẩm, triển khai sản phẩm qua các môi trường, rồi công bố thông tin phát hành. Bạn sẽ biết cách giữ nguyên artifact đã kiểm thử, lưu nó ở nơi có thể truy xuất, xác minh checksum trước khi deploy và tạo Release record gắn với đúng tag, commit và package.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage và runner đến build, kiểm thử, đóng gói và triển khai. Tách các bước này giúp nhóm biết chính xác sản phẩm nào được tạo, sản phẩm nào đang chạy ở từng môi trường và bản phát hành nào đã được công bố.

## Ba trách nhiệm trong quy trình phát hành

**Tạo sản phẩm (build/package)** biến source code thành artifact có thể triển khai, chẳng hạn JAR, binary hoặc container image. Bước này chạy build và test, tạo metadata và checksum, sau đó lưu sản phẩm vào artifact storage hoặc registry.

**Triển khai (deploy)** lấy artifact đã được tạo, xác minh nó rồi cài đặt vào staging hoặc production. Job deploy không biên dịch lại source code. Cấu hình môi trường và secrets được cung cấp riêng tại thời điểm triển khai.

**Công bố bản phát hành (publish release)** tạo thông tin phát hành có thể tra cứu, ví dụ tag, tên phiên bản, ghi chú phát hành và liên kết tới package hoặc image. Release record mô tả sản phẩm đã phát hành; nó không thay thế bước build hoặc deploy.

```mermaid
flowchart LR
    A[Source commit / protected tag] --> B[Build + test]
    B --> C[Immutable artifact + checksum]
    C --> D[Package Registry]
    D --> E[Deploy staging]
    E --> F[Approval / deploy production]
    F --> G[Publish Release record]
    G --> H[Release notes + package links]
```

Thứ tự chính xác phụ thuộc chính sách tổ chức. Ví dụ dưới đây công bố Release record sau khi production deploy thành công. Một nhóm khác có thể công bố release metadata trước deploy để đánh dấu bản phát hành đã được phê duyệt, nhưng cần ghi rõ trạng thái triển khai để tránh hiểu nhầm release đã chạy ở production.

## Chọn định danh bất biến cho sản phẩm

Một sản phẩm cần có định danh đủ chính xác để các job sau tải lại đúng nội dung. Có thể dùng commit SHA đầy đủ làm package version, sau đó gắn release tag như `v2.4.1` với commit đó.

Không nên chỉ dùng tên branch như `main` hoặc một tag có thể bị di chuyển làm định danh duy nhất cho artifact. Branch thay đổi theo commit mới; tag cũng cần được bảo vệ để không bị xóa hoặc gắn lại vào nội dung khác.

Thông tin nên lưu cùng sản phẩm:

- Commit SHA đầy đủ đã tạo artifact.
- Release tag hoặc version dự kiến.
- Tên và phiên bản runtime/toolchain dùng để build.
- SHA-256 checksum hoặc digest của artifact.
- Pipeline ID và job ID tạo sản phẩm.
- Dependency manifest hoặc metadata cần thiết để truy vết.

Với container image, lưu và triển khai theo digest `sha256:...` để bảo đảm các môi trường dùng cùng image content. Tag như `latest` tiện cho người đọc nhưng có thể trỏ tới image khác ở lần push sau.

## Build và kiểm thử một lần

Ví dụ dùng Maven tạo ứng dụng Java. Pipeline chỉ nhận protected version tags theo dạng `vMAJOR.MINOR.PATCH`:

```yaml
workflow:
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never

stages:
  - verify
  - package
  - deploy_staging
  - deploy_production
  - release

build_and_test:
  stage: verify
  image: maven:3.9-eclipse-temurin-21
  script:
    - mvn --batch-mode clean verify
    - test -f target/orders-api.jar
    - cd target
    - sha256sum orders-api.jar > orders-api.jar.sha256
  artifacts:
    paths:
      - target/orders-api.jar
      - target/orders-api.jar.sha256
    reports:
      junit: target/surefire-reports/TEST-*.xml
    expire_in: 7 days
```

Ví dụ giả định Maven đã cấu hình `finalName` để tạo `target/orders-api.jar`. Nếu dự án tạo tên hoặc đường dẫn khác, hãy sửa `test -f` và `artifacts:paths` cho đúng. `mvn clean verify` chạy lifecycle kiểm thử được khai báo trong `pom.xml`; chỉ những test đã được cấu hình vào lifecycle mới được thực thi.

Artifact `paths` được upload khi job thành công. JUnit report được xử lý qua `artifacts:reports:junit` và có thể được upload khi test fail nếu job đi tới bước upload. Job deploy ở các stage sau chỉ nhận artifact khi build job thành công, do đó một bản build không đạt kiểm thử sẽ không được đưa tiếp vào luồng phát hành.

Tag phát hành nên được tạo từ commit đã review và được bảo vệ bằng protected tags. Quy tắc `workflow` ở trên giới hạn pipeline ví dụ vào tag SemVer; nếu project cũng cần MR pipeline và branch pipeline, hãy thêm các rule đó theo chính sách riêng thay vì dùng nguyên cấu hình release-only này cho toàn bộ CI.

## Lưu sản phẩm trong Package Registry

Artifact gắn với job có thể hết hạn theo `expire_in`. Với quy trình promotion kéo dài hoặc chạy qua nhiều pipeline, hãy xuất bản sản phẩm vào Package Registry hoặc Container Registry. Ví dụ dùng Generic Package Registry và commit SHA làm package version:

```yaml
publish_package:
  stage: package
  image: alpine:3.21
  needs:
    - job: build_and_test
      artifacts: true
  script:
    - apk add --no-cache curl
    - |
      set -eu
      PACKAGE_URL="${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/orders-api/${CI_COMMIT_SHA}"
      curl --fail --header "JOB-TOKEN: ${CI_JOB_TOKEN}" --upload-file target/orders-api.jar "${PACKAGE_URL}/orders-api.jar"
      curl --fail --header "JOB-TOKEN: ${CI_JOB_TOKEN}" --upload-file target/orders-api.jar.sha256 "${PACKAGE_URL}/orders-api.jar.sha256"
```

`CI_JOB_TOKEN` được GitLab cấp cho job. Ví dụ này tải artifact của job build thông qua `needs`, rồi upload JAR và checksum vào package version có định danh là commit SHA. Với package ở project khác, cần cấu hình quyền job token phù hợp.

Không giả định Package Registry tự bảo đảm package version bất biến. Hãy giới hạn quyền upload, kiểm tra version đã tồn tại trước khi publish và áp dụng chính sách không ghi đè theo quy trình của project. Nếu hệ thống cho phép upload lại cùng đường dẫn, cần ngăn job retry hoặc pipeline khác thay thế nội dung đã phát hành.

## Triển khai staging từ package đã tạo

Job staging tải sản phẩm từ registry theo đúng commit SHA, kiểm tra checksum rồi gọi script deploy:

```yaml
deploy_staging:
  stage: deploy_staging
  image: alpine:3.21
  needs:
    - job: publish_package
      artifacts: false
  environment:
    name: staging
  resource_group: staging
  script:
    - apk add --no-cache curl
    - mkdir -p target
    - |
      set -eu
      PACKAGE_URL="${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/orders-api/${CI_COMMIT_SHA}"
      curl --fail --header "JOB-TOKEN: ${CI_JOB_TOKEN}" "${PACKAGE_URL}/orders-api.jar" --output target/orders-api.jar
      curl --fail --header "JOB-TOKEN: ${CI_JOB_TOKEN}" "${PACKAGE_URL}/orders-api.jar.sha256" --output target/orders-api.jar.sha256
      (cd target && sha256sum --check orders-api.jar.sha256)
    - ./ci/deploy.sh staging target/orders-api.jar
```

Job deploy không chạy Maven và không tạo JAR mới. Nó tải package đã lưu theo commit SHA và dừng nếu checksum không khớp. Script `ci/deploy.sh` là ví dụ của dự án; image deploy thực tế cần có các công cụ kết nối tới nền tảng đích.

Credential staging nên được cấp qua CI/CD variables có environment scope hoặc secret manager. Không đưa password, token hay private key vào JAR, package metadata hoặc artifact.

## Triển khai production cùng sản phẩm

Production cần tải cùng package version và checksum như staging. Có thể đặt job production ở stage sau staging, yêu cầu kích hoạt thủ công và giới hạn quyền qua protected environment:

```yaml
deploy_production:
  stage: deploy_production
  image: alpine:3.21
  needs:
    - job: publish_package
      artifacts: false
    - job: deploy_staging
      artifacts: false
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
      allow_failure: false
    - when: never
  environment:
    name: production
  resource_group: production
  script:
    - apk add --no-cache curl
    - mkdir -p target
    - |
      set -eu
      PACKAGE_URL="${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/orders-api/${CI_COMMIT_SHA}"
      curl --fail --header "JOB-TOKEN: ${CI_JOB_TOKEN}" "${PACKAGE_URL}/orders-api.jar" --output target/orders-api.jar
      curl --fail --header "JOB-TOKEN: ${CI_JOB_TOKEN}" "${PACKAGE_URL}/orders-api.jar.sha256" --output target/orders-api.jar.sha256
      (cd target && sha256sum --check orders-api.jar.sha256)
    - ./ci/deploy.sh production target/orders-api.jar
```

`needs` yêu cầu package đã được publish và staging deploy đã thành công. `artifacts: false` cho biết job chỉ cần quan hệ phụ thuộc, không tải artifact từ hai job đó; sản phẩm được tải theo cùng commit SHA từ registry.

`when: manual` cùng `allow_failure: false` tạo bước production blocking. Cấu hình protected environment `production` để chỉ người hoặc nhóm được phép mới có thể kích hoạt deploy; nếu project dùng deployment approvals, hãy bật và cấu hình người phê duyệt theo chính sách.

`resource_group: production` tuần tự hóa các deployment cùng resource group. Nó tránh hai job deploy production chạy đồng thời nhưng không tự ngăn pipeline trùng hoặc bảo đảm job cũ luôn bị bỏ qua. Nếu cần ưu tiên bản phát hành mới nhất, hãy bổ sung chính sách kiểm tra version và xử lý deployment cũ.

## Công bố Release record

Sau khi production deploy thành công, có thể tạo GitLab Release record gắn với tag và liên kết tới package. GitLab hỗ trợ từ khóa `release` trong job:

```yaml
publish_release:
  stage: release
  image: alpine:3.21
  needs:
    - job: deploy_production
      artifacts: false
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - echo "Publishing release ${CI_COMMIT_TAG}"
  release:
    tag_name: '$CI_COMMIT_TAG'
    name: 'Release $CI_COMMIT_TAG'
    description: 'Release created by the protected tag pipeline.'
    assets:
      links:
        - name: 'orders-api.jar'
          url: '${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/orders-api/${CI_COMMIT_SHA}/orders-api.jar'
          link_type: package
        - name: 'SHA-256 checksum'
          url: '${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/orders-api/${CI_COMMIT_SHA}/orders-api.jar.sha256'
          link_type: other
```

GitLab tạo hoặc cập nhật Release record khi job chạy thành công. Tag được dùng ở đây phải tồn tại trong repository; trong luồng này pipeline được khởi chạy từ tag đã tạo và bảo vệ trước đó. Các liên kết asset trỏ tới package theo commit SHA, giúp người đọc tải đúng sản phẩm mà pipeline đã deploy.

Release record là metadata phát hành và tập hợp liên kết. Nó không tự triển khai ứng dụng, không tự xác minh chất lượng artifact và không thay thế protected tag hoặc deployment approval. Nếu tổ chức muốn công bố release notes trước khi production deploy, hãy tách job tạo release metadata khỏi job ghi nhận production deployment và biểu diễn rõ trạng thái.

## Tag, version và quyền phát hành

Quy ước version giúp người dùng nhận diện bản phát hành. SemVer thường dùng dạng `MAJOR.MINOR.PATCH`, ví dụ `v2.4.1`; tag cần được bảo vệ để hạn chế việc tạo, sửa hoặc xóa bởi người không có trách nhiệm.

Quy trình phát hành nên kiểm soát:

- Chỉ người hoặc automation được phép mới tạo protected release tag.
- Tag phải trỏ tới commit đã qua review và required checks.
- Pipeline kiểm tra tag đúng định dạng và xác nhận package được tạo từ chính commit đó.
- Package version gắn với commit SHA hoặc định danh bất biến tương đương.
- Release record trỏ tới tag và package version đã xác minh.
- Không tái sử dụng một release version cho nội dung khác.

Tag là tên dễ đọc cho con người; commit SHA và checksum giúp xác định chính xác nội dung. Khi cần bảo đảm nguồn gốc mạnh hơn, bổ sung chữ ký artifact, provenance hoặc attestation và xác minh trước khi deploy.

## Tách cấu hình môi trường khỏi sản phẩm

Cùng một JAR hoặc image có thể chạy ở staging và production nếu cấu hình runtime được cấp riêng:

| Thành phần | Staging | Production |
| --- | --- | --- |
| Artifact | Cùng package từ commit SHA đã kiểm thử | Cùng package từ commit SHA đã kiểm thử |
| Database URL | Endpoint staging | Endpoint production |
| Credentials | Secret staging | Secret production |
| Feature flags | Giá trị phục vụ kiểm thử | Giá trị theo chính sách phát hành |
| Quyền deploy | Nhóm phát triển/QA được phép | Nhóm phát hành được phê duyệt |

Không build một JAR riêng chỉ để nhúng endpoint hoặc password production. Hãy dùng biến môi trường hoặc secret manager để giữ binary nhất quán và cấu hình tách biệt.

## Theo dõi và rollback

Khi phát hành, lưu lại tag, commit SHA, package version, checksum, pipeline ID, môi trường và thời điểm deploy. Các thông tin này cho phép truy ngược từ Release record tới package, job build và source code.

Nếu bản mới gây lỗi, rollback nên triển khai lại artifact/version đã biết là tốt từ registry. Không build lại branch cũ rồi giả định kết quả sẽ giống binary đã phát hành. Trước khi rollback, kiểm tra tương thích schema và dữ liệu: quay lại ứng dụng cũ không tự đảo ngược database migration.

Giữ package cũ theo retention policy đủ lâu cho thời gian hỗ trợ và rollback. Nếu package bị xóa hoặc hết hạn, release record vẫn có thể còn nhưng liên kết tải sản phẩm không còn dùng được.

## Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Deploy job không tìm thấy package | Package chưa upload, version path sai hoặc job token không có quyền đọc. | Kiểm tra job publish, package URL, project ID và quyền job token. |
| Checksum không khớp | JAR và checksum đến từ hai lần build khác nhau hoặc package bị ghi đè. | Dừng deploy, đối chiếu commit SHA và tải lại cả hai file từ cùng package version. |
| Staging và production chạy khác binary | Một môi trường build lại hoặc dùng tag image có thể di chuyển. | Chỉ tải cùng package version hoặc container digest và ghi checksum ở cả hai môi trường. |
| Production job không xuất hiện | Tag không khớp rule hoặc ref không đáp ứng điều kiện. | Kiểm tra tag name, pipeline source và protected tag policy. |
| Production job chờ manual | Đây là blocking approval gate theo thiết kế. | Người có quyền deploy kiểm tra và kích hoạt job. |
| Release record không được tạo | Deploy production chưa thành công, job release bị skip hoặc release API/job thất bại. | Kiểm tra dependency, rules và log của `publish_release`. |
| Release có nhưng link package không tải được | Package đã hết hạn, bị xóa hoặc quyền truy cập không đủ. | Kiểm tra retention, package path và quyền người dùng. |
| Rollback không khôi phục được ứng dụng | Artifact cũ không còn hoặc database schema không tương thích. | Giữ lại package cũ và thiết kế migration theo chiến lược tương thích/rollback. |

Khi điều tra, đi theo chuỗi định danh: release tag → commit SHA → pipeline/job build → package version → checksum → deployment environment. Nếu một mắt xích không khớp, dừng phát hành và xác minh sản phẩm trước khi tiếp tục.

## Bài thực hành

1. Tạo protected tag `v2.4.1` từ commit đã review.
2. Cấu hình job `build_and_test` chạy `mvn clean verify`, tạo JAR và SHA-256 checksum.
3. Lưu JAR và checksum thành job artifact, sau đó upload cùng sản phẩm vào Generic Package Registry theo commit SHA.
4. Tạo `deploy_staging` tải package theo SHA, xác minh checksum và triển khai staging.
5. Tạo `deploy_production` tải lại đúng package đó, chờ staging thành công và yêu cầu manual approval trên protected environment.
6. So sánh checksum ở staging và production để xác nhận hai môi trường nhận cùng artifact.
7. Tạo `publish_release` sau production deployment, gắn Release record với tag và liên kết package.
8. Thử thay đổi package version hoặc checksum trong môi trường thử nghiệm; xác nhận job dừng trước khi deploy.
9. Thực hành rollback bằng cách triển khai lại package version cũ và kiểm tra tương thích database.

Khi hoàn thành, bạn có thể tách rõ việc tạo sản phẩm, triển khai và công bố release. Build và test tạo ra một artifact có định danh; các môi trường triển khai cùng artifact đó; Release record cung cấp thông tin và liên kết để người dùng truy xuất đúng bản phát hành.
