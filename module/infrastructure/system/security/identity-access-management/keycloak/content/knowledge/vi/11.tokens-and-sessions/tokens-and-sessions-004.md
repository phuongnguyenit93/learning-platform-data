# Thời hạn token theo realm và cấu hình riêng client

Thời hạn token trong Keycloak không chỉ đến từ một ô Access Token Lifespan. Realm cung cấp cấu hình nền, client có thể có override, luồng sử dụng có thể có quy tắc riêng và phiên SSO/client còn đặt những giới hạn khác.

Một cấu hình nhìn có vẻ hợp lý vẫn có thể tạo kết quả khác dự kiến: client tiếp tục dùng TTL riêng dài hơn realm, refresh dừng vì phiên client đã hết hạn hoặc token cũ vẫn còn hiệu lực sau khi quản trị viên giảm thời hạn.

Mục tiêu của bài này là xác định **nguồn cấu hình nào được áp dụng, giới hạn nào đang có hiệu lực và đo thời hạn thực tế như thế nào**, thay vì suy đoán từ một giá trị mặc định.

## 1. Các loại thời hạn cần phân biệt

| Khái niệm | Điều nó giới hạn |
|---|---|
| Access token lifespan | Thời gian sống của access token mới theo quy tắc phát hành |
| Thời hạn ID token | Hiệu lực bằng chứng OIDC, có thể liên hệ với cấu hình phát hành token tương ứng |
| Phiên SSO idle | Khoảng không hoạt động theo cách Keycloak tính cho phiên SSO |
| Phiên SSO maximum | Giới hạn tối đa của phiên SSO đó |
| Phiên client idle | Khoảng không hoạt động của client session theo cấu hình hỗ trợ |
| Phiên client maximum | Giới hạn tối đa của client session đó |
| Offline session limits | Vòng đời riêng của offline access khi được cấp |
| Phiên ứng dụng | Cookie/session mà ứng dụng tự quản lý |
| Leeway/clock skew của bên nhận | Mức dung sai khi xác minh thời gian; không phải TTL được server ký |

Không đặt tất cả dưới tên “session timeout” rồi dùng một giá trị cho mọi mục đích. Access token hết hạn, refresh không còn được phép và cookie ứng dụng hết hạn là ba sự kiện khác nhau.

## 2. Realm cung cấp cấu hình nền

Trong phần quản trị realm, các khu vực Tokens/Sessions tương ứng có thể chứa những giá trị như:

- Access Token Lifespan.
- Access Token Lifespan For Implicit Flow khi phiên bản cung cấp.
- SSO Session Idle và SSO Session Max.
- Những giới hạn client session mặc định ở cấp realm.
- Remember Me session limits khi sử dụng.
- Offline session idle/max và lựa chọn liên quan.

Tên tab và tập lựa chọn phụ thuộc phiên bản. Cần đọc ý nghĩa của từng field thay vì suy từ vị trí trên giao diện.

Ví dụ nền của một realm:

```text
Access token lifespan: 5 phút
SSO session idle: 30 phút
SSO session max: 8 giờ
```

Đây là số minh họa cho bài học, không phải đề xuất mặc định cho mọi hệ thống hoặc cam kết giá trị mặc định Keycloak.

Với client không có override phù hợp, token mới sử dụng cấu hình realm theo luồng và cơ chế phát hành tương ứng. Nhưng những giới hạn phiên có thể làm thời gian hữu dụng còn lại khác với một phép cộng TTL đơn giản.

## 3. Client có thể ghi đè một số cấu hình

Một client có nhu cầu khác baseline có thể có cấu hình riêng, chẳng hạn Access Token Lifespan hoặc giới hạn client session khi được hỗ trợ.

Ví dụ:

| Client | Access token lifespan cấu hình | Ý nghĩa dự kiến |
|---|---|---|
| `portal-web` | Kế thừa realm | Dùng baseline theo luồng tương ứng |
| `payments-console` | 2 phút | Access token mới theo override ngắn hơn |
| `batch-worker` | 10 phút | Override dài hơn, cần đánh giá và phê duyệt |

**Giá trị mặc định của realm không tự là một trần bảo mật cho mọi client.** Nếu client được phép override dài hơn, việc giảm TTL ở realm chưa chắc thu hẹp TTL của client đó.

Để duy trì một giới hạn của tổ chức, cần quản trị override: quyền sửa, quy trình phê duyệt, kiểm tra cấu hình và cơ chế policy/pipeline phù hợp. Không mặc định một profile đã chặn mọi TTL ngoài tiêu chuẩn nếu chưa có executor hoặc kiểm soát thực sự làm việc đó.

### Kế thừa khác với nhập một số đặc biệt tùy ý

UI hoặc schema có thể dùng trạng thái inherit, field trống hay giá trị đặc biệt theo từng loại cấu hình. Không coi `0`, `-1` và thiếu field là cùng nghĩa trên mọi field/phiên bản.

Muốn bỏ override, sử dụng cách kế thừa được hỗ trợ và đọc lại kết quả. Không đặt TTL bằng 0 chỉ để “trở về mặc định” mà chưa biết field đó sẽ được giải thích thế nào.

## 4. Mô hình thứ bậc của access token lifespan

Với một luồng phát hành thông thường, có thể dùng mô hình tư duy:

```text
TTL nền:
    override hợp lệ của client nếu có
    nếu không, cấu hình realm áp dụng cho luồng

Thời hạn thực tế:
    còn chịu các giới hạn phát hành/phiên/hồ sơ liên quan
```

Đây không phải mã nguồn tính thời hạn của mọi phiên bản và mọi grant. Nó giúp đặt đúng câu hỏi trước khi đo token.

```mermaid
flowchart TD
    F[Luồng và ngữ cảnh phát hành] --> B[Chọn cấu hình TTL nền]
    R[Cấu hình realm] --> B
    C[Override client hợp lệ] --> B
    B --> E[Áp dụng các giới hạn liên quan]
    S[Phiên SSO/client, hồ sơ và cơ chế triển khai] --> E
    E --> T[Token mới với iat/exp và response thời hạn]
    T --> V[Consumer xác minh thời gian theo hợp đồng]
```

Nếu phiên gần tới một giới hạn tối đa, token mới có thể có TTL thực tế ngắn hơn giá trị Access Token Lifespan đang nhìn thấy. Cần quan sát `iat`, `exp`, response và hành vi refresh theo phiên bản, thay vì giả định mọi lần phát hành đều đủ TTL nền.

### Luồng khác có thể dùng quy tắc khác

Realm có thể có cấu hình riêng cho implicit flow. Không lấy kết quả code flow để kết luận implicit chắc chắn có cùng TTL hoặc cùng thứ tự áp dụng override.

Client credentials và những tùy chọn refresh của nó cũng có ngữ cảnh khác phiên browser. Nếu sử dụng token exchange, offline access hoặc extension phát hành riêng, kiểm tra quy tắc thời hạn của đúng luồng đó.

## 5. Idle và maximum không có cùng ý nghĩa

### Idle timeout

Idle timeout giới hạn khoảng không có hoạt động được server tính là hợp lệ cho trạng thái đó. Một tương tác như refresh phù hợp có thể cập nhật trạng thái hoạt động theo cơ chế Keycloak.

Nhưng không phải mọi request trong hệ thống đều cập nhật Keycloak.

```text
Browser -> API -> xác minh JWT cục bộ
```

Nếu API không tương tác với Keycloak theo cơ chế cập nhật phiên, việc người dùng liên tục gọi API không tự làm mới idle timer tại Keycloak.

### Maximum lifespan

Maximum đặt giới hạn cho phiên đó dù vẫn có hoạt động. Làm mới thường xuyên không nên được hiểu là kéo dài vô hạn giới hạn tối đa.

Ví dụ một client session có max 2 giờ và được tạo lúc 09:00. Hoạt động lúc 09:30 có thể ảnh hưởng idle timer, nhưng không có nghĩa client session cũ tự được kéo đến 11:30 nếu max vẫn tính từ lúc bắt đầu.

Khi client session hết hạn, một authorization request mới có thể được xử lý dựa trên phiên SSO còn hiệu lực theo policy. Vì vậy “client session max hết” không luôn đồng nghĩa người dùng bắt buộc nhập mật khẩu ngay; cần phân biệt kết thúc khả năng refresh của trạng thái cũ với một giao dịch đăng nhập mới.

### SSO và client session

Một client có thể có giới hạn ngắn hơn phiên SSO. Client khác vẫn hoạt động không tự chứng minh client session đang xét còn được refresh.

Các giới hạn cấp cao hơn cũng phải được xét. Không dùng một client max dài để mặc định vượt qua mọi giới hạn SSO liên quan.

## 6. Refresh token lifespan không chỉ là một hằng số

Trong luồng người dùng thông thường, khả năng refresh còn gắn với trạng thái grant/phiên và các giới hạn áp dụng. Không suy rằng access token sống 5 phút thì refresh luôn sống một số phút cố định độc lập.

Một refresh request có thể thất bại dù access token gần nhất vẫn còn hạn vì:

- Phiên/grant liên quan không còn được phép.
- Idle hoặc maximum đã bị chạm.
- Credential hoặc phương thức xác thực confidential client không còn đúng.
- Refresh token cũ không được phép dùng lại theo rotation/reuse policy.
- Một chính sách khác đang từ chối request.

Ngược lại, access token hết hạn không luôn bắt người dùng nhập lại mật khẩu nếu refresh hoặc SSO còn được phép.

Response như `refresh_expires_in`, khi được trả, cần được hiểu theo hợp đồng phiên bản và ngữ cảnh. Không dùng nó để bỏ qua những điều kiện khác của grant.

## 7. ID token và phiên ứng dụng

Không giả định mọi deployment có một nút thời hạn ID token hoàn toàn độc lập với access token. Cách phát hành ID token có thể dùng những quy tắc liên quan; cần kiểm tra token thực tế và cấu hình hỗ trợ.

ID token dành cho client xác minh kết quả đăng nhập. Một client tạo phiên ứng dụng riêng sau khi xác minh có thể có vòng đời cookie/session khác.

Cần phân biệt:

```text
ID token còn hợp lệ để được xử lý theo giao thức?
phiên ứng dụng hiện tại còn hợp lệ theo policy ứng dụng?
access token hiện tại còn dùng được tại API?
refresh hiện tại còn được phép?
```

Đặt cookie ứng dụng 8 giờ không làm access token 5 phút trở thành token 8 giờ. Hết hạn một ID token cũng không tự kết thúc mọi phiên ở các hệ thống nếu kiến trúc không có cơ chế đó.

Nếu cần xác thực gần đây hoặc MFA lại cho hành động nhạy cảm, dùng luồng và kiểm tra phù hợp. Giảm hoặc tăng `exp` của token không tự tạo bằng chứng người dùng vừa xác thực lại.

## 8. Remember Me và offline access

### Remember Me

Khi dùng Remember Me, realm có thể có các giới hạn phiên tương ứng. Chỉ những phiên/ngữ cảnh áp dụng mới chịu tác động theo cơ chế triển khai.

Không suy ra chọn Remember Me làm mọi client, access token hoặc refresh token tồn tại lâu hơn theo cùng tỷ lệ. Vẫn phải xét override client và các giới hạn liên quan.

### Offline access

Offline access có vòng đời riêng khi được cấp hợp lệ. Cần kiểm tra offline session idle, giới hạn maximum khi được bật và cấu hình client tương ứng mà phiên bản hỗ trợ.

Offline không có nghĩa access token vô hạn hoặc không thể thu hồi. Access token mới vẫn có thời hạn; bằng chứng duy trì quyền về sau cần được bảo vệ và quản lý riêng.

Không dùng offline access như cách sửa một session timeout chưa hiểu rõ. Nếu yêu cầu thực là worker máy–máy, phải đánh giá danh tính máy và grant phù hợp thay vì kéo dài credential người dùng ngoài nhu cầu.

## 9. Đọc cấu hình qua Admin REST API

Để kiểm kê, có thể đọc cấu hình realm và client bằng quyền quản trị phù hợp.

```http
GET /admin/realms/{realm}
Authorization: Bearer <admin-access-token>
```

Một phần biểu diễn realm có thể có các field tương tự:

```json
{
  "accessTokenLifespan": 300,
  "accessTokenLifespanForImplicitFlow": 900,
  "ssoSessionIdleTimeout": 1800,
  "ssoSessionMaxLifespan": 28800
}
```

Các số chỉ minh họa; nhiều field thời gian quản trị được biểu diễn bằng giây. Phải kiểm tra schema của đúng field/phiên bản trước khi cập nhật.

Đọc client theo ID nội bộ:

```http
GET /admin/realms/{realm}/clients/{client-internal-id}
Authorization: Bearer <admin-access-token>
```

Một override có thể được biểu diễn trong attributes của client, ví dụ:

```json
{
  "clientId": "payments-console",
  "attributes": {
    "access.token.lifespan": "120"
  }
}
```

Ví dụ cho thấy giá trị attribute có thể là chuỗi trong representation, khác kiểu số của field realm. Không tự đặt cùng tên field ở top-level client rồi mặc định server áp dụng.

Những đoạn JSON này chỉ minh họa phần cần đọc, không phải payload PUT hoàn chỉnh. Khi cập nhật phải hiểu semantics của API, bảo toàn cấu hình ngoài phạm vi và đọc lại sau ghi.

## 10. Đo TTL của token mới

Đối với JWT có các claim thời gian tương ứng:

```text
TTL danh nghĩa trong token = exp - iat
```

Ví dụ:

```json
{
  "iat": 1800000000,
  "exp": 1800000300
}
```

Chênh lệch là 300 giây. Không nhầm với timestamp mili giây của hệ thống khác.

Khi đo, ghi rõ:

- Realm và client.
- Luồng/grant.
- Có override hay kế thừa.
- Phiên mới hay phiên đã hoạt động gần giới hạn.
- Có Remember Me/offline không.
- Thời điểm phát hành và loại token đang xem.

`expires_in` trong response có thể phản ánh thời gian còn lại tại lúc tạo response, nên không nhất thiết luôn bằng một phép so byte đơn giản với giá trị cấu hình. Quan trọng là kết quả phù hợp hợp đồng và những giới hạn thực tế.

Giải mã để quan sát khác với xác minh để tin. API vẫn cần kiểm chữ ký, issuer, audience và thời hạn; không lấy payload chưa xác minh làm bằng chứng truy cập.

### Thử phiên mới và phiên gần giới hạn

Một lần đo ngay sau login chưa chứng minh hành vi gần idle/max. Cần thử ít nhất:

```text
phát hành từ phiên mới
refresh khi phiên còn nhiều thời gian
refresh gần giới hạn áp dụng
refresh sau khi idle/max đã bị chạm
```

Kiểm tra cả kết quả token lẫn lỗi giao thức. Không coi TTL ngắn hơn gần giới hạn là tự động lỗi cấu hình.

## 11. Clock skew và leeway của bên nhận

Timestamp token phụ thuộc thời gian của bên phát hành; kiểm tra hiệu lực phụ thuộc đồng hồ và thư viện bên nhận.

Cần đồng bộ thời gian và cấu hình dung sai hợp lý. Leeway không sửa `exp` đã ký mà thay cách consumer xử lý ranh giới thời gian theo hồ sơ.

Một API có leeway quá rộng có thể chấp nhận token lâu hơn dự kiến của đội quản trị. Các API khác nhau có dung sai khác nhau cũng có thể tạo hành vi không đồng nhất.

Không tăng leeway để che một sai lệch đồng hồ lớn hoặc để token dài thêm. Cần sửa đồng bộ thời gian và kiểm tra policy xác minh.

Nếu token hết hạn trong lúc request đang thực hiện, cách xử lý phải theo semantics của hệ thống. Không liên tục phát hành token cho mọi request để né mọi khả năng chạm ranh giới.

## 12. Thay đổi thời hạn không sửa token đã phát hành

Ví dụ:

```text
10:00: token A được phát hành với exp = 10:10
10:02: client lifespan được giảm xuống 2 phút
```

Payload của A vẫn mang `exp = 10:10`. API xác minh JWT cục bộ có thể tiếp tục chấp nhận A đến thời hạn theo cơ chế và dung sai của nó nếu không có kiểm soát thu hồi bổ sung.

Token mới được phát hành sau thay đổi phải được đo lại. Những trạng thái phiên/refresh đang tồn tại cần được kiểm chứng riêng vì cách lưu và đánh giá giới hạn phụ thuộc cơ chế triển khai.

Không tuyên bố “đã thu hồi quyền trong 2 phút” chỉ vì vừa đổi Access Token Lifespan thành 2 phút. Cần tính những token cũ và các lớp cache/phiên liên quan.

### Khi cần thu hồi khẩn cấp

Đánh giá các cơ chế mà Keycloak và API thực sự hỗ trợ: kết thúc phiên/grant, trạng thái client/user, introspection hoặc kiểm soát khác theo hợp đồng. Mỗi lựa chọn có semantics và cache riêng.

Đổi client secret chủ yếu tác động xác thực client cho request tiếp theo. Nó không tự làm JWT access token cũ đổi thời hạn.

## 13. Chọn thời hạn theo mục tiêu cụ thể

Không có một TTL tối ưu cho mọi ứng dụng. Cần xác định mục tiêu trước:

| Mục tiêu | Điều cần đánh giá |
|---|---|
| Giảm cửa sổ sử dụng bearer token bị lộ | TTL, ràng buộc bên gửi, phạm vi quyền và cơ chế thu hồi |
| Giảm số lần nhập lại mật khẩu | Phiên SSO, refresh và yêu cầu xác thực gần đây |
| Giảm tải token endpoint | Cache token, tần suất refresh, số consumer/replica |
| Bảo vệ hành động nhạy cảm | Xác thực lại/step-up và policy nghiệp vụ, không chỉ TTL |
| Hỗ trợ tác vụ dài | Token cache/renewal của workload, không cần một token sống suốt công việc |
| Đáp ứng thời gian thu hồi | Token hiện hữu, leeway, cache trạng thái và cơ chế xác minh |

TTL ngắn hơn có thể giảm thời gian sử dụng một token bị lấy, nhưng làm tăng hoạt động phát hành/làm mới và độ nhạy với gián đoạn nếu client quản lý kém.

TTL dài hơn có thể giảm tần suất xin token, nhưng giữ thông tin quyền cũ lâu hơn khi API dùng bản chụp JWT.

Không gộp mọi nhu cầu vào một client. Nếu frontend người dùng và worker máy–máy cần hồ sơ khác nhau, danh tính/client riêng có thể giúp quản trị thời hạn và quyền rõ hơn.

### Giảm tải bằng kiến trúc trước khi kéo dài TTL

Workload nên dùng lại token còn phù hợp thay vì xin cho mỗi API call. Refresh/xin token mới cần điều phối để nhiều request không tạo thundering herd.

Nếu nhiều replica nạp token theo cùng lịch, có thể dùng jitter và cơ chế single-flight/cache phù hợp. Đừng tăng lifespan hàng giờ chỉ để chữa việc client đang xin token quá thường xuyên.

## 14. Triển khai thay đổi realm và client

Một quy trình có thể gồm:

1. Kiểm kê baseline realm, override client và các luồng đang dùng.
2. Xác định thời gian thu hồi/phiên mong muốn và tác động tải.
3. Chọn phạm vi nhỏ để thử, gồm consumer và phiên đại diện.
4. Lưu cấu hình trước–sau ở mức cần thiết cho review/hoàn tác.
5. Cập nhật bằng cách được hỗ trợ và đọc lại trạng thái.
6. Phát hành token mới, đo TTL và thử refresh/idle/max.
7. Kiểm tra ứng dụng, API và các replica.
8. Theo dõi lỗi, tải token endpoint và trải nghiệm đăng nhập.
9. Mở rộng khi kết quả đáp ứng yêu cầu.

Nếu chỉnh realm, xác định client nào vẫn override. Nếu chỉnh client, không suy ra các client khác có cùng thay đổi.

Hoàn tác cấu hình cũng không viết lại token đã phát hành trong giai đoạn thử. Kế hoạch hoàn tác cần hiểu cả hai tập token còn lưu hành.

Với cụm Keycloak, theo dõi sự nhất quán kết quả qua các đường/node thực tế. Khi có khác biệt, trước hết loại trừ token cũ, client khác hoặc phiên khác trước khi kết luận lỗi đồng bộ.

## 15. Tình huống áp dụng

Đội nền tảng muốn giảm cửa sổ quyền cũ của API tài chính và đổi access token lifespan realm từ 10 phút xuống 3 phút. Sau triển khai, token của `finance-web` vẫn sống 10 phút.

Điều tra phát hiện client có override riêng. Hai việc cần sửa là:

- Quyết định client sẽ kế thừa baseline mới hay có ngoại lệ được duyệt.
- Kiểm tra token mới sau khi thay override, cùng token cũ còn lưu hành.

Trong lúc thử, một người dùng tiếp tục thao tác API nhưng refresh thất bại sau khoảng không tương tác với Keycloak. Đây có thể là vấn đề idle session: API xác minh JWT cục bộ không tự cập nhật hoạt động tại Keycloak.

Không sửa bằng cách tăng mọi timeout lên một ngày. Cần xác định yêu cầu phiên, chiến lược refresh của ứng dụng và giới hạn tối đa mong muốn.

Kết quả đạt yêu cầu khi đội vận hành giải thích được TTL của token mới, thời gian tồn tại token cũ, điều kiện refresh và lý do người dùng có hoặc không phải thực hiện đăng nhập lại.

## 16. Ma trận kiểm chứng thời hạn

| Trường hợp | Điều cần xác nhận |
|---|---|
| Client không có override | Dùng baseline phù hợp của realm/luồng |
| Client có override ngắn hơn | Token mới phản ánh cấu hình và giới hạn liên quan |
| Client có override dài hơn realm | Được phát hiện, quản trị và không nhầm realm là trần |
| Bỏ override | Kế thừa đúng, không dùng số đặc biệt sai nghĩa |
| Code flow và implicit | Không suy TTL của luồng này sang luồng kia |
| Client credentials | Đo theo ngữ cảnh máy–máy và tùy chọn triển khai |
| Phiên mới và gần maximum | Hiểu TTL thực tế và khả năng cấp tiếp |
| Chỉ gọi API xác minh JWT cục bộ | Không mặc định idle Keycloak được cập nhật |
| Client A hết idle, client B còn hoạt động | Không nhầm trạng thái của hai client |
| Remember Me/offline | Đúng giới hạn của ngữ cảnh tương ứng |
| Refresh đồng thời | Không nhầm lỗi rotation/reuse với lifespan |
| Giảm TTL sau khi token đã phát hành | Token cũ được đánh giá riêng |
| Clock skew và leeway | Consumer không chấp nhận quá phạm vi hồ sơ |
| Nhiều replica/node | Cấu hình và kết quả được quan sát nhất quán |
| Hoàn tác | Hiểu token đã phát hành vẫn có vòng đời riêng |
| API và phiên ứng dụng | Không coi cookie/session là phần kéo dài của JWT |

Quản lý thời hạn tốt là quản lý thứ bậc cấu hình và vòng đời bằng chứng. Realm đặt nền, client có thể có ngoại lệ và phiên đặt thêm giới hạn; kết luận cuối phải được chứng minh bằng token mới, hành vi refresh và cách bên nhận xác minh thời gian.