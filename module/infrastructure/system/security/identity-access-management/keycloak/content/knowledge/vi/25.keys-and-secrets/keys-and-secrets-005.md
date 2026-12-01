# Khóa bị lộ và đánh giá phạm vi token chịu ảnh hưởng

Một khóa ký bị lộ có thể làm mất cơ sở để phân biệt token do Keycloak phát hành với token do kẻ tấn công tự tạo. Đây là sự cố về tính tin cậy của danh tính và quyền truy cập, không chỉ là sự cố cần thay một giá trị bí mật.

Bài học thuộc chương **Khóa và bí mật**, tập trung vào cách xác định loại khóa bị lộ, khoanh vùng realm, token và hệ thống xác thực liên quan, sau đó thu hẹp cửa sổ chấp nhận khóa cũ. Các nguyên tắc áp dụng cho API gateway, ứng dụng web, dịch vụ dùng nhiều ngôn ngữ, nhà cung cấp danh tính liên kết và các hệ thống tích hợp OIDC hoặc SAML với Keycloak.

Sau bài học, người học có thể:

- Phân biệt lộ khóa ký realm, lộ client secret, lộ token riêng lẻ và lộ khóa công khai.
- Xác định token có khả năng bị giả mạo hoặc bị sử dụng trái phép mà không nhầm với token đã được chứng minh là bị khai thác.
- Đánh giá tác động của JWKS cache, xác thực cục bộ, introspection, phiên đăng nhập và offline token.
- Lập kế hoạch thay khóa, loại bỏ lòng tin vào khóa cũ, kiểm chứng tại từng bên xác thực và phục hồi sau sự cố.

## 1. Xác định chính xác thứ đã bị lộ

Câu nói “khóa Keycloak bị lộ” chưa đủ để quyết định ứng phó. Phải xác định vật liệu nào bị lộ, nó cho phép thực hiện thao tác gì và hệ thống nào đang tin nó.

| Vật liệu bị lộ | Khả năng mà kẻ tấn công có thể đạt được | Phạm vi cần điều tra đầu tiên |
|---|---|---|
| Private key ký của realm | Tự tạo chữ ký phù hợp với public key đang được bên nhận tin cậy | Các loại token, assertion và bên xác thực sử dụng khóa đó |
| Secret dùng cho chữ ký đối xứng | Có thể xác thực và tạo chữ ký với cùng secret nếu thuật toán và cấu hình cho phép | Tất cả bên cùng giữ và sử dụng secret đó |
| Client secret | Mạo danh confidential client tại các endpoint chấp nhận phương thức xác thực tương ứng | Client, service account, grant, token exchange và các quyền đã cấp cho client |
| Private key dùng để xác thực client | Mạo danh client sử dụng khóa đó, chẳng hạn trong cấu hình xác thực bằng JWT ký | Client và trust store chứa public key tương ứng |
| Access token cụ thể | Dùng quyền của token đến khi token hết hiệu lực hoặc bị bên nhận từ chối | Subject, audience, quyền và những dịch vụ chấp nhận token |
| Refresh token hoặc offline token | Xin token mới theo trạng thái phiên và chính sách đang áp dụng | Phiên, client, người dùng và các token phát sinh tiếp theo |
| Public key hoặc tài liệu JWKS công khai | Không có khả năng ký mới chỉ từ public key trong hệ mật mã an toàn | Xác minh có thực sự lộ private key hay chỉ lộ dữ liệu vốn công khai |
| Private key giải mã | Có thể giải mã dữ liệu được mã hóa cho khóa đó nếu có ciphertext và điều kiện phù hợp | Dữ liệu mã hóa đã thu thập, giao thức và cách quản lý khóa |
| Quyền quản trị realm hoặc quyền thực thi trên máy chủ Keycloak | Thay cấu hình tin cậy, cấp quyền, lấy secret hoặc tiếp tục sử dụng khả năng ký | Cả control plane và hạ tầng, không giới hạn ở một tệp khóa |

**Lộ client secret không tự động đồng nghĩa với khả năng ký mọi access token của realm.** Kẻ tấn công phải sử dụng các endpoint, grant và quyền mà cấu hình cho phép. Ngược lại, lộ private key ký realm có thể cho phép tạo token mà các dịch vụ xác thực chữ ký cục bộ vẫn tin, dù không có một lần đăng nhập hay một sự kiện phát hành token tương ứng tại Keycloak.

Nếu Keycloak hoặc máy chủ chứa nó vẫn bị kiểm soát, chỉ thay khóa trên chính môi trường đó có thể khiến khóa mới tiếp tục bị sử dụng trái phép. Khôi phục quyền kiểm soát hệ thống là một phần của xử lý sự cố khóa.

## 2. Vì sao chữ ký hợp lệ chưa đủ để tin token?

Trong OIDC, access token và ID token thường được ký. Bên xác thực dùng public key được gắn với issuer để kiểm tra chữ ký, rồi kiểm tra các điều kiện như issuer, audience, thời gian, loại token và chính sách quyền.

Khi private key bị lộ, kẻ tấn công có thể tạo token mang các claim tự chọn và chữ ký hợp lệ với public key tương ứng. Một API chỉ nhìn thấy token và tập khóa tin cậy có thể không phân biệt được token này với token hợp lệ.

```mermaid
sequenceDiagram
    participant KC as Keycloak
    participant A as Kẻ có private key bị lộ
    participant API as API xác thực JWT cục bộ
    participant JWKS as Nguồn public key tin cậy
    API->>JWKS: Nạp public key của issuer
    KC-->>API: Token hợp lệ ký bằng khóa K1
    A-->>API: Token tự tạo, cũng ký bằng K1
    Note over API: Cả hai có thể vượt qua kiểm tra chữ ký
    Note over API: Cần loại bỏ lòng tin vào K1 và kiểm tra đầy đủ các ràng buộc khác
```

Kẻ tấn công vẫn phải đáp ứng những điều kiện mà bên nhận thực sự kiểm tra. Ví dụ, một API yêu cầu `iss` chính xác, `aud` chứa tên API và thuật toán nằm trong danh sách cho phép. Tuy nhiên, các giá trị claim không trở thành đáng tin chỉ vì chúng được ký bằng một khóa đã bị lộ.

### Vai trò và giới hạn của `kid`

`kid` là định danh giúp chọn khóa xác thực. Nó không phải bí mật, bằng chứng về nguồn phát hành hay ranh giới bảo mật độc lập.

- `kid` do bên gửi token cung cấp trong JOSE header và phải được coi là dữ liệu chưa tin cậy trước khi xác thực.
- Đổi `kid` mà vẫn dùng cùng private key bị lộ không khôi phục an toàn.
- Chặn riêng một chuỗi `kid` có thể không đủ nếu bên xác thực thử nhiều khóa, có alias hoặc bỏ qua `kid` khi chọn khóa.
- Bên xác thực phải ràng buộc khóa với issuer và thuật toán cho phép, thay vì tin một khóa bất kỳ do token chỉ đến.

Khi điều tra, nên lập bản đồ **issuer + vật liệu khóa/public-key fingerprint + thuật toán + bên xác thực**. Dùng `kid` như một chỉ mục hỗ trợ đối chiếu.

## 3. Đánh giá phạm vi theo sáu chiều

Một kết luận có ích phải trả lời được “ai có thể làm gì, tại hệ thống nào, trong khoảng thời gian nào, dựa trên bằng chứng gì”.

### 3.1. Realm, tenant và nhà cung cấp danh tính

Liệt kê realm sở hữu khóa, URL issuer và mọi nơi tái sử dụng khóa. Các realm có issuer khác nhau không mặc nhiên chịu ảnh hưởng giống nhau.

Nếu mỗi realm có khóa độc lập và bên nhận kiểm tra issuer đúng cách, lộ khóa của realm A không tự động cho phép giả mạo token của realm B. Phạm vi có thể mở rộng khi:

- Nhiều realm hoặc môi trường dùng lại cùng private key.
- Một trust store chấp nhận cùng public key cho nhiều issuer.
- Ứng dụng bỏ qua hoặc kiểm tra lỏng `iss`.
- Realm bị lộ là nguồn danh tính liên kết cho realm hay ứng dụng khác.
- Kẻ tấn công có thêm quyền quản trị hoặc quyền truy cập hạ tầng chứa những khóa khác.

Với Keycloak làm identity broker, cần xác định chiều tin cậy. Khóa ký của identity provider bên ngoài bị lộ có thể dẫn đến đăng nhập giả vào Keycloak qua provider đó. Khóa ký của Keycloak bị lộ tác động đến những bên tin token hoặc assertion do Keycloak phát hành. Hai chiều này cần các biện pháp chặn khác nhau.

### 3.2. Loại đối tượng và mục đích sử dụng

Không đánh đồng mọi chuỗi token thành một nhóm.

| Đối tượng | Rủi ro cần xem xét khi khóa liên quan bị lộ | Điều kiện cần kiểm chứng |
|---|---|---|
| Access token ký | Giả mạo danh tính, role, scope hoặc quyền truy cập API | Khóa nào ký; API kiểm tra `iss`, `aud`, thuật toán, thời gian và quyền ra sao |
| ID token ký | Giả mạo thông tin đăng nhập để ứng dụng tạo phiên | RP có kiểm tra state, nonce theo flow, audience, issuer và ngữ cảnh đăng nhập hay không |
| Refresh token | Lạm dụng việc xin access token mới | Keycloak có chấp nhận token và trạng thái session/client liên quan hay không |
| Offline token | Duy trì khả năng xin token ngoài vòng đời phiên online thông thường | Offline session, chính sách hết hạn, thu hồi và quyền của client |
| Action token | Lạm dụng luồng như xác minh email hoặc thao tác tài khoản nếu loại token đó dùng khóa bị lộ | Loại action, điều kiện bổ sung, thời hạn và trạng thái sử dụng token |
| SAML assertion hoặc response ký | Giả mạo đăng nhập tại service provider tin khóa đó | Khóa thực tế sử dụng, metadata/trust store, audience, recipient và kiểm tra request/response |
| JWT do hệ thống khác ký | Không trực tiếp bị giả mạo bằng một khóa Keycloak không được hệ thống đó sử dụng | Có dùng lại khóa, broker hoặc trust chain liên quan hay không |

**Không kết luận rằng cứ ký được refresh token là Keycloak chắc chắn cấp token mới.** Endpoint nhận refresh token còn có thể kiểm tra phiên, client, trạng thái người dùng và các điều kiện khác. Phải kiểm thử theo phiên bản và cấu hình đang chạy. Đồng thời, không được dựa vào nhận định này để bỏ qua rủi ro access token tự tạo ở các API xác thực cục bộ.

Tương tự, khả năng tạo ID token có chữ ký hợp lệ không chứng minh mọi ứng dụng đều bị đăng nhập giả thành công. Luồng nhận token và các ràng buộc đăng nhập vẫn có vai trò. Nếu đăng nhập giả đã tạo được phiên ứng dụng, phiên đó có thể tiếp tục tồn tại sau khi khóa cũ đã bị gỡ.

### 3.3. Bên xác thực và cách phân phối khóa

Lập danh sách cả thành phần trực tiếp lẫn thành phần trung gian:

- API gateway, reverse proxy có chức năng xác thực và từng resource server.
- Ứng dụng web xử lý đăng nhập và tự tạo session cookie.
- Dịch vụ nội bộ dùng cùng issuer nhưng ít lưu lượng.
- Job nền, công cụ vận hành và hệ thống đối tác.
- SAML service provider có bản sao metadata hoặc chứng thư được cấu hình thủ công.

Với mỗi bên, ghi nhận nó lấy khóa từ JWKS động, file cố định, biến cấu hình, secret store hay metadata SAML. Một service đã cập nhật khóa không đại diện cho toàn bộ cụm hoặc các dịch vụ còn lại.

### 3.4. Cửa sổ thời gian

Tách các mốc sau:

| Mốc | Ý nghĩa |
|---|---|
| Thời điểm lộ sớm nhất có thể | Giới hạn bắt đầu điều tra theo chứng cứ hiện có |
| Thời điểm phát hiện | Khi đội vận hành biết có sự cố |
| Thời điểm chặn nguồn rò rỉ | Khi đường lấy hoặc sử dụng khóa trái phép được ngăn chặn |
| Thời điểm Keycloak ngừng ký bằng khóa cũ | Chặn phát hành hợp lệ mới bằng khóa đó |
| Thời điểm từng bên xác thực ngừng tin khóa cũ | Chặn token dùng khóa đó tại từng bên |
| Thời điểm xử lý xong phiên và quyền phát sinh | Đóng tác động còn lại từ các lần truy cập đã thành công |

Không dùng thời điểm phát hiện làm điểm bắt đầu mặc định. Một bản sao lưu hoặc bản build chứa private key có thể đã tồn tại từ nhiều tuần trước.

Không dùng thời điểm đổi active key làm điểm kết thúc mặc định. Token giả vẫn có thể được tạo bằng khóa cũ trong lúc bên nhận còn tin khóa đó.

### 3.5. Quyền có thể bị giả mạo hoặc chiếm dụng

Đối với khóa ký bị lộ, không chỉ liệt kê người dùng đang có session. Tại API tin các role trong JWT, kẻ tấn công có thể thử tạo `sub`, role hoặc scope không xuất hiện trong lịch sử cấp token của Keycloak.

Phạm vi thực tế phụ thuộc vào cách API xử lý quyền. Nếu API kiểm tra thêm quyền trong cơ sở dữ liệu nghiệp vụ, trạng thái tài khoản, tenant hoặc chính sách độc lập thì một số hành động có thể vẫn bị chặn. Các kiểm tra đó cần được ghi nhận bằng bằng chứng, không suy đoán.

Với client secret bị lộ, tập trung vào service account role, client scope, grant được bật, quyền exchange hoặc impersonation nếu được cấu hình, và các tài nguyên mà client có thể tiếp cận.

### 3.6. Chứng cứ và mức độ chắc chắn

Nên tách ba nhóm kết luận:

1. **Có khả năng chịu ảnh hưởng:** tin khóa bị lộ hoặc chấp nhận credential đã lộ.
2. **Đã quan sát hoạt động đáng ngờ:** xuất hiện claim, nguồn truy cập, tần suất hoặc hành vi bất thường.
3. **Đã xác nhận bị khai thác:** có bằng chứng cho thấy truy cập hoặc thay đổi trái phép thành công.

Một token giả mạo được xác thực cục bộ có thể không để lại sự kiện đăng nhập hoặc phát hành token tại Keycloak. Không có sự kiện Keycloak tương ứng là một tín hiệu điều tra, không phải bằng chứng rằng API chưa bị truy cập.

## 4. Bẫy lớn: thời hạn token không tự giới hạn khóa đã bị lộ

Với token hợp lệ đã được phát hành, `exp` cùng clock skew và chính sách bên nhận giúp giới hạn thời gian sử dụng. Khi private key bị lộ, kẻ tấn công có thể tự chọn `exp` cho token giả.

Giả sử realm cấu hình access token sống 5 phút. Điều này điều khiển token mà Keycloak phát hành hợp lệ. Nó không bắt một API chỉ kiểm tra chữ ký và `exp` phải từ chối token giả có thời hạn 30 ngày.

Để có giới hạn thời gian độc lập, bên nhận phải thực sự thực thi quy tắc tương ứng, chẳng hạn giới hạn độ dài vòng đời được phép và tính mới của token, hoặc chặn khóa bị lộ. Ngay cả khi có giới hạn độ dài vòng đời, kẻ tấn công vẫn có thể tạo token mới liên tục trong lúc khóa còn được chấp nhận.

### Không thể tin `iat` để xác định token giả được tạo lúc nào

`iat` là claim do người ký đặt. Sau khi khóa bị lộ, kẻ tấn công có thể đặt thời gian phát hành giả, kể cả lùi thời gian.

Vì vậy:

- Không loại token khỏi phạm vi điều tra chỉ vì `iat` trước thời điểm lộ được ước tính.
- Không xem realm/client not-before là biện pháp duy nhất chống khóa ký bị lộ.
- Không dùng một công thức “phát hiện + access token lifespan” làm thời điểm an toàn chung.

Not-before hữu ích đối với những bên có nhận và kiểm tra chính sách này, đặc biệt trong việc xử lý token hợp lệ cũ. Một API xác thực JWT cục bộ có thể không nhận được cập nhật đó. Và việc kiểm tra mốc thời gian không thay thế cho việc loại bỏ khóa mà kẻ tấn công vẫn có thể sử dụng để ký.

## 5. JWKS cache và khóa cũ ở trạng thái thụ động

Trong luân chuyển định kỳ, Keycloak có thể ký token mới bằng khóa mới và tiếp tục công bố khóa cũ để bên nhận xác thực token chưa hết hạn. Cách làm này hỗ trợ tính liên tục của hệ thống.

Khi private key cũ đã bị lộ, tiếp tục tin public key cũ đồng nghĩa với tiếp tục cho phép một nguồn có khả năng giả mạo danh tính.

Cần phân biệt ba hành động:

1. **Ngừng dùng khóa cũ để ký:** token hợp lệ mới chuyển sang khóa khác.
2. **Ngừng cung cấp khóa cũ trong nguồn tin cậy:** JWKS hoặc metadata không còn quảng bá khóa đó theo cấu hình đã chọn.
3. **Làm cho bên xác thực từ chối khóa cũ:** cache, cấu hình tĩnh và mọi bản sao đang chạy đã thực sự áp dụng thay đổi.

Ba hành động không nhất thiết hoàn tất đồng thời. Tên và tác dụng của các tùy chọn key provider cần được kiểm chứng trên phiên bản Keycloak đang vận hành. Phải xác minh kết quả ở JWKS, token mới và từng bên nhận, thay vì suy từ nhãn cấu hình.

### Những câu hỏi phải trả lời về cache

- Cache có thời hạn bao lâu và có tôn trọng cache header không?
- Có giữ khóa cũ khi refresh JWKS thất bại không?
- Có chỉ tải lại khi gặp `kid` chưa biết không? Token dùng `kid` cũ có thể không kích hoạt việc tải lại.
- Có cơ chế làm mới hoặc loại bỏ khóa chủ động không?
- Có replica, vùng triển khai hoặc worker sống lâu chưa nhận cấu hình mới không?
- Có service pin public key hoặc chứng thư bằng cấu hình tĩnh không?

Nếu một API vẫn chấp nhận token dùng khóa cũ từ cache, việc kiểm tra JWKS trên trình duyệt và thấy khóa cũ đã biến mất chưa đủ để đóng sự cố.

## 6. Thu hồi token, đăng xuất và introspection giải quyết phần nào?

### Đăng xuất và thu hồi phiên

Đăng xuất hoặc thu hồi session có thể chặn các hoạt động phụ thuộc vào trạng thái phiên, như nhiều trường hợp làm mới token. Nó cũng giúp xử lý các phiên đã bị chiếm dụng.

Tuy nhiên, một API chỉ kiểm tra chữ ký, claim và thời gian của access token không nhất thiết biết session đã bị thu hồi. API đó vẫn có thể nhận token đến khi điều kiện xác thực của chính nó không còn được đáp ứng.

Với một khóa ký đã bị lộ, cần xử lý đồng thời:

- Lòng tin vào khóa tại các bên nhận.
- Phiên và credential có thể đã bị chiếm dụng.
- Phiên ứng dụng hoặc quyền nghiệp vụ được tạo ra từ đăng nhập giả.

### Introspection

Introspection đưa quyết định trạng thái token về endpoint của authorization server. Nó có thể giúp bên nhận áp dụng các kiểm tra mà xác thực JWT cục bộ không tự có.

Không xem introspection là bảo đảm tuyệt đối rằng mọi JWT tự ký bằng khóa bị lộ đều sẽ bị từ chối. Kết quả còn phụ thuộc loại token, kiểm tra phiên, phiên bản, cấu hình và việc authorization server còn tin khóa đó hay không. Nếu realm hoặc hạ tầng vẫn bị kiểm soát thì bản thân quyết định introspection cũng không còn là điểm tin cậy độc lập.

Nếu dùng introspection như một biện pháp trong ứng phó, cần kiểm thử:

- Token hợp lệ trước và sau thời điểm thu hồi.
- Token dùng khóa cũ sau khi thay cấu hình khóa.
- Hành vi khi endpoint introspection không truy cập được.
- Thời gian cache kết quả `active` tại gateway hoặc resource server.
- Khả năng chịu tải và tác động độ trễ khi tăng lưu lượng introspection.

Chính sách bỏ qua lỗi kiểm tra để tiếp tục cho phép truy cập có thể làm mất tác dụng của biện pháp này.

### Offline token

Offline token cần được kiểm kê riêng cùng offline session. Không mặc định rằng đăng xuất phiên online sẽ loại bỏ mọi khả năng lấy token mới bằng offline token.

Thời hạn và cách thu hồi phụ thuộc chính sách offline session và client đang áp dụng. Khi điều tra, phải xác minh các trạng thái này tại Keycloak và kiểm thử việc refresh sau thu hồi. Không dùng thời hạn access token để suy ra thời gian sống của offline access.

## 7. Quy trình đánh giá và ứng phó

### Bước 1: Xác nhận vật liệu bị lộ và bảo toàn bằng chứng

Ghi nhận loại khóa/secret, realm/client liên quan, thuật toán, public-key fingerprint, định danh key provider, nguồn rò rỉ và các mốc thời gian có chứng cứ.

Bảo toàn audit log, cấu hình liên quan, thông tin triển khai và bằng chứng về nơi chứa khóa. Không sao chép private key hoặc toàn bộ bearer token vào ticket, chat hay báo cáo phổ thông. Nếu cần đối chiếu, dùng định danh và dấu vết phù hợp, lưu vật liệu nhạy cảm trong khu vực điều tra được kiểm soát.

### Bước 2: Lập danh mục bên tin cậy

Có thể dùng bảng điều tra sau:

| Bên nhận | Issuer/realm | Loại dữ liệu | Nguồn khóa | Cache | Kiểm tra bổ sung | Trạng thái chặn khóa cũ |
|---|---|---|---|---|---|---|
| Gateway công khai | realm học tập | Access token | JWKS | Cần xác minh | Audience, scope | Chưa kiểm chứng |
| API điểm số | realm học tập | Access token | JWKS | Cần xác minh | Tenant và quyền nghiệp vụ | Chưa kiểm chứng |
| Cổng quản trị | realm học tập | ID token | Thư viện OIDC | Cần xác minh | Nonce theo flow, session ứng dụng | Chưa kiểm chứng |
| Hệ thống đối tác | realm học tập | SAML assertion | Chứng thư cấu hình tĩnh | Không cập nhật tự động | Audience, recipient | Cần phối hợp cập nhật |

Không ghi “đã an toàn” chỉ vì bên nhận dùng thư viện phổ biến. Phải xác định cấu hình thực tế và kiểm chứng hành vi.

### Bước 3: Chặn nguồn khai thác và khôi phục khả năng ký an toàn

Nếu private key ký realm bị lộ:

1. Chặn nguồn rò rỉ hoặc quyền sử dụng trái phép; xử lý tài khoản và hạ tầng liên quan.
2. Tạo hoặc đưa vào sử dụng khóa mới trong môi trường đã được kiểm soát.
3. Chuyển phát hành hợp lệ sang khóa mới và xác minh token mới có chữ ký đúng.
4. Loại bỏ lòng tin vào khóa cũ tại nguồn phân phối và các bên nhận.
5. Chấp nhận rằng token hợp lệ ký bằng khóa cũ cũng có thể bị từ chối; chuẩn bị yêu cầu đăng nhập lại và xử lý gián đoạn.

Nếu chỉ client secret bị lộ, trọng tâm là xoay secret hoặc credential client, chặn grant/quyền bị lạm dụng, thu hồi phiên/token liên quan và kiểm tra hoạt động của client. Thay toàn bộ khóa ký realm không trực tiếp ngăn việc tiếp tục xác thực bằng client secret cũ.

### Bước 4: Kiểm chứng từng bên nhận

Trong môi trường kiểm thử được cho phép, chuẩn bị bộ kiểm tra có mục tiêu:

| Kiểm tra | Kết quả mong đợi sau xử lý |
|---|---|
| Token hợp lệ dùng khóa mới, đúng issuer/audience | Được chấp nhận theo quyền thực tế |
| Token chưa hết hạn nhưng ký bằng khóa đã bị lộ | Bị từ chối tại tất cả bên đã loại bỏ lòng tin |
| Token sai issuer hoặc audience | Bị từ chối dù chữ ký phù hợp với một khóa đã biết |
| Token hết hạn hoặc sai thuật toán cho phép | Bị từ chối |
| Refresh/offline token thuộc phiên đã thu hồi | Không cấp token mới theo chính sách thu hồi đã kiểm chứng |
| Phiên ứng dụng được xác định là trái phép | Không tiếp tục cho phép thao tác |
| Một replica vừa khởi động lại hoặc mất kết nối JWKS | Tuân thủ chính sách an toàn đã lựa chọn, không tự khôi phục khóa cũ |

Không tạo token có quyền quản trị trên hệ thống thật chỉ để chứng minh rủi ro nếu chưa có phạm vi kiểm thử tương ứng. Có thể dùng tài khoản kiểm thử và tài nguyên cô lập để kiểm chứng cơ chế từ chối khóa cũ.

### Bước 5: Điều tra tác động đã xảy ra

Đối chiếu log tại API, gateway, ứng dụng, Keycloak và dữ liệu nghiệp vụ. Tìm các tín hiệu như:

- Subject hoặc role không phù hợp với cấu hình tài khoản tại thời điểm tương ứng.
- `iss`, `aud`, `azp`, scope hay thời hạn token khác mẫu hợp lệ bình thường.
- Truy cập đặc quyền không có chuỗi đăng nhập hoặc cấp token dự kiến.
- Dùng danh tính đã bị khóa hoặc đã bị thu hồi quyền.
- Tạo tài khoản quản trị, thay role/group, thay cấu hình client, thêm identity provider hoặc thay đổi secret.
- Xuất dữ liệu, thay thông tin thanh toán hoặc thực hiện hành động nghiệp vụ nhạy cảm.

Các claim bất thường là dấu hiệu, không phải máy phân loại hoàn hảo. Kẻ tấn công có thể bắt chước mẫu claim bình thường. Kết luận cần ghép chứng cứ xác thực với kết quả nghiệp vụ.

### Bước 6: Xử lý các hậu quả còn tồn tại

Một lần đăng nhập giả có thể tạo ra session cookie của ứng dụng; một API call có thể tạo API key riêng, tài khoản mới hoặc cấp quyền vĩnh viễn. Việc gỡ public key cũ không tự đảo ngược các thay đổi đó.

Rà soát và thu hồi những tài sản phát sinh trái phép, phục hồi cấu hình, đánh giá dữ liệu đã bị truy cập, sau đó xác nhận không còn đường duy trì truy cập liên quan.

## 8. Ví dụ: một realm học tập và ba hệ thống xác thực

Một nền tảng học tập có realm `learning`, khóa ký K1 và ba hệ thống:

- Gateway tải JWKS tự động.
- API điểm số xác thực JWT trong từng replica.
- Hệ thống báo cáo đối tác nhận SAML và cấu hình chứng thư thủ công.

Lúc 10:00, đội vận hành phát hiện private key K1 trong một gói triển khai có thể được tải xuống. Gói đó đã xuất hiện từ 08:00. Đội tạo K2, chuyển ký mới lúc 10:10 và ngừng công bố K1 lúc 10:15.

Kết quả điều tra cache cho thấy:

| Hệ thống | Quan sát | Kết luận |
|---|---|---|
| Gateway | Token K1 bị từ chối từ 10:18 | Điểm này đã chặn chữ ký K1 sau mốc kiểm chứng |
| API điểm số | Một replica vẫn nhận token K1 lúc 10:25 | Phạm vi còn mở tại replica đó |
| Báo cáo đối tác | Chứng thư K1 vẫn trong trust store | Tiếp tục có nguy cơ chấp nhận assertion K1 nếu cấu hình sử dụng cùng khóa này |

Ba kết luận cần tránh:

1. “Access token sống 5 phút nên 10:15 là hết rủi ro.” Token giả có thể có `exp` do kẻ tấn công tự chọn.
2. “JWKS đã hết K1 nên mọi nơi đã an toàn.” Bản sao cache và trust store tĩnh chưa chắc đã thay đổi.
3. “Keycloak không có login lạ nên không có truy cập trái phép.” Token giả có thể đi thẳng tới API.

Kết luận hợp lý hơn: phạm vi điều tra bắt đầu ít nhất từ 08:00 theo chứng cứ hiện có; gateway đã có bằng chứng từ chối K1 từ 10:18; API điểm số và đối tác vẫn cần xử lý. Đồng thời phải kiểm tra phiên ứng dụng và thay đổi nghiệp vụ phát sinh trong cửa sổ sự cố.

Nếu sau đó phát hiện gói triển khai được tạo từ một bản sao lưu cũ hơn, phải mở rộng mốc điều tra. Không giữ nguyên phạm vi chỉ vì báo cáo ban đầu đã được phát hành.

## 9. Đọc metadata và JWKS để hỗ trợ điều tra

Các lệnh dưới đây chỉ đọc thông tin công khai của một realm ví dụ; thay hostname và realm theo môi trường được phép khảo sát. Không dùng kết quả này để suy rằng private key còn an toàn.

```bash
# Đọc discovery document để biết issuer và địa chỉ JWKS được công bố.
curl --fail --silent --show-error \
  'https://sso.example.com/realms/learning/.well-known/openid-configuration' \
  | jq '{issuer, jwks_uri}'

# Kiểm kê các khóa công khai đang được công bố ở endpoint đã xác minh.
curl --fail --silent --show-error \
  'https://sso.example.com/realms/learning/protocol/openid-connect/certs' \
  | jq '.keys[] | {kid, kty, alg, use}'
```

Những lệnh này giúp trả lời “Keycloak hiện công bố gì”. Chúng không trả lời “mỗi bên xác thực đang giữ gì trong bộ nhớ”. Để biết khóa nào thực sự được tin, phải kiểm tra cache/cấu hình hoặc quan sát kết quả xác thực tại bên nhận.

Nếu giải mã JWT để xem header và claim trong điều tra, cần ghi rõ đó là **dữ liệu chưa được xác thực** cho đến khi hoàn tất kiểm tra chữ ký và các ràng buộc liên quan. Tránh đưa bearer token thật lên công cụ giải mã trực tuyến.

## 10. Khi nào có thể kết thúc xử lý khẩn cấp?

Một tiêu chí kết thúc cần dựa trên hành vi hệ thống, không chỉ dựa trên việc đã tạo khóa mới:

- Nguồn rò rỉ và quyền sử dụng khóa trái phép đã được chặn; môi trường tạo/sử dụng khóa mới đã được kiểm soát.
- Những bên nhận trong phạm vi đã từ chối khóa bị lộ, bao gồm cache, replica và trust store tĩnh.
- Token/phiên liên quan đã được xử lý theo loại, có kiểm chứng refresh và offline access khi áp dụng.
- Phiên ứng dụng, credential và quyền phát sinh từ truy cập trái phép đã được rà soát.
- Cửa sổ thời gian, mức độ chắc chắn, bằng chứng và những điểm chưa xác minh đã được ghi nhận.
- Hoạt động hợp lệ bằng khóa mới đã được kiểm tra để bảo đảm phục hồi dịch vụ.

Nếu chưa xác minh được một đối tác hoặc một service ít hoạt động, phải ghi rõ phạm vi còn mở và lựa chọn chặn/cô lập phù hợp. Không coi thiếu thông tin là bằng chứng an toàn.

## 11. Củng cố thiết kế sau sự cố

Sau khi khống chế sự cố, các cải tiến có giá trị gồm:

- Dùng khóa độc lập giữa môi trường và giữa các miền tin cậy phù hợp, tránh tái sử dụng private key rộng rãi.
- Hạn chế khả năng xuất private key; cân nhắc hệ thống lưu trữ và sử dụng khóa chuyên dụng theo yêu cầu vận hành.
- Kiểm kê bên xác thực, nguồn khóa và cơ chế cache để có thể loại bỏ lòng tin khẩn cấp.
- Kiểm tra issuer, audience và thuật toán tại từng API; không cho phép token tự quyết định nguồn khóa được tin.
- Giảm quyền client và service account, giới hạn các grant và đường token exchange theo nhu cầu.
- Ghi log đủ để liên kết xác thực với hành động nghiệp vụ mà không lưu bearer token hoặc secret thô.
- Diễn tập luân chuyển khẩn cấp, bao gồm từ chối khóa cũ, xử lý offline session và cập nhật bên SAML.

Điểm cốt lõi là tách hai mục tiêu: **khôi phục việc phát hành bằng khóa an toàn** và **buộc mọi bên nhận ngừng tin khóa đã bị lộ**. Đánh giá phạm vi token chỉ đầy đủ khi xét cả các hệ thống xác thực, trạng thái phiên và tác động nghiệp vụ đã phát sinh.