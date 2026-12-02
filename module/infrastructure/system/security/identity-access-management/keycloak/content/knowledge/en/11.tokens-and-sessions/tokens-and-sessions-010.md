# Thu hồi phiên khác với vô hiệu hóa ngay mọi JWT đã cấp

Một quản trị viên có thể kết thúc phiên của người dùng trong Keycloak nhưng access token đã phát hành vẫn được một API chấp nhận. Hiện tượng này không nhất thiết là lỗi: phiên là trạng thái tại hệ thống danh tính, còn JWT có chữ ký là bằng chứng mà API có thể kiểm tra cục bộ mà không hỏi lại hệ thống đó.

**Thu hồi phiên chặn hoặc thay đổi những khả năng gắn với trạng thái phiên; vô hiệu hóa token tại mọi bên nhận đòi hỏi các bên nhận biết và thực thi quyết định thu hồi.** Hai việc liên quan nhưng không tự đồng nhất.

Bài này giúp xác định phạm vi logout/thu hồi, thiết kế độ trễ chấp nhận được và kiểm chứng hành vi ở Keycloak, ứng dụng, gateway và API.

## 1. Vì sao JWT có thể còn dùng được sau khi phiên bị xóa?

Giả sử access token A được phát hành lúc 10:00 và có `exp` lúc 10:05. API xác minh bằng public key của realm, issuer, audience và thời hạn.

Lúc 10:02, phiên Keycloak của người dùng bị kết thúc. Nếu API chỉ có token và public key, nó không tự biết có sự kiện đó.

```text
Dữ liệu API đang có:
  token A đã ký
  public key tin cậy
  cấu hình issuer/audience/thời gian

Dữ liệu API chưa chắc có:
  phiên đã bị thu hồi lúc 10:02
```

Chữ ký vẫn đúng và `exp` vẫn là 10:05. Thu hồi phiên không chỉnh sửa payload đã ký trong A.

```mermaid
sequenceDiagram
    participant U as Bên giữ token
    participant K as Keycloak
    participant A as API xác minh JWT cục bộ
    K-->>U: Token A, exp = 10:05
    K->>K: Kết thúc phiên lúc 10:02
    U->>A: Gọi API bằng A lúc 10:03
    A->>A: Kiểm chữ ký, issuer, audience, exp
    A-->>U: Có thể vẫn cho phép nếu không có kiểm tra thu hồi bổ sung
```

Đây là đánh đổi của xác minh cục bộ: nhanh và ít phụ thuộc mạng, nhưng cần thiết kế riêng nếu yêu cầu quyết định thu hồi có hiệu lực trước `exp`.

## 2. Những trạng thái nào cần được phân biệt?

| Đối tượng | Được quản lý ở đâu? | Tác động khi thay đổi |
|---|---|---|
| Phiên SSO | Keycloak | Khả năng tiếp tục SSO và hoạt động gắn với phiên |
| Client session/grant | Keycloak theo mô hình triển khai | Khả năng tiếp tục grant/refresh của client tương ứng |
| Phiên ứng dụng | Ứng dụng hoặc kho session riêng | Cookie/phiên của ứng dụng có còn được dùng không |
| Access token đã phát hành | Bên giữ token và bên nhận | API có tiếp tục chấp nhận bằng chứng đó không |
| Refresh token | Client và trạng thái grant/server | Có thể xin token mới không |
| Offline access | Cơ chế offline tương ứng | Khả năng duy trì quyền theo vòng đời riêng |
| Phiên IdP upstream | Nhà cung cấp danh tính liên kết | Có thể đăng nhập lại qua nguồn bên ngoài không |

Kết thúc một lớp không tự chứng minh tất cả lớp khác đã kết thúc. Một app xóa cookie cục bộ có thể không đóng SSO; một SSO logout có thể không làm API ngừng chấp nhận JWT cũ ngay.

## 3. “Thu hồi” phải nói rõ thu hồi cái gì

Các yêu cầu sau khác nhau:

```text
không cho user refresh tiếp
không cho một browser session tiếp tục dùng ứng dụng
không cho một access token cụ thể gọi API
không cho mọi token của một phiên gọi API
không cho mọi token của một user gọi API
không cho client tiếp tục xin token mới
không cho một danh tính truy cập một tài nguyên cụ thể
```

Mỗi yêu cầu cần một khóa nhận diện và một nơi thực thi phù hợp. Thu hồi toàn user có thể quá rộng khi chỉ cần một phiên thiết bị; thu hồi một `jti` có thể quá hẹp khi cả credential bị lộ.

Trước khi chọn thao tác, cần xác định:

- Đối tượng và phạm vi.
- Thời điểm quyết định có hiệu lực.
- API/client nào phải thực thi.
- Độ trễ tối đa chấp nhận được.
- Token/phiên cũ được xử lý thế nào.
- Bằng chứng hoàn thành là gì.

Không dùng câu “logout ngay” thay cho các điều kiện này trong yêu cầu kỹ thuật.

## 4. Các hành động Keycloak và giới hạn của chúng

### Kết thúc phiên người dùng

Quản trị viên có thể quản lý phiên qua Console hoặc Admin REST API theo quyền được cấp. Ví dụ có tài nguyên logout cho một user:

```http
POST /admin/realms/{realm}/users/{user-id}/logout
Authorization: Bearer <admin-access-token>
```

Đây là ví dụ thao tác quản trị có tác động, không phải request kiểm tra trạng thái. Phạm vi cụ thể đối với loại phiên, offline access và notification phải được xác nhận theo phiên bản/cấu hình.

Không coi response thành công là bằng chứng mọi API xác minh JWT cục bộ đã nhận và thực thi một quyết định mới.

### Thu hồi token qua endpoint giao thức

Khi deployment công bố và hỗ trợ revocation endpoint, client có thể gửi credential cần thu hồi theo phương thức phù hợp. Ví dụ ý tưởng cho refresh token:

```http
POST /realms/{realm}/protocol/openid-connect/revoke
Authorization: Basic <client-authentication-do-thu-vien-tao>
Content-Type: application/x-www-form-urlencoded

token=<refresh-token-da-form-encode>&token_type_hint=refresh_token
```

Đường dẫn và phương thức sử dụng cần được đối chiếu metadata/cấu hình thực tế. `token_type_hint` chỉ là gợi ý loại token, không phải quyền thực hiện thu hồi.

Theo semantics của giao thức revocation, response thành công không nên được hiểu là bằng chứng mọi bản sao token tại mọi resource server đã bị xóa. Cần biết server xử lý loại token đó và phạm vi grant/phiên ra sao, rồi kiểm chứng tại bên nhận.

### Vô hiệu hóa user/client hoặc bỏ role

Những thay đổi này có thể ảnh hưởng lần xác thực, cấp mới hoặc refresh tiếp theo. Chúng không tự sửa `iss`, role hay `exp` của JWT cũ.

Một API chỉ kiểm token đã ký có thể chưa nhìn thấy trạng thái user bị tắt hoặc role vừa bị bỏ. Nguồn trạng thái hiện tại phải được tích hợp nếu API cần quyết định đó có hiệu lực ngay theo mục tiêu.

### Đổi client secret

Secret dùng xác thực client tới Keycloak. Nó không phải private key realm đã ký JWT. Đổi secret không tự làm chữ ký của access token cũ sai.

## 5. Xác minh cục bộ và introspection

### Xác minh JWT cục bộ

API có thể kiểm chữ ký và claim mà không gọi Keycloak mỗi request.

Ưu điểm:

- Độ trễ thấp.
- Giảm tải và phụ thuộc mạng.
- Tiếp tục xác minh bằng khóa cache tin cậy trong giới hạn thiết kế.

Giới hạn:

- Không tự biết thay đổi trạng thái sau phát hành.
- Thu hồi trước `exp` cần thêm cơ chế.
- Quyền trong token có thể là bản chụp cũ.

### Introspection

API hoặc thành phần được cấp quyền có thể hỏi endpoint introspection về trạng thái token theo cơ chế hỗ trợ.

```text
request tới API
    -> kiểm tra token/status theo thiết kế
    -> hỏi Keycloak hoặc dùng kết quả cache còn hợp lệ
    -> nếu inactive thì từ chối
    -> nếu active vẫn kiểm tra audience/quyền/tài nguyên
```

Không suy ra `active=true` có nghĩa mọi hành động đều được phép. Nó không thay role, tenant và policy nghiệp vụ.

Cũng không hứa introspection tự bảo đảm thu hồi tức thời cho mọi token/grant. Phải kiểm chứng loại token, loại phiên, sự kiện thu hồi và caching thực tế. Luồng service account hoặc token không có cùng trạng thái phiên với browser có thể có hành vi khác.

### Cache introspection

Cache kết quả active giúp giảm tải nhưng tạo khoảng thời gian tiếp tục dùng một quyết định cũ. TTL cache cần gắn với thời hạn token và mục tiêu độ trễ thu hồi.

Không lưu active lâu hơn giới hạn chính sách rồi vẫn gọi thiết kế là “kiểm tra trực tuyến ngay lập tức”.

## 6. Denylist, session status và cutoff

Một lựa chọn khác là bổ sung trạng thái thu hồi tại gateway/API hoặc một nguồn kiểm tra tin cậy.

| Mô hình | Khóa điển hình | Phù hợp khi |
|---|---|---|
| Thu hồi token riêng | Issuer và token identifier đã xác minh, như `jti` theo hợp đồng | Biết cần chặn một token |
| Trạng thái phiên | Issuer và session reference phù hợp | Muốn chặn các token gắn với một phiên |
| User cutoff/status | Issuer và subject, cùng mốc/quy tắc | Muốn chặn quyền của user theo phạm vi đã định |
| Client cutoff/status | Issuer và client theo ngữ cảnh đã xác minh | Muốn kiểm soát một client bị ảnh hưởng |

Các mô hình này là thiết kế bổ sung, không phải cơ chế được mọi API tự động có khi dùng Keycloak.

### Những yêu cầu quan trọng

- Quyết định thu hồi đến từ nguồn có thẩm quyền.
- Token vẫn được xác minh trước khi tin claim dùng cho lookup/quyền.
- Khóa có issuer để tránh trộn danh tính giữa realm.
- Trạng thái được truyền và cache với giới hạn độ trễ rõ ràng.
- Entry được giữ đủ lâu để token cũ không sống lại khi record bị dọn.
- Hệ thống xử lý được sự kiện lặp, trễ hoặc sai thứ tự.

Nếu dùng cutoff so với `iat`, phải xác định phép so sánh và hành vi khi nhiều token được phát hành trong cùng độ phân giải thời gian. Không dùng một timestamp mơ hồ như cơ chế thu hồi đã hoàn chỉnh.

### Phân phối sự kiện không phải thực thi tự động

Một event “session revoked” có thể giúp lan truyền quyết định. Consumer vẫn cần nhận, xác thực nguồn, cập nhật trạng thái và kiểm tra nó ở mọi đường truy cập cần bảo vệ.

Mất sự kiện hoặc consumer lỗi có thể khiến một replica giữ trạng thái cũ. Cần quan sát độ trễ, khả năng phát lại/đối chiếu và trạng thái của toàn bộ bên nhận.

## 7. Not-before policy khác claim `nbf`

Keycloak và một số tích hợp có cơ chế not-before/revocation policy ở phạm vi quản trị tương ứng. Tác dụng phụ thuộc bên nhận có nhận và thực thi chính sách hiện tại hay không.

Cần tách:

```text
nbf trong JWT:
  token không được dùng trước một thời điểm đã ký

cutoff/not-before policy hiện tại của hệ thống:
  từ chối những token không đáp ứng mốc/chính sách thu hồi mới
```

JWT đã phát hành không tự nhận thêm mốc thu hồi vừa thay đổi. Một thư viện chỉ kiểm `nbf` và `exp` trong token không tự biết policy mới ở Keycloak.

Tương tự, tải lại JWKS không mặc định cung cấp danh sách mọi phiên hoặc token đã bị thu hồi. Nguồn khóa và nguồn trạng thái là hai loại dữ liệu khác nhau.

Nếu dùng notification/push policy của một integration, kiểm tra đúng consumer hỗ trợ và thực thi. Không suy từ một adapter có chức năng đó sang mọi API dùng JWT library độc lập.

## 8. Front-channel và back-channel logout

Logout có thể có nhiều đường thông báo đến client. Chúng cần được hiểu theo chức năng kết thúc phiên của ứng dụng, không phải phép biến đổi mọi JWT.

### Front-channel

Một phần quá trình dùng trình duyệt để điều hướng hoặc tương tác với các client. Hành vi có thể phụ thuộc cookie, frame policy và khả năng browser hoàn thành chuỗi thao tác.

Không coi browser đã về trang đăng xuất là bằng chứng mọi client đều xử lý xong.

### Back-channel

Keycloak có thể gửi thông báo logout tới endpoint client theo cấu hình và giao thức hỗ trợ. Client cần xác minh logout token theo quy tắc riêng và tìm đúng phiên cục bộ để vô hiệu hóa.

Cần kiểm tra chữ ký, issuer, audience, thời gian, thông tin sự kiện/phiên và chống dùng lại theo hồ sơ. Không xử lý logout token như một ID token dùng để đăng nhập.

Một endpoint trả thành công chưa đủ nếu trạng thái chỉ bị xóa trên một replica, trong khi các replica khác hoặc kho session chung vẫn cho phép truy cập.

### Giới hạn vẫn còn

Back-channel logout có thể kết thúc phiên ứng dụng. Nhưng một access token đã được đưa cho một API độc lập vẫn có thể được API đó xác minh cục bộ nếu API không kiểm trạng thái thu hồi tương ứng.

```text
notification tới client
    -> client xóa phiên của mình

API dùng JWT độc lập
    -> cần cơ chế riêng nếu phải từ chối token trước exp
```

Hai kết quả phải được kiểm chứng riêng.

## 9. Không dùng rotation khóa ký thay cho thu hồi một phiên

Loại public key cũ khỏi nguồn khóa có thể làm những token ký bằng khóa đó không được một số consumer xác minh sau khi cache thay đổi. Nhưng đây là tác động rộng và không đồng nhất tức thời.

Những vấn đề gồm:

- Ảnh hưởng nhiều user/client không liên quan.
- Consumer còn cache khóa cũ có thể tiếp tục chấp nhận.
- Consumer cập nhật sớm có thể từ chối token hợp lệ ngoài phạm vi sự cố.
- Key lifecycle bị trộn với session lifecycle.

Key compromise có thể cần rotation và kế hoạch phản ứng riêng. Còn việc chặn một phiên người dùng không nên mặc định được xử lý bằng thay khóa toàn realm.

Tương tự, xóa rồi tạo lại client cùng tên không phải một lệnh vô hiệu hóa mọi JWT đã phát hành với tên đó.

## 10. Thiết kế mục tiêu độ trễ thu hồi

“Ngay lập tức” trong hệ thống phân tán cần được chuyển thành một mục tiêu đo được, chẳng hạn từ lúc quyết định thu hồi được ghi nhận đến lúc mọi endpoint trong phạm vi bắt đầu từ chối request mới.

Các thành phần ngân sách có thể gồm:

```text
thời gian ghi và truyền quyết định
độ trễ source/status ở bên nhận
positive cache còn hiệu lực
chu kỳ đồng bộ hoặc xử lý event
thời gian request đang xử lý
dung sai thời gian theo thiết kế
```

Ví dụ giả định: nguồn trạng thái phản ánh thu hồi trong tối đa 2 giây và API cache active tối đa 15 giây. Một ngân sách thiết kế có thể phải tính khoảng 17 giây cùng các yếu tố xử lý khác, nếu các giả định đó đã được chứng minh.

Đây không phải công thức hoặc bảo đảm mặc định Keycloak. Nếu consumer có cache khác, một đường đi bỏ qua status check hoặc event không đến, kết quả sẽ khác.

Với xác minh JWT thuần, thời gian còn lại của token cộng dung sai áp dụng là một phần quan trọng của cửa sổ tiếp tục chấp nhận. Token sống ngắn giúp giới hạn cửa sổ nhưng không biến nó thành bằng 0.

### Request đang xử lý

Một request được chấp nhận trước mốc thu hồi có thể hoàn thành sau mốc đó. Cần định nghĩa yêu cầu áp dụng cho request mới, quyết định cuối của giao dịch hay cả công việc nền đã được tạo.

Thu hồi credential không tự đảo ngược hành động đã thực hiện hoặc lấy lại dữ liệu đã được sao chép.

## 11. Chọn kiến trúc theo từng loại API

Không nhất thiết mọi endpoint dùng cùng một chiến lược, nhưng ranh giới phải rõ và không có đường đi vòng.

| Chiến lược | Điểm mạnh | Điều phải quản lý |
|---|---|---|
| JWT cục bộ, TTL phù hợp | Nhanh, ít phụ thuộc online | Cửa sổ quyền cũ đến khi token hết hạn/kiểm soát khác có hiệu lực |
| Introspection theo request | Có thể dùng trạng thái hiện tại theo cơ chế | Độ trễ, khả dụng, quyền gọi và cache |
| JWT cộng revocation status | Tách xác minh chữ ký và trạng thái thu hồi | Phân phối, nhất quán, cache và vòng đời record |
| Gateway thực thi tập trung | Tập trung một số kiểm soát | Backend không được truy cập trực tiếp bỏ qua gateway |
| Kiểm tra bổ sung cho hành động nhạy cảm | Tập trung chi phí nơi tác động cao | Chính sách từng endpoint và trạng thái tài nguyên |

Nếu gateway truyền danh tính qua header, backend phải chỉ tin nguồn gateway được bảo vệ và không cho request ngoài tự tạo cùng header để đi vòng xác minh.

Với hành động nhạy cảm, ngoài token còn có thể cần trạng thái user/ủy quyền hiện tại hoặc điều kiện giao dịch. Đó là quyết định nghiệp vụ, không chỉ là một lookup phiên.

## 12. Khi nguồn trạng thái không sẵn sàng

Nguồn trạng thái thu hồi và nguồn public key có thể gặp các loại sự cố khác nhau. Không đồng nhất việc dùng một khóa cache tin cậy còn trong chính sách với việc bỏ qua toàn bộ kiểm tra thu hồi.

Thiết kế cần nêu:

- Có thể dùng dữ liệu trạng thái cache đến mức độ cũ nào?
- Endpoint nào phải từ chối khi không bảo đảm độ mới?
- Có trạng thái đã thu hồi thì có tiếp tục từ chối dù nguồn tạm lỗi không?
- Cách phục hồi và đối chiếu khi consumer hoạt động lại?
- Làm sao phát hiện một replica bị tụt cập nhật?

Nếu yêu cầu là thu hồi trong một giới hạn chặt, tiếp tục cho phép vô hạn khi không hỏi được status sẽ phá chính yêu cầu đó. Cần hành vi thất bại hoặc dữ liệu cache có ranh giới phù hợp với mục tiêu đã chọn.

Không bỏ kiểm chữ ký, issuer hoặc audience để duy trì dịch vụ. Sự cố hạ tầng không làm token ngoài nguồn tin cậy trở thành bằng chứng hợp lệ.

## 13. Cuộc đua giữa refresh, logout và phiên ứng dụng

Một refresh có thể đang xử lý khi người dùng logout:

```text
client bắt đầu refresh
người dùng logout, ứng dụng xóa session
refresh response trở về
code cũ ghi token mới và khôi phục trạng thái đăng nhập
```

Cần một version/trạng thái phiên để response cũ không hồi sinh phiên đã kết thúc. Điều phối refresh và cập nhật token phải gắn với đúng application session.

Phía server và API cũng có các ranh giới thời gian. Token được phát hành sát mốc thu hồi phải được xử lý theo policy và trạng thái phiên thực tế, không chỉ theo thứ tự response đến client.

Nếu dùng status keyed theo session đã bị thu hồi, cần bảo đảm token mới cùng ngữ cảnh không đi vòng kiểm tra vì consumer chỉ đánh giá `jti` riêng lẻ ngoài kế hoạch.

## 14. Quy trình xử lý một yêu cầu thu hồi

1. Xác định phạm vi: token, session, user, client hay quyền tài nguyên.
2. Xác định mọi bên nhận và đường truy cập phải bị ảnh hưởng.
3. Thực hiện thay đổi tại Keycloak/nguồn có thẩm quyền phù hợp.
4. Kết thúc hoặc cập nhật phiên ứng dụng theo thiết kế.
5. Truyền trạng thái thu hồi tới các nơi cần kiểm tra.
6. Xử lý refresh/offline access và credential bị ảnh hưởng riêng.
7. Gọi các endpoint đại diện bằng bằng chứng cũ để đo kết quả.
8. Kiểm tra tất cả replica/đường gateway trong phạm vi.
9. Ghi nhận thời điểm từ chối và sai lệch so với mục tiêu.

Không chỉ kiểm tra rằng nút session biến mất trên Console. Bằng chứng cuối phải đến từ nơi quyết định truy cập tài nguyên.

Với sự cố credential bị lộ, đánh giá thêm token đã xin, quyền đã dùng và những thay đổi bền vững như API key hoặc cấp quyền khác. Thu hồi phiên không tự thu hồi mọi credential mới đã được tạo trong thời gian sự cố.

## 15. Theo dõi và bằng chứng

Có thể ghi nhận:

```text
actor quản trị thực hiện thu hồi
issuer và phạm vi đối tượng
session/user/client reference phù hợp
thời điểm quyết định được ghi
thời điểm consumer nhận/trạng thái cache
kết quả request kiểm chứng ở API
thời điểm hoàn tất theo phạm vi
```

Không ghi access/refresh token, cookie hoặc credential client nguyên vẹn. Khi cần liên kết, dùng định danh đã xác minh và tham chiếu nội bộ theo chính sách.

Các chỉ số quan trọng gồm độ trễ phân phối trạng thái, consumer lag, lỗi introspection, tỷ lệ dùng cache, notification thất bại và request vẫn được chấp nhận sau mốc mục tiêu.

Một thành công tại Admin API và một thành công tại endpoint logout là bằng chứng thao tác; chúng chưa đủ chứng minh tất cả resource server đã ngừng truy cập.

## 16. Tình huống áp dụng

Một doanh nghiệp có Keycloak, portal và ba API. Portal hỗ trợ back-channel logout, còn các API xác minh JWT cục bộ với access token 10 phút.

Khi nhân viên nghỉ việc, quản trị viên kết thúc phiên. Portal đóng cookie đúng, nhưng một access token được lấy trước đó vẫn gọi được API trong thời hạn còn lại. Đây là khoảng trống giữa yêu cầu “chặn API trong 30 giây” và kiến trúc hiện tại.

Các lựa chọn cần đánh giá gồm rút ngắn thời hạn phù hợp, status check/introspection với cache nằm trong ngân sách hoặc cơ chế thu hồi session/user được các API thực thi. Không chỉ thêm back-channel logout cho portal rồi coi API đã được bảo vệ.

Sau thay đổi, cần đo bằng token cũ qua cả ba API và mọi đường gateway, kể cả khi một replica mất kết nối với nguồn trạng thái. Kết quả phải chỉ ra thời điểm và điều kiện từ chối, không chỉ trạng thái session trong Keycloak.

## 17. Ma trận kiểm chứng thu hồi

| Trường hợp | Điều cần xác nhận |
|---|---|
| Xóa session nhưng API chỉ kiểm JWT | Hiểu cửa sổ token cũ còn được chấp nhận |
| Refresh sau khi trạng thái liên quan bị thu hồi | Hành vi phù hợp loại grant/phiên |
| Thu hồi token qua endpoint giao thức | Biết phạm vi server xử lý và kiểm tra tại bên nhận |
| User bị vô hiệu hóa hoặc bỏ role | Không suy JWT cũ tự đổi nội dung |
| Đổi client secret | Chặn xác thực bằng bản cũ theo policy, đánh giá token cũ riêng |
| Introspection trả inactive | API từ chối |
| Introspection trả active nhưng thiếu role/tenant | API vẫn từ chối hành động ngoài quyền |
| Positive cache còn hạn | Độ trễ không vượt ngân sách thiết kế |
| Event bị trễ/lặp/sai thứ tự | Trạng thái không mở lại quyền ngoài dự kiến |
| Back-channel logout | Phiên local bị kết thúc trên mọi replica cần thiết |
| Front-channel không hoàn tất | Không kết luận mọi client đã logout |
| Refresh response về sau logout | Không hồi sinh phiên ứng dụng |
| Not-before policy thay đổi | Consumer thực sự nhận và thực thi, không chỉ đọc nbf cũ |
| JWKS rotation | Không bị coi là cơ chế thu hồi riêng một phiên |
| Nguồn trạng thái lỗi | Hành vi độ mới/cache/thất bại đúng yêu cầu |
| Nhiều tenant/issuer | Không thu hồi hoặc tin nhầm đối tượng khác phạm vi |
| API có đường đi trực tiếp | Không đi vòng kiểm soát đặt tại gateway |

Thu hồi phiên là một quyết định trạng thái; JWT chỉ biết những gì đã được ký vào nó trừ khi bên nhận bổ sung nguồn trạng thái. Muốn vô hiệu hóa truy cập trước khi token hết hạn, phải thiết kế và đo toàn bộ đường thực thi quyết định đó tới từng resource server trong phạm vi.