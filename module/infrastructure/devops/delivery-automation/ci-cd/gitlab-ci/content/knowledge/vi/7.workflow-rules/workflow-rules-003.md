# Thứ tự đánh giá và điều kiện khớp đầu tiên

GitLab CI/CD dùng **workflow:rules** để quyết định một pipeline có được tạo hay không và dùng **rules** trong từng job để quyết định job đó có được đưa vào pipeline hay không. Cả hai đều đánh giá danh sách điều kiện theo thứ tự từ trên xuống. Khi gặp rule đầu tiên khớp, GitLab áp dụng kết quả của rule đó và dừng đánh giá danh sách.

Quy tắc này ảnh hưởng trực tiếp đến việc pipeline chạy cho push, merge request, tag hoặc lịch định kỳ. Nếu đặt một điều kiện rộng ở trên điều kiện cụ thể, rule rộng có thể khớp trước và khiến các rule bên dưới không bao giờ được xét. Bài này giúp bạn đọc thứ tự đánh giá, thiết kế điều kiện có chủ đích và kiểm tra những trường hợp pipeline được tạo hoặc bị loại bỏ.

## 1. Hai cấp quyết định: pipeline và job

Quá trình tạo pipeline có hai cấp:

1. GitLab đánh giá **workflow:rules** trước. Nếu không có rule nào cho phép tạo pipeline, pipeline không được tạo và không có job nào để đánh giá tiếp.
2. Nếu pipeline được phép tạo, GitLab đánh giá **rules** của từng job. Mỗi job có danh sách rule riêng; job được thêm vào pipeline hoặc bị loại khỏi pipeline tùy kết quả khớp đầu tiên.

| Cấu hình | Câu hỏi được quyết định | Phạm vi |
|---|---|---|
| workflow:rules | Có tạo pipeline cho sự kiện này không? | Toàn bộ pipeline |
| rules trong job | Job cụ thể có xuất hiện trong pipeline không và chạy theo điều kiện nào? | Một job |

workflow:rules không thể buộc một job xuất hiện nếu rule của job loại job đó. Tương tự, rule của một job không thể tạo pipeline khi workflow:rules đã từ chối sự kiện. Vì vậy, hãy xác định nguồn pipeline được chấp nhận trước, rồi mới thiết kế điều kiện cho từng job.

## 2. Cách GitLab đánh giá danh sách rules

GitLab đọc các rule theo thứ tự khai báo. Mỗi rule có thể chứa một hoặc nhiều điều kiện như if, changes và exists. Khi một rule có nhiều điều kiện, tất cả điều kiện trong rule đó phải đúng thì rule mới khớp. Có thể hiểu:

- Các điều kiện trong cùng một rule kết hợp theo **AND**.
- Các rule khác nhau được xét lần lượt; rule đầu tiên khớp quyết định kết quả.
- Nếu rule khớp có when, allow_failure, variables hoặc thuộc tính hỗ trợ khác, GitLab áp dụng các giá trị đó cho job.
- Nếu không có rule nào khớp, job không được thêm vào pipeline.

Ví dụ, hai điều kiện if và changes trong cùng rule phải cùng đúng:

~~~yaml
run_frontend_tests:
  stage: test
  script:
    - npm ci
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - "frontend/**/*"
          - "package-lock.json"
~~~

Job chỉ được đưa vào pipeline merge request khi thay đổi có liên quan đến các đường dẫn đã khai báo. Nếu pipeline không phải merge request hoặc không có đường dẫn nào khớp, rule này không khớp và job bị loại vì không có rule tiếp theo.

Ngược lại, nhiều rule là các lựa chọn có thứ tự. Ví dụ:

~~~yaml
deploy_preview:
  script:
    - ./scripts/deploy-preview.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
      when: never
    - if: '$CI_COMMIT_BRANCH'
      when: on_success
~~~

Với nhánh main, rule đầu tiên khớp và job bị loại. GitLab không bỏ qua rule when: never để thử rule thứ hai. Với nhánh khác, rule đầu tiên không khớp, rule thứ hai khớp và job được đưa vào pipeline.

## 3. Ý nghĩa của rule khớp đầu tiên

Thuộc tính when mô tả cách job được thực hiện khi rule khớp. Một số giá trị thường gặp:

| when | Ý nghĩa trong job |
|---|---|
| on_success | Chạy khi các job cần thiết trước đó thành công. Đây là mặc định thông thường. |
| manual | Tạo job chờ người dùng kích hoạt thủ công. |
| always | Chạy bất kể trạng thái thành công hay thất bại của các job trước, tùy quan hệ phụ thuộc. |
| on_failure | Chạy khi một job cần thiết trước đó thất bại. |
| never | Không đưa job vào pipeline nếu rule này là rule khớp đầu tiên. |
| delayed | Trì hoãn job theo khoảng thời gian cấu hình bằng start_in. |

Với **workflow:rules**, when chỉ dùng always hoặc never: always cho phép tạo pipeline và never từ chối tạo pipeline. Không dùng manual, delayed, on_success hoặc on_failure trong workflow rules.

allow_failure cũng có thể được đặt trong một rule của job. Hãy khai báo tường minh khi dùng job thủ công để người đọc biết pipeline có bị xem là thất bại nếu job đó không chạy hoặc thất bại hay không:

~~~yaml
review_deployment:
  script:
    - ./scripts/deploy-review.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      when: manual
      allow_failure: true
    - when: never
~~~

Trong ví dụ này, job thủ công chỉ xuất hiện trong pipeline merge request. Rule cuối loại job khỏi các trường hợp còn lại. allow_failure: true làm cho kết quả thất bại hoặc việc không thực hiện job thủ công không chặn pipeline theo cách của một job bắt buộc.

## 4. Phân biệt thứ tự workflow và thứ tự job rules

Xét cấu hình rút gọn sau:

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == "main"'
    - when: never

stages:
  - test
  - deploy

test:
  stage: test
  script:
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == "main"'
    - when: never

deploy:
  stage: deploy
  script:
    - ./scripts/deploy.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
      when: manual
      allow_failure: false
    - when: never
~~~

Đối với merge request, rule đầu của workflow khớp nên pipeline được tạo. Job test cũng khớp rule đầu nên được thêm vào. Job deploy không khớp rule nhánh main; rule cuối khớp và loại job.

Đối với push lên main, rule đầu của workflow không khớp, rule thứ hai khớp nên pipeline được tạo. Job test khớp rule thứ hai. Job deploy khớp rule đầu tiên và xuất hiện dưới dạng manual, yêu cầu người dùng kích hoạt. Các job khác không có trong ví dụ.

Đối với push lên nhánh khác, không rule workflow nào trong hai rule đầu khớp, nên rule when: never cuối cùng từ chối pipeline. Không có job nào được tạo. Điều này cho thấy job rules chỉ được xét sau khi workflow cho phép pipeline.

## 5. Sắp xếp rule cụ thể trước rule tổng quát

Một lỗi thường gặp là đặt rule tổng quát ở trên rule ngoại lệ:

~~~yaml
test:
  script:
    - npm test
  rules:
    - if: '$CI_COMMIT_BRANCH'
    - if: '$CI_COMMIT_BRANCH == "main"'
      when: manual
~~~

Điều kiện đầu tiên đúng với mọi nhánh có tên, kể cả main. Vì vậy rule thứ hai không bao giờ được xét; job trên main chạy theo mặc định on_success thay vì chờ thủ công.

Hãy đổi thứ tự:

~~~yaml
test:
  script:
    - npm test
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
      when: manual
      allow_failure: false
    - if: '$CI_COMMIT_BRANCH'
      when: on_success
    - when: never
~~~

Giờ đây nhánh main khớp rule đầu tiên và yêu cầu thao tác thủ công. Các nhánh khác khớp rule thứ hai và chạy tự động. Trường hợp không có branch, chẳng hạn pipeline tag, không khớp hai rule đầu nên bị loại bởi rule cuối.

Một nguyên tắc hữu ích là đặt các ngoại lệ hẹp trước, điều kiện cụ thể kế tiếp và điều kiện bao quát ở cuối. Nếu muốn từ chối một trường hợp, đặt rule when: never cho trường hợp đó trước rule tổng quát có thể cho phép chạy.

## 6. Kết hợp if, changes và exists

Ba điều kiện thường dùng giúp giới hạn job theo nguồn pipeline và nội dung repository:

- **if** kiểm tra biến predefined hoặc biến tùy chỉnh bằng biểu thức. Ví dụ: CI_PIPELINE_SOURCE == "push", CI_COMMIT_BRANCH == "main" hoặc hai điều kiện kết hợp với &&.
- **changes** kiểm tra các đường dẫn có thay đổi trong phạm vi so sánh của pipeline. Có thể dùng paths để liệt kê file hoặc mẫu đường dẫn.
- **exists** kiểm tra đường dẫn đã khai báo có tồn tại trong repository tại ref đang được xét hay không.

Ví dụ một job kiểm tra Docker chỉ xuất hiện khi pipeline merge request có thay đổi liên quan và repository có Dockerfile:

~~~yaml
docker_validation:
  stage: test
  script:
    - docker build -t app:test .
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        paths:
          - "Dockerfile"
          - "docker/**/*"
      exists:
        - "Dockerfile"
    - when: never
~~~

Rule đầu tiên yêu cầu đồng thời ba điều kiện: nguồn là merge request, một trong các đường dẫn thay đổi và Dockerfile tồn tại. Nếu thiếu bất kỳ điều kiện nào, rule không khớp và rule cuối loại job.

Chú ý với rules:changes: ở pipeline merge request, GitLab so sánh thay đổi với target branch; trong pipeline push, GitLab so sánh với commit trước. Với một số nguồn pipeline không có push event để so sánh, changes có thể được đánh giá là đúng. Nếu cần so sánh với một ref cố định, xem xét dùng compare_to và xác thực kết quả bằng CI Lint cùng pipeline thử nghiệm.

## 7. Điều khiển nguồn pipeline bằng workflow:rules

Một repository có thể tạo pipeline từ nhiều sự kiện: push, merge request, tag, schedule, web hoặc API. Nếu workflow không được thiết kế rõ, một lần push lên nhánh đang có merge request có thể tạo cả branch pipeline và merge request pipeline.

Ví dụ sau chỉ cho phép merge request, schedule, push lên nhánh hoặc tag. Khi một nhánh đã có merge request mở, branch pipeline được tạo từ sự kiện push bị từ chối để tránh chạy trùng với merge request pipeline:

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - when: never
~~~

Thứ tự rất quan trọng:

1. Merge request được cho phép ngay ở rule đầu.
2. Schedule được cho phép ở rule thứ hai.
3. Push vào branch có merge request đang mở khớp rule từ chối.
4. Push vào branch không có merge request khớp rule cho phép branch pipeline.
5. Push tag khớp rule cho phép tag pipeline.
6. Mọi nguồn khác bị rule cuối từ chối.

Rule từ chối branch pipeline phải đứng sau rule merge request. Nếu đặt điều kiện nhánh có merge request lên trước, một số ngữ cảnh có thể bị chặn ngoài ý muốn. Ví dụ cũng giới hạn rõ nguồn được chấp nhận; nếu dự án cần pipeline từ web, API hoặc trigger, hãy thêm rule cho nguồn đó trước rule when: never cuối cùng.

## 8. Bảng kiểm tra các trường hợp

Với workflow ở phần trước, có thể dự đoán kết quả như sau:

| Sự kiện | Điều kiện liên quan | Kết quả workflow |
|---|---|---|
| Tạo hoặc cập nhật merge request | CI_PIPELINE_SOURCE là merge_request_event | Cho phép pipeline tại rule đầu |
| Chạy pipeline theo lịch | CI_PIPELINE_SOURCE là schedule | Cho phép pipeline tại rule thứ hai |
| Push branch có merge request mở | Branch và CI_OPEN_MERGE_REQUESTS đều có giá trị | Từ chối branch pipeline tại rule thứ ba |
| Push branch chưa có merge request | Có branch, CI_OPEN_MERGE_REQUESTS rỗng | Cho phép tại rule thứ tư |
| Push tag | Có CI_COMMIT_TAG, không có branch | Cho phép tại rule thứ năm |
| Chạy pipeline từ giao diện hoặc API | Nguồn là web hoặc api | Không có rule cho phép, nên bị từ chối |

Các biến như CI_PIPELINE_SOURCE, CI_COMMIT_BRANCH, CI_COMMIT_TAG, CI_OPEN_MERGE_REQUESTS và CI_DEFAULT_BRANCH giúp phân biệt ngữ cảnh. Không phải biến nào cũng có giá trị trong mọi loại pipeline: ví dụ tag pipeline không có CI_COMMIT_BRANCH, còn merge request pipeline dùng nguồn merge_request_event. Hãy kiểm tra biến phù hợp với loại pipeline thay vì giả định mọi biến đều tồn tại.

## 9. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Pipeline không được tạo | Không rule workflow nào khớp hoặc một rule when: never khớp trước rule cho phép. | Kiểm tra nguồn pipeline, biến và thứ tự rule; thêm rule cho nguồn cần hỗ trợ. |
| Job không xuất hiện dù pipeline đã chạy | Không rule job nào khớp hoặc rule đầu tiên loại job. | Kiểm tra từng điều kiện của job và kết quả khớp đầu tiên. |
| Job chạy tự động dù mong đợi manual | Một rule tổng quát khớp trước rule manual. | Đưa điều kiện manual cụ thể lên trên điều kiện tổng quát. |
| Push tạo hai pipeline cho cùng commit | Workflow cho phép cả branch pipeline và merge request pipeline. | Thiết kế workflow theo nguồn và xử lý branch có merge request đang mở. |
| Job chạy khi không có file liên quan | changes được dùng trong nguồn pipeline có quy tắc so sánh khác dự kiến hoặc thiếu compare_to. | Kiểm tra nguồn pipeline và xác định ref so sánh rõ ràng khi cần. |
| Job bị bỏ qua dù một điều kiện đúng | Các điều kiện khác trong cùng rule không đúng. | Nhớ rằng if, changes và exists trong một rule phải cùng khớp. |

Không nên trộn only/except với rules trong cùng một thiết kế pipeline nếu không có lý do rõ ràng. Hai cơ chế có cách đánh giá khác nhau và có thể khiến người đọc khó dự đoán job nào được tạo. Ưu tiên thống nhất cách viết bằng rules để điều kiện nằm gần nhau và dễ kiểm tra thứ tự.

## 10. Kiểm tra cấu hình và thực hành

Trước khi push thay đổi workflow hoặc job rules, hãy dùng CI Lint trong GitLab để kiểm tra cú pháp và cấu trúc. Sau đó thử từng ngữ cảnh bằng pipeline tương ứng: merge request, push branch, push tag và schedule. Đối chiếu danh sách pipeline, job được tạo, job bị loại và thuộc tính manual.

Thực hành với repository thử nghiệm:

1. Viết workflow cho phép merge request và push branch, sau đó thêm rule từ chối branch pipeline khi branch đã có merge request mở.
2. Tạo job kiểm thử chỉ chạy cho merge request khi thư mục src/ hoặc test/ thay đổi.
3. Tạo job deploy thủ công chỉ cho tag được bảo vệ.
4. Cố ý đặt rule tổng quát lên đầu, quan sát kết quả, rồi chuyển rule cụ thể lên trước để so sánh.
5. Thêm một nguồn pipeline mới như schedule hoặc API và xác định vị trí rule để cho phép nguồn đó.

Khi đánh giá kết quả, hãy trả lời ba câu hỏi: pipeline có được tạo không, job nào được thêm vào pipeline, và rule đầu tiên nào quyết định hành vi của từng job? Nếu trả lời được ba câu hỏi đó, bạn có thể dự đoán và gỡ lỗi phần lớn vấn đề liên quan đến thứ tự workflow:rules và rules.

## 11. Tự kiểm tra

- [ ] Tôi phân biệt được quyết định tạo pipeline của workflow:rules và quyết định thêm job của rules.
- [ ] Tôi hiểu GitLab dừng tại rule đầu tiên khớp.
- [ ] Tôi biết các điều kiện trong cùng một rule kết hợp theo AND.
- [ ] Tôi biết when: never là kết quả của rule khớp, không phải lệnh để thử rule kế tiếp.
- [ ] Tôi sắp xếp điều kiện cụ thể trước điều kiện tổng quát.
- [ ] Tôi biết cách dùng if, changes và exists trong cùng một rule.
- [ ] Tôi đã kiểm tra các nguồn pipeline cần hỗ trợ bằng CI Lint và pipeline thử nghiệm.
