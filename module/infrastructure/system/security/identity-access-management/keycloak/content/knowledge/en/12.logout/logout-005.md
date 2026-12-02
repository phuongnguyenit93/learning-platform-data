# Đăng xuất một phiên hoặc tất cả phiên của người dùng

Một người dùng có thể đăng nhập vào Keycloak bằng nhiều trình duyệt, nhiều hồ sơ trình duyệt hoặc nhiều thiết bị. Trong mỗi lần đăng nhập SSO, họ còn có thể truy cập nhiều ứng dụng. Vì vậy, yêu cầu “đăng xuất người dùng” cần chỉ rõ đang kết thúc phiên nào, ở realm nào và có bao gồm khả năng truy cập ngoại tuyến hay không.

Bài học trình bày cách chọn đúng phạm vi, thao tác qua giao diện hoặc Admin REST API và xác minh kết quả trong một hệ thống quản lý danh tính tập trung bằng Keycloak. Các ví dụ sử dụng HTTP và thiết kế backend phổ thông, không phụ thuộc ngôn ngữ hay framework ứng dụng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt một phiên SSO, phiên của một ứng dụng và các phiên khác của cùng người dùng.
- Kết thúc một phiên được chọn mà không vô tình đăng xuất cả tài khoản hoặc cả realm.
- Kết thúc tất cả phiên của một người dùng qua thao tác có đúng quyền quản trị.
- Xử lý rõ phạm vi offline session, access token còn hạn và phiên tại ứng dụng.
- Thiết kế chức năng tự phục vụ có kiểm tra quyền sở hữu phiên.
- Kiểm thử và ghi nhận bằng chứng kết quả trong hệ thống nhiều tenant hoặc nhiều node.

## 2. Một người dùng không đồng nghĩa một phiên

Giả sử người dùng `linh` trong realm `training` có:

- Phiên A trên hồ sơ Chrome của máy làm việc.
- Phiên B trên Firefox của máy cá nhân.
- Phiên C trên trình duyệt của điện thoại.

Trong phiên A, Linh mở cả ứng dụng học tập và diễn đàn. Hai ứng dụng cùng sử dụng Keycloak để đăng nhập và tham gia ngữ cảnh SSO đó.

```mermaid
flowchart TD
    U[Người dùng linh trong realm training]
    U --> A[User session A]
    U --> B[User session B]
    U --> C[User session C]
    A --> A1[Client session: learning-web]
    A --> A2[Client session: forum-web]
    B --> B1[Client session: learning-web]
    C --> C1[Client session: learning-web]
    A1 --> L1[Phiên cục bộ của ứng dụng học tập]
    A2 --> L2[Phiên cục bộ của diễn đàn]
```

Các khái niệm có ý nghĩa khác nhau:

| Khái niệm | Nội dung cần hiểu |
| --- | --- |
| Người dùng | Danh tính trong một realm; có thể có nhiều phiên |
| User session | Phiên đăng nhập của người dùng tại Keycloak, là ngữ cảnh SSO cho các client tham gia |
| Client session | Phần trạng thái liên quan một client trong user session |
| Phiên cục bộ của ứng dụng | Cookie hoặc bản ghi phiên do chính ứng dụng quản lý |
| Offline session | Ngữ cảnh cho phép client sử dụng offline token, có vòng đời và cơ chế thu hồi riêng |

Keycloak ghi nhận user session cùng các client đã tham gia phiên. Quản trị viên có thể xem, kết thúc phiên và quản lý thời hạn phiên từ khu vực quản trị phiên. [Hướng dẫn quản trị phiên của Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html#_user-session-management).

### 2.1. Một tab không nhất thiết là một phiên

Hai tab dùng chung kho cookie của cùng hồ sơ trình duyệt thường chia sẻ phiên SSO. Kết thúc user session tương ứng có thể ảnh hưởng cả hai tab và nhiều ứng dụng liên quan.

Ngược lại, cùng một máy có thể có nhiều phiên nếu dùng các hồ sơ trình duyệt khác nhau hoặc các ngữ cảnh đăng nhập độc lập. Đừng chọn phiên chỉ dựa vào câu mô tả “máy tính này”. IP cũng không phải định danh thiết bị: nhiều người có thể dùng chung IP sau NAT, và một thiết bị có thể thay đổi IP.

### 2.2. Bốn phạm vi dễ bị nhầm

| Mục đích | Phạm vi đúng cần cân nhắc |
| --- | --- |
| Chỉ thoát khỏi ứng dụng hiện tại | Dọn phiên cục bộ theo chính sách của ứng dụng |
| Kết thúc một lần đăng nhập SSO được chọn | Xóa đúng một user session của người dùng trong realm |
| Buộc một người dùng đăng xuất ở các phiên của họ | Thao tác logout dành cho user đó |
| Đăng xuất mọi người trong realm | Thao tác cấp realm, có phạm vi rộng hơn hẳn |

**Tất cả phiên của một người dùng** và **tất cả phiên của realm** là hai hành động khác nhau. Không chọn thao tác cấp realm để giải quyết việc mất một điện thoại của một tài khoản.

## 3. Chọn đường thao tác phù hợp

Có ba cách tiếp cận chính:

| Tình huống | Cách tiếp cận |
| --- | --- |
| Người dùng muốn xem và quản lý các lần đăng nhập của mình | Account Console, phần hoạt động thiết bị/phiên |
| Nhân viên vận hành xử lý một người dùng cụ thể | Admin Console, chọn đúng user và các phiên của user |
| Hệ thống hỗ trợ, cổng bảo mật hoặc tự động hóa cần tích hợp | Backend gọi Admin REST API bằng danh tính quản trị được phân quyền |

Account Console và Admin Console không phải cùng một bề mặt quyền. Không đưa token quản trị vào trình duyệt của người dùng để xây dựng chức năng tự phục vụ.

Một nút **Đăng xuất** thông thường trong ứng dụng có thể dùng RP-Initiated Logout để kết thúc phiên SSO hiện tại. Cơ chế đó không phải API tùy ý để chọn một session ở thiết bị khác. Khi cần chọn phiên hoặc tất cả phiên, cần dùng khả năng quản lý phiên phù hợp.

## 4. Quản lý qua giao diện

### 4.1. Người dùng quản lý phiên của chính mình

Trong Account Console của realm, tìm phần hoạt động thiết bị, thường có tên **Device activity**. Tên, cách nhóm phiên và những nút có sẵn phụ thuộc bản Keycloak và theme đang triển khai.

Quy trình đề xuất:

1. Xác nhận đang ở đúng tài khoản và realm.
2. Xem thời điểm bắt đầu, hoạt động gần đây, thông tin thiết bị và các ứng dụng được hiển thị.
3. Chọn phiên không còn sử dụng hoặc thiết bị không nhận ra.
4. Dùng thao tác đăng xuất của phiên đó.
5. Tải lại danh sách và kiểm tra phiên mục tiêu.

Nếu chọn đăng xuất tất cả thiết bị, cần đọc rõ giao diện có bao gồm phiên hiện tại hay không. Một chức năng “đăng xuất các thiết bị khác” có mục tiêu khác với “đăng xuất tất cả, kể cả hiện tại”. Không suy ra hai chức năng giống nhau từ chữ “all”.

Các bản Keycloak mới có thay đổi về việc Account Console hiển thị và quản lý cả offline session. Khi triển khai cổng tự phục vụ hoặc nâng cấp theme, cần kiểm thử lại chức năng này thay vì dựa vào giao diện của một bản cũ. [Hướng dẫn nâng cấp Keycloak về Account UI và offline sessions](https://www.keycloak.org/docs/latest/upgrading/index.html).

### 4.2. Quản trị viên xử lý phiên của một user

Trong Admin Console:

1. Chọn đúng realm.
2. Tìm người dùng và kiểm tra định danh tài khoản, tránh chỉ dựa vào tên hiển thị.
3. Mở danh sách phiên của người dùng.
4. Chọn một phiên cụ thể hoặc hành động đăng xuất của toàn bộ user, tùy mục tiêu.
5. Kiểm tra lại danh sách sau thao tác.

Khu vực Sessions cấp realm cũng có thể hiển thị phiên của nhiều người dùng. Khi thao tác tại đây, cần phân biệt hành động trên một hàng với hành động **Sign out all active sessions** áp dụng cho cả realm.

Việc vô hiệu hóa phiên từ xa không cần trình duyệt thiết bị mục tiêu phải đang mở. Tuy nhiên, giao diện của ứng dụng trên thiết bị đó có thể chỉ phản ánh thay đổi khi kiểm tra phiên hoặc thực hiện yêu cầu tiếp theo.

## 5. Định danh và quyền khi dùng Admin REST API

Các ví dụ dưới đây dùng:

```text
Keycloak public base URL: https://sso.example.test
Realm name: training
User ID: user-linh-01
Session IDs: session-a, session-b, session-c
```

Các giá trị ID là ký hiệu minh họa. Trong hệ thống thực, phải sử dụng đúng ID do Keycloak trả về và xử lý chúng như chuỗi không cần biết cấu trúc.

### 5.1. Không nhầm các loại ID

| Giá trị | Dùng để làm gì |
| --- | --- |
| Realm name | Phần `{realm}` trong các endpoint Admin REST được trình bày |
| User ID | Định danh nội bộ của user, không phải username hay email |
| Session ID từ danh sách phiên | Chọn đúng user session cần kết thúc |
| Client ID | Tên định danh client dùng ở giao thức, ví dụ `learning-web` |
| Client UUID nội bộ | Một số endpoint Admin REST yêu cầu giá trị này thay cho client ID |
| `sid` trong token | Định danh phiên ở giao thức; không tự giả định luôn bằng ID mà mọi API quản trị yêu cầu |

Dùng danh sách phiên từ Admin REST để chọn session cho Admin REST. Không tách hoặc suy đoán một session ID từ chuỗi token, cookie hay tên thiết bị.

### 5.2. Phân quyền cho tác nhân quản trị

Token gọi API cần quyền đọc phiên hoặc quản lý đối tượng liên quan theo cấu hình quản trị đang dùng. Quyền có thể được cấp qua các vai trò quản trị hoặc fine-grained admin permissions; cần đối chiếu từng endpoint và phiên bản.

Thiết kế tích hợp nên:

- Đặt thông tin xác thực quản trị ở backend hoặc hệ thống quản lý bí mật.
- Giới hạn realm, user và hành động mà danh tính tích hợp được phép thực hiện.
- Tách danh tính phục vụ thao tác nhạy cảm khỏi tài khoản người dùng cuối.
- Không cấp quyền quản trị toàn hệ thống chỉ để giải quyết một lỗi `403` chưa được phân tích.
- Ghi nhận người yêu cầu nghiệp vụ và danh tính kỹ thuật đã thực hiện.

Một token quản trị còn hiệu lực không tự chứng minh yêu cầu nghiệp vụ là hợp lệ. Nếu backend có quyền rộng, backend vẫn phải kiểm tra người đang yêu cầu có được phép tác động lên user và phiên đó hay không.

## 6. Lấy danh sách phiên của người dùng

Yêu cầu đọc các phiên của user:

```http
GET /admin/realms/training/users/user-linh-01/sessions HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
Accept: application/json
```

Phản hồi rút gọn minh họa:

```json
[
  {
    "id": "session-a",
    "userId": "user-linh-01",
    "username": "linh",
    "ipAddress": "192.0.2.10"
  },
  {
    "id": "session-b",
    "userId": "user-linh-01",
    "username": "linh",
    "ipAddress": "198.51.100.20"
  },
  {
    "id": "session-c",
    "userId": "user-linh-01",
    "username": "linh",
    "ipAddress": "203.0.113.30"
  }
]
```

Phản hồi thực tế có thể cung cấp thêm thời điểm, các client và thông tin khác. Không dùng thứ tự mảng làm tiêu chí chọn “phiên hiện tại” hoặc “phiên mới nhất” nếu chưa có quy tắc rõ ràng.

Danh sách trả về cũng chịu ràng buộc quyền xem của tác nhân gọi. Một danh sách bị giới hạn quyền không phải bằng chứng đầy đủ rằng người dùng chỉ có đúng các phiên đó.

## 7. Đăng xuất đúng một user session

Sau khi xác nhận `session-b` thuộc `user-linh-01`, gửi:

```http
DELETE /admin/realms/training/sessions/session-b?isOffline=false HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
```

Endpoint kết thúc một session cụ thể. Query `isOffline` mặc định là `false` theo tài liệu API; ví dụ ghi rõ để thể hiện ý định xử lý phiên thường.

Phản hồi thành công được tài liệu mô tả là:

```http
HTTP/1.1 204 No Content
```

Không cần tự tạo một JSON body chỉ để chứa user ID. User ID không xuất hiện trong đường dẫn xóa session này, nên phần xác nhận quyền sở hữu phải được làm trước ở giao diện hoặc backend tích hợp.

Kết quả mong muốn trong ví dụ:

| Phiên | Trước thao tác | Sau thao tác |
| --- | --- | --- |
| A | Tồn tại | Vẫn tồn tại |
| B | Tồn tại | Không còn là phiên hoạt động |
| C | Tồn tại | Vẫn tồn tại |

Đây là kết thúc một user session. Nếu phiên B có nhiều client tham gia, cần đánh giá ảnh hưởng lên tất cả client thuộc phiên B. Không mô tả thao tác này là “chỉ đăng xuất ứng dụng học tập trên Firefox” khi mục tiêu thực tế là toàn bộ user session B.

### 7.1. Xử lý kết quả lỗi

- `403 Forbidden`: kiểm tra quyền quản trị và phạm vi đối tượng; không tự mở rộng sang thao tác toàn user hoặc toàn realm.
- `404 Not Found`: kiểm tra realm, session ID, loại online/offline và khả năng phiên đã kết thúc trước đó.
- Lỗi xác thực hoặc token hết hạn: lấy lại ngữ cảnh quản trị hợp lệ theo cơ chế của tích hợp rồi đánh giá có cần thực hiện lại hay không.
- Timeout hoặc lỗi mạng: chưa thể kết luận lệnh chưa được server thực hiện. Đọc lại danh sách trước khi quyết định retry.

Với một yêu cầu đã được xác thực và kiểm tra quyền sở hữu trước đó, session biến mất do hết hạn có thể được xem là mục tiêu đã đạt. Điều đó không cho phép một backend coi mọi ID tùy ý không tồn tại là một thao tác hợp lệ của người yêu cầu.

## 8. Đăng xuất tất cả phiên của một người dùng

Khi mục tiêu là toàn bộ user `user-linh-01` trong realm `training`, dùng:

```http
POST /admin/realms/training/users/user-linh-01/logout HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
```

Phản hồi thành công được tài liệu mô tả là `204 No Content`. Yêu cầu không cần body chứa danh sách từng phiên.

Các endpoint liệt kê phiên, xóa một phiên và logout theo user được mô tả trong [Keycloak Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

### 8.1. Vì sao không chỉ lặp qua danh sách đã đọc?

Giả sử backend đọc được A, B, C lúc 10:00:00 rồi xóa lần lượt. Trong lúc đó, người dùng hoặc một tác nhân khác tạo phiên D. Danh sách ban đầu không chứa D.

Dùng endpoint logout theo user thể hiện chính xác ý định chấm dứt các phiên của user và tránh tự triển khai thao tác bằng một snapshot cũ. Tuy vậy, đây vẫn không phải lệnh cấm mọi lần đăng nhập tương lai. Nếu thông tin đăng nhập còn hợp lệ, người dùng có thể tạo một phiên mới sau thao tác.

### 8.2. Không thay bằng endpoint toàn realm

Endpoint sau có phạm vi toàn realm:

```text
POST /admin/realms/{realm}/logout-all
```

Không dùng nó cho nút “đăng xuất tất cả thiết bị của Linh”. Các hệ thống hỗ trợ nên hiển thị rõ loại thao tác trong giao diện và log, chẳng hạn:

```text
ACTION: LOGOUT_USER_SESSIONS
REALM: training
TARGET_USER_ID: user-linh-01
```

Việc đặt tên chính xác giúp người vận hành nhận ra phạm vi trước khi thao tác. Một hệ thống có nhiều tenant trong cùng realm đặc biệt cần tránh vô tình tác động đến mọi người dùng của realm đó.

### 8.3. “Tất cả, trừ phiên hiện tại” là yêu cầu riêng

Endpoint logout theo user không có nghĩa là giữ lại phiên đang dùng. Nếu nghiệp vụ cần giữ phiên hiện tại, phải chọn khả năng tự phục vụ hoặc triển khai phù hợp và xác định chắc chắn phiên được giữ.

Không chọn phiên cần giữ bằng IP hoặc bản ghi cuối cùng trong mảng. Với phương án tự liệt kê rồi xóa các phiên khác, cần mô tả cả giới hạn cạnh tranh: có thể xuất hiện một phiên mới trong lúc thao tác. Nếu tình huống là nghi ngờ xâm nhập, việc cố giữ một phiên chưa xác minh có thể không đáp ứng mục tiêu xử lý sự cố.

## 9. Offline session cần một phạm vi rõ ràng

Offline access cho phép ứng dụng tiếp tục hoạt động khi người dùng không còn phiên trình duyệt thông thường. Vì thế, đăng xuất trình duyệt thông thường không nên được hiểu là mặc nhiên chấm dứt mọi quyền offline.

Với các thao tác quản trị rộng, hành vi đối với offline token và việc xóa bản ghi offline session có thể khác thao tác logout trình duyệt. Chúng còn có thay đổi giữa phiên bản và cấu hình tương thích. Không đưa ra kết luận chung rằng mọi nút có chữ logout đều giữ offline token, hoặc mọi nút đều xóa chúng.

Tài liệu phát hành Keycloak ghi nhận thay đổi để thao tác **Sign out all active sessions** ở Admin Console loại bỏ cả regular và offline session, trong khi bản cũ có thể còn hiển thị bản ghi offline đã bị vô hiệu hóa. Điều này cho thấy “bản ghi còn hiển thị” và “token còn sử dụng được” là hai điều cần kiểm tra riêng. [Ghi chú phát hành Keycloak](https://www.keycloak.org/docs/latest/release_notes/index.html).

### 9.1. Liệt kê offline session theo user và client

Ví dụ:

```http
GET /admin/realms/training/users/user-linh-01/offline-sessions/client-internal-uuid HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
Accept: application/json
```

`client-internal-uuid` là ID nội bộ của client. Không thay bằng chuỗi `learning-web` chỉ vì đó là `client_id` khi đăng nhập.

Muốn thu hồi một offline session đã xác định:

```http
DELETE /admin/realms/training/sessions/offline-session-x?isOffline=true HTTP/1.1
Host: sso.example.test
Authorization: Bearer ADMIN_ACCESS_TOKEN
```

Hai endpoint này cũng nằm trong tài liệu [Admin REST API của Keycloak](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

### 9.2. Xây dựng chính sách trước khi tự động hóa

Một chính sách nghiệp vụ nên trả lời:

| Câu hỏi | Ví dụ quyết định |
| --- | --- |
| Đăng xuất một thiết bị có giữ tích hợp offline không? | Có, nếu chỉ thu hồi phiên trình duyệt được chọn |
| Tài khoản nghi bị lộ có thu hồi offline access không? | Có, phải kiểm tra và kết thúc khả năng offline liên quan |
| Tác vụ đồng bộ dữ liệu có chịu ảnh hưởng không? | Có thể; nhóm vận hành cần biết tác vụ phải xác thực lại |
| Điều kiện hoàn tất là bản ghi biến mất hay token bị từ chối? | Cần xác minh cả trạng thái quản trị và hành vi token theo mục tiêu |

Nếu liệt kê offline session qua nhiều client, cùng một ngữ cảnh offline có thể xuất hiện trong nhiều kết quả. Hệ thống tổng hợp cần nhận diện theo ID và phạm vi thay vì đếm mỗi dòng như một thiết bị độc lập. Đồng thời phải bảo đảm tác nhân có quyền xem đầy đủ các client thuộc phạm vi cần xử lý.

## 10. Điều gì xảy ra với cookie, token và ứng dụng?

### 10.1. Cookie trên thiết bị từ xa

Server có thể vô hiệu hóa bản ghi phiên mà không trực tiếp xóa ngay mọi cookie lưu trong trình duyệt từ xa. Cookie còn tồn tại vật lý không có nghĩa server sẽ tiếp tục công nhận phiên đó. Lần yêu cầu sau là một điểm kiểm tra quan trọng.

Đừng yêu cầu người dùng mở từng thiết bị chỉ để chứng minh cookie đã biến mất. Mục tiêu bảo mật là các phiên đã bị kết thúc không còn được chấp nhận.

### 10.2. Refresh token gắn với phiên

Một lần làm mới token là phép kiểm tra hữu ích sau khi kết thúc phiên. Cần dùng token thuộc đúng phiên được chọn và ghi nhận liệu Keycloak còn cho cấp token mới hay không.

Nếu đã bật refresh token rotation, phải kiểm soát bản token đang được thử. Một token cũ bị từ chối vì đã bị thay thế không chứng minh thao tác logout vừa thực hiện là nguyên nhân.

### 10.3. Access token đã cấp

Access token dạng JWT có thể được API xác minh ngoại tuyến theo chữ ký, issuer, audience và thời hạn. Nếu API không kiểm tra trạng thái phiên hay cơ chế thu hồi khác, token chưa hết hạn có thể vẫn được chấp nhận sau khi user session bị kết thúc.

Do đó, cần phân biệt:

```text
Không còn tạo được token mới từ phiên cũ
```

và:

```text
Mọi API ngay lập tức từ chối mọi access token đã cấp từ phiên đó
```

Hai kết quả yêu cầu các cơ chế kiểm soát khác nhau. Kiến trúc cần xác định độ trễ thu hồi chấp nhận được, thời hạn access token và cách các API kiểm tra trạng thái. Không ghi nhận một sự cố chỉ từ việc token cũ còn hoạt động mà chưa đối chiếu chính sách của API.

### 10.4. Phiên cục bộ của client

Ứng dụng có thể cần nhận thông báo logout hoặc phát hiện phiên không còn hợp lệ rồi hủy phiên cục bộ. Kết quả gọi Admin REST thành công không chứng minh mọi ứng dụng đã hoàn thành việc đó.

Thử nghiệm nên bao gồm ít nhất một thao tác mới được bảo vệ tại mỗi ứng dụng quan trọng. Việc một trang cũ vẫn hiển thị tên người dùng có thể chỉ là dữ liệu UI đã tải trước đó.

### 10.5. Phiên của IdP upstream

Nếu Keycloak liên kết tới một nhà cung cấp danh tính khác, người dùng có thể đăng nhập lại thông qua phiên upstream còn hiệu lực. Kết thúc phiên tại Keycloak không phải cam kết xóa toàn bộ phiên upstream trên mọi thiết bị. Khi cần xử lý tài khoản bị lộ, phải xem xét cả nguồn xác thực đó.

## 11. Xây dựng chức năng tự phục vụ qua backend

Ví dụ người dùng muốn bấm **Đăng xuất phiên đã chọn** trong cổng bảo mật do tổ chức xây dựng. Trình duyệt gửi session ID cho backend của cổng, còn backend mới sử dụng quyền quản trị Keycloak.

Luồng thiết kế:

```text
1. Xác thực người yêu cầu trên cổng.
2. Xác định realm và user ID từ ngữ cảnh xác thực tin cậy.
3. Kiểm tra bảo vệ CSRF nếu endpoint dùng cookie trình duyệt.
4. Đọc danh sách phiên mà người yêu cầu có quyền quản lý.
5. Kiểm tra session ID được chọn thuộc đúng user và đúng loại phiên.
6. Gọi Admin REST để kết thúc session.
7. Đọc lại trạng thái cần thiết và ghi audit.
8. Trả kết quả rõ ràng cho giao diện.
```

Pseudocode:

```text
function revokeOwnSession(authenticatedContext, requestedSessionId):
    realm = trustedRealmFor(authenticatedContext)
    userId = authenticatedContext.keycloakUserId

    requireUserSessionManagementAllowed(authenticatedContext)
    sessions = keycloak.listUserSessions(realm, userId)
    selected = findById(sessions, requestedSessionId)

    if selected does not exist:
        return genericNotFoundOrAlreadyEnded()

    keycloak.deleteSession(realm, selected.id, isOffline=false)
    audit("SELF_SESSION_REVOKED", realm, userId, selected.id)
    return success()
```

Đây là pseudocode thiết kế, không phải SDK hay endpoint mới của Keycloak.

Điểm quan trọng là không cho client gửi đồng thời `realm`, `userId` và `sessionId` rồi backend dùng quyền quản trị để thực hiện nguyên xi. Cách đó có thể tạo lỗi truy cập đối tượng trái phép nếu người dùng thay ID sang tài khoản khác.

Với chức năng hỗ trợ khách hàng, người yêu cầu có thể tác động lên user khác, nhưng cần một phép kiểm tra quyền nghiệp vụ riêng. Việc dùng chung một service account phía backend không thay thế kiểm tra đó.

## 12. Đăng xuất phục vụ xử lý sự cố

### 12.1. Mất một thiết bị nhưng không nghi lộ thông tin xác thực

Nếu chỉ muốn loại bỏ một phiên xác định:

1. Xác nhận danh tính và yêu cầu của người dùng theo quy trình hỗ trợ.
2. Xác định phiên liên quan bằng nhiều thông tin, không chỉ IP.
3. Kết thúc phiên được chọn.
4. Xác minh các phiên được giữ lại vẫn hoạt động theo mục tiêu.
5. Kiểm tra có offline access hoặc ứng dụng riêng trên thiết bị cần xử lý thêm hay không.

Không cần đăng xuất toàn realm để xử lý trường hợp này.

### 12.2. Nghi lộ mật khẩu hoặc yếu tố xác thực

Logout chỉ chấm dứt các trạng thái đăng nhập đang có. Nếu kẻ tấn công còn mật khẩu, passkey hoặc phiên upstream đủ để xác thực lại, họ có thể tạo phiên mới.

Quy trình xử lý cần phối hợp các việc phù hợp với bằng chứng: bảo vệ hoặc tạm khóa tài khoản, thay đổi thông tin xác thực bị lộ, xử lý yếu tố MFA, thu hồi các phiên liên quan và offline access, rồi xác minh hành vi sau xử lý.

Thứ tự chi tiết phụ thuộc chính sách vận hành. Điểm cần giữ là không báo “đã bảo vệ hoàn toàn tài khoản” chỉ vì endpoint logout trả `204`.

### 12.3. Thay đổi quyền truy cập

Nếu thu hồi một vai trò hoặc chuyển người dùng sang nhóm quyền khác, các token đã cấp và cache quyền ở ứng dụng có thể chưa phản ánh ngay. Logout có thể là một phần của quy trình buộc tái xác thực hoặc cấp lại token, nhưng không thay thế thiết kế kiểm tra quyền tại tài nguyên.

## 13. Đa tenant và vận hành nhiều node

Một user có thể có username giống nhau trong nhiều realm nhưng là các danh tính khác nhau. Mọi hành động quản trị cần gắn với cặp **realm và user ID**. Không dùng email làm định danh toàn hệ thống mà không có quy tắc ánh xạ được kiểm soát.

Nếu nhiều tenant dùng chung realm, một user có thể sử dụng các client thuộc nhiều tenant trong cùng phiên SSO. Kết thúc user session hoặc tất cả phiên của user có thể tác động vượt ngoài một ứng dụng tenant. Phạm vi này cần được phản ánh trong giao diện và chính sách hỗ trợ.

Trong cụm Keycloak, dùng API được hỗ trợ để thay đổi trạng thái phiên. Không sửa trực tiếp bảng cơ sở dữ liệu hoặc xóa cache của một node để thay cho logout: cách đó bỏ qua hành vi thông báo, kiểm tra quyền và cơ chế đồng bộ do hệ thống cung cấp.

Khi có yêu cầu sẵn sàng cao, kiểm thử xác minh nên đi qua các node khác nhau theo mô hình triển khai. Nếu một node còn phục vụ hành vi cũ, cần điều tra đồng bộ trạng thái, đường đi proxy và cache; không kết luận thành công chỉ từ màn hình của node đã nhận lệnh.

## 14. Audit và xác minh kết quả

Một bản ghi vận hành có thể gồm:

```json
{
  "action": "LOGOUT_SINGLE_SESSION",
  "realm": "training",
  "targetUserId": "user-linh-01",
  "targetSessionId": "session-b",
  "sessionType": "online",
  "requestedBy": "support-operator-17",
  "reasonCode": "LOST_DEVICE",
  "result": "ADMIN_API_ACCEPTED",
  "verification": "TARGET_SESSION_ABSENT"
}
```

Đây là mô hình log gợi ý của hệ thống tích hợp. Không phải mọi field này đều do Keycloak tự tạo.

Nên tách:

- **Lệnh đã được server chấp nhận:** có phản hồi HTTP phù hợp.
- **Trạng thái Keycloak đã đạt mục tiêu:** phiên mục tiêu không còn được chấp nhận.
- **Các client đã phản ánh logout:** phiên cục bộ và truy cập được bảo vệ đã được kiểm tra.
- **Thông tin xác thực không thể tiếp tục tạo phiên trái phép:** thuộc phạm vi xử lý sự cố nếu có yêu cầu.

Admin events và user events có thể cung cấp bằng chứng bổ sung khi được bật và cấu hình lưu phù hợp. Không giả định mọi phiên bản tạo cùng một loại sự kiện cho cùng một thao tác giao diện. Tránh ghi access token, refresh token, cookie hoặc bí mật quản trị vào audit.

## 15. Bài thực hành và ma trận kiểm thử

Tạo ba ngữ cảnh trình duyệt độc lập A, B, C cho cùng một user trong môi trường thử nghiệm. Có thể dùng các hồ sơ trình duyệt khác nhau; chỉ mở ba tab chung một hồ sơ thường không đủ để tạo ba phiên SSO độc lập.

### 15.1. Bài thực hành một phiên

1. Đăng nhập ở A, B, C và ghi nhận các session ID từ danh sách quản trị.
2. Tại B, dùng hai ứng dụng cùng tham gia SSO nếu môi trường hỗ trợ.
3. Kết thúc session B bằng endpoint xóa một phiên.
4. Đọc lại danh sách và xác minh A, C còn tồn tại.
5. Ở B, thử làm mới token và thực hiện thao tác được bảo vệ tại cả hai ứng dụng.
6. Đối chiếu hành vi access token cũ với chính sách kiểm tra token của API.

### 15.2. Bài thực hành tất cả phiên của user

1. Đăng nhập lại để có nhiều phiên độc lập.
2. Thêm một user thứ hai làm đối chứng.
3. Gọi logout theo user thứ nhất.
4. Xác minh các phiên mục tiêu của user thứ nhất không còn hoạt động.
5. Xác minh user đối chứng không bị đăng xuất bởi thao tác này.
6. Kiểm tra đăng nhập mới vẫn có thể diễn ra nếu tài khoản và thông tin xác thực còn được cho phép.
7. Nếu có offline access, kiểm tra rõ trạng thái offline và khả năng đổi token theo bản triển khai.

### 15.3. Các ca bổ sung

| Ca kiểm thử | Kết quả cần đánh giá |
| --- | --- |
| Session đã hết hạn trước khi xóa | Phân biệt mục tiêu đã đạt với lỗi định danh hoặc sai realm |
| Token quản trị chỉ có quyền đọc | Không được thực hiện hành động thay đổi phiên |
| Người dùng gửi ID phiên của người khác vào cổng tự phục vụ | Backend không dùng quyền quản trị để thực hiện yêu cầu trái phép |
| Gửi ID online với `isOffline=true` | Không suy ra sai rằng đúng phiên online đã bị xử lý |
| Hai tab chia sẻ một phiên | Ghi nhận ảnh hưởng chung của việc kết thúc user session |
| Mất mạng sau khi gửi lệnh | Đọc lại trạng thái trước khi retry |
| Có phiên mới sau logout-all-user | Phân biệt phiên mới với phiên cũ chưa bị kết thúc |
| Offline session còn trong giao diện | Kiểm tra riêng bản ghi và hiệu lực offline token |
| Một client không nhận được thông báo logout | Phát hiện phiên ứng dụng còn lại và cơ chế xác thực của nó |
| Username trùng giữa hai realm | Chỉ tác động tới đúng realm và user ID mục tiêu |

Kết quả hoàn tất cần dựa trên phạm vi đã chọn từ đầu. Với một phiên, phải chứng minh đúng phiên bị kết thúc và các phiên cần giữ vẫn còn. Với tất cả phiên của một user, phải chứng minh phạm vi user đã được xử lý mà không lan sang người dùng khác, đồng thời ghi rõ kết quả đối với offline access và các token còn hạn khi chúng nằm trong yêu cầu nghiệp vụ.