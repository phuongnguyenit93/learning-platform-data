# when: on_success, on_failure, always và phạm vi tác dụng

Một pipeline không chỉ cần biết chạy lệnh nào mà còn phải quyết định khi nào một job được phép chạy. Job kiểm thử thường chỉ nên chạy sau khi bước chuẩn bị thành công. Job gửi thông báo lỗi cần chạy khi một stage trước đó thất bại. Job tổng hợp log hoặc dọn dẹp có thể cần chạy dù pipeline đang thành công hay thất bại.

GitLab CI/CD cung cấp thuộc tính `when` để điều khiển điều kiện thực thi job. Ba giá trị thường gặp là `on_success`, `on_failure` và `always`. Chúng có ý nghĩa ở cấp job, đồng thời GitLab có các thuộc tính `when` khác trong `rules`, `workflow:rules` và `artifacts`. Những thuộc tính này có phạm vi riêng; dùng nhầm vị trí có thể khiến pipeline chạy khác với dự định.

Bài học này thuộc module thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Trong chương Trạng thái và điều khiển, người học sẽ xác định điều kiện chạy job theo trạng thái stage trước, phối hợp `when` với `rules`, `allow_failure` và `needs`, đồng thời phân biệt điều kiện chạy job với điều kiện upload artifacts và tạo pipeline.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích hành vi mặc định `when: on_success`.
- Phân biệt `on_success`, `on_failure` và `always` ở cấp job.
- Xác định vì sao job xử lý lỗi cần nằm ở stage sau job có thể thất bại.
- Giải thích ảnh hưởng của `allow_failure` đến việc kích hoạt job `on_failure`.
- Kết hợp `when` với `rules` và hiểu thứ tự đánh giá rule.
- Phân biệt job-level `when` với `artifacts:when` và `workflow:rules:when`.
- Nhận diện cách `needs` thay đổi thứ tự phụ thuộc và thời điểm job có thể bắt đầu.
- Thiết kế pipeline có thông báo lỗi, thu thập kết quả và xử lý sau kiểm thử.

## when ở cấp job điều khiển điều gì?

Ở cấp job, `when` quy định điều kiện để GitLab đưa job vào thực thi dựa trên trạng thái pipeline và các job phụ thuộc. Nếu không khai báo, GitLab mặc định dùng `on_success`.

| Giá trị | Điều kiện thực thi | Mục đích thường dùng |
|---|---|---|
| `on_success` | Chạy khi các job ở stage trước hoàn tất thành công hoặc được phép thất bại | Build, test, deploy theo luồng bình thường |
| `on_failure` | Chạy khi có ít nhất một job ở stage trước thất bại theo nghĩa làm pipeline thất bại | Thông báo lỗi, thu thập chẩn đoán, xử lý sự cố |
| `always` | Chạy bất kể trạng thái thành công hay thất bại của các job ở stage trước | Tổng hợp kết quả, báo cáo cuối, tác vụ cần chạy sau cả hai nhánh |

`when` không thay thế `script`, không quyết định lệnh bên trong job và không tự thay đổi kết quả thành công/thất bại của job. Nó chỉ điều khiển điều kiện chạy. Một job có `when: always` vẫn có thể thất bại nếu lệnh của nó trả mã lỗi.

## on_success — luồng mặc định

`on_success` là giá trị mặc định của job. Job chỉ chạy khi các job ở stage trước đã hoàn tất mà không có lỗi làm pipeline thất bại. Một job có `allow_failure: true` có thể thất bại nhưng GitLab xem lỗi đó là được chấp nhận khi xét điều kiện cho các stage sau.

Ví dụ pipeline gồm chuẩn bị, kiểm thử và build:

~~~yaml
stages:
  - prepare
  - test
  - build

install_dependencies:
  stage: prepare
  script:
    - npm ci

unit_test:
  stage: test
  script:
    - npm test
  when: on_success

build_application:
  stage: build
  script:
    - npm run build
~~~

Trong ví dụ, `unit_test` chỉ chạy sau khi stage `prepare` thành công. `build_application` dùng hành vi mặc định `on_success`, nên chỉ chạy khi stage trước đáp ứng điều kiện thành công. Có thể bỏ dòng `when: on_success` trong `unit_test` mà không đổi hành vi.

Đây là cách tổ chức phù hợp cho các bước phụ thuộc lẫn nhau: nếu không cài được dependency thì không chạy test; nếu test bắt buộc thất bại thì không build và phát hành.

## on_failure — chạy khi stage trước thất bại

`on_failure` dành cho job cần xử lý một lỗi đã xảy ra ở stage trước. Ví dụ, pipeline có thể gửi thông báo đến nhóm phát triển khi kiểm thử thất bại:

~~~yaml
stages:
  - test
  - notify

unit_test:
  stage: test
  script:
    - ./ci/run-tests.sh

notify_test_failure:
  stage: notify
  when: on_failure
  script:
    - ./ci/send-failure-notification.sh
~~~

Nếu `unit_test` thất bại theo cách làm pipeline thất bại, job `notify_test_failure` được chạy ở stage sau. Nếu test thành công, job thông báo lỗi không chạy.

Điểm quan trọng là `on_failure` xét các job ở stage trước, không phải các job chạy song song trong cùng stage. Nếu đặt job thông báo lỗi cùng stage với job test, lỗi của test trong cùng stage không phải là lỗi của một stage trước đối với job thông báo. Vì vậy, hãy đặt job xử lý lỗi ở stage sau.

Một job `on_failure` cũng có thể được dùng để thu thập thông tin hoặc gọi quy trình khôi phục. Hãy giới hạn tác động của script và bảo đảm nó có thể chạy an toàn khi một phần hệ thống đã ở trạng thái lỗi.

## always — chạy dù stage trước thành công hay thất bại

`always` cho phép job chạy bất kể kết quả của các job ở stage trước. Ví dụ, sau khi test kết thúc, nhóm muốn tạo một bản tổng hợp kết quả trong mọi trường hợp:

~~~yaml
stages:
  - test
  - report

integration_test:
  stage: test
  script:
    - ./ci/run-integration-tests.sh

collect_test_summary:
  stage: report
  when: always
  script:
    - ./ci/create-test-summary.sh
~~~

Nếu `integration_test` thành công hoặc thất bại, `collect_test_summary` vẫn được đưa vào chạy khi pipeline còn hoạt động và các điều kiện khác cho phép. Đây là lựa chọn phù hợp cho báo cáo tổng kết, thu thập log hoặc tác vụ sau kiểm thử không phụ thuộc vào kết quả pass/fail.

`always` không có nghĩa là job được bảo đảm chạy trong mọi tình huống. Job vẫn có thể không chạy nếu pipeline bị hủy, job bị loại khỏi pipeline bởi `rules`, pipeline không tạo được, Runner không nhận job hoặc điều kiện phụ thuộc khác không được đáp ứng. `always` cũng không khôi phục một Runner đã mất hoặc một môi trường đã bị dừng.

Không dùng `always` cho bước triển khai production nếu bước đó chỉ được phép chạy sau kiểm thử thành công. Trong trường hợp đó, dùng `on_success` hoặc điều kiện rule phù hợp.

## So sánh hành vi qua các trạng thái

Giả sử pipeline có một job kiểm thử ở stage `test`, sau đó là ba job ở stage `follow_up`. Bảng dưới mô tả điều kiện chạy theo trạng thái job test:

| Kết quả stage test | Job on_success | Job on_failure | Job always |
|---|---|---|---|
| Tất cả job thành công | Chạy | Không chạy | Chạy |
| Có job thất bại làm pipeline thất bại | Không chạy | Chạy | Chạy |
| Có job thất bại nhưng `allow_failure: true` | Chạy | Không chạy vì lỗi được chấp nhận | Chạy |
| Pipeline bị hủy trước khi job follow-up bắt đầu | Không được bảo đảm chạy | Không được bảo đảm chạy | Không được bảo đảm chạy |

Bảng này giả định job được thêm vào pipeline và không có điều kiện khác như `rules`, `needs`, manual hoặc giới hạn Runner ngăn việc thực thi.

## Ảnh hưởng của allow_failure

`allow_failure` quyết định một lỗi của job có làm pipeline bị xem là thất bại hay không. Mặc định, lỗi được cho phép (`allow_failure: true`) được xem là thành công khi xét điều kiện cho các job tiếp theo.

Ví dụ:

~~~yaml
stages:
  - test
  - notify
  - build

experimental_test:
  stage: test
  allow_failure: true
  script:
    - ./ci/run-experimental-tests.sh

notify_failure:
  stage: notify
  when: on_failure
  script:
    - ./ci/notify-pipeline-failure.sh

build_application:
  stage: build
  script:
    - ./ci/build.sh
~~~

Nếu `experimental_test` thất bại nhưng `allow_failure: true`, pipeline vẫn có thể tiếp tục `build_application`; job `notify_failure` không được kích hoạt chỉ vì lỗi được cho phép đó. Điều này hữu ích cho test thử nghiệm hoặc cảnh báo chất lượng chưa phải điều kiện chặn phát hành.

Nếu một job khác ở stage trước thất bại mà không được cho phép, `notify_failure` vẫn có thể chạy. Hãy xem `allow_failure` như một phần của chính sách chất lượng: lỗi nào chỉ cần ghi nhận, lỗi nào phải chặn luồng tiếp theo.

## Kết hợp when với rules

`rules` quyết định job có được thêm vào pipeline hay không và có thể thiết lập `when` cho job trong trường hợp rule khớp. GitLab đánh giá các rule theo thứ tự từ trên xuống và dùng rule khớp đầu tiên. `when` trong rule có thể ghi đè giá trị `when` ở cấp job.

Ví dụ chỉ gửi thông báo lỗi trên branch mặc định:

~~~yaml
notify_default_branch_failure:
  stage: notify
  script:
    - ./ci/notify-failure.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: on_failure
    - when: never
~~~

Trong ví dụ:

1. Nếu pipeline chạy trên branch mặc định, rule đầu tiên khớp và job được cấu hình chạy khi stage trước thất bại.
2. Nếu branch không phải branch mặc định, rule thứ hai khớp và `when: never` loại job khỏi pipeline.
3. Nếu không có rule nào khớp, job không được thêm vào pipeline.

Không nhầm `when: never` với một job được chạy rồi bỏ qua trong script. Job bị loại khỏi pipeline ở bước đánh giá cấu hình.

### Job-level when và rules:when

Khi một job có cả `when` ở cấp job và `rules`, hãy kiểm tra rule khớp đầu tiên. Nếu rule có khai báo `when`, giá trị đó được dùng cho trường hợp khớp và ghi đè `when` ở cấp job. Nếu rule không khai báo `when`, hành vi job cần được xác định theo cấu hình mặc định hoặc giá trị job-level đang áp dụng.

Ví dụ:

~~~yaml
cleanup:
  stage: cleanup
  when: always
  script:
    - ./ci/cleanup-workspace.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never
~~~

Job chỉ được thêm vào pipeline của branch mặc định; khi được thêm, nó giữ hành vi `always` ở cấp job. Ở các branch khác, rule `never` loại job khỏi pipeline. Nếu muốn điều kiện chạy khác nhau theo branch, khai báo `when` rõ ràng trong từng rule để người đọc dễ kiểm tra.

## Phân biệt job when với artifacts:when

Đây là điểm dễ nhầm nhất. `when` ở cấp job quyết định job có chạy hay không. `artifacts:when` quyết định khi nào Runner upload các artifact thông thường sau khi job kết thúc.

| Vị trí | Phạm vi | Ví dụ |
|---|---|---|
| Job `when` | Điều kiện chạy job | `when: on_failure` |
| `rules:when` | Điều kiện chạy job trong rule khớp | `when: always` trong rule |
| `artifacts:when` | Điều kiện upload artifacts thông thường | `artifacts: when: always` |
| `workflow:rules:when` | Điều kiện tạo pipeline | `workflow: rules: - when: always` |

Ví dụ, job test luôn chạy theo luồng bình thường nhưng log cần được giữ khi test thất bại:

~~~yaml
unit_test:
  stage: test
  script:
    - mkdir -p reports
    - ./ci/run-tests.sh > reports/test.log 2>&1
  artifacts:
    when: always
    paths:
      - reports/
    expire_in: 1 week
~~~

Ở đây không có `when: always` ở cấp job. Job test vẫn tuân theo điều kiện chạy mặc định `on_success`. `artifacts:when: always` chỉ yêu cầu upload thư mục `reports/` sau khi job chạy, kể cả khi script trả lỗi. Thuộc tính này không làm job chạy sau khi một stage trước thất bại.

Đối với báo cáo được khai báo bằng `artifacts:reports`, GitLab upload report bất kể job thành công hay thất bại, nếu Runner có thể hoàn tất bước upload. Nếu muốn tải trực tiếp file report như artifact thông thường, cũng khai báo đường dẫn trong `artifacts:paths`.

## Phân biệt với workflow:rules

`workflow:rules` quyết định pipeline có được tạo hay không. Nó được đánh giá trước khi GitLab tạo các job. Đây là cấp điều khiển cao hơn job-level `when`.

Ví dụ:

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      when: always
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: always
    - when: never
~~~

Pipeline chỉ được tạo cho merge request event hoặc branch mặc định. `workflow:rules:when` sử dụng các lựa chọn như `always` và `never`; nó không dùng `on_success` hoặc `on_failure` để phản ứng với trạng thái job, vì pipeline chưa chạy job ở thời điểm này.

Nếu workflow loại pipeline, không có job nào bên trong pipeline được thực thi, kể cả job có `when: always`.

## Stage và phạm vi tác dụng của when

Trong pipeline theo stage mặc định, các job cùng stage thường chạy song song. Stage tiếp theo chỉ bắt đầu sau khi các job ở stage trước hoàn tất theo quy tắc trạng thái của pipeline.

Vì `on_failure` xét lỗi ở stage trước, job xử lý lỗi nên nằm trong stage sau job có thể thất bại:

~~~yaml
stages:
  - test
  - diagnostics
  - release

test_application:
  stage: test
  script:
    - ./ci/test.sh

collect_diagnostics:
  stage: diagnostics
  when: on_failure
  script:
    - ./ci/collect-diagnostics.sh

release_application:
  stage: release
  script:
    - ./ci/release.sh
~~~

Nếu test thất bại, job diagnostics có thể chạy ở stage sau; release dùng mặc định `on_success` nên không chạy khi pipeline đã thất bại. Nếu test thành công, diagnostics không chạy và release có thể tiếp tục.

Không đặt job diagnostics cùng stage với test nếu mục đích là phản ứng với lỗi của test. Các job trong cùng stage không được xem là job ở stage trước của nhau.

## when kết hợp với needs

`needs` tạo quan hệ phụ thuộc trực tiếp giữa các job và cho phép pipeline chạy theo đồ thị thay vì phải chờ toàn bộ stage trước hoàn tất. Job có thể bắt đầu ngay khi các dependency được khai báo đã hoàn tất, kể cả khi job ở stage khác vẫn đang chạy.

Ví dụ:

~~~yaml
stages:
  - build
  - test
  - report

build_app:
  stage: build
  script:
    - ./ci/build.sh

unit_test:
  stage: test
  needs:
    - build_app
  script:
    - ./ci/unit-test.sh

collect_report:
  stage: report
  needs:
    - unit_test
  when: always
  script:
    - ./ci/collect-report.sh
~~~

Ở đây `needs` xác định job nào phải hoàn tất trước job phụ thuộc. `when` tiếp tục thể hiện điều kiện trạng thái của job. Khi dùng DAG, không nên suy luận thời điểm chạy chỉ từ tên stage; cần đọc cả danh sách `needs`, `when` và `allow_failure`.

Đặc biệt, nếu job phụ thuộc có thể thất bại, hãy kiểm tra hành vi của pipeline với cả trường hợp dependency thành công, thất bại và được cho phép thất bại. Với pipeline quan trọng, chạy thử cấu hình DAG trên GitLab instance đang sử dụng trước khi đưa vào quy trình phát hành.

## Mẫu pipeline: kiểm thử, thông báo lỗi và báo cáo cuối

Ví dụ dưới đây kết hợp ba giá trị trong ba mục đích khác nhau:

~~~yaml
stages:
  - prepare
  - test
  - notify
  - report
  - deploy

prepare:
  stage: prepare
  script:
    - ./ci/prepare.sh

test:
  stage: test
  script:
    - mkdir -p reports
    - ./ci/test.sh
  artifacts:
    when: always
    paths:
      - reports/
    expire_in: 1 week

notify_failure:
  stage: notify
  when: on_failure
  script:
    - ./ci/notify-failure.sh

create_summary:
  stage: report
  when: always
  script:
    - ./ci/create-summary.sh

deploy:
  stage: deploy
  when: on_success
  script:
    - ./ci/deploy.sh
~~~

Luồng xử lý:

1. `prepare` chạy trước; nếu thất bại, các job thông thường ở stage sau không chạy.
2. `test` chạy nếu prepare thành công. Log trong `reports/` được upload theo `artifacts:when: always` sau khi job kết thúc.
3. Nếu test thất bại làm pipeline thất bại, `notify_failure` chạy ở stage sau.
4. `create_summary` chạy bất kể trạng thái của các stage trước nếu pipeline còn hoạt động.
5. `deploy` chỉ chạy khi pipeline đạt điều kiện `on_success`; lỗi bắt buộc ở các stage trước ngăn bước deploy.

Trong hệ thống thực tế, script thông báo và báo cáo cần xử lý trường hợp file không tồn tại hoặc dịch vụ thông báo tạm thời không sẵn sàng. Không để lỗi thu thập phụ làm mất thông tin về lỗi gốc của test.

## Lỗi thường gặp và cách khắc phục

### Job thông báo lỗi không chạy

Kiểm tra job có nằm trong stage sau job gây lỗi không. Xác nhận lỗi trước đó không được đánh dấu `allow_failure: true`, rule có thêm job vào pipeline và pipeline chưa bị hủy.

### Job on_failure nằm cùng stage với job test

Job không phản ứng với lỗi của một job chạy song song trong cùng stage. Chuyển job thông báo hoặc diagnostics sang stage sau.

### Job always không chạy khi pipeline thất bại

Kiểm tra pipeline có bị hủy hay không, job có bị loại bởi `rules` hoặc `workflow:rules` không, Runner có nhận job không và các dependency `needs` có hoàn tất theo cấu hình không. `always` không vượt qua mọi điều kiện vận hành.

### Job deploy vẫn chạy dù một test thất bại

Kiểm tra test có `allow_failure: true` không, rule có đặt `when: always` không và deploy có phụ thuộc đúng vào job kiểm thử không. Với bước phát hành bắt buộc phải qua test, giữ `allow_failure: false` và dùng điều kiện `on_success` phù hợp.

### Nhầm artifacts:when với job when

`artifacts:when: always` chỉ upload file sau job; nó không làm job chạy khi stage trước thất bại. Nếu cần một job thu thập riêng chạy sau lỗi, tạo job ở stage sau với job-level `when: on_failure` hoặc `always`.

### Workflow loại pipeline

Nếu `workflow:rules` không cho tạo pipeline, job-level `when` không có cơ hội được áp dụng. Kiểm tra điều kiện workflow trước khi điều tra từng job.

### DAG chạy khác thứ tự stage dự kiến

Kiểm tra `needs` và các dependency được khai báo. Job có thể chạy sớm hơn các job khác trong stage trước khi tất cả stage hoàn tất. Đặt dependency rõ ràng và thử các nhánh thành công/thất bại.

## Quy trình chọn when

Khi thiết kế một job, hãy trả lời theo thứ tự:

1. Job có cần chạy theo luồng thành công thông thường không? Dùng `on_success` hoặc để mặc định.
2. Job chỉ cần chạy khi stage trước thất bại? Dùng `on_failure` và đặt job ở stage sau.
3. Job cần chạy trong cả hai trường hợp pass/fail? Dùng `always`, nếu pipeline còn hoạt động và các điều kiện khác cho phép.
4. Job chỉ áp dụng cho một branch, tag hoặc pipeline source? Dùng `rules` để kiểm soát việc thêm job; khai báo `when` trong rule nếu hành vi thay đổi theo điều kiện.
5. Bạn đang muốn lưu file sau job thay vì chạy một job? Dùng `artifacts:when`.
6. Bạn đang muốn ngăn hoặc cho phép tạo toàn bộ pipeline? Dùng `workflow:rules`.
7. Job có `needs` không? Kiểm tra đồ thị phụ thuộc và thử các trạng thái của dependency.
8. Lỗi của job trước có được cho phép không? Kiểm tra `allow_failure` trước khi mong đợi `on_failure` được kích hoạt.

## Ghi nhớ

- Job-level `when` mặc định là `on_success`.
- `on_success` chạy theo luồng thành công; `on_failure` phản ứng với lỗi ở stage trước; `always` chạy bất kể trạng thái thành công/thất bại của stage trước.
- Job `on_failure` cần nằm ở stage sau job có thể thất bại; job cùng stage không xử lý lỗi của nhau theo cơ chế này.
- Lỗi có `allow_failure: true` được chấp nhận và không kích hoạt `on_failure` chỉ vì lỗi đó.
- `rules:when` có thể ghi đè `when` ở cấp job cho rule khớp; rules được xét theo thứ tự và dừng ở rule đầu tiên khớp.
- `artifacts:when` điều khiển upload file, không điều khiển việc chạy job.
- `workflow:rules` điều khiển việc tạo pipeline; `when: always` ở job không thể tạo lại pipeline đã bị workflow loại bỏ.
- `needs` thay đổi đồ thị phụ thuộc và thời điểm job có thể bắt đầu; hãy kiểm tra cùng `when` và `allow_failure`.

## Câu hỏi tự kiểm tra

1. Nếu không khai báo `when` trong job, GitLab dùng giá trị nào và điều kiện chạy ra sao?
2. Vì sao job `on_failure` cần nằm ở stage sau job kiểm thử?
3. Một job test thất bại với `allow_failure: true`. Job `on_failure` ở stage sau có chạy chỉ vì lỗi đó không? Vì sao?
4. `when: always` ở cấp job khác `artifacts:when: always` ở điểm nào?
5. `workflow:rules` có thể ngăn một job `when: always` chạy như thế nào?
6. Khi thêm `needs` vào pipeline, vì sao không thể chỉ nhìn thứ tự stage để dự đoán lúc job bắt đầu?

