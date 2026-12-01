# Tránh dựng lại sản phẩm khi chuyển sang môi trường tiếp theo

## Mục tiêu

Sau bài này, bạn có thể thiết kế pipeline build một lần rồi đưa chính sản phẩm đó qua staging và production. Bạn sẽ biết cách lưu đầu ra thành artifact, chuyển artifact tới nhiều job deploy, xác minh tính toàn vẹn bằng checksum và chọn cơ chế lưu trữ phù hợp khi cần promotion qua nhiều pipeline.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage và runner đến build, kiểm thử, đóng gói và triển khai. Nguyên tắc build once, promote many giúp giảm khác biệt giữa các môi trường: nhóm build và kiểm thử một sản phẩm, sau đó triển khai cùng sản phẩm đó qua các môi trường với cấu hình và secrets riêng.

## Vì sao không nên build lại ở mỗi môi trường?

Hãy tưởng tượng pipeline chạy `mvn package` một lần để deploy staging, rồi chạy lại `mvn package` trong job production. Dù cả hai job dùng cùng commit, đầu ra vẫn có thể khác nếu dependency, image, timestamp, cấu hình build hoặc nguồn bên ngoài thay đổi giữa hai lần chạy.

Nếu staging đã kiểm thử binary A nhưng production nhận binary B, kết quả staging không còn chứng minh trực tiếp cho sản phẩm được phát hành. Build một lần và lưu đầu ra giúp các môi trường nhận cùng một artifact.

Luồng mong muốn:

```mermaid
flowchart LR
    A[Commit] --> B[Build và test một lần]
    B --> C[Artifact + checksum]
    C --> D[Deploy staging]
    C --> E[Deploy production]
    D -->|Staging đạt yêu cầu| E
```

Staging và production có thể dùng endpoint, database, secrets và feature configuration khác nhau. Những giá trị này được cung cấp lúc deploy hoặc lúc ứng dụng chạy; không nên đóng gói mật khẩu hay cấu hình riêng của production vào binary dùng chung.

## Tạo sản phẩm một lần trong job build

Ví dụ dưới đây giả sử ứng dụng Java dùng Maven, tạo file `target/orders-api.jar` và đã cấu hình Maven để `finalName` là `orders-api`. Job build chạy kiểm thử, tạo JAR và sinh checksum:

```yaml
stages:
  - build
  - deploy_staging
  - deploy_production

build_package:
  stage: build
  image: maven:3.9-eclipse-temurin-21
  script:
    - mvn --batch-mode clean verify
    - test -f target/orders-api.jar
    - sha256sum target/orders-api.jar > target/orders-api.jar.sha256
  artifacts:
    name: "orders-api-$CI_COMMIT_SHORT_SHA"
    paths:
      - target/orders-api.jar
      - target/orders-api.jar.sha256
    reports:
      junit: target/surefire-reports/TEST-*.xml
    expire_in: 30 days
```

Trong cấu hình này:

- `mvn --batch-mode clean verify` chạy Maven lifecycle tới `verify`, bao gồm các bước kiểm thử được cấu hình trong dự án.
- `test -f` xác nhận sản phẩm mong đợi đã được tạo. Nếu dự án tạo tên hoặc đường dẫn khác, hãy chỉnh lệnh và `artifacts:paths` cho đúng.
- `sha256sum` tạo checksum từ đúng file JAR vừa build.
- `artifacts:paths` lưu JAR và file checksum để job sau tải về.
- `artifacts:reports:junit` cho GitLab đọc kết quả kiểm thử.
- `expire_in` đặt thời hạn lưu artifact. Hãy chọn thời hạn đủ dài cho thời gian review và phê duyệt phát hành.

Ví dụ Maven cần có cấu hình tên file đầu ra tương ứng, chẳng hạn:

```xml
<build>
  <finalName>orders-api</finalName>
</build>
```

Artifact trong `paths` mặc định chỉ được lưu khi job thành công. JUnit report thuộc `reports` được GitLab xử lý riêng và có thể được upload cả khi job thất bại nếu job đi đến bước upload. Nhờ vậy, pipeline vẫn có báo cáo test fail nhưng không vô tình phát hành JAR từ lần build không đạt.

Job deploy sau này không chạy `mvn package` hoặc `mvn verify` lần nữa. Nó chỉ tải JAR đã được job `build_package` lưu và triển khai đúng file đó.

## Đưa cùng artifact tới staging và production

Trong cùng một pipeline, dùng `needs` với `artifacts: true` để yêu cầu GitLab tải artifact từ job build vào workspace của job deploy. Cả staging và production đều nhận file từ cùng một job nguồn.

```yaml
deploy_staging:
  stage: deploy_staging
  image: alpine:3.21
  needs:
    - job: build_package
      artifacts: true
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never
  environment:
    name: staging
  script:
    - sha256sum --check target/orders-api.jar.sha256
    - ./ci/deploy.sh staging target/orders-api.jar

deploy_production:
  stage: deploy_production
  image: alpine:3.21
  needs:
    - job: build_package
      artifacts: true
    - job: deploy_staging
      artifacts: false
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: false
    - when: never
  environment:
    name: production
  resource_group: production
  script:
    - sha256sum --check target/orders-api.jar.sha256
    - ./ci/deploy.sh production target/orders-api.jar
```

Điểm quan trọng:

- `deploy_staging` tải JAR và checksum từ `build_package`.
- `deploy_production` cũng tải JAR và checksum từ chính `build_package`; nó không nhận một bản build mới từ staging.
- `needs` tới `deploy_staging` với `artifacts: false` tạo điều kiện chờ staging thành công mà không tải artifact của job deploy staging.
- `when: manual` cùng `allow_failure: false` tạo bước deploy production cần được kích hoạt thủ công và có tính chặn pipeline.
- `resource_group: production` giúp tuần tự hóa các job deploy dùng cùng resource group, tránh nhiều deployment production chạy đồng thời.

`./ci/deploy.sh` là script triển khai của dự án. Image `alpine` chỉ phù hợp nếu script và các công cụ cần thiết có sẵn trong image; nếu cần SSH client, cloud CLI hoặc công cụ riêng, hãy dùng image deploy đã chuẩn bị và ghim phiên bản phù hợp. Secrets kết nối staging và production phải được cấp qua CI/CD variables hoặc secret manager với scope phù hợp, không ghi vào artifact.

Trong ví dụ, hai job deploy chỉ được tạo trên default branch. Production là manual gate sau khi staging hoàn tất. Hãy cấu hình thêm protected environment và quyền deploy trong GitLab để chỉ người được phép mới có thể kích hoạt phát hành production.

## Xác minh rằng hai môi trường nhận cùng sản phẩm

Checksum giúp phát hiện file bị thay đổi hoặc hỏng trong quá trình truyền. Job build tạo file `.sha256` cạnh JAR; mỗi job deploy chạy:

```bash
sha256sum --check target/orders-api.jar.sha256
```

Nếu file JAR khác với nội dung được ghi trong checksum, lệnh trả lỗi và job dừng trước khi deploy. Vì checksum được tạo từ sản phẩm build rồi lưu cùng artifact, nó hữu ích để phát hiện sai lệch ngoài ý muốn giữa các bước.

Checksum không phải chữ ký số và không tự chứng minh nguồn gốc đáng tin cậy nếu cả JAR lẫn file checksum đều bị thay thế. Nếu cần bảo đảm chuỗi cung ứng phần mềm mạnh hơn, hãy bổ sung ký artifact, provenance/attestation và xác minh chữ ký ở bước deploy.

Bạn cũng có thể ghi nhận metadata của sản phẩm để truy vết:

- Commit SHA dùng để build.
- Pipeline ID và job ID tạo artifact.
- Phiên bản JDK, Maven và image build.
- Dependency lock hoặc trạng thái dependency đã resolve.
- SHA-256 của JAR.
- Thời điểm build và môi trường deploy.

Metadata có thể được lưu trong manifest đi cùng artifact. Không đưa secret, token hoặc thông tin xác thực vào manifest.

## Artifact và thời hạn lưu trữ

Artifact của GitLab gắn với job và pipeline tạo ra nó. Các job sau trong cùng pipeline có thể tải artifact nếu cấu hình dependency phù hợp. Tuy nhiên, artifact có thể hết hạn theo `expire_in`, bị xóa theo chính sách lưu trữ hoặc không còn sẵn khi một bước promotion được thực hiện muộn.

Vì vậy:

- Đặt `expire_in` dài hơn khoảng thời gian cần cho kiểm thử, review và phê duyệt production.
- Theo dõi trạng thái artifact trong job build và xác nhận nó đã upload thành công.
- Tránh phụ thuộc vào artifact ngắn hạn nếu cần promotion nhiều ngày hoặc nhiều tuần sau.
- Không giả định artifact sẽ tồn tại mãi chỉ vì pipeline vẫn hiển thị trong GitLab.

Nếu production cần được phát hành từ một pipeline khác hoặc ở thời điểm xa hơn, hãy xuất bản sản phẩm vào một kho lưu trữ package/container có vòng đời phù hợp.

## Promotion qua nhiều pipeline bằng Package Registry

Với Generic Package Registry, job build có thể upload JAR và checksum dưới một package version gắn với commit SHA. Pipeline promotion sau đó tải đúng package version này thay vì build lại.

Ví dụ upload từ job đã tạo JAR:

```bash
PACKAGE_VERSION="$CI_COMMIT_SHA"
PACKAGE_NAME="orders-api"
FILE_NAME="orders-api.jar"
PACKAGE_URL="${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/${PACKAGE_NAME}/${PACKAGE_VERSION}"

curl --fail --header "JOB-TOKEN: ${CI_JOB_TOKEN}" \
  --upload-file target/orders-api.jar \
  "${PACKAGE_URL}/${FILE_NAME}"

curl --fail --header "JOB-TOKEN: ${CI_JOB_TOKEN}" \
  --upload-file target/orders-api.jar.sha256 \
  "${PACKAGE_URL}/${FILE_NAME}.sha256"
```

Pipeline ở giai đoạn promotion có thể tải package theo đúng version:

```bash
PACKAGE_VERSION="<full-commit-sha>"
PACKAGE_URL="${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/orders-api/${PACKAGE_VERSION}"
mkdir -p target

curl --fail --header "JOB-TOKEN: ${CI_JOB_TOKEN}" \
  "${PACKAGE_URL}/orders-api.jar" \
  --output target/orders-api.jar

curl --fail --header "JOB-TOKEN: ${CI_JOB_TOKEN}" \
  "${PACKAGE_URL}/orders-api.jar.sha256" \
  --output target/orders-api.jar.sha256

sha256sum --check target/orders-api.jar.sha256
```

Đây là mẫu cho package nằm trong cùng project. Nếu package ở project khác, cần cấu hình quyền job token và quyền đọc package phù hợp. `CI_JOB_TOKEN` được GitLab cấp cho job; không tự in token ra log.

Dùng commit SHA đầy đủ làm package version giúp mỗi revision có một địa chỉ riêng. Cần kiểm soát quyền upload và chính sách package trùng version để không cho một job khác ghi đè sản phẩm đã phát hành. Nếu tổ chức dùng version SemVer, hãy lưu thêm mapping giữa release version, commit SHA và checksum.

Với container image, nguyên tắc tương tự: build image một lần, push lên Container Registry, ghi nhận digest và deploy cùng digest ở các môi trường. Không build lại image riêng cho staging và production nếu mục tiêu là promotion cùng một sản phẩm.

## Cấu hình môi trường tách khỏi artifact

Cùng một binary có thể chạy ở nhiều môi trường nếu cấu hình runtime được cung cấp bên ngoài gói build. Ví dụ:

| Giá trị | Staging | Production | Nơi cung cấp |
| --- | --- | --- | --- |
| Database URL | Endpoint database staging | Endpoint database production | Environment-scoped CI/CD variable hoặc secret manager |
| API credentials | Credential thử nghiệm | Credential production | Secret manager hoặc protected variables |
| Feature flags | Có thể bật tính năng thử nghiệm | Theo chính sách phát hành | Cấu hình runtime |
| JAR và checksum | Cùng artifact từ build job | Cùng artifact từ build job | GitLab artifact hoặc Package Registry |

Không đóng gói mật khẩu database, private key hoặc token vào JAR, Docker image hay file artifact. Nếu cấu hình được nhúng lúc build, hai môi trường có thể cần hai lần build khác nhau, làm mất mục tiêu promotion cùng một sản phẩm.

## Rollback cũng cần dùng đúng sản phẩm đã biết

Khi deployment mới gặp lỗi, rollback nên trỏ tới một artifact/version đã được lưu và xác minh trước đó. Không nên chạy build lại từ branch cũ rồi giả định đầu ra sẽ giống hệt bản phát hành trước.

Hãy giữ metadata của release gồm commit SHA, package version, checksum và môi trường đã triển khai. Với package registry hoặc container registry, giữ lại các version cần thiết theo chính sách retention. Kiểm tra migration và tương thích dữ liệu trước khi rollback ứng dụng; việc quay lại binary cũ không tự đảo ngược thay đổi schema database.

## Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Job deploy không thấy JAR | Job không tải artifact từ `build_package`, đường dẫn artifact sai hoặc artifact đã hết hạn. | Kiểm tra `needs:artifacts`, `artifacts:paths`, trạng thái upload và `expire_in`. |
| Staging và production có checksum khác nhau | Một job đã build lại, tải sai package version hoặc artifact bị thay thế. | Chỉ tải từ cùng build job/package version và so sánh checksum trước deploy. |
| Production chạy trước khi staging hoàn tất | Thiếu quan hệ `needs` hoặc gate staging không chặn pipeline. | Thêm `needs` tới job staging và cấu hình manual/protected gate phù hợp. |
| Checksum verification thất bại | JAR và checksum không cùng một bản hoặc file bị hỏng. | Dừng deploy, tải lại artifact nguồn và điều tra nguyên nhân thay đổi. |
| Artifact biến mất trước khi phê duyệt | `expire_in` ngắn hơn thời gian promotion. | Tăng thời hạn hoặc publish sản phẩm vào Package/Container Registry. |
| Deploy job chạy build lại | Script deploy gọi Maven/Gradle hoặc tạo lại image. | Bỏ bước build trong deploy job; chỉ xác minh và triển khai artifact đã tải. |
| Cùng artifact nhưng ứng dụng chạy khác nhau | Runtime config, secrets, feature flags hoặc dependency bên ngoài khác nhau. | So sánh cấu hình môi trường và giữ chúng tách biệt với binary. |

Khi điều tra, đối chiếu commit SHA, pipeline/job tạo artifact, tên artifact, checksum, job deploy và environment. Những thông tin này giúp xác định sản phẩm đã được build một lần và chuyển qua các môi trường đúng cách hay chưa.

## Bài thực hành

1. Cấu hình Maven tạo `target/orders-api.jar` với tên đầu ra ổn định.
2. Tạo job `build_package` chạy `mvn clean verify`, sinh checksum và lưu JAR cùng checksum thành artifact.
3. Tạo `deploy_staging` tải artifact từ `build_package`, xác minh checksum và triển khai staging.
4. Tạo `deploy_production` tải cùng artifact từ `build_package`, chờ `deploy_staging` thành công và yêu cầu kích hoạt thủ công.
5. Ghi lại checksum trong hai job deploy và xác nhận chúng giống nhau.
6. Thử bỏ `needs:artifacts` hoặc dùng sai đường dẫn trong môi trường thử nghiệm để quan sát lỗi, sau đó sửa cấu hình.
7. Thử đặt thời hạn artifact ngắn trong project thử nghiệm và xác định ảnh hưởng tới bước promotion muộn.
8. Nếu có nhiều pipeline, upload JAR vào Generic Package Registry theo commit SHA rồi tạo job promotion tải đúng version đó.

Khi hoàn thành, bạn có thể build và kiểm thử một lần, lưu sản phẩm cùng metadata, rồi đưa chính artifact đó qua staging và production. Việc tách binary khỏi cấu hình môi trường giúp kết quả đã được xác nhận ở staging trở thành đúng sản phẩm được phát hành.
