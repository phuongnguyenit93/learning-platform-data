# Quản trị các phiên đang hoạt động

Quản trị phiên giúp trả lời người dùng nào đang có ngữ cảnh đăng nhập, những client nào liên quan và cần kết thúc truy cập ở phạm vi nào. Trong Keycloak, đây là một phần quan trọng của hỗ trợ người dùng, ngừng sử dụng tài khoản và xử lý sự cố.

Tuy nhiên, danh sách phiên không phải danh mục đầy đủ mọi token, thiết bị hoặc credential còn có thể được sử dụng. Một thao tác kết thúc phiên cũng cần được kiểm tra tại ứng dụng và API, thay vì chỉ dựa vào việc một dòng đã biến mất khỏi Admin Console.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt phiên SSO, phiên client, phiên ứng dụng và token đã phát hành.
- Kiểm kê phiên theo người dùng hoặc client bằng giao diện và Admin REST API.
- Đọc metadata phiên mà không suy diễn IP hoặc last access thành bằng chứng danh tính chắc chắn.
- Chọn đúng phạm vi kết thúc: một phiên, các phiên của một người dùng hoặc một phạm vi vận hành rộng hơn.
- Xử lý offline session và những đường truy cập ngoài phiên online.
- Xác minh kết quả, ghi bằng chứng và tự động hóa thao tác quản trị với quyền phù hợp.

Nội dung sử dụng Keycloak cho nhiều loại ứng dụng, không phụ thuộc ngôn ngữ hay framework. Giao diện, phân quyền quản trị và khả năng xử lý offline cần được đối chiếu với phiên bản triển khai.

## 2. Những đối tượng cần phân biệt

```text
Người dùng trong realm
  +-- phiên SSO 1
  |     +-- client A
  |     +-- client B
  |
  +-- phiên SSO 2
        +-- client A

Ngoài ra:
  phiên tự quản của ứng dụng
  access token đã phát hành
  offline session/token nếu có
  API key hoặc credential ở hệ thống khác
```

Một phiên SSO có thể liên quan nhiều client. Một người dùng có thể có nhiều phiên SSO. Số phiên không nhất thiết bằng số thiết bị vật lý.

| Đối tượng | Quản trị viên cần biết |
|---|---|
| Phiên SSO | Ngữ cảnh người dùng tại Keycloak còn được quản lý thế nào |
| Phiên client | Client nào đang liên quan đến ngữ cảnh đó |
| Phiên ứng dụng | Ứng dụng có giữ trạng thái riêng và nhận logout đúng không |
| Access token | API còn chấp nhận token đã cấp trong bao lâu và theo cơ chế nào |
| Offline session | Có đường refresh/truy cập dài hạn riêng không |
| Credential ngoài Keycloak | Có API key, khóa hoặc token khác phải xử lý ở nguồn tương ứng không |

Không kết luận người dùng không còn truy cập chỉ vì không thấy phiên online. API có thể vẫn chấp nhận một access token chưa hết điều kiện hoặc một credential do chính ứng dụng phát.

## 3. Những tình huống quản trị phổ biến

- Người dùng quên đăng xuất trên thiết bị dùng chung.
- Hỗ trợ kết thúc một phiên gặp lỗi để người dùng bắt đầu lại.
- Phát hiện phiên bất thường sau dấu hiệu lộ credential.
- Nhân viên nghỉ việc hoặc thành viên rời tenant.
- Chuẩn bị bảo trì hay thay đổi chính sách ảnh hưởng nhiều client.
- Rà soát các phiên và offline access còn tồn tại lâu hơn nhu cầu.

Mỗi tình huống cần phạm vi khác nhau. Sửa một phiên ứng dụng lỗi không nhất thiết cần kết thúc mọi phiên của cả realm. Ngược lại, một sự cố lộ password không nên được xử lý chỉ bằng xóa một phiên không rõ có đúng của kẻ khác hay không.

Trước thao tác, xác định mục tiêu: dừng một ngữ cảnh, dừng mọi khả năng refresh của một người, ngăn đăng nhập mới hay thu hồi mọi đường truy cập liên quan.

## 4. Quan sát trong Admin Console

Theo khả năng phiên bản và quyền quản trị, có thể xem phiên từ trang người dùng, từ thông tin client hoặc các màn hình quản trị liên quan.

Những dữ liệu thường cần đối chiếu:

```text
Realm
User ID
Session ID
Thời điểm bắt đầu
Thời điểm truy cập/hoạt động được ghi nhận gần nhất
Địa chỉ IP theo thông tin máy chủ ghi nhận
Các client liên quan
Loại hoặc ngữ cảnh phiên nếu giao diện cung cấp
```

Tên và vị trí các mục có thể khác nhau. Mục tiêu là chọn đúng đối tượng và biết dữ liệu đang hiển thị thuộc lớp phiên nào.

### Không chỉ dựa vào username hoặc email

Username và email có thể đổi hoặc có trường hợp tên gần giống nhau. Dùng user ID trong đúng realm để thực hiện thao tác quản trị sau khi đã đối chiếu bằng thông tin có thẩm quyền.

Một tài khoản bị xóa rồi tạo lại có thể có cùng email nhưng là một định danh khác. Phiên và yêu cầu hỗ trợ phải gắn với đúng tài khoản hiện tại.

## 5. IP và last access cần được diễn giải thận trọng

### IP không tự xác định thiết bị hay con người

Nhiều người có thể dùng chung một IP qua NAT, VPN hoặc proxy. Một người cũng có thể đổi IP do mạng di động, chuyển mạng hoặc cấu hình hạ tầng.

IP do Keycloak ghi nhận còn phụ thuộc cấu hình proxy và nguồn header được tin cậy. Nếu cấu hình sai, dữ liệu có thể chỉ phản ánh một proxy hoặc bị ảnh hưởng bởi đầu vào không đáng tin cậy.

Không kết luận một phiên là độc hại chỉ từ việc IP khác trước mà chưa có bằng chứng bổ sung.

### Last access không phải bằng chứng người dùng đang ngồi trước màn hình

Refresh nền có thể cập nhật hoạt động liên quan tới phiên. Ngược lại, API xác minh JWT cục bộ không tự báo mọi request tới Keycloak.

Vì vậy, thời điểm last access không tương đương:

```text
Lần cuối người dùng chạm bàn phím
Lần cuối họ xem một tài liệu
Lần cuối họ thực hiện một giao dịch nghiệp vụ
```

Cần phối hợp log ứng dụng và nguồn sự kiện phù hợp nếu muốn điều tra các hoạt động đó.

## 6. Kiểm kê bằng Admin REST API

Các ví dụ dưới đây là yêu cầu giao thức minh họa. Dùng access token quản trị có quyền phù hợp qua HTTPS; không gửi token thật vào tài liệu hoặc log.

### Liệt kê phiên của người dùng

```http
GET /admin/realms/company/users/<user-id>/sessions
Authorization: Bearer <admin-access-token>
```

Kết quả có thể cung cấp session ID, thời gian, IP và những client liên quan theo representation quản trị của phiên bản.

Không nhầm đơn vị thời gian của representation quản trị với `exp` hoặc `iat` trong JWT. Đọc schema và chuyển đổi đúng trường trước khi tính tuổi phiên.

### Liệt kê phiên liên quan đến client

```http
GET /admin/realms/company/clients/<client-uuid>/user-sessions?first=0&max=50
Authorization: Bearer <admin-access-token>
```

`client-uuid` là định danh nội bộ mà endpoint quản trị tương ứng yêu cầu, không nên tùy tiện thay bằng client ID hiển thị như `employee-portal`.

### Liệt kê offline session theo người dùng và client

Một endpoint liên quan thường có dạng:

```http
GET /admin/realms/company/users/<user-id>/offline-sessions/<client-uuid>
Authorization: Bearer <admin-access-token>
```

Đây là một đường kiểm kê khác với phiên online. Những API hoặc tham số quản trị offline bổ sung cần được đối chiếu với phiên bản và phạm vi thao tác mong muốn.

Không giả định danh sách online đã bao gồm mọi offline session.

## 7. Phân trang và dữ liệu thay đổi trong khi đọc

Một người dùng hoặc client có thể có nhiều phiên. Công cụ kiểm kê cần xử lý phân trang ở những endpoint có hỗ trợ, không lấy trang đầu rồi kết luận đó là toàn bộ hệ thống.

Trong khi đọc nhiều trang:

- Phiên mới có thể được tạo.
- Phiên cũ có thể kết thúc.
- Last access có thể thay đổi.
- Người dùng hoặc client có thể đổi trạng thái.

Một bản xuất là ảnh chụp quan sát trong một khoảng thời gian, không nhất thiết là một giao dịch nhất quán trên toàn realm.

### Trước khi thao tác hàng loạt

Đối chiếu lại những phiên mục tiêu quan trọng và ghi phạm vi cụ thể. Không lấy một danh sách cũ rồi xóa mọi thứ theo tên hoặc vị trí dòng.

Với một tác vụ dài, cần có mã yêu cầu, checkpoint và kết quả từng mục để biết phần nào đã hoàn tất khi có lỗi giữa chừng.

## 8. Chọn phạm vi kết thúc phiên

| Phạm vi | Khi có thể phù hợp | Điều cần kiểm tra thêm |
|---|---|---|
| Một phiên SSO cụ thể | Người dùng nhận diện một ngữ cảnh không còn cần | Những client nào sẽ bị tác động |
| Các phiên liên quan một người dùng | Sự cố tài khoản hoặc yêu cầu đăng xuất mọi nơi | Offline access, đăng nhập mới và token cũ |
| Phiên ứng dụng riêng | Lỗi hoặc yêu cầu chỉ ở một ứng dụng | SSO và phiên Keycloak có cần giữ không |
| Phạm vi vận hành lớn | Bảo trì hoặc sự cố có phạm vi đã xác định | Gián đoạn, khả năng đăng nhập lại và tải phát sinh |

Một session ID có thể gắn nhiều client. Xóa phiên SSO đó có thể ảnh hưởng nhiều ứng dụng cùng sử dụng ngữ cảnh, không chỉ ứng dụng người dùng đang nhìn thấy.

Nếu yêu cầu chỉ là logout khỏi một ứng dụng, cần dùng cơ chế của ứng dụng và giao thức phù hợp thay vì tự động kết thúc toàn bộ SSO.

## 9. Ví dụ kết thúc một phiên hoặc các phiên của người dùng

### Kết thúc một phiên mục tiêu

Endpoint quản trị phiên online thường có dạng:

```http
DELETE /admin/realms/company/sessions/<session-id>
Authorization: Bearer <admin-access-token>
```

Đối chiếu đúng realm, session ID và người dùng trước thao tác. Với offline session, sử dụng cơ chế hoặc tham số tương ứng được phiên bản hỗ trợ, không suy rằng cùng một lời gọi không có cấu hình bổ sung sẽ xử lý mọi loại phiên.

### Yêu cầu logout người dùng

```http
POST /admin/realms/company/users/<user-id>/logout
Authorization: Bearer <admin-access-token>
```

Thao tác này phục vụ kết thúc các phiên người dùng theo cơ chế quản trị của Keycloak. Cần kiểm tra riêng offline access và những đường truy cập khác thay vì suy rằng mọi credential liên quan đều đã bị thu hồi.

### Đọc lại và kiểm tra tại client

Sau phản hồi thành công:

1. Đọc lại phạm vi phiên tương ứng.
2. Kiểm tra refresh từ phiên mục tiêu.
3. Quan sát logout ở những client được cấu hình nhận thông báo.
4. Kiểm tra API với token đã phát hành theo kế hoạch thử.
5. Ghi nhận phần đã hoàn tất và phần còn chưa đạt mục tiêu.

Một phiên không còn trong danh sách là bằng chứng cho thao tác tại lớp quản trị đó, không phải bằng chứng duy nhất rằng mọi truy cập đã chấm dứt.

## 10. Thông báo logout và phiên của ứng dụng

Keycloak có thể phối hợp logout theo cơ chế giao thức và cấu hình client. Hiệu quả còn phụ thuộc ứng dụng có nhận, xác minh và xử lý thông báo đúng không.

Với OIDC, cần kiểm tra các cơ chế logout được sử dụng trong triển khai. Với SAML, cần kiểm tra hỗ trợ Single Logout, endpoint, binding và điều kiện xác minh tương ứng.

Những tình huống có thể xảy ra:

```text
Phiên Keycloak đã bị kết thúc
  nhưng ứng dụng còn cookie phiên riêng

Thông báo logout đã gửi
  nhưng endpoint ứng dụng không khả dụng

Ứng dụng đã xóa phiên
  nhưng một access token cũ vẫn còn ở nơi khác
```

Không coi cấu hình một logout URL là bằng chứng tích hợp đã hoàn tất. Thử nghiệm cả ứng dụng đang mở, không mở, nhiều tab và trường hợp mất kết nối theo nhu cầu.

### Ứng dụng cần xử lý riêng trạng thái cục bộ

Ứng dụng phải dọn token, cache và trạng thái phiên theo hợp đồng. Một giao diện vẫn hiển thị tên người dùng sau logout có thể là dữ liệu cũ; cần kiểm tra request thật để phân biệt lỗi hiển thị với truy cập còn hoạt động.

Ngược lại, giao diện đã về trang đăng nhập không chứng minh một API khác đã ngừng chấp nhận token.

## 11. Access token cũ có thể còn được chấp nhận

Một API xác minh JWT cục bộ thường dựa vào chữ ký, issuer, audience, thời gian và claim. Nếu không kiểm tra trạng thái thu hồi phù hợp, nó có thể tiếp tục chấp nhận access token chưa hết điều kiện sau khi phiên Keycloak đã bị xóa.

Điều này làm rõ hai mục tiêu khác nhau:

```text
Ngăn tiếp tục refresh hoặc dùng phiên

và

Ngăn mọi yêu cầu API từ access token đã được phát hành
```

Kế hoạch thu hồi phải phù hợp với thời hạn access token và cách API xác minh. Nếu cần phản ứng nhanh, kiến trúc phải có cơ chế đáp ứng thời gian đó; không chỉ dựa vào một nút logout.

### Không vô hiệu hóa kiểm tra token để đồng bộ trải nghiệm

Nếu ứng dụng gặp lỗi sau khi quản trị viên kết thúc phiên, sửa xử lý phiên và refresh của ứng dụng. Không bỏ kiểm tra audience, thời gian hoặc chữ ký để người dùng tiếp tục sử dụng.

Client nên dừng retry không còn hợp lệ và bắt đầu giao dịch xác thực mới khi chính sách cho phép.

## 12. Kết thúc phiên không ngăn đăng nhập mới

Một người dùng còn tài khoản và credential hợp lệ có thể đăng nhập lại sau khi phiên bị kết thúc. Với broker, một ngữ cảnh upstream còn hợp lệ cũng có thể ảnh hưởng trải nghiệm đăng nhập mới theo cấu hình.

Vì vậy, nếu mục tiêu là ngừng sử dụng hoặc xử lý tài khoản bị xâm phạm, có thể cần:

- Vô hiệu hóa tài khoản để chặn đăng nhập mới theo cơ chế tương ứng.
- Xử lý credential bị lộ hoặc liên kết danh tính không còn hợp lệ.
- Thu hồi quyền và membership đã thay đổi.
- Kết thúc phiên cùng đường refresh liên quan.
- Phối hợp với IdP hoặc nguồn federation có thẩm quyền.
- Xử lý token, API key và phiên ứng dụng ngoài Keycloak.

Các bước cần dựa trên phạm vi sự cố, không thực hiện hàng loạt không có mục tiêu. Nhưng cũng không coi logout là thay thế cho toàn bộ quy trình ngừng sử dụng.

## 13. Offline session và danh tính dịch vụ

Offline session có vòng đời và giới hạn riêng. Nó phải được kiểm kê, thu hồi hoặc quản trị bằng cơ chế phù hợp nếu mục tiêu bao gồm truy cập dài hạn.

Một thao tác logout online không nên được xem như đã xử lý mọi offline token mà không kiểm tra.

### Danh tính máy không phải lúc nào cũng xuất hiện giống phiên người dùng

Dịch vụ dùng client credentials hoặc các cơ chế phát token khác có thể có cách quản lý trạng thái khác tùy phiên bản và cấu hình. Danh sách phiên người dùng tương tác không phải danh mục đầy đủ mọi credential dịch vụ hay mọi access token đã cấp.

Để ngừng một tích hợp máy, cần xem client, credential, service account roles, capability và API đích. Không tìm một phiên trình duyệt rồi kết luận dịch vụ không còn truy cập.

### Credential do ứng dụng phát

Một API key riêng, khóa SSH hoặc token của hệ thống khác phải được xử lý tại nơi phát hành hoặc nơi thực thi tương ứng. Keycloak không tự biết mọi bí mật mà người dùng đã tạo sau khi đăng nhập.

## 14. Hỗ trợ người dùng tự quản lý phiên

Nếu phiên bản, cấu hình và quyền cho phép, Account Console hoặc giao diện tự phục vụ có thể giúp người dùng xem và kết thúc những phiên thuộc phạm vi của họ.

Cần làm rõ:

- Người dùng nhìn thấy dữ liệu nào và cách hiểu nó.
- Họ kết thúc một phiên hay toàn bộ phạm vi nào.
- Hành vi sau thao tác trên ứng dụng liên quan.
- Khi nào cần báo sự cố thay vì chỉ logout.

Không hiển thị một địa chỉ IP như định danh chắc chắn của một thiết bị. Nếu sản phẩm có nhãn thiết bị, cần biết nhãn đó được xác minh hay chỉ do phần mềm cung cấp.

Giao diện tự phục vụ phải giới hạn đúng tài khoản. Không cho người dùng truyền một user ID bất kỳ để xem hoặc xóa phiên của người khác.

Tự phục vụ không thay thế quy trình quản trị khi tài khoản đã mất quyền truy cập hoặc có dấu hiệu xâm phạm.

## 15. Quy trình xử lý một phiên đáng ngờ

Một trình tự có thể gồm:

1. Xác nhận người báo và đúng tài khoản bằng cơ chế hỗ trợ phù hợp.
2. Ghi mục tiêu cùng phạm vi thời gian, không yêu cầu password hoặc token.
3. Kiểm kê phiên online, client liên quan và offline access theo nhu cầu.
4. Phối hợp sự kiện xác thực, credential và log ứng dụng để đánh giá.
5. Kết thúc phiên hoặc phạm vi cần thiết theo chính sách.
6. Nếu có dấu hiệu lộ credential, xử lý credential và đường đăng nhập mới.
7. Xác minh refresh, phiên ứng dụng và API quan trọng.
8. Ghi kết quả cùng những đường truy cập chưa thể chặn nếu có.

Không ép người dùng chọn “phiên xấu” chỉ bằng IP nếu dữ liệu không đủ. Quyết định phạm vi cần dựa trên mức rủi ro và bằng chứng, có thể là kết thúc rộng hơn trong tài khoản đó theo quy trình.

Nếu sau thao tác một phiên mới xuất hiện, kiểm tra đó có phải đăng nhập lại hợp lệ, broker tự hoàn tất hay tác nhân chưa bị chặn. Không chỉ lặp xóa phiên mà bỏ qua nguồn tạo mới.

## 16. Tự động hóa quản trị phiên

Một tác vụ tự động nên bắt đầu từ mục tiêu đã được xác định, chẳng hạn ngừng sử dụng một user ID trong một realm, thay vì xóa mọi phiên có last access “trông cũ”.

Bản ghi điều phối có thể gồm:

```json
{
  "requestId": "session-action-0042",
  "realm": "company",
  "userId": "<id-da-doi-chieu>",
  "scope": "USER_ONLINE_SESSIONS",
  "reasonCode": "ACCOUNT_RESPONSE",
  "status": "VERIFYING",
  "results": {
    "keycloakSessionAction": "DONE",
    "refreshCheck": "DONE",
    "applicationLogoutCheck": "PENDING"
  }
}
```

Đây là dữ liệu điều phối minh họa, không phải representation chuẩn của Keycloak.

### Retry có kiểm soát

Sau timeout, thao tác có thể đã hoàn tất. Đọc lại trạng thái hoặc đối soát trước khi quyết định gửi lại, đặc biệt khi tác vụ có nhiều bước.

Nếu phiên đã tự kết thúc và endpoint báo không còn tồn tại, cần phân biệt với lỗi chọn sai realm hoặc ID. Một kết quả “không tìm thấy” không tự chứng minh mọi mục tiêu downstream đều đã đạt.

Tác vụ phải lưu kết quả từng phần, không đánh dấu hoàn tất toàn bộ chỉ vì một lời gọi quản trị thành công.

## 17. Quyền quản trị tối thiểu

Tách nhu cầu xem phiên và kết thúc phiên khi cơ chế phân quyền của phiên bản cho phép. Một công cụ hỗ trợ không nhất thiết cần quyền quản trị toàn realm hoặc sửa mọi credential.

Cần kiểm tra quyền thực tế đối với:

- Đọc người dùng và phiên trong phạm vi được giao.
- Xóa phiên hoặc logout người dùng.
- Quản lý offline session nếu có nhu cầu.
- Thao tác trên client hoặc realm rộng hơn.
- Xem dữ liệu cá nhân trong metadata phiên.

Tên role quản trị không phải mô tả đầy đủ phạm vi hiệu lực. Đánh giá cơ chế quản trị chi tiết và những quyền kéo theo trước khi cấp cho service account.

Credential của công cụ quản trị cần được bảo vệ, luân chuyển và theo dõi. Không đưa token quản trị tới frontend hỗ trợ chỉ vì người vận hành có quyền xem một danh sách phiên.

## 18. Bằng chứng và bảo vệ dữ liệu

Một thao tác quản trị nên có bằng chứng trả lời:

```text
Ai yêu cầu và ai thực hiện?
Realm, user ID, session hoặc phạm vi nào?
Lý do và thời điểm mục tiêu?
Keycloak đã xử lý ra sao?
Client và API đã được kiểm tra thế nào?
Còn bước hoặc giới hạn nào chưa hoàn tất?
```

Cấu hình sự kiện quản trị và nguồn log cần được xác minh theo triển khai. Không mặc định mọi hoạt động đã luôn được ghi hoặc dữ liệu còn đủ thời gian lưu giữ.

Metadata phiên có thể chứa IP, định danh và thông tin client. Hạn chế bên được đọc, thời gian lưu và phạm vi chia sẻ. Không ghi access token, refresh token, cookie hoặc credential vào bằng chứng.

Nếu cần hỗ trợ bằng ảnh chụp, che dữ liệu không cần thiết. Không biến danh sách phiên toàn realm thành tài liệu được chia sẻ rộng chỉ để minh họa một trường hợp.

## 19. Bộ thực hành quản trị phiên

Trong realm thử nghiệm:

1. Đăng nhập người dùng A ở hai trình duyệt hoặc hai ngữ cảnh độc lập.
2. Trong một ngữ cảnh, sử dụng hai client để quan sát một phiên liên quan nhiều ứng dụng.
3. Liệt kê phiên theo người dùng và theo client, đối chiếu user ID, session ID cùng client.
4. Kết thúc một phiên mục tiêu.
5. Kiểm tra refresh và phiên của từng ứng dụng liên quan.
6. Gọi API bằng token đã cấp trước thao tác theo kế hoạch thử để quan sát hiệu lực thực tế.
7. Đăng nhập lại để thấy khác biệt giữa kết thúc phiên và chặn đăng nhập mới.
8. Thử logout phạm vi người dùng và kiểm tra ngữ cảnh còn lại.
9. Nếu có offline access, kiểm tra riêng bằng cơ chế quản trị phù hợp.
10. Ghi kết luận theo từng lớp, không chỉ theo giao diện Keycloak.

Không dùng tài khoản quản trị duy nhất của môi trường làm đối tượng thử. Dùng tài khoản và dữ liệu thử nghiệm để không làm gián đoạn đường quản trị hoặc phát tán token thật.

## 20. Ma trận kiểm tra

| Trường hợp | Điều cần xác minh |
|---|---|
| Một người có hai phiên SSO | Chọn đúng phiên cần kết thúc |
| Một phiên có nhiều client | Biết phạm vi ứng dụng bị ảnh hưởng |
| Liệt kê client có nhiều phiên | Xử lý đủ phân trang và dữ liệu thay đổi |
| IP đổi nhưng người dùng hợp lệ | Không kết luận sai chỉ từ IP |
| Refresh nền | Hiểu last access không đồng nghĩa hiện diện |
| Kết thúc một phiên | Phiên và khả năng refresh mục tiêu được xử lý đúng |
| Ứng dụng không nhận logout | Phát hiện phần chưa hoàn tất tại client |
| Access token cũ còn hạn | Biết hành vi API và thời gian thu hồi |
| Người dùng đăng nhập lại | Phân biệt phiên mới với thao tác logout thất bại |
| Offline session | Không bỏ sót đường dài hạn riêng |
| Service account/API key ngoài phiên người dùng | Có quy trình xử lý đúng nguồn |
| Credential quản trị thiếu quyền | Bị từ chối đúng phạm vi, không cấp rộng tùy tiện |
| Timeout hoặc phiên đã tự hết hạn | Đối soát an toàn, lưu kết quả từng phần |

## 21. Sai lầm thường gặp

| Sai lầm | Cách điều chỉnh |
|---|---|
| Một phiên bằng một thiết bị | Hiểu nhiều trình duyệt, client và ngữ cảnh |
| IP lạ chứng minh bị xâm nhập | Phối hợp bằng chứng và cấu hình proxy |
| Last access là lần cuối người dùng tương tác | Xem nguồn hoạt động được tính |
| Không thấy online session là không còn truy cập | Kiểm tra access token, offline và credential khác |
| Xóa một phiên chỉ ảnh hưởng một app | Xem các client cùng gắn với phiên |
| Logout là chặn tài khoản đăng nhập mới | Xử lý trạng thái tài khoản và credential riêng nếu cần |
| HTTP thành công là mọi ứng dụng đã logout | Đọc lại và kiểm tra client/API thực tế |
| Lấy trang đầu là đủ | Xử lý phân trang và đối soát |
| Dùng client ID ở mọi endpoint quản trị | Phân biệt client ID hiển thị và UUID nội bộ |
| Công cụ hỗ trợ cần toàn quyền realm | Cấp quyền theo thao tác và phạm vi thực tế |

## 22. Câu hỏi tự đánh giá

1. Phiên SSO, phiên client và phiên ứng dụng khác nhau thế nào?
2. Vì sao số phiên không tự bằng số thiết bị vật lý?
3. IP và last access có những giới hạn gì khi điều tra?
4. Một phiên liên quan nhiều client ảnh hưởng cách chọn phạm vi logout ra sao?
5. Sau khi kết thúc phiên Keycloak, tại sao phải kiểm tra refresh và API riêng?
6. Kết thúc phiên có ngăn người dùng còn credential hợp lệ đăng nhập lại không?
7. Offline session và danh tính dịch vụ cần được kiểm kê khác phiên online thế nào?
8. Công cụ quản trị cần xử lý phân trang và timeout ra sao?
9. Những bằng chứng nào chứng minh thao tác đã đạt mục tiêu nghiệp vụ?
10. Khi nào cần xử lý credential hoặc nguồn IdP ngoài việc xóa phiên?

Quản trị phiên hiệu quả cần xác định đúng đối tượng, chọn đúng phạm vi và kiểm tra kết quả ở nơi truy cập thực sự được cho phép. Danh sách Keycloak là một nguồn quan trọng, nhưng phải phối hợp với ứng dụng, token, offline access và credential ngoài hệ thống. Khi từng lớp được kiểm kê rõ ràng, thao tác kết thúc phiên mới có ý nghĩa vận hành cụ thể và có thể đối soát.