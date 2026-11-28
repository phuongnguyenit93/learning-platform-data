# gRPC endpoint: kiểm kê và bảo vệ điểm cuối gRPC

**gRPC endpoint** là điểm giao tiếp mà qua đó một client gọi một method được cung cấp bởi dịch vụ gRPC. gRPC thường chạy trên HTTP/2, dùng Protocol Buffers (Protobuf) để mô tả service, method và cấu trúc thông điệp. Một lời gọi thường được định tuyến theo đường dẫn dạng `/package.Service/Method`; dữ liệu request và response được mã hóa theo schema Protobuf, còn metadata và status được truyền qua header cùng trailer của HTTP/2.

Trong quản lý bề mặt tấn công API, kiểm kê gRPC cần nhận diện cả service lẫn từng method, kiểu giao tiếp, dữ liệu trao đổi, danh tính gọi, quyền cần thiết và hạ tầng trung gian. Chỉ ghi hostname hoặc cổng là chưa đủ: cùng một listener có thể cung cấp nhiều service, mỗi service có nhiều method và mỗi method có mức độ nhạy cảm khác nhau. Một method đọc trạng thái công khai có thể có yêu cầu bảo vệ khác với method thay đổi quyền, xuất dữ liệu hoặc thực hiện giao dịch.

**gRPC endpoint inventory** là danh mục có cấu trúc về các service và method gRPC, địa chỉ truy cập, schema, kiểu streaming, cơ chế xác thực/phân quyền, dữ liệu, owner, phụ thuộc và kiểm soát vận hành. Danh mục giúp xác định điểm vào của API, hiểu ranh giới tin cậy và ưu tiên gia cố những method có thể gây tác động lớn.

## 1. gRPC endpoint là gì?

Trong gRPC, service định nghĩa một nhóm method. Client gọi method thông qua stub được tạo từ schema `.proto` hoặc thông qua client tương thích. Mỗi method có kiểu request, kiểu response và một trong bốn kiểu giao tiếp chính:

| Kiểu method | Cách trao đổi | Ví dụ sử dụng |
|---|---|---|
| Unary RPC | Một request và một response | Tra cứu hồ sơ, tạo đơn hàng |
| Server streaming | Một request, nhiều response từ server | Theo dõi trạng thái, nhận luồng sự kiện |
| Client streaming | Nhiều request, một response | Gửi lô dữ liệu hoặc nội dung theo từng phần |
| Bidirectional streaming | Hai phía gửi nhiều message trong cùng một luồng | Đồng bộ trạng thái hoặc trao đổi sự kiện hai chiều |

Một endpoint gRPC thường được xác định bởi tổ hợp địa chỉ server, service và method. Ví dụ `api.example.com:443` có thể cung cấp method `/commerce.orders.v1.OrderService/GetOrder`. Cổng `443` chỉ là ví dụ; gRPC có thể dùng cổng khác theo cấu hình. Không nên suy ra loại dịch vụ chỉ từ số cổng.

### 1.1. Thành phần của một lời gọi

Một lời gọi gRPC điển hình có các thành phần:

- **Transport:** kết nối HTTP/2, thường được bảo vệ bằng TLS.
- **Path:** định danh package, service và method.
- **Headers và metadata:** thông tin định tuyến, xác thực, tracing hoặc ngữ cảnh ứng dụng.
- **Message:** request hoặc response được mã hóa theo Protobuf.
- **Trailers:** metadata cuối luồng, thường chứa `grpc-status` và có thể có `grpc-message`.
- **Deadline và cancellation:** giới hạn thời gian xử lý và tín hiệu hủy lời gọi.

Các thành phần này đều có ý nghĩa khi kiểm kê. Ví dụ, một method có thể yêu cầu token trong metadata, giới hạn deadline, nhận message lớn hoặc duy trì stream lâu dài. Nếu chỉ xem định nghĩa `.proto`, các kiểm soát runtime và cấu hình transport có thể bị bỏ sót.

### 1.2. gRPC, gRPC-Web và HTTP API gateway

gRPC tiêu chuẩn thường dùng HTTP/2 và Protobuf. gRPC-Web là biến thể dành cho môi trường trình duyệt, thường đi qua proxy hoặc gateway có khả năng chuyển đổi giao thức. Một số hệ thống cũng công bố REST/JSON thông qua gRPC-Gateway hoặc Envoy transcoding.

Khi một service được tiếp cận qua nhiều giao thức, hãy kiểm kê từng đường vào và liên kết chúng với cùng service/method phía sau. Chính sách xác thực, CORS, rate limit, log và kiểm tra dữ liệu ở gateway có thể khác với chính sách tại gRPC server. Không giả định bảo vệ ở một giao diện tự động áp dụng cho mọi đường truy cập khác.

## 2. Vì sao cần kiểm kê gRPC endpoint?

gRPC thường được dùng cho giao tiếp service-to-service, backend nội bộ, nền tảng cloud và các hệ thống xử lý dữ liệu. Vì vậy, một số endpoint không xuất hiện trong danh sách website hoặc API REST công khai. Tuy nhiên, endpoint nội bộ vẫn có thể bị tiếp cận qua workload bị xâm phạm, mạng đối tác, VPN, gateway cấu hình sai hoặc danh tính có quyền quá rộng.

Kiểm kê gRPC giúp tổ chức:

- Tìm service và method chưa có trong service catalog hoặc API inventory.
- Phân biệt method đọc, ghi, quản trị và method có tác động nghiệp vụ lớn.
- Xác định endpoint public, private, mesh-only hoặc chỉ dành cho workload cụ thể.
- Biết client và workload nào có thể gọi từng method.
- Đánh giá xác thực, phân quyền theo method và quyền trên từng đối tượng.
- Nhận diện server reflection, health checking và endpoint phụ trợ.
- Kiểm soát message size, streaming, deadline, concurrency và giới hạn tài nguyên.
- Liên kết schema, repository, pipeline, proxy, service mesh và hệ thống giám sát.
- Theo dõi thay đổi schema, method, listener và quyền truy cập theo vòng đời.

Một service gRPC có thể không có giao diện người dùng nhưng vẫn xử lý dữ liệu nhạy cảm hoặc cấp quyền cho dịch vụ khác. Việc kiểm kê cần dựa trên khả năng tương tác và tác động của method, không dựa vào việc API có được gọi trực tiếp bởi người dùng hay không.

## 3. Phạm vi tài sản và nguồn phát hiện

Trước khi thu thập, xác định tổ chức, cloud account, cluster, network zone, môi trường và dịch vụ nằm trong phạm vi. Cần phân biệt endpoint do tổ chức quản lý với endpoint của nhà cung cấp hoặc đối tác. Một hostname nội bộ có thể định tuyến đến workload thuộc tenant khác; quyền kiểm tra cần được xác nhận riêng.

### 3.1. Nguồn schema và mã nguồn

Các nguồn hữu ích gồm:

- File `.proto` và repository chứa định nghĩa service, method, message, enum và package.
- Code server/client, generated stub và interceptor.
- API specification, tài liệu service catalog và sơ đồ kiến trúc.
- Build manifest, dependency manifest và artifact registry.
- Pipeline CI/CD tạo hoặc triển khai gRPC service.
- Schema registry hoặc kho descriptor được tổ chức quản lý.

Schema cho biết hợp đồng giao tiếp dự kiến, nhưng không chứng minh method đang được triển khai hoặc được bật trong runtime. Một service có thể đăng ký thêm implementation động, hoặc bản triển khai cũ vẫn cung cấp method đã bị xóa khỏi repository hiện tại. Cần đối chiếu schema với cấu hình và trạng thái runtime.

### 3.2. Nguồn hạ tầng và mạng

Cloud inventory, Kubernetes service/ingress, service mesh, load balancer, API gateway, DNS, firewall, security group và cấu hình proxy có thể cho biết địa chỉ listener, port, protocol và đường truy cập. Kiểm kê cả listener nội bộ, listener public, kết nối liên vùng và kết nối từ đối tác.

Với HTTP/2, xác định proxy hoặc load balancer có hỗ trợ gRPC end-to-end hay có chuyển đổi giao thức. Ghi rõ nơi TLS kết thúc, nơi mã hóa lại và nơi xác thực client được thực hiện. Nếu TLS kết thúc tại proxy, cần hiểu cách proxy xác minh upstream và truyền danh tính đến backend.

### 3.3. Nguồn runtime và quan sát

Log ứng dụng, access log proxy, service mesh telemetry, distributed tracing, audit log và metric có thể cho biết service/method nào đang được gọi, client nào gọi và status trả về. Dữ liệu này giúp phát hiện method đang hoạt động nhưng chưa được đăng ký hoặc method cũ vẫn nhận traffic.

Log không có lời gọi trong một khoảng thời gian không chứng minh method không tồn tại. Method có thể chỉ được gọi theo sự kiện, theo mùa vụ hoặc trong quy trình khẩn cấp. Hãy đối chiếu với owner, schema và cấu hình trước khi quyết định ngừng.

### 3.4. Nguồn danh tính và quyền

IAM, workload identity, service account, certificate inventory, secrets manager, OAuth/OIDC client registry và chính sách service mesh giúp xác định client nào có thể kết nối. Đối chiếu danh tính với quyền gọi service và quyền thực hiện từng method. Không chỉ ghi “có mTLS” hoặc “có token”; cần xác định danh tính được xác minh và quyền thực tế được cấp.

## 4. Các trường thông tin cần có trong inventory

Nên tạo bản ghi ở cả cấp service và method. Cấp service mô tả listener, owner và hạ tầng; cấp method mô tả hành vi, dữ liệu, kiểu streaming và chính sách truy cập.

| Nhóm | Trường thông tin | Câu hỏi cần trả lời |
|---|---|---|
| Định danh | Service ID, package, service name, method name | Đây là service/method nào? |
| Địa chỉ | Hostname, port, authority, network zone | Client tiếp cận qua đường nào? |
| Giao thức | HTTP/2, TLS, gRPC-Web hoặc gateway translation | Giao thức nào được dùng trên từng đoạn? |
| Schema | Proto file, descriptor version, request/response type | Dữ liệu được mô tả như thế nào? |
| Kiểu RPC | Unary, server streaming, client streaming, bidirectional | Luồng request/response hoạt động ra sao? |
| Exposure | Public, private, mesh-only, partner, restricted | Chủ thể nào có thể tiếp cận? |
| Identity | User, service account, workload identity, certificate | Ai hoặc workload nào gọi method? |
| Authorization | Method permission, resource scope, tenant boundary | Caller được phép làm gì trên tài nguyên nào? |
| Data | Loại dữ liệu, độ nhạy, nơi lưu và đích gửi | Dữ liệu nào đi qua method? |
| Runtime limits | Deadline, message size, stream duration, concurrency | Tài nguyên được giới hạn ra sao? |
| Controls | TLS/mTLS, interceptor, rate limit, audit, validation | Kiểm soát nào đang được áp dụng? |
| Dependencies | Proxy, mesh, database, queue, downstream service | Method phụ thuộc vào thành phần nào? |
| Ownership | Owner team, technical contact, business service | Ai chịu trách nhiệm? |
| Lifecycle | Active, deprecated, disabled, review date | Method còn cần thiết không? |

Nếu chưa xác định được một trường, dùng trạng thái `unknown` hoặc `pending-validation` và giao owner xác minh. Không suy ra exposure từ tên service, tên namespace hoặc port mặc định.

### 4.1. Ghi nhận method riêng biệt

Một service có thể có method như `GetOrder`, `CreateOrder`, `CancelOrder` và `ExportOrders`. Dù cùng dùng một listener và cùng schema package, mức tác động khác nhau. Inventory nên ghi nhận từng method, loại RPC, loại dữ liệu, quyền và giới hạn riêng.

Ví dụ, `GetOrder` cần xác minh caller có quyền đọc đúng đơn hàng và tenant; `CancelOrder` cần kiểm tra quyền thay đổi trạng thái, tính hợp lệ nghiệp vụ và chống xử lý lặp; `ExportOrders` có thể cần giới hạn phạm vi, phê duyệt hoặc audit đặc biệt vì tạo dữ liệu hàng loạt.

### 4.2. Schema và tương thích phiên bản

Protobuf schema là hợp đồng giữa client và server. Khi ghi nhận phiên bản, lưu repository hoặc descriptor được dùng để build, package, version và lịch sử thay đổi. Thay đổi field number, kiểu dữ liệu, enum hoặc semantics có thể ảnh hưởng client cũ.

Khi chỉnh schema, không tái sử dụng field number đã xóa; nên đánh dấu field hoặc tên đã bỏ bằng `reserved` theo quy tắc Protobuf. Thay đổi tương thích cần được kiểm tra với client đang triển khai. Schema registry và artifact cần có owner, quyền ghi và lịch sử để tránh descriptor không rõ nguồn gốc được đưa vào sử dụng.

## 5. Xác thực, phân quyền và ranh giới tin cậy

gRPC không tự động cung cấp chính sách xác thực và phân quyền cho mọi ứng dụng. Cơ chế bảo vệ phụ thuộc vào transport credentials, metadata, interceptor, identity provider và logic nghiệp vụ.

### 5.1. TLS và mutual TLS

TLS bảo vệ tính bí mật và toàn vẹn dữ liệu trên đường truyền, đồng thời xác minh server theo chứng thư. Mutual TLS (mTLS) bổ sung xác minh chứng thư client để server có thể xác định workload hoặc tổ chức gọi. Cần quản lý vòng đời chứng thư, CA tin cậy, SAN, thời hạn, thu hồi và luân chuyển khóa.

Nếu TLS kết thúc tại load balancer hoặc service mesh sidecar, ghi nhận rõ ranh giới mã hóa. Đảm bảo kết nối từ proxy đến backend được bảo vệ theo yêu cầu và backend chỉ tin metadata danh tính được proxy xác thực qua kênh đáng tin cậy. Không chấp nhận header danh tính do client bên ngoài tự đặt nếu chưa được gateway loại bỏ và tái tạo an toàn.

### 5.2. Metadata và token

gRPC metadata thường được truyền dưới dạng HTTP/2 headers. Ứng dụng có thể dùng metadata để gửi bearer token, tenant ID, request ID, tracing context hoặc thông tin nghiệp vụ. Metadata nhị phân thường dùng hậu tố `-bin` theo quy tắc thư viện gRPC.

Không ghi token, cookie hoặc secret vào log. Metadata do client cung cấp không được mặc nhiên tin cậy; tenant ID hoặc user ID trong metadata cần được đối chiếu với danh tính đã xác thực và quyền phía server. Giới hạn kích thước metadata để tránh yêu cầu bất thường tiêu thụ tài nguyên.

### 5.3. Phân quyền theo service, method và đối tượng

Xác thực cho biết caller là ai; phân quyền quyết định caller được thực hiện hành động nào. Cần kiểm tra quyền ở server cho từng method và từng đối tượng dữ liệu. Một policy có thể cho phép workload gọi `GetOrder`, nhưng vẫn cần kiểm tra workload đó có quyền đọc đúng order ID và tenant hay không.

Không dựa vào tên method hoặc package để quyết định mức tin cậy. Một service nội bộ có thể được gọi bởi nhiều workload với quyền khác nhau. Áp dụng least privilege, tách quyền đọc/ghi/quản trị và thu hồi danh tính không còn sử dụng.

### 5.4. Interceptor và kiểm soát tập trung

Client interceptor và server interceptor có thể triển khai logging, tracing, xác thực, phân quyền, deadline hoặc xử lý lỗi dùng chung. Đây là cơ chế hữu ích nhưng cần xác minh rằng interceptor được gắn vào mọi server, service và method cần bảo vệ. Một server mới hoặc method được đăng ký ngoài wrapper chung có thể bỏ qua kiểm soát dự kiến.

Logic nhạy cảm vẫn cần được thực thi ở lớp phù hợp. Ví dụ, kiểm tra quyền trên từng bản ghi nên nằm gần logic nghiệp vụ và dữ liệu; không chỉ dựa vào interceptor kiểm tra role tổng quát.

## 6. Reflection, health checking và endpoint phụ trợ

Ngoài service nghiệp vụ, gRPC có thể cung cấp các service phụ trợ. Chúng cần được đưa vào inventory vì có thể tiết lộ thông tin hoặc ảnh hưởng khả năng quan sát và vận hành.

### 6.1. Server reflection

gRPC Server Reflection cho phép client truy vấn descriptor để khám phá service, method và schema mà server công bố. Công cụ như `grpcurl` có thể dùng reflection để liệt kê service và mô tả method khi tính năng này được bật.

Reflection hữu ích cho phát triển và gỡ lỗi, nhưng nếu mở rộng không cần thiết ở production có thể tiết lộ cấu trúc API, tên method và kiểu dữ liệu. Bản thân reflection không đồng nghĩa có quyền gọi method nghiệp vụ. Cần quyết định rõ môi trường nào được bật, ai được truy cập và có cần giới hạn qua mạng quản trị hoặc danh tính riêng không.

Nếu reflection bị tắt trong production, vẫn có thể kiểm kê bằng `.proto`, descriptor set, tài liệu API hoặc schema registry được quản lý. Không bật reflection công khai chỉ để tiện kiểm kê.

### 6.2. Health checking

gRPC Health Checking Protocol thường cung cấp service `grpc.health.v1.Health` với method `Check` và `Watch`. Load balancer hoặc orchestrator có thể dùng health status để quyết định gửi traffic đến instance. Inventory cần ghi service name được kiểm tra, endpoint, nguồn gọi và dữ liệu trạng thái được tiết lộ.

Health endpoint nên trả thông tin tối thiểu cần thiết cho vận hành. Không đưa stack trace, secret, thông tin kết nối hoặc chi tiết cấu hình nhạy cảm vào health response. Nếu health service được truy cập từ mạng rộng, xem xét giới hạn exposure và rate.

### 6.3. Metrics, admin và debug service

Một tiến trình gRPC có thể đồng thời mở metrics endpoint, pprof/debug endpoint, admin API hoặc giao diện điều khiển. Các endpoint này có thể dùng giao thức khác và cổng khác với gRPC listener chính. Cần kiểm kê riêng, xác định network binding, owner, quyền và dữ liệu hiển thị. Không giả định chúng được bảo vệ chỉ vì gRPC service chính dùng mTLS.

## 7. Streaming và giới hạn tài nguyên

Streaming tạo kết nối tồn tại lâu hơn lời gọi unary và có thể giữ tài nguyên trong suốt thời gian trao đổi. Khi kiểm kê, ghi nhận chiều streaming, thời lượng, số message, kích thước message, tốc độ dữ liệu và cách hủy stream.

Các kiểm soát nên xem xét:

- **Deadline:** đặt thời gian hoàn tất phù hợp; client nên truyền deadline và server cần tôn trọng deadline/cancellation.
- **Message size:** giới hạn kích thước request/response để tránh tiêu thụ bộ nhớ quá mức.
- **Stream duration:** đặt giới hạn hoặc cơ chế tái kết nối phù hợp cho stream dài.
- **Concurrency:** giới hạn số lời gọi và stream đồng thời theo client hoặc workload.
- **Flow control:** dùng cơ chế flow control của HTTP/2 và tránh buffer không giới hạn trong ứng dụng.
- **Rate limiting:** giới hạn tần suất theo danh tính, method hoặc tenant.
- **Compression:** kiểm tra cấu hình nén, giới hạn dữ liệu sau giải nén và tránh xử lý payload không giới hạn.
- **Cancellation:** giải phóng tài nguyên và dừng công việc phía server khi client hủy hoặc deadline hết hạn.

Một method streaming có thể tạo tác động đáng kể dù không có nhiều request mới, vì mỗi stream giữ trạng thái và tài nguyên trong thời gian dài. Cần xem xét giới hạn và giám sát riêng cho loại method này.

## 8. Xử lý lỗi, logging và quan sát

gRPC dùng status code chuẩn như `OK`, `INVALID_ARGUMENT`, `UNAUTHENTICATED`, `PERMISSION_DENIED`, `NOT_FOUND`, `RESOURCE_EXHAUSTED`, `DEADLINE_EXCEEDED`, `UNAVAILABLE` và `INTERNAL`. Status code giúp client xử lý lỗi, nhưng nội dung `grpc-message` và metadata trailer không nên chứa stack trace, câu truy vấn, token hoặc dữ liệu nhạy cảm.

Log và tracing nên hỗ trợ truy vết service, method, caller, status, latency và request correlation ID. Tránh log toàn bộ payload nếu chứa dữ liệu cá nhân hoặc bí mật. Với streaming, cần ghi nhận thời gian sống, số message và kết quả kết thúc ở mức phù hợp, đồng thời giới hạn cardinality của label metric để tránh tạo quá nhiều chuỗi thời gian.

Các tín hiệu hữu ích gồm:

- Tỷ lệ lỗi theo service và method.
- Lời gọi `UNAUTHENTICATED` hoặc `PERMISSION_DENIED` bất thường.
- `RESOURCE_EXHAUSTED` và `DEADLINE_EXCEEDED` tăng đột biến.
- Stream tồn tại lâu hơn chính sách hoặc có lưu lượng bất thường.
- Method mới hoặc client mới xuất hiện ngoài inventory.
- Thay đổi chứng thư, danh tính, interceptor hoặc policy truy cập.
- Reflection hoặc admin endpoint được gọi từ nguồn không dự kiến.

## 9. Kiểm tra gRPC endpoint có phạm vi

Trước khi kiểm tra, xác nhận hostname, port, service, môi trường, quyền truy cập và giới hạn. Việc kiểm tra trên production cần được phê duyệt cụ thể, nhất là với method ghi dữ liệu hoặc streaming.

### 9.1. Kiểm tra từ schema và cấu hình

Ưu tiên đọc `.proto`, generated descriptor, service registration, interceptor, policy IAM, cấu hình TLS và proxy. Cách này giúp lập danh mục method mà không cần gửi request đến hệ thống đang chạy. Đối chiếu package/service/method trong schema với implementation và tài liệu phát hành.

### 9.2. Khám phá runtime khi được phép

Nếu server bật reflection và endpoint thuộc phạm vi, `grpcurl` có thể liệt kê service hoặc mô tả method mà không gọi method nghiệp vụ:

```bash
# Liệt kê service trên endpoint TLS đã được phê duyệt
grpcurl api.example.com:443 list

# Mô tả một service cụ thể
grpcurl api.example.com:443 describe commerce.orders.v1.OrderService
```

Các lệnh này dựa vào server reflection. Nếu reflection tắt, dùng schema hoặc descriptor do owner cung cấp. Không dùng chế độ plaintext trên production; trong môi trường lab riêng, chỉ dùng cấu hình transport phù hợp với thiết kế lab.

Nếu cần xác thực, dùng thông tin xác thực thử nghiệm được cấp theo quy trình và tránh ghi token vào lịch sử shell hoặc tài liệu. Không gọi method thay đổi dữ liệu chỉ để khám phá. Với method cần kiểm thử, dùng môi trường, tài khoản và payload thử nghiệm được phê duyệt.

### 9.3. Xác minh kiểm soát

Các hạng mục nên xác minh gồm:

1. Endpoint có yêu cầu TLS và xác minh chứng thư đúng không?
2. mTLS hoặc token được áp dụng cho đúng nhóm caller không?
3. Mỗi method có chính sách authorization và kiểm tra quyền theo đối tượng không?
4. Metadata do client cung cấp có được xác thực và giới hạn không?
5. Reflection, health, metrics và debug service có exposure phù hợp không?
6. Deadline, message size, stream duration và concurrency có giới hạn không?
7. Status, log và trace có hỗ trợ điều tra mà không làm lộ dữ liệu không?
8. Gateway và backend có nhất quán về xác thực, phân quyền và rate limit không?

Không fuzz, gây tải, gửi payload lớn hoặc thử khai thác trên endpoint thật khi chưa có phê duyệt và giới hạn cụ thể. Ghi lại thời điểm, công cụ, danh tính thử nghiệm, phạm vi method và bằng chứng đã che dữ liệu.

## 10. Ưu tiên phát hiện cần xử lý

| Phát hiện | Tác động tiềm tàng | Hướng xử lý ban đầu |
|---|---|---|
| gRPC listener public ngoài dự kiến | Mở thêm điểm vào trực tiếp đến backend | Xác minh owner, nhu cầu public, TLS và policy truy cập |
| Method nhạy cảm thiếu authorization | Caller có thể đọc hoặc thay đổi tài nguyên ngoài quyền | Bổ sung kiểm tra method và quyền theo đối tượng/tenant |
| mTLS kết thúc tại proxy nhưng upstream không được bảo vệ | Danh tính hoặc dữ liệu có thể bị lộ trên đoạn nội bộ | Bảo vệ proxy-to-backend và xác minh trust boundary |
| Reflection mở công khai không cần thiết | Tiết lộ service, method và schema | Tắt hoặc giới hạn reflection theo môi trường và danh tính |
| Health/debug/metrics endpoint lộ thông tin | Tiết lộ trạng thái hoặc chi tiết vận hành | Giảm thông tin phản hồi và giới hạn mạng/quyền |
| Streaming không có giới hạn phù hợp | Giữ tài nguyên lâu hoặc gây cạn kiệt | Đặt deadline, giới hạn stream/message/concurrency và giám sát |
| Metadata hoặc log chứa token | Rò rỉ thông tin xác thực | Che dữ liệu, thu hồi token bị lộ và sửa chính sách logging |
| Schema và runtime không đồng nhất | Method cũ hoặc mới không được quản lý | Đối chiếu descriptor, implementation và triển khai |
| Gateway có policy khác backend | Có thể tạo đường gọi bỏ qua kiểm soát dự kiến | Đồng bộ policy và kiểm tra đường truy cập trực tiếp |

Ưu tiên dựa trên khả năng tiếp cận, độ nhạy dữ liệu, quyền của method, mức độ quan trọng dịch vụ và khả năng lan rộng. Không kết luận một endpoint dễ khai thác chỉ vì reflection bật hoặc cổng listener có thể truy cập; cần bằng chứng về quyền, cấu hình và tác động thực tế.

## 11. Vòng đời và theo dõi thay đổi

gRPC endpoint thay đổi khi thêm method, cập nhật schema, triển khai service mới, đổi listener, bật reflection, thay chứng thư hoặc sửa policy service mesh. Inventory nên gắn với quy trình phát triển và phát hành.

Một vòng đời tham khảo:

1. **Đăng ký:** owner khai báo service, method dự kiến, môi trường, dữ liệu và client.
2. **Thiết kế:** định nghĩa schema, kiểu RPC, authn/authz, giới hạn và observability.
3. **Rà soát:** kiểm tra ranh giới mạng, reflection, health, proxy và phụ thuộc.
4. **Triển khai:** liên kết descriptor/version với artifact và cấu hình runtime.
5. **Vận hành:** theo dõi method, caller, status, latency, stream và thay đổi quyền.
6. **Rà soát định kỳ:** xác nhận owner, method đang dùng, client và chính sách.
7. **Ngừng sử dụng:** loại bỏ method hoặc service theo kế hoạch tương thích; thu hồi quyền, DNS, chứng thư và route liên quan.

Các thay đổi cần theo dõi gồm method mới, schema field thay đổi, listener chuyển public, client identity mới, role mới, reflection bật lại, giới hạn message thay đổi, interceptor bị bỏ qua hoặc proxy thay đổi cách kết thúc TLS.

Chỉ số theo dõi có thể gồm:

- Tỷ lệ service/method quan trọng có owner và schema version xác nhận.
- Tỷ lệ method nhạy cảm có policy authorization được rà soát.
- Số endpoint public hoặc partner chưa được phê duyệt.
- Số service bật reflection trong production và số service được giới hạn đúng chính sách.
- Tỷ lệ method streaming có deadline và giới hạn tài nguyên phù hợp.
- Số danh tính hoặc client không còn sử dụng nhưng vẫn có quyền gọi.
- Thời gian từ khi method mới xuất hiện đến khi được kiểm kê.
- Tỷ lệ service có log và metric đủ để điều tra.

Chỉ số cần có phạm vi và mẫu số rõ ràng. Nếu inventory chưa bao phủ mọi cluster hoặc region, tỷ lệ method đã rà soát không đại diện cho toàn bộ hệ thống.

## 12. Ví dụ bản ghi gRPC endpoint

Ví dụ sau mô tả một method đọc đơn hàng. Các giá trị chỉ nhằm minh họa cấu trúc inventory.

```yaml
grpc_endpoint:
  service_id: SVC-ORDERS-001
  authority: orders.internal.example:443
  package: commerce.orders.v1
  service: OrderService
  method: GetOrder
  full_method: /commerce.orders.v1.OrderService/GetOrder
  environment: production
  transport:
    protocol: HTTP/2
    tls: enabled
    mtls: workload-identity-required
  rpc:
    type: unary
    request_type: GetOrderRequest
    response_type: GetOrderResponse
  exposure:
    network: service-mesh-only
    public: false
  identity:
    caller: orders-reader-workload
    authentication: workload-certificate
    authorization: method-and-order-tenant-scope
  data:
    classification: confidential
    fields: order-status-and-customer-reference
  limits:
    deadline: policy-defined
    max_request_bytes: policy-defined
    max_response_bytes: policy-defined
  controls:
    server_interceptor: authentication-authorization-audit
    reflection: disabled-in-production
    health_check: restricted
    logging: metadata-redacted
  dependencies:
    - orders-database
    - identity-platform
  ownership:
    owner_team: commerce-platform
    technical_contact: commerce-oncall
  lifecycle:
    state: active
    last_reviewed: "2026-11-28"
  evidence:
    source: proto-descriptor-runtime-config
    validation_status: owner-confirmed
```

Khi xác minh bản ghi, cần kiểm tra listener thực tế, method có được đăng ký không, danh tính caller có đúng là workload dự kiến không và quyền có giới hạn theo order cùng tenant không. Các giá trị như `mtls: workload-identity-required` hoặc `reflection: disabled-in-production` phải có bằng chứng cấu hình và runtime tương ứng.

## 13. Checklist kiểm kê gRPC endpoint

- [ ] Đã xác định account, cluster, network zone, môi trường và endpoint thuộc phạm vi.
- [ ] Service, package, method và full method path được ghi nhận.
- [ ] Mỗi method có kiểu RPC, request/response type và schema version.
- [ ] Địa chỉ, port, HTTP/2, TLS và điểm kết thúc TLS được xác định.
- [ ] Đường truy cập qua gateway, proxy và service mesh được mô tả.
- [ ] Caller identity, mTLS/token và quyền hiệu lực được rà soát.
- [ ] Method nhạy cảm có authorization ở cấp method và đối tượng/tenant.
- [ ] Metadata được xác thực, giới hạn và che khỏi log khi chứa dữ liệu nhạy cảm.
- [ ] Reflection, health, metrics, admin và debug service được kiểm kê riêng.
- [ ] Streaming có deadline, giới hạn message, thời lượng và concurrency phù hợp.
- [ ] Status, logging, tracing và audit hỗ trợ điều tra mà không lộ payload bí mật.
- [ ] Schema được quản lý phiên bản và đối chiếu với runtime.
- [ ] Client, dependency, owner và trạng thái vòng đời được ghi nhận.
- [ ] Kiểm thử runtime có phê duyệt, giới hạn và tài khoản thử nghiệm phù hợp.
- [ ] Thay đổi method, schema, listener, quyền và proxy được theo dõi định kỳ.

## Kết luận

gRPC endpoint là điểm vào của một service và method được định nghĩa bằng Protobuf, thường truyền qua HTTP/2. Kiểm kê đầy đủ cần đi từ service đến từng method, ghi nhận kiểu streaming, schema, transport, caller, quyền, dữ liệu và các endpoint phụ trợ. Khi đối chiếu schema với runtime, bảo vệ TLS/mTLS, phân quyền theo method và đối tượng, giới hạn tài nguyên streaming, quản lý reflection và theo dõi thay đổi, tổ chức có thể hiểu rõ đường giao tiếp giữa các workload và giảm nguy cơ một endpoint gRPC bị lạm dụng để ảnh hưởng đến dữ liệu hoặc dịch vụ khác.
