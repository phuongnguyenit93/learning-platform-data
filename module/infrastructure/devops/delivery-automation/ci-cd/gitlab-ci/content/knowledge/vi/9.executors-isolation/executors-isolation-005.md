# Lựa chọn executor theo hệ điều hành, công cụ và mức cô lập

GitLab Runner nhận job từ GitLab và chuyển công việc cho một executor để thực thi. Executor quyết định job chạy ở đâu, dùng môi trường nào và được tách khỏi những job khác đến mức nào. Chọn executor phù hợp giúp pipeline có đủ hệ điều hành và công cụ cần thiết, tái lập được kết quả build, đồng thời giới hạn ảnh hưởng khi một job gặp lỗi hoặc chạy mã không đáng tin cậy.

Trong module GitLab CI/CD, executor là một phần của thiết kế pipeline cùng với job, stage, Runner tag, image, artifact và secrets. Bài học này so sánh các lựa chọn phổ biến, cách ghép chúng với yêu cầu của dự án và những giới hạn bảo mật cần hiểu trước khi đưa pipeline vào sử dụng.

## 1. Phân biệt GitLab Runner, executor và job image

Ba thành phần này có vai trò khác nhau:

- **GitLab Runner** là tác nhân kết nối với GitLab, nhận job và quản lý quá trình thực thi.
- **Executor** là cơ chế mà Runner dùng để tạo môi trường chạy job, ví dụ Shell, Docker hoặc Kubernetes.
- **Job image** là image chứa hệ điều hành user space và công cụ mà job sử dụng khi executor hỗ trợ image, chẳng hạn Docker hoặc Kubernetes.

Ví dụ, Runner có thể được cấu hình dùng Docker executor. Một job chọn image `node:22-alpine` để chạy Node.js; job khác trên cùng Runner có thể chọn image `python:3.12` để chạy Python. Executor vẫn là Docker, còn image thay đổi theo nhu cầu từng job.

~~~yaml
stages:
  - test

test-node:
  stage: test
  image: node:22-alpine
  tags:
    - linux-docker
  script:
    - node --version
    - npm --version

test-python:
  stage: test
  image: python:3.12
  tags:
    - linux-docker
  script:
    - python --version
~~~

Hai job có thể được định tuyến đến cùng nhóm Runner nhưng dùng hai image khác nhau. Thuộc tính `image` không biến Shell executor thành Docker executor; cần cấu hình executor ở Runner trước. Với executor không hỗ trợ image như Shell, khai báo `image` không tạo ra một container mới cho job.

Runner tag cũng có vai trò riêng. Tag trong job là điều kiện chọn Runner có tag phù hợp; tag không thay đổi executor. Ví dụ, tag `linux-docker` là quy ước định tuyến đến Runner đã được cấu hình Docker executor trên môi trường Linux.

## 2. Những yếu tố cần xác định trước khi chọn executor

Trước khi cấu hình Runner, hãy làm rõ các yêu cầu sau:

1. **Hệ điều hành và kiến trúc:** job cần Linux, Windows hay macOS; cần `amd64` hay `arm64`; có phụ thuộc kernel hoặc driver cụ thể không?
2. **Công cụ và phiên bản:** cần compiler, SDK, package manager, trình duyệt, database client hoặc công cụ native nào? Có thể đóng gói chúng trong image hay phải cài trên host?
3. **Mức cô lập:** mã trong job có đáng tin cậy không? Nhiều nhóm hoặc dự án không tin cậy có dùng chung máy Runner không? Job có quyền truy cập Docker socket, thiết bị hoặc mạng nội bộ không?
4. **Tính tái lập:** mỗi lần chạy có cần môi trường sạch và phiên bản công cụ cố định không? Có cần lưu trạng thái hoặc cache giữa các job không?
5. **Năng lực và chi phí:** thời gian khởi tạo môi trường, CPU, RAM, dung lượng đĩa, tốc độ mạng và chi phí máy ảo có phù hợp không?
6. **Vận hành:** đội ngũ có khả năng quản lý Docker, Kubernetes, máy ảo, autoscaling và cập nhật hệ điều hành hay không?

Không có một executor tốt nhất cho mọi job. Một dự án có thể dùng nhiều Runner với executor khác nhau và định tuyến từng job đến môi trường phù hợp bằng tag.

## 3. So sánh các executor thường gặp

| Executor | Môi trường thực thi | Điểm mạnh | Giới hạn cần cân nhắc |
| --- | --- | --- | --- |
| Shell | Chạy trực tiếp trên máy host bằng shell được cấu hình | Đơn giản, truy cập công cụ và thiết bị đã cài trên host | Job dùng chung host, dễ ảnh hưởng lẫn nhau; phụ thuộc trạng thái máy |
| Docker | Container cho job và các service liên quan | Image đóng gói công cụ, môi trường nhất quán, dọn container sau job | Container chia sẻ kernel host; cần quản lý image, volume và quyền Docker |
| Kubernetes | Pod được tạo trong cluster cho job | Phù hợp hạ tầng container, mở rộng theo cluster và đặt giới hạn tài nguyên | Cần vận hành cluster, RBAC, namespace, network policy và cấu hình pod |
| SSH | Chạy lệnh trên máy từ xa qua SSH | Tận dụng máy hoặc môi trường đã có sẵn | Môi trường thường tồn tại lâu dài; cần tự quản lý dọn dẹp và cô lập |
| VirtualBox hoặc Parallels | Máy ảo được tạo từ cấu hình hoặc image nền | Có thể chạy hệ điều hành riêng và cung cấp ranh giới VM | Tốn tài nguyên, thời gian khởi tạo và công vận hành hypervisor |
| Instance | Cấp một instance riêng cho job thông qua cơ chế autoscaling được hỗ trợ | Có thể dùng máy ảo riêng cho từng lượt chạy và thu hồi sau đó | Phụ thuộc nhà cung cấp, plugin autoscaling, thời gian cấp máy và chi phí |
| Docker Autoscaler | Cấp instance rồi chạy job bằng Docker trên instance đó | Kết hợp autoscaling máy với môi trường container | Cần cấu hình autoscaler, image, quyền truy cập và vòng đời instance |
| Custom | Dùng các lệnh do quản trị viên triển khai để tạo và chạy môi trường | Tích hợp được hạ tầng đặc thù | Đội ngũ tự chịu trách nhiệm về tính đúng, an toàn và bảo trì lifecycle |

Danh sách và mức hỗ trợ cụ thể phụ thuộc phiên bản GitLab Runner và nền tảng triển khai. Với các executor máy ảo hoặc autoscaling, hãy xác minh provider và plugin được phiên bản Runner đang dùng hỗ trợ trước khi thiết kế hạ tầng.

## 4. Shell executor: khi cần công cụ native trên host

Shell executor chạy `script` trực tiếp trên máy Runner bằng shell được cấu hình. Đây là lựa chọn đơn giản khi job cần truy cập công cụ đã cài trên máy, thiết bị gắn trực tiếp hoặc quy trình build native phụ thuộc hệ điều hành host.

Ví dụ, một Runner Windows dùng PowerShell có thể nhận job build ứng dụng Windows:

~~~yaml
windows-native-build:
  stage: build
  tags:
    - windows-shell
  script:
    - Write-Output "Build with tools installed on the Windows host"
    - dotnet --info
~~~

Ưu điểm của Shell executor là ít lớp trung gian và dễ sử dụng các công cụ native. Nhược điểm là các job có thể dùng chung hệ thống file, người dùng thực thi, process và tài nguyên trên host. Một job để lại file, thay đổi cấu hình hoặc tiêu thụ quá nhiều tài nguyên có thể ảnh hưởng job chạy sau.

Shell executor thường phù hợp với:

- Build cần SDK hoặc toolchain native đã cài trên máy.
- Công việc nội bộ có nguồn mã và người dùng được tin cậy.
- Job cần truy cập thiết bị hoặc tài nguyên host mà container không thuận tiện cung cấp.

Không nên dùng một Shell Runner dùng chung cho mã không tin cậy từ nhiều dự án. Hãy giới hạn quyền của tài khoản chạy Runner, dùng máy chuyên biệt cho nhóm tin cậy, kiểm soát quyền truy cập và dọn workspace phù hợp. Shell executor không tự tạo môi trường sạch cho từng job.

## 5. Docker executor: đóng gói công cụ trong image

Docker executor chạy job trong container. Job có thể chọn image chứa runtime và công cụ cần thiết; GitLab Runner tạo container cho job, có thể tạo thêm service container và dọn các container theo vòng đời job.

Ví dụ cấu hình Runner trong `config.toml`:

~~~toml
[[runners]]
  name = "linux-docker-runner"
  executor = "docker"

  [runners.docker]
    image = "alpine:3.20"
    privileged = false
    volumes = ["/cache"]
~~~

Job có thể chọn image riêng:

~~~yaml
container-build:
  stage: build
  image: node:22-alpine
  tags:
    - linux-docker
  script:
    - npm ci
    - npm run build
~~~

Đóng gói công cụ trong image giúp phiên bản runtime và dependency dễ kiểm soát hơn so với cài thủ công trên máy host. Có thể dùng image theo ngôn ngữ, image build chuyên dụng hoặc image nội bộ đã được kiểm tra.

Docker executor phù hợp khi:

- Job có thể chạy trong Linux hoặc Windows container được hỗ trợ bởi cấu hình host.
- Các công cụ có thể đóng gói thành image.
- Cần môi trường tương đối sạch cho mỗi job và service phụ trợ như database hoặc cache.
- Muốn giảm khác biệt môi trường giữa máy phát triển và CI.

Container không phải máy ảo. Container thông thường chia sẻ kernel của host; tách container giúp giới hạn nhiều loại tài nguyên và không gian tiến trình nhưng không tương đương ranh giới kernel riêng. Cần thận trọng khi chạy mã không tin cậy, đặc biệt nếu bật `privileged`, mount Docker socket hoặc gắn thư mục host nhạy cảm vào container.

Chỉ bật chế độ privileged khi quy trình thật sự cần và đã đánh giá rủi ro. Ví dụ Docker-in-Docker có thể yêu cầu cấu hình đặc biệt, nhưng cấp quyền rộng cho mọi job có thể làm giảm đáng kể mức cô lập của Runner. Ưu tiên Runner riêng cho job cần quyền cao và giới hạn dự án, ref cùng người có thể sử dụng nó.

## 6. Kubernetes executor: chạy job dưới dạng pod

Kubernetes executor tạo pod trong cluster cho mỗi job. Pod thường chứa container job, helper container và các service container nếu job khai báo. Kubernetes quản lý lịch chạy, tài nguyên và vòng đời pod theo cấu hình Runner.

Ví dụ cấu hình rút gọn trong `config.toml`:

~~~toml
[[runners]]
  name = "kubernetes-runner"
  executor = "kubernetes"

  [runners.kubernetes]
    namespace = "ci"
    image = "alpine:3.20"
~~~

Job có thể chỉ định image như khi dùng Docker executor:

~~~yaml
integration-tests:
  stage: test
  image: python:3.12
  tags:
    - kubernetes
  script:
    - python -m unittest
~~~

Kubernetes executor phù hợp với tổ chức đã vận hành cluster và muốn quản lý job CI như workload container. Có thể dùng namespace, resource requests/limits, node selector, service account, RBAC và network policy để kiểm soát vị trí chạy, tài nguyên và quyền của job.

Pod cung cấp ranh giới vận hành hữu ích, nhưng container trong pod vẫn chia sẻ kernel của node. Namespace riêng không tự động tạo ra ranh giới bảo mật tuyệt đối. Hãy cấu hình Pod Security, quyền service account tối thiểu, network policy, giới hạn tài nguyên và quyền truy cập secrets. Nếu cần cô lập mạnh giữa các nhóm không tin cậy, cân nhắc node hoặc máy ảo riêng thay vì chỉ dựa vào namespace.

Kubernetes executor cũng đòi hỏi kiến thức vận hành cluster. Lỗi image pull, quota, thiếu node, RBAC hoặc cấu hình pod có thể khiến job pending hay thất bại trước khi `script` chạy.

## 7. SSH, máy ảo và Custom executor

**SSH executor** kết nối đến máy từ xa và chạy lệnh trên máy đó. Nó hữu ích khi phải tận dụng máy build đã có sẵn hoặc hệ thống legacy, nhưng không tự tạo container hay VM riêng cho mỗi job. Các job có thể để lại trạng thái trên máy từ xa; cần thiết kế tài khoản hạn chế, workspace, cleanup và quyền truy cập SSH cẩn thận.

**VirtualBox và Parallels executor** dùng máy ảo để cung cấp môi trường riêng. VM có kernel và hệ điều hành riêng, do đó có thể tạo ranh giới mạnh hơn container khi cấu hình hypervisor và guest đúng cách. Đổi lại, khởi động VM và duy trì image nền tốn tài nguyên hơn. Chỉ chọn khi nền tảng và phiên bản Runner hỗ trợ, đồng thời đội ngũ có khả năng cập nhật, vá lỗi và quản lý image VM.

**Instance executor** và **Docker Autoscaler executor** phục vụ mô hình cấp phát máy theo nhu cầu. Instance executor hướng tới môi trường instance riêng cho job; Docker Autoscaler cấp instance rồi dùng Docker để chạy job trên instance đó. Các mô hình này có thể giảm việc dùng chung host lâu dài, nhưng cần tích hợp provider/autoscaler, xử lý vòng đời máy, kiểm soát chi phí và bảo đảm máy được thu hồi kể cả khi job bị hủy.

**Custom executor** cho phép quản trị viên tự định nghĩa các bước chuẩn bị, chạy và dọn môi trường. Đây là lựa chọn cho hạ tầng đặc thù mà executor có sẵn không đáp ứng. Custom executor không tự động an toàn hơn; chất lượng cô lập phụ thuộc vào các script lifecycle, quyền hệ thống và cơ chế cleanup mà đội ngũ triển khai.

## 8. Mức cô lập và ranh giới tin cậy

Mức cô lập không chỉ phụ thuộc tên executor. Nó còn phụ thuộc cấu hình host, quyền của process, image, volume, service account, network và cách Runner được chia sẻ.

| Mô hình | Ranh giới chính | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Shell/SSH trên host dùng chung | Tài khoản và quyền trên máy | Job có thể đọc hoặc sửa file, process và cấu hình mà tài khoản được phép truy cập. |
| Docker container | Namespace/cgroup và cấu hình container trên kernel host | Privileged mode, Docker socket, host mounts và lỗ hổng kernel/runtime. |
| Kubernetes pod | Pod, namespace, RBAC và chính sách cluster | Quyền service account, cấu hình pod, network và kernel node dùng chung. |
| VM riêng | Guest OS và hypervisor | Lỗ hổng hypervisor, image nền, quyền quản trị và việc thu hồi VM. |
| Instance tạm thời | Vòng đời instance được cấp cho job | Cấu hình autoscaler, cloud credentials, dữ liệu còn sót và cleanup thất bại. |

Hãy phân loại công việc theo mức tin cậy:

- Job build và test từ nhánh nội bộ được bảo vệ có thể dùng nhóm Runner dùng chung đã được harden.
- Job chạy mã từ fork hoặc nội dung do bên ngoài đóng góp cần Runner riêng, quyền tối thiểu và không có secrets nhạy cảm.
- Job phát hành production cần Runner được bảo vệ, protected ref/environment và quyền triển khai được giới hạn.
- Job cần privileged mode, Docker socket hoặc quyền truy cập hạ tầng nên chạy trong nhóm Runner chuyên biệt với người có quyền kiểm soát rõ ràng.

Tag chỉ giúp định tuyến. Nó không phải cơ chế phân quyền và không bảo đảm mã không tin cậy không thể tiếp cận host. Hãy kết hợp Runner protection, protected branches/tags, protected environments, giới hạn quyền dự án, quản lý secrets và chính sách mạng.

## 9. Chọn executor theo tình huống

| Nhu cầu | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Build native Windows cần PowerShell và SDK cài trên host | Shell trên Windows Runner chuyên biệt | Truy cập toolchain native trực tiếp. |
| Test ứng dụng Node/Python với phiên bản cố định | Docker | Đóng gói runtime và dependency trong image. |
| Chạy nhiều job container trong hạ tầng cluster đã có | Kubernetes | Tận dụng scheduler và chính sách tài nguyên của cluster. |
| Duy trì pipeline cho máy build legacy từ xa | SSH trong phạm vi tin cậy | Dùng lại môi trường hiện hữu, nhưng cần tự quản lý cleanup. |
| Chạy job cần hệ điều hành riêng hoặc ranh giới VM | VM/Instance executor được hỗ trợ | Mỗi job có môi trường guest riêng theo cấu hình. |
| Tích hợp hệ thống build chuyên dụng | Custom executor | Có thể triển khai lifecycle theo hạ tầng riêng. |

Quy trình lựa chọn thực tế:

1. Xác định hệ điều hành, kiến trúc và công cụ bắt buộc.
2. Kiểm tra công cụ có thể đóng gói trong image hay cần truy cập host.
3. Phân loại mức tin cậy của mã và quyền mà job cần.
4. Chọn executor đáp ứng yêu cầu với mức phức tạp vận hành chấp nhận được.
5. Tạo nhóm Runner và tag thể hiện đúng năng lực thực tế.
6. Thử pipeline trên job đại diện; xác minh môi trường, cleanup, artifact và quyền truy cập.
7. Theo dõi thời gian khởi tạo, thời gian chạy, tài nguyên và chi phí để điều chỉnh.

## 10. Lỗi thường gặp khi chọn executor

- **Khai báo `image` nhưng dùng Shell executor:** image không tạo container trên Shell; cài công cụ trên host hoặc chuyển job đến Runner hỗ trợ image.
- **Tag không khớp Runner:** GitLab không tìm được Runner có đủ tag; kiểm tra tag của job và Runner.
- **Chọn sai hệ điều hành:** script dùng lệnh PowerShell nhưng được giao cho Runner Linux, hoặc ngược lại; tách tag theo OS và kiểm tra shell.
- **Giả định container có kernel riêng:** container dùng kernel host; đánh giá rủi ro và tránh chạy mã không tin cậy trên Runner chia sẻ thiếu kiểm soát.
- **Bật privileged cho tất cả job:** quyền này mở rộng đáng kể khả năng tác động đến host; chỉ bật trên Runner chuyên biệt khi thật sự cần.
- **Để workspace hoặc dữ liệu nhạy cảm tồn tại:** thiết kế cleanup, giới hạn volume và tránh chia sẻ thư mục host không cần thiết.
- **Không giới hạn tài nguyên:** job có thể làm cạn CPU, RAM hoặc disk; đặt giới hạn theo executor và nền tảng.
- **Dùng chung Runner cho mọi mức tin cậy:** tách nhóm Runner theo dự án, môi trường và mức rủi ro; bảo vệ Runner dùng cho phát hành.

Khi job thất bại trước khi chạy `script`, xem log Runner và thông báo tạo môi trường: image pull, quyền registry, quota Kubernetes, kết nối SSH, provisioning VM hoặc lỗi executor. Khi job đã chạy nhưng lệnh thất bại, kiểm tra shell, công cụ và phiên bản trong môi trường thực tế.

## 11. Thực hành

Thiết kế ba job đại diện cho cùng một dự án:

1. `windows-native-build` chạy PowerShell và .NET SDK đã cài trên Windows host bằng Shell executor.
2. `linux-container-test` dùng Docker executor với image Linux chứa Python hoặc Node.js.
3. `cluster-integration-test` dùng Kubernetes executor với image kiểm thử và resource limits phù hợp.

Gắn tag khác nhau cho từng nhóm Runner, khai báo tag trong job và chạy pipeline. Kiểm tra log để xác nhận hệ điều hành, shell, phiên bản công cụ và executor đã dùng. Thử đổi tag hoặc image để quan sát cách GitLab định tuyến job và cách môi trường ảnh hưởng kết quả.

Tiếp theo, đánh giá mức cô lập của từng job. Xác định job nào chạy mã đáng tin cậy, job nào có thể chạy mã từ merge request/fork và job nào cần secrets. Đề xuất nhóm Runner riêng, protected settings, quyền tối thiểu và cleanup tương ứng. Không bật privileged hoặc cấp Docker socket chỉ để làm ví dụ chạy được.

Cuối cùng, ghi lại lý do chọn executor theo bốn tiêu chí: hệ điều hành, công cụ, mức cô lập và chi phí vận hành. Giải thích những đánh đổi nếu chuyển job từ Shell sang Docker hoặc từ Docker sang VM/Instance.

## Tài liệu tham khảo

- [GitLab Docs: Executors](https://docs.gitlab.com/runner/executors/)
- [GitLab Docs: Docker executor](https://docs.gitlab.com/runner/executors/docker/)
- [GitLab Docs: Kubernetes executor](https://docs.gitlab.com/runner/executors/kubernetes/)
- [GitLab Docs: Runner security](https://docs.gitlab.com/runner/security/)
