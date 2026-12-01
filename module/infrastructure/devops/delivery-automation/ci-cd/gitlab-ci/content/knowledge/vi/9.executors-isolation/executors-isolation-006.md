# Người dùng thực thi, quyền filesystem và quyền đặc biệt

Bài học này thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Module hướng dẫn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Một job CI/CD thực thi các lệnh trong một môi trường do GitLab Runner và executor chuẩn bị. Mỗi lệnh chạy dưới một danh tính hệ điều hành cụ thể, có quyền đọc, ghi, tạo hoặc thực thi tệp theo cấu hình của môi trường đó. Nếu danh tính này không có quyền cần thiết, job có thể gặp lỗi `Permission denied`, không tạo được artifact hoặc vô tình ghi tệp với quyền sở hữu gây khó khăn cho job tiếp theo.

Sau bài học, người học có thể xác định tài khoản thực thi theo từng executor, đọc quyền filesystem và quyền sở hữu tệp, xử lý lỗi truy cập workspace, phân biệt quyền người dùng thông thường với quyền đặc biệt, và thiết kế runner theo nguyên tắc cấp quyền tối thiểu.

## 1. Ai thực thi lệnh trong một job?

GitLab điều phối pipeline và giao job cho Runner. Runner cùng executor tạo môi trường để các lệnh trong `before_script`, `script` và `after_script` được thực thi. Danh tính của tiến trình phụ thuộc executor, cấu hình Runner, image và hệ điều hành.

| Executor | Danh tính thực thi thường gặp | Nơi cần kiểm tra quyền |
| --- | --- | --- |
| Shell | Tài khoản hệ điều hành chạy dịch vụ GitLab Runner, thường là `gitlab-runner` hoặc `gitlab_ci_multi_runner` trên Linux tùy cách cài đặt | Workspace trên máy runner, thư mục home, công cụ cài trên host và tài nguyên hệ điều hành |
| Docker | Người dùng bên trong container, thường theo `USER` của image hoặc cấu hình executor; image không khai báo user thường chạy với quyền root trong container | Filesystem container, volume được mount, Docker daemon và quyền truy cập tài nguyên host qua mount |
| Kubernetes | Người dùng của container trong pod, theo image và `securityContext` được cấu hình | Filesystem container, volume, pod security context, service account và quyền trong cluster |
| SSH | Tài khoản đăng nhập trên máy đích qua SSH | Workspace, filesystem, lệnh và tài nguyên trên máy từ xa |

Không thể suy ra tài khoản thực thi chỉ từ tên executor. Ví dụ, Docker executor không đồng nghĩa mọi lệnh đều chạy bằng root; image có thể khai báo `USER app`, hoặc cấu hình Runner/Kubernetes có thể áp đặt danh tính khác. Hãy kiểm tra danh tính thật ngay trong job.

```mermaid
flowchart TD
    A[GitLab giao job] --> B[Runner chọn executor]
    B --> C[Executor tạo môi trường]
    C --> D[Xác định user, UID và GID]
    D --> E[Job đọc/ghi/thực thi tệp]
    E --> F{Quyền hiệu lực cho phép?}
    F -- Có --> G[Tiếp tục script]
    F -- Không --> H[Permission denied hoặc thao tác thất bại]
    H --> I[Kiểm tra owner, mode, ACL, mount và security context]
```

```yaml
inspect-identity:
  script:
    - whoami || true
    - id || true
    - pwd
    - echo "Project directory: $CI_PROJECT_DIR"
```

Trên Linux, `whoami` hiển thị tên người dùng và `id` hiển thị UID, GID cùng các nhóm bổ sung. Một số image tối giản không cài `whoami` hoặc `id`; khi đó dùng công cụ tương đương hoặc kiểm tra cấu hình image và Runner. Với Windows executor, có thể dùng `whoami` trong PowerShell/CMD để xác định tài khoản và kiểm tra ACL bằng công cụ Windows.

## 2. Quyền người dùng trên filesystem

Trên hệ thống Unix/Linux, mỗi tệp và thư mục thường có chủ sở hữu (user), nhóm sở hữu (group) và các bit quyền cho ba lớp: chủ sở hữu, nhóm và người dùng khác. Ba quyền cơ bản là:

- `r` (read): đọc nội dung tệp; với thư mục, cho phép liệt kê tên mục khi kết hợp quyền cần thiết.
- `w` (write): sửa nội dung tệp; với thư mục, cho phép tạo, xóa hoặc đổi tên mục khi quyền và các điều kiện khác cho phép.
- `x` (execute): chạy tệp thực thi; với thư mục, cho phép đi qua/truy cập mục con khi biết tên.

Ví dụ:

```text
-rw-r----- 1 builduser app  1200 package.json
drwxr-x--- 2 builduser app  4096 dist
```

Ở dòng đầu, chủ sở hữu `builduser` có quyền đọc/ghi; nhóm `app` có quyền đọc; người dùng khác không có quyền. Ở dòng thứ hai, chủ sở hữu có thể đọc, ghi và truy cập thư mục; nhóm có thể đọc và truy cập; người dùng khác không có quyền.

Lệnh `ls -l` hiển thị quyền và tên owner/group; `ls -ln` hiển thị UID/GID dạng số. `stat` cho biết thêm metadata của tệp:

```bash
whoami
id
pwd
ls -ld "$CI_PROJECT_DIR"
ls -ln "$CI_PROJECT_DIR"
stat "$CI_PROJECT_DIR/package.json"
```

Một tiến trình chỉ truy cập được tệp khi quyền hiệu lực của nó cho phép. Quyền truy cập còn có thể bị ảnh hưởng bởi ACL, mount option, SELinux/AppArmor, quyền của thư mục cha và chính sách của container hoặc máy chủ. Vì vậy, thấy tệp tồn tại không có nghĩa tiến trình có thể đọc hoặc ghi tệp đó.

### Quyền trên thư mục cha

Để mở một tệp, tiến trình cần quyền đi qua (`x`) trên các thư mục cha trong đường dẫn. Để liệt kê tên tệp trong một thư mục, thường cần `r` và `x`. Để tạo hoặc xóa mục trong thư mục, thường cần `w` và `x` trên thư mục đó.

Ví dụ, `builduser` có thể có quyền đọc `dist/app.js`, nhưng nếu một thư mục cha không cho phép user đi qua, thao tác vẫn thất bại. Khi gặp `Permission denied`, kiểm tra toàn bộ đường dẫn thay vì chỉ kiểm tra mode của tệp cuối cùng.

### UID và GID

Linux sử dụng UID để định danh người dùng và GID để định danh nhóm. Hai container có thể hiển thị tên user khác nhau nhưng cùng UID số; ngược lại, cùng một tên user trong hai image có thể ánh xạ đến UID khác nhau. Kernel quyết định quyền dựa trên ID và các thông tin credential, không dựa đơn thuần vào chuỗi tên hiển thị.

Điều này quan trọng khi Runner mount workspace từ host vào container. Nếu container tạo tệp bằng UID 0 hoặc một UID không tương thích với user trên host, tệp có thể xuất hiện với owner khác khi nhìn từ host hoặc job khác. Hãy so sánh UID/GID số bằng `id` và `ls -ln` để tìm nguyên nhân.

## 3. Danh tính và quyền theo từng executor

### Shell executor

Với Shell executor, Runner chạy các lệnh trực tiếp trên máy cài đặt dưới tài khoản dịch vụ của Runner. Trên Linux, tài khoản này thường được tạo riêng và có quyền truy cập workspace cùng các công cụ cần thiết.

Điều đó có nghĩa job có thể truy cập bất kỳ tài nguyên nào mà tài khoản dịch vụ được phép truy cập trên host: tệp cấu hình, thư mục dùng chung, socket, tiến trình hoặc mạng nội bộ. Shell executor không tạo ranh giới filesystem riêng cho từng job như một container độc lập. Vì vậy, việc chạy mã không tin cậy trên Shell runner có thể gây rủi ro cho máy và các job khác.

Kiểm tra tài khoản dịch vụ và quyền workspace trước khi sử dụng:

```bash
id gitlab-runner
ls -ld /builds
ls -ld /builds/group/project
```

Đường dẫn thực tế phụ thuộc `builds_dir` và cấu hình Runner. Không cấp quyền đọc/ghi toàn bộ host cho tài khoản Runner chỉ để xử lý một lỗi permission trong project. Hãy cấp quyền trên đúng workspace hoặc tài nguyên cần dùng.

### Docker executor

Docker executor chạy job trong container. Danh tính bên trong container thường được xác định bởi chỉ thị `USER` của image hoặc cấu hình executor. Nếu image không khai báo user, tiến trình có thể chạy bằng root bên trong container. Root trong container không nên được xem là vô hại: quyền thực tế phụ thuộc capabilities, namespace, volume mount, Docker daemon và cấu hình bảo mật.

Ví dụ Dockerfile:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY --chown=10001:10001 package*.json ./
RUN npm ci --omit=dev
COPY --chown=10001:10001 . .
USER 10001:10001
CMD ["node", "src/index.js"]
```

Chỉ thị `USER` đặt user mặc định cho các tiến trình tiếp theo trong container. `COPY --chown` giúp tệp được copy có owner phù hợp. Trong pipeline, Runner có thể mount workspace vào container; hãy bảo đảm user trong container có quyền cần thiết trên đường dẫn được mount.

Nếu container chạy bằng UID 10001 nhưng workspace trên host chỉ cho UID khác ghi, lệnh build có thể thất bại. Nếu đổi toàn bộ job sang root để sửa lỗi, job có thể tạo tệp root-owned và làm những bước sau không truy cập được. Cách xử lý bền vững là đồng bộ UID/GID, group hoặc quyền trên workspace theo chính sách của Runner.

### Kubernetes executor

Kubernetes executor tạo pod để chạy job. Danh tính tiến trình trong container có thể được kiểm soát bằng `securityContext` ở cấp pod hoặc container, ví dụ `runAsUser`, `runAsGroup`, `runAsNonRoot` và `fsGroup`. Cấu hình thực tế thường do quản trị viên Runner/cluster quản lý.

Ví dụ một phần cấu hình security context của Kubernetes pod/container:

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
  fsGroup: 10001
```

`runAsUser` và `runAsGroup` xác định UID/GID tiến trình; `runAsNonRoot` yêu cầu container chạy bằng user không phải root; `fsGroup` có thể ảnh hưởng quyền truy cập volume được mount theo cách Kubernetes hỗ trợ. Hiệu quả cụ thể phụ thuộc loại volume, CSI driver và cấu hình security policy của cluster.

Không nên thêm cấu hình quyền vào file job nếu Runner không cho phép override hoặc cluster policy cấm. Hãy phối hợp với quản trị viên hạ tầng để xác định security context được áp dụng thực tế và quyền trên persistent/ephemeral volume.

### SSH executor

SSH executor kết nối đến máy đích bằng tài khoản SSH được cấu hình cho Runner. Script chạy trên máy từ xa dưới quyền của tài khoản đăng nhập đó. Tệp trong workspace, home directory và tài nguyên khác chịu quyền filesystem của máy đích.

Nếu job cần triển khai vào thư mục `/srv/app`, tài khoản SSH phải có quyền phù hợp trên thư mục này hoặc có một cơ chế triển khai đặc quyền được kiểm soát. Tránh dùng tài khoản SSH có quyền quản trị toàn máy nếu job chỉ cần ghi một thư mục ứng dụng.

## 4. Kiểm tra quyền trong job

Khi job gặp lỗi truy cập, hãy xác minh danh tính, đường dẫn, quyền và khả năng thao tác bằng các lệnh kiểm tra ít tác động trước khi sửa quyền:

```yaml
check-workspace-permissions:
  script:
    - whoami || true
    - id || true
    - pwd
    - ls -ld "$CI_PROJECT_DIR"
    - ls -ln "$CI_PROJECT_DIR"
    - test -r "$CI_PROJECT_DIR/.gitlab-ci.yml" && echo "readable"
    - test -w "$CI_PROJECT_DIR" && echo "writable"
    - test -x "$CI_PROJECT_DIR" && echo "searchable"
```

`test -r`, `test -w` và `test -x` kiểm tra khả năng đọc, ghi và truy cập theo credential hiện tại. Chúng hữu ích hơn việc suy đoán từ tên tài khoản. Nếu lệnh kiểm tra không thành công, ghi lại đường dẫn và thông tin owner/group/mode để xác định đúng lớp quyền bị thiếu.

Với Windows runner, kiểm tra danh tính bằng `whoami`, ACL bằng `icacls` và quyền truy cập của tài khoản dịch vụ. Unix mode bits không mô tả đầy đủ quyền Windows; hãy dùng công cụ phù hợp với hệ điều hành thực thi.

### Sửa quyền ở đúng phạm vi

Nếu job cần thực thi script nhưng tệp thiếu bit execute, có thể đặt quyền trong repository hoặc trước khi gọi script:

```yaml
run-build-script:
  script:
    - chmod u+x scripts/build.sh
    - ./scripts/build.sh
```

Nếu job cần tạo thư mục đầu ra, hãy tạo thư mục trong workspace mà user có quyền ghi:

```yaml
package-app:
  script:
    - mkdir -p "$CI_PROJECT_DIR/dist"
    - ./scripts/package.sh "$CI_PROJECT_DIR/dist"
```

`chmod` chỉ thay đổi mode bits khi user có quyền thực hiện thao tác đó và filesystem cho phép. User thường không thể `chown` tệp sang một owner tùy ý; thao tác đổi chủ sở hữu thường cần quyền quản trị hoặc capability phù hợp. Không chạy `chmod -R 777` trên workspace hoặc thư mục hệ thống như một cách chữa lỗi chung: nó cấp quyền quá rộng, làm giảm khả năng cô lập và có thể tạo lỗ hổng ghi đè tệp.

## 5. Quyền đặc biệt: root, sudo và privileged container

Quyền đặc biệt cho phép tiến trình thực hiện thao tác mà user thông thường không được phép, ví dụ cài gói hệ thống, đổi owner, mount filesystem hoặc điều khiển tài nguyên máy chủ. Những quyền này cần được cấp có chủ đích.

### Root và sudo

Trên Linux, root (UID 0) có quyền quản trị rộng trên hệ thống. `sudo` cho phép user được cấp quyền chạy một lệnh dưới danh tính khác, thường là root, theo chính sách sudoers. Không phải runner nào cũng cài hoặc cho phép `sudo`; tài khoản Shell Runner có thể không có quyền sudo, còn container có thể chạy root nhưng vẫn bị giới hạn bởi capabilities và namespace.

Không nên thêm `sudo` vào script với giả định nó luôn hoạt động. Nếu job cần cài dependency, ưu tiên image đã chuẩn bị sẵn công cụ hoặc tạo image riêng trong bước build. Nếu cần thao tác trên host, quản trị viên nên cung cấp một lệnh triển khai hẹp, được kiểm soát, thay vì cấp sudo toàn quyền cho mọi job.

### Docker privileged mode và Docker socket

Docker privileged mode cấp cho container quyền bổ sung rất rộng, giảm nhiều ranh giới bảo vệ mà container thông thường dựa vào. Mount Docker socket của host vào job cũng rất nhạy cảm: tiến trình có thể gửi lệnh tới Docker daemon và thường có khả năng tạo container với quyền truy cập mạnh vào host.

Một job cần build image không tự động có nghĩa là cần privileged mode. Hãy đánh giá phương án builder không đặc quyền hoặc dịch vụ build riêng phù hợp với hạ tầng. Chỉ bật privileged khi có yêu cầu kỹ thuật rõ ràng, giới hạn runner cho project và pipeline đáng tin cậy, đồng thời hiểu rõ quyền mà job có thể đạt được trên host.

### Linux capabilities và allow privilege escalation

Linux capabilities chia nhỏ một số quyền quản trị của root. Container có thể chạy user không phải root nhưng vẫn được cấp một số capabilities; ngược lại, container root có thể bị giới hạn capabilities. Trên Kubernetes, `allowPrivilegeEscalation: false` có thể ngăn tiến trình tăng quyền qua một số cơ chế, nhưng không thay thế việc giới hạn user, capabilities, volume và quyền của pod.

Đừng chỉ nhìn `whoami` để kết luận job có quyền thấp. Hãy kiểm tra security context, capabilities, privileged mode, mount và service account mà executor cấp.

## 6. Workspace, artifact và quyền sở hữu tệp

Job có thể tạo tệp trong workspace rồi lưu chúng thành artifact. Quyền sở hữu và mode của tệp khi tạo ra có thể ảnh hưởng tới các bước xử lý sau, đặc biệt khi dùng volume hoặc workspace được tái sử dụng.

Ví dụ job build chạy bằng UID 0 trong container có thể tạo `dist/app.tar.gz` với owner root trên volume được mount từ host. Job sau chạy bằng user không đặc quyền có thể đọc được tệp nếu mode cho phép, nhưng không thể ghi đè hoặc xóa nếu thư mục không cho phép. Trong trường hợp khác, tệp có mode `600` thuộc UID không trùng có thể khiến job sau không đọc được.

Hãy kiểm tra owner và mode trước khi đóng gói artifact:

```yaml
build-artifact:
  script:
    - ./build.sh
    - ls -ln dist
    - chmod -R u=rwX,go=rX dist
  artifacts:
    paths:
      - dist/
```

Lệnh `chmod` trên đặt quyền đọc/ghi cho owner và đọc/truy cập cho group/other theo biểu thức được chỉ định; nó không đổi owner. Hãy chọn mode phù hợp với loại dữ liệu và chính sách bảo mật. Không đưa secrets hoặc tệp tạm chứa thông tin nhạy cảm vào artifact.

Với job chạy ở container/pod tạm thời, workspace có thể được tạo mới cho mỗi job. Artifact được GitLab tải xuống vào workspace job nhận; nó không nhất thiết giữ nguyên owner/mode như một tệp trên host ban đầu trong mọi executor và cách truyền. Nếu cần quyền cụ thể, hãy xác minh trong job nhận và điều chỉnh theo chính sách thay vì dựa vào giả định về UID giữa các môi trường.

## 7. Ranh giới tin cậy và nguyên tắc cấp quyền tối thiểu

Mã trong repository có thể thay đổi script mà Runner thực thi. Người có quyền sửa `.gitlab-ci.yml` hoặc script được gọi có thể tác động đến những tài nguyên mà danh tính job truy cập được. Vì vậy, runner có quyền rộng cần được xem là một phần của vùng tin cậy.

Áp dụng các nguyên tắc sau:

1. **Dùng tài khoản riêng:** không chạy Shell Runner bằng tài khoản cá nhân hoặc tài khoản quản trị nếu không có yêu cầu đặc biệt.
2. **Giới hạn workspace:** chỉ cấp quyền đọc/ghi vào thư mục project và tài nguyên thực sự cần thiết.
3. **Tách runner theo mức tin cậy:** runner build/test cho mã không tin cậy không nên chia sẻ quyền host với runner triển khai production.
4. **Giới hạn quyền đặc biệt:** tránh privileged mode, Docker socket, host mount và sudo toàn quyền; nếu cần, cô lập runner và giới hạn project/ref được sử dụng.
5. **Bảo vệ secrets:** dùng protected variables/secrets và chỉ cấp cho job, ref, environment cần thiết; không ghi secrets vào artifact hoặc log.
6. **Kiểm soát pipeline từ fork/MR:** không chạy mã không tin cậy trên runner có quyền truy cập secrets hoặc hạ tầng nội bộ nếu chưa có biện pháp cô lập phù hợp.
7. **Giữ môi trường có thể tái lập:** chuẩn hóa image và UID/GID, dọn workspace đúng cách, tránh quyền mở rộng tùy tiện.

Runner online và job chạy thành công không chứng minh cấu hình quyền an toàn. Một pipeline có thể chạy được nhờ root hoặc quyền filesystem quá rộng nhưng tạo rủi ro lớn cho host và dữ liệu khác. Hãy đánh giá cả khả năng thực thi lẫn phạm vi quyền mà job nhận.

## 8. Chẩn đoán lỗi quyền thường gặp

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra và xử lý |
| --- | --- | --- |
| `Permission denied` khi đọc file | User thiếu quyền `r`, thiếu quyền `x` trên thư mục cha hoặc ACL chặn | Kiểm tra `id`, `ls -l`, `namei -l`/ACL và quyền trên toàn đường dẫn |
| Không tạo được thư mục trong workspace | User không có quyền ghi trên thư mục cha hoặc mount read-only | Kiểm tra owner/group/mode, mount và security context |
| Script tồn tại nhưng không chạy | Thiếu bit execute, shebang không hợp lệ hoặc filesystem mount `noexec` | Kiểm tra `ls -l`, nội dung shebang và mount option; chạy qua interpreter nếu phù hợp |
| Tệp tạo ra thuộc root | Container hoặc job chạy bằng UID 0 trên workspace mount | Kiểm tra `id` và `ls -ln`; đồng bộ UID/GID hoặc sửa chính sách user của image/Runner |
| Job sau không đọc artifact | Mode quá hạn chế, UID/GID khác hoặc tệp không được khai báo artifact | Kiểm tra quyền ở job nhận và `artifacts:paths`; đặt mode phù hợp trước khi upload |
| `sudo` không hoạt động | User không nằm trong sudoers, sudo không cài hoặc chính sách cấm | Dùng image chuẩn bị sẵn công cụ hoặc yêu cầu quản trị viên cấp một thao tác hẹp |
| Docker job cần quyền nhưng bị từ chối | Thiếu capability, daemon/socket không được phép hoặc privileged bị cấm | Xác định yêu cầu build; chọn builder phù hợp hoặc runner chuyên dụng có kiểm soát |
| Chỉ job trên một runner bị lỗi | UID/GID, mount, ACL hoặc cấu hình executor giữa các runner khác nhau | So sánh danh tính, filesystem và cấu hình môi trường giữa runner |

Một quy trình chẩn đoán ngắn gọn:

1. In danh tính tiến trình (`whoami`, `id`) và đường dẫn hiện tại (`pwd`).
2. Xác định tệp/thư mục bị từ chối và kiểm tra quyền trên toàn bộ đường dẫn.
3. Kiểm tra owner/group dạng số, ACL, mount option và user namespace nếu có.
4. Xác định executor và cách workspace được mount hoặc tạo.
5. Chỉ điều chỉnh quyền tối thiểu cần thiết; chạy lại job và xác minh owner/mode của đầu ra.

## 9. Ghi nhớ khi thiết kế runner và job

- Mọi lệnh job chạy dưới một danh tính hệ điều hành; danh tính này phụ thuộc executor, image và cấu hình Runner.
- Shell executor dùng tài khoản dịch vụ trên host; Docker/Kubernetes dùng user và security context trong container/pod; SSH dùng tài khoản trên máy đích.
- Quyền filesystem phụ thuộc UID/GID, owner, group, mode, ACL, quyền thư mục cha và mount/security policy.
- Root, sudo, privileged container, Docker socket và Linux capabilities có thể mở rộng đáng kể quyền của job.
- Tệp do job tạo có thể mang owner/mode ảnh hưởng đến artifact hoặc bước chạy sau; hãy kiểm tra ở cả job tạo và job nhận.
- Cấp quyền tối thiểu, tách runner theo mức tin cậy và bảo vệ secrets; không dùng quyền rộng để che lỗi cấu hình filesystem.

Khi xác định rõ user thực thi, quyền filesystem và các quyền đặc biệt, người thiết kế pipeline có thể chọn executor phù hợp, xử lý lỗi permission có căn cứ và giới hạn tác động của mã CI/CD lên máy runner cũng như hạ tầng triển khai.
