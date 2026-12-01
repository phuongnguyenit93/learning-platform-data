# Job không có tag và chính sách nhận job của runner

## Mục tiêu

Sau bài này, bạn có thể giải thích vì sao một job không khai báo `tags` vẫn có thể chạy hoặc bị giữ ở trạng thái `pending`. Bạn sẽ biết cách kiểm tra chính sách `Run untagged jobs`, phân biệt tag của job với tag của runner và chọn cấu hình phù hợp để job được đưa đến đúng môi trường thực thi.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`. Runner là thành phần nhận job từ GitLab và thực thi lệnh trong môi trường được cấu hình. Việc hiểu chính sách nhận job giúp bạn phân phối công việc đúng runner, tránh job chờ vô thời hạn và hạn chế đưa công việc nhạy cảm đến runner không phù hợp.

## Job không có `tags` được xử lý thế nào?

GitLab dùng tags để đối chiếu yêu cầu của job với khả năng nhận việc của runner. Khi một job không có tag, job đó được gọi là *untagged job*. Job này chỉ được runner nhận nếu runner đủ điều kiện cho project và được bật tùy chọn **Run untagged jobs**.

Ví dụ, job sau không khai báo `tags`:

```yaml
stages:
  - test

lint:
  stage: test
  script:
    - npm ci
    - npm run lint
```

GitLab không tự động gán một runner bất kỳ cho job. Nó tìm runner đang hoạt động, có thể phục vụ project và cho phép nhận job không tag. Nếu không có runner nào thỏa điều kiện, job vẫn ở trạng thái `pending` cho đến khi có runner phù hợp hoặc cấu hình được điều chỉnh.

## `Run untagged jobs` là chính sách của runner

Mỗi runner có cấu hình riêng, trong đó có danh sách tags và tùy chọn **Run untagged jobs**. Tùy chọn này quyết định runner có nhận job không khai báo tag hay không.

| Cấu hình runner | Job không có tag | Job có tag |
| --- | --- | --- |
| Runner có tag `linux`, tắt `Run untagged jobs` | Không nhận. | Có thể nhận nếu tất cả tag của job đều có trong tags của runner. |
| Runner có tag `linux`, bật `Run untagged jobs` | Có thể nhận. | Có thể nhận nếu tất cả tag của job đều có trong tags của runner. |
| Runner không có tag, bật `Run untagged jobs` | Có thể nhận. | Không đáp ứng job yêu cầu tag. |
| Runner không có tag, tắt `Run untagged jobs` | Không nhận. | Không đáp ứng job yêu cầu tag. |

Điều kiện tag được áp dụng theo hướng: runner phải có tất cả tags mà job yêu cầu. Runner có thể có thêm tags khác. Ví dụ, job yêu cầu `linux` và `docker` chỉ được runner có cả hai tags nhận.

```mermaid
flowchart TD
    A[Job được đưa vào hàng đợi] --> B{Job có tags?}
    B -->|Không| C{Runner bật Run untagged jobs?}
    B -->|Có| D{Runner có đủ mọi tag của job?}
    C -->|Có| E[Runner đủ điều kiện tiếp tục kiểm tra]
    C -->|Không| F[Runner không nhận job]
    D -->|Có| E
    D -->|Không| F
    E --> G{Runner hoạt động và được phép chạy job?}
    G -->|Có| H[Runner có thể nhận job]
    G -->|Không| F
```

`Run untagged jobs` chỉ áp dụng cho job không có tag. Khi job đã có tags, runner phải khớp tất cả tags đó; bật tùy chọn nhận job không tag không thay thế điều kiện đối chiếu tags.

## Phân biệt tag của job và tag của runner

Tag trong `.gitlab-ci.yml` mô tả loại runner mà job cần. Tags được gán cho runner trong phần cấu hình runner để mô tả môi trường hoặc năng lực mà runner cung cấp. Đây là cơ chế định tuyến job, không phải cơ chế cài đặt phần mềm.

Ví dụ, runner có tags `linux` và `docker` có thể được chọn cho job yêu cầu cả hai:

```yaml
build_container:
  stage: build
  tags:
    - linux
    - docker
  script:
    - docker build -t sample-app .
```

Runner cần có cả `linux` và `docker` trong danh sách tags. Nếu runner chỉ có tag `linux`, nó không đáp ứng yêu cầu của job này. Ngược lại, runner có tags `linux`, `docker`, `amd64` vẫn có thể nhận job vì nó chứa đầy đủ hai tags được yêu cầu.

Tag `docker` cũng không tự cài Docker hoặc bảo đảm lệnh `docker` hoạt động. Executor và môi trường runner phải được cấu hình để cung cấp công cụ, quyền truy cập và tài nguyên mà script cần. Tags chỉ giúp GitLab chọn runner dựa trên nhãn đã khai báo.

## Kết hợp job có tag và không tag

Giả sử project có hai runner:

- `runner-general` có tag `linux`, bật **Run untagged jobs**.
- `runner-docker` có tags `linux` và `docker`, tắt **Run untagged jobs**.

Pipeline sau có một job lint không cần môi trường đặc biệt và một job build image cần Docker:

```yaml
stages:
  - verify
  - build

lint:
  stage: verify
  script:
    - npm ci
    - npm run lint

build_image:
  stage: build
  tags:
    - linux
    - docker
  script:
    - docker build -t sample-app:$CI_COMMIT_SHORT_SHA .
```

Job `lint` là untagged nên có thể được `runner-general` nhận. `runner-docker` không nhận job này vì đã tắt `Run untagged jobs`. Job `build_image` yêu cầu cả `linux` và `docker`, vì vậy chỉ `runner-docker` đáp ứng tags trong ví dụ.

```mermaid
flowchart LR
    A[lint: không có tag] --> B[runner-general: linux, nhận untagged]
    C[build_image: linux + docker] --> D[runner-docker: linux + docker]
```

Ví dụ này giúp bạn phân chia công việc theo yêu cầu thực thi. Các job phổ thông có thể dùng runner tổng quát được phép nhận untagged job; các job cần Docker, GPU, kiến trúc CPU cụ thể hoặc môi trường triển khai nên khai báo tags rõ ràng và dùng runner được quản lý phù hợp.

## Runner còn phải đáp ứng những điều kiện nào?

Việc khớp tags và chính sách nhận untagged mới chỉ là một phần của quá trình chọn runner. Runner còn phải có khả năng phục vụ project và đang ở trạng thái có thể nhận việc.

| Điều kiện | Ý nghĩa khi GitLab chọn runner |
| --- | --- |
| Phạm vi runner | Project runner chỉ phục vụ project được gán; group runner phục vụ các project thuộc phạm vi group; instance runner phụ thuộc chính sách và quyền cho phép của instance. |
| Trạng thái hoạt động | Runner phải được bật, online và không bị pause. Runner offline hoặc paused không nhận job mới. |
| Tags | Nếu job có tags, runner phải có đủ tất cả tags được yêu cầu. |
| Run untagged jobs | Nếu job không có tags, runner phải bật tùy chọn này. |
| Protected runner | Runner được đánh dấu protected chỉ nhận các job thuộc ref được bảo vệ theo quy tắc GitLab áp dụng. |
| Khả năng thực thi | Executor, phiên bản công cụ, quyền hệ thống và tài nguyên của runner phải đáp ứng yêu cầu của script. |

Project runner, group runner và instance runner có phạm vi khác nhau. Một runner tồn tại trong hệ thống chưa chắc được phép chạy job của project hiện tại. Hãy kiểm tra runner có được project sử dụng hay không trước khi điều tra sâu về tags.

Runner có thể đã đủ điều kiện nhưng đang bận hoặc đã đạt giới hạn concurrency. Trong trường hợp đó, job có thể phải chờ đến khi runner có slot trống. Nếu runner sử dụng executor khác với yêu cầu của job, script vẫn có thể thất bại sau khi job được nhận.

## Bật hoặc tắt nhận job không tag

Trong project, mở **Settings > CI/CD > Runners** (tên hoặc vị trí mục có thể thay đổi theo phiên bản GitLab). Tìm runner được gán cho project và mở phần chỉnh sửa cấu hình. Kiểm tra các trường:

- **Tags:** danh sách tags runner dùng để khớp với tags trong job.
- **Run untagged jobs:** bật nếu runner được phép nhận các job không khai báo `tags`.
- **Protected:** bật nếu runner chỉ nên thực thi job trên các ref được bảo vệ theo chính sách của project.
- **Paused/Active:** xác nhận runner đang hoạt động và không bị tạm dừng.

Với group runner hoặc instance runner, thiết lập được quản lý ở phạm vi tương ứng và có thể do Maintainer, Owner hoặc administrator kiểm soát. Nếu bạn không có quyền sửa cấu hình runner, hãy nhờ người quản lý runner kiểm tra chính sách nhận job và phạm vi chia sẻ.

Không nên bật `Run untagged jobs` một cách đại trà cho runner có quyền truy cập môi trường nhạy cảm. Job không tag có thể được gửi đến runner đó nếu runner nằm trong phạm vi project và đủ điều kiện. Hãy dùng tags để định tuyến công việc cần môi trường đặc biệt, đồng thời giới hạn runner và secrets theo mức tin cậy của project/ref.

## Khi job ở trạng thái `pending`

Nếu job không có tags và ở trạng thái `pending`, hãy kiểm tra theo thứ tự:

1. **Job có thực sự không tag?** Kiểm tra cấu hình job sau khi áp dụng `default:tags` hoặc cấu hình kế thừa từ `extends`. Một job trông như không có `tags` trong phần khai báo riêng vẫn có thể nhận tags từ cấu hình dùng chung.
2. **Runner có được project sử dụng?** Kiểm tra runner thuộc project, group hoặc instance và phạm vi đó có bao gồm project hiện tại không.
3. **Run untagged jobs có bật không?** Nếu mọi runner khả dụng đều tắt tùy chọn này, không runner nào nhận job không tag.
4. **Runner có hoạt động không?** Kiểm tra runner đang online, active và không paused.
5. **Protected có phù hợp không?** Nếu runner chỉ chạy job trên ref được bảo vệ, kiểm tra branch hoặc tag của pipeline có đáp ứng điều kiện đó không.
6. **Runner có slot trống không?** Kiểm tra concurrency và các job đang chạy trên runner.

Với job có tags, kiểm tra tất cả tags của job có nằm trong tags của ít nhất một runner đủ điều kiện hay không. Đừng nhầm việc bật `Run untagged jobs` với việc cho phép runner bỏ qua tags của job.

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Job không tag luôn `pending` | Không có runner nào bật `Run untagged jobs`. | Bật tùy chọn trên runner phù hợp hoặc gán tags có chủ đích cho job. |
| Job có tag không được nhận | Runner thiếu một hoặc nhiều tags mà job yêu cầu. | Đồng bộ danh sách tags hoặc sửa yêu cầu tags của job theo môi trường cần dùng. |
| Runner thấy trong project nhưng không nhận job | Runner paused/offline, không thuộc phạm vi project hoặc đang hết slot. | Kiểm tra trạng thái, phạm vi chia sẻ và concurrency. |
| Job chạy trên runner không mong muốn | Nhiều runner đủ điều kiện nhận cùng job không tag. | Dùng tags cụ thể để giới hạn nơi thực thi hoặc điều chỉnh chính sách untagged. |
| Job chạy được nhưng lệnh thất bại | Executor hoặc môi trường runner thiếu công cụ/quyền cần thiết. | Kiểm tra image, executor, dependency và quyền hệ thống trong log job. |

## Bài thực hành

1. Tạo job `simple_check` không khai báo tags và quan sát runner nào nhận job.
2. Kiểm tra tùy chọn **Run untagged jobs** trên các runner khả dụng; tắt tùy chọn trên runner thử nghiệm và quan sát job có thể ở `pending` nếu không còn runner phù hợp.
3. Bật lại tùy chọn trên một runner tổng quát được phép chạy project và chạy lại pipeline.
4. Tạo job `build_image` với tags `linux` và `docker`; xác nhận chỉ runner có đủ cả hai tags mới đáp ứng job.
5. Thử bỏ một tag khỏi runner hoặc job trong môi trường thử nghiệm để quan sát kết quả định tuyến.
6. Đọc log job và thông tin runner để xác nhận executor thực tế có cung cấp công cụ mà script cần.

Khi hoàn thành, bạn có thể xác định vì sao một job không tag được nhận hoặc phải chờ, và cấu hình runner theo đúng yêu cầu thực thi. Chính sách `Run untagged jobs`, phạm vi runner, tags và trạng thái hoạt động cần được xem xét cùng nhau để pipeline vừa chạy ổn định vừa sử dụng đúng môi trường.
