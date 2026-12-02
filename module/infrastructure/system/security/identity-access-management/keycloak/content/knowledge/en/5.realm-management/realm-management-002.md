# Tạo, đổi cấu hình, vô hiệu hóa và xóa realm

Realm là một phạm vi quản lý danh tính trong Keycloak. Nó tập hợp người dùng, client, role, group, chính sách xác thực và những cấu hình liên quan. Một thay đổi ở cấp realm có thể ảnh hưởng đồng thời đến nhiều ứng dụng; vì vậy thao tác quản lý realm cần được hiểu theo cả cấu hình lưu trữ và hành vi mà người dùng thực sự nhận được.

Bài học thuộc chương **Quản lý realm**, đi qua vòng đời từ tạo mới đến thay đổi, tạm ngừng và xóa. Ví dụ dùng realm riêng `acme-lifecycle-lab`, áp dụng cho hệ thống danh tính phục vụ ứng dụng OIDC/SAML ở mọi nền tảng.

## 1. Mục tiêu và phạm vi

Sau bài học, người học có thể:

- Tạo realm với tên và trạng thái ban đầu có chủ đích.
- Phân biệt realm name, display name và ID nội bộ.
- Thay đổi cấu hình qua Admin Console hoặc Admin REST API rồi đọc lại để xác nhận.
- Hiểu tác động và giới hạn của việc đặt `enabled=false`.
- Giữ một đường quản trị có thể dùng để bật lại realm.
- Chuẩn bị xóa realm dựa trên phụ thuộc, dữ liệu cần giữ và khả năng phục hồi.
- Phân biệt xóa realm với logout, thu hồi token hoặc dọn hạ tầng.

Bài thực hành cần môi trường riêng và quyền phù hợp. Không thực hành vô hiệu hóa hoặc xóa `master`, realm production hay realm dùng chung chỉ để quan sát kết quả.

## 2. Mô hình vòng đời

Có thể tổ chức vận hành theo vòng đời sau:

```mermaid
stateDiagram-v2
    [*] --> ChuanBi
    ChuanBi --> DangHoatDong: Tạo và bật sau khi chuẩn bị
    DangHoatDong --> DangHoatDong: Đổi cấu hình có kiểm chứng
    DangHoatDong --> VoHieuHoa: enabled=false
    VoHieuHoa --> DangHoatDong: enabled=true và kiểm chứng
    VoHieuHoa --> ChoXoa: Rà soát ngừng sử dụng
    ChoXoa --> VoHieuHoa: Chưa đủ điều kiện xóa
    ChoXoa --> DaXoa: Xóa realm đã xác nhận
    DaXoa --> [*]
```

`ChuanBi` và `ChoXoa` là trạng thái quy trình do đội vận hành định nghĩa, không phải các giá trị enum mặc định của Keycloak. Hai trạng thái bật/tắt được thể hiện qua thuộc tính `enabled`; xóa là một thao tác loại bỏ tài nguyên.

| Hành động | Realm còn tồn tại? | Cấu hình và dữ liệu còn được giữ? | Mục tiêu |
|---|---|---|---|
| Đổi cấu hình | Có | Có, với phần thay đổi đã lưu | Điều chỉnh hành vi |
| Vô hiệu hóa | Có | Không phải thao tác xóa dữ liệu | Tạm ngừng khả năng sử dụng theo cơ chế realm |
| Bật lại | Có | Dùng lại trạng thái đã giữ | Khôi phục hoạt động sau kiểm tra |
| Xóa | Không còn tài nguyên realm đó | Dữ liệu thuộc phạm vi bị loại bỏ ở hệ thống đích | Kết thúc vòng đời realm |

Không dùng việc xóa realm như một công tắc maintenance. Nếu cần dừng tạm, chọn biện pháp phù hợp và có đường quay lại rõ ràng.

## 3. Ba loại định danh cần phân biệt

Giả sử một biểu diễn realm rút gọn:

```json
{
  "id": "realm-id-minh-hoa",
  "realm": "acme-lifecycle-lab",
  "displayName": "Acme Lifecycle Lab",
  "enabled": true
}
```

| Giá trị | Vai trò | Hệ quả cần biết |
|---|---|---|
| `realm` | Tên realm | Thường xuất hiện trong đường dẫn giao thức và Admin REST API |
| `displayName` | Tên hiển thị | Phục vụ giao diện, không phải khóa định tuyến thay thế |
| `id` | Định danh nội bộ | Giúp đối chiếu đúng đối tượng, nhất là khi có tạo lại |

Với URL gốc `https://sso.example.com`, realm trên có issuer OIDC dự kiến:

```text
https://sso.example.com/realms/acme-lifecycle-lab
```

Đổi display name không đồng nghĩa đổi issuer. Đổi realm name có thể làm thay đổi đường dẫn và hợp đồng tích hợp, vì vậy không coi đó là một thay đổi thẩm mỹ tương đương.

Các tham số `{realm}` trong nhóm Admin REST API dùng **tên realm**, không phải ID nội bộ. [Tham chiếu Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/).

### 3.1. Chọn tên để ít phải đổi

Nên chọn tên ổn định và có quy ước rõ, ví dụ dùng chữ thường, số và dấu gạch nối theo quy ước nội bộ phù hợp. Tránh nhét ngày triển khai hoặc tên một máy vật lý vào realm phục vụ lâu dài nếu các giá trị đó sẽ thay đổi thường xuyên.

Đồng thời phân biệt môi trường bằng hostname và quy trình quản lý phù hợp. Một realm có tên `acme` ở staging và một realm `acme` ở production không phải cùng một tài nguyên chỉ vì trùng tên.

### 3.2. Tạo lại cùng tên không phải khôi phục danh tính cũ

Sau khi xóa rồi tạo lại `acme-lifecycle-lab`, URL có thể nhìn giống trước nhưng realm mới có thể có ID, khóa ký, user ID và cấu hình khác. Ứng dụng đang giữ liên kết người dùng hoặc cache khóa không tự hiểu đây là sự thay thế hợp lệ cho mọi trạng thái cũ.

Không dùng “tên giống nhau” làm bằng chứng dữ liệu danh tính đã được phục hồi.

## 4. Chuẩn bị trước thao tác

Ghi rõ bốn thông tin cho mọi lần thay đổi:

```text
Server/môi trường đích
Realm name và ID đang quan sát
Chủ thể thực hiện và quyền cần thiết
Kết quả mong đợi cùng cách kiểm chứng
```

Đối với vô hiệu hóa hoặc xóa, bổ sung:

- Các client và ứng dụng đang phụ thuộc realm.
- Luồng quản trị sẽ dùng khi realm không thể đăng nhập như trước.
- Dữ liệu phải giữ, nơi lưu và thời hạn xử lý.
- Nguồn tự động hóa có thể ghi đè hoặc tạo lại realm.
- Phương án quay lại hoặc phục hồi tương ứng.

Danh sách realm mà một tài khoản nhìn thấy có thể bị lọc theo quyền. Không kết luận realm không tồn tại trên server chỉ vì nó không hiện trong menu của một tài khoản có quyền hạn chế.

Token quản trị phải còn hợp lệ và có quyền thực hiện hành động cụ thể. Quyền đọc một realm không tự chứng minh quyền sửa hoặc xóa realm đó.

## 5. Tạo realm bằng Admin Console

Trong môi trường lab:

1. Đăng nhập Admin Console bằng tài khoản có quyền tạo realm.
2. Xác nhận đúng hostname và môi trường.
3. Dùng chức năng tạo realm.
4. Nhập tên `acme-lifecycle-lab` và chọn trạng thái ban đầu theo kế hoạch.
5. Tạo rồi kiểm tra ngữ cảnh realm đang được chọn.
6. Mở phần cấu hình chung để đọc lại realm name, display name và trạng thái.

Keycloak cung cấp thao tác tạo và chuyển realm trong Admin Console; quyền nhìn thấy và quản lý phụ thuộc tài khoản. [Hướng dẫn quản trị Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

### 5.1. Tạo xong chưa có nghĩa sẵn sàng cho ứng dụng

Một realm mới vẫn cần được chuẩn bị theo mục đích sử dụng, chẳng hạn:

- Client và callback hợp lệ.
- Mô hình user, group và role.
- Chính sách đăng nhập, credential và MFA.
- Nguồn danh tính liên kết nếu có.
- Cấu hình email và hành động tài khoản nếu sử dụng.
- Vòng đời phiên/token và sự kiện cần theo dõi.

Không đưa ứng dụng thật vào một realm mới chỉ vì discovery đã trả được JSON. Discovery là một phép kiểm tra cấu hình giao thức, không thay thế việc kiểm thử luồng ứng dụng.

### 5.2. Có thể chuẩn bị khi chưa mở sử dụng

Với quy trình phù hợp, có thể tạo realm trong trạng thái chưa bật để chuẩn bị rồi bật ở thời điểm đã thống nhất. Cần kiểm tra đường quản trị vẫn dùng được từ chủ thể có quyền và xác định trước phép thử sau khi bật.

Không dùng trạng thái tắt để cất giữ vô thời hạn một tập secret hoặc dữ liệu không còn mục đích; vô hiệu hóa không thay thế chính sách vòng đời dữ liệu.

## 6. Tạo realm bằng Admin REST API

Các request sau minh họa hợp đồng API. Placeholder token không phải credential dùng được; không đưa token thật vào tài liệu hoặc log chia sẻ.

Ví dụ tạo realm lab ở trạng thái chưa bật:

```http
POST /admin/realms HTTP/1.1
Host: sso-lab.example.com
Authorization: Bearer <token-quan-tri-du-quyen>
Content-Type: application/json

{
  "realm": "acme-lifecycle-lab",
  "displayName": "Acme Lifecycle Lab",
  "enabled": false,
  "registrationAllowed": false
}
```

`POST /admin/realms` nhận biểu diễn realm để tạo/import; tên realm phải duy nhất. Thành công thường được thể hiện bằng `201`; trùng tên có thể trả `409`. Đọc tài liệu của phiên bản đang vận hành để đối chiếu toàn bộ điều kiện và phản hồi. [API tạo realm](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

Sau đó đọc lại:

```http
GET /admin/realms/acme-lifecycle-lab HTTP/1.1
Host: sso-lab.example.com
Authorization: Bearer <token-quan-tri-du-quyen>
Accept: application/json
```

Ghi lại một tập trường cần thiết, không xuất toàn bộ dữ liệu ra nơi công khai. ID đọc được lúc này có ích cho các bước đối chiếu trước khi vô hiệu hóa hoặc xóa sau đó.

### 6.1. Xử lý request bị gián đoạn

Nếu công cụ timeout sau request tạo, không lập tức gửi lại rồi kết luận `409` là thất bại hoàn toàn. Request đầu có thể đã tạo realm nhưng phản hồi chưa đến client.

Đọc lại đúng realm trên đúng server, đối chiếu cấu hình và nhật ký thay đổi nếu có. Không tự chuyển sang sửa hoặc xóa một realm trùng tên mà chưa xác định nó thuộc lần thao tác này.

## 7. Đổi cấu hình có phạm vi rõ ràng

Trong Admin Console, chọn đúng realm và mở nhóm cấu hình cần đổi. Tên tab và vị trí điều khiển có thể thay đổi theo phiên bản; bám theo ý nghĩa cấu hình thay vì chỉ theo ảnh chụp giao diện.

Các thay đổi thường gặp:

| Nhóm | Ví dụ | Tác động cần đánh giá |
|---|---|---|
| Giao diện chung | Display name | Hiển thị trên các màn hình có sử dụng giá trị đó |
| Chính sách tài khoản | Đăng ký, reset password, xác minh email | Đường đi của người dùng và yêu cầu email |
| Xác thực | Flow, phương thức và MFA | Những ai có thể đăng nhập và cần làm bước nào |
| Phiên/token | Thời gian sống và chính sách liên quan | Vòng đời truy cập và trải nghiệm sử dụng |
| Tích hợp | SMTP, provider và nguồn user | Phụ thuộc ngoài realm |
| Giao thức/công bố URL | Tên realm hoặc cấu hình URL liên quan | Issuer, endpoint và liên kết hành động |

Chỉ thay những phần cần thiết cho mục tiêu. Không gom đổi tên hiển thị, tắt đăng ký và thay toàn bộ authentication flow vào cùng một thử nghiệm nhỏ nếu không có nhu cầu phối hợp.

### 7.1. Cập nhật qua API

Ví dụ đổi tên hiển thị và bật realm đã chuẩn bị:

```http
PUT /admin/realms/acme-lifecycle-lab HTTP/1.1
Host: sso-lab.example.com
Authorization: Bearer <token-quan-tri-du-quyen>
Content-Type: application/json

{
  "displayName": "Acme Training Lab",
  "enabled": true,
  "registrationAllowed": false
}
```

Keycloak mô tả endpoint này là cập nhật thông tin cấp cao của realm. Dữ liệu user, role hoặc client lồng trong representation không được xử lý như một thao tác cập nhật toàn bộ các tài nguyên đó. [API cập nhật realm](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

Do đó, không nhét một mảng `users` hoặc `clients` vào request trên rồi coi mọi tài nguyên đã được đồng bộ. Những tài nguyên đó có API và vòng đời quản lý riêng.

Cũng không suy từ ví dụ Keycloak rằng mọi API `PUT` trong mọi hệ thống đều có cùng hành vi với một body rút gọn. Khi xây công cụ, dùng đúng hợp đồng và cấu trúc trường được hỗ trợ của phiên bản đích.

### 7.2. Đọc trước và sau thay đổi

Một chu trình có thể kiểm chứng:

```text
Đọc trạng thái hiện tại
→ chọn tập trường cần đổi
→ gửi thay đổi
→ đọc lại các trường đó
→ kiểm tra hành vi liên quan
→ ghi kết quả
```

Không gửi lại toàn bộ snapshot cấu hình cũ chỉ để thay một trường nhỏ. Nếu người khác đã thay đổi cấu hình trong lúc đó, công cụ có thể ghi đè ngoài ý muốn. Cần có cơ chế điều phối thay đổi, kiểm tra chênh lệch và giới hạn người ghi phù hợp.

Không mặc định API có khóa đồng thời hoặc ETag bảo vệ mọi lần cập nhật. Chỉ dựa vào cơ chế được tài liệu hóa và thực sự kiểm chứng trong môi trường.

### 7.3. Cấu hình lưu đúng và hành vi đúng là hai lớp

Sau khi bật realm, `GET` trả `enabled=true` chỉ xác nhận trạng thái cấu hình. Để kết luận client hoạt động, còn cần một vòng đăng nhập của client thử nghiệm.

Tương tự, đổi một thời gian sống token không làm chuỗi token đã phát hành trước đó tự được sửa lại. Khi đánh giá tác động, phân biệt trạng thái đã có và đối tượng được tạo sau thay đổi.

## 8. Thay realm name cần được coi là thay đổi tích hợp

Nếu mục tiêu chỉ là đổi chữ hiển thị trên trang đăng nhập, ưu tiên thay display name phù hợp. Đổi realm name có thể tác động đến:

- Issuer và URL discovery OIDC.
- Địa chỉ authorization, token, UserInfo và JWKS.
- Metadata và định danh tích hợp SAML theo cấu hình.
- Callback broker có phần tên realm.
- Link hành động hoặc URL được gửi cho người dùng.
- Cấu hình ứng dụng, script quản trị và chính sách mạng theo đường dẫn.

Không mặc định Keycloak tạo một alias URL vĩnh viễn cho tên cũ. Không tắt kiểm tra issuer của ứng dụng để làm cho tên mới “chạy được”.

Một thay đổi tên cần danh sách tích hợp, lịch chuyển đổi và kiểm chứng tương ứng. Trong nhiều hệ thống, di chuyển sang một realm mới có kế hoạch có thể là lựa chọn cần đánh giá; không quyết định chỉ dựa vào việc trường tên có thể sửa trên giao diện.

## 9. Vô hiệu hóa realm

### 9.1. Mục đích và phạm vi

Đặt `enabled=false` dùng để ngừng khả năng sử dụng realm theo kiểm tra trạng thái của Keycloak mà vẫn giữ tài nguyên để quản lý hoặc bật lại. Đây là thay đổi ở phạm vi realm, có thể ảnh hưởng nhiều client cùng lúc.

Những việc khác cần được phân biệt:

```text
Tắt một user       → nhắm đến một tài khoản
Tắt một client     → nhắm đến một tích hợp
Tắt cả realm      → nhắm đến phạm vi danh tính rộng hơn
Dừng server        → ảnh hưởng các realm trên instance hoặc cụm tương ứng
Xóa realm          → kết thúc tài nguyên thay vì tạm ngừng
```

Nếu chỉ một ứng dụng lab cần dừng, tắt cả realm có thể vượt quá phạm vi cần thiết.

### 9.2. Giữ đường quản trị để bật lại

Trước khi tắt, bảo đảm có chủ thể quản trị phù hợp vẫn truy cập được qua một ngữ cảnh hoạt động, chẳng hạn tài khoản `master` được cấp quyền với realm đích trong mô hình đang dùng.

Không dựa duy nhất vào một tài khoản chỉ đăng nhập trong chính realm sắp tắt. Phiên console đang mở cũng không phải kế hoạch phục hồi đáng tin nếu token hết hạn hoặc cần đăng nhập lại.

Thử đường quản trị này trong lab trước khi làm thay đổi có ảnh hưởng thật. Việc tắt `master` nằm ngoài bài thực hành.

### 9.3. Thao tác và xác nhận

Trong cấu hình realm, chuyển trạng thái Enabled sang tắt và lưu theo giao diện hỗ trợ. Qua API, dạng request minh họa:

```http
PUT /admin/realms/acme-lifecycle-lab HTTP/1.1
Host: sso-lab.example.com
Authorization: Bearer <token-quan-tri-du-quyen>
Content-Type: application/json

{
  "enabled": false
}
```

Sau khi đọc lại trạng thái, thử các hành trình phù hợp của lab:

- Một lần đăng nhập mới qua client thử nghiệm.
- Việc dùng một phiên trình duyệt đã có trước đó.
- Refresh token nếu lab đã có phép thử được chuẩn bị.
- Khả năng truy cập quản trị từ đường đã giữ riêng.

Ghi lại lỗi và hành vi thực tế của phiên bản đang chạy. Không yêu cầu mọi endpoint phải trả cùng một status hoặc cùng một trang lỗi chỉ vì realm đang tắt.

### 9.4. Không coi tắt realm là xóa token khỏi mọi API

API có thể xác minh JWT cục bộ bằng khóa đã cache và không gọi Keycloak ở từng request. Vì vậy, không hứa rằng bật/tắt realm làm mọi access token đang lưu ở mọi nơi mất hiệu lực tức thời.

Nếu mục tiêu là ứng phó sự cố hoặc chấm dứt truy cập, phải thiết kế cả chính sách phiên, thu hồi credential, hành vi resource server và cơ chế kiểm soát cần thiết. Thuộc tính `enabled` chỉ là một phần của kết quả cần đạt.

Vô hiệu hóa cũng không xóa dữ liệu cá nhân, log, export hay backup. Dữ liệu còn được giữ cần tiếp tục có quyền truy cập và thời hạn phù hợp.

## 10. Bật lại realm

Để bật lại, xác nhận nguyên nhân tạm ngừng đã được giải quyết rồi đặt `enabled=true` bằng chủ thể quản trị còn hoạt động.

Sau đó kiểm tra:

1. Cấu hình đọc lại đúng trạng thái bật.
2. Discovery và issuer vẫn theo hợp đồng dự kiến.
3. Client thử nghiệm đăng nhập và nhận token phù hợp.
4. Claim/quyền liên quan vẫn đúng.
5. Callback, IdP và email hành động quan trọng không bị đổi ngoài kế hoạch.
6. Không xuất hiện lỗi lặp hoặc tải tăng bất thường khi các client kết nối lại.

Không mặc định bật lại sẽ khôi phục mọi phiên đã bị kết thúc hoặc mọi token đã bị thu hồi bởi các thao tác khác. Những trạng thái đó có vòng đời riêng.

## 11. Xóa realm: chuẩn bị trước khi gửi lệnh

Xóa realm tác động đến một phạm vi danh tính lớn. Trước khi thực hiện, xác nhận:

| Hạng mục | Câu hỏi |
|---|---|
| Đối tượng | Đúng server, realm name và ID đã rà soát chưa? |
| Quyền sở hữu | Realm hoàn toàn thuộc phạm vi được phép kết thúc chưa? |
| Ứng dụng | Client nào còn sử dụng issuer hoặc metadata này? |
| Dữ liệu | Có user, credential hoặc cấu hình nào phải giữ không? |
| Nguồn ngoài | IdP, nguồn user, DB ứng dụng và SMTP liên quan thế nào? |
| Tự động hóa | Import, seed, Operator hoặc GitOps có tạo lại realm không? |
| Khôi phục | Có bản sao phù hợp và đã kiểm thử cách phục hồi chưa? |
| Thời điểm | Những người phụ thuộc đã được xử lý theo quy trình chưa? |

Không bắt buộc phải tạo một bản sao chứa toàn bộ secret cho mọi lab dùng dữ liệu tổng hợp. Chọn dữ liệu cần giữ theo mục đích; bản sao cũng làm tăng số nơi phải bảo vệ.

### 11.1. Export và backup không đồng nhất

Export cấu hình có ích trong các quy trình được hỗ trợ nhưng không mặc định là bản phục hồi đầy đủ cho mọi trạng thái. Kế hoạch backup cần bao gồm các dữ liệu và secret liên quan theo kiến trúc thực tế.

Nếu nhiều realm dùng chung DB, khôi phục toàn bộ DB về thời điểm cũ có thể ảnh hưởng cả các realm không bị xóa. Cần lập kế hoạch phục hồi cô lập hoặc quy trình phù hợp, không coi restore toàn DB là thao tác riêng của một realm.

Kiểm tra nội dung export trước khi lưu vào repository hoặc chia sẻ. File JSON có thể chứa thông tin nhạy cảm tùy phương thức và tùy chọn xuất.

### 11.2. Vô hiệu hóa trước khi xóa là một chiến lược vận hành

Có thể chọn giai đoạn tắt realm để kiểm tra phụ thuộc trước khi xóa. Đây là lựa chọn quy trình, không phải điều kiện kỹ thuật bắt buộc của mọi API xóa.

Khoảng chờ chỉ có ý nghĩa khi có quan sát và tiêu chí rõ: không còn client hợp lệ phụ thuộc, dữ liệu được xử lý và không có nguồn tạo lại ngoài kế hoạch. Chờ một khoảng thời gian tùy ý không tự chứng minh realm không được dùng.

## 12. Thực hiện xóa và kiểm chứng

### 12.1. Qua Admin Console

1. Đăng nhập từ ngữ cảnh quản trị vẫn hoạt động.
2. Chọn đúng realm lab.
3. Đọc lại tên và ID nếu giao diện hoặc quy trình cung cấp.
4. Dùng hành động xóa realm theo phiên bản.
5. Đọc nội dung xác nhận và đối chiếu đúng đối tượng.
6. Sau thao tác, quay về ngữ cảnh quản trị phù hợp và kiểm tra tài nguyên.

Không bấm xác nhận chỉ vì tên hiển thị trông quen; dùng hostname và tên realm làm dữ kiện đối chiếu chính.

### 12.2. Qua API

Ví dụ sau chỉ dành cho realm lab đã được xác nhận đủ điều kiện xóa:

```http
DELETE /admin/realms/acme-lifecycle-lab HTTP/1.1
Host: sso-lab.example.com
Authorization: Bearer <token-quan-tri-du-quyen>
```

Endpoint xóa realm dùng tên realm, với phản hồi thành công được mô tả là `204`. [API xóa realm](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

Trước khi gửi, đọc lại tài nguyên đích và so ID với danh sách tác động đã chốt. Nếu tên realm đã được người khác xóa rồi tạo lại, không tiếp tục xóa một tài nguyên mới chỉ vì tên vẫn khớp.

### 12.3. Sau khi xóa

Kiểm tra bằng chủ thể có quyền đọc phù hợp:

- Realm không còn trong truy vấn tài nguyên đích ở đúng server.
- Luồng client cũ không thể thực hiện đăng nhập mới như trước.
- Realm hoặc ứng dụng khác vẫn hoạt động.
- Nguồn import/seed/controller không tự tạo lại realm ngoài kế hoạch.
- Dữ liệu ứng dụng và tích hợp ngoài được xử lý theo quyết định riêng.
- File export, log và backup có trạng thái lưu/xóa rõ.

Không kết luận chỉ từ một `404`: có thể request đi nhầm server, sai path hoặc bị lớp proxy che tài nguyên. Kết hợp phản hồi thao tác, truy vấn có thẩm quyền và đúng ngữ cảnh triển khai.

Xóa realm không tự xóa mọi dữ liệu nghiệp vụ tại ứng dụng, tài khoản thật ở IdP ngoài hoặc mọi bản sao backup. Cũng không mặc định mọi API đã cache khóa sẽ lập tức ngừng chấp nhận token cũ; cần xử lý theo chính sách vòng đời truy cập.

## 13. Tự động hóa vòng đời realm

Một công cụ quản lý realm cần quyết định trạng thái mong muốn thay vì chỉ gửi chuỗi lệnh:

```text
Nếu realm chưa tồn tại → tạo theo cấu hình đã duyệt
Nếu đã tồn tại → đối chiếu quyền sở hữu và trạng thái
Nếu có khác biệt → chỉ thay tập trường được quản lý
Nếu yêu cầu tắt → giữ đường quản trị và kiểm chứng hành vi
Nếu yêu cầu xóa → kiểm tra danh tính tài nguyên và điều kiện kết thúc
```

Không tự động chuyển một lỗi `403` thành thao tác xin quyền toàn hệ thống. Không tự xóa rồi tạo lại realm khi update thất bại; cách đó thay đổi dữ liệu và danh tính rộng hơn mục tiêu sửa cấu hình.

Các yêu cầu quan trọng của công cụ:

- Có cấu hình đích rõ ràng và hạn chế nhầm production.
- Có danh sách trường được phép quản lý.
- Không in token hoặc secret khi log request/response.
- Xử lý timeout bằng đọc lại trạng thái trước retry.
- Không ghi đè thay đổi đồng thời bằng snapshot cũ.
- Phân biệt lỗi quyền, lỗi không tồn tại và lỗi dữ liệu.
- Ghi lại người/chủ thể thực hiện cùng kết quả có thể kiểm tra.

Nếu tài nguyên được quản lý bằng cấu hình khai báo, các thao tác Console thủ công cần được phản ánh vào nguồn quản lý tương ứng để tránh bị ghi đè ở lần đồng bộ tiếp theo.

## 14. Lỗi thường gặp

| Hiện tượng | Cần kiểm tra |
|---|---|
| Tạo realm trả `409` | Realm cùng tên đã có hoặc request trước đã thành công nhưng client timeout |
| User quản trị không thấy realm | Quyền nhìn thấy và môi trường đích, không chỉ tên realm |
| PUT thành công nhưng user/client không đổi | Có đang gửi tài nguyên lồng vào endpoint chỉ cập nhật cấp realm không? |
| Đổi tên rồi ứng dụng báo issuer sai | Hợp đồng URL và cấu hình client chưa chuyển theo kế hoạch |
| Tắt realm xong không đăng nhập Console được | Đường quản trị có nằm trong chính realm bị tắt không? |
| API nghiệp vụ vẫn chấp nhận token cũ | Kiểm tra JWT cục bộ, thời hạn và chính sách thu hồi của API |
| Bật lại nhưng phiên cũ không trở về | Phiên/token đã được xử lý riêng, không chỉ dựa vào enabled |
| Realm bị xóa rồi xuất hiện lại | Nguồn import, seed hoặc cấu hình khai báo đang tạo lại |
| Tạo lại cùng tên nhưng user khác trước | Định danh và dữ liệu mới không phải trạng thái realm cũ |
| Restore một realm làm mất thay đổi ở realm khác | Đã khôi phục toàn DB chia sẻ thay vì phạm vi phù hợp |

Đọc status code cùng ngữ cảnh. `401` thường dẫn đến kiểm tra xác thực người gọi; `403` dẫn đến quyền; `404` cần xem đích và đường dẫn; lỗi dữ liệu cần xem representation và cấu hình phiên bản. Không dùng một quy tắc chung để sửa tất cả bằng cách nới quyền.

## 15. Bài thực hành vòng đời đầy đủ

Dùng một realm riêng chỉ có dữ liệu tổng hợp:

1. Ghi server đích và tài khoản quản trị sử dụng.
2. Tạo `acme-lifecycle-lab` ở trạng thái chưa bật, không mở tự đăng ký.
3. Đọc lại và ghi realm name, ID, display name, enabled.
4. Đổi display name, bật realm và xác nhận bằng đọc lại.
5. Nếu có client thử nghiệm đã chuẩn bị, thực hiện một vòng đăng nhập.
6. Đối chiếu issuer trước và sau khi chỉ đổi display name.
7. Kiểm tra đường quản trị độc lập, sau đó vô hiệu hóa realm lab.
8. Quan sát đăng nhập mới và các trạng thái phiên đã được chuẩn bị để thử.
9. Bật lại và kiểm chứng hành trình client.
10. Rà soát dữ liệu, phụ thuộc và nguồn tạo lại rồi xóa realm riêng khi bài lab kết thúc.
11. Xác nhận realm không còn và các realm ngoài phạm vi vẫn hoạt động.

Không cần đổi realm name trong bài thực hành này để chứng minh rằng nó ảnh hưởng URL. Nếu muốn thử thay tên, hãy lập bài kiểm thử tích hợp riêng với phạm vi callback/issuer và phương án quay lại rõ ràng.

Mẫu ghi kết quả:

```text
Môi trường/server:
Phiên bản Keycloak:
Realm name và ID ban đầu:
Trạng thái khi tạo:
Các trường cấu hình đã đổi:
Issuer trước/sau đổi display name:
Kết quả thử khi disabled:
Đường quản trị dùng để bật lại:
Kết quả sau khi bật:
Điều kiện xóa đã xác nhận:
Kết quả xóa và kiểm chứng:
Dữ liệu hoặc bản sao còn giữ:
```

Không đưa token quản trị, credential client hoặc dữ liệu hồ sơ thật vào báo cáo.

## 16. Câu hỏi tự kiểm tra

1. Realm name, display name và ID nội bộ được dùng cho các mục đích nào?
2. Vì sao đổi display name và đổi realm name có mức tác động tích hợp khác nhau?
3. Một `GET` realm trả được dữ liệu có chứng minh người gọi được xóa realm đó không?
4. Vì sao `PUT /admin/realms/{realm}` không thay thế API quản lý user hoặc client?
5. Khi tắt realm, đường quản trị nào cần được chuẩn bị để bật lại?
6. Tại sao vô hiệu hóa realm không đủ để cam kết mọi JWT ở mọi API mất hiệu lực tức thời?
7. Tạo lại realm cùng tên còn thiếu gì để được xem là phục hồi realm cũ?
8. Xóa realm còn để lại những dữ liệu nào ngoài Keycloak cần xử lý riêng?
9. Vì sao restore toàn DB có thể vượt phạm vi phục hồi một realm?

Quản lý vòng đời realm cần kết hợp trạng thái cấu hình, quyền quản trị và hợp đồng với các ứng dụng. Đọc lại dữ liệu giúp xác nhận thay đổi đã lưu; kiểm thử đúng hành trình giúp xác nhận thay đổi đem lại hành vi dự kiến.