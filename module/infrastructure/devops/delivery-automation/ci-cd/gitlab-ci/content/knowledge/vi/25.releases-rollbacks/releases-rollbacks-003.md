# Tạo GitLab Release và liên kết sản phẩm đã được xác minh

Sau khi mã nguồn đã qua kiểm thử và các quality gate, nhóm cần tạo một bản phát hành có thể truy vết: phiên bản nào được phát hành, dựa trên commit nào, gồm những gói nào và người dùng tải sản phẩm ở đâu. GitLab Release gắn thông tin phát hành với một Git tag, phần mô tả và các liên kết tới sản phẩm. Một release đáng tin cậy phải liên kết đúng artifact đã được kiểm tra trong pipeline, thay vì build lại một gói khác ở bước cuối rồi coi đó là cùng sản phẩm.

Bài học thuộc chương **Phát hành và quay lui** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng cần biết quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn. Bài học này tập trung vào việc tạo GitLab Release, xuất bản package và liên kết đúng sản phẩm đã được xác minh.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt Git tag, GitLab Release, job artifact và package được phát hành.
- Tạo release từ tag bằng `release` keyword trong `.gitlab-ci.yml`.
- Giới hạn release pipeline vào tag hợp lệ và protected tag.
- Tạo package, checksum và SBOM từ đúng commit đã qua kiểm thử.
- Đưa package lên GitLab Generic Package Registry hoặc registry phù hợp.
- Liên kết sản phẩm, checksum và tài liệu vào Release assets.
- Tránh phát hành artifact khác với artifact đã được kiểm tra.
- Xử lý retry, release đã tồn tại và lỗi một phần trong quá trình publish.

## 1. Git tag, GitLab Release và sản phẩm phát hành

Ba khái niệm thường đi cùng nhau nhưng có vai trò khác nhau:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Git tag | Đánh dấu một commit cụ thể trong lịch sử Git | `v2.4.1` |
| GitLab Release | Bản ghi phát hành gắn với tag, có tên, mô tả, ngày phát hành và assets | Release `v2.4.1` |
| Package/artifact | File thực tế người dùng hoặc hệ thống tải về | `my-app-2.4.1.tar.gz`, container image |

Git tag xác định source revision. GitLab Release cung cấp thông tin và liên kết phát hành cho con người. Package hoặc container image là sản phẩm có thể triển khai hoặc phân phối.

Tạo một Git tag không tự động tạo GitLab Release. Ngược lại, GitLab Release luôn gắn với một tag; nếu tag chưa tồn tại, quy trình tạo release cần xác định commit mà tag sẽ trỏ tới. Trong quy trình phổ biến, nhóm tạo tag sau khi merge thay đổi đã được duyệt, pipeline tag chạy, xác minh commit và tạo Release.

## 2. Chọn phiên bản và tạo tag phát hành

Nên dùng quy ước phiên bản nhất quán, thường là Semantic Versioning:

- `MAJOR`: thay đổi có thể phá vỡ tương thích.
- `MINOR`: bổ sung chức năng tương thích ngược.
- `PATCH`: sửa lỗi tương thích ngược.

Ví dụ: `v2.4.1`. Tag cần tuân thủ quy ước của repository và không được dùng lại cho một nội dung khác.

Có thể tạo annotated tag từ commit đã được kiểm tra:

```sh
git checkout main
git pull --ff-only
git tag -a v2.4.1 -m "Release v2.4.1"
git push origin v2.4.1
```

Các lệnh trên giả định commit `main` hiện tại là commit đã được duyệt để phát hành. Trong thực tế, hãy xác nhận commit SHA trước khi tạo tag. Nếu tổ chức ký tag, có thể dùng signed tag và quản lý signing key theo chính sách bảo mật.

### Bảo vệ tag phát hành

Trong GitLab, cấu hình protected tags cho pattern phát hành, ví dụ `v*`, và giới hạn vai trò được phép tạo tag. Điều này giúp giảm nguy cơ người không có quyền tạo hoặc di chuyển tag phát hành.

Quy trình nên bảo đảm:

- Chỉ commit đã qua merge checks và quality gates mới được gắn tag.
- Tag phát hành không bị xóa hoặc tạo lại trỏ sang commit khác ngoài quy trình được duyệt.
- Tag pipeline chạy trên đúng commit mà tag tham chiếu.
- Secrets dùng để publish package chỉ có trong job/tag được bảo vệ.

## 3. Nhận diện tag pipeline trong `.gitlab-ci.yml`

GitLab cung cấp biến `CI_COMMIT_TAG` khi pipeline được kích hoạt bởi Git tag. `CI_COMMIT_REF_PROTECTED` cho biết ref hiện tại có được bảo vệ hay không.

Ví dụ chỉ chạy job phát hành với protected tag:

```yaml
release_checks:
  stage: test
  script:
    - ./ci/verify-release.sh
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
```

Điều kiện này không khớp với branch pipeline thông thường. Nếu project cần phát hành từ tag không protected, phải có policy thay thế rõ ràng; không nên bỏ điều kiện bảo vệ một cách vô tình.

Các biến hữu ích:

| Biến | Ý nghĩa | Ứng dụng |
| --- | --- | --- |
| `CI_COMMIT_TAG` | Tên tag đang được build | Tên phiên bản release và package |
| `CI_COMMIT_SHA` | Commit SHA của pipeline | Truy vết source revision được build |
| `CI_COMMIT_SHORT_SHA` | SHA rút gọn | Tên artifact/log dễ đọc |
| `CI_COMMIT_REF_PROTECTED` | Ref hiện tại có protected hay không | Chặn release từ tag không được bảo vệ |
| `CI_PROJECT_ID` | ID project | Đường dẫn Package Registry API |
| `CI_API_V4_URL` | Base URL GitLab API v4 | Tạo URL upload và liên kết package |
| `CI_JOB_TOKEN` | Token ngắn hạn của job | Xác thực upload package khi project/registry cho phép |

Không dùng `CI_COMMIT_BRANCH` để nhận diện tag pipeline; biến này không được thiết lập trong tag pipeline. Kiểm tra pipeline source và ref thực tế khi cần phân biệt push, tag, schedule hoặc trigger pipeline.

## 4. GitLab Release được tạo từ CI/CD như thế nào?

GitLab hỗ trợ `release` keyword trong job. Khi job hoàn thành thành công, GitLab tạo Release gắn với tag đã chỉ định. Job cần có `script` và phải chạy trong pipeline có tag phù hợp.

Ví dụ tối giản:

```yaml
create_release:
  stage: release
  image: registry.gitlab.com/gitlab-org/release-cli:latest
  script:
    - echo "Creating release for $CI_COMMIT_TAG"
  release:
    tag_name: "$CI_COMMIT_TAG"
    name: "Release $CI_COMMIT_TAG"
    description: "Verified release for commit $CI_COMMIT_SHA. See the project changelog for details."
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
```

Trong ví dụ:

- `tag_name` là tag mà Release gắn vào.
- `name` là tên hiển thị của Release.
- `description` mô tả nội dung phát hành và có thể tham chiếu changelog.
- `script` phải chạy thành công trước khi GitLab tạo Release.
- `rules` chỉ tạo job trong pipeline của protected tag.

`release` keyword sử dụng công cụ release của GitLab trong môi trường job; image cần có công cụ tương thích với phiên bản GitLab/Runner của tổ chức. Ví dụ dùng tag `latest` để dễ đọc; trong pipeline thật, hãy pin phiên bản image đã kiểm tra và nâng cấp có chủ đích. Nếu dùng quy trình tạo release bằng CLI hoặc API riêng, cũng cần pin phiên bản công cụ.

Một Release gắn với tag đã tồn tại trong pipeline tag. Nếu tag chưa tồn tại, cấu hình release có thể chỉ định `ref` làm commit/branch đích để GitLab tạo tag. Với quy trình tag pipeline, tag thường đã được tạo trước; hãy xác minh nó trỏ tới `CI_COMMIT_SHA` mong muốn.

## 5. Phân biệt Release assets với file upload

`release:assets:links` tạo các liên kết xuất hiện trong GitLab Release. Nó không tự upload file từ workspace của job lên một nơi lưu trữ bền vững.

Các nguồn file có thể liên kết:

- GitLab Generic Package Registry.
- Container Registry hoặc Package Registry phù hợp với loại sản phẩm.
- Object storage hoặc hệ thống phân phối nội bộ có quyền truy cập phù hợp.
- Tài liệu phát hành, changelog hoặc hướng dẫn cài đặt.

Job artifact có thể dùng để bàn giao file giữa các job trong pipeline. Tuy nhiên, artifact thường có thời hạn lưu theo `expire_in` và phụ thuộc retention policy. Không nên dùng URL artifact tạm thời làm liên kết sản phẩm chính của một release lâu dài nếu chính sách lưu trữ có thể xóa file.

Một quy trình đáng tin cậy thường là:

1. Build sản phẩm một lần từ commit/tag.
2. Chạy test và kiểm tra trên đúng file build đó.
3. Tạo checksum, SBOM và chữ ký nếu chính sách yêu cầu.
4. Upload đúng các file đã xác minh lên registry bền vững.
5. Tạo GitLab Release và liên kết tới các package đã upload.

## 6. Tạo sản phẩm và checksum trong pipeline

Ví dụ build job tạo archive và checksum:

```yaml
stages:
  - verify
  - build
  - package_check
  - publish
  - release

verify_source:
  stage: verify
  script:
    - test "$(git rev-parse "${CI_COMMIT_TAG}^{commit}")" = "$CI_COMMIT_SHA"
    - ./ci/test.sh
    - ./ci/check-quality.sh
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'

build_release:
  stage: build
  needs:
    - verify_source
  script:
    - ./ci/build-release.sh
    - test -s dist/my-app.tar.gz
    - (cd dist && sha256sum my-app.tar.gz > SHA256SUMS)
  artifacts:
    paths:
      - dist/my-app.tar.gz
      - dist/SHA256SUMS
      - dist/sbom.cdx.json
    expire_in: 1 week
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
```

`build-release.sh` là script của repository, có trách nhiệm tạo sản phẩm và SBOM. Nếu project chưa tạo SBOM, bỏ đường dẫn đó hoặc bổ sung công cụ tạo SBOM trước khi khai báo; không để pipeline giả định file tồn tại.

Checksum SHA-256 giúp người tải kiểm tra file có bị thay đổi sau khi xuất bản hay không. Checksum không chứng minh nguồn gốc hoặc tính an toàn của file nếu cả package lẫn checksum đều bị thay thế; để xác minh nguồn gốc mạnh hơn, cần chữ ký số hoặc provenance/attestation từ quy trình build tin cậy.

### Xác minh đúng artifact

Job kiểm tra nên đọc lại checksum và chạy test/package validation trên chính artifact được build:

```yaml
verify_package:
  stage: package_check
  needs:
    - job: build_release
      artifacts: true
  script:
    - cd dist
    - sha256sum -c SHA256SUMS
    - tar -tzf my-app.tar.gz
    - ../ci/test-package.sh my-app.tar.gz
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
```

Để pipeline stage hợp lý, có thể tách build và verify package thành các stage riêng, sau đó mới publish. Điểm quan trọng là job publish nhận artifact từ `build_release` đã được kiểm tra, không tự build lại một bản khác.

## 7. Upload package lên GitLab Generic Package Registry

Generic Package Registry phù hợp để lưu file phát hành như `.tar.gz`, `.zip`, binary và checksum. URL upload thường có dạng:

```text
${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/<package-name>/<package-version>/<file-name>
```

Ví dụ job publish:

```yaml
publish_package:
  stage: publish
  image:
    name: curlimages/curl:8.12.1
    entrypoint: [""]
  needs:
    - job: build_release
      artifacts: true
    - job: verify_package
      artifacts: false
  script:
    - >-
      curl --fail --show-error --silent
      --header "JOB-TOKEN: $CI_JOB_TOKEN"
      --upload-file dist/my-app.tar.gz
      "${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/my-app/${CI_COMMIT_TAG}/my-app.tar.gz"
    - >-
      curl --fail --show-error --silent
      --header "JOB-TOKEN: $CI_JOB_TOKEN"
      --upload-file dist/SHA256SUMS
      "${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/my-app/${CI_COMMIT_TAG}/SHA256SUMS"
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
```

Ví dụ giả định project cho phép `CI_JOB_TOKEN` upload package và đường dẫn package/version đã được thống nhất. Quyền ghi Package Registry và job token permissions có thể phụ thuộc cấu hình project/group/instance. Kiểm tra log upload và package xuất hiện trong registry trước khi tạo Release.

Không dùng version `latest` làm định danh duy nhất cho bản phát hành bất biến. Hãy dùng tag/version cụ thể, ví dụ `2.4.1`, để URL package không thay đổi ý nghĩa theo thời gian.

## 8. Liên kết package vào GitLab Release

Sau khi package đã được upload, khai báo `assets:links` trong Release job:

```yaml
create_release:
  stage: release
  image: registry.gitlab.com/gitlab-org/release-cli:latest
  needs:
    - publish_package
  script:
    - echo "Publishing GitLab Release $CI_COMMIT_TAG"
  release:
    tag_name: "$CI_COMMIT_TAG"
    name: "Release $CI_COMMIT_TAG"
    description: "Verified package built from commit $CI_COMMIT_SHA."
    assets:
      links:
        - name: "Application archive"
          url: "${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/my-app/${CI_COMMIT_TAG}/my-app.tar.gz"
          link_type: package
        - name: "SHA256 checksums"
          url: "${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/my-app/${CI_COMMIT_TAG}/SHA256SUMS"
          link_type: other
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
```

Các link này trỏ tới file trong Generic Package Registry. `link_type` giúp phân loại liên kết trong Release assets; chọn loại phù hợp với sản phẩm và loại GitLab instance hỗ trợ.

Có thể thêm liên kết tới:

- SBOM ở định dạng SPDX hoặc CycloneDX.
- Chữ ký hoặc attestation.
- Release notes/changelog.
- Hướng dẫn nâng cấp và rollback.
- Container image digest trong Container Registry.

Trước khi phát hành, kiểm tra URL có thể truy cập bởi đúng đối tượng sử dụng. Package private cần người tải có quyền đọc registry; việc nhìn thấy Release không đồng nghĩa ai cũng tải được mọi asset private.

## 9. Liên kết container image đã xác minh

Với ứng dụng đóng gói thành container, sản phẩm phát hành thường là image trong GitLab Container Registry. Nên gắn tag version và lưu digest để nhận diện nội dung bất biến.

Ví dụ:

```text
registry.gitlab.com/group/project/my-app:v2.4.1
registry.gitlab.com/group/project/my-app@sha256:<image-digest>
```

Tag image giúp con người nhận biết version. Digest xác định nội dung image cụ thể và không đổi khi tag được di chuyển. Trong release notes hoặc asset link, có thể ghi cả tag lẫn digest để người triển khai biết chính xác image đã được kiểm tra.

Không build image lần thứ hai ở release job nếu đã build và test image trước đó. Hãy publish cùng image digest đã qua kiểm thử, sau đó liên kết registry URL/digest trong GitLab Release.

## 10. Gắn metadata nguồn gốc và bằng chứng xác minh

Một sản phẩm được xác minh cần có đủ thông tin để trả lời: được build từ đâu, bằng công cụ nào, đã qua kiểm tra gì và file có bị thay đổi sau đó không.

Metadata hữu ích gồm:

| Bằng chứng | Mục đích |
| --- | --- |
| Git tag và commit SHA | Xác định source revision |
| Build pipeline/job URL | Truy vết lần build tạo sản phẩm |
| SHA-256 checksum | Kiểm tra tính toàn vẹn của file |
| SBOM | Liệt kê component/dependency trong sản phẩm |
| Chữ ký số | Xác minh sản phẩm được ký bởi danh tính tin cậy |
| Provenance/attestation | Ghi nhận nguồn, quy trình và đầu vào build |
| Test/security report | Bằng chứng kiểm tra chất lượng và bảo mật |

Không phải mọi project đều cần toàn bộ loại bằng chứng. Hãy chọn theo mức độ rủi ro, yêu cầu tuân thủ và cách sản phẩm được phân phối. Với sản phẩm production, nên lưu checksum và metadata build; với sản phẩm có yêu cầu chuỗi cung ứng phần mềm, cân nhắc SBOM, chữ ký và provenance.

## 11. Release notes và nội dung mô tả

Release notes giúp người dùng biết điều gì thay đổi và cần làm gì khi nâng cấp. Nội dung nên được chuẩn bị từ changelog hoặc quy trình release đã review.

Một release note hữu ích có thể gồm:

```markdown
# Release v2.4.1

## Highlights
- Thêm retry có giới hạn cho yêu cầu đồng bộ.

## Fixed
- Sửa lỗi xử lý timeout khi kết nối lại.

## Compatibility
- Không thay đổi API công khai.

## Verified artifacts
- Application archive: my-app.tar.gz
- SHA-256: xem file SHA256SUMS.
- Source commit: <commit-sha>

## Upgrade notes
- Triển khai theo hướng dẫn nâng cấp của project.
```

Không đưa placeholder chưa được thay thế như `<commit-sha>` vào release thật. Có thể tạo release notes từ file changelog đã được review hoặc tạo file nội dung trong pipeline rồi truyền vào cơ chế release tương ứng.

## 12. Một pipeline hoàn chỉnh từ kiểm tra tới Release

Ví dụ dưới đây minh họa luồng tag pipeline: kiểm tra source, build sản phẩm, xác minh package, upload registry và tạo GitLab Release. Các script trong `./ci/` là script của repository và phải được triển khai tương ứng.

```yaml
stages:
  - verify
  - build
  - package_check
  - publish
  - release

verify_source:
  stage: verify
  script:
    - test "$(git rev-parse "${CI_COMMIT_TAG}^{commit}")" = "$CI_COMMIT_SHA"
    - ./ci/test.sh
    - ./ci/check-quality.sh
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'

build_release:
  stage: build
  image: alpine:3.21
  needs:
    - verify_source
  script:
    - apk add --no-cache tar coreutils
    - ./ci/build-release.sh
    - test -s dist/my-app.tar.gz
    - (cd dist && sha256sum my-app.tar.gz > SHA256SUMS)
  artifacts:
    paths:
      - dist/my-app.tar.gz
      - dist/SHA256SUMS
      - dist/sbom.cdx.json
    expire_in: 1 week
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'

verify_package:
  stage: package_check
  image: alpine:3.21
  needs:
    - job: build_release
      artifacts: true
  script:
    - apk add --no-cache tar coreutils
    - cd dist
    - sha256sum -c SHA256SUMS
    - tar -tzf my-app.tar.gz
    - ../ci/test-package.sh my-app.tar.gz
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'

publish_package:
  stage: publish
  image:
    name: curlimages/curl:8.12.1
    entrypoint: [""]
  needs:
    - job: build_release
      artifacts: true
    - job: verify_package
      artifacts: false
  script:
    - >-
      curl --fail --show-error --silent
      --header "JOB-TOKEN: $CI_JOB_TOKEN"
      --upload-file dist/my-app.tar.gz
      "${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/my-app/${CI_COMMIT_TAG}/my-app.tar.gz"
    - >-
      curl --fail --show-error --silent
      --header "JOB-TOKEN: $CI_JOB_TOKEN"
      --upload-file dist/SHA256SUMS
      "${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/my-app/${CI_COMMIT_TAG}/SHA256SUMS"
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'

create_release:
  stage: release
  image: registry.gitlab.com/gitlab-org/release-cli:latest
  needs:
    - publish_package
  script:
    - echo "Creating release $CI_COMMIT_TAG from $CI_COMMIT_SHA"
  release:
    tag_name: "$CI_COMMIT_TAG"
    name: "Release $CI_COMMIT_TAG"
    description: "Verified package built from commit $CI_COMMIT_SHA. See the project changelog for details."
    assets:
      links:
        - name: "Application archive"
          url: "${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/my-app/${CI_COMMIT_TAG}/my-app.tar.gz"
          link_type: package
        - name: "SHA256 checksums"
          url: "${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/my-app/${CI_COMMIT_TAG}/SHA256SUMS"
          link_type: other
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
```

Đây là skeleton để điều chỉnh theo project. Lưu ý:

- Image `alpine` trong ví dụ chỉ đủ sau khi cài các tiện ích; `build-release.sh` cần cài hoặc chạy toolchain build thực tế.
- Nếu `dist/sbom.cdx.json` chưa được tạo, bỏ đường dẫn artifact hoặc bổ sung bước tạo SBOM.
- `verify_package` nhận đúng file từ `build_release` qua artifact.
- `publish_package` upload package đã xác minh, không build lại.
- `create_release` chỉ chạy sau publish và liên kết tới package registry.
- Quyền upload bằng `CI_JOB_TOKEN` cần được bật cho project và loại registry tương ứng.

## 13. Xử lý retry và release đã tồn tại

Build, upload và tạo Release có thể thất bại ở các thời điểm khác nhau. Cần xác định trạng thái trước khi retry để không tạo sản phẩm trùng hoặc liên kết sai.

| Tình huống | Cách xử lý |
| --- | --- |
| Test thất bại | Sửa nguyên nhân; không retry chỉ để có pipeline xanh |
| Runner lỗi trước khi upload | Retry job nếu đầu vào/artifact còn hợp lệ |
| Upload package timeout | Kiểm tra registry xem file đã được upload chưa trước khi upload lại |
| Package đã tồn tại cùng version | So sánh checksum; không ghi đè nội dung khác vào cùng version |
| Release đã được tạo nhưng job báo lỗi sau đó | Mở Release kiểm tra tag, description và assets; cập nhật có kiểm soát thay vì tạo bản phát hành khác |
| Asset link sai | Sửa liên kết tới package đúng; kiểm tra quyền tải |
| Tag trỏ sai commit | Dừng phát hành và xử lý theo quy trình tag correction; không âm thầm di chuyển tag protected |

Release creation không nên được xem là thao tác có thể lặp vô điều kiện. Nếu Release đã tồn tại cho tag, job tạo mới có thể báo lỗi hoặc cần cập nhật Release theo API/CLI. Thiết kế script/API theo hướng idempotent: kiểm tra tag/release/package hiện có, so sánh nội dung và chỉ cập nhật metadata khi được phép.

Không dùng lại cùng package version cho file khác. Nếu phải phát hành lại nội dung đã thay đổi, tạo version/tag mới hoặc dùng quy trình correction có audit trail rõ ràng.

## 14. Quyền truy cập và bảo vệ release credentials

Job phát hành có thể dùng quyền ghi Package Registry, Container Registry hoặc GitLab API. Hãy cấp đúng quyền cần thiết:

- Dùng `CI_JOB_TOKEN` khi endpoint hỗ trợ và quyền project cho phép.
- Không đưa Personal Access Token vào YAML hoặc repository.
- Nếu bắt buộc dùng project/deploy token, lưu dưới dạng masked/protected CI/CD variable và giới hạn scope.
- Chỉ cấp publish credentials cho protected tag pipeline hoặc job được kiểm soát.
- Không cấp publish token cho pipeline từ fork hoặc branch chưa tin cậy.
- Không in header `JOB-TOKEN`, access token hoặc toàn bộ environment ra log.
- Giới hạn ai được tạo protected tag và ai có quyền thay đổi release pipeline.

Release asset có thể trỏ tới package private. Hãy xác định người dùng release có quyền đọc package registry hay không; URL hiển thị trong Release không tự cấp quyền truy cập.

## 15. Kiểm tra Release sau khi tạo

Sau khi job tạo Release thành công, hãy kiểm tra các thông tin sau:

1. Release gắn đúng tag.
2. Tag trỏ tới commit SHA đã được xác minh.
3. Tên và mô tả phiên bản đúng với changelog.
4. Asset links trỏ tới đúng package/version.
5. Package tải xuống được bằng tài khoản/role dự kiến.
6. Checksum khớp với file tải xuống.
7. SBOM, chữ ký hoặc provenance có mặt nếu policy yêu cầu.
8. Release pipeline và job build có thể truy vết từ tag/commit.
9. Không có package khác nội dung nhưng dùng cùng version.

Một kiểm tra đơn giản sau khi tải file:

```sh
sha256sum -c SHA256SUMS
```

Lệnh cần chạy trong thư mục chứa package và file checksum. Nếu checksum không khớp, không triển khai package đó; hãy điều tra nguồn file, upload và đường dẫn asset.

## 16. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể có | Cách xử lý |
| --- | --- | --- |
| Release job không xuất hiện | Rule không khớp tag hoặc tag không protected | Kiểm tra `CI_COMMIT_TAG`, `CI_COMMIT_REF_PROTECTED` và workflow rules |
| Release tạo sai tag | Dùng biến branch hoặc tên version hard-code | Dùng `CI_COMMIT_TAG` và kiểm tra SHA |
| Release tạo được nhưng không có file tải | Chỉ khai báo release link hoặc file chưa được upload | Publish package trước rồi thêm asset link |
| Asset link trả 404 | Sai package name/version/path hoặc upload chưa hoàn tất | Kiểm tra Package Registry và URL API |
| Người dùng thấy Release nhưng không tải được asset | Package private hoặc quyền registry không đủ | Cấp quyền đọc phù hợp và kiểm tra project visibility |
| Checksum không khớp | File bị thay đổi, build lại khác hoặc link sai package | Dừng phát hành, so sánh checksum và provenance |
| Retry tạo package khác cùng version | Package version bị ghi đè hoặc job build lại không bất biến | Dùng version immutable và so sánh checksum trước khi upload |
| Release đã tồn tại | Job tạo Release được chạy lại | Kiểm tra Release hiện có và cập nhật theo quy trình có audit |
| Tag pipeline không có quyền upload | `CI_JOB_TOKEN` không được phép ghi package hoặc ref không protected | Kiểm tra job token permissions và protected variables |

## Checklist hoàn thành

- [ ] Phân biệt Git tag, GitLab Release và package/artifact.
- [ ] Chọn version và tạo tag từ commit đã được duyệt.
- [ ] Bảo vệ tag phát hành và chỉ chạy release job trong tag pipeline phù hợp.
- [ ] Dùng `release` keyword để tạo Release gắn với `CI_COMMIT_TAG`.
- [ ] Build một lần và xác minh đúng artifact trước khi publish.
- [ ] Tạo checksum và SBOM/chữ ký khi policy yêu cầu.
- [ ] Upload package lên registry bền vững.
- [ ] Liên kết package, checksum và tài liệu qua `release:assets:links`.
- [ ] Không dùng artifact tạm hết hạn làm nguồn phát hành lâu dài nếu chưa có retention phù hợp.
- [ ] Kiểm tra tag SHA, asset URL, quyền tải và checksum sau khi tạo Release.
- [ ] Xử lý retry và release đã tồn tại theo cách có thể truy vết.
- [ ] Bảo vệ publish token và giới hạn quyền job phát hành.

Khi Release được gắn với tag bất biến và liên kết tới đúng package đã qua kiểm tra, người dùng có thể truy xuất phiên bản, tải sản phẩm và xác minh tính toàn vẹn. Nhóm vận hành cũng có bằng chứng rõ ràng để triển khai hoặc quay lui về một phiên bản cụ thể.
