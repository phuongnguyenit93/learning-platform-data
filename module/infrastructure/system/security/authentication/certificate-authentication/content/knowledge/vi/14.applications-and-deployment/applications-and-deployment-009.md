# Ngăn kết nối trực tiếp bỏ qua điểm xác thực tại gateway hoặc proxy

Gateway hoặc reverse proxy thường là điểm kiểm soát tập trung cho các kết nối đi vào dịch vụ. Thành phần này có thể xác minh chứng chỉ client, kiểm tra token, áp dụng chính sách truy cập, giới hạn tốc độ, lọc request và ghi nhật ký. Tuy nhiên, nếu hệ thống phía sau vẫn có thể được truy cập trực tiếp, một client có thể bỏ qua các kiểm soát tại gateway và gửi request thẳng đến origin hoặc backend.

**Đặt xác thực tại gateway chỉ có ý nghĩa khi mọi đường truy cập đến tài nguyên đều đi qua điểm thực thi chính sách đó, hoặc backend có cơ chế xác thực và phân quyền tương đương.** Cần bảo vệ cả đường mạng, danh tính gateway-to-origin, cách chuyển tiếp danh tính client và các endpoint phụ. Không nên giả định rằng một địa chỉ IP nội bộ, header do proxy gửi hoặc vị trí phía sau firewall tự nó chứng minh một request đáng tin.

Bài học này trình bày cách nhận diện đường bypass, thiết kế ranh giới mạng, xác thực giữa gateway và origin, chuyển tiếp danh tính an toàn, bảo vệ backend và kiểm thử các đường truy cập thay thế. Nội dung thuộc phạm vi security chung, áp dụng cho xác thực bằng chứng chỉ số và các kiến trúc triển khai khác nhau, độc lập với ngôn ngữ lập trình và nền tảng.

## 1. Vai trò của gateway, proxy và origin

Một kiến trúc phổ biến có client, gateway/proxy và một hoặc nhiều dịch vụ phía sau:

~~~text
Client
  |
  | HTTPS / mTLS
  v
Gateway hoặc reverse proxy
  - Xác minh client
  - Ánh xạ danh tính
  - Áp dụng policy
  - Giới hạn request
  - Ghi nhật ký
  |
  | Kết nối đã xác thực đến origin
  v
Origin / Backend service
  - Xử lý nghiệp vụ
  - Kiểm tra quyền trên tài nguyên
  - Truy cập dữ liệu
~~~

Các vai trò:

- **Client:** người dùng, thiết bị, ứng dụng hoặc workload khởi tạo request.
- **Gateway / reverse proxy:** điểm tiếp nhận kết nối, có thể kết thúc TLS và thực thi các kiểm soát truy cập tập trung.
- **Origin:** dịch vụ đích thực sự cung cấp nội dung hoặc chức năng.
- **Backend service:** thành phần xử lý nghiệp vụ phía sau gateway; có thể là một origin hoặc nhiều dịch vụ.
- **Policy Enforcement Point (PEP):** thành phần thực thi quyết định cho phép hoặc từ chối. Gateway có thể là PEP, nhưng backend cũng có thể cần PEP riêng.
- **Policy Decision Point (PDP):** thành phần đánh giá policy và trả quyết định nếu kiến trúc tách riêng phần này.

Tên gọi gateway, proxy, ingress, load balancer hoặc API gateway không tự xác định mức bảo vệ. Cần biết chính xác thành phần nào kết thúc TLS, thành phần nào xác minh peer, thành phần nào ánh xạ principal và thành phần nào thực thi quyền.

### Điểm kiểm soát bị bỏ qua khi origin truy cập trực tiếp

Giả sử gateway yêu cầu client certificate và chỉ cho principal đã đăng ký gọi một API. Nếu backend cũng mở cổng trực tiếp cho mạng bên ngoài hoặc cho một mạng nội bộ rộng, client có thể gửi request đến backend mà không qua gateway.

Trong trường hợp đó, backend có thể không nhận được danh tính đã xác minh, không áp dụng rate limit, không ghi audit theo chuẩn hoặc không thực thi policy mà gateway vốn đảm nhiệm. Một số backend có thể chấp nhận request chỉ vì nguồn đến nằm trong mạng riêng. Điều này tạo ra một đường truy cập vượt qua ranh giới xác thực dự kiến.

## 2. Mô hình đe dọa và các đường bypass thường gặp

Đường bypass có thể xuất hiện do cấu hình mạng, triển khai, vận hành hoặc cách ứng dụng tin cậy metadata.

| Đường bypass | Ví dụ | Rủi ro |
|---|---|---|
| Địa chỉ origin công khai | Backend có public IP hoặc DNS riêng | Client kết nối thẳng mà không qua gateway |
| Cổng thay thế | Dịch vụ nghe thêm ở cổng quản trị hoặc cổng ứng dụng cũ | Kiểm soát chỉ áp dụng ở cổng gateway chuẩn |
| IPv6 chưa được lọc | IPv4 bị giới hạn nhưng IPv6 vẫn mở | Bỏ qua firewall hoặc ACL chỉ cấu hình IPv4 |
| Load balancer phụ | Một listener hoặc endpoint cũ trỏ thẳng backend | Đường vào khác không áp dụng policy |
| Mạng nội bộ quá rộng | Máy trong cùng subnet có thể gọi backend | Một workload bị xâm phạm có thể bỏ qua gateway |
| Kết nối VPN hoặc peering | Đối tác truy cập origin qua mạng riêng | Tin cậy vị trí mạng thay cho xác thực |
| DNS hoặc hostname thay thế | Origin có hostname khác được biết đến | Client tìm được đường truy cập trực tiếp |
| Header giả mạo | Client tự gửi header nhận dạng mà gateway thường thêm | Backend tin danh tính tự khai |
| Endpoint phụ | Health, debug, metrics hoặc admin port | Lộ dữ liệu hoặc thực hiện thao tác ngoài policy |
| Giao thức khác | HTTP được bảo vệ nhưng TCP hoặc giao thức khác vẫn mở | Bỏ qua kiểm soát chỉ gắn với một listener |
| TLS passthrough ngoài dự kiến | Một đường kết nối không đi qua thành phần xác minh | Backend nhận kết nối chưa được kiểm soát |
| Cấu hình khẩn cấp | Tạm mở firewall để xử lý sự cố rồi quên đóng | Bypass tồn tại lâu dài |

Mô hình đe dọa cần xét cả client bên ngoài, workload nội bộ bị xâm phạm, tài khoản vận hành bị lạm dụng, cấu hình sai và thành phần trung gian không còn đáng tin. Không nên chỉ giả định kẻ tấn công ở ngoài Internet.

### Tình huống cần trả lời

- Nếu biết địa chỉ IP hoặc hostname của origin, client có thể kết nối trực tiếp không?
- Nếu gateway ngừng hoạt động, có đường truy cập dự phòng nào vô tình bỏ qua xác thực không?
- Một workload nội bộ có thể gọi backend bằng danh tính nào?
- Backend có chấp nhận header danh tính từ mọi nguồn không?
- Các cổng quản trị, health check và metrics có cùng ranh giới bảo vệ không?
- Có listener IPv6, UDP hoặc cổng cũ chưa được kiểm kê không?
- Kết nối giữa gateway và backend có được xác thực riêng không?

## 3. Xác định ranh giới tin cậy và luồng kết nối hợp lệ

Trước khi thay đổi mạng hoặc cấu hình TLS, hãy lập danh mục các luồng được phép. Mỗi luồng cần có nguồn, đích, giao thức, danh tính và mục đích rõ ràng.

Ví dụ:

| Nguồn | Đích | Mục đích | Cơ chế xác thực |
|---|---|---|---|
| Client bên ngoài | Gateway công khai | Gọi API | TLS server authentication, client authentication theo yêu cầu |
| Gateway | Origin API | Chuyển tiếp request | mTLS hoặc danh tính workload được xác minh |
| Origin API | Dịch vụ dữ liệu | Truy cập dữ liệu | mTLS/service identity và authorization riêng |
| Hệ thống giám sát | Endpoint metrics | Thu thập số liệu | Danh tính giám sát riêng và quyền chỉ đọc |
| Hệ thống vận hành | Endpoint quản trị | Quản trị | Mạng quản trị riêng và xác thực mạnh |
| Health checker | Health endpoint | Kiểm tra tình trạng | Quyền tối thiểu, không truy cập dữ liệu nghiệp vụ |

Luồng không có trong danh mục phải bị từ chối theo nguyên tắc mặc định từ chối. Khi có nhu cầu mới, chủ sở hữu dịch vụ phải phê duyệt nguồn, đích, mục đích và cách xác thực trước khi mở kết nối.

### Sơ đồ luồng và điểm thực thi

~~~mermaid
flowchart TD
    C[Client] -->|Kết nối đã xác thực| G[Gateway / PEP]
    G -->|Danh tính gateway được xác minh| O[Origin]
    O -->|Xác thực service identity| B[Backend service]
    C -.->|Đường trực tiếp bị chặn| O
    C -.->|Đường trực tiếp bị chặn| B
    G --> P[Policy service]
    O --> A[Authorization theo tài nguyên]
~~~

Sơ đồ cần phản ánh cả kết nối quản trị, health check, giám sát, đồng bộ và sao lưu. Nếu chỉ vẽ luồng request chính, những đường phụ có thể trở thành lối vào ngoài dự kiến.

## 4. Giới hạn khả năng truy cập origin ở tầng mạng

Biện pháp cơ bản là làm cho origin chỉ nhận kết nối từ các nguồn được phê duyệt. Nếu gateway là điểm vào duy nhất, backend không nên có đường truy cập công khai độc lập.

Các kiểm soát thường dùng:

- Đặt origin trong mạng riêng hoặc vùng mạng không có route công khai trực tiếp.
- Không gán public address cho backend nếu không cần thiết.
- Dùng firewall, network ACL, security group hoặc network policy để chỉ cho phép nguồn gateway phù hợp.
- Chặn inbound mặc định và mở đúng giao thức, cổng, nguồn cần thiết.
- Hạn chế egress từ gateway đến đúng origin và cổng được phê duyệt.
- Tách mạng quản trị, giám sát và lưu lượng nghiệp vụ.
- Kiểm tra cả IPv4 và IPv6.
- Rà soát route qua VPN, peering, private connectivity và mạng dự phòng.
- Kiểm tra cấu hình sau triển khai từ góc nhìn của các vùng mạng khác nhau.

### Mạng riêng không đồng nghĩa đã xác thực

Đưa backend vào subnet riêng làm giảm khả năng truy cập từ Internet, nhưng không chứng minh mọi workload trong subnet đều đáng tin. Một máy nội bộ có thể bị xâm phạm, một tài khoản vận hành có thể bị lạm dụng hoặc một route mới có thể mở rộng phạm vi truy cập.

Vì vậy, giới hạn mạng cần kết hợp với xác thực mật mã giữa gateway và origin. Nếu một kết nối lọt qua firewall do cấu hình sai, backend vẫn phải xác minh danh tính peer.

### Không dựa hoàn toàn vào địa chỉ IP nguồn

Địa chỉ IP có thể hữu ích để giới hạn nguồn mạng, nhưng không nên là bằng chứng duy nhất về danh tính gateway. NAT, load balancing, địa chỉ dùng chung, thay đổi hạ tầng và cấu hình định tuyến có thể làm IP không phản ánh chính xác workload.

Dùng IP allowlist như một lớp giảm bề mặt tấn công; dùng mTLS hoặc cơ chế workload identity để xác minh thành phần thực sự kết nối.

## 5. Xác thực gateway-to-origin bằng mTLS

Khi gateway kết thúc TLS từ client rồi tạo kết nối mới đến origin, origin nhìn thấy gateway là TLS peer trực tiếp. Để xác minh rằng request đến từ gateway được phép, có thể yêu cầu gateway trình client certificate riêng khi kết nối đến origin.

Luồng:

1. Gateway thiết lập TLS đến origin.
2. Origin trình server certificate để gateway xác minh.
3. Origin yêu cầu client certificate của gateway.
4. Gateway trình chứng chỉ đại diện cho workload hoặc vai trò gateway.
5. Origin xác minh chuỗi, trạng thái, SAN, EKU và bằng chứng kiểm soát khóa.
6. Origin ánh xạ chứng chỉ gateway sang principal được phép chuyển tiếp request.
7. Origin tiếp tục kiểm tra danh tính client gốc và quyền nghiệp vụ theo chính sách.

### Profile dành riêng cho gateway

Nên cấp danh tính riêng cho gateway hoặc nhóm gateway theo môi trường và phạm vi. Profile có thể giới hạn:

- Issuer hoặc trust anchor được chấp nhận.
- SAN/URI nhận diện workload gateway.
- EKU phù hợp với client authentication.
- Thời hạn và thuật toán được phép.
- Môi trường: test, staging hoặc production.
- Dịch vụ origin mà gateway được phép kết nối.

Không nên dùng một chứng chỉ quản trị tổng quát cho mọi gateway và mọi mục đích. Nếu một gateway bị xâm phạm, credential dùng chung có thể làm tăng phạm vi ảnh hưởng.

### Xác thực server origin cũng cần thiết

Gateway phải xác minh chứng chỉ server của origin, bao gồm đường dẫn tin cậy, thời hạn, mục đích và định danh mong đợi. Nếu gateway không xác minh origin, kẻ tấn công có thể chuyển hướng kết nối đến một máy chủ giả.

mTLS xác minh hai đầu kết nối gateway-origin. Nó không tự chứng minh client gốc đã được xác thực ở gateway hoặc request được phép thực hiện.

## 6. Phân biệt danh tính gateway với danh tính client gốc

Khi TLS kết thúc tại gateway, backend không trực tiếp nhận handshake TLS của client ban đầu. Backend thấy gateway là peer ở tầng TLS. Hai danh tính này phải được giữ riêng:

- **Gateway identity:** thành phần nào đang kết nối trực tiếp đến origin.
- **Original client identity:** người dùng, thiết bị hoặc workload nào đã kết nối đến gateway và được gateway xác minh.
- **Application principal:** danh tính chuẩn mà backend dùng trong policy.
- **Delegation context:** gateway có quyền chuyển tiếp danh tính hoặc hành động thay mặt client trong phạm vi nào.

Nếu backend chỉ thấy gateway certificate và coi gateway là chủ thể thực hiện mọi hành động, audit sẽ mất danh tính client gốc. Nếu backend tin một header do client tự gửi, client có thể giả mạo principal.

Cần xác minh gateway là nguồn chuyển tiếp được phép, sau đó xác minh tính toàn vẹn và phạm vi của thông tin danh tính gốc.

## 7. Chuyển tiếp danh tính client an toàn

Gateway có thể chuyển danh tính đã xác minh đến backend bằng metadata hoặc assertion. Phương thức được chọn phải chống giả mạo, giới hạn audience và có thời hạn.

### Header do gateway kiểm soát

Nếu dùng header, gateway phải:

1. Xóa mọi header nhận dạng tương ứng do client gửi.
2. Tạo lại giá trị từ danh tính đã xác minh, không sao chép mù quáng.
3. Chuyển header qua kết nối gateway-origin đã xác thực và bảo vệ.
4. Bảo đảm backend chỉ nhận lưu lượng từ gateway được phép.
5. Ngăn các proxy trung gian không tin cậy sửa hoặc thêm metadata.

Ví dụ tên header có thể là một quy ước nội bộ như X-Verified-Principal, nhưng tên header không tạo ra độ tin cậy. Backend chỉ được chấp nhận nó khi nguồn request và quy trình ghi header đã được xác thực.

### Assertion hoặc token được ký

Với hệ thống phân tán hoặc nhiều hop, gateway có thể phát hành assertion có chữ ký để backend xác minh. Assertion có thể chứa:

- Issuer: gateway hoặc dịch vụ danh tính được ủy quyền.
- Subject: principal client đã xác minh.
- Audience: backend hoặc dịch vụ đích cụ thể.
- Thời điểm phát hành và thời hạn hết hiệu lực.
- Credential context hoặc mức xác minh cần thiết.
- Phạm vi hành động hoặc tài nguyên được ủy quyền.
- Mã định danh duy nhất để hỗ trợ phát hiện replay nếu profile yêu cầu.

Backend phải xác minh chữ ký, issuer, audience, thời gian và policy. Không chấp nhận token chỉ vì nó có định dạng hợp lệ. Token có audience rộng hoặc thời hạn quá dài có thể bị tái sử dụng ở dịch vụ khác.

### Không chuyển tiếp khóa riêng hoặc bí mật xác thực

Gateway không được chuyển khóa riêng, passphrase hoặc bí mật mở khóa của client đến backend. Nếu backend cần xác minh danh tính client, hãy dùng assertion hoặc metadata đã xác minh theo cơ chế được phê duyệt. Bằng chứng kiểm soát khóa của client đã được xử lý trong handshake ở gateway; việc chuyển tiếp danh tính là một quan hệ ủy quyền riêng.

## 8. Backend vẫn cần kiểm tra authorization

Ngay cả khi backend chỉ nhận kết nối từ gateway và metadata client đã được bảo vệ, backend vẫn cần quyết định quyền trên tài nguyên.

Các câu hỏi:

- Principal có tồn tại và còn hoạt động không?
- Gateway có được phép chuyển tiếp principal này không?
- Principal có quyền gọi action cụ thể không?
- Resource thuộc tenant hoặc miền quản trị nào?
- Assertion có đúng audience và còn hiệu lực không?
- Quyền đã bị thu hồi kể từ lúc gateway xác minh chưa?
- Request có đáp ứng điều kiện nghiệp vụ và giới hạn dữ liệu không?

Gateway có thể thực thi các policy chung như xác thực, rate limit và chặn đường dẫn. Backend có ngữ cảnh nghiệp vụ để kiểm tra quyền trên bản ghi, tenant hoặc thao tác cụ thể. Hai lớp cần thống nhất trách nhiệm để không có khoảng trống hoặc giả định rằng lớp kia đã kiểm tra.

### Quyền tối thiểu giữa gateway và origin

Gateway chỉ nên được phép gọi các origin và endpoint cần thiết. Nếu gateway bị xâm phạm, một credential có quyền truy cập mọi dịch vụ nội bộ sẽ tạo ra rủi ro lớn. Có thể tách danh tính theo nhóm dịch vụ, môi trường hoặc mục đích.

Backend cũng nên giới hạn hành động mà gateway identity được phép thực hiện. Việc gateway được phép mở kết nối không có nghĩa nó có quyền đọc mọi dữ liệu hoặc gọi API quản trị.

## 9. Xử lý header và thông tin định tuyến không đáng tin

Một số header thường được dùng để chuyển tiếp thông tin:

- Host hoặc authority.
- Forwarded hoặc X-Forwarded-For.
- X-Forwarded-Proto.
- Header danh tính người dùng hoặc client.
- Header tenant, role hoặc scope.
- Header tracing và request ID.

Các header này có thể hữu ích nhưng không tự có tính xác thực. Client có thể gửi giá trị giả trước khi đến gateway. Gateway cần xác định header nào được phép nhận, header nào phải xóa và header nào được ghi đè.

### Quy tắc an toàn

- Không tin header danh tính từ kết nối bên ngoài.
- Xóa hoặc ghi đè các header nội bộ trước khi chuyển tiếp.
- Chỉ tin thông tin forwarded từ proxy nằm trong chuỗi proxy đã được xác minh.
- Giới hạn số hop và quy tắc phân tích header.
- Không dùng header tenant hoặc role tự khai để cấp quyền.
- Backend cần kiểm tra nguồn chuyển tiếp và assertion, không chỉ tên header.
- Ghi log cả gateway identity và principal gốc theo cách không gây nhầm lẫn.

Nếu có nhiều proxy, mỗi hop phải có quy tắc rõ về việc thêm, xóa hoặc ký metadata. Không nên nối chuỗi header tùy tiện rồi để backend tự đoán giá trị nào đáng tin.

## 10. Bảo vệ các endpoint phụ và listener thay thế

Gateway có thể bảo vệ API chính nhưng backend vẫn mở endpoint khác. Những endpoint này thường bị bỏ quên trong quá trình thiết kế.

| Endpoint hoặc listener | Rủi ro | Kiểm soát |
|---|---|---|
| Health check | Có thể tiết lộ phiên bản, dependency hoặc trạng thái nhạy cảm | Chỉ trả dữ liệu tối thiểu; giới hạn nguồn |
| Readiness/liveness | Có thể bị dùng để gây tải hoặc suy luận trạng thái | Tách endpoint và giới hạn truy cập |
| Metrics | Có thể lộ tên dịch vụ, tài nguyên, nhãn hoặc dữ liệu vận hành | Chỉ cho hệ thống giám sát đã xác thực |
| Debug/diagnostic | Có thể lộ cấu hình, bộ nhớ hoặc thao tác nhạy cảm | Tắt ở production hoặc bảo vệ qua mạng quản trị |
| Admin API | Có quyền cao và tác động rộng | Mạng quản trị riêng, mTLS và authorization mạnh |
| Cổng cũ | Có thể giữ cấu hình xác thực yếu | Đóng listener không còn dùng và kiểm tra lại |
| Giao thức không mã hóa | Có thể cho phép truy cập hoặc nghe lén | Tắt hoặc bảo vệ bằng kênh xác thực phù hợp |
| Endpoint upload/download | Có thể bỏ qua kiểm tra tại API chính | Áp dụng cùng ranh giới xác thực và policy |
| Callback/webhook | Có thể có đường vào riêng | Xác thực nguồn và nội dung, giới hạn endpoint |

Health check thường cần được tối giản. Nó không nên trả stack trace, biến môi trường, thông tin chứng chỉ, đường dẫn nội bộ hoặc dữ liệu của người dùng. Nếu health checker cần truy cập từ ngoài gateway, hãy tạo luồng riêng với danh tính và quyền giới hạn, thay vì mở toàn bộ origin.

## 11. CDN, load balancer và nhiều tầng proxy

Một hệ thống có thể gồm CDN, edge gateway, load balancer, reverse proxy và backend. Cần xác định từng thành phần kết thúc TLS và thành phần nào được phép chuyển tiếp.

Ví dụ:

~~~text
Client
  |
  | TLS
  v
CDN / Edge
  |
  | Kết nối được xác thực
  v
Gateway
  |
  | mTLS
  v
Origin
  |
  | mTLS hoặc workload identity
  v
Backend
~~~

Các điểm cần kiểm tra:

- Origin chỉ nhận kết nối từ CDN hoặc gateway được phê duyệt.
- Nếu CDN có thể kết nối trực tiếp origin, origin xác minh danh tính CDN theo cơ chế phù hợp.
- Gateway xác minh chứng chỉ hoặc danh tính của origin.
- Mỗi hop có trust store, profile và vòng đời credential riêng.
- Metadata client gốc được chuyển tiếp qua chuỗi proxy theo cơ chế bảo vệ.
- Không có hostname hoặc listener phụ bỏ qua edge.
- Các node và vùng triển khai đều có cùng chính sách.

Nếu TLS passthrough được dùng, gateway có thể không nhìn thấy nội dung TLS hoặc không thể thực hiện xác minh client certificate theo cách termination thông thường. Kiến trúc cần xác định rõ ai là bên xác minh cuối cùng và làm sao các lớp sau nhận được danh tính đã xác minh.

## 12. DNS và che giấu origin

Dùng hostname riêng cho origin có thể giảm khả năng bị phát hiện, nhưng DNS không phải ranh giới bảo mật. Một hostname không được công bố vẫn có thể bị tìm thấy qua cấu hình, chứng chỉ, log, lịch sử DNS, tài liệu hoặc quan sát lưu lượng.

Không nên coi “không ai biết địa chỉ origin” là kiểm soát truy cập. Cần kết hợp:

- Không có route công khai nếu không cần.
- Firewall chỉ cho phép nguồn gateway.
- mTLS gateway-to-origin.
- Xác thực và authorization tại backend.
- Quản lý DNS và endpoint thay thế.
- Kiểm tra cả IPv4, IPv6 và các vùng mạng kết nối.
- Theo dõi thay đổi DNS, route và listener.

Nếu origin có địa chỉ công khai vì yêu cầu vận hành, phải giới hạn bằng cơ chế xác thực mật mã và policy ở origin. Chỉ giới hạn theo hostname hoặc kiểm tra header Host là không đủ; client có thể kết nối trực tiếp bằng IP hoặc dùng Host header phù hợp.

## 13. Tách biệt mạng quản trị và đường truy cập nghiệp vụ

Quản trị backend thường cần quyền cao hơn request nghiệp vụ. Không nên mở cổng quản trị trên cùng đường vào công khai hoặc cho gateway nghiệp vụ quyền quản trị chỉ vì nó nằm trước origin.

Có thể tách:

- Mạng nghiệp vụ cho gateway và backend.
- Mạng quản trị cho người vận hành và công cụ quản trị.
- Mạng giám sát cho metrics và health collection.
- Mạng sao lưu hoặc phục hồi theo nhu cầu.

Mỗi mạng cần danh tính, quyền và luồng được phê duyệt. Truy cập quản trị nên yêu cầu xác thực mạnh, quyền theo vai trò, ghi nhật ký và có thể yêu cầu phê duyệt bổ sung cho thao tác nhạy cảm.

Không nên dùng endpoint debug làm lối dự phòng khi gateway lỗi. Nếu cần break-glass, quy trình phải có người phê duyệt, thời hạn, phạm vi, giám sát và bước đóng lại được xác minh.

## 14. Xử lý lỗi và chế độ dự phòng mà không mở đường bypass

Khi gateway hoặc hệ thống xác thực gặp lỗi, đội vận hành có thể bị áp lực mở backend trực tiếp để khôi phục dịch vụ. Đây là thay đổi có thể làm mất ranh giới bảo mật.

Các nguyên tắc:

- Không tự động mở origin cho mọi nguồn khi gateway không sẵn sàng.
- Dùng nhiều gateway hoặc vùng dự phòng có cùng yêu cầu xác thực.
- Có endpoint dự phòng với danh tính và policy tương đương.
- Nếu phải kích hoạt break-glass, giới hạn nguồn, người dùng, thời gian và hành động.
- Ghi nhận phê duyệt và mọi request trong thời gian ngoại lệ.
- Tự động hoặc thủ công đóng ngoại lệ theo thời hạn.
- Kiểm tra lại firewall, route và listener sau khi phục hồi.

### Fail closed và tính sẵn sàng

Fail closed giúp tránh bỏ qua xác thực khi policy hoặc gateway không sẵn sàng, nhưng có thể làm gián đoạn dịch vụ. Thiết kế có tính sẵn sàng nên cung cấp nhiều điểm kiểm soát dự phòng thay vì bỏ kiểm soát.

Nếu policy service tạm thời không truy cập được, gateway hoặc backend chỉ nên dùng quyết định cache trong giới hạn đã được đánh giá. Không được chuyển sang chấp nhận mọi kết nối trực tiếp.

## 15. Triển khai theo từng giai đoạn

Một quy trình triển khai tham khảo:

1. **Lập bản đồ luồng:** liệt kê client, gateway, origin, backend, listener, port, giao thức và đường quản trị.
2. **Xác định điểm kết thúc TLS:** ghi rõ thành phần nào xác minh server certificate và client certificate.
3. **Phân loại dữ liệu và rủi ro:** xác định tài nguyên nào cần kiểm soát nghiêm ngặt.
4. **Thiết kế luồng hợp lệ:** chỉ rõ nguồn, đích, danh tính và quyền cho từng kết nối.
5. **Thu hẹp mạng:** chuyển origin vào vùng riêng, giới hạn route và firewall.
6. **Cấp danh tính gateway:** dùng credential riêng theo môi trường hoặc phạm vi.
7. **Bật mTLS gateway-origin:** xác minh hai đầu và kiểm tra SAN/EKU/profile.
8. **Thiết kế chuyển tiếp danh tính:** xóa header không tin cậy, tạo metadata hoặc assertion an toàn.
9. **Bật authorization backend:** kiểm tra principal, action, resource và context.
10. **Đóng listener phụ:** xử lý cổng cũ, debug, admin và giao thức không cần thiết.
11. **Kiểm thử đường trực tiếp:** thử từ các vùng mạng và danh tính khác nhau để xác nhận origin từ chối.
12. **Triển khai theo nhóm:** theo dõi lỗi và mở rộng sau khi các luồng hợp lệ hoạt động.
13. **Đối soát sau triển khai:** kiểm tra firewall, route, DNS, listener, certificate và policy.
14. **Rà soát định kỳ:** kiểm tra thay đổi hạ tầng và các ngoại lệ đã hết hạn.

Trong quá trình chuyển đổi, có thể dùng chế độ quan sát để phát hiện nguồn truy cập hiện hữu trước khi chặn. Tuy nhiên, chế độ quan sát không được nhầm với trạng thái bảo vệ đã hoàn chỉnh. Mỗi luồng ngoài danh mục cần có chủ sở hữu và quyết định xử lý.

## 16. Giám sát và bằng chứng kiểm toán

Cần theo dõi cả kết nối bị chặn lẫn kết nối được phép.

Các sự kiện hữu ích:

- Client kết nối đến gateway và kết quả xác thực.
- Gateway identity khi kết nối đến origin.
- Server certificate và định danh origin đã được xác minh.
- Principal client gốc được chuyển tiếp.
- Kết quả kiểm tra assertion hoặc metadata.
- Request bị từ chối do đi trực tiếp hoặc thiếu gateway identity.
- Kết nối đến listener phụ hoặc cổng không được phê duyệt.
- Thay đổi firewall, route, DNS và security policy.
- Break-glass được kích hoạt và kết thúc.
- Certificate rotation, expiry và revocation.

Log cần phân biệt:
- Peer TLS trực tiếp là gateway hay client.
- Client gốc đã được gateway xác minh là ai.
- Backend đã ánh xạ principal nào.
- Request nào được cho phép hoặc từ chối.
- Điểm thực thi nào đưa ra quyết định.

Không ghi khóa riêng, passphrase, token bí mật hoặc toàn bộ dữ liệu nhạy cảm của request. Dùng mã tham chiếu, fingerprint công khai và correlation ID phù hợp để điều tra.

### Chỉ số cần theo dõi

- Số kết nối trực tiếp đến origin bị từ chối.
- Số request đến từ nguồn không nằm trong luồng cho phép.
- Tỷ lệ handshake mTLS gateway-origin thành công/thất bại.
- Số node origin có cấu hình firewall hoặc trust bundle sai phiên bản.
- Số endpoint phụ còn mở ngoài danh mục.
- Thời gian phát hiện và đóng một đường bypass.
- Số ngoại lệ break-glass đang hoạt động và thời gian còn lại.

## 17. Ví dụ: bảo vệ API sau reverse proxy

Một tổ chức cung cấp API cho đối tác. Reverse proxy xác minh client certificate, ánh xạ SAN thành principal và áp dụng rate limit. API backend nằm trong cùng môi trường triển khai nhưng ban đầu vẫn có một listener công khai.

### Trước khi sửa

~~~text
Đối tác
  | HTTPS + client certificate
  v
Reverse proxy ----> API backend
                         ^
                         |
              Đường truy cập trực tiếp
              từ Internet hoặc mạng khác
~~~

Kẻ tấn công biết địa chỉ backend có thể gọi listener trực tiếp. Backend không yêu cầu mTLS và tin header principal nếu header có mặt. Request trực tiếp có thể bỏ qua xác minh client, rate limit và audit của proxy.

### Sau khi sửa

~~~text
Đối tác
  |
  | mTLS
  v
Reverse proxy
  - Xác minh client certificate
  - Ánh xạ principal
  - Áp dụng policy và rate limit
  |
  | mTLS bằng gateway identity
  v
API backend
  - Chỉ nhận kết nối từ gateway được phép
  - Xác minh gateway certificate
  - Xác minh assertion principal
  - Kiểm tra quyền theo resource
~~~

Các thay đổi chính:

1. Backend không còn nhận kết nối trực tiếp từ mạng công khai.
2. Firewall chỉ cho phép gateway đã xác định kết nối đến listener nghiệp vụ.
3. Gateway dùng client certificate riêng để xác thực với backend.
4. Backend xác minh gateway và chỉ chấp nhận assertion được phát hành bởi nguồn đã phê duyệt.
5. Backend tự kiểm tra authorization theo action, resource và tenant.
6. Các listener debug và quản trị được tách khỏi đường nghiệp vụ.
7. Kiểm thử từ Internet, mạng nội bộ và một workload không phải gateway đều xác nhận đường trực tiếp bị từ chối.

Nếu reverse proxy bị xâm phạm, mTLS gateway-origin vẫn nhận diện gateway nhưng không tự ngăn gateway lạm dụng quyền. Vì vậy, cần giới hạn quyền của gateway theo endpoint và principal, giám sát hành vi, có khả năng thu hồi gateway credential và kiểm soát backend theo từng request.

## 18. Ma trận kiểm thử chống bypass

Kiểm thử cần xác nhận cả luồng hợp lệ lẫn mọi đường truy cập trực tiếp không được phép.

| Tình huống | Thiết lập | Kết quả mong đợi |
|---|---|---|
| Client qua gateway hợp lệ | Client xác thực đúng; gateway-origin mTLS hợp lệ | Request được xử lý theo policy |
| Client gọi origin bằng public IP | Thử kết nối trực tiếp từ mạng ngoài | Không có route hoặc bị firewall từ chối |
| Client gọi origin bằng hostname phụ | Dùng DNS hoặc hostname cũ | Bị chặn như truy cập trực tiếp |
| Truy cập qua IPv6 | Thử địa chỉ IPv6 của origin | Bị chặn theo chính sách tương đương IPv4 |
| Workload nội bộ không phải gateway | Cùng vùng mạng nhưng không có gateway identity | Origin từ chối handshake hoặc kết nối |
| Gateway thiếu client certificate | Kết nối đến origin không có credential | Origin từ chối nếu mTLS bắt buộc |
| Gateway certificate sai SAN/EKU | Trình chứng chỉ không đúng profile | Origin từ chối |
| Gateway certificate hết hạn hoặc thu hồi | Credential không còn hợp lệ | Origin từ chối |
| Client giả header principal | Gửi header danh tính tự khai qua gateway | Gateway xóa/ghi đè; backend không tin giá trị giả |
| Gọi backend trực tiếp kèm header hợp lệ | Bỏ qua gateway nhưng tự đặt header | Backend từ chối vì nguồn và assertion không hợp lệ |
| Assertion sai audience | Token dành cho dịch vụ khác | Backend từ chối |
| Assertion hết hạn hoặc chữ ký sai | Metadata không hợp lệ | Backend từ chối |
| Cổng debug hoặc admin | Thử truy cập từ mạng nghiệp vụ | Bị chặn hoặc yêu cầu cơ chế quản trị riêng |
| Health endpoint | Gọi từ nguồn không được phép | Chỉ lộ dữ liệu tối thiểu hoặc bị từ chối |
| Listener cũ | Truy cập cổng trước đây | Không còn listener hoặc bị chặn |
| Gateway dự phòng | Chuyển sang node dự phòng | Vẫn xác thực và áp dụng policy tương đương |
| Gateway không sẵn sàng | Thử đường dự phòng | Không tự mở origin cho mọi nguồn |
| Break-glass | Kích hoạt ngoại lệ đã phê duyệt | Giới hạn nguồn, hành động, thời hạn và có audit |
| TLS passthrough | Kết nối đi qua proxy nhưng proxy không kết thúc TLS | Endpoint xác minh cuối cùng đúng theo thiết kế |
| Proxy nhiều hop | Metadata đi qua nhiều proxy | Backend chỉ tin hop và assertion đã xác minh |
| Backend gọi dịch vụ khác | Origin tạo kết nối nội bộ tiếp theo | Dùng service identity và authorization riêng |

Kiểm thử nên chạy từ nhiều vị trí: mạng bên ngoài, mạng nội bộ, mạng đối tác, mạng quản trị và một workload không có quyền. Một lần thử từ Internet bị chặn chưa chứng minh origin không thể bị truy cập từ subnet hoặc route khác.

## 19. Những sai lầm triển khai thường gặp

| Sai lầm | Hậu quả | Cách kiểm soát |
|---|---|---|
| Chỉ bảo vệ gateway, để origin công khai | Có thể bỏ qua toàn bộ kiểm soát tại gateway | Đóng đường công khai và giới hạn mạng |
| Chỉ dùng allowlist IP | IP không chứng minh danh tính workload | Kết hợp mTLS hoặc workload identity |
| Cho rằng subnet riêng là đủ | Workload nội bộ bị xâm phạm vẫn có thể truy cập | Xác thực mật mã từng hop |
| Backend tin mọi header principal | Client có thể tự giả danh | Strip header đầu vào và xác minh assertion |
| Gateway dùng credential quản trị dùng chung | Một gateway bị xâm phạm ảnh hưởng rộng | Credential riêng theo dịch vụ và môi trường |
| Gateway-origin chỉ mã hóa mà không xác thực gateway | Backend có thể nhận kết nối từ peer không mong muốn | Dùng mTLS hoặc cơ chế xác thực peer tương đương |
| Không xác minh server origin ở gateway | Có thể gửi dữ liệu đến endpoint giả | Xác minh server certificate và định danh |
| Bỏ quên IPv6 hoặc cổng phụ | Bypass qua listener chưa được lọc | Kiểm kê mọi interface và giao thức |
| Để health/debug/admin mở rộng | Lộ thông tin hoặc thao tác nhạy cảm | Tách mạng, xác thực và quyền tối thiểu |
| Coi DNS bí mật là bảo mật | Origin vẫn có thể bị tìm thấy | Kiểm soát route, firewall và danh tính |
| Mở backend khi gateway lỗi | Tạo đường bypass kéo dài | Dự phòng gateway có kiểm soát |
| Chỉ kiểm thử đường hợp lệ | Không phát hiện bypass | Có kiểm thử âm tính từ nhiều vùng mạng |
| Không rà soát sau thay đổi hạ tầng | Route hoặc listener mới mở lại đường cũ | Đối soát định kỳ và kiểm tra cấu hình |

## 20. Checklist thiết kế và vận hành

Trước khi đưa kiến trúc gateway/proxy vào vận hành, hãy xác nhận:

1. Đã xác định mọi gateway, proxy, load balancer, origin và backend.
2. Đã lập danh mục mọi listener, port, giao thức, IPv4 và IPv6.
3. Origin không có đường truy cập trực tiếp ngoài phạm vi được phê duyệt.
4. Firewall và route chỉ cho phép các luồng cần thiết.
5. Mạng riêng được kết hợp với xác thực mật mã, không được coi là bằng chứng danh tính.
6. Gateway xác minh server identity của origin.
7. Origin xác minh gateway identity bằng mTLS hoặc cơ chế tương đương.
8. Gateway certificate có profile, SAN, EKU và vòng đời riêng.
9. Header do client gửi không được dùng làm danh tính tin cậy.
10. Metadata hoặc assertion chuyển tiếp có nguồn, chữ ký, audience và thời hạn phù hợp.
11. Backend kiểm tra authorization theo principal, action, resource và context.
12. Quyền gateway-to-origin được giới hạn theo dịch vụ và endpoint.
13. Health, metrics, debug và admin được tách và bảo vệ riêng.
14. CDN, proxy nhiều hop và TLS passthrough có ranh giới xác minh rõ.
15. Đường dự phòng và break-glass không bỏ qua xác thực.
16. Có giám sát kết nối trực tiếp, listener mới và thay đổi route/firewall.
17. Kiểm thử bypass từ nhiều vùng mạng và nhiều loại danh tính.
18. Có quy trình thu hồi gateway credential, đóng kết nối và khôi phục sau sự cố.
19. Có chủ sở hữu và thời hạn cho mọi ngoại lệ mạng.
20. Định kỳ đối soát cấu hình thực tế với luồng đã phê duyệt.

## Kết luận

Gateway hoặc proxy chỉ là điểm xác thực đáng tin cậy khi origin không thể bị gọi qua một đường thay thế không được kiểm soát. Cần thu hẹp khả năng truy cập mạng, xác thực gateway với origin, xác minh origin ở phía gateway và bảo vệ danh tính client được chuyển tiếp. Backend vẫn phải áp dụng authorization theo principal, hành động và tài nguyên, bởi danh tính gateway không thay thế danh tính client gốc.

Một kiến trúc vững chắc kết hợp giới hạn mạng, mTLS giữa các hop, assertion hoặc metadata được xác thực, quyền tối thiểu và kiểm thử âm tính từ nhiều vùng. Việc bảo vệ cả endpoint phụ, IPv6, cổng quản trị, proxy dự phòng và quy trình break-glass giúp ngăn đường truy cập trực tiếp làm mất hiệu lực các kiểm soát tại gateway.
