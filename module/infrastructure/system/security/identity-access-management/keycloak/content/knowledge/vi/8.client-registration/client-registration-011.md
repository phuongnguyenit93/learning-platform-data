# Client registration tự động cùng quyền đăng ký

Tự động đăng ký client giúp một hệ thống triển khai ứng dụng tạo cấu hình tích hợp với Keycloak mà không cần quản trị viên nhập lại từng trường. Nhưng tạo client là tạo một bên được tham gia vào quan hệ tin cậy: client mới có định danh, endpoint, khả năng giao thức và có thể có credential riêng.

Vì vậy, câu hỏi không chỉ là gọi API nào. Cần xác định ai được tạo client, được tạo trong realm nào, được khai báo những callback và khả năng nào, ai quản lý client sau đó và khi ứng dụng kết thúc thì cấu hình được thu hồi ra sao.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt provisioning bằng Admin REST API với Dynamic Client Registration.
- Giải thích vai trò của initial access token và registration access token.
- Tách quyền tạo client, quyền quản lý một client và quyền quản trị rộng của realm.
- Thiết kế chính sách giới hạn endpoint, scope, mapper và capability của client mới.
- Xử lý retry, bảo quản credential, xoay token đăng ký và vòng đời môi trường tạm.
- Kiểm tra cả trường hợp được phép đăng ký và những yêu cầu phải bị từ chối.

Các ví dụ dùng Keycloak với OIDC, không phụ thuộc ngôn ngữ hay framework. Khả năng đăng ký và chính sách cụ thể cần được kiểm tra trên phiên bản Keycloak đang triển khai; không mặc định mọi giao diện đều có cùng tên mục hay giá trị ban đầu.

## 2. Vì sao tạo client là một quyền nhạy cảm?

Một client mới có thể xác định:

- Những redirect URI nhận kết quả xác thực.
- Loại ứng dụng, khả năng giữ bí mật và phương thức xác thực client.
- Các grant hoặc capability được cho phép.
- Client scopes, mapper và dữ liệu người dùng được yêu cầu theo chính sách.
- Audience, role và các cấu hình tích hợp liên quan.
- Chủ sở hữu và credential cho các thao tác tiếp theo.

Không phải tạo client là tự động nhận mọi quyền trong realm. Tuy nhiên, một client được cấu hình quá rộng có thể mở một đường phát hành token hoặc nhận dữ liệu không phù hợp với mức tin cậy của ứng dụng.

Ví dụ, một pipeline chỉ cần tạo client cho môi trường preview không nên đồng thời được sửa callback của ứng dụng tài chính sản xuất hoặc tạo service account có quyền quản trị toàn realm.

Quyền đăng ký cần được thiết kế theo phạm vi công việc, không theo giả định rằng “đây chỉ là dữ liệu cấu hình”.

## 3. Hai hướng tự động hóa khác nhau

### 3.1. Admin REST API

Một dịch vụ provisioning được cấp quyền quản trị thích hợp gọi Admin REST API để tạo và quản lý client.

```text
Pipeline được xác thực
  -> dịch vụ provisioning hoặc Admin REST API
  -> client trong realm mục tiêu
```

Hướng này phù hợp khi tổ chức quản lý cấu hình tập trung, cần một tập trường Keycloak cụ thể và có quy trình kiểm soát quyền quản trị của dịch vụ.

Các endpoint quản trị thường nằm dưới đường dẫn dạng:

```text
/admin/realms/{realm}/clients
```

Token dùng ở đây là token được chấp nhận cho thao tác quản trị tương ứng. Nó không phải registration access token của Dynamic Client Registration.

### 3.2. Dynamic Client Registration

Keycloak có dịch vụ đăng ký client, trong đó có provider dùng metadata OIDC Dynamic Client Registration và provider dùng biểu diễn riêng của Keycloak theo khả năng triển khai.

Ví dụ đường dẫn:

```text
/realms/{realm}/clients-registrations/openid-connect
/realms/{realm}/clients-registrations/default
```

Hai provider không có nghĩa dùng cùng một JSON. Provider OIDC sử dụng các tên metadata theo giao thức, còn provider `default` sử dụng biểu diễn client của Keycloak.

### So sánh

| Tiêu chí | Admin REST provisioning | Dynamic Client Registration |
|---|---|---|
| Mục đích | Quản trị cấu hình bằng API | Đăng ký và quản lý đăng ký client qua dịch vụ tương ứng |
| Định dạng | Representation quản trị Keycloak | Metadata OIDC hoặc representation của provider đã chọn |
| Credential phổ biến | Access token có quyền quản trị phù hợp | Initial access token, registration access token hoặc cơ chế được hỗ trợ |
| Phạm vi cần kiểm soát | Quyền tạo, đọc, sửa, xóa client trong hệ thống quản trị | Quyền đăng ký, chính sách đăng ký và quản lý từng client |
| Nguy cơ khi cấp quá rộng | Dịch vụ có thể sửa nhiều client ngoài nhu cầu | Tạo client hoặc sửa đăng ký ngoài phạm vi được phép |

Không chọn Dynamic Client Registration rồi giả định nó tự động thay thế mọi cơ chế quản trị. Cũng không cấp token quản trị toàn realm chỉ vì cách đó dễ chạy một lời gọi tạo client.

## 4. Các loại token không được nhầm với nhau

| Loại credential | Mục đích | Không nên dùng thay cho |
|---|---|---|
| Initial access token | Cho phép khởi tạo một số đăng ký trong điều kiện được cấu hình | Credential lâu dài của ứng dụng hoặc quyền sửa mọi client |
| Registration access token | Quản lý đăng ký của client liên quan qua dịch vụ tương ứng | Access token gọi API nghiệp vụ |
| Client secret hoặc credential client | Client chứng minh danh tính trong giao thức đã cấu hình | Quyền quản trị đăng ký client |
| Access token quản trị | Thực hiện những thao tác quản trị được cấp | Một quyền đăng ký hẹp nếu không cần phạm vi rộng |
| Access token người dùng/dịch vụ | Gọi API trong phạm vi được cấp | Quyền tự tạo ứng dụng tin cậy mới |

Tên “access token” không làm những giá trị này có cùng mục đích hay cùng phạm vi quyền. Hệ thống cần lưu chúng ở nơi và với quyền truy cập phù hợp.

Ví dụ, xoay client secret không nên được xem là đã vô hiệu hóa một registration access token bị lộ. Hai credential phục vụ hai đường khác nhau và phải được xử lý theo cơ chế tương ứng.

## 5. Initial access token: quyền tạo có giới hạn

Initial access token là một cơ chế cho phép một bên bắt đầu đăng ký client. Trong Keycloak, việc phát hành thường cho phép đặt thời hạn và số lần tạo được phép theo cấu hình.

Ví dụ chính sách nội bộ:

```text
Realm: staging-apps
Bên nhận: pipeline triển khai được xác thực
Mục đích: tạo client cho một bản triển khai đã được phê duyệt
Thời hạn: ngắn theo nhu cầu tác vụ
Số lượt tạo: chỉ đủ cho tác vụ được giao
```

Các giá trị thời hạn và hạn mức phải được chọn theo thực tế, không coi một con số minh họa là mặc định an toàn cho mọi hệ thống.

### Initial access token không thay thế chính sách metadata

Một token chỉ được dùng để tạo một client vẫn có thể tạo một client nguy hiểm nếu yêu cầu được phép khai báo callback hoặc capability quá rộng.

Cần cả hai lớp:

```text
Được phép thực hiện đăng ký
AND metadata của đăng ký nằm trong chính sách cho phép
```

Hạn mức tạo giúp giới hạn số lượng. Nó không tự xác minh quyền sở hữu hostname, nhu cầu của grant hoặc quyền nhận dữ liệu người dùng.

### Quản lý phát hành và thu hồi

Không đặt initial access token dùng chung lâu dài trong mọi repository. Cần biết token được phát cho ai, phạm vi công việc nào và ai có quyền đọc.

Hết hạn hoặc thu hồi quyền tạo không tự xóa những client đã được tạo thành công trước đó. Danh mục client phát sinh vẫn cần được theo dõi và xử lý theo vòng đời ứng dụng.

Nếu token bị lộ, cần kiểm tra những đăng ký đã được tạo bằng cơ chế đó trong khoảng liên quan, thay vì chỉ phát hành một token mới rồi bỏ qua client cũ.

## 6. Registration access token: quản lý đăng ký sau khi tạo

Khi đăng ký thành công, phản hồi có thể cung cấp registration access token và URI quản lý đăng ký theo provider cùng giao thức đang dùng.

Vai trò khái quát:

```text
Initial access token
    -> tạo client
    -> nhận thông tin client và credential quản lý đăng ký

Registration access token
    -> đọc hoặc thay đổi đăng ký của client liên quan
    -> xóa đăng ký theo cơ chế hỗ trợ
```

Không nên phát registration access token cho trình duyệt người dùng chỉ vì client đang đăng ký là ứng dụng web. Credential quản lý đăng ký cần nằm ở thành phần có trách nhiệm quản trị client.

### Chuẩn bị cho xoay token

Keycloak có cơ chế xoay registration access token trong quá trình sử dụng theo hành vi của dịch vụ đăng ký. Không thiết kế công cụ trên giả định giá trị này sẽ luôn giữ nguyên.

Khi phản hồi trả token mới, lưu token mới một cách an toàn và sử dụng cho yêu cầu tiếp theo theo điều kiện của phiên bản/provider. Nếu có nhiều tác vụ đồng thời quản lý cùng client, cần phối hợp để tránh một tác vụ sử dụng giá trị đã cũ.

Không ghi token mới vào log để “dễ tìm lại”. Lưu trong hệ thống quản lý bí mật, có cơ chế cập nhật nguyên tử hoặc tuần tự hóa thao tác cho mỗi client.

### Quyền quản lý một client vẫn cần giới hạn nội dung

Registration access token thường gắn với đăng ký cụ thể, giúp tránh cấp quyền quản trị mọi client. Nhưng việc được sửa một đăng ký không đồng nghĩa mọi thay đổi metadata đều nên được chấp nhận.

Chính sách vẫn cần kiểm soát callback, capability, scope và các trường nhạy cảm được phép thay đổi sau tạo.

## 7. Đăng ký ẩn danh không phải mặc định phù hợp cho mọi realm

Dịch vụ đăng ký có thể có cơ chế xử lý yêu cầu ẩn danh cùng các registration policies theo triển khai. Không suy rằng endpoint có tồn tại là mọi bên ngoài được phép tạo client không cần điều kiện.

Trước khi cho phép bất kỳ hình thức đăng ký ẩn danh nào, cần xác định rõ mô hình sử dụng và các ràng buộc đang được áp dụng.

Trong nhiều hệ thống nội bộ, hướng hợp lý là yêu cầu một danh tính hoặc credential đăng ký có thể kiểm soát, thay vì mở tạo ứng dụng tin cậy cho mọi người truy cập mạng.

Các chính sách cho yêu cầu có xác thực và yêu cầu ẩn danh có thể được cấu hình riêng. Kiểm tra cả hai; khóa một đường không bảo đảm đường còn lại có cùng ràng buộc.

Không dựa vào việc “chưa ai biết URL endpoint” như một cơ chế kiểm soát đăng ký.

## 8. Registration policies và client policies

Hai nhóm chính sách có liên quan nhưng không đồng nhất.

| Nhóm chính sách | Phạm vi suy nghĩ chính |
|---|---|
| Registration policies | Điều kiện chấp nhận và giới hạn cấu hình khi đăng ký hoặc quản lý đăng ký client qua cơ chế tương ứng |
| Client policies và cấu hình giao thức | Điều kiện mà client phải đáp ứng trong những ngữ cảnh và luồng được hỗ trợ |

Tùy phiên bản và provider, các registration policy có thể hỗ trợ giới hạn host, số lượng client, client scopes, protocol mappers, trạng thái client hoặc những lựa chọn như phạm vi role rộng. Cần kiểm tra tập policy thực tế thay vì giả định mọi mục đều có cùng hành vi.

### Những điều kiện nghiệp vụ cần thể hiện

1. Client được tạo trong realm và môi trường nào.
2. Ai sở hữu ứng dụng và có quyền yêu cầu tạo.
3. Callback, origin và endpoint nào được chấp nhận.
4. Public/confidential và phương thức xác thực nào được phép.
5. Grant, service account và tính năng nâng cao nào được bật.
6. Client scopes và mapper nào được sử dụng.
7. Full Scope Allowed và những phạm vi quyền nào được cho phép.
8. Số lượng client cùng thời hạn tồn tại theo nhu cầu.

Nếu policy tích hợp không biểu diễn được một điều kiện quan trọng, có thể cần một dịch vụ provisioning trung gian thực hiện kiểm tra, rồi gọi Keycloak bằng quyền hẹp nhất phù hợp. Không giả định tên một policy nghe phù hợp là đã đáp ứng toàn bộ yêu cầu.

### Không nhầm kiểm tra host với quyền sở hữu ứng dụng

Một yêu cầu đến từ một host được phép không tự chứng minh người gọi sở hữu mọi callback được khai báo. Cũng cần hiểu policy đang kiểm tra địa chỉ nguồn, URI trong metadata hay một thuộc tính khác.

Nguồn mạng, tên miền callback, môi trường và chủ sở hữu ứng dụng là những điều kiện khác nhau.

## 9. Ví dụ đăng ký OIDC có kiểm soát

Giả sử một pipeline đã được phép tạo client web có backend trong realm `staging-apps`. Nó gọi provider OIDC với initial access token được phát cho tác vụ.

```http
POST /realms/staging-apps/clients-registrations/openid-connect
Authorization: Bearer <initial-access-token>
Content-Type: application/json

{
  "client_name": "inventory-web-staging",
  "redirect_uris": [
    "https://inventory-staging.example.internal/oidc/callback"
  ],
  "grant_types": ["authorization_code"],
  "response_types": ["code"],
  "token_endpoint_auth_method": "client_secret_basic"
}
```

Đây là metadata minh họa cho một ứng dụng có backend giữ credential. Không dùng phương thức secret cho một public client chỉ vì ví dụ có trường đó.

Yêu cầu còn phải đáp ứng các chính sách thực tế. Nếu cần bắt buộc PKCE, giới hạn scope hoặc đặt điều kiện khác mà metadata tiêu chuẩn không biểu diễn đầy đủ trong triển khai đang dùng, phải áp dụng bằng cơ chế chính sách hoặc cấu hình thích hợp rồi kiểm tra lại.

### Phản hồi cần được coi là nguồn dữ liệu chính thức

Phản hồi thành công có thể có các trường như:

```json
{
  "client_id": "<id-do-may-chu-tra-ve>",
  "client_name": "inventory-web-staging",
  "client_secret": "<neu-duoc-phat-hanh>",
  "registration_access_token": "<credential-quan-ly-dang-ky>",
  "registration_client_uri": "<uri-quan-ly-dang-ky>"
}
```

Đây là phản hồi đã được rút gọn; trường thực tế phụ thuộc loại client, provider và cấu hình.

Không coi `client_name` là một yêu cầu chắc chắn đặt được `client_id` theo cùng chuỗi. Lưu định danh mà máy chủ thực sự trả về. Không giả định một client public luôn nhận secret hoặc một secret chỉ cần lưu lại trong log.

URI quản lý và credential chỉ được sử dụng qua kết nối với máy chủ tin cậy đã cấu hình. Công cụ cần xác minh phản hồi thuộc giao dịch và môi trường mong đợi.

## 10. Đừng trộn JSON của các API

Các trường thường gặp có tên khác nhau:

| Ý nghĩa | Metadata OIDC DCR | Representation quản trị Keycloak |
|---|---|---|
| Định danh client | `client_id` trong dữ liệu giao thức liên quan, thường do máy chủ trả về khi tạo | `clientId` theo mô hình quản trị |
| Tên hiển thị | `client_name` | `name` theo representation tương ứng |
| Callback | `redirect_uris` | `redirectUris` |
| Grant và response type | `grant_types`, `response_types` | Các khả năng và trường cấu hình theo mô hình Keycloak |

Bảng nhằm phân biệt mô hình, không phải một bộ chuyển đổi đầy đủ. Một trường OIDC không nhất thiết ánh xạ một-một sang một công tắc trong Admin Console.

Không gửi payload Admin REST tới provider OIDC rồi cho rằng trường không hiểu sẽ được xử lý đúng. Công cụ cần xác định rõ endpoint, schema và các trường máy chủ đã chấp nhận.

Sau tạo, nên đọc lại hoặc kiểm tra cấu hình hiệu lực để xác nhận callback, capability, scope và trạng thái đúng mục tiêu. HTTP thành công chưa chứng minh mọi điều kiện chính sách nghiệp vụ đã được thể hiện như mong đợi.

## 11. Phân quyền cho dịch vụ provisioning

Một kiến trúc có thể dùng một dịch vụ trung gian:

```text
Người hoặc pipeline yêu cầu
  -> xác thực với dịch vụ provisioning
  -> kiểm tra quyền sở hữu ứng dụng và môi trường
  -> chuẩn hóa metadata theo template đã review
  -> gọi Keycloak bằng credential phù hợp
  -> lưu định danh, bí mật và bằng chứng
```

Dịch vụ không nên chỉ làm proxy nhận JSON tùy ý rồi gửi bằng quyền quản trị rộng.

### Những giới hạn cần cân nhắc

- Chỉ làm việc với realm được giao.
- Chỉ dùng những API và thao tác cần thiết.
- Không sửa client sản xuất nếu chỉ phục vụ preview hoặc staging.
- Không tự gán quyền quản trị realm cho client mới.
- Không cho phép người gọi chọn arbitrary protocol mapper hoặc scope nhạy cảm.
- Không trả credential quản lý đăng ký cho người không có nhu cầu.
- Ghi nhận chủ sở hữu và điều kiện xóa ngay khi tạo.

Quyền quản trị client của service account có thể rộng hơn mong đợi nếu chỉ chọn một role quản trị có sẵn theo tên. Kiểm tra quyền thực tế và cơ chế ủy quyền được phiên bản hỗ trợ; không giả định “quản lý client” chỉ có nghĩa tạo client mới cho riêng mình.

### Tách quyền yêu cầu và quyền thực hiện

Pipeline có thể được phép yêu cầu một cấu hình đã định sẵn, trong khi dịch vụ provisioning mới giữ credential Keycloak. Cách này giúp người gọi không trực tiếp nắm quyền khai báo mọi callback hoặc capability.

Nếu pipeline trực tiếp giữ initial access token hoặc access token quản trị, phạm vi của token và chính sách máy chủ phải đủ hạn chế cho mô hình đó.

## 12. Retry, timeout và tạo trùng client

Một lời gọi tạo client có thể bị timeout sau khi máy chủ đã tạo thành công. Nếu công cụ gửi lại ngay, có thể xuất hiện client trùng về ý nghĩa hoặc nhiều credential không được quản lý đầy đủ.

Không mặc định endpoint DCR hỗ trợ một khóa idempotency theo cách công cụ tự đặt ra. Tên hiển thị giống nhau cũng không phải bằng chứng rằng đó là cùng một đăng ký.

### Thiết kế đối soát

Hệ thống điều phối nên lưu:

```text
requestId nội bộ
ứng dụng và môi trường
realm và provider
trạng thái gửi yêu cầu
client_id thực tế sau thành công
nơi lưu credential
chủ sở hữu và thời điểm cần thu hồi
```

Sau một timeout không rõ kết quả, đối soát bằng cơ chế được cấp quyền và dữ liệu liên kết đáng tin cậy trước khi quyết định tạo lại.

Với Admin REST provisioning, có thể thiết kế định danh client ổn định theo quy tắc tổ chức và kiểm tra xung đột trước khi tạo. Tuy nhiên, gặp cùng tên không cho phép ghi đè một client đang thuộc ứng dụng khác.

### Lưu credential và trạng thái cùng quy trình

Nếu client đã tạo nhưng việc lưu secret thất bại, không đánh dấu tác vụ hoàn tất. Cần một trạng thái cần đối soát, cùng cách xử lý credential hoặc xóa đăng ký chưa dùng theo quyền phù hợp.

Không khắc phục bằng việc in mọi secret ra màn hình để người vận hành chép thủ công.

## 13. Vòng đời client tự động

Tạo chỉ là bước đầu. Một client tự động cần có:

| Giai đoạn | Việc phải quản lý |
|---|---|
| Yêu cầu | Quyền của người gọi và mục đích ứng dụng |
| Tạo | Metadata, callback, capability, scope và quyền đăng ký |
| Bàn giao | Định danh thực tế, credential và bên nhận đúng |
| Thay đổi | Chủ sở hữu, endpoint, khóa, scope và điều kiện review |
| Luân chuyển | Credential client và token quản lý đăng ký theo cơ chế tương ứng |
| Ngừng dùng | Dừng cấp token hoặc truy cập theo kế hoạch, xử lý phiên và credential |
| Xóa | Xóa đăng ký, dọn bí mật, inventory và cấu hình liên quan |

### Preview và môi trường ngắn hạn

Một môi trường preview bị hủy nhưng client vẫn còn callback có thể để lại một địa chỉ tin cậy không còn được quản lý. Nếu hostname hoặc hosting sau đó bị sử dụng bởi bên khác, rủi ro không chỉ là tài nguyên thừa.

Gắn client với bản triển khai và thời hạn theo chính sách. Tác vụ dọn cần kiểm tra đúng chủ sở hữu và trạng thái, tránh xóa nhầm client sản xuất do tên giống nhau.

Hết hạn initial access token không phải cơ chế hết hạn client. Phải có quy trình dọn hoặc quản trị vòng đời riêng.

### Dừng và xóa không tự xử lý mọi token cũ

Vô hiệu hóa hoặc xóa client có thể tác động đến các hoạt động giao thức tương ứng, nhưng không nên giả định mọi access token đã phát hành lập tức bị mọi API từ chối.

Cách xử lý phụ thuộc thời hạn token, phiên, cơ chế refresh, xác minh tại API và yêu cầu thu hồi. Khi có sự cố, cần kiểm tra đường truy cập đã tồn tại riêng với việc chặn đăng ký hoặc phát hành mới.

## 14. Ma trận kiểm tra quyền đăng ký

Trong realm thử nghiệm, chuẩn bị các tác nhân có quyền khác nhau.

| Trường hợp | Kết quả cần xác minh |
|---|---|
| Không có credential, chính sách không cho phép ẩn danh | Không tạo được client |
| Initial access token hợp lệ và metadata nằm trong chính sách | Tạo được client đúng phạm vi |
| Initial access token hết hạn hoặc hết khả năng tạo theo cấu hình | Không tiếp tục tạo được |
| Token dùng sai realm hoặc endpoint | Không được chấp nhận ngoài phạm vi |
| Callback ngoài danh sách miền/endpoint được phê duyệt | Yêu cầu bị từ chối hoặc được xử lý theo chính sách bắt buộc, không mở tin cậy ngoài ý muốn |
| Yêu cầu capability ngoài template được phép | Không tạo client với capability đó |
| Yêu cầu mapper hoặc client scope không được phép | Không nhận dữ liệu hoặc phạm vi quyền ngoài hợp đồng |
| Registration access token của client A dùng cho B | Không quản lý được đăng ký B |
| Dùng client secret thay token quản lý đăng ký | Không suy ra quyền quản lý chỉ từ credential giao thức |
| Token đăng ký đã xoay nhưng công cụ còn dùng giá trị cũ | Phát hiện và xử lý theo cơ chế xoay thực tế |
| Hai tác vụ cùng cập nhật một đăng ký | Không làm mất token mới hoặc ghi đè cấu hình ngoài dự kiến |
| Timeout sau yêu cầu tạo | Không tự tạo thêm mà không đối soát |
| Môi trường preview kết thúc | Client và bí mật liên quan được xử lý đúng vòng đời |

Ngoài việc API trả thành công hay lỗi, đọc lại cấu hình hiệu lực và thử luồng mà client được phép sử dụng. Đồng thời kiểm tra những grant, endpoint và phạm vi dữ liệu ngoài hợp đồng phải bị chặn.

## 15. Quan sát và bằng chứng

Với mỗi yêu cầu tạo hoặc thay đổi, cần trả lời được:

- Ai hoặc pipeline nào yêu cầu.
- Ứng dụng và môi trường nào được tạo.
- Realm, provider và client ID thực tế là gì.
- Chính sách hoặc template nào đã được áp dụng.
- Callback, capability và scope nào được chấp nhận.
- Credential được bàn giao cho bên nào và lưu ở đâu, không ghi giá trị bí mật.
- Khi nào client cần được rà soát hoặc xóa.
- Yêu cầu có bị retry, timeout hoặc cần đối soát không.

Cấu hình sự kiện quản trị, dữ liệu của dịch vụ đăng ký và log provisioning cần được kiểm tra theo triển khai. Không giả định một nguồn sự kiện duy nhất luôn ghi đủ mọi hoạt động của mọi provider.

Không ghi Authorization header, initial access token, registration access token hay client secret vào log. Nếu cần lưu response để điều tra schema, phải loại bỏ trường bí mật trước khi lưu vào nơi người khác có thể đọc.

Theo dõi dấu hiệu bất thường như số lượng client tăng nhanh, nhiều callback mới ở miền không quen thuộc, capability thay đổi hàng loạt hoặc một credential đăng ký xuất hiện ở những pipeline không thuộc phạm vi.

## 16. Xử lý khi credential đăng ký bị lộ

### Initial access token bị lộ

Dừng hoặc thu hồi khả năng tạo theo cơ chế hỗ trợ, kiểm tra các client đã được tạo trong phạm vi liên quan và đánh giá metadata của chúng. Không chỉ thay token rồi để mọi client phát sinh tiếp tục hoạt động mà không đối soát.

### Registration access token bị lộ

Xử lý credential quản lý của đúng đăng ký bằng cơ chế quản trị phù hợp. Kiểm tra những thay đổi đã xảy ra với callback, capability, scope, mapper và thông tin client.

Nếu credential giao thức của client có thể đã bị thay đổi hoặc lộ qua quá trình đó, cần xử lý riêng. Xoay token quản lý không thay thế việc kiểm tra secret hay khóa dùng để client xác thực.

### Access token quản trị của provisioning bị lộ

Phạm vi điều tra dựa trên quyền thực tế của dịch vụ: có thể rộng hơn một đăng ký. Cần kiểm tra những client khác có thể bị tạo, sửa hoặc xóa, cùng các thay đổi đặc quyền nếu token có quyền liên quan.

Trong mọi trường hợp, việc ngăn yêu cầu mới không tự giải quyết truy cập hoặc token đã phát hành. Kế hoạch sự cố phải xem xét các hệ thống chịu ảnh hưởng thực tế.

## 17. Sai lầm thường gặp

| Sai lầm | Cách điều chỉnh |
|---|---|
| Tạo client chỉ là một thao tác cấu hình ít nhạy cảm | Review như một thay đổi quan hệ tin cậy |
| Initial access token ngắn hạn làm mọi metadata an toàn | Kết hợp giới hạn token với chính sách nội dung |
| Registration access token là client secret | Tách mục đích, nơi lưu và cách thu hồi |
| Gửi JSON Admin REST cho provider OIDC | Chọn đúng endpoint và schema |
| `client_name` chắc chắn là client ID được tạo | Lưu định danh chính thức máy chủ trả về |
| Mọi pipeline cùng dùng một token quản trị rộng | Tách phạm vi, danh tính và quyền theo công việc |
| Timeout là chắc chắn chưa tạo | Đối soát trước retry để tránh đăng ký trùng |
| Xoay token nhưng không lưu nguyên tử | Tuần tự hóa thao tác và cập nhật bí mật an toàn |
| Initial access token hết hạn thì client tự hết hạn | Quản lý vòng đời client riêng |
| Chỉ kiểm tra tạo thành công | Kiểm tra yêu cầu bị cấm và cấu hình hiệu lực |
| Preview bị xóa thì không cần dọn callback | Thu hồi client và địa chỉ tin cậy cùng vòng đời hosting |

## 18. Câu hỏi tự đánh giá

1. Khi nào nên dùng Admin REST provisioning, khi nào cân nhắc Dynamic Client Registration?
2. Initial access token và registration access token khác nhau về giai đoạn và phạm vi sử dụng thế nào?
3. Vì sao giới hạn số lượt đăng ký không thay thế kiểm tra redirect URI?
4. Một dịch vụ provisioning nên xác minh điều gì trước khi gửi metadata sang Keycloak?
5. Vì sao không nên coi client name là một khóa idempotency mặc định?
6. Khi token quản lý đăng ký được xoay, công cụ cần xử lý lưu trữ và thao tác đồng thời như thế nào?
7. Nếu initial access token đã bị thu hồi, còn những tài nguyên nào có thể cần điều tra hoặc dọn?
8. Tại sao phải phân biệt chính sách đăng ký ẩn danh với đăng ký có xác thực?
9. Một client preview cần có những dữ liệu vòng đời nào ngay từ khi tạo?
10. Vì sao HTTP thành công chưa chứng minh client mới đã có cấu hình quyền và capability đúng?

Tự động đăng ký client hiệu quả khi quyền tạo được giới hạn, metadata được kiểm tra và credential quản lý được giữ đúng nơi. Hãy coi mỗi đăng ký là một đối tượng có chủ sở hữu, phạm vi tin cậy và vòng đời rõ ràng. Khi đó, tự động hóa giảm thao tác thủ công mà vẫn giữ được khả năng kiểm tra, thu hồi và đối soát.