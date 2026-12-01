# Pipeline từ push lên nhánh và từ tag

GitLab có thể tạo pipeline khi một commit được đẩy lên nhánh hoặc khi một tag mới được đẩy lên repository. Cả hai trường hợp đều có `CI_PIPELINE_SOURCE=push`, nhưng chúng đại diện cho hai loại ref khác nhau và có các biến CI/CD khác nhau. Nhận diện đúng loại pipeline giúp nhóm chạy kiểm thử thường xuyên trên nhánh, đồng thời chỉ đóng gói hoặc phát hành khi có tag phiên bản phù hợp.

Trong module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, pipeline được định nghĩa bằng `.gitlab-ci.yml` để tự động hóa build, kiểm thử, đóng gói và triển khai. Bài này tập trung vào cách GitLab tạo pipeline từ push lên nhánh và từ tag, cách phân biệt chúng bằng predefined variables, và cách dùng `workflow:rules` cùng `rules` để chọn đúng job.

## 1. Push event và Git ref

Git lưu nội dung trong commit; nhánh và tag là các ref trỏ đến commit. Khi đẩy một ref lên GitLab, GitLab có thể tạo pipeline để xử lý commit đó.

- **Push lên nhánh (branch):** một commit mới được đẩy lên nhánh như `main`, `develop` hoặc `feature/login`. Pipeline thường chạy kiểm tra mã nguồn, lint, unit test và build.
- **Push tag:** một tag như `v1.4.0` được tạo và đẩy lên repository. Tag thường đánh dấu một phiên bản hoặc mốc phát hành. Pipeline có thể đóng gói phiên bản, tạo release artifact, publish image hoặc triển khai theo chính sách phát hành.

```mermaid
flowchart TD
  A["Developer tạo commit hoặc tag"] --> B["git push lên GitLab"]
  B --> C{"Ref được push"}
  C -->|Branch| D["Branch pipeline"]
  C -->|Tag| E["Tag pipeline"]
  D --> F["Kiểm tra, lint, test, build"]
  E --> G["Đóng gói phiên bản, kiểm tra release"]
  F --> H["GitLab Runner thực thi job"]
  G --> H
```

Ví dụ, đẩy thay đổi lên nhánh:

```bash
git switch -c feature/login
git add .
git commit -m "Add login validation"
git push -u origin feature/login
```

GitLab nhận push đến nhánh `feature/login` và có thể tạo branch pipeline cho commit vừa đẩy.

Để đánh dấu một phiên bản, tạo tag rồi đẩy tag đó:

```bash
git switch main
git pull --ff-only origin main
git tag -a v1.4.0 -m "Release v1.4.0"
git push origin v1.4.0
```

Lệnh `git tag -a` tạo annotated tag trỏ đến commit hiện tại; lệnh `git push origin v1.4.0` gửi tag lên GitLab. Một lệnh `git push` thông thường đẩy nhánh hiện tại không nhất thiết gửi các tag cục bộ. Hãy đẩy rõ tên tag hoặc dùng `git push --tags` khi thực sự muốn gửi tất cả tag còn thiếu.

Tag không tự động mang ý nghĩa phiên bản theo cú pháp. Git cho phép tên tag tùy ý như `v1.4.0`, `release-candidate` hoặc `demo`. Nhóm nên thống nhất quy ước đặt tên, ví dụ Semantic Versioning `vMAJOR.MINOR.PATCH`, để pipeline có thể phân loại tag.

## 2. Phân biệt branch pipeline và tag pipeline bằng predefined variables

Biến `CI_PIPELINE_SOURCE` cho biết pipeline được tạo từ nguồn nào. Với cả push lên nhánh và push tag, giá trị của biến là `push`. Vì vậy, chỉ kiểm tra `CI_PIPELINE_SOURCE == "push"` chưa đủ để phân biệt hai loại pipeline.

GitLab cung cấp các biến về ref:

| Biến | Branch pipeline từ push | Tag pipeline từ push |
| --- | --- | --- |
| `CI_PIPELINE_SOURCE` | `push` | `push` |
| `CI_COMMIT_BRANCH` | Tên nhánh, ví dụ `main` | Không được đặt trong tag pipeline |
| `CI_COMMIT_TAG` | Không được đặt trong branch pipeline | Tên tag, ví dụ `v1.4.0` |
| `CI_COMMIT_REF_NAME` | Tên nhánh | Tên tag |
| `CI_COMMIT_SHA` | SHA của commit được build | SHA của commit mà tag trỏ tới |
| `CI_COMMIT_REF_PROTECTED` | `true` nếu ref được bảo vệ | `true` nếu tag được bảo vệ |

Các điểm cần nhớ:

- `CI_COMMIT_BRANCH` chỉ có trong branch pipeline; biến này không có trong tag pipeline hoặc merge request pipeline.
- `CI_COMMIT_TAG` chỉ có trong pipeline chạy trên tag. Có thể dùng biến này để kiểm tra tag và lọc tên phiên bản.
- `CI_COMMIT_REF_NAME` có ở cả hai loại, nhưng giá trị có thể là tên nhánh hoặc tên tag. Không dùng riêng biến này để kết luận ref là branch hay tag.
- `CI_PIPELINE_SOURCE=push` nhận diện push event cho cả branch và tag.
- `CI_COMMIT_REF_PROTECTED` cho biết ref hiện tại có được bảo vệ hay không; biến này hữu ích khi giới hạn job phát hành.

Có một khác biệt quan trọng khi viết điều kiện: `CI_COMMIT_BRANCH` cũng có thể được đặt trong scheduled pipeline chạy theo nhánh; `CI_COMMIT_TAG` cũng có thể được đặt trong scheduled pipeline được cấu hình chạy theo tag. Nếu yêu cầu là chỉ chạy khi người dùng push ref, hãy kết hợp biến ref với `CI_PIPELINE_SOURCE == "push"`.

Ví dụ, điều kiện dưới đây chỉ khớp với push lên nhánh:

```yaml
rules:
  - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
```

Điều kiện chỉ khớp với push tag:

```yaml
rules:
  - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
```

## 3. Kiểm soát việc tạo pipeline bằng workflow:rules

`workflow:rules` quyết định GitLab có tạo pipeline hay không. GitLab đánh giá workflow trước khi đánh giá job. Nếu workflow không cho phép một nguồn pipeline, không job nào có thể được thêm vào pipeline đó, kể cả khi job có `rules` khớp.

Các rule trong `workflow:rules` được xét theo thứ tự. Rule đầu tiên khớp quyết định pipeline được tạo hay bị bỏ qua; nếu không có rule nào khớp, pipeline không được tạo. Vì vậy, đặt các điều kiện loại trừ cụ thể trước điều kiện cho phép rộng hơn.

Ví dụ sau chỉ cho phép pipeline được tạo từ push event:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push"'
    - when: never
```

Cấu hình này cho phép cả branch pipeline và tag pipeline vì cả hai đều có nguồn `push`. Nó cũng loại trừ các nguồn khác như merge request, schedule, Web/API, trigger hoặc child pipeline. Chỉ dùng cấu hình này khi phạm vi dự án thực sự chỉ cần pipeline từ push.

Có thể giới hạn pipeline vào nhánh mặc định và tag:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - when: never
```

Trong ví dụ, push lên nhánh mặc định được chấp nhận; push tag cũng được chấp nhận; push lên các nhánh khác bị loại. Workflow giúp kiểm soát ở cấp pipeline, còn việc một job cụ thể có chạy hay không vẫn do `rules` của job quyết định.

## 4. Chọn job bằng rules

`rules` quyết định job có được đưa vào pipeline hay không và có thể đặt thêm `when`, `allow_failure`, `variables` hoặc `needs`. Các rule được đánh giá theo thứ tự từ trên xuống. Khi gặp rule đầu tiên khớp, GitLab dùng kết quả của rule đó và không xét các rule tiếp theo. Nếu không có rule nào khớp, job không được thêm vào pipeline.

GitLab đánh giá `rules` khi tạo pipeline, trước khi runner thực thi script. Vì vậy, một biến được tính ra trong `script` không thể quyết định job có được thêm vào chính pipeline đó hay không; điều kiện phải dựa trên biến và thông tin đã có ở thời điểm tạo pipeline.

Ví dụ, cùng một tệp cấu hình có job kiểm thử cho nhánh và job đóng gói cho tag:

```yaml
stages:
  - verify
  - package

branch_checks:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
  script:
    - echo "Run checks for branch $CI_COMMIT_BRANCH"
    - ./scripts/test.sh

tag_package:
  stage: package
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
  script:
    - echo "Package version $CI_COMMIT_TAG"
    - ./scripts/package.sh "$CI_COMMIT_TAG"
```

Khi push lên nhánh, `branch_checks` được đưa vào pipeline và `tag_package` bị bỏ qua. Khi push tag, `tag_package` được đưa vào pipeline và `branch_checks` bị bỏ qua. Cả hai job cùng dùng một `.gitlab-ci.yml`, nhưng điều kiện ref làm cho công việc khác nhau.

Nếu muốn chỉ đóng gói tag theo Semantic Versioning dạng `vMAJOR.MINOR.PATCH`, có thể dùng biểu thức chính quy:

```yaml
release_package:
  stage: package
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG =~ /^v\d+\.\d+\.\d+$/'
  script:
    - ./scripts/package.sh "$CI_COMMIT_TAG"
```

Biểu thức trên khớp `v1.4.0`, `v2.0.1`; không khớp `1.4.0`, `v1.4` hoặc `v1.4.0-rc.1`. Nếu nhóm dùng pre-release tag như `v1.4.0-rc.1`, cần điều chỉnh regex theo quy ước đã chọn. GitLab sử dụng RE2 cho biểu thức chính quy trong `rules:if`; không dùng cú pháp chỉ có trong PCRE như lookbehind hoặc backreference.

Để job phát hành chỉ chạy trên tag được bảo vệ, thêm điều kiện `CI_COMMIT_REF_PROTECTED`:

```yaml
publish_release:
  stage: package
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG =~ /^v\d+\.\d+\.\d+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/publish.sh "$CI_COMMIT_TAG"
```

Điều kiện này chỉ thêm job vào pipeline nếu tag khớp định dạng và là protected tag. Nó bổ sung kiểm tra trong YAML; quyền tạo tag được kiểm soát ở phần Protected tags của GitLab.

## 5. Bảo vệ tag phát hành

Tag thường đại diện cho một phiên bản đã được kiểm tra hoặc được chấp thuận phát hành. Nếu mọi thành viên đều có thể tạo tag mang tên `v1.4.0`, pipeline phát hành có thể được kích hoạt bởi một ref không qua quy trình review dự kiến.

GitLab hỗ trợ **Protected tags** để giới hạn ai được tạo tag theo tên cụ thể hoặc mẫu wildcard. Ví dụ:

| Quy tắc protected tag | Tag được khớp |
| --- | --- |
| `v*` | `v1.0.0`, `v2.3.1`, `v1.4.0-rc.1` |
| `release-*` | `release-2026-12`, `release-candidate` |
| `v1.*` | `v1.0.0`, `v1.4.2` |

Để cấu hình, người có quyền Maintainer hoặc Owner mở **Settings > Repository > Protected tags**, thêm tên hoặc wildcard và chọn vai trò được phép tạo tag. Quyền tạo protected tag cũng quyết định ai được khởi tạo pipeline CI/CD và thực hiện các hành động job liên quan đến tag đó.

Có thể dùng `CI_COMMIT_REF_PROTECTED == "true"` trong `rules` để yêu cầu ref đang chạy phải được bảo vệ. Tuy nhiên, điều kiện trong YAML không thay thế cấu hình Protected tags. Nhóm nên kết hợp:

- Quy ước tên tag rõ ràng, chẳng hạn `vMAJOR.MINOR.PATCH`.
- Protected tag pattern phù hợp với tên phiên bản phát hành.
- Quyền tạo tag chỉ cấp cho vai trò hoặc nhóm chịu trách nhiệm phát hành.
- Job phát hành kiểm tra cả tag name và trạng thái protected.
- Protected environment hoặc quy trình phê duyệt deploy nếu việc phát hành lên production cần kiểm soát bổ sung.

Không xem tag name là bằng chứng rằng mã nguồn đã được review. Tag trỏ đến một commit cụ thể; trước khi phát hành, nhóm cần xác nhận commit đó đã qua kiểm thử và quy trình phê duyệt cần thiết.

## 6. Tránh tạo pipeline trùng khi có merge request

Một nhánh có thể vừa nhận push vừa là nhánh nguồn của một merge request đang mở. Nếu cấu hình cho phép cả branch pipeline và merge request pipeline, một lần push có thể tạo hai pipeline. Điều này làm tăng thời gian chờ runner và có thể chạy trùng các job tốn tài nguyên.

Nếu nhóm muốn dùng merge request pipeline thay cho branch pipeline khi nhánh đã có merge request, có thể đặt workflow như sau:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS && $CI_PIPELINE_SOURCE == "push"'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "push"'
    - when: never
```

Cách hoạt động:

1. Merge request pipeline được cho phép khi nguồn là `merge_request_event`.
2. Branch pipeline từ push bị chặn nếu nhánh đã có merge request đang mở.
3. Push pipeline khác, bao gồm tag push, được cho phép.
4. Các nguồn khác bị loại.

Điều kiện `CI_PIPELINE_SOURCE == "push"` trong rule chặn branch pipeline rất quan trọng. Pipeline được kích hoạt bằng trigger token hoặc multi-project pipeline có thể chạy trên nhánh và có `CI_COMMIT_BRANCH`; điều kiện nguồn giúp tránh chặn nhầm các pipeline đó.

Nếu dự án chỉ muốn chạy branch và tag pipeline, không thêm rule cho merge request. Nếu dự án cần cả merge request pipeline, hãy thiết kế workflow rõ ràng để quyết định loại pipeline nào được ưu tiên khi nhánh có merge request.

## 7. Lưu ý với rules:changes trên tag

`rules:changes` thường được dùng để chỉ thêm job khi các file thuộc một khu vực thay đổi, ví dụ chỉ chạy kiểm thử frontend khi thư mục `frontend/` thay đổi. Với branch pipeline được tạo từ push, GitLab có thể so sánh thay đổi của push để quyết định job.

Tag pipeline không có ngữ cảnh so sánh thay đổi như branch push. Khi không có push event phù hợp để so sánh, `rules:changes` có thể đánh giá là true và thêm job vào pipeline tag. Vì vậy, đừng dựa riêng vào `rules:changes` để lọc job trên tag. Hãy kết hợp điều kiện tag hoặc dùng `rules:changes:compare_to` với ref so sánh rõ ràng nếu cần so sánh nội dung.

Ví dụ, chỉ chạy kiểm thử frontend khi pipeline là branch push và có thay đổi trong thư mục frontend:

```yaml
frontend_test:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
      changes:
        - frontend/**/*
  script:
    - ./frontend/run-tests.sh
```

Với tag pipeline, job này không khớp vì `CI_COMMIT_BRANCH` không được đặt. Nếu cần một job trên tag dựa vào thay đổi so với nhánh mặc định, hãy xác định rõ `compare_to` và kiểm tra kết quả trong Pipeline Editor.

## 8. Ví dụ hoàn chỉnh: kiểm thử nhánh và phát hành theo tag

Giả sử nhóm muốn:

- Mỗi lần push lên nhánh, chạy lint và unit test.
- Khi push tag dạng `vMAJOR.MINOR.PATCH`, đóng gói phiên bản.
- Chỉ cho phép publish khi tag là protected.
- Các pipeline từ nguồn khác không được tạo trong cấu hình mẫu này.

Một cấu hình có thể bắt đầu như sau:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push"'
    - when: never

stages:
  - verify
  - package
  - publish

branch_verify:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
  script:
    - ./scripts/lint.sh
    - ./scripts/test.sh

package_version:
  stage: package
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG =~ /^v\d+\.\d+\.\d+$/'
  script:
    - ./scripts/package.sh "$CI_COMMIT_TAG"
  artifacts:
    paths:
      - dist/
    expire_in: 14 days

publish_version:
  stage: publish
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG =~ /^v\d+\.\d+\.\d+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/publish.sh "$CI_COMMIT_TAG"
```

Diễn giải kết quả:

| Sự kiện | Pipeline được tạo? | Job được thêm |
| --- | --- | --- |
| Push commit lên `feature/login` | Có | `branch_verify` |
| Push commit lên `main` | Có | `branch_verify` |
| Push tag `v1.4.0` đã bảo vệ | Có | `package_version`, `publish_version` |
| Push tag `demo` không theo SemVer | Có | Không có job trong ví dụ |
| Chạy pipeline bằng nút New pipeline (Web) | Không | Không có pipeline vì workflow chỉ cho phép `push` |

Trong ví dụ, tag `demo` vẫn tạo pipeline vì `workflow` cho phép mọi push event, nhưng không job nào khớp rule. Nếu muốn loại luôn tag không đúng định dạng ngay từ đầu, có thể thêm rule tag SemVer vào `workflow` và rule `when: never` cuối cùng. Điều đó làm giảm pipeline rỗng và giúp giới hạn nguồn pipeline ngay ở bước tạo.

Job `publish_version` chỉ được thêm khi tag vừa khớp mẫu phiên bản vừa được bảo vệ. Nhóm vẫn cần cấu hình Protected tags để kiểm soát người tạo tag; YAML không tự cấp hoặc thu hồi quyền đó.

## 9. Quy trình kiểm tra khi pipeline không chạy như mong đợi

Khi một push không tạo pipeline hoặc một job không xuất hiện, hãy kiểm tra theo thứ tự:

1. **Xác nhận ref đã được đẩy lên remote.** Kiểm tra nhánh hoặc tag trong GitLab Repository > Branches hoặc Tags. Tag chỉ tồn tại cục bộ chưa thể kích hoạt pipeline trên GitLab.
2. **Xác nhận nguồn pipeline.** Trong pipeline details, kiểm tra source là `push`, `web`, `schedule`, `merge_request_event` hay nguồn khác.
3. **Kiểm tra biến ref.** Xem `CI_COMMIT_BRANCH`, `CI_COMMIT_TAG`, `CI_COMMIT_REF_NAME` và `CI_COMMIT_REF_PROTECTED` trong ngữ cảnh pipeline; không giả định branch variable có ở tag pipeline.
4. **Đọc workflow rules.** Nếu pipeline không được tạo, xem rule nào cho phép hoặc loại nguồn đó. Workflow được đánh giá trước job.
5. **Đọc rules của job.** Nếu pipeline đã có nhưng job bị thiếu, kiểm tra thứ tự rule, điều kiện, biểu thức regex và `when: never`.
6. **Kiểm tra protected tag.** Nếu job phát hành đòi hỏi protected ref, xác nhận tag có khớp pattern được bảo vệ và người tạo có quyền tương ứng.
7. **Dùng CI Lint hoặc Pipeline Editor.** Xác minh YAML hợp lệ và kiểm tra cách GitLab phân tích biểu thức rule trước khi push cấu hình mới.

Một lỗi thường gặp là viết `if: '$CI_COMMIT_BRANCH'` cho job chỉ dành cho push. Điều kiện này cũng có thể đúng với scheduled pipeline chạy trên branch. Nếu yêu cầu là push event, kết hợp `CI_PIPELINE_SOURCE == "push"`. Tương tự, tag schedule có thể có `CI_COMMIT_TAG`; kết hợp biến nguồn để phân biệt schedule và tag push.

## 10. Checklist thiết kế branch và tag pipeline

- [ ] Xác định rõ pipeline nào được phép tạo bằng `workflow:rules`.
- [ ] Dùng `CI_PIPELINE_SOURCE == "push"` để nhận diện push event.
- [ ] Dùng `CI_COMMIT_BRANCH` để nhận diện branch pipeline và `CI_COMMIT_TAG` để nhận diện tag pipeline.
- [ ] Không dùng riêng `CI_COMMIT_REF_NAME` để phân biệt branch với tag.
- [ ] Đặt `rules` theo thứ tự rõ ràng; nhớ rằng rule đầu tiên khớp sẽ quyết định job.
- [ ] Thống nhất quy ước tag, ví dụ `vMAJOR.MINOR.PATCH`, và kiểm tra regex tương ứng.
- [ ] Bảo vệ tag phát hành bằng Protected tags và giới hạn người được phép tạo.
- [ ] Kiểm tra `CI_COMMIT_REF_PROTECTED` cho job cần chạy trên protected ref.
- [ ] Tránh branch pipeline và merge request pipeline chạy trùng khi có merge request đang mở.
- [ ] Kiểm tra hành vi `rules:changes` trên tag pipeline và dùng `compare_to` khi cần.
- [ ] Thử các trường hợp branch push, tag push hợp lệ, tag không hợp lệ và nguồn pipeline bị loại trước khi áp dụng cho phát hành thật.

## 11. Tài liệu tham khảo

- [Specify when jobs run with rules](https://docs.gitlab.com/ci/jobs/job_rules/) — các giá trị `CI_PIPELINE_SOURCE`, biến nhận diện branch/tag và cách đánh giá rules.
- [The workflow keyword](https://docs.gitlab.com/ci/yaml/workflow/) — điều kiện tạo pipeline, thứ tự xử lý workflow và cách tránh pipeline trùng.
- [Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/) — ý nghĩa và phạm vi của `CI_COMMIT_BRANCH`, `CI_COMMIT_TAG`, `CI_COMMIT_REF_NAME` và `CI_COMMIT_REF_PROTECTED`.
- [Protected tags](https://docs.gitlab.com/user/project/protected_tags/) — giới hạn quyền tạo, cập nhật và xóa tag, cùng ảnh hưởng đến pipeline CI/CD.
- [CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/) — cú pháp `rules`, `rules:changes` và các keyword liên quan.

