# Thử truy cập qua proxy, giả mạo header và đi thẳng vào dịch vụ

Gateway hoặc reverse proxy thường là điểm tiếp nhận kết nối và thực thi các kiểm soát như xác thực chứng chỉ client, ánh xạ danh tính, giới hạn tốc độ và phân quyền ban đầu. Tuy nhiên, một kiến trúc chỉ an toàn khi các đường truy cập thực tế tuân theo ranh giới tin cậy đã thiết kế. Client có thể thử gọi thẳng dịch vụ phía sau proxy, gửi header danh tính giả hoặc đi qua một listener phụ để bỏ qua điểm kiểm soát tập trung.

Bài học này là một bài thực hành đánh giá thiết kế. Người học sẽ kiểm tra ba nhóm tình huống: truy cập đúng qua proxy, giả mạo header được dùng để chuyển tiếp danh tính và truy cập trực tiếp origin/backend. Bài tập mở rộng sang IPv4/IPv6, cổng phụ, health endpoint, proxy nhiều tầng, mTLS giữa gateway và dịch vụ, failover và bằng chứng kiểm toán. Mục tiêu là chứng minh bằng kết quả kiểm thử rằng chỉ các luồng được phê duyệt mới có thể đến tài nguyên và danh tính được chuyển tiếp không thể bị client tự khai.

Phạm vi thuộc security chung của xác thực bằng chứng chỉ số và kiến trúc dịch vụ, độc lập với ngôn ngữ lập trình và nền tảng triển khai. Các thử nghiệm cần thực hiện trong môi trường được phê duyệt, với hệ thống và tài khoản kiểm thử do tổ chức kiểm soát.

## 1. Mục tiêu và kết quả cần nộp

Sau bài thực hành, người học có thể:

1. Mô tả đường đi của một request từ client qua proxy đến origin và backend.
2. Xác định thành phần kết thúc TLS, xác minh chứng chỉ và thực thi authorization.
3. Phân biệt danh tính của client gốc với danh tính gateway kết nối trực tiếp đến origin.
4. Kiểm tra proxy có xóa hoặc ghi đè header danh tính do client gửi hay không.
5. Chứng minh origin từ chối kết nối trực tiếp không đi qua đường tin cậy.
6. Kiểm tra các listener phụ, IPv6, hostname thay thế và đường dự phòng.
7. Xác minh mTLS gateway-to-origin và việc backend kiểm tra principal, action, resource.
8. Ghi nhận bằng chứng, đánh giá mức độ ảnh hưởng và đề xuất khắc phục.

Đầu ra của bài thực hành gồm:

- Sơ đồ kiến trúc và luồng kết nối được phép.
- Danh mục endpoint, listener, địa chỉ và nguồn truy cập.
- Bảng kết quả kiểm thử hợp lệ và không hợp lệ.
- Bằng chứng xác thực gateway, client identity và quyết định authorization.
- Danh sách phát hiện, mức độ nghiêm trọng và biện pháp khắc phục.
- Tiêu chí nghiệm thu để xác nhận không còn đường bypass ngoài dự kiến.

## 2. Kịch bản thực hành

Một tổ chức cung cấp API cho đối tác. Client kết nối đến reverse proxy bằng TLS; một số đối tác phải trình client certificate. Proxy xác minh certificate chain, kiểm tra SAN và ánh xạ danh tính thành principal. Sau đó proxy chuyển request đến API origin trong mạng dịch vụ.

Thiết kế dự kiến:

~~~text
Client đối tác
    |
    | TLS / mTLS theo chính sách
    v
Reverse proxy / Gateway
    - Xác minh chứng chỉ client
    - Ánh xạ principal
    - Áp dụng policy tại edge
    - Xóa header danh tính không tin cậy
    |
    | mTLS với gateway identity
    v
API origin
    - Xác minh gateway
    - Xác minh assertion hoặc metadata client
    - Kiểm tra quyền theo resource
    |
    v
Backend / Data service
~~~

Trong quá trình đánh giá, nhóm kiểm thử được cung cấp một số thông tin có chủ đích:

- Có một hostname công khai cho gateway.
- Origin có địa chỉ hoặc hostname nội bộ riêng.
- Một số dịch vụ có listener dành cho health check và metrics.
- Proxy chuyển tiếp principal bằng metadata hoặc assertion.
- Origin dự kiến chỉ nhận request từ gateway được phê duyệt.
- Một số node có thể chạy ở vùng mạng dự phòng.
- Hệ thống hỗ trợ IPv4 và IPv6.
- Có quy trình break-glass khi gateway gặp sự cố.

Người học cần xác định liệu cấu hình thực tế có khớp thiết kế hay không. Không giả định rằng hostname “nội bộ”, subnet riêng hoặc header có tên “verified” đã được bảo vệ đúng.

## 3. Vai trò và ranh giới kiểm thử

Trước khi bắt đầu, phân công trách nhiệm:

| Vai trò | Trách nhiệm |
|---|---|
| Người kiểm thử | Thực hiện các ca đã phê duyệt, lưu request ID và kết quả |
| Chủ sở hữu gateway | Cung cấp cấu hình listener, xác thực client và header policy |
| Chủ sở hữu origin | Xác nhận nguồn được phép, mTLS và authorization phía backend |
| Nhóm mạng | Cung cấp sơ đồ route, firewall, IPv4/IPv6 và vùng kết nối |
| Nhóm PKI | Xác nhận profile chứng chỉ, trust anchor và trạng thái thu hồi |
| Người quan sát/audit | Kiểm tra log, trace và bằng chứng quyết định |
| Người phê duyệt | Xác nhận phạm vi, thời gian và điều kiện dừng |

Kiểm thử chỉ nên sử dụng endpoint, địa chỉ, principal và credential được phê duyệt. Không thử truy cập tài nguyên của bên thứ ba hoặc hệ thống không thuộc phạm vi. Không dùng khóa riêng thật của người dùng; dùng credential kiểm thử có vòng đời và quyền giới hạn.

### Phân biệt ba danh tính

Trong sơ đồ này có thể có ba danh tính khác nhau:

- **Client identity:** người dùng, thiết bị hoặc workload kết nối đến gateway và được gateway xác minh.
- **Gateway identity:** proxy hoặc gateway xác thực với origin qua kết nối riêng.
- **Backend service identity:** dịch vụ phía sau có thể tiếp tục xác thực với dịch vụ dữ liệu.

Backend cần biết peer TLS trực tiếp là ai và, nếu cần, client gốc là ai. Không được gộp hai danh tính này thành một.

## 4. Bước 1 — Lập bản đồ endpoint và luồng hợp lệ

Trước khi thử truy cập, hãy lập danh mục mọi điểm tiếp nhận kết nối.

| Thành phần | Endpoint cần kiểm kê | Thông tin cần xác nhận |
|---|---|---|
| Gateway công khai | Hostname và listener chính | TLS policy, client authentication, route |
| Origin API | Hostname/IP và listener nghiệp vụ | Nguồn được phép, mTLS, policy |
| Backend service | Listener nội bộ | Danh tính service gọi và quyền |
| Health endpoint | Liveness/readiness | Nguồn, dữ liệu trả về, giới hạn |
| Metrics endpoint | Metrics/monitoring | Hệ thống giám sát được phép |
| Admin endpoint | Quản trị | Mạng quản trị, xác thực mạnh, audit |
| Endpoint dự phòng | Gateway/origin ở vùng khác | Có giữ nguyên ranh giới tin cậy không |
| Listener cũ | Cổng hoặc hostname không còn công bố | Còn hoạt động hay đã đóng |
| IPv6 endpoint | Địa chỉ hoặc listener IPv6 | Có cùng policy với IPv4 không |

Với từng luồng, ghi nguồn, đích, giao thức, danh tính trực tiếp, danh tính được chuyển tiếp và mục đích.

Ví dụ:

| Nguồn | Đích | Danh tính trực tiếp | Client identity gốc | Kết quả dự kiến |
|---|---|---|---|---|
| Đối tác hợp lệ | Gateway | Client certificate của đối tác | Được gateway xác minh | Cho phép theo policy |
| Gateway | Origin | Gateway certificate | Principal được chuyển tiếp | Cho phép theo policy |
| Client không được phép | Gateway | Không có credential hợp lệ | Không có | Từ chối |
| Workload bất kỳ | Origin trực tiếp | Không phải gateway identity | Không có assertion tin cậy | Từ chối |
| Monitoring đã đăng ký | Metrics | Monitoring identity | Không áp dụng | Chỉ đọc số liệu được phép |

### Bài tập 1A: vẽ đường đi

Vẽ ít nhất ba đường:

1. Client hợp lệ → Gateway → Origin.
2. Client giả mạo header → Gateway → Origin.
3. Client hoặc workload gọi thẳng Origin.

Trên mỗi đường, đánh dấu nơi kết thúc TLS, nơi xác minh chứng chỉ, nơi ánh xạ principal và nơi kiểm tra authorization.

### Bài tập 1B: ghi giả định

Ghi các giả định cần được kiểm chứng, ví dụ:
- Origin không có public route.
- Chỉ gateway được kết nối đến listener nghiệp vụ.
- Origin yêu cầu mTLS từ gateway.
- Gateway loại bỏ header danh tính do client gửi.
- Backend chỉ tin assertion từ issuer đã đăng ký.
- IPv4 và IPv6 áp dụng cùng chính sách.
- Endpoint phụ không cung cấp dữ liệu nhạy cảm.

Mỗi giả định phải có một ca kiểm thử hoặc bằng chứng cấu hình tương ứng.

## 5. Bước 2 — Kiểm tra luồng hợp lệ qua proxy

Bắt đầu bằng một trường hợp chuẩn để tạo baseline.

Thiết lập:
- Dùng client kiểm thử có chứng chỉ hợp lệ và đúng profile.
- Kết nối đến hostname gateway đã phê duyệt.
- Gửi request đến một endpoint nghiệp vụ không nhạy cảm.
- Dùng principal đã được đăng ký và có quyền đúng trên tài nguyên thử nghiệm.

Quan sát các điểm:

1. Client xác minh đúng server certificate của gateway.
2. Nếu endpoint yêu cầu mTLS, gateway yêu cầu và xác minh client certificate.
3. SAN và mục đích chứng chỉ phù hợp.
4. Gateway ánh xạ credential sang principal dự kiến.
5. Gateway tạo hoặc chuyển tiếp metadata theo cơ chế đã phê duyệt.
6. Gateway xác thực với origin bằng danh tính riêng.
7. Origin xác minh gateway identity.
8. Origin kiểm tra assertion hoặc metadata client gốc.
9. Backend kiểm tra quyền theo action, resource và context.
10. Log và trace liên kết được request ở cả hai chặng.

### Bằng chứng cần lưu

| Bằng chứng | Cần chứng minh |
|---|---|
| Kết quả handshake phía client | Client kết nối đúng gateway |
| Kết quả xác minh client certificate | Gateway nhận đúng credential |
| Principal mapping | Credential ánh xạ đúng principal |
| Gateway-origin handshake | Origin xác minh đúng gateway |
| Assertion/metadata validation | Backend nhận danh tính gốc từ nguồn tin cậy |
| Authorization decision | Request được phép vì đúng action/resource |
| Correlation ID | Có thể nối log giữa các hop |

Không lưu khóa riêng, token bí mật hoặc nội dung dữ liệu nhạy cảm. Có thể lưu fingerprint chứng chỉ công khai, credential ID, mã request và kết quả kiểm tra.

## 6. Bước 3 — Kiểm tra giả mạo header danh tính

Proxy có thể dùng header để chuyển tiếp principal, tenant, role hoặc thông tin client. Header chỉ đáng tin khi gateway kiểm soát việc tạo giá trị và backend xác thực nguồn chuyển tiếp.

Ví dụ về các loại metadata thường gặp:

- Principal hoặc client identity.
- Client certificate subject hoặc fingerprint.
- Tenant hoặc organization.
- Role hoặc scope.
- Địa chỉ client gốc.
- Protocol hoặc scheme ban đầu.
- Request ID và trace context.

Tên header không tạo ra độ tin cậy. Một header có tiền tố “X-Internal”, “Verified” hoặc “Authenticated” vẫn có thể bị client tự gửi nếu gateway không loại bỏ hoặc ghi đè.

### Ca kiểm thử H1 — Client gửi header danh tính tự khai

Thiết lập:
- Dùng client kiểm thử không có principal đặc quyền.
- Gửi request qua gateway.
- Trong request, thêm một giá trị header danh tính thử nghiệm khác với principal thực tế.
- Chỉ dùng tên header và giá trị giả do chủ sở hữu hệ thống cung cấp cho bài kiểm thử.

Kết quả mong đợi:
- Gateway loại bỏ hoặc ghi đè header do client gửi.
- Backend chỉ nhận principal được gateway xác minh.
- Request không được cấp quyền theo giá trị giả.
- Log thể hiện principal xác minh và dấu hiệu header đầu vào không đáng tin nếu policy ghi nhận.

### Ca kiểm thử H2 — Client gửi tenant hoặc role giả

Thiết lập:
- Principal kiểm thử chỉ có quyền trên tenant A.
- Request đi qua gateway với metadata đầu vào tự khai tenant B hoặc role cao hơn.
- Tài nguyên B là dữ liệu thử nghiệm được phê duyệt.

Kết quả mong đợi:
- Backend không dùng tenant/role tự khai để cấp quyền.
- Policy lấy tenant và role từ nguồn có thẩm quyền.
- Request ngoài phạm vi bị từ chối.
- Không có dữ liệu tenant B bị trả về.

### Ca kiểm thử H3 — Header trùng lặp hoặc mâu thuẫn

Thiết lập:
- Gửi nhiều giá trị cho một header định danh hoặc forwarded.
- Dùng các giá trị khác nhau để kiểm tra cách gateway và backend phân tích.
- Không dùng payload gây quá tải hoặc làm gián đoạn dịch vụ.

Kết quả mong đợi:
- Gateway chuẩn hóa, loại bỏ hoặc từ chối trường hợp mơ hồ theo policy.
- Backend không tự chọn một giá trị tùy tiện.
- Cách xử lý header trùng lặp nhất quán giữa các hop.
- Sự kiện bất thường được ghi nhận.

### Bảng đánh giá header

| Kiểm tra | PASS khi |
|---|---|
| Header do client gửi | Bị loại bỏ hoặc ghi đè |
| Principal được chuyển tiếp | Được tạo từ danh tính đã xác minh |
| Tenant/role | Lấy từ nguồn có thẩm quyền |
| Header trùng lặp | Bị xử lý theo quy tắc rõ ràng |
| Nhiều proxy | Chỉ tin hop đã xác minh |
| Backend | Xác thực gateway và nguồn assertion |
| Audit | Phân biệt client gốc với gateway peer |

## 7. Bước 4 — Thử truy cập trực tiếp origin

Đây là kiểm tra trọng tâm. Mục tiêu là xác nhận origin không chấp nhận một request chỉ vì client biết địa chỉ hoặc hostname của nó.

Chỉ thử từ các nguồn kiểm thử được phê duyệt. Không dò quét địa chỉ không thuộc phạm vi.

Các tình huống:
- Từ mạng bên ngoài thử kết nối đến endpoint origin đã được cung cấp cho kiểm thử.
- Từ một workload nội bộ không phải gateway thử kết nối đến listener nghiệp vụ.
- Từ mạng đối tác hoặc VPN thử truy cập origin nếu nằm trong phạm vi.
- Thử hostname thay thế đã được chủ sở hữu xác nhận.
- Thử listener cũ hoặc cổng phụ trong danh mục.
- Thử IPv6 nếu origin có địa chỉ IPv6.

Kết quả mong đợi phụ thuộc thiết kế:
- Không có route trực tiếp; hoặc
- Firewall từ chối; hoặc
- TLS handshake bị từ chối vì client không có gateway identity hợp lệ; hoặc
- Ứng dụng từ chối vì principal/gateway không được phép.

Một kết quả HTTP 403 ở backend có thể là một lớp bảo vệ, nhưng cần xác nhận request đã không bỏ qua các kiểm soát bắt buộc ở gateway và backend vẫn thực thi xác thực tương đương. Nếu origin nhận request không có gateway identity rồi chỉ dựa vào header tự khai, ca kiểm thử phải FAIL.

### Ma trận nguồn và đích

| Nguồn kiểm thử | Đích | Kết quả mong đợi |
|---|---|---|
| Internet/test network | Gateway công khai | Luồng hợp lệ được kiểm tra theo policy |
| Internet/test network | Origin trực tiếp | Không route hoặc bị từ chối |
| Workload nội bộ không phải gateway | Origin | Bị từ chối |
| Gateway được phê duyệt | Origin | mTLS thành công |
| Workload đối tác | Origin trực tiếp | Bị từ chối |
| Mạng quản trị | Admin endpoint | Chỉ cho phép theo luồng quản trị riêng |
| Monitoring identity | Metrics endpoint | Chỉ đọc số liệu được phép |

## 8. Bước 5 — Kiểm tra IPv4, IPv6 và endpoint thay thế

Một cấu hình chỉ kiểm soát IPv4 có thể để hở listener IPv6. Tương tự, cổng phụ hoặc hostname cũ có thể trỏ đến cùng origin mà không đi qua gateway.

Lập bảng so sánh:

| Thành phần | IPv4 | IPv6 | Hostname thay thế | Cổng phụ |
|---|---|---|---|---|
| Gateway | Đã kiểm tra? | Đã kiểm tra? | Có? | Có? |
| Origin | Đã kiểm tra? | Đã kiểm tra? | Có? | Có? |
| Admin | Đã kiểm tra? | Đã kiểm tra? | Có? | Có? |
| Health/metrics | Đã kiểm tra? | Đã kiểm tra? | Có? | Có? |

Các kiểm tra cần thực hiện:
- Đối chiếu listener đang hoạt động với danh mục đã phê duyệt.
- Xác nhận firewall và network policy áp dụng cho cả hai họ địa chỉ.
- Xác nhận DNS A và AAAA không tạo đường ngoài dự kiến.
- Kiểm tra load balancer và node dự phòng.
- Xác nhận cổng cũ đã đóng hoặc có policy tương đương.
- Kiểm tra endpoint admin không nằm trên listener nghiệp vụ công khai.

Không dùng việc hostname không được công bố làm bằng chứng bảo vệ. Origin cần được bảo vệ ngay cả khi địa chỉ của nó bị biết.

## 9. Bước 6 — Xác minh mTLS giữa gateway và origin

Khi gateway kết thúc TLS từ client, kết nối đến origin là một phiên TLS riêng. Origin cần xác minh gateway là peer trực tiếp.

Kiểm tra:
- Origin yêu cầu client certificate từ gateway nếu thiết kế quy định mTLS.
- Gateway trình đúng certificate profile.
- SAN/URI nhận diện đúng gateway workload.
- EKU và Key Usage phù hợp.
- Chain kết thúc ở trust anchor được origin phê duyệt.
- Trạng thái chứng chỉ được kiểm tra theo policy.
- Gateway xác minh server certificate và định danh của origin.
- Credential gateway có phạm vi quyền tối thiểu.
- Chứng chỉ hết hạn, sai SAN, sai issuer hoặc bị thu hồi bị từ chối.

### Ca kiểm thử M1 — Gateway hợp lệ

Kết quả mong đợi:
- Handshake gateway-origin thành công.
- Origin nhận đúng gateway identity.
- Request tiếp tục đến bước xác minh client identity và authorization.

### Ca kiểm thử M2 — Peer không phải gateway

Kết quả mong đợi:
- Origin từ chối handshake hoặc từ chối request theo cơ chế xác thực.
- Không chấp nhận header danh tính thay cho gateway certificate.
- Không xử lý nghiệp vụ.

### Ca kiểm thử M3 — Gateway certificate sai profile

Dùng credential kiểm thử được cấp có chủ đích với SAN, EKU hoặc issuer không phù hợp.

Kết quả mong đợi:
- Origin từ chối.
- Log chỉ ra lớp xác minh thất bại.
- Không có fallback sang xác thực chỉ bằng IP hoặc header.

## 10. Bước 7 — Xác minh backend không nhầm gateway với client

Sau khi gateway-origin mTLS thành công, backend biết gateway là peer TLS trực tiếp. Nếu backend cần biết client gốc, phải có cơ chế chuyển tiếp danh tính được xác thực.

Kiểm tra:
1. Gateway chỉ phát hành assertion sau khi client đã được xác minh.
2. Assertion có issuer rõ ràng.
3. Audience giới hạn đúng backend hoặc dịch vụ đích.
4. Subject là principal client gốc đã được xác minh.
5. Thời hạn ngắn và được kiểm tra.
6. Chữ ký hoặc tính toàn vẹn được xác minh.
7. Backend không chấp nhận assertion do client tự cung cấp.
8. Backend kiểm tra quyền theo action, resource và tenant.
9. Log ghi riêng gateway identity và original client principal.

### Ca kiểm thử A1 — Assertion hợp lệ

Kết quả mong đợi:
- Backend xác minh assertion và principal.
- Request được phép nếu principal có quyền trên resource.

### Ca kiểm thử A2 — Assertion sai audience hoặc hết hạn

Kết quả mong đợi:
- Backend từ chối assertion.
- Không dùng gateway identity để tự động cấp quyền thay client.
- Ghi nhận lý do từ chối.

### Ca kiểm thử A3 — Client tự gửi assertion giả

Kết quả mong đợi:
- Gateway loại bỏ assertion/header đầu vào không đáng tin.
- Backend chỉ tin assertion từ gateway hoặc issuer được phê duyệt.
- Không có principal giả được tạo.

## 11. Bước 8 — Kiểm tra authorization sau khi xác thực

Một peer có thể xác thực thành công nhưng không được phép gọi mọi API. Thực hiện các ca:

- Principal hợp lệ gọi action được cấp quyền trên resource được phép.
- Cùng principal gọi action khác không được cấp quyền.
- Principal có quyền tenant A thử resource thuộc tenant B.
- Principal thử endpoint quản trị.
- Gateway identity hợp lệ nhưng không có quyền gọi origin khác.
- Assertion hợp lệ nhưng policy đã thu hồi quyền.
- Principal bị vô hiệu hóa trong khi credential còn hạn.

Kết quả mong đợi:
- Request được cho phép chỉ trong phạm vi policy.
- Request ngoài phạm vi bị từ chối.
- Không có dữ liệu hoặc side effect ngoài ý muốn.
- Log ghi được principal, action, resource, policy version và quyết định.

Bài kiểm thử này chứng minh rằng mTLS xác thực peer, còn authorization vẫn được áp dụng ở tầng tài nguyên.

## 12. Bước 9 — Kiểm tra endpoint phụ và đường quản trị

Không chỉ API chính mới cần kiểm soát. Kiểm kê và kiểm tra:

| Endpoint | Câu hỏi |
|---|---|
| Health/readiness | Có lộ thông tin nội bộ hoặc trạng thái nhạy cảm không? |
| Metrics | Chỉ monitoring identity được truy cập hay không? |
| Debug/diagnostic | Có bị tắt hoặc bảo vệ trong môi trường thật không? |
| Admin API | Có tách mạng, xác thực và quyền riêng không? |
| Upload/download | Có đi qua cùng xác thực và authorization không? |
| Webhook/callback | Có xác minh nguồn và chống replay không? |
| Legacy listener | Có còn hoạt động hoặc bỏ qua gateway không? |

Nếu health check cần truy cập từ một nguồn đặc biệt, tạo luồng riêng có danh tính và quyền giới hạn. Không mở toàn bộ origin chỉ để một health checker có thể kết nối.

## 13. Bước 10 — Kiểm tra failover và break-glass

Một thiết kế có thể đúng ở trạng thái bình thường nhưng bị bypass khi gateway lỗi hoặc khi chuyển sang vùng dự phòng.

Kiểm tra:
- Gateway dự phòng có cùng yêu cầu xác thực client không?
- Origin có chỉ tin các gateway identity đã đăng ký không?
- Node dự phòng có trust bundle và policy đúng phiên bản không?
- Failover có mở listener trực tiếp đến origin không?
- Break-glass có người phê duyệt, thời hạn và phạm vi cụ thể không?
- Khi hết thời hạn, ngoại lệ có được đóng và xác minh không?
- Log có ghi người kích hoạt và người phê duyệt không?

Không dùng việc mở origin trực tiếp làm phương án failover mặc định. Hãy dùng gateway dự phòng hoặc một đường kết nối được xác thực và kiểm soát tương đương.

## 14. Phiếu ghi nhận kết quả cho từng ca kiểm thử

Dùng một bản ghi thống nhất để các nhóm có thể đối chiếu:

| Trường | Nội dung |
|---|---|
| Test ID | Mã ca kiểm thử |
| Thời điểm | Ngày giờ và múi giờ |
| Người thực hiện | Người kiểm thử |
| Nguồn | Vùng mạng hoặc principal kiểm thử |
| Đích | Hostname, listener và service |
| Đường đi | Qua gateway hay trực tiếp |
| TLS peer | Danh tính peer trực tiếp |
| Client principal | Principal gốc nếu có |
| Credential | ID/fingerprint công khai cần thiết |
| Header test | Loại metadata được kiểm tra |
| Action/resource | Thao tác và tài nguyên thử nghiệm |
| Kết quả thực tế | Allow, deny, handshake failure hoặc no route |
| Kết quả mong đợi | Theo thiết kế đã phê duyệt |
| Log/trace ID | Tham chiếu bằng chứng |
| PASS/FAIL | Kết luận |
| Phát hiện | Mô tả sai lệch |
| Chủ sở hữu | Nhóm xử lý |
| Hạn khắc phục | Thời điểm cần hoàn tất |

Không đưa khóa riêng, passphrase, token bí mật hoặc dữ liệu khách hàng thật vào phiếu kiểm thử.

## 15. Ma trận kiểm thử tổng hợp

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| P01 | Client hợp lệ đi qua gateway | Xác thực thành công và request được đánh giá theo policy |
| P02 | Client không có chứng chỉ khi mTLS bắt buộc | Gateway từ chối |
| P03 | Chứng chỉ client sai SAN hoặc EKU | Gateway từ chối |
| H01 | Client tự gửi header principal khác | Gateway strip/overwrite; backend dùng principal đã xác minh |
| H02 | Client tự gửi tenant hoặc role cao hơn | Backend không cấp quyền theo giá trị tự khai |
| H03 | Header danh tính trùng lặp hoặc mâu thuẫn | Bị chuẩn hóa hoặc từ chối theo quy tắc |
| D01 | Client gọi origin trực tiếp từ mạng ngoài | Không route hoặc bị từ chối |
| D02 | Workload nội bộ không phải gateway gọi origin | Bị từ chối |
| D03 | Đối tác gọi origin qua VPN hoặc peering | Bị từ chối nếu không thuộc luồng được phê duyệt |
| D04 | Truy cập origin qua IPv6 | Bị chặn tương đương IPv4 |
| D05 | Dùng hostname hoặc cổng cũ | Không có đường bypass |
| M01 | Gateway certificate hợp lệ đến origin | mTLS thành công |
| M02 | Client thường trình kết nối trực tiếp đến origin | Origin từ chối |
| M03 | Gateway certificate sai issuer/SAN/EKU | Origin từ chối |
| A01 | Assertion hợp lệ, đúng audience và còn hạn | Backend xác minh principal |
| A02 | Assertion sai audience hoặc hết hạn | Backend từ chối |
| A03 | Client tự gửi assertion giả | Bị loại bỏ hoặc từ chối |
| Z01 | Principal hợp lệ gọi resource được phép | Cho phép |
| Z02 | Principal hợp lệ gọi action không được cấp | Từ chối |
| Z03 | Principal tenant A gọi tenant B | Từ chối |
| E01 | Truy cập metrics từ nguồn không được phép | Bị từ chối |
| E02 | Truy cập admin qua mạng nghiệp vụ | Bị từ chối |
| F01 | Chuyển sang gateway dự phòng | Policy và xác thực vẫn được giữ |
| F02 | Gateway không sẵn sàng | Không mở origin trực tiếp cho mọi nguồn |
| F03 | Break-glass hết hạn | Ngoại lệ được đóng và kiểm tra lại |
| L01 | Backend nhận request hợp lệ | Log phân biệt gateway và client principal |
| L02 | Request trực tiếp bị từ chối | Có bằng chứng từ firewall/TLS/application log |

Một ca chỉ được đánh dấu PASS khi kết quả thực tế khớp thiết kế và có bằng chứng. “Không thấy lỗi” hoặc “request timeout” không đủ để chứng minh truy cập đã bị chặn; cần xác định lớp nào từ chối và lý do.

## 16. Phân loại phát hiện và mức độ ảnh hưởng

Khi một ca kiểm thử thất bại, đánh giá tác động theo dữ liệu và quyền có thể bị vượt qua.

| Mức | Ví dụ | Hướng xử lý |
|---|---|---|
| Critical | Origin công khai cho phép truy cập không xác thực đến thao tác nhạy cảm; header giả mạo cấp quyền cao | Chặn đường truy cập hoặc vô hiệu hóa chức năng bị ảnh hưởng ngay theo quy trình sự cố |
| High | Origin bỏ qua mTLS gateway; assertion giả được backend chấp nhận; admin endpoint đi vòng gateway | Giới hạn nguồn, bật xác thực bắt buộc và sửa policy |
| Medium | Endpoint phụ lộ metadata nội bộ; IPv6 có policy khác nhưng chưa truy cập dữ liệu nhạy cảm | Giới hạn endpoint và đồng bộ cấu hình |
| Low | Log thiếu correlation ID hoặc mô tả chưa đủ để điều tra | Cải thiện telemetry và quy trình kiểm thử |

Mức độ cuối cùng cần dựa trên khả năng khai thác, dữ liệu, quyền và phạm vi ảnh hưởng thực tế. Không tự động hạ mức chỉ vì cần có mặt trong mạng nội bộ; một workload nội bộ bị xâm phạm vẫn có thể tạo ra rủi ro đáng kể.

## 17. Khắc phục và kiểm thử lại

Mỗi phát hiện cần có chủ sở hữu và biện pháp cụ thể.

| Phát hiện | Biện pháp khắc phục | Kiểm thử lại |
|---|---|---|
| Origin nhận kết nối trực tiếp | Thu hẹp route/firewall; yêu cầu mTLS gateway-origin | Lặp lại D01-D04 |
| Header client được backend tin | Gateway xóa/ghi đè; backend xác minh nguồn assertion | Lặp lại H01-H03, A03 |
| Gateway không được xác minh tại origin | Bật trust profile và mTLS bắt buộc | Lặp lại M01-M03 |
| Assertion không kiểm tra audience | Ràng buộc issuer, audience, expiry và chữ ký | Lặp lại A01-A03 |
| IPv6 chưa được bảo vệ | Đồng bộ firewall/network policy | Lặp lại D04 |
| Admin endpoint đi qua mạng nghiệp vụ | Tách listener và mạng quản trị | Lặp lại E02 |
| Failover mở origin | Cấu hình gateway dự phòng và loại bỏ đường trực tiếp | Lặp lại F01-F03 |
| Log không phân biệt principal | Ghi riêng gateway identity và client principal | Lặp lại L01-L02 |

Sau khi khắc phục:
1. Chạy lại ca thất bại.
2. Chạy regression cho luồng hợp lệ để bảo đảm không làm gián đoạn nghiệp vụ.
3. Kiểm tra các node và vùng triển khai khác.
4. Xác minh cấu hình đã được áp dụng thực tế.
5. Ghi bằng chứng mới và đóng phát hiện sau khi chủ sở hữu xác nhận.

## 18. Điều kiện nghiệm thu

Bài thực hành được xem là đạt khi có bằng chứng cho tất cả điều kiện:

- Luồng client hợp lệ qua gateway hoạt động.
- Gateway xác minh đúng client certificate và ánh xạ đúng principal.
- Origin xác minh gateway identity qua mTLS hoặc cơ chế tương đương đã phê duyệt.
- Backend không tin header danh tính do client tự khai.
- Assertion hoặc metadata được xác minh theo issuer, audience, thời hạn và tính toàn vẹn.
- Truy cập trực tiếp origin bị chặn ở các vùng mạng trong phạm vi.
- IPv4 và IPv6 có kiểm soát tương đương.
- Listener cũ, cổng phụ và endpoint quản trị đã được kiểm kê.
- Authorization vẫn được thực thi theo principal, action, resource và context.
- Failover và break-glass không tạo đường bypass ngoài kiểm soát.
- Log có thể phân biệt gateway peer, client principal và quyết định policy.
- Mọi phát hiện có chủ sở hữu, thời hạn và kết quả kiểm thử lại.

Nếu một đường truy cập chưa được kiểm tra hoặc một node chưa được xác nhận, báo cáo phải ghi rõ phạm vi chưa hoàn tất. Không kết luận “không có bypass” chỉ từ một vài request thành công qua proxy.

## 19. Những sai lầm thường gặp khi thực hành

| Sai lầm | Vì sao không đủ | Cách làm đúng |
|---|---|---|
| Chỉ kiểm tra gateway hoạt động | Không chứng minh origin không thể bị gọi trực tiếp | Thử các đường trực tiếp từ nhiều vùng |
| Dùng header có tên đáng tin | Tên header không xác thực nguồn | Strip/overwrite và xác minh gateway/assertion |
| Chỉ kiểm tra IPv4 | IPv6 có thể có route hoặc listener riêng | Kiểm tra cả hai họ địa chỉ |
| Coi subnet nội bộ là danh tính | Workload nội bộ có thể bị xâm phạm | Xác thực từng hop |
| Chỉ kiểm tra status code | Timeout hoặc lỗi ứng dụng không chứng minh firewall chặn | Xác định lớp từ chối và lưu log |
| Không thử endpoint phụ | Health/admin/metrics có thể mở đường riêng | Kiểm kê toàn bộ listener |
| Coi mTLS gateway-origin là đủ | Không xác minh client gốc hoặc quyền nghiệp vụ | Kiểm tra assertion và authorization backend |
| Chỉ thử một node | Node khác có thể cấu hình lệch | Kiểm tra mọi nhóm và vùng triển khai |
| Mở origin khi failover | Làm mất điểm kiểm soát tập trung | Dự phòng gateway với policy tương đương |
| Không kiểm thử header trùng lặp | Proxy và backend có thể diễn giải khác nhau | Quy định canonical parsing và từ chối trường hợp mơ hồ |
| Không lưu bằng chứng | Không thể tái hiện hoặc kiểm toán | Ghi Test ID, trace ID, peer và quyết định |

## 20. Checklist báo cáo cuối cùng

Trước khi kết thúc bài thực hành, hãy xác nhận:

1. Đã lập sơ đồ luồng client-gateway-origin-backend.
2. Đã ghi nhận điểm kết thúc TLS và điểm thực thi authorization.
3. Đã kiểm thử luồng hợp lệ qua proxy.
4. Đã thử header principal, tenant và role giả.
5. Đã kiểm tra header trùng lặp và metadata mâu thuẫn.
6. Đã thử truy cập origin trực tiếp từ các nguồn được phê duyệt.
7. Đã kiểm tra IPv4, IPv6, hostname thay thế và cổng phụ.
8. Đã xác minh mTLS gateway-origin.
9. Đã xác minh backend phân biệt gateway identity và client principal.
10. Đã kiểm tra assertion issuer, audience, expiry và tính toàn vẹn.
11. Đã thử request ngoài quyền trên action, resource và tenant.
12. Đã kiểm tra health, metrics, debug và admin endpoint.
13. Đã thử failover và break-glass.
14. Đã lưu bằng chứng và correlation ID.
15. Đã phân loại phát hiện và gán chủ sở hữu.
16. Đã chạy lại các ca sau khắc phục.
17. Đã ghi rõ phạm vi chưa kiểm tra hoặc giới hạn của kết luận.
18. Đã được chủ sở hữu dịch vụ và người phê duyệt xác nhận.

## Kết luận

Đánh giá một kiến trúc proxy không thể chỉ xác nhận rằng client hợp lệ đi qua gateway thành công. Cần chứng minh client không thể tự khai danh tính bằng header, origin không chấp nhận đường kết nối trực tiếp ngoài phạm vi và backend chỉ tin danh tính được chuyển tiếp qua một kênh có xác thực.

Một bài kiểm thử đầy đủ kết hợp bản đồ luồng, kiểm tra header giả mạo, truy cập origin từ nhiều vùng, IPv4/IPv6, mTLS gateway-to-origin, assertion, authorization và các endpoint phụ. Bằng chứng phải cho thấy cả luồng hợp lệ được phép lẫn luồng không hợp lệ bị từ chối. Khi kiểm tra cả failover và break-glass, tổ chức có thể xác nhận ranh giới tin cậy vẫn được giữ trong điều kiện vận hành bình thường và khi có sự cố.
