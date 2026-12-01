# Phân biệt job artifact với sản phẩm phát hành trong package registry

Bài học này thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Module hướng dẫn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Trong pipeline, một job có thể tạo ra file build, báo cáo kiểm thử hoặc gói cài đặt. GitLab job artifact giúp lưu đầu ra đó gắn với job/pipeline để tải xuống hoặc chuyển cho job khác. Khi sản phẩm đã vượt qua kiểm thử và cần được các pipeline, môi trường hoặc người dùng khác cài đặt, nhóm thường xuất bản nó vào package registry dưới một tên và phiên bản xác định.

Hai cơ chế có liên quan nhưng phục vụ hai giai đoạn khác nhau. Artifact là đầu ra của một lần chạy CI; package trong registry là sản phẩm được công bố để tiêu thụ và quản lý theo vòng đời phát hành. Dùng đúng cơ chế giúp tránh phụ thuộc vào artifact đã hết hạn, đồng thời giữ được khả năng truy vết từ package về job và commit đã tạo ra nó.

Sau bài học, người học có thể phân biệt job artifact, cache và package phát hành; thiết kế luồng build-test-publish; chọn registry theo loại package; xuất bản và tải package bằng token phù hợp; và quản lý version, quyền truy cập, retention cùng metadata nguồn gốc.

## 1. Phân biệt ba loại dữ liệu trong pipeline

| Loại | Mục đích | Vòng đời và cách sử dụng | Ví dụ |
| --- | --- | --- | --- |
| Job artifact | Lưu đầu ra của một job để tải xuống hoặc chuyển sang job khác | Gắn với job/pipeline, chịu `expire_in` và chính sách lưu artifact của GitLab | `dist/app.jar`, JUnit report, gói build để job publish sử dụng |
| Cache | Tăng tốc bằng cách tái sử dụng dữ liệu có thể tạo lại | Được khôi phục/ghi theo cache key và policy; có thể miss, bị thay thế hoặc hết hạn | Maven local repository, npm download cache, Gradle dependency cache |
| Package phát hành | Phân phối sản phẩm có tên và version để các consumer cài đặt hoặc tải về | Lưu trong package registry, có quyền truy cập và chính sách retention/cleanup riêng | Maven artifact, npm package, NuGet package, Generic Package |

Artifact và cache không nên được dùng thay package registry khi cần phân phối sản phẩm lâu dài. Cache không bảo đảm tính đúng đắn của đầu ra; artifact có thể hết hạn theo retention. Package registry cung cấp địa chỉ và định danh version để pipeline khác, hệ thống triển khai hoặc người dùng lấy đúng sản phẩm đã công bố.

```mermaid
flowchart TD
    A[Source code tại commit] --> B[Build job]
    B --> C[Job artifact]
    C --> D[Test và kiểm tra chất lượng]
    D --> E{Đạt điều kiện phát hành?}
    E -- Không --> F[Dừng pipeline hoặc sửa lỗi]
    E -- Có --> G[Publish job]
    G --> H[Package registry]
    H --> I[Pipeline hoặc ứng dụng consumer]
    H --> J[Deploy môi trường]
    B -. dữ liệu có thể tái tạo .-> K[Cache]
```

Trong luồng này, artifact chuyển sản phẩm từ job build sang test/publish. Sau khi vượt quality gate, publish job đưa package vào registry. Cache chỉ giúp giảm thời gian tải dependency trong các bước build.

## 2. Job artifact: đầu ra của một lần chạy CI

GitLab Runner thu thập các file khớp `artifacts:paths` khi job kết thúc và upload chúng lên GitLab. Artifact được gắn với job đã tạo ra nó. Job khác có thể tải artifact theo quan hệ stage, `dependencies` hoặc `needs`.

```yaml
build-app:
  stage: build
  script:
    - ./mvnw -B -ntp clean package
    - mkdir -p dist
    - cp target/app.jar dist/
  artifacts:
    name: "app-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/app.jar
    expire_in: 1 week
```

`paths` chỉ định đầu ra cần lưu. Đường dẫn được tính tương đối từ `CI_PROJECT_DIR`. `name` giúp nhận diện artifact trong giao diện, còn `expire_in` quy định thời hạn lưu. Nếu không khai báo `expire_in`, GitLab áp dụng thời hạn mặc định được cấu hình cho project/instance. Tùy cài đặt, artifact của pipeline thành công mới nhất trên một ref có thể được giữ lại lâu hơn thời hạn thông thường.

### Dùng artifact giữa các job

Job publish có thể tải artifact của job build trong cùng pipeline:

```yaml
publish-app:
  stage: publish
  needs:
    - job: build-app
      artifacts: true
  script:
    - test -f dist/app.jar
    - ./scripts/publish-package.sh dist/app.jar
```

Với `needs`, GitLab chỉ tải artifact từ các job được liệt kê và có `artifacts: true`. Job có thể dùng artifact làm đầu vào để kiểm tra hoặc xuất bản. Không cần build lại một lần nữa trong job publish nếu mục tiêu là phát hành chính xác binary đã được test.

### Artifact không phải kho phát hành dài hạn

Artifact phù hợp để chuyển dữ liệu trong một pipeline hoặc lưu đầu ra phục vụ review ngắn hạn. Nó có thể bị xóa khi hết hạn, khi quản trị viên dọn dẹp hoặc theo chính sách lưu trữ. Người dùng cũng cần quyền truy cập job/project tương ứng để tải artifact.

Nếu cần lưu package qua nhiều pipeline, nhiều lần triển khai hoặc cung cấp cho dự án khác, hãy publish vào package registry hoặc kho phát hành phù hợp. Không đặt `expire_in: never` cho mọi artifact như một cách thay thế registry; điều đó có thể làm tăng dung lượng lưu trữ và khiến việc quản lý phiên bản khó khăn.

## 3. Package registry: sản phẩm được công bố để tiêu thụ

Package registry lưu package theo định danh như loại package, tên, phiên bản và file. Consumer có thể lấy package bằng package manager hoặc API registry mà không cần mở job CI ban đầu.

Ví dụ các loại registry thường gặp trong GitLab:

| Loại package | Consumer thường dùng | Ví dụ sản phẩm |
| --- | --- | --- |
| Maven | Maven/Gradle | JAR, POM, thư viện Java |
| npm | npm/yarn/pnpm | JavaScript/TypeScript library |
| NuGet | NuGet/dotnet | .NET library hoặc package nội bộ |
| PyPI | pip/twine | Python wheel hoặc source distribution |
| Composer | Composer | PHP library |
| Generic | HTTP/API hoặc script tải file | Binary, archive, installer, CLI bundle |

GitLab Container Registry là dịch vụ registry liên quan dành cho OCI/Docker images, với luồng tag, manifest và digest riêng. Nó không phải cùng endpoint hay cùng định dạng với Maven/npm/Generic Package Registry, dù đều có thể đóng vai trò nơi phân phối sản phẩm build.

### Package version và định danh

Một package nên có version phản ánh chính sách phát hành. Có thể dùng semantic version như `2.4.1`, version phát triển như `2.4.1-rc.2`, hoặc version gắn với commit/build như `sha-<short-sha>`.

| Kiểu version | Mục đích | Lưu ý |
| --- | --- | --- |
| Semantic version | Phát hành cho consumer theo hợp đồng tương thích | Cần quy tắc tăng major/minor/patch nhất quán |
| Pre-release version | Kiểm thử bản alpha, beta hoặc release candidate | Không nhầm với version production ổn định |
| Commit/build version | Truy vết chính xác một lần build | Hữu ích cho snapshot/internal builds; không thay thế version sản phẩm nếu có hợp đồng API |
| Container tag + digest | Định danh image và nội dung manifest | Dùng digest để pin nội dung; tag có thể được cập nhật theo chính sách registry |

Không publish mọi commit lên cùng một version ổn định nếu registry hoặc consumer không có quy tắc xử lý duplicate rõ ràng. Một số registry cho phép nhiều file trong cùng version, một số có chính sách chặn hoặc xử lý duplicate khác nhau. Hãy kiểm tra hành vi của package format và project setting; không giả định upload lại cùng version sẽ ghi đè an toàn.

## 4. Chọn nơi lưu sản phẩm phát hành

Package registry phù hợp khi sản phẩm cần được cài đặt hoặc tải về theo version. Hãy chọn loại registry dựa trên định dạng consumer sử dụng:

- Thư viện Java được tiêu thụ qua Maven/Gradle nên được publish dưới dạng Maven package, kèm POM và metadata cần thiết.
- Thư viện JavaScript nên được publish vào npm registry để consumer cài qua package manager.
- Binary hoặc gói cài đặt không thuộc định dạng package manager có thể dùng Generic Package Registry.
- Container image nên được push vào Container Registry theo repository/tag/digest.
- Bản phát hành cần release notes và trang tổng hợp có thể tạo GitLab Release, sau đó liên kết đến package hoặc image đã publish.

Đừng chọn Generic Package Registry chỉ vì dễ upload nếu consumer cần Maven/npm metadata để resolve dependency. Ngược lại, đừng ép một binary độc lập vào Maven/npm format nếu không có nhu cầu tiêu thụ theo hệ sinh thái đó.

## 5. Xuất bản Generic Package từ GitLab CI

Generic Package Registry phù hợp với file có version như archive, binary hoặc installer. API upload dùng project ID, package name, package version và tên file.

Ví dụ pipeline chỉ publish khi chạy trên protected tag:

```yaml
stages:
  - build
  - test
  - publish

build-bundle:
  stage: build
  script:
    - ./scripts/build-release.sh
    - mkdir -p dist
    - tar -czf dist/app.tar.gz build/
    - sha256sum dist/app.tar.gz > dist/app.tar.gz.sha256
  artifacts:
    paths:
      - dist/app.tar.gz
      - dist/app.tar.gz.sha256
    expire_in: 7 days

test-bundle:
  stage: test
  needs:
    - job: build-bundle
      artifacts: true
  script:
    - sha256sum -c dist/app.tar.gz.sha256
    - ./scripts/smoke-test-bundle.sh dist/app.tar.gz

publish-bundle:
  stage: publish
  needs:
    - job: build-bundle
      artifacts: true
    - job: test-bundle
      artifacts: false
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - test -n "$CI_COMMIT_TAG"
    - curl --fail --show-error --header "JOB-TOKEN: $CI_JOB_TOKEN" --upload-file dist/app.tar.gz "$CI_API_V4_URL/projects/$CI_PROJECT_ID/packages/generic/my-app/$CI_COMMIT_TAG/app.tar.gz"
    - curl --fail --show-error --header "JOB-TOKEN: $CI_JOB_TOKEN" --upload-file dist/app.tar.gz.sha256 "$CI_API_V4_URL/projects/$CI_PROJECT_ID/packages/generic/my-app/$CI_COMMIT_TAG/app.tar.gz.sha256"
```

Luồng này tạo bundle một lần, lưu tạm bằng artifact, xác minh checksum và test bundle, rồi publish đúng file đó khi pipeline chạy trên protected tag. `CI_JOB_TOKEN` được gửi trong header `JOB-TOKEN`; token không được in ra log. Project cần cho phép job token thực hiện thao tác package registry theo cấu hình GitLab hiện tại.

Đường dẫn package có dạng:

```text
${CI_API_V4_URL}/projects/<project-id>/packages/generic/<package-name>/<package-version>/<file-name>
```

Trong ví dụ, `my-app` là package name và `$CI_COMMIT_TAG` là package version. Hãy chọn quy tắc version phù hợp; nếu tag không tuân theo quy ước package, cần chuẩn hóa hoặc xác thực trước khi publish. Không cho pipeline từ branch không tin cậy publish vào namespace phát hành ổn định.

### Tải Generic Package trong job khác

Job consumer có thể tải package bằng API cùng định danh package:

```yaml
download-release:
  stage: deploy
  script:
    - mkdir -p release
    - curl --fail --show-error --header "JOB-TOKEN: $CI_JOB_TOKEN" --output release/app.tar.gz "$CI_API_V4_URL/projects/$CI_PROJECT_ID/packages/generic/my-app/$APP_VERSION/app.tar.gz"
    - curl --fail --show-error --header "JOB-TOKEN: $CI_JOB_TOKEN" --output release/app.tar.gz.sha256 "$CI_API_V4_URL/projects/$CI_PROJECT_ID/packages/generic/my-app/$APP_VERSION/app.tar.gz.sha256"
    - cd release && sha256sum -c app.tar.gz.sha256
```

Nếu consumer nằm ở project khác, kiểm tra quyền truy cập package và chính sách job token allowlist/cross-project permissions. Không giả định `CI_JOB_TOKEN` của mọi project có thể đọc mọi package riêng tư.

## 6. Publish Maven hoặc npm package

Khi sản phẩm là thư viện được consumer cài qua package manager, publish theo định dạng package giúp giải quyết dependency và version tự nhiên hơn.

### Maven package

Maven project thường khai báo `distributionManagement` trong `pom.xml` để xác định repository đích. Credential được cung cấp qua Maven `settings.xml` hoặc cơ chế CI phù hợp, không commit password/token vào POM.

Ví dụ phần cấu hình POM:

```xml
<distributionManagement>
  <repository>
    <id>gitlab-maven</id>
    <url>${env.CI_API_V4_URL}/projects/${env.CI_PROJECT_ID}/packages/maven</url>
  </repository>
</distributionManagement>
```

`id` phải khớp với server ID trong Maven settings. Ví dụ job tạo settings tạm bằng biến môi trường:

```yaml
publish-maven:
  image: maven:3.9-eclipse-temurin-21
  stage: publish
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - mkdir -p "$CI_PROJECT_DIR/.m2"
    - |
      cat > "$CI_PROJECT_DIR/.m2/settings.xml" <<EOF
      <settings>
        <servers>
          <server>
            <id>gitlab-maven</id>
            <username>gitlab-ci-token</username>
            <password>${CI_JOB_TOKEN}</password>
          </server>
        </servers>
      </settings>
      EOF
    - mvn -B -ntp -s "$CI_PROJECT_DIR/.m2/settings.xml" deploy
    - rm -f "$CI_PROJECT_DIR/.m2/settings.xml"
```

Đây là mẫu minh họa cách truyền credential vào settings tạm; kiểm tra endpoint Maven, quyền token và cấu hình Maven của project theo GitLab version đang dùng. Không bật shell tracing quanh bước tạo settings. File tạm không được khai báo thành artifact/cache và cần được xóa sau khi publish. Với môi trường cần kiểm soát chặt hơn, dùng secret file hoặc cơ chế credential helper được tổ chức phê duyệt.

### npm package

GitLab hỗ trợ npm registry. Project cần cấu hình registry URL và credential cho đúng scope/package. Không commit token vào `.npmrc`; có thể tạo file cấu hình tạm trong job và xóa sau khi publish.

```yaml
publish-npm:
  image: node:22
  stage: publish
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - printf '//%s/api/v4/projects/%s/packages/npm/:_authToken=%s\n' "$CI_SERVER_HOST" "$CI_PROJECT_ID" "$CI_JOB_TOKEN" > .npmrc
    - npm publish
    - rm -f .npmrc
```

Mẫu `.npmrc` cần khớp registry URL và cấu hình package scope trong project. Nếu package nằm dưới namespace hoặc group, hãy dùng endpoint và cấu hình mà GitLab hướng dẫn cho project/group registry tương ứng. Không đưa `.npmrc` vào artifact hoặc cache; không in nội dung file ra log.

## 7. Container image là sản phẩm phát hành trong Container Registry

Với ứng dụng đóng gói thành container, sản phẩm phát hành thường là image được push vào GitLab Container Registry. Job artifact có thể lưu file tar để chuyển giữa job, nhưng consumer triển khai thường pull image từ registry theo tag hoặc digest.

Ví dụ luồng tổng quát:

```yaml
build-image:
  stage: publish
  image: docker:27-cli
  services:
    - name: docker:27-dind
      alias: docker
  variables:
    DOCKER_HOST: tcp://docker:2375
    DOCKER_TLS_CERTDIR: ""
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - echo "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" -u "$CI_REGISTRY_USER" --password-stdin
    - docker build -t "$CI_REGISTRY_IMAGE:$CI_COMMIT_TAG" .
    - docker push "$CI_REGISTRY_IMAGE:$CI_COMMIT_TAG"
```

Ví dụ yêu cầu runner và Docker-in-Docker được cấu hình đúng; một số mô hình build không đặc quyền hoặc builder khác có thể phù hợp hơn. Không bật privileged mode chỉ để làm ví dụ chạy được nếu chưa đánh giá ranh giới bảo mật của runner. GitLab cung cấp predefined variables cho registry; tránh in credential ra log.

Tag image giúp người dùng tìm bản phát hành, còn digest định danh nội dung image. Với triển khai cần tính bất biến, nên ghi nhận và triển khai theo digest sau khi image đã được xác minh, thay vì chỉ dựa vào tag có thể được cập nhật.

## 8. GitLab Release và release assets

GitLab Release là đối tượng phát hành gắn với một tag, có thể chứa mô tả, release notes và liên kết đến các asset. Release không thay thế package registry. Một cách tổ chức thường gặp là:

1. Build job tạo binary và checksum.
2. Test job xác minh binary.
3. Publish job đưa package vào Generic/Maven/npm hoặc Container Registry.
4. Release job tạo GitLab Release cho tag và thêm link đến package đã publish.

Như vậy, registry lưu sản phẩm có thể tải/cài đặt; GitLab Release cung cấp trang tổng hợp thông tin phát hành và các liên kết. Nếu link asset trỏ đến job artifact, asset đó vẫn chịu vòng đời và quyền truy cập của artifact nguồn. Để phân phối lâu dài, nên liên kết đến package registry hoặc kho phát hành có retention phù hợp.

## 9. Truy vết package về đúng lần build

Khi publish, hãy giữ metadata đủ để xác định package được tạo từ commit và pipeline nào. Tối thiểu nên lưu:

- Package name và version.
- Commit SHA và ref/tag nguồn.
- Pipeline ID và job ID tạo package.
- Build tool, JDK/runtime, dependency lock và image digest nếu có.
- Checksum của file hoặc digest của image.
- Kết quả test/quality gate đã được chạy trước publish.

Có thể đóng gói metadata vào file `build-info.txt`:

```bash
cat > dist/build-info.txt <<EOF
project=$CI_PROJECT_PATH
commit=$CI_COMMIT_SHA
ref=$CI_COMMIT_REF_NAME
pipeline=$CI_PIPELINE_ID
job=$CI_JOB_ID
EOF
```

File metadata này không chứa credential và có thể được publish cùng package. Không ghi biến môi trường toàn bộ hoặc token vào build info. Với yêu cầu chuỗi cung ứng phần mềm cao hơn, có thể tạo provenance/SBOM và ký package/image bằng khóa được quản lý an toàn; consumer xác minh chữ ký trước khi triển khai.

### Build once, promote the same package

Một nguyên tắc phát hành quan trọng là build sản phẩm một lần, sau đó kiểm thử và promote cùng sản phẩm qua các môi trường. Tránh build lại riêng cho staging và production từ cùng source nếu không bảo đảm toolchain, dependency, timestamp và cấu hình hoàn toàn giống nhau.

Luồng khuyến nghị:

1. Build từ commit/tag đã xác định.
2. Tạo artifact tạm và kiểm thử artifact đó.
3. Publish package với version hoặc digest duy nhất theo chính sách.
4. Deploy staging bằng đúng package version/digest đã publish.
5. Sau approval, deploy production bằng chính package đó.
6. Ghi nhận version/digest và môi trường đã nhận package.

Nếu cấu hình runtime khác nhau giữa môi trường, truyền cấu hình qua environment/secrets lúc triển khai; không rebuild binary chỉ để nhúng endpoint hoặc credential của từng môi trường.

## 10. Quyền truy cập và chính sách version

Package registry có thể chứa sản phẩm nội bộ hoặc mã nguồn đã biên dịch. Hãy quản lý quyền publish và download theo vai trò:

- Chỉ job phát hành trên protected branch/tag hoặc pipeline được phê duyệt mới có quyền publish version ổn định.
- Job merge request/fork chỉ nên build/test; không cấp quyền publish package production.
- Consumer chỉ nhận quyền đọc package cần thiết; không dùng deploy token có quyền ghi rộng cho mọi pipeline.
- Dùng `CI_JOB_TOKEN` khi endpoint và chính sách GitLab hỗ trợ, giới hạn cross-project access/allowlist.
- Credential lâu dài nên được quản lý qua CI/CD variables/secrets hoặc secret manager, có rotation và quyền tối thiểu.
- Không publish secret, file `.env`, debug log hoặc test data vào package.

Quy tắc version nên được tự động kiểm tra. Ví dụ, tag release cần tuân theo semantic version, package version không được rỗng và package đã phát hành không nên bị thay thế âm thầm. Nếu cần sửa sản phẩm, tạo version mới hoặc dùng quy trình sửa lỗi có audit rõ ràng.

## 11. Retention và cleanup

Artifact và package registry có chính sách lưu trữ riêng:

| Nội dung | Cách quản lý vòng đời |
| --- | --- |
| Job artifact | `expire_in`, tùy chọn giữ artifact pipeline thành công mới nhất, thao tác Keep và giới hạn instance/project |
| Cache | Cache key, clear cache, backend lifecycle và chính sách lưu cache |
| Package registry | Package cleanup policy, quyền xóa, quy tắc version và retention của registry/storage |
| Container image | Image cleanup policy, tag retention, manifest/layer storage và quy trình giữ digest phát hành |
| GitLab Release | Quy trình quản lý release/tag và các asset link liên quan |

`expire_in` trong `artifacts:` không tự động đặt thời hạn cho package đã publish. Khi xóa artifact build sau một tuần, package đã upload vào registry vẫn có thể tồn tại. Ngược lại, cleanup package registry có thể xóa package theo chính sách riêng mà không thay đổi job artifact ban đầu.

Trước khi bật cleanup, xác định version nào đang được staging/production sử dụng, version nào cần rollback và package nào cần giữ để audit. Không xóa tất cả package cũ chỉ dựa vào ngày tạo nếu vẫn còn môi trường đang tham chiếu đến chúng.

## 12. Chẩn đoán lỗi publish và download

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Publish job không tìm thấy file | Artifact không được tải hoặc đường dẫn sai | Kiểm tra `needs:artifacts`, `artifacts:paths`, `pwd` và file trong workspace |
| Upload package trả về 401/403 | Token không hợp lệ hoặc job token không có quyền | Kiểm tra loại token, scope, job token permissions/allowlist và quyền project |
| Upload trả về 404 | Sai project ID, package endpoint, package name hoặc URL | Kiểm tra `CI_API_V4_URL`, project path/ID và định dạng endpoint |
| Publish version bị từ chối | Duplicate/version policy hoặc package metadata không hợp lệ | Kiểm tra package đã tồn tại và quy tắc duplicate của registry |
| Consumer không tải được package riêng tư | Thiếu quyền đọc hoặc token từ project khác không được cho phép | Kiểm tra package visibility và cross-project job token access |
| Download thành công nhưng file không đúng | Version/tag trỏ đến package khác hoặc package bị thay thế | Kiểm tra checksum, metadata, commit SHA và pipeline nguồn |
| Artifact hết hạn trước publish | Job publish chạy muộn hoặc producer retention quá ngắn | Tăng `expire_in` đủ cho pipeline; publish sớm sau quality gate |
| Package biến mất sau một thời gian | Cleanup policy hoặc thao tác xóa registry | Kiểm tra package cleanup, retention và audit log |

Quy trình điều tra:

1. Xác nhận build job tạo đúng file và upload artifact thành công.
2. Xác nhận publish job tải artifact từ đúng producer trong cùng pipeline.
3. In metadata không nhạy cảm: project, ref, commit, pipeline ID và package version.
4. Kiểm tra endpoint, loại registry và định dạng package.
5. Kiểm tra token và quyền publish/download; không in token ra log.
6. Sau upload, tải lại package hoặc kiểm tra registry metadata và so sánh checksum.
7. Ghi nhận package version/digest để deploy và rollback.

## 13. Pipeline mẫu: build, test, publish và deploy

Ví dụ tổng hợp dưới đây dùng Generic Package Registry. Build job tạo file và checksum; test job xác minh; publish job upload khi có protected tag; deploy job tải đúng version từ registry.

```yaml
stages:
  - build
  - test
  - publish
  - deploy

build-release:
  stage: build
  script:
    - ./scripts/build-release.sh
    - mkdir -p dist
    - cp build/app.tar.gz dist/
    - sha256sum dist/app.tar.gz > dist/app.tar.gz.sha256
  artifacts:
    paths:
      - dist/app.tar.gz
      - dist/app.tar.gz.sha256
    expire_in: 3 days

test-release:
  stage: test
  needs:
    - job: build-release
      artifacts: true
  script:
    - sha256sum -c dist/app.tar.gz.sha256
    - ./scripts/test-release.sh dist/app.tar.gz

publish-release:
  stage: publish
  needs:
    - job: build-release
      artifacts: true
    - job: test-release
      artifacts: false
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - curl --fail --show-error --header "JOB-TOKEN: $CI_JOB_TOKEN" --upload-file dist/app.tar.gz "$CI_API_V4_URL/projects/$CI_PROJECT_ID/packages/generic/my-app/$CI_COMMIT_TAG/app.tar.gz"
    - curl --fail --show-error --header "JOB-TOKEN: $CI_JOB_TOKEN" --upload-file dist/app.tar.gz.sha256 "$CI_API_V4_URL/projects/$CI_PROJECT_ID/packages/generic/my-app/$CI_COMMIT_TAG/app.tar.gz.sha256"

deploy-staging:
  stage: deploy
  needs:
    - job: publish-release
      artifacts: false
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - mkdir -p release
    - curl --fail --show-error --header "JOB-TOKEN: $CI_JOB_TOKEN" --output release/app.tar.gz "$CI_API_V4_URL/projects/$CI_PROJECT_ID/packages/generic/my-app/$CI_COMMIT_TAG/app.tar.gz"
    - curl --fail --show-error --header "JOB-TOKEN: $CI_JOB_TOKEN" --output release/app.tar.gz.sha256 "$CI_API_V4_URL/projects/$CI_PROJECT_ID/packages/generic/my-app/$CI_COMMIT_TAG/app.tar.gz.sha256"
    - cd release && sha256sum -c app.tar.gz.sha256
    - ./scripts/deploy-staging.sh release/app.tar.gz
```

Đây là mẫu để minh họa publish và download. `deploy-staging` khai báo phụ thuộc vào `publish-release`, vì vậy chỉ tải package sau khi publish job hoàn tất. Nếu deploy production, thêm protected environment và approval theo quy trình tổ chức. Đường dẫn script triển khai phải tồn tại trong image/workspace của job; nếu deploy job cần mã nguồn, hãy checkout hoặc cung cấp script theo cách phù hợp.

## 14. Ghi nhớ khi thiết kế đóng gói và xuất bản

- Job artifact lưu đầu ra của một lần chạy CI và chịu retention của artifact.
- Cache chỉ tăng tốc dữ liệu có thể tái tạo; không dùng cache làm sản phẩm phát hành.
- Package registry lưu sản phẩm theo tên/version để consumer tải hoặc cài đặt qua pipeline khác.
- Chọn registry theo định dạng consumer: Maven, npm, NuGet, PyPI, Generic hoặc Container Registry.
- Dùng `needs:artifacts` để publish chính binary đã được build/test trong pipeline hiện tại.
- Publish version ổn định từ protected tag/branch và job có quyền phù hợp.
- Gắn package với commit SHA, pipeline ID, checksum hoặc image digest để truy vết.
- `expire_in` của job artifact không điều khiển retention của package registry.
- GitLab Release cung cấp release notes và asset links; package registry vẫn là nơi lưu package theo định dạng/version.
- Build một lần, kiểm thử một lần và promote cùng package qua các môi trường.

Artifact giúp các job phối hợp trong một pipeline; package registry giúp sản phẩm được công bố và tiêu thụ qua nhiều pipeline hoặc môi trường. Khi version, quyền truy cập, metadata và retention được thiết kế rõ ràng, quy trình phát hành có thể truy vết, triển khai lặp lại và rollback về đúng sản phẩm đã được kiểm chứng.
