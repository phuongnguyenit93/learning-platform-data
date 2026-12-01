# Runner tag để định tuyến job đến năng lực thực thi phù hợp

GitLab Runner thực thi các job được khai báo trong `.gitlab-ci.yml`. Một dự án có thể có nhiều Runner với môi trường và năng lực khác nhau: Linux hoặc Windows, Docker hoặc Shell executor, kiến trúc CPU khác nhau, hay những công cụ đã được cài đặt riêng. Để GitLab giao job đến Runner phù hợp, ta gắn tag cho Runner và khai báo các tag cần thiết trong job.

Tag là nhãn dùng để chọn Runner đủ điều kiện nhận job. Khi thiết kế pipeline, cần hiểu cách GitLab so khớp tag, cách xử lý job không có tag, cách đặt tag mặc định và cách chẩn đoán job chờ vì không có Runner phù hợp.

## 1. Vai trò của Runner tag

Runner là tác nhân nhận job từ GitLab và thực thi các lệnh trong `script` bằng executor đã cấu hình. Executor quyết định môi trường thực thi, ví dụ Shell, Docker hoặc Kubernetes. Tag giúp GitLab chọn trong số các Runner hiện có Runner nào được phép nhận một job cụ thể.

Tag của Runner được cấu hình trong phần quản lý Runner của GitLab. Tag của job được khai báo trong `.gitlab-ci.yml` bằng thuộc tính `tags`:

~~~yaml
build-linux:
  stage: build
  tags:
    - linux
    - docker
  script:
    - echo "Build on a Linux Docker runner"
~~~

Job `build-linux` yêu cầu một Runner có cả hai tag `linux` và `docker`. GitLab chỉ xem những Runner thỏa điều kiện tag cùng các điều kiện khả dụng khác là ứng viên nhận job.

Tag không tự cài đặt phần mềm, không đổi executor và không tạo ra năng lực mới cho Runner. Nếu gắn tag `docker` cho một Runner dùng Shell executor, GitLab vẫn chạy job bằng Shell executor đã cấu hình. Người quản trị cần gắn nhãn phản ánh đúng môi trường thực tế và duy trì môi trường đó nhất quán.

## 2. Quy tắc so khớp tag

GitLab yêu cầu Runner có **tất cả** tag được liệt kê trong job. Runner có thể có thêm tag khác mà job không yêu cầu.

Ví dụ, job khai báo:

~~~yaml
tags:
  - linux
  - docker
  - amd64
~~~

Các Runner sau được xét như sau:

| Tag trên Runner | Có phù hợp? | Lý do |
| --- | --- | --- |
| `linux`, `docker`, `amd64` | Có | Có đủ cả ba tag job yêu cầu. |
| `linux`, `docker`, `amd64`, `fast` | Có | Có đủ tag bắt buộc; tag bổ sung không gây trở ngại. |
| `linux`, `docker` | Không | Thiếu tag `amd64`. |
| `linux`, `amd64` | Không | Thiếu tag `docker`. |
| `windows`, `docker`, `amd64` | Không | Thiếu tag `linux`. |

Tag được so khớp theo tên chính xác và phân biệt chữ hoa chữ thường. Ví dụ `Linux` và `linux` là hai tag khác nhau. Nên thống nhất cách viết chữ thường, dấu gạch nối và danh mục tag trong toàn dự án để tránh sai khác khó phát hiện.

~~~mermaid
flowchart TD
    A[Job yêu cầu linux + docker + amd64] --> B{Runner có đủ cả ba tag?}
    B -->|Có| C[Runner đủ điều kiện theo tag]
    B -->|Không| D[Runner không nhận job này]
    C --> E{Runner đang hoạt động và được phép nhận job?}
    E -->|Có| F[Runner có thể nhận job]
    E -->|Không| G[Job tiếp tục chờ Runner phù hợp khác]
~~~

So khớp tag là một điều kiện chọn Runner, chưa phải bảo đảm job sẽ chạy ngay. Runner còn phải đang hoạt động, không bị pause, có slot thực thi và được phép nhận job từ dự án hoặc nhóm tương ứng. Các chính sách về Runner được bảo vệ và quyền truy cập cũng có thể giới hạn việc nhận job.

## 3. Định tuyến job đến các môi trường khác nhau

Một pipeline có thể có các job cần môi trường thực thi khác nhau. Ví dụ, dự án cần build trên Linux Docker và kiểm thử tương thích trên Windows:

~~~yaml
stages:
  - build
  - test

build-linux:
  stage: build
  tags:
    - linux
    - docker
    - amd64
  script:
    - echo "Build application on Linux"

test-windows:
  stage: test
  tags:
    - windows
    - powershell
    - amd64
  script:
    - Write-Output "Run compatibility tests on Windows"
~~~

Quản trị viên cần có ít nhất một Runner phù hợp cho mỗi nhóm tag mà job yêu cầu. Nếu chỉ có Runner Linux, `test-windows` sẽ không thể được thực thi cho đến khi có Runner Windows phù hợp hoặc cấu hình job được thay đổi đúng với môi trường có sẵn.

Có thể dùng tag để thể hiện nhiều thuộc tính của năng lực thực thi:

- Hệ điều hành: `linux`, `windows`, `macos`.
- Executor hoặc môi trường đã chuẩn hóa: `docker`, `shell`, `kubernetes`.
- Kiến trúc: `amd64`, `arm64`.
- Nhóm công cụ: `node20`, `java21`, `android-sdk`.
- Đặc tính vận hành: `large-memory`, `gpu`, `fast-io`.

Các tag trên chỉ là quy ước đặt tên. Chúng có ý nghĩa khi Runner được cấu hình đúng và thật sự có năng lực tương ứng. Ví dụ, tag `java21` không cài JDK 21; quản trị viên phải cài đặt hoặc cung cấp JDK 21 trong image hay môi trường Runner.

## 4. Job không khai báo tag và Runner nhận untagged job

Job không có thuộc tính `tags` là untagged job. Để Runner nhận loại job này, cấu hình Runner phải cho phép **Run untagged jobs**. Nếu tùy chọn đó bị tắt, Runner không nhận job không có tag, kể cả khi Runner đang online và không có job nào khác.

Ví dụ:

~~~yaml
quick-check:
  stage: test
  script:
    - echo "Run a job without runner tags"
~~~

Job `quick-check` không yêu cầu tag cụ thể. GitLab có thể giao job cho Runner phù hợp được phép nhận untagged job. Nếu tất cả Runner của dự án đều tắt tùy chọn này, job có thể ở trạng thái `pending`.

Khi job có tag, Runner phải có đủ tất cả tag của job. Một Runner không có tag phù hợp không thể nhận job chỉ vì nó cho phép chạy untagged job. Tùy chọn Run untagged jobs chỉ áp dụng cho job không khai báo tag.

| Cấu hình job | Cấu hình Runner | Kết quả |
| --- | --- | --- |
| Không có `tags` | Cho phép Run untagged jobs | Runner có thể nhận job nếu đáp ứng các điều kiện khác. |
| Không có `tags` | Không cho phép Run untagged jobs | Runner không nhận job đó. |
| Có `tags: [linux]` | Runner có tag `linux` | Runner có thể nhận job nếu đáp ứng các điều kiện khác. |
| Có `tags: [linux]` | Runner chỉ có tag `docker` | Runner không nhận job đó. |

## 5. Khai báo tag mặc định cho job

Nếu nhiều job trong dự án dùng cùng nhóm Runner, có thể khai báo tag mặc định ở cấp cao nhất bằng `default: tags`. Các job không tự khai báo `tags` sẽ nhận danh sách mặc định:

~~~yaml
default:
  tags:
    - linux
    - docker

stages:
  - verify
  - test

lint:
  stage: verify
  script:
    - echo "Lint on the default Linux Docker runner"

unit-tests:
  stage: test
  script:
    - echo "Test on the default Linux Docker runner"

windows-tests:
  stage: test
  tags:
    - windows
    - powershell
  script:
    - Write-Output "Test on Windows"
~~~

Trong ví dụ, `lint` và `unit-tests` dùng tag mặc định `linux` và `docker`. `windows-tests` khai báo `tags` riêng nên dùng danh sách `windows` và `powershell`; danh sách này thay thế tag mặc định, không tự động cộng thêm hai tag mặc định.

`default: tags` giúp giảm lặp lại cấu hình, nhưng chỉ nên dùng khi phần lớn job thật sự chạy trên cùng nhóm Runner. Với job cần môi trường khác, khai báo tag riêng để việc định tuyến rõ ràng.

## 6. Kết hợp tag với Runner được bảo vệ

Runner tag giúp chọn môi trường thực thi; chính sách bảo vệ Runner giúp giới hạn những ref hoặc luồng công việc nào được phép sử dụng Runner đó. Với job triển khai production hoặc xử lý tài nguyên nhạy cảm, có thể cấu hình Runner được bảo vệ (protected runner) và chỉ cho phép nó phục vụ các ref được bảo vệ theo chính sách GitLab.

Ví dụ, job triển khai production có thể yêu cầu tag chuyên biệt:

~~~yaml
deploy-production:
  stage: deploy
  tags:
    - linux
    - production-deploy
  script:
    - ./scripts/deploy-production.sh
~~~

Quản trị viên cần cấu hình Runner có tag `linux` và `production-deploy`, đồng thời áp dụng thiết lập protected phù hợp trong GitLab. Có tag đúng vẫn chưa đủ nếu Runner bị giới hạn theo ref, dự án hoặc quyền sử dụng.

Không xem tag như một ranh giới bảo mật. Người có quyền sửa `.gitlab-ci.yml` có thể thay đổi tag mà job yêu cầu; do đó tag không thay thế kiểm soát quyền, protected branches/tags, protected environments, quyền truy cập Runner hoặc bảo vệ secrets. Hãy dùng các cơ chế bảo vệ tương ứng để quyết định ai có thể chạy công việc nhạy cảm và trên ref nào.

## 7. Thiết kế danh mục tag dễ quản lý

Một danh mục tag tốt giúp người viết pipeline chọn đúng năng lực mà không phải biết từng Runner cụ thể. Nên đặt tên theo nhóm đặc tính có ý nghĩa và duy trì danh sách thống nhất:

| Nhóm | Ví dụ | Mục đích |
| --- | --- | --- |
| Hệ điều hành | `linux`, `windows` | Chọn môi trường tương thích với lệnh và công cụ. |
| Executor hoặc môi trường | `docker`, `shell` | Chọn nhóm Runner đã cấu hình executor tương ứng. |
| Kiến trúc | `amd64`, `arm64` | Chọn máy hoặc image phù hợp kiến trúc. |
| Công cụ | `java21`, `node20` | Chọn Runner đã cài đặt hoặc cung cấp phiên bản công cụ cần thiết. |
| Tài nguyên | `large-memory`, `gpu` | Chọn nhóm Runner có tài nguyên đặc thù. |
| Mục đích triển khai | `staging-deploy`, `production-deploy` | Định tuyến đến nhóm Runner chuyên cho môi trường phát hành. |

Một số nguyên tắc nên áp dụng:

- Dùng tên mô tả năng lực hoặc mục đích, không dùng tên cá nhân hay tên máy dễ thay đổi.
- Giữ cách viết nhất quán, ví dụ chữ thường và dấu gạch nối.
- Chỉ tạo tag khi có nhu cầu định tuyến cụ thể; tránh một danh sách quá dài và khó duy trì.
- Không gắn tag cho Runner nếu môi trường thực tế không đáp ứng năng lực được mô tả.
- Ghi lại chủ sở hữu và ý nghĩa của tag trong quy trình vận hành dự án hoặc nhóm.
- Rà soát tag của job khi Runner được nâng cấp, thay image, đổi executor hoặc ngừng hoạt động.

Tag quá chung như `build` hoặc `test` thường không giúp phân biệt năng lực môi trường. Nếu mọi Runner đều mang cùng tag đó, job có thể được định tuyến đến môi trường không tương thích. Hãy kết hợp tag đủ cụ thể, ví dụ `linux`, `docker` và `arm64`.

## 8. Chẩn đoán job ở trạng thái pending

Khi job ở trạng thái `pending`, GitLab chưa tìm được Runner nhận job hoặc chưa có Runner phù hợp sẵn sàng. Với vấn đề định tuyến tag, hãy kiểm tra theo trình tự:

1. Mở cấu hình job và ghi lại toàn bộ tag trong `tags`.
2. Mở phần quản lý Runner của dự án hoặc nhóm và xác định Runner nào có đủ tất cả tag đó.
3. Kiểm tra Runner có đang online, không bị pause và còn slot thực thi hay không.
4. Kiểm tra Runner có quyền truy cập dự án và có bị giới hạn theo ref hoặc trạng thái protected hay không.
5. Nếu job không có `tags`, kiểm tra tùy chọn Run untagged jobs của Runner.
6. Nếu dùng `default: tags`, kiểm tra job có khai báo `tags` riêng để thay thế danh sách mặc định hay không.
7. Kiểm tra chính tả, chữ hoa/chữ thường và tag dư hoặc thiếu giữa job với Runner.

Một số tình huống phổ biến:

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Job có tag nhưng luôn `pending` | Không Runner nào có đủ toàn bộ tag | Bổ sung tag đúng cho Runner phù hợp hoặc sửa tag job theo năng lực có sẵn. |
| Job không có tag nhưng `pending` | Runner tắt Run untagged jobs | Bật tùy chọn nếu chính sách dự án cho phép, hoặc khai báo tag cụ thể cho job. |
| Job chạy trên môi trường không mong muốn | Tag quá chung hoặc gắn sai cho Runner | Chuẩn hóa danh mục tag và sửa nhãn Runner phản ánh đúng môi trường. |
| Job triển khai không nhận Runner | Runner được bảo vệ hoặc ref không đáp ứng chính sách | Kiểm tra protected runner, protected branch/tag và quyền của dự án. |
| Job Windows được giao vào Runner Linux | Tag không thể hiện đúng hệ điều hành hoặc bị gắn sai | Dùng tag hệ điều hành rõ ràng và xác minh môi trường Runner. |

Thông báo trong trang job thường cho biết GitLab không tìm thấy Runner phù hợp hoặc Runner không được phép nhận job. Hãy kết hợp thông báo đó với danh sách tag thực tế và cấu hình Runner để xác định nguyên nhân.

## 9. Thực hành

Tạo hai nhóm Runner trong dự án hoặc môi trường lab: một nhóm có tag `linux`, `docker`, `amd64`; nhóm còn lại có tag `windows`, `powershell`, `amd64`. Khai báo hai job `build-linux` và `test-windows`, mỗi job yêu cầu đúng nhóm tag tương ứng. Chạy pipeline và kiểm tra Runner nào đã nhận từng job.

Tiếp theo, thêm tag `fast` vào job Linux nhưng chưa gắn tag đó cho Runner. Quan sát job ở trạng thái `pending`, sau đó thêm tag `fast` cho một Runner phù hợp và chạy lại. Thử bỏ một tag trong danh sách job để thấy Runner có ít tag hơn vẫn có thể nhận job nếu nó đáp ứng tất cả tag còn lại.

Cuối cùng, tạo một job không có `tags`. Thử tắt rồi bật Run untagged jobs trên Runner lab để quan sát khác biệt. Thêm `default: tags` vào file cấu hình, rồi khai báo tag riêng cho job Windows để xác nhận job đó dùng danh sách riêng. Ghi lại cách tag, trạng thái Runner và chính sách protected cùng ảnh hưởng đến việc GitLab chọn Runner.

## Tài liệu tham khảo

- [GitLab Docs: Use tags to control which jobs a runner can run](https://docs.gitlab.com/ci/runners/configure_runners/#use-tags-to-control-which-jobs-a-runner-can-run)
- [GitLab Docs: Select a runner for a job](https://docs.gitlab.com/ci/runners/)
