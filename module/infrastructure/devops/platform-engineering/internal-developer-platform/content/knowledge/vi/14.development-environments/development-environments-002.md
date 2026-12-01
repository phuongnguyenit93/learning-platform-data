# Cung cấp lựa chọn phát triển cục bộ hoặc workspace từ xa

## 1. Môi trường phát triển là một phần của trải nghiệm IDP

Khi bắt đầu làm việc trên một dịch vụ, lập trình viên cần có mã nguồn, runtime, compiler, dependency, công cụ kiểm thử, cấu hình và quyền truy cập tới những hệ thống liên quan. Nếu mỗi người tự cài đặt theo cách riêng, thời gian onboarding kéo dài, lỗi môi trường khó tái hiện và kết quả trên máy cá nhân có thể khác với pipeline.

Internal Developer Platform (IDP) có thể cung cấp một môi trường phát triển được chuẩn hóa để lập trình viên bắt đầu nhanh và làm việc theo cách nhất quán. Tổ chức thường có hai lựa chọn chính:

- **Phát triển cục bộ (local development):** mã nguồn và phần lớn công cụ chạy trên máy của lập trình viên, có thể dùng runtime cài trực tiếp hoặc container phát triển.
- **Workspace từ xa (remote development workspace):** môi trường chạy mã nguồn và công cụ nằm trên hạ tầng do tổ chức quản lý; lập trình viên kết nối từ máy cá nhân qua IDE, terminal hoặc giao diện trình duyệt.

Hai lựa chọn có thể cùng tồn tại. Local phù hợp với công việc cần phản hồi nhanh trên máy cá nhân, khả năng làm việc ngoại tuyến hoặc tận dụng phần cứng sẵn có. Remote workspace hữu ích khi cần môi trường nhất quán, tài nguyên lớn, truy cập mạng nội bộ hoặc kiểm soát dữ liệu tập trung.

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, mục tiêu của capability này là giúp người dùng có một workspace phù hợp với công việc mà không phải tự lắp ghép mọi công cụ. IDP cần công bố lựa chọn, tạo môi trường theo profile, cấp quyền và quản lý vòng đời workspace.

## 2. Phân biệt local development và remote workspace

Điểm khác biệt chính là nơi mã nguồn và tiến trình phát triển được thực thi. IDE có thể hiển thị trên máy cá nhân trong cả hai trường hợp; điều đó không có nghĩa phần build và runtime đều chạy tại local.

| Tiêu chí | Local development | Remote workspace |
|---|---|---|
| Nơi chạy compiler và test | Máy cá nhân hoặc container local | VM, container hoặc workspace host trên hạ tầng từ xa |
| Nơi lưu working tree | Ổ đĩa máy cá nhân | Volume hoặc filesystem của workspace từ xa |
| Phần cứng | Phụ thuộc máy lập trình viên | Profile CPU, RAM, disk hoặc GPU do nền tảng cấp |
| Kết nối hệ thống nội bộ | Qua VPN hoặc đường truy cập được cấp cho thiết bị | Có thể nằm trong network zone được kiểm soát của tổ chức |
| Khả năng ngoại tuyến | Có thể làm việc với mã nguồn và dependency đã tải | Thường cần kết nối tới workspace |
| Tính nhất quán | Phụ thuộc bootstrap, container và cấu hình local | Có thể chuẩn hóa image và cấu hình tập trung |
| Bảo vệ mã nguồn | Chủ yếu trên thiết bị và các chính sách endpoint | Có thể giữ working tree trên hạ tầng tổ chức |
| Chi phí | Phần cứng và hỗ trợ thiết bị | Compute, storage, network và vận hành workspace |
| Phản hồi tương tác | Thường có độ trễ thấp khi thao tác local | Phụ thuộc độ trễ mạng và vị trí workspace |
| Vận hành | Người dùng chịu trách nhiệm nhiều hơn với máy dev | Đội nền tảng quản lý image, cấp phát và lifecycle |

Local không đồng nghĩa với “không an toàn”; remote cũng không tự động an toàn hơn. Cả hai cần identity, cập nhật công cụ, quản lý secrets, kiểm soát dependency và chính sách truy cập phù hợp.

## 3. Các mô hình triển khai phổ biến

### 3.1. Local native

Lập trình viên cài runtime, compiler, CLI và dependency trực tiếp trên máy. Mô hình này đơn giản cho các dự án nhỏ hoặc công nghệ đã được quản lý tốt, nhưng dễ xảy ra khác biệt phiên bản và xung đột giữa các dự án.

Để giảm khác biệt, IDP có thể cung cấp bootstrap script, version manager, lockfile, Makefile hoặc task runner chuẩn. Script cần kiểm tra hệ điều hành, phiên bản công cụ và quyền cần thiết; không nên âm thầm thay đổi cấu hình toàn máy.

### 3.2. Local containerized workspace

Mã nguồn nằm trên máy cá nhân, còn toolchain và dependency chạy trong container phát triển. Container image đóng gói compiler, CLI và các công cụ được hỗ trợ, giúp nhiều lập trình viên dùng môi trường gần giống nhau.

Mô hình này thường phù hợp khi nhóm muốn giữ trải nghiệm local nhưng cần giảm khác biệt runtime. Cần chú ý hiệu năng filesystem, quyền mount, network và sự khác nhau giữa hệ điều hành host. Container phát triển cũng cần được cập nhật và quét bảo mật như các image khác.

### 3.3. Remote workspace

Workspace được cấp trên hạ tầng tập trung. Source code, toolchain, build process và tiến trình test chạy từ xa. Người dùng kết nối qua IDE remote, SSH, terminal hoặc trình duyệt.

Remote workspace có thể được cấp theo yêu cầu, theo nhóm hoặc duy trì lâu dài. Nó phù hợp khi cần truy cập tài nguyên nội bộ, phần cứng lớn, dữ liệu được kiểm soát hoặc môi trường tái tạo nhất quán.

### 3.4. Mô hình hybrid

Một số nhóm dùng local cho chỉnh sửa và kiểm tra nhanh, nhưng dùng remote workspace cho build nặng, integration test hoặc truy cập dependency nội bộ. Mô hình hybrid cần quy định rõ nơi chạy từng tác vụ, cách đồng bộ mã nguồn và nơi lưu kết quả để tránh trạng thái không nhất quán.

Không nên bắt buộc một mô hình duy nhất cho mọi dự án nếu workload có yêu cầu khác nhau. IDP có thể cung cấp một lựa chọn mặc định và các profile thay thế được hỗ trợ.

## 4. Chọn local hay remote theo nhu cầu thực tế

Quyết định nên dựa trên công việc và ràng buộc của người dùng, không chỉ dựa trên xu hướng công nghệ.

| Tình huống | Lựa chọn thường phù hợp | Lý do và điều kiện |
|---|---|---|
| API nhỏ, dependency phổ biến, không cần dữ liệu nội bộ | Local hoặc local container | Khởi động nhanh, phản hồi tương tác tốt |
| Nhiều dự án cần runtime khác nhau | Local container hoặc remote theo profile | Cô lập toolchain và tránh xung đột phiên bản |
| Build lớn, compile lâu hoặc cần nhiều RAM/CPU | Remote workspace | Có thể cấp tài nguyên theo nhu cầu mà không yêu cầu nâng cấp máy cá nhân |
| Cần GPU hoặc thiết bị tăng tốc chuyên dụng | Remote workspace có profile phù hợp hoặc máy local được quản lý | Tài nguyên chuyên dụng có thể khó chuẩn hóa trên mọi thiết bị |
| Cần truy cập database hoặc dịch vụ chỉ mở trong network nội bộ | Remote workspace trong network được phép; hoặc local qua VPN có kiểm soát | Giảm thao tác mở quyền mạng rộng cho thiết bị |
| Mã nguồn hoặc dữ liệu có yêu cầu kiểm soát nghiêm ngặt | Remote workspace được bảo vệ | Có thể giới hạn lưu trữ, truy cập và audit tập trung |
| Cần làm việc khi mạng không ổn định | Local | Có thể tiếp tục với mã nguồn và dependency đã có |
| Debug thiết bị hoặc phần cứng gắn trực tiếp | Local hoặc hybrid | Có thể cần quyền truy cập thiết bị tại chỗ |
| Onboarding nhóm mới với nhiều dependency | Remote workspace hoặc local container chuẩn | Cung cấp môi trường dựng sẵn và hướng dẫn thống nhất |

Trước khi quyết định, hãy làm rõ:

1. Công việc nào cần chạy và yêu cầu CPU, RAM, disk, GPU ra sao?
2. Có dependency, dữ liệu hoặc endpoint nào chỉ truy cập được trong network nội bộ không?
3. Mã nguồn và dữ liệu có yêu cầu về vị trí lưu trữ hoặc thiết bị được phép không?
4. Người dùng có cần làm việc ngoại tuyến hoặc truy cập phần cứng local không?
5. Mức độ đồng nhất giữa máy dev, CI và môi trường triển khai quan trọng tới đâu?
6. Chi phí workspace có thể được giới hạn bằng quota, thời hạn và auto-stop không?

## 5. Mô hình workspace-as-code

Để môi trường có thể tái tạo, IDP nên định nghĩa workspace bằng cấu hình có phiên bản thay vì dựa vào thao tác cài đặt thủ công. Cấu hình mô tả toolchain, image, tài nguyên, dịch vụ phụ trợ, cổng kết nối và các tác vụ bootstrap.

Một workspace definition có thể chứa:

- Runtime và phiên bản compiler hoặc SDK.
- Base image hoặc dev container image.
- Công cụ như Git, CLI nền tảng, debugger và formatter.
- Dependency cần có để build và test.
- Resource profile CPU, RAM và storage.
- Dịch vụ phụ trợ như database giả lập, queue hoặc cache dùng cho local test.
- Port hoặc endpoint được phép truy cập.
- Lệnh bootstrap, build, test và chạy ứng dụng.
- Secret reference và cách lấy credential qua identity.
- Chính sách persistence, idle timeout và thời hạn workspace.

Ví dụ cấu hình khái niệm:

```yaml
apiVersion: platform.example/v1
kind: DevelopmentWorkspace
metadata:
  name: http-service-java
spec:
  runtime:
    image: registry.example/dev/java-toolchain:21
    java: "21"
    buildTool: maven
  resources:
    cpu: "4"
    memory: 8Gi
    storage: 30Gi
  tools:
    - git
    - platform-cli
    - debugger
  tasks:
    bootstrap: ./scripts/dev-setup.sh
    test: ./mvnw test
    run: ./mvnw spring-boot:run
  services:
    - name: postgres-test
      mode: ephemeral
  lifecycle:
    idleTimeoutMinutes: 60
    persistentHome: true
```

Đây là ví dụ schema minh họa, không phải định dạng chuẩn của một nhà cung cấp. IDP cần xác định schema thực tế, validate trước khi cấp workspace và ghi rõ phần nào là lựa chọn người dùng, phần nào do nền tảng quản lý.

### 5.1. Cấu hình dùng chung và cấu hình theo dự án

Có thể tách base workspace image do đội nền tảng duy trì khỏi cấu hình riêng của repository. Base image chứa runtime, công cụ bảo mật và CLI chuẩn; repository khai báo dependency và tác vụ của dự án. Cách này giúp cập nhật công cụ nền tảng mà không cần sao chép toàn bộ cấu hình vào từng repository.

### 5.2. Phiên bản hóa và khả năng tái tạo

Gắn version hoặc digest cho image và schema. Nếu chỉ tham chiếu tag mutable như `latest`, hai workspace được tạo ở thời điểm khác nhau có thể nhận toolchain khác nhau. Lockfile, dependency pinning và image digest giúp tái tạo môi trường ổn định hơn.

Khi nâng cấp image, cần kiểm tra tương thích với runtime, extension và script của dự án. Công bố thời hạn hỗ trợ và kế hoạch deprecation để nhóm có thời gian chuyển đổi.

## 6. Cấp phát và kết nối remote workspace

Remote workspace cần một control plane để tiếp nhận yêu cầu, kiểm tra quyền, chọn profile và cấp compute cùng storage.

Một kiến trúc logic có thể gồm:

- **Portal/API:** người dùng chọn workspace template và gửi yêu cầu.
- **Workspace controller:** điều phối tạo, khởi động, tạm dừng và xóa workspace.
- **Scheduler/provisioner:** chọn cluster, node hoặc máy ảo phù hợp với profile.
- **Image registry:** cung cấp base image đã được kiểm thử.
- **Persistent storage:** giữ working tree hoặc dữ liệu cần tồn tại qua các lần dừng.
- **Identity và secrets:** cấp danh tính workload, quyền repository và credential ngắn hạn.
- **Network gateway:** cung cấp kết nối IDE/SSH và giới hạn luồng mạng.
- **Observability:** ghi nhận trạng thái workspace, tài nguyên, lỗi và thời gian sẵn sàng.

```mermaid
flowchart TD
    U[Developer] --> P[IDP Portal / API]
    P --> A[Identity, policy và quota]
    A --> C[Workspace controller]
    C --> S[Scheduler / Provisioner]
    S --> I[Workspace image]
    S --> V[Persistent volume]
    S --> W[Remote workspace runtime]
    U --> G[Secure access gateway]
    G --> W
    W --> R[Repository và dependency services]
    W --> M[Secrets và workload identity]
    W --> O[Logs, metrics và audit]
    O --> P
```

Workspace chỉ nên được công bố cho người dùng sau khi bootstrap hoàn tất và health check đạt. Nếu cấp phát thành công nhưng clone repository hoặc cài dependency thất bại, trạng thái cần chỉ ra bước lỗi và cách thử lại.

### 6.1. Thời gian sẵn sàng

Workspace có thể cần tải image lớn, mount volume, clone repository và khởi tạo dependency. Có thể giảm thời gian chờ bằng image prebuild, cache package, volume snapshot hoặc warm pool. Những tối ưu này cần được đo bằng dữ liệu thực tế và có giới hạn chi phí.

### 6.2. Kết nối từ IDE

IDE local có thể kết nối tới remote backend qua SSH hoặc giao thức remote development. Một số nền tảng cung cấp IDE chạy trên trình duyệt. Dù dùng cách nào, gateway cần xác thực người dùng, giới hạn session, mã hóa kết nối và audit truy cập. Không nên mở cổng workspace trực tiếp ra Internet mà không có lớp xác thực và kiểm soát mạng.

## 7. Quản lý mã nguồn và dữ liệu workspace

Remote workspace thường chứa working tree, build cache, file tạm, extension và cấu hình cá nhân. Cần phân biệt dữ liệu nào có thể tái tạo và dữ liệu nào cần giữ.

| Thành phần | Hành vi thường phù hợp | Lưu ý |
|---|---|---|
| Source of truth của mã nguồn | Git repository | Commit/push thường xuyên; không coi volume workspace là bản sao lưu duy nhất |
| Working tree chưa commit | Persistent volume nếu cần resume | Có thể mất nếu workspace ephemeral; cần nói rõ với người dùng |
| Build/package cache | Có thể cache hoặc xóa theo chính sách | Tránh cache dùng chung làm lộ dữ liệu hoặc dependency riêng |
| Extension và preference | Lưu theo user hoặc workspace profile | Kiểm soát nguồn extension và quyền thực thi |
| Dữ liệu test tạm thời | Ephemeral storage hoặc service riêng | Có thể reset khi workspace bị xóa |
| Secret | Secret manager hoặc credential ngắn hạn | Không lưu trong home directory hoặc image lâu dài |

Nếu workspace bị pause, volume có thể được giữ để resume. Nếu workspace bị delete, IDP cần công bố dữ liệu nào bị xóa, dữ liệu nào được giữ và thời hạn trước khi thu hồi. Với local workspace, tài liệu cũng cần hướng dẫn cách backup hoặc tái tạo môi trường.

Không nên đồng bộ toàn bộ thư mục workspace lên dịch vụ lưu trữ cá nhân nếu dữ liệu có giới hạn vị trí hoặc chính sách bảo mật. Cần xác định rõ vị trí lưu, encryption at rest và quyền truy cập.

## 8. Bảo mật và quyền truy cập

Workspace là môi trường có thể chạy mã tùy ý do lập trình viên phát triển. Vì vậy, cần coi workspace như workload có rủi ro và giới hạn quyền theo nguyên tắc least privilege.

### 8.1. Danh tính và quyền

- Người dùng đăng nhập qua identity provider và MFA theo chính sách.
- Workspace gắn với user, nhóm, service hoặc project có owner rõ ràng.
- Quyền truy cập repository và tài nguyên nội bộ được cấp theo scope cần thiết.
- Workspace không dùng chung service account quản trị giữa nhiều người dùng.
- Credential nên ngắn hạn và được cấp khi cần; thu hồi khi workspace hoặc quyền kết thúc.

### 8.2. Network và egress

Remote workspace có thể nằm gần các dịch vụ nội bộ, do đó cần giới hạn network access. Chỉ mở dependency cần thiết; kiểm soát outbound tới Internet, package registry và endpoint nội bộ. Với local development, VPN hoặc agent truy cập cần tuân theo thiết bị và nhóm được phép.

Không cấp quyền kết nối production chỉ vì người dùng cần phát triển. Hãy dùng dữ liệu giả lập, sandbox hoặc service test; truy cập production cần quy trình và quyền riêng.

### 8.3. Image và extension

Base image cần được vá, quét và xây từ nguồn đáng tin cậy. Extension IDE và công cụ cài thêm có thể thực thi mã; nên có danh sách được phép hoặc cơ chế đánh giá theo rủi ro. Workspace cần được tái tạo từ image mới khi có lỗ hổng nghiêm trọng.

### 8.4. Cô lập giữa người dùng

Không để workspace của người dùng này đọc volume, process, socket hoặc credential của người dùng khác. Mức cô lập có thể là container, VM hoặc sandbox chuyên dụng tùy threat model. Với workload có yêu cầu bảo vệ cao, VM hoặc boundary mạnh hơn có thể phù hợp.

## 9. Quản lý secrets trong môi trường phát triển

Developer cần credential để tải dependency riêng, truy cập service test hoặc gọi API. Nhưng việc cấp credential phải có phạm vi và thời hạn rõ.

- Không đưa secret vào image, template hoặc repository.
- Dùng secret manager và workload identity để cấp credential lúc cần.
- Tách credential development khỏi staging và production.
- Chỉ cấp quyền đọc/ghi tới tài nguyên phục vụ workspace cụ thể.
- Ưu tiên token ngắn hạn hoặc credential có thể thu hồi.
- Không ghi secret vào terminal history, shell trace hoặc log của bootstrap script.
- Khi workspace bị xóa hoặc user rời nhóm, thu hồi identity và credential liên quan.

Với local workspace, IDP có thể cung cấp CLI đăng nhập và lấy token theo người dùng. Với remote workspace, identity có thể gắn với workspace workload; tuy nhiên, cần phân biệt quyền của người dùng đang thao tác với quyền runtime của tiến trình trong workspace.

## 10. Hiệu năng và trải nghiệm lập trình

Workspace tốt cần phản hồi nhanh trong các thao tác thường xuyên: mở dự án, tìm kiếm, autocomplete, build, test và debug. Remote workspace chịu ảnh hưởng của network latency, vị trí vùng và hiệu năng storage.

Các yếu tố cần xem xét:

- **Vị trí:** đặt workspace gần người dùng hoặc dependency quan trọng để giảm độ trễ.
- **CPU/RAM:** cấp profile phù hợp với runtime và build; theo dõi saturation để điều chỉnh.
- **Storage I/O:** build có nhiều file nhỏ có thể bị chậm trên volume có latency cao.
- **Cache:** cache package và layer image giúp giảm thời gian bootstrap nhưng cần phân vùng quyền và quản lý dung lượng.
- **Prebuild:** tạo workspace hoặc image trước cho repository phổ biến để giảm thời gian chờ.
- **Network:** tối ưu kết nối IDE, repository, package registry và dịch vụ test.
- **Resource resizing:** cho phép nâng profile khi cần nếu có policy và cơ chế restart phù hợp.

Không nên cấp profile lớn nhất cho mọi người dùng. Profile mặc định cần dựa trên workload phổ biến, có giới hạn và khả năng nâng cấp khi có bằng chứng cần thiết.

## 11. Vòng đời workspace

IDP nên quản lý workspace như tài nguyên có vòng đời, không phải máy chủ chạy vô thời hạn.

```mermaid
stateDiagram-v2
    [*] --> requested
    requested --> provisioning
    provisioning --> ready
    provisioning --> failed
    ready --> active
    active --> idle
    idle --> paused
    paused --> provisioning: resume
    active --> stopping
    idle --> stopping
    stopping --> stopped
    stopped --> provisioning: start
    ready --> deleting
    paused --> deleting
    stopped --> deleting
    deleting --> [*]
    failed --> provisioning: retry
    failed --> deleting
```

Các trạng thái và chuyển đổi cần được định nghĩa theo nền tảng. Vòng đời tham khảo:

1. **Request:** người dùng chọn template, profile và repository.
2. **Authorize:** IDP kiểm tra identity, quyền, quota và policy.
3. **Provision:** scheduler cấp compute, storage, network và identity.
4. **Bootstrap:** khởi tạo toolchain, clone repository và cài dependency.
5. **Ready/Active:** người dùng kết nối và phát triển.
6. **Idle/Pause:** workspace không hoạt động trong thời gian quy định; compute có thể dừng trong khi volume được giữ.
7. **Resume:** khởi động lại compute và phục hồi session hoặc working tree theo khả năng.
8. **Stop/Delete:** thu hồi compute, credential, network binding và dữ liệu theo retention.

Hành động pause, stop và delete cần được giải thích rõ. Người dùng phải biết file chưa commit có được giữ không, volume được lưu bao lâu và khi nào tài nguyên sẽ bị xóa tự động.

## 12. Chi phí, quota và sử dụng tài nguyên

Remote workspace tạo chi phí compute, storage, network, image registry và vận hành control plane. Nếu không có lifecycle và quota, workspace bị bỏ quên có thể tiếp tục tiêu thụ tài nguyên.

Các cơ chế quản lý thường gồm:

- Resource profile theo workload, ví dụ small, standard và large.
- Quota theo user, nhóm hoặc project.
- Idle timeout và auto-pause/auto-stop.
- Giới hạn số workspace hoạt động đồng thời.
- Thời hạn tối đa và cảnh báo trước khi hết hạn.
- Thu hồi workspace không còn owner hoặc repository liên quan.
- Theo dõi chi phí theo nhóm, project và loại profile.
- Cache quota và cleanup cho image, volume snapshot hoặc build artifact.

Không nên dừng workspace khi người dùng đang chạy một tác vụ dài mà không cảnh báo. Có thể phân biệt idle session với CPU/background job đang hoạt động; cung cấp grace period và cơ chế opt-in cho tác vụ được phép chạy lâu.

## 13. Tích hợp local và remote vào IDP

IDP có thể đưa cả hai lựa chọn vào cùng service catalog hoặc project onboarding flow. Người dùng chọn cách làm việc phù hợp với nhu cầu; hệ thống dùng cùng workspace definition để đảm bảo toolchain và task nhất quán.

Một luồng tham khảo:

1. Developer chọn repository hoặc template dự án.
2. IDP đọc metadata workload và các lựa chọn môi trường được hỗ trợ.
3. Người dùng chọn local native, local container hoặc remote workspace.
4. IDP hiển thị yêu cầu tài nguyên, network, dữ liệu và chi phí tương ứng.
5. Với local, IDP cung cấp bootstrap hoặc dev container config; với remote, IDP tạo operation để cấp workspace.
6. Workspace được kiểm tra toolchain, quyền repository, dependency và tác vụ test cơ bản.
7. Portal trả hướng dẫn kết nối, lệnh chạy và liên kết tài liệu.
8. IDP theo dõi trạng thái, sử dụng tài nguyên và vòng đời theo policy.

```mermaid
flowchart TD
    A[Developer chọn project] --> B[IDP đọc template và workspace definition]
    B --> C{Chọn mô hình phát triển}
    C -->|Local| D[Bootstrap hoặc local dev container]
    C -->|Remote| E[Provision remote workspace]
    D --> F[Validate toolchain và quyền]
    E --> G[Bootstrap và health check]
    G --> F
    F --> H[Developer bắt đầu build/test/debug]
    H --> I[IDP theo dõi trạng thái và lifecycle]
```

Việc dùng cùng định nghĩa workspace giúp các task như `test`, `lint` và `run` có tên và hành vi tương tự giữa local và remote. Tuy nhiên, cần công bố những khác biệt không thể loại bỏ như filesystem, network latency, hệ điều hành host và quyền truy cập thiết bị.

## 14. Ví dụ: chọn môi trường cho một dịch vụ API

Nhóm Commerce phát triển `order-status-api`, dùng Java, PostgreSQL và một số dependency nội bộ.

**Local container:** lập trình viên tải repository, mở dev container với JDK và Maven đã được pin version. PostgreSQL chạy dưới dạng container test; dữ liệu là synthetic. Nhóm có thể build và chạy unit test khi không kết nối VPN. Các tác vụ cần dependency nội bộ được thực hiện khi có quyền mạng phù hợp.

**Remote workspace:** lập trình viên chọn profile `standard` trong portal. IDP tạo workspace trong network zone được phép, gắn volume, clone repository, cấp workload identity và cài toolchain từ image đã kiểm thử. Workspace có thể truy cập database sandbox và package registry nội bộ mà không cần mở network từ máy cá nhân.

**Hybrid:** lập trình viên chỉnh sửa và chạy unit test local, sau đó khởi chạy integration test trên remote workspace có database sandbox và dependency nội bộ. Cùng repository, lockfile và task definitions được dùng ở hai nơi; kết quả test được lưu theo commit hoặc operation để truy vết.

| Nhu cầu của nhóm | Local container | Remote workspace |
|---|---|---|
| Chỉnh sửa và autocomplete | Phản hồi nhanh trên máy | Phụ thuộc kết nối IDE và mạng |
| Java/Maven version thống nhất | Dùng image dev container | Dùng image workspace chuẩn |
| PostgreSQL cho unit/integration test | Container local hoặc test service | Service test trong network được cấp |
| Dependency nội bộ | Cần VPN hoặc đường truy cập được phép | Có thể kết nối từ network zone của workspace |
| Build cần nhiều RAM | Giới hạn bởi máy cá nhân | Nâng profile theo quota |
| Làm việc ngoại tuyến | Có thể với dependency đã cache | Không phù hợp khi mất kết nối |
| Lưu working tree | Ổ đĩa local | Persistent volume theo policy |

Không có lựa chọn nào tốt nhất trong mọi trường hợp. IDP nên giúp nhóm chọn dựa trên công việc thực tế và có thể chuyển đổi khi nhu cầu thay đổi.

## 15. Vận hành và hỗ trợ workspace

Đội nền tảng chịu trách nhiệm duy trì image, scheduler, gateway, storage, identity integration và quy trình hỗ trợ. Service owner hoặc đội phát triển chịu trách nhiệm về dependency và task riêng của dự án.

Các hoạt động vận hành cần có:

- Cập nhật và quét base image, runtime, CLI và extension được hỗ trợ.
- Theo dõi thời gian provision, bootstrap và resume.
- Giám sát tỷ lệ workspace failed, capacity shortage và lỗi kết nối.
- Kiểm tra storage, snapshot, backup và quy trình xóa dữ liệu.
- Rà soát quyền, identity và credential hết hạn.
- Xử lý workspace stale, owner rời nhóm hoặc repository đã retire.
- Cung cấp tài liệu khắc phục lỗi thường gặp và kênh hỗ trợ có owner.
- Có phương án khi control plane hoặc vùng chạy workspace không sẵn sàng.

Nếu remote workspace không thể cấp phát, người dùng cần thấy nguyên nhân ở mức phù hợp như thiếu capacity, image lỗi hoặc policy deny; đồng thời có hướng chuyển sang local nếu dự án hỗ trợ. Không nên để lỗi chung “workspace unavailable” mà không có mã tham chiếu.

## 16. Đo lường chất lượng môi trường phát triển

Đánh giá capability bằng thời gian và khả năng hoàn thành công việc, không chỉ số workspace đã tạo.

| Nhóm | Chỉ số gợi ý | Câu hỏi cần trả lời |
|---|---|---|
| Onboarding | Thời gian từ khi có quyền tới lần build/test thành công đầu tiên | Người mới bắt đầu nhanh đến đâu? |
| Provisioning | Thời gian tạo, bootstrap và resume workspace | Workspace sẵn sàng đủ nhanh không? |
| Độ tin cậy | Tỷ lệ provision/bootstrap thành công, lỗi gateway | Người dùng có thường xuyên bị chặn không? |
| Hiệu năng | CPU/RAM/disk utilization, build duration, IDE latency | Profile có phù hợp workload không? |
| Adoption | Tỷ lệ local/remote theo nhóm, số workspace hoạt động | Lựa chọn có đáp ứng nhu cầu thực tế không? |
| Chi phí | Chi phí theo user/team/profile, idle resource hours | Tài nguyên có được sử dụng hiệu quả không? |
| Bảo mật | Image lỗi thời, credential tồn đọng, truy cập bất thường | Workspace có duy trì baseline bảo vệ không? |
| Trải nghiệm | Ticket hỗ trợ, mức hài lòng, tỷ lệ bỏ dở onboarding | Người dùng có tự xử lý được không? |

Nên đo cả thời gian tới kết quả hữu ích, chẳng hạn lần test đầu tiên thành công, thay vì chỉ đo thời gian VM chuyển sang trạng thái running. Một workspace đã chạy nhưng thiếu dependency hoặc không clone được repository chưa sẵn sàng cho lập trình viên.

## 17. Những sai lầm thường gặp

- **Ép mọi nhóm dùng remote workspace:** làm giảm khả năng ngoại tuyến và có thể tăng độ trễ. Hãy chọn theo nhu cầu và ràng buộc.
- **Cho rằng local luôn dễ dàng hơn:** máy cá nhân có thể thiếu tài nguyên hoặc không có quyền truy cập nội bộ. Hãy chuẩn hóa bootstrap và cung cấp remote khi cần.
- **Không pin version toolchain:** workspace tạo ở thời điểm khác nhau có thể hành xử khác nhau. Hãy quản lý image và dependency có phiên bản.
- **Lưu mã nguồn chưa commit trên workspace ephemeral mà không cảnh báo:** người dùng có thể mất công việc khi workspace bị xóa. Hãy quy định persistence và cảnh báo rõ.
- **Dùng chung credential giữa local và remote:** tăng phạm vi ảnh hưởng khi credential bị lộ. Hãy cấp identity và quyền riêng theo ngữ cảnh.
- **Mở network quá rộng:** workspace có thể trở thành đường truy cập tới production hoặc hệ thống nhạy cảm. Hãy giới hạn dependency và egress.
- **Không có auto-stop hoặc quota:** workspace nhàn rỗi tiếp tục tiêu thụ chi phí. Hãy quản lý idle lifecycle có grace period.
- **Đánh giá readiness chỉ bằng trạng thái compute:** workspace có thể chạy nhưng chưa clone code hoặc cài dependency. Hãy kiểm tra bootstrap và task cơ bản.
- **Không quản lý vòng đời image:** runtime cũ hoặc lỗ hổng tiếp tục được dùng. Hãy version hóa, vá và deprecate có thông báo.
- **Không có đường chuyển đổi:** người dùng bị mắc kẹt khi remote platform lỗi. Hãy công bố phương án local hoặc khôi phục phù hợp.

## 18. Kết luận

IDP nên cung cấp local development, local containerized workspace và remote workspace như những lựa chọn có tiêu chí rõ ràng. Local phù hợp với phản hồi nhanh, phần cứng hoặc thiết bị tại chỗ và khả năng làm việc ngoại tuyến. Remote phù hợp với workload nặng, dependency nội bộ, yêu cầu kiểm soát tập trung và môi trường có thể tái tạo. Hybrid kết hợp ưu điểm của hai mô hình khi ranh giới tác vụ và dữ liệu được xác định rõ.

Để cung cấp trải nghiệm nhất quán, hãy quản lý workspace-as-code, pin toolchain, cấp quyền theo least privilege, bảo vệ secrets, tách dữ liệu và network, quản lý lifecycle cùng chi phí, rồi đo thời gian tới kết quả phát triển đầu tiên. Khi người dùng có thể chọn môi trường phù hợp và IDP chịu trách nhiệm duy trì các defaults, việc bắt đầu dự án và cộng tác giữa các nhóm trở nên dễ dự đoán hơn.
