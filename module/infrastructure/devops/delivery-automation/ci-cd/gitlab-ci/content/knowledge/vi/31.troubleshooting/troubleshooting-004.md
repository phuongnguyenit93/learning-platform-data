# Lệnh chạy được cục bộ nhưng thất bại trong executor của CI

Trong module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, pipeline được tổ chức bằng job, stage, rule và runner để tự động hóa build, kiểm thử, đóng gói và triển khai. Một lỗi thường gặp là lệnh chạy thành công trên máy lập trình viên nhưng thất bại khi GitLab Runner thực thi job. Nguyên nhân thường nằm ở khác biệt giữa hai môi trường: hệ điều hành, shell, image, phiên bản công cụ, quyền truy cập, biến môi trường, mạng hoặc tài nguyên.

Bài học này hướng dẫn cách xác định đúng môi trường đã chạy job, thu thập bằng chứng an toàn, tái hiện lỗi trong điều kiện gần với executor và sửa pipeline để kết quả ổn định giữa máy cá nhân với CI.

## 1. Hiểu vì sao cùng một lệnh cho kết quả khác nhau

Máy cá nhân và executor của CI không nhất thiết có cùng điều kiện thực thi. Trên máy cá nhân, một lệnh có thể sử dụng công cụ đã cài sẵn, cấu hình shell trong profile, file cấu hình nằm ngoài repository hoặc thông tin xác thực được lưu từ trước. Job CI thường chạy trong môi trường được tạo mới, với thư mục làm việc, tài khoản, biến môi trường và giới hạn tài nguyên do runner quyết định.

Trước khi tìm nguyên nhân, cần xác định loại executor:

| Executor | Môi trường thực thi | Điểm cần kiểm tra |
| --- | --- | --- |
| Shell | Lệnh chạy trực tiếp trên máy cài GitLab Runner | Hệ điều hành của runner, shell được cấu hình, `PATH`, tài khoản chạy dịch vụ và các công cụ cài trên host |
| Docker | Job chạy trong container được tạo từ image | Image và phiên bản image, entrypoint, user trong container, mount, mạng và các service container |
| Kubernetes | Job chạy trong pod trên Kubernetes | Image của container, cấu hình pod, service account, security context, DNS, network policy, request/limit tài nguyên và volume |

Với Docker hoặc Kubernetes executor, khóa `image` trong `.gitlab-ci.yml` xác định môi trường container của job. Với Shell executor, khóa `image` không thay đổi môi trường chạy lệnh; job sử dụng shell và công cụ trên máy runner. Vì vậy, chỉ thêm `image` vào YAML sẽ không sửa được lỗi thiếu công cụ trên một Shell runner.

Một pipeline cũng có thể thất bại trước khi chạy đến lệnh cần điều tra. Hãy phân biệt các tình huống sau:

- Job chưa được runner nhận: kiểm tra trạng thái runner, tag, rule, giới hạn concurrency và khả năng nhận job.
- Job thất bại khi chuẩn bị môi trường: kiểm tra việc tải image, tạo pod/container, checkout mã nguồn, mount volume và kết nối tới registry.
- Job đã chạy script nhưng một lệnh trả mã thoát khác `0`: tập trung vào lệnh lỗi, đầu vào và môi trường của lệnh đó.
- Lệnh chạy xong nhưng bước sau thất bại: kiểm tra artifact, cache, output path, quyền truy cập và quan hệ phụ thuộc giữa các job.

Việc xác định đúng giai đoạn giúp tránh sửa nhầm mã nguồn khi lỗi thực tế nằm ở cấu hình runner hoặc quá trình khởi tạo job.

## 2. Đọc log và xác định điểm thất bại

Mở job log trong pipeline và tìm lệnh đầu tiên có dấu hiệu thất bại. Ghi lại tên job, stage, runner, executor nếu biết, dòng lệnh, thông báo lỗi và mã thoát. Đừng chỉ dựa vào dòng cuối cùng của log: một bước dọn dẹp hoặc thông báo tổng kết có thể xuất hiện sau nguyên nhân ban đầu.

Một số thông báo thường gặp và hướng điều tra:

| Dấu hiệu | Khả năng cần kiểm tra |
| --- | --- |
| `command not found` | Công cụ chưa được cài, `PATH` khác, hoặc lệnh chỉ có trong shell profile trên máy cá nhân |
| `Permission denied` | File thiếu quyền thực thi, user của job khác, quyền thư mục hoặc volume không phù hợp |
| `No such file or directory` | Sai thư mục làm việc, tên file khác chữ hoa/chữ thường, file không được checkout hoặc đường dẫn phụ thuộc máy cá nhân |
| `bad interpreter` hoặc ký tự `^M` | Shebang không hợp lệ, shell không tồn tại trong image hoặc file script dùng line ending CRLF |
| `Connection refused`, timeout hoặc lỗi phân giải tên | Service chưa sẵn sàng, hostname/port sai, DNS, proxy, firewall hoặc network policy |
| Lỗi chỉ xuất hiện ở một runner | Khác biệt về image, kiến trúc CPU, cấu hình runner, phiên bản công cụ, quyền hoặc tài nguyên |
| Chạy riêng từng bước thành công nhưng pipeline thất bại | Job chạy trên môi trường sạch, thiếu artifact, phụ thuộc vào trạng thái từ job trước hoặc thứ tự thực thi khác |

Nếu log chưa đủ thông tin, thêm một bước chẩn đoán ngắn vào job bị lỗi hoặc tạo job chẩn đoán dùng cùng runner tag và image. Chỉ in thông tin cần thiết; không in toàn bộ biến môi trường vì chúng có thể chứa token, mật khẩu hoặc thông tin nhạy cảm.

Ví dụ job chẩn đoán tối giản:

```yaml
diagnose_executor:
  stage: test
  image: alpine:3.21
  script:
    - set -eu
    - printf 'Runner: %s\n' "${CI_RUNNER_DESCRIPTION:-unknown}"
    - printf 'Runner architecture: %s\n' "${CI_RUNNER_EXECUTABLE_ARCH:-unknown}"
    - printf 'Project directory: %s\n' "${CI_PROJECT_DIR:-unknown}"
    - printf 'Shell: %s\n' "${SHELL:-unknown}"
    - printf 'PATH: %s\n' "$PATH"
    - pwd
    - id
    - uname -a
    - cat /etc/os-release
    - command -v git || true
    - command -v bash || true
    - command -v node || true
```

Hãy đổi `image` và danh sách công cụ thành image cùng toolchain mà job thực tế sử dụng. Ví dụ trên chỉ minh họa cách thu thập thông tin; nó không chứng minh môi trường Alpine tương đương với môi trường build của dự án. Nếu dùng Shell executor, bỏ `image` và chạy các lệnh chẩn đoán trên runner host. Có thể đặt `allow_failure: true` cho job chẩn đoán độc lập nếu mục đích của job chỉ là thu thập thông tin.

Không đưa giá trị của secret vào log. Khi cần xác minh một biến CI, chỉ kiểm tra biến có tồn tại hoặc in một giá trị không nhạy cảm đã được thiết kế riêng cho mục đích chẩn đoán. Với thông tin xác thực, kiểm tra phạm vi áp dụng, trạng thái protected, environment scope và quyền truy cập thay vì hiển thị giá trị.

## 3. So sánh môi trường một cách có hệ thống

So sánh máy cá nhân với môi trường CI theo từng nhóm. Ghi lại kết quả vào issue hoặc log điều tra để tránh thay đổi nhiều yếu tố cùng lúc.

### Hệ điều hành, image và kiến trúc

Kiểm tra hệ điều hành, kiến trúc CPU và image. Một chương trình có thể chạy trên Windows nhưng thất bại trên Linux do khác biệt về đường dẫn, quyền file hoặc công cụ hệ thống. Image cùng tag cũng có thể được cập nhật theo thời gian; với pipeline cần tái lập chặt chẽ, hãy khóa phiên bản và cân nhắc tham chiếu image bằng digest.

### Shell và cách gọi lệnh

Shell trên máy cá nhân có thể là Bash, Zsh, PowerShell hoặc một shell khác; runner có thể dùng Bash, `sh` hoặc PowerShell tùy cấu hình. Các cú pháp như `source`, `[[ ... ]]`, xử lý mảng hay `pipefail` không được hỗ trợ giống nhau ở mọi shell. Viết script theo shell đã chọn và khai báo rõ interpreter bằng shebang phù hợp. Tránh dựa vào alias, hàm hoặc biến được nạp từ profile tương tác.

Với script POSIX `sh`, có thể dùng `.` thay cho `source` để nạp file. Nếu cần tính năng riêng của Bash, hãy bảo đảm Bash có trong image và gọi script bằng Bash một cách tường minh.

### Phiên bản runtime và dependency

Kiểm tra phiên bản runtime, package manager, compiler, CLI và dependency. Một package đã có trong máy cá nhân có thể chưa được cài trong image CI. Một dependency không khóa phiên bản cũng có thể được giải quyết thành phiên bản khác ở hai lần chạy.

Hãy dùng lockfile của hệ sinh thái tương ứng, cài dependency trong job hoặc đưa toolchain cần thiết vào image dùng chung. Tránh dựa vào thư mục cài đặt toàn cục trên máy cá nhân. Nếu pipeline cần tải dependency, kiểm tra cả registry, proxy, chứng chỉ và quyền truy cập mạng.

### Thư mục làm việc, file và quyền

GitLab Runner cung cấp biến `CI_PROJECT_DIR` cho thư mục chứa bản checkout của dự án. Dùng biến này hoặc đường dẫn tương đối từ thư mục dự án thay vì đường dẫn tuyệt đối chỉ tồn tại trên máy cá nhân.

Linux thường phân biệt chữ hoa và chữ thường trong tên file. `Build.sh` và `build.sh` có thể là hai tên khác nhau trên runner Linux dù máy cá nhân không phân biệt. Kiểm tra file đã được commit, quyền thực thi và line ending. Nếu job gọi `./ci/test.sh`, script cần có quyền thực thi; có thể ghi nhận quyền này trong Git bằng `git update-index --chmod=+x ci/test.sh`. Với script shell, đặt quy tắc line ending trong `.gitattributes`, ví dụ:

```gitattributes
*.sh text eol=lf
```

### Biến môi trường và thông tin xác thực

Các biến được khai báo trong terminal cá nhân không tự động xuất hiện trong job CI. Xác minh tên biến, phạm vi môi trường, điều kiện protected branch/tag và quyền của pipeline đang chạy. Kiểm tra biến có rỗng hay không trước khi sử dụng; thông báo lỗi sớm giúp phân biệt cấu hình thiếu với lỗi của ứng dụng.

Không lưu secret trực tiếp trong `.gitlab-ci.yml`, repository hoặc log. Dùng CI/CD variables hoặc cơ chế secret phù hợp với hệ thống triển khai, giới hạn quyền và phạm vi áp dụng của chúng.

### Mạng, service và dữ liệu đầu vào

Job trong container không nhất thiết truy cập service qua `localhost` giống máy cá nhân. Với Docker executor, service container thường được truy cập bằng hostname hoặc alias do GitLab CI cung cấp; `localhost` bên trong job trỏ về chính container job. Kiểm tra alias, port, DNS và thời gian khởi động của service. Một lệnh kiểm tra kết nối chạy quá sớm có thể thất bại dù service sẽ sẵn sàng sau đó.

Kiểm tra thêm dữ liệu đầu vào, submodule, Git LFS, file được tạo ở bước trước và cấu hình môi trường. Một file tồn tại trên máy cá nhân có thể chưa được commit hoặc không được tải vào job.

### Cache, artifact và trạng thái giữa các job

Mỗi job có thể chạy trên một container, pod hoặc runner khác. Không giả định file được tạo trong job trước sẽ tự động có ở job sau. Dùng artifact để chuyển output cần thiết giữa các job; dùng cache cho dữ liệu có thể tái tạo nhằm tăng tốc. Cache có thể bị làm mới hoặc không có sẵn, nên job phải vẫn đúng khi cache trống.

Kiểm tra `paths`, thời hạn lưu artifact, `needs` và cấu hình tải artifact. Nếu job test cần kết quả build, khai báo quan hệ phụ thuộc và truyền artifact rõ ràng thay vì dựa vào thư mục làm việc được chia sẻ ngẫu nhiên.

### Tài nguyên và thời gian

Runner có thể bị giới hạn CPU, RAM, dung lượng đĩa hoặc thời gian thực thi. Tác vụ chạy được trên máy cá nhân mạnh có thể bị OOM, timeout hoặc hết dung lượng trong CI. Tìm dấu hiệu tiến trình bị hệ điều hành dừng, kiểm tra giới hạn của runner/pod và tối ưu tác vụ trước khi tăng tài nguyên.

## 4. Tái hiện lỗi trong executor tương ứng

Mục tiêu của bước này là tạo một lần chạy có cùng điều kiện quan trọng với job CI: cùng mã nguồn, image, phiên bản công cụ, lệnh, biến cấu hình cần thiết và quyền thực thi. Không cần sao chép mọi chi tiết của runner ngay từ đầu; hãy bắt đầu với những khác biệt có bằng chứng trong log.

### Với Docker executor

Lấy đúng image từ job và chạy lệnh lỗi trong container cục bộ. Ví dụ trên Linux hoặc macOS:

```bash
docker run --rm \
  -v "$PWD:/workspace" \
  -w /workspace \
  registry.example.com/ci/build:2.4.1 \
  sh -c './ci/test.sh'
```

Thay image, đường dẫn và lệnh bằng giá trị của dự án. Nếu image có entrypoint riêng, cần tái hiện cách GitLab Runner khởi chạy container. Nếu job chạy bằng user không phải root, thử cùng UID/GID bằng tùy chọn `--user` trên môi trường hỗ trợ. Việc mount mã nguồn cũng có thể làm lộ khác biệt về quyền file giữa máy cá nhân và runner.

Nếu lệnh chỉ thất bại trong CI, so sánh cấu hình runner, biến CI, network, service container và giới hạn tài nguyên. Một lệnh `docker run` cục bộ không tự tái tạo được network policy, volume hoặc security setting của runner.

### Với Shell executor

Xác định máy host mà runner thực thi job, shell runner được cấu hình và tài khoản dịch vụ sử dụng. So sánh phiên bản công cụ, `PATH`, quyền truy cập thư mục và biến môi trường của tài khoản đó. Lệnh chạy trong terminal cá nhân không phải bằng chứng rằng tài khoản dịch vụ runner cũng có cùng cấu hình.

Ưu tiên khai báo và quản lý toolchain của runner bằng quy trình provisioning có thể lặp lại. Nếu nhiều job cần cùng một bộ công cụ, chuẩn hóa runner host hoặc chuyển sang executor dùng image khi kiến trúc dự án cho phép.

### Với Kubernetes executor

Kiểm tra pod của job, image, container phụ trợ, volume, service account, security context và request/limit tài nguyên. Nếu job cần truy cập service trong cluster, xác minh DNS, namespace, network policy và trạng thái readiness. Dùng log của job và sự kiện pod để phân biệt lỗi trong script với lỗi khi scheduler tạo hoặc khởi động pod.

## 5. Sửa nguyên nhân và làm pipeline ổn định

Sau khi đã tái hiện hoặc xác định được nguyên nhân, chỉ thay đổi yếu tố liên quan và chạy lại job. Một số cách sửa thường dùng:

1. **Thiếu công cụ:** cài công cụ trong job hoặc bổ sung vào image chuẩn. Không dựa vào package được cài thủ công trên máy cá nhân.
2. **Phiên bản không đồng nhất:** khóa phiên bản image, runtime và dependency bằng tag bất biến/digest hoặc lockfile thích hợp.
3. **Sai shell:** chọn shell tương thích, sửa cú pháp hoặc gọi đúng interpreter. Không dựa vào profile tương tác.
4. **Sai đường dẫn hoặc quyền:** dùng `CI_PROJECT_DIR`, sửa tên file đúng chữ hoa/chữ thường, commit quyền thực thi và chuẩn hóa line ending.
5. **Thiếu biến CI:** khai báo biến đúng phạm vi, kiểm tra điều kiện protected và thất bại sớm khi cấu hình bắt buộc không tồn tại.
6. **Service chưa sẵn sàng:** dùng hostname/alias đúng, thêm bước chờ readiness có timeout hợp lý và kiểm tra log service.
7. **Thiếu dữ liệu giữa các job:** truyền file bằng artifact và khai báo quan hệ phụ thuộc; không coi cache là nơi lưu dữ liệu bắt buộc.
8. **Thiếu tài nguyên:** đo thời gian, bộ nhớ và dung lượng; tối ưu tác vụ hoặc điều chỉnh giới hạn runner theo nhu cầu thực tế.

Ví dụ pipeline dưới đây khóa image theo một phiên bản cụ thể, kiểm tra thư mục làm việc và gọi script của dự án. Tên image chỉ là ví dụ; hãy thay bằng image toolchain đã được nhóm duy trì và khóa bằng digest nếu cần tái lập tuyệt đối.

```yaml
stages:
  - test

test_in_ci:
  stage: test
  image: registry.example.com/ci/toolchain:2.4.1
  script:
    - set -eu
    - cd "$CI_PROJECT_DIR"
    - test -f ci/test.sh
    - ./ci/test.sh
```

Nếu job dùng Shell executor, hãy cấu hình và kiểm soát toolchain trên runner host; phần `image` trong ví dụ không có tác dụng thay đổi host đó. Khi pipeline hỗ trợ nhiều loại runner, dùng tag phù hợp và bảo đảm mỗi runner đáp ứng cùng hợp đồng môi trường mà job yêu cầu.

## 6. Quy trình điều tra đề xuất

Khi gặp lỗi “chạy được ở local nhưng hỏng trong CI”, thực hiện theo thứ tự sau:

1. Xác định job, stage và lệnh đầu tiên thất bại; phân biệt lỗi khởi tạo runner với lỗi trong script.
2. Xác định runner và executor thực tế. Ghi nhận image, shell, hệ điều hành, kiến trúc và user của job.
3. Thu thập thông tin chẩn đoán tối thiểu, không làm lộ secret. So sánh với môi trường local theo từng nhóm ở phần 3.
4. Tái hiện lệnh trong cùng image hoặc trên host có cấu hình tương ứng. Giữ nguyên mã nguồn và đầu vào để kết quả có ý nghĩa.
5. Thay đổi một nguyên nhân có bằng chứng, sau đó chạy lại job. Nếu lỗi biến mất, kiểm tra rằng thay đổi đã giải quyết nguyên nhân và không chỉ che thông báo lỗi.
6. Đưa cấu hình môi trường cần thiết vào repository, image hoặc quy trình provisioning runner để lần chạy sau có thể tái lập.
7. Chạy lại pipeline từ đầu và xác nhận các job phụ thuộc vẫn nhận đúng artifact, biến và dữ liệu.

Không nên sửa bằng cách bỏ qua lệnh lỗi, đặt `allow_failure: true` cho kiểm thử bắt buộc hoặc tăng timeout tùy tiện khi chưa hiểu nguyên nhân. Những thay đổi đó có thể làm pipeline xanh nhưng không bảo đảm sản phẩm đã được kiểm tra đúng.

## 7. Ví dụ tổng hợp

Giả sử lệnh `npm test` chạy thành công trên máy lập trình viên nhưng job GitLab CI báo `npm: not found`. Log cho thấy job dùng Docker executor với image tối giản không chứa Node.js. Máy cá nhân đã cài Node.js toàn cục nên lệnh hoạt động tại local.

Quy trình xử lý:

1. Xác nhận job đã vào giai đoạn `script` và lỗi xảy ra ngay khi gọi `npm`.
2. Kiểm tra image và xác nhận image hiện tại không có Node.js bằng `command -v node` và `command -v npm`.
3. Chọn image Node.js phù hợp với phiên bản dự án, khóa phiên bản và dùng image đó trong job.
4. Dùng lockfile để cài dependency theo cách tái lập, sau đó chạy lại `npm test`.
5. Xác nhận pipeline chạy thành công trên runner dự kiến và các job liên quan dùng cùng quy ước phiên bản.

Ví dụ cấu hình:

```yaml
test:
  stage: test
  image: node:22.11.0-bookworm-slim
  script:
    - node --version
    - npm --version
    - npm ci
    - npm test
```

Ở đây, nguyên nhân là toolchain thiếu trong image. Việc cài Node.js trên máy cá nhân thêm lần nữa không thay đổi container CI. Khai báo image và phiên bản dependency trong pipeline giúp runner có môi trường cần thiết ở mỗi lần chạy.

## 8. Kiểm tra trước khi kết thúc điều tra

- [ ] Đã xác định đúng runner, executor, image hoặc shell thực thi job.
- [ ] Đã tìm được lệnh đầu tiên thất bại và ghi lại thông báo/mã thoát liên quan.
- [ ] Đã so sánh hệ điều hành, kiến trúc, toolchain, `PATH`, user, thư mục và quyền file.
- [ ] Đã kiểm tra biến CI, service, mạng, artifact, cache và giới hạn tài nguyên khi chúng liên quan.
- [ ] Đã tái hiện lỗi trong môi trường tương ứng hoặc có bằng chứng đủ rõ về nguyên nhân.
- [ ] Đã sửa nguyên nhân và chạy lại pipeline từ đầu.
- [ ] Không ghi secret vào log và không bỏ qua kiểm thử bắt buộc để làm pipeline xanh.
- [ ] Môi trường cần thiết đã được khai báo hoặc quản lý để các lần chạy sau có thể tái lập.

Khi hoàn tất, cần giải thích được vì sao lệnh hoạt động trên máy cá nhân, điều kiện nào trong executor làm nó thất bại và thay đổi nào bảo đảm job chạy ổn định. Đây là nền tảng để quản lý runner, build và kiểm thử đáng tin cậy trong quy trình GitLab CI/CD.
