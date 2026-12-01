# Xử lý hủy và không giả định mọi bước dọn dẹp chắc chắn được chạy

Pipeline CI/CD thường tạo ra tài nguyên tạm như namespace Kubernetes, preview environment, container, database thử nghiệm, cloud resource hoặc lock triển khai. Khi job kết thúc bình thường, script có thể xóa các tài nguyên này. Nhưng job cũng có thể bị hủy, timeout, Runner mất kết nối hoặc máy thực thi bị tắt đột ngột. Trong những trường hợp đó, lệnh dọn dẹp có thể không chạy đến cuối.

Thiết kế an toàn cần xem cleanup là thao tác best-effort trong job và có cơ chế thu hồi độc lập bên ngoài job. GitLab cung cấp `after_script`, `interruptible`, timeout và các chế độ auto-cancel để điều khiển vòng đời job. Những tính năng này giúp xử lý nhiều tình huống, nhưng không biến một job thành nơi bảo đảm mọi tài nguyên đều được xóa.

Bài học này tập trung vào cách hiểu trạng thái hủy, giới hạn của `after_script`, lựa chọn job có thể bị ngắt và thiết kế cleanup có thể chạy lại hoặc được một bộ thu hồi độc lập hoàn tất.

## 1. Những cách một job có thể dừng

Không phải mọi kiểu dừng job đều đi qua cùng một đường thực thi:

| Tình huống | Điều có thể xảy ra | Hệ quả với cleanup |
| --- | --- | --- |
| Job đang pending bị hủy | Job chuyển sang canceled trước khi script chạy | Không có script hoặc `after_script` nào được thực thi trên Runner |
| Người dùng hủy job đang chạy | Job chuyển qua trạng thái canceling; lệnh hiện tại được xử lý theo cơ chế dừng của Runner, các lệnh script còn lại bị bỏ qua; `after_script` có thể chạy | Có cơ hội cleanup best-effort nếu Runner còn hoạt động và không force-cancel |
| Force cancel | Job bị chuyển sang canceled ngay, không chờ `after_script`; job token bị thu hồi | Không thể dựa vào cleanup trong job |
| Job timeout | Job bị đánh dấu failed khi vượt giới hạn thời gian | `after_script` không chạy mặc định nếu timeout kết thúc job; cần dành trước thời gian riêng nếu muốn nó có cơ hội chạy |
| Pipeline auto-cancel | Một số job bị hủy khi có commit mới hoặc khi job khác thất bại, tùy cấu hình | Job đang chạy có thể được cleanup best-effort; job pending hoặc chưa bắt đầu không thể dọn dẹp |
| Runner bị dừng hoặc máy thực thi bị mất | Tiến trình job có thể bị ngắt cùng môi trường thực thi | Cleanup trong job có thể không chạy hoặc không hoàn tất |
| Máy host, mạng hoặc executor gặp sự cố | Runner không thể tiếp tục điều phối hoặc gửi kết quả | Không có bảo đảm job sẽ chạy đến `after_script` |

Vì vậy, “job đã bị hủy” không cho biết cleanup đã chạy hay chưa. Cần phân biệt trạng thái job, nguyên nhân dừng, khả năng Runner còn hoạt động và trạng thái thực tế của tài nguyên bên ngoài.

## 2. GitLab xử lý hủy job đang chạy như thế nào?

Khi người dùng hủy một job đang chạy, GitLab đánh dấu job là `canceling`. Lệnh hiện tại được phép hoàn tất theo cơ chế dừng của Runner; các lệnh còn lại trong `before_script` hoặc `script` bị bỏ qua. Nếu job có `after_script`, phần này được khởi chạy trước khi job chuyển sang `canceled`.

Trong lúc `after_script` xử lý job bị hủy, predefined variable `CI_JOB_STATUS` có giá trị `canceled`. Điều này cho phép script ghi nhận nguyên nhân dừng hoặc chọn nhánh cleanup phù hợp.

Ví dụ ghi trạng thái và thử cleanup:

~~~yaml
temporary-environment:
  script:
    - ./ci/create-preview.sh
    - ./ci/run-smoke-tests.sh
  after_script:
    - |
      echo "Job status in after_script: $CI_JOB_STATUS"
      ./ci/cleanup-preview-best-effort.sh || echo "Cleanup needs external follow-up."
~~~

`after_script` được chạy khi job bị hủy trong lúc `before_script` hoặc `script` đang thực thi. Tính năng chạy `after_script` khi cancel được hỗ trợ từ GitLab 17.0 và trở thành generally available từ GitLab 17.3; hãy kiểm tra phiên bản GitLab và Runner của hệ thống đang dùng.

Force cancel là tình huống khác: GitLab không đợi `after_script`, thu hồi job token và yêu cầu Runner dừng job ngay. Vì vậy, nếu người vận hành cần chấm dứt một job treo ngay lập tức, họ có thể chọn force cancel, nhưng phải chấp nhận rằng cleanup trong job sẽ bị bỏ qua.

## 3. `after_script` hữu ích nhưng có giới hạn

`after_script` phù hợp cho các thao tác hậu xử lý có thời gian ngắn như thu thập log, tạo report, xóa file tạm trong working directory hoặc gọi cleanup API best-effort. Nó không phải một khối `finally` được bảo đảm trong mọi điều kiện.

Các đặc điểm cần nhớ:

- `after_script` chạy trong shell mới, tách biệt với `before_script` và `script`.
- Working directory được đặt lại về thư mục làm việc mặc định của job.
- Biến shell được `export` trong `script`, alias và trạng thái shell không được giữ sang `after_script`.
- Biến CI/CD được GitLab cung cấp vẫn có thể dùng trong `after_script`.
- `after_script` có timeout riêng, mặc định 5 phút; có thể điều chỉnh bằng `RUNNER_AFTER_SCRIPT_TIMEOUT`.
- Lỗi hoặc timeout trong `after_script` không làm thay đổi exit code của `script` theo mặc định.
- `after_script` cũng chạy khi job thất bại với failure type `script_failure`; không nên giả định nó chạy với mọi loại lỗi khác của Runner hoặc executor.
- `after_script` chạy trước bước upload cache và artifacts; file được tạo hoặc sửa trong phần này có thể được đưa vào cache/artifact nếu nằm trong các đường dẫn đã khai báo.
- Nếu job timeout, `after_script` không chạy mặc định trừ khi đã cấu hình ngân sách timeout để nó có thời gian thực thi.
- `after_script` chạy khi job bị cancel trong lúc `before_script` hoặc `script` đang chạy, trừ trường hợp force cancel hoặc Runner không còn khả năng tiếp tục.

Ví dụ sai thường gặp là tạo ID tài nguyên trong biến shell rồi mong `after_script` đọc được:

~~~yaml
deploy-preview:
  script:
    - export PREVIEW_ID="$(./ci/create-preview.sh)"
    - ./ci/test-preview.sh "$PREVIEW_ID"
  after_script:
    - ./ci/delete-preview.sh "$PREVIEW_ID"
~~~

`PREVIEW_ID` được export trong shell của `script` không tồn tại trong shell mới của `after_script`. Có thể ghi ID vào file trong working directory để phần sau đọc lại:

~~~yaml
deploy-preview:
  script:
    - ./ci/create-preview.sh > preview-id.txt
    - ./ci/test-preview.sh "$(cat preview-id.txt)"
  after_script:
    - |
      if [ -s preview-id.txt ]; then
        ./ci/delete-preview.sh "$(cat preview-id.txt)" || echo "External cleanup required."
      fi
~~~

File chỉ giúp chuyển dữ liệu giữa các phần của cùng job khi workspace còn tồn tại. Nó không bảo đảm file được tạo trước khi job bị dừng, cũng không bảo đảm `after_script` sẽ được chạy. Vì thế, hệ thống quản lý tài nguyên vẫn cần ghi nhận resource ownership ở phía dịch vụ tạo tài nguyên.

## 4. Dành ngân sách thời gian để cleanup có cơ hội chạy

Nếu `script` dùng hết toàn bộ job timeout, GitLab Runner không còn thời gian để chạy `after_script`. Có thể đặt thời gian tối đa cho `script` và `after_script` ngắn hơn job timeout để dành khoảng thời gian còn lại cho bước hậu xử lý.

Ví dụ:

~~~yaml
integration-with-cleanup:
  timeout: 20m
  variables:
    RUNNER_SCRIPT_TIMEOUT: 15m
    RUNNER_AFTER_SCRIPT_TIMEOUT: 3m
  script:
    - ./ci/start-integration-environment.sh
    - ./ci/run-integration-tests.sh
  after_script:
    - ./ci/cleanup-integration-environment.sh
~~~

Tổng thời gian `RUNNER_SCRIPT_TIMEOUT` và `RUNNER_AFTER_SCRIPT_TIMEOUT` cần không vượt job timeout. Trong ví dụ, script có tối đa 15 phút, after_script có tối đa 3 phút, còn khoảng 2 phút cho các bước Runner hoàn tất và upload kết quả. Thời gian thực tế còn phụ thuộc Runner và executor.

Timeout không phải cách xử lý thay cho cancellation. Khi job bị force cancel, host bị mất hoặc Runner bị dừng đột ngột, ngân sách thời gian không thể bảo đảm cleanup.

## 5. Dùng `interruptible` đúng với loại công việc

`interruptible` điều khiển khả năng một job bị auto-cancel khi GitLab tạo pipeline mới cho commit mới trên cùng ref. Nó không phải một công tắc bảo vệ job khỏi mọi hình thức hủy.

- `interruptible: true`: job có thể bị hủy bởi tính năng auto-cancel redundant pipelines nếu `workflow:auto_cancel:on_new_commit` được cấu hình phù hợp.
- `interruptible: false`: job không được xem là có thể ngắt theo chính sách auto-cancel đó sau khi bắt đầu; đây là mặc định.
- Nếu tính năng auto-cancel bị tắt, `interruptible` không có tác dụng.
- Người dùng vẫn có thể hủy job theo quyền của họ; force cancel, timeout và sự cố Runner cũng không được ngăn chặn bởi `interruptible: false`.

Build và kiểm thử thường có thể đánh dấu `interruptible: true` nếu việc dừng giữa chừng không để lại trạng thái bên ngoài cần bảo toàn. Job triển khai, migration hoặc thao tác thay đổi tài nguyên dùng chung cần được đánh giá kỹ trước khi cho phép tự động ngắt.

Ví dụ chỉ cho phép auto-cancel các job có thể ngắt:

~~~yaml
workflow:
  auto_cancel:
    on_new_commit: interruptible

stages:
  - test
  - deploy

unit-tests:
  stage: test
  interruptible: true
  script:
    - ./gradlew --no-daemon test

deploy-production:
  stage: deploy
  interruptible: false
  script:
    - ./ci/deploy-production.sh
~~~

Trong cấu hình `on_new_commit: interruptible`, chỉ job có `interruptible: true` bị auto-cancel khi có commit mới. Job triển khai được đặt `false` để không bị loại bởi cơ chế này sau khi đã bắt đầu. Cấu hình này không ngăn người dùng hủy thủ công hoặc ngăn Runner bị dừng.

### Chế độ `conservative`

`workflow:auto_cancel:on_new_commit` cũng hỗ trợ:

| Giá trị | Hành vi |
| --- | --- |
| `conservative` | Hủy pipeline cũ nếu chưa có job `interruptible: false` nào bắt đầu; đây là mặc định |
| `interruptible` | Chỉ hủy các job được đánh dấu `interruptible: true` |
| `none` | Không auto-cancel job khi có commit mới |

Ở chế độ `conservative`, một job chưa bắt đầu được xem là có thể ngắt. Khi một job `interruptible: false` đã bắt đầu, pipeline không còn được xem là có thể auto-cancel theo chế độ này.

GitLab còn có `workflow:auto_cancel:on_job_failure`. Nếu đặt `all`, các job đang chạy khác có thể bị hủy ngay khi một job thất bại. Hãy cân nhắc cấu hình này nếu pipeline có các job đang giữ tài nguyên tạm hoặc thực hiện thay đổi bên ngoài.

## 6. Không dựa vào một job cleanup ở stage cuối

Một mẫu pipeline thường gặp là thêm stage `cleanup` với `when: always`:

~~~yaml
stages:
  - build
  - test
  - cleanup

cleanup-preview:
  stage: cleanup
  when: always
  script:
    - ./ci/cleanup-preview.sh
~~~

`when: always` cho phép job được chạy bất kể trạng thái thành công/thất bại của các stage trước theo điều kiện pipeline thông thường. Nhưng job cleanup vẫn phải được Runner nhận và thực thi. Nếu pipeline bị cancel, job cleanup còn pending có thể bị hủy cùng pipeline; nếu Runner không có sẵn hoặc mất kết nối, cleanup không thể chạy.

Vì vậy, stage cleanup hữu ích cho luồng hoàn tất bình thường và một số lỗi thông thường. Nó không phải cơ chế bảo đảm dọn dẹp khi toàn pipeline bị hủy hoặc hạ tầng mất.

## 7. Thiết kế cleanup idempotent

Cleanup idempotent là thao tác có thể gọi nhiều lần mà kết quả cuối vẫn như nhau. Nếu tài nguyên đã bị xóa, lần cleanup tiếp theo nên trả về trạng thái “đã sạch” thay vì tạo lỗi nghiêm trọng.

Một cleanup script nên:

- Nhận resource ID rõ ràng, không suy đoán từ tên hiển thị.
- Kiểm tra tài nguyên có tồn tại trước khi xóa.
- Xử lý trạng thái “không tồn tại” như kết quả đã sạch.
- Chỉ xóa tài nguyên thuộc project/pipeline/job đang sở hữu.
- Có timeout và số lần retry hữu hạn cho lỗi mạng tạm thời.
- Không xóa nhầm tài nguyên do người dùng hoặc pipeline khác tạo.
- Ghi lại resource ID, thời gian, trạng thái và lỗi để hệ thống ngoài pipeline có thể tiếp tục xử lý.

Ví dụ shell minh họa:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

if [ -z "$1" ]; then
  echo "resource id is required" >&2
  exit 2
fi
RESOURCE_ID="$1"

if ./ci/resource-exists.sh "$RESOURCE_ID"; then
  ./ci/delete-resource.sh "$RESOURCE_ID"
else
  echo "Resource already absent: $RESOURCE_ID"
fi
~~~

Script thực tế cần xác thực ownership trước khi xóa. Không cho phép người gọi truyền một ID tùy ý rồi xóa tài nguyên mà token của job có thể truy cập.

## 8. Đăng ký tài nguyên ngay khi tạo

Nếu pipeline tạo tài nguyên trước rồi mới ghi ID vào file, job có thể bị hủy ở khoảng giữa hai thao tác. Khi đó tài nguyên đã tồn tại nhưng không có thông tin để cleanup.

Thiết kế tốt hơn là để dịch vụ tạo tài nguyên đồng thời gắn metadata ownership hoặc ghi một lease vào hệ thống quản lý tài nguyên. Các thuộc tính nên có:

| Metadata | Mục đích |
| --- | --- |
| Project ID/path | Xác định project sở hữu |
| Pipeline ID | Xác định pipeline tạo tài nguyên |
| Job ID | Truy vết job đã tạo |
| Commit SHA/ref | Biết mã nguồn liên quan |
| Resource ID | Định danh chính xác tài nguyên |
| Created at | Xác định thời điểm tạo |
| Expires at / TTL | Xác định thời điểm tài nguyên hết hạn |
| Owner/team | Xác định người hoặc nhóm chịu trách nhiệm |
| State/lease | Theo dõi tài nguyên còn đang được sử dụng hay đã có thể thu hồi |

Nếu hệ thống hỗ trợ tag/label, hãy gắn các trường ownership ngay trong yêu cầu tạo tài nguyên. Cách này giúp một cleanup controller tìm được tài nguyên ngay cả khi job chưa kịp ghi ID ra workspace.

## 9. Dùng TTL, lease và bộ thu hồi độc lập

Đối với tài nguyên bên ngoài Runner, cách đáng tin cậy hơn là đặt thời hạn sống (TTL) hoặc lease ngay từ lúc tạo:

1. Job yêu cầu tạo resource và truyền owner metadata.
2. Resource manager lưu resource ID, owner, thời điểm hết hạn và lease.
3. Trong khi job còn hoạt động, hệ thống có thể gia hạn lease theo heartbeat.
4. Khi job kết thúc bình thường, `after_script` yêu cầu xóa resource hoặc đóng lease.
5. Nếu job bị hủy, timeout hoặc Runner biến mất, lease hết hạn.
6. Một cleanup controller hoặc scheduled janitor độc lập tìm resource hết hạn, kiểm tra owner/state rồi xóa.
7. Kết quả xóa được ghi vào audit log; lỗi tạm thời được thử lại ở lần quét sau.

~~~mermaid
flowchart TD
    A[Job yêu cầu tạo resource] --> B[Resource manager gắn owner và TTL]
    B --> C[Job sử dụng resource]
    C --> D{Job kết thúc bình thường?}
    D -->|Có| E[after_script thử cleanup]
    D -->|Không| F[Lease hết hạn]
    E --> G{Đã xóa được?}
    G -->|Có| H[Resource đã sạch]
    G -->|Không| F
    F --> I[Cleanup controller quét resource hết hạn]
    I --> J[Kiểm tra ownership và trạng thái]
    J --> K[Xóa và ghi audit]
~~~

TTL cần đủ dài cho thời gian sử dụng hợp lệ và có thể được gia hạn khi job còn hoạt động. Không đặt TTL quá ngắn khiến resource bị xóa giữa lúc test hoặc deploy vẫn đang chạy. Với thao tác quan trọng, cleanup controller cần kiểm tra lease/state trước khi xóa để tránh thu hồi nhầm tài nguyên đang được sử dụng.

## 10. Hủy tiến trình con và xử lý tín hiệu

Job có thể khởi chạy tiến trình con như server phát triển, browser, container hoặc test worker. Khi Runner dừng job, tiến trình con có thể cần thời gian để đóng kết nối và ghi dữ liệu.

Một shell script có thể cài signal handler để thử dừng tiến trình con một cách có trật tự:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

SERVER_PID=""

cleanup() {
  if [ -n "$SERVER_PID" ] && kill -0 "$SERVER_PID" 2>/dev/null; then
    kill -TERM "$SERVER_PID" 2>/dev/null || true
    wait "$SERVER_PID" || true
  fi
}

trap cleanup EXIT
trap 'cleanup; exit 143' TERM

./ci/start-test-server.sh &
SERVER_PID=$!
./ci/run-tests.sh
~~~

Signal handler chỉ là lớp bảo vệ bổ sung. Nó phụ thuộc shell, executor, process tree và cách Runner gửi tín hiệu. Nếu tiến trình bị force-kill, container bị xóa hoặc host bị tắt, handler có thể không chạy. Hàm cleanup cũng cần idempotent vì có thể được gọi từ nhiều đường kết thúc.

Với GitLab Runner, `SIGQUIT` được dùng để graceful shutdown: Runner ngừng nhận job mới và chờ các job đang chạy hoàn tất. `SIGINT` hoặc `SIGTERM` yêu cầu Runner hủy các build đang chạy và thoát sớm hơn. Quản trị viên Runner cần dùng đúng tín hiệu và không giết riêng lẻ các tiến trình con theo cách làm Runner mất khả năng điều phối cleanup.

## 11. Bảo vệ job triển khai và tài nguyên dùng chung

Không phải mọi job đều có thể bị hủy an toàn. Với job thay đổi trạng thái bên ngoài, cần xác định điểm có thể ngắt và cách phục hồi:

- Build/test có thể ngắt nếu mọi đầu ra chỉ là dữ liệu tạm và không để lại trạng thái dùng chung.
- Deploy có thể tạo phiên bản dở dang nếu bị dừng giữa lúc cập nhật.
- Database migration có thể đã áp dụng một phần thay đổi trước khi job bị hủy.
- Job tạo cloud resource có thể đã tạo tài nguyên nhưng chưa kịp ghi nhận ID.
- Job giữ lock cần bảo đảm lock có lease hoặc cơ chế tự hết hạn.

`resource_group` giúp tuần tự hóa các job cùng truy cập một tài nguyên logic, ví dụ chỉ cho phép một job deploy vào production tại một thời điểm. Nó không tự dọn tài nguyên khi job bị hủy và cũng không thay thế lease/TTL ở hệ thống đích.

Nếu deploy cần tránh bị auto-cancel, đặt `interruptible: false` và chọn chính sách `workflow:auto_cancel` phù hợp. Đồng thời thiết kế deploy theo hướng có thể tiếp tục hoặc rollback, có trạng thái release rõ ràng và có quy trình phục hồi độc lập.

## 12. Ví dụ pipeline có cleanup best-effort và TTL dự phòng

Ví dụ sau tạo preview environment, ghi resource ID vào file và thử xóa trong `after_script`. Resource manager được giả định có TTL/owner metadata để cleanup controller có thể thu hồi nếu job không chạy đến phần cleanup.

~~~yaml
workflow:
  auto_cancel:
    on_new_commit: interruptible

stages:
  - preview

preview-test:
  stage: preview
  interruptible: true
  timeout: 25m
  variables:
    RUNNER_SCRIPT_TIMEOUT: 20m
    RUNNER_AFTER_SCRIPT_TIMEOUT: 3m
  script:
    - |
      set -euo pipefail
      ./ci/create-preview.sh \
        --project "$CI_PROJECT_ID" \
        --pipeline "$CI_PIPELINE_ID" \
        --job "$CI_JOB_ID" \
        --ttl 2h > preview-resource-id.txt
      RESOURCE_ID="$(cat preview-resource-id.txt)"
      ./ci/run-preview-tests.sh "$RESOURCE_ID"
  after_script:
    - |
      if [ -s preview-resource-id.txt ]; then
        RESOURCE_ID="$(cat preview-resource-id.txt)"
        ./ci/delete-preview.sh "$RESOURCE_ID" || \
          echo "Preview cleanup deferred to the resource janitor."
      else
        echo "No resource ID recorded; owner-based TTL cleanup is required."
      fi
  artifacts:
    when: always
    paths:
      - preview-resource-id.txt
    expire_in: 1 day
~~~

Các giả định cần cấu hình theo hệ thống thật:

- `create-preview.sh` tạo resource với project/pipeline/job ownership và TTL ở phía resource manager.
- Resource manager trả về một ID duy nhất, không phải tên có thể trùng.
- `delete-preview.sh` kiểm tra ownership và có thể gọi nhiều lần.
- Một cleanup controller độc lập quét resource hết TTL; nó không phụ thuộc artifact hoặc workspace của job.
- Tag `interruptible: true` chỉ phù hợp vì preview job có thể bị ngắt an toàn theo chính sách của dự án.
- `artifacts:when: always` giúp lưu file khi job có thể hoàn tất bước upload; nó không bảo đảm artifact được upload trong force cancel hoặc sự cố Runner.

Ví dụ không dùng `after_script` để khẳng định resource chắc chắn được xóa. Nếu job bị hủy trước khi ghi ID, TTL/owner metadata vẫn cho phép janitor tìm resource.

## 13. Bảng quyết định chọn cơ chế cleanup

| Cơ chế | Dùng khi | Giới hạn |
| --- | --- | --- |
| `after_script` | Cleanup ngắn sau khi script hoàn tất hoặc job bị cancel thông thường | Không bảo đảm khi force cancel, timeout mặc định, Runner/host mất hoặc job chưa bắt đầu |
| Shell `trap` | Dừng tiến trình con và giải phóng tài nguyên trong cùng shell | Không chạy nếu process bị kill mạnh hoặc executor/host biến mất |
| Job cleanup với `when: always` | Dọn dẹp trong luồng pipeline còn tiếp tục điều phối job | Job cleanup vẫn có thể bị cancel hoặc không được Runner thực thi |
| `interruptible` | Cho phép auto-cancel các job có thể dừng an toàn | Chỉ điều khiển auto-cancel redundant pipelines, không bảo vệ khỏi mọi kiểu hủy |
| `resource_group` | Tránh nhiều job đồng thời thay đổi cùng tài nguyên | Không tự cleanup và không thay thế lease |
| TTL/lease | Tự hết hạn tài nguyên sau một khoảng thời gian | Cần resource manager hỗ trợ và chọn thời hạn phù hợp |
| Cleanup controller/janitor | Thu hồi tài nguyên sau khi pipeline hoặc Runner không thể cleanup | Cần vận hành, audit, phân quyền và logic tránh xóa nhầm |

Với tài nguyên bên ngoài Runner, nên kết hợp cleanup best-effort trong job với TTL/lease và bộ thu hồi độc lập. Mức độ quan trọng của tài nguyên quyết định có cần thêm approval, audit hoặc cơ chế rollback hay không.

## 14. Chẩn đoán khi tài nguyên vẫn còn sau khi hủy job

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Job canceled nhưng không có log `after_script` | Job chưa bắt đầu, force cancel, Runner mất hoặc phiên bản chưa hỗ trợ | Xem thời điểm hủy, trạng thái job, loại cancel và phiên bản Runner |
| `after_script` chạy nhưng không tìm thấy resource ID | ID chỉ nằm trong biến shell của `script` hoặc chưa được ghi trước lúc hủy | Ghi ID vào file và đăng ký owner metadata ngay khi tạo |
| Cleanup báo thành công nhưng resource còn tồn tại | API chỉ nhận yêu cầu xóa, resource đang terminating hoặc xóa nhầm ID | Kiểm tra trạng thái thực tế ở resource manager sau khi yêu cầu xóa |
| Cleanup fail do token không hợp lệ | Job token bị thu hồi trong force cancel hoặc credential không có quyền | Không dựa vào token của job cho janitor; dùng danh tính riêng có scope tối thiểu |
| Job timeout và bỏ qua cleanup | Script đã dùng hết job timeout | Đặt `RUNNER_SCRIPT_TIMEOUT` và `RUNNER_AFTER_SCRIPT_TIMEOUT` phù hợp |
| Cleanup stage không chạy | Pipeline/job bị hủy trước khi Runner thực thi cleanup job | Dùng TTL/lease và cleanup controller độc lập |
| Resource bị xóa khi job còn chạy | TTL quá ngắn hoặc lease không được gia hạn | Tăng TTL hợp lý, thêm heartbeat và kiểm tra active state trước khi xóa |
| Cleanup xóa nhầm resource khác | Tên tài nguyên trùng hoặc không xác thực owner | Dùng resource ID duy nhất và kiểm tra project/pipeline/job ownership |
| Tiến trình con còn chạy sau khi job kết thúc | Process tree không nhận tín hiệu hoặc executor không dọn đúng | Kiểm tra signal propagation, PID 1, executor và cấu hình Runner |

Khi điều tra, lưu pipeline ID, job ID, resource ID, owner labels, thời điểm tạo/hủy, trạng thái lease và kết quả API cleanup. Không ghi credential hoặc secret vào job log.

## 15. Thực hành

Tạo một job lab sinh preview resource có owner metadata gồm project ID, pipeline ID và job ID, đồng thời đặt TTL. Chạy job thành công để quan sát `after_script` xóa resource. Chạy lại và hủy job trong lúc script đang hoạt động; xác nhận job chuyển qua `canceling`, `after_script` có cơ hội chạy và resource được xóa nếu Runner còn hoạt động.

Tiếp theo, thử hủy job khi còn pending và dùng force cancel trong môi trường lab. Quan sát trường hợp không có cleanup log. Không thực hiện force cancel trên môi trường production hoặc tài nguyên quan trọng. Đợi TTL hết hạn và xác nhận cleanup controller độc lập thu hồi resource còn sót.

Thử cấu hình `RUNNER_SCRIPT_TIMEOUT` nhỏ hơn job timeout để dành thời gian cho `after_script`. Tạo một test script kéo dài hơn thời gian script cho phép và kiểm tra phần cleanup có chạy trong ngân sách đã đặt. Sau đó thử để `after_script` lỗi và quan sát trạng thái job; không dựa vào exit code của job để kết luận resource đã được dọn.

Cuối cùng, chạy hai pipeline đồng thời để kiểm tra owner metadata và resource ID không bị trùng. Gọi cleanup hai lần để xác nhận idempotency, thử xóa resource đã không tồn tại và xác nhận janitor không xóa tài nguyên có lease còn hiệu lực. Ghi lại các trường hợp cleanup trong job thành công, cleanup khi cancel và cleanup do janitor thực hiện.

## Tài liệu tham khảo

- [GitLab Docs: after_script and job scripts](https://docs.gitlab.com/ci/yaml/#after_script)
- [GitLab Docs: Cancel jobs](https://docs.gitlab.com/ci/jobs/#cancel-a-job)
- [GitLab Docs: interruptible and auto-cancel](https://docs.gitlab.com/ci/yaml/#interruptible)
- [GitLab Docs: Configure script and after_script timeouts](https://docs.gitlab.com/ci/runners/configure_runners/#set-script-and-after_script-timeouts)
- [GitLab Runner Docs: Signals and shutdown](https://docs.gitlab.com/runner/commands/#signals)
- [GitLab Docs: Resource groups](https://docs.gitlab.com/ci/resource_groups/)
