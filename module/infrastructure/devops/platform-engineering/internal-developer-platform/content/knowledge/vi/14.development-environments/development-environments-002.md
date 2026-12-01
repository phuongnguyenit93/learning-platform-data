# Cung cấp lựa chọn phát triển cục bộ hoặc workspace từ xa

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **phát triển cục bộ (local development)**, **phát triển trong container tại máy cá nhân** và **remote/cloud development workspace**; nhận biết ưu điểm, giới hạn và yêu cầu vận hành của từng mô hình.
2. Chọn mô hình phát triển phù hợp theo **loại dự án, cấu hình thiết bị, độ trễ, khả năng offline, dữ liệu nhạy cảm, yêu cầu mạng và ngân sách** thay vì áp một lựa chọn cho mọi developer.
3. Thiết kế hành trình self-service để **tạo, kết nối, tạm dừng, tiếp tục, tái tạo và xóa** workspace, có quota, vòng đời và khả năng xử lý lỗi.
4. Xác định những thành phần cần chuẩn hóa giữa local và remote: toolchain, repository, lockfile, cấu hình môi trường, secrets, các dịch vụ phụ trợ, policy và kết quả kiểm thử.
5. Thiết lập guardrail về **xác thực, phân quyền, cô lập tenant, mạng, dữ liệu, supply chain và workspace lifecycle** trong Internal Developer Platform (IDP).
6. Đề xuất chỉ số phản ánh trải nghiệm thực tế như **time-to-first-productive-task, bootstrap success, connect latency, reliability, mức sử dụng và chi phí**.

## 1. Bài toán: developer cần một nơi làm việc phù hợp, không chỉ một máy ảo

Một thành viên mới vào nhóm Commerce cần sửa dịch vụ **checkout-api**. Họ có laptop đủ mạnh để chạy API và PostgreSQL tại chỗ, nhưng mạng nội bộ chỉ cho phép truy cập một registry sau khi đăng nhập SSO. Một đồng nghiệp khác dùng máy cấu hình yếu; việc chạy đồng thời frontend, worker, database và test suite khiến máy quá tải. Một kỹ sư làm việc trong môi trường dữ liệu hạn chế có thể không được phép tải dữ liệu nhạy cảm về máy cá nhân. Trong khi đó, một người thường đi công tác cần chạy test ngay cả khi kết nối Internet không ổn định.

Không có một lựa chọn môi trường phù hợp với tất cả:

- **Local native:** cài và chạy toolchain trên máy người dùng.
- **Local container:** chạy công cụ và các dịch vụ phát triển trong container trên máy, với editor hoặc CLI kết nối vào.
- **Remote workspace:** cấp môi trường phát triển trên hạ tầng của tổ chức hoặc nhà cung cấp, developer kết nối qua browser/IDE/SSH theo chính sách.

Mục tiêu của nền tảng là cung cấp **một trải nghiệm có thể lựa chọn nhưng vẫn tuân thủ chuẩn kỹ thuật và bảo mật**. Trong mô-đun **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform được xây như một **sản phẩm nội bộ**, nơi developer có thể tạo dịch vụ, cấp tài nguyên và triển khai qua golden path; service catalog, template, self-service API, guardrail, vận hành nền tảng và đo Developer Experience là những thành phần gắn với nhau. Lựa chọn môi trường phát triển là một quyết định sản phẩm có ảnh hưởng trực tiếp tới tốc độ và chất lượng làm việc.

**Nguyên tắc:** chuẩn hóa **điều kiện đầu vào và kết quả mong đợi**, không bắt buộc mọi người phát triển bằng cùng một công cụ giao diện hay dùng cùng một máy chủ. Một local environment tốt và một remote workspace tốt phải cùng giúp developer **clone/mở source, chạy test, debug, gửi pull request và truy cập dịch vụ phụ trợ** theo quyền của mình.

## 2. Những khái niệm phải phân biệt trước khi thiết kế

| Khái niệm | Bản chất | Ví dụ | Không nên đánh đồng |
|---|---|---|---|
| **Development environment** | Tập toolchain, cấu hình, dependency và dịch vụ để sửa/test code | JDK, Gradle, PostgreSQL test | Một VM hoặc container riêng lẻ |
| **Workspace** | Phiên làm việc có mã nguồn, quyền truy cập và trạng thái | Checkout workspace cho branch feature-X | Repository hoặc service production |
| **Workspace image** | Hệ công cụ được đóng gói, có version | Image có Node, Java và CLI | Artifact ứng dụng production |
| **Workspace instance** | Tài nguyên cấp cho một phiên làm việc | Pod, container, VM có CPU/RAM/disk | Component trong service catalog |
| **Persistent state** | Dữ liệu cần giữ sau restart/recreate | Checkout source chưa push, cache có policy | Mọi dữ liệu trong container |
| **Ephemeral state** | Trạng thái có thể tạo lại | Container process, test DB không chứa dữ liệu thật | Bản sao lưu dự án |
| **Preview environment** | Môi trường chạy ứng dụng để review/test | PR preview URL | IDE/workspace để viết code |
| **Development sandbox** | Tài nguyên phụ trợ được cấp có hạn | Database dev, queue test, cloud account sandbox | Production hoặc quyền truy cập production |

Một remote workspace **không mặc nhiên là preview environment**. Workspace là nơi developer sửa và build mã; preview environment là nơi ứng dụng được triển khai để người khác xem hoặc kiểm thử. Hai loại có thể nối với nhau nhưng cần vòng đời, quyền, quota và cleanup riêng.

### 2.1. Control plane và data plane

Khi xây dịch vụ remote workspace, hữu ích nếu tách:

- **Control plane:** API và workflow nhận yêu cầu, xác thực, chọn profile, áp quota/policy, cấp phát và thu hồi workspace; quản lý state machine và audit.
- **Workspace data plane:** VM/Pod/container thực thi editor server, compiler, test và các process của developer.
- **Data services:** kho source, registry, object storage, persistent volumes, secret broker, database hoặc queue phục vụ phát triển.
- **Connectivity plane:** đường truy cập IDE/browser/SSH qua gateway với SSO, authorization và cơ chế bảo vệ phiên.

Không phải mỗi lớp phải là một hệ thống riêng. Tuy nhiên, tách trách nhiệm giúp tránh cấp quyền quản trị cluster cho chính workspace vốn chạy code chưa đáng tin của nhiều repository và người dùng.

## 3. Chọn local hay remote dựa trên điều kiện thực tế

### 3.1. Bảng quyết định

| Tiêu chí | Local native | Local container | Remote workspace |
|---|---|---|---|
| **Khả năng làm offline** | Tốt nếu đã có dependency cache | Có thể nếu image/deps có sẵn | Thường cần kết nối ổn định |
| **Yêu cầu cấu hình máy** | Tùy toolchain và services | Cần RAM/CPU cho container engine | Có thể dùng máy cấu hình yếu hơn |
| **Tốc độ chỉnh sửa/độ trễ** | Trực tiếp trên máy | Gần máy; có thể chậm do volume/file watcher | Phụ thuộc latency, IDE protocol và vị trí region |
| **Đồng nhất toolchain** | Cần version manager và scripts | Image giúp kiểm soát tốt hơn | Image/profile tập trung, dễ quản trị |
| **Dữ liệu nhạy cảm** | Phải quản lý endpoint và lưu trữ local | Vẫn lưu trên máy người dùng | Có thể đặt dữ liệu trong vùng kiểm soát; phải quản lý egress/clipboard/download |
| **Chi phí trực tiếp cho nền tảng** | Chủ yếu hỗ trợ dev/endpoint | Image registry/cache và hỗ trợ | Compute, disk, network, gateway, observability |
| **Hỗ trợ đa hệ điều hành** | Nhiều khác biệt | Giảm khác biệt nhưng vẫn có ARM, filesystem, WSL | Runtime tập trung; client/IDE cần tương thích |
| **GPU hoặc tải lớn** | Phụ thuộc laptop | Phụ thuộc GPU/container host | Có thể cấp profile máy mạnh theo nhu cầu |
| **Cô lập dự án** | Process/virtualenv | Container/network/volume | VM/Pod/namespace và policy cô lập |
| **Chi phí khi không sử dụng** | Điện và tài nguyên máy | Ít nếu đã dừng container | Có thể phát sinh nếu workspace/storage chưa suspend/delete |
| **Độ phụ thuộc dịch vụ trung tâm** | Thấp sau bootstrap | Phụ thuộc registry khi pull/rebuild | Cao hơn: gateway, scheduler, storage, identity |

**Remote không mặc nhiên an toàn hơn local.** Một remote workspace cấu hình quyền quá rộng, cho phép mount cloud credentials dài hạn hoặc mở cổng công khai không kiểm soát có thể rủi ro hơn môi trường local được quản lý tốt. Tương tự, local không tự thiếu kiểm soát nếu laptop dùng encryption, endpoint management, short-lived credentials và policy dữ liệu phù hợp.

### 3.2. Bốn tình huống cụ thể

**Tình huống A — Frontend và API nhẹ:** một frontend TypeScript kết nối API mock hoặc sandbox nhỏ có thể phát triển local native hoặc local container hiệu quả. Remote chỉ hữu ích nếu onboarding, chính sách hoặc thiết bị yêu cầu.

**Tình huống B — Monorepo lớn:** build nặng, nhiều service phụ trợ, cần RAM lớn hoặc cache chia sẻ. Remote workspace với resource profile rõ ràng có thể giảm rào cản máy cá nhân, nhưng phải đo thời gian kéo source, warm cache và latency editor.

**Tình huống C — Dữ liệu hạn chế di chuyển:** tổ chức chỉ cho sử dụng dataset trong vùng mạng cụ thể. Remote workspace đặt trong vùng được cho phép có thể đáp ứng, miễn là egress, download, clipboard, logging và quyền dataset được kiểm soát. Workspace không được coi là ngoại lệ tự động với chính sách bảo mật dữ liệu.

**Tình huống D — Làm việc khi di chuyển/offline:** người dùng cần chỉnh sửa, chạy unit tests hoặc kiểm tra tài liệu mà không có kết nối liên tục. Local workflow với dependency cache và dữ liệu tổng hợp sẽ phù hợp hơn remote-only, dù vẫn phải đồng bộ source và secrets khi có mạng.

### 3.3. Quyết định theo năng lực, không theo cấp bậc nhân sự

Thay vì gán “senior dùng local, junior dùng remote”, portal nên nêu **điều kiện và hệ quả**: dự án cần bao nhiêu CPU/RAM, có bắt buộc ở trong vùng dữ liệu hạn chế không, có test suite dài không, người dùng có cần offline không và tổ chức cung cấp những profile nào.

Với cùng một repo, có thể hỗ trợ cả hai mode nếu chúng dùng chung toolchain contract và test acceptance criteria. Nếu remote-only vì yêu cầu dữ liệu, phải giải thích rõ vì sao local bị hạn chế và cung cấp trải nghiệm thay thế có thể thực sự sử dụng được.

## 4. Đường phát triển cục bộ: tối giản nhưng tái tạo được

Một **golden path local** nên cho developer bắt đầu mà không phải tự đoán phiên bản, cổng, database hoặc quyền.

### 4.1. Bộ hợp đồng tối thiểu

1. **Toolchain:** runtime, build tool, package manager, version policy và đường cài/kiểm tra.
2. **Dependency:** manifest và lockfile hoặc cơ chế khóa tương ứng, registry được hỗ trợ, binary checksum.
3. **Scripts:** setup/doctor/run/test/build/reset với ngữ nghĩa nhất quán.
4. **Local services:** PostgreSQL, Redis, Kafka, mock server hoặc test container khi cần.
5. **Configuration:** biến môi trường, giá trị mẫu không nhạy cảm, schema validation.
6. **Identity:** SSO, dev-only credential và tài liệu cách cấp quyền nếu phải truy cập dịch vụ nội bộ.
7. **Host support:** Linux/macOS/Windows-WSL, x86_64/ARM64 được xác định là supported, best effort hay unsupported.
8. **Acceptance test:** điều kiện rõ để xác nhận môi trường hoạt động: unit test, một endpoint test, fixture hoặc integration smoke test.

**Điểm cần tách:** local native có thể cần cài compiler/SDK trên máy, còn local container chạy công cụ trong image. Dù mô hình nào, source và dependency phải có cách tái tạo, không dựa vào các thư viện global bí ẩn trên máy một người.

### 4.2. Ví dụ mô tả môi trường bằng Dev Containers

Một repository TypeScript API có thể cung cấp file `.devcontainer/devcontainer.json`:

~~~json
{
  "name": "checkout-api-local",
  "image": "mcr.microsoft.com/devcontainers/typescript-node:1-22-bookworm",
  "postCreateCommand": "corepack enable && pnpm install --frozen-lockfile",
  "forwardPorts": [3000],
  "customizations": {
    "vscode": {
      "extensions": [
        "dbaeumer.vscode-eslint"
      ]
    }
  }
}
~~~

Đây là **ví dụ cấu hình** để học cách dùng image, lệnh khởi tạo và IDE extension. Trước khi dùng thật, phải xác nhận image còn tồn tại, package manager/runtime khớp `package.json` và lockfile, đường dẫn workspace đúng, quyền và chính sách registry. Một tag có thể được cập nhật; môi trường quản lý chặt có thể dùng digest được duyệt và quy trình nâng cấp riêng.

**Không nên** đưa token production vào `postCreateCommand` hoặc coi việc cài dependency tự động là an toàn nếu chưa review nguồn package và script cài đặt.

### 4.3. Dịch vụ phụ trợ tại máy developer

Nếu API cần PostgreSQL để chạy integration tests, một file Compose local có thể được sử dụng:

~~~yaml
services:
  postgres:
    image: postgres:16.6
    environment:
      POSTGRES_DB: app_local
      POSTGRES_USER: app_local
      POSTGRES_PASSWORD: local-example-only
    ports:
      - "127.0.0.1:55432:5432"
    volumes:
      - postgres_dev:/var/lib/postgresql/data

volumes:
  postgres_dev:
~~~

Số phiên bản và mật khẩu chỉ để minh họa **môi trường phát triển cá nhân**, không dùng cho production hoặc dịch vụ chung. Hãy kiểm tra image, kiểm soát nguồn và lưu ý `docker compose down` thường không xóa named volume nếu không có cờ riêng. Lệnh reset dữ liệu phải yêu cầu xác nhận phạm vi; không mặc định xóa volume chứa dữ liệu developer.

Nếu developer chạy ứng dụng trong Dev Container khác, `localhost` và port mapping phải được giải thích theo topology mạng thực tế. Đừng giả định địa chỉ host, service name hoặc network giống nhau trong mọi kiểu chạy.

### 4.4. Toolchain và các giá trị cấu hình nhất quán

Một dự án có thể hỗ trợ developer dùng editor khác nhau, nhưng phải tránh:

- Runtime Node trên host là một major version, trong container là major khác, CI là major thứ ba.
- Local cài package bằng npm trong khi CI kiểm tra pnpm lockfile.
- Local trỏ database shared, CI dùng schema khác, còn tài liệu không nói rõ khác biệt.
- Extension editor âm thầm tạo format khác với formatter trong CI.

Có thể chọn một nguồn version chính và tạo kiểm tra consistency ở CI nếu giá trị phải được copy qua nhiều file. “Single source of truth” phải là **quy tắc vận hành được kiểm chứng**, không chỉ là khẩu hiệu.

## 5. Workspace từ xa: nơi chạy code nhưng vẫn phải là một sản phẩm self-service

Remote workspace có thể triển khai bằng **VM chuyên biệt, container/Pod trên Kubernetes, hoặc một dịch vụ phát triển từ xa được quản lý**. Mọi lựa chọn đều cần một **control plane** để cấp phát và vận hành vòng đời, thay vì tạo máy rồi gửi thông tin kết nối thủ công.

### 5.1. Kiến trúc mẫu

~~~mermaid
flowchart LR
    Dev["Developer / IDE / Browser"] --> GW["Access Gateway + SSO"]
    Portal["IDP Portal / Self-service API"] --> CP["Workspace Control Plane"]
    CP --> Policy["Policy + Quota + Image registry"]
    CP --> Sched["Scheduler / Provisioner"]
    Sched --> W1["Workspace instance A"]
    Sched --> W2["Workspace instance B"]
    GW --> W1
    GW --> W2
    W1 --> SCM["Git / Artifact registry"]
    W1 --> ST["Volume / Backup policy"]
    W1 --> Sandbox["Dev DB / Mock / Sandbox services"]
    W2 --> SCM
    CP --> Obs["Audit / Usage / Reliability telemetry"]
~~~

Một hệ thống thật có thể tách hoặc hợp nhất các khối khác nhau. Sơ đồ **không hàm ý** mọi workspace được phép kết nối trực tiếp mọi registry, dataset hoặc sandbox; mỗi kết nối phải theo identity, network và policy phù hợp.

### 5.2. Những lớp cần được thiết kế

| Lớp | Quyết định quan trọng |
|---|---|
| **Workspace API** | Ai tạo được workspace, từ profile/repo nào, quota, TTL và idempotency |
| **Scheduling** | Region, node pool, architecture, resource request/limit, capacity |
| **Image/profile** | Toolchain, editor server, image provenance, patch cadence |
| **Storage** | Persistent home/workspace volume, encryption, retention, backup, quota |
| **Identity** | SSO, short-lived session, per-user/workspace identity, token revocation |
| **Network** | Gateway, HTTPS/SSH, DNS, egress, private service access, port forwarding |
| **Security isolation** | Quyền process, filesystem, container/VM boundary, tenant separation |
| **Observability** | Workspace state, startup errors, resource usage, connection latency |
| **Operations** | Suspend/resume, resize, restart, rebuild, delete, incident handling |

### 5.3. VM, Pod hay managed workspace?

**VM-per-workspace** có ranh giới hệ điều hành/hạt nhân rõ hơn theo mô hình VM và có thể phù hợp các yêu cầu cô lập mạnh; chi phí khởi động, image, patching và tài nguyên nhàn rỗi có thể cao hơn. **Container/Pod-per-workspace** thường cấp nhanh và dùng tài nguyên hiệu quả khi được quản lý tốt, nhưng cần thiết kế runtime security, filesystem, network policy, admission và ranh giới tenant kỹ lưỡng. **Managed workspace service** có thể giảm công vận hành control plane, đổi lại phụ thuộc nhà cung cấp, khả năng xuất dữ liệu, địa lý lưu trữ, chính sách và chi phí.

Không có công nghệ nào tự bảo đảm compliance. Tiêu chí lựa chọn nên xuất phát từ threat model và điều kiện dữ liệu của tổ chức, không chỉ từ thời gian tạo workspace trong demo.

## 6. Vòng đời workspace: tạo nhanh, dừng đúng và xóa an toàn

Một workspace được quản lý cần state machine rõ, vì hoạt động cấp tài nguyên thường **bất đồng bộ**. Ví dụ:

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Validating
    Validating --> Rejected: Thiếu quyền/quota/policy
    Validating --> Provisioning: Đủ điều kiện
    Provisioning --> Starting
    Starting --> Ready: Smoke checks + gateway
    Starting --> Failed: Lỗi image/bootstrap/network
    Failed --> Provisioning: Retry có kiểm soát
    Ready --> Idle: Không có hoạt động theo policy
    Idle --> Suspended: Autosuspend
    Suspended --> Resuming: Developer mở lại
    Resuming --> Ready: Restore + checks
    Ready --> Rebuilding: Thay image/profile
    Rebuilding --> Ready: Verify environment
    Ready --> Deleting: Yêu cầu xóa
    Suspended --> Deleting: TTL/owner request
    Deleting --> Deleted: Cleanup verified
    Deleted --> [*]
    Rejected --> [*]
~~~

Trạng thái và chuyển tiếp **chỉ là mô hình đề xuất cho IDP**, không phải API mặc định của một nhà cung cấp. Trong thực tế cần có trạng thái bổ sung như `WAITING_FOR_CAPACITY`, `AUTH_EXPIRED`, `DEGRADED`, `MANUAL_REVIEW` và `DELETE_FAILED` tùy kiến trúc. Không được báo `READY` ngay khi scheduler tạo Pod nếu editor, source, quyền và health check chưa dùng được.

### 6.1. Điều kiện chấp nhận của từng hành động

| Hành động | Điều kiện thành công | Lỗi cần phân biệt |
|---|---|---|
| **Create** | Workspace có ID, được provision và bootstrap đủ để kết nối | Sai image, hết quota, hết capacity, registry timeout |
| **Connect** | Người dùng được xác thực có thể mở editor/terminal được phép | SSO, gateway, DNS, session hoặc mạng |
| **Suspend** | Process dừng đúng, dữ liệu cần giữ đã được xử lý | Không flush được state, job đang chạy, chính sách session |
| **Resume** | Workspace có editor và toolchain dùng được, trạng thái quan trọng được giữ | Volume mount, image mismatch, secret hết hạn |
| **Rebuild** | Profile mới khởi tạo được, code/state theo policy vẫn an toàn | Build image fail, dependency incompatibility |
| **Resize** | Resource allocation thay đổi và được ghi nhận | Không đủ capacity, vượt quota, cần restart |
| **Delete** | Tài nguyên compute/network/credential được thu hồi và dữ liệu theo retention đã xử lý | Cleanup từng phần, pending volume/backup/legal hold |

### 6.2. Autosuspend và TTL phải rõ với developer

Một lựa chọn thường thấy là **tự suspend sau khoảng không hoạt động** và **xóa workspace sau thời gian không sử dụng kéo dài**. Nhưng “idle” không thể chỉ dựa vào việc không có hoạt động bàn phím, vì developer có thể đang chờ một test suite dài hoặc build nền.

Định nghĩa idle có thể kết hợp active IDE session, terminal process có đăng ký, job đang chạy, resource utilization và chính sách của profile. Phải tránh bảo đảm sai rằng “mọi process đang chạy sẽ được giữ nguyên” sau suspend hoặc rebuild.

Portal nên cho biết thời điểm dự kiến suspend/delete, dữ liệu nào được giữ, cách thay đổi policy hợp lệ và nơi yêu cầu khôi phục. Đặt mặc định tiết kiệm chi phí nhưng có ngoại lệ phù hợp cho nhiệm vụ dài, và có chống lạm dụng.

### 6.3. Workspace bị xóa không có nghĩa repository bị xóa

Xóa workspace là thu hồi môi trường phát triển và những dữ liệu không thuộc retention; repository remote, service catalog Component, CI/CD pipeline và production deployment là các đối tượng khác. Giao diện phải phân biệt **Delete workspace** với **Delete repository**, **Remove catalog entity** và **Deprovision resources** để ngăn hành động phá hủy ngoài ý muốn.

## 7. Lưu trạng thái, cache và khôi phục workspace

Một remote workspace có nhiều lớp dữ liệu:

| Lớp | Ví dụ | Chính sách hợp lý |
|---|---|---|
| **Source đã push** | Git commit và branch trên SCM | Git là nguồn mã chính; backup/retention theo SCM |
| **Source chưa push** | File đang sửa, local commits | Cần persistence hoặc cảnh báo trước recreate/delete |
| **IDE settings** | Extensions, editor config, shell history | Chọn rõ cái gì giữ qua rebuild, cái gì tái tạo |
| **Dependency cache** | npm/pnpm, Maven, Gradle, uv, Go cache | Cache theo scope, có quota và chính sách làm mới |
| **Build/test artifacts** | Binary, coverage, logs | Có thể ephemeral; export artifact cần thiết |
| **Test data** | DB sandbox, fixture, object-store data | Chính sách dữ liệu và TTL riêng; không tự cho là đã backup |
| **Credentials** | SSO token, cloud session, git credential | Không lưu dài hạn trong image/volume; rotate/revoke |
| **Audit/usage logs** | Operation events, resource usage | Lưu theo policy, tránh thu thập source/secret không cần |

### 7.1. Vùng bất biến, vùng có thể tái tạo và vùng cần giữ

Một mẫu thiết kế hữu ích:

- **Image profile:** có thể tái tạo từ version/digest đã phê duyệt; không ghi state user vào image.
- **Workspace source volume:** lưu repo và trạng thái chưa push theo chính sách; bảo vệ bằng encryption, access control và quota.
- **Caches:** có thể xóa/rebuild để giải phóng dung lượng; cần giới hạn cache poisoning và chia sẻ cross-tenant.
- **External dev resources:** database/queue sandbox được quản lý tách biệt, có ID và cleanup; không giả định xóa workspace sẽ dọn mọi resource nếu chưa có mapping.

**Persistent volume không tự động đồng nghĩa backup.** Cần quyết định RPO/RTO, snapshot, khả năng khôi phục và mức dữ liệu bị mất chấp nhận được theo loại workspace. Nếu thiết kế workspace ephemeral, phải nói rõ developer cần push commit hoặc xuất trạng thái trước khi delete.

### 7.2. Tính an toàn khi rebuild

Rebuild xảy ra khi base image cập nhật, toolchain thay đổi hoặc môi trường lỗi. Nên:

1. Kiểm tra branch còn commit chưa push, trạng thái chưa lưu và process đang chạy.
2. Xác định phần nào sẽ bị xóa và phần nào giữ lại; hiển thị lựa chọn phù hợp.
3. Lưu mốc profile revision/image digest trước thay đổi và cách rollback.
4. Cấp tài nguyên mới hoặc cập nhật có checkpoint; không ghi đè volume sai workspace.
5. Chạy smoke test, xác minh editor/source/credentials có thể sử dụng.
6. Khi lỗi, trả trạng thái thật và hướng retry/rollback; không hiển thị `READY` chỉ vì Pod đã chạy.

## 8. Identity, quyền truy cập và bảo vệ workspace từ xa

Đây là phần không thể bỏ qua: một remote workspace có quyền thực thi code, truy cập source và đôi khi chạm vào tài nguyên nội bộ. Nó không nên được coi là một container “dev only” có thể cấp mọi quyền.

### 8.1. Identity và phiên truy cập

- **SSO/MFA** theo chính sách tổ chức; xác thực người dùng trước khi cấp workspace hoặc mở phiên.
- **Authorization** theo người dùng, project, repository, team, environment và loại profile; không chỉ kiểm tra đăng nhập thành công.
- **Short-lived credentials** cho Git, registry, dev sandbox; tránh mount long-lived admin token vào mọi workspace.
- **Revoke/session expiration** khi nhân viên bị khóa tài khoản, group thay đổi, workspace bị suspend/delete hoặc phiên bị thu hồi.
- **Per-workspace identity** có scope riêng thay vì dùng một service account có quyền rộng cho mọi developer.
- **Audit** các thao tác create/connect/resize/delete, không log nội dung clipboard/terminal tùy tiện hoặc secret.

Nếu người dùng có quyền xem một Component trong catalog, điều đó **không tự cấp** quyền kết nối database, mở source private hoặc deploy production. Các hệ thống nguồn phải tiếp tục kiểm tra quyền.

### 8.2. Network, port forwarding và egress

- Gateway truy cập phải dùng giao thức bảo mật, kiểm tra origin/session và có biện pháp chống truy cập trái phép.
- Port preview phục vụ app dev nên **private by default**, có thời hạn, được liên kết với identity của người dùng và có khả năng thu hồi.
- Egress tới registry/SCM và API nội bộ cần theo allowlist hoặc policy phù hợp; không cho workspace vô tình truy cập metadata service hoặc control plane credentials.
- DNS, proxy, private connectivity và certificate cần có hướng dẫn/doctor check.
- Với dữ liệu hạn chế, kiểm soát tải xuống, sao chép, artifact export và chính sách lưu trữ theo điều kiện tổ chức; một proxy duy nhất không giải quyết mọi đường thoát dữ liệu.
- Isolation phải xét quyền giữa **workspace của người dùng khác nhau**, giữa project/tenant và giữa workspace với control plane.

### 8.3. Container/VM hardening

| Nguy cơ | Guardrail có thể áp dụng |
|---|---|
| Privileged container hoặc host socket | Tránh cấu hình mặc định; chính sách admission, runtime isolation |
| Quyền root quá rộng | Chạy non-root khi khả thi, hạn chế Linux capabilities và filesystem permissions |
| Truy cập namespace/cluster API | Service identity riêng, RBAC tối thiểu, không đưa cluster-admin token vào workspace |
| Image chứa mã độc/lỗ hổng | Trusted registry, signed/provenance image, scan, cập nhật có review |
| Extension/IDE server đáng ngờ | Policy nguồn extension, patch và hạn chế quyền |
| Source checkout không đáng tin | Không tự thực thi script repo với quyền nền tảng; kiểm tra post-create hooks |
| Secret tồn tại trong volume sau delete | Revoke và xử lý lifecycle credential/data theo policy |
| Workspace bị bỏ quên | Idle timeout, TTL, owner, quota, cảnh báo và cleanup verified |

Đặc biệt, **code từ repository hoặc dependency có thể không đáng tin**. Workspace process chỉ nên có quyền đúng với người dùng và tác vụ phát triển; không được dùng quyền của control plane để thực thi script của dự án.

### 8.4. Remote workspace không mặc nhiên cấp quyền production

Các hoạt động có side effect như cấp cloud resource, apply IaC, triển khai hoặc rollback vẫn phải đi qua **self-service API/CI/CD/GitOps** có policy riêng, phê duyệt khi cần và audit. Workspace chỉ là môi trường **viết và kiểm thử mã**; không nên để một terminal dev mặc định có quyền admin production vì “tiện cho troubleshooting”.

## 9. Dữ liệu, khu vực lưu trữ và hợp tác nhóm

### 9.1. Data residency và tính riêng tư

Đặt workspace ở region gần người dùng có thể giảm độ trễ editor, nhưng nếu dữ liệu bị ràng buộc vùng lưu trữ, quyền lựa chọn region phải tuân thủ policy. Cần xác định:

1. Source code, volume, cache, image và audit nằm ở đâu.
2. Dữ liệu được sao chép sang registry, backup hoặc artifact store nào.
3. Workspace có được truy cập dataset/cluster theo classification không.
4. Cơ chế encryption khi truyền/lưu trữ, quản lý khóa và kiểm soát egress.
5. Chính sách retention và xóa dữ liệu sau khi workspace hết vòng đời.

Không dùng “workspace chạy trên cloud nội bộ” như bằng chứng đủ rằng mọi dữ liệu đáp ứng yêu cầu pháp lý và bảo mật; cần kiểm tra đường đi dữ liệu thực tế.

### 9.2. Per-user hay shared workspace?

**Per-user workspace** đơn giản hơn về ownership, thay đổi source và quyền; phù hợp mặc định. **Shared workspace** có thể hữu ích cho pairing hoặc workshop nhưng cần phân quyền xem/sửa, collision trên Git branch, terminal sessions, audit, secret isolation và quy tắc xóa. Nếu không có yêu cầu rõ, nên ưu tiên per-user workspace và hỗ trợ collaborative editing qua công cụ có quyền riêng.

Trong cả hai trường hợp, **workspace owner** và **service owner** là hai khái niệm khác nhau. Một developer có thể sở hữu phiên làm việc nhưng không có quyền phê duyệt thay đổi hệ thống checkout-api.

### 9.3. Tránh việc “remote-only” biến thành khóa nhà cung cấp

Nếu môi trường chỉ tồn tại trong một dịch vụ quản lý, cần quan tâm:

- Source code vẫn được push vào SCM được tổ chức quản trị.
- Development profile có thể mô tả bằng code và có version.
- Có cách export/restore editor settings, công cụ cần thiết và phần dữ liệu được phép.
- Phương án khôi phục khi provider outage hoặc phải chuyển region/nhà cung cấp.
- Kịch bản fallback được chấp thuận, đặc biệt với các dự án không cho tải source/data về local.

Mục tiêu là **khả năng di chuyển của workflow**, không nhất thiết khả năng chuyển nguyên trạng mọi VM giữa hai nền tảng.

## 10. Kết nối lựa chọn môi trường với service catalog và golden path

Một repository có thể có **Component entity** trong service catalog. IDP dùng metadata của Component để đề xuất workspace profile, nhưng không nên coi tên Component là định danh workspace.

Ví dụ:

| Dữ liệu catalog/project | Có thể dùng để đề xuất gì? | Cần xác minh thêm |
|---|---|---|
| Component type và runtime | Profile Node API, Java API, Python worker | Profile có hỗ trợ project và host/remote target không |
| Repository và module path | Branch/source để mở môi trường | Quyền Git, canonical repo ID, token scope |
| Owner Group | Team policy và support contact | Group active, user có quyền tạo workspace theo team |
| Tags/services dependency | Dev DB, queue, mock cần thiết | Có cần sandbox thật hay chỉ mock |
| Data classification | Có cho local hay buộc remote trong region hạn chế | Policy dữ liệu, approval và network |
| CI/build contract | Lệnh run/test/build và toolchain | Lockfile, image digest, CI parity |
| Environment health | Link dashboard khi cần debug | Runtime state có timestamp và quyền |

### 10.1. Hành trình developer với hai lựa chọn

~~~mermaid
flowchart TD
    Start["Mở Component hoặc chọn template trong IDP"] --> C{"Local có được phép và đủ điều kiện?"}
    C -->|Có| Pick["Chọn Local hoặc Remote"]
    C -->|Không| Reason["Hiển thị policy/thiết bị và lý do"]
    Reason --> Remote["Remote workspace profile"]
    Pick --> Local["Local setup / Dev Container"]
    Pick --> Remote
    Local --> Doctor["Doctor + Bootstrap + Smoke test"]
    Remote --> Provision["Create + Policy + Bootstrap"]
    Provision --> Doctor
    Doctor --> Ready{"Đủ điều kiện làm việc?"}
    Ready -->|Có| Dev["Code / Test / Debug / PR"]
    Ready -->|Không| Support["Lỗi cụ thể / Retry / Support"]
    Dev --> Pipeline["CI + Guardrail + Deploy workflow"]
~~~

Nếu người dùng chọn local không được phép do data residency, portal cần **giải thích ràng buộc và đưa tới remote profile được hỗ trợ**, không đưa một nút không hoạt động. Nếu remote đã hết quota, phải báo rõ hạn mức, hàng chờ hoặc hướng lựa chọn hợp lệ.

### 10.2. Khi tạo service mới bằng template

1. Developer chọn project type (API, worker, frontend, IaC), repository và owner.
2. Template tạo descriptor, toolchain/lockfile, scripts, test và docs.
3. Portal công bố những development profiles được hỗ trợ; nếu cần, profile được chọn theo risk và nhu cầu tài nguyên.
4. Developer có thể mở local setup guide hoặc nhấn **Create workspace**.
5. Control plane xác nhận identity, policy/quota, repo access và nguồn image.
6. Local/remote bootstrap chạy smoke checks theo contract dự án.
7. Portal hiển thị link workspace, repo, docs, service catalog, CI, các sandbox resource và hỗ trợ.
8. Khi developer tạo PR, CI dùng cùng toolchain contract; deployment production qua workflow được cấp phép khác.

**Tạo workspace thành công** không đồng nghĩa **đăng ký service catalog thành công** và không đồng nghĩa **đã triển khai**. Đây là ba chu kỳ khác nhau, cần trạng thái và lỗi riêng.

## 11. Workspace profile: hợp đồng dùng chung cho local và remote

Nên định nghĩa một **development profile** cho từng loại dự án, đủ rõ để local setup, remote image và CI thực hiện các phép kiểm tra tương đương. Profile không nhất thiết phải là một CRD hoặc một product API; có thể bắt đầu bằng YAML do platform team quản lý.

### 11.1. Ví dụ profile nội bộ

~~~yaml
# Schema tự thiết kế cho IDP; không phải API có sẵn của Backstage/Kubernetes.
apiVersion: platform.example/v1
kind: DevelopmentProfile
metadata:
  name: node-api
  version: "2026.12"
spec:
  description: TypeScript API với PostgreSQL sandbox
  projectType: backend-api
  support:
    ownerGroup: group:default/platform-developer-experience
    documentation: https://example.org/platform/profiles/node-api
  toolchain:
    runtime: node
    versionPolicy: organization-approved-node-lts
    packageManager: pnpm
    requireCommittedLockfile: true
  commands:
    doctor: ./scripts/dev-doctor.sh
    setup: pnpm install --frozen-lockfile
    test: pnpm test
    build: pnpm build
  local:
    enabled: true
    supportedHosts:
      - linux-x86_64
      - macos-arm64
      - windows-wsl2
  remote:
    enabled: true
    imageRef: approved-node-api-image-digest-from-registry
    allowedResourceClasses:
      - small
      - medium
    defaultIdleSuspendMinutes: 30
    maxLifetimeHours: 168
  sandboxDependencies:
    - postgres
  policies:
    onlyApprovedRegistries: true
    productionCredentialsForbidden: true
    classifyDataBeforeProvision: true
~~~

Các giá trị `imageRef`, `allowedResourceClasses`, `maxLifetimeHours` và số phiên bản đều là **ví dụ cần ánh xạ vào chính sách thực tế**. Trường `supportedHosts` chỉ nên công bố sau khi test trên máy/OS tương ứng. Nếu một dự án cần Kafka, GPU hoặc region dữ liệu riêng, profile có thể mở rộng có kiểm soát thay vì thêm tất cả phụ thuộc cho mọi dự án.

### 11.2. Các bất biến nên được kiểm tra

| Bất biến | Cách kiểm chứng |
|---|---|
| Môi trường phù hợp source revision | Git ref và module path đã xác minh, người dùng có quyền |
| Runtime và build tool được hỗ trợ | Doctor/CI so khớp policy version |
| Dependency được resolve có kiểm soát | Lockfile, approved registries, integrity checks |
| Không chứa secret cố định | Kiểm tra image, repo và phương thức cấp credential |
| Lệnh test/build có kết quả có nghĩa | Chạy smoke test theo profile |
| Dịch vụ phụ trợ đúng môi trường | Sandbox ID, network scope, fixture, TTL |
| Remote image có provenance | Registry, digest, build attestations theo policy |
| Profile có owner vận hành | Contact, docs, issue channel, hỗ trợ nâng cấp |

Mục đích không phải bắt mọi developer dùng cùng editor. Một người dùng VS Code, người khác dùng JetBrains hoặc terminal, nhưng **cùng hợp đồng toolchain và chất lượng build/test** vẫn có thể được hỗ trợ. Nếu một lựa chọn IDE remote chưa được nền tảng hỗ trợ, cần công bố rõ thay vì giả định tự tương thích.

## 12. Thiết kế self-service API cho remote workspace

Khi developer bấm **Create workspace**, hành động thường cần lập lịch và kéo image, nên nên thiết kế **API bất đồng bộ**. Kết quả của yêu cầu không nên bị nhầm với trạng thái workspace đã sẵn sàng.

### 12.1. Ví dụ yêu cầu tạo

Đây là **hợp đồng HTTP giả định do IDP tự xây dựng**, không phải endpoint chuẩn của Backstage hoặc một nhà cung cấp remote IDE:

~~~http
POST /platform/v1/workspaces
Authorization: Bearer <short-lived-user-token>
Idempotency-Key: workspace-request-unique-id
Content-Type: application/json

{
  "catalogRef": "component:default/checkout-api",
  "repository": {
    "provider": "company-scm",
    "repositoryId": "repository-415",
    "ref": "refs/heads/feature/checkout-validation",
    "modulePath": "services/checkout"
  },
  "profile": {
    "name": "node-api",
    "version": "2026.12"
  },
  "resourceClass": "medium",
  "region": "approved-region-a",
  "mode": "remote",
  "requestedLifetimeHours": 24
}
~~~

Backend cần kiểm tra **người dùng có quyền đối với repository, team, profile, region và resource class**, cộng với quotas và data classification. Đừng tin `catalogRef` do client gửi mà tự suy ra quyền truy cập Git hay hạ tầng. `Idempotency-Key` ngăn retry tạo nhiều workspace vô tình, và vẫn cần logic xử lý concurrency/quota ở phía server.

### 12.2. Phản hồi bất đồng bộ

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "operationId": "op-workspace-217",
  "workspaceId": "workspace-983",
  "state": "PROVISIONING",
  "statusUrl": "/platform/v1/workspaces/workspace-983",
  "message": "Workspace đã được chấp nhận cấp phát; chưa sẵn sàng kết nối"
}
~~~

Một truy vấn trạng thái sau khi tạo có thể trả:

~~~json
{
  "workspaceId": "workspace-983",
  "ownerPrincipal": "user:default/developer-example",
  "catalogRef": "component:default/checkout-api",
  "profile": "node-api@2026.12",
  "state": "READY",
  "resourceClass": "medium",
  "region": "approved-region-a",
  "createdAt": "2026-12-01T08:00:00Z",
  "readyAt": "2026-12-01T08:03:20Z",
  "idleSuspendAt": "2026-12-01T10:30:00Z",
  "expiresAt": "2026-12-02T08:00:00Z",
  "connect": {
    "method": "browser-ide",
    "url": "https://workspace.example.org/w/workspace-983"
  }
}
~~~

**Dữ liệu và thời điểm chỉ minh họa**. URL phải được bảo vệ bằng xác thực và kiểm tra quyền ở thời điểm kết nối, không phải là một “secret URL” mà ai có được cũng vào được. Đừng đưa access token dài hạn vào JSON response. Nếu workspace bị suspend hoặc delete, endpoint kết nối phải từ chối phiên không còn hợp lệ.

### 12.3. Các hành động tiếp theo

Một thiết kế API có thể có:

| Hành động | Phương thức ví dụ | Kiểm tra cần làm |
|---|---|---|
| Tạo | `POST /workspaces` | Auth, repo, profile, quota, network/data policy |
| Lấy trạng thái | `GET /workspaces/{id}` | Caller được xem workspace |
| Tạm dừng | `POST /workspaces/{id}:suspend` | Owner/policy, trạng thái job và dữ liệu |
| Tiếp tục | `POST /workspaces/{id}:resume` | Auth, quota/capacity, image, volume, secrets |
| Rebuild | `POST /workspaces/{id}:rebuild` | Profile version, dữ liệu chưa push, rollback |
| Đổi kích thước | `POST /workspaces/{id}:resize` | Quyền, quota, cost và giới hạn nền tảng |
| Xóa | `DELETE /workspaces/{id}` | Identity, retention, legal hold, cleanup plan |

Đây là các **đường dẫn minh họa**, không bảo đảm khả dụng trong sản phẩm bất kỳ. Mọi side effect quan trọng phải có **operation ID, trạng thái từng bước, idempotency hoặc cơ chế chống trùng tương đương và audit**. Có thể yêu cầu xác nhận khi delete workspace đang chứa file chưa được push.

### 12.4. Đường lỗi của người dùng phải rõ

Ví dụ một request tạo bị từ chối do quota:

~~~json
{
  "error": {
    "code": "WORKSPACE_QUOTA_EXCEEDED",
    "message": "Bạn đang sử dụng toàn bộ số workspace đồng thời được phép",
    "retryable": false,
    "remediation": "Suspend hoặc xóa workspace không còn dùng, hoặc yêu cầu quota phù hợp"
  }
}
~~~

Không trả chung `500 Internal Error` cho các trường hợp policy deny, quota exceed, image pull fail hay registry outage. Phân biệt lỗi **người dùng có thể sửa**, lỗi **nền tảng cần xử lý** và lỗi **tạm thời có thể retry**. Không đưa tên tài nguyên bí mật không được phép xem vào thông báo lỗi.

## 13. Resource profiles, quota và lịch trình cấp phát

Remote workspace là một năng lực có **chi phí và giới hạn dung lượng thực tế**. Nếu không có giới hạn, một team có thể cấp hàng trăm workspace nhàn rỗi; nếu giới hạn quá chặt, developer không chạy được test.

### 13.1. Các resource classes tham khảo

| Class | CPU | RAM | Storage mục tiêu | Trường hợp phù hợp |
|---|---:|---:|---|---|
| **Small** | 2 vCPU | 4 GiB | 15 GiB workspace | Frontend/API nhẹ |
| **Medium** | 4 vCPU | 8 GiB | 30 GiB workspace | Backend, integration test cơ bản |
| **Large** | 8 vCPU | 16 GiB | 60 GiB workspace | Monorepo hoặc build nặng |
| **Specialized** | Theo nhu cầu GPU/compute | Theo profile | Theo dataset policy | Data/ML hoặc native build đặc thù |

Các con số **chỉ minh họa mô hình phân lớp**; không phải khuyến nghị cấu hình tối thiểu cho mọi ứng dụng. CPU request/limit, persistent storage, burst và overcommit cần xét khả năng host, loại test, contention và SLA mục tiêu. Bộ phân phối và scheduler có thể không cung cấp đủ tài nguyên cho một yêu cầu mới ngay lập tức.

### 13.2. Những giới hạn nên có

- Số **workspace active**, **suspended** và tổng workspace theo user/team.
- CPU/RAM/storage quota theo resource class và project/team.
- **Maximum lifetime** và idle suspend timeout theo profile, có ngoại lệ có owner.
- Giới hạn số lượng môi trường có quyền truy cập dataset nhạy cảm.
- Giới hạn thời gian tồn tại public/private preview ports và network egress.
- Giới hạn số concurrent builds, downloads và artifact caches nếu ảnh hưởng toàn cluster.
- Tương quan giữa workspace và **sandbox resources** để tránh database hoặc queue bị bỏ quên.

**Quota không chỉ là chi phí**: nó còn bảo vệ khả năng phục vụ công bằng khi nhiều nhóm truy cập nền tảng. Khi nền tảng hết capacity, cần chính sách chờ, từ chối hoặc gợi ý đổi profile; không tự chạy workspace ở vùng dữ liệu không được phép chỉ để đáp ứng nhanh.

### 13.3. Ước lượng chi phí minh họa

Giả sử chi phí compute của một workspace là **0,20 đơn vị tiền/giờ** (số giả định, không phải bảng giá nhà cung cấp):

~~~text
Workspace sử dụng 8 giờ/ngày trong 20 ngày:
  8 × 20 × 0,20 = 32 đơn vị tiền

Workspace chạy liên tục trong 30 ngày:
  24 × 30 × 0,20 = 144 đơn vị tiền
~~~

Nếu suspend giúp ngừng phần lớn compute khi không sử dụng, chênh lệch có thể đáng kể. Tuy nhiên, **storage, snapshot, egress, gateway, cache, license, idle reservation và khả năng cung cấp tài nguyên** vẫn có chi phí riêng. Không được suy rằng autosuspend chắc chắn làm tổng chi phí giảm đúng tỷ lệ 144/32.

### 13.4. Cost visibility và công bằng

Portal có thể hiển thị class, quota và **ước lượng theo rate card nội bộ** trước khi người dùng tạo workspace; sau đó đo usage thực theo team/project. Với profile đặc biệt hoặc request thời gian chạy dài, có thể yêu cầu approval và giải thích cách thay đổi cấu hình.

Không nên làm developer ngại dùng công cụ vì một bảng chi phí phức tạp hoặc ẩn phí. Giá trị sản phẩm là **tạo điều kiện làm việc hiệu quả trong ngân sách được quản lý**, không chỉ ép chi phí compute xuống thấp nhất.

## 14. Hiệu năng phát triển: cảm giác nhanh chậm cần đo đúng

Môi trường remote có thể bootstrap nhanh nhưng gõ code chậm; local có thể chỉnh sửa nhanh nhưng mất hàng giờ cài dependency. Cần đo theo **hành trình**.

### 14.1. Các thành phần độ trễ

| Công đoạn | Tín hiệu cần đo | Nguyên nhân thường gặp |
|---|---|---|
| Request → allocation | Thời gian được scheduler cấp tài nguyên | Thiếu capacity, quota, policy review |
| Allocation → bootstrap | Thời gian kéo image, mount volume, clone repo | Image lớn, registry, DNS, storage |
| Bootstrap → ready | Thời gian cài dependency, chạy doctor, mở editor | Lockfile, package mirror, post-create script |
| Ready → connected | Thời gian người dùng kết nối và thao tác | Gateway, SSO, browser/IDE, network latency |
| File edit/save | Độ trễ nhận phím, lưu file, file watcher | Remote protocol, storage IOPS, quá tải CPU |
| Build/test loop | Thời gian compile/test sau một thay đổi nhỏ | Cache, CPU/RAM, dependency service, CI parity |
| Resume → productive | Thời gian phục hồi sau suspend | Volume, credential refresh, image pull |

Không chỉ tối ưu `time-to-pod-running`. Một workspace có process đang chạy nhưng chưa mở được terminal hoặc không kết nối registry vẫn chưa giúp developer làm việc.

### 14.2. Prebuild và caching

Để giảm thời gian tạo, nền tảng có thể **prebuild image** đã chứa toolchain và các dependency an toàn theo profile. Khi repo thay đổi, prebuild có thể xây lại từ commit đã duyệt. Cần phân biệt:

- **Base profile image:** runtime, compiler, IDE server và các công cụ chung.
- **Project-specific layer/cache:** dependency phù hợp lockfile, test tools, artifacts có thể tái tạo.
- **User-specific state:** repository branch, file chưa push, cấu hình cá nhân.

Không đưa secret hoặc dữ liệu cá nhân vào base image/prebuild dùng chung. Không chia sẻ writable caches giữa tenant nếu không có cơ chế chống rò rỉ và cache poisoning.

### 14.3. Giao thức editor và chất lượng kết nối

Remote IDE sử dụng network nên cần xem xét:

- Người dùng ở region nào, round-trip latency tới workspace.
- Mất gói và khả năng reconnect mà không mất phần code đã lưu.
- Terminal interactive, debugger, port forwarding và file watcher có ổn định không.
- Xử lý khi laptop sleep hoặc VPN đổi mạng.
- Cơ chế tự refresh session credential và thu hồi quyền khi logout.

Một tổ chức có developer phân tán địa lý có thể cần nhiều region workspace. **Chọn region gần nhất về độ trễ** phải đi kèm ràng buộc data residency và khả năng kết nối SCM/registry, không tự động chuyển vùng khi bị policy cấm.

## 15. Khả năng cộng tác và môi trường theo nhánh/PR

Workspace của developer có thể được tạo:

1. **Từ một Component trong service catalog:** nền tảng mở repository và profile mặc định đã xác minh.
2. **Từ một branch/PR:** tiện để review và sửa lỗi một thay đổi cụ thể.
3. **Từ một template mới:** phục vụ golden path tạo service rồi đăng ký catalog.
4. **Từ một issue hoặc incident:** tạo môi trường tái hiện lỗi với dữ liệu mẫu, không tự sao chép dữ liệu production.

### 15.1. Cân nhắc khi workspace gắn PR

- Checkout chính xác branch/ref hoặc commit SHA được phép; không tự thực thi code từ PR không đáng tin bằng quyền rộng.
- Nếu PR cập nhật trong khi workspace đang mở, cần cho developer chọn pull/rebase; không ghi đè file chưa commit.
- Preview environment và workspace không nên dùng cùng token production; preview có TTL và quyền truy cập riêng.
- Khi PR đóng/merge, workspace có thể được đề nghị archive/delete, nhưng phải kiểm tra file và local commits chưa được push.
- Người review không tự có quyền sửa repository hoặc truy cập secret của tác giả chỉ vì họ xem PR.

### 15.2. “Open in local” và “Open in remote”

Từ cùng trang Component, IDP có thể cung cấp hai hướng:

**Open locally** dẫn tới lệnh và hướng dẫn bootstrap, yêu cầu toolchain và quyền; sử dụng repo ID/path, không chỉ một URL sao chép không được kiểm chứng.

**Open remote workspace** tạo hoặc mở workspace theo user, project, branch, profile, resource class và region. Nếu đã có workspace cho cùng branch, portal có thể **đề xuất dùng lại** thay vì cấp thêm tài nguyên; người dùng phải thấy được ý nghĩa và tránh ghi đè một phiên đang làm việc.

Không nên hứa “một nút là chạy được ngay” nếu repo có dependency cần approval hoặc sandbox chưa được cấp. Hãy hiển thị trạng thái thật, cách xử lý và trách nhiệm của từng bước.

## 16. Quan sát và hỗ trợ vận hành dịch vụ workspace

Remote workspace là một **dịch vụ nền tảng vận hành liên tục**. Cần theo dõi cả hạ tầng và kết quả developer.

### 16.1. Những tín hiệu vận hành nên có

| Nhóm tín hiệu | Ví dụ | Người xử lý |
|---|---|---|
| **Control-plane health** | Tỷ lệ API lỗi, độ trễ create/status, queue backlog | Platform operations |
| **Provisioning** | Image pull fail, allocation wait, bootstrap failures | Workspace platform |
| **Connectivity** | SSO/gateway errors, session drops, reconnects | Identity/network/platform |
| **Capacity** | CPU/RAM/storage pressure, quota rejections | Capacity owner |
| **Workspace lifecycle** | Suspended, failed resume, delete stuck, orphaned volumes | Workspace operations |
| **Security** | Policy denials, privilege escalation attempts, anomalous egress | Security/platform |
| **Data protection** | Backup/restore failures, retention violations | Storage/security |
| **Developer experience** | Setup time, task completion, support tickets | Platform product owner |

Không ghi toàn bộ source code, terminal history hoặc keystrokes để “đo năng suất”. Telemetry nên đủ để chẩn đoán, có phân loại dữ liệu, hạn lưu giữ và quyền truy cập tương ứng. Truy vấn có chứa tên nhánh hoặc repository private cũng có thể nhạy cảm.

### 16.2. SLO cần gắn với hành động người dùng

Ví dụ một mục tiêu nội bộ cho profile pilot có thể là: **95% yêu cầu tạo workspace hợp lệ đạt READY trong một ngưỡng khởi tạo được thống nhất**, đo theo từng project type/region và tách cold start với warm start. Đây chỉ là **cách xây SLO**, không phải ngưỡng chuẩn ngành; phải đo baseline trước khi chọn giá trị.

Tỷ lệ “Pod Running” có thể cao trong khi gateway lỗi khiến không ai kết nối được. Do đó nên có chỉ số **ready-and-connectable** và **first test successful** cùng tình trạng API/scheduler.

### 16.3. Ownership và support

Phân rõ:

- **Platform team** duy trì workspace control plane, gateway, base images, default profiles, lifecycle, monitoring và SLA dịch vụ.
- **Service owner** duy trì scripts, dependency và cách chạy dự án cụ thể, mã nguồn, fixtures và integration test logic.
- **Identity/security team** duy trì SSO, policy dữ liệu, IAM, cấp quyền và kiểm tra.
- **Infrastructure/storage owner** duy trì capacity, backup, region và hạ tầng cơ sở.

Developer cần biết **lỗi thuộc phần nào**, không phải bị chuyển qua nhiều nhóm support không có mã sự cố và thông tin ngữ cảnh.

## 17. Runbook cho những lỗi thường gặp

### 17.1. Không thể tạo workspace vì quota/capacity

**Tín hiệu:** yêu cầu trả `QUOTA_EXCEEDED` hoặc workspace ở trạng thái `WAITING_FOR_CAPACITY`.

**Cách xử lý:**

1. Kiểm tra quota theo user/team, số workspace active/suspended và resource class.
2. Nếu quota hết, gợi ý tạm dừng/xóa workspace không dùng, hoặc yêu cầu nâng quota có owner/phê duyệt.
3. Nếu capacity chung hết, thông báo hàng chờ, profile/region thay thế được phép; không bypass data residency.
4. Nếu control plane lỗi, ghi incident và cảnh báo tới platform operations.
5. Kiểm chứng không tạo trùng workspace khi người dùng retry cùng idempotency key.

**Không làm:** chạy request bằng admin credential hoặc đẩy sang cluster production chỉ để có chỗ trống.

### 17.2. Workspace Running nhưng IDE không kết nối được

**Tín hiệu:** scheduler báo Pod/VM chạy, portal vẫn không mở được editor.

**Cách xử lý:**

1. Phân biệt gateway DNS/TLS, SSO/session, authorization và IDE server startup.
2. Kiểm tra probe ở tầng editor/terminal thay vì chỉ trạng thái container.
3. Xem workspace logs đã được lọc secret, trạng thái volume mount và network policy.
4. Nếu lỗi có thể khắc phục, retry bước kết nối hoặc restart workspace theo policy; giữ source chưa push.
5. Báo trạng thái `DEGRADED` hoặc `NOT_CONNECTABLE`, không hiển thị READY sai.

**Không làm:** mở port IDE công khai không xác thực như một cách sửa nhanh.

### 17.3. Resume thành công nhưng source hoặc dependency bị mất

**Tín hiệu:** workspace khởi động lại được nhưng branch chưa push, extension config hoặc cache biến mất.

**Cách xử lý:**

1. Xác định policy persistence của profile và volume được gắn đúng workspace ID.
2. Phân biệt dữ liệu **phải giữ** (source chưa push theo hợp đồng) và cache có thể tạo lại.
3. Kiểm tra snapshot/backup thuộc phạm vi được hỗ trợ, không tự giả định mọi data có bản sao.
4. Nếu có dữ liệu cần phục hồi, thực hiện khôi phục theo quy trình storage, kiểm tra ownership và quyền.
5. Cập nhật giao diện và docs về điều gì sẽ mất khi suspend, rebuild, delete.

**Không làm:** ghi đè volume khác hoặc clone lại source lên dữ liệu chưa push mà chưa kiểm tra.

### 17.4. Cài dependency lỗi trong local nhưng remote chạy được

**Tín hiệu:** devcontainer hoặc remote image build thành công, local native fail.

**Cách xử lý:**

1. Chạy `doctor`, thu profile/runtime/tool versions và OS/architecture (không thu secret).
2. So lockfile, registry mirror/proxy, native dependencies và certificate.
3. Kiểm tra supported host matrix; nếu host không hỗ trợ, đề xuất local container hoặc remote profile.
4. Sửa docs/scripts để lần sau có thể phát hiện lỗi rõ; không yêu cầu developer cài global package thiếu kiểm soát.
5. Nếu phải thêm exception, có owner, thời hạn và bài kiểm tra regression.

### 17.5. Workspace bị delete nhưng vẫn phát sinh chi phí

**Tín hiệu:** control plane báo `DELETED`, cloud inventory còn disk, load balancer, volume hoặc sandbox database.

**Cách xử lý:**

1. Truy vết workspace ID tới external resource IDs và operation audit.
2. Phân biệt tài nguyên thuộc retention hợp lệ với **orphaned resources** do cleanup lỗi.
3. Chạy reconciliation/garbage collection có dry-run, quyền và xác minh identity.
4. Thu hồi network route và credential còn hiệu lực; xóa đúng tài nguyên hết hạn theo policy.
5. Chỉ đóng thao tác sau khi cleanup/retention đã được kiểm chứng; tạo cảnh báo nếu vượt SLA.

**Không làm:** xóa theo prefix tên tương tự khi chưa xác nhận quan hệ workspace–resource; dễ xóa nhầm dữ liệu team khác.

## 18. Chỉ số về Developer Experience và hiệu quả tài nguyên

| Chỉ số | Định nghĩa gợi ý | Câu hỏi trả lời |
|---|---|---|
| **Time to first productive task** | Thời gian từ khi chọn môi trường đến khi chạy test/đổi code đầu tiên thành công | Developer bắt đầu làm việc nhanh không? |
| **Local bootstrap success rate** | Setup local đạt smoke test / các lần setup hợp lệ theo project type và OS | Local có đáng tin không? |
| **Remote ready-to-connect rate** | Workspace được tạo và kết nối thành công / yêu cầu hợp lệ | Remote đã thực sự sử dụng được chưa? |
| **Provisioning latency P50/P95** | Từ create accepted tới READY | Backend khởi tạo có nhanh và ổn định không? |
| **Resume-to-productive latency** | Từ resume request tới chạy được task đầu tiên | Autosuspend có gây phiền không? |
| **Workspace session reliability** | Tỷ lệ phiên không lỗi kết nối ngoài ý muốn trong kỳ | Kết nối có ổn định không? |
| **Resource utilization** | CPU/RAM/storage thực dùng theo thời gian / lượng cấp | Có đang overprovision không? |
| **Idle cost ratio** | Chi phí workspace nhàn rỗi / tổng chi phí workspace | Suspend/cleanup hiệu quả không? |
| **Orphaned resource rate** | Resource sau delete vẫn tồn tại trái policy / resource phải cleanup | Lifecycle có an toàn không? |
| **Workspace support ticket rate** | Ticket môi trường / số developer hoặc workspace active | Hỗ trợ có bị quá tải không? |
| **Mode adoption** | Developer sử dụng local/remote theo phân khúc | Tùy chọn có phù hợp nhu cầu thực? |
| **Developer task completion** | Người dùng hoàn tất tác vụ được giao trong bài thử / tổng tác vụ | Môi trường có tạo ra giá trị thật? |
| **Security policy violations** | Vi phạm từ test, review hoặc cảnh báo theo phạm vi | Guardrail hoạt động thế nào? |

### 18.1. Một ví dụ định lượng

Trong pilot giả định, **50 yêu cầu remote workspace hợp lệ** được chấp nhận. **43 phiên** đạt READY và kết nối IDE thành công trong thời gian mục tiêu; **4 phiên** kết nối thành công nhưng quá hạn, **3 phiên** thất bại. Khi đó:

~~~text
Ready + connect within target = 43 / 50 = 86%
Eventually connected         = 47 / 50 = 94%
Failed sessions              =  3 / 50 =  6%
~~~

Ba chỉ số có ý nghĩa khác nhau. Nếu chỉ đo “đã provision tài nguyên”, nền tảng có thể báo thành công quá cao. Cần ghi rõ cách phân loại **user canceled**, policy denied, quota exceeded và system failure trong mẫu số, tránh tự đổi định nghĩa khi báo cáo.

### 18.2. Phân nhóm trước khi kết luận

So sánh theo **project type, local/remote, OS/architecture, profile version, region, resource class, mạng và nhóm người dùng**. Thời gian setup trung bình có thể che giấu người dùng trên Windows/WSL hoặc kết nối từ xa đang chờ lâu gấp nhiều lần.

Ngoài telemetry, nên thực hiện **task-based usability tests**: giao một nhiệm vụ “clone → chạy test → sửa lỗi → mở PR” cho developer mới và xem họ có cần hỏi platform team không. Việc gõ lệnh nhiều không tự chứng minh developer có năng suất hơn.

### 18.3. Đừng tối ưu chi phí làm hỏng trải nghiệm

Autosuspend 5 phút có thể giảm compute nhưng khiến người dùng phải chờ resume giữa hai lần review code. Workspace class quá nhỏ có thể tiết kiệm RAM nhưng tăng thời gian build đáng kể. Hãy theo dõi cả **cost per productive workspace hour** và **time-to-productive-task**, kết hợp hỗ trợ người dùng để tìm điểm cân bằng.

## 19. Lộ trình triển khai khả năng local/remote trong IDP

Một platform team có thể thực hiện theo thứ tự:

1. **Nghiên cứu nhiệm vụ và ràng buộc:** phân nhóm dự án, điều kiện thiết bị, hỗ trợ OS, nhu cầu offline, dữ liệu hạn chế và lỗi onboarding thực tế.
2. **Chọn pilot rõ phạm vi:** một frontend/API nhẹ cho local, một monorepo/backend nặng cho remote hoặc cùng một repo cần hai lựa chọn.
3. **Xây development profile contract:** runtime, dependency, commands, local services, acceptance tests, supported hosts, image và owner.
4. **Chuẩn local baseline:** version manager hoặc Dev Container, lockfile, scripts, docs, doctor và sandbox không dùng production secrets.
5. **Chuẩn remote control plane:** create/connect/suspend/resume/delete, idempotency, quota, storage, image provenance, gateway và audit.
6. **Thiết lập security/data policy:** repo authorization, workspace identity, network egress, region, data classification và credential lifetime.
7. **Đưa hai lựa chọn vào service catalog/template:** công bố policy, profile và trạng thái; chỉ gợi ý những mode được hỗ trợ thực sự.
8. **Thử nghiệm thất bại có chủ đích:** quota hết, registry lỗi, IDE gateway down, volume mount sai, PR chưa push và delete cleanup từng phần.
9. **Đo chỉ số pilot:** bootstrap success, ready-to-connect, P95 latency, task completion, cost và support tickets.
10. **Mở rộng có kiểm soát:** thêm region/resource profile, prebuild/cache, các project type và remote IDE khác nếu nhu cầu đã được chứng minh.

### 19.1. Phân biệt MVP và giai đoạn trưởng thành

| Giai đoạn | Năng lực | Điều không nên bỏ qua |
|---|---|---|
| **MVP** | Một local profile tốt, một remote profile, create/connect/delete, tài liệu và owner | SSO, repo authorization, quota, audit, an toàn dữ liệu |
| **Ổn định** | Resume/suspend, cảnh báo lỗi, cleanup verification, doctor, support playbook | Idempotency và kiểm thử failure paths |
| **Mở rộng** | Prebuild, nhiều resource classes/region, autoscale, project profiles | Data residency, capacity, version migration |
| **Tối ưu** | Adaptive idle policy, cost visibility, task metrics, developer feedback | Không lấy telemetry xâm phạm riêng tư hoặc tối ưu một chỉ số duy nhất |

Một MVP tốt không phải triển khai mọi loại IDE và GPU; nó là **hành trình ít bước có thể tin cậy, báo lỗi rõ và tự xử lý được những tình huống thường gặp**.

## 20. Bài tập thực hành: thiết kế nền tảng local và remote cho Commerce

**Bối cảnh:** một công ty có 120 developer thuộc nhiều nhóm. Các dự án gồm frontend TypeScript, Java API và Python data workers. Laptop của developer có Linux, macOS ARM64 và Windows/WSL2. Một số dự án chỉ dùng synthetic data; một số dự án phân tích dữ liệu nhạy cảm theo policy phải ở trong region được phê duyệt. Một Java monorepo cần khoảng 16 GiB RAM khi chạy integration tests. Công ty muốn cung cấp **lựa chọn local hoặc remote workspace** trong portal để giảm thời gian onboarding và hỗ trợ các developer dùng máy cấu hình yếu.

Platform team dự tính:

- **Local native/container:** mặc định cho frontend và backend nhẹ; có doctor command và lockfile.
- **Remote workspace:** profile medium cho backend thường, large cho monorepo, specialized cho dữ liệu hạn chế.
- **IDP Portal:** mở từ Component, repository/branch, profile, region và resource class; hỗ trợ create/connect/suspend/resume/delete.
- **Bảo mật:** SSO, permission theo repo/team, registry được duyệt, no production secrets, network/data restrictions.
- **Vận hành:** autosuspend, TTL, persistent source volume có chính sách, usage/cost dashboard và incident runbook.

### Yêu cầu

1. **Bảng lựa chọn:** quyết định project nào nên mặc định local, project nào nên mặc định remote; nêu tối thiểu năm tiêu chí và khi nào cần ngoại lệ.
2. **Development profiles:** thiết kế hai profile (ví dụ `frontend-local` và `java-api-remote`) với runtime/toolchain, build/test commands, dependency services, host/region policy và owner.
3. **Hợp đồng trạng thái:** vẽ state machine của remote workspace, nêu điều kiện READY, hành vi khi thiếu capacity và lỗi khi resume.
4. **Resource governance:** đề xuất classes, CPU/RAM/storage quota, autosuspend, TTL và hướng xử lý khi người dùng còn file chưa push.
5. **Bảo mật:** mô tả cách xác thực và ủy quyền; tách quyền xem catalog, đọc Git, vào sandbox và deploy production.
6. **Dữ liệu hạn chế:** giải thích điều gì phải đặt ở remote region được duyệt, những đường có thể làm lộ dữ liệu và cách giảm thiểu.
7. **Cost model:** nêu cách tính compute/storage/egress và cách autosuspend ảnh hưởng chi phí mà không làm giảm quá nhiều năng suất.
8. **Runbook:** đề xuất kiểm tra khi Pod Running nhưng IDE không kết nối và khi workspace đã delete nhưng volume vẫn tồn tại.
9. **Telemetry:** chọn ít nhất ba KPI developer experience, hai KPI reliability và hai KPI resource efficiency, nói rõ mẫu số và cách phân nhóm.
10. **Acceptance test:** viết kịch bản developer mới “mở checkout-api → chọn môi trường → chạy unit test → sửa một file → tạo PR”, với tiêu chí hoàn thành không cần can thiệp thủ công.

### Gợi ý hướng giải

- Frontend và Java API nhẹ có thể local; Java monorepo hoặc dự án bị ràng buộc data residency nên có remote profile rõ ràng. Không bắt remote cho mọi người nếu họ cần offline và local được phép.
- Profile phải chỉ ra runtime, lockfile, dev services, OS/architecture, smoke test, quyền và vùng hạ tầng. Cùng một project type có thể dùng profile local và remote cùng lệnh test.
- `READY` cần editor connectable và bootstrap/doctor checks thành công; Pod Running chưa đủ. Queue hoặc fail rõ lý do khi thiếu capacity, không chuyển sai region.
- Persistent volume bảo vệ dữ liệu chưa push theo contract, nhưng không tự thay thế backup. Suspend và delete phải phân biệt, có cảnh báo và resource cleanup verification.
- Workspace identity được cấp quyền dev sandbox, không mặc nhiên có IAM production. Port forwarding private by default; audit và security policy áp ở backend.
- Đo time-to-productive-task, remote ready-to-connect, P95 startup, session drops, orphaned resources và idle cost ratio; phân tích theo region/profile/project/OS.

## 21. Câu hỏi tự kiểm tra

1. Khác biệt cơ bản giữa local native, local container và remote workspace là gì?
2. Vì sao không nên bắt mọi loại dự án và mọi developer dùng remote workspace?
3. Remote workspace khác preview environment ở điểm nào?
4. Những trường nào của development profile cần nhất quán giữa local, remote và CI?
5. Một workspace vừa có Pod Running nhưng không mở IDE được có được coi là READY không? Vì sao?
6. Idempotency key giúp tránh lỗi gì khi người dùng nhấn Create nhiều lần hoặc mạng bị gián đoạn?
7. Autosuspend và delete khác nhau thế nào về compute, source chưa push và retention?
8. Vì sao persistent volume không tự đồng nghĩa có backup dữ liệu?
9. Khi image profile thay đổi, cần kiểm tra gì trước khi rebuild workspace đang có code chưa push?
10. Data residency ảnh hưởng thế nào tới việc chọn region remote workspace?
11. Những đường egress hoặc xuất dữ liệu nào cần xem xét ngoài đường SSH/HTTPS vào IDE?
12. Vì sao quyền đọc Component trong service catalog không tự cho phép truy cập Git hoặc triển khai production?
13. Tại sao không nên mount một cloud admin token dài hạn vào mọi workspace?
14. Có thể giảm chi phí bằng autosuspend mà làm Developer Experience tệ hơn không? Cho ví dụ.
15. Sự khác biệt giữa bootstrap success, ready-to-connect rate và task completion rate là gì?
16. Khi một workspace đã delete nhưng vẫn còn cloud disk, nên chẩn đoán theo định danh nào để không xóa nhầm tài nguyên?
17. Khi local test xanh nhưng remote test đỏ, những nguồn drift nào cần kiểm tra đầu tiên?
18. Bằng chứng nào cho thấy remote workspace thực sự là sản phẩm self-service đáng tin chứ không chỉ là một máy ảo được cấp thủ công?

## Kết luận

**Cung cấp lựa chọn phát triển cục bộ hoặc workspace từ xa** là cách Internal Developer Platform đáp ứng nhu cầu đa dạng về thiết bị, độ trễ, chi phí, bảo mật và dữ liệu. Local phát huy hiệu quả khi công cụ nhẹ, cho phép offline và developer có đủ năng lực máy; remote hữu ích với toolchain phức tạp, máy yếu, tải nặng hoặc yêu cầu dữ liệu phải ở vùng kiểm soát. **Không mô hình nào luôn tốt hơn mô hình còn lại**.

Một IDP có chất lượng phải kết nối lựa chọn môi trường với **service catalog, template, development profile, self-service API, golden path, các chính sách bảo vệ và hệ thống vận hành**. Thành công được đo bằng việc developer **bắt đầu làm việc nhanh, xây dựng và kiểm thử tin cậy, bảo vệ được mã/dữ liệu, xử lý lỗi dễ dàng** trong khi nền tảng kiểm soát được vòng đời workspace, tài nguyên và chi phí.
