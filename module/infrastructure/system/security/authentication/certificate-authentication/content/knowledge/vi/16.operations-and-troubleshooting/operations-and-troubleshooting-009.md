# Phân loại lỗi mạng, bắt tay, xác minh, ánh xạ và phân quyền

Một kết nối dùng chứng chỉ số có thể thất bại ở nhiều lớp khác nhau. Máy khách có thể không tới được máy chủ do DNS hoặc định tuyến; hai bên có thể không thương lượng được TLS; chứng chỉ có thể không xây dựng được đường dẫn tin cậy; danh tính trong chứng chỉ có thể không ánh xạ tới principal; hoặc principal đã xác thực nhưng không có quyền thực hiện hành động. Các lỗi này đôi khi xuất hiện cùng lúc, nhưng cần được phân loại riêng để tìm đúng nguyên nhân và khắc phục đúng lớp.

Trong xác thực bằng chứng chỉ, thông báo “kết nối thất bại” chưa đủ để kết luận chứng chỉ sai. Một lỗi mạng có thể xảy ra trước khi máy chủ gửi chứng chỉ. Một lỗi bắt tay có thể xuất phát từ phiên bản TLS hoặc thuật toán không tương thích. Một chứng chỉ có thể hợp lệ về chữ ký nhưng sai hostname hoặc mục đích. Một principal có thể được xác thực thành công nhưng bị từ chối vì tài khoản bị khóa hoặc policy không cấp quyền.

Bài học thuộc module SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION, chương Vận hành và xử lý sự cố. Nội dung hướng dẫn phân loại lỗi mạng, bắt tay, xác minh, ánh xạ và phân quyền trong PKI/TLS ở mức bảo mật chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

Sau bài học, người học có thể:

- Phân biệt lỗi kết nối mạng, lỗi thương lượng TLS, lỗi xác minh chứng chỉ, lỗi ánh xạ danh tính và lỗi authorization.
- Xác định lớp xảy ra lỗi dựa trên thời điểm, thông điệp giao thức, log và bằng chứng quan sát được.
- Phân biệt lỗi chứng chỉ máy chủ với lỗi chứng chỉ client trong mTLS.
- Kiểm tra trust chain, hostname, thời hạn, mục đích, trạng thái thu hồi và bằng chứng sở hữu khóa.
- Phát hiện mapping thiếu, mơ hồ, sai namespace hoặc principal đã bị vô hiệu hóa.
- Phân tích quyết định từ chối theo vai trò, hành động, tài nguyên và ngữ cảnh.
- Thu thập bằng chứng an toàn mà không làm lộ khóa riêng, token hoặc dữ liệu nhạy cảm.
- Xây dựng quy trình xử lý sự cố và ma trận kiểm thử theo từng lớp.

## 1. Mô hình các lớp xử lý

Một yêu cầu xác thực bằng chứng chỉ thường đi qua các lớp sau. Trình tự chính xác có thể thay đổi theo kiến trúc, nhưng mô hình này giúp định vị lỗi.

~~~text
Ứng dụng tạo yêu cầu kết nối
          |
          v
1. DNS, định tuyến, TCP và firewall
          |
          v
2. Thương lượng TLS và trao đổi thông điệp
          |
          v
3. Xác minh chứng chỉ và bằng chứng khóa
          |
          v
4. Ánh xạ danh tính sang principal
          |
          v
5. Kiểm tra trạng thái principal
          |
          v
6. Authorization theo hành động/tài nguyên
          |
          v
Xử lý yêu cầu ứng dụng
~~~

| Lớp | Câu hỏi chẩn đoán | Ví dụ lỗi |
|---|---|---|
| Mạng | Hai đầu có thể thiết lập kết nối tới đúng endpoint không? | DNS sai, timeout, route hoặc firewall chặn |
| Bắt tay TLS | Hai bên có thương lượng được phiên và hoàn tất handshake không? | Phiên bản hoặc cipher không tương thích, SNI sai, thiếu client certificate |
| Xác minh | Chứng chỉ và bằng chứng mật mã có đáp ứng trust policy không? | CA không được tin, sai tên, hết hạn, revoked, chữ ký không hợp lệ |
| Ánh xạ | Danh tính đã xác minh có tương ứng duy nhất với principal được quản lý không? | Không tìm thấy mapping, mapping trùng, sai namespace |
| Trạng thái principal | Tài khoản hoặc workload còn được phép hoạt động không? | Locked, disabled, suspended, terminated |
| Phân quyền | Principal có quyền cho hành động trên tài nguyên trong ngữ cảnh này không? | Thiếu role, sai tenant, policy deny |

Không nên dùng một thông báo tổng quát như “certificate error” cho mọi trường hợp. Cần xác định lớp đầu tiên thất bại và kiểm tra các lớp phía sau chỉ khi lớp trước đã đạt.

## 2. Phân biệt lỗi mạng với lỗi TLS

### Lỗi mạng

Lỗi mạng xảy ra trước khi hai đầu có thể trao đổi đầy đủ thông điệp TLS. Các dấu hiệu thường gặp:

- Không phân giải được tên máy chủ.
- Kết nối tới địa chỉ hoặc cổng đích bị từ chối.
- Kết nối hết thời gian chờ.
- Đường định tuyến không tồn tại hoặc gói tin bị chặn.
- Proxy, firewall hoặc load balancer không chuyển tiếp kết nối.
- Endpoint không lắng nghe tại địa chỉ/cổng dự kiến.

Trong trường hợp này, chưa thể kết luận chứng chỉ hợp lệ hay không vì quá trình xác minh chứng chỉ có thể chưa bắt đầu.

### Lỗi TLS

Lỗi TLS xảy ra khi kết nối mạng đã tới được peer nhưng hai bên không hoàn tất được quá trình bắt tay. Có thể gặp:

- Không có phiên bản TLS chung được chấp nhận.
- Không có nhóm trao đổi khóa hoặc chữ ký tương thích.
- Server chọn chứng chỉ không phù hợp.
- Client yêu cầu chứng chỉ nhưng peer không gửi.
- Một bên gửi TLS alert và đóng kết nối.
- Thiết bị trung gian làm thay đổi hoặc chặn luồng bắt tay.

Một lỗi mạng có thể làm biểu hiện bên ngoài giống lỗi TLS, ví dụ thiết bị trung gian reset kết nối trong lúc bắt tay. Cần đối chiếu log ở hai đầu và quan sát thời điểm kết nối bị đóng.

### Bằng chứng tối thiểu

Để phân biệt, thu thập:

- Tên đích mà ứng dụng yêu cầu.
- Địa chỉ và cổng đích thực tế.
- Thời điểm lỗi và thời lượng trước khi thất bại.
- Kết quả DNS và trạng thái kết nối TCP.
- Endpoint hoặc proxy đã nhận kết nối.
- Phiên bản TLS và giai đoạn bắt tay nếu có.
- Mã lỗi hoặc TLS alert từ từng phía.
- Request ID hoặc connection ID để ghép log.

Không bắt đầu bằng việc thay chứng chỉ khi chưa có bằng chứng rằng peer đã gửi chứng chỉ và bước xác minh đã được thực hiện.

## 3. Phân loại lỗi mạng

### DNS và tên đích

Tên đích sai hoặc DNS trả về địa chỉ không mong đợi có thể khiến client kết nối tới sai endpoint. Hãy kiểm tra tên mà ứng dụng yêu cầu, kết quả phân giải theo từng resolver và cấu hình split-horizon DNS nếu có.

DNS phân giải thành công không chứng minh máy chủ là đúng. Client vẫn phải xác minh hostname trong chứng chỉ. Ngược lại, chứng chỉ đúng tên không giúp kết nối thành công nếu DNS hoặc định tuyến không đưa client tới endpoint.

### TCP, cổng và firewall

Nếu kết nối TCP không thiết lập được, kiểm tra:

- Máy chủ có lắng nghe đúng địa chỉ và cổng không?
- Firewall ở client, server hoặc mạng trung gian có cho phép luồng không?
- Load balancer có listener và pool backend phù hợp không?
- Có giới hạn kết nối, rate limit hoặc cơ chế bảo vệ đang chặn không?
- Endpoint có đang khởi động lại hoặc quá tải không?

Phân biệt connection refused với timeout. Connection refused thường cho thấy endpoint có thể trả lời nhưng không có listener hoặc chủ động từ chối; timeout có thể do gói tin bị lọc, route lỗi, endpoint không phản hồi hoặc quá tải. Đây là dấu hiệu định hướng, không phải bằng chứng duy nhất về nguyên nhân.

### Proxy và nhiều chặng

Nếu kết nối đi qua proxy, load balancer hoặc gateway, xác định TLS kết thúc ở đâu. Client có thể thiết lập TCP tới proxy nhưng proxy không kết nối được backend. Khi đó, lỗi nằm ở chặng upstream dù kết nối client-facing đã thành công.

Ghi nhận riêng trạng thái:

- Client tới proxy.
- Proxy tới backend.
- Backend phản hồi về proxy.
- Proxy trả kết quả cho client.

Không gộp mọi lỗi upstream thành lỗi chứng chỉ client-facing.

## 4. Phân loại lỗi bắt tay TLS

Khi mạng đã kết nối, cần xác định bắt tay thất bại ở giai đoạn nào và peer nào gửi alert.

### Không tương thích phiên bản hoặc thuật toán

Client và server phải có tập phiên bản, nhóm trao đổi khóa và chữ ký giao nhau phù hợp với chính sách. Lỗi có thể xuất hiện khi:

- Client chỉ cho phép phiên bản mà server không hỗ trợ.
- Server chỉ cho phép phiên bản cũ đã bị client cấm.
- Chứng chỉ dùng loại khóa hoặc thuật toán chữ ký không phù hợp với scheme được thương lượng.
- Tham số khóa hoặc chữ ký nằm ngoài chính sách.
- Cấu hình cipher suite bị giới hạn quá mức hoặc khác nhau giữa các node.

Không nên khắc phục bằng cách bật lại thuật toán yếu hoặc phiên bản lỗi thời mà không đánh giá rủi ro. Trước hết, xác định khả năng của hai phía và cấu hình nào đang được áp dụng.

### SNI và lựa chọn chứng chỉ

Server Name Indication (SNI) có thể giúp server chọn chứng chỉ hoặc virtual host phù hợp. Nếu client gửi SNI sai, server có thể trả chứng chỉ của hostname khác hoặc không tìm được cấu hình listener.

Cần kiểm tra:
- Tên đích ứng dụng yêu cầu.
- SNI thực tế trong ClientHello nếu quan sát được.
- Listener hoặc virtual host đã chọn.
- Chứng chỉ server thực sự trình bày.
- Quy tắc xử lý khi SNI không được hỗ trợ hoặc không khớp.

SNI là dữ liệu hỗ trợ định tuyến/chọn chứng chỉ, không thay thế hostname verification ở client.

### Client certificate và mTLS

Trong mTLS, server có thể yêu cầu client trình bày chứng chỉ. Lỗi có thể do:

- Client không có chứng chỉ phù hợp.
- Client không gửi chứng chỉ dù server yêu cầu.
- Client gửi chứng chỉ từ CA không được server tin.
- Chứng chỉ client sai mục đích hoặc hết hạn.
- Server không xây dựng được đường dẫn.
- Client không thể sử dụng khóa riêng để tạo bằng chứng bắt tay.

Cần xác định bên nào đang xác minh bên nào. Một lỗi client certificate ở phía server khác với lỗi server certificate ở phía client.

### TLS alert và log

TLS alert có thể cho biết peer từ chối vì phiên bản, chứng chỉ, chữ ký, yêu cầu xác thực hoặc lỗi giao thức. Tuy nhiên, alert không phải lúc nào cũng mô tả đầy đủ nguyên nhân gốc. Kết hợp nó với log cấu hình, thông điệp trước đó và thời điểm thất bại.

Không bật chế độ debug có thể ghi toàn bộ dữ liệu nhạy cảm trong môi trường sản xuất nếu chưa đánh giá. Dùng mức log tối thiểu cần thiết và giới hạn thời gian thu thập.

## 5. Phân loại lỗi xác minh chứng chỉ

Nếu bắt tay đã đi tới bước xác minh chứng chỉ, kiểm tra từng điều kiện độc lập. Một chứng chỉ có thể vượt qua một số kiểm tra nhưng thất bại ở điều kiện khác.

### Đường dẫn và trust anchor

Các nguyên nhân thường gặp:

- Issuer không nằm trong trust domain được chấp nhận.
- Thiếu chứng chỉ CA trung gian.
- Chữ ký của chứng chỉ không xác minh được.
- CA trung gian không có Basic Constraints hoặc Key Usage phù hợp.
- Name Constraints hoặc path length bị vi phạm.
- Trust store khác nhau giữa các node hoặc môi trường.
- Chọn đường dẫn chéo kết thúc ở trust anchor không được phép.

Cần kiểm tra toàn bộ đường dẫn và trust anchor mà ứng dụng thực sự sử dụng. Không thêm CA mới vào trust store chỉ để làm lỗi biến mất; việc thêm trust anchor là thay đổi miền tin cậy và cần được phê duyệt.

### Hostname hoặc danh tính đích

Chứng chỉ có thể được CA tin cậy ký nhưng không đại diện cho hostname hoặc định danh mà client yêu cầu.

Kiểm tra:
- Tên đích do ứng dụng cung cấp.
- SAN tương ứng trong chứng chỉ.
- Loại GeneralName phù hợp, ví dụ DNS name hoặc IP address.
- Quy tắc wildcard theo profile.
- Tên SNI và tên được dùng để xác minh.
- Tên backend dự kiến trong chặng proxy-to-backend.

Không tắt hostname verification để khắc phục mismatch. Cần sửa tên đích, cấu hình chọn chứng chỉ hoặc cấp chứng chỉ đúng danh tính.

### Thời hạn và đồng hồ

Kiểm tra notBefore và notAfter của mọi chứng chỉ trong đường dẫn theo thời gian đáng tin. Đồng hồ sai có thể khiến chứng chỉ hợp lệ bị coi là chưa có hiệu lực hoặc đã hết hạn.

Đối chiếu thời gian trên client, server, proxy và hệ thống CA. Kiểm tra múi giờ, đồng bộ thời gian và sai lệch đồng hồ. Không kéo dài thời hạn chấp nhận chỉ để né lỗi đồng hồ.

### Key Usage, EKU và profile

Chứng chỉ cần phù hợp vai trò hiện tại:

- Chứng chỉ server phải đáp ứng profile xác thực máy chủ.
- Chứng chỉ client phải đáp ứng profile xác thực client nếu được yêu cầu.
- Key Usage phải phù hợp với thao tác mật mã.
- EKU phải phù hợp mục đích.
- Certificate Policies và các ràng buộc khác phải được áp dụng nếu chính sách yêu cầu.

Chứng chỉ có chữ ký hợp lệ nhưng EKU sai không nên được chấp nhận cho vai trò hiện tại.

### Trạng thái thu hồi

Nếu CRL hoặc OCSP báo revoked, chứng chỉ phải bị từ chối theo chính sách. Nếu trạng thái unknown hoặc không truy cập được nguồn trạng thái, đây là vấn đề trạng thái không xác định hoặc lỗi dịch vụ; không được tự đổi thành good.

Kiểm tra:
- Nguồn trạng thái đúng issuer và chứng chỉ.
- Thời gian cập nhật và độ mới.
- Chữ ký CRL/OCSP.
- Quyền của responder.
- Cache và thời hạn cache.
- Chính sách khi responder không khả dụng.

### Chữ ký và bằng chứng sở hữu khóa

Nếu chữ ký chứng chỉ hoặc chữ ký trong bắt tay không xác minh được, cần phân biệt lỗi khóa, thuật toán, dữ liệu ký và chứng chỉ. Chứng chỉ công khai không chứa khóa riêng; peer cần chứng minh có khả năng sử dụng khóa riêng tương ứng trong phiên.

Không yêu cầu người vận hành gửi khóa riêng để chẩn đoán. Kiểm tra key identifier, cấu hình liên kết chứng chỉ-khóa và kết quả thao tác ký trong môi trường bảo vệ; không xuất vật liệu khóa.

## 6. Phân loại lỗi ánh xạ danh tính

Một chứng chỉ có thể được xác minh thành công nhưng không ánh xạ được tới principal mà ứng dụng quản lý. Đây là lỗi identity mapping, không phải lỗi PKI.

Các dạng thường gặp:

**Không có mapping.** SAN hoặc định danh không tồn tại trong registry.

**Mapping trùng.** Một định danh khớp nhiều principal. Hệ thống không được chọn ngẫu nhiên hoặc chọn bản ghi có quyền cao nhất.

**Sai namespace hoặc trust domain.** Giá trị định danh giống nhau nhưng issuer hoặc miền quản trị khác.

**Sai kiểu định danh.** Ứng dụng mong URI workload nhưng mapping lại dùng DNS name hoặc Subject không tương thích.

**Principal không tồn tại.** Bản ghi đã bị xóa hoặc chưa được đồng bộ.

**Principal đã bị vô hiệu hóa.** Tài khoản locked, disabled, suspended hoặc terminated.

**Định danh bị tái sử dụng.** Email hoặc tên hiển thị cũ được gán cho chủ thể mới, làm chứng chỉ cũ có thể bị ánh xạ nhầm.

### Kiểm tra mapping an toàn

Dùng khóa ánh xạ có cấu trúc, kết hợp các thành phần cần thiết:

~~~text
trust-domain
issuer hoặc profile phát hành
kiểu định danh
giá trị định danh chuẩn hóa
loại principal
~~~

Không dùng so khớp chuỗi con, wildcard rộng hoặc Subject hiển thị đơn lẻ cho principal đặc quyền. Kiểm tra registry có đúng một bản ghi phù hợp và nguồn dữ liệu có thẩm quyền.

Khi mapping thất bại, ghi nhận rõ là không tìm thấy, trùng lặp, sai miền hay principal đã bị vô hiệu hóa. Không tự tạo tài khoản hoặc tự gán role từ nội dung chứng chỉ.

## 7. Phân loại lỗi trạng thái principal và phân quyền

Sau khi mapping thành công, hệ thống cần kiểm tra principal còn được phép hoạt động và có quyền cho yêu cầu hiện tại hay không.

### Lỗi trạng thái principal

Ví dụ:
- Tài khoản bị khóa hoặc disabled.
- Người dùng đã rời tổ chức.
- Thiết bị bị cách ly hoặc không còn được quản lý.
- Workload đã bị hủy hoặc chuyển môi trường.
- Đối tác hết hiệu lực.
- Principal bị đánh dấu rủi ro hoặc bị chặn theo chính sách.

Chứng chỉ còn hạn không làm principal đã bị khóa trở lại active. Nếu nguồn trạng thái không khả dụng, cần áp dụng chính sách cho trạng thái không xác định, đặc biệt với hành động đặc quyền.

### Lỗi authorization

Principal active vẫn có thể bị từ chối vì:
- Không có role phù hợp.
- Role không cho phép hành động.
- Tài nguyên thuộc tenant hoặc scope khác.
- Điều kiện ABAC không đạt.
- Yêu cầu nằm ngoài thời gian hoặc môi trường được phép.
- Quyền tạm thời đã hết hạn.
- Có quy tắc phân tách nhiệm vụ hoặc xung đột vai trò.

Ví dụ, một workload được xác thực bằng mTLS và ánh xạ đúng principal nhưng chỉ có quyền đọc báo cáo. Khi gọi API xóa dữ liệu, kết quả đúng là authorization deny. Không nên sửa chứng chỉ hoặc trust store để xử lý lỗi thiếu quyền.

### Phân biệt deny với lỗi hệ thống chính sách

Một quyết định deny có thể là kết quả hợp lệ của policy. Ngược lại, authorization service timeout hoặc không tải được policy là lỗi vận hành. Log và metric cần phân biệt:

- Policy đã được đánh giá và từ chối.
- Không thể đánh giá vì thiếu thuộc tính.
- Không thể truy cập nguồn policy.
- Principal không tồn tại hoặc bị khóa.
- Lỗi nội bộ của điểm thực thi.

Không tự động cho phép khi policy service không khả dụng, trừ khi có chính sách dự phòng cụ thể được phê duyệt và giới hạn.

## 8. Bảng triệu chứng và hướng kiểm tra

| Triệu chứng quan sát | Lớp có khả năng liên quan | Bằng chứng cần kiểm tra |
|---|---|---|
| Không phân giải được hostname | DNS/mạng | Kết quả resolver, cấu hình DNS, tên đích |
| Connection refused | TCP/listener | Listener, port, firewall, trạng thái endpoint |
| Timeout trước khi có TLS alert | Mạng hoặc endpoint | Route, firewall, load balancer, tải hệ thống |
| TCP thành công nhưng handshake không có phiên bản chung | TLS negotiation | ClientHello, ServerHello, phiên bản và policy |
| Server trình bày chứng chỉ không đúng hostname | Chọn chứng chỉ hoặc xác minh danh tính | SNI, virtual host, SAN và tên đích |
| Client certificate required | mTLS handshake | Server có yêu cầu client cert không, client có gửi không |
| Unknown CA hoặc unable to build chain | Path validation | Trust store, intermediate, issuer và đường dẫn |
| Hostname mismatch | Identity verification | Tên ứng dụng yêu cầu và SAN |
| Certificate expired/not yet valid | Validity/time | notBefore, notAfter, đồng hồ các hệ thống |
| Revoked hoặc OCSP status không xác định | Revocation | CRL/OCSP, CertID, độ mới, chữ ký responder |
| Signature verification failed | Chữ ký/khóa | Thuật toán, public key, key pair và transcript |
| TLS thành công nhưng không tìm thấy principal | Mapping | SAN, namespace, registry và issuer |
| Một chứng chỉ khớp nhiều principal | Mapping | Quy tắc chuẩn hóa, dữ liệu trùng |
| Principal locked/disabled | Trạng thái tài khoản | Nguồn danh tính có thẩm quyền và thời điểm cập nhật |
| 403 hoặc policy deny | Authorization | Principal, role, action, resource, scope và policy version |
| Authorization service timeout | Hạ tầng policy | Tình trạng dịch vụ, cache và chính sách fail behavior |
| Một node thành công, node khác thất bại | Cấu hình không đồng nhất | Chứng chỉ, trust bundle, clock và policy từng node |

Các mã HTTP hoặc thông báo từ ứng dụng chỉ là dấu hiệu. Ví dụ 401 và 403 có ý nghĩa khác nhau theo ứng dụng; không được kết luận lớp lỗi chỉ dựa vào mã trạng thái mà không đối chiếu log xác thực và policy.

## 9. Quy trình chẩn đoán theo thứ tự

Một quy trình có thể áp dụng cho sự cố mới:

1. **Ghi lại yêu cầu thất bại.** Lấy thời điểm, request ID, client, hostname, cổng, môi trường và hành động.
2. **Xác định endpoint.** Kiểm tra DNS, địa chỉ đích, listener và các proxy/chặng liên quan.
3. **Kiểm tra kết nối mạng.** Xác nhận TCP có thiết lập được không và chặng nào timeout hoặc reset.
4. **Xác định giai đoạn TLS.** Xem handshake bắt đầu, peer gửi chứng chỉ hay chưa, alert nào xuất hiện.
5. **Xác minh chứng chỉ.** Kiểm tra chain, trust anchor, hostname, thời hạn, mục đích, thuật toán và trạng thái thu hồi.
6. **Kiểm tra bằng chứng khóa.** Xác nhận peer có thể sử dụng khóa riêng tương ứng và chữ ký bắt tay hợp lệ.
7. **Kiểm tra mapping.** Chuẩn hóa định danh và xác nhận ánh xạ duy nhất tới principal.
8. **Kiểm tra trạng thái principal.** Xác minh active/locked/disabled từ nguồn có thẩm quyền.
9. **Kiểm tra authorization.** Xác định role, action, resource, tenant, context và policy version.
10. **Đối chiếu các điểm thực thi.** So sánh gateway, proxy, backend và node khác để phát hiện cấu hình không đồng nhất.
11. **Áp dụng sửa chữa đúng lớp.** Thay đổi tối thiểu, có phê duyệt nếu ảnh hưởng trust hoặc quyền.
12. **Kiểm thử hồi quy.** Xác nhận ca lỗi đã được xử lý và các kiểm soát bảo mật khác vẫn hoạt động.

Nếu một lớp đã thất bại, ghi nhận lỗi đó trước khi tiếp tục. Không cần thay đổi các lớp sau để khắc phục lỗi ở lớp trước.

## 10. Thu thập bằng chứng và log an toàn

Chẩn đoán hiệu quả cần liên kết sự kiện ở client, proxy, CA, identity registry và backend. Dữ liệu nên đủ để truy vết nhưng không làm lộ bí mật.

### Trường log hữu ích

- Timestamp đồng bộ và timezone.
- Request ID, trace ID hoặc connection ID.
- Danh tính client và server theo định danh đã chuẩn hóa.
- Phiên bản TLS và kết quả handshake.
- Issuer, serial number hoặc fingerprint chứng chỉ.
- Kết quả xác minh chain, hostname, EKU và trạng thái thu hồi.
- Principal ID sau mapping, nếu có.
- Trạng thái principal tại thời điểm quyết định.
- Policy version, action, resource và scope.
- Quyết định allow/deny và mã lý do.
- Điểm thực thi và node xử lý yêu cầu.

### Dữ liệu không nên ghi

- Khóa riêng hoặc bản sao keystore chứa khóa riêng.
- Bí mật phiên TLS.
- Mật khẩu, token nguyên vẹn, refresh token hoặc cookie phiên.
- Toàn bộ nội dung request/response nếu có dữ liệu cá nhân hoặc bí mật nghiệp vụ.
- Thông tin xác thực có thể dùng lại.

Nếu cần điều tra chứng chỉ, fingerprint, issuer và serial number thường đủ để nhận diện bản chứng chỉ mà không cần xuất khóa riêng. Nếu cần phân tích handshake, dùng công cụ và chế độ thu thập được phê duyệt; bảo vệ file capture như dữ liệu nhạy cảm và xóa theo chính sách lưu giữ.

### Tương quan thời gian

Đồng bộ thời gian giữa client, server, proxy, CA, OCSP responder, directory và authorization service. Nếu đồng hồ sai, có thể khó xác định chứng chỉ hết hạn, trạng thái thu hồi, sự kiện khóa tài khoản hoặc thứ tự cập nhật cache.

## 11. Chẩn đoán khi có proxy hoặc nhiều chặng TLS

Một yêu cầu có thể có nhiều phiên TLS. Ví dụ client kết nối tới edge proxy, proxy kết nối tới API gateway và gateway kết nối tới backend. Lỗi ở chặng sau có thể được trả về client dưới dạng lỗi tổng quát.

Với mỗi chặng, ghi lại:

| Chặng | TLS client | TLS server | Cần xác minh |
|---|---|---|---|
| Client → Edge | Client | Edge proxy | Chứng chỉ edge, hostname và trust chain |
| Edge → Gateway | Edge proxy | API gateway | Chứng chỉ gateway; có thể mTLS |
| Gateway → Backend | API gateway | Backend service | Chứng chỉ backend, hostname và có thể mTLS |
| Backend → dịch vụ phụ thuộc | Backend | Dịch vụ phụ thuộc | Trust domain và danh tính peer tương ứng |

Không giả định client đã xác minh backend chỉ vì TLS phía client thành công. Cũng không coi mTLS giữa proxy và backend là xác thực người dùng cuối.

Nếu proxy termination rồi re-encryption, cần kiểm tra log cả hai phiên. Nếu passthrough, proxy có thể không nhìn thấy chứng chỉ hoặc lỗi xác minh bên trong phiên TLS. Phải xác định chế độ thực tế trước khi diễn giải log.

## 12. Sửa lỗi mà không làm suy yếu bảo mật

Một số cách sửa nhanh có thể khiến lỗi biến mất nhưng mở rộng miền tin cậy hoặc bỏ qua xác thực. Tránh các biện pháp sau:

- Tắt xác minh chứng chỉ hoặc hostname.
- Chấp nhận mọi CA hoặc thêm CA không được phê duyệt.
- Bỏ qua lỗi hết hạn hoặc trạng thái thu hồi.
- Chuyển từ TLS sang plaintext khi upstream lỗi.
- Chấp nhận mọi client certificate trong mTLS.
- Ánh xạ principal bằng chuỗi con hoặc email không ổn định.
- Gán role mặc định rộng khi mapping thất bại.
- Cho phép mọi yêu cầu khi authorization service timeout.
- Kéo dài cache trạng thái active vô hạn.
- Ghi khóa riêng hoặc token vào log để tiện điều tra.

Thay vào đó, sửa đúng nguyên nhân:

- DNS hoặc route sai: sửa tên, record hoặc định tuyến.
- Listener sai: sửa cấu hình endpoint và kiểm tra lại từng node.
- TLS không tương thích: điều chỉnh phiên bản và thuật toán trong phạm vi chính sách được chấp nhận.
- Thiếu intermediate: triển khai đúng chuỗi chứng chỉ.
- Hostname mismatch: cấp/chọn chứng chỉ đúng SAN hoặc sửa tên đích.
- Sai EKU: cấp chứng chỉ theo đúng profile.
- Revoked: thay chứng chỉ và xử lý khóa theo quy trình.
- Mapping sai: sửa registry từ nguồn có thẩm quyền.
- Principal locked: xử lý trạng thái tài khoản theo quy trình quản trị; không bỏ qua kiểm tra.
- Policy deny: yêu cầu phê duyệt quyền phù hợp, không tự cấp quyền để làm yêu cầu thành công.

Mọi thay đổi trust anchor, CA, profile, role hoặc policy cần có chủ sở hữu, lý do, phạm vi, thời hạn và dấu vết kiểm toán.

## 13. Tình huống thực tế

### Tình huống A: ứng dụng báo lỗi chứng chỉ nhưng thực tế là DNS

Một client truy cập hostname cũ. DNS trả về địa chỉ của hệ thống khác, nơi không có listener TLS tương ứng. Ứng dụng hiển thị thông báo chung về kết nối bảo mật.

Phân tích: kiểm tra DNS và endpoint trước. Nếu chưa có chứng chỉ được trình bày, chưa có cơ sở kết luận trust chain sai. Sửa tên đích hoặc DNS theo cấu hình được quản trị.

### Tình huống B: TLS handshake thành công ở edge nhưng lỗi ở backend

Client xác minh chứng chỉ edge thành công. Edge giải mã yêu cầu rồi kết nối tới backend bằng TLS, nhưng backend trình bày chứng chỉ không khớp hostname upstream.

Phân tích: lỗi thuộc xác minh chứng chỉ backend ở chặng edge-to-backend. Giữ xác minh hostname; sửa chứng chỉ hoặc cấu hình danh tính upstream.

### Tình huống C: chứng chỉ hợp lệ nhưng không tìm thấy principal

Một workload trình bày chứng chỉ có URI SAN mới. PKI validation thành công nhưng registry chưa có bản ghi mapping cho URI đó.

Phân tích: đây là lỗi mapping, không phải lỗi CA. Kiểm tra quy trình đăng ký workload và nguồn có thẩm quyền. Không tự tạo principal hoặc cấp role từ yêu cầu chưa xác minh.

### Tình huống D: mTLS thành công nhưng tài khoản bị khóa

Client certificate được xác minh thành công và mapping trỏ tới một tài khoản đã bị locked. Một dịch vụ chỉ kiểm tra chứng chỉ vẫn cho kết nối.

Phân tích: thêm kiểm tra trạng thái principal và đồng bộ quy trình khóa tài khoản, thu hồi chứng chỉ, token và phiên theo chính sách. Không nhầm mTLS success với authorization success.

### Tình huống E: principal active nhưng yêu cầu bị từ chối

Một workload active có role reader, nhưng gọi thao tác write trên tài nguyên thuộc tenant khác.

Phân tích: đây là policy deny hợp lệ. Kiểm tra action, resource, scope và tenant; không sửa chứng chỉ hoặc trust store. Chỉ cấp quyền nếu có nhu cầu nghiệp vụ được phê duyệt.

### Tình huống F: chỉ một node trong cụm thất bại

Một số node có trust bundle mới, node khác vẫn dùng CA cũ. Client kết nối ngẫu nhiên nên lỗi xuất hiện không ổn định.

Phân tích: so sánh trust bundle, chứng chỉ, đồng hồ và policy version trên từng node. Triển khai đồng nhất và xác minh toàn cụm, không nới lỏng trust trên mọi node.

## 14. Ma trận kiểm thử phân loại lỗi

| Ca kiểm thử | Thiết lập | Lớp cần nhận diện | Kết quả mong đợi |
|---|---|---|---|
| DNS không phân giải | Tên đích không có record hợp lệ | Mạng/DNS | Báo lỗi phân giải; không báo lỗi chứng chỉ |
| TCP timeout | Firewall hoặc route chặn kết nối | Mạng | Phân loại timeout trước TLS |
| Listener đóng | Endpoint không lắng nghe cổng | Mạng/TCP | Phân biệt refused với TLS alert |
| Không có phiên bản TLS chung | Client/server policy không giao nhau | Bắt tay | Handshake thất bại với nguyên nhân thương lượng |
| SNI sai | Server chọn virtual host hoặc chứng chỉ khác | Bắt tay/chọn chứng chỉ | Phát hiện tên và listener không khớp |
| Thiếu client certificate | Server yêu cầu mTLS, client không gửi | Bắt tay/xác thực client | Handshake bị từ chối |
| CA không được tin | Chain kết thúc ngoài trust store | Xác minh | Từ chối path |
| Thiếu intermediate | Không xây dựng được đường dẫn | Xác minh | Phân biệt thiếu issuer với CA không tin |
| Hostname mismatch | SAN không khớp tên đích | Xác minh danh tính | Từ chối, không tắt hostname verification |
| Chứng chỉ hết hạn | notAfter đã qua | Xác minh thời hạn | Từ chối |
| Đồng hồ sai | Client/server có thời gian lệch | Xác minh thời hạn | Phát hiện sai lệch và sửa đồng bộ |
| EKU sai | Chứng chỉ không cho phép mục đích yêu cầu | Xác minh mục đích | Từ chối |
| Chứng chỉ revoked | CRL/OCSP báo thu hồi | Xác minh trạng thái | Từ chối |
| OCSP unknown | Responder không xác định trạng thái | Trạng thái thu hồi | Không coi unknown là good |
| Chữ ký bắt tay sai | Peer không chứng minh được khóa phù hợp | Bắt tay/xác minh khóa | Handshake thất bại |
| Không có mapping | Định danh chưa có trong registry | Ánh xạ | Từ chối mapping |
| Mapping trùng | Định danh khớp nhiều principal | Ánh xạ | Từ chối mơ hồ và cảnh báo |
| Principal locked | Mapping đúng nhưng tài khoản bị khóa | Trạng thái principal | Từ chối truy cập |
| Principal active, thiếu role | Không có role cho hành động | Phân quyền | Policy deny |
| Sai tenant | Role đúng nhưng tài nguyên ngoài scope | Phân quyền | Từ chối |
| Policy service timeout | Không đánh giá được quyền | Hạ tầng authorization | Áp dụng fail behavior đã phê duyệt |
| Cache cũ | Node giữ trạng thái hoặc role cũ | Mapping/trạng thái/quyền | Invalidation hoặc hết hạn trong giới hạn |
| Node không đồng nhất | Trust bundle hoặc policy version khác nhau | Vận hành/cấu hình | Phát hiện và chuẩn hóa cấu hình |
| Backend TLS lỗi | Edge TLS thành công, upstream TLS thất bại | Chặng TLS phía sau | Ghi nhận đúng chặng lỗi |
| Bypass proxy | Kết nối trực tiếp backend | Kiến trúc/chính sách | Backend vẫn thực thi xác thực và authorization |

Bộ kiểm thử cần xác minh cả mã lỗi bên ngoài lẫn nguyên nhân nội bộ. Không nên chỉ kiểm tra rằng kết nối thất bại; cần xác nhận hệ thống phân loại đúng lớp và không thực hiện fallback làm suy yếu bảo mật.

## 15. Checklist vận hành và xử lý sự cố

Khi tiếp nhận một sự cố chứng chỉ, hãy trả lời:

1. Yêu cầu thất bại ở endpoint và chặng nào?
2. DNS có trả về địa chỉ dự kiến không?
3. TCP có thiết lập được không?
4. TLS handshake đã bắt đầu và dừng ở giai đoạn nào?
5. Phiên bản TLS, thuật toán và SNI có phù hợp không?
6. Peer nào gửi chứng chỉ và bên nào đang xác minh?
7. Trust chain có kết thúc ở trust anchor được phép không?
8. Hostname, SAN, thời hạn, EKU và Key Usage có đạt không?
9. Trạng thái thu hồi có mới và được xác minh không?
10. Bằng chứng sở hữu khóa có hợp lệ không?
11. Chứng chỉ ánh xạ tới đúng một principal không?
12. Principal có active và còn được phép sử dụng chứng chỉ không?
13. Role, action, resource, tenant và context có đáp ứng policy không?
14. Cache, token hoặc phiên cũ có giữ trạng thái trước đó không?
15. Proxy hoặc node nào có cấu hình khác biệt?
16. Log có đủ request ID, timestamp và policy version mà không chứa bí mật không?
17. Biện pháp sửa lỗi có giữ nguyên xác minh chứng chỉ và mặc định từ chối không?
18. Có kiểm thử hồi quy cho các lớp liên quan sau khi sửa không?

## Kết luận

Lỗi trong xác thực bằng chứng chỉ cần được phân loại theo lớp: mạng, bắt tay TLS, xác minh chứng chỉ, ánh xạ danh tính, trạng thái principal và phân quyền. Lỗi mạng có thể xảy ra trước khi chứng chỉ được trao đổi; lỗi bắt tay liên quan thương lượng giao thức hoặc xác thực peer; lỗi xác minh liên quan trust chain, hostname, thời hạn, mục đích, trạng thái và bằng chứng khóa; lỗi mapping liên quan việc tìm principal; lỗi authorization liên quan quyền trên hành động và tài nguyên.

Quy trình chẩn đoán hiệu quả bắt đầu từ endpoint và kết nối, xác định giai đoạn TLS, kiểm tra chứng chỉ, sau đó mới kiểm tra mapping, trạng thái tài khoản và policy. Log cần liên kết được các chặng và quyết định nhưng không làm lộ khóa riêng, token hoặc dữ liệu nhạy cảm. Sửa đúng lớp, giữ xác minh đầy đủ, mặc định từ chối khi không đủ bằng chứng và kiểm thử hồi quy giúp khôi phục dịch vụ mà không mở rộng miền tin cậy ngoài ý muốn.
