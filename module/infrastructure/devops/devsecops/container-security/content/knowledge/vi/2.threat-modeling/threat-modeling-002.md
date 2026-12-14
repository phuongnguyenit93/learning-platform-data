# Vẽ luồng dữ liệu cùng ranh giới tin cậy

> **Chương:** Mô hình đe dọa  
> **Mô-đun:** DEVSECOPS_CONTAINER_SECURITY

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định phạm vi, tài sản, tác nhân, điểm vào và giả định bảo mật của một hệ thống container.
2. Vẽ sơ đồ luồng dữ liệu (Data Flow Diagram — DFD) thể hiện tiến trình, kho dữ liệu, luồng thông tin và ranh giới tin cậy.
3. Nhận diện nơi danh tính, quyền hạn hoặc mức độ tin cậy thay đổi trong vòng đời build, phân phối và chạy workload.
4. Dùng STRIDE để tìm mối đe dọa trên từng thành phần và luồng dữ liệu, sau đó liên kết mối đe dọa với biện pháp kiểm soát và cách kiểm chứng.
5. Tạo mô hình đe dọa có thể bàn giao cho lập trình viên, nhóm nền tảng và nhóm bảo mật để cùng xử lý.

## 1. Mô hình đe dọa bắt đầu từ luồng dữ liệu

Mô hình đe dọa (threat modeling) là hoạt động mô tả có hệ thống cách một thành phần hoặc hệ thống hoạt động, tài sản nào cần bảo vệ, ai có thể tác động đến hệ thống, đường đi nào có thể bị lợi dụng và kiểm soát nào giảm được rủi ro. Mục tiêu là tìm vấn đề **trước khi** chúng trở thành sự cố production.

Với container, chỉ nhìn vào một Pod hoặc một Dockerfile thường không đủ. Một workload đi qua nhiều hệ thống và danh tính:

- Lập trình viên tạo mã nguồn, cấu hình và thay đổi dependency.
- Hệ thống quản lý mã nguồn nhận commit và kích hoạt pipeline.
- CI runner tải dependency, sử dụng công cụ build, tạo image và SBOM.
- Registry lưu image, chữ ký và thông tin nguồn gốc build.
- Hệ thống triển khai gửi yêu cầu đến Kubernetes API; admission kiểm tra yêu cầu trước khi tạo workload.
- Container runtime trên node tải image và khởi chạy container.
- Ứng dụng đọc secret, gọi dịch vụ nội bộ hoặc API bên ngoài, ghi log và phát telemetry.
- Công cụ giám sát và đội phản ứng nhận tín hiệu để phát hiện hành vi bất thường.

Mỗi lần dữ liệu, artifact, credential hoặc lệnh điều khiển đi từ thành phần này sang thành phần khác đều có thể tạo ra một đường tấn công. Vì vậy, một mô hình tốt phải trả lời được:

1. **Dữ liệu nào đang di chuyển?** Mã nguồn, dependency, image, SBOM, chữ ký, token, secret, cấu hình, dữ liệu nghiệp vụ, log hay lệnh điều khiển?
2. **Ai gửi và ai nhận?** Người dùng, CI job, registry, control plane, kubelet, container hay dịch vụ bên ngoài?
3. **Danh tính và quyền nào được dùng?** Ai xác thực, quyền được cấp ở đâu, có giới hạn theo thời gian và phạm vi không?
4. **Điều gì thay đổi khi đi qua ranh giới?** Dữ liệu có được kiểm tra, mã hóa, ký, xác thực, lọc hoặc ghi audit không?
5. **Nếu thành phần hoặc luồng bị kiểm soát, hậu quả là gì?** Kẻ tấn công có thể thay image, lấy secret, chiếm node, truy cập dữ liệu hoặc che giấu hoạt động không?

DFD là công cụ trực quan để trả lời các câu hỏi đó. Sơ đồ không phải bản vẽ mạng đơn thuần: nó mô tả **dữ liệu và quyền kiểm soát**, kể cả khi hai thành phần nằm cùng một mạng hoặc cùng một cluster.

## 2. Thành phần của sơ đồ luồng dữ liệu

Một DFD cơ bản gồm bốn loại phần tử và một lớp thông tin bổ sung:

| Phần tử | Ý nghĩa | Ví dụ trong container security |
|---|---|---|
| Tác nhân bên ngoài (External Entity) | Người, tổ chức hoặc hệ thống nằm ngoài phạm vi đang mô hình hóa nhưng trao đổi với nó | Lập trình viên, người dùng, nhà cung cấp dependency, API thanh toán |
| Tiến trình (Process) | Thành phần nhận dữ liệu, xử lý, biến đổi hoặc đưa ra quyết định | CI build job, image scanner, admission controller, ứng dụng trong Pod |
| Kho dữ liệu (Data Store) | Nơi dữ liệu được lưu và có thể được đọc/ghi | Git repository, registry, secret manager, cơ sở dữ liệu, hệ thống log |
| Luồng dữ liệu (Data Flow) | Dữ liệu hoặc thông điệp đi từ một phần tử sang phần tử khác | Commit, token, image layer, manifest, truy vấn API, audit event |
| Ranh giới tin cậy (Trust Boundary) | Vị trí các giả định về danh tính, quyền, kiểm soát hoặc mức độ tin cậy thay đổi | Máy lập trình viên sang CI, CI sang registry, Pod sang dịch vụ dữ liệu |

Trong DFD, mũi tên phải thể hiện **hướng truyền**. Một kết nối hai chiều nên được tách thành hai luồng nếu hai chiều mang dữ liệu hoặc quyền khác nhau. Ví dụ, CI push image lên registry và node pull image từ registry là hai luồng riêng, với danh tính và quyền khác nhau.

### 2.1. Mô tả luồng dữ liệu đủ để đánh giá rủi ro

Đặt tên cho mũi tên là chưa đủ. Với mỗi luồng quan trọng, ghi lại:

- **Nguồn và đích:** tiến trình/kho dữ liệu nào gửi, thành phần nào nhận.
- **Nội dung:** loại dữ liệu, định dạng, độ nhạy và mức toàn vẹn cần bảo vệ.
- **Giao thức/kênh:** HTTPS, API Kubernetes, giao thức registry, volume mount, message queue, socket hoặc kênh nội bộ.
- **Danh tính:** user, service account, workload identity, token CI, certificate hay danh tính máy.
- **Quyền:** read, write, push, pull, deploy, execute, administer hoặc quyền truy cập dữ liệu cụ thể.
- **Bảo vệ:** xác thực hai đầu, mã hóa khi truyền, kiểm tra chữ ký/digest, lọc đầu vào, phân quyền, audit.
- **Vòng đời:** dữ liệu tồn tại bao lâu, có bản sao/cache/log hay không, ai có thể xóa hoặc xoay vòng.
- **Hành vi khi lỗi:** từ chối, retry, fallback, mở quyền tạm thời hay tiếp tục với dữ liệu chưa xác minh.

Ví dụ, luồng **CI → registry** cần nêu rõ CI job nào được push vào repository nào, credential được cấp trong bao lâu, image được tham chiếu bằng tag hay digest, registry có audit sự kiện ghi hay không. Các chi tiết này cho biết liệu một job không liên quan có thể thay image production hay không.

### 2.2. Ranh giới tin cậy không chỉ là ranh giới mạng

Một trust boundary xuất hiện khi một luồng vượt qua nơi **các giả định bảo mật khác nhau** gặp nhau. Đó có thể là:

- Từ thiết bị cá nhân của lập trình viên sang hệ thống quản lý mã nguồn.
- Từ repository sang runner có quyền đọc source và sử dụng credential.
- Từ môi trường build sang registry phát hành.
- Từ registry sang cluster chấp nhận image để chạy.
- Từ Kubernetes control plane sang node và container runtime.
- Từ một namespace/workload sang namespace, service hoặc tenant khác.
- Từ container sang host kernel, filesystem, socket hoặc thiết bị của node.
- Từ workload nội bộ sang secret manager, database hoặc API bên ngoài.
- Từ cluster sang hệ thống log/monitoring có quyền đọc dữ liệu nhạy cảm.

**Không phải mọi trust boundary đều trùng với firewall.** Hai Pod cùng cluster vẫn có thể thuộc hai nhóm sở hữu, hai mức phân loại dữ liệu hoặc hai miền quyền khác nhau. Ngược lại, một service bên ngoài có thể được tin cậy ở một chức năng nhất định nhưng không được cấp quyền quản trị cluster.

Một kết nối TLS chỉ bảo vệ một số thuộc tính của kênh truyền. Nó không tự chứng minh rằng bên gửi có quyền thực hiện thao tác, image là an toàn, dữ liệu đầu vào hợp lệ hoặc tiến trình nhận không bị xâm nhập.

## 3. Chuẩn bị trước khi vẽ

### 3.1. Chốt phạm vi và câu hỏi bảo mật

Không nên bắt đầu bằng việc vẽ mọi dịch vụ của doanh nghiệp. Hãy chọn một workload, một luồng phát hành hoặc một thay đổi có ranh giới rõ. Ghi lại:

| Nội dung | Câu hỏi cần trả lời |
|---|---|
| Mục tiêu | Ta muốn bảo vệ điều gì hoặc đánh giá thay đổi nào? |
| Phạm vi | Thành phần nào được vẽ? Hệ thống nào chỉ được xem là phụ thuộc bên ngoài? |
| Môi trường | Local, CI, staging, production hay nhiều môi trường? |
| Chủ sở hữu | Ai hiểu ứng dụng, ai vận hành nền tảng, ai phụ trách bảo mật? |
| Tài sản | Mã nguồn, artifact, secret, dữ liệu nghiệp vụ, quyền cluster, log hay khóa ký? |
| Giả định | Những kiểm soát nào đang được giả định là có hiệu lực? Có bằng chứng không? |
| Ngoài phạm vi | Thành phần nào chưa được đánh giá và vì sao? |

Ví dụ phạm vi: “Đánh giá đường đi của image inventory-api từ pull request đến khi chạy trong namespace production, tập trung vào khả năng thay image, lộ credential và leo thang đặc quyền.” Phạm vi này cụ thể hơn “đánh giá bảo mật Kubernetes”.

### 3.2. Lập danh sách tài sản và mức độ quan trọng

Tài sản không chỉ là dữ liệu nghiệp vụ. Trong chuỗi cung ứng container, các tài sản quan trọng gồm:

| Tài sản | Thuộc tính cần bảo vệ | Hậu quả nếu mất kiểm soát |
|---|---|---|
| Source code và cấu hình build | Bí mật, toàn vẹn, nguồn gốc | Chèn mã độc hoặc thay đổi hành vi build |
| Dependency và base image | Nguồn gốc, tính toàn vẹn, khả năng cập nhật | Đưa thành phần bị xâm phạm vào image |
| CI runner và credential | Toàn vẹn, bí mật, giới hạn quyền | Chiếm quyền build hoặc phát hành artifact |
| Container image và digest | Toàn vẹn, nguồn gốc, tính sẵn sàng | Chạy image bị thay thế hoặc không thể truy vết |
| SBOM và provenance | Tính chính xác, liên kết với artifact | Không xác định được thành phần và nguồn build |
| Khóa ký/danh tính ký | Bí mật, toàn vẹn, khả năng thu hồi | Ký giả artifact hoặc làm mất khả năng xác minh |
| Kubernetes API và RBAC | Xác thực, phân quyền, audit | Tạo workload, đọc Secret hoặc sửa cấu hình trái phép |
| Secret và workload identity | Bí mật, phạm vi quyền, vòng đời | Truy cập database/API ngoài dự kiến |
| Node, kernel và runtime | Toàn vẹn, cô lập, khả năng quan sát | Thoát container, chiếm node hoặc ảnh hưởng nhiều workload |
| Dữ liệu nghiệp vụ và log | Bí mật, toàn vẹn, khả năng truy vết | Rò rỉ dữ liệu hoặc không điều tra được sự cố |

Phân loại dữ liệu theo chính sách của tổ chức. Một token CI có thể không phải dữ liệu khách hàng nhưng vẫn là tài sản có mức độ quan trọng cao vì nó có quyền ghi image production.

### 3.3. Xác định tác nhân và năng lực của họ

Tác nhân không chỉ là hacker bên ngoài. Hãy cân nhắc:

- Người dùng hợp lệ có thể thao tác vượt quá quyền được cấp.
- Lập trình viên hoặc tài khoản nhà thầu bị chiếm.
- Pull request từ fork hoặc contributor chưa được tin cậy.
- Dependency, base image hoặc action/plugin CI bị xâm phạm.
- Kẻ tấn công đã có quyền trong một Pod hoặc namespace.
- Tài khoản service, token hoặc khóa ký bị lộ.
- Quản trị viên cấu hình nhầm hoặc pipeline có lỗi.
- Thành phần nội bộ bị xâm nhập và được dùng làm bàn đạp sang hệ thống khác.

Mô hình hóa năng lực thực tế: tác nhân có thể gửi request từ Internet, tạo pull request, đọc log CI, push image, tạo Pod trong namespace hay truy cập node? Không gán cho mọi tác nhân quyền giống nhau.

## 4. Vẽ DFD theo từng lớp

Một phương pháp thực tế là vẽ từ tổng quan đến chi tiết. Có thể dùng giấy, Mermaid, công cụ mô hình hóa hoặc sơ đồ kiến trúc hiện có. Điều quan trọng là nhóm cùng hiểu các ký hiệu và giữ được liên kết giữa sơ đồ với mô tả luồng.

### 4.1. Lớp ngữ cảnh: hệ thống nhận và gửi dữ liệu với ai?

Bắt đầu bằng một tiến trình đại diện cho workload hoặc quy trình phát hành. Bao quanh nó là người dùng, hệ thống quản lý source, registry, cluster, secret manager, dịch vụ dữ liệu và hệ thống quan sát.

Ở lớp này, chỉ cần thể hiện:

- Phạm vi hệ thống.
- Tác nhân/hệ thống bên ngoài.
- Các luồng chính đi vào và đi ra.
- Các trust boundary quan trọng.

Không cần đưa từng container, từng port hoặc mọi API vào sơ đồ tổng quan. Mục tiêu là nhận ra những miền tin cậy và phụ thuộc có thể mở rộng phạm vi rủi ro.

### 4.2. Lớp tiến trình và kho dữ liệu

Phân rã tiến trình tổng quát thành các thành phần có trách nhiệm bảo mật khác nhau. Ví dụ, “CI/CD” có thể tách thành source checkout, dependency resolution, build, scan, SBOM generation, signing và publish. “Kubernetes” có thể tách thành API server/admission, scheduler, kubelet/runtime và workload.

Tách thành phần khi một trong các yếu tố sau khác nhau:

- Danh tính hoặc quyền được dùng.
- Chủ sở hữu vận hành.
- Loại dữ liệu được xử lý.
- Mức độ tin cậy hoặc khả năng bị tác động.
- Biện pháp kiểm soát và hậu quả nếu bị xâm phạm.

Đừng tách thành hàng trăm ô nhỏ đến mức không còn thấy đường đi của dữ liệu. Một DFD tốt phải giúp nhóm tìm được đường tấn công, không phải sao chép toàn bộ sơ đồ triển khai.

### 4.3. Lớp luồng chi tiết

Với mỗi mũi tên, ghi dữ liệu và quyền đi kèm. Ví dụ:

| ID luồng | Nguồn → đích | Dữ liệu/thao tác | Danh tính và quyền | Câu hỏi bảo mật |
|---|---|---|---|---|
| F1 | Developer → Git | Commit, pull request, cấu hình pipeline | Tài khoản người dùng, quyền ghi branch | Có review, bảo vệ branch và xác minh nguồn đóng góp không? |
| F2 | Git → CI runner | Source, metadata commit, trigger | CI workload identity, quyền checkout | PR không tin cậy có thể đọc secret hoặc chạy job có quyền cao không? |
| F3 | CI → dependency registry | Package request, metadata dependency | Token read hoặc danh tính được phép | Dependency có được pin/kiểm tra nguồn không? |
| F4 | CI → image registry | Image, SBOM, provenance, chữ ký | Danh tính build có quyền push theo repository | Có thể ghi đè image hoặc phát hành artifact không đúng nguồn không? |
| F5 | Deployment system → Kubernetes API | Manifest, image digest, cấu hình Pod | Service account/deployer role | Ai có thể tạo Pod, đổi image, mount Secret hoặc cấp quyền? |
| F6 | Node/runtime → image registry | Pull image theo digest | Node/workload credential chỉ có quyền pull | Node có thể pull image ngoài repository được phép không? |
| F7 | Pod → Secret manager | Yêu cầu lấy secret | Workload identity, quyền đọc secret cụ thể | Pod có thể mạo danh workload khác hoặc đọc quá phạm vi không? |
| F8 | Pod → database/API | Truy vấn, dữ liệu nghiệp vụ, token | Danh tính dịch vụ, quyền theo tài nguyên | Có giới hạn mạng, quyền và dữ liệu trả về không? |
| F9 | Pod/node → telemetry | Log, event, metric, audit | Agent/collector identity, quyền ghi | Log có làm lộ secret? Ai được đọc hoặc sửa log? |

Nếu một luồng có cả dữ liệu và quyền điều khiển, hãy ghi cả hai. Ví dụ manifest chứa image, securityContext, serviceAccountName và volumes; đây là dữ liệu cấu hình nhưng cũng có thể yêu cầu cluster thực hiện hành động với quyền cao.

## 5. Nhận diện và đặt ranh giới tin cậy

### 5.1. Cách quyết định một ranh giới có cần thể hiện

Đặt ranh giới khi một luồng đi qua một thay đổi đáng kể về:

1. **Danh tính:** từ tài khoản con người sang service account, từ job build sang node identity, hoặc từ workload này sang workload khác.
2. **Quyền:** từ read sang write, từ namespace ứng dụng sang cluster scope, từ container sang host.
3. **Quản trị:** từ hệ thống do đội này quản lý sang hệ thống do nhà cung cấp/đội khác quản lý.
4. **Mức tin cậy của đầu vào:** từ source do contributor gửi sang source đã review; từ image bất kỳ sang artifact có provenance được xác minh.
5. **Phân loại dữ liệu:** từ dữ liệu công khai sang secret, dữ liệu cá nhân hoặc dữ liệu nghiệp vụ nhạy cảm.
6. **Mức phơi lộ:** từ mạng nội bộ sang Internet, hoặc từ workload private sang endpoint công khai.

Không nên vẽ ranh giới chỉ vì hai tiến trình nằm trên hai máy khác nhau. Ngược lại, hai container trên cùng node vẫn có thể cần một ranh giới nếu chúng thuộc tenant khác nhau hoặc một container có quyền truy cập host.

### 5.2. Bảng miền tin cậy tham khảo cho container

| Miền | Thành phần điển hình | Giả định cần kiểm chứng |
|---|---|---|
| Z0 — Đầu vào chưa tin cậy | Internet, người dùng, fork, dependency bên ngoài | Nội dung có thể độc hại, giả mạo hoặc chứa dữ liệu bất thường |
| Z1 — Thiết bị và tài khoản phát triển | Laptop, IDE, credential lập trình viên | Thiết bị/tài khoản có thể bị chiếm; quyền ghi source cần giới hạn |
| Z2 — Source control | Git repository, branch protection, webhook | Chỉ thay đổi được review/ủy quyền mới được vào nhánh phát hành |
| Z3 — Build zone | Runner, build service, secret tạm thời, cache | Job có thể thực thi code; runner và credential phải được cô lập |
| Z4 — Artifact zone | Registry, SBOM, chữ ký/attestation | Artifact phải truy vết được; quyền push và pull khác nhau |
| Z5 — Cluster control plane | API server, admission, RBAC, deployment controller | Request phải được xác thực, phân quyền và kiểm tra policy |
| Z6 — Runtime zone | Node, kernel, runtime, Pod, volume | Container không mặc nhiên được tin cậy; cần giới hạn quyền và cô lập |
| Z7 — Dịch vụ dữ liệu/secret | Secret manager, database, queue | Workload chỉ được đọc/ghi tài nguyên đã cấp |
| Z8 — Quan sát và ứng phó | Log, audit, metrics, SIEM, alerting | Bằng chứng cần toàn vẹn, đủ thời gian lưu và giới hạn người đọc |

Các mã Z0–Z8 chỉ là cách đặt tên thuận tiện cho bài tập, **không phải chuẩn phân vùng bắt buộc**. Một tổ chức có thể gộp hoặc chia miền khác nhau theo kiến trúc, tenant và mô hình trách nhiệm.

### 5.3. Ghi rõ điều kiện vượt qua ranh giới

Một ranh giới có ý nghĩa khi nhóm trả lời được “điều gì phải đúng trước khi dữ liệu hoặc thao tác được phép đi qua?”. Dùng bảng sau để ghi nhận:

| Ranh giới | Điều kiện tối thiểu cần xem xét |
|---|---|
| Contributor → source control | Xác thực người dùng, quyền branch/repository, review, kiểm soát webhook |
| Source control → CI | Chỉ job phù hợp được chạy; phân biệt PR nội bộ và fork; secret không cấp cho job không tin cậy |
| CI → registry | Build identity được xác minh; quyền push theo repository; image được gắn digest; SBOM/provenance được liên kết |
| Registry → deployment | Chỉ nguồn được phép; xác minh chữ ký/danh tính/provenance; policy gắn với digest |
| Deployment → Kubernetes API | RBAC tối thiểu; admission kiểm tra image, security context và cấu hình Pod |
| Pod → host/node | Không cấp privileged, host namespace, hostPath hoặc capability nếu không có lý do và kiểm soát đặc biệt |
| Pod → Secret Manager | Workload identity riêng; quyền đọc theo từng secret; audit và xoay vòng |
| Pod → dịch vụ khác | Xác thực workload, quyền API tối thiểu, network policy/egress control |
| Runtime → hệ thống quan sát | Log không chứa secret; kênh gửi được xác thực; quyền đọc và thời gian lưu phù hợp |

Đây là danh sách câu hỏi, không phải khẳng định rằng mọi tổ chức đều có sẵn các kiểm soát đó. Ghi trạng thái **đã xác minh**, **chưa xác minh** hoặc **không áp dụng** cùng bằng chứng.

## 6. Ví dụ DFD cho vòng đời image và workload

Giả sử nhóm phát triển dịch vụ inventory-api. Mã nguồn được lưu trong Git, CI build image, registry lưu artifact, Kubernetes chạy workload. Pod lấy credential từ secret manager để truy cập database và gửi log đến nền tảng quan sát.

### 6.1. Sơ đồ tổng quan

```mermaid
flowchart LR
  subgraph Z0["Z0 - Dau vao chua tin cay"]
    Dev["Lap trinh vien / Contributor"]
    Dep["Dependency va base image"]
    User["Nguoi dung / API client"]
  end

  subgraph Z2["Z2 - Source control"]
    Git[("Git repository")]
  end

  subgraph Z3["Z3 - Build zone"]
    CI["CI runner / Build job"]
    Scan["Quet image va dependency"]
    SBOM[("SBOM / Provenance")]
    Sign["Ky artifact"]
  end

  subgraph Z4["Z4 - Artifact zone"]
    Registry[("Container registry")]
  end

  subgraph Z5["Z5 - Cluster control plane"]
    Deploy["Deployment controller"]
    API["Kubernetes API / Admission"]
  end

  subgraph Z6["Z6 - Runtime zone"]
    Node["Node / Container runtime"]
    Pod["inventory-api Pod"]
  end

  subgraph Z7["Z7 - Data services"]
    Secrets[("Secret manager")]
    DB[("Inventory database")]
    External["External API"]
  end

  subgraph Z8["Z8 - Observability"]
    Logs[("Log / Audit / SIEM")]
  end

  Dev -->|"Commit / Pull request"| Git
  Git -->|"Source / Trigger"| CI
  Dep -->|"Package / Base image"| CI
  CI -->|"Build output"| Scan
  Scan -->|"Scan result"| SBOM
  CI -->|"Image digest"| Sign
  SBOM -->|"Metadata"| Sign
  Sign -->|"Signed image + evidence"| Registry
  Deploy -->|"Manifest + digest"| API
  API -->|"Approved workload"| Node
  Node -->|"Pull request: digest"| Registry
  Registry -->|"Image manifest / layers"| Node
  Node -->|"Start container"| Pod
  User -->|"HTTPS request"| Pod
  Pod -->|"Workload identity request"| Secrets
  Secrets -->|"Scoped credential"| Pod
  Pod -->|"Authenticated query"| DB
  Pod -->|"Authorized API call"| External
  Pod -->|"Application events"| Logs
  Node -->|"Runtime / audit events"| Logs
```

Sơ đồ trên thể hiện các miền chính. Trong bản vẽ thực tế, cần đánh dấu rõ đường biên giữa các subgraph, bổ sung giao thức, danh tính và quyền. Ví dụ, CI → Registry dùng danh tính build có quyền push; Node → Registry dùng danh tính pull. Hai luồng không nên gộp thành một vì quyền và tác động khác nhau.

### 6.2. Mô tả các luồng trọng yếu

| Luồng | Nội dung cần ghi | Điểm cần kiểm tra |
|---|---|---|
| Commit → Git | Code, Dockerfile, chart, pipeline config | Review, branch protection, quyền ghi và nguồn contributor |
| Git → CI | Source, commit ID, trigger, metadata PR | Job có chạy code không tin cậy? Secret nào được cấp? |
| Dependency → CI | Package, base image, plugin/action | Nguồn, phiên bản, checksum/digest, khả năng bị thay thế |
| CI → registry | Image, SBOM, provenance, chữ ký | Runner có bị chiếm? Danh tính ký có đúng? Quyền push có bị dùng lại? |
| Deployment → API | Manifest, digest, service account, security context | Ai được deploy? Admission kiểm tra những điều kiện nào? |
| Node → registry | Image pull theo digest | Node chỉ có quyền pull? Có kiểm tra nguồn và digest không? |
| Pod → secret manager | Yêu cầu lấy secret | Workload identity có bị giả mạo? Quyền có quá rộng? |
| Pod → database | Truy vấn và dữ liệu trả về | Quyền theo vai trò, network path, mã hóa, audit |
| Pod/node → log | Event, process, network, request metadata | Log có lộ secret/PII? Có thể sửa/xóa dấu vết không? |

### 6.3. Phân biệt luồng dữ liệu và luồng điều khiển

Trong container platform, một số thao tác trông giống “cấu hình” nhưng có tác động điều khiển:

- CI trigger có thể khiến runner thực thi code do contributor cung cấp.
- Manifest có thể khiến Kubernetes tạo Pod với service account hoặc volume mount cụ thể.
- Admission policy có thể chấp nhận hoặc từ chối deployment.
- Deployment controller có thể thay replica và image.
- Pod có thể yêu cầu token để truy cập API hoặc secret manager.

Vì vậy, ngoài nội dung được truyền, hãy ghi rõ **thao tác mà bên nhận thực hiện**. Một manifest được gửi hợp lệ vẫn có thể yêu cầu quyền quá cao nếu admission không kiểm tra.

## 7. Dùng STRIDE để tìm mối đe dọa trên DFD

STRIDE là cách phân loại sáu nhóm mối đe dọa:

| Nhóm | Câu hỏi | Ví dụ trong container security |
|---|---|---|
| **S — Spoofing (Giả mạo)** | Kẻ tấn công có thể giả danh user, service, node hoặc build identity không? | Job giả danh danh tính build được phép ký/push image |
| **T — Tampering (Can thiệp dữ liệu)** | Code, image, manifest, SBOM, log hoặc dữ liệu có thể bị sửa trái phép không? | Image tag bị thay nội dung sau khi quét |
| **R — Repudiation (Chối bỏ hành động)** | Có thể phủ nhận thao tác vì thiếu bằng chứng hoặc log không đáng tin không? | Không liên kết được deployment với commit và người phê duyệt |
| **I — Information Disclosure (Lộ thông tin)** | Secret, token, dữ liệu hoặc metadata nhạy cảm có thể bị đọc trái phép không? | Token CI xuất hiện trong log hoặc layer image |
| **D — Denial of Service (Từ chối dịch vụ)** | Có thể làm cạn CPU, RAM, storage, connection hoặc năng lực điều khiển không? | Pod tạo workload vô hạn hoặc request làm cạn tài nguyên node |
| **E — Elevation of Privilege (Leo thang đặc quyền)** | Một danh tính hoặc tiến trình có thể lấy quyền cao hơn không? | Container có quyền truy cập Docker socket hoặc service account quá rộng |

Không phải mọi thành phần đều chịu mọi nhóm STRIDE như nhau. Hãy áp dụng theo phần tử và luồng:

- **Tác nhân:** có thể giả mạo, lạm dụng quyền hoặc chối bỏ thao tác.
- **Tiến trình:** có thể bị giả mạo đầu vào, sửa đổi, khai thác để lộ dữ liệu, làm cạn tài nguyên hoặc leo thang quyền.
- **Kho dữ liệu:** có thể bị đọc trái phép, sửa/xóa, làm mất tính sẵn sàng hoặc thiếu audit.
- **Luồng dữ liệu:** có thể bị nghe lén, giả mạo, thay đổi, phát lại hoặc chuyển hướng.

### 7.1. Ví dụ phân tích một luồng

Luồng CI runner → registry mang image production, SBOM và provenance. Danh tính CI có quyền push vào repository apps/inventory-api.

| STRIDE | Kịch bản | Câu hỏi điều tra |
|---|---|---|
| S | Runner/job bị giả danh hoặc credential bị đánh cắp | Registry xác thực danh tính nào? Có ràng buộc với repository và workflow không? |
| T | Image hoặc metadata bị thay đổi trong lúc publish | Digest được tính ở đâu? Chữ ký có gắn đúng digest? Tag có bị ghi đè? |
| R | Không xác định được job nào đã push image | Có audit log, commit ID, build ID và provenance không? |
| I | Token push hoặc thông tin nội bộ bị lộ | Credential có xuất hiện trong log, cache, layer hoặc artifact không? |
| D | Job gửi lượng lớn image/layer làm đầy registry | Có quota, giới hạn dung lượng và cơ chế dọn dẹp an toàn không? |
| E | Job build có quyền quản trị registry hoặc cluster | Quyền push có bị mở rộng sang delete/admin/deploy không? |

Mỗi phát hiện cần có mô tả rõ **điều kiện khai thác, tài sản bị ảnh hưởng, hậu quả, kiểm soát hiện có và phần còn thiếu**. Chỉ ghi “registry không an toàn” là chưa đủ để giao việc khắc phục.

## 8. Từ mối đe dọa đến biện pháp kiểm soát

Mối đe dọa phải được chuyển thành hành động có thể kiểm chứng. Bảng dưới đây là ví dụ cho các đường đi trong DFD:

| Đường đi/ranh giới | Mối đe dọa tiêu biểu | Biện pháp cần xem xét | Bằng chứng kiểm chứng |
|---|---|---|---|
| Contributor → Git → CI | PR độc hại kích hoạt job có secret | Tách pipeline fork/untrusted; không cấp secret cho job không tin cậy; runner dùng một lần/cô lập; review thay đổi pipeline | Kiểm thử PR từ fork; xác nhận job không nhận credential |
| Dependency → CI | Package/base image bị thay hoặc bị xâm phạm | Pin phiên bản/digest; kiểm tra nguồn; quét dependency/image; giới hạn nguồn tải | Lockfile, allowlist, scan report, digest |
| CI → Registry | Credential build bị đánh cắp hoặc image bị thay | Danh tính ngắn hạn; quyền push theo repository; tách quyền read/write; audit; ký image và provenance | IAM policy, log push, chữ ký và attestation |
| Registry → Cluster | Image giả hoặc sai nguồn được triển khai | Triển khai theo digest; admission xác minh chữ ký, danh tính và attestation theo policy | Kiểm thử image sai chữ ký bị từ chối; log admission |
| Control plane → Pod | Manifest yêu cầu quyền vượt mức | RBAC tối thiểu; Pod Security Admission; admission policy; review ngoại lệ | Test manifest privileged/hostPath bị chặn |
| Pod → Host | Container bị khai thác để thoát cô lập | Không chạy privileged; bỏ capability không cần; seccomp; filesystem read-only; vá node/runtime | Security context, node baseline, kiểm thử policy |
| Pod → Secret manager | Workload đọc secret của dịch vụ khác | Workload identity riêng; quyền theo secret; token ngắn hạn; audit và xoay vòng | Test identity A không đọc được secret của B |
| Pod → Database/API | Lạm dụng quyền hoặc di chuyển ngang | Network policy/egress control; xác thực service; quyền dữ liệu tối thiểu; rate limit | Kiểm thử kết nối được phép/bị chặn; audit |
| Runtime → Observability | Kẻ tấn công xóa log hoặc làm lộ dữ liệu | Gửi log ra ngoài workload; phân quyền đọc/ghi; bảo vệ tính toàn vẹn; lọc secret | Kiểm tra log redaction, quyền và retention |

### 8.1. Kiểm soát theo lớp không thay thế lẫn nhau

- **Mã hóa kênh truyền** bảo vệ dữ liệu trên đường đi nhưng không quyết định bên nhận có quyền đọc dữ liệu đó hay không.
- **Quét image** giúp phát hiện thành phần có vấn đề nhưng không bảo đảm image không có lỗ hổng chưa biết hoặc cấu hình runtime an toàn.
- **Chữ ký image** giúp xác minh nguồn ký và tính toàn vẹn của artifact theo digest; chữ ký không chứng minh code vô hại.
- **SBOM** giúp biết thành phần nào được đóng gói; SBOM không tự vá dependency và cần gắn với đúng digest.
- **PSA restricted** đặt baseline cho cấu hình Pod; nó không thay thế kiểm soát chữ ký, secret manager, network, RBAC và runtime monitoring.
- **NetworkPolicy** kiểm soát một phần đường truyền giữa Pod/endpoint theo khả năng CNI; nó không thay thế xác thực và phân quyền ở API.
- **Log/alert** giúp quan sát và phản ứng; chúng không ngăn hành động trái phép nếu thiếu kiểm soát phòng ngừa.

Threat model cần chỉ ra các lớp kiểm soát cùng hoạt động trên một đường tấn công và xác định khoảng trống khi một lớp thất bại.

## 9. Ví dụ đi sâu: Pod có thể truy cập quá quyền

Giả sử inventory-api chạy trong namespace inventory-prod. Pod nhận request từ gateway, đọc secret kết nối database và truy vấn database. Một cấu hình manifest vô tình gắn service account có quyền đọc mọi Secret trong namespace và bật mount token tự động.

### 9.1. Vẽ lại phần DFD liên quan

```mermaid
flowchart LR
  Client["API client"]
  Gateway["Gateway"]
  DB[("Inventory DB")]
  subgraph WORKLOAD["Workload zone: inventory-prod"]
    Pod["inventory-api Pod"]
  end
  subgraph CONTROL["Kubernetes control plane"]
    KAPI["Kubernetes API"]
    SecretStore[("Kubernetes Secrets")]
  end
  Client --> Gateway
  Gateway --> Pod
  Pod -->|"Service account token"| KAPI
  KAPI -->|"List / Get Secrets"| SecretStore
  Pod -->|"Database credential"| DB
```

Ranh giới tin cậy nằm giữa workload và Kubernetes control plane; token service account cùng RBAC quyết định Pod có thể thực hiện thao tác nào qua API. Sơ đồ này gợi ra một câu hỏi quan trọng: **Pod cần truy cập database, nhưng vì sao nó cần quyền đọc tất cả Secret qua Kubernetes API?** Luồng lấy credential và luồng truy cập dữ liệu nghiệp vụ là hai việc khác nhau. Có thể cấp credential trực tiếp qua secret manager hoặc mount secret đã giới hạn mà không cấp quyền liệt kê Secret cho service account.

### 9.2. Phân tích STRIDE và hậu quả

| Nhóm | Kịch bản cụ thể | Tác động |
|---|---|---|
| S | Token service account bị đánh cắp và dùng từ một tiến trình khác | Mạo danh workload để gọi API |
| T | Kẻ tấn công sửa Secret nếu service account có quyền ghi | Thay credential hoặc cấu hình ứng dụng |
| R | Audit không ghi nhận chủ thể hoặc request phù hợp | Khó truy vết thao tác đọc Secret |
| I | Pod bị khai thác, liệt kê Secret khác trong namespace | Lộ credential của dịch vụ khác |
| D | Pod gọi API liên tục hoặc tạo workload làm cạn tài nguyên | Ảnh hưởng control plane/ứng dụng |
| E | Quyền đọc Secret kết hợp token khác tạo đường leo thang | Mở rộng phạm vi từ một Pod sang dịch vụ khác |

### 9.3. Cách giảm rủi ro

1. **Lập trình viên** xác nhận ứng dụng có thực sự gọi Kubernetes API không. Nếu không, đặt automountServiceAccountToken: false; không yêu cầu quyền list/get Secret trong ứng dụng.
2. **Nhóm nền tảng** tạo service account riêng cho workload, không dùng default account với quyền rộng; cấp secret qua cơ chế được phê duyệt; cấu hình RBAC và admission để chặn quyền không phù hợp.
3. **Nhóm bảo mật** kiểm tra mô hình quyền, xác định tác động nếu Pod bị xâm nhập, yêu cầu audit và tiêu chí kiểm thử.
4. **Cả ba nhóm** xác minh Pod không thể đọc Secret của dịch vụ khác, token không được mount khi không cần và log/audit cho biết danh tính thực hiện truy cập.

Ví dụ security context cơ bản cho workload không cần quyền đặc biệt:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: inventory-api
  namespace: inventory-prod
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65532
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.com/apps/inventory-api@sha256:REPLACE_WITH_REAL_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Đây là đoạn minh họa, không phải manifest production hoàn chỉnh. Digest cần thay bằng giá trị thật; ứng dụng phải tương thích với UID không đặc quyền và filesystem chỉ đọc. Nếu cần token Kubernetes hoặc secret, phải thiết kế luồng cấp quyền riêng và kiểm tra chính sách tương ứng.

## 10. Đánh giá rủi ro và chọn việc cần làm trước

Không phải mọi mối đe dọa có mức ưu tiên như nhau. Một phát hiện cần được xem xét theo:

- **Tác động:** tài sản, dữ liệu, dịch vụ và tenant nào có thể bị ảnh hưởng?
- **Khả năng xảy ra:** tác nhân nào có thể tiếp cận? Có điều kiện khai thác thực tế không?
- **Đường đi:** có thể đi từ Internet đến workload, từ Pod đến node hoặc từ CI đến registry không?
- **Quyền và phạm vi:** hành động có yêu cầu credential đặc biệt không? Nếu thành công, kẻ tấn công có thể mở rộng sang đâu?
- **Kiểm soát hiện có:** có ngăn chặn, phát hiện hoặc giới hạn thiệt hại không? Kiểm soát đã được kiểm chứng chưa?
- **Khả năng phát hiện và phục hồi:** có inventory, audit, rollback, backup và owner trực ca không?

Có thể dùng thang định tính để thống nhất thảo luận:

| Mức | Đặc điểm tham khảo | Cách xử lý gợi ý |
|---|---|---|
| Critical | Đường khai thác khả thi dẫn đến chiếm quyền cao, lộ dữ liệu nhạy cảm diện rộng hoặc ảnh hưởng nhiều workload | Khoanh vùng và xử lý khẩn cấp theo quy trình sự cố |
| High | Tài sản quan trọng bị đe dọa với điều kiện khai thác thực tế; kiểm soát bù trừ yếu | Ưu tiên cao, có owner và hạn khắc phục ngắn theo chính sách |
| Medium | Có tác động nhưng bị giới hạn bởi quyền, phạm vi hoặc kiểm soát đang hoạt động | Lập kế hoạch khắc phục, theo dõi bằng ticket |
| Low | Tác động nhỏ hoặc đường khai thác khó xảy ra trong bối cảnh hiện tại | Ghi nhận và xử lý theo chu kỳ phù hợp |

Đây là thang tham khảo để thảo luận, không thay thế phương pháp xếp hạng rủi ro của tổ chức. Điểm CVSS của một CVE cũng không tự trả lời mức ưu tiên cho workload: cần xem khả năng khai thác, mức phơi lộ, dữ liệu và quyền thực tế.

### 10.1. Từ phát hiện đến hồ sơ rủi ro

Mỗi rủi ro nên được viết theo cấu trúc:

> **Do** [điều kiện/yếu điểm], **một tác nhân có khả năng** [hành động qua luồng/ranh giới], **có thể** [tác động lên tài sản], **dẫn đến** [hậu quả nghiệp vụ]. **Kiểm soát hiện có** là [bằng chứng]; **khoảng trống** là [điều chưa được bảo vệ]. **Hành động tiếp theo** là [việc cụ thể], do [owner] thực hiện trước [hạn].

Ví dụ:

> Do pull request từ fork có thể kích hoạt job build với quyền truy cập token registry, contributor chưa được tin cậy có thể làm job tiết lộ token hoặc dùng token push image giả, dẫn đến thay artifact được triển khai. Pipeline hiện có kiểm tra build thành công nhưng chưa tách credential theo nguồn PR. Nhóm nền tảng cần tách job không tin cậy khỏi job phát hành và kiểm thử bằng pull request từ fork; nhóm bảo mật xác nhận tiêu chí không cấp secret.

Cách viết này chỉ rõ **điều kiện, luồng, tài sản, hậu quả, kiểm soát và owner**. Nhóm nhận việc có thể hành động mà không phải tự suy đoán phát hiện muốn nói gì.

## 11. Kiểm chứng mô hình bằng câu hỏi và thử nghiệm

DFD là mô hình của hệ thống, không phải bằng chứng rằng hệ thống thật đang hoạt động như sơ đồ. Sau khi vẽ, cần xác minh từng luồng với cấu hình và hành vi thực tế.

### 11.1. Checklist rà soát DFD

- [ ] Phạm vi, môi trường, chủ sở hữu và giả định đã được ghi.
- [ ] Có các tác nhân bên ngoài, tiến trình, kho dữ liệu và mũi tên có hướng.
- [ ] Luồng quan trọng có nội dung dữ liệu, giao thức, danh tính và quyền.
- [ ] Có đánh dấu các ranh giới khi danh tính, quyền, quản trị hoặc mức tin cậy thay đổi.
- [ ] Đã thể hiện đường đi của source, dependency, secret CI, image, SBOM, chữ ký, manifest và log.
- [ ] Đã thể hiện quan hệ từ image digest đến workload đang chạy.
- [ ] Đã xem xét các đường từ Pod đến Kubernetes API, host, secret manager, database và Internet.
- [ ] Các giả định về TLS, chữ ký, RBAC, NetworkPolicy, admission và audit đều có bằng chứng.
- [ ] Đã áp dụng STRIDE cho tiến trình, kho dữ liệu và luồng quan trọng.
- [ ] Mỗi rủi ro có tác động, owner, biện pháp xử lý và tiêu chí đóng.
- [ ] Những gì ngoài phạm vi hoặc chưa xác minh được ghi rõ.

### 11.2. Kiểm tra bằng thử nghiệm an toàn

Một số thử nghiệm có thể chứng minh kiểm soát:

| Kiểm soát được mô hình hóa | Thử nghiệm xác minh |
|---|---|
| PR từ fork không có quyền đọc secret | Tạo PR thử nghiệm trong repository sandbox và kiểm tra biến/mount/credential mà job nhận được |
| Registry chỉ cho danh tính build được push | Dùng danh tính không được cấp quyền thử push vào repository thử nghiệm; xác nhận bị từ chối và có audit |
| Deployment chỉ chấp nhận image đã xác minh | Triển khai image thử nghiệm không có chữ ký hoặc sai danh tính; admission phải từ chối |
| Workload không có quyền đọc Secret khác | Dùng service account thử nghiệm gọi API với quyền không được cấp; xác nhận bị từ chối |
| Pod không được dùng đặc quyền ngoài baseline | Áp dụng manifest thử có privileged, host namespace hoặc capability bị cấm; policy phải báo/chặn đúng chế độ |
| NetworkPolicy giới hạn đường đi | Kiểm tra kết nối từ Pod nguồn đến endpoint được phép và endpoint bị cấm |
| Log không chứa secret | Gửi dữ liệu thử có token giả; kiểm tra log/trace/alert đã được lọc và không lưu giá trị nhạy cảm |

Chỉ thử trên môi trường và tài khoản được cho phép. Không dùng credential thật hoặc payload gây ảnh hưởng production để chứng minh một giả thuyết.

### 11.3. Cập nhật mô hình khi kiến trúc thay đổi

Threat model cần được xem lại khi:

- Thêm registry, runner, builder, plugin CI hoặc nguồn dependency mới.
- Thay cách ký, lưu SBOM, cấp credential hoặc xác minh provenance.
- Chuyển workload sang cluster, cloud account, namespace hoặc tenant mới.
- Thay service account, RBAC, admission policy, CNI, runtime hoặc cấu hình node.
- Thêm luồng dữ liệu mới, API bên ngoài hoặc loại secret mới.
- Có CVE nghiêm trọng, sự cố bảo mật hoặc phát hiện đường tấn công chưa được mô hình hóa.

Không nhất thiết vẽ lại toàn bộ hệ thống sau mọi thay đổi nhỏ. Cần xác định phần DFD bị ảnh hưởng, đánh giá lại trust boundary liên quan và cập nhật các rủi ro phụ thuộc vào phần đó.

## 12. Phối hợp giữa ba nhóm

Mô hình đe dọa chỉ hữu ích nếu nó tạo ra quyết định và công việc cụ thể:

| Vai trò | Đóng góp khi xây dựng DFD | Trách nhiệm sau đánh giá |
|---|---|---|
| Lập trình viên | Mô tả luồng nghiệp vụ, dependency, secret, quyền ứng dụng, dữ liệu vào/ra | Sửa code, Dockerfile, manifest và quyền của workload; bổ sung kiểm thử |
| Nhóm nền tảng | Mô tả CI, runner, registry, Kubernetes API, node, runtime, identity và logging | Cấu hình guardrail, RBAC, registry, admission, network, telemetry và bằng chứng vận hành |
| Nhóm bảo mật | Đặt câu hỏi về tác nhân, trust boundary, tài sản, STRIDE và mức rủi ro | Xây tiêu chuẩn, review threat model, xác nhận kiểm soát, theo dõi ngoại lệ và điều phối ứng phó |

Nên tổ chức buổi review có đại diện cả ba nhóm. Người vẽ sơ đồ trình bày đường đi; mỗi owner xác nhận phần mình; nhóm bảo mật đặt câu hỏi về giả định và đường tấn công. Nếu không ai xác nhận một luồng hoặc quyền, ghi là **chưa xác minh** và tạo đầu việc điều tra.

### 12.1. Mẫu biên bản threat model

Có thể dùng mẫu ngắn sau cho mỗi workload:

```markdown
# Threat Model: <ten-workload>

## Pham vi
- Muc tieu:
- Moi truong:
- Chu so huu:
- Ngoai pham vi:

## Tai san
| Tai san | Phan loai | Chu so huu | Hau qua neu bi xam pham |
|---|---|---|---|

## Tac nhan va gia dinh
| Tac nhan | Kha nang | Diem tiep can |
|---|---|---|

## DFD va trust boundary
- Phien ban so do:
- Cac mien tin cay:
- Cac luong quan trong:
- Danh tinh/quyen qua moi ranh gioi:

## Danh sach rui ro
| ID | STRIDE | Luong/ranh gioi | Dieu kien | Tac dong | Muc do | Owner |
|---|---|---|---|---|---|---|

## Xu ly va kiem chung
| ID | Bien phap | Bang chung | Owner | Han | Trang thai |
|---|---|---|---|---|---|

## Ngoai le va rui ro con lai
- Ly do:
- Pham vi:
- Bien phap bu:
- Nguoi chap nhan:
- Ngay het han:

## Phe duyet
- Dai dien ung dung:
- Dai dien nen tang:
- Dai dien bao mat:
- Ngay review:
```

Mẫu này có thể mở rộng theo quy trình của tổ chức. Không ghi token, password, private key hoặc giá trị secret thật vào sơ đồ hay biên bản.

## 13. Lỗi thường gặp khi vẽ luồng dữ liệu và ranh giới tin cậy

| Lỗi | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| Chỉ vẽ các subnet, firewall và port | Không thể hiện ai gửi dữ liệu, danh tính và quyền gì | Bổ sung tiến trình, kho dữ liệu, hướng luồng và identity |
| Vẽ một ô lớn tên Kubernetes | Che khuất API, admission, node, runtime, Pod và các quyền khác nhau | Phân rã theo ranh giới quản trị và quyền |
| Chỉ vẽ request nghiệp vụ, bỏ qua image/secret/metadata | Bỏ sót đường tấn công chuỗi cung ứng và quyền điều khiển | Thêm source, CI, registry, SBOM, token, manifest và audit |
| Coi mọi thành phần trong cluster là đáng tin | Pod bị xâm nhập có thể di chuyển ngang hoặc truy cập host | Xem mỗi workload là danh tính riêng; kiểm soát egress, RBAC và runtime |
| Đánh dấu TLS là “đã an toàn” | TLS không giải quyết quyền ứng dụng, đầu vào độc hại hay image giả | Ghi rõ xác thực, phân quyền, integrity và policy ở đích |
| Coi chữ ký là bằng chứng image không có lỗ hổng | Chữ ký chỉ xác nhận artifact theo danh tính/chính sách ký | Kết hợp scan, SBOM, provenance, policy và kiểm tra runtime |
| Bỏ qua log, cache và bản sao secret | Dữ liệu nhạy cảm có thể tồn tại ở nơi không dự kiến | Vẽ cả nơi lưu tạm, log, backup và luồng xoay vòng |
| Không ghi owner hoặc giả định | Phát hiện không được xác minh và không ai xử lý | Gán owner, bằng chứng và hạn cho từng rủi ro |
| Vẽ sơ đồ một lần rồi để cũ | Kiến trúc và quyền thay đổi khiến kết luận mất hiệu lực | Gắn threat model vào review kiến trúc và quy trình release |

## 14. Bài tập thực hành

### Bài tập 1 — Vẽ DFD cho một image

**Bối cảnh:** Một nhóm nhận pull request, CI build image, quét CVE, tạo SBOM và push image lên registry. Deployment controller triển khai image theo tag vào Kubernetes. Node pull image và khởi chạy Pod.

Yêu cầu:

1. Vẽ các tác nhân, tiến trình, kho dữ liệu và luồng.
2. Đánh dấu ít nhất bốn trust boundary.
3. Với mỗi luồng, ghi dữ liệu, danh tính và quyền.
4. Đề xuất cách liên kết commit, SBOM, chữ ký, digest và workload.

**Gợi ý:** Tập trung vào boundary giữa PR và CI, CI và registry, registry và deployment, control plane và runtime. Hãy đặt câu hỏi tag có thể bị ghi đè không và node có xác minh đúng artifact không.

### Bài tập 2 — Tìm đường tấn công từ một Pod

**Bối cảnh:** Một Pod chạy bằng root, có privileged: true, mount hostPath, tự động nhận service account token và được phép egress đến Internet. Ứng dụng đọc secret để truy cập database.

Yêu cầu:

1. Vẽ DFD từ Pod đến host, Kubernetes API, secret, database và Internet.
2. Đánh dấu ranh giới Pod/host, workload/API và workload/dịch vụ dữ liệu.
3. Dùng STRIDE tìm ít nhất bốn mối đe dọa.
4. Chọn ba kiểm soát ưu tiên và mô tả thử nghiệm xác minh.

**Gợi ý:** Đừng chỉ ghi “container có quyền cao”. Hãy mô tả quyền đó cho phép tiến trình chạm vào tài sản nào, điều kiện nào khiến kẻ tấn công khai thác được và hậu quả có thể lan đến đâu.

### Bài tập 3 — Kiểm tra giả định tin cậy

Một sơ đồ hiện có ghi:

- CI tin cậy vì chạy trong mạng nội bộ.
- Registry tin cậy vì yêu cầu đăng nhập.
- Image tin cậy vì có chữ ký.
- Pod tin cậy vì nằm trong namespace production.

Với từng giả định, hãy nêu:

1. Một tình huống làm giả định đó không còn đúng.
2. Bằng chứng cần thu thập để xác minh.
3. Kiểm soát giảm rủi ro nếu giả định thất bại.

**Gợi ý:** Mạng nội bộ không bảo đảm runner không bị chiếm; đăng nhập không chứng minh credential có quyền đúng; chữ ký không chứng minh nội dung vô hại; namespace không tự tạo ranh giới bảo vệ mọi tài nguyên.

## 15. Tiêu chí hoàn thành một threat model

Một threat model đủ tốt để đưa vào review kiến trúc hoặc release khi:

- Phạm vi và giả định được thống nhất.
- Tài sản, tác nhân, tiến trình, kho dữ liệu và luồng quan trọng được nhận diện.
- Ranh giới tin cậy thể hiện các thay đổi về danh tính, quyền, quản trị và phân loại dữ liệu.
- Luồng build, artifact, triển khai, secret, dữ liệu nghiệp vụ và quan sát đều được xem xét.
- Mối đe dọa được mô tả theo STRIDE hoặc phương pháp tương đương, gắn với luồng/ranh giới cụ thể.
- Rủi ro có tác động, mức ưu tiên, owner, biện pháp và bằng chứng kiểm chứng.
- Ngoại lệ có người chấp nhận, phạm vi giới hạn và ngày hết hạn.
- Các nhóm ứng dụng, nền tảng và bảo mật đã review phần thuộc trách nhiệm của mình.
- Có điều kiện cập nhật mô hình khi luồng, quyền hoặc thành phần thay đổi.

## Tài liệu tham khảo

- [OWASP — Threat Modeling](https://owasp.org/www-community/Threat_Modeling): quy trình và cách tiếp cận mô hình hóa mối đe dọa.
- [Microsoft — Threat Modeling Tool overview](https://learn.microsoft.com/en-us/azure/security/develop/threat-modeling-tool): khái niệm mô hình, DFD và phân tích STRIDE.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): baseline và restricted cho cấu hình Pod.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): kiểm soát luồng mạng giữa các workload.
- [Kubernetes — Good practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): phân quyền và bảo vệ Secret.
- [Sigstore — Verifying Signatures](https://docs.sigstore.dev/cosign/verifying/verify/): xác minh chữ ký và danh tính ký artifact.
- [SLSA](https://slsa.dev/): khái niệm bảo đảm nguồn gốc và chuỗi cung ứng phần mềm.

**Thông điệp cốt lõi:** DFD cho biết dữ liệu, artifact và quyền đi qua hệ thống như thế nào; trust boundary cho biết nơi cần xác minh lại danh tính, quyền và mức tin cậy. Khi kết hợp hai góc nhìn này với STRIDE, nhóm có thể tìm đường tấn công xuyên suốt build, phân phối và runtime, rồi giao đúng việc cho người chịu trách nhiệm.
