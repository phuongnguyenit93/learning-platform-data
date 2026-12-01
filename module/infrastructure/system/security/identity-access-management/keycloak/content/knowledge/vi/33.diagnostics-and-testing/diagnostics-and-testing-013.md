# Kiểm thử xoay khóa, mất instance và khôi phục dữ liệu

Một nền tảng IAM sẵn sàng cao cần tiếp tục xác thực, cấp token và áp dụng đúng quyền khi khóa ký thay đổi, một instance ngừng hoạt động hoặc dữ liệu phải được phục hồi. Ba khả năng này liên quan nhưng không thay thế nhau: nhiều instance không bảo vệ khỏi dữ liệu bị xóa, backup không bảo đảm API xử lý khóa mới đúng, còn xoay khóa thành công không chứng minh phiên sống sót khi mất node.

Trong chương **Chẩn đoán và kiểm thử** của module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK`, bài này trình bày cách thiết kế ba nhóm thử nghiệm, thu thập bằng chứng và xác định điều kiện đạt. Nội dung tập trung vào Keycloak và các ứng dụng OIDC/SAML, không phụ thuộc ngôn ngữ hoặc framework triển khai ứng dụng.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Chứng minh token mới dùng khóa mới và token cũ được xử lý theo chính sách chuyển tiếp.
- Đo ảnh hưởng của việc mất một instance lên đăng nhập, refresh, phiên và API nghiệp vụ.
- Phục hồi một môi trường từ backup rồi kiểm tra tính đúng đắn của danh tính, khóa và quyền.
- Phân biệt thời gian khôi phục dịch vụ với thời điểm server chỉ mới báo sẵn sàng.
- Nhận diện những trạng thái bảo mật có thể bị quay về quá khứ sau restore.

Các chi tiết giao diện và hành vi được tham chiếu từ tài liệu Keycloak 26.8.1 cùng các hướng dẫn vận hành chính thức. Phải kiểm kê phiên bản, feature và mô hình lưu trạng thái thực tế trước khi áp dụng kịch bản.

## 2. Thiết lập hợp đồng kiểm thử

Mỗi thử nghiệm cần có mục tiêu quan sát được, phạm vi tác động và cách quay về trạng thái ổn định. Không lấy câu “không thấy lỗi” làm tiêu chí duy nhất.

| Nhóm thử | Câu hỏi chính | Bằng chứng cần có |
| --- | --- | --- |
| Xoay khóa ký | Bên phát hành và bên xác minh có chuyển sang khóa mới đúng không? | `kid` token, JWKS/trust của ứng dụng, kết quả token cũ và mới |
| Mất instance | Dịch vụ còn lại có phục vụ đúng khi một node biến mất không? | Routing, phiên, tỷ lệ lỗi, độ trễ và khả năng chịu tải |
| Khôi phục dữ liệu | Bản phục hồi có đủ dữ liệu và giữ đúng trạng thái bảo mật cần thiết không? | Mốc phục hồi, danh tính/quyền/khóa, các ca kiểm thử và đối soát |

Trong lab, dùng một realm thử và dữ liệu giả. Nếu thử cluster, topology phải thể hiện được mô hình cần kiểm chứng: nhiều instance, database, cache, load balancer và các tích hợp liên quan. Chạy hai tiến trình ở chế độ local không tự tạo thành một bài thử HA có ý nghĩa.

Tài liệu Keycloak nêu `start-dev` dùng local cache và không bật distributed cache như môi trường production. Xem [cấu hình distributed caches](https://www.keycloak.org/server/caching).

Trước khi bắt đầu, ghi lại:

- Phiên bản/image, feature flags, cấu hình cache và mô hình lưu phiên.
- Số instance, cách phân bố máy/zone và nguồn dữ liệu dùng chung.
- Issuer, client thử, API/SP thử và kiểu xác minh token/assertion.
- TTL/cơ chế refresh khóa ở từng bên tiêu thụ.
- Mục tiêu sẵn sàng, RTO, RPO và điều kiện dừng thử nghiệm.
- Người hoặc quy trình chịu trách nhiệm khôi phục nếu kết quả ngoài dự kiến.

## 3. Chuẩn bị các hành trình và dữ liệu đối chứng

Một endpoint health thành công chưa chứng minh người dùng hoàn thành công việc. Chuẩn bị hành trình đại diện:

| Hành trình | Trạng thái cần chuẩn bị |
| --- | --- |
| Đăng nhập mới | Chưa có phiên Keycloak hoặc phiên ứng dụng |
| SSO hiện hữu | Đã có phiên hợp lệ trước khi gây sự kiện |
| Refresh | Có refresh token hợp lệ và biết mốc hết hạn |
| API dùng JWT | Có access token cũ, API có cache khóa đã được làm nóng |
| API hoặc dịch vụ dùng introspection | Có credential và kết nối backend theo mô hình đang dùng |
| SAML | SP có trust/certificate theo cách triển khai thực tế |
| Đăng nhập đang dở | Dừng ở một bước trước khi hoàn tất flow |
| Quản trị | Thao tác đọc và thay đổi trên tài nguyên giả |

Với bài thử restore, tạo các marker có chủ đích: user đã tồn tại trước backup, user tạo sau backup, một role bị thu hồi sau backup và một tài khoản bị vô hiệu hóa sau backup. Chúng giúp chứng minh mốc dữ liệu phục hồi và phát hiện trạng thái bảo mật quay ngược.

Không chỉ dùng một tài khoản quản trị tối cao. Cần cả user thường, user thiếu quyền và danh tính ở tenant khác để kiểm tra các giới hạn vẫn được giữ sau sự cố.

## 4. Kiểm thử xoay khóa: xác định đúng loại khóa

Trong bài này, “xoay khóa” chủ yếu là thay khóa ký của realm. Nó khác với đổi chứng thư TLS, client secret hay khóa của IdP bên ngoài.

| Thành phần | Nơi dùng | Bên cần thích ứng |
| --- | --- | --- |
| Khóa ký realm | Ký token hoặc thông điệp theo cấu hình giao thức | API, OIDC client, SAML SP và Keycloak ở những bước liên quan |
| Chứng thư TLS | Bảo vệ kết nối HTTPS | Browser/client và trust store của kết nối |
| Client secret hoặc client key | Xác thực một client | Client và endpoint nhận xác thực đó |
| Khóa ký IdP bên ngoài | Keycloak kiểm tra phản hồi broker | Keycloak và cấu hình trust của provider |

Đổi chứng thư HTTPS nhưng vẫn giữ nguyên khóa ký token không phải bằng chứng đã kiểm thử rotation của realm. Tương tự, JWKS của realm không giải quyết việc SP đang ghim một certificate SAML riêng.

### 4.1. Active, passive và disabled

Khóa được chọn để ký mới có thể được chuyển sang khóa mới theo priority/cấu hình provider. Khóa cũ giữ ở trạng thái passive phục vụ xác minh chữ ký trước đó; tắt Active khác với tắt Enabled. Xem [quản lý và xoay realm keys](https://www.keycloak.org/docs/26.8.1/server_admin/#_realm_keys).

Đừng chỉ nhìn một provider có nhãn Active rồi kết luận mọi token mới đang dùng nó. Kiểm tra `kid` trong token thực sự được cấp, thuật toán, mục đích sử dụng khóa và cấu hình client liên quan.

### 4.2. Đoạn thời gian chồng lấp

```mermaid
sequenceDiagram
    participant C as Client thử
    participant K as Keycloak
    participant A as API thử
    C->>K: Nhận token T1 ký bằng K1
    C->>A: Gọi API bằng T1
    Note over K: Chuyển ký mới sang K2, giữ K1 cho chuyển tiếp
    C->>K: Nhận token T2
    K-->>C: T2 có kid của K2
    C->>A: Gọi bằng T2
    A->>K: Cập nhật tập khóa khi cần
    C->>A: Gọi lại bằng T1 trong thời gian được phép
```

Thời gian giữ khóa cũ phải được thiết kế theo những artifact vẫn cần nó: access token, refresh/offline token, cookie hoặc thông điệp có thời hạn liên quan. Chỉ lấy access token lifespan làm toàn bộ khoảng chuyển tiếp có thể bỏ sót các đường khác.

Nếu nghiệp vụ chấp nhận kết thúc những phiên cũ bằng việc yêu cầu xác thực lại, hãy ghi đó là kết quả dự kiến. Không để người kiểm thử tự suy ra rằng mọi phiên đều phải sống vô hạn qua việc bỏ khóa cũ.

## 5. Kịch bản xoay khóa có thể kiểm chứng

### Giai đoạn A: Lấy baseline

1. Ghi `kid` và thuật toán của token thử hiện tại, gọi là `T1` với khóa `K1`.
2. Xác nhận `T1` được API/SP mục tiêu chấp nhận khi đủ quyền.
3. Ghi tập khóa/trust mà từng ứng dụng đang dùng và trạng thái cache.
4. Xác nhận token sai chữ ký hoặc sai issuer vẫn bị từ chối.

Với OIDC, có thể quan sát danh sách khóa công khai trong lab bằng discovery. Ví dụ dùng shell POSIX với `curl` và `jq`:

```bash
ISSUER='https://login-test.example.com/realms/resilience-lab'

JWKS_URI=$(curl --fail --silent --show-error \
  "${ISSUER}/.well-known/openid-configuration" |
  jq --exit-status --raw-output '.jwks_uri')

curl --fail --silent --show-error "$JWKS_URI" |
  jq '.keys | map({kid, kty, alg, use})'
```

Lệnh chỉ hiển thị metadata công khai của khóa. Không xuất private key hoặc gắn tài liệu backup chứa secret vào kết quả thử nghiệm.

### Giai đoạn B: Chuyển sang khóa mới

Trong realm thử, thêm hoặc cấu hình key provider mới theo thuật toán cần dùng, đặt priority/active phù hợp và giữ khóa cũ trong giai đoạn chuyển tiếp. Sau thay đổi:

- Cấp token mới `T2` và xác nhận `kid` của `K2`.
- Gọi API bằng `T2` khi API đã có cache khóa cũ từ trước.
- Thử ở một instance ứng dụng mới khởi động, chưa có cache.
- Gọi lại bằng `T1` trong khoảng chính sách vẫn cho phép.
- Refresh theo luồng hợp lệ và quan sát token mới được ký bằng khóa dự kiến.

Không giả định mọi thư viện đều tự tải lại JWKS ngay khi gặp `kid` mới. Kiểm tra cấu hình cache, cơ chế refresh và giới hạn tải lại của từng bên tiêu thụ. Một API dùng certificate tĩnh cần phương án cập nhật trust tương ứng.

### Giai đoạn C: Kết thúc chuyển tiếp

Trước khi bỏ khóa cũ, kiểm kê những token/phiên hoặc tích hợp vẫn phụ thuộc nó. Thử trước trong lab với thời hạn rút ngắn và ghi rõ đường nào còn hoạt động, đường nào phải yêu cầu xác thực lại.

Khi khóa cũ bị vô hiệu hóa hoặc gỡ khỏi nguồn công bố, API đã cache public key cũ vẫn có thể xác minh một JWT còn hạn nếu kiến trúc của nó không có cơ chế thu hồi khác. Việc khóa biến mất khỏi JWKS không phải một thông điệp thu hồi tức thời tới mọi bên tiêu thụ.

Với SAML, kiểm chứng SP có nhận và tin certificate ký mới theo cơ chế đang triển khai không. Một lần đăng nhập OIDC thành công không thay thế thử nghiệm SAML, đặc biệt khi SP cập nhật metadata thủ công hoặc ghim certificate.

### Tiêu chí đạt

| Ca thử | Kết quả mong đợi |
| --- | --- |
| Token mới sau rotation | Dùng đúng khóa mới và được bên nhận hợp lệ chấp nhận |
| Token cũ trong khoảng chuyển tiếp | Có hành vi đúng chính sách đã công bố |
| API có cache từ trước | Tiếp nhận khóa mới theo mục tiêu thời gian |
| API chưa có cache | Nạp đúng trust và xác minh được token mới |
| Token không hợp lệ | Vẫn bị từ chối |
| Bỏ khóa cũ | Không có tác động ngoài phạm vi đã đánh giá |

Rotation định kỳ và xử lý khóa bị lộ là hai kịch bản khác nhau. Với khóa nghi bị lộ, giữ khoảng chuyển tiếp dài có thể không phù hợp; cần thử quy trình thay khóa khẩn cấp cùng biện pháp kết thúc tin cậy và xử lý token ở các bên nhận. Không dùng kết quả bài thử rotation êm thuận làm bằng chứng đã xử lý được khóa bị xâm phạm.

## 6. Kiểm thử mất một instance

### 6.1. Mất instance khác mất toàn bộ dịch vụ

Hai instance cùng phụ thuộc một database chưa chứng minh chịu được lỗi database. Hai pod cùng nằm trên một máy chưa chứng minh chịu được mất máy. Hãy ghi đúng phạm vi lỗi đang mô phỏng.

Với bài thử một instance, giữ các thành phần khác khỏe để quan sát riêng ảnh hưởng của việc node đó biến mất. Sau khi hiểu được kết quả đơn lẻ, mới thiết kế tổ hợp lỗi phù hợp với kiến trúc.

### 6.2. Tách dừng có kế hoạch và dừng đột ngột

| Kiểu dừng | Điều đang được kiểm chứng |
| --- | --- |
| Graceful shutdown | Readiness, draining kết nối, hoàn tất request đang chạy và điều phối dừng |
| Dừng đột ngột | Phát hiện node chết, chuyển routing và xử lý trạng thái chưa hoàn tất |
| Mất máy/zone | Phạm vi failure domain, vị trí bản sao và khả năng của các phần còn lại |

Một bài thử graceful shutdown tốt không thay thế được bài thử mất tiến trình đột ngột. Ngược lại, một lỗi ngắn ở request đang xử lý khi node bị mất có thể nằm trong ngân sách đã thống nhất; điều cần đo là độ dài ảnh hưởng và khả năng trở lại ổn định.

Tài liệu reverse proxy của Keycloak mô tả thời gian chuẩn bị dừng và thời gian chờ request/cache hoàn tất. Cần đặt các khoảng này phù hợp với tốc độ load balancer phát hiện thay đổi, không sao chép một giá trị mặc định cho mọi topology. Xem [graceful HTTP shutdown](https://www.keycloak.org/server/reverseproxy#_graceful_shutdown).

### 6.3. Quy trình thử

1. Tạo tải đại diện và ghi baseline đăng nhập, refresh, lỗi và độ trễ.
2. Chuẩn bị phiên đã có, request đang dở và token dùng gọi API.
3. Chọn đúng một instance thử và thực hiện kiểu dừng đã định trong môi trường kiểm soát.
4. Đo thời điểm load balancer ngừng gửi request mới vào instance đó.
5. Kiểm tra đăng nhập mới, dùng lại SSO, refresh và các hành trình đang dở.
6. Theo dõi tải lên các node còn lại và database trong trạng thái suy giảm.
7. Đưa instance trở lại, xác minh readiness và việc gia nhập cluster trước khi nhận tải.
8. Đối chiếu dữ liệu và kiểm tra không có thay đổi quyền hoặc user trùng ngoài ý muốn.

Không cần gắn lệnh dừng tổng quát vào runbook cho mọi môi trường. Cách gây lỗi phải nhắm đúng workload đã chọn và có đường khôi phục rõ ràng; một thao tác xóa tài nguyên rộng có thể làm sai cả phạm vi thử nghiệm.

## 7. Kiểm chứng phiên và trạng thái trong lúc mất node

Tách ít nhất ba loại trạng thái:

- **Phiên người dùng đã hoàn tất:** liên quan đến SSO và refresh.
- **Authentication session đang dở:** liên quan những bước trong quá trình đăng nhập hoặc hành động xác thực.
- **Request và tác vụ đang thực hiện:** có thể mới hoàn tất một phần trước khi node mất.

Lưu phiên bền vững không tự chứng minh mọi authentication session đang dở cũng được lưu theo cùng cơ chế. Hành vi phụ thuộc phiên bản, feature và cấu hình cache/lưu trữ; xem [các khái niệm HA của single cluster](https://www.keycloak.org/high-availability/single-cluster/concepts).

Trong kết quả, phân loại rõ:

| Quan sát | Ý nghĩa cần đánh giá |
| --- | --- |
| API dùng access token cũ vẫn chạy | Có thể API xác minh cục bộ; chưa chứng minh Keycloak còn cấp token |
| Refresh qua node khác thành công | Có bằng chứng cho đường cấp token và trạng thái phiên đó |
| Flow đang dở phải bắt đầu lại | Cần đối chiếu mục tiêu và mô hình lưu authentication session |
| Chỉ session bám node cũ bị lỗi kéo dài | Kiểm tra routing, affinity, discovery và trạng thái cluster |
| Node còn lại quá tải | Năng lực dự phòng chưa đủ cho trạng thái suy giảm |

Sticky session có thể giúp hiệu năng hoặc giảm truy cập trạng thái từ xa, nhưng không phải phương án thay thế việc chịu lỗi. Thử cả việc người dùng chuyển sang node còn lại sau khi node đang phục vụ biến mất.

Health checks có vai trò riêng cho startup, liveness và readiness. Chỉ đưa instance mới vào nhận tải khi đáp ứng điều kiện thích hợp; readiness đạt chưa thay cho kiểm thử hành trình người dùng. Xem [health checks](https://www.keycloak.org/observability/health).

## 8. Thiết kế backup và tiêu chí phục hồi

### 8.1. Kiểm kê dữ liệu cần phục hồi

Một nền tảng IAM có thể cần nhiều hơn bản dump realm:

| Thành phần | Điều cần xác nhận |
| --- | --- |
| Database | User, credential, realm/client, role/group, liên kết và trạng thái được lưu trong kiến trúc |
| Khóa ký và nguồn khóa | Khóa hoặc tham chiếu tới nguồn khóa ngoài còn dùng được không? |
| Secret và credential tích hợp | Kết nối database, IdP, email, client và các dịch vụ liên quan |
| Cấu hình triển khai | Image, feature, hostname, proxy, cache và schema tương thích |
| Theme/provider nếu có | Có đúng bản và đủ tài nguyên cho hành vi đã triển khai |
| Nguồn danh tính bên ngoài | Dữ liệu nào thuộc LDAP/IdP và không nằm trong backup Keycloak |
| Bằng chứng kiểm toán | Lịch sử cần đối soát được lưu ở đâu và có độc lập với bản phục hồi không? |

Nếu dùng nguồn khóa ngoài, backup database chứa tham chiếu chưa chắc đủ để ký token sau restore. Cần kiểm chứng quyền truy cập và sự tồn tại của đúng phiên bản khóa trong hệ thống đó.

Tài liệu Keycloak lưu ý import/export realm có giới hạn về tính nhất quán và không bao gồm đầy đủ phiên, workflow state, dữ liệu thu hồi token hay sự kiện. Không dùng một realm export làm bằng chứng đã có backup toàn bộ hệ thống. Xem [Importing and exporting realms](https://www.keycloak.org/server/importExport).

### 8.2. RPO và RTO phải có mốc đo

**RPO** mô tả mức mất dữ liệu tối đa chấp nhận được. **RTO** mô tả thời gian tối đa chấp nhận để phục hồi dịch vụ theo tiêu chí đã xác định.

Ví dụ, với mục tiêu RPO 5 phút và RTO 30 phút, cần chỉ rõ:

- Mốc sự cố dùng làm điểm bắt đầu đo.
- Bản backup và chuỗi log/phương tiện phục hồi thực sự dùng được.
- Thay đổi mới nhất đã xác nhận tồn tại trong bản phục hồi.
- Điều kiện kết thúc RTO: đăng nhập, cấp token và kiểm tra quyền đã đạt, không chỉ process đã chạy.

Các số trên là ví dụ thiết kế, không phải cam kết của Keycloak. Backup định kỳ mỗi 5 phút cũng chưa tự chứng minh RPO 5 phút nếu backup bị lỗi, chưa chuyển xong hoặc không phục hồi được.

## 9. Kịch bản khôi phục dữ liệu trong môi trường cô lập

### Giai đoạn A: Tạo mốc dữ liệu

1. Tạo user/role/client giả có định danh để đối soát.
2. Thực hiện backup theo cơ chế của database và các thành phần liên quan.
3. Sau backup, tạo thêm user, thu hồi một role, vô hiệu hóa một tài khoản và ghi những marker này vào bằng chứng thử nghiệm độc lập.
4. Nếu thử tương tác với rotation, tạo khóa mới sau mốc backup và ghi `kid` của token tương ứng.

### Giai đoạn B: Dựng bản phục hồi

Phục hồi vào môi trường riêng với database và kết nối riêng. Chặn các tác động ngoài ý muốn như gửi email thật, gọi hệ thống provisioning thật hoặc ghi vào nguồn danh tính production.

Giữ phiên bản/schema và cấu hình tương thích với backup. Nếu issuer test phải giữ nguyên để kiểm chứng token trước/sau, dùng DNS và mạng cô lập phù hợp cho client thử. Nếu đổi issuer, ghi rõ rằng token cũ bị từ chối vì khác issuer có thể là hành vi đúng, không phải dữ liệu bị hỏng.

Không đưa một bản restore chứa khóa và danh tính production ra endpoint mà ứng dụng thật có thể tin cậy trước khi hoàn tất quy trình phục hồi. Môi trường thử ở đây cần kiểm soát cả kết nối ra ngoài lẫn bên được phép nhận token.

### Giai đoạn C: Kiểm tra chức năng và tính toàn vẹn

- Đăng nhập bằng các phương thức nằm trong phạm vi: mật khẩu, MFA, broker, SAML/OIDC.
- Cấp token, kiểm tra issuer/audience/role và gọi API thử.
- Kiểm tra client credential, nguồn khóa, LDAP/IdP và email thử.
- Đối chiếu user, group, role, liên kết broker và membership đại diện.
- Kiểm tra marker trước/sau backup để xác định mốc dữ liệu thực sự.
- Đo thời gian đến khi hoàn tất toàn bộ điều kiện chấp nhận.

Một database restore không báo lỗi chỉ là kết quả ở tầng dữ liệu. Nó chưa chứng minh Keycloak có thể ký token, ứng dụng tin đúng khóa hay tài khoản có quyền chính xác.

## 10. Đối soát bảo mật sau restore

Phục hồi về thời điểm cũ có thể đưa hệ thống về trạng thái từng hợp lệ nhưng hiện không còn được phép. Đây là phần dễ bị bỏ qua khi bài thử chỉ đếm số user.

| Thay đổi sau backup | Vấn đề có thể xuất hiện sau restore |
| --- | --- |
| Đã vô hiệu hóa tài khoản | Tài khoản có thể trở về trạng thái enabled trong dữ liệu phục hồi |
| Đã thu hồi role hoặc membership | Quyền cũ có thể quay lại |
| Đã đổi password hoặc credential client | Bản phục hồi có thể chứa credential trước đó |
| Đã xử lý phiên/token | Trạng thái liên quan có thể quay ngược hoặc không khớp với client hiện tại |
| Đã thay/gỡ khóa ký | Khóa cũ có thể xuất hiện lại, khóa mới có thể không còn trong backup |
| Workflow đã tác động hệ thống ngoài | Dữ liệu phục hồi và tác động thực tế có thể không cùng một mốc |

Không phải mọi kiến trúc có cùng hành vi token sau restore. API xác minh JWT cục bộ và API kiểm tra trạng thái qua backend có thể đưa ra kết quả khác nhau. Cần thử bằng các token/phiên được chuẩn bị có chủ đích và ghi kết quả tại bên ra quyết định.

Trước mở lại dịch vụ, đối soát những thay đổi bảo mật sau mốc phục hồi từ nguồn tin cậy, rồi áp dụng lại theo quy trình đã thiết kế: khóa tài khoản, thu hồi quyền, đổi credential hoặc kết thúc phiên khi cần. Nếu khóa từng bị nghi lộ, không đưa khóa đó trở lại sử dụng chỉ vì nó nằm trong backup.

Với credential khôi phục cũ, phải kiểm tra cả phía đối tác đang dùng credential mới. Một kết nối bị hỏng sau restore có thể là sai lệch giữa hai hệ thống, không phải một lý do để cho phép lại mọi secret đã từng tồn tại.

## 11. Thử tổ hợp sau khi từng phần đã được hiểu

Một kịch bản tích hợp hữu ích trong lab:

```text
T0: Backup realm thử đang dùng khóa K1.
T1: Chuyển ký mới sang K2, giữ K1 cho chuyển tiếp.
T2: Nhận token T2 ký bằng K2 và xác nhận API dùng được.
T3: Mất một instance; kiểm tra các hành trình qua instance còn lại.
T4: Phục hồi riêng dữ liệu tại T0.
T5: Đối chiếu khóa, phiên và những thay đổi quyền sau T0.
```

Kịch bản này đặt ra các câu hỏi mà từng bài thử đơn lẻ có thể chưa trả lời:

- Bản phục hồi biết khóa K2 không, và client đang cache K2 phản ứng thế nào?
- Token cấp sau T0 có còn phù hợp với issuer, khóa và dữ liệu phiên của hệ thống phục hồi không?
- Khóa K1 đã bị gỡ vì lý do bảo mật sau T0 có bị backup đưa trở lại không?
- Quyền đã thu hồi sau T0 được nhận diện và áp dụng lại bằng nguồn nào?
- Có tác vụ nào bên ngoài đã thực hiện nhưng trạng thái phục hồi khiến hệ thống định chạy lại không?

Không đòi hỏi mọi token cũ và mới đều phải hoạt động sau restore. Yêu cầu đúng là hành vi có chính sách rõ ràng, không mở lại quyền trái phép và có đường phục hồi hợp lệ cho người dùng.

## 12. Dấu hiệu lỗi và hướng điều tra

| Dấu hiệu | Hướng điều tra ưu tiên |
| --- | --- |
| Token mới lỗi nhưng token cũ vẫn chạy | Cache/trust khóa mới, `kid`, thuật toán và JWKS |
| Chỉ một API/SP lỗi sau rotation | Cách ứng dụng đó cập nhật khóa/certificate |
| Mất node làm lỗi kéo dài ở một nhóm phiên | Routing, affinity, cluster và trạng thái phiên |
| Readiness xanh nhưng login/refresh lỗi | Hành trình IAM và phụ thuộc cần cho bước đó |
| Restore xong nhưng không ký token được | Nguồn khóa, secret, quyền truy cập và cấu hình provider |
| User/role có đủ nhưng quyền sai | Mốc backup và thay đổi bảo mật chưa được đối soát |
| Chỉ token sau mốc backup gặp lỗi | Khóa/phiên/cấu hình mới không có trong bản phục hồi |
| Tác động bên ngoài bị lặp | Trạng thái workflow và cơ chế chống lặp giữa các hệ thống |

Chỉ thay một biến khi đang chẩn đoán một lỗi chưa hiểu rõ. Restart toàn bộ cluster, xóa cache và thay khóa cùng lúc có thể làm triệu chứng biến mất nhưng không tạo bằng chứng về nguyên nhân hoặc khả năng tái diễn.

## 13. Hồ sơ kết quả và điều kiện chấp nhận

Mỗi bài thử nên có cùng dạng hồ sơ:

```text
Mục tiêu và phạm vi lỗi:
Phiên bản/topology/cấu hình:
Dữ liệu và token đối chứng:
Mốc bắt đầu sự kiện:
Quan sát trên Keycloak, proxy, ứng dụng/API/SP:
Số liệu ảnh hưởng và thời gian khôi phục:
Sai lệch dữ liệu hoặc quyền:
Các bước đối soát và khôi phục đã hoàn tất:
Kết quả: đạt / không đạt / chưa đủ bằng chứng
```

Không lưu private key, credential hoặc bearer token còn hiệu lực trong hồ sơ. Dùng `kid`, mốc thời gian, request ID và định danh tài khoản thử để đối chiếu khi đủ cho mục tiêu.

Một kết luận đạt cần nêu giới hạn: thử mất một instance chưa chứng minh chịu được mất zone; thử restore lab chưa chứng minh mọi nguồn ngoài đã được phục hồi; thử API có cache ấm chưa chứng minh API mới khởi động lấy được khóa.

Kết quả cuối cùng cần chứng minh cả tính liên tục của dịch vụ và tính đúng đắn của kiểm soát truy cập. Hệ thống chỉ được coi là phục hồi tốt khi người hợp lệ có đường sử dụng trở lại, trạng thái danh tính được đối soát và những quyền đã bị cấm không xuất hiện lại ngoài chính sách.
