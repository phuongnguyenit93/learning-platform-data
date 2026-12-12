# Chứng chỉ trong truy cập mạng EAP-TLS và VPN

Chứng chỉ số được dùng để xác thực thiết bị, người dùng hoặc dịch vụ khi chúng tham gia một mạng được kiểm soát. Hai ứng dụng phổ biến là truy cập mạng bằng EAP-TLS trong kiến trúc IEEE 802.1X và truy cập từ xa hoặc kết nối site-to-site qua VPN. Trong cả hai trường hợp, chứng chỉ liên kết khóa công khai với một danh tính theo chính sách của CA; bên xác minh kiểm tra chuỗi tin cậy và yêu cầu bằng chứng bên kết nối kiểm soát khóa riêng tương ứng.

EAP-TLS là một phương thức EAP dùng TLS để xác thực hai chiều trong các môi trường như mạng Ethernet hoặc Wi-Fi có kiểm soát truy cập. VPN là một nhóm giải pháp rộng hơn: VPN dựa trên TLS có thể dùng xác thực chứng chỉ trong bắt tay TLS, còn VPN IPsec thường dùng IKEv2 và thông điệp xác thực của IKE để xác minh chứng chỉ. IKEv2 cũng có thể dùng EAP làm phương thức xác thực trong một số cấu hình, nhưng không phải mọi VPN đều sử dụng EAP-TLS.

Triển khai an toàn cần phối hợp CA, hồ sơ chứng chỉ, bảo vệ khóa riêng, máy chủ xác thực, chính sách cấp quyền mạng, kiểm tra thu hồi và vận hành vòng đời. Chứng chỉ hợp lệ xác minh danh tính theo phạm vi được cấp; chính sách mạng vẫn quyết định thiết bị hoặc người dùng được truy cập những tài nguyên nào.

Bài học trình bày các nguyên tắc bảo mật mạng và PKI tổng quát, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Các vai trò trong truy cập mạng dùng chứng chỉ

Một kiến trúc truy cập mạng có kiểm soát thường có các thành phần:

| Thành phần | Vai trò |
| --- | --- |
| Supplicant hoặc VPN client | Thiết bị/người dùng yêu cầu kết nối và trình chứng chỉ khi được yêu cầu. |
| Authenticator hoặc VPN gateway | Điểm kiểm soát kết nối; chuyển tiếp hoặc thực hiện trao đổi xác thực và áp dụng kết quả truy cập. |
| Authentication server | Xác minh chứng chỉ, bằng chứng khóa và chính sách danh tính; thường tích hợp với hệ thống AAA. |
| Certificate Authority (CA) | Phát hành, gia hạn và thu hồi chứng chỉ theo profile và quy trình xác minh danh tính. |
| Trust store | Tập điểm neo tin cậy được bên xác minh quản lý. |
| Identity registry / directory | Liên kết định danh đã xác minh với người dùng, thiết bị, workload, tổ chức hoặc nhóm. |
| Policy decision point | Quyết định quyền truy cập dựa trên danh tính và ngữ cảnh. |

Trong 802.1X, authenticator thường là switch hoặc access point. Nó kiểm soát cổng mạng và chuyển các thông điệp EAP giữa supplicant và máy chủ xác thực. Máy chủ xác thực thường thực hiện kiểm tra chứng chỉ; authenticator nhận kết quả và thông tin khóa cần thiết qua kênh AAA được bảo vệ. Một số kiến trúc có thể tích hợp các vai trò, nhưng ranh giới trách nhiệm cần được xác định rõ.

VPN gateway thường vừa kết thúc giao thức VPN vừa thực hiện hoặc ủy quyền xác thực. Nó có thể liên hệ dịch vụ danh tính, CA, CRL/OCSP responder hoặc hệ thống chính sách để đưa ra quyết định.

## 2. EAP-TLS trong IEEE 802.1X

IEEE 802.1X kiểm soát quyền truy cập vào một cổng mạng trước khi cho phép lưu lượng thông thường đi qua. EAP (Extensible Authentication Protocol) cung cấp khung trao đổi phương thức xác thực. EAP-TLS là một phương thức trong đó hai bên dùng bắt tay TLS để xác thực bằng chứng chỉ.

Các vai trò điển hình:

- **Supplicant:** thiết bị đầu cuối hoặc phần mềm yêu cầu truy cập mạng.
- **Authenticator:** switch hoặc access point kiểm soát cổng truy cập.
- **Authentication server:** thường là máy chủ AAA xác minh danh tính và quyết định kết quả xác thực.

Trong triển khai phổ biến, supplicant trao đổi EAP với authenticator; authenticator chuyển tiếp thông điệp EAP đến máy chủ xác thực qua giao thức AAA, thường là RADIUS. Máy chủ xác thực và supplicant thực hiện EAP-TLS logic xuyên qua authenticator.

### 2.1. Luồng xác thực EAP-TLS khái quát

```text
Supplicant                 Authenticator                 Authentication Server
    |                            |                                  |
    |---- yêu cầu truy cập ----->|                                  |
    |<--- EAP Request/Identity --|                                  |
    |---- EAP Response/Identity>|---- chuyển tiếp EAP ------------>|
    |                            |                                  |
    |<======= EAP-TLS / TLS handshake qua authenticator ==========>|
    |                            |                                  |
    |  kiểm tra chứng chỉ server |<---- xác minh client cert -------|
    |  và chứng minh khóa riêng  |      và proof of possession     |
    |                            |                                  |
    |<----------- kết quả EAP thành công hoặc thất bại --------------|
    |                            |                                  |
    |<--- quyền truy cập theo chính sách / cấu hình cổng ------------|
```

Sơ đồ thể hiện luồng logic; chi tiết thông điệp, phân mảnh và vận chuyển phụ thuộc phiên bản EAP-TLS, TLS và giao thức AAA.

### 2.2. Xác thực hai chiều

EAP-TLS hỗ trợ xác thực dựa trên chứng chỉ ở cả hai phía:

1. Supplicant xác minh chứng chỉ của máy chủ xác thực để tránh gửi thông tin xác thực đến máy chủ giả mạo.
2. Máy chủ xác thực kiểm tra chứng chỉ máy khách để xác định thiết bị hoặc người dùng được phép yêu cầu truy cập.
3. Mỗi bên kiểm tra bằng chứng mật mã theo bắt tay TLS để xác nhận quyền kiểm soát khóa tương ứng.

Máy khách cần cấu hình trust anchor và chính sách nhận diện đúng máy chủ xác thực. Nếu máy khách chỉ chấp nhận bất kỳ chứng chỉ nào nối đến một CA rộng mà không kiểm tra danh tính máy chủ theo profile, kẻ tấn công có thể dựng máy chủ EAP giả dùng chứng chỉ từ CA được chấp nhận cho một tên khác.

Máy chủ xác thực cần xác minh chứng chỉ máy khách theo CA và profile được phép. Việc chứng chỉ nối được đến một CA đáng tin cậy chưa đủ; máy chủ còn phải ánh xạ SAN hoặc định danh được xác minh sang hồ sơ thiết bị/người dùng và quyết định quyền truy cập.

### 2.3. EAP Identity và quyền riêng tư

EAP có thể trao đổi định danh bên ngoài trước khi TLS được thiết lập. Giá trị này thường được gọi là outer identity. Nó có thể dùng để định tuyến yêu cầu đến đúng miền xác thực, nhưng không nên được xem là bằng chứng cuối cùng về danh tính.

Một triển khai có thể dùng outer identity ẩn danh hoặc ít tiết lộ thông tin, sau đó xác minh danh tính thật bằng chứng chỉ trong EAP-TLS. Cách xử lý cụ thể phụ thuộc phiên bản giao thức, cấu hình supplicant và chính sách quyền riêng tư. Không nên đưa tên người dùng, mã nhân viên hoặc dữ liệu nhạy cảm vào outer identity nếu không cần thiết.

### 2.4. Phân mảnh và truyền tải EAP-TLS

Thông điệp TLS có thể lớn hơn kích thước mà một lần trao đổi EAP hoặc liên kết mạng có thể truyền. EAP-TLS định nghĩa cách phân mảnh và ghép lại các thông điệp. Các bên cần xử lý đúng cờ phân mảnh, xác nhận và thứ tự dữ liệu.

Lỗi phân mảnh có thể gây timeout hoặc bắt tay thất bại, nhất là khi chuỗi chứng chỉ dài hoặc có nhiều extension. Không nên khắc phục bằng cách bỏ xác minh chứng chỉ hoặc giảm yêu cầu bảo mật. Cần kiểm tra giới hạn kích thước, MTU, khả năng tương thích và chuỗi chứng chỉ được gửi.

## 3. Chứng chỉ và hồ sơ phát hành cho EAP-TLS

Hồ sơ chứng chỉ cần phân biệt chứng chỉ máy chủ xác thực với chứng chỉ supplicant.

### 3.1. Chứng chỉ máy chủ xác thực

Chứng chỉ máy chủ cần đại diện đúng danh tính máy chủ EAP mà supplicant được cấu hình tin cậy. Profile thường xác định:

- SAN phù hợp với tên hoặc định danh máy chủ được cấu hình trên supplicant.
- EKU cho phép mục đích xác thực máy chủ theo chính sách, thường là `serverAuth` khi profile sử dụng EKU.
- KU cho phép thao tác mật mã mà bộ TLS và loại khóa yêu cầu.
- Chuỗi CA, thuật toán, độ mạnh khóa và thời hạn phù hợp.
- Khóa riêng được bảo vệ và chỉ dịch vụ xác thực được phép sử dụng.

Supplicant cần kiểm tra danh tính máy chủ theo cấu hình tin cậy. Không nên chỉ kiểm tra rằng chứng chỉ được ký bởi một CA có trong trust store, vì CA đó có thể cấp chứng chỉ cho nhiều hệ thống khác nhau.

### 3.2. Chứng chỉ supplicant

Chứng chỉ máy khách có thể đại diện cho thiết bị, người dùng hoặc một danh tính máy khách kết hợp. Profile cần xác định:

- SAN hoặc thuộc tính danh tính có thể ánh xạ duy nhất đến hồ sơ quản lý.
- EKU phù hợp với xác thực máy khách nếu profile sử dụng EKU, thường là `clientAuth`.
- KU phù hợp với chữ ký được dùng trong TLS.
- Thuật toán và loại khóa được chấp nhận.
- Thời hạn, chính sách gia hạn và thu hồi.
- Mức bảo vệ khóa riêng tương xứng với loại thiết bị và quyền mạng.

Không nên dùng cùng một chứng chỉ hoặc khóa riêng cho toàn bộ thiết bị. Danh tính riêng giúp thu hồi một thiết bị bị mất mà không làm ảnh hưởng toàn bộ nhóm, đồng thời hỗ trợ kiểm toán chính xác hơn.

### 3.3. Máy tính dùng chung, thiết bị cá nhân và xác thực người dùng

Chứng chỉ có thể đại diện cho thiết bị (machine authentication), người dùng (user authentication) hoặc cả hai qua các bước xác thực được thiết kế riêng. Chứng chỉ thiết bị có thể cho phép thiết bị vào một vùng mạng hạn chế trước khi người dùng đăng nhập. Sau đó, xác thực người dùng có thể bổ sung quyền theo danh tính cá nhân.

Không nên nhầm lẫn chứng chỉ thiết bị với chứng chỉ người dùng. Khi nhiều người dùng chia sẻ một thiết bị, danh tính thiết bị không xác định ai đang sử dụng nó. Ngược lại, chứng chỉ người dùng không tự chứng minh thiết bị đang ở trạng thái tuân thủ chính sách. Nếu cần cả hai điều kiện, hệ thống phải xác minh và kết hợp chúng một cách rõ ràng.

## 4. Từ xác thực EAP-TLS đến quyền truy cập mạng

Kết quả EAP-TLS cho biết xác thực mật mã có thành công hay không. Máy chủ AAA hoặc hệ thống chính sách có thể dùng danh tính đã ánh xạ để trả về quyết định truy cập cho authenticator.

Các kết quả chính sách có thể bao gồm:

- Cho phép truy cập vào mạng hoặc VLAN tiêu chuẩn.
- Đưa thiết bị vào VLAN/quyền hạn hạn chế để đăng ký, cập nhật hoặc khắc phục.
- Áp dụng ACL hoặc vai trò mạng giới hạn theo nhóm thiết bị.
- Chỉ cho phép truy cập các dịch vụ quản lý hoặc máy chủ cần thiết.
- Từ chối truy cập nếu chứng chỉ, trạng thái thiết bị hoặc danh tính không đáp ứng yêu cầu.

Một số triển khai hỗ trợ thuộc tính cấp quyền động, chẳng hạn VLAN hoặc bộ lọc lưu lượng, được máy chủ AAA gửi về authenticator. Cần xác minh authenticator hỗ trợ và áp dụng đúng các thuộc tính đó. Không nên dựa vào một thuộc tính do supplicant tự khai để quyết định VLAN hoặc quyền truy cập.

### 4.1. Xác thực không đồng nghĩa với kiểm tra tình trạng thiết bị

Chứng chỉ có thể xác minh thiết bị sở hữu một khóa đã được cấp, nhưng không tự chứng minh hệ điều hành đang cập nhật, thiết bị không bị mã độc hoặc cấu hình bảo mật còn đạt chuẩn. Nếu chính sách cần đánh giá tình trạng thiết bị, có thể kết hợp EAP-TLS với hệ thống quản lý thiết bị, kiểm tra tư thế bảo mật (posture assessment) hoặc cơ chế tuân thủ khác.

Kết quả posture phải có nguồn tin cậy, thời điểm kiểm tra và phạm vi rõ. Không nên suy ra trạng thái an toàn chỉ từ việc chứng chỉ còn hạn.

### 4.2. Bảo vệ trao đổi AAA và vật liệu khóa

Trong mô hình RADIUS, authenticator chuyển tiếp trao đổi EAP đến máy chủ xác thực. Kết quả EAP và vật liệu khóa được tạo từ quá trình xác thực có thể được chuyển đến authenticator để bảo vệ liên kết mạng. Kênh AAA giữa authenticator và máy chủ phải được bảo vệ theo cơ chế phù hợp, có xác thực peer, bảo vệ tính toàn vẹn và kiểm soát quyền truy cập.

Không ghi master secret, MSK, EMSK, TLS traffic secret hoặc khóa phiên vào log. Chỉ phân phối vật liệu khóa mà giao thức và vai trò authenticator yêu cầu; không gửi khóa riêng của chứng chỉ máy khách qua RADIUS hoặc qua kênh AAA. Khóa riêng vẫn thuộc quyền kiểm soát của supplicant.

## 5. VPN dùng chứng chỉ số

VPN tạo một kênh bảo vệ giữa máy khách và gateway hoặc giữa các gateway. Chứng chỉ có thể được dùng để xác thực một hoặc cả hai đầu. Cần xác định loại VPN vì cách dùng chứng chỉ khác nhau giữa VPN dựa trên TLS và VPN IPsec.

### 5.1. VPN dựa trên TLS

Một VPN dựa trên TLS thiết lập phiên TLS giữa VPN client và gateway. Gateway thường trình chứng chỉ máy chủ để client xác minh. Nếu bật xác thực máy khách bằng chứng chỉ, gateway yêu cầu client trình chứng chỉ và chứng minh kiểm soát khóa riêng trong bắt tay TLS.

Các bước kiểm tra tương tự xác thực TLS:

1. Client xác minh chuỗi và danh tính chứng chỉ gateway.
2. Gateway xác minh chuỗi và danh tính chứng chỉ client theo CA được phép.
3. Các bên kiểm tra bằng chứng kiểm soát khóa riêng trong bắt tay.
4. Gateway ánh xạ chứng chỉ client sang người dùng, thiết bị hoặc workload.
5. Chính sách cấp quyền xác định nhóm VPN, mạng đích, tuyến, ACL và thời hạn phiên.

Một chứng chỉ hợp lệ không nên tự động cấp quyền truy cập toàn bộ mạng nội bộ. Gateway cần áp dụng quyền tối thiểu theo danh tính và mục đích truy cập.

### 5.2. VPN IPsec với IKEv2

IPsec thường dùng IKEv2 để xác thực các peer và thương lượng khóa cho Security Association (SA). Trong xác thực bằng chứng chỉ, mỗi bên có thể gửi chứng chỉ trong thông điệp IKE_AUTH và tạo dữ liệu AUTH dựa trên chữ ký theo quy tắc IKEv2. Bên kia xác minh chứng chỉ, danh tính IKE (`IDi` hoặc `IDr`) và chữ ký AUTH.

Điểm quan trọng:

- IKEv2 certificate authentication không phải là bắt tay TLS và không mặc nhiên là EAP-TLS.
- Chứng chỉ xác thực peer IKE; khóa lưu lượng IPsec được dẫn xuất trong quá trình IKE và dùng để bảo vệ dữ liệu tunnel.
- Bên xác minh cần đối chiếu danh tính IKE với chứng chỉ và chính sách đã cấu hình.
- Chứng chỉ CA, chuỗi tin cậy, thuật toán chữ ký, thời hạn và trạng thái thu hồi vẫn phải được kiểm tra.
- Quyền truy cập sau khi tunnel hình thành cần được giới hạn bằng traffic selector, chính sách mạng, định tuyến và ACL phù hợp.

IKEv2 cũng hỗ trợ EAP trong một số mô hình xác thực, chẳng hạn máy khách dùng EAP với máy chủ xác thực sau khi gateway đã được xác thực theo cấu hình. EAP-TLS có thể là một phương thức EAP được sử dụng trong trường hợp phù hợp. Tuy nhiên, cần mô tả chính xác cấu hình đang triển khai: xác thực chứng chỉ trực tiếp của IKEv2 và xác thực bằng EAP-TLS là các lựa chọn có thể khác nhau.

### 5.3. VPN site-to-site và remote access

VPN site-to-site thường xác thực gateway với gateway. Chứng chỉ đại diện cho thiết bị mạng hoặc miền quản trị của mỗi site. Danh tính peer cần được ràng buộc với địa chỉ, ID IKE và phạm vi tunnel được phép.

VPN remote access thường xác thực từng người dùng hoặc thiết bị đầu cuối. Chứng chỉ cá nhân hoặc thiết bị có thể được kết hợp với yếu tố xác thực bổ sung và chính sách theo nhóm. Một chứng chỉ dùng chung cho toàn bộ nhân viên làm giảm khả năng quy trách nhiệm và gây khó khăn khi thu hồi riêng một người dùng.

## 6. So sánh EAP-TLS và các mô hình VPN

| Đặc điểm | EAP-TLS trong 802.1X | VPN dựa trên TLS | VPN IPsec/IKEv2 |
| --- | --- | --- | --- |
| Mục đích chính | Kiểm soát truy cập cổng mạng có dây/không dây. | Tạo tunnel VPN qua phiên TLS. | Tạo tunnel IPsec qua IKE SA và CHILD SA. |
| Giao thức xác thực | EAP-TLS mang bắt tay TLS. | Bắt tay TLS; có thể xác thực client bằng chứng chỉ. | IKEv2 AUTH bằng chữ ký/chứng chỉ; có thể dùng EAP tùy cấu hình. |
| Vai trò điểm trung gian | Authenticator chuyển EAP đến máy chủ AAA. | VPN gateway kết thúc hoặc ủy quyền xác thực. | IKE peer/gateway thương lượng SA và chính sách. |
| Danh tính thường gặp | Thiết bị, người dùng hoặc máy trạm. | Người dùng, thiết bị hoặc workload. | Gateway site, thiết bị hoặc người dùng remote access. |
| Kết quả cấp quyền | Cổng mạng, VLAN, ACL hoặc vai trò mạng. | Nhóm VPN, tuyến, mạng đích và ACL. | Traffic selector, SA, route và chính sách IPsec. |
| Kiểm tra thu hồi | Máy chủ xác thực theo chính sách CA/OCSP/CRL. | VPN gateway theo chính sách trạng thái chứng chỉ. | IKE peer/gateway theo chính sách trạng thái chứng chỉ. |

Không nên dùng một profile chứng chỉ chung cho mọi trường hợp nếu mục đích, EKU, SAN, trust domain hoặc cách ánh xạ danh tính khác nhau. Hồ sơ cần phản ánh chính xác vai trò peer và chính sách của hệ thống.

## 7. Quản lý khóa riêng cho EAP-TLS và VPN

Khóa riêng là yếu tố quyết định khả năng mạo danh nếu bị lộ. Trong triển khai truy cập mạng, khóa có thể nằm trên máy trạm, thiết bị di động, thiết bị mạng hoặc gateway. Mỗi loại thiết bị cần cách bảo vệ phù hợp.

Các biện pháp nên cân nhắc:

- Tạo khóa riêng trên thiết bị hoặc trong vùng bảo vệ mà khóa sẽ được sử dụng khi có thể.
- Ưu tiên TPM, smart card, secure element hoặc HSM cho khóa có mức ảnh hưởng cao.
- Giới hạn quyền sử dụng khóa theo tài khoản người dùng hoặc tiến trình dịch vụ.
- Không phân phối cùng một khóa riêng trong ảnh hệ điều hành hoặc gói cài đặt cho nhiều thiết bị.
- Bảo vệ tệp khóa, thư mục cha, bản sao lưu và dữ liệu tạm nếu khóa có thể xuất.
- Dùng khóa riêng theo từng thiết bị hoặc principal để hỗ trợ thu hồi độc lập.
- Theo dõi việc sử dụng khóa và thay đổi quyền truy cập.

Khóa không xuất được vẫn có thể bị lạm dụng nếu tiến trình được phép gọi thao tác ký bị chiếm quyền. Vì vậy, cần kiểm soát cả quyền gọi khóa, mục đích sử dụng, danh tính tiến trình và hoạt động bất thường.

## 8. Thu hồi và kiểm tra trạng thái trong môi trường mạng

Một chứng chỉ bị thu hồi cần ngừng được chấp nhận theo chính sách. Điều này đặc biệt quan trọng với thiết bị bị mất, nhân viên rời tổ chức, gateway bị xâm phạm hoặc khóa riêng bị lộ.

Các nguồn trạng thái thường gặp:

- **CRL:** danh sách chứng chỉ bị thu hồi do CA phát hành.
- **OCSP:** truy vấn trạng thái trực tuyến cho một chứng chỉ.
- **Cơ chế quản lý nội bộ:** registry hoặc danh sách vô hiệu hóa bổ sung cho thiết bị và principal.

Hệ thống cần xác định:

1. Thành phần nào chịu trách nhiệm kiểm tra trạng thái chứng chỉ.
2. Nguồn CRL/OCSP nào được chấp nhận và cách xác minh chữ ký/độ mới.
3. Hành vi khi responder hoặc nguồn trạng thái không khả dụng.
4. Thời gian tối đa được phép dùng dữ liệu cache.
5. Cách ngắt phiên mạng hoặc tunnel đã thiết lập khi chứng chỉ bị thu hồi.
6. Cách đồng bộ thông tin thu hồi đến các authenticator, VPN gateway và máy chủ xác thực.

Chỉ kiểm tra trạng thái tại thời điểm bắt tay có thể chưa đủ nếu một tunnel tồn tại trong thời gian dài. Tổ chức cần quyết định có định kỳ đánh giá lại, giới hạn tuổi phiên, yêu cầu reauthentication hoặc ngắt phiên khi nhận thông báo thu hồi hay không.

## 9. Chính sách cấp quyền sau xác thực

Chứng chỉ xác định danh tính theo profile; chính sách mạng xác định quyền. Quyết định có thể dựa trên nhiều thuộc tính:

| Thuộc tính | Ví dụ sử dụng |
| --- | --- |
| Principal ID | Liên kết chứng chỉ với tài khoản hoặc thiết bị được quản lý. |
| Organization / tenant | Giới hạn tài nguyên trong phạm vi tổ chức. |
| Environment | Phân biệt quyền truy cập môi trường thử nghiệm và sản xuất. |
| Device status | Từ chối thiết bị mất, bị cách ly hoặc không còn được quản lý. |
| User group / role | Áp dụng chính sách mạng theo nhóm công việc. |
| Certificate profile / EKU | Chỉ chấp nhận chứng chỉ đúng mục đích. |
| Network context | Xem xét loại kết nối, vị trí mạng hoặc mức độ rủi ro theo chính sách. |

Không nên đưa toàn bộ quyền mạng vào một thuộc tính SAN tự khai. Các quyền cần lấy từ nguồn quản trị có thẩm quyền và được kiểm tra tại thời điểm truy cập.

Ví dụ, một thiết bị được xác thực thành công bằng EAP-TLS có thể chỉ được vào VLAN đăng ký. Sau khi hoàn tất cập nhật và đạt yêu cầu tuân thủ, hệ thống mới cấp quyền vào VLAN làm việc. Một người dùng VPN có thể được phép truy cập hệ thống hỗ trợ nhưng không được phép truy cập mạng quản trị. Đây là quyết định phân quyền sau xác thực.

## 10. Triển khai EAP-TLS có kiểm soát

Một quy trình triển khai điển hình gồm:

1. Phân loại đối tượng cần xác thực: thiết bị, người dùng hay cả hai.
2. Thiết kế CA và certificate profile riêng cho supplicant và máy chủ xác thực.
3. Xác định SAN, EKU, KU, thuật toán, thời hạn và chính sách thu hồi.
4. Thiết lập trust store trên supplicant để xác minh đúng máy chủ EAP.
5. Thiết lập trust store và chính sách xác minh client certificate trên máy chủ AAA.
6. Cấu hình authenticator và kênh AAA được bảo vệ.
7. Xác định cách ánh xạ danh tính sang nhóm, tenant và quyền mạng.
8. Kiểm thử cấp phát, gia hạn, thu hồi, chứng chỉ thiếu intermediate và lỗi kết nối responder.
9. Kiểm thử trường hợp chứng chỉ máy chủ không đúng danh tính để bảo đảm supplicant từ chối.
10. Kiểm thử thiết bị không có chứng chỉ, chứng chỉ hết hạn và chứng chỉ không thuộc CA được phép.
11. Giám sát kết quả xác thực, phân quyền và thay đổi cấu hình.

Nên triển khai theo từng nhóm thiết bị hoặc vùng mạng, có kế hoạch quay lui và cơ chế truy cập khẩn cấp được kiểm soát. Tài khoản hoặc phương thức dự phòng không được trở thành đường bỏ qua lâu dài cho chính sách xác thực.

## 11. Triển khai VPN dùng chứng chỉ có kiểm soát

Đối với VPN, quy trình cần xác định rõ loại giao thức và vai trò chứng chỉ:

1. Xác định VPN dựa trên TLS hay IPsec/IKEv2.
2. Xác định peer nào trình chứng chỉ và có cần xác thực hai chiều không.
3. Xây dựng profile riêng cho VPN gateway, người dùng, thiết bị hoặc site peer.
4. Cấu hình trust anchor và quy tắc kiểm tra danh tính ở mỗi phía.
5. Đối chiếu ID của peer với SAN/Subject theo chính sách giao thức.
6. Bảo vệ khóa riêng tại client và gateway; giới hạn tiến trình được sử dụng.
7. Ánh xạ principal sang nhóm VPN, traffic selector, route và ACL tối thiểu.
8. Cấu hình CRL/OCSP và chính sách khi nguồn trạng thái không khả dụng.
9. Xác định thời hạn phiên, reauthentication và cách ngắt tunnel khi thu hồi.
10. Kiểm thử truy cập ngoài phạm vi, chứng chỉ sai tên, sai CA và khóa không khả dụng.

Đối với IKEv2, cần kiểm tra cả danh tính IKE và chứng chỉ peer. Đối với VPN dựa trên TLS, cần xác minh hostname của gateway và chứng chỉ client nếu bật client certificate authentication. Không được chỉ dựa vào việc tunnel hình thành để kết luận quyền truy cập mạng là phù hợp.

## 12. Tình huống lỗi và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Supplicant từ chối máy chủ EAP | Trust anchor hoặc tên máy chủ không khớp; chứng chỉ hết hạn; EKU sai. | Kiểm tra trust store, SAN, chuỗi, thời hạn và profile server. |
| Máy chủ AAA từ chối client certificate | CA không được phép, chứng chỉ hết hạn/thu hồi, SAN không ánh xạ được. | Kiểm tra chuỗi, CertID/serial trong ngữ cảnh issuer, trạng thái và registry. |
| TLS/EAP-TLS thất bại khi gửi chuỗi dài | Phân mảnh EAP, MTU hoặc giới hạn kích thước không tương thích. | Kiểm tra khả năng phân mảnh, thứ tự và kích thước thông điệp. |
| Xác thực thành công nhưng không có mạng | Chính sách AAA, VLAN, ACL hoặc cấu hình authenticator sai. | Kiểm tra thuộc tính cấp quyền và cách authenticator áp dụng. |
| VPN tunnel không thiết lập | Chứng chỉ peer, ID IKE, chữ ký AUTH hoặc thuật toán không khớp. | Kiểm tra trust, IDi/IDr, profile, thời hạn và thuật toán IKE. |
| Tunnel hoạt động nhưng không truy cập được tài nguyên | Route, traffic selector, ACL hoặc phân quyền không đúng. | Kiểm tra chính sách mạng sau xác thực. |
| Chứng chỉ bị thu hồi nhưng phiên còn hoạt động | Chỉ kiểm tra ở thời điểm bắt tay; chưa có reauthentication hoặc ngắt phiên. | Rà soát thời hạn phiên, cập nhật trạng thái và cơ chế ngắt kết nối. |
| Nhiều thiết bị dùng chung một danh tính | Chứng chỉ/khóa được sao chép hoặc cấp dùng chung. | Kiểm tra quy trình cấp phát và chuyển sang danh tính riêng. |

Nhật ký chẩn đoán nên ghi giai đoạn thất bại, mã lỗi, dấu vân tay chứng chỉ, issuer, principal đã ánh xạ và quyết định chính sách. Không ghi khóa riêng, mật khẩu, MSK/EMSK, TLS traffic secret hoặc bí mật phiên.

## 13. Ví dụ: thiết bị nhân viên truy cập Wi-Fi nội bộ

Một tổ chức muốn thiết bị do công ty quản lý truy cập Wi-Fi nội bộ bằng EAP-TLS. Mỗi thiết bị được cấp chứng chỉ riêng với định danh thiết bị đã xác minh. Khóa riêng được tạo trong vùng lưu trữ bảo vệ của thiết bị và chỉ thành phần xác thực mạng được phép sử dụng.

Quy trình:

1. Thiết bị kết nối SSID được bảo vệ bằng 802.1X.
2. Authenticator yêu cầu danh tính EAP và chuyển tiếp trao đổi đến máy chủ AAA.
3. Máy chủ AAA và supplicant thực hiện bắt tay EAP-TLS.
4. Supplicant xác minh chứng chỉ máy chủ; máy chủ AAA xác minh chuỗi và chứng chỉ thiết bị.
5. Thiết bị chứng minh kiểm soát khóa riêng trong bắt tay TLS.
6. AAA ánh xạ SAN hoặc định danh đã xác minh sang hồ sơ tài sản và kiểm tra trạng thái thiết bị.
7. Chính sách cấp quyền quyết định thiết bị vào VLAN làm việc, VLAN đăng ký hoặc bị từ chối.
8. Authenticator áp dụng kết quả; sự kiện xác thực và phân quyền được ghi nhận.

Nếu thiết bị bị mất, tổ chức thu hồi chứng chỉ, cập nhật trạng thái và áp dụng chính sách ngắt phiên hiện có. Nếu thiết bị chỉ bị chuyển khỏi nhóm quản lý, registry và chính sách cần loại bỏ quyền tương ứng ngay cả khi chứng chỉ chưa hết hạn.

## 14. Ví dụ: người dùng truy cập VPN từ xa

Một người dùng được cấp chứng chỉ cá nhân cho mục đích xác thực VPN. Gateway trình chứng chỉ máy chủ; client xác minh gateway theo trust store và danh tính được cấu hình. Gateway yêu cầu client certificate, kiểm tra chuỗi và mục đích `clientAuth`, xác minh bằng chứng kiểm soát khóa riêng, rồi ánh xạ principal sang nhóm truy cập.

Người dùng thuộc nhóm hỗ trợ có thể được cấp quyền vào các máy chủ hỗ trợ nhưng không được truy cập mạng quản trị. Nếu chứng chỉ hợp lệ nhưng principal không còn hoạt động hoặc thiết bị bị đánh dấu mất, gateway từ chối hoặc giới hạn kết nối theo chính sách. Nếu chứng chỉ bị thu hồi trong khi tunnel đang hoạt động, cơ chế quản lý phiên cần bảo đảm tunnel bị đánh giá lại hoặc chấm dứt trong giới hạn thời gian đã quy định.

Nếu VPN dùng IKEv2/IPsec, gateway và client thực hiện xác thực peer trong IKE_AUTH bằng chứng chỉ và chữ ký AUTH theo cấu hình. Khi tunnel hình thành, khóa IPsec được dùng bảo vệ lưu lượng; chứng chỉ đã xác thực peer chứ không trực tiếp mã hóa từng gói dữ liệu.

## 15. Những lỗi thiết kế thường gặp

| Lỗi | Rủi ro | Cách kiểm soát |
| --- | --- | --- |
| Supplicant chỉ tin bất kỳ chứng chỉ nào từ CA rộng | Có thể kết nối đến máy chủ EAP giả mạo. | Xác minh cả trust chain và danh tính máy chủ. |
| Máy chủ chấp nhận mọi chứng chỉ từ CA công cộng | Người ngoài tổ chức có thể có chứng chỉ hợp lệ nhưng không được phép vào mạng. | Giới hạn CA, profile và ánh xạ danh tính máy khách. |
| Coi outer EAP identity là danh tính đã xác thực | Kẻ gửi có thể tự khai tên người dùng hoặc thiết bị. | Dùng kết quả xác minh chứng chỉ và registry có thẩm quyền. |
| Dùng một chứng chỉ/khóa chung cho nhiều thiết bị | Khó quy trách nhiệm và thu hồi riêng lẻ. | Cấp chứng chỉ và khóa riêng theo thiết bị hoặc principal. |
| Coi EAP-TLS và mọi VPN là cùng một giao thức | Cấu hình sai vai trò, profile hoặc quy trình xác minh. | Phân biệt EAP-TLS, TLS VPN và IKEv2/IPsec. |
| Cho rằng tunnel thành công đồng nghĩa được phép truy cập mọi mạng | Mở rộng quyền vượt nhu cầu. | Áp dụng VLAN, route, traffic selector và ACL tối thiểu. |
| Chỉ kiểm tra thu hồi lúc bắt tay | Phiên dài có thể tiếp tục sau khi chứng chỉ bị thu hồi. | Có thời hạn phiên, reauthentication và cơ chế ngắt phiên. |
| Bỏ qua bảo vệ kênh AAA | Kết quả xác thực hoặc vật liệu khóa có thể bị lộ/thay đổi. | Bảo vệ kênh AAA, xác thực peer và giới hạn truy cập. |
| Ghi vật liệu khóa vào log | Làm lộ bí mật phiên hoặc khóa xác thực. | Chỉ ghi metadata và mã lỗi cần thiết. |
| Dùng chứng chỉ thiết bị thay cho danh tính người dùng | Không xác định được người đang sử dụng thiết bị dùng chung. | Kết hợp xác thực thiết bị và người dùng khi chính sách yêu cầu. |

## 16. Danh sách kiểm tra triển khai

Trước khi đưa EAP-TLS hoặc VPN dùng chứng chỉ vào vận hành, hãy xác nhận:

1. Đã xác định đúng mô hình: EAP-TLS/802.1X, VPN dựa trên TLS hay IPsec/IKEv2.
2. Vai trò supplicant, authenticator, authentication server và gateway được phân định rõ.
3. Chứng chỉ máy chủ và máy khách có profile, SAN, KU, EKU và thuật toán phù hợp.
4. Máy khách xác minh đúng danh tính máy chủ EAP hoặc VPN gateway.
5. Máy chủ xác minh chuỗi, danh tính, trạng thái và mục đích chứng chỉ máy khách.
6. Bằng chứng kiểm soát khóa riêng được xác minh trong bắt tay; khóa riêng không được truyền qua mạng.
7. Khóa riêng được bảo vệ và chỉ đúng người dùng/tiến trình được phép sử dụng.
8. Kênh AAA được bảo vệ; vật liệu khóa chỉ được chuyển theo giao thức và vai trò cần thiết.
9. Danh tính chứng chỉ được ánh xạ sang principal, tenant và nhóm có thẩm quyền.
10. Quyền mạng được giới hạn theo VLAN, ACL, route, traffic selector hoặc vai trò phù hợp.
11. Xác thực chứng chỉ được tách biệt với posture assessment và phân quyền nghiệp vụ.
12. CRL/OCSP và chính sách khi nguồn trạng thái không khả dụng đã được xác định.
13. Có cách xử lý phiên đang hoạt động khi chứng chỉ bị thu hồi hoặc thiết bị bị mất.
14. Có quy trình cấp phát, gia hạn, luân chuyển, thu hồi và thanh lý chứng chỉ.
15. Đã kiểm thử chứng chỉ sai tên, sai CA, hết hạn, bị thu hồi, thiếu intermediate, khóa không khả dụng và quyền mạng sai.
16. Nhật ký có thể liên kết chứng chỉ, principal, quyết định và phiên nhưng không chứa bí mật.

EAP-TLS và VPN đều có thể dùng chứng chỉ để thiết lập danh tính mật mã cho thiết bị, người dùng hoặc gateway. EAP-TLS phục vụ kiểm soát truy cập mạng qua EAP/802.1X; VPN dựa trên TLS dùng bắt tay TLS, còn IPsec/IKEv2 dùng cơ chế xác thực peer của IKE và có thể hỗ trợ EAP theo cấu hình. Trong mọi mô hình, chứng chỉ chỉ là đầu vào cho xác thực. Hệ thống cần xác minh đúng peer, bảo vệ khóa riêng, ánh xạ danh tính có kiểm soát và áp dụng quyền mạng tối thiểu; đồng thời quản lý thu hồi và phiên đang hoạt động để duy trì an toàn trong suốt vòng đời kết nối.
