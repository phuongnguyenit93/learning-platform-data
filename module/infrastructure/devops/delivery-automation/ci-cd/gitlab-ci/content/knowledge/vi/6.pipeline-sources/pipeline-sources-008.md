# Phân tích sự kiện đầu vào trước khi quyết định tạo pipeline

GitLab CI/CD có thể tạo pipeline sau nhiều loại sự kiện: lập trình viên push commit, mở merge request, tạo tag, đến giờ chạy theo lịch hoặc gọi pipeline qua API. Mỗi sự kiện mang một ngữ cảnh khác nhau. Nếu chỉ kiểm tra tên branch hoặc dùng một điều kiện chung cho mọi trường hợp, dự án có thể tạo pipeline trùng lặp, bỏ sót bước kiểm tra hoặc vô tình cho phép một luồng triển khai chạy trong ngữ cảnh không phù hợp.

Trước khi GitLab tạo pipeline, cấu hình có thể phân tích sự kiện đầu vào và quyết định có nên tạo pipeline hay không. Sau đó, các quy tắc của từng job quyết định công việc nào được đưa vào pipeline đã tạo. Hai lớp quyết định này giúp nhóm điều phối pipeline theo đúng mục đích của sự kiện.

Bài học này thuộc module thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml. Người học sẽ nhận diện nguồn pipeline, đọc các biến ngữ cảnh quan trọng, thiết kế `workflow:rules` và `rules` cho job, đồng thời tránh các tình huống tạo pipeline trùng lặp hoặc triển khai sai ngữ cảnh.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích ý nghĩa của `CI_PIPELINE_SOURCE` và các nguồn pipeline thường gặp.
- Phân biệt sự kiện push branch, push tag, merge request, lịch chạy và thao tác chạy thủ công.
- Sử dụng các biến ngữ cảnh như `CI_COMMIT_BRANCH`, `CI_COMMIT_TAG`, `CI_MERGE_REQUEST_IID` và `CI_OPEN_MERGE_REQUESTS` đúng phạm vi.
- Phân biệt vai trò của `workflow:rules` với `rules` ở cấp job.
- Thiết kế điều kiện tạo pipeline và chọn job theo loại sự kiện.
- Phát hiện và xử lý nguy cơ tạo đồng thời branch pipeline và merge request pipeline.

## Sự kiện đầu vào quyết định ngữ cảnh pipeline

Pipeline không chỉ được xác định bởi nội dung commit. GitLab còn cần biết sự kiện nào đã yêu cầu chạy quy trình. Ví dụ:

- Một commit được push lên branch để nhóm kiểm tra thay đổi.
- Một tag được push để đánh dấu phiên bản phát hành.
- Một merge request được mở hoặc cập nhật để kiểm tra thay đổi trước khi hợp nhất.
- Một lịch chạy kích hoạt công việc định kỳ, chẳng hạn kiểm tra phụ thuộc hoặc tạo báo cáo.
- Người dùng bấm Run pipeline trên giao diện, gọi API hoặc dùng trigger token để yêu cầu chạy.
- Một pipeline khác gọi pipeline downstream hoặc pipeline con.

Nguồn sự kiện ảnh hưởng đến những biến predefined mà GitLab cung cấp, những quy tắc nào khớp và các job nào có ý nghĩa trong lần chạy đó. Vì vậy, trước khi viết điều kiện, cần xác định rõ pipeline phục vụ mục đích gì và được kích hoạt từ đâu.

## Nhận diện nguồn bằng CI_PIPELINE_SOURCE

`CI_PIPELINE_SOURCE` là biến predefined cho biết nguồn đã tạo pipeline. Một số giá trị thường gặp:

| Giá trị | Ngữ cảnh điển hình | Ví dụ mục đích |
|---|---|---|
| `push` | Push commit lên branch hoặc push tag | Kiểm tra mã nguồn sau khi cập nhật repository |
| `merge_request_event` | Sự kiện liên quan đến merge request | Kiểm tra thay đổi trước khi hợp nhất |
| `schedule` | Pipeline được kích hoạt theo lịch | Quét phụ thuộc hoặc tạo báo cáo định kỳ |
| `web` | Người dùng chạy pipeline từ giao diện GitLab | Chạy thủ công theo nhu cầu |
| `api` | Tạo pipeline qua Pipelines API | Tích hợp hệ thống bên ngoài |
| `trigger` | Kích hoạt bằng pipeline trigger token | Hệ thống khác yêu cầu pipeline |
| `pipeline` | Multi-project pipeline gọi pipeline ở project khác | Điều phối giữa nhiều repository |
| `parent_pipeline` | Pipeline cha gọi child pipeline | Chia pipeline thành các phần nhỏ |
| `external_pull_request_event` | Tích hợp sự kiện pull request từ nền tảng bên ngoài được hỗ trợ | Kiểm tra thay đổi từ hệ thống quản lý mã nguồn bên ngoài |

GitLab có thể bổ sung nguồn pipeline cho các tính năng và tích hợp khác. Danh sách giá trị khả dụng phụ thuộc phiên bản và tính năng đang bật; khi thiết kế điều kiện cho một nguồn chuyên biệt, hãy đối chiếu tài liệu GitLab tương ứng với phiên bản của hệ thống.

Một số phân biệt quan trọng:

- `push` bao gồm push lên branch và push tag. Cần kiểm tra thêm biến branch hoặc tag để biết loại ref.
- `web` là nguồn của pipeline được tạo từ thao tác Run pipeline trên giao diện. Nó khác với một manual job nằm trong pipeline đã tồn tại.
- `trigger` là pipeline được tạo bằng trigger token; `api` là pipeline được tạo qua API. Hai nguồn này không nên bị xem là cùng một loại chỉ vì đều đến từ hệ thống tự động.
- `pipeline` thường biểu thị pipeline downstream được gọi từ project khác; `parent_pipeline` biểu thị child pipeline được gọi từ pipeline cha trong cùng cấu trúc parent-child.

## Đọc đúng các biến ngữ cảnh

`CI_PIPELINE_SOURCE` cho biết nguồn sự kiện. Những biến khác mô tả ref và ngữ cảnh liên quan.

| Biến | Ý nghĩa | Lưu ý khi sử dụng |
|---|---|---|
| `CI_COMMIT_BRANCH` | Tên branch của pipeline branch | Có trong branch pipeline; không được đặt cho tag pipeline và merge request pipeline |
| `CI_COMMIT_TAG` | Tên tag đã kích hoạt pipeline | Có trong tag pipeline; dùng để phân biệt bản phát hành theo tag |
| `CI_COMMIT_REF_NAME` | Tên ref đang chạy | Có thể là branch hoặc tag; không dùng một mình nếu cần phân biệt hai loại |
| `CI_MERGE_REQUEST_IID` | IID của merge request | Có trong merge request pipeline |
| `CI_OPEN_MERGE_REQUESTS` | Danh sách merge request đang mở liên quan đến branch trong ngữ cảnh hỗ trợ | Thường dùng để tránh chạy đồng thời branch pipeline và merge request pipeline |
| `CI_COMMIT_SHORT_SHA` | SHA rút gọn của commit | Hữu ích để ghi log và truy vết phiên bản |

Không nên giả định mọi biến đều tồn tại trong mọi loại pipeline. Ví dụ, điều kiện chỉ dựa vào `CI_COMMIT_BRANCH` sẽ không khớp với tag pipeline hoặc merge request pipeline. Nếu cần xử lý nhiều ngữ cảnh, hãy kết hợp `CI_PIPELINE_SOURCE` với biến ref tương ứng.

## Hai lớp quyết định: workflow và job rules

GitLab cung cấp hai nơi quan trọng để quyết định công việc được chạy.

### workflow:rules — có tạo pipeline hay không?

`workflow:rules` được đánh giá trước khi GitLab tạo các job. Nó quyết định pipeline có được tạo trong ngữ cảnh hiện tại hay không. Nếu không có quy tắc nào khớp, pipeline không được tạo.

Ví dụ:

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - when: never
~~~

Trong cấu hình này, GitLab cho phép pipeline merge request và pipeline push lên branch. Những nguồn khác, bao gồm push tag, lịch chạy hoặc thao tác Run pipeline, bị loại bởi quy tắc cuối cùng. Đây là chính sách có chủ ý của ví dụ; nếu dự án cần tag, schedule hoặc chạy thủ công, phải bổ sung điều kiện cho các nguồn đó.

`workflow:rules` phù hợp để đặt chính sách ở cấp toàn pipeline, ví dụ chỉ tạo pipeline cho merge request, branch chính hoặc tag phát hành.

### rules — job nào được đưa vào pipeline?

`rules` ở cấp job được đánh giá sau khi pipeline được phép tạo. Nó quyết định job có được thêm vào pipeline và một số thuộc tính chạy của job, chẳng hạn `when`, `allow_failure` hoặc biến riêng cho job.

Ví dụ:

~~~yaml
unit_test:
  stage: test
  script:
    - ./scripts/unit-test.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - when: never

deploy_production:
  stage: deploy
  script:
    - ./scripts/deploy-production.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
      when: manual
    - when: never
~~~

`unit_test` được thêm vào pipeline merge request hoặc branch push. `deploy_production` chỉ xuất hiện trong pipeline được tạo bởi push tag và cần thao tác thủ công để chạy. Job manual vẫn thuộc một pipeline đã được tạo; nó không phải một nguồn pipeline mới.

Trong cả `workflow:rules` và `rules` của job, các quy tắc được xét theo thứ tự từ trên xuống. Quy tắc đầu tiên khớp sẽ quyết định kết quả; các quy tắc phía sau không tiếp tục được xét. Vì vậy, thứ tự điều kiện có thể làm thay đổi hành vi của pipeline.

## Phân tích các nguồn pipeline thường gặp

### Push lên branch

Khi commit được push lên branch, `CI_PIPELINE_SOURCE` thường là `push` và `CI_COMMIT_BRANCH` chứa tên branch. Đây là ngữ cảnh phù hợp để chạy lint, unit test, build và các kiểm tra nhanh.

Ví dụ chỉ chạy kiểm tra trên branch:

~~~yaml
branch_checks:
  stage: test
  script:
    - ./scripts/check.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - when: never
~~~

Nếu branch đang có merge request mở, GitLab có thể tạo cả branch pipeline và merge request pipeline, tùy theo các quy tắc hiện tại. Nhóm cần chọn rõ muốn chạy một hay cả hai loại để tránh tiêu tốn Runner và tạo trạng thái kiểm tra khó hiểu.

### Push tag

Push tag thường cũng có nguồn `push`, nhưng `CI_COMMIT_TAG` được đặt và `CI_COMMIT_BRANCH` không được đặt. Tag thường dùng để xác định phiên bản cần đóng gói hoặc phát hành.

Ví dụ:

~~~yaml
release_package:
  stage: package
  script:
    - ./scripts/package-release.sh "$CI_COMMIT_TAG"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - when: never
~~~

Không nên chỉ dùng `CI_PIPELINE_SOURCE == "push"` để quyết định triển khai production, vì điều kiện đó cũng khớp với push branch. Hãy kiểm tra thêm `CI_COMMIT_TAG`, và kết hợp protected tags hoặc quyền triển khai phù hợp với chính sách phát hành.

### Merge request

Merge request pipeline có `CI_PIPELINE_SOURCE` là `merge_request_event`. GitLab cung cấp các biến merge request để cấu hình kiểm tra theo IID, branch nguồn hoặc branch đích. Đây là ngữ cảnh phù hợp cho kiểm thử, phân tích mã nguồn và phản hồi trước khi hợp nhất.

Ví dụ:

~~~yaml
mr_validation:
  stage: test
  script:
    - ./scripts/validate-change.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - when: never
~~~

Merge request pipeline thường chạy với nội dung của branch nguồn trong ngữ cảnh merge request. Nhóm nên quyết định kiểm tra những gì trước khi hợp nhất và bảo đảm job không được cấp secrets hoặc quyền triển khai không cần thiết cho mã nguồn chưa được tin cậy.

### Schedule

Pipeline schedule được tạo theo lịch đã cấu hình trong GitLab. Nguồn thường là `schedule`; pipeline chạy theo ref được chỉ định trong lịch. Ví dụ, nhóm có thể chạy quét phụ thuộc hằng đêm hoặc tạo báo cáo hằng tuần.

~~~yaml
dependency_audit:
  stage: test
  script:
    - ./scripts/audit-dependencies.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - when: never
~~~

Lịch chạy không nhất thiết đại diện cho một thay đổi vừa được push. Khi dùng `rules:changes` trong pipeline schedule hoặc nguồn không có sự kiện push để so sánh, điều kiện thay đổi file có thể được đánh giá là đúng ngoài mong đợi. Nếu cần so sánh với một ref cụ thể, xem xét `compare_to` và kiểm tra hành vi theo phiên bản GitLab đang dùng.

### Chạy từ giao diện, API hoặc trigger token

Người dùng có thể tạo pipeline từ giao diện GitLab; nguồn là `web`. Hệ thống bên ngoài có thể tạo pipeline bằng API (`api`) hoặc trigger token (`trigger`). Những nguồn này hữu ích khi cần chạy lại quy trình theo yêu cầu hoặc tích hợp với hệ thống điều phối.

Không nên nhầm thao tác Run pipeline với manual job. Run pipeline tạo một pipeline mới; manual job chỉ là một job chờ người dùng bấm chạy trong pipeline đã tồn tại.

Ví dụ cho phép pipeline chạy thủ công từ giao diện:

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "web"'
    - when: never
~~~

Nếu pipeline được tạo qua API hoặc trigger token, hãy thêm điều kiện riêng và kiểm soát ai có thể gọi, ref nào được phép dùng, biến nào có thể truyền vào. Không dùng một quy tắc rộng để cho phép mọi nguồn nếu dự án chỉ cần một vài tích hợp.

### Parent-child và multi-project pipeline

Pipeline có thể được chia nhỏ thành child pipeline hoặc điều phối qua project khác. Với child pipeline, nguồn thường là `parent_pipeline`; với multi-project downstream pipeline, nguồn thường là `pipeline`.

Điều này quan trọng khi cấu hình job downstream. Nếu chỉ cho phép `push` hoặc `merge_request_event`, job trong pipeline con hoặc project downstream có thể không được tạo. Hãy kiểm tra nguồn thực tế và thiết kế điều kiện riêng cho quan hệ gọi pipeline.

## Tránh tạo branch pipeline và merge request pipeline trùng lặp

Một tình huống thường gặp là nhóm muốn:

- Có merge request pipeline khi branch đã mở merge request.
- Có branch pipeline cho branch chưa mở merge request.

Nếu job có quy tắc cho cả branch và merge request mà không có chính sách cấp pipeline, một lần push có thể tạo cả hai pipeline. Kết quả là các kiểm tra chạy hai lần, tiêu tốn tài nguyên và khiến trạng thái trên merge request khó theo dõi.

Có thể dùng `workflow:rules` để ưu tiên merge request pipeline và bỏ branch push pipeline khi branch đã có merge request mở:

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - when: never
~~~

Thứ tự có ý nghĩa:

1. Nếu sự kiện là merge request, cho phép tạo merge request pipeline.
2. Nếu là push lên branch và branch đang có merge request mở, không tạo branch pipeline.
3. Nếu là push lên branch chưa có merge request mở, cho phép branch pipeline.
4. Các nguồn khác bị loại trong chính sách mẫu.

Nếu dự án cần tag, schedule, web, API hoặc downstream pipeline, hãy bổ sung các điều kiện tương ứng trước quy tắc cuối cùng. Ví dụ này giới hạn chính sách vào hai loại pipeline để minh họa việc tránh trùng lặp; không nên sao chép nguyên trạng nếu dự án cần những nguồn khác.

## Ví dụ tổng hợp: quyết định pipeline theo nguồn sự kiện

Ví dụ sau cho phép merge request pipeline, branch push pipeline khi không có merge request mở, tag pipeline và schedule. Job kiểm tra chạy trong merge request, branch và schedule; job đóng gói phát hành chỉ chạy khi có tag.

~~~yaml
stages:
  - test
  - package

workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - when: never

validate:
  stage: test
  script:
    - ./scripts/validate.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - when: never

package_release:
  stage: package
  script:
    - ./scripts/package.sh "$CI_COMMIT_TAG"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG'
    - when: never
~~~

Phân tích kết quả:

| Sự kiện | Pipeline được tạo? | Job dự kiến |
|---|---|---|
| Push lên branch chưa có merge request | Có | `validate` |
| Push lên branch đang có merge request mở | Không tạo branch pipeline theo chính sách mẫu | Merge request pipeline được xử lý theo sự kiện riêng |
| Mở hoặc cập nhật merge request | Có | `validate` |
| Push tag | Có | `package_release` |
| Schedule | Có | `validate` |
| Run pipeline từ giao diện | Không | Bị loại bởi quy tắc cuối |

Ví dụ chỉ minh họa điều kiện đầu vào. Các lệnh `./scripts/...` cần tồn tại trong repository và có môi trường thực thi phù hợp. Nếu dự án muốn chạy kiểm tra trên tag, cho phép pipeline thủ công hoặc tích hợp downstream, cần bổ sung cả điều kiện `workflow` lẫn `rules` cho job tương ứng.

## Quy trình phân tích sự kiện trước khi viết rules

Khi thiết kế pipeline mới hoặc điều tra một pipeline không xuất hiện, hãy thực hiện theo thứ tự:

1. **Xác định ai hoặc điều gì kích hoạt:** push, merge request, tag, schedule, thao tác giao diện, API, trigger token hay pipeline khác.
2. **Đọc nguồn:** kiểm tra `CI_PIPELINE_SOURCE` để phân biệt loại sự kiện.
3. **Xác định ref:** kiểm tra branch, tag và các biến merge request có sẵn trong ngữ cảnh đó.
4. **Đặt chính sách toàn pipeline:** dùng `workflow:rules` để cho phép hoặc từ chối tạo pipeline.
5. **Chọn công việc:** dùng `rules` tại từng job để chỉ thêm những job phù hợp.
6. **Kiểm tra thứ tự quy tắc:** quy tắc đầu tiên khớp quyết định kết quả; đặt các trường hợp loại trừ trước điều kiện rộng.
7. **Kiểm tra khả năng tạo pipeline trùng:** xem branch có merge request mở hay không và xác định pipeline nào cần giữ.
8. **Mô phỏng và chạy thử:** kiểm tra cấu hình bằng CI Lint hoặc công cụ mô phỏng pipeline nếu có, rồi tạo pipeline trong các ngữ cảnh đại diện và quan sát job thực tế.

Khi điều tra, hãy ghi lại `CI_PIPELINE_SOURCE`, tên ref và loại pipeline trong log an toàn. Những dữ liệu này giúp nhóm tái hiện điều kiện mà không cần in secrets hoặc toàn bộ biến môi trường.

## Lỗi thường gặp

### Chỉ kiểm tra CI_PIPELINE_SOURCE bằng push

`push` bao gồm cả branch và tag. Nếu job triển khai chỉ cần chạy khi phát hành tag, hãy thêm điều kiện `CI_COMMIT_TAG`. Nếu job chỉ cần chạy cho branch, kiểm tra `CI_COMMIT_BRANCH`.

### Dùng CI_COMMIT_BRANCH cho merge request pipeline

`CI_COMMIT_BRANCH` không được đặt trong merge request pipeline. Hãy dùng `CI_PIPELINE_SOURCE == "merge_request_event"` và các biến merge request phù hợp khi cần xác định nguồn hoặc đích của thay đổi.

### Đặt điều kiện rộng trước điều kiện cụ thể

Do GitLab dùng quy tắc đầu tiên khớp, một điều kiện rộng như `if: '$CI_COMMIT_BRANCH'` có thể bắt các trường hợp mà người viết muốn xử lý riêng. Hãy đặt các trường hợp loại trừ và điều kiện cụ thể trước điều kiện tổng quát.

### Nhầm manual job với pipeline nguồn web

`when: manual` tạo một job chờ thao tác trong pipeline hiện tại. Nó không đổi `CI_PIPELINE_SOURCE` và không tạo pipeline mới. Nếu cần người dùng khởi tạo một pipeline mới từ giao diện, đó là nguồn `web`.

### Pipeline không xuất hiện vì workflow không khớp

Job rules không thể tạo pipeline nếu `workflow:rules` đã loại sự kiện. Khi không thấy pipeline trong danh sách, kiểm tra chính sách workflow trước; khi pipeline có nhưng thiếu job, kiểm tra rules của job.

### Dùng rules:changes trong nguồn không có push diff

Với schedule, tag hoặc một số nguồn pipeline không có push event để so sánh, `rules:changes` có thể được đánh giá là đúng ngoài mong đợi. Hãy kết hợp điều kiện nguồn, sử dụng `compare_to` khi cần so sánh với ref xác định và kiểm tra hành vi trên phiên bản GitLab của dự án.

## Ghi nhớ

- `CI_PIPELINE_SOURCE` cho biết sự kiện đã tạo pipeline; `CI_COMMIT_BRANCH`, `CI_COMMIT_TAG` và các biến merge request mô tả thêm ngữ cảnh.
- `push` có thể là push branch hoặc tag; phải kiểm tra thêm biến ref để phân biệt.
- `workflow:rules` quyết định có tạo pipeline hay không; `rules` ở cấp job quyết định job nào được thêm vào pipeline.
- Quy tắc được xét theo thứ tự và quy tắc đầu tiên khớp quyết định kết quả.
- Branch pipeline và merge request pipeline có thể chạy trùng nếu không có chính sách điều phối phù hợp.
- Manual job không phải nguồn pipeline mới; pipeline chạy từ giao diện có nguồn `web`.
- Cần kiểm tra nguồn và ref thực tế trước khi cho phép job phát hành hoặc cấp secrets.

## Câu hỏi tự kiểm tra

1. Một pipeline có `CI_PIPELINE_SOURCE=push`. Bạn cần kiểm tra biến nào để biết đó là push branch hay push tag?
2. `workflow:rules` và `rules` của job được đánh giá ở giai đoạn nào và quyết định điều gì?
3. Vì sao một branch có merge request mở có thể tạo cả branch pipeline và merge request pipeline?
4. Một job deploy production chỉ được chạy khi push tag. Hãy viết điều kiện `rules` để giới hạn job vào ngữ cảnh đó.
5. Khi pipeline schedule không có thay đổi mã nguồn mới, vì sao `rules:changes` có thể cho kết quả khác với pipeline push?

