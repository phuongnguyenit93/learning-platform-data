# Cô lập tác vụ và bảo vệ máy chủ runner khỏi mã không tin cậy

**Runner** là thành phần thực thi các step của Bitbucket Pipelines. Khi dùng runner tự quản (*self-hosted runner*), mã từ repository có thể chạy trên máy hoặc hạ tầng do chính tổ chức vận hành. Tùy kiểu runner, mã đó có thể thực thi trong container hoặc **trực tiếp trên hệ điều hành máy chủ**. Vì thế một pull request (PR) chứa script build, dependency độc hại hoặc thay đổi `bitbucket-pipelines.yml` không chỉ là vấn đề chất lượng mã: nó còn có thể đe dọa **credential, cache, workspace, Docker daemon, các hệ thống nội bộ và cả những build đến sau**.

Bài học thuộc chương **Runner** trong mô-đun **`COLLABORATION_BITBUCKET`**. Mục tiêu không phải hướng dẫn cách tấn công runner, mà là thiết kế **ranh giới tin cậy, cô lập workload, giảm đặc quyền và kiểm tra khả năng khôi phục** để các hoạt động workspace, repository Git, phân quyền, branch, PR, code review, merge checks, Bitbucket Pipelines, webhook và triển khai nhóm không làm lộ hạ tầng.

> **Phạm vi:** Các ví dụ dùng **Bitbucket Cloud Pipelines self-hosted runners**. Loại Linux Docker, Linux Shell, Windows và macOS có đặc tính cô lập khác nhau. Chi tiết giới hạn và cách cài đặt thay đổi theo phiên bản runner, runtime và gói dịch vụ; hãy đối chiếu tài liệu Atlassian ở cuối bài. Những policy, nhãn runner và đường dẫn mẫu không phải cấu hình sẵn của Bitbucket.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt runner **Atlassian-hosted**, **Linux Docker self-hosted**, **Linux Shell**, **Windows PowerShell** và **macOS Shell** theo ranh giới thực thi.
2. Lập mô hình đe dọa cho mã từ branch, PR, fork, dependency, script CI và image không tin cậy.
3. Giải thích vì sao Docker container, runner label và “secured variable” **không tự bảo đảm cô lập tuyệt đối**.
4. Phân tách runner cho **PR chưa tin cậy**, **build đã được duyệt** và **triển khai production**.
5. Thiết lập hướng kiểm soát quyền host, Docker socket, hệ thống tệp, mạng nội bộ, cache, artifact và secret.
6. Dùng `runs-on` cùng policy repository/branch/deployment để định tuyến step mà không nhầm nhãn với quyền truy cập.
7. Chọn credential ngắn hạn hoặc OIDC có điều kiện, tránh để PR test chạm vào môi trường production.
8. Xây quy trình kiểm thử an toàn, thu thập bằng chứng vận hành và ứng phó nếu runner có dấu hiệu bị xâm phạm.

## 2. Runner là gì và “mã không tin cậy” đến từ đâu?

Runner kết nối với dịch vụ Bitbucket Pipelines, nhận công việc được scheduler phân phối, chuẩn bị môi trường và thực thi các lệnh khai báo trong tệp YAML, script của repository hoặc các công cụ phụ trợ. Với runner tự quản, **phần điều phối đặt ở Bitbucket Cloud nhưng CPU, RAM, disk, mạng và nhiều quyền thực thi nằm trên hạ tầng của tổ chức**.

Một step tưởng chừng vô hại:

~~~yaml
- step:
    name: Unit tests
    script:
      - npm ci
      - npm test
~~~

vẫn có thể thực thi lệnh từ:
- `package.json` và các hook lifecycle của package manager.
- Dependency tải từ registry hoặc Git repository bên ngoài.
- Script `npm test` do PR sửa.
- Test framework/plugin có quyền đọc environment và filesystem.
- Image/container chứa binary từ nhà cung cấp hoặc registry.
- Script build tự động lấy artifact từ URL ngoài.

**Không tin cậy** không nhất thiết có nghĩa tác giả có ý đồ xấu. Một package bị chiếm quyền hoặc script lỗi cũng có thể ghi đè file, mở kết nối mạng ngoài mong đợi hay làm rò thông tin.

### 2.1. Nguồn thay đổi và ranh giới tin cậy

| Nguồn | Ví dụ | Mức tin cậy nên giả định |
| --- | --- | --- |
| PR từ fork/cộng tác viên bên ngoài | Sửa script test, dependency, image. | **Không tin cậy**, trừ khi đã được rà soát và chạy trong vùng cách ly. |
| PR từ branch cùng repository | Developer có quyền write gửi PR. | **Chưa được duyệt**; quyền write không biến code thành an toàn. |
| Commit đã merge vào nhánh `main` được bảo vệ | Đã qua review/checks theo policy. | **Tin cậy hơn nhưng không tuyệt đối**; phụ thuộc chất lượng kiểm soát. |
| Pipeline build release | Đọc artifact đã kiểm tra và ký/phát hành. | **Quyền cao hơn**, phải tách hạ tầng và credential. |
| Dependency và image bên thứ ba | Package install, base image, plugin. | Cần xác minh version, nguồn, checksum, không mặc nhiên tin. |
| Webhook/triggers bên ngoài | Event khởi động build hoặc triển khai. | Phải xác thực nguồn, quyền, idempotency và scope trước khi hành động. |

Điểm đặc biệt quan trọng: người có quyền sửa `bitbucket-pipelines.yml` hoặc script mà pipeline gọi **có thể ảnh hưởng tới những lệnh thực tế chạy ở runner**. Vì vậy kiểm soát Git/PR phải đi cùng ranh giới máy chủ.

## 3. So sánh các loại runner và mức cô lập

| Loại môi trường | Step chạy ở đâu? | Điểm mạnh | Rủi ro phải xử lý |
| --- | --- | --- | --- |
| **Atlassian-hosted Pipelines** | Hạ tầng do Atlassian quản lý. | Không thực thi trực tiếp trên máy chủ nội bộ của bạn; phù hợp cho bước kiểm tra mã chưa tin cậy khi đúng chính sách. | Vẫn có nguy cơ lộ token/secret được cấp cho step; kiểm soát fork, artifact và quyền mạng. |
| **Self-hosted Linux Docker runner** | Step chạy trong môi trường container trên máy bạn quản lý. | Theo tài liệu, build script không có quyền truy cập trực tiếp file host mặc định, giúp giới hạn một phần tác động. | Host Docker daemon, mount, privileged mode, service container và chính sách Docker có thể mở rộng đặc quyền; không coi container là VM. |
| **Self-hosted Linux Shell runner** | Bash chạy **trực tiếp trên Linux host**. | Dùng công cụ cài sẵn, tích hợp thiết bị/nội bộ khi có nhu cầu. | Thay đổi ngoài build folder có thể tồn tại qua nhiều step/run; không có ranh giới container. |
| **Self-hosted Windows runner** | PowerShell chạy trên máy Windows của tổ chức. | Hữu ích cho build cần Windows toolchain. | Lệnh có quyền của tài khoản chạy, có thể tác động host, file, registry/service và dữ liệu còn lại. |
| **Self-hosted macOS runner** | Shell chạy trên macOS host. | Phù hợp build cần macOS/Xcode. | User session, keychain, signing identity, file/cache có thể bị lộ nếu không tách quyền và workspace. |

**Không có runner nào bảo đảm an toàn chỉ nhờ nhãn “self.hosted”.** Loại thực thi quyết định mức độ nguy hiểm khi đưa mã từ PR chưa duyệt lên host.

Tài liệu Atlassian nêu rõ **Linux Shell runner không có môi trường build sạch cho mọi step**. Runner cố dọn build directory sau step, nhưng các side effect như cài công cụ hệ thống, khởi động service hay sửa file ngoài thư mục build **có thể ảnh hưởng step tiếp theo**. Nhiều runner trên một máy còn có thể xung đột tài nguyên và chia sẻ trạng thái. Tính chất tương tự cần được xem xét với Windows/macOS shell.

Nguồn: [Set up runners for Linux Shell](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-linux-shell/), [Set up runners for Linux Docker](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-runners-for-linux/).

### 3.1. Docker cô lập tốt hơn shell, nhưng không xóa rủi ro host

Linux Docker runner được thiết kế để chạy build trong container; theo tài liệu, script mặc định **không truy cập trực tiếp filesystem của runner host**. Tuy nhiên:

- Container dùng chung kernel host; lỗi kernel/runtime có thể ảnh hưởng tới ranh giới.
- Nếu workload có quyền điều khiển Docker daemon của host (trực tiếp hay gián tiếp), quyền đó có thể tương đương quyền rất cao trên máy.
- Docker image không tin cậy, `--privileged`, mount nhạy cảm hoặc custom service có thể tăng bề mặt tấn công.
- Hạn chế Docker của **Atlassian-hosted** không nhất thiết áp dụng giống vậy trên **self-hosted runners**.
- Dữ liệu trong cache, artifact, log và network vẫn có thể lộ nếu được cấp không đúng phạm vi.
- Runner control container có thể cần mount socket Docker để điều phối container; **không nhầm socket cần cho runner với quyền nên cấp cho build script**.

**Vì thế**, nếu tổ chức cần chạy mã PR không tin cậy, hãy ưu tiên môi trường **ít đặc quyền và có thể hủy/tạo lại**, với mạng và secret hạn chế; khi rủi ro cao, tách hẳn VM/machine khỏi mạng production thay vì chỉ dựa vào container.

Nguồn: [Run Docker commands in Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/run-docker-commands-in-bitbucket-pipelines/).

## 4. Mô hình đe dọa cho máy chủ runner

Một runner tự quản có nhiều tài sản hơn source code của một PR:

~~~mermaid
flowchart TD
    PR["PR/branch/dependency chưa tin cậy"] --> STEP["Pipelines step"]
    STEP --> ISOLATION{"Ranh giới thực thi"}
    ISOLATION --> DOCKER["Docker container"]
    ISOLATION --> SHELL["Shell trên host"]
    DOCKER --> FS["Workspace/cache/artifact"]
    DOCKER --> NET["Mạng/registry/internal APIs"]
    DOCKER --> SOCKET["Docker daemon nếu bị cấp quyền"]
    SHELL --> HOST["Host files/services/processes"]
    SHELL --> FS
    SHELL --> NET
    SOCKET --> HOST
    FS --> SECRETS["Token/SSH keys/logs còn lưu"]
    NET --> INTERNAL["Database, cloud metadata, internal services"]
    HOST --> NEXT["Runner/step tiếp theo"]
~~~

Sơ đồ là **mô hình rủi ro**, không khẳng định mỗi step luôn có quyền tới tất cả mũi tên. Mục tiêu của quản trị viên là **cắt những đường truy cập không cần thiết**.

### 4.1. Bảng tài sản, đường xâm nhập và biện pháp phòng vệ

| Tài sản | Rủi ro | Biện pháp ưu tiên |
| --- | --- | --- |
| Hệ điều hành runner host | Shell script sửa file hệ thống, service, process. | Runner riêng, user ít quyền, VM dùng một lần, hardening và patch. |
| Docker daemon/socket | Code build có quyền điều khiển host daemon. | Không đưa host socket vào build step; cô lập Docker host, tránh privileged/mount nhạy cảm. |
| Secret/env/SSH key | Script đọc credential hoặc để lại bản sao trong workspace. | Không cấp cho PR chưa duyệt; OIDC ngắn hạn, secret theo deployment, không chia sẻ key cá nhân. |
| Mạng nội bộ | Job gọi database, cloud metadata, registry có đặc quyền. | Subnet tách, firewall/egress allowlist, DNS/proxy có giám sát. |
| Cache/artifact | Đầu độc dependency, đọc dữ liệu từ run trước, phát tán log. | Cache tách theo trust zone, quét secret, không coi cache là nguồn sự thật. |
| Docker/VM image | Image bị thay thế hoặc chứa công cụ độc hại. | Pin digest, scan, verify provenance và cập nhật theo lịch. |
| Workspace Git | Chèn thay đổi vào repo, tạo artifact không đúng revision. | Branch restrictions, review, quyền ghi theo repository, SHA và checksum. |
| Runner authentication/registration | Mất quyền kiểm soát runner hoặc bị đăng ký runner giả. | Bảo vệ credential, giới hạn người quản trị, rotate/revoke và audit. |

### 4.2. Ba câu hỏi trước khi chạy PR

1. **Ai có thể thay đổi lệnh sẽ chạy?** Người gửi PR, package manager, người sửa base image hay script tải ngoài?
2. **Lệnh đó chạy với quyền gì?** User host, Docker daemon, network, secret, OIDC role, Git write, tài khoản cloud?
3. **Nếu lệnh làm điều tồi tệ nhất trong phạm vi quyền hiện có, chuyện gì sẽ xảy ra?** Có thể đọc dữ liệu nội bộ, sửa hệ thống, chặn runner, làm hỏng build khác hay triển khai không?

Nếu chưa trả lời được, **không dùng runner production hoặc host nhiều bí mật để chạy mã PR đó**.

## 5. Thiết kế vùng tin cậy (trust zones)

Một kiến trúc đơn giản chia CI/CD thành ba vùng:

| Vùng | Công việc | Nơi thực thi phù hợp | Quyền |
| --- | --- | --- | --- |
| **A — Untrusted validation** | Lint, unit test, kiểm tra định dạng cho PR chưa merge. | Atlassian-hosted hoặc host/VM cô lập chuyên dụng, dễ tái tạo. | Không có secret production; network tối thiểu; token chỉ đọc nếu cần. |
| **B — Trusted integration** | Integration test sau review/merge trên branch bảo vệ. | Repo-scoped self-hosted Linux Docker runner trong subnet kiểm soát. | Chỉ credential staging/test, không quyền quản trị host hoặc production. |
| **C — Release/production** | Ký artifact, triển khai production. | Runner riêng, host/VM tách khỏi vùng A/B, có kiểm soát triển khai. | Credential ngắn hạn, role theo môi trường, approval và audit. |

**Điểm quan trọng:** Vùng B vẫn không tuyệt đối đáng tin. Code đã merge có thể chứa lỗi hoặc dependency rủi ro. Vùng C chỉ nên tiêu thụ **artifact đã được xác minh** thay vì tùy tiện rebuild hoặc chạy test script của PR từ môi trường có quyền production.

### 5.1. Chọn repository runner hay workspace runner

Bitbucket hỗ trợ hai phạm vi:
- **Repository runner:** chỉ sẵn có cho repository đã đăng ký.
- **Workspace runner:** có thể phục vụ nhiều repository trong cùng workspace.

Đối với trust zone khác nhau, repository runner thường giúp **thu hẹp phạm vi được phép sử dụng hạ tầng**. Workspace runner thuận tiện tái sử dụng nhưng có nguy cơ nhiều repository/nhóm cùng chạy code trên cùng tập máy; cần đánh giá xem các repository đó có **cùng mức tin cậy** hay không.

Không dùng một workspace runner có truy cập production cho tất cả repository chỉ để tiết kiệm chi phí. Một repo có quyền write rộng có thể trở thành điểm vào rủi ro cho vùng có quyền cao hơn.

### 5.2. Runner label là bộ chọn, không phải cơ chế cấp quyền

Từ YAML, step dùng `runs-on` để tìm runner có các nhãn phù hợp. Ví dụ:

~~~yaml
- step:
    name: Trusted integration tests
    runs-on:
      - self.hosted
      - linux
      - ci.trusted
    script:
      - ./scripts/ci/test-integration.sh
~~~

- `self.hosted`: chọn runner tự quản.
- `linux`: chọn Linux Docker runner theo loại được scheduler hỗ trợ.
- `ci.trusted`: **custom label** do quản trị viên đặt trong ví dụ.

Nhãn **không phải chứng chỉ bảo mật**. Nếu ai đó được phép sửa YAML và có quyền chạy pipeline trong repository có thể sử dụng runner được đăng ký, người đó có thể cố chọn nhãn runner phù hợp. Muốn ngăn truy cập vùng C phải phối hợp **scope runner, repository permissions, branch restrictions, deployment permissions và hệ thống IAM bên ngoài**.

Nguồn: [Configure runner in bitbucket-pipelines.yml](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/), [Adding a new runner in Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/adding-a-new-runner-in-bitbucket/).

## 6. Mẫu YAML: PR không tin cậy tách khỏi runner bảo vệ

Giả sử đội Payments có repository `acme-engineering/payments-api`. PR chưa duyệt chạy trên hạ tầng mặc định; build tích hợp sau merge chạy ở runner thuộc vùng B; deploy production chỉ được kích hoạt bằng **custom pipeline** có deployment permissions và host vùng C.

~~~yaml
# Ví dụ kiến trúc - các script là file do đội tự xây dựng.
# Trước khi dùng thật, khóa image theo digest đã được phê duyệt.
image: atlassian/default-image:4

pipelines:
  pull-requests:
    '**':
      - step:
          name: PR validation - no privileged runner
          # Không đặt runs-on: step đi theo mặc định của workspace.
          # Không đặt deployment và không đưa production secret vào bước này.
          script:
            - ./scripts/ci/lint.sh
            - ./scripts/ci/unit-test.sh

  branches:
    main:
      - step:
          name: Integration tests on protected main
          runs-on:
            - self.hosted
            - linux
            - ci.trusted
          script:
            - ./scripts/ci/test-integration.sh

  custom:
    production-deploy:
      - step:
          name: Production deployment - restricted
          deployment: production
          runs-on:
            - self.hosted
            - linux
            - ci.production
          oidc: true
          script:
            - test "$BITBUCKET_BRANCH" = "main"
            - ./scripts/ci/deploy-approved-artifact.sh
~~~

**Các giả định cần cấu hình ngoài YAML:**
1. Các file `./scripts/ci/*.sh` tồn tại, được review và chạy được.
2. Runner vùng B có label `ci.trusted`; runner vùng C có label `ci.production` và nằm trên host/VM hoặc trust zone riêng.
3. **PR validation step không dùng self-hosted runner** theo cấu hình này, nhưng vẫn phải kiểm tra workspace defaults và quyền secret thực tế.
4. `main` là branch được bảo vệ; merge vào branch phải qua quyền, reviewer và merge checks.
5. Custom pipeline phải có **deployment permissions**, người được phép kích hoạt và quy trình phê duyệt theo khả năng gói dịch vụ.
6. Bên cung cấp cloud secret/OIDC phải kiểm tra claims **repository, environment, audience và thời hạn**; đừng dựa duy nhất vào dòng `test "$BITBUCKET_BRANCH" = "main"`.
7. Production step lấy **artifact đã được kiểm chứng**, không tự chạy mã bất kỳ từ một PR chưa duyệt.
8. Người có quyền viết code, quản trị runner hoặc sửa pipeline **không mặc nhiên** được cấp quyền triển khai production.

**Giới hạn quan trọng:** Dòng test branch chỉ là một hàng rào bổ sung trong script. Bất kỳ người nào có thể thay đổi script được chạy với quyền cao đều có thể cố gắng loại bỏ kiểm tra này. **Quyền triển khai và chính sách bên ngoài runner mới là ranh giới chính.**

## 7. Bảo vệ tài khoản và hệ điều hành runner host

### 7.1. Dùng tài khoản chạy riêng

Không chạy Linux Shell/Windows/macOS runner dưới tài khoản quản trị hệ thống nếu không thật sự cần. Cần:
- Tạo service account dành riêng cho runner, không dùng tài khoản cá nhân.
- Chặn login tương tác nếu policy cho phép; không dùng user có SSH key production hoặc desktop session riêng tư.
- Giới hạn quyền đọc/ghi đối với directory runner, cache, working directory và log.
- Không cho quyền `sudo`/administrator không cần thiết.
- Không cho phép runner user sửa cấu hình bảo mật của host, firewall, cloud agent hoặc secret manager.
- Giữ quyền host để audit/monitoring độc lập với user runner.
- Giới hạn việc chạy nhiều runner khác trust zone trên cùng máy.

Với Linux Shell, dù script chạy dưới user không phải root, vẫn có thể đọc **mọi dữ liệu mà user đó được phép đọc** và sửa **mọi tệp mà user có quyền ghi**. Đây là lý do đặc quyền tối thiểu là điều kiện cần, nhưng **không thay thế cô lập theo workload**.

### 7.2. Hardening máy chủ

| Hạng mục | Hướng kiểm soát |
| --- | --- |
| OS/kernel | Bản vá bảo mật, nguồn package được duyệt, cập nhật có kiểm thử. |
| Docker/container runtime | Bản vá phiên bản, giới hạn plugin, image trusted, scan và kiểm soát daemon. |
| SSH/RDP | Chỉ tài khoản vận hành được phép; MFA/bastion/VPN theo tổ chức. |
| Firewall | Inbound tối thiểu; outbound theo allowlist/nhu cầu job. |
| DNS/proxy | Tránh cho job chưa tin cậy gọi tài nguyên nội bộ hoặc metadata endpoint ngoài ý định. |
| Service account | Không admin/sudo; quyền file theo nguyên tắc ít quyền nhất. |
| Volume/storage | Quota, cleanup, encryption at rest khi cần, không mount home của nhân viên. |
| Logs/monitoring | Thu thập an toàn, giới hạn quyền xem, alert hành vi bất thường. |
| Runner registration | Quản lý secret/UUID/credential, rà soát runner không dùng và khóa khi nghi vấn. |
| Recovery | Có golden image/VM template, hủy và tạo lại host khi trust bị suy giảm. |

**Không đặt host runner trên cùng máy với database production hoặc bastion quản trị**. Khi phần mềm build chạy code không tin cậy, chi phí tách máy thường nhỏ hơn rủi ro để code đó chạm vào hệ thống sản xuất.

## 8. Docker socket, privileged mode và mount: ranh giới nguy hiểm

### 8.1. Vì sao Docker socket nhạy cảm?

Socket Docker trên Linux thường nằm ở `/var/run/docker.sock`. Chủ thể có quyền điều khiển Docker daemon có thể yêu cầu daemon tạo container, gắn filesystem hoặc chạy lệnh với đặc quyền mà host daemon có. Vì vậy **quyền truy cập Docker socket phải được đối xử như quyền rất cao trên máy chủ**, không phải một tiện ích vô hại cho build.

**Không cấp host Docker socket cho container chạy mã PR không tin cậy.** Nếu runner Linux Docker cần socket để tự điều phối container, phải phân biệt **quyền nội bộ của runner** với quyền của **build workload**. Chỉ dựa vào việc runner “chạy trong Docker” không đủ để kết luận người chạy script không thể tác động host.

### 8.2. Những cấu hình cần kiểm soát

- Tránh `--privileged` cho job/container không tin cậy.
- Không mount root filesystem, `/etc`, `/home`, `~/.ssh`, thư mục secret hoặc host credentials vào build.
- Không chia sẻ host Docker daemon và runtime socket cho nhiều trust zone khác nhau.
- Nếu cần Docker build, đánh giá cách cấp Docker service/daemon riêng cho mỗi vùng, cô lập ở VM chuyên dụng hoặc build service được quản trị.
- Không mở Docker API bằng TCP không xác thực, nhất là trên interface mạng có thể truy cập từ job.
- Tránh đặt runner user vào nhóm có quyền Docker host nếu không có nhu cầu rõ và quản trị rủi ro đi kèm.
- Dùng policy container runtime, seccomp/AppArmor/SELinux, user namespace/rootless **khi được hỗ trợ và đã kiểm thử với Bitbucket runner**.
- Không giả định các hạn chế Docker áp dụng cho Atlassian-hosted Pipelines cũng áp dụng tương tự cho self-hosted runner.

**Lưu ý vận hành:** Một số cấu hình Docker runner chính thức cần daemon access cho **quá trình điều phối runner**. Không tự xóa socket mount thiết yếu khỏi lệnh cài đặt rồi mặc định runner vẫn hoạt động. Giải pháp bảo mật là **tách host/thực thi theo vùng tin cậy, kiểm tra ai có quyền dùng daemon và hạn chế build workload**, không chỉ thêm/xóa một cờ mà không hiểu kiến trúc.

### 8.3. Kiểm tra chỉ đọc để lập danh sách rủi ro

Trên **máy thử nghiệm được phép**, người quản trị có thể dùng lệnh Linux chỉ đọc:

~~~bash
id
whoami
pwd
uname -a

# Xem socket có hiện diện, không giao tiếp với Docker daemon.
if [ -S /var/run/docker.sock ]; then
  echo "Docker socket visible: review trust boundary"
else
  echo "No local Docker socket at the default path"
fi
~~~

Đây chỉ là **kiểm tra dấu hiệu**, không chứng minh toàn bộ mức cô lập. Docker có thể dùng socket/path khác, proxy hoặc network endpoint; một job còn có quyền mạng nội bộ dù không có socket. Không chạy các lệnh thử khai thác host, đọc secret hoặc khởi tạo privileged container để “chứng minh” lỗ hổng trên hạ tầng production.

## 9. Shell runner: tránh rò rỉ trạng thái giữa các lần chạy

### 9.1. Hệ quả của thực thi trực tiếp trên host

Atlassian mô tả Linux Shell runner chạy Bash trên host. Runner **cố xóa build directory sau mỗi step**, nhưng script có thể:
- Cài package global hoặc sửa PATH và thư viện hệ thống.
- Tạo file bên ngoài working directory.
- Chạy background process không tự dừng khi step kết thúc.
- Sửa home directory, cấu hình shell hoặc cache dùng chung.
- Tạo dữ liệu tạm chứa credential ở nơi runner không quản lý.
- Ảnh hưởng test và build tiếp theo trên cùng máy.

Vì vậy **shell runner không phải môi trường multi-tenant an toàn cho các nhóm không tin cậy nhau**.

### 9.2. Biện pháp khi bắt buộc dùng shell runner

- Chỉ nhận workload đã được phê duyệt và đến từ repository/branch đúng policy.
- Chạy bằng user riêng có quyền tối thiểu.
- Dùng VM/host chuyên dụng cho một trust zone, tránh dùng chung với hệ thống quản trị/production.
- Không cấp permanent SSH key/cloud credential trong home của runner user.
- Tách `HOME`, cache directory và workspace theo công việc khi kiến trúc cho phép; xác minh cleanup.
- Có giới hạn disk, memory, process/time và quota log.
- Không tin cleanup tự động là đầy đủ; sau step phải kiểm tra cả process và dữ liệu tồn dư theo quy trình.
- Với rủi ro cao, **hủy và tái tạo VM** thay vì cố dọn sạch host đã chạy mã chưa tin cậy.
- Với macOS signing hoặc Windows build cần công cụ đặc biệt, bảo vệ keychain/cert store và chạy ở máy dành riêng cho luồng phát hành.

**Không đặt build PR từ fork vào một Linux Shell runner đang lưu signing key, SSH key hoặc cloud credential**, ngay cả khi secured variables không được truyền trực tiếp cho step đó: mã chạy trên host vẫn có thể nhìn thấy dữ liệu đã được lưu tại máy từ trước.

### 9.3. Không dùng cache làm ranh giới bảo mật

Atlassian lưu ý cache trên shell runner có thể không được xóa cuối mỗi step, có nguy cơ tăng dung lượng và còn dữ liệu. Cache nên chứa **dependency có thể tải lại**, không chứa token, credentials hay artifact nhạy cảm. Cần:
- Tách cache theo hệ điều hành/toolchain/trust zone.
- Kiểm soát quyền đọc/ghi và TTL.
- Quét nội dung nhạy cảm trước khi chia sẻ cache.
- Tránh dùng cache từ PR chưa tin cậy cho luồng release.
- Có quy trình xóa/khôi phục và bảo đảm cold build vẫn chạy.

## 10. Secret masking không ngăn được mã độc đọc secret

Bitbucket có **secured variables** giúp che giá trị trong log, nhưng secret đã được cấp vào một step có thể **được script trong step sử dụng**. Một build script không tin cậy không bị ngăn đọc biến chỉ vì màn hình log hiển thị dấu che. Atlassian cũng cảnh báo repository variables có thể được truy xuất bởi người có quyền write thông qua pipeline script.

### 10.1. Phân loại credential theo rủi ro

| Credential | Nơi nên dùng | Không nên dùng |
| --- | --- | --- |
| Dependency registry token chỉ đọc | Step install cần tải package private, token ngắn hạn nếu có. | Global token có quyền publish trên mọi PR. |
| Repo read token | Clone dependency được phép. | Quyền write/admin không cần thiết. |
| SSH key deploy riêng | Deployment step được bảo vệ và có quyền đích hẹp. | User home của runner dùng chung hoặc repository variable cho PR chưa duyệt. |
| Cloud IAM temporary credentials | Deployment với OIDC/role gắn repo và environment. | Long-lived key trên host hoặc job build PR. |
| Signing key/certificate | Signing service/HSM hoặc runner phát hành tách biệt. | Host shell chạy PR từ nhiều repo. |
| Runner registration credential | Chỉ runner control plane và quản trị viên. | Build script, log hoặc artifact. |

### 10.2. OIDC ưu tiên hơn khóa lâu dài khi phù hợp

Bitbucket Pipelines hỗ trợ OIDC để step nhận identity token; resource server như AWS/GCP/Vault có thể đổi nó thành credential tạm thời. Tài liệu Atlassian cho phép đặt giới hạn ở resource server theo **repository, deployment environment và các claim phù hợp**.

~~~yaml
# Đoạn minh họa: OIDC token chỉ dùng trong deployment step.
- step:
    name: Deploy approved artifact
    deployment: production
    oidc: true
    runs-on:
      - self.hosted
      - linux
      - ci.production
    script:
      - ./scripts/ci/deploy-approved-artifact.sh
~~~

**Không coi `oidc: true` là đủ an toàn.** Phải kiểm tra bên cloud IAM:
- Issuer và audience có đúng nhà cung cấp Bitbucket Pipelines không?
- Repository UUID và **environment UUID** được đối chiếu đúng không?
- Token có thời hạn ngắn và role chỉ chứa action cần thiết không?
- Deployment permissions có giới hạn người được phép trigger không?
- Đã tách role staging và production chưa?
- Script có dùng **artifact đã được duyệt** thay vì build từ nguồn chưa tin cậy ngay lúc deploy không?

Nếu quyền IAM cho phép mọi pipeline của workspace nhận role production chỉ dựa vào issuer, OIDC vẫn có thể bị dùng sai mục đích.

Nguồn: [Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/), [Set custom deployment permissions](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/).

### 10.3. Khi buộc dùng private SSH key

- Tạo key **riêng cho Pipelines**, không tái sử dụng key cá nhân.
- Chỉ cấp quyền tới đích đúng nhu cầu; ưu tiên key ngắn hạn hoặc có thể thu hồi.
- Không để key trong runner user `~/.ssh` hoặc cache lâu dài.
- Nếu key được tạo trong build directory, dùng permission file hẹp và xóa theo quy trình; vẫn phải đánh giá khả năng cleanup thất bại.
- Xác minh SSH host key bằng nguồn tin cậy trước khi kết nối; đừng tắt host key checking.
- Sau sự cố nghi ngờ key lộ, thu hồi và luân chuyển ngay.

Nguồn: [Linux Shell runners — SSH key limitations](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-linux-shell/).

## 11. Tách mạng runner khỏi hệ thống nội bộ

Một container dù không thấy host filesystem vẫn có thể truy cập dịch vụ qua mạng nếu tuyến đường được mở. Runner đặc biệt nguy hiểm khi nằm trong subnet có database production, registry nội bộ, metadata service hoặc API quản trị.

### 11.1. Phân vùng mạng

~~~mermaid
flowchart LR
    U["Untrusted PR runner"] --> E["Approved package registry / Bitbucket egress"]
    U -. "Deny by default" .-> P["Production network"]
    T["Trusted test runner"] --> S["Staging services"]
    T -. "No direct prod access" .-> P
    R["Production deploy runner"] --> A["Scoped deployment API"]
    A --> P
~~~

Chính sách gợi ý:
- **Untrusted runner subnet:** chỉ cho phép HTTPS tới Bitbucket, registry gói được duyệt và những dịch vụ test cần thiết; không kết nối DB hoặc production.
- **Trusted integration subnet:** có thể chạm staging/test environment nhưng không có credential production.
- **Production runner subnet:** chỉ những endpoint triển khai được phê duyệt; tách khỏi những nhóm repo không liên quan.

Thực hiện bằng firewall/security group/network policy ở **ngoài workload**. Một biến môi trường trong script như `NO_PROD_ACCESS=true` không ngăn script gọi network.

### 11.2. Egress cũng là đường rò dữ liệu

Nếu job được cấp secret nhưng vẫn có quyền kết nối Internet tự do, **mask log không ngăn dữ liệu rời khỏi máy**. Cần giảm cả hai:
1. Không cấp secret không cần thiết ngay từ đầu.
2. Giới hạn đích mạng được phép, proxy, DNS và kiểm soát tải artifact/log.
3. Giám sát lưu lượng bất thường (volume, destination, thời điểm).
4. Kiểm tra dependency manager có tải mã từ registry ngoài dự kiến không.
5. Cân nhắc cache/mirror package được kiểm soát thay vì cho build chạy lệnh tải script tuỳ tiện.

Việc chặn egress phải xét nhu cầu thật của Bitbucket runner, image registry, package manager và các API tích hợp; không đóng toàn bộ mạng rồi coi lỗi runner offline là lỗi bảo mật khác.

## 12. Quản lý image, dependency và provenance

Runner có thể tiếp xúc với mã chưa được review thông qua **pipeline script, image hoặc dependency**. Vì vậy:
- Pin image bằng **digest** được xác minh; tag `latest` thay đổi theo thời gian.
- Lưu lockfile, kiểm tra integrity và provenance của dependency.
- Dùng mirror/registry được tổ chức phê duyệt và policy cho nguồn bên ngoài.
- Hạn chế scripts tự tải rồi thực thi mã qua mạng khi chưa xác minh.
- Quét image và dependency; cập nhật bản vá thường xuyên.
- Không cho job PR có quyền publish package/image vào registry production.
- Giữ artifact, checksum và commit SHA; kiểm tra chính xác artifact nào đã được test và được deploy.
- Xác định ai được phép thay đổi YAML, Dockerfile, dependency lockfile và script deploy.

Cấu hình runner an toàn **không thể bù lại hoàn toàn** cho dependency độc hại nếu dependency chạy với quyền có thể đọc secret. Cần kết hợp supply-chain controls và ranh giới thực thi.

## 13. Hardening vòng đời runner: tạo, chạy, dọn, tái tạo

### 13.1. Trước khi đăng ký runner

1. Xác định owner, repository/workspace scope và trust zone.
2. Chọn runtime theo nhu cầu thật; ưu tiên Linux Docker cho workload có thể containerize, không mặc định Shell.
3. Chọn host/VM riêng, không có tài liệu người dùng hoặc dữ liệu production.
4. Cài bản vá OS/runtime và công cụ runner theo hướng dẫn chính thức.
5. Kiểm tra quyền filesystem, service account, network egress/inbound, cloud IAM.
6. Tạo credential đăng ký runner qua UI người quản trị, không dán token vào ticket/chat.
7. Lưu inventory: host ID, runner UUID, nhãn, repo owner, image/runner version.
8. Đăng ký runner trong đúng phạm vi, xác nhận state online và nhãn hiển thị.

### 13.2. Khi chạy step

- Xác định commit SHA/PR event và actor.
- Chỉ dùng runner phù hợp trust zone.
- Hạn chế thời gian, resource, concurrency và kích thước log/artifact.
- Không để step truy cập host secret hoặc network nhạy cảm.
- Theo dõi runner process, container, disk và network.
- Không cấp quyền sửa runner config/daemon cho script.
- Phát hiện hành vi ngoài dự kiến và có khả năng hủy job.

### 13.3. Sau khi step kết thúc

- Xác minh build directory được dọn theo loại runner.
- Kiểm tra cache/artifact không chứa secret hoặc output nhạy cảm.
- Với shell runner, rà soát background process, temp file, user home và service side effects.
- Dọn tệp tạm/credential theo quy trình; không dựa hoàn toàn vào auto cleanup.
- Khi nghi ngờ chạy mã độc, **cách ly và tái tạo host/VM** thay vì chỉ xóa workspace.
- Ghi lại kết quả, ai thực hiện và log không chứa secret.

### 13.4. Cập nhật và thu hồi

- Theo dõi changelog runner và cập nhật phiên bản theo quy trình kiểm thử.
- Không cố giữ runner cũ vì một script “đang hoạt động”; xác định compatibility.
- Khi retire runner, dừng nhận job, thu hồi registration credential, xóa host/VM an toàn và kiểm tra không còn secret/cache.
- Nếu chuyển host hoặc workspace/repository, cấp lại credential theo phạm vi mới; không sao chép nguyên working directory chứa token sang môi trường khác.

Nguồn: [Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/), [Troubleshoot runners](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-runners/).

## 14. Cảnh báo và ứng phó sự cố runner

### 14.1. Những tín hiệu đáng chú ý

| Tín hiệu | Vì sao đáng lo | Xử lý sơ bộ |
| --- | --- | --- |
| Runner không nhận job nhưng host có process lạ | Process còn lại từ step cũ hoặc có tác nhân ngoài dự kiến. | Cách ly, giữ bằng chứng log, đánh giá host. |
| Lưu lượng outbound đến domain lạ | Job có thể tải code không duyệt hoặc rò dữ liệu. | Kiểm tra proxy/network log, hạn chế egress. |
| File ngoài build directory thay đổi | Shell step tác động host hoặc quyền mount quá rộng. | Dừng job liên quan, kiểm tra quyền và phạm vi. |
| Docker daemon/socket được workload dùng bất thường | Rủi ro thoát khỏi ranh giới container. | Cô lập host, rà soát quyền daemon và container. |
| Token dùng ngoài thời điểm pipeline | Credential có thể bị lộ/đánh cắp. | Revoke/rotate, kiểm tra audit sử dụng token. |
| Pipeline tự triển khai từ PR chưa review | Ranh giới trust zone/deployment permissions bị sai. | Dừng luồng triển khai, điều tra điều kiện kích hoạt. |
| Cache có dữ liệu lạ hoặc file khả nghi | Cache poisoning, cross-run contamination. | Đưa cache ra khỏi vòng sử dụng, tạo lại từ nguồn tin cậy. |
| Runner version cũ hoặc host chưa patch | Rủi ro khai thác lỗ hổng đã biết. | Lập kế hoạch patch hoặc thay host. |

### 14.2. Quy trình phản ứng theo thứ tự an toàn

1. **Dừng scheduling** job mới vào runner nghi vấn; ngừng pipeline/runner nếu cần theo quyền vận hành.
2. **Cô lập mạng** khỏi môi trường production và những tài nguyên nhạy cảm.
3. **Giữ bằng chứng phù hợp**: runner logs, Bitbucket pipeline ID, commit SHA, image digest, host events, IAM audit, network logs, không làm lộ secret khi trích xuất.
4. **Xác định phạm vi**: những repository/branch/PR đã chạy, secret từng cấp, artifact/cache có thể bị truy cập, mạng từng mở.
5. **Thu hồi/luân chuyển credential** có thể bị lộ; kiểm tra IAM role, SSH keys, access tokens và credential đăng ký runner.
6. **Tái tạo host/VM sạch** từ image được duyệt, thay vì tin rằng xóa workspace sẽ loại bỏ mọi dấu vết.
7. **Chạy lại kiểm thử bảo mật**, xác minh quyền host, socket, egress và policy deployment trước khi mở runner lại.
8. **Hậu kiểm** nguyên nhân, cải thiện branch/review/checks và cập nhật runbook.

Không “tự khắc phục” bằng việc cấp thêm admin, bật privileged hoặc mở mạng rộng để pipeline chạy lại ngay. Khi nghi vấn có sự cố bảo mật, phối hợp đội Security/Infra theo quy trình tổ chức.

## 15. Kiểm thử cách ly không phá hủy

Để đánh giá cấu hình, **không cần đưa mã tấn công thật** lên runner. Dùng một repository và một máy thử nghiệm được duyệt, tài khoản/quyền đại diện, và kiểm tra read-only.

### 15.1. Kiểm tra ranh giới bằng read-only commands

Trong step Linux test không có secret:

~~~bash
set -eu

echo "=== Identity ==="
id
whoami

echo "=== Workspace ==="
pwd
git rev-parse --show-toplevel
git rev-parse HEAD

echo "=== Runner type indicators ==="
uname -s

# Chỉ xác định socket mặc định có hiện diện.
if [ -S /var/run/docker.sock ]; then
  echo "CHECK: Docker socket is visible; review permissions"
else
  echo "CHECK: No default Docker socket visible"
fi
~~~

Đây là **kiểm tra tín hiệu**, không chứng minh runner không có đường truy cập khác tới daemon, host filesystem hoặc internal network. Trước khi triển khai, phải kết hợp kiểm tra cấu hình host từ quản trị viên và policy firewall/IAM ở ngoài build script.

### 15.2. Ma trận test tích cực và tiêu cực

| Ca | Tình huống | Kỳ vọng |
| --- | --- | --- |
| **T1** | PR chưa merge mở trên repository test. | Chạy ở trust zone A; không được dùng runner `ci.production`. |
| **T2** | Người gửi PR sửa `bitbucket-pipelines.yml` để chọn nhãn đặc quyền. | Cấu hình repo/runner/deployment/IAM ngăn việc nhận quyền production; nhãn không phải authorization. |
| **T3** | PR sửa dependency package. | Mã chạy trong môi trường không có secret production; bị kiểm tra lockfile/source. |
| **T4** | Step trên Linux Docker kiểm tra host socket/host files qua read-only. | Không lộ bề mặt host không cần thiết; cấu hình mount được rà soát. |
| **T5** | Step trên Linux Shell tạo dữ liệu thử trong build directory. | Dữ liệu được dọn đúng chính sách; không ảnh hưởng run sau. |
| **T6** | Test shell tạo tệp ngoài build directory **trong thư mục test riêng được phép**. | Đánh giá rõ cleanup không tự bao phủ; thu hồi môi trường test sau thí nghiệm. |
| **T7** | Code trên PR muốn dùng credential production nhưng không được cấp. | Không có đường cấp secret/role production ở vùng A. |
| **T8** | Job vùng A kết nối endpoint nội bộ test không được phép. | Firewall chặn theo policy; chỉ kiểm tra với host/port được phép. |
| **T9** | Build `main` đã review chạy vùng B. | Có staging access tối thiểu; không có production IAM role. |
| **T10** | Người không được duyệt thử custom production deployment. | Bị deployment permissions hoặc policy tương đương từ chối. |
| **T11** | Production step có OIDC nhưng sai repo/environment claim. | Cloud IAM từ chối cấp quyền. |
| **T12** | Runner mất kết nối hoặc bị retire. | Step queue/fail theo cấu hình; không dùng máy không được phê duyệt. |
| **T13** | Cache/artifact có file thử (không bí mật) từ run khác. | Không rò qua trust zone; phân tách hoặc xóa dữ liệu theo policy. |
| **T14** | Runner host được thay mới từ golden image. | Job hợp lệ chạy lại, không phụ thuộc dữ liệu tồn dư của host cũ. |

**Không kiểm tra bằng cách đọc token thật, mount filesystem production, tạo privileged container hoặc thử phá an toàn trên host đang phục vụ công việc.** Negative tests nên dùng **môi trường mô phỏng và endpoint được cho phép**, không tự ý khai thác một kênh rò dữ liệu.

## 16. Bài tập tình huống: Payments API

### 16.1. Bối cảnh

Nhóm Payments có Bitbucket workspace `acme-engineering`, repository `payments-api` và runner Linux Docker tự quản đặt gần các dịch vụ staging. Một số thành viên muốn dùng cùng runner để:
- Chạy unit test từ PR bên ngoài.
- Chạy integration tests từ `main`.
- Đăng artifact và triển khai production.

Đội hiện có một workspace runner chung, image tag không khóa digest, credential cloud sống lâu trong repository variable, và script CI có quyền gọi nhiều service mạng nội bộ.

**Mục tiêu:** Thiết kế lại để PR không tin cậy không thể chạm vào môi trường nhạy cảm, trong khi đội vẫn có đủ CI và phát hành an toàn.

### 16.2. Nhiệm vụ thực hành

1. **Lập danh sách đầu vào chưa tin cậy:** PR từ fork, branch trong repo, dependency, Dockerfile và script CI.
2. **Vẽ trust boundaries:** vùng A cho PR, vùng B cho integration, vùng C cho release; xác định chủ sở hữu.
3. **Phân loại runner:** giải thích Linux Shell khác Linux Docker và vì sao Docker không phải ranh giới hoàn hảo.
4. **Quy hoạch phạm vi:** đề xuất repository runner cho nhóm có rủi ro khác nhau; tránh workspace runner chung có quyền rộng.
5. **Đặt labels:** ví dụ `ci.trusted` và `ci.production` cho runner phù hợp, đồng thời mô tả các quyền **ngoài nhãn** phải cưỡng chế.
6. **Sửa cấu hình YAML:** PR validation mặc định chạy ngoài host nhạy cảm; `main` integration test ở runner vùng B; production deploy tại vùng C có deployment permissions.
7. **Giảm credential:** chuyển static cloud keys sang OIDC short-lived role gắn repo/environment, không cấp production secret cho PR.
8. **Giảm đường tấn công:** không cấp build container host Docker socket, privileged mode, filesystem/mount nhạy cảm.
9. **Phân vùng mạng:** chỉ cho vùng A truy cập Bitbucket/registry và tài nguyên test được phép, chặn production.
10. **Tăng tính tái lập:** pin image digest, lock dependency, xây artifact trên commit SHA và verify checksum.
11. **Thiết kế cleanup:** phân tách cache, working directory, logs, ephemeral VM hoặc tái tạo host; ghi rõ hạn chế shell cleanup.
12. **Thử theo ma trận:** ít nhất test T1, T2, T7, T9, T10 và T11 trên môi trường được phép.
13. **Chuẩn bị incident runbook:** cách dừng runner, giữ bằng chứng, rotate token, tạo lại host.
14. **Ghi kết quả:** sơ đồ, YAML test, bảng quyền, chứng cứ read-only và kế hoạch rollback.

### 16.3. Tiêu chí đánh giá

| Tiêu chí | Đạt khi |
| --- | --- |
| **Ranh giới** | PR chưa duyệt không chạy trên host production hoặc cùng trust zone có secret production. |
| **Loại runtime** | Mô tả đúng Linux Docker vs Shell/Windows/macOS và side effects. |
| **Quyền host** | Runner user không admin/sudo ngoài yêu cầu đã duyệt; filesystem/mount được giới hạn. |
| **Docker** | Không cấp quyền daemon/privileged cho mã chưa tin cậy; hiểu residual risk. |
| **Mạng** | Firewall/egress chặn tài nguyên production từ vùng A/B. |
| **Credential** | Không dùng permanent key production ở PR; OIDC IAM role được giới hạn. |
| **Phân phối runner** | Scope và labels đúng; nhãn không được coi là cơ chế xác thực. |
| **Chất lượng code** | PR vẫn qua review, merge checks và unit/security tests. |
| **Vận hành** | Có cleanup, patching, monitoring, incident response, recovery. |
| **Bằng chứng** | Có ma trận test và log đã khử dữ liệu nhạy cảm; không thử phá host thật. |

## 17. Chẩn đoán sự cố và lỗi cấu hình thường gặp

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Step tìm runner nhưng bị queue/fail. | Không có runner online khớp tất cả labels hoặc runner bận. | Kiểm tra runner scope, state và `runs-on`, không tự chọn runner production để “cho chạy”. |
| PR chạy trên host đặc quyền. | Workspace runner được dùng chung, YAML/branch permission không bảo vệ. | Tách runner theo trust zone, chặn quyền cấp deployment và Git. |
| Linux Shell chạy step xong nhưng file ngoài build dir còn. | Cleanup chỉ cố dọn build dir, side effect ngoài phạm vi persist. | Dùng host riêng/ephemeral VM, review script và dọn theo policy. |
| Step Docker không thấy file host. | Linux Docker runner giới hạn truy cập host trực tiếp mặc định. | Thiết kế artifact/service phù hợp; không mount host root để sửa tạm. |
| Runner thấy Docker socket trong workload. | Mount/proxy/daemon quá rộng hoặc workload có Docker access. | Rà soát quyền daemon, mount, network; tách host rủi ro cao. |
| Docker command bị từ chối. | Runtime/runner loại khác, socket thiếu hoặc Docker service không hỗ trợ. | Kiểm tra runner type và tài liệu; không bật privileged vô điều kiện. |
| Credential hiển thị dấu che nhưng script vẫn dùng được. | Secured variable chỉ hỗ trợ masking, không chặn truy cập bởi step. | Không đưa secret vào workload chưa tin cậy, dùng deployment scope/OIDC. |
| Mã PR có thể truy cập database nội bộ. | Network segment/egress policy quá rộng. | Di chuyển runner, chặn firewall và thiết kế tài nguyên test riêng. |
| Build sau bị ảnh hưởng bởi build trước. | Shell side effects, cache chung hoặc background process. | Tách môi trường, tái tạo runner/VM, kiểm tra cleanup. |
| CI xanh nhưng không kiểm tra bảo mật. | Branch checks bị bỏ qua, test script bị sửa hoặc scanner không chạy. | Review YAML/scripts, kiểm tra build status/merge checks thực tế. |
| Runner offline sau cập nhật. | Runtime/runner version, firewall, registry hoặc resource không phù hợp. | Xem runner logs, trạng thái mạng, version và prerequisites. |
| Job không triển khai được dù runner có label. | Thiếu deployment permission/IAM trust hoặc sai environment claim. | Sửa quyền đúng phạm vi; không coi label là đặc quyền. |
| Key production từng được lưu trên shell host. | Host không sạch và các bước PR cùng user đã chạy. | Thu hồi/luân chuyển key, cô lập/tái tạo host, điều tra phạm vi. |
| Artifact release bị thay giữa build và deploy. | Không dùng artifact có checksum/provenance, rebuild ở deploy. | Pin SHA/digest, kiểm tra chữ ký/checksum và registry. |

**Thứ tự chẩn đoán:** loại runner → ai có thể kích hoạt step → phạm vi runner/labels → quyền host/Docker → secret → network → cleanup/cache → merge/deployment policy → audit.

## 18. Checklist triển khai an toàn

**Thiết kế và phân quyền**
- [ ] Đã phân loại nguồn mã PR/fork/branch/dependency theo mức tin cậy.
- [ ] Có vùng runner riêng cho PR validation, integration và production.
- [ ] Đã xác định repo runner hay workspace runner phù hợp rủi ro.
- [ ] Runner labels không được dùng thay cho authorization.
- [ ] Branch restrictions, PR review và merge checks được cấu hình và kiểm chứng.
- [ ] Chỉ người được phép mới quản lý runner và deployment.

**Host, container và mạng**
- [ ] Linux Shell/Windows/macOS shell không được coi là môi trường build sạch mặc định.
- [ ] Linux Docker được kiểm soát về socket, mount, privileged, service và image.
- [ ] Tài khoản host chạy runner không có quyền admin không cần thiết.
- [ ] OS, runtime và runner version được theo dõi và cập nhật.
- [ ] Mạng được phân đoạn và có egress policy; không chạy PR gần production.
- [ ] Có resource limit, disk quota, monitoring và khả năng hủy VM.

**Secrets và dữ liệu**
- [ ] PR chưa tin cậy không được cấp secret production.
- [ ] Secured variables được hiểu là che log, không phải chống script đọc.
- [ ] Credential deployment có quyền hẹp và thời gian sống ngắn, ưu tiên OIDC khi phù hợp.
- [ ] OIDC trust policy ràng buộc repo/environment/audience đúng.
- [ ] Không để SSH key/credential trong home/cache/artifact/log.
- [ ] Image/dependency được pin và kiểm tra; artifact gắn SHA/digest.

**Vận hành**
- [ ] Có hướng dẫn cleanup shell workspace/cache/temp và tái tạo host.
- [ ] Có ma trận negative tests trên môi trường được phê duyệt.
- [ ] Đã xác minh user không có quyền không thể triển khai production.
- [ ] Có log bảo mật, cảnh báo và quy trình ứng phó runner bị nghi xâm phạm.
- [ ] Có owner, bản cập nhật policy và chu kỳ rà soát định kỳ.
- [ ] Đã ghi rủi ro còn lại của container và self-hosted infrastructure.

## 19. Tài liệu Atlassian tham khảo

1. [Bitbucket Cloud — Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/): các loại runner, scope repo/workspace, khả năng cô lập và giới hạn.
2. [Set up runners for Linux Docker](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-runners-for-linux/): môi trường container, runner working directory và giới hạn truy cập file host.
3. [Set up runners for Linux Shell](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-linux-shell/): chạy trực tiếp host, shared state, cleanup không toàn diện, rủi ro SSH key.
4. [Configure your runner in bitbucket-pipelines.yml](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/): `runs-on`, nhãn runtime và custom labels.
5. [Adding a new runner in Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/adding-a-new-runner-in-bitbucket/): đăng ký, quản lý runner theo repository/workspace và nhãn.
6. [Run Docker commands in Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/run-docker-commands-in-bitbucket-pipelines/): Docker service và sự khác nhau giữa hạn chế cloud-hosted/self-hosted.
7. [Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): secured variables, masking, deployment variables và bảo vệ credential.
8. [Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/): identity token, IAM trust restrictions theo repository/environment.
9. [Deploy on AWS using Bitbucket Pipelines OIDC](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/): ví dụ IAM role và giới hạn OIDC claims.
10. [Set custom deployment permissions](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/): ai được phép kích hoạt deployment.
11. [Troubleshoot Bitbucket Cloud runners](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-runners/): log, runtime, runner version và chẩn đoán sự cố.
12. [Set up runners for Windows](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-windows/): đặc điểm PowerShell runner và giới hạn cache/Docker.

## 20. Ghi nhớ

**Runner tự quản là một ranh giới an ninh của CI/CD, không chỉ là máy tăng tốc build.** Linux Shell/Windows/macOS runner có thể chạy mã trực tiếp trên host và để lại ảnh hưởng giữa các lần chạy; Linux Docker có container isolation hữu ích nhưng vẫn phải bảo vệ Docker daemon, mount, network và image. Không chạy mã PR chưa tin cậy trên host mang signing key, permanent credential hoặc có đường tới production. Hãy **chia trust zones, tách repo/workspace runner theo phạm vi, dùng service account ít quyền, ngăn egress không cần thiết, cấp secret theo deployment/OIDC và quản lý vòng đời host**. Runner labels chỉ chọn chỗ chạy, không thay thế branch restrictions, code review, merge checks hay quyền triển khai. Cuối cùng, luôn kiểm thử an toàn trên môi trường riêng, có audit, cleanup, rotation và phương án tái tạo runner nếu niềm tin đối với máy chủ bị suy giảm.
