# Sử dụng image bất biến thay cho chỉnh sửa thủ công thiếu khả năng truy vết

## 1. Vì sao nên dùng image bất biến?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, bạn học cách so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Với máy ảo và máy chủ, một phần quan trọng của chiến lược triển khai là bảo đảm mỗi máy được tạo ra từ một image có nguồn gốc, nội dung và phiên bản xác định.

Một cách vận hành thủ công thường bắt đầu bằng việc tạo một VM rồi đăng nhập qua SSH/RDP để cài package, sửa file cấu hình, thay binary, mở port hoặc chỉnh service. Sau vài tháng, hai máy được cho là cùng vai trò có thể khác nhau vì một máy đã nhận hotfix, một máy thiếu bản cập nhật hoặc một người vận hành chỉnh trực tiếp để xử lý sự cố. Những thay đổi đó có thể không nằm trong Git, không có build record và khó tái tạo.

Image bất biến giải quyết vấn đề bằng cách tạo một artifact máy chủ đã được chuẩn bị và kiểm thử trước. Mỗi release tạo một image mới với ID hoặc digest riêng. Khi cần thay đổi hệ điều hành, package hoặc ứng dụng, pipeline tạo image mới và triển khai máy mới từ image đó. Máy đang chạy không được sửa tùy tiện để biến thành một phiên bản không còn truy vết được.

Nguyên tắc này thường được gọi là **immutable infrastructure**. “Bất biến” không có nghĩa VM không bao giờ thay đổi trạng thái trong lúc chạy. Nó có nghĩa artifact nền tảng được xem là phiên bản cố định sau khi phát hành; thay đổi phần mềm nền được thực hiện bằng cách tạo và triển khai artifact mới, thay vì tích lũy các chỉnh sửa không được quản lý trên từng máy.

Sau bài học, bạn có thể:

- Phân biệt image bất biến với VM được cấu hình thủ công.
- Giải thích vòng đời tạo, kiểm thử, phát hành và triển khai image.
- Thiết kế image build có thể tái lập và truy vết.
- Quản lý version, digest, provenance, SBOM và chữ ký image.
- Tách cấu hình môi trường, secret và dữ liệu lâu dài khỏi image.
- Thay thế VM theo nhóm bằng Rolling, Blue-Green hoặc Canary.
- Rollback về image đã biết tốt và xác minh sức khỏe sau triển khai.
- Lập kế hoạch cập nhật bảo mật, xử lý drift và điều tra sự cố.

## 2. Image bất biến là gì?

Image máy ảo là mẫu hệ thống dùng để tạo VM. Tùy nền tảng, image có thể chứa hệ điều hành, package, runtime, agent giám sát, cấu hình nền tảng và ứng dụng đã cài đặt. Ví dụ, cloud provider có thể gọi đó là machine image, VM image hoặc custom image; một công cụ build image có thể tạo artifact để import vào nhiều nền tảng.

Image bất biến là image được build, kiểm thử và phát hành như một artifact có định danh duy nhất. Sau khi phát hành, nội dung của image không bị sửa tại chỗ. Nếu cần thay package hoặc cấu hình nền, tạo image version mới.

### 2.1. Phân biệt image, instance và runtime state

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Image | Artifact mẫu đã được build và phát hành | Ubuntu base + runtime + agent + app release |
| Instance/VM | Máy được tạo từ một image cụ thể | VM prod-17 chạy image build 2026.11.30.4 |
| Boot-time configuration | Tham số được cung cấp lúc khởi tạo | Environment, hostname, network, bootstrap metadata |
| Runtime state | Trạng thái phát sinh khi máy chạy | Log, cache, process, temporary files |
| Persistent data | Dữ liệu cần tồn tại qua việc thay VM | Database volume, object storage, managed database |

Không nên đặt database production, file người dùng hoặc dữ liệu duy nhất trên ổ đĩa ephemeral của VM nếu quy trình thay VM có thể xóa hoặc thay thế máy. Persistent data cần có nơi lưu trữ và vòng đời riêng.

### 2.2. Image không đồng nghĩa với snapshot tùy ý

Một snapshot có thể hữu ích để sao lưu hoặc tạo môi trường tạm, nhưng chưa chắc là artifact phát hành tốt. Snapshot được tạo từ máy đã chạy lâu có thể chứa log, credential, cache, trạng thái chưa biết và các thay đổi thủ công không có hồ sơ.

Image phát hành cần có quy trình tạo có kiểm soát, đầu vào xác định, kiểm thử, metadata, kiểm soát bảo mật và khả năng truy ngược tới source/build.

## 3. Chỉnh sửa thủ công và image bất biến

| Tiêu chí | Chỉnh sửa VM thủ công | Image bất biến |
| --- | --- | --- |
| Nguồn thay đổi | SSH/RDP, lệnh trực tiếp, thao tác console | Source definition và image build pipeline |
| Tính nhất quán | Có thể khác nhau giữa các máy | Các máy cùng release được tạo từ cùng artifact |
| Truy vết | Phụ thuộc ghi chép của người vận hành | Build ID, commit, image ID/digest, provenance |
| Tái tạo | Khó nếu không nhớ đầy đủ thao tác | Có thể build lại từ định nghĩa và dependency đã pin |
| Rollback | Phải sửa ngược từng thay đổi hoặc restore snapshot | Thay máy bằng image version đã biết tốt |
| Kiểm thử | Thường kiểm tra sau khi sửa trực tiếp | Có thể kiểm thử image trước khi production dùng |
| Scale-out | Máy mới cần lặp lại thao tác | Máy mới lấy từ cùng image |
| Drift | Tích lũy theo thời gian | Dễ phát hiện máy không còn khớp image chuẩn |
| Bảo mật | Khó chứng minh package và patch level | Có thể scan, ký và kiểm tra policy trước phát hành |

Chỉnh sửa trực tiếp đôi khi cần thiết để xử lý sự cố khẩn cấp hoặc điều tra. Tuy nhiên, nếu thay đổi đó cần tồn tại, phải đưa nó về source definition, tạo image mới và triển khai lại. Nếu không, lần thay máy tiếp theo có thể làm mất hotfix hoặc tạo ra hành vi không nhất quán.

## 4. Kiến trúc vòng đời image

Một vòng đời điển hình:

~~~mermaid
flowchart TD
    A[Image definition and source] --> B[Build in isolated pipeline]
    B --> C[Install pinned packages and application]
    C --> D[Hardening and security scan]
    D --> E[Functional and boot tests]
    E --> F[Publish immutable image]
    F --> G[Record digest, provenance and approval]
    G --> H[Deploy to test environment]
    H --> I[Smoke and integration checks]
    I --> J[Promote same image to production]
    J --> K[Replace VM instances gradually]
    K --> L[Observe, verify and retain rollback image]
~~~

Các bước có thể được tự động hóa bằng Packer, cloud-native image builder hoặc pipeline nội bộ. Tên công cụ thay đổi theo nền tảng; nguyên tắc là đầu vào, build, kiểm thử và artifact phải được quản lý rõ.

### 4.1. Image definition

Định nghĩa image nên nằm trong version control. Nó mô tả base image, package, phiên bản runtime, application artifact, cấu hình hệ thống, hardening và agent cần thiết.

### 4.2. Build trong môi trường cô lập

Pipeline tạo image từ base image đã xác định, cài package theo version, thêm ứng dụng từ artifact đã build và chạy các bước hardening. Tránh lấy package “latest” không pin vì cùng một source definition có thể tạo image khác nhau vào hai thời điểm.

### 4.3. Kiểm thử trước phát hành

Kiểm tra image có boot được, service khởi động, user/group đúng, port và firewall đúng, agent hoạt động, log được gửi và ứng dụng đáp ứng smoke test. Chạy vulnerability scan và policy check trước khi đánh dấu image sẵn sàng.

### 4.4. Publish và promotion

Publish image vào image catalog hoặc registry của nền tảng với ID bất biến. Lưu metadata liên kết image với commit, pipeline run, package inventory và kết quả kiểm thử. Khi promote từ staging lên production, dùng đúng image đã kiểm tra; không build lại một artifact khác rồi gọi cùng tên version.

## 5. Những gì nên đưa vào image

Image nên chứa các thành phần ổn định, dùng chung cho vai trò máy chủ và có thể được kiểm thử trước khi chạy.

| Thành phần | Thường nên bake vào image? | Lý do |
| --- | --- | --- |
| Hệ điều hành và security updates | Có | Tạo baseline xác định |
| System packages và runtime | Có | Tránh cài đặt khác nhau lúc boot |
| Monitoring/logging agent | Có nếu version được quản lý | Chuẩn hóa khả năng quan sát |
| Application binary | Có với image ứng dụng/VM release | Gắn app version với image |
| System service definitions | Có | Kiểm thử được startup và dependency |
| Môi trường cụ thể như endpoint production | Thường không | Khác nhau theo environment |
| Secret và private key | Không | Tránh đóng credential vào artifact |
| User uploads và database data | Không | Dữ liệu có vòng đời độc lập |
| Temporary cache và runtime log | Không | Có thể tái tạo hoặc gửi ra hệ thống lưu trữ |
| Machine identity/hostname | Cấp lúc tạo máy | Mỗi instance cần danh tính riêng |

Ranh giới có thể thay đổi theo kiến trúc. Ví dụ, một số thông tin cấu hình ít nhạy cảm và ổn định có thể được bake vào image. Nhưng secret, dữ liệu người dùng và thông tin định danh của từng instance cần được cung cấp ở runtime hoặc từ dịch vụ quản lý riêng.

## 6. Những gì cần cấp lúc khởi động hoặc runtime

Image bất biến cần kết hợp với cấu hình ngoài image để có thể chạy ở nhiều môi trường mà không tạo một image riêng cho từng môi trường.

### 6.1. Externalize configuration

Các giá trị như environment name, endpoint của database, feature flag, region, log destination và resource sizing có thể được cấp bằng boot metadata, configuration service hoặc cơ chế quản lý cấu hình. Nên tách cấu hình theo environment, có version và audit.

Cấu hình phải được validate trước khi service nhận traffic. Nếu config không hợp lệ, instance nên fail startup hoặc không được đưa vào load balancer thay vì chạy với giá trị mặc định nguy hiểm.

### 6.2. Secret management

Không bake password, API key, TLS private key, token hoặc credential cloud dài hạn vào image. Image có thể được sao chép qua registry, môi trường test và production; secret đóng trong image sẽ đi theo mọi bản sao và khó thu hồi.

Lấy secret từ secret manager hoặc workload identity khi instance khởi động hoặc khi ứng dụng cần dùng. Phân quyền theo service/instance, giới hạn thời hạn, audit việc truy cập và có quy trình rotation. Tránh ghi secret vào user-data, boot log hoặc command history.

### 6.3. Machine identity

Hostname, instance ID, certificate identity và registration token cần gắn với từng instance. Không đóng hostname hoặc private key dùng chung vào image. Nếu image clone chứa cùng machine identity, các máy có thể xung đột hoặc mạo danh nhau.

### 6.4. Persistent data

Dữ liệu cần tồn tại qua thay VM phải nằm ngoài image và vòng đời instance, ví dụ managed database, object storage, network file system hoặc volume có chính sách attach/detach rõ ràng. Trước khi thay máy, xác định dữ liệu nào được giữ, dữ liệu nào có thể tái tạo và dữ liệu nào cần đồng bộ.

## 7. Tạo image có thể tái lập

Một image build đáng tin cần có thể giải thích và tái tạo từ đầu vào đã ghi nhận.

### 7.1. Pin base image

Ghi rõ nhà cung cấp, OS family, release và image ID/version của base image. Không chỉ ghi “Ubuntu latest” hoặc “Windows Server current”. Base image mới có thể thay đổi package, kernel, default security policy và behavior khởi động.

### 7.2. Pin package và dependency

Dùng package version cụ thể hoặc repository snapshot đã kiểm soát. Lưu dependency manifest/lockfile và checksum khi phù hợp. Nếu package repository không còn giữ phiên bản cũ, cần có mirror hoặc cache được quản lý.

### 7.3. Lấy application artifact đã build

Image pipeline nên lấy binary/package đã được build và kiểm thử ở CI. Không compile một source branch không xác định trực tiếp trong lúc tạo image production. Gắn image với commit và artifact digest.

### 7.4. Tránh build phụ thuộc thời điểm

Các nguồn gây build không tái lập:
- Download từ URL trỏ tới file thay đổi.
- Package không pin version.
- Script lấy secret hoặc config khác nhau theo môi trường.
- Dùng timestamp hoặc random value để tạo nội dung image.
- Cài extension từ repository không kiểm soát.
- Dùng base image tag mutable mà không ghi digest hoặc immutable ID.

Nếu build không thể hoàn toàn deterministic do provider tạo metadata khác nhau, vẫn cần lưu đủ input và build provenance để giải thích khác biệt.

### 7.5. Idempotent build steps

Build script nên chạy được trong môi trường sạch, có thể lặp lại và không dựa trên trạng thái máy trước đó. Mỗi bước phải fail rõ ràng khi package hoặc kiểm tra không đạt. Không che lỗi cài đặt bằng cách tiếp tục pipeline.

## 8. Metadata, provenance và định danh image

Image bất biến chỉ có giá trị vận hành khi tổ chức xác định được nó đến từ đâu và đã qua kiểm tra nào.

### 8.1. Metadata tối thiểu

| Thuộc tính | Ví dụ | Mục đích |
| --- | --- | --- |
| Image ID | vm-app-2026.11.30.4 | Tên release dễ đọc |
| Provider image identifier | AMI ID, Azure image version, GCE image name | Định danh artifact trên nền tảng |
| Build ID | image-build-1842 | Truy ngược pipeline |
| Source commit | commit SHA | Xác định source definition |
| Application version | orders-api 4.8.2 | Xác định ứng dụng |
| Base image | Ubuntu release và image ID | Xác định nền hệ điều hành |
| Package inventory | SBOM hoặc package manifest | Biết thành phần trong image |
| Build timestamp | UTC timestamp | Điều tra timeline |
| Builder identity | Pipeline/service account | Xác định ai hoặc hệ thống nào tạo image |
| Test/scan result | Report ID và trạng thái | Xác minh gate |
| Signature/provenance | Attestation reference | Xác minh nguồn gốc và tính toàn vẹn |

### 8.2. Image name và immutable identifier

Tên như prod-web-latest dễ đọc nhưng có thể bị trỏ sang nội dung khác. Dùng provider image ID, version bất biến hoặc digest để deployment chỉ rõ artifact cần chạy. Không dựa duy nhất vào tag có thể ghi đè.

### 8.3. Provenance

Provenance mô tả image được tạo từ source, builder, dependencies và quy trình nào. Nó hỗ trợ điều tra khi có lỗ hổng, xác minh artifact đã qua pipeline được tin cậy và chứng minh production đang chạy đúng bản build đã phê duyệt.

### 8.4. SBOM và vulnerability scan

SBOM liệt kê package/thành phần phần mềm trong image. Kết hợp scan để tìm CVE, license issue và package không được phép. Scan cần xét mức độ nghiêm trọng, khả năng khai thác, exposure và ngoại lệ có thời hạn. Một kết quả “không có CVE” tại thời điểm build không bảo đảm image không phát sinh lỗ hổng mới sau này; cần quy trình đánh giá lại và rebuild.

### 8.5. Ký và xác minh image

Ký image hoặc metadata phát hành giúp xác minh artifact đến từ builder được tin cậy và không bị thay đổi sau khi phát hành. Admission/deployment policy có thể chỉ chấp nhận image có chữ ký hợp lệ và provenance đạt yêu cầu.

Không chỉ kiểm tra chữ ký lúc build; cần xác minh ở điểm promote hoặc deploy theo trust policy của tổ chức.

## 9. Cập nhật bảo mật và vòng đời image

Image bất biến không có nghĩa tạo image một lần rồi dùng mãi. OS và package tiếp tục có lỗ hổng mới, certificate thay đổi và runtime hết hỗ trợ.

Một quy trình cập nhật nên gồm:

1. Theo dõi advisory của OS, package và runtime.
2. Xác định image nào đang chạy ở từng environment.
3. Ưu tiên rebuild image từ base image đã vá.
4. Chạy scan, boot test và application test.
5. Phát hành image version mới với metadata riêng.
6. Triển khai dần theo rollout strategy.
7. Quan sát health, performance và business outcome.
8. Thay thế các instance cũ.
9. Gỡ image lỗi thời theo retention policy sau rollback window.
10. Ghi nhận exception và ngày hết hạn nếu chưa thể vá.

### 9.1. Không sửa image đã phát hành

Nếu phát hiện package có CVE, tạo image mới đã cập nhật package. Giữ image cũ theo retention policy để phục vụ điều tra và rollback có điều kiện; đánh dấu image có lỗ hổng để không promote nhầm. Nếu mức độ rủi ro yêu cầu thu hồi, policy có thể cấm deploy lại image cũ.

### 9.2. Patch khẩn cấp

Patch khẩn cấp vẫn cần tạo artifact có version và traceability. Có thể rút ngắn một số bước theo emergency policy, nhưng phải ghi rõ kiểm tra nào đã thực hiện, kiểm tra nào còn thiếu và ai chấp nhận rủi ro. Sau đó hoàn thiện test và cập nhật quy trình chuẩn.

### 9.3. Retention và cleanup

Giữ đủ image version để rollback trong khoảng thời gian đã định và để đáp ứng audit. Không xóa image đang được instance sử dụng hoặc image là rollback target. Cleanup dựa trên usage, retention, compliance và trạng thái incident, không chỉ dựa trên tuổi artifact.

## 10. Triển khai VM từ image bất biến

Thay vì cập nhật tại chỗ, quy trình triển khai tạo instance mới từ image đã duyệt rồi đưa vào phục vụ.

Một flow tham khảo:

1. Chọn image ID/digest đã được phê duyệt.
2. Tạo VM mới trong subnet, security group và placement phù hợp.
3. Cấp machine identity và cấu hình environment.
4. Lấy secret từ secret manager bằng identity của instance.
5. Chờ boot và startup checks.
6. Chạy health check và synthetic smoke.
7. Đưa instance vào load balancer hoặc service discovery.
8. Theo dõi traffic, error, latency và resource metrics.
9. Drain connection và loại instance cũ khỏi load balancer.
10. Terminate instance cũ sau khi đạt điều kiện và hết thời gian drain.

VM cũ nên còn sẵn sàng trong thời gian cần thiết để rollback, nhưng phải tính chi phí và rủi ro vận hành. Với workload có state local, cần thiết kế chuyển hoặc lưu state trước khi terminate.

### 10.1. Cloud-init hoặc bootstrap script

Boot-time script có thể cấu hình hostname, đăng ký monitoring, lấy secret, mount volume và khởi động service. Giữ bootstrap ngắn, idempotent và có log. Không dùng bootstrap để tải toàn bộ ứng dụng và cài package tùy tiện mỗi lần boot, nếu không quá trình tạo máy vẫn phụ thuộc mạng, repository và thời điểm.

Nếu bootstrap thay đổi behavior quan trọng, version hóa script và cấu hình; kiểm thử nó cùng image. Tách việc chuẩn bị artifact khỏi việc gắn instance vào environment.

### 10.2. Launch template hoặc instance template

Template có thể tham chiếu image ID, machine type, network, identity, disk và startup metadata. Template cũng cần versioning và review. Một image bất biến kết hợp với template mutable không kiểm soát vẫn có thể tạo máy không nhất quán.

### 10.3. Autoscaling

Autoscaling group hoặc managed instance group nên tạo instance từ image/template đã được phê duyệt. Khi scale out, máy mới phải cùng release với nhóm hiện tại theo policy. Không để autoscaling vô tình dùng image cũ chỉ vì template chưa được cập nhật.

## 11. Kết hợp image bất biến với các chiến lược rollout

Image bất biến là cách đóng gói artifact; Recreate, Rolling Update, Blue-Green và Canary là cách đưa artifact vào phục vụ. Hai khái niệm bổ trợ nhau.

| Chiến lược | Cách dùng image | Điểm cần theo dõi | Rollback |
| --- | --- | --- | --- |
| Recreate | Tạo VM từ image mới sau khi dừng nhóm cũ | Downtime, boot time, readiness, queue | Tạo lại VM từ image cũ |
| Rolling Update | Thay một phần VM bằng instance mới | Capacity, mixed-version compatibility, health | Dừng thay thế và tạo lại instance từ image ổn định |
| Blue-Green | Tạo pool Blue và Green từ hai image version | Capacity kép, route cutover, session drain | Chuyển traffic về pool Blue |
| Canary | Tạo nhóm VM nhỏ từ image mới và route một phần traffic | Traffic share, sample, errors, latency, dependency | Đưa traffic về version cũ và cách ly nhóm Canary |

### 11.1. Recreate

Phù hợp khi downtime chấp nhận được, workload đơn giản hoặc không cần duy trì hai nhóm chạy đồng thời. Đo thời gian dừng, tạo máy, boot và synthetic pass. Nếu image mới boot chậm, downtime có thể dài hơn dự kiến.

### 11.2. Rolling Update

Thay VM theo batch để giữ capacity. Cần xác định số instance tối thiểu còn phục vụ, batch size, health gate, drain timeout và hành vi khi instance mới lỗi. Phiên bản ứng dụng và schema cần tương thích trong giai đoạn hai image cùng chạy.

### 11.3. Blue-Green

Tạo pool mới song song, test trước khi cutover. Cần tính chi phí tài nguyên kép và xác minh pool cũ còn đủ capacity trong rollback window. Chuyển traffic về Blue chỉ an toàn khi Blue đọc được dữ liệu do Green đã ghi.

### 11.4. Canary

Chỉ một phần nhỏ instance hoặc traffic chạy image mới. Dùng load balancer, routing layer hoặc cohort assignment để kiểm soát exposure. Quan sát theo image version và cohort; không chỉ nhìn metric tổng. Nếu lỗi xuất hiện, đưa traffic về pool cũ và kiểm tra side effect đã phát sinh.

## 12. Drift và phát hiện thay đổi ngoài quy trình

Drift xảy ra khi trạng thái thực tế của VM khác với image và cấu hình chuẩn đã khai báo. Drift có thể xuất hiện do chỉnh sửa thủ công, package auto-update, agent tự thay config, bootstrap không idempotent hoặc thao tác cứu hộ không được đưa về source.

### 12.1. Những loại drift thường gặp

- Package version khác với image manifest.
- Service file hoặc startup configuration bị sửa.
- User/group, permission hoặc firewall khác baseline.
- Agent monitoring/security bị tắt hoặc cấu hình sai.
- Binary ứng dụng bị thay ngoài pipeline.
- Certificate hoặc trust store không đúng version.
- Scheduled task hoặc cron job phát sinh thủ công.

### 12.2. Phát hiện drift

Có thể so sánh inventory/runtime facts với image manifest hoặc desired configuration; dùng configuration management, endpoint management, vulnerability scanner và audit log. Theo dõi file integrity cho đường dẫn nhạy cảm. Với VM cloud, kết hợp instance metadata và image ID để biết máy nào đang chạy artifact nào.

Không phải mọi runtime change đều là drift cần sửa. Log, cache và dữ liệu tạm là trạng thái runtime dự kiến. Phân loại rõ file/config/package nào cần bất biến và file/state nào được phép thay đổi.

### 12.3. Xử lý drift

Nếu thay đổi không được phép, điều tra nguồn gốc và thay instance bằng image chuẩn sau khi lưu bằng chứng cần thiết. Nếu là hotfix hợp lệ, đưa thay đổi vào source definition, build image mới, kiểm thử và phát hành. Không chỉ chạy lệnh “đồng bộ” một cách mù quáng vì có thể xóa dấu vết sự cố hoặc dữ liệu cần giữ.

### 12.4. Emergency change

Trong sự cố, có thể cần chỉnh trực tiếp để phục hồi nhanh. Ghi lại người thực hiện, thời gian, lệnh, phạm vi, lý do và kết quả. Sau khi hệ thống ổn định, chuyển thay đổi vào source, tạo image mới và thay thế các instance liên quan. Đặt thời hạn xử lý emergency drift để không biến ngoại lệ thành trạng thái vĩnh viễn.

## 13. Bảo mật image và build pipeline

Image build pipeline là một phần của supply chain. Nếu builder hoặc base image bị xâm phạm, image phát hành có thể mang mã độc hoặc credential.

Các kiểm soát nên có:

- Chỉ dùng base image từ nguồn được phê duyệt.
- Pin version và xác minh checksum/signature khi tải artifact.
- Chạy builder trong môi trường cô lập với quyền tối thiểu.
- Không cấp credential production cho build script không tin cậy.
- Quét package và cấu hình hardening.
- Loại bỏ compiler, package cache và file tạm không cần thiết khỏi final image nếu phù hợp.
- Không lưu secret, token hoặc SSH private key trong image layer.
- Ký artifact và lưu provenance.
- Giới hạn ai có thể publish hoặc promote image.
- Kiểm tra image signature trước khi tạo VM nếu nền tảng hỗ trợ.
- Lưu audit record cho build, publish, approve và deploy.

### 13.1. Least privilege cho image builder

Builder chỉ cần quyền đọc source/artifact cần thiết và ghi image vào catalog/registry được phép. Nó không nên có quyền quản trị toàn bộ production account. Tách builder identity khỏi runtime instance identity.

### 13.2. Làm sạch image

Xóa credential tạm, shell history, package cache và file build không cần thiết. Tuy nhiên, không xóa log hoặc metadata cần cho audit nếu policy yêu cầu giữ. Kiểm tra các layer trước khi publish vì xóa file ở layer cuối không chắc loại bỏ nội dung nhạy cảm đã ghi ở layer trước.

### 13.3. Hardening baseline

Áp dụng cấu hình OS theo baseline của tổ chức: tài khoản, SSH/RDP, firewall, audit, time sync, certificate trust, logging và endpoint protection. Ghi rõ ngoại lệ theo workload và kiểm tra bằng policy tự động.

## 14. Quan sát và xác minh VM sau khi thay thế

Mỗi instance nên có metadata đủ để dashboard liên kết runtime với image release.

Theo dõi:

- Image ID/version và application version.
- Instance ID, region/zone, environment và role.
- Build ID hoặc release ID.
- Boot duration và startup failure.
- Health/readiness và load balancer target state.
- CPU, memory, disk, network và process saturation.
- Error rate, latency và synthetic journey theo image version.
- Drift/security findings.
- Log/trace có release metadata.

Một instance báo Running ở cloud provider chưa chắc service đã Ready. Kiểm tra application-level health và critical user journey trước khi đưa traffic.

### 14.1. Health checks theo tầng

1. **Infrastructure:** VM được tạo, network và disk attach thành công.
2. **OS:** boot hoàn tất, service nền cần thiết hoạt động.
3. **Application:** process khởi động, port và dependency sẵn sàng.
4. **Traffic:** load balancer health check đạt, request thật tới được instance.
5. **Business:** synthetic journey hoặc giao dịch test đạt.

Nếu một tầng fail, instance không nên được promote chỉ vì tầng trước đã pass.

### 14.2. Correlate với release

Gắn release ID và image version vào log, metric hoặc inventory. Khi latency tăng, nhóm có thể phân biệt lỗi chỉ xuất hiện ở image mới hay ảnh hưởng cả pool. Tránh dùng instance ID hoặc user ID làm metric label có cardinality cao nếu nền tảng monitoring không phù hợp; dùng log/inventory để drill down.

## 15. Rollback bằng image version đã biết tốt

Với image bất biến, rollback thường là tạo instance mới từ image version trước đó rồi chuyển traffic về nhóm instance này. Không cần sửa ngược từng package trên các máy đã chạy.

Quy trình tham khảo:

1. Xác định release gây lỗi qua image ID, build ID và deployment event.
2. Pause rollout hoặc ngừng tạo thêm instance từ image mới.
3. Xác minh image version trước đó còn được giữ và không bị thu hồi vì lỗ hổng nghiêm trọng.
4. Kiểm tra image cũ có tương thích với schema, event, config và dữ liệu hiện tại không.
5. Tạo hoặc mở lại pool instance từ image cũ.
6. Chờ infrastructure, OS, application và load balancer health checks đạt.
7. Chuyển traffic về pool cũ theo chiến lược đã định.
8. Theo dõi critical journey, error, latency và dependency.
9. Drain/terminate instance lỗi sau khi giữ lại bằng chứng điều tra.
10. Ghi release decision và nguyên nhân rollback.

### 15.1. Rollback không phải luôn là chạy lại image cũ

Nếu image cũ có lỗ hổng đã bị khai thác, certificate hết hạn hoặc không tương thích dữ liệu mới, không nên đưa nó trở lại production chỉ vì nó là bản trước. Có thể cần rebuild từ source ổn định với base image đã vá, hoặc roll-forward bằng hotfix.

### 15.2. Database và persistent data

Image rollback không đưa database về trạng thái trước đó. Nếu version mới đã ghi schema hoặc dữ liệu mà version cũ không đọc được, chuyển traffic về image cũ có thể gây lỗi hoặc làm sai dữ liệu.

Dùng migration tương thích ngược, Expand-Migrate-Contract, feature flag và reconciliation. Giữ schema mở rộng trong rollback window nếu version cũ vẫn đọc được. Restore dữ liệu là quy trình riêng, cần đánh giá RPO và giao dịch phát sinh sau recovery point.

### 15.3. Giữ image cũ có kiểm soát

Lưu image version trước đó trong retention window để phục vụ rollback và audit. Gắn trạng thái rõ: approved, deprecated, revoked hoặc blocked. Image bị revoked do compromise không được deploy lại chỉ vì vẫn còn trong catalog.


## 16. Ví dụ pipeline tạo và phát hành image

Ví dụ dưới đây là luồng logic trung lập, không phải cú pháp của một CI tool cụ thể:

~~~text
INPUTS
  source_commit
  base_image_id
  package_lock
  application_artifact_digest
  image_definition_version

BUILD
  create_clean_builder
  verify_base_image
  install_pinned_packages
  install_application_artifact
  apply_os_hardening
  configure_monitoring_agent
  remove_temporary_credentials_and_files

VALIDATE
  verify_image_boot
  verify_services_and_ports
  run_application_smoke_tests
  scan_vulnerabilities
  generate_sbom
  verify_policy

PUBLISH
  publish_new_immutable_image
  record_provider_image_id
  record_build_provenance
  sign_image_or_attestation

PROMOTE
  deploy_same_image_to_staging
  run_integration_and_synthetic_checks
  approve_release
  deploy_same_image_to_production
  observe_and_record
~~~

### 16.1. Điều cần lưu trong build record

- Source commit và version của image definition.
- Base image identifier.
- Package manifest/lockfile.
- Application artifact digest.
- Builder identity và pipeline run ID.
- Image ID/digest được publish.
- SBOM, scan report và signature/attestation.
- Kết quả boot, smoke và integration test.
- Người hoặc policy phê duyệt promotion.

### 16.2. Vì sao promote cùng một image?

Nếu staging và production dùng hai image được build riêng, khác biệt có thể đến từ package repository, thời điểm build hoặc biến môi trường. Promote cùng artifact đã kiểm tra giúp giảm một nguồn biến động. Cấu hình môi trường có thể khác, nhưng cần versioning và validation riêng.

## 17. Điều tra sự cố và troubleshooting

Khi instance từ image mới không hoạt động, điều tra theo từng lớp thay vì đăng nhập rồi sửa ngẫu nhiên.

| Triệu chứng | Lớp cần kiểm tra | Bằng chứng |
| --- | --- | --- |
| VM không boot | Image, hypervisor, boot config, disk/driver | Console log, boot diagnostics, image metadata |
| VM boot nhưng service không start | OS package, service unit, bootstrap | System log, startup log, dependency |
| Service start nhưng không Ready | Config, secret, network, dependency | Application log, health endpoint, trace |
| Không nhận traffic | Load balancer, security group, route, target health | Listener/target state, network flow log |
| Chỉ image mới có lỗi | Build input, package diff, app artifact | SBOM diff, build provenance, release timeline |
| Cả image cũ và mới cùng lỗi | Dependency/shared config/platform | DB, DNS, identity, network, provider metrics |
| VM mới có config khác | Boot metadata, config source, template version | Config revision, audit log, instance metadata |
| Drift tăng sau khi boot | Bootstrap/agent/automation | File integrity, package inventory, command/audit history |
| Scale-out tạo image sai | Launch/instance template | Template version và image ID |
| Rollback vẫn lỗi | Schema, queue, cache, session, external side effect | Data reconciliation, event log, dependency trace |

### 17.1. So sánh image tốt và image lỗi

Dùng metadata, package inventory, build definition và test result để xác định khác biệt. Có thể so sánh:
- Base image và kernel.
- OS package version.
- Runtime/library.
- Application artifact.
- Service definition và permission.
- Agent/security policy.
- Boot metadata và external config.

Không kết luận chỉ từ tên image hoặc thời điểm tạo.

### 17.2. Lưu bằng chứng trước khi thay instance lỗi

Nếu cần điều tra, thu thập console log, system log, application log, audit record, package inventory và thông tin instance. Tuân thủ policy bảo vệ dữ liệu và secret. Sau đó cách ly hoặc terminate instance theo runbook. Không sửa tại chỗ trước khi lưu bằng chứng nếu việc sửa có thể xóa dấu vết cần thiết.


## 18. Bài thực hành: chuyển từ VM chỉnh tay sang image bất biến

Một nhóm vận hành 12 VM cho service orders. Mỗi máy được cài package và cập nhật ứng dụng bằng SSH. Khi có lỗi, kỹ sư thường sửa trực tiếp trên một VM rồi ghi lại trong ticket. Ba tháng sau, inventory cho thấy các máy có ba phiên bản runtime và hai phiên bản agent giám sát. Nhóm muốn chuẩn hóa bằng image bất biến.

Hãy thực hiện:

1. Xác định những rủi ro hiện tại do chỉnh sửa thủ công.
2. Liệt kê thành phần nên bake vào image và thành phần cần cấp lúc runtime.
3. Đề xuất metadata tối thiểu để truy vết một image release.
4. Thiết kế pipeline build, scan, test và publish image.
5. Mô tả cách triển khai image mới bằng Rolling Update.
6. Xác định health gate trước khi drain VM cũ.
7. Xây dựng phương án rollback về image version trước.
8. Nêu cách xử lý hotfix khẩn cấp được sửa trực tiếp trên VM.
9. Đề xuất cách phát hiện drift và lịch rebuild bảo mật.
10. Chỉ ra dữ liệu nào không được lưu trong image.

### Hướng giải quyết tham khảo

Rủi ro chính gồm cấu hình không đồng nhất, không biết chính xác máy nào chứa hotfix, khó tái tạo, khó scale-out và rollback không đáng tin. Bắt đầu bằng việc inventory từng VM, ghi package/runtime/agent version, thu thập thay đổi đã biết và xác định baseline mong muốn.

Bake OS đã vá, package được pin, runtime, application artifact, monitoring/security agent và service definition vào image. Cấp hostname, environment, endpoint, machine identity và secret ở lúc boot/runtime. Đặt database, user uploads, log và state lâu dài ngoài image.

Pipeline nhận source commit, image definition, base image ID và application artifact digest; build trong môi trường sạch; scan; boot test; smoke test; tạo SBOM/provenance; ký và publish image. Mỗi release có image ID, build ID, commit, base image, package inventory và test record.

Triển khai theo batch, giữ đủ capacity, tạo VM mới, chờ health checks và synthetic orders journey đạt rồi mới drain VM cũ. Theo dõi error/latency theo image version và dependency. Nếu v2 lỗi, pause rollout, tạo lại hoặc mở pool từ image cũ, xác minh compatibility và chuyển traffic về pool cũ. Không rollback database bằng cách thay image.

Hotfix sửa trực tiếp cần được ghi lại và đưa vào image definition hoặc source code, build thành image mới rồi triển khai lại. Trong lúc chờ, đánh dấu VM có emergency drift và đặt owner/deadline. Phát hiện drift bằng inventory, configuration compliance và audit log. Rebuild định kỳ hoặc khi có security advisory, không đợi đến lần release ứng dụng tiếp theo.

## 19. Checklist phát hành image bất biến

### Image definition và build

- [ ] Image definition nằm trong version control.
- [ ] Base image ID/version được pin và lấy từ nguồn tin cậy.
- [ ] Package và dependency được pin hoặc lấy từ repository snapshot.
- [ ] Application artifact được tham chiếu bằng digest/checksum.
- [ ] Build chạy trong môi trường sạch và có thể tái lập.
- [ ] Build script fail rõ khi cài đặt hoặc validation không đạt.

### Security và provenance

- [ ] Builder chạy với quyền tối thiểu.
- [ ] Không có secret, private key hoặc credential dài hạn trong image.
- [ ] Có hardening baseline và policy check.
- [ ] Có SBOM và vulnerability scan.
- [ ] Có image ID/digest, build ID, source commit và provenance.
- [ ] Artifact được ký và xác minh theo policy.
- [ ] Image có lỗ hổng nghiêm trọng được đánh dấu hoặc thu hồi.

### Deploy và runtime

- [ ] Cấu hình môi trường được externalize và version hóa.
- [ ] Machine identity được cấp riêng cho mỗi instance.
- [ ] Persistent data nằm ngoài vòng đời image/instance.
- [ ] Boot, OS, application và load balancer health checks đạt.
- [ ] Có synthetic critical journey trước khi nhận traffic.
- [ ] Rollout batch giữ đủ capacity và drain đúng cách.
- [ ] Dashboard hiển thị image version, release ID và actual traffic.

### Rollback và vận hành

- [ ] Image version trước đó còn trong retention window và được đánh giá an toàn.
- [ ] Database/event/cache/session tương thích với image rollback target.
- [ ] Có runbook pause, traffic switch, drain và verify.
- [ ] Có inventory và drift detection.
- [ ] Emergency changes có audit và deadline đưa về source.
- [ ] Có lịch rebuild khi base image hoặc package có bản vá.
- [ ] Cleanup không xóa image đang dùng hoặc rollback target.

## 20. Nguyên tắc vận hành cần nhớ

Image bất biến biến máy chủ từ một tập hợp thay đổi thủ công thành artifact có thể định danh, kiểm thử, phát hành và tái tạo. Mỗi lần thay đổi OS, package hoặc ứng dụng nền cần tạo image version mới. Dùng cùng artifact đã kiểm tra qua các môi trường và lưu metadata đủ để truy ngược source, builder, dependency, test và approval.

Tách cấu hình môi trường, secret, machine identity và persistent data khỏi image. Triển khai bằng cách tạo instance mới, kiểm tra từ infrastructure đến business journey, rồi chuyển traffic và drain máy cũ theo rollout strategy. Rollback bằng image cũ chỉ an toàn khi dữ liệu, schema, queue và dependency vẫn tương thích.

Nếu phải chỉnh tay trong sự cố, ghi lại đầy đủ, giữ bằng chứng và đưa thay đổi về source definition để tạo image mới. Theo dõi drift, cập nhật bảo mật và diễn tập rollback thường xuyên. Như vậy, mỗi VM trong production có thể trả lời được ba câu hỏi: nó được tạo từ image nào, image đó được build và kiểm thử ra sao, và có thể thay thế bằng phiên bản nào khi gặp lỗi.
