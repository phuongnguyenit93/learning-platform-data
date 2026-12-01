# Merged results pipeline và merge train khi tính năng sẵn có

Trong GitLab CI/CD, merge request pipeline thông thường kiểm thử nội dung của nhánh nguồn. Nó chưa kiểm tra đầy đủ kết quả khi nhánh nguồn được hợp nhất với nhánh đích. Khi nhánh đích tiếp tục thay đổi hoặc nhiều merge request được đưa vào cùng lúc, hai thay đổi có thể đều vượt qua kiểm thử riêng nhưng vẫn gây lỗi khi kết hợp.

GitLab cung cấp **merged results pipeline** để kiểm thử một commit hợp nhất tạm thời giữa nhánh nguồn và nhánh đích. Với những dự án có nhiều merge request cùng chờ, **merge train** xếp các thay đổi thành hàng đợi và kiểm thử từng merge request cùng toàn bộ thay đổi đứng trước nó. Hai cơ chế giúp phát hiện lỗi tích hợp trước khi thay đổi đi vào nhánh đích.

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline bằng `.gitlab-ci.yml`, từ job, stage và rule đến kiểm thử, đóng gói và triển khai. Bài này giải thích cách hai loại pipeline hoạt động, điều kiện để bật, cách nhận diện bằng CI/CD variables, cách tổ chức job và cách xử lý khi pipeline trong merge train thất bại.

## 1. Merge request pipeline kiểm thử điều gì?

Merge request pipeline là pipeline chạy cho một merge request khi merge request được tạo, khi có commit mới trên nhánh nguồn hoặc khi người dùng chọn chạy lại pipeline từ merge request.

Theo mặc định, merge request pipeline chạy trên nội dung của **nhánh nguồn**. Nó không tự đưa nội dung mới nhất của nhánh đích vào lần kiểm thử đó.

Ví dụ:

- Nhánh đích `main` đang có commit `T`.
- Nhánh nguồn `feature/cart` có commit `S`.
- Merge request yêu cầu hợp nhất `feature/cart` vào `main`.

Merge request pipeline thông thường kiểm thử `S`. Nếu `main` có thêm commit `T2` sau khi nhánh nguồn được tạo, pipeline trên nhánh nguồn không tự kiểm tra tương tác giữa `S` và `T2`.

Điều này vẫn hữu ích để kiểm tra thay đổi của người gửi merge request, nhưng chưa đủ để xác nhận kết quả sau khi hợp nhất. Đây là khoảng trống mà merged results pipeline và merge train giải quyết.

## 2. Merged results pipeline tạo commit hợp nhất tạm thời

Merged results pipeline là một loại merge request pipeline chạy trên **temporary merge commit** (commit hợp nhất tạm thời). GitLab tạo commit này bằng cách kết hợp nội dung nhánh nguồn và nhánh đích tại thời điểm chuẩn bị pipeline.

Commit tạm thời:

- Bao gồm thay đổi từ cả nhánh nguồn và nhánh đích.
- Không được ghi vào nhánh nguồn hoặc nhánh đích.
- Không phải commit mà người gửi merge request đã push.
- Có thể xem trong phần chi tiết pipeline để biết chính xác nội dung đã được kiểm thử.

Ví dụ:

~~~text
main:                 T1 --- T2
                              \
feature/cart:                  S1 --- S2

Merged result:                 M
                                = merge(T2, S2)
~~~

GitLab tạo `M` để pipeline kiểm tra ứng dụng sau khi kết hợp `main` và `feature/cart`. Nếu kiểm thử thất bại do hai nhánh không tương thích, nhóm phát hiện vấn đề trước khi merge request được hợp nhất.

Merged results pipeline đặc biệt hữu ích khi:

- Nhánh đích thay đổi thường xuyên trong lúc merge request đang được review.
- Các thay đổi ở những thư mục khác nhau có thể ảnh hưởng lẫn nhau.
- Cần kiểm tra tích hợp trên đúng nội dung dự kiến đi vào nhánh đích.
- Nhóm muốn giảm lỗi phát sinh ngay sau khi merge.

### Khi GitLab không tạo được commit hợp nhất

Nếu thay đổi trên nhánh nguồn xung đột với nhánh đích, GitLab không thể tạo temporary merge commit. Trong trường hợp đó, merged results pipeline không thể chạy; GitLab chạy merge request pipeline thông thường thay thế.

Vì vậy, nhãn pipeline và commit thực tế cần được kiểm tra trước khi kết luận rằng lần kiểm thử đã bao gồm nhánh đích. Khi có xung đột, hãy cập nhật nhánh nguồn, giải quyết conflict và chạy pipeline mới.

## 3. Merge train kiểm thử các merge request theo hàng đợi

Merged results pipeline kiểm thử một merge request cùng nhánh đích. Tuy nhiên, nó không tính đến những merge request khác đang được hợp nhất gần như cùng lúc.

Ví dụ, nhánh `main` đang ở commit `T`, hai merge request A và B đều được tạo từ trạng thái đó:

- Pipeline của A kiểm thử `T + A` và thành công.
- Pipeline của B kiểm thử `T + B` và cũng thành công.
- Khi A và B cùng được merge, kết quả thực tế là `T + A + B`.

Mặc dù hai pipeline riêng đều thành công, kết quả `T + A + B` vẫn có thể lỗi vì A và B thay đổi cùng một API, schema hoặc cấu hình. Merged results pipeline đơn lẻ không phát hiện được mọi xung đột tích hợp kiểu này.

**Merge train** giải quyết vấn đề bằng cách xếp các merge request vào một hàng đợi. Mỗi merge request được kiểm thử cùng nhánh đích và tất cả merge request đứng trước nó trong hàng đợi.

Giả sử thứ tự trong train là A, B, C:

~~~text
Pipeline A:  main + A
Pipeline B:  main + A + B
Pipeline C:  main + A + B + C
~~~

Các pipeline có thể chạy song song, nhưng việc merge vào nhánh đích vẫn theo thứ tự hàng đợi. Một merge request chỉ được merge khi pipeline của nó thành công và tất cả merge request đứng trước nó đã được merge.

### Sơ đồ luồng merge train

~~~mermaid
flowchart TD
  T["Nhánh đích main"]
  A["Pipeline A: main + A"]
  B["Pipeline B: main + A + B"]
  C["Pipeline C: main + A + B + C"]
  M1["Merge A"]
  M2["Merge B"]
  M3["Merge C"]
  T --> A
  T --> B
  T --> C
  A --> M1
  B --> M2
  C --> M3
  M1 --> M2
  M2 --> M3
~~~

Merge train phù hợp với dự án có tần suất merge cao, nhiều merge request thường sẵn sàng cùng lúc hoặc yêu cầu giữ nhánh mặc định luôn ở trạng thái kiểm thử thành công.

## 4. So sánh ba loại pipeline

| Đặc điểm | Merge request pipeline | Merged results pipeline | Merge train pipeline |
| --- | --- | --- | --- |
| Nội dung được kiểm thử | Nhánh nguồn | Nhánh nguồn kết hợp nhánh đích | Nhánh đích kết hợp merge request hiện tại và các merge request đứng trước trong train |
| Commit chạy pipeline | Commit trên nhánh nguồn | Temporary merge commit | Temporary merge commit theo trạng thái hàng đợi |
| Kiểm tra tích hợp với nhánh đích | Không | Có | Có |
| Kiểm tra tương tác với merge request khác trong hàng đợi | Không | Không | Có |
| Chạy theo hàng đợi | Không | Không | Có |
| Phụ thuộc vào tính năng nâng cao | Không | Có | Có |
| Nhãn event type | `detached` | `merged_result` | `merge_train` |

Có thể nhớ sự khác biệt như sau:

- Merge request pipeline kiểm tra thay đổi của nhánh nguồn.
- Merged results pipeline kiểm tra thay đổi của nhánh nguồn khi ghép với nhánh đích.
- Merge train pipeline kiểm tra thay đổi khi ghép với nhánh đích và các thay đổi đã xếp trước trong train.

Merged results pipeline và merge train đều là loại merge request pipeline. Chúng sử dụng cơ chế tạo commit tạm thời, vì vậy script không nên mặc định `CI_COMMIT_SHA` luôn là commit cuối cùng trên nhánh nguồn.

## 5. Điều kiện sẵn có và quyền bật tính năng

Theo tài liệu GitLab hiện hành:

| Tính năng | Tier | Nền tảng |
| --- | --- | --- |
| Merge request pipelines | Free, Premium, Ultimate | GitLab.com, GitLab Self-Managed, GitLab Dedicated |
| Merged results pipelines | Premium, Ultimate | GitLab.com, GitLab Self-Managed, GitLab Dedicated |
| Merge trains | Premium, Ultimate | GitLab.com, GitLab Self-Managed, GitLab Dedicated |

Với GitLab Self-Managed, quản trị viên cần bảo đảm phiên bản cài đặt và license hỗ trợ tính năng. Tên menu hoặc một số tùy chọn có thể thay đổi theo phiên bản.

Để bật merged results pipeline, người thực hiện cần quyền Maintainer hoặc Owner. Repository phải được lưu trữ trên GitLab và file `.gitlab-ci.yml` phải được cấu hình để chạy merge request pipeline.

Để bật merge train, cần thêm các điều kiện:

- Dự án đã bật merged results pipelines.
- Pipeline đã được cấu hình cho merge request.
- Người bật có quyền Maintainer.
- Repository là GitLab repository, không phải external repository.

Nếu dự án không có tier hoặc phiên bản hỗ trợ, vẫn có thể dùng merge request pipeline thông thường để kiểm tra nhánh nguồn. Không giả định rằng chỉ thêm keyword YAML là có thể bật hai tính năng nâng cao này.

## 6. Cấu hình merge request pipeline trong .gitlab-ci.yml

GitLab yêu cầu cấu hình pipeline nhận diện sự kiện merge request bằng điều kiện `CI_PIPELINE_SOURCE == "merge_request_event"`.

Có thể đặt điều kiện trong `workflow:rules` để kiểm soát việc tạo pipeline, hoặc trong `rules` của từng job.

Một điểm quan trọng: điều kiện bật merge request pipeline phải được khai báo trực tiếp trong file `.gitlab-ci.yml` ở root của project. Chỉ khai báo rule trong file được nạp bằng `include` hoặc component không đáp ứng yêu cầu này.

Ví dụ cấu hình `workflow:rules`:

~~~yaml
workflow:
  rules:
    # Cho phép pipeline dành riêng cho merge request.
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

    # Tránh tạo thêm branch pipeline khi nhánh đã có merge request.
    - if: '$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never

    # Vẫn chạy branch pipeline khi chưa có merge request.
    - if: '$CI_COMMIT_BRANCH'

    # Cho phép pipeline cho tag.
    - if: '$CI_COMMIT_TAG'

stages:
  - validate
  - test
  - package

validate:
  stage: validate
  script:
    - ./scripts/validate-config.sh

unit_tests:
  stage: test
  script:
    - ./scripts/run-unit-tests.sh
~~~

Trong ví dụ:

- Rule đầu tiên cho phép pipeline khi GitLab tạo sự kiện merge request.
- Rule thứ hai loại branch pipeline nếu nhánh đã có merge request, tránh chạy hai pipeline cho cùng một lần push.
- Rule thứ ba giữ branch pipeline cho nhánh chưa có merge request.
- Rule cuối cho phép pipeline theo tag.

Nếu project có chính sách tạo pipeline khác, hãy điều chỉnh workflow theo chính sách đó. Điều quan trọng là sự kiện merge request phải được cho phép ngay trong file gốc.

### Cấu hình từng job bằng rules

Nếu không cần điều khiển toàn bộ pipeline, có thể chỉ định job nào chạy trong merge request pipeline:

~~~yaml
lint:
  stage: validate
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./scripts/lint.sh

unit_tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./scripts/test.sh
~~~

Khi dùng `rules`, GitLab xét điều kiện theo thứ tự từ trên xuống và dừng tại rule đầu tiên khớp. Hãy tránh đặt rule rộng ở đầu nếu job cần có điều kiện riêng ở phía sau.

## 7. Nhận diện merged result và merge train bằng CI/CD variables

GitLab cung cấp biến `CI_MERGE_REQUEST_EVENT_TYPE` để xác định loại merge request pipeline.

| Giá trị | Ý nghĩa |
| --- | --- |
| `detached` | Merge request pipeline thông thường chạy trên nhánh nguồn. |
| `merged_result` | Merged results pipeline chạy trên commit hợp nhất tạm thời giữa nhánh nguồn và nhánh đích. |
| `merge_train` | Pipeline chạy cho merge request trong merge train. |

Một số biến thường dùng:

| Biến | Ý nghĩa |
| --- | --- |
| `CI_PIPELINE_SOURCE` | Nguồn tạo pipeline; với merge request pipeline là `merge_request_event`. |
| `CI_MERGE_REQUEST_EVENT_TYPE` | Phân biệt detached, merged_result và merge_train. |
| `CI_MERGE_REQUEST_IID` | Số thứ tự merge request trong project. |
| `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` | Tên nhánh nguồn. |
| `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` | Tên nhánh đích. |
| `CI_COMMIT_SHA` | Commit mà pipeline đang kiểm thử; trong merged result và merge train là temporary merge commit. |
| `CI_MERGE_REQUEST_SOURCE_BRANCH_SHA` | SHA mới nhất của nhánh nguồn trong merged results pipeline. |
| `CI_MERGE_REQUEST_TARGET_BRANCH_SHA` | SHA đầu nhánh đích trong merged results pipeline. |

Trong merge request pipeline thông thường, `CI_COMMIT_BRANCH` không có giá trị. Hãy dùng `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` và `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` khi cần biết hai nhánh.

Không dùng `CI_COMMIT_SHA` để giả định rằng pipeline luôn chạy trên commit của nhánh nguồn. Với merged results và merge train, GitLab sử dụng SHA của commit hợp nhất tạm thời. Điều này quan trọng khi ghi build metadata, tạo artifact hoặc gửi thông tin về hệ thống kiểm thử bên ngoài.

Có thể in các biến để quan sát pipeline:

~~~yaml
inspect_merge_context:
  stage: validate
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Pipeline source: $CI_PIPELINE_SOURCE"
    - echo "MR event type: $CI_MERGE_REQUEST_EVENT_TYPE"
    - echo "MR IID: $CI_MERGE_REQUEST_IID"
    - echo "Source branch: $CI_MERGE_REQUEST_SOURCE_BRANCH_NAME"
    - echo "Target branch: $CI_MERGE_REQUEST_TARGET_BRANCH_NAME"
    - echo "Pipeline commit: $CI_COMMIT_SHA"
~~~

Khi xem log, có thể xác định job đang kiểm thử nhánh nguồn hay kết quả hợp nhất. Không in toàn bộ môi trường CI vì có thể làm lộ token hoặc biến nhạy cảm.

## 8. Chạy job riêng cho merged results pipeline

Thông thường, các job lint và unit test nên chạy cho mọi merge request pipeline. Một số kiểm thử tích hợp cần chạy riêng trên merged result để xác nhận thay đổi hoạt động với nội dung mới nhất của nhánh đích.

Ví dụ:

~~~yaml
stages:
  - validate
  - test
  - integration

lint_mr:
  stage: validate
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./scripts/lint.sh

unit_test_mr:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./scripts/unit-test.sh

integration_merged_result:
  stage: integration
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_EVENT_TYPE == "merged_result"'
  script:
    - echo "Testing source branch with target branch"
    - ./scripts/integration-test.sh
~~~

Job `integration_merged_result` chỉ được thêm vào pipeline khi event type là `merged_result`. Nó không chạy trong detached pipeline hoặc merge train pipeline.

Nếu một job cần chạy trong cả merged result và merge train, thêm hai rule hoặc dùng biểu thức điều kiện phù hợp:

~~~yaml
integration_test:
  stage: integration
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_EVENT_TYPE == "merged_result"'
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_EVENT_TYPE == "merge_train"'
  script:
    - ./scripts/integration-test.sh
~~~

Không thêm `when: always` ở cuối một danh sách rule nếu chưa xem xét khả năng job được thêm vào cả branch pipeline và merge request pipeline. Việc tạo hai pipeline cho cùng một push làm tăng thời gian và tài nguyên CI.

## 9. Cấu hình job tương thích với merge train

Merge train sử dụng merge request pipeline configuration. Vì vậy, các job cần kiểm thử trong train phải được phép chạy khi:

```yaml
CI_PIPELINE_SOURCE == "merge_request_event"
```

Nếu job chỉ cho phép `CI_MERGE_REQUEST_EVENT_TYPE == "merged_result"`, job đó sẽ không chạy trong merge train. Khi cần bảo đảm cả hai luồng đều có kiểm thử tích hợp, cấu hình rõ cả hai event type.

Ví dụ:

~~~yaml
stages:
  - validate
  - test
  - integration

validate_mr:
  stage: validate
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./scripts/validate.sh

unit_tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./scripts/unit-test.sh

combined_change_tests:
  stage: integration
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_EVENT_TYPE == "merged_result"'
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_EVENT_TYPE == "merge_train"'
  script:
    - echo "Testing combined changes"
    - ./scripts/integration-test.sh
~~~

Với cấu hình này:

- Detached merge request pipeline chạy validate và unit tests.
- Merged results pipeline chạy cả validate, unit tests và integration tests.
- Merge train pipeline cũng chạy cả ba nhóm job.

Các job trong train cần kiểm tra được kết quả tích hợp của toàn bộ nội dung GitLab đã ghép vào temporary merge commit. Nếu script tự checkout lại nhánh nguồn hoặc thay đổi `CI_COMMIT_SHA` thành một ref khác, job có thể vô tình bỏ qua các thay đổi mà train đang kiểm thử.

## 10. Bật merged results pipelines trong project

Người có quyền Maintainer hoặc Owner có thể bật tính năng trong giao diện GitLab:

1. Mở project.
2. Chọn **Settings > Merge requests**.
3. Tìm phần **Merge options**.
4. Bật **Enable merged results pipelines**.
5. Lưu thay đổi.

Trước khi bật, kiểm tra file `.gitlab-ci.yml` đã cho phép merge request pipeline. Nếu bật tính năng nhưng cấu hình YAML không tạo merge request pipeline, merge request có thể bị kẹt ở trạng thái unresolved hoặc pipeline bị loại bỏ.

Sau khi bật, khi merge request có pipeline phù hợp, GitLab có thể tạo merged results pipeline. Trong danh sách pipeline, loại pipeline này hiển thị nhãn **merged results**.

Nếu temporary merge commit không tạo được do conflict, GitLab chạy merge request pipeline thông thường thay thế. Hãy kiểm tra nhãn pipeline và event type trước khi xác nhận kiểm thử đã chạy trên merged result.

## 11. Bật merge trains và đưa merge request vào hàng đợi

Merge train chỉ khả dụng khi project có tier và phiên bản hỗ trợ. Người thực hiện cần quyền Maintainer để bật tính năng và quyền merge hoặc push vào nhánh đích để đưa merge request vào train.

Các bước bật:

1. Mở project.
2. Chọn **Settings > Merge requests**.
3. Trong phần **Merge options**, bảo đảm **Enable merged results pipelines** đã bật.
4. Bật **Enable merge trains**.
5. Lưu thay đổi.

Để đưa merge request vào train:

- Mở merge request đã sẵn sàng.
- Chọn **Merge** nếu chưa có pipeline đang chạy.
- Chọn **Set to auto-merge** nếu pipeline đang chạy.
- GitLab đưa merge request vào hàng đợi và hiển thị vị trí của nó trong train.

Khi MR đầu tiên vào train, pipeline đầu tiên tương đương merged results pipeline: nhánh nguồn của MR đó được kết hợp với nhánh đích. Khi MR thứ hai vào hàng đợi, pipeline của nó kiểm thử nhánh đích cộng cả MR thứ nhất và MR thứ hai. Các MR tiếp theo tiếp tục theo quy tắc cộng dồn.

GitLab có thể chạy các pipeline của train song song, nhưng chỉ merge theo thứ tự. Pipeline thành công của MR ở vị trí sau không cho phép nó vượt qua MR ở vị trí trước.

## 12. Điều gì xảy ra khi một merge train pipeline thất bại?

Giả sử hàng đợi có A, B và C:

- Pipeline A kiểm thử `main + A`.
- Pipeline B kiểm thử `main + A + B`.
- Pipeline C kiểm thử `main + A + B + C`.

Nếu pipeline B thất bại:

1. B không được merge và bị loại khỏi train.
2. Pipeline A tiếp tục chạy.
3. Pipeline C đang kiểm thử tổ hợp có B nên không còn phù hợp; GitLab hủy pipeline cũ của C.
4. GitLab tạo pipeline mới cho C với tổ hợp `main + A + C`.
5. Nếu A thành công và được merge, các thay đổi của A trở thành nội dung nhánh đích; C tiếp tục được kiểm thử theo trạng thái mới.

Các pipeline cũ có thể bị hủy vì chúng kiểm thử một tổ hợp commit không còn tồn tại trong hàng đợi hiện tại. Đây là hành vi cần thiết để không dùng kết quả kiểm thử của một trạng thái đã lỗi thời.

### Có thể retry merge train pipeline đã thất bại không?

Khi pipeline merge train thất bại và merge request đã bị loại khỏi train, không thể retry chính pipeline cũ. Temporary merge result cũ không còn đại diện cho hàng đợi hiện tại.

Có thể:

- Sửa lỗi và thêm merge request vào train lại để GitLab tạo pipeline mới.
- Push commit sửa lỗi, sau đó đưa merge request vào train lại.
- Cấu hình `retry` cho job dễ lỗi tạm thời, ví dụ lỗi mạng hoặc dịch vụ test không ổn định. Nếu retry giúp job thành công trước khi pipeline thất bại hoàn toàn, merge request có thể tiếp tục ở trong train.

Không dùng retry để che giấu lỗi logic hoặc lỗi tích hợp có thể tái hiện.

## 13. Phân biệt commit đang được kiểm thử với commit nguồn

Một điểm dễ gây nhầm lẫn là SHA của pipeline. Trong detached merge request pipeline, `CI_COMMIT_SHA` là commit của nhánh nguồn. Trong merged results và merge train pipeline, `CI_COMMIT_SHA` là temporary merge commit.

Bảng sau giúp chọn đúng giá trị:

| Mục đích | Biến nên xem |
| --- | --- |
| Xác định commit thực tế mà job đang chạy | `CI_COMMIT_SHA` |
| Xác định nhánh nguồn | `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` |
| Xác định nhánh đích | `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` |
| Phân biệt loại pipeline MR | `CI_MERGE_REQUEST_EVENT_TYPE` |
| Lấy SHA nhánh nguồn trong merged results pipeline | `CI_MERGE_REQUEST_SOURCE_BRANCH_SHA` |
| Lấy SHA nhánh đích trong merged results pipeline | `CI_MERGE_REQUEST_TARGET_BRANCH_SHA` |

Nếu job tạo binary hoặc build metadata, cần quyết định rõ mục tiêu:

- Muốn ghi lại chính xác nội dung đã được kiểm thử: ghi `CI_COMMIT_SHA`.
- Muốn ghi lại commit nguồn của merge request: dùng biến SHA nhánh nguồn khi biến đó có sẵn.
- Muốn ghi lại nhánh đích: dùng tên nhánh đích và SHA đích khi biến đó có sẵn.
- Không coi temporary merge commit là commit đã được push vào branch. GitLab tạo nó để kiểm thử tích hợp.

Trong merge train, temporary merge commit có thể bao gồm nhiều merge request. Vì vậy, artifact tạo ra từ train phải được xem là đầu ra kiểm thử của tổ hợp trong hàng đợi. Không phát hành nó như binary release của riêng một merge request nếu chưa có quy trình xác nhận nguồn và version phù hợp.

## 14. Tác động đến rules:changes và compare_to

Các job thường dùng `rules:changes` để chỉ chạy khi một nhóm file thay đổi. Với merged results pipeline, cần lưu ý rằng GitLab đang kiểm thử temporary merge commit có cả thay đổi của nhánh nguồn và nhánh đích.

Một cấu hình dùng `rules:changes:compare_to` so sánh với nhánh đích có thể phát hiện cả thay đổi vốn đã có trên nhánh đích. Khi đó job có thể chạy ngoài dự kiến.

Ví dụ:

~~~yaml
frontend_tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        compare_to: 'refs/heads/main'
        paths:
          - 'frontend/**/*'
  script:
    - ./frontend/run-tests.sh
~~~

Trong merged results pipeline, temporary merge commit chứa cả nội dung của nhánh nguồn và nhánh đích. Khi so sánh với `main`, rule có thể nhìn thấy thay đổi của nhánh đích và khiến job chạy ngay cả khi merge request không sửa thư mục frontend.

Cách xử lý:

- Bỏ `compare_to` nếu phép so sánh mặc định đã đáp ứng nhu cầu.
- Dùng pattern đường dẫn cụ thể hơn.
- Kiểm tra hành vi `rules:changes` trên cả detached và merged results pipeline.
- Dùng Pipeline Editor hoặc log pipeline để xác nhận rule nào đã khớp.

Không mặc định rằng danh sách file được phát hiện trong merged results pipeline chỉ là file do merge request thay đổi.

## 15. Chất lượng kiểm thử và bảo mật trong merge request pipeline

Merged results và merge train giúp kiểm tra tổ hợp code, nhưng không thay thế review, approval hoặc kiểm soát quyền truy cập.

Một số nguyên tắc nên áp dụng:

- **Không cấp secrets production cho job kiểm thử code chưa tin cậy.** Mã nguồn trong merge request có thể thay đổi script được thực thi trên Runner.
- **Phân biệt pipeline kiểm thử với pipeline phát hành.** Merge train pipeline kiểm tra tính tương thích của tổ hợp thay đổi; nó không mặc nhiên là bước phát hành production.
- **Giữ các job triển khai có điều kiện rõ ràng.** Chỉ cho deploy khi pipeline thuộc ref, môi trường và quyền đã được kiểm soát.
- **Kiểm tra Runner phù hợp.** Job build/test trong merge request nên dùng Runner có quyền hạn tối thiểu và không chứa credential dùng chung vượt quá phạm vi.
- **Không dựa vào tên branch để quyết định độ tin cậy.** Dùng protected branch, protected variables, environment protection và quyền project theo chính sách.
- **Kiểm tra artifact theo đúng SHA.** Nếu artifact được chuyển sang job khác, metadata nên lưu commit đã kiểm thử và loại pipeline tạo ra nó.

Với merge request từ fork, pipeline mặc định được tạo và chạy trong project fork, sử dụng cấu hình CI/CD, tài nguyên và biến của fork. Thành viên project đích có thể chủ động chạy pipeline trong project đích, nhưng cần đánh giá code và quyền truy cập trước khi cho phép pipeline fork sử dụng tài nguyên nhạy cảm của project cha.

## 16. Kết hợp pipeline với merge checks

Nếu project yêu cầu merge request phải có pipeline thành công, Maintainer hoặc Owner có thể bật tùy chọn **Pipelines must succeed** trong phần merge checks của project.

Thiết lập này yêu cầu pipeline hoàn tất thành công trước khi merge. Nếu pipeline mới nhất thất bại hoặc bị hủy, tùy chọn Merge hoặc Set to auto-merge có thể không khả dụng.

Khi dùng merge train, kiểm tra thêm:

- Pipeline của merge request đã chạy thành công.
- Merge request vẫn ở trạng thái có thể merge.
- Không có conflict với nhánh đích hoặc các merge request đứng trước.
- Các job bắt buộc trong pipeline không bị loại bởi rules.
- Nếu job bắt buộc bị loại khỏi merged result hoặc merge train do event type, sửa rules trước khi dùng kết quả pipeline làm điều kiện merge.

Không nên để một job kiểm thử quan trọng chỉ chạy ở detached pipeline nếu chính sách merge dựa trên merged result hoặc merge train pipeline. Khi đó pipeline nâng cao có thể thành công mà thiếu bước kiểm thử tích hợp mà nhóm mong đợi.

## 17. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Merge request không có pipeline | `.gitlab-ci.yml` không có rule cho `merge_request_event` | Thêm `workflow:rules` hoặc job `rules` trực tiếp trong file gốc. |
| Bật merged results nhưng MR bị unresolved hoặc pipeline bị drop | Cấu hình không tạo merge request pipeline | Kiểm tra điều kiện `CI_PIPELINE_SOURCE == "merge_request_event"` trong file gốc. |
| Pipeline mang nhãn merge request thay vì merged results | Tính năng chưa bật, không khả dụng theo tier/version hoặc GitLab không tạo được temporary merge commit | Kiểm tra project settings, license và conflict giữa hai nhánh. |
| Pipeline chạy nhưng không kiểm tra thay đổi nhánh đích | Job chạy trên detached MR pipeline | Bật merged results pipeline và kiểm tra event type là `merged_result`. |
| Job tích hợp không chạy trong merge train | Rule chỉ cho phép `merged_result` | Thêm rule cho `merge_train`. |
| `CI_COMMIT_SHA` khác SHA trên nhánh nguồn | Job đang chạy trên temporary merge commit | Dùng `CI_MERGE_REQUEST_EVENT_TYPE` và biến SHA nguồn khi cần truy vết. |
| `CI_COMMIT_BRANCH` rỗng | Job đang chạy trong merge request pipeline | Dùng biến `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME` và `CI_MERGE_REQUEST_TARGET_BRANCH_NAME`. |
| Job `rules:changes` chạy ngoài dự kiến | Temporary merge commit chứa thay đổi của nhánh nguồn và nhánh đích; `compare_to` làm thay đổi phạm vi so sánh | Bỏ `compare_to`, thu hẹp path pattern và kiểm tra rule thực tế. |
| Hai pipeline chạy cho cùng một lần push | Branch pipeline và merge request pipeline cùng được tạo | Dùng `workflow:rules` để loại branch pipeline khi nhánh đã có MR. |
| Merge train pipeline thất bại và MR biến mất khỏi hàng đợi | GitLab tự loại MR có pipeline thất bại hoặc không còn mergeable | Đọc Activity/system note, sửa lỗi, rồi thêm MR vào train lại. |
| Pipeline của MR phía sau bị hủy | Thành phần trong train thay đổi nên pipeline cũ không còn đúng tổ hợp | Đợi GitLab tạo pipeline mới hoặc thêm MR lại theo thứ tự hiện tại. |
| Không retry được merge train pipeline cũ | MR đã bị loại khỏi train, temporary merge result đã lỗi thời | Re-add MR để tạo pipeline mới; dùng `retry` cho lỗi job tạm thời trước khi pipeline bị loại. |

Khi điều tra merge train bị drop, mở merge request và kiểm tra **Overview > Activity**. GitLab ghi system note nêu lý do, ví dụ pipeline không thành công, merge conflict hoặc không thể tạo merge commit với các thay đổi đứng trước.

## 18. Checklist triển khai merged results và merge train

- [ ] Đã xác nhận tier và phiên bản GitLab hỗ trợ tính năng.
- [ ] File `.gitlab-ci.yml` gốc có rule cho `CI_PIPELINE_SOURCE == "merge_request_event"`.
- [ ] Đã kiểm tra không tạo branch pipeline trùng với merge request pipeline.
- [ ] Đã bật **Enable merged results pipelines** trong Settings > Merge requests.
- [ ] Job kiểm thử tích hợp được cấu hình chạy với event type phù hợp.
- [ ] Đã kiểm tra `CI_MERGE_REQUEST_EVENT_TYPE` trong log.
- [ ] Không giả định `CI_COMMIT_SHA` luôn là commit trên nhánh nguồn.
- [ ] Đã phân biệt detached, merged_result và merge_train.
- [ ] Đã kiểm tra hành vi `rules:changes` và `compare_to`.
- [ ] Chỉ bật merge trains sau khi merged results pipelines hoạt động.
- [ ] Đã cấu hình job cần chạy trong cả merged results và merge train.
- [ ] Đã xác định cách xử lý khi pipeline trong train thất bại.
- [ ] Đã kiểm tra quyền Runner và secrets cho code từ merge request.
- [ ] Đã cấu hình merge checks phù hợp với chính sách của nhóm.
- [ ] Đã thử tình huống nhiều merge request cùng vào train để quan sát pipeline được tạo lại khi hàng đợi thay đổi.

## 19. Tài liệu tham khảo

- [Merged results pipelines](https://docs.gitlab.com/ci/pipelines/merged_results_pipelines/) — commit hợp nhất tạm thời, cách bật và xử lý conflict.
- [Merge trains](https://docs.gitlab.com/ci/pipelines/merge_trains/) — hàng đợi merge, pipeline tích lũy, điều kiện merge, hủy pipeline và troubleshooting.
- [Merge request pipelines](https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/) — điều kiện cấu hình, workflow rules, biến và pipeline từ fork.
- [Types of pipelines](https://docs.gitlab.com/ci/pipelines/pipeline_types/) — phân biệt branch, merge request, merged results và merge train pipeline.
- [Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/) — `CI_PIPELINE_SOURCE`, `CI_MERGE_REQUEST_EVENT_TYPE` và các biến liên quan đến merge request.
- [Specify when jobs run with rules](https://docs.gitlab.com/ci/jobs/job_rules/) — điều kiện đưa job vào pipeline và thứ tự đánh giá rules.
- [Auto-merge](https://docs.gitlab.com/user/project/merge_requests/auto_merge/) — yêu cầu pipeline thành công trước khi merge.

