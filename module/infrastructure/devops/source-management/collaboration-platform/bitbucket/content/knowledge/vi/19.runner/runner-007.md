# Quản lý thông tin xác thực, phiên bản và vòng đời runner

## Mục tiêu bài học

Trong mô-đun **COLLABORATION_BITBUCKET**, nhóm phát triển sử dụng workspace, repository Git, phân quyền, nhánh, pull request, code review, merge checks và Bitbucket Pipelines để kiểm soát thay đổi mã. Khi cần chạy build trên mạng nội bộ, sử dụng phần cứng chuyên dụng hoặc đáp ứng yêu cầu môi trường, nhóm có thể cấu hình **self-hosted runner**: phần mềm nhận và thực thi các bước của Bitbucket Pipelines trên hạ tầng do tổ chức quản lý.

Cài đặt runner mới chỉ là bước đầu. Runner còn cần được quản trị suốt thời gian hoạt động: **bảo vệ credential**, **cập nhật phiên bản**, **theo dõi sức khỏe**, **điều phối khi bảo trì**, **thay thế khi bị lộ bí mật** và **thu hồi hẳn khi không sử dụng**. Một runner cũ hoặc cấu hình sai có thể khiến pipeline không chạy, tiêu hao tài nguyên hoặc tạo đường truy cập không mong muốn vào hạ tầng công ty.

Sau bài học, bạn có thể:

1. Phân biệt **runner registration/OAuth credentials**, **API token quản trị**, **Pipelines secured variables** và **credential bên ngoài** dùng bởi build.
2. Xác định owner, phạm vi repository/workspace, UUID, loại runner, labels, host và trạng thái vận hành.
3. Hiểu quy trình đăng ký runner an toàn, lưu thông tin xác thực đúng nơi và khắc phục khi credential thất lạc hoặc nghi bị lộ.
4. Đọc trạng thái **Unregistered, Online, Offline, Disabled**; phân biệt stop process với disable/delete runner.
5. Kiểm tra phiên bản runner, yêu cầu runtime và cập nhật Linux Docker, Linux Shell, Windows/macOS một cách có kế hoạch.
6. Thiết kế quy trình **bảo trì, rolling replacement, khôi phục sự cố, thay credential và decommission**.
7. Đọc dữ liệu runner qua Bitbucket Cloud REST API với quyền đọc tối thiểu.
8. Thực hành một run thử an toàn và lập checklist trước/sau thay đổi, không in secret hoặc chạy lệnh phá hủy trên máy thật.

> **Phạm vi:** Bài này sử dụng **Bitbucket Cloud Pipelines** và self-hosted runners. Bitbucket Data Center có cách quản lý khác. Các tên workspace, repository, runner, host và nhãn đều giả lập. Câu lệnh shell là ví dụ dành cho máy thử nghiệm; mọi thao tác dừng/xóa/đổi credential trên runner đang phục vụ production phải được owner phê duyệt và thực hiện trong cửa sổ bảo trì. Hướng dẫn của Atlassian và khả năng theo gói dịch vụ có thể thay đổi theo thời gian.

## 1. Runner nằm ở đâu trong hệ thống Pipelines?

### 1.1. Luồng thực thi

Một bước trong `bitbucket-pipelines.yml` có thể chạy trên hạ tầng cloud do Atlassian quản lý hoặc một **runner của tổ chức**. Khi YAML có `runs-on`, Bitbucket tìm runner Online có các label phù hợp và cấp việc cho runner.

~~~mermaid
flowchart LR
    A["Developer push / PR"] --> B["Bitbucket Cloud"]
    B --> C["Pipelines scheduler"]
    C --> D{"runs-on labels"}
    D -->|"Cloud mặc định"| E["Atlassian-hosted build"]
    D -->|"self.hosted + labels"| F["Self-hosted runner"]
    F --> G["Host / VM / Docker của tổ chức"]
    G --> H["Build, test, artifact và logs"]
    H --> I["Trạng thái step / pipeline"]
    E --> I
    I --> J["PR, reviewer, merge checks"]
~~~

Runner **không phải repository**, **không phải webhook**, và **không phải công cụ phê duyệt PR**. Runner thực thi mã lệnh theo quyền và môi trường được cấu hình cho step. Quyền quản trị runner không tự biến người dùng thành reviewer hay maintainer của repository.

### 1.2. Runner repository và workspace

| Phạm vi runner | Ai có thể sử dụng theo cấu hình | Khi nên chọn |
| --- | --- | --- |
| **Repository runner** | Steps của repository đã gắn runner, với label phù hợp | Đội nhỏ hoặc workload cần tách biệt quyền |
| **Workspace runner** | Steps từ nhiều repository thuộc workspace có thể được điều phối tới runner | Hạ tầng build chung, quản trị tập trung |
| **Atlassian-hosted step** | Dùng hạ tầng mặc định khi không chỉ định runner riêng | Build không cần tài nguyên riêng của tổ chức |

**Bảo mật:** Workspace runner có phạm vi dùng rộng hơn; mã từ nhiều repository có thể được cấp thực thi trên cùng hạ tầng. Với dự án có mức tin cậy khác nhau, nên tách runner theo repository/nhóm/ranh giới mạng và review quyền merge/YAML thay vì gom tất cả lên một máy.

### 1.3. Các loại runner khác nhau

| Loại | Nơi chạy lệnh build | Lưu ý quản trị |
| --- | --- | --- |
| **Linux Docker** | Container Docker được tổ chức quản lý | Theo dõi runner image, Docker daemon, disk, mounts và container runtime |
| **Linux Shell** | Shell trên máy Linux | Lệnh chạy trên host; thay đổi hệ thống có thể ảnh hưởng job kế tiếp |
| **Windows** | PowerShell trên Windows host | Theo dõi Windows service/process, PowerShell, Git, Java và file permissions |
| **macOS** | Shell trên máy macOS | Theo dõi Java/Git, quyền người dùng, build tools và trạng thái host |

**Ranh giới quan trọng:** Shell runner không cung cấp môi trường sạch như container riêng cho mỗi step. Các cài đặt phần mềm, thao tác filesystem hoặc thay đổi cấu hình hệ thống do một job tạo ra có thể ảnh hưởng job khác. Với Linux Docker, Docker socket và host mounts nếu được cấp quyền quá rộng cũng làm tăng rủi ro truy cập host; container không đồng nghĩa bảo mật tuyệt đối.

## 2. Hồ sơ quản trị tối thiểu cho mỗi runner

Mỗi runner cần một hồ sơ vận hành không chứa secret. Ví dụ:

| Trường | Giá trị ví dụ | Vì sao cần |
| --- | --- | --- |
| Runner name | `runner-orders-ci-01` | Nhận diện dễ hiểu khi xem UI |
| Runner UUID | `{RUNNER_UUID}` | Định danh ổn định khi đọc log/API |
| Scope | Repository `team-platform/orders-api` | Xác định tập repository được phép dùng |
| Type | Linux Docker x86_64 | Chọn image, yêu cầu runtime và lệnh bảo trì |
| Labels | `self.hosted`, `linux`, `team.orders` | Điều phối step qua `runs-on` |
| Host/VM | `ci-runner-01.internal` | Biết vị trí cần bảo trì |
| Owner | Nhóm Platform/DevOps | Ai được phê duyệt thay đổi |
| Current version | Ghi theo Build Setup/log | So với changelog và chính sách cập nhật |
| State | Online/Offline/Disabled/Unregistered | Theo dõi sức khỏe |
| Last successful job | Link run và thời điểm | Bằng chứng runner hoạt động |
| Credential owner | Secret manager và người quản lý | Xác định trách nhiệm, **không ghi giá trị** |
| Maintenance window | Lịch của nhóm | Tránh dừng step đang chạy |
| Recovery plan | Thay thế hoặc đăng ký mới | Giảm thời gian gián đoạn |

Không đưa `OAUTH_CLIENT_SECRET`, API token, mật khẩu registry, private key hoặc nội dung lệnh đăng ký đầy đủ vào bảng kiểm kê. Tài liệu inventory nên chỉ chứa **secret reference** (tên bản ghi hoặc đường dẫn trong secret manager), không chứa secret thật.

### 2.1. Kiểm tra trạng thái trong UI

Người có quyền quản trị tương ứng có thể:

- **Repository runner:** mở repository → **Repository settings → Pipelines → Runners**.
- **Workspace runner:** vào **Workspace settings → Pipelines → Workspace runners**.

Đọc name, labels, type, state và phiên bản/thông báo cập nhật nếu giao diện cung cấp. Vị trí các nút có thể thay đổi; luôn kiểm tra bạn đang xem **repository runner** hay **workspace runner** trước khi sửa hoặc xóa.

## 3. Phân biệt các nhóm thông tin xác thực

Chủ đề quan trọng nhất của bài này là **không đánh đồng mọi giá trị gọi là “token”**.

| Thông tin xác thực | Mục đích | Nơi xuất hiện | Cách xử lý |
| --- | --- | --- | --- |
| **Runner registration/OAuth credentials** | Để runner host xác thực với Bitbucket và nhận việc | Lệnh khởi tạo runner; các tham số/biến liên quan runner | Lưu trong hệ thống quản lý bí mật, giới hạn host/admin; nghi lộ thì thay danh tính runner |
| **Atlassian API token / OAuth access token dành cho admin** | Quản lý hoặc đọc runner qua REST API, tùy scope | HTTP Authorization của công cụ quản trị | Scope tối thiểu, thời hạn hợp lý, rotate/revoke riêng |
| **Repository/workspace access token** | Truy cập Git/API trong phạm vi được cấp | Job automation hoặc integration | Không dùng thay cho runner registration credentials |
| **Pipelines secured variables** | Chuyển credential ứng dụng/registry/cloud vào một build step | Workspace, repository hoặc deployment variables | Không hardcode trong YAML; bảo vệ scope và quyền xem |
| **SSH keys / registry credentials** | Clone dependency, lấy Docker image, triển khai | Secret manager, secure variables hoặc identity của job | Phân tách môi trường và rotate theo hệ thống cấp phát |
| **OIDC token ngắn hạn** | Trao đổi danh tính job với nhà cung cấp cloud (khi cấu hình) | Pipeline step sử dụng OIDC | Ưu tiên khi khả dụng thay vì key tĩnh lâu dài |

**Runner OAuth secret không phải Bitbucket API token mà developer có thể tự tạo để gọi REST.** Đổi repository API token **không tự đổi** OAuth credentials đã gắn với runner. Ngược lại, tạo runner mới không tự cập nhật registry password hoặc cloud credential dùng trong build.

### 3.1. Credential khi đăng ký runner

Khi chọn **Add runner**, Bitbucket hướng dẫn chọn tên, kiểu và labels rồi cung cấp **lệnh khởi tạo được cấu hình sẵn**:

- Với Linux Docker: lệnh Docker có thông tin nhận diện runner và credential.
- Với Linux Shell, Windows, macOS: hướng dẫn tải gói phần mềm và lệnh khởi động có token/credentials.
- Nội dung lệnh khởi tạo có secret và **chỉ xuất hiện một lần trong UI**.
- Lệnh/credential tạo cho **một runner** không nên dùng để khởi động nhiều runner song song.

Khi tạo runner, UI mặc định gán các label hệ thống như `self.hosted` và label kiến trúc/OS (`linux`, `linux.arm64`, `linux.shell`, `windows`, `macos`). Có thể thêm nhãn tùy chỉnh để giới hạn nhóm build.

Không sao chép nguyên lệnh chứa secret vào README, PR, wiki, chat, issue hoặc ticket công khai. Không gửi ảnh màn hình có chứa tham số credential. Nếu bắt buộc lưu để khôi phục, lưu bản mã hóa trong secret manager do tổ chức kiểm soát, phân quyền theo người vận hành và có audit trail.

### 3.2. Quy trình cấp phát credential an toàn

1. Xác định runner thuộc **repository** hay **workspace**, ai là owner và ranh giới tin cậy.
2. Tạo runner từ UI bằng tài khoản quản trị phù hợp.
3. Gán name/labels không tiết lộ thông tin nhạy cảm; giới hạn số nhãn theo UI.
4. Nhận startup command **một lần** trong phiên truy cập an toàn.
5. Chuyển các thông tin bí mật vào secret manager theo quy trình tổ chức; không commit chúng vào Git.
6. Chuẩn bị host: bản vá hệ điều hành, firewall, runtime, quyền service user và volume.
7. Chạy lệnh khởi tạo **trên đúng host** bằng tài khoản có quyền cần thiết, không bật shell tracing.
8. Mở Runner UI; kiểm tra runner chuyển từ **Unregistered** sang **Online**.
9. Chạy một **custom pipeline chỉ đọc** trên sandbox để xác minh scheduling.
10. Ghi hồ sơ vận hành không chứa credential thật, link run và người phụ trách.

### 3.3. Đặc biệt chú ý process arguments và Docker inspect

Một số kiểu runner truyền OAuth client ID/secret trong **environment hoặc command arguments**. Vì vậy:

- Trên máy nhiều người dùng, quyền xem process list, Docker metadata hoặc container inspection có thể làm lộ credential.
- Không chạy `docker inspect` rồi paste toàn bộ output lên chat/ticket; môi trường container có thể có `OAUTH_CLIENT_SECRET`.
- Không bật `set -x` trong script khởi động hoặc bật verbose logs chứa Authorization header.
- Không lưu plain-text startup command trong shell history dùng chung.
- Dùng máy/VM riêng với quyền SSH, sudo, Docker daemon và file permission được hạn chế.
- Với shell runner, đánh giá cả quyền của OS account dùng chạy job; ưu tiên user ít quyền và tách host theo ranh giới dữ liệu.

Nếu credential buộc phải tồn tại dưới dạng tham số mà local admin/root nhìn thấy, cần coi **host là vùng tin cậy** và kiểm soát quyền truy cập ở cấp hệ điều hành/network. Secure variables không đảm bảo che được mọi dạng biến được chương trình cố ý in hoặc mã hóa lại.

## 4. Khi credential bị mất, hết hiệu lực hoặc nghi bị lộ

### 4.1. Ba tình huống không giống nhau

| Hiện tượng | Phân loại | Cách xử lý |
| --- | --- | --- |
| Mất bản sao startup command nhưng runner hiện đang Online | Sự cố khả năng khôi phục | Kiểm tra backup trong secret manager; chuẩn bị tạo runner mới nếu cần khởi động lại |
| Runner Offline, log báo OAuth authentication failed/403 | Sai/không còn hiệu lực credential hoặc runner identity | Kiểm tra cấu hình, runner UUID, phạm vi; thay runner khi không thể khôi phục an toàn |
| Startup command/OAuth secret có thể đã lộ | Sự cố bảo mật | Cô lập, ngừng nhận job, tạo danh tính runner mới, xóa runner cũ và điều tra phạm vi lộ |

Một runner bị Offline không tự chứng minh secret đã bị lộ: host tắt, mất mạng, DNS, proxy, firewall hoặc runtime lỗi cũng gây Offline.

### 4.2. Không nhầm “đổi token” với “re-register runner”

Atlassian có cơ chế **Rotate** riêng cho các loại repository/project/workspace **access tokens**; đây là tài nguyên API/Git. Không suy luận rằng nút Rotate access token cũng xoay `OAUTH_CLIENT_SECRET` của runner hiện hữu.

Với runner registration credentials bị lộ hoặc mất và không có cách thay an toàn được công bố cho danh tính đó, quy trình thực dụng là **tạo runner mới qua Add runner**, nhận lệnh với credential mới, kiểm thử runner mới và **xóa đăng ký runner cũ** theo quy trình change management. Không tự tuyên bố có endpoint/nút “rotate runner OAuth secret” nếu giao diện hiện hành không hỗ trợ.

### 4.3. Quy trình thay runner khi nghi lộ credential

1. **Khai báo incident** với owner/security và khoanh vùng runner/repo/workspace.
2. Kiểm tra các steps đang chạy, deployment gần đây, artifact/log và quyền mạng mà runner có thể truy cập.
3. Hạn chế tiếp nhận job mới: disable runner cũ trong UI nếu có quyền, hoặc lên lịch dừng host theo quy trình khẩn cấp.
4. Trên host được kiểm soát, tạo **runner mới** cùng loại/labels phù hợp nhưng **credential mới**.
5. Kiểm thử run không có secret trên runner mới, xác minh branch/PR workflow.
6. Thay `runs-on` labels nếu cần; chờ/cắt chuyển các job mới.
7. **Delete runner cũ trong Bitbucket** để thu hồi đăng ký danh tính; sau đó dừng/xóa phần mềm hoặc container cũ trên host.
8. Rà soát và rotate **các secret khác** mà runner/job có thể đã truy cập: repository tokens, deployment tokens, SSH keys, registry credentials, cloud credentials.
9. Xóa bản startup command cũ khỏi nơi lưu không hợp lệ, hạn chế rò rỉ qua log/backup theo chính sách retention.
10. Ghi sự kiện, người phê duyệt, thời gian và bằng chứng khôi phục. Không công khai giá trị secret trong báo cáo.

Nếu môi trường bị nghi xâm nhập, **đừng tái sử dụng host/volume không đáng tin** để tiếp tục nhận job. Dựng host sạch, khôi phục từ nguồn đáng tin, đối chiếu nhật ký và chính sách an ninh.

## 5. Trạng thái và vòng đời runner

Theo hướng dẫn Troubleshoot Bitbucket Cloud runners, trạng thái được quản lý từ trang Runners:

| Trạng thái | Ý nghĩa | Hành động thường gặp |
| --- | --- | --- |
| **Unregistered** | Đã tạo đối tượng runner trong Bitbucket nhưng agent chưa chạy đăng ký thành công | Khởi động đúng lệnh; nếu không đăng ký trong **một tuần** có thể bị tự xóa |
| **Online** | Runner đã kết nối và sẵn sàng nhận step phù hợp | Theo dõi logs, phiên bản, tài nguyên và tải |
| **Offline** | Agent không khả dụng; có thể đã dừng hoặc không kết nối được | Kiểm tra host, process/container, network, OAuth và logs |
| **Disabled** | Runner bị tạm vô hiệu hóa để scheduler không cấp step mới | Bảo trì hoặc cô lập; enable lại sau kiểm tra |

### 5.1. Sơ đồ vòng đời thực tế

~~~mermaid
flowchart TD
    A["Add runner tại Bitbucket"] --> B["Unregistered"]
    B -->|"Chạy lệnh + xác thực"| C["Online"]
    B -->|"Quá thời hạn đăng ký"| H["Đăng ký bị xóa"]
    C -->|"Dừng agent / mất mạng"| D["Offline"]
    D -->|"Khôi phục agent + mạng"| C
    C -->|"Disable để bảo trì"| E["Disabled"]
    E -->|"Enable sau bảo trì"| C
    C -->|"Delete registration"| H
    D -->|"Delete registration"| H
    E -->|"Delete registration"| H
    H -->|"Nếu còn cần"| A
~~~

Sơ đồ minh họa các thao tác quản trị phổ biến; trạng thái chuyển đổi thực tế phụ thuộc API/UI và kết nối. **Disabled không có nghĩa Docker container/process tự dừng**, và **Offline không có nghĩa credential tự bị thu hồi**.

### 5.2. Bốn hành động thường bị nhầm

| Hành động | Trên Bitbucket | Trên host | Có thu hồi đăng ký không? |
| --- | --- | --- | --- |
| **Stop process/container** | Runner có thể trở thành Offline | Agent dừng | **Không** |
| **Disable runner** | Scheduler không tiếp tục gán step mới | Process có thể vẫn tồn tại | **Không** |
| **Restart runner** | Sau khi kết nối lại có thể Online | Agent khởi động lại | **Không**, nếu cùng identity |
| **Delete runner** | Xóa đăng ký runner khỏi Bitbucket | **Không tự bảo đảm** xóa container/process/secret còn trên host | **Có**, đối với registration bị xóa |

**Đừng chỉ xóa Docker container rồi coi credential đã thu hồi.** Nếu secret còn lưu trong backup/startup script, có thể vẫn tồn tại bản sao. Ngược lại, chỉ Delete trên UI không làm ổ đĩa/host tự sạch; phải xử lý cả hai bên.

### 5.3. Từ Offline đến Online

Khi runner bất ngờ Offline:

1. Xác nhận đúng runner UUID, scope và labels.
2. Kiểm tra host/VM có đang bật và đủ disk/RAM không.
3. Với Linux Docker, kiểm tra container và Docker daemon.
4. Với Linux Shell/macOS/Windows, kiểm tra tiến trình/service runner và runtime Java.
5. Kiểm tra outbound HTTPS/DNS/proxy tới endpoint Atlassian theo hướng dẫn firewall.
6. Mở `runner.log` và build step log; tìm lỗi xác thực, network, phiên bản.
7. Nếu cần restart, bảo đảm không có step đang chạy và được phép bảo trì.
8. Xác minh runner Online và chạy bước thử an toàn.

Không giải quyết lỗi Offline bằng cách bật toàn bộ inbound ports hoặc tắt TLS verification không có kiểm soát. Nếu proxy/CA nội bộ gây lỗi, phối hợp nhóm network/security xử lý chứng chỉ tin cậy.

## 6. Kiểm tra phiên bản runner

### 6.1. Tại sao phải cập nhật?

Runner là phần mềm chạy trên hạ tầng tổ chức, cần được cập nhật để nhận:

- Security fixes và bug fixes.
- Tương thích với thay đổi API/protocol của Bitbucket Cloud.
- Hỗ trợ Docker/runtime/OS và các tính năng mới.
- Cải tiến scheduler, log, cache/artifact và quản lý tài nguyên.

Không coi việc Bitbucket Cloud đã cập nhật đồng nghĩa runner tự cập nhật. **Runners thông thường cần được vận hành cập nhật thủ công**; tài liệu mô tả **Premium runners** có khả năng automatic updates và các tiện ích riêng theo gói/cấu hình. Vì vậy hãy kiểm tra loại runner trước khi lập kế hoạch.

### 6.2. Xác định phiên bản đang chạy

Trong log **Build Setup** của một step trên runner thường có thông tin:

~~~text
Runner name: runner-orders-ci-01
Runner UUID: {EXAMPLE_UUID}
Runner labels: self.hosted, linux, team.orders
Runner version: current: <CURRENT_VERSION> latest: <LATEST_VERSION>
~~~

Các giá trị ở trên là placeholder, không phải phiên bản hiện tại. Cần xem cả:

1. Runner version hiện chạy.
2. Phiên bản mới nhất được Atlassian công bố/changelog.
3. Docker image tag hoặc binary đang dùng thực tế.
4. Loại runner/kiến trúc CPU và compatibility.
5. Phiên bản host OS, Java, Git, Bash/PowerShell, Docker.
6. Những features yêu cầu phiên bản tối thiểu.

Xem **Runner Changelog** để biết breaking changes và cập nhật bắt buộc, không tự đoán số phiên bản mới nhất dựa trên tài liệu đã lưu.

### 6.3. Runtime requirements thay đổi theo version

Theo tài liệu Atlassian được tham khảo trong tháng 12/2026:

| Loại runner | Một số yêu cầu cần đối chiếu |
| --- | --- |
| **Linux Docker** | Host Linux 64-bit, Docker từ 19.03 trở lên, RAM khoảng 8GB tối thiểu cho host; runner container cần bộ nhớ riêng |
| **Linux Shell** | Java 11 cho runner dưới V6; **Java 25.0.2+** cho dòng V6 trở lên theo tài liệu hiện hành, Git 2.35+, Bash 3.2+, RAM/OS phù hợp |
| **Windows** | Windows 10+/Server 2019+, PowerShell 5+, Git 2.35+, Java tương thích theo dòng runner |
| **macOS** | macOS Catalina 10.15+ theo tài liệu, Git và Java tương thích, kiến trúc được hỗ trợ |

**Đây là ví dụ yêu cầu theo tài liệu hiện hành, không phải lời hứa vĩnh viễn.** Trước khi nâng major version, đọc lại [Runners — Supported platforms](https://support.atlassian.com/bitbucket-cloud/docs/runners/) và changelog để xác nhận runtime mới. Không cài Java hoặc Docker trực tiếp lên production host nếu chưa đánh giá workload và rollback.

## 7. Quy trình cập nhật Linux Docker runner

Đây là phần có lệnh shell để **tham khảo vận hành**. Không chạy trực tiếp trên runner đang xử lý job. Chỉ người quản trị host được phép thực hiện.

### 7.1. Trước cửa sổ bảo trì

1. Kiểm kê runner name/UUID, scope, labels, host, image, version và owner.
2. Xác định các pipeline đang chạy và số step trong queue; thông báo lịch bảo trì.
3. Nếu có thể, chuyển job mới sang runner khỏe mạnh khác cùng labels hoặc vô hiệu hóa scheduling trên runner cần cập nhật.
4. Chờ step đang chạy kết thúc; tránh stop giữa deployment/migration.
5. Kiểm tra credential khởi động runner còn lưu an toàn và **không bị lộ**.
6. Ghi lại lệnh start từ secret manager mà **không copy vào ticket/log**.
7. Kiểm tra đủ dung lượng để pull image mới và có kế hoạch rollback.

### 7.2. Kiểm tra container trước khi stop

Ví dụ chỉ đọc:

~~~bash
docker container ls \
  --format "table {{.Names}}\t{{.Image}}\t{{.Status}}"

docker image ls \
  --format "table {{.Repository}}\t{{.Tag}}\t{{.ID}}"
~~~

Các lệnh này liệt kê metadata container/image, **không in environment variables chứa secret**. Không dùng `docker inspect` trên container rồi chia sẻ nguyên output.

### 7.3. Stop và thay runner container

Sau khi xác minh đúng tên container do đội vận hành quản lý:

~~~bash
# Chỉ chạy SAU khi đã xác minh runner không còn step đang chạy.
docker container stop RUNNER_CONTAINER_NAME

# Loại bỏ container cũ; không xóa host volume hoặc Docker images tùy tiện.
docker container rm RUNNER_CONTAINER_NAME

# Tải image runner Atlassian hiện hành:
docker image pull \
  docker-public.packages.atlassian.com/sox/atlassian/bitbucket-pipelines-runner
~~~

`RUNNER_CONTAINER_NAME` phải được thay bằng tên **đã kiểm tra** trong thực tế. Ví dụ không chứa lệnh `rm -f`, `docker system prune -af` hoặc xóa volume vì chúng có thể gây mất dữ liệu/ảnh hưởng container khác.

Sau đó dùng **startup command đã lưu an toàn khi đăng ký runner** hoặc quy trình quản lý container/secret của tổ chức để khởi động lại instance với **cùng runner identity**, nếu credential còn hợp lệ. Không tự viết lại toàn bộ lệnh `docker run` từ trí nhớ vì có thể thiếu UUID, OAuth settings, mounts hoặc labels.

### 7.4. Sau khi cập nhật

1. Mở Runner UI, kiểm tra runner trở lại **Online**.
2. Đối chiếu runner UUID và labels với hồ sơ trước cập nhật.
3. Kiểm tra version mới trong Build Setup hoặc runner log.
4. Chạy custom pipeline sandbox chỉ đọc, ghi thời gian và run link.
5. Xác nhận step nhận đúng runner và kết thúc Successful.
6. Theo dõi CPU/RAM/disk, queue và lỗi network trong một khoảng quan sát hợp lý.
7. Cập nhật inventory, changelog và kết quả kiểm thử.
8. Chỉ bật tiếp nhận mọi workload khi kiểm tra đạt.

**Nếu runner không lên Online**, chưa nên xóa vội registration; kiểm tra Docker daemon, credential, proxy/firewall, image architecture và log. Nếu bản mới không tương thích, dùng kế hoạch rollback đã được duyệt hoặc tạo runner thay thế đã kiểm thử, không đổi đồng thời nhiều yếu tố.

## 8. Cập nhật Linux Shell, Windows và macOS

Những runner này không phải Linux Docker container mặc định. Quy trình cập nhật cần theo kiểu process và runtime thực tế:

1. Xác định service/process quản lý runner (systemd, launchd, Windows Task Scheduler/service hoặc lệnh shell).
2. Chờ job kết thúc, giới hạn job mới/disable runner trong thời gian bảo trì.
3. Stop đúng service/process runner; không dừng nhầm Java process khác trên host.
4. Sao lưu cấu hình vận hành **an toàn**: runner UUID, labels, tên service, working directory, secret reference; không sao chép secret vào báo cáo.
5. Tải bản runner mới từ nguồn Atlassian, kiểm tra phiên bản phù hợp và yêu cầu Java/Git/shell.
6. Cài/giải nén theo hướng dẫn đúng hệ điều hành trong thư mục được phép.
7. Khởi động lại bằng command/configuration hợp lệ, giữ hoặc đổi identity theo kế hoạch.
8. Kiểm tra Online, log và một step kiểm thử.
9. Nếu không tương thích, rollback theo bản đã chuẩn bị và thông báo owner.

Theo tài liệu cập nhật runner Atlassian:

| Loại | Nguồn cập nhật công bố |
| --- | --- |
| Linux Docker | Image trong `docker-public.packages.atlassian.com/sox/atlassian/bitbucket-pipelines-runner` |
| Linux Shell / macOS | `https://runners.bitbucket.org/downloads/runner.tar.gz` |
| Windows | `https://runners.bitbucket.org/downloads/runner.zip` |

Không chạy script tải từ URL tùy ý với quyền Administrator/root mà chưa xác minh nguồn và bước cài đặt. Với máy Windows/macOS dùng cho build signing, phải kiểm tra cả certificates/SDK/toolchains và quyền truy cập keychain bên cạnh runner version.

### 8.1. Vì sao cần quản trị môi trường shell cẩn trọng hơn?

Linux Shell, macOS và Windows runners chạy script trực tiếp trong môi trường host:

- Job có thể tạo file ngoài workspace.
- Một lệnh cài package có thể làm thay đổi job sau.
- File credential có thể còn tồn tại nếu script không dọn sạch.
- Nhiều runner trên cùng host có thể cạnh tranh CPU/RAM/disk hoặc dùng chung HOME/cache.
- User có quyền local tương ứng có thể đọc process/configuration/secret.

Do đó, ưu tiên host chuyên dụng, user ít quyền, tách workload không tin cậy, kiểm tra cleanup và thay credential định kỳ. Không đặt production SSH private key cố định trong HOME của runner rồi cho mọi PR truy cập.

## 9. Rolling maintenance và đảm bảo liên tục

### 9.1. Vì sao không nên cập nhật tất cả runner cùng lúc?

Nếu mọi runner cùng label bị dừng, steps mới không có runner Online khớp. Bitbucket có thể xếp hàng chờ khi runner bận, hoặc báo lỗi khi không có runner Online phù hợp. Với workspace lớn, việc dừng toàn bộ còn ảnh hưởng nhiều repository/nhóm.

Quy trình **rolling maintenance**:

~~~text
Có hai runner cùng labels trong cùng scope:
  runner-A (Online, version cũ)
  runner-B (Online, version cũ)

Bước 1: điều tiết queue, bảo trì runner-A
Bước 2: cập nhật A, xác nhận Online và test thành công
Bước 3: chuyển job qua A nếu cần
Bước 4: bảo trì runner-B
Bước 5: cập nhật B, xác nhận Online và test thành công
Bước 6: kết thúc thay đổi, cập nhật inventory
~~~

Không được hứa zero downtime nếu thực tế chỉ có **một runner**, workflow yêu cầu runner đặc biệt hoặc bước đang chạy dài. Hãy công bố cửa sổ bảo trì và dự kiến queue delay theo chính sách của tổ chức.

### 9.2. Tránh xung đột credential khi nhân bản runner

**Một runner identity không được dùng để chạy hai agent song song.** Mỗi instance nên có runner UUID/credentials riêng do Bitbucket tạo. Nếu clone VM hoặc Docker Compose template, không copy nguyên bộ `RUNNER_UUID` và `OAUTH_CLIENT_SECRET` sang instance mới để “scale”.

Để tăng capacity:

1. Tạo một runner registration mới.
2. Lấy startup command mới trong UI.
3. Cấp labels phù hợp theo thiết kế scheduler.
4. Khởi động trên host mới.
5. Xác minh trạng thái Online và scheduling.
6. Sau đó mới thêm capacity vào nhóm phục vụ production.

Nếu tổ chức dùng **Premium runners**, có thể có runner groups, autoscaling/automatic updates và cơ chế quản trị nâng cao; khả năng cụ thể phụ thuộc gói, phiên bản và cấu hình.

## 10. Disable, restart, delete và decommission

### 10.1. Disable để bảo trì tạm thời

Khi muốn runner tạm ngừng nhận công việc mới:

1. Mở đúng trang Runners theo scope.
2. Xác nhận name, UUID, host và labels.
3. Kiểm tra các steps đang chạy.
4. Thực hiện thao tác **Disable** nếu giao diện/quyền cho phép.
5. Xác nhận trạng thái **Disabled** và scheduler không gán step mới.
6. Stop agent/process nếu công việc bảo trì yêu cầu.
7. Sau khi sửa xong, kiểm tra host/secret/version, bật lại và xác nhận Online.

**Disable không phải thu hồi credential vĩnh viễn.** Nếu secret bị lộ, phải thực hiện quy trình thay identity và Delete runner cũ.

### 10.2. Restart khi lỗi thoáng qua

Restart có thể hợp lý khi:

- Dịch vụ runner treo mà host/resource/network đã ổn định.
- Docker container dừng bất ngờ.
- Có thay đổi cấu hình proxy hoặc phiên bản yêu cầu restart.
- Đã xác minh credential đúng và runner chưa bị xóa.

Trước restart, xác minh không có step nguy hiểm đang chạy và cân nhắc ảnh hưởng tới build status. Nếu credential sai, restart liên tục không giúp gì, chỉ làm log nhiễu.

### 10.3. Delete runner vĩnh viễn

Một runner không còn sử dụng phải được **decommission trên Bitbucket và trên host**. Quy trình:

1. Có phê duyệt decommission và danh sách những repository/steps phụ thuộc labels của runner.
2. Đưa runner ra khỏi scheduler hoặc đảm bảo có replacement Online.
3. Đợi các job hiện tại kết thúc; dừng agent/process.
4. Trong Runner UI, chọn đúng runner và **Delete** registration.
5. Trên host, xóa container/service/binary/workdir liên quan theo quy trình IT, không xóa dữ liệu của runner khác.
6. Xóa secret/credentials cũ khỏi hệ thống lưu trữ được quản lý và rà soát bản sao.
7. Cập nhật `runs-on` labels, inventory và monitoring nếu không còn runner phù hợp.
8. Kiểm tra pipeline sandbox/repo sau thay đổi.
9. Lưu biên bản: UUID, owner, lý do, ngày, người thực hiện, kết quả và nơi lưu log được phê duyệt.

**Xóa registration trên Bitbucket** và **xóa process/container trên host** là **hai thao tác khác nhau**. Không chỉ xóa một bên rồi tuyên bố đã decommission hoàn toàn.

### 10.4. Khi nào nên thay runner thay vì sửa trực tiếp?

| Tình huống | Hướng xử lý an toàn |
| --- | --- |
| Credential bị lộ hoặc có dấu hiệu dùng trái phép | Tạo identity mới, thu hồi runner cũ, điều tra incident |
| Host bị nghi xâm nhập | Cô lập và dựng host sạch; không chỉ restart |
| Máy cũ không đáp ứng yêu cầu Java/Docker/OS | Tạo host thay thế, chuyển workload rồi decommission |
| Cần chuyển từ repository runner sang workspace runner | Tạo runner scope mới, kiểm tra quyền, chuyển labels/steps, xóa cũ |
| Chỉ cần cập nhật phiên bản không đổi trust boundary | Có thể update tại chỗ sau khi kiểm tra backup/rollback |
| Runner Offline do DNS/proxy tạm thời | Chẩn đoán mạng trước; không xóa nếu không cần |

## 11. Label, quyền và cấu hình job liên quan vòng đời

### 11.1. Step được điều phối theo `runs-on`

Ví dụ runner sandbox Linux Docker có nhãn `self.hosted`, `linux`, `team.orders`. YAML:

~~~yaml
image: alpine:3.22

pipelines:
  custom:
    runner-health-check:
      - step:
          name: Safe self-hosted runner check
          runs-on:
            - self.hosted
            - linux
            - team.orders
          script:
            - echo "Runner scheduling test"
            - uname -s
            - test -s README.md
~~~

Đây là **custom pipeline**, chỉ chạy khi người được phép kích hoạt. Không dùng lệnh deploy, truy vấn dữ liệu nội bộ hoặc in credential. Nếu host dùng Linux Shell, phải thay label `linux` bằng `linux.shell` và xác minh shell/runtime tương thích. Windows/macOS dùng label tương ứng và shell commands thích hợp.

**Labels không cấp permission.** Labels chỉ giúp scheduler chọn runner; quyền truy cập repository, quyền khởi chạy pipeline, quyền deployment và quyền secret phải được cấu hình riêng. Không coi nhãn `env.prod` là một hàng rào bảo mật đủ để chặn người không được phép.

### 11.2. Khi đổi tên/nhãn runner

Trước thay đổi label:

1. Tìm các pipeline step đang tham chiếu label đó trong repository(s) mà bạn được phép quản lý.
2. Tạo/duy trì runner Online có bộ nhãn tương thích trong giai đoạn chuyển tiếp.
3. Đổi YAML qua PR có review, không sửa đồng loạt không kiểm soát.
4. Kiểm tra step chạy trên runner đúng, không bị queue/failed vì không tìm thấy match.
5. Dọn label cũ sau khi chắc chắn không còn dependency.

Đặc biệt với workspace runner, một thay đổi labels có thể ảnh hưởng **nhiều repository**. Không chỉ kiểm tra một pipeline đã xanh mà kết luận toàn workspace đã chuyển xong.

## 12. Quản lý qua Bitbucket Cloud REST API

### 12.1. Endpoint đọc runner

Bitbucket Cloud REST API 2.0 có endpoints để **liệt kê**, **đọc**, **tạo**, **cập nhật** và **xóa** runner. Trong bài này chỉ sử dụng **GET** nhằm tránh thay đổi môi trường.

| Mục tiêu | HTTP method và endpoint |
| --- | --- |
| Liệt kê repository runners | `GET /repositories/{workspace}/{repo_slug}/pipelines-config/runners` |
| Lấy repository runner theo UUID | `GET /repositories/{workspace}/{repo_slug}/pipelines-config/runners/{runner_uuid}` |
| Liệt kê workspace runners | `GET /workspaces/{workspace}/pipelines-config/runners` |
| Lấy workspace runner theo UUID | `GET /workspaces/{workspace}/pipelines-config/runners/{runner_uuid}` |
| Cập nhật runner (chỉ dành admin) | `PUT /.../runners/{runner_uuid}` |
| Xóa runner (chỉ dành admin) | `DELETE /.../runners/{runner_uuid}` |

Prefix API: `https://api.bitbucket.org/2.0`. Tránh nhầm đường dẫn `pipelines-config` với `pipelines_config` của một số nhóm API khác; endpoint runner dùng **dấu gạch nối**.

### 12.2. Scope API token

| Nhu cầu | API token scope | OAuth/Connect app scope |
| --- | --- | --- |
| Đọc runner | `read:runner:bitbucket` | `runner` |
| Tạo/cập nhật runner | `read:runner:bitbucket` và `write:runner:bitbucket` theo endpoint | `runner:write` |
| Xóa runner | `write:runner:bitbucket` theo endpoint | `runner:write` |

Ngoài scopes còn phải có quyền với repository/workspace liên quan. **Không dùng OAuth client secret của runner làm token quản trị cho REST API.** Job giám sát chỉ cần đọc metadata nên không được cấp Write/Delete.

### 12.3. Ví dụ GET không lộ token

Giả sử có **API token quản trị chỉ đọc** được cung cấp hợp lệ qua secret manager. Các request sau dùng placeholder; không chèn secret thật vào file Markdown:

~~~http
GET https://api.bitbucket.org/2.0/workspaces/team-platform/pipelines-config/runners
Authorization: Bearer <READ_ONLY_API_TOKEN>
Accept: application/json
~~~

~~~http
GET https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/pipelines-config/runners/{runner_uuid}
Authorization: Bearer <READ_ONLY_API_TOKEN>
Accept: application/json
~~~

Response trả metadata như `uuid`, `name`, `labels`, `state`, `created_on`, `updated_on` và `oauth_client`. Đừng in toàn bộ object `oauth_client` nếu không cần; chỉ xuất các trường inventory an toàn, tránh lộ thông tin xác thực. Danh sách có thể **phân trang**, cần đi theo `next` cho đến hết.

### 12.4. Cảnh báo khi tự động hóa quản trị

Khi công cụ tự động có quyền Write runner:

- Một lệnh DELETE nhầm UUID có thể làm mất khả năng scheduling.
- Việc thay state/labels có thể ảnh hưởng nhiều repository.
- Không cập nhật runner registration bằng API khi không có backup và recovery plan.
- Nên dùng approval, dry-run, log audit và scope tối thiểu.
- Không tự viết automation xóa các runner Offline vì chúng có thể chỉ đang bảo trì.
- Nếu dùng API cho decommission, phải xóa host resources/secret tương ứng; API DELETE không tự xóa chúng.

Bài này **không cung cấp lệnh DELETE có thể dán chạy ngay** để giảm nguy cơ người học vô tình xóa runner thật.

## 13. Giám sát runner và logs

### 13.1. Ba lớp quan sát

| Lớp | Dữ liệu | Mục đích |
| --- | --- | --- |
| **Runner UI/API** | Online/Offline/Disabled, UUID, labels, version nếu có | Phát hiện runner không khả dụng |
| **Host / runner.log** | Thông báo agent, OAuth, network, container hoặc runtime | Tìm nguyên nhân gốc ở hạ tầng |
| **Pipeline step logs** | Build Setup, output của script, runner name/UUID | Chẩn đoán lỗi một job cụ thể |

Build logs thường có thể xem trong **Repository → Pipelines → run → step**. Theo Atlassian, build/service logs được dọn khỏi host runner sau khi step hoàn tất theo cơ chế sản phẩm; runner agent log được lưu tùy OS và working directory. Không nghĩ mọi loại log nằm tại cùng một chỗ.

### 13.2. Tìm `runner.log`

Vị trí phổ biến theo tài liệu:

- Linux Docker: thư mục làm việc như `/tmp/<runnerUuid>/runner.log`, trừ khi đã đổi `WORKING_DIRECTORY`.
- Linux/macOS Shell: thư mục cài runner, thường là `atlassian-bitbucket-pipelines-runner/temp/<runnerUuid>/runner.log`.
- Windows: đường dẫn tương tự dưới `atlassian-bitbucket-pipelines-runner\temp\<runnerUuid>\runner.log`.

Ví dụ kiểm tra **không in secret** trên Linux:

~~~bash
# Cần thay đường dẫn cho đúng working directory được cấu hình.
tail -n 80 /tmp/EXAMPLE_RUNNER_UUID/runner.log
~~~

**Trước khi chia sẻ log**, kiểm tra và che token, Authorization headers, file paths nhạy cảm, private addresses nếu cần, username và thông tin khách hàng. Không chia sẻ `docker inspect` nguyên bản hoặc dump môi trường chỉ để tìm version.

### 13.3. Tín hiệu nên cảnh báo

- Runner chuyển Online → Offline bất ngờ, hoặc Offline kéo dài.
- Runner không cập nhật dù đã qua lịch bảo trì.
- Lỗi xác thực OAuth/401/403 lặp lại.
- Queue các steps có label phù hợp tăng hoặc chờ quá lâu.
- Disk đầy, OOM, container crash-loop, Java/PowerShell/Git lỗi.
- Runner bị gắn vào repository khác ngoài thiết kế hoặc labels đổi trái phép.
- Credential xuất hiện trong logs/issue/chat.
- Runner được đăng ký nhưng vẫn Unregistered quá lâu.
- Nhiều agent dùng cùng một runner UUID dẫn đến xung đột.

Đừng cảnh báo mỗi step Failed như một lỗi runner: unit test thất bại vì mã nguồn khác sự cố hạ tầng. Phân loại **test failure**, **runner unavailable**, **authentication issue** và **resource exhaustion** riêng.

## 14. Khắc phục sự cố theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cách xử lý an toàn |
| --- | --- | --- |
| **Unregistered** mãi | Chưa chạy lệnh, command sai host, credential thiếu | Kiểm tra việc đăng ký trong thời hạn; nhận lệnh mới nếu cần |
| **Offline** sau restart host | Agent/service không tự khởi động | Kiểm tra service manager, startup logs và quyền |
| **Disabled** | Admin tạm ngưng runner | Xác minh maintenance/incident, chỉ enable lại khi được phép |
| **OAuth 401/403** | Credential sai, identity runner đã bị xóa, trùng UUID | Kiểm tra registration; cần thì tạo runner mới với credential mới |
| **Không có runner phù hợp** | `runs-on` labels sai, runner Offline hoặc scope khác | Đối chiếu labels và repo/workspace, không xóa bừa |
| **Step xếp hàng dài** | Runner bận hoặc queue/concurrency hạn chế | Kiểm tra capacity, step đang chạy, lịch bảo trì |
| **Không chạy sau cập nhật** | Docker image sai kiến trúc, Java/Git/Bash lỗi, proxy | So compatibility, runner log và changelog |
| **Docker container name conflict** | Container cũ còn giữ tên | Xác nhận container và trạng thái job trước khi stop/remove |
| **Docker Hub rate limit** | Pull quá nhiều image | Registry mirror/cache hoặc xác thực registry được quản lý |
| **No space left on device** | Image/cache/log chiếm disk | Giám sát và dọn an toàn theo phạm vi, không prune toàn host tùy tiện |
| **Build được nhưng tool không tìm thấy** | Image/host thiếu runtime, PATH bị override | Kiểm tra image, PATH và dependencies |
| **Shell job ảnh hưởng job tiếp theo** | Shared filesystem/host side effects | Cô lập host, cleanup và ràng buộc quyền job |
| **Lộ credential trong log** | Bật tracing, in env/inspect hoặc script sai | Dừng chia sẻ, rotate/revoke theo loại secret, incident review |
| **Runner version outdated** | Chưa có lịch cập nhật, image/binary cũ | Chuẩn bị maintenance; update và kiểm tra lại |
| **API 403 khi GET runners** | API token thiếu `read:runner:bitbucket` hoặc thiếu quyền | Cấp đúng read scope/quyền, không cấp Admin tràn lan |
| **API không thấy runner** | Sai scope repository/workspace hoặc runner đã xóa | Đối chiếu UUID, endpoint và quyền |

### 14.1. Quy trình chẩn đoán nhanh

~~~text
Step không được xếp lên runner?
│
├── Đúng workspace/repository và runner scope?
├── runs-on có đủ đúng labels (self.hosted + OS + custom)?
├── Runner Online? Nếu Disabled/Offline → kiểm tra owner và host.
├── Có runner khác đang bận? → kiểm tra queue/concurrency.
└── Runner Online nhưng không nhận việc:
    ├── runner.log có OAuth/network errors?
    ├── version/runtime còn hỗ trợ?
    ├── proxy/firewall/DNS/SSL có hoạt động?
    └── UUID/identity trùng hoặc đã bị xóa?
~~~

**Quy tắc:** Không để người học sửa live credentials hoặc chạy lệnh stop/delete trên host khi chưa có owner, kế hoạch phục hồi và bằng chứng sự cố.

## 15. Tình huống thực tế

### 15.1. Thay người quản trị runner

Một nhân viên DevOps nghỉ dự án, trước đó giữ startup command trong thư mục cá nhân.

Hướng xử lý:

1. Xác định owner mới và hạ tầng host.
2. Kiểm tra quyền hệ điều hành, SSH, Docker, secret manager.
3. Xác nhận credential có nằm trong hệ thống quản trị được phép hay chỉ trên máy cá nhân.
4. Thu hồi quyền truy cập của người cũ theo quy trình IAM.
5. Nếu credential không thể kiểm soát hoặc nghi đã sao chép, **thay runner identity** và thu hồi runner cũ.
6. Chuyển inventory/log/recovery plan cho owner mới.
7. Chạy pipeline thử, xác nhận CI của repository vẫn hoạt động.

Chỉ đổi password Bitbucket của nhân viên không bảo đảm các credential runner được lưu riêng tự hết hiệu lực.

### 15.2. Nâng version lúc đang có build

Runner A đang chạy build release dài, runner B Online và có cùng labels.

Hướng xử lý: điều tiết job mới, chờ A hoàn tất, update A, xác minh Online và job thử; sau đó update B. Không stop container A khi một step deploy database đang chạy chỉ vì có thông báo phiên bản mới.

### 15.3. Nghi lộ OAuth credential trong ticket

Một screenshot lệnh Docker startup có thể chứa `OAUTH_CLIENT_SECRET` đã bị đăng vào ticket quá rộng quyền.

Hướng xử lý: giới hạn quyền ticket, thông báo Security, cô lập runner cũ, tạo runner mới, kiểm thử, Delete registration cũ; kiểm tra host/network/CI logs và các secret khác từng tiếp xúc. Không coi việc xóa screenshot là hoàn tất incident.

### 15.4. Runner Online nhưng pipeline không chạy

PR chứa:

~~~yaml
pipelines:
  custom:
    runner-smoke:
      - step:
          runs-on:
            - self.hosted
            - linux
            - team.payments
          script:
            - echo "Hello from sandbox"
~~~

Runner thực tế có labels `self.hosted`, `linux`, `team.orders`. Dù Online, scheduler không tìm được runner khớp **tất cả** labels. Cần sửa `runs-on` hoặc labels theo thiết kế và code review. Không gắn thêm label có vẻ “tiện” để cho mã Payments chạy trên host Orders nếu trust boundary không cho phép.

## 16. Bài thực hành A — Kiểm kê runner không xem secret

**Chỉ sử dụng runner sandbox hoặc dữ liệu được owner cấp quyền đọc.** Nếu không có quyền Admin, làm trên dữ liệu minh họa; không yêu cầu quyền cao chỉ để hoàn thành bài.

1. Mở Repository settings → Pipelines → Runners hoặc Workspace settings → Pipelines → Workspace runners.
2. Ghi name, scope, UUID (nếu được phép), type, labels, state.
3. Tìm version đang chạy qua Build Setup/log phù hợp.
4. Đối chiếu requirement của runner type với môi trường được ghi trong inventory.
5. Xác nhận owner, host location và maintenance plan.
6. Không copy bất kỳ startup command chứa token hoặc log có OAuth secret vào bảng.

| Trường | Kết quả mẫu |
| --- | --- |
| Name | runner-lab-01 |
| Scope | Repository sandbox |
| Type | Linux Docker |
| Labels | self.hosted, linux, training.ci |
| State | Online |
| Version | Đọc từ log, không đoán |
| Host | Sandbox VM do Platform quản lý |
| Secret location | Reference trong secret manager, không ghi giá trị |
| Last test | Link run sandbox |

### Câu hỏi sau bài A

- Nếu runner Online nhưng mọi build của một repository khác đều fail do không match label, nguyên nhân có thể nằm ở đâu?
- Workspace runner khác repository runner ở ranh giới dùng chung và rủi ro bảo mật như thế nào?

## 17. Bài thực hành B — Kiểm tra scheduling

Bài này yêu cầu có runner sandbox Online với labels tương ứng. **Không chỉnh runner của production** nếu bạn không có quyền.

YAML minh họa:

~~~yaml
image: alpine:3.22

pipelines:
  custom:
    check-runner-lifecycle:
      - step:
          name: Runner health smoke test
          runs-on:
            - self.hosted
            - linux
            - training.ci
          script:
            - echo "Runner smoke test started"
            - test -s README.md
            - echo "Runner smoke test completed"
~~~

Các bước:

1. Đảm bảo file `README.md` không rỗng, YAML được commit trên branch sandbox.
2. Trong Pipelines chọn **Run pipeline**, branch sandbox và `check-runner-lifecycle`.
3. Mở run → step → Build Setup/log.
4. Xác nhận step chạy trên runner name/UUID dự kiến.
5. Xác nhận log có hai dòng smoke test và status **Successful**.
6. Đối chiếu trạng thái runner trên Runners page sau run.
7. Ghi run URL, commit hash, UUID runner và thời gian; không ghi secret.
8. Không chạy thêm lệnh in environment để “chứng minh” credential.

**Nếu step không chạy:** kiểm tra type labels, scope, runner Online, queue và quota. Không lập tức tạo runner mới khi chưa xác minh lỗi label.

## 18. Bài thực hành C — Lập kế hoạch nâng cấp và thay credential

Bài C là **diễn tập trên giấy**, không thực thi lệnh dừng/xóa trên host thật.

### 18.1. Scenario

Workspace có hai runner cùng labels:

~~~text
runner-lab-A: Online, Linux Docker, version cũ
runner-lab-B: Online, Linux Docker, version cũ

Pipeline CI dùng:
  self.hosted
  linux
  training.ci
~~~

### 18.2. Viết change plan

1. Ghi owner, runner IDs, host và labels.
2. Ghi current/latest version cùng link changelog.
3. Chọn thứ tự A → B; kiểm tra build queue và maintenance window.
4. Xác định nơi lưu startup command an toàn và cách rollback.
5. Dự kiến disable/drain A, stop/remove container đúng tên, pull image, restart.
6. Xác định tiêu chí Online + smoke test thành công trước khi chuyển sang B.
7. Nếu test A không pass, dự kiến rollback/replacement thay vì tiếp tục B.
8. Mô tả hậu kiểm và cập nhật inventory.
9. Với trường hợp **credential của A bị lộ**, thay kế hoạch update tại chỗ bằng **create new registration → verify → remove old registration/host resources**.
10. Ghi rủi ro downtime, rủi ro secrets và những người cần phê duyệt.

### 18.3. Mẫu bảng nghiệm thu

| Tiêu chí | Trước thay đổi | Sau thay đổi |
| --- | --- | --- |
| A, B state | Online | Online |
| Version | Cũ, đã ghi | Mới, được kiểm tra trên log |
| Labels | Đã ghi | Giữ đúng hoặc đổi theo change plan |
| Workload CI | Chạy bình thường | Smoke test và CI tiếp tục chạy |
| Runner credentials | Được kiểm soát | Không lộ; đổi identity nếu cần |
| Build queue | Trong ngưỡng chấp nhận | Không bị kẹt do mất runner tương thích |
| Runtime | Đáp ứng version cũ | Đáp ứng version mới |
| Security | Không mở rộng quyền | Không phát sinh quyền/secret ngoài kế hoạch |
| Evidence | Link run và inventory | Link run, approval và change log |

## 19. Câu hỏi tự kiểm tra

1. Vì sao runner là một phần của hạ tầng CI/CD chứ không phải quyền Git?
2. Repository runner và workspace runner khác nhau về phạm vi sử dụng ra sao?
3. Lệnh startup runner chứa loại credential nào và vì sao không được commit vào Git?
4. API token quản trị runner có thay thế trực tiếp OAuth secret của runner host không?
5. Tại sao không nên dùng cùng runner UUID/credentials cho hai host chạy song song?
6. Vì sao `docker inspect` toàn bộ output có thể là nguồn rò rỉ bí mật?
7. Runner ở trạng thái **Unregistered** nghĩa là gì? Điều gì có thể xảy ra sau một tuần không đăng ký?
8. **Offline** và **Disabled** khác nhau thế nào?
9. Stop container có thu hồi runner registration không?
10. Delete runner trên Bitbucket có tự xóa filesystem/secret trên host không?
11. Khi phát hiện OAuth secret bị lộ, vì sao chỉ restart không đủ?
12. Vì sao phải kiểm tra runner changelog trước khi nâng major version?
13. Shell runner nguy hiểm hơn khi chạy mã không tin cậy ở điểm nào?
14. Với Linux Shell/Windows/macOS, vì sao Java/Git/shell version liên quan tới runner version?
15. Tại sao nên cập nhật từng runner thay vì tắt cả pool một lúc?
16. `runs-on` dùng để cấp quyền hay để chọn runner có labels phù hợp?
17. Nếu runner Online nhưng step không khớp labels, cần điều tra gì?
18. REST API nào liệt kê workspace runners và scope đọc tương ứng?
19. Vì sao người chỉ đọc runner không nên có scope Write/Delete?
20. Khi decommission, vì sao phải xử lý cả registration và host resources?
21. Nếu runner Offline do DNS, có cần xoay credential ngay không?
22. Vì sao pipeline có build xanh không tự bảo đảm host an toàn hoặc được phép deploy production?

### Gợi ý đáp án trọng tâm

- **Câu 4:** Không. Runner OAuth credential là danh tính agent; API token dùng cho công cụ/API và có vòng đời riêng.
- **Câu 7:** Runner đã được tạo nhưng chưa chạy đăng ký; có thể bị xóa tự động nếu quá một tuần.
- **Câu 8:** Offline không kết nối/không sẵn sàng; Disabled là chủ động chặn scheduler cấp step.
- **Câu 9:** Không, stop chỉ dừng process/container.
- **Câu 10:** Không; cần dọn host và secret riêng.
- **Câu 16:** Chọn runner phù hợp theo nhãn; không phải permission hay approval.
- **Câu 18:** `GET /workspaces/{workspace}/pipelines-config/runners`; API token scope `read:runner:bitbucket`.
- **Câu 20:** Xóa một phía không bảo đảm phía còn lại đã sạch/thu hồi danh tính.

## 20. Checklist trước khi đưa runner vào vận hành dài hạn

- [ ] Runner có owner rõ ràng, name/UUID/scope/type/labels/host được kiểm kê.
- [ ] Đã chọn repository/workspace scope theo ranh giới tin cậy, không chỉ theo sự tiện lợi.
- [ ] OAuth registration credentials được lưu an toàn; không xuất hiện trong Git/chat/ticket/log.
- [ ] API token dùng cho quản trị/giám sát được cấp scope tối thiểu và có vòng đời riêng.
- [ ] Các registry/cloud/SSH secrets của pipeline được phân quyền và luân chuyển độc lập.
- [ ] Host được harden: SSH/sudo/Docker access, network, OS patches và user permissions.
- [ ] Với Shell runner, đã đánh giá rủi ro lệnh chạy trực tiếp trên host.
- [ ] Với Docker runner, đã đánh giá container mounts, Docker daemon và disk cleanup.
- [ ] Đã xác nhận trạng thái **Online** và có smoke test không dùng secret.
- [ ] Biết cách phân biệt Unregistered/Online/Offline/Disabled và xử lý theo trạng thái.
- [ ] Có cơ chế xác định runner version và đối chiếu changelog.
- [ ] Đã kiểm tra yêu cầu Java/Docker/Git/PowerShell/Bash tương ứng phiên bản.
- [ ] Có lịch update định kỳ, maintenance window, rollback và phương án dự phòng capacity.
- [ ] Không dừng step đang triển khai trong lúc bảo trì trừ sự cố được duyệt.
- [ ] Không tái sử dụng cùng OAuth credentials/UUID cho nhiều host chạy song song.
- [ ] Có thủ tục thay identity và Delete registration khi credential bị lộ.
- [ ] Có quy trình decommission **cả Bitbucket registration và host resources**.
- [ ] Có logs/monitoring được kiểm soát và biết loại bỏ dữ liệu nhạy cảm khi báo cáo lỗi.
- [ ] YAML `runs-on` được review; labels không được nhầm thành cơ chế bảo mật.
- [ ] Đã kiểm tra CI/PR merge checks, không dùng runner để né code review hoặc deployment approval.
- [ ] Người quản trị hiểu tính năng/giới hạn Premium runners trước khi bật autoscale/automatic update.
- [ ] Không thực hiện Delete/Stop/Rotate trên production nếu chưa được cấp quyền và có change plan.

## Tài liệu tham khảo chính thức

- [Atlassian Support — Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/): khái niệm, runner types, yêu cầu hệ điều hành/runtime, scopes và khả năng Premium.
- [Atlassian Support — Adding a new runner in Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/adding-a-new-runner-in-bitbucket/): tạo repository/workspace runner, labels, startup command và OAuth credential chỉ hiển thị lúc tạo.
- [Atlassian Support — Configure your runner in bitbucket-pipelines.yml](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/): `runs-on`, labels, Linux/Windows/macOS và tính năng Premium theo version.
- [Atlassian Support — Set up runners for Linux Docker](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-runners-for-linux/): Docker prerequisites, khởi động runner và working directory.
- [Atlassian Support — Set up runners for Linux Shell](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-linux-shell/): Java/Git/Bash prerequisites, rủi ro môi trường shell và credential.
- [Atlassian Support — Updating a runner version](https://support.atlassian.com/bitbucket-cloud/kb/updating-a-runner-version/): quy trình stop → update → start cho Docker, Shell, Windows và macOS.
- [Atlassian Support — Troubleshoot Bitbucket Cloud runners](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-runners/): trạng thái runner, vị trí logs và lỗi thường gặp.
- [Atlassian Developer — Bitbucket Cloud REST API: Pipelines](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pipelines/): GET/PUT/DELETE repository và workspace runners, token scopes.
- [Atlassian Support — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): quản lý variables, secured values, deployment scope và giới hạn masking.
- [Atlassian Support — Rotate an access token for a repository](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-repository/): vòng đời repository access token **khác** với registration credential của runner.
- [Atlassian Runner Changelog](https://runners.bitbucket.org/): đối chiếu phiên bản, tính năng và bản sửa lỗi trước khi nâng cấp.

> **Ghi nhớ:** Một runner được vận hành an toàn khi có **danh tính riêng, credential được bảo vệ, phiên bản tương thích, trạng thái được giám sát, lịch bảo trì và kế hoạch thu hồi hoàn chỉnh**. Đừng nhầm stop với delete, runner OAuth với API token, hoặc Online với quyền được phép chạy mọi mã. Hãy kiểm soát cả Bitbucket registration lẫn host thực thi trong suốt vòng đời CI/CD.
