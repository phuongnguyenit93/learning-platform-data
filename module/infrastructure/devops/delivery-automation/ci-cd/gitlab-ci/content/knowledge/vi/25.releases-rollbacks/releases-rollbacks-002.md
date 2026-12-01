# Pipeline theo tag với quy ước phiên bản của dự án

Bài học này thuộc chương **Phát hành và quay lui** của module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Module hướng dẫn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Một pipeline thông thường có thể chạy mỗi khi developer push commit hoặc tạo merge request. Pipeline phát hành thường cần một tín hiệu rõ ràng hơn: dự án đã quyết định tạo phiên bản mới và gắn phiên bản đó với một commit cụ thể. Git tag thường được dùng làm tín hiệu này. Khi tag được push lên GitLab, tag pipeline có thể xác minh quy ước phiên bản, build đúng commit, chạy kiểm thử, publish package/image và tạo thông tin phát hành.

Quy ước tag cần nhất quán với version trong mã nguồn và package registry. Nếu tag là `v2.4.1` nhưng Maven/npm package lại mang version `2.4.0`, người dùng có thể tải nhầm hoặc không truy vết được binary đã phát hành. Bài học này trình bày cách tổ chức tag stable và prerelease, nhận diện tag pipeline, kiểm tra version, bảo vệ quyền tạo tag và giữ liên kết giữa source commit, artifact và sản phẩm phát hành.

## 1. Vì sao dùng Git tag để kích hoạt pipeline phát hành?

Branch biểu diễn dòng phát triển tiếp tục thay đổi. Tag thường biểu diễn một mốc cụ thể trong lịch sử Git, chẳng hạn phiên bản `v2.4.1`. Khi tag được tạo và push, GitLab có thể tạo pipeline trên commit mà tag trỏ tới.

Luồng phát hành điển hình:

```mermaid
flowchart TD
    A[Merge thay đổi vào nhánh phát hành] --> B[Quyết định version]
    B --> C[Tạo Git tag]
    C --> D[Tag pipeline]
    D --> E[Kiểm tra tag và version]
    E --> F[Build đúng commit]
    F --> G[Kiểm thử artifact]
    G --> H{Quality gate đạt?}
    H -- Không --> I[Dừng phát hành và sửa lỗi]
    H -- Có --> J[Publish package hoặc image]
    J --> K[Tạo release notes]
    K --> L[Deploy theo approval]
```

Tag pipeline có một số lợi ích:

- Xác định commit cụ thể được chọn để phát hành.
- Tách công việc release khỏi pipeline kiểm tra mọi commit trên branch.
- Dùng tên tag làm version cho package, image và release notes.
- Dễ truy vết package đã phát hành về source commit.
- Có thể giới hạn quyền phát hành bằng protected tags và protected environments.
- Hỗ trợ tái triển khai hoặc rollback bằng version đã biết.

Tag không tự chứa binary. Nó chỉ là một Git reference trỏ tới commit. Pipeline vẫn phải build, test và publish sản phẩm, sau đó lưu metadata liên kết package với tag và commit.

## 2. Thiết kế quy ước version cho dự án

Trước khi cấu hình `.gitlab-ci.yml`, nhóm cần thống nhất cách đặt tên tag. Một quy ước phổ biến là Semantic Versioning (SemVer):

```text
vMAJOR.MINOR.PATCH
```

Ví dụ:

| Thành phần | Khi tăng | Ví dụ từ `v2.4.1` |
| --- | --- | --- |
| MAJOR | Có thay đổi không tương thích với hợp đồng API hoặc cách sử dụng đã công bố | `v3.0.0` |
| MINOR | Thêm chức năng tương thích ngược | `v2.5.0` |
| PATCH | Sửa lỗi tương thích ngược | `v2.4.2` |

SemVer là quy ước giao tiếp về tương thích. Nó chỉ hữu ích khi nhóm áp dụng nhất quán và mô tả rõ phạm vi public API của sản phẩm. Không nên tăng version tùy ý theo số lần build nếu consumer cần hiểu mức độ tương thích.

### Stable và prerelease

Một version có thể có hậu tố prerelease:

```text
v2.5.0-alpha.1
v2.5.0-beta.2
v2.5.0-rc.1
v2.5.0
```

`alpha`, `beta` và `rc` biểu thị các giai đoạn trước khi phát hành ổn định. Theo SemVer, prerelease có độ ưu tiên thấp hơn version stable tương ứng. Ví dụ `2.5.0-rc.1` có thứ tự thấp hơn `2.5.0`.

Một chính sách có thể là:

- `vX.Y.Z-alpha.N`: bản thử nghiệm nội bộ.
- `vX.Y.Z-beta.N`: bản beta cho nhóm kiểm thử hoặc người dùng thử nghiệm.
- `vX.Y.Z-rc.N`: ứng viên phát hành, cần hoàn tất quality gate.
- `vX.Y.Z`: bản stable dành cho consumer production.

Không publish prerelease vào cùng kênh/version stable nếu package manager hoặc consumer không phân biệt được. Có thể dùng package version có hậu tố prerelease, registry channel hoặc repository riêng theo chính sách dự án.

### Quy ước theo loại sản phẩm

| Sản phẩm | Quy ước ví dụ | Điều cần giữ nhất quán |
| --- | --- | --- |
| Thư viện Java/Maven | Git tag `v2.4.1`, Maven version `2.4.1` | Bỏ tiền tố `v` khi cần đưa vào Maven coordinates |
| npm package | Git tag `v2.4.1`, `package.json` version `2.4.1` | Package manager dùng version không có `v` |
| Generic package | Tên package `my-app`, version `2.4.1` | File trong registry gắn với đúng version của tag |
| Container image | Tag `2.4.1`, có thể thêm tag commit SHA | Ghi nhận digest bất biến của image đã publish |
| Ứng dụng có nhiều module | Tag `v2.4.1` ở repository hoặc version từng module theo policy | Xác định tag đại diện cho toàn monorepo hay một component |

Nếu dự án đã có quy ước version riêng, pipeline phải tuân theo quy ước đó. Không tự chuyển sang SemVer hoặc thêm tiền tố `v` chỉ vì một ví dụ CI dùng cách đặt tên này.

## 3. Tạo và quản lý Git tag

Tag phát hành nên được tạo từ commit đã qua review và quality gate. Với annotated tag, Git lưu thông tin tag message, người tạo và thời điểm; signed tag có thể bổ sung xác minh chữ ký nếu dự án đã thiết lập trust key.

Ví dụ tạo annotated tag:

```bash
git checkout main
git pull --ff-only origin main
git tag -a v2.4.1 -m "Release v2.4.1"
git push origin v2.4.1
```

Lệnh trên tạo tag trỏ tới commit hiện tại của `main`, sau đó push tag lên GitLab. Trước khi chạy, cần xác nhận commit hiện tại là commit dự kiến phát hành và version chưa được dùng.

Nếu dự án yêu cầu signed tag và đã cấu hình GPG signing:

```bash
git tag -s v2.4.1 -m "Release v2.4.1"
git verify-tag v2.4.1
git push origin v2.4.1
```

Signed tag chỉ hữu ích khi hệ thống có quy trình quản lý và xác minh public key đáng tin cậy. Việc tag có chữ ký không tự chứng minh nội dung code đã được review hoặc kiểm thử.

### Bảo vệ tag phát hành

Trong GitLab, cấu hình protected tags với pattern phù hợp, ví dụ `v*`, để giới hạn vai trò được tạo tag khớp pattern. Quyền tạo tag phát hành nên thuộc về maintainer hoặc quy trình release được tổ chức cho phép.

Một số nguyên tắc:

- Chỉ tạo stable tag từ commit đã được merge và phê duyệt.
- Giới hạn người có quyền tạo protected tag.
- Không di chuyển tag đã phát hành sang commit khác.
- Không xóa rồi tạo lại cùng tên tag để thay thế binary mà không có quy trình audit rõ ràng.
- Ghi lại tag, commit SHA, pipeline ID và package digest.
- Nếu phát hiện lỗi sau phát hành, tạo version sửa lỗi mới thay vì sửa nội dung tag cũ.

Protected tag giới hạn ai có thể tạo hoặc cập nhật tag theo quyền GitLab; nó không thay thế chính sách bất biến của package registry hoặc quy trình ký/xác minh release.

## 4. Nhận diện tag pipeline trong GitLab CI

GitLab cung cấp các predefined variables để phân biệt tag pipeline với branch pipeline:

| Biến | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `CI_COMMIT_TAG` | Tên tag đã kích hoạt pipeline | Có giá trị trong tag pipeline |
| `CI_COMMIT_SHA` | Commit SHA mà pipeline đang chạy | Là commit được tag trỏ tới |
| `CI_COMMIT_REF_NAME` | Tên ref hiện tại | Là tên tag trong tag pipeline, tên branch trong branch pipeline |
| `CI_COMMIT_REF_PROTECTED` | Cho biết ref có được bảo vệ hay không | Có thể dùng để giới hạn publish/deploy |
| `CI_PIPELINE_SOURCE` | Nguồn tạo pipeline | Với thao tác push tag thông thường, thường là `push` |
| `CI_COMMIT_BRANCH` | Tên branch trong branch pipeline | Không được đặt trong tag pipeline; không dùng biến này để nhận diện tag |

Điều kiện phổ biến để nhận diện tag:

```yaml
release-job:
  rules:
    - if: '$CI_COMMIT_TAG'
  script:
    - echo "Release tag: $CI_COMMIT_TAG"
    - echo "Commit: $CI_COMMIT_SHA"
```

Nên dùng `CI_COMMIT_TAG` để xác định tag pipeline. `CI_PIPELINE_SOURCE == "push"` chỉ nói pipeline được tạo bởi push event; nó không phân biệt branch push và tag push. Ngoài ra, `CI_COMMIT_BRANCH` không có giá trị trong tag pipeline, vì vậy điều kiện dựa vào branch có thể khiến job release không chạy.

### Tổ chức workflow cho branch, MR và tag

Một project có thể cần cả merge request pipeline, branch pipeline và tag pipeline. `workflow:rules` quyết định pipeline nào được tạo; job `rules` quyết định job nào xuất hiện trong pipeline đó.

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_TAG'
    - if: '$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_COMMIT_BRANCH'
```

Quy tắc đầu cho phép MR pipeline. Quy tắc thứ hai cho phép tag pipeline. Quy tắc thứ ba tránh tạo branch pipeline trùng khi branch đã có MR mở; quy tắc cuối cho phép branch pipeline thông thường. Điều chỉnh thứ tự và điều kiện theo chính sách project, nhất là khi có pipeline schedule, web hoặc trigger.

Không nhầm `workflow:rules` với `job rules`: workflow có thể ngăn toàn bộ pipeline được tạo, trong khi job rules chỉ quyết định một job có được đưa vào pipeline đã được phép hay không.

## 5. Xác thực tên tag theo quy ước dự án

Nếu dự án dùng stable tag dạng `vMAJOR.MINOR.PATCH`, có thể dùng regular expression trong `rules`:

```yaml
publish-stable:
  stage: publish
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/publish-stable.sh
```

Job chỉ xuất hiện khi tên tag khớp dạng stable và ref được bảo vệ. Regular expression được GitLab xử lý theo cú pháp RE2; pattern cần được kiểm tra trên GitLab instance và các ví dụ tag thực tế.

Để nhận prerelease như `v2.5.0-rc.1`:

```yaml
publish-prerelease:
  stage: publish
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+-(alpha|beta|rc)\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/publish-prerelease.sh
```

Stable và prerelease có thể có chính sách kiểm thử, quyền và kênh phân phối khác nhau. Nếu dự án cho phép suffix hoặc build metadata khác, hãy cập nhật regex và validator để phản ánh chính xác quy ước đã thống nhất.

### Không chỉ kiểm tra regex

Regex xác nhận hình dạng tag, nhưng không kiểm tra version có tăng đúng hay đã được dùng chưa. Ví dụ `v2.4.1` khớp regex dù package `2.4.1` đã tồn tại hoặc commit không phải commit được phép phát hành.

Job validate nên kiểm tra thêm:

- Ref là protected tag.
- Tag trỏ đến commit dự kiến phát hành.
- Version chưa được dùng hoặc được xử lý theo chính sách duplicate.
- Version trong manifest/build file khớp với tag.
- Commit đã qua các quality gate bắt buộc.
- Changelog/release notes có nội dung phù hợp nếu dự án yêu cầu.

## 6. Đồng bộ tag với version trong dự án

Tag là tên phát hành ở Git; package manager thường có trường version riêng. Pipeline cần chọn nguồn version chính thức và kiểm tra các giá trị còn lại khớp nhau.

Ví dụ nếu tag là `v2.4.1`:

```text
Git tag:          v2.4.1
Maven version:    2.4.1
npm version:      2.4.1
Generic package:  my-app / 2.4.1
Container tag:    2.4.1
```

### Kiểm tra Maven version

Với Maven project có version cố định trong POM:

```bash
TAG_VERSION="${CI_COMMIT_TAG#v}"
PROJECT_VERSION="$(./mvnw -q -DforceStdout help:evaluate -Dexpression=project.version)"

test "$PROJECT_VERSION" = "$TAG_VERSION"
```

Lệnh trên bỏ tiền tố `v` khỏi Git tag và so sánh với version Maven hiệu lực. Nếu dự án dùng `${revision}`, profile hoặc version được tính từ parent POM, hãy bảo đảm Maven evaluate đúng giá trị cuối cùng và chạy trong đúng module cần phát hành.

### Kiểm tra npm version

```bash
TAG_VERSION="${CI_COMMIT_TAG#v}"
PACKAGE_VERSION="$(node -p "require('./package.json').version")"

test "$PACKAGE_VERSION" = "$TAG_VERSION"
```

Với monorepo có nhiều `package.json`, cần xác định package nào được phát hành và kiểm tra đúng file. Nếu version của các package độc lập, có thể không dùng một tag repository để đại diện cho tất cả; hãy ghi rõ mapping component/version.

### Một nguồn version chính thức

Có thể chọn tag làm nguồn version và kiểm tra manifest khớp, hoặc chọn manifest làm nguồn rồi tạo tag tương ứng. Điều quan trọng là không để hai nơi tự tăng version độc lập.

Nếu pipeline tự động cập nhật version file và commit lại, cần tránh tạo vòng lặp pipeline hoặc tag trỏ vào commit chưa được kiểm tra. Với nhiều dự án, quy trình rõ ràng hơn là cập nhật version trong merge request, merge, rồi tạo tag tương ứng trên commit đã được duyệt.

## 7. Tạo version từ tag trong pipeline

Các job downstream có thể cần version không có tiền tố `v`. Có thể tạo biến dotenv trong job validate và truyền cho job sau:

```yaml
validate-release-tag:
  stage: validate
  rules:
    - if: '$CI_COMMIT_TAG'
  script:
    - test "$CI_COMMIT_REF_PROTECTED" = "true"
    - printf '%s\n' "$CI_COMMIT_TAG" | grep -Eq '^v[0-9]+\.[0-9]+\.[0-9]+(-((alpha|beta|rc)\.[0-9]+))?$'
    - RELEASE_VERSION="${CI_COMMIT_TAG#v}"
    - printf 'RELEASE_VERSION=%s\n' "$RELEASE_VERSION" > release.env
    - printf 'SOURCE_COMMIT=%s\n' "$CI_COMMIT_SHA" >> release.env
  artifacts:
    reports:
      dotenv: release.env
```

Job chỉ nhận tag pipeline, xác nhận tag thuộc protected ref và khớp quy ước stable/prerelease minh họa. Sau đó, nó xuất `RELEASE_VERSION` và `SOURCE_COMMIT` qua dotenv report. Job downstream cần khai báo dependency để nhận report này.

Ví dụ:

```yaml
build-release:
  stage: build
  needs:
    - job: validate-release-tag
      artifacts: true
  script:
    - echo "Building version $RELEASE_VERSION from $SOURCE_COMMIT"
    - ./mvnw -B -ntp clean verify
```

Dotenv report chỉ có sau khi job validate hoàn tất. Không dùng biến được tạo từ dotenv để quyết định `rules` của job ở cùng pipeline, vì rules được đánh giá khi GitLab tạo pipeline trước khi job chạy.

## 8. Xây dựng tag pipeline theo build-test-publish

Một tag pipeline phát hành nên dùng cùng một binary đã được build và test. Không build lại ở publish job nếu mục tiêu là phát hành đúng artifact đã được kiểm chứng.

Ví dụ pipeline Maven phát hành Generic Package:

```yaml
stages:
  - validate
  - build
  - test
  - publish

validate-release-tag:
  stage: validate
  rules:
    - if: '$CI_COMMIT_TAG'
  script:
    - test "$CI_COMMIT_REF_PROTECTED" = "true"
    - printf '%s\n' "$CI_COMMIT_TAG" | grep -Eq '^v[0-9]+\.[0-9]+\.[0-9]+$'
    - RELEASE_VERSION="${CI_COMMIT_TAG#v}"
    - printf 'RELEASE_VERSION=%s\n' "$RELEASE_VERSION" > release.env
  artifacts:
    reports:
      dotenv: release.env

build-release:
  stage: build
  needs:
    - job: validate-release-tag
      artifacts: true
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - PROJECT_VERSION="$(./mvnw -q -DforceStdout help:evaluate -Dexpression=project.version)"
    - test "$PROJECT_VERSION" = "$RELEASE_VERSION"
    - ./mvnw -B -ntp clean verify
    - mkdir -p dist
    - cp target/app.jar dist/app.jar
    - sha256sum dist/app.jar > dist/app.jar.sha256
    - printf 'tag=%s\ncommit=%s\npipeline=%s\nversion=%s\n' "$CI_COMMIT_TAG" "$CI_COMMIT_SHA" "$CI_PIPELINE_ID" "$RELEASE_VERSION" > dist/build-info.txt
  artifacts:
    paths:
      - dist/
    expire_in: 7 days

test-release-artifact:
  stage: test
  needs:
    - job: build-release
      artifacts: true
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - sha256sum -c dist/app.jar.sha256
    - ./scripts/smoke-test-package.sh dist/app.jar

publish-release:
  stage: publish
  needs:
    - job: validate-release-tag
      artifacts: true
    - job: build-release
      artifacts: true
    - job: test-release-artifact
      artifacts: false
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - curl --fail --show-error --header "JOB-TOKEN: $CI_JOB_TOKEN" --upload-file dist/app.jar "$CI_API_V4_URL/projects/$CI_PROJECT_ID/packages/generic/my-app/$RELEASE_VERSION/app.jar"
    - curl --fail --show-error --header "JOB-TOKEN: $CI_JOB_TOKEN" --upload-file dist/app.jar.sha256 "$CI_API_V4_URL/projects/$CI_PROJECT_ID/packages/generic/my-app/$RELEASE_VERSION/app.jar.sha256"
    - curl --fail --show-error --header "JOB-TOKEN: $CI_JOB_TOKEN" --upload-file dist/build-info.txt "$CI_API_V4_URL/projects/$CI_PROJECT_ID/packages/generic/my-app/$RELEASE_VERSION/build-info.txt"
```

Ví dụ giả định POM version bằng version tag sau khi bỏ `v`, artifact Maven nằm ở `target/app.jar`, project đã bật quyền dùng `CI_JOB_TOKEN` với Generic Package Registry và script smoke test tồn tại. Điều chỉnh đường dẫn và cấu hình theo project thật.

Các điểm quan trọng:

- `validate-release-tag` kiểm tra tag và tạo version chuẩn cho job sau.
- `build-release` chạy trên commit được tag trỏ tới, kiểm tra version và tạo JAR một lần.
- Artifact chứa JAR, checksum và metadata để test/publish sử dụng.
- `test-release-artifact` kiểm tra chính file đã build.
- `publish-release` chỉ chạy sau khi test pass và upload đúng artifact từ build job.
- Package version lấy từ tag sau khi xác thực, không lấy từ branch name.

## 9. Stable release và prerelease có thể dùng job riêng

Stable release và prerelease thường có chính sách khác nhau. Có thể dùng chung build/test nhưng tách publish channel hoặc điều kiện:

```yaml
publish-prerelease:
  stage: publish
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+-(alpha|beta|rc)\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/publish-package.sh "$RELEASE_VERSION" prerelease

publish-stable:
  stage: publish
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/publish-package.sh "$RELEASE_VERSION" stable
```

Hai job có thể dùng chung artifact từ build/test stage. Cần bảo đảm `RELEASE_VERSION` được truyền từ validate job và các job publish có dependency rõ ràng. Nếu prerelease cần kiểm thử mở rộng hoặc deploy vào môi trường beta, thêm job riêng theo policy.

Không để prerelease và stable dùng chung một version string. Ví dụ `2.5.0-rc.1` và `2.5.0` là hai version khác nhau; package registry và consumer cần nhận diện được trạng thái đó.

## 10. Publish container image theo tag và digest

Với ứng dụng container, tag pipeline có thể tạo image mang tag version và tag commit SHA:

```yaml
publish-container:
  stage: publish
  image: docker:27-cli
  services:
    - name: docker:27-dind
      alias: docker
  variables:
    DOCKER_HOST: tcp://docker:2375
    DOCKER_TLS_CERTDIR: ""
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - VERSION="${CI_COMMIT_TAG#v}"
    - echo "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" -u "$CI_REGISTRY_USER" --password-stdin
    - docker build -t "$CI_REGISTRY_IMAGE:$VERSION" -t "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHORT_SHA" .
    - docker push "$CI_REGISTRY_IMAGE:$VERSION"
    - docker push "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHORT_SHA"
    - docker inspect --format='{{index .RepoDigests 0}}' "$CI_REGISTRY_IMAGE:$VERSION"
```

Ví dụ yêu cầu Docker-in-Docker và runner được cấu hình phù hợp. Không bật privileged mode nếu chưa đánh giá bảo mật; có thể dùng builder khác theo kiến trúc runner của tổ chức. Lệnh `docker inspect` ở ví dụ minh họa cách đọc digest sau push; trong một số builder/registry workflow, cần lấy digest từ output của lệnh push hoặc registry API.

Tag version giúp người dùng tìm image theo release; tag commit giúp truy vết build. Khi deploy production, nên ghi nhận và dùng digest `sha256` để pin đúng nội dung image. Tag có thể được cập nhật theo cấu hình registry, còn digest định danh manifest cụ thể.

## 11. Tạo GitLab Release từ tag

Git tag và GitLab Release có quan hệ gần nhau nhưng không phải cùng một đối tượng:

- Git tag là ref trong Git, trỏ đến commit.
- GitLab Release là trang phát hành gắn với tag, có thể chứa mô tả, release notes và liên kết asset.
- Package registry lưu package theo định dạng và version để consumer tải hoặc cài đặt.

Một quy trình có thể publish package trước, sau đó tạo GitLab Release với release notes và link đến package. Nếu asset link trỏ đến job artifact, artifact vẫn chịu retention của job; với sản phẩm cần lưu lâu dài, nên liên kết package registry hoặc kho phát hành có retention phù hợp.

Release notes nên nêu version, thay đổi chính, breaking changes, bản sửa lỗi, hướng dẫn nâng cấp và liên kết đến tài liệu cần thiết. Không đưa secrets, thông tin nội bộ nhạy cảm hoặc dữ liệu người dùng vào release description.

## 12. Bảo đảm tính bất biến và truy vết của bản phát hành

Một tag đã công bố nên được coi là bất biến theo quy trình dự án. Nếu tag bị di chuyển sang commit khác, tên version không còn xác định duy nhất một nội dung source. Nếu package cùng version bị ghi đè, consumer có thể nhận binary khác nhau dù khai báo cùng dependency version.

Nên ghi lại các thông tin sau trong metadata package hoặc hệ thống phát hành:

- Git tag và commit SHA.
- Project path, pipeline ID và job ID.
- Package name/version hoặc container image digest.
- JDK/build tool/image digest và dependency lockfile.
- Checksum của file phát hành.
- Kết quả test/quality gate và môi trường đã nhận bản phát hành.

Ví dụ metadata:

```text
release_tag=v2.4.1
release_version=2.4.1
source_commit=0123456789abcdef0123456789abcdef01234567
pipeline_id=4812
package=my-app/2.4.1
sha256=...
```

Metadata giúp xác định package được tạo từ đâu. Checksum phát hiện file bị thay đổi khi truyền tải; nó không chứng minh nguồn đáng tin cậy nếu cả package và checksum đều đến từ cùng nguồn không được xác minh. Với yêu cầu cao hơn, ký package/image và xác minh chữ ký trước khi triển khai.

### Không ghi đè version đã phát hành

Thiết lập quy trình để publish cùng package version lần thứ hai bị từ chối hoặc phải qua một thao tác có audit và phê duyệt. Cách xử lý duplicate cụ thể phụ thuộc loại registry và cấu hình GitLab. Nếu cần sửa lỗi, tạo version patch mới như `v2.4.2` thay vì upload binary khác dưới version `2.4.1`.

## 13. Triển khai và quay lui theo version

Sau khi package được publish, deploy job nên nhận version hoặc digest đã xác minh. Không build lại từ tag trong mỗi môi trường nếu mục tiêu là promote cùng một sản phẩm.

Ví dụ deploy theo version:

```yaml
deploy-staging:
  stage: deploy
  needs:
    - job: publish-release
      artifacts: false
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  environment:
    name: staging
  resource_group: staging
  script:
    - ./scripts/deploy-package.sh "${CI_COMMIT_TAG#v}" staging

deploy-production:
  stage: deploy
  needs:
    - job: deploy-staging
      artifacts: false
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
  allow_failure: false
  environment:
    name: production
  resource_group: production
  script:
    - ./scripts/deploy-package.sh "${CI_COMMIT_TAG#v}" production
```

Đây là ví dụ luồng triển khai cùng version từ tag. Production có manual gate; protected environment và deployment approvals có thể bổ sung kiểm soát ai được phép thực hiện. Script deploy cần lấy package từ registry và xác minh checksum/digest trước khi thay đổi môi trường.

### Rollback là triển khai lại một version đã biết

Rollback thường có nghĩa triển khai lại package/image version trước đó đã được kiểm chứng, không phải di chuyển tag release hiện tại về commit cũ. Ví dụ production đang chạy `2.4.2`, nhưng cần quay lại `2.4.1`; job rollback phải tải đúng package `2.4.1` hoặc image digest đã lưu và deploy nó theo quy trình có audit.

```yaml
rollback-production:
  stage: deploy
  when: manual
  allow_failure: false
  variables:
    ROLLBACK_VERSION: "2.4.1"
  environment:
    name: production
  resource_group: production
  script:
    - ./scripts/verify-package.sh "$ROLLBACK_VERSION"
    - ./scripts/deploy-package.sh "$ROLLBACK_VERSION" production
```

Version rollback trong ví dụ là giá trị minh họa; thực tế nên nhập qua pipeline variable được kiểm soát hoặc lấy từ release record đã phê duyệt. Không cho phép giá trị tùy ý tải một package chưa xác minh. Rollback ứng dụng cũng cần xem xét database migration và tương thích dữ liệu; không phải mọi migration đều có thể đảo ngược chỉ bằng cách deploy binary cũ.

## 14. Chẩn đoán khi tag pipeline không chạy hoặc phát hành sai version

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Push tag nhưng không có pipeline | `workflow:rules` chặn tag hoặc tag chưa được push lên remote | Kiểm tra tag trên GitLab, workflow rules và pipeline source |
| Tag pipeline có nhưng job release không xuất hiện | Job rule chỉ kiểm tra branch hoặc regex không khớp | Kiểm tra `CI_COMMIT_TAG`, regex và `CI_COMMIT_REF_PROTECTED` |
| `CI_COMMIT_BRANCH` rỗng | Đây là hành vi bình thường trong tag pipeline | Dùng `CI_COMMIT_TAG` và `CI_COMMIT_REF_NAME` phù hợp |
| Protected check thất bại | Tag không khớp protected pattern hoặc người tạo không có quyền | Kiểm tra protected tag settings và biến `CI_COMMIT_REF_PROTECTED` |
| Version package khác tag | Manifest không được đồng bộ hoặc pipeline parse version sai | So sánh tag, Maven/npm version và package metadata |
| Upload package báo duplicate | Version/file đã tồn tại hoặc registry áp dụng duplicate policy | Kiểm tra package registry; tạo version mới nếu cần sửa sản phẩm |
| Artifact publish không đúng commit | Publish job build lại hoặc tải artifact từ pipeline khác | Dùng `needs` từ build job trong cùng tag pipeline và kiểm tra commit metadata |
| Container tag trỏ image khác | Tag image bị cập nhật hoặc deploy chỉ dùng tag mutable | Ghi nhận và deploy theo digest |
| Rollback không tìm thấy package | Package đã bị cleanup hoặc version không được giữ | Kiểm tra retention và lưu trữ release version cần rollback |
| Pipeline release chạy trên tag không đúng chuẩn | Chỉ kiểm tra `CI_COMMIT_TAG` mà không validate format | Thêm validator SemVer và protected tag rule |

Quy trình điều tra:

1. Xác định tag có tồn tại trên GitLab và trỏ tới commit SHA nào.
2. Kiểm tra tag có protected hay không.
3. Mở pipeline và xác nhận `CI_COMMIT_TAG`, `CI_COMMIT_SHA`, `CI_PIPELINE_SOURCE`.
4. Kiểm tra `workflow:rules` và job `rules` theo thứ tự.
5. So sánh tag version với version trong build manifest.
6. Xác nhận publish job dùng artifact của build job trong cùng pipeline.
7. Tải lại package/image, kiểm tra checksum/digest và metadata nguồn.
8. Kiểm tra retention nếu package cần dùng cho deploy hoặc rollback.

## 15. Checklist thiết kế tag pipeline

- Quy ước tag stable và prerelease được tài liệu hóa, ví dụ `vMAJOR.MINOR.PATCH`.
- Version trong tag khớp với version package hoặc image theo mapping rõ ràng.
- Tag được tạo từ commit đã review và vượt qua quality gate.
- Protected tag giới hạn người có quyền tạo release tag.
- Pipeline nhận diện tag bằng `CI_COMMIT_TAG`, không dựa vào `CI_COMMIT_BRANCH`.
- `workflow:rules` cho phép tag pipeline mà không tạo branch/MR pipeline trùng lặp ngoài ý muốn.
- Job validate kiểm tra format, protected status và version consistency.
- Build một lần, test artifact đó và publish chính artifact đã test.
- Package version stable không bị ghi đè âm thầm; duplicate được xử lý theo policy.
- Metadata lưu tag, commit SHA, pipeline ID, package version và checksum/digest.
- Deploy dùng package version hoặc image digest đã xác minh.
- Rollback triển khai lại version trước đó đã biết, có kiểm tra migration và dữ liệu.
- Artifact tạm và package phát hành có retention riêng phù hợp vòng đời.

Tag pipeline biến quyết định phát hành thành một quy trình có thể lặp lại: tag xác định commit, quy ước version xác định tên sản phẩm, pipeline build/test/publish tạo package, còn metadata và digest giữ khả năng truy vết. Khi tag được bảo vệ và version được đồng bộ xuyên suốt từ source đến registry, nhóm có thể phát hành, triển khai và quay lui về đúng sản phẩm đã được kiểm chứng.
