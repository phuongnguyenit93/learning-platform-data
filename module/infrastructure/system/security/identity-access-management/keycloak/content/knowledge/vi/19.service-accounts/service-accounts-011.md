# Giới hạn đặc quyền khi gọi Admin REST API

## 1. Vì sao service account cần một ranh giới quyền riêng?

Một tiến trình đồng bộ danh bạ chỉ cần tìm người dùng, nhưng nếu được cấp `realm-admin`, nó có thể sở hữu nhiều quyền thay đổi cấu hình xác thực, client và danh tính. Khi bí mật của tiến trình bị lộ, sự cố không còn giới hạn ở dữ liệu danh bạ.

Trong Keycloak, **service account là danh tính của một client khi client thực hiện công việc với tư cách chính nó**. Service account thường lấy access token bằng grant `client_credentials`, sau đó dùng token để gọi Admin REST API. Đây là quyền của tiến trình, không phải quyền của người vừa đăng nhập vào một ứng dụng.

Mục tiêu của bài học là thiết kế một tài khoản máy có đủ quyền cho tác vụ được giao, chứng minh các thao tác ngoài nhiệm vụ bị từ chối, và giữ giới hạn đó khi vận hành. Các nguyên tắc áp dụng cho mọi nền tảng gọi HTTP, không phụ thuộc ngôn ngữ lập trình hay framework.

Ví dụ xuyên suốt: `directory-reader` đọc danh sách người dùng trong realm `training`. Tác vụ không cần tạo tài khoản, sửa thông tin, đặt lại mật khẩu, quản lý client hoặc thay đổi realm.

## 2. Phân biệt các lớp kiểm soát

Một lời gọi thành công phải đi qua nhiều lớp:

```mermaid
flowchart LR
    A[Tiến trình directory-reader] --> B[Xác thực client tại token endpoint]
    B --> C[Access token của service account]
    C --> D[Admin REST API của realm training]
    D --> E[Kiểm tra quyền cho thao tác và tài nguyên]
    E --> F[Kết quả được phép]
```

| Lớp | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Xác thực client | Tiến trình nào đang xin token? | Client `directory-reader` chứng minh danh tính bằng cơ chế xác thực đã cấu hình |
| Quyền được cấp | Service account có những role nào? | Các client role quản trị thuộc `realm-management` |
| Quyền có hiệu lực trong token | Role nào thực sự được đưa vào access token? | Kết quả của role assignment, role scope mapping và protocol mapper |
| Kiểm tra quản trị | Token có được thực hiện thao tác này trên tài nguyên này không? | Được đọc người dùng nhưng không được xóa người dùng |
| Kiểm soát bổ sung | Mạng, gateway hoặc dịch vụ trung gian giới hạn gì nữa? | Chỉ workload đã định danh được kết nối tới đường quản trị |

**Xác thực client thành công không đồng nghĩa được quản trị realm.** Tương tự, lấy được token với HTTP `200` chỉ chứng minh việc cấp token thành công; nó chưa chứng minh lời gọi Admin REST API sẽ được chấp nhận.

Một role như `catalog-reader` của ứng dụng cũng không tự trở thành quyền quản trị Keycloak. Cần phân biệt role nghiệp vụ trong ứng dụng với các quyền mà Admin REST API thực sự kiểm tra.

## 3. Bắt đầu từ hợp đồng thao tác, không bắt đầu từ role lớn nhất

Trước khi cấu hình Keycloak, lập danh sách tác vụ cụ thể. Không mô tả chung chung là “tích hợp IAM” hoặc “đồng bộ người dùng”.

| Tác vụ nghiệp vụ | Lời gọi dự kiến | Có được phép? |
| --- | --- | --- |
| Tìm người dùng theo tên chính xác | `GET /admin/realms/training/users?username=alice&exact=true` | Có |
| Đọc hồ sơ một người dùng | `GET /admin/realms/training/users/{id}` | Có |
| Phân trang danh sách người dùng | `GET /admin/realms/training/users?first=0&max=50` | Có, nếu hợp đồng yêu cầu |
| Tạo hoặc sửa người dùng | `POST /users`, `PUT /users/{id}` dưới đường dẫn quản trị realm | Không |
| Đặt lại thông tin xác thực | `PUT /users/{id}/reset-password` | Không |
| Xóa người dùng | `DELETE /users/{id}` | Không |
| Gán role hoặc thêm vào group | Các endpoint role mapping, group membership tương ứng | Không |
| Quản lý client, identity provider hoặc realm | Các endpoint quản trị tài nguyên tương ứng | Không |

Các đường dẫn viết tắt trong bảng đều thuộc `/admin/realms/training`. `{id}` là ID nội bộ của tài nguyên, không nhất thiết là username.

Hợp đồng còn cần nêu **phạm vi dữ liệu**. “Đọc mọi người dùng trong realm” khác với “chỉ đọc người dùng của tenant A”. Nếu chỉ được đọc một tập con, quyền đọc toàn realm có thể đã vượt nhu cầu dù không có quyền ghi.

Tham số tìm kiếm do client tự gửi không tạo thành ranh giới bảo mật. Nếu một token được đọc cả realm, tiến trình có thể bỏ `username=alice`, đổi ID hoặc phân trang để lấy dữ liệu khác.

## 4. Chọn quyền quản trị phù hợp

Đối với mô hình thông thường, một service account trong realm đích được gán các client role của client quản trị dựng sẵn `realm-management` trong chính realm đó. Tên màn hình cấu hình có thể thay đổi theo phiên bản, nhưng cần xác định đúng client chứa role và đúng realm.

Một số role thường gặp:

| Role | Ý nghĩa khái quát | Điểm cần thận trọng |
| --- | --- | --- |
| `query-users` | Cho phép các hoạt động truy vấn người dùng theo cơ chế quyền quản trị | Không mặc định tương đương toàn bộ quyền xem hoặc sửa hồ sơ |
| `view-users` | Quyền xem thông tin người dùng theo mô hình quyền tích hợp | Có thể mở quyền đọc rất rộng trong realm |
| `manage-users` | Quyền quản lý người dùng | Rộng hơn nhiều so với cập nhật một thuộc tính đơn lẻ |
| `query-clients`, `view-clients` | Truy vấn hoặc xem client theo cơ chế quyền quản trị | Chỉ cấp nếu tác vụ thực sự cần dữ liệu client |
| `manage-clients` | Quản lý client | Có thể ảnh hưởng redirect URI, cấu hình token và thông tin xác thực |
| `view-realm`, `manage-realm` | Xem hoặc quản lý cấu hình realm | Thay đổi realm có thể tác động toàn bộ người dùng |
| `impersonation` | Liên quan khả năng mạo danh người dùng | Là năng lực riêng, không thuộc nhu cầu đọc danh bạ |
| `realm-admin` | Composite role quản trị realm rất rộng | Không dùng làm mặc định cho tiến trình tích hợp |

Bảng giúp định hướng; nó không thay thế kiểm tra quyền của từng endpoint trên phiên bản đang triển khai. Một thao tác có thể cần quyền truy vấn, quyền xem và các kiểm tra tài nguyên liên quan. Quyền quản trị chi tiết cũng có thể thay đổi cách trả về danh sách và quyền truy cập từng tài nguyên.

Với ví dụ đọc danh bạ toàn realm, `query-users` và `view-users` là **bộ quyền ứng viên để xác minh**. Sau khi kiểm tra các lời gọi cần thiết, loại role nào không cần thiết và chạy lại kiểm thử. Không thêm `manage-users` chỉ vì gặp một lỗi `403` chưa được chẩn đoán.

### Role trực tiếp chưa phản ánh hết quyền

Quyền có thể đến từ role trực tiếp, composite role, group hoặc các cấu hình mặc định có liên quan. Một role có tên dễ hiểu như `integration-reader` vẫn có thể chứa role quản trị rộng bên trong.

Khi kiểm tra, cần mở rộng cây composite và xem quyền thực tế của service account. Việc chỉ nhìn danh sách role được gán trực tiếp có thể bỏ sót một đường cấp quyền khác.

Không tạo một composite chung chứa quyền đọc lẫn ghi rồi dùng nó cho mọi tích hợp. Việc thêm role con vào composite đó trong tương lai có thể âm thầm tăng quyền cho nhiều service account.

## 5. Cấu hình một service account chuyên dụng

Một quy trình cấu hình có thể thực hiện qua Admin Console hoặc quy trình tự động tương đương:

1. Chọn realm đích, ví dụ `training`.
2. Tạo client riêng cho workload `directory-reader` và môi trường tương ứng.
3. Bật xác thực client và khả năng sử dụng service account. Với tác vụ chỉ chạy nền, tắt các luồng đăng nhập tương tác hoặc grant khác không cần dùng.
4. Chọn cơ chế xác thực client được tổ chức hỗ trợ; bảo vệ bí mật hoặc khóa bằng hệ thống quản lý secret.
5. Trong phần role của service account, gán bộ quyền quản trị nhỏ nhất dự kiến từ `realm-management` của realm `training`.
6. Kiểm tra role có hiệu lực qua composite, group, role scope mapping và các client scope đang gắn với client.
7. Xin token mới và kiểm thử các endpoint được phép lẫn bị cấm.

Tách client theo tác vụ và mức tin cậy. Ví dụ, một client đọc danh bạ và một client xử lý cấp quyền không nên dùng chung secret chỉ vì cùng thuộc hệ thống nhân sự.

Cũng nên tách môi trường phát triển, kiểm thử và sản xuất. Client ID giống nhau giữa hai realm không làm hai service account trở thành cùng một danh tính hoặc có cùng quyền.

### Ưu tiên realm đích cho tác vụ giới hạn trong realm

Một tích hợp chỉ quản lý `training` nên dùng danh tính và quyền giới hạn tại realm đó khi mô hình triển khai cho phép. Không chọn tài khoản trong `master` hoặc danh tính có khả năng quản trị nhiều realm chỉ để tiện cấu hình.

Mô hình quản trị xuyên realm có cơ chế quyền riêng. Không suy rằng gán một role tên giống nhau ở realm bất kỳ sẽ cấp quyền cho realm đích. Luôn kiểm thử đường dẫn có tên realm cụ thể và kiểm tra issuer của token.

## 6. Giới hạn role có hiệu lực trong access token

Đối với token service account, cần kiểm tra đồng thời:

- Những role service account thực sự được cấp, kể cả role kế thừa.
- Những role được phép qua role scope mapping của client và các client scope liên quan.
- Các protocol mapper có đưa thông tin role vào vị trí mà dịch vụ nhận token sử dụng hay không.

Khi `Full Scope Allowed` được bật, bộ lọc role scope có thể rất rộng. Với client cần kiểm soát chặt, cân nhắc tắt tùy chọn này và cấu hình role scope mapping rõ ràng cho những role cần sử dụng. Sau đó phải lấy token mới để kiểm tra lại.

Tắt `Full Scope Allowed` không tự thu hồi các role đã gán, cũng không tự xác định bộ quyền tối thiểu. Nếu vẫn cho phép một composite role rộng trong scope, quyền token có thể vẫn rộng. Ngược lại, gán đúng role nhưng không đưa qua role scope mapping có thể khiến API từ chối.

Ví dụ phần payload của token sau khi giải mã có thể có dạng:

```json
{
  "iss": "https://sso.example.com/realms/training",
  "sub": "<service-account-user-id>",
  "azp": "directory-reader",
  "resource_access": {
    "realm-management": {
      "roles": ["query-users", "view-users"]
    }
  }
}
```

Đây chỉ là trích đoạn minh họa; token thực tế có thêm claim và có thể chịu ảnh hưởng của mapper. `sub` biểu diễn danh tính service account; `azp` giúp nhận diện client được ủy quyền trong định dạng token này.

Giải mã JWT chỉ phục vụ quan sát, **không xác minh chữ ký hoặc chứng minh token hợp lệ**. Không đưa token sản xuất lên website giải mã công cộng. Khi có dịch vụ trung gian tự kiểm tra token, dịch vụ đó phải xác minh chữ ký, issuer, thời hạn và audience theo hợp đồng của chính nó.

Không dùng việc ẩn một claim hoặc bỏ mapper làm biện pháp chính để quản lý đặc quyền. Hãy giảm quyền tại nguồn cấp, giới hạn scope phù hợp, rồi kiểm tra cách Admin REST API xử lý token thực tế.

Chuỗi `scope` trong yêu cầu OAuth cũng không phải danh sách quyền quản trị tùy ý. Gửi `scope=manage-users` không tự tạo ra role `manage-users`; quyền phải được cấu hình và được cấp hợp lệ.

## 7. Gọi API mà không làm lộ thông tin xác thực

Yêu cầu lấy token về mặt giao thức:

```http
POST /realms/training/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=directory-reader&client_secret=<client-secret>
```

Ví dụ trên giả định client dùng phương thức xác thực bằng secret phù hợp. Nếu triển khai sử dụng phương thức khác, chẳng hạn xác thực bằng khóa, phải dùng đúng yêu cầu tương ứng. Mọi lời gọi phải đi qua HTTPS hợp lệ.

Trong ví dụ shell dưới đây, secret đã được hệ thống quản lý secret gắn vào file chỉ workload được đọc. Không ghi secret thật vào mã nguồn, lệnh triển khai hoặc lịch sử terminal.

```bash
set +x

TOKEN_RESPONSE=$(curl --silent --show-error --fail \
  --request POST \
  'https://sso.example.com/realms/training/protocol/openid-connect/token' \
  --data-urlencode 'grant_type=client_credentials' \
  --data-urlencode 'client_id=directory-reader' \
  --data-urlencode 'client_secret@/run/secrets/directory-reader-secret') || exit 1

ACCESS_TOKEN=$(printf '%s' "$TOKEN_RESPONSE" | jq -er '.access_token') || exit 1

printf 'Authorization: Bearer %s\n' "$ACCESS_TOKEN" |
  curl --silent --show-error --fail \
    --header @- \
    'https://sso.example.com/admin/realms/training/users?username=alice&exact=true&first=0&max=20'

unset ACCESS_TOKEN TOKEN_RESPONSE
```

Ví dụ dùng `curl` có hỗ trợ đọc header từ đầu vào chuẩn và `jq`. Token được truyền qua đầu vào chuẩn cho header để tránh đưa giá trị token trực tiếp vào danh sách tham số của tiến trình `curl`. Tắt shell tracing trước khi xử lý secret hoặc token; không bật verbose HTTP khi có thể ghi lại header `Authorization`.

`unset` giúp giảm thời gian giữ biến trong shell, không phải bảo đảm xóa bí mật khỏi mọi vùng nhớ. Workload cần môi trường chạy, quyền đọc secret và cơ chế logging phù hợp. Kết quả tìm kiếm người dùng cũng có thể chứa dữ liệu cá nhân; không đẩy toàn bộ phản hồi vào log chung.

Service account thường lấy access token mới bằng `client_credentials` khi cần. Không thiết kế ứng dụng dựa trên giả định luôn có refresh token. Dùng `expires_in` hoặc thời hạn token để quản lý bộ nhớ đệm và tránh xin token cho từng lời gọi không cần thiết.

## 8. Chứng minh quyền tối thiểu bằng kiểm thử phủ định

Một ca kiểm thử được phép chỉ chứng minh client làm được việc. Các ca bị cấm mới giúp chứng minh ranh giới quyền.

Với profile đọc danh bạ, thực hiện trên realm kiểm thử với tài nguyên dùng riêng:

| Ca kiểm thử | Kết quả mong muốn |
| --- | --- |
| Xin token bằng thông tin xác thực hợp lệ | Thành công; token thuộc đúng client và realm |
| Tìm hoặc đọc người dùng theo hợp đồng | Thành công và chỉ trả dữ liệu trong phạm vi đã cam kết |
| Tạo, sửa hoặc xóa người dùng | Bị từ chối; không có thay đổi dữ liệu |
| Đặt lại mật khẩu hoặc thao tác thông tin xác thực | Bị từ chối; thông tin xác thực không thay đổi |
| Gán role hoặc thêm người dùng vào group | Bị từ chối; không có thay đổi quyền |
| Liệt kê hoặc quản lý client ngoài hợp đồng | Bị từ chối theo chính sách |
| Sửa realm hoặc identity provider | Bị từ chối |
| Dùng token với realm khác | Bị từ chối; không có dữ liệu ngoài phạm vi |
| Gọi khi thiếu token hoặc token không hợp lệ | Bị từ chối xác thực |

Không thử xóa hay đặt lại mật khẩu một tài khoản thật chỉ để kiểm tra quyền. Chuẩn bị dữ liệu kiểm thử và xác minh trạng thái trước/sau, vì một cấu hình sai có thể khiến thao tác đáng lẽ bị cấm lại thành công.

Các dấu hiệu thường gặp:

- `401`: cần kiểm tra token, issuer, chữ ký, thời hạn và cách truyền thông tin xác thực.
- `403`: thường là đã có danh tính nhưng thiếu quyền cần thiết.
- `404`: có thể do ID sai, realm sai hoặc cơ chế không tiết lộ tài nguyên; không tự kết luận là đã thiết kế quyền đúng.
- `200` kèm danh sách rỗng: có thể là không có dữ liệu phù hợp hoặc kết quả đã được lọc; cần thêm tài nguyên kiểm thử xác định trước.

Không dựa duy nhất vào mã HTTP. Cần xác minh nội dung trả về và trạng thái tài nguyên. Ví dụ, việc API trả `200` nhưng trả cả người dùng ngoài tenant vẫn là thất bại về phân quyền.

Sau mỗi lần đổi role, scope hoặc mapper, lấy token mới và ghi nhận thời điểm kiểm thử. Token đã cấp trước thay đổi có thể mang bộ claim cũ; dùng nhầm token làm kết quả khó giải thích.

## 9. Khi role tích hợp vẫn quá rộng

Nhu cầu “chỉ cập nhật số điện thoại của người dùng thuộc nhóm nhân viên” có ba giới hạn: thao tác cập nhật, tập người dùng và tập thuộc tính. Một role quản lý người dùng toàn realm không tự thể hiện đầy đủ ba giới hạn đó.

Keycloak có cơ chế quản trị chi tiết trong các phiên bản và cấu hình phù hợp. Tuy nhiên, phạm vi tài nguyên, loại permission, cách đánh giá policy và khả năng áp dụng cho service account phụ thuộc phiên bản cũng như thế hệ tính năng quản trị chi tiết đang sử dụng.

Khi cân nhắc cơ chế này, cần xác minh trực tiếp trên phiên bản triển khai:

1. Loại tài nguyên và thao tác cần giới hạn có được hỗ trợ không?
2. Policy có nhận diện và áp dụng đúng cho danh tính service account không?
3. Endpoint danh sách có lọc kết quả đúng không, và endpoint truy cập theo ID có chặn tài nguyên ngoài phạm vi không?
4. Quyền quản trị rộng đã cấp trước đó có làm policy chi tiết mất ý nghĩa trong đường đánh giá hiện tại không?
5. Có giới hạn được trường dữ liệu cần sửa hay chỉ giới hạn thao tác cập nhật toàn bộ tài nguyên?

Không cấp `realm-admin` rồi kỳ vọng một policy hẹp sẽ tự tước mọi quyền rộng đó. Cũng không giả định mọi endpoint đều có cùng mức hỗ trợ kiểm soát chi tiết.

Nếu nền tảng không biểu diễn đúng ranh giới cần thiết, có thể đặt một dịch vụ quản trị trung gian trước Keycloak. Dịch vụ này xác thực workload, kiểm tra tenant, cho phép đúng nghiệp vụ và kiểm soát trường được cập nhật. Token quản trị Keycloak phải nằm trong dịch vụ trung gian, không phát cho caller.

Dịch vụ trung gian trở thành một thành phần có đặc quyền: cần kiểm thử phân quyền, chống sửa ID để truy cập chéo tenant, kiểm tra dữ liệu đầu vào và bảo vệ secret. Việc kiểm tra phải áp dụng cho từng tài nguyên và từng thao tác, không chỉ dựa vào URL.

## 10. Những quyền gián tiếp có thể mở rộng ảnh hưởng

Đánh giá đặc quyền cần đi xa hơn tên role:

- **Quyền sửa thông tin xác thực người dùng:** có thể giúp chiếm tài khoản có quyền cao tùy các cơ chế bảo vệ hiện hành. Phải kiểm thử riêng thao tác với tài khoản quản trị.
- **Quyền gán role hoặc sửa group:** có thể mở đường nâng quyền nếu đối tượng đích được nhận role hoặc membership đặc quyền.
- **Quyền quản lý client:** có thể ảnh hưởng đường đăng nhập, bí mật, mapper và nội dung token.
- **Quyền quản lý identity provider hoặc cấu hình xác thực:** có thể thay đổi cách danh tính được tin cậy hoặc cách người dùng chứng minh danh tính.
- **Quyền xem dữ liệu rộng:** dù không sửa cấu hình, vẫn có thể gây rò rỉ danh bạ và dữ liệu cá nhân.

Không suy luận rằng “không có `realm-admin`” đồng nghĩa “không thể gây tác động quản trị lớn”. Phân tích những thay đổi mà service account thực sự được thực hiện, bao gồm tác động gián tiếp qua tài khoản, group và cấu hình khác.

Nếu thiết kế đòi hỏi nhiều tác vụ nhạy cảm, tách chúng thành các workload và service account có vòng đời riêng. Ví dụ, tiến trình đọc danh bạ không cần giữ thông tin xác thực của tiến trình cấp quyền đặc biệt.

## 11. Token, secret và thu hồi quyền

Quyền tối thiểu còn phụ thuộc thời gian mà thông tin xác thực bị lộ có thể sử dụng được.

- Chọn thời hạn access token phù hợp với rủi ro và khả năng tải của hệ thống; tránh kéo dài chỉ để giảm số lần xin token.
- Bảo vệ secret hoặc khóa trong kho bí mật, giới hạn workload được đọc và luân chuyển theo quy trình có kiểm chứng.
- Không gắn secret, token hay nội dung nhạy cảm vào log, chỉ số giám sát, URL hoặc thông báo lỗi.
- Kiểm tra token mới sau khi luân chuyển và kiểm tra việc dùng thông tin xác thực cũ theo chính sách mong muốn.
- Dùng danh tính riêng để có thể dừng một tích hợp mà không làm gián đoạn các tác vụ không liên quan.

Luân chuyển client secret nhằm ngăn hoặc giới hạn việc xin token bằng thông tin xác thực cũ theo cấu hình thực tế. **Không giả định rằng luân chuyển secret, xóa role hoặc tắt client sẽ lập tức làm mọi access token đã cấp mất hiệu lực tại mọi nơi.** Hiệu quả phụ thuộc cách endpoint kiểm tra token, các cơ chế thu hồi hoặc not-before được áp dụng, và thời gian sống của token.

Trong kế hoạch ứng phó sự cố, thử cả hai tình huống: xin token mới bằng thông tin xác thực cũ và gọi API bằng token đã cấp trước thay đổi. Đo khoảng thời gian còn truy cập được. Nếu cần chặn khẩn cấp, chuẩn bị biện pháp phù hợp tại tầng mạng, gateway hoặc nền tảng, đồng thời xử lý danh tính bị lộ.

Việc hạn chế đường quản trị trên mạng giúp giảm bề mặt tấn công nhưng không thay thế kiểm tra quyền trong Keycloak. Một workload đã kết nối được vẫn phải bị từ chối khi thực hiện thao tác ngoài hợp đồng.

## 12. Theo dõi và rà soát quyền khi vận hành

Với mỗi service account quản trị, nên có các thông tin sau:

| Thông tin | Mục đích |
| --- | --- |
| Chủ sở hữu và tác vụ | Có người chịu trách nhiệm và giải thích được lý do cấp quyền |
| Realm, client ID, môi trường | Xác định chính xác danh tính và phạm vi |
| Endpoint, tài nguyên và dữ liệu cần dùng | Làm cơ sở so sánh quyền với nhu cầu thực tế |
| Role trực tiếp, composite và scope liên quan | Phát hiện quyền tăng thêm qua đường kế thừa |
| Cơ chế xác thực và nơi quản lý secret | Hỗ trợ luân chuyển, thu hồi và ứng phó sự cố |
| Thời điểm kiểm thử và phiên bản Keycloak | Giải thích kết quả và lập kế hoạch kiểm thử lại |

Theo dõi bất thường như client vốn chỉ đọc nhưng bắt đầu gọi endpoint ghi, truy cập realm khác, tăng mạnh số bản ghi tải xuống hoặc phát sinh nhiều lỗi quyền.

Admin Events có ích cho việc theo dõi các thao tác quản trị được hệ thống ghi nhận, nhưng không mặc định bao phủ mọi lần đọc dữ liệu. Cần kiểm tra phạm vi sự kiện thực tế và bổ sung access log hoặc telemetry từ dịch vụ gọi khi cần. Không bật ghi toàn bộ request/response mà chưa kiểm soát dữ liệu nhạy cảm.

Rà soát lại quyền khi thêm chức năng, đổi composite role, thay client scope, thay cơ chế quản trị chi tiết hoặc nâng cấp Keycloak. Một bộ kiểm thử quyền đã chạy thành công trước đây cần được thực thi lại khi những yếu tố này thay đổi.

## 13. Mẫu quyết định cho ví dụ đọc danh bạ

Một cấu hình có thể được chấp nhận khi có đủ bằng chứng sau:

1. `directory-reader` dùng danh tính service account riêng trong realm `training`, với cơ chế xác thực client được quản lý.
2. Bộ role quản trị đã được thu nhỏ từ nhu cầu đọc thực tế; không có `realm-admin`, `manage-users`, `manage-clients` hoặc role đặc quyền ngoài hợp đồng qua bất kỳ đường kế thừa nào.
3. Role scope mapping và token mới phản ánh đúng bộ quyền dự kiến.
4. Các ca đọc được phép trả đúng dữ liệu; các ca ghi, thay đổi quyền và truy cập ngoài phạm vi bị chặn.
5. Secret và token được bảo vệ, có chủ sở hữu, có cách luân chuyển và có kịch bản thu hồi được kiểm chứng.
6. Thay đổi quyền và phiên bản triển khai đều có kiểm thử lại phù hợp.

Nếu yêu cầu thực tế chỉ cho phép đọc một tập người dùng, cấu hình đọc toàn realm chưa đạt tiêu chí, dù mọi lời gọi ghi đều bị từ chối. Khi đó phải thu hẹp ranh giới dữ liệu bằng khả năng phân quyền phù hợp hoặc bằng một tầng nghiệp vụ được kiểm soát.

Giới hạn đặc quyền cho Admin REST API là giữ cho quyền của tiến trình khớp với nhiệm vụ, tài nguyên và thời gian cần thiết. Kết quả cần được chứng minh bằng hành vi của API, không chỉ bằng danh sách role trên màn hình cấu hình.