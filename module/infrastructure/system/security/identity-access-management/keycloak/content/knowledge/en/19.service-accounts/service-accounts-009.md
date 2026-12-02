# Truy vết hoạt động service account

Service account cho phép một workload xác thực mà không cần người dùng đăng nhập tương tác. Khi một tiến trình nhập dữ liệu, hệ thống CI/CD hoặc dịch vụ nền dùng danh tính này, người vận hành cần trả lời được: danh tính nào đã xin token, từ đâu, đã thực hiện thao tác gì và ai đã thay đổi quyền của nó trước đó.

Trong bài này, ta xây dựng dấu vết cho client `batch-importer` trong realm `platform-prod`. Client đại diện cho tiến trình nhập dữ liệu vào `catalog-api`. Các nguyên tắc áp dụng cho nhiều ngôn ngữ, hệ điều hành và nền tảng triển khai; không phụ thuộc framework ứng dụng.

Sau bài học, người học có thể phân biệt các lớp bằng chứng, chọn trường định danh, liên kết sự kiện Keycloak với nhật ký API, phát hiện hành vi bất thường và xác định giới hạn của kết luận điều tra.

## 1. Ba câu hỏi cần ba lớp bằng chứng

Một access token được cấp thành công chưa chứng minh một thao tác nghiệp vụ đã xảy ra. Ngược lại, API nhận được token hợp lệ không có nghĩa Keycloak vừa nhận một yêu cầu mới: workload có thể tái sử dụng token trong nhiều phút.

| Câu hỏi | Nguồn bằng chứng chính | Ví dụ |
|---|---|---|
| Client có xin token thành công hay thất bại không? | Sự kiện xác thực tại Keycloak | Cấp token theo `client_credentials`; từ chối thông tin xác thực client |
| Ai thay đổi cấu hình, credential hoặc quyền? | Admin events của Keycloak và lịch sử triển khai | Đổi credential, sửa role mapping, thay đổi client scope |
| Danh tính đã gọi tài nguyên nào, kết quả ra sao? | Nhật ký gateway, resource server và audit nghiệp vụ | Gọi `POST /imports`, bị từ chối quyền xóa, hoàn tất một lô nhập |

Cần thêm nhật ký workload và nền tảng để biết instance, phiên bản triển khai, lịch chạy, pod hoặc máy chủ nào thực hiện lời gọi. Keycloak thường chỉ biết danh tính đã xác thực và thông tin kết nối mà nó nhận được.

```mermaid
sequenceDiagram
    participant W as Workload batch-importer
    participant K as Keycloak
    participant A as catalog-api
    participant L as Kho nhật ký tập trung
    W->>K: Xin access token bằng client_credentials
    K-->>W: Access token
    K->>L: Sự kiện cấp token / lỗi xác thực
    W->>A: Gọi API kèm token và ngữ cảnh truy vết
    A->>A: Kiểm tra token và phân quyền
    A-->>W: Kết quả xử lý
    A->>L: Nhật ký truy cập và audit nghiệp vụ
    W->>L: Job, instance, trace và kết quả công việc
```

Nếu `catalog-api` tự xác minh chữ ký JWT, Keycloak không tham gia vào từng lời gọi API. Vì vậy không thể dùng riêng danh sách sự kiện Keycloak để tái dựng mọi lần đọc hoặc sửa dữ liệu.

## 2. Hiểu đúng sự kiện service account

### 2.1. Đừng chỉ tìm sự kiện đăng nhập của người dùng

Trong luồng `client_credentials` của Keycloak 26.2.5, loại sự kiện thành công là `CLIENT_LOGIN`. Khi luồng này ghi nhận lỗi, loại tương ứng là `CLIENT_LOGIN_ERROR`. Cần đối chiếu bản Keycloak đang vận hành và thực hiện một yêu cầu kiểm chứng để xác nhận cấu trúc thực tế; không lọc duy nhất `LOGIN` rồi kết luận service account chưa hoạt động. Căn cứ cho tên sự kiện này là [luồng client credentials của Keycloak 26.2.5](https://github.com/keycloak/keycloak/blob/26.2.5/services/src/main/java/org/keycloak/protocol/oidc/grants/ClientCredentialsGrantType.java).

`CLIENT_LOGIN` là dấu vết tại máy chủ định danh. Nó không tự biểu diễn một phiên đăng nhập trình duyệt hay hành động nghiệp vụ của người dùng.

Với yêu cầu thất bại sớm, Keycloak có thể chưa xác định được service-account user. Khi đó `userId` có thể thiếu. Đừng yêu cầu tất cả bản ghi lỗi phải có cả `clientId` và `userId` mới đưa vào điều tra: lỗi từ client chưa biết hoặc tên client sai cũng là tín hiệu cần giữ lại.

### 2.2. Danh sách session không phải nhật ký hoạt động

Mặc định, cách dùng service account không giữ phiên người dùng như một lần đăng nhập tương tác. Tùy cấu hình, phiên và refresh token có thể có hành vi khác. Không dùng trang Sessions hoặc một trường `sessionId` làm điều kiện bắt buộc để nhận diện hoạt động service account. [Hướng dẫn service account](https://www.keycloak.org/docs/26.2.5/server_admin/index.html#_service_accounts) mô tả hành vi mặc định của luồng này.

Một bảng Sessions trống không chứng minh client không xin token. Một chuỗi gọi API dùng chung token cũng không cần sinh thêm sự kiện cấp token cho mỗi request.

## 3. Chọn định danh để tránh ghép nhầm

Tên hiển thị giúp con người đọc nhanh, nhưng điều tra cần cả định danh ổn định và bối cảnh môi trường.

| Trường | Ý nghĩa và cách sử dụng |
|---|---|
| Môi trường, cụm, nguồn phát log | Phân biệt production, staging và từng cụm Keycloak hoặc API |
| Issuer, realm | Xác định không gian danh tính; cùng tên client ở hai realm là hai danh tính khác nhau |
| `clientId` của Keycloak | Tên OAuth client, ví dụ `batch-importer`; dùng để tìm sự kiện cấp token |
| ID nội bộ của client | Định danh đối tượng cấu hình client; thường xuất hiện trong đường dẫn quản trị |
| Service-account user ID | Định danh user gắn với client; có thể xuất hiện ở `userId` của sự kiện và trong `sub` của token theo cấu hình thông thường |
| `sub` trong token đã xác minh | Chủ thể mà resource server đã xác thực; lưu cùng issuer và chính sách ánh xạ danh tính |
| `azp` hoặc claim client theo hợp đồng token | Bổ sung danh tính ứng dụng gọi; không mặc định mọi loại token đều có cùng claim |
| `jti`, nếu có | Định danh token, hữu ích khi theo dõi một token được dùng ở nhiều request |
| Trace ID, request ID, job ID | Theo dõi một luồng gọi, một lần xử lý HTTP hoặc một lần chạy công việc |

Một số lỗi dễ gặp:

- Dùng ID nội bộ của client để lọc trường sự kiện vốn chứa tên `clientId`.
- Dùng `preferred_username`, chẳng hạn `service-account-batch-importer`, làm khóa duy nhất trong mọi hệ thống.
- Đồng nhất `aud` với client gọi. Audience chỉ nơi token được phát hành để sử dụng; nó không thay thế danh tính bên gọi.
- Mặc định `sub` luôn bằng ID user nội bộ dù đã dùng mapper hoặc cơ chế đổi subject.
- Nhìn thấy cùng địa chỉ IP và kết luận cùng một workload. Nhiều instance có thể đi qua chung NAT hoặc proxy.

Nên giữ bản đồ có lịch sử giữa môi trường, issuer, realm, `clientId`, ID client nội bộ, service-account user ID và chủ sở hữu vận hành. Nếu xóa rồi tạo lại client cùng tên, ID cũ và ID mới phải được phân biệt trong dòng thời gian.

Các claim chỉ trở thành bằng chứng danh tính sau khi resource server đã kiểm tra token: chữ ký hoặc cơ chế xác minh phù hợp, issuer, audience dự kiến và thời hạn. Đọc payload JWT bằng base64 không thực hiện các bước đó.

## 4. Bật thu thập trước khi cần điều tra

### 4.1. Lưu sự kiện trong realm

Trong cấu hình Events của realm, bật lưu user events và chọn những loại phục vụ service account, bao gồm thành công và thất bại của client login. Đặt thời gian lưu phù hợp với nhu cầu tìm kiếm ngắn hạn và tải cơ sở dữ liệu. Tên tab và vị trí thao tác có thể thay đổi theo phiên bản.

Bật thêm lưu admin events nếu cần điều tra thay đổi cấu hình. Đánh giá riêng tùy chọn lưu representation: bản biểu diễn thao tác có thể chứa dữ liệu nhạy cảm hoặc thông tin cấu hình rộng hơn nhu cầu theo dõi.

Lưu sự kiện vào kho của Keycloak và chuyển sự kiện qua event listener là hai đường thu thập khác nhau. Bật một đường không bảo đảm đường kia đã hoạt động. Các khả năng cấu hình được mô tả trong [hướng dẫn auditing của Keycloak](https://www.keycloak.org/docs/26.2.5/server_admin/index.html#configuring-auditing-to-track-events).

### 4.2. Đưa sự kiện ra hệ thống log

Có thể dùng listener `jboss-logging` để ghi sự kiện ra log máy chủ rồi chuyển đến kho tập trung. Với cấu hình mặc định được mô tả trong tài liệu Keycloak, sự kiện thành công dùng mức `DEBUG`, còn lỗi dùng `WARN`. Nếu chỉ thu log từ `INFO`, có thể thấy lỗi nhưng bỏ lỡ toàn bộ lần cấp token thành công. Cần kiểm tra cả mức của category `org.keycloak.events`, mức của listener và bộ lọc tại từng log handler hoặc agent. [Tài liệu Logging Event Listener](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/events/login.adoc) giải thích các mức này.

Chỉ mở mức chi tiết cho category và khoảng thời gian cần thiết. Ghi toàn bộ request body hoặc bật log chi tiết rộng khắp có thể đưa thông tin xác thực vào log và làm tăng chi phí vận hành.

HTTP access log là nguồn bổ sung để biết request đến endpoint token và mã HTTP; nó không thay thế sự kiện xác thực có ngữ nghĩa. Tương tự, log của Keycloak chỉ bao phủ HTTP đến Keycloak, không phải traffic của mọi API được bảo vệ. Xem [cấu hình logging và HTTP access logging](https://www.keycloak.org/server/logging).

### 4.3. Kiểm chứng đường đi của từng loại log

Trên môi trường thử nghiệm, dùng client dành riêng để tạo một lần xin token thành công, một lần lỗi credential và một thay đổi role không nhạy cảm có thể hoàn tác. Xác nhận mỗi bản ghi xuất hiện ở nơi dự kiến với đúng realm, client và thời gian.

Việc cấu hình được lưu thành công chỉ xác nhận thao tác quản trị. Nó chưa xác nhận pipeline thu thập đã nhận, phân tích và lập chỉ mục bản ghi. Không dùng credential production để cố tình tạo lỗi kiểm chứng.

## 5. Chuẩn hóa bản ghi mà không làm mất bằng chứng

Các ví dụ sau là schema chuẩn hóa do hệ thống quan sát thiết kế, không phải cam kết về JSON nguyên gốc Keycloak. Tên trường và giá trị đã được minh họa để người học thấy mối liên hệ.

### 5.1. Bản ghi cấp token

```json
{
  "timestamp": "2026-11-30T02:00:01.120Z",
  "ingested_at": "2026-11-30T02:00:01.640Z",
  "source": "keycloak-event",
  "environment": "production",
  "realm": "platform-prod",
  "event_type": "CLIENT_LOGIN",
  "client_id": "batch-importer",
  "service_account_user_id": "sa-user-7c12",
  "source_ip": "10.20.1.14",
  "outcome": "success"
}
```

Nên lưu riêng thời điểm sự kiện và thời điểm tiếp nhận. Chênh lệch giữa hai thời điểm giúp phân biệt một đợt tấn công mới với một lô log cũ vừa được gửi lại sau khi collector mất kết nối.

Với lỗi, giữ mã lỗi có cấu trúc nếu nguồn cung cấp. Không suy diễn rằng chuỗi lỗi đã chắc chắn chỉ ra credential bị đánh cắp: cấu hình sai, lỗi triển khai và tấn công có thể tạo tín hiệu tương tự.

### 5.2. Bản ghi tại resource server

```json
{
  "timestamp": "2026-11-30T02:00:02.018Z",
  "source": "application-audit",
  "environment": "production",
  "service": "catalog-api",
  "issuer": "https://identity.example.org/realms/platform-prod",
  "subject": "sa-user-7c12",
  "client_id": "batch-importer",
  "authentication_result": "accepted",
  "authorization_result": "allowed",
  "required_permission": "catalog.import",
  "route": "/imports",
  "method": "POST",
  "status": 202,
  "trace_id": "0af7651916cd43dd8448eb211c80319c",
  "request_id": "req-import-481",
  "job_id": "daily-import-2026-11-30",
  "token_jti": "token-92ac",
  "workload_instance": "import-worker-3"
}
```

Một phản hồi `202` chỉ cho thấy yêu cầu được tiếp nhận để xử lý. Nếu nhập dữ liệu chạy bất đồng bộ, cần audit tiếp theo như `import.completed` hoặc `import.failed`, cùng job ID và số bản ghi xử lý. Access log không đủ để khẳng định giao dịch nghiệp vụ đã hoàn tất.

Lưu tên route như `/imports/{id}` khi có thể, tránh lưu toàn bộ URL chứa dữ liệu nhạy cảm. Nhật ký từ chối quyền nên ghi permission hoặc policy liên quan, nhưng không cần sao chép toàn bộ token và mọi role.

### 5.3. Không ghi credential hoặc token đầy đủ

Loại khỏi log các trường như `Authorization`, `client_secret`, client assertion và access token/refresh token nguyên vẹn. Áp dụng che dữ liệu tại cả ứng dụng, proxy, agent thu thập và màn hình hỗ trợ kỹ thuật.

Nếu cần liên kết token mà không có `jti` phù hợp, có thể thiết kế fingerprint bằng HMAC có khóa do hệ thống quan sát quản lý. Lưu định danh phiên bản khóa để phục vụ luân chuyển. Fingerprint chỉ giúp đối chiếu các bản ghi được tính theo cùng quy ước; nó không xác minh token, cũng không chứng minh ai đang cầm token. Bản thân fingerprint vẫn nên được giới hạn truy cập và thời gian lưu.

Không tin trường `client_id` do caller tự gửi trong header tùy ý. API phải tạo danh tính audit từ ngữ cảnh xác thực đã kiểm chứng. Header request ID hoặc trace context từ bên ngoài cũng cần được kiểm tra định dạng, giới hạn kích thước và xử lý theo chính sách ở ranh giới tin cậy.

## 6. Liên kết sự kiện theo mức độ chắc chắn

### 6.1. Chuỗi thời gian minh họa

| Thời gian UTC | Bằng chứng | Điều có thể kết luận |
|---|---|---|
| 01:58:00 | Admin event thay đổi role mapping của service-account user | Có thao tác quản trị tác động đến danh tính; cần xem actor và nội dung thay đổi |
| 02:00:01 | `CLIENT_LOGIN` của `batch-importer` | Keycloak ghi nhận cấp token thành công |
| 02:00:02 | API chấp nhận token có subject đã xác minh, tạo import `481` | Yêu cầu tạo import đã vượt qua xác thực và phân quyền tại API |
| 02:00:04 | Audit `import.completed`, job ID tương ứng | Công việc nhập đã hoàn tất theo bằng chứng của hệ thống nghiệp vụ |

Thứ tự này gợi ý một chuỗi liên quan, nhưng chỉ gần nhau về thời gian chưa đủ chứng minh sự thay đổi role là nguyên nhân cho quyền được cho phép. Cần đối chiếu mapping thực sự thay đổi, các quyền có trong token tại thời điểm đó và policy API đã áp dụng.

### 6.2. Phân biệt ba loại mã tương quan

- **Event ID** nhận diện một bản ghi sự kiện tại nguồn. Nó không mặc nhiên là token ID.
- **Token ID hoặc fingerprint** có thể nối nhiều lời gọi dùng cùng token. Nó không tự nối chính xác với sự kiện cấp token nếu nguồn sự kiện không có trường tương ứng đã được kiểm chứng.
- **Trace ID** nối các span của một lần xử lý phân tán. Workload có thể xin token ở một trace riêng, rồi dùng token đó trong hàng trăm trace khác.

Không giả định Keycloak tự sao chép một header request ID tùy ý vào tất cả event records. Việc truyền, ghi và giữ trace context cần được thiết kế và kiểm chứng ở từng thành phần.

Khi có khóa token chung đã xác nhận ở hai nguồn, có thể liên kết chính xác hơn. Khi chỉ có client, realm, thời gian và địa chỉ nguồn, nên gọi kết quả là đối chiếu theo bối cảnh, kèm mức độ tin cậy. Một client có nhiều instance dùng chung secret vẫn không cho biết instance nào đã lấy token chỉ từ danh tính client.

Trong trường hợp cần quy trách nhiệm theo workload, nên kết hợp danh tính tách biệt, định danh instance từ nền tảng, dữ liệu của secret manager hoặc cơ chế xác thực client có thể phân biệt tốt hơn. Không kỳ vọng một tên service account dùng chung sẽ cung cấp mức chi tiết mà mô hình danh tính không tạo ra.

## 7. Tìm kiếm sự kiện bằng Admin REST API

Admin REST API hỗ trợ đọc sự kiện và bộ lọc như client, loại sự kiện, người dùng, thời gian, địa chỉ IP cùng phân trang. Đường dẫn realm dùng tên realm. Các tham số và hành vi cần đối chiếu đúng phiên bản đang chạy trong [Keycloak Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/#_realms_admin).

Ví dụ dưới đây dùng Bash và `curl`. `AUDIT_READER_TOKEN` được cấp trước bằng quy trình quản trị phù hợp, có quyền đọc sự kiện trong realm và không được in ra terminal. Không cấp thêm quyền quản trị cho chính `batch-importer` chỉ để phục vụ điều tra.

```bash
curl --fail-with-body --silent --show-error --get \
  'https://identity.example.org/admin/realms/platform-prod/events' \
  --header "Authorization: Bearer ${AUDIT_READER_TOKEN}" \
  --data-urlencode 'client=batch-importer' \
  --data-urlencode 'type=CLIENT_LOGIN' \
  --data-urlencode 'type=CLIENT_LOGIN_ERROR' \
  --data-urlencode 'first=0' \
  --data-urlencode 'max=100'
```

Tăng offset để đọc các trang tiếp theo; giới hạn tìm kiếm theo cửa sổ thời gian của cuộc điều tra. Nếu thu thập định kỳ bằng API, cần xử lý bản ghi trùng, dữ liệu đến trễ và thay đổi tập kết quả trong lúc phân trang. Không coi `first=100` như checkpoint bền vững của một luồng sự kiện liên tục.

Khi tìm thay đổi quyền hoặc credential, cần đọc admin events trong cùng khoảng thời gian:

```bash
curl --fail-with-body --silent --show-error --get \
  'https://identity.example.org/admin/realms/platform-prod/admin-events' \
  --header "Authorization: Bearer ${AUDIT_READER_TOKEN}" \
  --data-urlencode 'first=0' \
  --data-urlencode 'max=100'
```

Trong admin event, hãy tách **actor thực hiện thao tác** khỏi **tài nguyên bị tác động**. Nếu một quản trị viên sửa quyền của service account, actor là quản trị viên; tài nguyên đích có thể là service-account user hoặc client. Lọc chỉ theo actor là service account sẽ bỏ lỡ thay đổi đó.

Ngược lại, nếu service account được phép gọi Admin REST API và đã thay đổi một tài nguyên, chính danh tính máy có thể là actor của admin event. Một tài khoản chạy automation quản trị vì vậy cần được truy vết ở cả hai vai trò: xin token và thực hiện thao tác quản trị.

Đường dẫn tài nguyên có thể chứa ID nội bộ. Hãy tra bản đồ danh tính và xem operation, resource path, actor, thời gian cùng lỗi; đừng ghép chỉ bằng tên client hiển thị.

## 8. Thiết kế phát hiện bất thường có ngữ cảnh

| Tín hiệu | Giả thuyết cần kiểm tra | Dữ liệu bổ sung |
|---|---|---|
| Tăng đột biến `CLIENT_LOGIN_ERROR` | Credential cũ sau rotation, cấu hình nhầm hoặc thử credential | Lịch triển khai, nguồn kết nối, mã lỗi, thay đổi secret |
| Tần suất xin token tăng mạnh | Mất cache, vòng lặp retry, tăng replica hoặc lạm dụng credential | Số instance, token lifetime, lỗi API, thay đổi workload |
| Cấp token từ nguồn chưa thấy trước đó | Dịch chuyển hạ tầng hoặc credential bị dùng ngoài vùng dự kiến | NAT, proxy, egress inventory, lịch di chuyển |
| API từ chối quyền tăng trong khi cấp token vẫn thành công | Token thiếu quyền, sai audience hoặc cố gọi chức năng ngoài phạm vi | Kết quả xác thực, policy API, quyền trong token đã xác minh |
| Role thay đổi rồi xuất hiện thao tác nhạy cảm | Thay đổi có kế hoạch hoặc leo thang đặc quyền | Actor quản trị, ticket thay đổi, audit nghiệp vụ |
| Không còn sự kiện của client dự kiến hoạt động | Job dừng, pipeline log lỗi hoặc thay đổi cấu hình thu thập | Heartbeat workload, collector, độ trễ tiếp nhận, endpoint token |

Ngưỡng phải dựa trên hành vi bình thường của workload. Ví dụ, số lần cấp token phụ thuộc cách cache và số instance, không chỉ số lượng API request. Một đợt scale từ 2 lên 20 replica có thể làm tăng số yêu cầu token hợp lệ mà không có sự cố bảo mật.

Không xây cảnh báo chỉ từ số lỗi tuyệt đối. Nên kết hợp số lần lỗi, tỷ lệ lỗi, số lần thành công, nguồn mới, hành vi API và mức nhạy cảm của quyền. Với client ít hoạt động, một nguồn hoàn toàn mới có thể đáng xem xét hơn hàng trăm lỗi đã biết trong lúc triển khai thử nghiệm.

Metrics giúp nhận ra xu hướng; log và audit giúp điều tra từng sự kiện. Tránh đưa `jti`, trace ID hoặc user ID có số lượng lớn vào nhãn metrics vì chúng tạo cardinality cao. Những giá trị này thích hợp hơn cho log hoặc trace có cơ chế tìm kiếm tương ứng.

## 9. Vận hành dấu vết đáng tin cậy

### 9.1. Thời gian, proxy và nhiều node

Đồng bộ thời gian trên Keycloak, workload, gateway và API. Chuẩn hóa timestamp về UTC để liên kết, đồng thời giữ timezone hoặc timestamp gốc khi cần bảo toàn bằng chứng.

Với Keycloak nhiều node, thu từ tất cả node và gắn nguồn phát. Chuyển request sang node khác không được làm biến mất sự kiện khỏi kho tìm kiếm. Pipeline có thể gửi lại bản ghi sau lỗi mạng; cần cơ chế nhận diện trùng phù hợp với dữ liệu nguồn.

Địa chỉ IP chịu ảnh hưởng của reverse proxy và cấu hình forwarded headers. Chỉ tin các header này từ proxy được phép. Nếu cấu hình sai ranh giới tin cậy, caller có thể tác động vào thông tin nguồn; nếu không nhận cấu hình proxy phù hợp, mọi sự kiện có thể chỉ mang IP của proxy.

### 9.2. Lưu giữ và quyền truy cập

Kho sự kiện của Keycloak phục vụ tra cứu theo cấu hình lưu giữ; không nên mặc định đó là kho bằng chứng dài hạn chống sửa xóa. Chuyển dữ liệu cần lưu lâu sang hệ thống tập trung, phân quyền đọc/ghi riêng và áp dụng cơ chế bảo toàn phù hợp với yêu cầu tổ chức.

Thời gian lưu của Keycloak, log tập trung, trace và audit nghiệp vụ phải được thiết kế cùng nhau. Giữ 90 ngày sự kiện cấp token nhưng chỉ giữ 2 ngày audit nghiệp vụ có thể khiến cuộc điều tra sau một tháng không xác định được dữ liệu đã bị tác động.

Theo dõi lỗi parse, lượng log bị loại, độ trễ tiếp nhận và tình trạng collector. Một dashboard không có cảnh báo chỉ có ý nghĩa khi đường thu thập vẫn hoạt động. Hạn chế sampling đối với sự kiện bảo mật hoặc audit bắt buộc; nếu có sampling, phải ghi rõ phạm vi và giới hạn suy luận.

### 9.3. Rotation không thay thế việc điều tra token đã cấp

Khi phát hiện credential có thể bị lộ, thay credential giúp chặn việc tiếp tục xác thực bằng credential cũ theo cấu hình áp dụng. Không mặc định thao tác này khiến mọi access token đã cấp mất hiệu lực ngay tại các API đang xác minh JWT cục bộ.

Cần xác định thời điểm nghi ngờ lộ credential, các lần cấp token, thời hạn token và hành vi tại API trong cửa sổ ảnh hưởng. Biện pháp ngăn chặn tiếp theo phụ thuộc kiến trúc kiểm tra token và chính sách của resource server. Kết luận điều tra phải phân biệt rõ việc đã chặn xin token mới với việc đã chặn sử dụng token cũ.

## 10. Quy trình điều tra một hoạt động đáng ngờ

Giả sử `batch-importer` vốn chỉ nhập dữ liệu vào đầu ngày, nhưng lúc 11:30 UTC API ghi nhận yêu cầu xóa catalog.

1. **Bắt đầu từ audit API.** Xác định route, thời điểm, kết quả xác thực, kết quả phân quyền, subject, issuer, token ID nếu có, trace và tài nguyên bị tác động. Phân biệt yêu cầu bị từ chối với hành động xóa đã hoàn tất.
2. **Xác định danh tính.** Đối chiếu issuer, subject và claim client đã xác minh với bản đồ service account, bao gồm lịch sử xóa hoặc tạo lại client.
3. **Tìm sự kiện cấp token.** Mở cửa sổ trước thao tác theo thời hạn token và độ lệch đồng hồ có thể có. Không tìm duy nhất vài giây ngay trước request vì token có thể được cache.
4. **Xem thay đổi quản trị.** Tìm thao tác sửa credential, role, scope hoặc policy liên quan trước sự kiện. Xác định actor và cơ sở của thay đổi.
5. **Đối chiếu workload.** Tìm trace, job, instance, lịch chạy, lịch triển khai và dữ liệu nền tảng. Xác minh nguồn IP có thuộc egress dự kiến hay không.
6. **Đánh giá phạm vi và bảo toàn bằng chứng.** Giữ các bản ghi liên quan theo quy trình tổ chức, ghi rõ khoảng trống dữ liệu và độ tin cậy của mối liên hệ. Nếu thiếu khóa token chung, không tuyên bố đã ghép chính xác lần cấp token với request chỉ dựa trên thời gian gần nhau.

Một báo cáo tốt có thể kết luận: “API đã từ chối thao tác xóa của subject này; có token được cấp cho client trong cửa sổ phù hợp; chưa xác định được instance đã sử dụng token.” Đây là kết luận có phạm vi rõ ràng, hữu ích hơn việc suy diễn một lần cấp token thành bằng chứng xóa dữ liệu thành công.

## 11. Kết quả cần đạt

Một thiết kế truy vết service account đầy đủ cần cho phép đi từ danh tính trong token đã xác minh đến request API, kết quả nghiệp vụ, sự kiện xác thực và các thay đổi quản trị liên quan. Các khóa liên kết phải có ý nghĩa rõ ràng, nguồn log phải được kiểm chứng và dữ liệu nhạy cảm phải được loại bỏ trước khi lưu.

Giới hạn quan trọng nhất là khả năng quy trách nhiệm: dấu vết chứng minh danh tính máy nào đã được sử dụng, nhưng không tự xác định con người hoặc instance đứng sau một credential dùng chung. Muốn điều tra đến mức chi tiết đó, mô hình danh tính và dữ liệu nền tảng phải được thiết kế tương ứng ngay từ đầu.