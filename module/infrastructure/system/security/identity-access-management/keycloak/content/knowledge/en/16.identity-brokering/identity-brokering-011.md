# Xử lý đổi khóa, mất kết nối hoặc ngừng nhà cung cấp

Một cấu hình identity brokering có thể hoạt động bình thường nhiều tháng rồi thất bại khi IdP đổi khóa ký, chứng thư hết hạn, đường mạng bị gián đoạn hoặc nhà cung cấp bị ngừng sử dụng. Các tình huống này có biểu hiện giống nhau ở phía người dùng: **không đăng nhập được**. Tuy nhiên, cách xử lý an toàn rất khác nhau.

Luân chuyển khóa cần một giai đoạn chuyển tiếp có kiểm soát. Mất kết nối cần khoanh vùng đúng phụ thuộc và tránh làm quá tải hệ thống. Ngừng IdP cần bảo đảm người dùng có đường truy cập thay thế mà không làm mất liên kết với dữ liệu và quyền của tài khoản cũ.

Bài học thuộc chương **Identity brokering** của `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK`. Nội dung tập trung vào quan hệ tin cậy, giao thức, phiên và vận hành Keycloak có tính sẵn sàng cao; không phụ thuộc Java, Spring hay công nghệ ứng dụng.

## 1. Xác định đúng đối tượng đang thay đổi

“Đổi chứng chỉ” là mô tả quá rộng. Trước khi thao tác, cần phân biệt:

| Thành phần | Mục đích | Bên cần cập nhật hoặc kiểm tra |
|---|---|---|
| Khóa ký token/assertion của upstream | Chứng minh nguồn và tính toàn vẹn của kết quả xác thực | Keycloak cần đúng khóa công khai để xác minh |
| Chứng thư TLS của endpoint upstream | Bảo vệ kết nối HTTPS | Hạ tầng kết nối ra ngoài của Keycloak cần tin cậy chuỗi chứng thư và hostname |
| Client secret của broker tại OIDC IdP | Xác thực Keycloak với token endpoint theo cơ chế được chọn | Keycloak và app registration tại upstream |
| Khóa của Keycloak dùng ký yêu cầu tới upstream | Xác thực yêu cầu hoặc client assertion | Upstream cần tin đúng khóa của broker |
| Khóa giải mã tại phía nhận | Đọc token/assertion được mã hóa | Bên nhận phải giữ private key cần thiết trong giai đoạn chuyển tiếp |
| Khóa realm Keycloak ký kết quả cho ứng dụng | Quan hệ tin cậy giữa ứng dụng và Keycloak | Các client/API kiểm tra kết quả do Keycloak phát hành |

Đổi khóa realm không tự sửa việc Keycloak đang không xác minh được chữ ký của IdP ngoài. Đổi secret OIDC cũng không phải cùng thao tác với đổi khóa ký token bất đối xứng của provider.

Phân biệt này giúp chọn đúng người chịu trách nhiệm, nguồn cấu hình và tiêu chí kiểm thử.

## 2. Lập hồ sơ phụ thuộc cho từng provider

Mỗi provider nên có một hồ sơ vận hành tối thiểu:

- Realm và alias đang sử dụng.
- Issuer hoặc Entity ID được tin cậy.
- Các endpoint đăng nhập, token, UserInfo, khóa, metadata và logout có liên quan.
- Cách lấy khóa: JWKS, metadata SAML hay khóa/chứng thư cấu hình tĩnh.
- Thuật toán và chính sách xác minh đang chấp nhận.
- Cơ chế xác thực client và tham chiếu tới secret/khóa.
- Thời hạn chứng thư, lịch luân chuyển và người liên hệ phía upstream.
- Hành vi cache, timeout và kết nối ra ngoài theo phiên bản triển khai.
- Các client, tổ chức, tenant và flow đang phụ thuộc provider.
- Những nhóm người dùng chỉ có đường đăng nhập qua provider này.
- Các chức năng dùng token upstream để gọi API ngoài, nếu có.

Không lưu private key hoặc secret vào hồ sơ chia sẻ rộng rãi. Hồ sơ cần tên tham chiếu, chủ sở hữu và phiên bản cấu hình, không cần bản sao credential.

Trong mô hình nhiều node, phải biết node nào có thể truy cập endpoint nào. Một lần kiểm tra từ máy quản trị không chứng minh tất cả node Keycloak có cùng DNS, trust store, firewall và nguồn secret.

## 3. Luân chuyển khóa ký OIDC có kế hoạch

### 3.1. JWKS giúp công bố nhiều khóa

Với xác minh chữ ký bất đối xứng, upstream có thể công bố tập khóa tại `jwks_uri`. Token dùng `kid` để chỉ khóa ký tương ứng. Quy trình rollover thường công bố khóa mới cùng khóa cũ, bắt đầu ký bằng khóa mới rồi giữ khóa công khai cũ đủ lâu cho giai đoạn chuyển tiếp. [OpenID Connect Core: Rotation of Asymmetric Signing Keys](https://openid.net/specs/openid-connect-core-1_0.html#RotateSigKeys).

Ví dụ vòng đời:

```mermaid
flowchart LR
    A[Chỉ khóa K1 được dùng] --> B[Công bố K1 và K2]
    B --> C[Bắt đầu ký bằng K2]
    C --> D[Giữ K1 để xác minh dữ liệu cũ còn hợp lệ]
    D --> E[Loại K1 khi hết điều kiện chuyển tiếp]
```

Đây là quy trình cho luân chuyển bình thường. Nếu private key đã bị lộ, không mặc định giữ giai đoạn chấp nhận khóa cũ như khi bảo trì thông thường.

### 3.2. Các bước phối hợp

1. **Xác nhận nguồn thay đổi.** Nhận lịch và thông tin từ kênh quản trị đã được xác thực, không từ một lỗi token hoặc một URL do người dùng gửi.
2. **Kiểm tra cấu hình hiện tại.** Issuer, JWKS URL, thuật toán và cơ chế xác minh phải đúng với provider.
3. **Công bố khóa mới trước thời điểm ký mới.** Giúp các thành phần có cơ hội thấy tập khóa mới.
4. **Thử token ký bằng khóa mới trong môi trường đại diện.** Kiểm tra đúng issuer, audience, thời gian và thuật toán, không chỉ tìm thấy `kid`.
5. **Kiểm tra mọi node.** Bao gồm node đang có cache và node vừa khởi động với cache lạnh.
6. **Theo dõi sau khi upstream đổi khóa ký.** Phân biệt lỗi thiếu khóa, chữ ký sai và endpoint khóa không truy cập được.
7. **Kết thúc giai đoạn chuyển tiếp.** Loại khóa cũ khi các artifact liên quan không còn cần được chấp nhận theo chính sách.

Thời gian giữ khóa cũ phải dựa trên vòng đời dữ liệu mà bên xác minh thực sự chấp nhận, sai lệch đồng hồ, phân phối cấu hình và cache. Không dùng một con số tùy ý như “giữ thêm một giờ” cho mọi provider.

### 3.3. Hành vi khóa trong Keycloak

Provider OIDC có thể dùng **Use JWKS URL** để tải khóa từ endpoint cấu hình, hoặc dùng khóa công khai cấu hình tĩnh. Với cấu hình tĩnh, việc upstream thay khóa đòi hỏi cập nhật phù hợp tại Keycloak. [Cấu hình OIDC Identity Provider](https://www.keycloak.org/docs/latest/server_admin/#_identity_broker_oidc).

Nếu thiết kế cần chấp nhận đồng thời nhiều khóa nhưng cơ chế tĩnh đang dùng không biểu đạt được giai đoạn đó, cần thay đổi kế hoạch tích hợp hoặc cơ chế lấy khóa theo khả năng được hỗ trợ. Không giả định một ô chứa khóa có thể nhận bất kỳ định dạng tập khóa nào.

`kid` chỉ hỗ trợ chọn khóa; nó không phải bằng chứng tin cậy. Không lấy URL bất kỳ từ header token rồi tải khóa để chấp nhận token đó. Endpoint và issuer phải đến từ quan hệ tin cậy đã cấu hình.

Nên dùng key ID rõ ràng cho khóa mới theo khả năng của upstream. Việc thay nội dung khóa nhưng giữ nguyên định danh có thể tương tác không thuận lợi với cache và làm việc chẩn đoán khó hơn.

## 4. Cache khóa và tác động trong cụm Keycloak

Một node có khóa trong cache có thể xử lý khác một node vừa khởi động. Nếu JWKS tạm lỗi, node đang có khóa phù hợp có thể vẫn xác minh được dữ liệu hợp lệ theo cơ chế đang dùng, còn node cần lấy khóa mới có thể thất bại.

Keycloak có cấu hình public-key storage liên quan thời gian cache và khoảng cách tối thiểu giữa các lần tải khóa. Cơ chế giới hạn tải lại giúp tránh biến những yêu cầu có `kid` không tồn tại thành bão truy cập endpoint khóa. [All provider configuration: public-key-storage](https://www.keycloak.org/server/all-provider-config).

Cần kiểm tra:

| Tình huống | Điều cần quan sát |
|---|---|
| Token dùng khóa đã có trong cache | Kết quả xác minh đúng và không phụ thuộc giả định sai về endpoint |
| Token dùng khóa mới | Khóa được tải theo cơ chế hỗ trợ và chữ ký được kiểm tra |
| Nhiều yêu cầu cùng có `kid` chưa biết | Không tạo lượng tải lại mất kiểm soát |
| JWKS lỗi khi cache lạnh | Thất bại có kiểm soát, không bỏ qua xác minh |
| Các node có trạng thái cache khác nhau | Hành vi hội tụ theo kế hoạch, có thể tìm node lỗi |
| Upstream trả tập khóa sai hoặc rỗng | Không tự chấp nhận token bằng khóa tùy ý |

Không coi việc đổi một giá trị cache là cách sửa mọi lỗi. Giảm khoảng tải lại quá thấp có thể làm tăng tải; tăng quá cao có thể làm chậm khả năng nhận thay đổi. Cần chọn theo đặc tính provider và yêu cầu vận hành.

Trong xử lý sự cố, không dùng khởi động lại toàn bộ cụm như thao tác đầu tiên chỉ để “xóa cache”. Nó có thể khiến mọi node cùng cần lấy khóa từ endpoint đang lỗi. Dùng cơ chế quản trị được hỗ trợ và kiểm chứng tác động của nó trong phiên bản triển khai.

## 5. Luân chuyển chứng thư SAML

### 5.1. Kiểm tra đúng loại khóa

Với SAML, cần biết đang đổi khóa ký của IdP, khóa ký AuthnRequest của broker hay khóa để giải mã assertion. Chúng có hướng tin cậy khác nhau.

Ví dụ, khi IdP đổi khóa ký, Keycloak cần tập chứng thư xác minh phù hợp. Khi Keycloak đổi khóa giải mã, IdP phải biết khóa công khai mới để mã hóa cho đúng bên nhận; Keycloak có thể còn cần private key cũ để đọc dữ liệu được tạo trong giai đoạn chuyển tiếp.

Không áp dụng nguyên xi quy trình giữ khóa công khai ký cho private key giải mã. Mục đích và điều kiện kết thúc chuyển tiếp cần được thiết kế riêng.

### 5.2. Metadata động và cấu hình tĩnh

Trong các phiên bản hỗ trợ cấu hình tương ứng, provider SAML có thể lấy chứng thư từ metadata descriptor URL hoặc dùng danh sách **Validating X509 Certificates** khi không dùng nguồn động. Khả năng nạp lại và cache phụ thuộc cấu hình, binding và phiên bản; cần đối chiếu tài liệu của bản đang chạy. [Cấu hình SAML Identity Provider của Keycloak](https://www.keycloak.org/docs/latest/server_admin/#_saml_v2_0_identity_providers).

Các bước cho rollover khóa ký bình thường:

1. Lấy metadata hoặc chứng thư mới qua nguồn được tin cậy.
2. Kiểm tra Entity ID, endpoint và khóa với chủ sở hữu IdP.
3. Cấu hình hoặc công bố khóa mới theo cơ chế hỗ trợ, có khoảng chấp nhận chuyển tiếp phù hợp.
4. Thử response/assertion ký bằng khóa mới.
5. Thử cả binding và flow mà sản phẩm thực sự dùng.
6. Đối chiếu kết quả trên các node và trạng thái cache khác nhau.
7. Loại chứng thư cũ khi điều kiện chuyển tiếp đã kết thúc.

Không import mù toàn bộ metadata chỉ để thay chứng thư nếu thao tác có thể đồng thời đổi endpoint hoặc entity ID ngoài ý muốn. Cần so sánh thay đổi trước khi áp dụng.

Một chứng thư TLS mới cho trang SSO không tự là chứng thư ký assertion mới. Cũng không nên kết luận rằng chứng thư ký trong metadata phải được tin như một chứng thư HTTPS qua cùng quy trình CA. Quan hệ tin cậy SAML cần được xác lập đúng theo thiết kế của hai bên.

## 6. Khoanh vùng mất kết nối theo từng điểm giao tiếp

Một IdP có nhiều endpoint và nhiều đường mạng. “IdP đang mở được trong trình duyệt” không chứng minh Keycloak truy cập được token endpoint hoặc endpoint khóa.

| Điểm lỗi | Dấu hiệu thường gặp | Hướng kiểm tra |
|---|---|---|
| Authorization endpoint | Không chuyển đến được trang đăng nhập ngoài | Trình duyệt, DNS công khai, URL, chính sách upstream |
| Callback về Keycloak | Người dùng xác thực xong nhưng không trở về đúng | Redirect URI/ACS, public hostname, proxy, HTTPS |
| Token endpoint | Có code nhưng không hoàn tất OIDC broker | Kết nối ra từ node, client authentication, timeout, quota |
| JWKS hoặc metadata | Lỗi thiếu khóa/xác minh sau rotation | Endpoint tin cậy, DNS, TLS, nội dung và cache |
| UserInfo hoặc API hồ sơ | Đăng nhập thiếu dữ liệu hoặc thất bại ở bước lấy hồ sơ | Scope, token upstream, quota và endpoint |
| Logout endpoint | Đăng xuất không đồng bộ như mong muốn | Khả năng giao thức, endpoint, phiên từng lớp |
| Hệ thống secret | Chỉ một số node không xác thực client được | Quyền truy cập, phiên bản secret, thời điểm xoay |

Kiểm tra kết nối bằng công cụ vận hành phù hợp từ đúng mạng và node, nhưng không đưa token hoặc secret vào lệnh dễ bị ghi lịch sử. HTTP trả được dữ liệu cũng chưa chứng minh toàn bộ giao thức xác thực hợp lệ.

### 6.1. Timeout và retry có giới hạn

Timeout cần ngăn một provider chậm giữ tài nguyên quá lâu. Tuy nhiên, retry không phải lúc nào cũng an toàn: authorization code hoặc giao dịch một lần có thể đã được xử lý trước khi phản hồi bị mất.

Cần xác định khả năng retry cho từng loại yêu cầu, giới hạn tổng thời gian và hành vi khi kết quả không chắc chắn. Không cho trình duyệt và backend cùng lặp vô hạn, vì chúng có thể khuếch đại một sự cố nhỏ thành lượng yêu cầu lớn.

Nếu kiến trúc thêm circuit breaker hoặc cơ chế giảm tải, ghi rõ nó nằm ở đâu và cách hồi phục. Không giả định mọi Keycloak provider tự có cùng cơ chế này.

### 6.2. Chuyển phương thức dự phòng không được hạ chính sách

Một tài khoản chỉ liên kết với IdP A không tự có quyền đăng nhập bằng IdP B. Thêm nút B vào trang lỗi cũng không tạo ra bằng chứng liên kết tài khoản.

Phương án dự phòng cần được chuẩn bị từ trước: đường đăng nhập khác đã được chứng minh, tài khoản quản trị khẩn cấp được kiểm soát hoặc quy trình khôi phục có mức bảo đảm phù hợp. Không cấp hàng loạt mật khẩu tạm thời hay auto-link theo email để vượt qua sự cố upstream.

## 7. Phạm vi ảnh hưởng tới phiên và token đã cấp

Khi upstream mất kết nối, cần phân biệt:

- Đăng nhập mới cần upstream.
- Phiên Keycloak đã có.
- Phiên riêng tại ứng dụng.
- Access token do Keycloak đã phát hành.
- Nhu cầu refresh hoặc gọi API bằng token upstream.

Một access token do Keycloak ký có thể vẫn được API xác minh theo vòng đời và chính sách của nó dù upstream đang lỗi. Ngược lại, một chức năng cần gọi API của upstream có thể thất bại ngay. Hành vi refresh phiên hoặc token phải được kiểm tra theo cấu hình; không suy ra mọi đường đều gọi lại IdP ở mỗi lần.

Điều này có hai hệ quả:

1. Trong sự cố sẵn sàng thông thường, không nên tự đăng xuất mọi người chỉ vì một endpoint tạm lỗi nếu thiết kế không yêu cầu điều đó.
2. Trong sự cố mất tin cậy, chỉ ngừng đăng nhập mới có thể chưa đủ để chặn phiên đã được tạo từ nguồn bị xâm nhập.

Quy trình vận hành cần có quyết định riêng cho từng loại sự cố và từng nhóm tài nguyên. Việc duy trì phiên hợp lệ trong khi upstream gián đoạn là một lựa chọn chính sách, không phải bỏ qua kiểm tra token.

## 8. Khi nghi ngờ khóa ký bị lộ

Đây là xử lý sự cố bảo mật, khác với bảo trì theo lịch. Nếu khóa ký upstream bị lộ, dữ liệu ký bằng khóa đó có thể không còn đáng tin, dù chữ ký hợp lệ về mặt mật mã.

Một quy trình cần xem xét:

1. Xác minh thông tin qua kênh quản trị đáng tin cậy và xác định khoảng thời gian ảnh hưởng.
2. Tạm ngăn các đường xác thực không còn đáp ứng quan hệ tin cậy nếu cần.
3. Thay nguồn khóa hoặc cấu hình để từ chối khóa bị ảnh hưởng theo kế hoạch xử lý.
4. Kiểm tra cache trên toàn cụm; gỡ khóa khỏi endpoint chưa chắc mọi bên đã bỏ khóa trong cache.
5. Đánh giá các phiên, user mới, broker link, credential và quyền được tạo hoặc thay đổi trong khoảng sự cố.
6. Thu hồi hoặc hạn chế phiên/token theo cơ chế được hỗ trợ và chính sách ứng dụng.
7. Khôi phục với khóa và cấu hình mới đã xác minh, rồi tiếp tục giám sát.

Không rollback về khóa bị lộ chỉ để giảm lỗi đăng nhập. Rollback chỉ có ý nghĩa khi cấu hình trước vẫn đáp ứng điều kiện tin cậy của tình huống hiện tại.

Cần nhớ Keycloak có thể đã phát hành token riêng sau khi chấp nhận một kết quả upstream. Việc ngừng tin khóa upstream không tự sửa lại những token Keycloak đã phát hành. Các API xác minh token độc lập cũng cần được tính đến khi chọn cách dừng truy cập.

Nếu chỉ client secret bị lộ, phân tích theo khả năng mà secret đó cấp cho bên sử dụng. Không tự kết luận đó là cùng phạm vi với lộ private key ký token của toàn IdP; cũng không bỏ qua các token hoặc quyền đã có thể bị lấy nhờ secret.

## 9. Ngừng một provider theo kế hoạch

### 9.1. Kiểm kê trước khi tắt

Trước ngày ngừng, cần xác định:

- Những tài khoản đang liên kết với provider.
- Tài khoản nào chỉ có duy nhất đường đăng nhập đó.
- Tenant, tổ chức và client nào coi provider là đường bắt buộc.
- Default redirector, `kc_idp_hint`, trang đăng nhập và tài liệu đang tham chiếu alias.
- Ứng dụng hoặc tác vụ đang dùng token upstream được lưu.
- Yêu cầu lưu dữ liệu kiểm toán, hồ sơ và lịch sử tài khoản.

Không xóa người dùng chỉ vì provider bị ngừng. Người dùng còn có dữ liệu nghiệp vụ, quyền và các phương thức xác thực khác có thể cần giữ lại theo chính sách.

### 9.2. Chuyển liên kết khi provider cũ còn hoạt động

Thời điểm tốt để chuyển là khi người dùng vẫn chứng minh được quyền kiểm soát tài khoản qua đường cũ. Hành trình có thể gồm:

1. Xác thực tài khoản hiện tại bằng cơ chế được chấp nhận.
2. Yêu cầu người dùng xác thực ở provider mới.
3. Kiểm tra xung đột và ghi liên kết mới theo chính sách.
4. Giữ nguyên user ID nội bộ khi mục tiêu là tiếp tục cùng tài khoản.
5. Kiểm tra quyền và ngữ cảnh tenant sau khi đăng nhập qua đường mới.
6. Xác nhận có đường khôi phục phù hợp trước khi gỡ đường cũ.

Không đổi issuer của một provider hiện có rồi giả định subject của nhà cung cấp mới tương ứng với subject cũ. Cùng chuỗi subject ở hai issuer có thể là hai người khác nhau. Việc thay alias hoặc app registration cũng có thể ảnh hưởng callback và liên kết.

Một kế hoạch chuyển nguồn danh tính cần khóa đối chiếu có thẩm quyền hoặc bằng chứng quyền kiểm soát cả hai phía. Gộp theo email chỉ để giảm số tài khoản cần xử lý có thể tạo đường chiếm tài khoản.

### 9.3. Tắt có thể hoàn tác trước khi xóa

Khi đến ngày ngừng, ưu tiên một giai đoạn vô hiệu hóa có kiểm soát trước khi xóa cấu hình nếu chính sách cho phép. Đồng thời cập nhật mọi nơi đang hướng người dùng tới provider cũ.

Cần phân biệt ba việc:

| Thao tác | Mục tiêu | Điều không nên mặc định |
|---|---|---|
| Ẩn nút đăng nhập | Điều chỉnh giao diện | Provider đã không thể được gọi bằng đường khác |
| Vô hiệu provider | Dừng sử dụng theo cấu hình của realm | Mọi phiên/token đã phát hành đều mất hiệu lực ngay |
| Xóa cấu hình | Loại bỏ quan hệ tích hợp khỏi cấu hình | Dữ liệu và liên kết có thể phục hồi đầy đủ bằng cách tạo lại cùng tên |

Trước khi xóa, kiểm tra hành vi và phương án khôi phục của đúng phiên bản triển khai. Không dựa vào giả định rằng tạo lại một provider cùng alias sẽ khôi phục mọi trạng thái trước đó.

### 9.4. Hoàn tất thu hồi ở phía ngoài

Sau khi người dùng và ứng dụng đã chuyển, cần xử lý app/SP registration cũ, secret, khóa riêng, quyền API và token upstream theo chính sách của hai bên. Nếu có dữ liệu cần giữ lại, hạn chế phạm vi truy cập và ghi rõ mục đích lưu.

Ngừng tích hợp trong Keycloak nhưng để app registration cũ và secret còn hoạt động tại upstream có thể giữ lại một quan hệ truy cập không còn ai quản lý.

## 10. Trường hợp provider ngừng đột ngột

Khi không còn xác thực được ở provider cũ, việc chuyển tài khoản khó hơn vì mất một nguồn chứng minh quyền kiểm soát. Cần phân nhóm:

| Nhóm tài khoản | Hướng xử lý cần xem xét |
|---|---|
| Có credential hoặc IdP khác đã được chấp nhận | Đăng nhập bằng đường còn lại, kiểm tra chính sách và liên kết mới |
| Có nguồn provisioning doanh nghiệp có thẩm quyền | Quy trình di chuyển được kiểm soát, đối chiếu định danh và phê duyệt |
| Chỉ có provider đã mất, còn bằng chứng khôi phục hợp lệ | Đi qua quy trình khôi phục theo mức rủi ro |
| Không có bằng chứng đủ tin cậy | Hỗ trợ xác minh bổ sung; chưa liên kết chỉ từ email tự khai báo |
| Tài khoản đặc quyền | Quy trình khẩn cấp chặt hơn và rà soát quyền, phiên, thay đổi |

Mục tiêu là giữ quyền truy cập cho đúng chủ thể, không phải làm mọi tài khoản đăng nhập được bằng bất kỳ cách nào. Quy trình hỗ trợ phải chống việc lợi dụng thời gian gián đoạn để yêu cầu gắn một danh tính mới vào tài khoản của người khác.

## 11. Kiểm thử thay đổi và diễn tập sự cố

| Ca thử | Kết quả cần xác minh |
|---|---|
| Công bố khóa mới trước khi ký | Các node có thể lấy và dùng đúng khóa theo cơ chế hỗ trợ |
| Ký bằng khóa mới khi khóa cũ còn công bố | Đăng nhập hợp lệ qua toàn cụm |
| Loại khóa cũ sau hạn chuyển tiếp | Dữ liệu không còn được chấp nhận bằng khóa đã ngừng theo chính sách |
| `kid` không tồn tại | Bị từ chối, không gây tải lại vô hạn |
| JWKS lỗi với cache nóng và lạnh | Phân biệt hành vi, không bỏ qua xác minh |
| Chứng thư SAML mới ở các binding đang dùng | Xác minh đúng, không phụ thuộc một ca POST duy nhất |
| TLS sai hostname hoặc chuỗi không tin cậy | Kết nối bị từ chối và có dấu vết chẩn đoán |
| Token endpoint chậm hoặc mất phản hồi | Timeout và retry không tạo vòng lặp quá tải |
| Một node không đọc được secret mới | Phát hiện sự khác biệt thay vì coi provider lỗi ngẫu nhiên |
| Provider bị vô hiệu | Không còn định tuyến mới ngoài dự kiến, phiên cũ được xử lý đúng chính sách |
| Chuyển sang issuer mới có subject trùng chuỗi | Không gắn nhầm tài khoản theo subject hoặc email đơn lẻ |
| Tài khoản chỉ có IdP cũ | Có kế hoạch trước ngày ngừng hoặc quy trình khôi phục rõ ràng |
| Khóa bị lộ | Kịch bản khẩn cấp khác rollover thông thường và xét cả phiên đã cấp |
| Rollback cấu hình | Chỉ thực hiện khi vẫn bảo đảm quan hệ tin cậy và không mất liên kết |

Các ca cần ghi lại phiên bản, cấu hình, điểm tạo lỗi, trạng thái cache, node xử lý và bằng chứng cuối. Không đưa token, assertion, secret hoặc private key vào báo cáo dùng chung.

## 12. Quan sát vận hành và điều kiện kết thúc

Theo dõi lỗi theo từng giai đoạn và provider thay vì một chỉ số “đăng nhập lỗi” chung. Những phân loại hữu ích gồm: không kết nối được, TLS, client authentication, không lấy được khóa, chữ ký, issuer/audience, timeout và account linking.

Khi có thể, liên kết các sự kiện bằng mã giao dịch và dấu thời gian. Không dùng dữ liệu định danh hoặc `kid` không kiểm soát làm nhãn metric có số lượng giá trị không giới hạn.

Một đợt rotation hoặc chuyển provider chỉ nên kết thúc khi:

- Các hành trình đại diện hoạt động trên mọi node cần thiết.
- Cấu hình và khóa đang được chấp nhận đúng với kế hoạch.
- Người dùng chỉ có đường đăng nhập cũ đã được xử lý theo chính sách.
- Default provider, hint, tổ chức và tài liệu đã phản ánh trạng thái mới.
- Secret, quyền API và quan hệ tin cậy cũ được thu hồi khi đến hạn.
- Có dữ liệu đủ để giải thích thay đổi và phản hồi sự cố sau đó.

Bài thực hành là lập hai runbook riêng: một cho thay khóa ký OIDC theo lịch và một cho ngừng IdP trong 30 ngày. Với mỗi runbook, ghi người chịu trách nhiệm, điều kiện bắt đầu, điểm kiểm tra, kế hoạch đối với phiên và tài khoản, điều kiện rollback và bằng chứng hoàn tất. Sau đó thêm tình huống provider cũ mất kết nối trước ngày chuyển để kiểm tra những giả định nào cần thay đổi.