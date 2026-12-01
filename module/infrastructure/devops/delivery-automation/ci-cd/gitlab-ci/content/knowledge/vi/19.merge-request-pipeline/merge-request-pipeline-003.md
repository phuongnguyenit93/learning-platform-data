# Phân biệt kiểm tra nhánh nguồn với kiểm tra kết quả hợp nhất

Bài học này thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Module hướng dẫn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Khi một merge request (MR) được tạo, nhóm cần biết thay đổi trong nhánh nguồn có hoạt động đúng hay không và khi kết hợp với nhánh đích thì toàn bộ mã có còn tương thích hay không. Hai câu hỏi này không giống nhau. Pipeline kiểm tra nhánh nguồn chạy trên commit của nhánh đề xuất; pipeline kiểm tra kết quả hợp nhất chạy trên một commit hợp nhất tạm thời giữa nhánh nguồn và nhánh đích. Nếu chỉ kiểm tra nhánh nguồn, lỗi do thay đổi ở nhánh đích hoặc xung đột tích hợp có thể chưa được phát hiện.

Sau bài học, người học có thể phân biệt detached merge request pipeline với merged results pipeline, chọn loại kiểm tra phù hợp, nhận diện loại pipeline qua predefined variables, tổ chức job theo mục tiêu, kiểm soát artifact đúng commit và hiểu khi nào cần merge train.

## 1. Hai câu hỏi kiểm thử khác nhau

Giả sử nhánh nguồn `feature/payment` được tạo từ `main` vài ngày trước. Trong thời gian đó, `main` tiếp tục nhận thay đổi ở API, database schema hoặc thư viện dùng chung. Một unit test chạy trên `feature/payment` có thể pass vì nó chỉ thấy mã của nhánh nguồn tại thời điểm pipeline chạy. Nhưng khi merge vào `main`, hai tập thay đổi có thể không tương thích.

Có hai câu hỏi cần kiểm tra:

1. **Nhánh nguồn có đúng không?** Kiểm tra code mà tác giả MR vừa commit: lint, unit test, phân tích tĩnh và các kiểm tra không cần nội dung mới nhất của nhánh đích.
2. **Kết quả hợp nhất có đúng không?** Kiểm tra trạng thái mã dự kiến sau khi kết hợp nhánh nguồn với nhánh đích: compile, integration test, contract test hoặc E2E test có thể phát hiện lỗi tương tác giữa hai phía.

| Góc nhìn | Kiểm tra nhánh nguồn | Kiểm tra kết quả hợp nhất |
| --- | --- | --- |
| Mã được kiểm tra | Commit của nhánh nguồn | Commit hợp nhất tạm thời giữa source và target |
| Câu hỏi chính | Thay đổi của tác giả có hoạt động riêng lẻ? | Thay đổi có hoạt động khi tích hợp với target hiện tại? |
| Điểm mạnh | Phản hồi trực tiếp về phần code vừa sửa; dễ truy vết commit nguồn | Phát hiện lỗi tương thích, xung đột và thay đổi tương tác với target |
| Giới hạn | Không kiểm tra đầy đủ thay đổi mới trên target | Kết quả phụ thuộc target tại thời điểm tạo merge commit; có thêm chi phí tạo môi trường tích hợp |
| Kiểm tra phù hợp | Lint, unit test, static analysis, kiểm tra format | Build tích hợp, integration, contract và E2E test |

Hai loại kiểm tra bổ sung cho nhau. Một pipeline merged result vẫn cần unit test; một detached MR pipeline vẫn hữu ích để phản hồi nhanh về thay đổi của tác giả.

## 2. Detached merge request pipeline: kiểm tra nhánh nguồn

Khi MR pipeline chạy ở dạng detached, GitLab chạy pipeline trên commit của nhánh nguồn. Pipeline được tạo trong ngữ cảnh merge request (`CI_PIPELINE_SOURCE=merge_request_event`), nhưng mã được kiểm tra là nội dung nhánh nguồn, không phải một commit đã kết hợp với target.

Ví dụ:

```text
main:             A---B---C---D
                       \
feature/payment:        E---F

Detached MR pipeline kiểm tra F (nhánh nguồn).
```

Nếu `main` có commit `D` sau khi nhánh feature tách ra, detached pipeline không tự động kiểm tra tương tác với `D`. Nó vẫn xác nhận trạng thái nhánh nguồn `F` theo pipeline được tạo cho MR.

### Khi nào dùng kiểm tra nhánh nguồn?

- Lint, format và static analysis trên phần thay đổi.
- Unit test chạy nhanh, ít phụ thuộc môi trường.
- Kiểm tra kiểu dữ liệu, quy ước commit, cấu trúc file và chính sách repository.
- Feedback sớm cho tác giả ngay khi push commit mới lên source branch.

Các job này thường có thể chạy trên runner phổ thông và không cần quyền truy cập môi trường production. Không cấp secrets nhạy cảm cho pipeline từ fork hoặc mã chưa được tin cậy chỉ vì job cần tải dependency.

## 3. Merged results pipeline: kiểm tra commit hợp nhất tạm thời

Merged results pipeline dùng một merge commit tạm thời mà GitLab tạo từ nhánh nguồn và nhánh đích của MR. Pipeline chạy trên kết quả hợp nhất này để kiểm tra trạng thái mã dự kiến nếu MR được merge tại thời điểm đó.

```text
main:                     A---B---C---D
                              \       \
feature/payment:               E---F---M*
                                      ^
                        temporary merge commit

Merged results pipeline kiểm tra M* (F kết hợp với D).
```

`M*` là commit hợp nhất tạm thời do GitLab tạo cho pipeline. Nó không có nghĩa MR đã được merge vào branch đích. Khi target branch thay đổi, kết quả hợp nhất dự kiến cũng thay đổi; pipeline cần được tạo lại để xác nhận trạng thái mới.

### Khi nào dùng merged results?

- Build toàn bộ ứng dụng với phiên bản dependency và API mới nhất của target.
- Integration test khi source và target cùng thay đổi schema hoặc contract.
- Kiểm tra tương thích giữa các module dùng chung.
- E2E test trên ứng dụng được build từ trạng thái hợp nhất dự kiến.
- Quality gate bắt buộc trước khi cho phép merge.

Merged results pipeline cần được bật trong cài đặt project và cấu hình MR pipeline phù hợp. Khả năng sử dụng còn phụ thuộc GitLab edition/version và điều kiện pipeline của project. Nếu không thấy pipeline dạng merged result, hãy kiểm tra project setting, `.gitlab-ci.yml` và trạng thái mergeability của MR.

## 4. Nhận diện loại pipeline trong `.gitlab-ci.yml`

Các loại MR pipeline đều có `CI_PIPELINE_SOURCE=merge_request_event`. Có thể dùng `CI_MERGE_REQUEST_EVENT_TYPE` để phân biệt loại sự kiện trong các phiên bản GitLab hỗ trợ biến này:

| Giá trị `CI_MERGE_REQUEST_EVENT_TYPE` | Ý nghĩa |
| --- | --- |
| `detached` | Detached merge request pipeline kiểm tra nhánh nguồn |
| `merged_result` | Merged results pipeline kiểm tra commit hợp nhất tạm thời |
| `merge_train` | Pipeline chạy cho merge train, kiểm tra trạng thái hợp nhất theo hàng đợi |

Ví dụ tạo job riêng cho từng mục tiêu:

```yaml
stages:
  - source-check
  - integration-check

source-branch-checks:
  stage: source-check
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_EVENT_TYPE == "detached"'
  script:
    - ./scripts/lint.sh
    - ./scripts/test-unit.sh

merged-result-checks:
  stage: integration-check
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_EVENT_TYPE == "merged_result"'
  script:
    - ./scripts/build.sh
    - ./scripts/test-integration.sh
```

Job đầu chỉ được thêm vào detached MR pipeline; job thứ hai chỉ được thêm vào merged results pipeline. Trong project thực tế, hãy bảo đảm các job bắt buộc có mặt ở đúng pipeline type và không vô tình bị loại bởi `workflow:rules`.

### Các predefined variables hữu ích

| Biến | Ý nghĩa và cách dùng |
| --- | --- |
| `CI_PIPELINE_SOURCE` | Nguồn tạo pipeline; MR pipeline có giá trị `merge_request_event` |
| `CI_MERGE_REQUEST_EVENT_TYPE` | Loại MR pipeline như `detached`, `merged_result` hoặc `merge_train` |
| `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` | Tên nhánh nguồn của MR |
| `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` | Tên nhánh đích của MR |
| `CI_MERGE_REQUEST_IID` | IID của merge request trong project |
| `CI_MERGE_REQUEST_DIFF_BASE_SHA` | Commit base dùng để xác định diff của MR |
| `CI_MERGE_REQUEST_SOURCE_BRANCH_SHA` | SHA của source branch trong các ngữ cảnh hỗ trợ; có thể rỗng trong detached MR pipeline |
| `CI_MERGE_REQUEST_TARGET_BRANCH_SHA` | SHA của target branch trong các ngữ cảnh hỗ trợ; có thể rỗng trong detached MR pipeline |
| `CI_COMMIT_SHA` | Commit mà pipeline hiện tại đang chạy; với merged result, đây là merge commit tạm thời |

Không giả định mọi biến MR đều có giá trị trong mọi loại pipeline. Đặc biệt, source/target branch SHA có thể chỉ được cung cấp trong merged results pipeline theo phiên bản GitLab. Khi cần truy vết, ghi lại những metadata không nhạy cảm đang có và kiểm tra loại pipeline trước khi sử dụng.

Job chẩn đoán có thể in thông tin an toàn:

```yaml
show-mr-context:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Pipeline source: $CI_PIPELINE_SOURCE"
    - echo "MR event type: $CI_MERGE_REQUEST_EVENT_TYPE"
    - echo "Source branch: $CI_MERGE_REQUEST_SOURCE_BRANCH_NAME"
    - echo "Target branch: $CI_MERGE_REQUEST_TARGET_BRANCH_NAME"
    - echo "Commit under test: $CI_COMMIT_SHA"
    - echo "Source SHA: ${CI_MERGE_REQUEST_SOURCE_BRANCH_SHA:-not-provided}"
    - echo "Target SHA: ${CI_MERGE_REQUEST_TARGET_BRANCH_SHA:-not-provided}"
```

Không in toàn bộ environment bằng `env` hoặc `printenv`; job có thể nhận CI/CD variables chứa secrets.

## 5. Bật và cấu hình merged results pipeline

Để GitLab tạo merged results pipeline, project cần bật tính năng tương ứng trong phần cài đặt merge request/pipelines theo phiên bản GitLab đang dùng. `.gitlab-ci.yml` cũng phải cho phép MR pipeline được tạo, thường bằng `workflow:rules` hoặc job `rules` có điều kiện `CI_PIPELINE_SOURCE == "merge_request_event"`.

Ví dụ cấu hình workflow cho phép MR pipeline và branch pipeline khi chưa có MR mở:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_COMMIT_BRANCH'
```

Quy tắc đầu cho phép pipeline trong ngữ cảnh MR. Quy tắc thứ hai chặn branch push pipeline khi branch đã có MR mở, giúp tránh chạy hai pipeline trùng lặp cho cùng lần push. Quy tắc cuối vẫn cho phép branch pipeline khi chưa có MR. Điều chỉnh thứ tự và điều kiện theo chính sách project; nếu project cần cả branch pipeline và MR pipeline, hãy thiết kế rõ mục đích của từng loại.

### Merge conflict

Nếu GitLab không thể tạo kết quả hợp nhất vì xung đột không giải quyết được, merged results pipeline không thể kiểm tra một merge commit hợp lệ. Tác giả cần cập nhật source branch với target và giải quyết conflict. Detached MR pipeline vẫn có thể kiểm tra riêng phần source, nhưng không chứng minh rằng MR có thể merge hoặc kết quả tích hợp sẽ pass.

Không coi trạng thái unit test pass trên source branch là bằng chứng rằng merge result đã được kiểm thử. Cần kiểm tra trạng thái pipeline phù hợp với chính sách merge của project.

## 6. Vì sao kết quả kiểm tra nhánh nguồn có thể khác kết quả hợp nhất?

Một số tình huống điển hình:

### Target branch đã thay đổi API

Nhánh nguồn gọi hàm `calculateTotal()` theo chữ ký cũ. Unit test trên source branch vẫn pass vì source chứa implementation cũ. Trong khi đó, target branch đã đổi tham số hoặc kiểu trả về. Merged result pipeline sẽ build/test với cả hai thay đổi và có thể phát hiện compile error hoặc integration failure.

### Hai phía cùng sửa một cấu hình

Source thay đổi dependency version, target cũng cập nhật plugin hoặc runtime. Từng nhánh có thể build riêng, nhưng kết quả kết hợp gây xung đột cấu hình hoặc không tương thích plugin. Merged result kiểm tra trạng thái kết hợp.

### Thay đổi schema và consumer

Source thêm một trường mới vào ứng dụng, target thay đổi migration hoặc schema. Integration test trên merged result có thể phát hiện consumer đọc sai dữ liệu hoặc migration không tương thích.

### Test chỉ có trong một phía

Source branch có test mới, target branch có test hoặc code mới khác. Detached pipeline chỉ thấy source; merged result bao gồm cả hai. Vì vậy, merged result là nơi phù hợp để xác minh quality gate trước merge.

## 7. Artifact phải thuộc đúng trạng thái mã đang kiểm tra

Detached pipeline và merged results pipeline là hai pipeline khác nhau, có commit đang chạy và job ID khác nhau. Nếu job downstream cần binary của merged result, hãy lấy artifact từ build job trong chính merged results pipeline đó. Không lấy artifact của branch pipeline trước đó chỉ vì tên file hoặc branch giống nhau.

Ví dụ:

```yaml
stages:
  - build
  - verify

build-merge-result:
  stage: build
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_EVENT_TYPE == "merged_result"'
  script:
    - ./scripts/build.sh
    - printf '%s\n' "$CI_COMMIT_SHA" > dist/BUILD_COMMIT.txt
  artifacts:
    paths:
      - dist/
    expire_in: 2 days

verify-merge-result:
  stage: verify
  needs:
    - job: build-merge-result
      artifacts: true
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_EVENT_TYPE == "merged_result"'
  script:
    - test -f dist/BUILD_COMMIT.txt
    - test "$(cat dist/BUILD_COMMIT.txt)" = "$CI_COMMIT_SHA"
    - ./scripts/test-integration.sh dist/
```

`CI_COMMIT_SHA` trong merged results pipeline đại diện cho commit hợp nhất đang được kiểm tra. File metadata giúp job verify xác nhận artifact được build từ cùng commit đó. Nếu dùng artifact từ pipeline khác, cần đối chiếu pipeline ID, commit nguồn và loại pipeline một cách tường minh.

Artifact của detached pipeline có thể hữu ích cho review source, nhưng không được dùng thay cho artifact của merged result khi mục tiêu là phát hành trạng thái đã tích hợp. Khi deploy sau merge, nên build hoặc promote package theo commit thực tế trên target branch và ghi metadata truy vết.

## 8. Tổ chức quality gate theo hai loại pipeline

Một thiết kế cân bằng thường dùng source checks để phản hồi nhanh và merged result checks để xác minh tích hợp. Ví dụ:

| Nhóm job | Detached source pipeline | Merged results pipeline |
| --- | --- | --- |
| Lint/format | Có | Có thể bỏ qua nếu không cần chạy lặp lại |
| Unit tests | Có, ưu tiên nhanh | Có thể chạy lại nếu kết quả phụ thuộc tổ hợp code hoặc cần quality gate hoàn chỉnh |
| Build | Có thể chạy compile nhanh | Nên build trạng thái hợp nhất trước kiểm thử tích hợp |
| Integration tests | Chỉ khi có lợi ích kiểm tra source độc lập | Nên chạy khi cần xác nhận tương thích với target |
| E2E tests | Thường không cần cho mọi source push | Có thể chạy trên review environment từ merged result nếu chi phí cho phép |
| Publish release | Không publish sản phẩm ổn định từ source branch chưa merge | Thường chờ merge vào protected branch/tag và quality gate phát hành |

Không cần nhân đôi mọi job nếu chi phí lớn. Có thể dùng source pipeline cho feedback nhanh và merged result pipeline cho các kiểm tra tích hợp bắt buộc. Điều quan trọng là rule và trạng thái required checks phải phản ánh đúng mục tiêu; không để MR được merge chỉ vì một loại pipeline không chạy job kiểm tra kết quả hợp nhất.

### Ví dụ quality gate kết hợp

```yaml
stages:
  - fast-check
  - integration

mr-source-fast-check:
  stage: fast-check
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_EVENT_TYPE == "detached"'
  script:
    - ./scripts/lint.sh
    - ./scripts/test-unit.sh

mr-merged-integration:
  stage: integration
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_EVENT_TYPE == "merged_result"'
  script:
    - ./scripts/build.sh
    - ./scripts/test-integration.sh
    - ./scripts/test-contract.sh
```

Nếu project dùng merged results làm điều kiện bắt buộc, hãy cấu hình merge checks/approval sao cho MR không thể merge khi merged result pipeline chưa pass hoặc không tồn tại theo yêu cầu. Job bị loại bởi `rules` không thể làm quality gate nếu project không yêu cầu pipeline type đó.

## 9. Merge trains: kiểm tra theo thứ tự hợp nhất dự kiến

Merged results pipeline kiểm tra source branch với target branch tại thời điểm tạo merge result. Nhưng trong một nhóm có nhiều MR cùng chờ merge, target branch có thể thay đổi khi MR khác được merge trước. Một MR pass với target hiện tại vẫn có thể xung đột hoặc thất bại khi kết hợp với các MR đang đứng trước trong hàng đợi.

Merge trains giải quyết bài toán này bằng cách xếp các MR vào hàng đợi và tạo pipeline trên kết quả hợp nhất dự kiến theo thứ tự. Một merge train pipeline có thể bao gồm thay đổi của MR đang xét cùng các MR đứng trước nó trong train. Nếu một MR trước đó thất bại hoặc bị loại khỏi hàng đợi, GitLab có thể tạo lại trạng thái hợp nhất cho các MR phía sau.

```mermaid
flowchart TD
    A[Target branch main] --> B[MR A]
    B --> C[Merge train pipeline A]
    C --> D[MR B kết hợp sau MR A]
    D --> E[Merge train pipeline B]
    E --> F[MR C kết hợp sau A và B]
    F --> G[Merge train pipeline C]
    G --> H{Pipeline pass?}
    H -- Có --> I[Cho phép merge theo thứ tự]
    H -- Không --> J[Loại hoặc cập nhật MR thất bại và tính lại train]
```

Merge trains phù hợp với repository có nhiều MR đồng thời và cần bảo đảm chuỗi hợp nhất vẫn pass. Chúng cần được bật và cấu hình trong project; đồng thời pipeline phải hỗ trợ merge train event. Không phải project nào cũng cần merge train: với nhóm nhỏ, merged results pipeline có thể đã đủ.

## 10. Bảo mật khi chạy MR pipeline

MR pipeline thường chạy mã do người đề xuất thay đổi, bao gồm cả `.gitlab-ci.yml` và script. Với MR từ fork, mã có thể đến từ bên ngoài project. Vì vậy:

- Không cấp secrets production cho detached hoặc merged result pipeline từ mã chưa được tin cậy.
- Hạn chế runner privileged, Docker socket và quyền truy cập mạng nội bộ trong MR pipeline.
- Tách runner cho untrusted MR khỏi runner triển khai hoặc runner có quyền truy cập production.
- Bảo vệ variables và environment; hiểu rõ điều kiện protected ref và tùy chọn cung cấp protected variables cho MR.
- Không cho MR pipeline publish package ổn định hoặc ghi cache dùng chung với protected pipeline.
- Kiểm tra các thay đổi trong `.gitlab-ci.yml`, include và script được job gọi như một phần của review.

Merged results pipeline không tự động làm mã nguồn trở nên đáng tin cậy. Nó chỉ thay đổi nội dung commit được kiểm tra. Quyền runner và secrets vẫn cần được giới hạn theo nguồn MR, ref và chính sách project.

## 11. Chẩn đoán khi pipeline không đúng loại hoặc kiểm tra sai nội dung

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| MR chỉ có detached pipeline | Merged results chưa bật, project chưa đủ điều kiện hoặc cấu hình workflow/job rules không cho phép | Kiểm tra project setting, MR mergeability và `CI_PIPELINE_SOURCE`/event type |
| Không có MR pipeline | `.gitlab-ci.yml` không có rule phù hợp với `merge_request_event` hoặc workflow chặn pipeline | Thêm rule đúng và kiểm tra workflow theo thứ tự |
| Job merged result không xuất hiện | Job rule chỉ cho `detached`, hoặc biến event type không khớp | Kiểm tra `CI_MERGE_REQUEST_EVENT_TYPE` trong pipeline |
| Merged result không được tạo | MR có conflict hoặc trạng thái target/source không thể hợp nhất | Cập nhật source branch và giải quyết conflict |
| Source test pass nhưng merged result fail | Thay đổi target gây lỗi tương thích hoặc xung đột tích hợp | Đọc log build/integration trên merge commit và sửa tương tác hai phía |
| Artifact không khớp commit đang kiểm tra | Consumer tải artifact từ detached pipeline hoặc pipeline/ref khác | Dùng `needs` trong cùng merged result pipeline và kiểm tra metadata SHA |
| Pipeline merged result cũ vẫn pass nhưng target đã đổi | Target branch cập nhật sau lần tạo merge commit | Chạy lại/đợi merged result pipeline mới và kiểm tra trạng thái mới nhất |
| Pipeline bị trùng lặp | Workflow cho phép cả push và MR pipeline cùng chạy | Thiết kế `workflow:rules` để xác định pipeline nào cần chạy |
| Merge train pipeline không xuất hiện | Merge trains chưa bật, MR không ở train hoặc rules không cho event type `merge_train` | Kiểm tra cài đặt train và rule của job |

Quy trình kiểm tra:

1. Mở pipeline gắn với MR và xác định source, event type, commit SHA.
2. Xem source/target branch và thời điểm target cập nhật gần nhất.
3. Xác nhận project có bật merged results hoặc merge trains nếu kỳ vọng loại pipeline đó.
4. Kiểm tra `workflow:rules` và job `rules` có loại pipeline phù hợp.
5. Xác minh artifact được tạo và tải trong đúng pipeline, không lấy nhầm source pipeline.
6. Nếu target thay đổi hoặc MR có conflict, cập nhật source và đợi pipeline mới.
7. Đảm bảo merge checks yêu cầu đúng quality gate trước khi merge.

## 12. Checklist thiết kế kiểm tra merge request

- Xác định job nào kiểm tra riêng code nhánh nguồn và job nào kiểm tra trạng thái hợp nhất.
- Dùng `CI_PIPELINE_SOURCE=merge_request_event` để nhận diện MR pipeline.
- Dùng `CI_MERGE_REQUEST_EVENT_TYPE` khi cần tách `detached`, `merged_result` và `merge_train`.
- Chạy lint/unit sớm trên source branch để phản hồi nhanh.
- Chạy build/integration/contract hoặc E2E trên merged result khi cần xác nhận tương thích với target.
- Không coi detached pipeline pass là bằng chứng kết quả hợp nhất đã pass.
- Dùng artifact của đúng pipeline/commit đang kiểm tra; ghi metadata SHA và pipeline ID.
- Xử lý merge conflict và target branch drift bằng pipeline mới.
- Cấu hình merge checks để yêu cầu quality gate phù hợp.
- Giới hạn secrets, runner và quyền publish cho MR pipeline, đặc biệt với fork.
- Cân nhắc merge trains khi nhiều MR được hợp nhất đồng thời.

Kiểm tra nhánh nguồn xác nhận thay đổi của tác giả hoạt động đúng trong trạng thái riêng của nhánh đó. Kiểm tra kết quả hợp nhất xác nhận thay đổi ấy tương thích với nhánh đích tại thời điểm tích hợp dự kiến. Khi pipeline phân biệt rõ hai mục tiêu, dùng đúng artifact và áp dụng quality gate phù hợp, nhóm có thể phát hiện lỗi sớm mà vẫn bảo vệ được chất lượng của nhánh chính.
