# Nhận diện rủi ro khi job build được truy cập Docker socket của host

Trong chương **Đưa image vào quy trình tích hợp và phân phối liên tục**, module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Trong CI/CD, một job build thường cần tạo image, chạy test và đẩy artifact lên registry. Nếu job được mount Docker socket của host, quyền của job có thể vượt xa phạm vi container build và ảnh hưởng trực tiếp tới Docker daemon cũng như host đang chạy daemon.

Docker socket thường là Unix socket tại /var/run/docker.sock. Docker CLI sử dụng socket này để gửi request tới Docker Engine API. Khi một job có thể truy cập socket, job có thể yêu cầu daemon tạo, chạy, dừng, xóa container, quản lý image, volume, network và thực hiện nhiều thao tác khác tùy quyền daemon. Với Docker daemon chạy rootful theo cấu hình phổ biến, quyền điều khiển daemon thường tương đương quyền quản trị rất cao trên host.

Vì vậy, mount Docker socket vào build container tạo ra một trust boundary quan trọng: container job không còn chỉ bị giới hạn bởi filesystem và process namespace của chính nó. Nếu mã build không đáng tin cậy có thể điều khiển daemon, nó có thể yêu cầu daemon thực hiện thao tác bên ngoài container job.

## 1. Docker socket là gì và job sử dụng nó như thế nào?

Docker Engine thường cung cấp API qua Unix socket. Docker CLI là client gửi request tới API; daemon nhận request rồi thực hiện thao tác trên host.

~~~text
CI runner host
├── Docker daemon (dockerd)
│   ├── container runtime
│   ├── images
│   ├── volumes
│   └── networks
└── Build job container
    ├── source code
    ├── Docker CLI
    └── /var/run/docker.sock  ---> Docker daemon API
~~~

Một cấu hình CI thường gặp là bind mount socket của host vào job:

~~~yaml
jobs:
  build:
    container:
      image: docker:cli
      volumes:
        - /var/run/docker.sock:/var/run/docker.sock
    steps:
      - run: docker build -t app:test .
~~~

Đây là ví dụ minh họa cấu hình, không phải mẫu khuyến nghị cho job chạy mã không tin cậy. Docker CLI bên trong job không khởi chạy daemon riêng; nó gửi lệnh tới daemon trên host thông qua socket được mount.

Một biến môi trường cũng có thể trỏ client tới socket:

~~~bash
DOCKER_HOST=unix:///var/run/docker.sock
~~~

Không phải job nào dùng Docker CLI cũng cần mount socket. Build có thể chạy qua builder riêng, remote builder hoặc công cụ build không yêu cầu quyền điều khiển daemon của host runner.

## 2. Quyền truy cập socket tương đương quyền gì?

Quyền truy cập Docker API được quyết định bởi daemon và cơ chế xác thực/ủy quyền mà daemon áp dụng. Với Docker Engine rootful, daemon thường chạy với quyền root trên host. Client có quyền gửi request tới daemon có thể yêu cầu daemon thực hiện các hành động có tác động lớn hơn quyền Linux của process client.

Trên nhiều hệ thống Linux, socket được sở hữu bởi root và group docker. Thành viên group docker thường có khả năng điều khiển Docker daemon; đây là quyền rất mạnh và thường được xem là tương đương quyền root trên host. Không nên cấp group docker cho người dùng hoặc job chỉ vì họ cần build image.

Cần phân biệt:

- **Quyền đọc/ghi file socket:** cho phép kết nối tới endpoint API nếu permission và policy cho phép.
- **Quyền của Docker daemon:** daemon thực hiện request với quyền và phạm vi tài nguyên của chính nó.
- **Quyền của container build:** process trong container có thể thấp quyền Linux, nhưng vẫn có thể điều khiển daemon qua socket.
- **Quyền rootless daemon:** daemon chạy trong phạm vi user không đặc quyền, nên tác động thường bị giới hạn theo quyền user đó; tuy vậy, client vẫn có thể kiểm soát toàn bộ tài nguyên mà daemon rootless quản lý.

Điểm quan trọng là quyền Linux của process trong build container không tự giới hạn quyền API mà Docker daemon cấp cho client. Một process chạy UID không phải root vẫn có thể yêu cầu rootful daemon thực hiện thao tác với quyền cao trên host nếu socket cho phép.

## 3. Vì sao mount socket làm suy yếu ranh giới container?

Container thường được cô lập bằng namespaces, cgroups, capabilities, filesystem mounts và các cơ chế bảo mật khác. Tuy nhiên, Docker socket là một kênh điều khiển ra ngoài ranh giới đó.

Khi job gọi Docker API, daemon tạo container hoặc resource mới theo cấu hình mà client yêu cầu. Nếu daemon rootful chấp nhận request, nó có thể tạo workload với mount, namespace, device hoặc privilege được cấp từ host. Do đó, attacker có thể dùng quyền điều khiển daemon để mở rộng phạm vi tác động.

~~~mermaid
flowchart TD
    A[Mã build không tin cậy trong CI job] --> B[Job có quyền truy cập Docker socket]
    B --> C[Request tới Docker Engine API]
    C --> D[Docker daemon thực hiện request trên host]
    D --> E[Container/resource mới với quyền hoặc mount rộng]
    E --> F[Truy cập dữ liệu và tài nguyên host]
    F --> G[Ảnh hưởng runner, credentials và các job khác]
~~~

Không nhất thiết phải khai thác lỗi kernel để vượt ranh giới container. Trong một cấu hình daemon rootful, chính API được cấp quyền quá rộng đã có thể cho phép client yêu cầu thao tác vượt khỏi sandbox của job.

## 4. Các kịch bản tấn công thường gặp

### Đọc hoặc sửa filesystem của host

Một client có quyền tạo container có thể yêu cầu daemon mount đường dẫn host vào container mới. Nếu đường dẫn nhạy cảm được mount ở chế độ ghi, workload do daemon tạo có thể đọc hoặc sửa dữ liệu mà build job bình thường không nhìn thấy.

Tài sản có thể bị ảnh hưởng gồm:

- File cấu hình hệ thống và cấu hình daemon.
- Workspace của runner và source code của job khác.
- SSH key, deploy key hoặc credential được lưu trên host.
- File cấu hình cloud CLI và token của runner.
- Registry credential hoặc credential helper.
- Log, cache và artifact tạm.
- Socket của dịch vụ nội bộ khác trên host.

Một số tài liệu hướng dẫn build từng dùng cách mount thư mục host để truy cập cache hoặc artifact. Nếu mount rộng hoặc quyền ghi không cần thiết, tác động của một job bị chiếm có thể lan ra host.

### Truy cập secrets và credential của CI

Runner có thể lưu credential trong filesystem, environment, process, agent socket hoặc metadata service mà runner truy cập được. Nếu job điều khiển daemon để tạo container có phạm vi truy cập rộng, attacker có thể tìm cách đọc dữ liệu của host hoặc workload khác.

Rủi ro đặc biệt cao khi:

- Runner tái sử dụng giữa nhiều repository hoặc nhiều tổ chức.
- Credential có thời hạn dài.
- Build job có quyền push image production.
- Runner có quyền truy cập cloud metadata hoặc mạng nội bộ.
- Workspace của job trước chưa được dọn sạch.
- Secret được truyền vào mọi bước build thay vì chỉ bước cần thiết.

### Can thiệp các container và workload khác

Docker daemon quản lý nhiều container trên cùng host. Một job có quyền API rộng có thể liệt kê, dừng, xóa hoặc thay đổi workload khác theo quyền daemon. Điều này có thể gây gián đoạn CI, làm hỏng dịch vụ chạy cùng host hoặc thay đổi trạng thái runner.

### Đầu độc cache và artifact

Job độc hại có thể tác động tới image, volume hoặc cache dùng chung. Nếu pipeline sau tin tưởng cache hoặc artifact mà không xác minh nguồn gốc, một lần chạy build bị xâm phạm có thể ảnh hưởng các lần build tiếp theo.

Ví dụ:

- Ghi file giả vào cache dùng chung.
- Thay đổi tag image mà job khác sử dụng.
- Tạo image có tên giống artifact chính thức.
- Xóa hoặc thay đổi volume chứa dữ liệu build.
- Để lại container nền hoặc process chạy lâu trên runner.

### Di chuyển ngang giữa các job

Nếu nhiều job không tin cậy chạy trên cùng Docker daemon, một job có thể tác động tới resource của job khác. Dù runner có tạo container riêng cho từng job, việc chia sẻ cùng daemon và quyền API rộng vẫn tạo vùng ảnh hưởng chung.

### Duy trì hiện diện trên runner

Nếu attacker có thể sửa file trên host, tạo service hoặc thay đổi cấu hình runner, ảnh hưởng có thể tồn tại sau khi job kết thúc. Chỉ xóa build container không bảo đảm host đã sạch.

## 5. Vì sao job chạy trong container vẫn có thể ảnh hưởng host?

Một nhầm lẫn thường gặp là nghĩ rằng container build đã được cô lập nên nội dung bên trong chỉ có thể ảnh hưởng container đó. Thực tế, khi socket host được mount vào container, job có một kênh điều khiển daemon bên ngoài sandbox.

Ví dụ về hai mô hình:

| Mô hình | Job điều khiển ai? | Phạm vi quyền |
| --- | --- | --- |
| Docker CLI không có socket/daemon endpoint | Không điều khiển Docker daemon host | Không thể gửi Docker API request qua socket host |
| Docker CLI dùng host socket | Docker daemon của host | Theo quyền API của daemon, có thể ảnh hưởng nhiều resource trên host |
| Docker-in-Docker trong VM riêng | Daemon bên trong VM | Phạm vi chính thường nằm trong VM, nhưng vẫn phụ thuộc isolation và privilege |
| Remote builder chuyên dụng | Builder service/worker riêng | Theo quyền, network và isolation của builder |

Container chỉ là một lớp cô lập; quyền truy cập tới control plane của host có thể làm thay đổi mô hình đe dọa.

## 6. Mount socket ở chế độ read-only có an toàn không?

Không nên coi bind mount Docker socket với tùy chọn read-only là biện pháp giới hạn quyền Docker API.

Read-only mount chủ yếu kiểm soát thao tác filesystem trên mount point. Nó không biến giao thức Unix socket thành API chỉ đọc. Client vẫn có thể gửi request qua socket nếu có quyền kết nối và daemon chấp nhận request. Vì vậy, cấu hình dạng sau không phải ranh giới bảo mật đủ tin cậy:

~~~yaml
volumes:
  - /var/run/docker.sock:/var/run/docker.sock:ro
~~~

Muốn giới hạn API, cần cơ chế authorization thực sự ở tầng API, ví dụ authorization plugin hoặc proxy chỉ cho phép tập endpoint và method rất hẹp. Tuy nhiên, build thường cần nhiều thao tác như tạo container, mount, network, build và quản lý image; allowlist rộng có thể vẫn trao quyền rất lớn.

Socket proxy chỉ hữu ích nếu:

- Chỉ expose endpoint thực sự cần.
- Từ chối mặc định mọi endpoint khác.
- Kiểm soát cả method và resource scope khi có thể.
- Không expose endpoint có thể tạo container với host mounts hoặc privilege rộng.
- Có kiểm thử policy và audit.
- Proxy không thể bị bypass qua một socket/endpoint khác.

Một proxy chỉ bật/tắt nhóm API chung chung không tự động tạo được sandbox an toàn cho mã build không tin cậy.

## 7. Docker-in-Docker có giải quyết vấn đề không?

Docker-in-Docker (DinD) chạy Docker daemon bên trong một container khác. Cách này có thể tách daemon khỏi daemon host ở một mức độ, nhưng mức cô lập phụ thuộc nơi daemon DinD chạy và quyền được cấp.

Có hai trường hợp cần phân biệt:

- DinD chạy trong VM/worker riêng được tạo mới cho job: daemon và tài nguyên build nằm trong VM đó; sau job, VM có thể bị hủy.
- DinD chạy trong container được cấp privileged trên cùng host runner: container DinD vẫn dùng chung kernel host và có quyền rất rộng. Cấu hình privileged làm tăng mạnh bề mặt tấn công; không thể mặc định xem đây là ranh giới an toàn với mã độc.

DinD không phải giải pháp tự động an toàn. Cần đánh giá host kernel, privileged mode, device, mounts, network, credential và khả năng tái sử dụng worker.

Nếu cần Docker daemon riêng, ưu tiên đặt daemon trong VM hoặc worker ephemeral có ranh giới hạ tầng rõ ràng. Dùng daemon riêng nhưng vẫn chia sẻ host và cấp privileged có thể chỉ chuyển vị trí của rủi ro.

## 8. Build job không tin cậy là trường hợp rủi ro cao

Pull request từ fork, contributor bên ngoài hoặc branch chưa được review có thể thay đổi:

- Dockerfile.
- Script build/test.
- Package install hook.
- Build plugin.
- Dependency manifest hoặc lockfile.
- CI workflow definition.
- Script được gọi trong bước build.

Nếu pipeline chạy các file này trong job có Docker socket và secret, mã do contributor kiểm soát có thể sử dụng quyền của job. Ngay cả khi người gửi pull request không có quyền truy cập secret trực tiếp, workflow cấu hình sai có thể vô tình cấp quyền đó.

Không nên dựa vào việc Dockerfile chỉ build ứng dụng để tin tưởng nội dung. Lệnh RUN có thể thực thi script và package hook; build context có thể chứa mã do contributor cung cấp.

### Phân loại nguồn build

| Nguồn | Mức độ tin cậy ban đầu | Chính sách phù hợp |
| --- | --- | --- |
| Pull request từ fork bên ngoài | Không tin cậy | Không cấp host socket, production secret hoặc runner đặc quyền |
| Branch feature nội bộ chưa review | Hạn chế | Runner cô lập, credential ngắn hạn và quyền tối thiểu |
| Protected branch đã review | Tin cậy có điều kiện | Dùng builder chuyên dụng, xác minh nguồn và kiểm soát release |
| Release tag được phê duyệt | Tin cậy theo policy | Build/publish theo quy trình phát hành, ký và lưu evidence |
| Job deploy production | Quyền nhạy cảm | Identity riêng, approval và quyền chỉ đủ triển khai |

Không nên dùng cùng một runner có host socket cho cả pull request không tin cậy và job phát hành production.

## 9. Phương án an toàn hơn: builder riêng và ephemeral worker

Giải pháp mạnh nhất là không cấp Docker socket của host runner cho job build không tin cậy. Thay vào đó, đưa quá trình build vào một boundary riêng.

### Builder trong VM dùng một lần

Mỗi job được cấp một VM hoặc worker riêng:

1. Tạo VM từ image nền đã harden.
2. Cấp source snapshot và credential tối thiểu.
3. Build image trong VM.
4. Xuất artifact hoặc push vào registry với quyền giới hạn.
5. Thu thập log, digest và build evidence.
6. Hủy VM và storage tạm sau job.

Nếu job bị chiếm, phạm vi ảnh hưởng chủ yếu bị giới hạn trong VM; sau đó worker bị hủy thay vì tái sử dụng cho job khác. Cần vẫn bảo vệ hypervisor, control plane và credential cấp cho VM.

### BuildKit rootless hoặc builder không cần host socket

Có thể cân nhắc các công cụ/build mode như:

- BuildKit chạy rootless trong worker được cô lập.
- Buildah hoặc Podman rootless.
- Builder service chuyên dụng với worker riêng.
- Build service do nền tảng CI cung cấp, có isolation và policy phù hợp.
- Native builder riêng cho từng kiến trúc.

Rootless giảm quyền daemon và phạm vi tác động so với daemon rootful, nhưng không loại bỏ mọi rủi ro. Process build vẫn có thể đọc source, secret và network mà job được cấp; kernel vulnerability, cấu hình sai và credential lộ vẫn có thể gây ảnh hưởng.

### Remote BuildKit

Job có thể gửi build request tới BuildKit endpoint riêng thay vì mount Docker socket host. Cần bảo vệ endpoint bằng TLS/mTLS hoặc identity phù hợp, network policy, authorization, quota và worker isolation.

Remote builder không tự động an toàn nếu:

- Mọi job đều dùng chung worker với quyền truy cập rộng.
- Build context có thể truy cập dữ liệu của job khác.
- Credential registry dùng chung và có quyền push mọi repository.
- Endpoint được mở công khai hoặc không xác thực.
- Builder cho phép build script truy cập host filesystem hoặc socket nhạy cảm.
- Worker không được reset sau job.

Cần xác định rõ trust boundary và tài nguyên nào builder được phép truy cập.

## 10. So sánh các lựa chọn build

| Phương án | Ưu điểm | Rủi ro/giới hạn | Phù hợp |
| --- | --- | --- | --- |
| Mount host Docker socket | Đơn giản, nhanh, tận dụng daemon có sẵn | Quyền daemon rất rộng; job có thể ảnh hưởng host và workload khác | Chỉ cân nhắc trên runner riêng, tin cậy, không chứa job không tin cậy |
| DinD trong privileged container cùng host | Daemon riêng theo container | Privileged và shared kernel; boundary yếu hơn VM | Môi trường kiểm soát chặt, sau đánh giá threat model |
| DinD trong VM ephemeral | Daemon riêng và boundary VM | Tốn tài nguyên, cần quản lý VM lifecycle | Build job không tin cậy hoặc cần isolation mạnh |
| BuildKit rootless | Không cần daemon rootful host socket; giảm quyền | Vẫn cần cô lập worker và kiểm soát input/secret | CI build có yêu cầu quyền thấp hơn |
| Remote builder chuyên dụng | Tách build plane khỏi runner | Cần bảo vệ API, identity, network và worker | Nhiều pipeline, cần quản trị tập trung |
| Build service managed | Giảm vận hành hạ tầng builder | Phụ thuộc isolation, trust và policy của nhà cung cấp | Tổ chức muốn chuẩn hóa build infrastructure |

Không có lựa chọn nào loại bỏ mọi rủi ro. Cần chọn theo mức độ tin cậy của source, độ nhạy của credential, quyền host và khả năng cô lập worker.

## 11. Thiết kế pipeline để không cần mount host socket

Một pipeline có thể tách các bước:

~~~mermaid
flowchart TD
    A[Pull request / source revision] --> B[Runner cô lập]
    B --> C[Build bằng builder riêng]
    C --> D[Push artifact bằng credential giới hạn]
    D --> E[Thu digest và provenance]
    E --> F[Scan image + SBOM]
    F --> G{Policy đạt?}
    G -->|Không| H[Block và báo finding]
    G -->|Có| I[Kiểm thử bằng digest]
    I --> J[Approval]
    J --> K[Promote digest đã kiểm chứng]
~~~

Trong mô hình này:

- Runner xử lý source không tin cậy không có host Docker socket.
- Builder nhận build context có giới hạn.
- Credential push chỉ ghi vào repository dành cho build candidate.
- Scanner chỉ cần pull image và đọc metadata.
- Release identity riêng được dùng cho bước promotion/deploy.
- Test evidence gắn với image digest.
- Artifact được promote sau approval thay vì build lại.

Nếu cần build đa nền tảng, builder chuyên dụng có thể cung cấp worker native hoặc emulation theo policy; không cần trao host socket của runner điều phối.

## 12. Giảm thiểu khi chưa thể loại bỏ socket ngay

Có trường hợp hệ thống cũ phụ thuộc host socket. Khi chưa thể thay thế ngay, hãy giới hạn phạm vi và coi runner đó là tài sản có quyền cao.

Các biện pháp tạm thời:

1. Dùng runner riêng cho một repository hoặc nhóm source có cùng mức tin cậy.
2. Không chạy pull request từ fork trên runner có socket.
3. Không đặt production secret trên runner build không tin cậy.
4. Dùng runner ephemeral và tái tạo từ image nền sạch.
5. Hạn chế network egress và quyền truy cập metadata/internal services.
6. Tách credential push candidate khỏi credential production.
7. Không mount thêm host directory hoặc agent socket không cần thiết.
8. Không chạy daemon API TCP không xác thực.
9. Audit Docker API access, container creation và host changes.
10. Giới hạn thời gian sống của credential.
11. Cập nhật Docker Engine, kernel và runner image.
12. Có quy trình hủy/reimage runner khi nghi ngờ compromise.

Các biện pháp này giảm rủi ro và phạm vi ảnh hưởng; chúng không biến host socket thành một API build an toàn cho mã tùy ý.

## 13. Không nhầm Docker socket với Docker API read-only

Một số hệ thống dùng proxy hoặc mount read-only để “chỉ cho phép xem Docker”. Cần hiểu giới hạn:

- Mount flag ro không lọc HTTP method/API request qua Unix socket.
- Quyền filesystem của socket quyết định client có thể kết nối, nhưng không tự phân loại request là đọc hay ghi.
- Authorization plugin/proxy có thể lọc API nếu được cấu hình đúng.
- API endpoint phục vụ build có thể có khả năng thực thi mã build và tạo resource.
- Một allowlist endpoint quá rộng có thể vẫn cho phép hành động nguy hiểm.

Nếu chỉ cần lấy thông tin build environment, dùng API/command cung cấp dữ liệu cần thiết hoặc artifact metadata. Không cấp socket toàn quyền chỉ để chạy docker version, docker info hay liệt kê image.

## 14. Bảo vệ credential và build secret

Docker socket chỉ là một trong các đường rủi ro. Job build thường còn có token registry, package registry, SSH key hoặc cloud credential.

Nguyên tắc:

- Chỉ cấp secret cho step cần sử dụng.
- Dùng token ngắn hạn và scope repository cụ thể.
- Không đưa secret vào Dockerfile ARG/ENV hoặc image layer.
- Dùng BuildKit secret mount cho bước build cần credential, nhưng chỉ cấp cho source/build step đã tin cậy.
- Không đưa secret vào build context; loại trừ bằng .dockerignore.
- Tách quyền push image candidate khỏi quyền promote production.
- Mask log và tránh in environment.
- Thu hồi credential sau job hoặc khi nghi ngờ lộ.

BuildKit secret mount tránh lưu secret trực tiếp trong layer theo cách thông thường, nhưng mã RUN được cấp secret vẫn có thể đọc và gửi secret ra ngoài. Vì vậy, không cấp secret nhạy cảm cho build script từ pull request không tin cậy.

## 15. Kiểm tra repository và CI workflow để phát hiện socket mount

Có thể rà soát cấu hình CI và script để tìm tham chiếu tới Docker socket hoặc endpoint daemon.

Ví dụ tìm trong repository:

~~~bash
rg -n --hidden \
  -g '!**/.git/**' \
  'docker\.sock|DOCKER_HOST|/run/docker|privileged:\s*true' \
  .
~~~

Kết quả cần được đọc theo ngữ cảnh. Một tài liệu có thể nhắc tới socket để giải thích; điều cần xác định là workflow thực sự mount socket, cấp biến endpoint hoặc chạy job privileged.

Kiểm tra runner host:

~~~bash
ls -l /var/run/docker.sock
id
docker info
~~~

Các lệnh này chỉ đọc trạng thái permission và daemon. Không thay đổi cấu hình. Nếu socket được expose qua path khác hoặc Docker context remote, kiểm tra runner configuration và environment của job.

Các dấu hiệu cần rà soát:

| Dấu hiệu | Ý nghĩa |
| --- | --- |
| /var/run/docker.sock được mount vào job | Job có thể gửi request tới host daemon |
| /run/docker.sock được mount | Có thể là cùng socket qua đường dẫn khác |
| DOCKER_HOST trỏ tới Unix socket host | Client có endpoint điều khiển daemon |
| DOCKER_HOST trỏ TCP endpoint | Cần kiểm tra TLS, authentication và authorization |
| privileged: true | Container job có quyền Linux rộng; cần đánh giá riêng |
| group_add: docker | Có thể cấp quyền truy cập socket nếu group/permission khớp |
| Mount /var/run hoặc /var/lib/docker | Có thể lộ socket, runtime state hoặc dữ liệu daemon |
| Runner persistent dùng chung nhiều project | Tăng nguy cơ di chuyển ngang và lưu sót dữ liệu |

Không kết luận chỉ từ một chuỗi tìm kiếm. Hãy kiểm tra workflow đã render, runner labels, volume mounts thực tế và Docker context được dùng lúc job chạy.

## 16. Giám sát và ứng phó khi nghi ngờ job đã lạm dụng socket

Nếu phát hiện job không đáng tin cậy từng có host socket, coi runner là có khả năng bị xâm phạm cho tới khi được đánh giá.

Các bước phản ứng:

1. Dừng job và ngăn runner nhận thêm workload.
2. Ghi nhận runner ID, job ID, repository, commit và thời gian.
3. Bảo toàn log CI, daemon log, audit log và metadata container.
4. Xác định container/resource được tạo trong khoảng thời gian liên quan.
5. Kiểm tra host filesystem, process, service, cron/task và credential access theo quy trình incident response.
6. Thu hồi token, SSH key, registry credential và cloud credential có thể đã bị lộ.
7. Xác định image/artifact được push hoặc tag bị thay đổi.
8. Revoke hoặc quarantine artifact đáng ngờ; kiểm tra deployment đang dùng digest đó.
9. Reimage hoặc hủy runner thay vì chỉ xóa container build.
10. Tạo lại artifact từ source đã xác minh trên builder sạch.
11. Kiểm tra log registry và các hệ thống mà runner có quyền truy cập.
12. Ghi nhận root cause và loại bỏ đường truy cập socket không cần thiết.

Không xóa ngay bằng chứng trước khi thu thập theo quy trình. Nếu runner có quyền truy cập production, mở rộng điều tra sang credential, registry, deployment và hệ thống đích tương ứng.

## 17. Chính sách runner theo mức độ tin cậy

Có thể chia runner pool theo trust level:

| Runner pool | Source được phép | Docker socket host | Secrets | Vòng đời |
| --- | --- | --- | --- | --- |
| Untrusted PR | Fork và branch chưa review | Không | Không có production secret | Ephemeral |
| Internal CI | Branch nội bộ theo policy | Không; dùng builder riêng | Token test ngắn hạn | Ephemeral hoặc reset sau job |
| Trusted release build | Protected branch/tag đã review | Tránh cấp socket host; builder chuyên dụng | Push candidate có scope | Ephemeral/dedicated |
| Deployment | Release đã phê duyệt | Không cần socket build; dùng deployment API phù hợp | Deploy identity giới hạn | Tách biệt build runner |

Tách runner pool giúp một pull request không tin cậy không chia sẻ host daemon, workspace hoặc credential với release pipeline.

## 18. Checklist đánh giá Docker socket trong CI

| Hạng mục | Câu hỏi |
| --- | --- |
| Socket mount | Job có mount /var/run/docker.sock hoặc socket path khác không? |
| API endpoint | DOCKER_HOST có trỏ tới daemon host/remote không? |
| Daemon privilege | Daemon chạy rootful hay rootless? |
| Runner trust | Runner có nhận pull request từ fork hoặc source chưa review không? |
| Runner isolation | Mỗi job có worker/VM riêng hay dùng chung host? |
| Privileged | Job/container có privileged hoặc capabilities rộng không? |
| Host mounts | Job có mount filesystem, device hoặc socket khác của host không? |
| Credentials | Token có scope hẹp và thời hạn ngắn không? |
| Build secrets | Secret có được cấp cho mã build không tin cậy không? |
| Registry | Build identity có quyền push/delete/overwrite repository nào? |
| Network | Job có truy cập metadata service và mạng nội bộ không cần thiết không? |
| Cache | Cache có chia sẻ giữa trust boundary khác nhau không? |
| Audit | Có log để truy vết Docker API và thay đổi host không? |
| Cleanup | Runner có được reset/hủy sau job không? |
| Alternative | Có thể dùng BuildKit rootless, remote builder hoặc VM ephemeral không? |

## Những ngộ nhận thường gặp

**“Job ở trong container nên không thể tác động host.”** Khi có Docker socket, job có thể yêu cầu daemon host thực hiện thao tác ngoài sandbox của job.

**“Socket mount read-only là Docker API read-only.”** Cờ mount read-only không lọc request qua giao thức socket. Cần authorization ở tầng API nếu muốn giới hạn hành động.

**“Chỉ người dùng root trong container mới điều khiển được Docker.”** Quyền truy cập socket và policy daemon mới là yếu tố quyết định. User không phải root trong container vẫn có thể gửi API request nếu socket cho phép.

**“Docker group chỉ để chạy lệnh tiện hơn.”** Trên daemon rootful, group docker thường có quyền điều khiển tương đương quyền quản trị rất cao trên host.

**“DinD luôn cô lập khỏi host.”** DinD privileged trên cùng host vẫn chia sẻ kernel và có quyền rộng. VM ephemeral tạo boundary mạnh hơn nếu được cấu hình đúng.

**“Rootless nghĩa là không còn rủi ro.”** Rootless giảm phạm vi quyền daemon nhưng job vẫn có thể đọc source, secret và tài nguyên được cấp; kernel, network và credential vẫn cần bảo vệ.

**“Socket proxy luôn an toàn.”** Proxy chỉ có giá trị khi allowlist API thật sự hẹp và được kiểm thử. Endpoint build/container creation có thể trao quyền thực thi mạnh.

**“Chỉ cần xóa container sau build.”** Nếu job đã sửa host, credential hoặc daemon resource, xóa build container không khôi phục host sạch.

## Kết luận

Docker socket là kênh điều khiển Docker daemon, không đơn thuần là một file tiện ích được mount vào build container. Khi job có thể truy cập socket của daemon rootful trên host, job thường có quyền yêu cầu daemon thao tác với filesystem, container, volume, network và tài nguyên host ở phạm vi rất rộng. Điều này có thể biến mã build không tin cậy thành nguy cơ compromise runner, credential và các job khác.

Ưu tiên không mount host socket vào job xử lý source không tin cậy. Dùng builder chuyên dụng, BuildKit rootless hoặc worker/VM ephemeral; tách runner theo trust level; giới hạn credential, secret và network; lưu audit evidence và hủy worker sau job. Nếu hệ thống cũ buộc phải dùng socket, chỉ dùng trên runner riêng cho source đã tin cậy, giới hạn quyền và có kế hoạch thay thế. Khi đánh giá rủi ro, hãy xem cả quyền daemon, trust boundary CI, credential, cache và khả năng tái sử dụng host, không chỉ permission của file socket.
