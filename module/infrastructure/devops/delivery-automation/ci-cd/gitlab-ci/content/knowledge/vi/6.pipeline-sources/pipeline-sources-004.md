# Pipeline theo lịch và ngữ cảnh danh tính người sở hữu

## Mục tiêu

Sau bài này, bạn có thể tạo một pipeline chạy theo lịch bằng cron, cấu hình job chỉ chạy khi nguồn kích hoạt là schedule và xác định danh tính người mà GitLab dùng làm ngữ cảnh quyền thực thi. Bạn cũng sẽ biết cách kiểm tra lịch chạy, xử lý khi schedule ngừng hoạt động và quản lý biến cấu hình an toàn.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`. Ngoài các pipeline được tạo khi push hoặc tạo merge request, GitLab còn hỗ trợ pipeline schedule để tự động chạy kiểm tra định kỳ, tổng hợp báo cáo hoặc thực hiện công việc bảo trì.

## Pipeline schedule là gì?

Pipeline schedule là một lịch chạy pipeline được cấu hình trong project GitLab. Thay vì đợi một commit mới, GitLab dùng biểu thức cron và múi giờ đã chọn để xác định thời điểm tạo pipeline. Lịch gắn với một nhánh hoặc tag đích và có thể có các biến riêng.

Ví dụ về biểu thức cron:

| Biểu thức | Lịch chạy dự kiến |
| --- | --- |
| `0 2 * * *` | Mỗi ngày lúc 02:00. |
| `0 2 * * 1-5` | Từ thứ Hai đến thứ Sáu lúc 02:00. |
| `30 6 * * 1` | Mỗi thứ Hai lúc 06:30. |
| `0 0 1 * *` | Ngày đầu tiên mỗi tháng lúc 00:00. |

Biểu thức cron tiêu chuẩn gồm năm trường theo thứ tự phút, giờ, ngày trong tháng, tháng và ngày trong tuần. Hãy chọn múi giờ rõ ràng trong cấu hình schedule và kiểm tra thời điểm chạy kế tiếp mà GitLab hiển thị. Múi giờ ảnh hưởng trực tiếp tới thời điểm pipeline được tạo; đừng mặc định giờ cron là giờ địa phương trên máy của bạn.

Pipeline schedule hữu ích cho các công việc không cần chờ thay đổi mã nguồn, chẳng hạn chạy kiểm thử hồi quy ban đêm, quét dependency định kỳ, tạo báo cáo hoặc kiểm tra tình trạng hệ thống.

## Tạo lịch chạy trong GitLab

Trong project, mở **Build > Pipeline schedules** rồi tạo schedule mới. Tùy phiên bản GitLab, tên mục có thể hiển thị là **CI/CD > Schedules**. Cấu hình các thông tin chính:

1. **Description:** đặt tên dễ hiểu, ví dụ `Nightly regression tests`.
2. **Interval pattern:** nhập biểu thức cron, ví dụ `0 2 * * 1-5`.
3. **Cron timezone:** chọn múi giờ mong muốn và kiểm tra lần chạy tiếp theo.
4. **Target branch or tag:** chọn ref mà pipeline sẽ sử dụng. Lịch chạy trên ref này, vì vậy hãy kiểm tra ref có chứa phiên bản `.gitlab-ci.yml` mong muốn.
5. **Inputs hoặc Variables:** truyền các giá trị cấu hình cần thiết nếu project sử dụng chúng.
6. **Owner:** người tạo schedule ban đầu trở thành chủ sở hữu lịch. Xác nhận tài khoản này có quyền cần thiết trên project và ref đích.

Lưu schedule và kiểm tra trạng thái, thời điểm chạy kế tiếp. Bạn cũng có thể chạy lịch thủ công từ giao diện để kiểm tra cấu hình mà không phải chờ đến thời điểm cron tiếp theo.

## Nhận diện nguồn pipeline bằng `CI_PIPELINE_SOURCE`

GitLab cung cấp biến predefined `CI_PIPELINE_SOURCE` để cho biết pipeline được tạo từ nguồn nào. Với pipeline schedule, giá trị của biến này là `schedule`. Các giá trị thường gặp khác gồm `push`, `merge_request_event`, `web`, `api`, `trigger` và `parent_pipeline`.

Bạn có thể dùng biến này trong `workflow: rules` để quyết định nguồn nào được phép tạo pipeline, và trong `rules` của từng job để quyết định job nào xuất hiện trong pipeline.

Ví dụ sau cho phép pipeline được tạo từ push và schedule, đồng thời tách job kiểm tra theo lịch khỏi job kiểm tra commit:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - if: '$CI_PIPELINE_SOURCE == "push"'
    - when: never

stages:
  - verify
  - report

scheduled_audit:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
  script:
    - echo "Source: $CI_PIPELINE_SOURCE"
    - echo "Schedule owner context: $GITLAB_USER_LOGIN"
    - npm ci
    - npm run audit

push_tests:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push"'
  script:
    - npm ci
    - npm test

scheduled_report:
  stage: report
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
  script:
    - echo "Generate scheduled report"
```

Trong ví dụ:

- `workflow: rules` kiểm soát pipeline có được tạo cho nguồn schedule hoặc push hay không. Quy tắc `when: never` ở cuối loại các nguồn không được liệt kê.
- `scheduled_audit` và `scheduled_report` chỉ xuất hiện trong pipeline có `CI_PIPELINE_SOURCE` là `schedule`.
- `push_tests` chỉ xuất hiện trong pipeline được tạo từ push.
- `GITLAB_USER_LOGIN` giúp quan sát tài khoản gắn với lần chạy trong log. Không dùng một dòng log làm căn cứ duy nhất để quyết định quyền truy cập; hãy kiểm tra owner của schedule và quyền thành viên trong project.

Nếu `workflow: rules` không cho phép nguồn `schedule`, GitLab có thể không tạo pipeline theo lịch. Nếu pipeline được phép tạo nhưng `rules` của job không khớp, job đó sẽ không được thêm vào pipeline. Khi điều tra schedule, hãy kiểm tra cả hai lớp điều kiện.

## Danh tính của schedule owner ảnh hưởng thế nào?

Điểm quan trọng của pipeline schedule là lịch có một **owner**. Pipeline được chạy theo quyền của người sở hữu schedule. Người này có thể khác tác giả commit mới nhất, người xem pipeline hoặc người đã đăng nhập vào giao diện tại thời điểm pipeline chạy.

Ví dụ, một Maintainer tạo schedule chạy mỗi đêm trên nhánh `main`. Sau đó, một Developer push commit mới lên `main`. Khi schedule tới thời điểm chạy, pipeline dùng cấu hình tại ref đích và ngữ cảnh quyền của schedule owner; nó không tự chuyển sang chạy bằng quyền của tác giả commit vừa push.

Ngữ cảnh owner có ý nghĩa khi pipeline cần truy cập tài nguyên chịu kiểm soát quyền, chẳng hạn ref được bảo vệ, biến CI/CD được bảo vệ hoặc môi trường triển khai được bảo vệ. Nếu owner không có quyền phù hợp, một job có thể không truy cập được tài nguyên hoặc thao tác triển khai có thể bị từ chối. Quyền cụ thể còn phụ thuộc cấu hình bảo vệ của project và môi trường.

Vì vậy, khi tạo schedule cho công việc quan trọng:

- Dùng một tài khoản có quyền phù hợp và được duy trì membership trong project.
- Chọn đúng branch hoặc tag đích; nếu ref được bảo vệ, xác nhận owner đáp ứng chính sách quyền của ref đó.
- Với job triển khai, kiểm tra quyền được phép deploy tới protected environment và các quy tắc phê duyệt liên quan.
- Theo dõi trạng thái owner và schedule sau khi có thay đổi nhân sự hoặc quyền truy cập.

Nếu owner bị block hoặc mất quyền truy cập project, schedule có thể trở nên inactive hoặc không tiếp tục chạy như dự kiến. Khi đó, Maintainer hoặc Owner của project cần kiểm tra lịch và nhận quyền sở hữu (Take ownership) nếu phù hợp với chính sách nội bộ. Sau khi chuyển owner, kiểm tra lại quyền trên ref, biến được bảo vệ và môi trường đích vì ngữ cảnh quyền thực thi đã thay đổi.

## Biến cấu hình của schedule

Schedule có thể mang các biến riêng để thay đổi hành vi của pipeline mà không cần sửa `.gitlab-ci.yml`. Ví dụ, bạn có thể tạo biến `AUDIT_SCOPE` với giá trị `dependencies` để job quét dependency, hoặc `REPORT_FORMAT` với giá trị `json` để chọn định dạng báo cáo.

```yaml
scheduled_audit:
  stage: verify
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
  script:
    - echo "Audit scope: $AUDIT_SCOPE"
    - npm ci
    - npm run audit -- --scope "$AUDIT_SCOPE"
```

Khai báo `AUDIT_SCOPE` trong phần Variables của schedule. Như vậy, cùng một cấu hình pipeline có thể chạy các phạm vi kiểm tra khác nhau theo từng lịch. Hãy đặt tên biến rõ ràng, ghi mô tả và cung cấp giá trị mặc định phù hợp nếu job có thể được chạy từ nhiều nguồn.

Không lưu token, mật khẩu hoặc khóa truy cập dưới dạng giá trị văn bản thông thường trong schedule. Dùng CI/CD variables ở cấp project hoặc group với các thuộc tính bảo vệ phù hợp như masked/hidden và protected. Chỉ cấp quyền đọc secret cho job thực sự cần chúng; protected variables chỉ khả dụng khi pipeline chạy trên ref được bảo vệ theo cấu hình GitLab.

## Phân biệt schedule với các nguồn kích hoạt khác

| Nguồn | `CI_PIPELINE_SOURCE` | Khi nào thường dùng? |
| --- | --- | --- |
| Push | `push` | Kiểm tra thay đổi sau khi commit được push lên branch hoặc tag. |
| Merge request | `merge_request_event` | Kiểm tra thay đổi trong quy trình merge request. |
| Schedule | `schedule` | Chạy định kỳ theo cron, kể cả khi không có commit mới. |
| Web | `web` | Người dùng chủ động tạo pipeline từ giao diện GitLab. |
| API | `api` | Hệ thống hoặc script gọi API tạo pipeline. |
| Trigger token | `trigger` | Pipeline được kích hoạt bằng trigger token. |

Không nên giả định mọi pipeline chạy trên `main` đều là pipeline push. Cùng một branch có thể nhận pipeline từ push, schedule, web hoặc API. Nếu job chỉ nên chạy theo lịch, hãy kiểm tra `CI_PIPELINE_SOURCE` thay vì kiểm tra riêng tên branch.

## Điều tra khi schedule không chạy

Khi đến thời điểm dự kiến nhưng không thấy pipeline, kiểm tra theo thứ tự:

1. **Schedule đang hoạt động:** xác nhận lịch chưa bị pause và thời điểm chạy kế tiếp đã tới.
2. **Cron và timezone:** kiểm tra năm trường cron, múi giờ và thời điểm kế tiếp mà GitLab hiển thị.
3. **Ref đích:** xác nhận branch/tag còn tồn tại và chứa cấu hình `.gitlab-ci.yml` mong muốn.
4. **Owner:** xác nhận tài khoản sở hữu lịch vẫn hoạt động, còn quyền truy cập project và có quyền cần thiết trên ref đích.
5. **Workflow rules:** xác nhận `workflow: rules` cho phép `CI_PIPELINE_SOURCE == "schedule"`.
6. **Job rules:** xác nhận các job cần chạy có quy tắc phù hợp với nguồn `schedule`.
7. **Runner và log:** nếu pipeline đã được tạo nhưng job `pending`, kiểm tra runner, tag và trạng thái runner; nếu job `failed`, đọc log để xác định lỗi.

| Hiện tượng | Hướng kiểm tra |
| --- | --- |
| Không có pipeline mới | Kiểm tra lịch có active không, cron/timezone, owner, ref đích và `workflow: rules`. |
| Pipeline có nhưng thiếu job định kỳ | Kiểm tra `rules` của job có so sánh đúng với `schedule` không. |
| Job không truy cập được protected variable | Kiểm tra ref pipeline có được bảo vệ và biến có đúng phạm vi project/group hay không. |
| Deploy job bị từ chối | Kiểm tra owner/ngữ cảnh quyền, protected environment, quyền deploy và quy trình phê duyệt. |
| Pipeline được tạo nhưng job `pending` | Kiểm tra runner có hoạt động và đáp ứng tag của job không. |
| Schedule dừng sau thay đổi thành viên | Kiểm tra owner có còn là thành viên project và chuyển quyền sở hữu nếu cần. |

## Bài thực hành

1. Tạo một schedule chạy mỗi ngày trên branch thử nghiệm, chọn timezone rõ ràng và đặt mô tả `Daily audit`.
2. Thêm job `scheduled_audit` với rule `if: '$CI_PIPELINE_SOURCE == "schedule"'` và cho job in ra nguồn pipeline cùng phạm vi audit.
3. Thêm job `push_tests` chỉ chạy khi nguồn là `push`; commit và push thay đổi để quan sát hai loại pipeline có tập job khác nhau.
4. Thêm biến `AUDIT_SCOPE` vào schedule, chạy lịch thủ công và xác nhận job nhận đúng giá trị.
5. Mở thông tin schedule để xác nhận owner. Kiểm tra owner có quyền cần thiết trên branch đích và hiểu tác động nếu quyền của owner thay đổi.
6. Tạm pause rồi bật lại schedule để quan sát trạng thái lịch và lần chạy tiếp theo.

Khi hoàn thành, bạn đã có thể tổ chức công việc định kỳ bằng GitLab CI/CD và kiểm soát nguồn pipeline bằng rules. Hãy xem schedule owner như một phần của cấu hình vận hành: quyền của tài khoản đó ảnh hưởng đến tài nguyên mà pipeline có thể sử dụng, vì vậy cần duy trì owner phù hợp và kiểm tra lại khi quyền truy cập thay đổi.
