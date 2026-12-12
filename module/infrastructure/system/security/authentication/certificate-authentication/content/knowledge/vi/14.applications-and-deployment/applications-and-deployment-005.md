# Kết thúc TLS tại proxy, bộ cân bằng tải và cổng truy cập

Trong kiến trúc dịch vụ hiện đại, kết nối từ người dùng thường đi qua một hoặc nhiều thành phần trung gian như reverse proxy, bộ cân bằng tải (load balancer), cổng truy cập (gateway), CDN hoặc thiết bị bảo vệ ứng dụng. Những thành phần này có thể chỉ chuyển tiếp luồng TLS, hoặc kết thúc phiên TLS, giải mã dữ liệu rồi xử lý và chuyển tiếp yêu cầu tới hệ thống phía sau.

Kết thúc TLS tại một thành phần trung gian làm thay đổi ranh giới xác thực và bảo vệ dữ liệu. Máy khách xác thực chứng chỉ của proxy hoặc gateway đang kết thúc phiên; proxy trở thành điểm có thể đọc nội dung đã giải mã. Nếu proxy mở một phiên TLS mới tới máy chủ phía sau, đó là một phiên độc lập và proxy phải xác minh danh tính máy chủ backend theo chính sách. Mã hóa ở chặng phía sau không làm cho proxy mất khả năng đọc dữ liệu ở ranh giới giữa hai phiên.

Bài học thuộc module **SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION**, chương **Ứng dụng và kiến trúc triển khai**. Nội dung tập trung vào TLS termination, xác thực chứng chỉ và bảo vệ ranh giới tin cậy ở mức bảo mật chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

Sau bài học, người học có thể:

- Giải thích TLS termination và vai trò của proxy, load balancer, gateway.
- Phân biệt TLS passthrough, termination và re-encryption.
- Xác định bên nào là TLS peer và bên nào được máy khách xác thực tại từng chặng.
- Thiết kế xác minh chứng chỉ backend và mTLS giữa các thành phần.
- Quản lý khóa riêng, chứng chỉ, trust store và vòng đời triển khai tại điểm termination.
- Bảo vệ dữ liệu dạng rõ, header chuyển tiếp, danh tính máy khách và log.
- Đánh giá rủi ro khi có nhiều proxy hoặc nhiều chặng TLS.
- Xây dựng kiểm thử cho chứng chỉ sai, cấu hình yếu, fallback plaintext và lỗi luân chuyển chứng chỉ.

## 1. TLS termination là gì?

TLS termination là việc một thành phần nhận kết nối TLS, thực hiện bắt tay với peer từ xa, giải mã các bản ghi TLS và xử lý dữ liệu ứng dụng bên trong. Thành phần đó là một đầu của phiên TLS và phải trình bày chứng chỉ phù hợp nếu nó đóng vai trò TLS server.

Trong kết nối HTTPS qua reverse proxy, máy khách thường thiết lập TLS với proxy. Proxy giải mã HTTP, áp dụng định tuyến hoặc chính sách bảo vệ, rồi gửi yêu cầu tới backend. Backend không trực tiếp tham gia phiên TLS phía máy khách.

~~~text
Máy khách
   |
   |  TLS phiên phía ngoài
   v
Proxy / Load Balancer / Gateway
   |
   |  HTTP nội bộ hoặc một phiên TLS mới
   v
Ứng dụng phía sau
~~~

Khi proxy kết thúc TLS, nó có thể nhìn thấy nội dung yêu cầu và phản hồi ở dạng rõ trong quá trình xử lý. Nó có thể đọc hostname, path, header, cookie, token và body theo quyền mà cấu hình cung cấp. Đây là điều kiện để thực hiện các chức năng tầng ứng dụng như định tuyến theo đường dẫn, WAF, xác thực, lọc nội dung, cache hoặc giới hạn tốc độ.

TLS termination không phải lúc nào cũng có nghĩa dữ liệu phía sau proxy được truyền không mã hóa. Proxy có thể tạo một phiên TLS mới tới backend. Tuy nhiên, hai phiên là độc lập và proxy là điểm giải mã ở giữa.

### Ai là peer được xác thực?

Trong phiên TLS từ máy khách tới proxy:

- Máy khách là TLS client.
- Proxy là TLS server.
- Máy khách xác minh chuỗi chứng chỉ, danh tính và mục đích chứng chỉ của proxy.
- Proxy chứng minh khả năng sử dụng khóa riêng tương ứng thông qua giao thức bắt tay.

Nếu proxy kết nối tới backend bằng TLS, vai trò ở chặng đó đảo theo góc nhìn:

- Proxy là TLS client.
- Backend là TLS server.
- Proxy phải xác minh chứng chỉ backend và tên hoặc định danh dịch vụ.
- Backend có thể yêu cầu proxy trình bày chứng chỉ client để xác thực hai chiều bằng mTLS.

Do đó, việc máy khách xác thực thành công proxy không chứng minh backend đã được xác thực. Từng phiên TLS cần chính sách xác thực peer riêng.

## 2. Các mô hình chuyển tiếp TLS thường gặp

Ba mô hình thường gặp là passthrough, termination không mã hóa lại và termination có re-encryption.

### TLS passthrough

Proxy chuyển tiếp luồng TLS tới máy chủ gốc mà không giải mã. Máy khách và máy chủ gốc là hai đầu của cùng phiên TLS.

~~~text
Client  ================= TLS =================  Origin
                    |
               Proxy chuyển tiếp
               không giải mã
~~~

Máy khách xác minh chứng chỉ của origin. Proxy không cần giữ khóa riêng của chứng chỉ origin nếu chỉ chuyển tiếp. Proxy thường không thể kiểm tra nội dung HTTP được mã hóa, nên các chức năng tầng ứng dụng bị giới hạn.

### TLS termination và chuyển tiếp plaintext

Proxy kết thúc TLS từ máy khách, sau đó chuyển dữ liệu tới backend bằng kết nối không mã hóa.

~~~text
Client  ===== TLS =====>  Proxy  ----- HTTP -----  Backend
                         giải mã
~~~

TLS chỉ bảo vệ chặng client đến proxy. Dữ liệu phía sau proxy có thể bị đọc hoặc sửa nếu mạng nội bộ, máy chủ hoặc đường truyền không được bảo vệ bằng cơ chế khác. Chỉ sử dụng mô hình này khi ranh giới mạng, dữ liệu và rủi ro đã được đánh giá, có biện pháp bù trừ phù hợp và được phê duyệt rõ.

### TLS termination và re-encryption

Proxy giải mã phiên phía ngoài, xử lý yêu cầu, rồi thiết lập phiên TLS mới tới backend.

~~~text
Client  ===== TLS 1 =====>  Proxy  ===== TLS 2 =====>  Backend
                              |
                       giải mã và xử lý
~~~

TLS 1 và TLS 2 có khóa, chứng chỉ, transcript và peer độc lập. Proxy phải xác minh backend như một TLS client. Backend có thể xác minh proxy bằng mTLS. Đây là mô hình phổ biến khi cần xử lý HTTP tại proxy và vẫn muốn bảo vệ dữ liệu trên mạng phía sau.

### So sánh nhanh

| Tiêu chí | Passthrough | Termination + plaintext | Termination + re-encryption |
|---|---|---|---|
| Proxy kết thúc TLS phía client | Không | Có | Có |
| Proxy đọc nội dung HTTP | Không | Có | Có |
| Máy khách xác thực | Origin | Proxy | Proxy |
| Có TLS riêng tới backend | Không cần | Không | Có |
| Proxy xác minh chứng chỉ backend | Không ở tầng TLS | Không nếu backend plaintext | Có, bắt buộc theo chính sách |
| Dữ liệu sau proxy | Cùng phiên TLS | Dạng rõ | Được bảo vệ bằng phiên TLS mới |
| Có thể kiểm tra HTTP tại proxy | Không | Có | Có |
| Điểm cần bảo vệ đặc biệt | Định tuyến và metadata | Proxy và mạng backend | Proxy, hai phiên và trust store upstream |

Tên sản phẩm không quyết định mô hình. Một load balancer có thể hoạt động ở chế độ L4 passthrough hoặc L7 termination tùy cấu hình. Cần xác minh hành vi thực tế, không suy luận từ tên thiết bị.

## 3. Vai trò của reverse proxy, load balancer và gateway

### Reverse proxy

Reverse proxy nhận yêu cầu thay mặt một hoặc nhiều backend. Khi kết thúc TLS, nó thường thực hiện định tuyến theo hostname, path, header hoặc thuộc tính ứng dụng. Nó cũng có thể áp dụng xác thực, WAF, cache, chuyển đổi giao thức và kiểm soát lưu lượng.

Vì proxy nhìn thấy dữ liệu đã giải mã, nó cần được xem là một thành phần có quyền truy cập dữ liệu của ứng dụng. Quyền đọc body, token và cookie phải được giới hạn. Log và trace phải tránh lưu bí mật ngoài nhu cầu vận hành.

### Bộ cân bằng tải

Load balancer phân phối kết nối hoặc yêu cầu tới nhiều máy chủ. Ở tầng 4, nó có thể chuyển tiếp TCP mà không giải mã TLS. Ở tầng 7, nó thường kết thúc TLS để hiểu HTTP và định tuyến theo nội dung.

Nếu load balancer kết thúc TLS, chứng chỉ và khóa riêng phía client-facing được quản lý tại load balancer. Nếu nó kết nối TLS tới backend, nó cần xác minh chứng chỉ và danh tính của từng backend. Không được bỏ kiểm tra tên backend chỉ vì các máy chủ nằm trong mạng riêng.

### API gateway

API gateway thường kết thúc TLS để xác thực client, áp dụng chính sách API, giới hạn tốc độ, kiểm tra token, định tuyến và ghi nhận hoạt động. Nó có thể dùng mTLS để xác thực workload phía sau hoặc phía trước.

Gateway phải phân biệt danh tính TLS peer với danh tính người dùng cuối. Nếu gateway xác thực một ứng dụng bằng chứng chỉ client, điều đó chỉ xác nhận ứng dụng hoặc workload tương ứng với chứng chỉ; nó không tự xác thực người dùng đang thao tác bên trong ứng dụng đó.

### CDN và edge proxy

CDN hoặc edge proxy có thể kết thúc TLS gần người dùng, cache nội dung và kết nối tới origin. Khi đó, CDN là điểm giải mã và cần được đưa vào mô hình tin cậy. Nếu edge kết nối lại tới origin, cần xác minh chứng chỉ origin và có thể dùng mTLS hoặc cơ chế xác thực origin tương đương.

Không nên xem mạng nội bộ hoặc mạng của nhà cung cấp CDN là đáng tin chỉ vì nó nằm ngoài Internet công cộng. Mỗi chặng cần danh tính, xác thực và chính sách truyền dữ liệu rõ ràng.

## 4. Chứng chỉ và danh tính tại điểm termination

Proxy hoặc gateway kết thúc TLS với vai trò server phải có chứng chỉ phù hợp với tên hoặc định danh mà client truy cập. Chứng chỉ cần được cấp theo profile đúng mục đích, có SAN phù hợp, còn hạn, không bị thu hồi theo chính sách và có đường dẫn tới trust anchor mà client chấp nhận.

Các điểm cần kiểm tra:

- SAN chứa tên DNS hoặc định danh mà client yêu cầu.
- Key Usage và EKU phù hợp với xác thực máy chủ.
- Chuỗi chứng chỉ đầy đủ để client xây dựng đường dẫn.
- Thuật toán và tham số đáp ứng chính sách.
- Chứng chỉ được gắn với đúng virtual host hoặc listener.
- Khóa riêng tương ứng được bảo vệ và có thể sử dụng trong môi trường termination.
- Chứng chỉ cũ được loại khỏi cấu hình sau khi hoàn tất luân chuyển.

Một proxy phục vụ nhiều hostname có thể cần nhiều chứng chỉ hoặc một chứng chỉ chứa nhiều SAN. Cơ chế chọn chứng chỉ theo SNI phải được cấu hình chính xác. Tuy nhiên, SNI chỉ giúp server lựa chọn cấu hình; client vẫn phải tự xác minh hostname trong chứng chỉ.

Nếu gateway dùng chứng chỉ wildcard, cần tuân thủ quy tắc wildcard của profile và giới hạn phạm vi tên. Không dùng wildcard rộng để thay thế quản lý danh tính cho nhiều miền có mức tin cậy khác nhau.

## 5. Quản lý khóa riêng tại proxy và gateway

Khi TLS kết thúc tại proxy, khóa riêng của chứng chỉ server được sử dụng ở thành phần đó. Đây là một tài sản có giá trị cao. Nếu khóa bị lộ, kẻ tấn công có thể giả mạo endpoint trong phạm vi mà client tin chứng chỉ, tùy khả năng kiểm soát DNS, định tuyến và các điều kiện khác.

Các nguyên tắc bảo vệ:

**Giới hạn nơi lưu khóa.** Chỉ các thành phần cần thực hiện TLS termination mới được phép sử dụng khóa. Không phân phối cùng một khóa tới mọi máy chủ hoặc mọi môi trường nếu không cần.

**Dùng môi trường bảo vệ phù hợp.** Có thể lưu khóa trong HSM hoặc dịch vụ quản lý khóa có kiểm soát, đặc biệt với endpoint quan trọng. Nếu khóa được lưu trên hệ thống proxy, phải bảo vệ file, bộ nhớ, quyền tiến trình và bản sao lưu.

**Tách quyền quản trị.** Người có quyền triển khai cấu hình không nhất thiết cần quyền xuất khóa. Người vận hành hệ thống không nhất thiết được quyền sử dụng khóa cho mục đích khác.

**Giám sát sử dụng khóa.** Ghi nhận việc tạo, nhập, thay thế và xóa khóa; theo dõi truy cập bất thường. Không ghi vật liệu khóa vào log.

**Tách môi trường và vai trò.** Không dùng khóa production trong môi trường thử nghiệm. Cân nhắc danh tính riêng cho edge, gateway và backend để giới hạn phạm vi ảnh hưởng.

**Chuẩn bị ứng phó sự cố.** Khi khóa nghi bị lộ, cần dừng sử dụng, thu hồi chứng chỉ, cấp khóa mới, cập nhật điểm kết thúc và đánh giá các phiên hoặc dữ liệu bị ảnh hưởng.

Nếu một cụm proxy có nhiều node, cần quyết định cách phân phối khóa. Bản sao khóa trên mỗi node làm tăng bề mặt tấn công; dùng HSM hoặc dịch vụ khóa tập trung có thể giảm việc xuất khóa nhưng cần đánh giá khả năng sẵn sàng và ranh giới tin cậy của dịch vụ đó.

## 6. Xác minh chứng chỉ backend khi re-encryption

Một lỗi cấu hình nghiêm trọng là proxy dùng TLS tới backend nhưng tắt xác minh chứng chỉ. Khi đó, dữ liệu được mã hóa nhưng proxy có thể kết nối tới sai server mà không phát hiện. Mã hóa không xác thực peer không bảo đảm danh tính backend.

Proxy cần xác minh tối thiểu:

1. Đường dẫn chứng chỉ backend kết thúc ở trust anchor được phép cho chặng upstream.
2. Chứng chỉ còn hiệu lực và trạng thái thu hồi đáp ứng chính sách.
3. SAN hoặc định danh chứng chỉ khớp backend dự kiến.
4. Key Usage, EKU và thuật toán phù hợp vai trò server.
5. Chứng chỉ và khóa backend thuộc đúng môi trường hoặc miền dịch vụ.
6. Mọi lỗi xác minh đều làm kết nối thất bại theo chính sách, không tự động chuyển sang plaintext.

Nếu backend dùng tên dịch vụ nội bộ, proxy cần xác minh đúng tên logic đó, ngay cả khi kết nối tới địa chỉ IP động. Địa chỉ IP đích được định tuyến và danh tính chứng chỉ là hai khái niệm khác nhau.

### Trust store upstream riêng

Proxy có thể cần trust store riêng cho backend nội bộ, đối tác hoặc các miền khác. Không nên dùng một trust store quá rộng cho mọi upstream nếu điều đó cho phép một CA không liên quan xác thực mọi dịch vụ.

Có thể phân chia theo nhóm dịch vụ, môi trường hoặc trust domain. Thay đổi trust anchor cần được quản trị và kiểm toán. Không tự động thêm CA backend vào trust store chỉ vì bắt tay thất bại.

### Health check và kết nối nghiệp vụ

Health check của load balancer cũng là một kết nối tới backend. Nếu health check dùng HTTPS, cần xác minh chứng chỉ và danh tính theo cấu hình phù hợp. Một health check bỏ qua xác minh không nên được dùng làm bằng chứng rằng backend đã được xác thực an toàn cho lưu lượng nghiệp vụ.

Health check có thể dùng endpoint và danh tính riêng, nhưng phải tránh tạo đường truy cập đặc quyền hoặc làm lộ thông tin nội bộ.

## 7. mTLS giữa proxy và backend

Mutual TLS cho phép hai đầu xác minh lẫn nhau. Trong chặng proxy tới backend:

- Proxy xác minh chứng chỉ server của backend.
- Backend yêu cầu và xác minh chứng chỉ client của proxy.
- Cả hai bên ánh xạ danh tính peer sang principal và áp dụng chính sách riêng.

mTLS hữu ích khi backend chỉ nên nhận kết nối từ một số gateway hoặc workload đã đăng ký. Nó giảm nguy cơ một thành phần bất kỳ trong mạng nội bộ giả mạo proxy hợp lệ.

Tuy nhiên, mTLS chỉ xác thực danh tính ở tầng kết nối. Backend vẫn cần authorization để xác định proxy được phép gọi API nào, truy cập tenant nào hoặc thực hiện hành động gì.

### Danh tính proxy và danh tính người dùng

Nếu proxy xác thực người dùng ở edge rồi kết nối tới backend bằng chứng chỉ client của chính proxy, backend sẽ thấy danh tính proxy trong phiên mTLS. Backend không tự biết người dùng gốc là ai.

Nếu cần chuyển tiếp danh tính người dùng, proxy phải tạo hoặc chuyển một assertion/token có nguồn gốc đáng tin cậy. Backend cần xác minh chữ ký, issuer, audience, thời hạn và quyền của assertion. Header do client gửi như X-User hoặc X-Role phải bị loại bỏ hoặc ghi đè trước khi proxy chèn giá trị đã xác minh.

Không dùng chứng chỉ mTLS của proxy làm bằng chứng thay thế danh tính người dùng. Hai danh tính có mục đích và vòng đời khác nhau.

### Giới hạn quyền của chứng chỉ client

Chứng chỉ client của proxy nên đại diện cho một workload hoặc vai trò cụ thể. Không dùng một chứng chỉ client dùng chung cho mọi gateway nếu backend cần phân biệt nguồn yêu cầu. Có thể cấp danh tính riêng theo môi trường, dịch vụ hoặc cụm proxy và ánh xạ chúng tới quyền giới hạn.

## 8. Bảo vệ dữ liệu sau khi giải mã

TLS termination tạo ra một vùng xử lý dữ liệu dạng rõ. Vùng này có thể bao gồm bộ nhớ, buffer, cache, file tạm, hệ thống ghi log, trace, công cụ WAF và hàng đợi nội bộ.

Các biện pháp kiểm soát:

- Giới hạn tiến trình và nhân sự có thể truy cập dữ liệu đã giải mã.
- Không ghi mật khẩu, token, cookie phiên hoặc khóa bí mật vào log.
- Che hoặc loại bỏ trường nhạy cảm trước khi ghi log và trace.
- Giới hạn thời gian lưu dữ liệu trong buffer và cache.
- Mã hóa dữ liệu nhạy cảm khi lưu trữ nếu có nhu cầu lưu.
- Bảo vệ bản dump bộ nhớ và công cụ chẩn đoán.
- Cập nhật proxy, gateway và module xử lý nội dung.
- Giới hạn quyền truy cập quản trị và ghi nhận thao tác đặc quyền.
- Tách môi trường xử lý dữ liệu nhạy cảm khỏi môi trường thử nghiệm.
- Xác định rõ nhà cung cấp hoặc bên vận hành nào có thể truy cập nội dung.

Nếu proxy ghi toàn bộ HTTP request để điều tra, nó có thể lưu thông tin đăng nhập hoặc dữ liệu cá nhân ngoài dự kiến. Logging nên ưu tiên metadata tối thiểu, mã lỗi, request ID và thông tin chẩn đoán đã được lọc.

WAF hoặc bộ lọc nội dung có thể cần đọc body. Cần giới hạn kích thước, loại dữ liệu, quy tắc giải mã và quyền truy cập. Không để nội dung giải mã được truyền tới công cụ quan sát bên ngoài mà không có kiểm soát phù hợp.

## 9. Header chuyển tiếp và danh tính nguồn

Sau khi kết thúc TLS, proxy thường thêm hoặc chuyển tiếp thông tin như:

- Host hoặc hostname gốc.
- Địa chỉ client ban đầu.
- Giao thức phía client.
- ID yêu cầu hoặc trace.
- Thông tin xác thực người dùng đã được xác minh.

Các header như Forwarded, X-Forwarded-For, X-Forwarded-Proto hoặc X-Forwarded-Host có thể hữu ích, nhưng chúng không tự đáng tin. Client có thể gửi header giả mạo trước khi kết nối tới proxy.

Proxy biên phải xác định header nào được phép nhận từ client, loại bỏ hoặc ghi đè giá trị không đáng tin và tạo metadata chuẩn hóa từ kết nối mà nó thực sự quan sát. Backend chỉ nên tin các giá trị được thêm bởi proxy nằm trong danh sách peer được xác thực.

Nếu có nhiều proxy nối tiếp, phải xác định rõ proxy nào được phép thêm, giữ hoặc loại bỏ từng trường. Không được chỉ lấy phần tử đầu tiên hoặc cuối cùng của chuỗi địa chỉ mà không biết nguồn tạo ra nó.

Thông tin danh tính người dùng cần được truyền bằng cơ chế có tính toàn vẹn và nguồn gốc rõ ràng. Khi dùng token hoặc assertion, cần ràng buộc audience, issuer, thời hạn, mục đích và chống phát lại theo thiết kế.

## 10. SNI, Host header và định tuyến chứng chỉ

SNI được gửi trong quá trình bắt tay TLS để server có thể chọn chứng chỉ hoặc cấu hình phù hợp với tên mà client muốn truy cập. Host header hoặc authority trong HTTP được dùng cho định tuyến ứng dụng sau khi TLS đã thiết lập.

Hai giá trị này liên quan nhưng không đồng nhất:

- SNI thuộc lớp bắt tay TLS.
- Host hoặc authority thuộc lớp giao thức ứng dụng.
- Client phải xác minh chứng chỉ với tên đích mà ứng dụng yêu cầu.
- Proxy cần có quy tắc xử lý khi SNI và Host không nhất quán.

Nếu proxy chọn chứng chỉ dựa trên SNI nhưng sau đó định tuyến HTTP dựa trên Host, cấu hình cần tránh tình huống client xác thực một hostname nhưng yêu cầu lại được chuyển tới virtual host khác. Chính sách có thể từ chối các trường hợp không khớp hoặc áp dụng quy tắc ánh xạ được định nghĩa rõ.

Không được dùng SNI như bằng chứng rằng client có quyền truy cập một hostname. SNI là dữ liệu định tuyến được client cung cấp; xác thực client và authorization cần được thực hiện riêng.

## 11. Luân chuyển chứng chỉ và triển khai không gián đoạn

Chứng chỉ tại proxy thường cần được gia hạn hoặc thay thế trước khi hết hạn. Quy trình luân chuyển phải bảo đảm node mới dùng đúng chứng chỉ, node cũ được cập nhật hoặc loại khỏi lưu lượng, và client không gặp khoảng thời gian xác thực thất bại ngoài kế hoạch.

Một quy trình tổng quát:

1. Xác định hostname, listener, cụm node và backend phụ thuộc chứng chỉ.
2. Tạo hoặc yêu cầu khóa mới theo chính sách bảo vệ.
3. Phát hành chứng chỉ mới với SAN, EKU, Key Usage và thời hạn phù hợp.
4. Xác minh chuỗi, tên, thuật toán và trạng thái chứng chỉ.
5. Triển khai chứng chỉ lên kho khóa hoặc thiết bị bảo vệ.
6. Cập nhật cấu hình listener và kiểm tra chứng chỉ thực sự được trình bày.
7. Chuyển lưu lượng hoặc triển khai theo từng node để giảm gián đoạn.
8. Theo dõi lỗi bắt tay, hostname mismatch và cảnh báo hết hạn.
9. Gỡ chứng chỉ cũ và quyền truy cập khóa cũ sau khi hoàn tất.
10. Lưu hồ sơ thay đổi và bằng chứng kiểm tra.

Nếu dùng nhiều node, cần tránh trạng thái một số node trình bày chứng chỉ mới còn node khác trình bày chứng chỉ cũ đã hết hạn. Có thể triển khai theo từng nhóm, kiểm tra từng endpoint và dùng health check xác minh đúng chứng chỉ.

### Luân chuyển khóa backend

Khi proxy xác minh chứng chỉ backend, thay đổi CA hoặc khóa backend có thể ảnh hưởng trust store upstream. Cần có kế hoạch chuyển tiếp trust anchor nếu thay CA, nhưng không giữ CA cũ vô thời hạn. Thời gian chấp nhận song song phải có phạm vi và thời hạn cụ thể.

## 12. Cấu hình TLS và chính sách lỗi

Proxy và gateway cần áp dụng chính sách TLS thống nhất theo vai trò:

- Chỉ bật các phiên bản TLS được tổ chức chấp nhận.
- Chỉ cho phép nhóm thuật toán, chữ ký và tham số đáp ứng chính sách hiện hành.
- Tắt giao thức hoặc cơ chế lỗi thời theo chuẩn triển khai.
- Xác minh chứng chỉ và hostname ở mọi chặng TLS client.
- Bảo vệ khóa riêng và giới hạn quyền sử dụng.
- Kiểm tra trạng thái thu hồi theo chính sách.
- Giới hạn thời gian chờ và kích thước bắt tay phù hợp.
- Giám sát lỗi chứng chỉ, lỗi bắt tay và thay đổi cấu hình.
- Không tự động hạ cấp sang plaintext hoặc bỏ qua xác minh khi upstream gặp lỗi.

### Fail-closed và ngoại lệ vận hành

Nếu proxy không thể xác minh chứng chỉ backend, hành vi an toàn mặc định thường là từ chối kết nối upstream. Không chuyển sang HTTP chỉ để duy trì tính sẵn sàng. Nếu tổ chức cần cơ chế dự phòng, phải thiết kế trước, giới hạn phạm vi và đánh giá rủi ro.

Tương tự, nếu chứng chỉ phía client-facing hết hạn hoặc không thể tải khóa, proxy không nên trình bày chứng chỉ tùy ý hay tắt xác thực. Cần có cảnh báo và quy trình khôi phục đã được diễn tập.

Mọi ngoại lệ phải có người phê duyệt, lý do, phạm vi, thời hạn, cơ chế giám sát và kế hoạch loại bỏ. Ngoại lệ tạm thời không được âm thầm trở thành cấu hình lâu dài.

## 13. Nhiều tầng proxy và chuỗi ranh giới tin cậy

Một yêu cầu có thể đi qua CDN, load balancer, API gateway, service mesh sidecar và backend. Mỗi điểm kết thúc TLS tạo ra một ranh giới bảo mật mới.

~~~text
Client
  |
  | TLS A: client xác minh edge
  v
CDN / Edge Proxy
  |
  | TLS B: edge xác minh load balancer
  v
Load Balancer
  |
  | mTLS C: gateway và load balancer xác minh nhau
  v
API Gateway
  |
  | mTLS D: gateway và workload xác minh nhau
  v
Backend Service
~~~

Với từng chặng, cần ghi nhận:

- Client và server của phiên TLS.
- Chứng chỉ server và danh tính cần xác minh.
- Có yêu cầu chứng chỉ client hay không.
- Trust anchor và namespace được chấp nhận.
- Nơi dữ liệu được giải mã.
- Thành phần nào có quyền đọc và ghi nội dung.
- Cách truyền danh tính người dùng hoặc workload.
- Chính sách lỗi và cách thu hồi chứng chỉ.
- Chủ sở hữu vận hành và quy trình ứng phó.

Không dùng một trust store quá rộng hoặc một chứng chỉ client dùng chung cho mọi chặng nếu điều đó làm các dịch vụ chấp nhận peer ngoài phạm vi. Danh tính riêng theo workload và môi trường giúp giới hạn ảnh hưởng khi một khóa bị lộ.

Cần kiểm tra cả đường truy cập trực tiếp tới backend. Nếu backend có thể được truy cập mà không qua gateway, chính sách authorization không thể chỉ dựa vào gateway ngoài cùng.

## 14. Rủi ro thường gặp và cách phòng tránh

| Rủi ro | Hậu quả | Biện pháp |
|---|---|---|
| TLS chỉ kết thúc ở proxy nhưng backend dùng plaintext ngoài dự kiến | Dữ liệu lộ hoặc bị sửa trên mạng phía sau | Dùng re-encryption hoặc kiểm soát bù trừ được phê duyệt |
| Proxy dùng TLS nhưng bỏ xác minh chứng chỉ backend | Kết nối tới server giả mạo | Bật chain validation và hostname verification |
| Khóa riêng được sao chép tới quá nhiều node | Tăng bề mặt tấn công | Hạn chế bản sao, dùng HSM/KMS và phân quyền |
| Client tự gửi header danh tính | Giả mạo người dùng hoặc địa chỉ nguồn | Proxy biên xóa/ghi đè và tạo giá trị đáng tin |
| Backend tin header từ mọi nguồn | Bỏ qua xác thực gateway | Chỉ tin peer được xác thực và assertion hợp lệ |
| Dùng chung chứng chỉ cho nhiều vai trò | Khó giới hạn quyền và phạm vi ảnh hưởng | Tách chứng chỉ theo service, môi trường và vai trò |
| SNI và Host không nhất quán | Chọn sai virtual host hoặc định tuyến sai | Kiểm tra tính nhất quán và từ chối trường hợp không hợp lệ |
| Log chứa token hoặc body nhạy cảm | Rò rỉ dữ liệu và thông tin xác thực | Lọc, che, giới hạn truy cập và thời hạn lưu |
| Health check bỏ xác minh | Che giấu lỗi trust hoặc cấu hình backend | Xác minh peer trong health check HTTPS |
| Tự chuyển sang plaintext khi upstream lỗi | Mất bảo vệ và tạo downgrade | Fail-closed; ngoại lệ phải được phê duyệt |
| Chứng chỉ cũ còn trên một node | Lỗi bắt tay không đồng nhất | Luân chuyển theo cụm và kiểm tra từng endpoint |
| CA nội bộ được tin quá rộng | Một CA có thể xác thực dịch vụ ngoài phạm vi | Trust store theo trust domain và vai trò |
| Proxy bị xâm nhập | Kẻ tấn công đọc dữ liệu và có thể dùng khóa | Hardening, phân quyền, giám sát và ứng phó sự cố |

## 15. Ví dụ triển khai và đánh giá

### Tình huống A: Load balancer kết thúc TLS, backend dùng HTTP

Một load balancer nhận HTTPS từ client, giải mã và gửi HTTP tới các máy chủ ứng dụng. Client xác minh chứng chỉ của load balancer. Nếu mạng backend dùng chung với nhiều workload hoặc đi qua vùng không được kiểm soát, dữ liệu có nguy cơ bị quan sát.

Đánh giá: xác định rõ đây là ranh giới giải mã. Nếu dữ liệu nhạy cảm hoặc mạng backend không đủ tin cậy, triển khai TLS tới backend và xác minh chứng chỉ upstream. Không coi việc backend nằm trong cùng trung tâm dữ liệu là lý do tự động bỏ mã hóa.

### Tình huống B: Reverse proxy re-encryption nhưng không kiểm tra tên backend

Proxy thiết lập TLS tới địa chỉ IP backend nhưng không kiểm tra SAN. Một thành phần khác có thể giả mạo backend hoặc lưu lượng bị chuyển hướng tới server không đúng.

Đánh giá: cấu hình danh tính backend dự kiến và bật hostname verification. Trust chain, mục đích và trạng thái chứng chỉ cũng phải được kiểm tra. Địa chỉ IP dùng định tuyến không thay thế danh tính server.

### Tình huống C: Gateway dùng mTLS nhưng backend tin header tự khai

Gateway xác thực workload bằng mTLS. Tuy nhiên, backend nhận header X-Role từ request và dùng nó để cấp quyền quản trị.

Đánh giá: mTLS chỉ xác thực gateway. Backend phải loại bỏ header do client cung cấp, chỉ nhận assertion được gateway tạo sau xác thực, kiểm tra chữ ký và audience, rồi ánh xạ principal sang quyền riêng.

### Tình huống D: Một cụm proxy có node chưa được gia hạn chứng chỉ

Một số node đã cài chứng chỉ mới, một số node vẫn trình bày chứng chỉ cũ đã hết hạn. Client có thể kết nối thành công hoặc thất bại tùy node được chọn.

Đánh giá: kiểm tra toàn bộ listener và node, triển khai theo đợt, xác minh chứng chỉ được trình bày từ từng endpoint và loại node chưa đạt khỏi pool cho tới khi cập nhật xong.

### Tình huống E: CDN kết nối tới origin qua TLS

CDN kết thúc TLS phía người dùng rồi kết nối TLS tới origin. Nếu CDN không xác minh chứng chỉ origin, kẻ tấn công có thể giả mạo origin trong điều kiện định tuyến hoặc DNS bị thao túng.

Đánh giá: cấu hình xác minh chứng chỉ và tên origin; cân nhắc mTLS để origin chỉ nhận kết nối từ CDN được phép. Quản lý trust và khóa cho chặng này riêng với chứng chỉ công khai phía người dùng.

### Tình huống F: TLS passthrough bị nhầm là termination

Đội vận hành cho rằng load balancer đã kiểm tra HTTP và thêm header, nhưng thiết bị đang ở chế độ passthrough. Các header không được chèn và WAF tầng ứng dụng không quan sát được nội dung.

Đánh giá: xác minh chế độ L4/L7, nơi bắt tay thực sự kết thúc và thành phần đang xử lý HTTP. Thiết kế chính sách dựa trên hành vi thực tế, không dựa vào tên thiết bị.

## 16. Quy trình thiết kế và triển khai an toàn

Có thể dùng quy trình sau khi đưa TLS termination vào một kiến trúc:

1. **Lập sơ đồ kết nối.** Xác định client, proxy, gateway, load balancer, backend và mọi phiên TLS.
2. **Chọn điểm termination.** Chỉ kết thúc TLS ở thành phần có nhu cầu xử lý nội dung và có khả năng được bảo vệ.
3. **Xác định danh tính từng peer.** Nêu rõ client phải xác minh ai, proxy phải xác minh ai và backend có cần xác minh client không.
4. **Chọn trust domain.** Tách CA, trust store và profile theo vai trò, môi trường và đối tác.
5. **Cấp và bảo vệ khóa.** Dùng khóa riêng phù hợp, giới hạn quyền và kiểm soát nơi lưu.
6. **Cấu hình TLS phía ngoài.** Cài chứng chỉ đúng hostname, kiểm tra SAN, EKU, thuật toán và vòng đời.
7. **Cấu hình chặng upstream.** Nếu dùng TLS, bật xác minh chain và hostname; nếu dùng mTLS, cấu hình xác minh client ở backend.
8. **Kiểm soát dữ liệu dạng rõ.** Bảo vệ bộ nhớ, cache, log, trace, WAF và quyền quản trị.
9. **Chuẩn hóa header và danh tính.** Loại bỏ giá trị không đáng tin, chỉ chuyển tiếp assertion có nguồn gốc rõ ràng.
10. **Kiểm thử lỗi.** Thử chứng chỉ sai, backend giả mạo, mTLS thất bại, lỗi DNS, chứng chỉ hết hạn và fallback.
11. **Triển khai theo đợt.** Theo dõi từng node và endpoint, chuẩn bị khả năng rollback an toàn.
12. **Giám sát và rà soát.** Theo dõi thời hạn chứng chỉ, lỗi bắt tay, thay đổi trust store và sự kiện sử dụng khóa.

Rollback không được đưa hệ thống về cấu hình bỏ xác minh hoặc truyền plaintext ngoài chính sách. Nếu phiên bản mới lỗi, quay về cấu hình trước đó vẫn phải giữ các điều kiện xác thực bắt buộc.

## 17. Kiểm thử TLS termination tại proxy và gateway

| Ca kiểm thử | Thiết lập | Kết quả mong đợi |
|---|---|---|
| Termination hợp lệ | Proxy trình bày chứng chỉ đúng tên, chuỗi và mục đích | Client xác minh thành công |
| Sai hostname phía ngoài | SAN không khớp hostname client yêu cầu | Client từ chối |
| CA không được tin | Chứng chỉ proxy kết thúc ở CA ngoài trust store | Client từ chối |
| Chứng chỉ hết hạn | Chứng chỉ listener đã quá hạn | Bắt tay thất bại và cảnh báo được tạo |
| Khóa không khớp chứng chỉ | Proxy dùng khóa riêng không tương ứng | Không tạo được bằng chứng bắt tay hợp lệ |
| Passthrough | Proxy chuyển tiếp TLS nguyên vẹn | Client xác minh chứng chỉ origin; proxy không đọc HTTP |
| Re-encryption hợp lệ | Proxy xác minh chứng chỉ và hostname backend | Phiên upstream thành công |
| Backend sai CA | Backend trình bày chứng chỉ ngoài trust store | Proxy từ chối upstream |
| Backend sai tên | SAN backend không khớp tên dịch vụ dự kiến | Proxy từ chối upstream |
| Backend revoked | Trạng thái chứng chỉ backend bị thu hồi | Proxy từ chối theo chính sách |
| mTLS thiếu client cert | Backend yêu cầu chứng chỉ client nhưng proxy không gửi | Backend từ chối |
| mTLS sai client | Proxy gửi chứng chỉ từ CA hoặc namespace không được phép | Backend từ chối |
| Fallback plaintext | TLS upstream lỗi và proxy thử HTTP | Kiểm thử phải xác nhận không có downgrade ngoài chính sách |
| SNI/Host mismatch | SNI và Host chỉ tới virtual host khác nhau | Áp dụng quy tắc từ chối hoặc xử lý đã định nghĩa |
| Header giả mạo | Client gửi X-Forwarded-For hoặc X-Role giả | Proxy biên loại bỏ/ghi đè; backend chỉ tin nguồn đã xác thực |
| Health check TLS | Health check kết nối HTTPS tới backend | Xác minh chứng chỉ và danh tính theo chính sách |
| Luân chuyển chứng chỉ | Cập nhật chứng chỉ trên cụm nhiều node | Tất cả node trình bày chứng chỉ mới hợp lệ |
| Thu hồi khóa proxy | Khóa bị nghi lộ và chứng chỉ bị thu hồi | Ngừng dùng khóa, cập nhật chứng chỉ và giám sát lỗi |
| Log nhạy cảm | Request chứa token hoặc dữ liệu cá nhân | Log không lưu bí mật ngoài chính sách |
| Proxy bị mất kết nối CA/OCSP | Không thể lấy thông tin trạng thái mới | Áp dụng cache hoặc fail policy đã phê duyệt; không tự coi good |

Cần kiểm thử cả đường đi bình thường và đường đi lỗi. Một hệ thống có thể vượt qua ca bắt tay thành công nhưng vẫn có lỗi ở health check, node dự phòng, listener phụ hoặc cấu hình rollback. Mỗi endpoint có thể trình bày chứng chỉ khác nhau; cần xác minh toàn bộ cụm.

## 18. Checklist vận hành

Trước và sau khi triển khai, hãy trả lời:

1. TLS kết thúc ở đâu và thành phần nào có thể đọc dữ liệu dạng rõ?
2. Client xác minh chứng chỉ của đúng endpoint mà ứng dụng định truy cập không?
3. Mỗi chặng upstream có xác minh chain và hostname backend không?
4. Có dùng mTLS ở các chặng cần xác thực workload hai chiều không?
5. Chứng chỉ client của proxy đại diện cho danh tính nào và có quyền gì?
6. Khóa riêng được lưu, phân phối, sử dụng và sao lưu như thế nào?
7. Trust store có bị mở rộng quá mức giữa các môi trường hoặc dịch vụ không?
8. SNI và Host được xử lý nhất quán không?
9. Header chuyển tiếp và assertion danh tính có nguồn gốc đáng tin không?
10. Log, cache, trace và bộ nhớ có thể làm lộ dữ liệu nhạy cảm không?
11. Health check có xác minh TLS đúng cách không?
12. Khi backend TLS lỗi, có đường fallback plaintext không?
13. Quy trình gia hạn và luân chuyển đã kiểm tra tất cả node chưa?
14. Có cảnh báo chứng chỉ sắp hết hạn, lỗi xác minh và thay đổi cấu hình không?
15. Có quy trình ứng phó khi khóa riêng hoặc proxy bị xâm phạm không?
16. Có thể truy vết mỗi phiên tới danh tính peer và chính sách đã áp dụng không?
17. Có kiểm thử định kỳ các trường hợp sai hostname, sai CA, mTLS thất bại và downgrade không?

## Kết luận

TLS termination tại proxy, load balancer hoặc gateway tạo ra một đầu TLS mới và một ranh giới tin cậy tại thành phần đó. Client xác minh chứng chỉ của proxy; proxy có thể giải mã và xử lý dữ liệu. Nếu proxy kết nối lại tới backend bằng TLS, đó là một phiên riêng và proxy phải xác minh chứng chỉ cùng danh tính backend. mTLS có thể xác thực proxy với backend, nhưng không tự xác thực người dùng cuối hoặc cấp quyền nghiệp vụ.

Thiết kế an toàn cần xác định rõ nơi kết thúc từng phiên, bảo vệ khóa riêng, giới hạn dữ liệu dạng rõ, xác minh chứng chỉ ở cả chặng phía ngoài và upstream, và quản lý danh tính chuyển tiếp một cách đáng tin cậy. Không được bỏ xác minh backend hoặc tự chuyển sang plaintext khi có lỗi. Luân chuyển chứng chỉ, health check, log và mọi node trong cụm đều phải tuân theo cùng chính sách. Cuối cùng, TLS bảo vệ kênh và xác thực peer; authorization vẫn cần quyết định peer đã xác thực được phép làm gì.
