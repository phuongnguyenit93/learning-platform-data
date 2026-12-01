# Runner là gì và quan hệ với GitLab Runner được cài trên máy

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Một job chỉ được thực thi khi có runner phù hợp nhận nó. Vì vậy, để hiểu pipeline chạy ở đâu, vì sao job ở trạng thái pending và cách cấp tài nguyên an toàn, cần phân biệt runner được cấu hình trong GitLab với chương trình GitLab Runner được cài trên máy thực thi.

Bài học này giải thích runner, GitLab Runner và thành phần runner manager, đồng thời mô tả cách một job đi từ GitLab đến máy chạy. Sau bài học, người học có thể:

- Phân biệt khái niệm runner trong GitLab với ứng dụng GitLab Runner cài trên máy.
- Mô tả vai trò của runner manager và executor trong quá trình thực thi job.
- Giải thích phạm vi project, group và instance của runner.
- Hiểu cách GitLab chọn runner bằng tags, trạng thái và các điều kiện bảo vệ.
- Mô tả quy trình cài đặt, tạo và đăng ký runner ở mức khái niệm.
- Đọc cấu hình runner cơ bản và liên hệ nó với `tags`, `image` trong `.gitlab-ci.yml`.
- Nhận biết các vấn đề vận hành và nguyên tắc bảo vệ máy chạy job.

## 1. Runner là gì?

Trong GitLab CI/CD, runner là thành phần nhận và thực thi job do GitLab điều phối. Runner cung cấp môi trường và tài nguyên để chạy các lệnh trong `script`, chẳng hạn CPU, bộ nhớ, hệ điều hành, công cụ build, kết nối mạng và quyền truy cập cần thiết.

Một pipeline có thể chứa nhiều job. GitLab lưu cấu hình pipeline, xác định job nào cần chạy và đưa các job đó vào hàng đợi. Runner phù hợp nhận job, thực thi lệnh, gửi log và trạng thái về GitLab. GitLab hiển thị kết quả để người phát triển theo dõi.

Runner không phải là job hay stage. Job mô tả công việc cần làm; stage nhóm các job theo giai đoạn; runner là nơi nhận và thực thi job.

## 2. Phân biệt runner trong GitLab và ứng dụng GitLab Runner

Hai cách gọi này thường bị dùng lẫn nhau trong hội thoại, nhưng chúng chỉ hai phần có vai trò khác nhau:

| Thành phần | Nơi tồn tại | Vai trò |
| --- | --- | --- |
| Runner record trong GitLab | GitLab project, group hoặc instance | Đại diện cho runner được cấu hình và quản lý trong GitLab; chứa các thiết lập như phạm vi, tags, trạng thái và quyền nhận job. |
| GitLab Runner | Máy chủ, máy ảo, máy cá nhân hoặc môi trường container | Ứng dụng mã nguồn mở được cài và chạy như một tiến trình/dịch vụ để kết nối GitLab, nhận job và thực thi chúng. |
| Runner manager | Máy hoặc môi trường đang chạy một tiến trình GitLab Runner đã cấu hình | Phiên chạy cụ thể quản lý việc hỏi job và giao job cho executor. Một runner có thể được phục vụ bởi một hoặc nhiều manager tùy kiến trúc triển khai. |
| Executor | Thành phần do GitLab Runner sử dụng | Quyết định job được chạy trực tiếp trên host, trong container hay trong môi trường khác. |

Có thể hình dung runner record là danh tính và cấu hình được GitLab nhận biết; GitLab Runner là phần mềm chạy ở hạ tầng của tổ chức; runner manager là một tiến trình cụ thể của phần mềm đó đang kết nối và làm việc. Khi nói ngắn gọn “runner chạy job”, người dùng thường đang nói tới cả cấu hình runner lẫn tiến trình GitLab Runner đứng phía sau.

GitLab Runner không phải GitLab Server. GitLab Server quản lý repository, pipeline, quyền và hàng đợi job. GitLab Runner chạy bên ngoài GitLab Server hoặc trên hạ tầng được chỉ định, rồi liên lạc với GitLab qua mạng để lấy công việc và gửi kết quả.

## 3. Job đi từ GitLab đến máy chạy như thế nào?

Luồng xử lý cơ bản gồm các bước:

```mermaid
sequenceDiagram
    participant Dev as Người phát triển
    participant Git as GitLab
    participant Runner as GitLab Runner
    participant Exec as Executor / môi trường chạy
    Dev->>Git: Push commit hoặc tạo merge request
    Git->>Git: Tạo pipeline và đưa job vào hàng đợi
    Runner->>Git: Hỏi job đang chờ
    Git-->>Runner: Giao job phù hợp
    Runner->>Exec: Chuẩn bị môi trường và chạy script
    Exec-->>Runner: Log, artifact và mã thoát
    Runner->>Git: Gửi trạng thái và kết quả
    Git-->>Dev: Hiển thị trạng thái pipeline
```

GitLab Runner thường chủ động kết nối tới GitLab để hỏi và nhận job. Mô hình này cho phép runner nằm trong mạng nội bộ mà không cần GitLab Server chủ động mở kết nối vào từng máy runner. Máy chạy vẫn cần kết nối mạng outbound tới GitLab và các registry, package repository hoặc dịch vụ mà job sử dụng.

Runner chỉ nhận job khi thỏa các điều kiện phù hợp. GitLab xem xét phạm vi runner, tags, trạng thái hoạt động, lựa chọn nhận job không tag và các ràng buộc như protected runner. Nếu không có runner phù hợp, job sẽ chờ trong hàng đợi ở trạng thái pending.

## 4. Phạm vi của runner: project, group và instance

GitLab hỗ trợ quản lý runner ở nhiều phạm vi. Phạm vi xác định project nào có thể sử dụng runner:

| Phạm vi | Project có thể sử dụng | Trường hợp phù hợp |
| --- | --- | --- |
| Project runner | Project được gán runner đó | Một dự án cần môi trường, công cụ hoặc quyền triển khai riêng. |
| Group runner | Các project thuộc group được phép sử dụng | Nhiều dự án trong cùng nhóm dùng chung toolchain hoặc hạ tầng build. |
| Instance runner | Các project trong GitLab instance theo chính sách quản trị | Tổ chức cung cấp năng lực CI/CD dùng chung cho nhiều group. |

Runner dùng chung giúp giảm chi phí vận hành và dễ mở rộng, nhưng cần kiểm soát quyền truy cập vì job có thể thực thi mã do repository cung cấp. Với công việc nhạy cảm như deploy production, truy cập mạng nội bộ hoặc sử dụng credentials đặc quyền, nên giới hạn project được phép dùng runner và áp dụng bảo vệ phù hợp.

Phạm vi rộng không có nghĩa runner tự động nhận mọi job. Tags, trạng thái, thiết lập nhận job không tag và các điều kiện bảo vệ vẫn có thể giới hạn job nào được runner nhận.

## 5. Tags giúp GitLab chọn runner

Runner có thể được gán một hoặc nhiều tag, ví dụ `linux`, `docker`, `windows`, `gpu` hoặc `deploy-staging`. Job có thể khai báo tags trong `.gitlab-ci.yml`:

```yaml
build_linux:
  stage: build
  tags:
    - linux
    - docker
  image: node:22-alpine
  script:
    - npm ci
    - npm run build
```

Trong ví dụ, runner phải có cả hai tag `linux` và `docker` mới khớp job. Điều kiện tags là phép AND: job yêu cầu nhiều tag thì runner phải có đủ tất cả các tag đó. Tags là nhãn định tuyến; chúng không cài phần mềm, không tạo Docker executor và không đảm bảo runner có đủ CPU hay bộ nhớ.

Một runner có thể được cấu hình nhận job không khai báo tags (run untagged). Nếu job không có tag và runner tắt tùy chọn này, runner sẽ không nhận job đó. Ngược lại, nếu job có tag mà runner không có đủ tag tương ứng, runner cũng không nhận job.

Nên đặt tag theo năng lực thực tế và mục đích sử dụng. Ví dụ `linux-docker` có thể mô tả một nhóm runner dùng Linux và Docker; `deploy-production` có thể chỉ một nhóm runner triển khai production được giới hạn quyền. Không nên thêm tag tùy tiện chỉ để làm job hết pending, vì có thể đưa job vào sai môi trường.

## 6. Executor quyết định job chạy ở đâu

GitLab Runner hỗ trợ nhiều executor. Executor là cấu hình quan trọng vì nó quyết định mức cô lập và môi trường mà script sử dụng.

| Executor | Cách thực thi | Đặc điểm và lưu ý |
| --- | --- | --- |
| Shell | Chạy lệnh trực tiếp trên máy cài GitLab Runner | Dễ thiết lập, sử dụng công cụ có trên host; các job có thể ảnh hưởng tới cùng hệ thống tệp và tài nguyên của host. |
| Docker | Chạy job trong container từ image được chọn | Môi trường dễ tái lập hơn; công cụ phụ thuộc image. Cần Docker Engine và cấu hình quyền phù hợp. |
| Kubernetes | Tạo pod để chạy job trong cluster | Phù hợp mở rộng theo nhu cầu; cần cấu hình quyền truy cập cluster, namespace và tài nguyên. |
| Các executor khác | Chạy trên môi trường hoặc nền tảng được hỗ trợ | Chọn theo hạ tầng, khả năng cô lập và yêu cầu vận hành của tổ chức. |

Với Shell executor, trường `image` trong job không tạo container và không thay đổi hệ điều hành của máy host. Với Docker executor, `image` xác định môi trường container mà job sử dụng:

```yaml
test:
  stage: test
  image: node:22-alpine
  tags:
    - linux
    - docker
  script:
    - node --version
    - npm ci
    - npm test
```

Job này cần một runner có thể dùng Docker executor và có đủ tag. Nếu runner thực tế dùng Shell executor, `image: node:22-alpine` không tự cài Node.js trên máy đó.

## 7. Cài đặt và đăng ký GitLab Runner

Để một máy có thể nhận job, cần có ứng dụng GitLab Runner và một runner record được cấu hình trong GitLab. Quy trình tổng quát như sau:

1. **Chọn hạ tầng:** xác định máy Linux, Windows, máy ảo, host container hoặc Kubernetes sẽ thực thi job.
2. **Cài GitLab Runner:** cài ứng dụng phù hợp hệ điều hành và kiến trúc, sau đó chạy dưới dạng dịch vụ hoặc tiến trình được quản lý.
3. **Tạo runner trong GitLab:** chọn phạm vi project, group hoặc instance theo nhu cầu và thiết lập tags, quyền nhận job cùng các ràng buộc cần thiết.
4. **Lấy runner authentication token:** GitLab cung cấp thông tin xác thực để ứng dụng GitLab Runner liên kết với runner record.
5. **Đăng ký/cấu hình runner:** cung cấp GitLab URL, token và executor; cấu hình thêm image mặc định hoặc thông số môi trường nếu cần.
6. **Khởi động và xác minh:** bảo đảm dịch vụ GitLab Runner hoạt động, có thể kết nối GitLab và xuất hiện ở trạng thái phù hợp trong trang quản lý runner.
7. **Kiểm tra bằng job thử:** tạo một job nhỏ có tag phù hợp, in phiên bản công cụ và xác nhận job được runner nhận, thực thi và gửi kết quả.

GitLab đã chuyển sang mô hình runner authentication token cho quy trình tạo runner hiện đại. Không nên nhầm token xác thực runner với registration token kiểu cũ. Token là thông tin nhạy cảm: chỉ cung cấp cho người quản trị runner, lưu trong cấu hình bảo vệ phù hợp và không commit vào repository, log hoặc artifact.

## 8. Cấu hình GitLab Runner trên máy

Ứng dụng GitLab Runner thường lưu cấu hình trong file `config.toml`. Đường dẫn cụ thể phụ thuộc cách cài đặt và hệ điều hành. Ví dụ minh họa một runner dùng Docker executor:

```toml
concurrent = 4

[[runners]]
  name = "linux-docker-runner"
  url = "https://gitlab.example.com"
  token = "glrt-REDACTED"
  executor = "docker"

  [runners.docker]
    image = "alpine:3.20"
    privileged = false
    volumes = ["/cache"]
```

Ý nghĩa các thiết lập chính:

- `concurrent`: giới hạn tổng số job có thể chạy đồng thời trong tiến trình GitLab Runner theo cấu hình.
- `[[runners]]`: khai báo một runner được quản lý bởi ứng dụng.
- `name`: tên giúp quản trị viên nhận diện runner.
- `url`: địa chỉ GitLab mà runner kết nối.
- `token`: token xác thực runner; ví dụ trên đã được che và không phải token dùng được.
- `executor`: loại môi trường thực thi, ở đây là Docker.
- `image`: image mặc định nếu job không chỉ định image riêng.
- `privileged`: điều khiển chế độ privileged của container; chỉ bật khi có yêu cầu rõ ràng và đã đánh giá rủi ro.
- `volumes`: các volume được gắn vào container, ví dụ vùng cache.

Đây là cấu hình minh họa, không phải file hoàn chỉnh để sao chép cho mọi máy. Các giá trị như URL, đường dẫn volume, giới hạn tài nguyên, chính sách mạng và quyền truy cập cần được điều chỉnh theo hạ tầng. Không đưa token thật vào ví dụ, tài liệu công khai hoặc hệ thống quản lý mã nguồn.

## 9. Quan sát trạng thái và xử lý lỗi runner

Trang quản lý runner trong GitLab giúp quản trị viên xem runner thuộc phạm vi nào, tag gì, đang hoạt động hay bị pause, và runner có nhận job phù hợp hay không. Tên trạng thái hiển thị có thể thay đổi theo phiên bản GitLab, nhưng các dấu hiệu vận hành thường gặp gồm:

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Job ở trạng thái pending | Không có runner phù hợp, runner offline hoặc đang bận. | Kiểm tra runner scope, trạng thái, tags và giới hạn concurrency. |
| Runner không nhận job có tag | Runner thiếu một trong các tag job yêu cầu. | So sánh toàn bộ tag của job và runner. |
| Job không tag không được nhận | Runner không bật nhận untagged jobs. | Kiểm tra tùy chọn run untagged và cân nhắc gán tag rõ ràng cho job. |
| Job cần runner protected nhưng không được nhận | Ref hoặc runner không đáp ứng điều kiện bảo vệ. | Kiểm tra protected branch/tag, protected runner và quyền của pipeline. |
| Job lỗi trước khi chạy script | Executor không khởi tạo được, thiếu image hoặc lỗi quyền. | Xem log runner, Docker/Kubernetes và cấu hình executor. |
| Job chạy lâu hoặc xếp hàng dài | Thiếu năng lực CPU/bộ nhớ hoặc concurrency quá thấp. | Theo dõi tải host, số job đồng thời và thời gian chờ. |
| Runner không kết nối GitLab | DNS, mạng, proxy, TLS hoặc token không hợp lệ. | Kiểm tra log dịch vụ, URL, kết nối outbound và thông tin xác thực. |

Khi điều tra job pending, hãy kiểm tra runner trước khi sửa script. Một job chưa được runner nhận thì chưa thực thi bất kỳ lệnh nào trong `script`; lỗi ở giai đoạn này thường nằm ở phạm vi, tags, trạng thái hoặc kết nối.

## 10. Bảo vệ runner và môi trường thực thi

Runner thực thi mã của repository. Vì vậy, người có quyền sửa `.gitlab-ci.yml` hoặc nội dung script có thể khiến runner chạy các lệnh trong phạm vi quyền mà runner được cấp. Cần xem runner như một hạ tầng thực thi có ranh giới bảo mật.

Một số nguyên tắc quan trọng:

- Dùng runner riêng hoặc phạm vi hẹp cho job triển khai, truy cập mạng nội bộ và công việc cần credentials đặc quyền.
- Bật protected runner và bảo vệ branch/tag phù hợp khi job chỉ được phép chạy từ mã đã được kiểm soát.
- Không chạy job không tin cậy trên máy Shell executor dùng chung với dữ liệu hoặc quyền nhạy cảm.
- Hạn chế quyền tài khoản dịch vụ GitLab Runner; không cấp quyền quản trị host nếu job không cần.
- Với Docker executor, tránh bật privileged mode nếu không thực sự cần; kiểm soát socket Docker và volume được mount.
- Không để token, khóa SSH hoặc mật khẩu trong repository, image công khai, log hoặc artifact.
- Cập nhật GitLab Runner và image thực thi; theo dõi lỗ hổng của hệ điều hành và công cụ được cài.
- Theo dõi tài nguyên, giới hạn số job đồng thời và dọn dẹp workspace phù hợp.

Với job từ merge request của nhánh hoặc fork không đáng tin cậy, cần xem xét kỹ runner nào được phép nhận job và secret nào có thể xuất hiện trong môi trường. Runner dùng chung cho nhiều nhóm nên có chính sách cô lập và phân quyền rõ ràng.

## 11. Ví dụ kết nối runner với pipeline

Giả sử tổ chức có một runner Linux dùng Docker executor, được gán tags `linux` và `docker`. File `.gitlab-ci.yml` có thể yêu cầu runner đó như sau:

```yaml
stages:
  - verify
  - build

lint:
  stage: verify
  tags:
    - linux
    - docker
  image: node:22-alpine
  script:
    - npm ci
    - npm run lint

build:
  stage: build
  tags:
    - linux
    - docker
  image: node:22-alpine
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
```

Khi pipeline được tạo, GitLab tìm runner trong phạm vi project có thể sử dụng và thỏa các điều kiện. Runner có đủ hai tag sẽ là ứng viên. GitLab Runner đã cài trên máy hỏi job, nhận job khi được chọn, dùng Docker executor để tạo container từ image Node.js, chạy lệnh và gửi trạng thái cùng artifact về GitLab.

Nếu đổi tags của job thành `windows`, runner Linux ở ví dụ không còn phù hợp. Nếu bỏ tag mà runner không bật nhận untagged jobs, job có thể pending dù runner đang online. Nếu runner dùng Shell executor, `image` không tạo container Node.js; máy host phải tự có Node.js và npm.

## 12. Khi nào nên dùng runner riêng và khi nào nên dùng runner dùng chung?

Runner dùng chung phù hợp cho các job build và test thông thường khi môi trường thực thi đã chuẩn hóa và không cần quyền đặc biệt. Nó giúp tận dụng tài nguyên và giảm công sức quản trị.

Runner riêng phù hợp khi dự án cần toolchain đặc thù, phần cứng riêng, kết nối tới hệ thống nội bộ, yêu cầu tuân thủ hoặc quyền triển khai hạn chế. Ví dụ, job deploy production có thể chỉ được định tuyến tới runner được bảo vệ, nằm trong mạng triển khai và chỉ cho phép ref đã bảo vệ sử dụng.

Việc chọn runner nên dựa trên loại job, độ tin cậy của mã nguồn, quyền truy cập và nhu cầu tài nguyên. Runner càng có quyền lớn thì phạm vi project và người có thể kích hoạt job càng cần được giới hạn.

## 13. Nguyên tắc vận hành runner ổn định

- Phân biệt runner record trong GitLab, GitLab Runner được cài trên máy và runner manager đang kết nối.
- Chọn phạm vi project, group hoặc instance phù hợp với đối tượng sử dụng.
- Dùng tags mô tả năng lực thực tế và kiểm tra điều kiện nhận untagged jobs.
- Chọn executor theo nhu cầu cô lập, khả năng mở rộng và công cụ cần có.
- Giữ runner authentication token an toàn và quản lý vòng đời xác thực theo chính sách tổ chức.
- Theo dõi trạng thái, log, concurrency và tài nguyên để xử lý job pending hoặc job chậm.
- Giới hạn quyền và tách runner cho công việc nhạy cảm.
- Kiểm tra pipeline thử để xác nhận runner thực sự nhận đúng job và gửi kết quả về GitLab.

Khi hiểu quan hệ giữa runner record, ứng dụng GitLab Runner, runner manager và executor, người phát triển có thể xác định job sẽ chạy trên hạ tầng nào, vì sao job được hoặc không được nhận, và cần cấu hình gì để pipeline vận hành an toàn, ổn định.
