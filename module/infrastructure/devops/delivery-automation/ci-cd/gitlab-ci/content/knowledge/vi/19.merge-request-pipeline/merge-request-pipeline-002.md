# Biến và tham chiếu Git trong ngữ cảnh merge request

Merge request pipeline chạy để kiểm tra một thay đổi trước khi hợp nhất vào nhánh đích. Trong ngữ cảnh này, GitLab cung cấp các biến mô tả merge request, nhánh nguồn, nhánh đích, project nguồn và loại pipeline. Git cũng có các ref dành riêng cho merge request. Hiểu đúng các giá trị này giúp job chọn đúng commit để build, so sánh đúng phần thay đổi, áp dụng `rules` chính xác và tránh nhầm mã nguồn của fork với repository đích.

Bài học thuộc chương **Merge request pipeline** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng cần biết quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn. Bài học này tập trung vào biến predefined và Git refs khi pipeline được kích hoạt bởi merge request.

## Mục tiêu

Sau bài học, bạn có thể:

- Nhận biết pipeline được kích hoạt bởi merge request qua `CI_PIPELINE_SOURCE`.
- Phân biệt biến mô tả source branch, target branch, source project và target project.
- Hiểu khác biệt giữa detached merge request pipeline và merged results pipeline.
- Chọn đúng commit SHA và ref khi so sánh thay đổi.
- Dùng `CI_MERGE_REQUEST_IID`, `CI_MERGE_REQUEST_REF_PATH` và các biến liên quan.
- Viết `rules` dựa trên nguồn pipeline và nhánh đích.
- Tránh lỗi do shallow clone, tên branch có dấu `/`, fork và biến không có trong loại pipeline hiện tại.

## 1. Merge request pipeline chạy trong ngữ cảnh nào?

Một merge request (MR) đề xuất hợp nhất thay đổi từ **source branch** vào **target branch**. Ví dụ, nhánh `feature/payment-retry` của project `team/api` được đề xuất hợp nhất vào `main`. GitLab có thể tạo pipeline riêng cho MR để chạy test, lint, scan và các kiểm tra cần thiết trước khi merge.

Trong pipeline này, có hai phía cần phân biệt:

- **Source:** project và branch chứa thay đổi được đề xuất.
- **Target:** project và branch nhận thay đổi sau khi merge.

Với MR từ fork, source project có thể khác target project. Với MR nội bộ, hai project thường giống nhau nhưng source và target branch vẫn khác nhau.

GitLab xác định nguồn pipeline qua biến predefined:

```yaml
merge_request_checks:
  stage: test
  script:
    - echo "Pipeline source: $CI_PIPELINE_SOURCE"
    - echo "MR IID: $CI_MERGE_REQUEST_IID"
    - echo "Source: $CI_MERGE_REQUEST_SOURCE_BRANCH_NAME"
    - echo "Target: $CI_MERGE_REQUEST_TARGET_BRANCH_NAME"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

`CI_PIPELINE_SOURCE` có giá trị `merge_request_event` trong merge request pipeline. Dùng điều kiện này để xác định loại pipeline thay vì đoán từ tên branch hoặc commit message.

## 2. Các biến merge request thường dùng

GitLab cung cấp nhiều predefined variables dành riêng cho merge request. Các biến dưới đây hữu ích nhất khi viết điều kiện, đặt tên artifact hoặc xác định source/target.

| Biến | Ý nghĩa | Ví dụ hoặc lưu ý |
| --- | --- | --- |
| `CI_PIPELINE_SOURCE` | Nguồn kích hoạt pipeline | `merge_request_event` trong MR pipeline |
| `CI_MERGE_REQUEST_IID` | Số thứ tự MR trong project | Ví dụ `42`; phù hợp đặt tên job/artifact theo MR |
| `CI_MERGE_REQUEST_ID` | ID duy nhất của MR trên GitLab instance | Khác với IID theo project |
| `CI_MERGE_REQUEST_TITLE` | Tiêu đề MR | Không nên dùng làm khóa định danh vì tiêu đề có thể thay đổi |
| `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` | Tên source branch | Ví dụ `feature/payment-retry` |
| `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` | Tên target branch | Ví dụ `main` |
| `CI_MERGE_REQUEST_SOURCE_PROJECT_PATH` | Đường dẫn project chứa source branch | Có thể là project fork |
| `CI_MERGE_REQUEST_TARGET_PROJECT_PATH` | Đường dẫn project đích | Project nhận thay đổi |
| `CI_MERGE_REQUEST_REF_PATH` | Git ref dành cho MR | Ví dụ `refs/merge-requests/42/head` |
| `CI_MERGE_REQUEST_DIFF_BASE_SHA` | Commit cơ sở để tính diff của MR | Dùng để so sánh thay đổi; cần bảo đảm commit có trong local clone |
| `CI_MERGE_REQUEST_EVENT_TYPE` | Loại MR pipeline | `detached`, `merged_result` hoặc `merge_train` |

Một số biến SHA có điều kiện xuất hiện:

| Biến | Ý nghĩa và phạm vi |
| --- | --- |
| `CI_MERGE_REQUEST_SOURCE_BRANCH_SHA` | SHA của source branch; được cung cấp trong merged results pipelines, có thể rỗng trong detached MR pipeline |
| `CI_MERGE_REQUEST_TARGET_BRANCH_SHA` | SHA của target branch; được cung cấp trong merged results pipelines, có thể rỗng trong detached MR pipeline |

Không phải mọi biến MR đều có mặt trong mọi loại pipeline hoặc mọi phiên bản GitLab. Hãy kiểm tra tài liệu predefined variables của phiên bản instance và xác nhận giá trị trong loại pipeline thực tế. Không dùng một biến có thể rỗng như điều kiện duy nhất để quyết định một job bảo mật bắt buộc có được chạy hay không.

## 3. Phân biệt các biến Git commit và branch

Một số predefined variables quen thuộc có hành vi khác trong MR pipeline:

| Biến | Ý nghĩa | Lưu ý trong MR pipeline |
| --- | --- | --- |
| `CI_COMMIT_SHA` | Commit mà pipeline đang build | Detached MR thường build source commit; merged results pipeline build commit kết quả hợp nhất tạm thời |
| `CI_COMMIT_REF_NAME` | Tên ref đang build | Không phải cách rõ ràng nhất để phân biệt source và target |
| `CI_COMMIT_REF_SLUG` | Tên ref đã chuẩn hóa cho một số mục đích đặt tên | Có thể dùng làm suffix, nhưng không thay thế IID khi cần định danh MR |
| `CI_COMMIT_BRANCH` | Tên branch trong branch pipeline | Không được thiết lập trong merge request pipeline |
| `CI_COMMIT_TAG` | Tên tag trong tag pipeline | Không dùng để nhận diện MR |
| `CI_COMMIT_BEFORE_SHA` | SHA trước thay đổi trong một số loại pipeline | Thường là SHA toàn số 0 trong MR pipeline; không dùng làm diff base cho MR |
| `CI_DEFAULT_BRANCH` | Tên default branch của project | Dùng để so sánh với target branch nếu muốn gate MR vào nhánh mặc định |

Một lỗi phổ biến là viết:

```yaml
rules:
  - if: '$CI_COMMIT_BRANCH == "main"'
```

Điều kiện này không nhận diện target branch của MR vì `CI_COMMIT_BRANCH` không có trong MR pipeline. Hãy dùng:

```yaml
rules:
  - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_TARGET_BRANCH_NAME == $CI_DEFAULT_BRANCH'
```

Điều kiện trên chọn MR pipeline có target là default branch. Nếu cần kiểm tra source branch, dùng `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME`.

## 4. Detached pipeline và merged results pipeline

GitLab có thể chạy MR pipeline theo các cách khác nhau. Cần biết loại pipeline để hiểu `CI_COMMIT_SHA` đại diện cho commit nào.

### Detached merge request pipeline

Detached MR pipeline kiểm tra commit trên source branch độc lập với trạng thái mới nhất của target branch. Pipeline chạy trên nội dung source branch; các thay đổi mới được thêm vào target branch sau đó không tự động được đưa vào lần chạy này.

Ví dụ:

```text
main:       A --- B --- C
                   \
feature:             D --- E
```

Detached pipeline thường kiểm tra commit `E` trên source branch. Nếu `main` có commit mới `C` sau khi nhánh feature được tách, pipeline không nhất thiết kiểm tra kết quả hợp nhất với `C`.

### Merged results pipeline

Merged results pipeline kiểm tra một merge commit tạm thời kết hợp source branch với target branch hiện tại. GitLab tạo kết quả hợp nhất để kiểm tra trước khi thực hiện merge thật.

```text
main:       A --- B --- C ---------\
                   \                 M  (merge result tạm thời)
feature:             D --- E -------/
```

Trong loại pipeline này, `CI_COMMIT_SHA` là commit kết quả hợp nhất tạm thời. Các biến `CI_MERGE_REQUEST_SOURCE_BRANCH_SHA` và `CI_MERGE_REQUEST_TARGET_BRANCH_SHA` giúp xác định SHA của hai phía khi được cung cấp.

Merged results pipeline giúp phát hiện lỗi chỉ xuất hiện khi source và target kết hợp, chẳng hạn xung đột logic hoặc test thất bại sau merge. Tuy nhiên, đây vẫn là kết quả mô phỏng tại thời điểm pipeline được tạo; target branch có thể tiếp tục thay đổi.

### Merge train pipeline

Merge train xếp các MR theo thứ tự dự kiến merge và kiểm tra kết quả hợp nhất theo thứ tự đó. Điều này giúp phát hiện thay đổi chỉ gây lỗi khi nhiều MR được hợp nhất liên tiếp. `CI_MERGE_REQUEST_EVENT_TYPE` có thể có giá trị `merge_train` khi pipeline chạy trong merge train.

| Loại pipeline | Nội dung được kiểm tra | Khi phù hợp |
| --- | --- | --- |
| Detached | Source branch commit | Kiểm tra nhanh thay đổi do contributor tạo |
| Merged result | Merge commit tạm thời giữa source và target | Kiểm tra tương thích với target hiện tại |
| Merge train | Kết quả hợp nhất theo thứ tự các MR trong hàng đợi | Nhóm có nhiều MR đồng thời và cần giảm lỗi khi tích hợp |

## 5. Viết `rules` theo ngữ cảnh merge request

`rules` cho phép tạo job chỉ khi pipeline thỏa điều kiện. Với MR, hãy kết hợp `CI_PIPELINE_SOURCE` với biến mô tả target/source để điều khiển phạm vi kiểm tra.

Job chạy cho mọi MR:

```yaml
lint_merge_request:
  stage: test
  script:
    - ./ci/lint.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

Job chỉ chạy khi MR nhắm tới default branch:

```yaml
security_for_default_branch:
  stage: security
  script:
    - ./ci/security-scan.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_TARGET_BRANCH_NAME == $CI_DEFAULT_BRANCH'
```

Job chỉ chạy khi source branch có prefix `release/`:

```yaml
validate_release_source:
  stage: test
  script:
    - ./ci/validate-release-branch.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_SOURCE_BRANCH_NAME =~ /^release\//'
```

Tên branch có thể chứa dấu `/`, dấu gạch ngang hoặc ký tự khác. Hãy dùng biến chuyên biệt cho source/target branch và đặt biểu thức regex có chủ đích. Không nối tên branch trực tiếp vào lệnh shell nếu chưa đặt trong dấu nháy phù hợp.

## 6. Bật merge request pipeline và tránh pipeline trùng

Một project có thể tạo branch pipeline khi push và MR pipeline khi có merge request mở. Nếu cấu hình không rõ, cùng một commit có thể kích hoạt cả hai pipeline, làm tốn runner và gây nhầm lẫn khi xem trạng thái.

Ví dụ `workflow:rules` để ưu tiên MR pipeline và bỏ branch push pipeline khi branch đã có MR mở:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_COMMIT_BRANCH'
```

Quy tắc này cho phép MR pipeline; bỏ qua branch pipeline do push nếu branch đã có MR; và cho phép branch pipeline khi chưa có MR. Mẫu này không tạo tag pipeline. Nếu project cần pipeline cho tag release, hãy thêm điều kiện tag riêng và bảo đảm quality/security gate tương ứng vẫn chạy.

Để kích hoạt MR pipeline, cấu hình gốc `.gitlab-ci.yml` phải có ít nhất một job `rules` hoặc `workflow:rules` khớp với `CI_PIPELINE_SOURCE == "merge_request_event"`. Rule kích hoạt này phải được khai báo trực tiếp trong file `.gitlab-ci.yml` gốc, không chỉ nằm trong file được include. Các job còn lại vẫn có thể được tổ chức trong những file include riêng. Hãy xác nhận cấu hình đã hợp nhất bằng CI Lint/Pipeline Editor và thử tạo MR pipeline thực tế.

Không dùng `workflow:rules` để loại bỏ mọi nguồn pipeline ngoài push nếu tổ chức cần schedule, trigger, API, parent/child hoặc tag pipeline. Hãy liệt kê các nguồn pipeline được hỗ trợ và kiểm thử từng loại.

## 7. Sử dụng IID và project path để định danh MR

`CI_MERGE_REQUEST_IID` là số thứ tự MR trong project. Ví dụ, MR `42` ở project `team/api` có IID `42`. Một project khác cũng có thể có MR IID `42`, vì vậy IID chỉ duy nhất trong phạm vi project.

Khi cần định danh MR giữa nhiều project, kết hợp IID với project path hoặc dùng ID duy nhất:

```yaml
mr_metadata:
  stage: prepare
  script:
    - echo "MR: $CI_MERGE_REQUEST_TARGET_PROJECT_PATH!$CI_MERGE_REQUEST_IID"
    - echo "Source project: $CI_MERGE_REQUEST_SOURCE_PROJECT_PATH"
```

Ví dụ dùng IID đặt tên artifact:

```yaml
review_build:
  stage: build
  script:
    - ./ci/build-review.sh
  artifacts:
    name: "review-mr-$CI_MERGE_REQUEST_IID-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
    expire_in: 3 days
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

Không dùng tiêu đề MR làm khóa vì tiêu đề có thể thay đổi và có thể chứa ký tự không phù hợp với tên file. Nếu artifact cần phân biệt source fork, thêm project path đã chuẩn hóa hoặc ID thích hợp.

## 8. Source project và target project khi MR đến từ fork

Với MR từ fork, hai biến sau giúp xác định nơi chứa mã:

- `CI_MERGE_REQUEST_SOURCE_PROJECT_PATH`: project fork gửi thay đổi.
- `CI_MERGE_REQUEST_TARGET_PROJECT_PATH`: project nhận thay đổi.

Ví dụ:

```text
Source project: contributor/api-fork
Source branch: feature/new-endpoint
Target project: platform/api
Target branch: main
```

Không giả định source project luôn bằng target project. Điều này ảnh hưởng tới quyền truy cập repository, Git ref, artifact, runner và secrets.

Mã trong MR từ fork phải được xem là chưa tin cậy. Pipeline thông thường của fork không được mặc định nhận secrets của project đích. Tuy nhiên, nếu người có quyền chủ động chạy pipeline của fork trong ngữ cảnh project đích, mã fork có thể được thực thi với quyền và biến mà pipeline đó được cấp. Hãy kiểm tra rõ hành vi và cài đặt của GitLab instance trước khi cho phép.

Không cấp deployment token, cloud credential hoặc quyền truy cập mạng production cho job test chỉ vì MR đến từ một project nội bộ. Runner dành cho MR nên có quyền tối thiểu và được tách khỏi runner phát hành.

## 9. Git refs dành cho merge request

GitLab tạo ref đặc biệt để tham chiếu commit của MR. Biến `CI_MERGE_REQUEST_REF_PATH` cung cấp đường dẫn ref của MR, thường có dạng:

```text
refs/merge-requests/42/head
```

Ref này đại diện cho source commit của MR trong repository có ref đó. Có thể dùng ref để fetch commit khi cần thao tác Git nâng cao:

```yaml
inspect_mr_ref:
  stage: prepare
  variables:
    GIT_DEPTH: "0"
  script:
    - git fetch origin "$CI_MERGE_REQUEST_REF_PATH"
    - git show --no-patch --oneline FETCH_HEAD
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

`origin` phải trỏ tới repository mà runner có quyền đọc ref đó. Với MR từ fork, ref có thể nằm ở project khác; không giả định ref của source branch tồn tại trong repository target hoặc ngược lại. Nếu fetch thất bại, kiểm tra project remote và quyền truy cập thay vì thay ref bằng tên branch phỏng đoán.

Không nhầm MR ref với branch ref thông thường:

| Ref | Ý nghĩa |
| --- | --- |
| `refs/heads/main` | Branch `main` trong repository |
| `refs/heads/feature/payment-retry` | Source branch thông thường |
| `refs/merge-requests/42/head` | Ref dành cho source commit của MR IID 42 |
| `refs/merge-requests/42/merge` | Ref merge result tạm thời nếu merged results pipeline được tạo và ref này có sẵn |

Ref `/merge` không phải lúc nào cũng tồn tại. Nó phụ thuộc việc GitLab tạo merged results pipeline và trạng thái MR/target. Khi cần kiểm tra commit đang được job build, ưu tiên các predefined variables của pipeline hiện tại và kiểm tra ref có thực sự được fetch.

## 10. Chọn đúng SHA khi tính diff

Để xác định file thay đổi trong MR, cần phân biệt ba commit:

- **Source SHA:** commit tip của source branch.
- **Target SHA:** commit tip của target branch tại thời điểm pipeline được tạo.
- **Diff base SHA:** commit chung làm cơ sở so sánh source với target.

GitLab cung cấp `CI_MERGE_REQUEST_DIFF_BASE_SHA` cho MR pipeline. Trong merged results pipeline, `CI_MERGE_REQUEST_SOURCE_BRANCH_SHA` và `CI_MERGE_REQUEST_TARGET_BRANCH_SHA` có thể cung cấp SHA riêng của hai phía. Với detached MR pipeline, `CI_COMMIT_SHA` thường là source commit đang được kiểm tra.

Ví dụ ý tưởng tính file thay đổi:

```sh
SOURCE_SHA="${CI_MERGE_REQUEST_SOURCE_BRANCH_SHA:-$CI_COMMIT_SHA}"
BASE_SHA="$CI_MERGE_REQUEST_DIFF_BASE_SHA"

if [ -z "$BASE_SHA" ] || ! git cat-file -e "${BASE_SHA}^{commit}" 2>/dev/null; then
  echo "Diff base is not available in the local clone" >&2
  exit 1
fi

git diff --name-only "$BASE_SHA" "$SOURCE_SHA"
```

Script trên dùng source branch SHA khi GitLab cung cấp; nếu không, dùng commit hiện tại, phù hợp với detached MR pipeline. Nếu diff base không có trong clone, cần fetch thêm lịch sử/ref phù hợp trước khi so sánh. Không thay bằng `CI_COMMIT_BEFORE_SHA` vì biến này thường là toàn số 0 trong MR pipeline.

### Shallow clone có thể thiếu commit cần so sánh

Runner thường dùng shallow clone với `GIT_DEPTH` để giảm thời gian fetch. Nếu diff base hoặc target commit nằm ngoài độ sâu đã tải, lệnh `git diff`, `git merge-base` hoặc `git cat-file` có thể thất bại.

Khi cần lịch sử đầy đủ cho phân tích diff, có thể đặt:

```yaml
diff_check:
  variables:
    GIT_DEPTH: "0"
  script:
    - git log --oneline -20
    - ./ci/check-mr-diff.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

`GIT_DEPTH: "0"` yêu cầu clone không giới hạn độ sâu theo thiết lập shallow clone. Điều này tăng dữ liệu phải tải; chỉ bật cho job cần lịch sử đầy đủ. Một lựa chọn khác là fetch target branch hoặc SHA cần thiết, nhưng cần xác minh remote và quyền truy cập.

## 11. Dùng biến MR để kiểm tra thay đổi có mục tiêu

Một pipeline có thể chỉ chạy một số job khi MR nhắm tới branch cụ thể hoặc thay đổi một phần repository.

Ví dụ chỉ chạy integration test khi MR nhắm tới `main`:

```yaml
integration_tests:
  stage: test
  script:
    - ./ci/integration-tests.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_TARGET_BRANCH_NAME == "main"'
```

Ví dụ dùng `rules:changes` cho một vùng mã:

```yaml
api_tests:
  stage: test
  script:
    - ./ci/test-api.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - services/api/**/*
        - libs/contracts/**/*
```

Trong MR pipeline, `rules:changes` được đánh giá theo thay đổi của MR. Tuy nhiên, nếu job cũng được dùng trong pipeline không phải push/MR, cần xem xét `compare_to` hoặc điều kiện pipeline source phù hợp vì `changes` có thể được đánh giá khác theo nguồn pipeline.

Không dùng `rules:changes` để bỏ qua kiểm tra bắt buộc về bảo mật hoặc chất lượng nếu thay đổi ở file cấu hình, dependency hoặc script có thể ảnh hưởng toàn hệ thống. Hãy đưa các file nền tảng như `.gitlab-ci.yml`, lockfile và thư viện dùng chung vào danh sách theo dõi.

## 12. Biến MR và cache/artifact

Pipeline MR thường chạy trên nhiều branch và nhiều project, vì vậy key cache và tên artifact cần đủ rõ để tránh trộn dữ liệu.

Ví dụ cache dependency theo project, MR và lockfile:

```yaml
mr_tests:
  cache:
    key:
      prefix: "mr-$CI_MERGE_REQUEST_IID-node22"
      files:
        - package-lock.json
    paths:
      - .npm/
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

Ví dụ minh họa cách phân tách cache theo MR. Trong project nhiều fork, nếu cache storage được chia sẻ rộng, cần bổ sung ranh giới project/trust phù hợp và không cho cache từ mã không tin cậy ảnh hưởng job phát hành. Key chỉ là cơ chế định danh; không thay thế quyền truy cập và cô lập runner.

Artifact có thể dùng IID để reviewer tải đúng build của MR:

```yaml
review_package:
  script:
    - ./ci/package-review.sh
  artifacts:
    name: "mr-$CI_MERGE_REQUEST_IID-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
    expire_in: 3 days
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

Không đưa secrets vào cache hoặc artifact. Artifact từ MR chỉ nên được sử dụng trong ranh giới tin cậy phù hợp; job phát hành không nên mặc định tin artifact được tạo bởi pipeline từ fork hoặc mã chưa review.

## 13. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể có | Cách xử lý |
| --- | --- | --- |
| Job MR không chạy | `rules` không khớp `CI_PIPELINE_SOURCE` hoặc cấu hình gốc chưa kích hoạt MR pipeline | Kiểm tra workflow/job rules và CI Lint |
| Điều kiện target branch luôn sai | Dùng `CI_COMMIT_BRANCH` thay cho biến MR | Dùng `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` |
| Không có source SHA/target SHA | Job chạy detached MR pipeline hoặc biến chỉ có ở merged results | Dùng `CI_COMMIT_SHA` khi phù hợp và kiểm tra `CI_MERGE_REQUEST_EVENT_TYPE` |
| Diff báo không tìm thấy base commit | Shallow clone không chứa diff base | Tăng `GIT_DEPTH` hoặc fetch lịch sử/ref cần thiết |
| Fetch MR ref thất bại | Ref không có trong remote hiện tại hoặc runner thiếu quyền | Kiểm tra source/target project, remote và `CI_MERGE_REQUEST_REF_PATH` |
| MR từ fork không đọc được project source | Runner/project token không có quyền vào fork | Dùng quyền read phù hợp hoặc chạy trên source project theo chính sách |
| Pipeline chạy hai lần cho một push | Branch pipeline và MR pipeline cùng được tạo | Dùng `workflow:rules` để tránh pipeline trùng theo chính sách |
| Cache giữa MR bị dùng lẫn | Cache key quá chung hoặc chia sẻ qua trust boundary | Phân tách key/pool và kiểm tra protected cache policy |
| Job chạy khi không có MR | Rule chỉ kiểm tra tên branch, không kiểm tra pipeline source | Thêm điều kiện `CI_PIPELINE_SOURCE == "merge_request_event"` |

## 14. Quy trình kiểm tra biến và Git ref trong MR pipeline

Khi một job hoạt động sai trong MR pipeline, hãy kiểm tra theo thứ tự:

1. Xác nhận pipeline source bằng `CI_PIPELINE_SOURCE`.
2. Xác định loại MR pipeline qua `CI_MERGE_REQUEST_EVENT_TYPE`.
3. In các metadata không nhạy cảm: IID, source/target branch và source/target project path.
4. Kiểm tra `CI_COMMIT_SHA`, `CI_MERGE_REQUEST_DIFF_BASE_SHA` và các SHA source/target nếu có.
5. Kiểm tra ref được checkout và `CI_MERGE_REQUEST_REF_PATH`.
6. Xác minh shallow clone có đủ commit để diff/merge-base.
7. Xem merged YAML và rules để xác nhận job được tạo trong đúng pipeline.
8. Kiểm tra runner, quyền đọc project fork và chính sách secrets.

Chỉ in metadata không nhạy cảm trong log. Không dùng `env` hoặc `printenv` để dump toàn bộ biến môi trường vì job có thể nhận token và credential.

## Checklist hoàn thành

- [ ] Nhận diện MR pipeline bằng `CI_PIPELINE_SOURCE=merge_request_event`.
- [ ] Phân biệt source branch/project với target branch/project.
- [ ] Biết `CI_MERGE_REQUEST_IID` khác `CI_MERGE_REQUEST_ID`.
- [ ] Phân biệt detached, merged result và merge train pipeline.
- [ ] Không dùng `CI_COMMIT_BRANCH` để xác định target branch trong MR pipeline.
- [ ] Biết khi nào source/target branch SHA có thể không được cung cấp.
- [ ] Dùng `CI_MERGE_REQUEST_REF_PATH` đúng repository và quyền truy cập.
- [ ] Hiểu tác động của shallow clone tới diff base và Git history.
- [ ] Viết `rules` theo pipeline source và MR metadata.
- [ ] Phân tách cache, artifact và secrets theo project/trust boundary.

Khi chọn đúng biến và Git ref theo loại merge request pipeline, bạn có thể kiểm tra chính xác phần thay đổi được đề xuất, xử lý an toàn MR từ fork và xây dựng các job chỉ chạy trong đúng ngữ cảnh cần thiết.
