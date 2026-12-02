# Xác định thông tin phiên bản, giấy phép và trạng thái hệ thống

## Mục tiêu bài học

Sonatype Nexus Repository là điểm lưu trữ và phân phối artifact của nhiều pipeline Maven, npm, Docker/OCI và các công cụ CI/CD. Sau khi cài đặt, người quản trị cần xác minh **đúng phiên bản đang chạy, quyền sử dụng thực tế và khả năng phục vụ của hệ thống** trước khi cấp endpoint cho developer hoặc runner.

Trong chương **Quản trị ban đầu**, bài học này hướng dẫn:

- Xác định version/build của Nexus Repository, edition, mô hình triển khai (self-hosted/cloud), Java/runtime, database và các node đang phục vụ.
- Đọc thông tin giấy phép: loại quyền, thời hạn hiệu lực, giới hạn sử dụng, tính năng được cấp và khác biệt giữa Community Edition (CE), Pro, Pro+.
- Kiểm tra trạng thái hệ thống qua giao diện quản trị và REST API, phân biệt **trả lời HTTP**, **sẵn sàng đọc**, **sẵn sàng ghi** và **hoạt động đúng với CI/CD**.
- Lập biên bản kiểm kê ban đầu, thiết lập cảnh báo cơ bản và chẩn đoán các lỗi thường gặp mà không làm gián đoạn kho artifact.

> **Bối cảnh phiên bản:** Các ví dụ hướng đến Sonatype Nexus Repository 3.x, đối chiếu tài liệu Sonatype tại thời điểm 30/11/2026. Từ 3.98, giao diện Nexus One là giao diện mặc định; nơi đặt menu có thể khác ở Classic UI hoặc phiên bản cũ. Hãy ưu tiên tên chức năng (System Information, Licensing, Status/Metric Health, Usage Center) rồi kiểm tra đúng đường dẫn trên bản đang chạy.

## 1. Vì sao phải kiểm kê ngay sau khi cài đặt?

Nexus có thể hiển thị trang đăng nhập nhưng vẫn chưa phù hợp để đưa vào sử dụng. Ví dụ:

- Dịch vụ trả HTTP 200 nhưng đang ở **read-only**, nên Maven tải thư viện được còn `mvn deploy` thất bại.
- Nexus khởi động bằng image khác với image được ghi trong manifest triển khai, khiến người vận hành tưởng đã nâng cấp nhưng version thực tế vẫn cũ.
- License Pro gần hết hạn; khả năng sử dụng sau khi hết hạn sẽ bị ảnh hưởng nghiêm trọng và cần xử lý trước ngày hết hạn.
- Repository proxy hiển thị Online nhưng DNS/TLS đến upstream bị lỗi, khiến dependency chưa cache không tải được.
- Cụm HA có nhiều node nhưng cấu hình/runtime của các node không đồng nhất.
- CE gần chạm giới hạn component hoặc request/ngày, làm rủi ro phát hành tăng lên khi lưu lượng CI tăng đột biến.

Cần thu thập ít nhất **ba lớp thông tin**:

| Lớp | Câu hỏi phải trả lời | Nguồn dữ liệu chính |
|---|---|---|
| **Danh tính hệ thống** | Đang chạy Nexus bản nào, ở đâu, trên node nào, dùng runtime/database nào? | System Information, deployment manifest, release notes |
| **Quyền và hạn mức** | CE hay thương mại? License còn hiệu lực không? Được phép sử dụng chức năng và mức tải nào? | Licensing, Usage Center, hợp đồng/entitlement |
| **Sức khỏe thực tế** | Đọc/ghi có hoạt động, node/repository có ổn, CI có lấy và publish gói được không? | Status/Metric Health, REST API, log, giám sát hạ tầng và smoke test |

Một hệ thống chỉ được xem là sẵn sàng cho production khi cả ba lớp phù hợp với yêu cầu của tổ chức và bài kiểm tra vận hành đã được thực hiện.

## 2. Chuẩn bị quyền và phạm vi kiểm tra

### 2.1. Đăng nhập đúng instance

1. Xác định **URL chính thức** của Nexus, môi trường (dev/staging/prod) và ai sở hữu DNS/TLS/load balancer.
2. Dùng tài khoản được cấp quyền quản trị hoặc quyền xem trạng thái theo nguyên tắc tối thiểu. Để xem **System Information**, Sonatype yêu cầu quyền `nx-atlas`.
3. Nếu đây là bản cài mới, xử lý mật khẩu quản trị khởi tạo trong file `admin.password` nằm tại data directory theo wizard, đổi mật khẩu ngay và quyết định chính sách anonymous access. Không đưa mật khẩu khởi tạo vào ticket, ảnh chụp hoặc repository Git.
4. Ghi thời điểm kiểm tra và danh tính/môi trường đã dùng; cùng một tên miền có thể chuyển hướng tới một instance khác qua load balancer hoặc reverse proxy.

**Lưu ý bảo mật:** System Information có thể hiển thị environment variables, JVM properties, host/port và đường dẫn máy chủ. File xuất JSON, support zip, ảnh chụp màn hình và API licensing có thể chứa thông tin nội bộ hoặc liên hệ doanh nghiệp. Chỉ chia sẻ trong phạm vi hỗ trợ được phê duyệt và che thông tin nhạy cảm.

### 2.2. Xác định loại triển khai

| Loại triển khai | Ai quản lý runtime? | Kiểm tra giấy phép |
|---|---|---|
| **Self-hosted** (VM, container, Kubernetes) | Đội vận hành của tổ chức; có thể gồm nhiều node | Xem tại `Settings → Licensing` (có thể nằm trong `System`) và REST API licensing |
| **Nexus Repository Cloud (SaaS)** | Sonatype vận hành dịch vụ theo gói đã đăng ký | Subscription/entitlement do Sonatype quản lý; UI cloud **không hiển thị license file** như self-hosted |

Đừng suy edition chỉ từ tên image Docker, hostname hoặc việc có SSO; hãy đọc trạng thái/entitlement thực tế. Với nhiều node, kiểm tra cấu hình từng node và trạng thái toàn cụm.

## 3. Xác định phiên bản và cấu hình nền tảng

### 3.1. Tìm version qua giao diện

Trong UI, mở **Settings → Support → System Information**. Ở giao diện Classic, chức năng này có thể xuất hiện dưới khu vực **Administration → Support**. Màn hình System Information cung cấp thông tin về:

- **Nexus Repository version**: số phiên bản/build đang thực sự chạy, ví dụ `3.98.3` chỉ là **ví dụ cách ghi**, không phải giả định phiên bản của hệ thống đang kiểm tra.
- **Installed plugins**: plugin và khả năng tích hợp đã có trên instance.
- **Install directory và work/data directory**: giúp đối chiếu nơi lưu cấu hình, dữ liệu, log và backup.
- **Application host/port, OS, JVM/runtime**: phục vụ kiểm tra yêu cầu hệ thống và chẩn đoán.
- **System properties và environment variables**: dùng để phát hiện khác biệt cấu hình giữa các môi trường.

Nếu hệ thống chạy **HA/cluster**, dùng bộ chọn node trên màn hình để lấy thông tin **từng node**, không chỉ node đầu tiên. Có thể chọn **Download as JSON** cho kiểm kê nội bộ, nhưng cần kiểm soát quyền truy cập và rà soát dữ liệu nhạy cảm trước khi lưu/chia sẻ.

### 3.2. Đối chiếu version với nguồn triển khai

Version trên UI là bằng chứng về ứng dụng đang phục vụ. Để biết tại sao version đó chạy, đối chiếu thêm:

- Kubernetes: image tag **và digest** của pod đang chạy, Deployment/StatefulSet, Helm release và rollout history.
- VM/system service: binary/installation directory, cấu hình service, quy trình nâng cấp và kết quả khởi động.
- Load balancer: backend pool đang phục vụ traffic, các node bị drain hoặc vẫn còn cấu hình cũ.
- Runbook/CMDB: version kỳ vọng, ngày triển khai, người thay đổi, commit cấu hình, backup trước nâng cấp.

**Ví dụ:** file Helm values đã đổi từ `3.97.x` sang `3.98.x`, nhưng System Information vẫn báo `3.97.x`. Có thể pod chưa rollout thành công, traffic vẫn đi vào backend cũ hoặc thao tác cập nhật nhầm môi trường. Dữ liệu ở UI phải được so với trạng thái runtime thực, thay vì kết luận từ file cấu hình.

### 3.3. Đánh giá vòng đời hỗ trợ

Ghi đủ **major.minor.patch** (nếu có) và đối chiếu [bảng vòng đời Nexus Repository 3](https://help.sonatype.com/en/sonatype-nexus-repository-3-versions-status.html). Theo chính sách công bố, một dòng phiên bản được hỗ trợ chung trong khoảng **12 tháng** tính từ đợt phát hành đầu tiên, sau đó có **6 tháng extended maintenance** trước khi sunset; ngày cụ thể luôn tra từ bảng chính thức.

Trước khi đề xuất nâng cấp, đọc **release notes, known issues, upgrade guidance, database/JVM requirements**. Ví dụ chuyển từ dòng cũ dùng OrientDB sang các bản Nexus 3 hiện đại yêu cầu kế hoạch chuyển đổi dữ liệu tương ứng; không chỉ thay binary/image rồi khởi động. Sau nâng cấp cần so version, health check, trạng thái repository và kiểm thử thật các client Maven/npm/Docker.

Không nên dùng câu “đã chạy bản mới nhất” như một kết luận lâu dài. Biên bản nên ghi **version quan sát + thời điểm + nguồn kiểm chứng** để dễ audit.

## 4. Xác định edition và tình trạng giấy phép

### 4.1. Phân biệt các khái niệm

| Khái niệm | Ý nghĩa vận hành |
|---|---|
| **Version** | Mã phiên bản phần mềm đang chạy, ví dụ Nexus Repository `3.x.y` |
| **Edition/tier** | Gói sản phẩm CE, Pro, Pro+ hoặc một tier thương mại khác theo thời điểm |
| **License/entitlement** | Quyền sử dụng, thời hạn, tính năng và hạn mức mà tổ chức được cấp |
| **Subscription/billing** | Điều khoản thanh toán và mức sử dụng theo hợp đồng; có thể không hiện đầy đủ trên UI |
| **Feature configured** | Tính năng đã được cấu hình và hoạt động thật; khác với việc license chỉ cấp **quyền** dùng tính năng |

**Ví dụ:** Một instance có license Pro+ chưa chắc Repository Firewall đã bảo vệ mọi proxy. Với self-hosted, chức năng Firewall còn cần thành phần/tích hợp phù hợp và cấu hình repository/policy; entitlement không thay thế nghiệm thu thực tế.

### 4.2. Xem license trong UI self-hosted

Đăng nhập bằng tài khoản có quyền phù hợp rồi mở **Settings → Licensing** (ở một số bố cục là **Settings → System → Licensing**). Theo tài liệu Sonatype, màn hình cung cấp tóm tắt:

- Điều khoản giấy phép và solution/tier được cấp.
- Thông tin liên hệ của chủ tài khoản license.
- Các thông tin thời điểm hiệu lực/hết hạn và khả năng sử dụng/usage theo loại license.
- Tab/khung liên quan đến **Historical Usage** hoặc định mức usage-based, nếu edition và phiên bản hỗ trợ.

**Điều phải xác minh:** license hiện tại còn hiệu lực ở ngày kiểm tra hay không; tier và features có khớp nhu cầu HA/SSO/Firewall không; mức usage có phù hợp hợp đồng không; và ngày nào cần chủ động gia hạn.

Với self-hosted Pro/Pro+/Enterprise, Sonatype yêu cầu license file `.lic` để kích hoạt tính năng thương mại. Cài đặt self-hosted **chưa có license thương mại** sẽ vận hành theo Community Edition. Cloud được quản lý qua gói dịch vụ và **không có cùng UI quản lý license file**.

**Không chỉnh license để “thử” khi chỉ cần kiểm kê.** Các thao tác upload/uninstall thuộc change có tác động đến hệ thống. Tài liệu Sonatype hướng dẫn sau khi upload license qua UI cần khởi động lại để có hiệu lực; phải thực hiện theo lịch thay đổi và thử nghiệm tương ứng.

### 4.3. Kiểm tra license qua API (self-hosted)

Nexus cung cấp endpoint **đọc** thông tin license:

~~~http
GET /service/rest/v1/system/license
~~~

Ví dụ với `curl`, dùng tài khoản có quyền đọc license; `-u ops-license-reader` có thể yêu cầu nhập mật khẩu tương tác thay vì ghi thẳng password vào câu lệnh:

~~~bash
NEXUS_URL="https://nexus.example.org"

curl -fsS \
  -u ops-license-reader \
  -H 'Accept: application/json' \
  "$NEXUS_URL/service/rest/v1/system/license"
~~~

Theo [Licensing API](https://help.sonatype.com/en/licensing-api.html), bản trả về có thể có các trường như:

~~~json
{
  "licenseType": "example-pro",
  "effectiveDate": "2026-01-01T00:00:00Z",
  "expirationDate": "2027-01-01T00:00:00Z",
  "maxRepoComponents": 0,
  "maxRepoRequests": 0,
  "features": "example"
}
~~~

JSON trên **chỉ là minh họa hình dạng các trường**, không mô tả license hợp lệ và **không có nghĩa 0 là không giới hạn**. Kết quả thật còn tùy phiên bản và hợp đồng, có thêm thông tin liên hệ, fingerprint và các trường khác; cần hiểu hạn mức bằng tài liệu license/hợp đồng và UI. Lưu bản ghi kiểm kê đã **ẩn thông tin liên hệ/fingerprint** nếu không cần thiết.

Nếu CE không có license thương mại hoặc tài khoản không có quyền đọc, endpoint có thể trả kết quả khác với ví dụ. Không coi một HTTP 404/401 ở API license là chứng cứ Nexus bị lỗi toàn hệ thống. Phân biệt **không được phép truy cập**, **không có license thương mại** và **đường dẫn API không khả dụng ở phiên bản/edition hiện tại** bằng UI và tài liệu chính thức.

### 4.4. Kiểm tra thời hạn và hậu quả

Với license thương mại, cần theo dõi `expirationDate` và cảnh báo trước ngày hết hạn theo lịch của tổ chức (ví dụ **60, 30 và 7 ngày**). Sonatype cảnh báo license đã hết hạn có thể làm Nexus Repository **bị vô hiệu hóa ngoại trừ thao tác cài license mới hoặc tạo support zip**; đây là rủi ro đối với toàn bộ luồng dependency và phát hành.

Khi cảnh báo gần hết hạn:

1. Xác nhận ngày hết hạn thực tế trên UI/API và hợp đồng.
2. Liên hệ người quản lý subscription/license để chuẩn bị gia hạn.
3. Lập kế hoạch thay license phù hợp mô hình self-hosted, HA/container và yêu cầu restart.
4. Sau thay đổi, kiểm chứng license mới, health status, khả năng đọc/ghi và pipeline.

Với môi trường container/Kubernetes, license persistence có thể phụ thuộc volume chứa dữ liệu và Java preferences; cần theo [hướng dẫn cài đặt self-hosted](https://help.sonatype.com/en/install-nexus-repository.html) khi phát hiện license bị mất sau restart. Trong HA, phải xác minh cả cluster và cấu hình node mới tham gia.

### 4.5. Community Edition và Usage Center

Community Edition không cần license thương mại, nhưng phải xử lý **EULA/onboarding** theo hướng dẫn. Sonatype công bố CE hỗ trợ đến **40.000 components tổng cộng** và **100.000 requests/ngày**. Khi vượt các ngưỡng, việc **thêm component mới bị tạm dừng** cho đến khi mức sử dụng trở về dưới cả hai ngưỡng.

Các chỉ số này không giống số build:

- Một lần `npm ci` hoặc `docker pull` có thể tạo **nhiều HTTP requests**, gồm metadata, manifest và layer.
- Component là bản ghi component mà Nexus đếm trên instance, không chỉ số dự án hay số tag image.
- Metrics trên **Usage Center** không hoàn toàn real-time: nhiều chỉ số có thể chậm đến một giờ, chỉ số theo tháng thường cập nhật mỗi ngày.
- Pro hoặc license usage-based có dạng hiển thị/định mức khác CE. Với bản 3.80+ có thể xem **Historical Usage** dưới phần Licensing khi được hỗ trợ.

Đối với CE đang sử dụng cho CI/CD, ghi tối thiểu **total components, requests/day, peak 30 ngày nếu có, tốc độ tăng trưởng** và ngưỡng cảnh báo trước khi chạm hạn mức. Không xóa bừa artifact chỉ để giảm count: phải rà retention và nhu cầu rollback.

## 5. Kiểm tra sức khỏe từ UI

### 5.1. Status Checks và cảnh báo

Trong Nexus UI mới, mở **Settings → Status** hoặc bấm biểu tượng **System Health Check** trên thanh tiêu đề. Một số màn hình/tài liệu Classic mô tả đường dẫn **Settings → Support → Status** hoặc **Metric Health**. Ý nghĩa các chỉ báo:

- **Biểu tượng xanh:** các kiểm tra nội bộ hiện tại không phát hiện lỗi trong phạm vi chúng kiểm tra.
- **Biểu tượng đỏ hoặc lỗi ở một dòng check:** có ít nhất một vấn đề cần xem chi tiết.
- Sau khi khắc phục hoặc khởi động node, trạng thái hiển thị có thể **cập nhật chậm vài phút**.

Nếu dùng HA, bảng **Node Status** có thể liệt kê tên node và lỗi; chọn từng node để điều tra. Không chỉ nhìn màu tổng thể khi một node có vấn đề.

Một số kiểm tra được Sonatype công bố:

| Check | Phát hiện điều gì? | Hành động tiếp theo |
|---|---|---|
| **Licensing / License Check** | License không hợp lệ, hết hạn hoặc sắp hết hạn | Kiểm tra Licensing, ngày hết hạn, liên hệ owner license |
| **Read-Only Detector** | Instance đang ở chế độ chỉ đọc | Xác định ai chuyển read-only và lý do trước khi bật ghi |
| **Blob Stores Quota** | Chạm giới hạn mềm về blob storage | Kiểm tra dung lượng thật, quota, cleanup và ngưỡng cảnh báo |
| **Default Admin Credentials** | Mật khẩu admin khởi tạo chưa đổi | Thay mật khẩu/quy trình bảo vệ admin theo hướng dẫn |
| **File Descriptors / Available CPUs** | Tài nguyên OS dưới yêu cầu | Đối chiếu yêu cầu hệ thống và cấu hình host/container |
| **Scheduler** | Nhiệm vụ lịch trình chưa được cấu hình hợp lệ | Kiểm tra task và ảnh hưởng đến cleanup, metadata, bảo trì |
| **Recent Version** | Thông báo cần xem xét cập nhật bản Nexus | Đối chiếu release notes, trạng thái hỗ trợ và change window |
| **Thread Deadlock / Transactions** | Dấu hiệu lỗi hoặc tải bất thường ở runtime/cluster | Thu log, metrics node/DB và xử lý sự cố theo runbook |

Danh sách check có thể thay đổi theo bản/edition. **Không cố sửa mọi cảnh báo bằng restart ngay**; cần đọc nội dung từng check vì một số vấn đề như quota, license và hạ tầng tồn tại sau restart.

### 5.2. Kiểm tra repository riêng

Mở **Administration/Settings → Repository → Repositories** và xem trạng thái của các repository quan trọng:

- **Hosted Maven/npm/Docker**: có online, đúng URL, đúng blob store và các quyền đọc/ghi không?
- **Proxy**: upstream URL, trạng thái remote, DNS/TLS, cache và việc tải gói chưa cache có hoạt động không?
- **Group**: có member phù hợp, đúng thứ tự và endpoint của client đang trỏ tới nhóm này không?

Trạng thái Online ở bảng repository **không chứng minh hoàn toàn** mọi thao tác download/publish của CI đều thành công. Phải thử đúng client, đúng tài khoản, đúng đường đọc/ghi và định dạng. Ví dụ Maven resolve qua group và publish vào hosted là hai thao tác khác nhau.

## 6. Kiểm tra trạng thái bằng API

Sonatype có những endpoint phục vụ mục đích **health/readiness**. Có thể dùng từ một máy giám sát được phép truy cập URL thật của Nexus, qua proxy/ingress đúng như client CI sử dụng.

### 6.1. Endpoint đọc và ghi

| API | Mục đích | HTTP 200 | HTTP 503 |
|---|---|---|---|
| `GET /service/rest/v1/status` | Kiểm tra Nexus có thể trả lời **read requests** | Có thể phục vụ đọc | Không thể phục vụ đọc |
| `GET /service/rest/v1/status/writable` | Kiểm tra có thể phục vụ **đọc và ghi** | Có thể phục vụ đọc/ghi theo trạng thái nội bộ | Không thể phục vụ đọc/ghi, ví dụ read-only |

Ví dụ kiểm tra không thay đổi dữ liệu:

~~~bash
NEXUS_URL="https://nexus.example.org"

curl -sS -o /dev/null -w 'read_http=%{http_code}\n' \
  "$NEXUS_URL/service/rest/v1/status"

curl -sS -o /dev/null -w 'write_http=%{http_code}\n' \
  "$NEXUS_URL/service/rest/v1/status/writable"
~~~

Phân tích các kết quả ví dụ:

| Kết quả | Diễn giải | Việc làm |
|---|---|---|
| `read=200`, `write=200` | Theo app, Nexus sẵn sàng nhận request đọc và ghi | Tiếp tục health checks, kiểm tra DB/blob và smoke test |
| `read=200`, `write=503` | Có thể đang read-only hoặc gặp trạng thái hạn chế ghi | Kiểm tra Read-Only Detector, log, trạng thái cluster |
| `read=503`, `write=503` | Nexus không sẵn sàng phục vụ trong thời điểm kiểm tra | Kiểm tra startup, log, DB, node và ingress |
| `401/403/302` | Auth hoặc proxy/SSO có thể chặn/chuyển hướng | Xác minh chính sách endpoint, URL và quyền trước khi kết luận sức khỏe |
| `502/504` từ gateway | Proxy/load balancer không kết nối backend kịp | Kiểm tra backend pool, service, network/TLS |

HTTP 200 **không phải phép thử database hoặc disk toàn diện**. Tài liệu Sonatype nêu rõ Status API chỉ phản ánh trạng thái nội bộ Nexus, **không xác minh đầy đủ kết nối database ngoài hoặc khả năng truy cập disk**. Thậm chí check đọc/ghi tốt vẫn cần thử một thao tác repository thật và quan sát monitoring độc lập.

Với kịch bản liveness/readiness Kubernetes, đừng lạm dụng một endpoint duy nhất để quyết định **tự động restart** cả cluster khi DB ngoài hoặc upstream lỗi. Thiết kế probe riêng theo khả năng chịu lỗi, ngưỡng timeout và cách failover để tránh restart loop.

### 6.2. API kiểm tra thành phần nội bộ

Từ Nexus Repository **3.81 trở lên**:

~~~http
GET /service/rest/v1/status/check
~~~

Ở bản **trước 3.81**, tài liệu chỉ đường cũ:

~~~http
GET /service/metrics/healthcheck
~~~

Ví dụ bản mới, dùng tài khoản giám sát có quyền `nexus:metrics:read`:

~~~bash
curl -fsS \
  -u ops-monitor \
  -H 'Accept: application/json' \
  "$NEXUS_URL/service/rest/v1/status/check"
~~~

Kết quả JSON chứa các đối tượng health check; mỗi check có các trường như `healthy`, `message` và thông tin lỗi khi có. Tên trường/chi tiết được bổ sung theo phiên bản và plugin. Ví dụ minh họa rút gọn:

~~~json
{
  "Read-Only Detector": {
    "healthy": true,
    "message": "Example status only"
  },
  "Licensing": {
    "healthy": true,
    "message": "Example status only"
  }
}
~~~

Tên check và thông điệp thật phải lấy từ server; ví dụ trên **không** được coi là JSON chuẩn bất biến. Với cảnh báo thực tế, ghi check bị lỗi và message, đối chiếu log/node, không in cả payload dài chứa stack trace vào hệ thống giám sát công khai.

### 6.3. API metrics phục vụ giám sát

Theo tài liệu Sonatype, đường dẫn metrics có thay đổi từ bản 3.81:

- **Trước 3.81:** `GET /service/metrics/data`.
- **Từ 3.81:** `GET /service/rest/metrics/data`.

Cả hai cần quyền `nexus:metrics:read` khi được dùng. Các chỉ số thường hữu ích gồm:

- `nexus.analytics.component_total_count`: tổng component ở thời điểm lấy mẫu.
- `nexus.analytics.content_request_count`: thông tin số request của repository theo cửa sổ thời gian phù hợp.
- Metrics nội bộ khác tùy phiên bản/plugin; giám sát hệ thống cần bổ sung số liệu từ host/container, database và storage.

Có thể kiểm tra read-only qua CLI:

~~~bash
# Với Nexus 3.81 trở lên; lệnh sẽ yêu cầu credential theo cấu hình client
curl -fsS -u ops-monitor \
  "$NEXUS_URL/service/rest/metrics/data"
~~~

Kết quả thường dài; hãy dùng một trình phân tích JSON nội bộ để lấy đúng đường dẫn trường cần giám sát. **Không dùng chỉ một mẫu metrics để kết luận tổng request trong tháng**: cần đối chiếu cách Sonatype định nghĩa cửa sổ thời gian, độ trễ cập nhật, HA và cách thống kê trên Usage Center.

## 7. Kiểm tra end-to-end theo chuỗi build và phát hành

Health của Nexus cần được nhìn theo hai hướng: **read path** và **write path**.

~~~mermaid
flowchart LR
    CI["CI runner"] -->|"Resolve Maven/npm, pull Docker"| NRead["Nexus group/proxy/hosted"]
    CI -->|"Publish artifact thử nghiệm"| NWrite["Nexus hosted cho kiểm thử"]
    NRead --> Upstream["Cache hoặc registry upstream"]
    NWrite --> Verify["Kiểm tra version/checksum"]
    Verify --> Download["Tải lại bằng read-only account"]
    Download --> Done["Xác nhận CI có thể tiêu thụ artifact"]
~~~

### 7.1. Smoke test đọc (an toàn, có thể chạy định kỳ)

Chọn dependency đã biết và có quyền đọc. Ví dụ dự án Maven đã cấu hình mirror/group về Nexus:

~~~bash
mvn -B -ntp -s settings.xml dependency:resolve
~~~

Khi kiểm tra đường đọc, chọn runner sạch hoặc kiểm soát cache local Maven để tránh trường hợp toàn bộ dependency được lấy từ máy runner mà không gửi request về Nexus. Quan sát URL thực tế, các response quan trọng và log nếu có lỗi.

Tương tự, có thể dùng `npm ci` trên dự án có lockfile trỏ đúng npm group, hoặc `docker pull` một image test có registry endpoint được cấu hình qua Nexus. Mỗi format có protocol và endpoint riêng.

### 7.2. Smoke test ghi (chỉ trong repository kiểm thử)

Tạo một hosted repository dành riêng cho test hoặc một namespace/version kiểm thử được phép, dùng **service account ghi hạn chế** và một artifact nhỏ có mã định danh duy nhất. Các bước:

1. CI chạy test build và publish artifact test vào đúng hosted repository.
2. Đọc metadata/version đã publish, checksum/digest và xác nhận kết quả response.
3. Dùng tài khoản chỉ đọc tải lại artifact và kiểm tra checksum/digest khớp.
4. Dọn artifact kiểm thử theo retention của repository test; **không xóa nhầm bản release**.
5. Lưu latency, lỗi, job ID và timestamp để so sánh sau khi upgrade.

Bài thử này phát hiện lỗi quyền publish, blob storage, database, routing group và đường đọc mà hai endpoint status có thể không phản ánh đầy đủ. Không dùng credential admin để “cho chắc”: nếu admin upload thành công còn release job 403, hệ thống vẫn chưa đạt điều kiện nghiệm thu.

### 7.3. Các tín hiệu giám sát bên ngoài Nexus

Theo dõi **độc lập** với app:

- Disk free, inode, I/O latency, blob storage quota và tăng trưởng; với object storage xem tính sẵn sàng và lỗi request.
- PostgreSQL/H2 theo kiến trúc được hỗ trợ: kết nối, dung lượng, latency, lỗi transaction, backup.
- CPU, RAM, thread, file descriptors, container restart count, pod readiness, JVM heap/GC.
- HTTP 4xx/5xx, request duration, traffic Maven/npm/Docker, upstream rate limits, DNS/TLS.
- Backup mới nhất **và** kết quả **diễn tập khôi phục**; HA không thay thế backup.

## 8. Mẫu biên bản kiểm kê ban đầu

Dưới đây là mẫu để điền ngay sau cài đặt. Các giá trị ví dụ chỉ minh họa, **không phải kết quả đo một hệ thống thật**.

| Trường | Ví dụ ghi nhận | Bằng chứng |
|---|---|---|
| Thời điểm và môi trường | `2026-11-30 09:00 +07 / staging` | Nhật ký thực hiện |
| Endpoint chính | `https://nexus.example.org` | DNS/ingress được xác nhận |
| Hình thức triển khai | `Self-hosted Kubernetes, 1 node` | Deployment/Pod hiện hành |
| Nexus version quan sát | `3.98.3` (ví dụ) | System Information |
| Edition / license | `Pro / licensed` (ví dụ) | Settings → Licensing |
| License hết hạn | `2027-03-31` (ví dụ) | Licensing/API |
| Runtime, database | `JVM theo runtime bundle; PostgreSQL` (ví dụ) | System Information + hạ tầng |
| Data/blob storage | `Persistent volume / object storage` (ví dụ) | Config/monitoring |
| Status API | `read=200; writable=200` (ví dụ) | Kết quả gọi tại thời điểm xác minh |
| Status checks | `0 check lỗi` (ví dụ) | Status/Metric Health |
| Repository critical | `maven-public, npm-all, docker-hosted` | Repository list + smoke test |
| Usage và giới hạn | `component_count, requests/day, trend` | Usage Center |
| Smoke test | `read PASS, publish/re-download PASS` | Log CI + checksum |
| Backup/restore | `backup có lịch; lần restore đã thử` | Hệ thống backup/runbook |
| Người chịu trách nhiệm | `Platform owner + license owner` | Danh bạ nội bộ |

Nên lưu riêng **người xác minh, hành động tồn đọng, mức ưu tiên và ngày cần xử lý**. Khi báo cáo sang team khác, gửi bảng đã lược bỏ username bí mật, thông tin license nhạy cảm, biến môi trường và đường dẫn nội bộ không cần thiết.

## 9. Cách đọc những kết quả bất thường

| Dấu hiệu | Khả năng cần xem xét | Hướng kiểm tra đầu tiên |
|---|---|---|
| Login UI được, `status/writable=503` | Read-only, node không sẵn sàng ghi | Status Checks, cấu hình read-only, log và trạng thái node |
| `status=200`, Maven/npm resolve lỗi 404 | Tọa độ gói sai, group thiếu member, proxy cache/upstream | URL client, repository list, upstream, quyền truy cập |
| `status=200`, CI publish 403 | Token/role thiếu write, sai hosted URL | Xác thực bằng đúng service account của CI, privilege của repo |
| System Information khác version mong đợi | Rollout chưa hoàn tất hoặc traffic vào node cũ | Node selector, pod image/digest, ingress/load balancer |
| API licensing báo hết hạn hoặc UI có warning | License sắp hoặc đã hết hạn | Chủ license, hồ sơ renewal, kế hoạch áp license |
| CE usage gần ngưỡng | Tăng request hoặc cache/component vượt tải dự kiến | Usage Center, trend, cleanup an toàn, đánh giá gói phù hợp |
| Cả hai status 200 nhưng đọc dữ liệu mới thất bại | DB/blob/permission/upstream/metadata chưa ổn | Smoke test, log, storage/DB metrics độc lập |
| Cluster chỉ báo node đỏ | Một node bất thường, có thể chưa rời pool | Node Status, System Information của node, logs |
| Mất license sau restart container | Dữ liệu hoặc Java preferences không được persist | Volume, cấu hình java.userPrefs, license persistence guide |
| Dung lượng đầy dù cleanup task báo hoàn tất | Dữ liệu soft delete, tác vụ compaction hoặc retention | Blob metrics, task history, tài liệu cleanup/compact phù hợp |

**Tình huống A — CI chỉ đọc được:** `/status` trả 200, `/status/writable` trả 503. Trong lúc kiểm tra, không ép service ra khỏi read-only khi chưa biết nguyên nhân; hãy xem cảnh báo, lịch backup/maintenance và người vận hành vừa thay đổi trạng thái. Nếu deployment có kiểm soát nâng cấp, việc read-only có thể đang được dùng có chủ đích.

**Tình huống B — license còn hạn nhưng tính năng không hoạt động:** Licensing hiển thị gói thương mại; trang tích hợp Firewall hoặc một chức năng Pro/Pro+ không có kết quả mong đợi. Hãy kiểm tra **phiên bản cần thiết, entitlement và thành phần kết nối/cấu hình**. Có quyền dùng tính năng không bảo đảm nó đã được bật đúng ở mọi repository.

**Tình huống C — hệ thống xanh nhưng pipeline thất bại:** Status Checks xanh, nhưng Docker pull image ngoài lần đầu thất bại. Điều tra Docker proxy endpoint, authentication, TLS, upstream, manifest/layer và access log. Độ khả dụng nội bộ Nexus không chứng minh upstream registry luôn hoạt động.

## 10. Quy trình nghiệm thu cuối cùng

Một đợt kiểm tra ban đầu có thể theo thứ tự sau:

1. **Xác nhận danh tính:** đúng URL, môi trường và danh sách node đang phục vụ.
2. **Ghi version:** System Information, plugin/runtime, loại database/blob store; đối chiếu với deployment manifest và vòng đời hỗ trợ.
3. **Kiểm tra license:** edition, hiệu lực, ngày hết hạn, hạn mức/usage; với Cloud kiểm tra subscription qua kênh quản trị phù hợp.
4. **Kiểm tra UI Status:** các check quan trọng, node health và lỗi chưa giải quyết.
5. **Kiểm tra API:** HTTP read, writable và check endpoint đúng phiên bản; phân biệt response từ app với proxy/SSO.
6. **Xác minh repository:** hosted/proxy/group online, đúng format/member và quyền đọc/ghi.
7. **Smoke test:** Maven/npm/Docker resolve; publish vào repository test và tải lại đúng checksum/digest.
8. **Vận hành:** xem usage, disk, database, log, các task thiết yếu; xác minh backup và kế hoạch restore.
9. **Lưu biên bản:** ghi bằng chứng theo thời điểm, các vấn đề, owner và hạn xử lý. Nếu có lỗi ảnh hưởng production thì không đánh dấu nghiệm thu đạt.

### Các lỗi tư duy cần tránh

- **“Trang web mở được là hệ thống khỏe.”** Ứng dụng có thể đang read-only hoặc có lỗi đường đọc/ghi artifact.
- **“Version trong manifest là version đang chạy.”** Phải xem runtime thật và từng node.
- **“Pro/Pro+ đã mua là mọi tính năng đã được kích hoạt.”** Cần kiểm tra entitlement, cấu hình và thử nghiệm cụ thể.
- **“Status API 200 nghĩa database và disk tốt.”** Dùng thêm giám sát hạ tầng và giao dịch repository thực tế.
- **“CE không có license là lỗi.”** CE không cần license thương mại; cần hoàn thành EULA/onboarding và theo dõi usage limits.
- **“HA đồng nghĩa không cần backup.”** HA không phục hồi được mọi trường hợp xóa nhầm hoặc dữ liệu hỏng.

## 11. Bài tập thực hành và câu hỏi ôn tập

### Bài tập

Bạn được bàn giao Nexus self-hosted phục vụ Maven và Docker. Team cho biết đã nâng cấp thành công và CI sẵn sàng phát hành, nhưng chưa có biên bản nghiệm thu.

Hãy hoàn thành bảng kiểm gồm:

1. Thu thập số **version thực chạy** và node đang phục vụ, ghi đường dẫn tra cứu thông tin này.
2. Xác định edition, license còn hiệu lực không và nếu thương mại thì còn bao nhiêu ngày đến hạn gia hạn.
3. Gọi endpoint đọc và ghi; giả sử `read=200`, `write=503`, giải thích tại sao chưa thể thông qua bước publish.
4. Kiểm tra `maven-public` có member `maven-releases` và `maven-central-proxy` phù hợp; thử resolve dependency bằng tài khoản của CI.
5. Lập phương án publish/re-download một artifact thử nghiệm ở hosted riêng, không chạm release thật.
6. Đề xuất ít nhất ba cảnh báo cần theo dõi và một tình huống phải chuyển cho Platform/License owner.

**Gợi ý đánh giá:** Có được version/edition với bằng chứng; phân biệt sức khỏe app và khả năng ghi; nhận biết cần xác minh cấu hình group và quyền; cảnh báo license expiry, giới hạn usage, dung lượng disk/blob hoặc lỗi writable; có kết quả smoke test và owner xử lý.

### Câu hỏi nhanh

**1. Vì sao phải lấy System Information trên từng node trong cluster?** Vì các node có thể khác phiên bản/plugin/cấu hình hoặc một node còn phục vụ phiên bản cũ dù kế hoạch upgrade đã cập nhật.

**2. `GET /service/rest/v1/status` trả 200 có đủ xác nhận pipeline Docker push chạy không?** Chưa. Cần kiểm tra writable, token, Docker endpoint, blob/DB và publish test.

**3. Điểm khác của CE và license thương mại self-hosted khi kiểm kê là gì?** CE không cần file license thương mại nhưng có EULA/hạn mức; license thương mại cấp quyền tính năng, thời hạn và có thể có hạn mức/usage theo hợp đồng.

**4. Khi nào dùng `/service/rest/v1/status/check` thay cho `/service/metrics/healthcheck`?** Từ Nexus 3.81 trở lên theo tài liệu Status API.

**5. Tại sao một license còn hạn vẫn không bảo đảm Firewall hoạt động?** Vì cần edition/phiên bản phù hợp, tích hợp thành phần yêu cầu và chính sách đã được áp vào đúng repository.

## Tài liệu tham khảo chính thức

- [Sonatype — System Information](https://help.sonatype.com/en/system-information.html): vị trí và nội dung bản kiểm kê hệ thống, privilege `nx-atlas`.
- [Sonatype — Status API](https://help.sonatype.com/en/status-api.html): endpoint read, writable, check và phạm vi giới hạn của kết quả.
- [Sonatype — Status Checks](https://help.sonatype.com/en/status-checks.html): UI health, trạng thái node và danh sách cảnh báo.
- [Sonatype — License Management](https://help.sonatype.com/en/license-management.html): license self-hosted/cloud, tải license và hệ quả hết hạn.
- [Sonatype — Licensing API](https://help.sonatype.com/en/licensing-api.html): endpoint `GET /service/rest/v1/system/license` và trường dữ liệu.
- [Sonatype — Usage Center](https://help.sonatype.com/en/usage-center.html): giám sát mức sử dụng CE/Pro.
- [Sonatype — Usage Metrics](https://help.sonatype.com/en/usage-metrics.html): phương pháp tính request/component và độ trễ số liệu.
- [Sonatype — Service Metrics Data API](https://help.sonatype.com/en/service-metrics-data-api.html): quyền truy cập và đường dẫn metrics theo phiên bản.
- [Sonatype — Nexus Repository 3 Versions Status](https://help.sonatype.com/en/sonatype-nexus-repository-3-versions-status.html): vòng đời hỗ trợ phiên bản.
- [Sonatype — Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html): bước xác minh sau nâng cấp.
- [Sonatype — Install Self-Hosted Nexus Repository](https://help.sonatype.com/en/install-nexus-repository.html): onboarding, mật khẩu khởi tạo và license persistence.
