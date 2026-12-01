# Phạm vi instance, group và project runner

GitLab Runner là thành phần nhận job từ GitLab và thực thi các lệnh được khai báo trong `.gitlab-ci.yml`. Trước khi runner nhận một job, GitLab phải xác định runner đó có được phép phục vụ project chứa pipeline hay không. Phạm vi runner (runner scope) trả lời câu hỏi này: runner được dùng ở cấp toàn GitLab instance, trong một group hay cho các project cụ thể.

Bài học thuộc chương **Runner** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai; đồng thời quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn. Chọn đúng phạm vi runner giúp dùng chung hạ tầng hợp lý, kiểm soát quyền thực thi và giới hạn rủi ro giữa các project.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt instance runner, group runner và project runner.
- Xác định project nào có thể sử dụng từng loại runner.
- Chọn phạm vi phù hợp với mức độ dùng chung, nhu cầu cô lập và quyền quản trị.
- Phân biệt runner scope với executor, tag và trạng thái protected.
- Đăng ký runner ở đúng cấp và kiểm tra runner có đủ điều kiện nhận job.
- Xử lý các tình huống runner không xuất hiện, không nhận job hoặc được chia sẻ quá rộng.

## 1. Runner scope và khả năng nhận job

Một runner có hai phần cần phân biệt:

- **Phạm vi (scope)** xác định project hoặc nhóm project nào được phép sử dụng runner.
- **Cấu hình thực thi** xác định runner chạy job bằng cách nào, chẳng hạn Docker executor hoặc Shell executor.

Phạm vi không quyết định job chạy trong container hay trên máy chủ. Tương tự, việc runner được phép phục vụ project không có nghĩa runner sẽ nhận mọi job của project đó. Job còn phải đáp ứng các điều kiện như tag, tùy chọn nhận job không tag, trạng thái runner, giới hạn concurrency và cấu hình protected.

GitLab cung cấp ba phạm vi phổ biến:

| Loại runner | Phạm vi phục vụ | Ai thường quản lý |
| --- | --- | --- |
| Instance runner | Có thể phục vụ các project trong toàn bộ GitLab instance, theo chính sách bật/tắt hoặc giới hạn của quản trị viên | Quản trị viên GitLab instance |
| Group runner | Phục vụ các project trong group đã gắn runner và các subgroup thuộc group đó | Người quản lý group có quyền phù hợp |
| Project runner | Được gán cho một project cụ thể; có thể được gán thêm cho project khác nếu cấu hình và quyền cho phép | Người quản lý project có quyền phù hợp |

Hãy xem phạm vi như ranh giới chia sẻ hạ tầng. Phạm vi càng rộng thì càng nhiều project có thể dùng runner; vì vậy, việc kiểm soát ai có thể đưa mã nguồn vào các job chạy trên runner đó càng quan trọng.

## 2. Instance runner

Instance runner được quản lý ở cấp GitLab instance. Khi được bật và không bị giới hạn thêm, nó có thể nhận job từ nhiều project trong instance, kể cả project thuộc các group khác nhau. Đây là lựa chọn phù hợp khi tổ chức có một nhóm vận hành CI tập trung và muốn cung cấp năng lực chạy job dùng chung.

Ví dụ, một tổ chức có các group `platform`, `payments` và `web-apps`. Quản trị viên vận hành một pool instance runner dùng cho các job lint, unit test hoặc kiểm tra tài liệu có yêu cầu môi trường tương tự. Các project được phép sử dụng instance runner có thể gửi job tới pool này.

**Ưu điểm:**

- Tập trung cài đặt, nâng cấp, giám sát và quản lý năng lực runner.
- Tái sử dụng tài nguyên cho nhiều project, giúp giảm số máy runner phải vận hành.
- Dễ chuẩn hóa image, công cụ và chính sách thực thi cho các tác vụ phổ biến.

**Điểm cần kiểm soát:**

- Runner có phạm vi rộng có thể thực thi mã từ nhiều project với mức độ tin cậy khác nhau.
- Một project có thể tiêu thụ tài nguyên làm tăng thời gian chờ của project khác nếu pool không đủ capacity.
- Cấu hình sai hoặc quyền truy cập quá rộng có thể tạo đường thực thi xuyên nhiều nhóm.

Vì vậy, instance runner nên dùng cho các workload có mức độ tin cậy và yêu cầu bảo mật phù hợp. Với job có quyền truy cập môi trường nhạy cảm hoặc secrets phát hành, hãy xem xét runner chuyên biệt, giới hạn project được phép sử dụng và cấu hình protected phù hợp.

## 3. Group runner

Group runner được gắn với một GitLab group. Runner có thể phục vụ các project trong group đó và các subgroup trực thuộc, theo chính sách và trạng thái cho phép. Đây là lựa chọn cân bằng giữa quản trị tập trung và giới hạn phạm vi cho một đơn vị, sản phẩm hoặc nhóm phát triển.

Ví dụ, group `payments` có các project `checkout-api`, `billing-worker` và subgroup `fraud` với project `risk-engine`. Một group runner dành cho hệ sinh thái thanh toán có thể được dùng chung bởi các project thuộc group và subgroup này mà không cần mở cho toàn instance.

**Ưu điểm:**

- Dùng chung runner cho nhiều project có cùng yêu cầu công cụ và môi trường.
- Giới hạn phạm vi phục vụ trong một group, giúp quản lý quyền và chi phí theo nhóm.
- Có thể chuẩn hóa cấu hình build/test cho các repository thuộc cùng sản phẩm.

**Điểm cần kiểm soát:**

- Các project và subgroup cùng phạm vi cần có mức độ tin cậy tương thích.
- Thay đổi cấu hình runner có thể ảnh hưởng nhiều project trong group.
- Cần theo dõi concurrency và mức tiêu thụ tài nguyên giữa các project dùng chung.

Group runner phù hợp khi nhiều repository thuộc cùng một đơn vị cần chia sẻ môi trường chạy nhưng không cần dùng chung runner với toàn bộ GitLab instance.

## 4. Project runner

Project runner được gán cho project cụ thể. Đây là lựa chọn khi project có yêu cầu riêng về hệ điều hành, công cụ, phần cứng, mạng nội bộ hoặc mức cô lập. Trong một số cấu hình, runner hiện có có thể được gán cho nhiều project; vì vậy, hãy kiểm tra danh sách project được phép sử dụng trước khi đưa workload nhạy cảm lên runner.

Ví dụ, project `mobile-app` cần macOS để ký và build ứng dụng iOS. Nhóm có thể vận hành runner trên máy macOS và chỉ gán runner đó cho project cần môi trường này. Một project khác không cần môi trường macOS sẽ không tự động sử dụng runner đó.

**Ưu điểm:**

- Kiểm soát chính xác project được phép gửi job.
- Dễ cấu hình công cụ, dependency và tài nguyên chuyên biệt.
- Có thể tách workload có yêu cầu bảo mật hoặc hiệu năng riêng.

**Điểm cần kiểm soát:**

- Nhiều project runner riêng làm tăng công sức cài đặt, cập nhật và giám sát.
- Runner có thể nhàn rỗi nếu chỉ phục vụ một project ít job.
- Nếu runner được gán cho nhiều project, phạm vi tin cậy thực tế cũng mở rộng theo các project đó.

Project runner thường phù hợp với project có yêu cầu môi trường đặc thù, workload nhạy cảm hoặc cần kiểm soát riêng quyền truy cập runner.

## 5. So sánh và chọn phạm vi phù hợp

| Tiêu chí | Instance runner | Group runner | Project runner |
| --- | --- | --- | --- |
| Đơn vị chia sẻ | Toàn GitLab instance theo chính sách | Một group và các subgroup | Project được gán |
| Phù hợp với | Tác vụ dùng chung toàn tổ chức | Nhiều project cùng nhóm/sản phẩm | Một project có yêu cầu riêng |
| Quản trị | Tập trung ở cấp instance | Theo group | Theo project hoặc nhóm quản trị runner được chỉ định |
| Mức độ dùng chung | Rộng nhất | Trung bình | Hẹp nhất nếu chỉ gán một project |
| Rủi ro cần chú ý | Mã nguồn và workload từ nhiều nhóm | Mã nguồn giữa các project cùng group | Quyền truy cập và cấu hình của project được gán |

Có thể dùng quy tắc lựa chọn sau:

- Chọn **instance runner** khi tổ chức muốn cung cấp một pool dùng chung, có chính sách quản trị và kiểm soát workload rõ ràng.
- Chọn **group runner** khi nhiều project thuộc cùng đơn vị cần dùng chung công cụ hoặc môi trường chạy.
- Chọn **project runner** khi project cần môi trường riêng, phần cứng riêng, kết nối mạng đặc biệt hoặc ranh giới truy cập hẹp.

Không nhất thiết chỉ có một loại runner trong toàn tổ chức. Một project có thể được phép dùng instance runner hoặc group runner cho tác vụ thông thường, đồng thời có project runner chuyên dụng cho job triển khai hoặc build cần phần cứng riêng. Cần cấu hình tag và chính sách bảo mật để job được gửi đến đúng runner.

## 6. Scope không thay thế tag, executor và protected runner

Các thuộc tính sau giải quyết những vấn đề khác nhau:

| Thuộc tính | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| Scope | Project nào được phép dùng runner? | Group runner của `payments` |
| Executor | Job được thực thi trong môi trường nào? | Docker, Shell, Kubernetes |
| Tag | Job yêu cầu loại runner nào? | `linux`, `docker`, `macos` |
| Run untagged jobs | Runner có nhận job không khai báo tag không? | Bật cho job không có `tags` |
| Protected | Runner có bị giới hạn vào protected branch/tag không? | Runner chỉ phục vụ workload phát hành được bảo vệ |
| Paused/online | Runner hiện có sẵn sàng nhận job không? | Runner đang hoạt động và kết nối GitLab |

Ví dụ runner thuộc group `payments`, có tag `docker` và `linux`, dùng Docker executor. Job cần khai báo các tag tương ứng:

```yaml
unit_tests:
  stage: test
  tags:
    - docker
    - linux
  image: node:22-alpine
  script:
    - npm ci
    - npm test
```

Runner chỉ được chọn nếu project thuộc phạm vi runner, runner đang hoạt động, các tag của job được runner đáp ứng và các điều kiện bảo vệ khác cho phép. Việc job khai báo `image` không làm thay đổi scope của runner; image chỉ được dùng khi executor hỗ trợ môi trường container như Docker hoặc Kubernetes.

## 7. Tạo và đăng ký runner ở đúng cấp

Quy trình cụ thể có thể khác theo phiên bản GitLab và chính sách của tổ chức, nhưng các bước chính thường là:

1. **Xác định phạm vi:** quyết định runner phục vụ toàn instance, một group hay project cụ thể dựa trên workload và ranh giới tin cậy.
2. **Tạo runner trong GitLab:** mở trang quản lý runner ở cấp tương ứng. Cấu hình mô tả, tag, tùy chọn nhận job không tag và trạng thái protected theo mục đích sử dụng.
3. **Chuẩn bị máy chạy runner:** cài GitLab Runner trên máy chủ hoặc môi trường vận hành phù hợp. Cài Docker nếu định dùng Docker executor; cài trực tiếp công cụ cần thiết nếu dùng Shell executor.
4. **Đăng ký runner:** dùng URL GitLab của tổ chức và runner authentication token được tạo cho runner đó để đăng ký runner manager.
5. **Xác nhận khả năng phục vụ:** quay lại trang quản lý, kiểm tra runner online, đúng scope, đúng tag và được project cần dùng cho phép.
6. **Thử bằng job đơn giản:** tạo một job kiểm tra môi trường, sau đó xem log để xác nhận runner nhận và thực thi job đúng cách.

Ví dụ đăng ký một runner dùng Docker executor trên GitLab.com:

```sh
gitlab-runner register \
  --url "https://gitlab.com" \
  --token "glrt-REPLACE_WITH_RUNNER_AUTH_TOKEN" \
  --executor "docker" \
  --docker-image "alpine:3.21" \
  --description "payments-group-docker-runner"
```

Với GitLab Self-Managed, thay URL bằng địa chỉ instance nội bộ. Lệnh minh họa giả định GitLab Runner đã được cài trên máy và token là runner authentication token do GitLab cấp. Chọn executor và image theo môi trường thực tế.

Không đưa runner authentication token vào repository, `.gitlab-ci.yml`, log hoặc tài liệu công khai. Token này cho phép runner manager xác thực với GitLab; hãy bảo vệ token trong cấu hình runner và giới hạn người có quyền truy cập máy chạy runner. Không dùng registration token cũ nếu instance đã chuyển sang runner authentication token; quy trình đăng ký mới của GitLab sử dụng token xác thực gắn với runner.

## 8. Quản lý quyền sử dụng runner

Phạm vi runner là một lớp kiểm soát truy cập, nhưng cần kết hợp với các thiết lập khác:

- **Bật/tắt runner ở project:** kiểm tra project có được phép sử dụng instance runner, group runner hoặc project runner tương ứng hay không.
- **Giới hạn project được gán:** với runner có thể được gán cho nhiều project, rà soát danh sách project và gỡ những project không còn nhu cầu.
- **Tag:** dùng tag để định tuyến job tới loại runner phù hợp. Tránh tái sử dụng tag chung cho runner có mức tin cậy hoặc quyền truy cập khác nhau.
- **Protected runner:** giới hạn runner cho protected branch/tag khi job có quyền truy cập secrets hoặc môi trường phát hành. Đảm bảo nhánh/tag được bảo vệ theo chính sách.
- **Run untagged jobs:** chỉ bật nếu muốn runner nhận job không có `tags`; nếu không, yêu cầu job khai báo tag rõ ràng.
- **Quyền và executor:** hạn chế quyền hệ điều hành, quyền truy cập Docker socket, mạng nội bộ và volume mount. Runner không nên có quyền cao hơn nhu cầu thực thi job.

Runner thực thi mã do repository cung cấp. Với project nhận thay đổi từ contributor hoặc merge request không đáng tin cậy, hãy xem xét runner riêng biệt và không cấp cho job đó quyền truy cập secrets hoặc mạng nội bộ nhạy cảm. Việc một runner có scope phù hợp không tự động làm cho mọi mã nguồn chạy trên runner trở nên đáng tin cậy.

## 9. Tình huống lựa chọn trong thực tế

| Tình huống | Phạm vi nên cân nhắc | Lý do |
| --- | --- | --- |
| Nhiều project trong tổ chức chạy lint và unit test với cùng image chuẩn | Instance runner | Tận dụng pool dùng chung và quản trị tập trung |
| Các repository thuộc một sản phẩm cần cùng bộ công cụ build | Group runner | Chia sẻ trong group và subgroup, giới hạn phạm vi theo đơn vị |
| Một project cần máy macOS để ký ứng dụng | Project runner | Môi trường phần cứng đặc thù, không cần chia sẻ rộng |
| Job triển khai cần truy cập mạng riêng của một hệ thống | Project runner hoặc runner chuyên biệt được giới hạn project | Hạn chế phạm vi truy cập và quyền mạng |
| Một nhóm có nhiều project nhưng muốn tách runner khỏi các team khác | Group runner | Tạo ranh giới dùng chung theo nhóm |

Ví dụ tổ chức có thể dùng group runner cho build và test của nhóm `payments`, còn project `payments-production` sử dụng một runner chuyên biệt cho triển khai. Job deploy có thể yêu cầu tag riêng như `payments-prod` và chỉ chạy trên protected branch/tag phù hợp. Điều này giữ tác vụ thông thường và tác vụ có quyền phát hành ở các phạm vi vận hành khác nhau.

## 10. Xử lý sự cố runner không nhận job

Khi job ở trạng thái `pending`, kiểm tra theo thứ tự:

1. Project có được phép dùng runner ở scope đã chọn không?
2. Runner có đang online, active và không bị pause không?
3. Runner có đủ tag mà job khai báo không? Nếu job không có tag, runner có cho phép nhận untagged job không?
4. Job có chạy trên protected branch/tag theo yêu cầu của runner không?
5. Runner có đạt giới hạn concurrency hoặc đang bận với job khác không?
6. Executor có hoạt động và có thể lấy image hoặc truy cập công cụ cần thiết không?

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Project không thấy group runner | Runner không gắn với group cha phù hợp hoặc project không nằm trong group/subgroup đó | Kiểm tra group sở hữu runner và vị trí project |
| Project không được dùng instance runner | Instance runner bị tắt hoặc bị giới hạn với project/group khác | Nhờ quản trị viên kiểm tra chính sách instance runner |
| Project runner không nhận job | Runner chưa được gán cho project, đang pause/offline hoặc tag không khớp | Kiểm tra assignment, trạng thái và tag |
| Job `pending` dù runner online | Job yêu cầu tag runner không có, không cho phép untagged hoặc runner bị protected | So sánh tag, cấu hình nhận job không tag và trạng thái protected |
| Job chạy trên runner không mong muốn | Tag dùng chung quá rộng hoặc có nhiều runner cùng đáp ứng điều kiện | Dùng tag cụ thể hơn và rà soát scope/assignment |
| Runner dùng chung bị quá tải | Nhiều project tranh chấp capacity hoặc concurrency thấp | Tăng capacity phù hợp, tách pool theo group hoặc workload |

Sau khi thay đổi scope hoặc assignment, hãy chạy lại một job thử nghiệm và kiểm tra runner thực tế trong log job. Đừng chỉ dựa vào việc runner xuất hiện trong danh sách; runner phải thỏa tất cả điều kiện định tuyến và bảo vệ mới nhận được job.

## Checklist hoàn thành

- [ ] Phân biệt được instance runner, group runner và project runner.
- [ ] Xác định được project nào nằm trong phạm vi của từng loại runner.
- [ ] Chọn được phạm vi theo mức độ dùng chung, cô lập và yêu cầu môi trường.
- [ ] Phân biệt scope với executor, tag, run untagged và protected.
- [ ] Biết quy trình tạo, đăng ký và xác minh runner ở cấp phù hợp.
- [ ] Bảo vệ runner authentication token và giới hạn quyền thực thi.
- [ ] Biết kiểm tra scope, trạng thái, tag, protected và concurrency khi job pending.

Khi chọn và quản lý runner theo đúng phạm vi, nhóm có thể tái sử dụng hạ tầng CI/CD có kiểm soát, đồng thời giới hạn quyền thực thi phù hợp với mức độ tin cậy và nhu cầu của từng project.
