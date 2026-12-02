# Fine-grained admin permissions và kiểm tra quyền hiệu lực

## 1. Từ quyền quản trị một loại tài nguyên đến quyền trên tài nguyên cụ thể

Một nhân viên tích hợp cần xem cấu hình của client `billing-web`, nhưng không cần quản lý mọi client trong realm. Nếu cấp role quản trị quá rộng để màn hình hoạt động ngay, phạm vi quyền có thể vượt nhu cầu.

Fine-grained admin permissions là cơ chế phân quyền quản trị chi tiết của Keycloak. Mục tiêu là biểu diễn những quyền như một chủ thể được thực hiện hành động quản trị nào trên tài nguyên hoặc tập tài nguyên nào, trong phạm vi khả năng được phiên bản hỗ trợ.

Cần phân biệt:

| Cơ chế | Ví dụ | Phạm vi cần hiểu |
| --- | --- | --- |
| Role quản trị dựng sẵn | `manage-users`, `manage-clients`, `realm-admin` | Thường cấp năng lực rộng trên nhóm tài nguyên hoặc realm |
| Quyền quản trị chi tiết | Xem một client được chỉ định | Phụ thuộc resource, action, policy và cách endpoint đánh giá |
| Quyền nghiệp vụ ứng dụng | Duyệt hóa đơn hoặc đọc tài liệu | Do ứng dụng hoặc Authorization Services cho dữ liệu nghiệp vụ thực thi |

Fine-grained admin permissions không phải cách tự động biến mọi role rộng thành quyền hẹp. Nó cũng không thay thế phân quyền tại API nghiệp vụ của ứng dụng.

## 2. Kiểm tra thế hệ tính năng trước khi cấu hình

Keycloak có các thế hệ cơ chế quản trị chi tiết, thường được phân biệt là V1 và V2 trong tài liệu hoặc cấu hình tính năng tương ứng. Không xem chúng là hai giao diện khác nhau của một mô hình hoàn toàn giống nhau.

Những khác biệt cần kiểm tra gồm:

- Cách bật và quản lý quyền.
- Loại tài nguyên được hỗ trợ.
- Hành động hoặc scope quản trị có thể cấp.
- Cách policy nhận diện chủ thể.
- Cách quyền áp dụng cho một resource, một tập resource hoặc loại tài nguyên.
- Cách đánh giá danh sách, truy cập theo ID và những thao tác liên quan.
- Hành vi khi cùng tồn tại role quản trị rộng.

Ở mô hình cũ, có thể gặp cấu hình quản lý permission gắn với từng tài nguyên. Ở mô hình khác, giao diện và quy trình quản lý quyền được tổ chức tập trung hơn. Phải dùng đúng hướng dẫn của phiên bản triển khai, không sao chép các bước rồi tự chỉnh những đối tượng nội bộ cho đến khi màn hình giống ví dụ.

Không mặc định cấu hình V1 tự được chuyển thành V2 với ý nghĩa tương đương. Nâng cấp hoặc chuyển thế hệ là thay đổi mô hình bảo mật cần có kế hoạch và kiểm thử lại.

Tên mục trong Admin Console hoặc tên scope không phải bằng chứng đầy đủ về hành vi. Kết quả cuối cùng cần được xác nhận trên API thật.

## 3. Mô hình resource, action, policy và permission

Có thể hiểu một quyền quản trị chi tiết qua bốn thành phần:

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Resource | Tài nguyên hoặc tập tài nguyên nào? | Client `billing-web` |
| Action hoặc scope | Được thực hiện loại thao tác gì? | Xem cấu hình theo khả năng hỗ trợ |
| Policy | Chủ thể nào hoặc điều kiện nào đáp ứng? | Thành viên nhóm vận hành tích hợp |
| Permission | Liên kết resource/action với policy nào? | Nhóm đó được xem client đã chọn |

Không phải mọi loại tài nguyên đều có cùng bộ action. Quyền xem client, quản lý user, thay membership group và gán role có thể có đường kiểm tra khác nhau.

Đặc biệt, “manage” không tự có nghĩa chỉ sửa một field. Nếu yêu cầu chỉ cho cập nhật một thuộc tính cụ thể nhưng scope thực tế cho phép cập nhật rộng hơn, quyền đó chưa đáp ứng giới hạn mong muốn.

Ví dụ mục tiêu:

```text
Realm: training
Actor: integration-operator
Resource được giao: billing-web
Được phép: những thao tác xem cấu hình đã thống nhất
Không được phép:
  sửa hoặc xóa billing-web
  xem hoặc sửa client ngoài phạm vi
  quản lý user, role, IdP hoặc realm ngoài hợp đồng
```

Dữ liệu nhạy cảm như client secret cần được phân loại riêng. Không suy rằng mọi endpoint GET đều là đọc ít rủi ro hoặc một scope có tên “view” tự loại trừ mọi thông tin xác thực.

## 4. Quyền hiệu lực đến từ nhiều đường

Khi một thao tác thành công, quyền có thể không đến từ permission chi tiết vừa tạo. Nó có thể đến từ một role rộng đã tồn tại hoặc một đường kế thừa khác.

Cần rà soát:

```text
Role trực tiếp
Role qua composite
Role qua group và quan hệ kế thừa liên quan
Quyền quản trị được cấp ở phạm vi realm đích
Quyền từ mô hình quản trị master hoặc đa realm khi áp dụng
Fine-grained admin permissions liên quan
Token, role scope mapping và ngữ cảnh được endpoint sử dụng
```

Một policy hẹp từ chối không tự trở thành “deny luôn thắng” trước mọi role quản trị rộng. Trong các đường kiểm tra quản trị, một role rộng có thể đã đủ để cho phép thao tác mà không bị giới hạn như người cấu hình kỳ vọng.

Do đó, nếu muốn chứng minh một danh tính chỉ được xem `billing-web`, trước tiên phải loại bỏ những đường cấp quyền không cần thiết có thể cho xem hoặc quản lý toàn bộ client.

Không chỉ xóa role trực tiếp. Một composite như `integration-team-admin` có thể chứa quyền rộng ở bên trong. Cần mở rộng role hiệu lực và kiểm tra membership group thực tế.

## 5. Không đọc toàn bộ quyền quản trị chỉ từ JWT

Token giúp nhận diện chủ thể và có thể chứa role quản trị. Ví dụ trích đoạn:

```json
{
  "iss": "https://sso.example.com/realms/training",
  "sub": "<operator-id>",
  "resource_access": {
    "realm-management": {
      "roles": ["query-clients"]
    }
  }
}
```

Trích đoạn này không phải danh sách đầy đủ mọi quyền quản trị hiệu lực. Một số quyết định chi tiết được đánh giá bởi cấu hình permission và policy phía server, không nhất thiết được liệt kê thành từng ACL trong token.

Ngược lại, chỉ thấy thiếu `realm-admin` trong token chưa chứng minh caller có quyền tối thiểu. Những role khác hoặc policy khác vẫn có thể cho phép thao tác rộng.

Khi chẩn đoán, cần xem đồng thời:

1. Danh tính thật của caller.
2. Role được cấp và role có hiệu lực trong token.
3. Permission/policy phía server.
4. Hành động và resource mà endpoint đang kiểm tra.
5. Kết quả thực tế trên dữ liệu.

Giải mã JWT chỉ phục vụ quan sát. Không đưa token thật lên công cụ công cộng, và không coi việc giải mã là xác minh chữ ký.

## 6. Thiết kế bộ quyền trước khi chạm cấu hình

Lập một bảng yêu cầu cụ thể cho ví dụ `integration-operator`:

| Request hoặc nhóm thao tác | Mong muốn |
| --- | --- |
| Đọc cấu hình client `billing-web` theo hợp đồng | Cho phép |
| Tìm client đã được giao nếu giao diện cần | Chỉ có thông tin trong phạm vi được phép theo yêu cầu |
| Đọc cấu hình client khác | Từ chối hoặc không tiết lộ dữ liệu theo chính sách |
| Sửa redirect URI hoặc mapper của `billing-web` | Từ chối |
| Xóa `billing-web` | Từ chối |
| Đọc hoặc luân chuyển thông tin xác thực client | Phải có quyết định riêng, không tự được chấp thuận vì là thao tác đọc |
| Quản lý role, user, IdP hoặc realm | Từ chối ngoài hợp đồng |

Bảng này là tiêu chuẩn để đánh giá cơ chế có đủ khả năng hay không. Nếu một scope cần thiết cũng mở thêm thao tác ngoài hợp đồng mà không có cách thu hẹp, phải đổi mô hình thay vì bỏ qua ca thất bại.

Có thể dùng một dịch vụ trung gian chỉ trả những field cho phép nếu khả năng quản trị chi tiết của nền tảng chưa đáp ứng nhu cầu trường dữ liệu. Dịch vụ đó vẫn cần bảo vệ danh tính có đặc quyền mà nó sử dụng.

## 7. Quy trình cấu hình một delegation giới hạn

### Bước 1: xác định actor

Chọn đúng người dùng, nhóm hoặc workload cần quản trị. Nếu dùng service account, kiểm tra cơ chế policy của phiên bản có nhận diện và áp dụng đúng cho chủ thể đó không.

Không kiểm thử bằng một tài khoản toàn quyền rồi suy rằng tài khoản giới hạn cũng có cùng đường đánh giá.

### Bước 2: rà soát quyền nền

Kiểm tra các role quản trị đã có. Loại quyền rộng không cần thiết trước khi đánh giá fine-grained permission.

Một số giao diện hoặc thao tác tìm kiếm có thể cần quyền truy vấn phù hợp. Không nhầm role query với quyền xem hoặc quản lý toàn bộ dữ liệu. Chỉ cấp sau khi hiểu ảnh hưởng và kiểm tra response thật.

### Bước 3: chọn resource và action được hỗ trợ

Chọn client cụ thể hoặc phạm vi tài nguyên đúng với yêu cầu. Kiểm tra ID nội bộ và đối tượng thực tế, không chỉ tên hiển thị giống nhau.

Nếu dùng một tập resource hoặc quy tắc áp dụng chung, xác nhận nó không vô tình bao gồm client khác hoặc tài nguyên tạo mới ngoài phạm vi.

### Bước 4: tạo policy và liên kết permission

Dùng loại policy phù hợp, với nguồn dữ liệu đáng tin cậy. Nếu có nhiều policy hoặc nhiều tầng tổng hợp, kiểm tra cách kết hợp kết quả được thế hệ tính năng đó hỗ trợ.

Không dựa vào một policy có tên `deny-other-clients` để suy rằng mọi quyền khác đều bị phủ quyết.

### Bước 5: lấy token mới và thử API

Dùng phiên hoặc token mới để kiểm tra cấu hình hiện tại. Sau đó thử riêng token cũ nếu mục tiêu là đo hiệu lực thu hồi.

Không kết thúc ở việc menu đã xuất hiện đúng. Cần kiểm tra API trực tiếp với cùng danh tính.

## 8. Thử endpoint theo ID và endpoint danh sách riêng

Ví dụ đọc một client bằng ID nội bộ:

```http
GET /admin/realms/training/clients/<billing-web-internal-id> HTTP/1.1
Host: sso.example.com
Authorization: Bearer <operator-access-token>
```

Sau đó thử một client khác:

```http
GET /admin/realms/training/clients/<other-client-internal-id> HTTP/1.1
Host: sso.example.com
Authorization: Bearer <same-operator-access-token>
```

Việc truy cập theo ID bị chặn chưa chứng minh API danh sách không lộ thông tin. Cần thử các truy vấn phù hợp:

```http
GET /admin/realms/training/clients?clientId=billing-web HTTP/1.1
Host: sso.example.com
Authorization: Bearer <operator-access-token>
```

Kiểm tra cả nội dung danh sách, số đếm, phân trang và những trường được trả về theo hợp đồng.

Tùy phiên bản và quyền truy vấn, giao diện có thể cần những khả năng mà mô hình “chỉ một resource” không đáp ứng đúng như mong muốn. Nếu việc mở điều hướng làm lộ dữ liệu ngoài yêu cầu, không coi đó là chi phí mặc nhiên phải chấp nhận; cần xem lại cách truy cập hoặc dùng một giao diện giới hạn hơn.

## 9. Các thao tác liên quan có thể cần kiểm tra khác nhau

Một tài nguyên không chỉ có một endpoint. Với client, có thể có thao tác cấu hình, role, scope, mapper, thông tin xác thực và những dữ liệu liên quan. Với user, có hồ sơ, credentials, membership, role mapping và các hành động nhạy cảm khác.

Vì vậy, kiểm tra một lệnh GET hoặc PUT duy nhất chưa chứng minh toàn bộ phạm vi đã đúng.

Ví dụ ma trận theo đối tượng:

| Nhóm tài nguyên | Những đường cần xem xét |
| --- | --- |
| User | Xem hồ sơ, sửa field, thông tin xác thực, role mapping, group, impersonation khi có |
| Group | Xem group, thành viên, quản lý membership, group cha/con và role được kế thừa |
| Role | Gán role, composite, những ảnh hưởng gián tiếp tới quyền |
| Client | Xem, cấu hình, role, mapper, client scope và credentials |
| Organization nếu được hỗ trợ | Metadata, thành viên, invitation và các tài nguyên liên kết |

Các tên action cụ thể và mức hỗ trợ phải lấy từ phiên bản thật, không suy rằng cùng một từ “manage” có cùng tác động ở mọi resource.

Đặc biệt, một thao tác trên user có thể ảnh hưởng tài khoản dùng chung nhiều organization. Quyền quản trị chi tiết không tự tạo cách ly tenant nếu điều kiện chỉ kiểm tra target có liên quan tới một group hoặc organization nhưng hành động lại tác động toàn bộ danh tính.

## 10. Kiểm tra cả dữ liệu nhạy cảm và nâng quyền gián tiếp

Một danh tính chỉ được xem cấu hình vẫn có thể gây rủi ro nếu xem được client secret, token đăng ký hoặc thông tin xác thực khác. Phải kiểm thử endpoint nhạy cảm và đánh giá kết quả theo hợp đồng cụ thể.

Một danh tính được quản lý membership group có thể gián tiếp thay quyền nếu group chứa role đặc quyền. Một role được phép gán có thể trở thành nguy hiểm sau khi nội dung composite đổi.

Những câu hỏi cần đặt ra:

- Caller có thể gán cho chính mình hoặc người khác một role rộng hơn không?
- Có thể sửa group hoặc attribute mà policy tin cậy không?
- Có thể tác động tài khoản quản trị hoặc service account đặc quyền không?
- Có thể thay cấu hình khiến token được phát hành thêm quyền không?
- Có thể đọc bí mật rồi dùng một danh tính khác để vượt giới hạn ban đầu không?

Không chỉ kiểm tra quyền trực tiếp của một request. Cần xem những khả năng tiếp theo mà kết quả của request mở ra.

## 11. Công cụ đánh giá policy và API thật bổ sung cho nhau

Nếu thế hệ tính năng cung cấp giao diện hoặc công cụ đánh giá permission, nó có ích để xem policy nào tham gia và vì sao một kết quả được tạo ra.

Nhưng kết quả đánh giá riêng chưa chứng minh:

- Token thật mang đúng danh tính và role như ngữ cảnh đã mô phỏng.
- Endpoint gọi đúng kiểm tra quyền mà người cấu hình kỳ vọng.
- Danh sách và truy cập theo ID có cùng ranh giới.
- API không bị cho phép qua một role rộng khác.
- Tác dụng phụ đã bị chặn trước khi thay đổi dữ liệu.

Một quy trình tốt đi từ policy evaluation tới request HTTP thật và đối chiếu trạng thái dữ liệu trước/sau.

Nếu policy riêng lẻ từ chối nhưng API vẫn cho phép, không kết luận ngay hệ thống bỏ qua cấu hình. Trước hết tìm đường cấp quyền khác, target resource thật, phiên/token đang dùng và chế độ tính năng hiện tại.

## 12. Thu hồi quyền và thời điểm có hiệu lực

Quyền quản trị có thể phụ thuộc role trong token, policy phía server, cache hoặc các dữ liệu khác. Vì vậy, hiệu lực sau thay đổi không nên được suy từ một nơi duy nhất.

Thực hiện hai nhóm kiểm tra riêng:

```text
Nhóm A: lấy token mới sau thay đổi
Mục tiêu: cấu hình hiện tại cấp quyền gì?

Nhóm B: dùng token đã tồn tại trước thay đổi
Mục tiêu: quyền cũ còn có hiệu lực bao lâu và qua đường nào?
```

Không mặc định mọi thay đổi policy chỉ có hiệu lực sau khi cấp token mới, cũng không mặc định mọi lần xóa role sẽ lập tức làm token cũ mất quyền tại mọi endpoint. Đo hành vi thực tế của phiên bản và cấu hình.

Với delegation nhạy cảm, cần xác định mức trễ thu hồi, thời hạn token, cache và phương án chặn khẩn cấp. Đăng xuất giao diện không tự chứng minh token đã bị thu hồi trên mọi đường sử dụng.

## 13. Vòng đời resource và thay đổi cấu hình

Một client bị xóa rồi tạo lại với cùng client ID có thể có ID nội bộ khác. Permission cần được rà soát theo đối tượng thật, tránh giả định tên giống nhau sẽ có đúng quyền cũ.

Những thay đổi cần kiểm thử lại gồm:

- Thêm hoặc sửa composite role.
- Đổi membership group của actor hoặc target.
- Thêm resource vào tập được bảo vệ.
- Đổi policy dùng chung.
- Thay client scope hoặc role scope mapping.
- Nâng cấp Keycloak hoặc chuyển thế hệ fine-grained admin permissions.

Một policy dùng chung có thể ảnh hưởng nhiều permission. Trước khi đổi, xác định các nơi tham chiếu và các ca bị tác động; không sửa một policy tổng quát để khắc phục nhanh một trường hợp rồi bỏ qua những đối tượng khác.

Không chỉnh những cấu trúc nội bộ do tính năng quản lý như một cách thay thế giao diện hoặc API được hỗ trợ, trừ khi có hướng dẫn đúng phiên bản và hiểu tác động. Cấu hình hợp lệ về mặt lưu trữ chưa bảo đảm được hỗ trợ khi nâng cấp.

## 14. Ma trận kiểm chứng quyền hiệu lực

| Ca thử | Kết quả mong muốn |
| --- | --- |
| Actor đọc resource được giao | Thành công và chỉ có dữ liệu trong hợp đồng |
| Actor đọc resource ngoài phạm vi bằng ID biết trước | Không truy cập trái phép |
| Actor truy vấn danh sách và phân trang | Không lộ dữ liệu ngoài chính sách |
| Actor thử sửa hoặc xóa resource chỉ được xem | Bị từ chối, không có thay đổi |
| Actor gọi endpoint thông tin xác thực | Kết quả đúng quyết định riêng về dữ liệu nhạy cảm |
| Actor thử role mapping hoặc membership tạo nâng quyền | Bị chặn ngoài hợp đồng |
| Actor có thêm một role rộng qua composite | Phát hiện quyền hiệu lực thay đổi, không mặc định policy hẹp còn giới hạn như cũ |
| Thu hồi role hoặc permission | Hiệu lực mới và token cũ được đo riêng |
| Service account dùng cùng delegation nếu được hỗ trợ | Đánh giá đúng danh tính dịch vụ và phạm vi |
| Cùng cấu hình sau nâng cấp hoặc chuyển thế hệ | Kết quả khớp hợp đồng đã được kiểm thử lại |
| Gọi trực tiếp API, bỏ qua menu | Giữ cùng ranh giới quyền |
| Resource bị tạo lại hoặc đổi liên kết | Permission gắn đúng đối tượng và không mở ngoài ý muốn |

Dùng dữ liệu kiểm thử riêng cho thao tác ghi. Kiểm tra cả response và trạng thái tài nguyên, không chấp nhận một mã lỗi nếu tác dụng phụ đã xảy ra.

## 15. Báo cáo quyền theo năng lực đã chứng minh

Một báo cáo ngắn có thể nêu:

```text
Actor: integration-operator
Target realm: training
Feature generation/configuration: đã xác định trong môi trường
Allowed: các thao tác xem được liệt kê trên billing-web
Denied: các thao tác ghi và resource ngoài phạm vi đã kiểm thử
Sensitive endpoints: kết quả và giới hạn được ghi riêng
Broad grant paths: đã rà soát role, composite và group
Revocation: thời điểm và hành vi token mới/cũ được ghi nhận
Remaining gaps: khả năng nền tảng chưa biểu diễn được, nếu có
```

Không ghi token, secret hoặc toàn bộ hồ sơ vào báo cáo. Audit nên đủ để nối actor, target, action, kết quả và mã liên kết request.

Fine-grained admin permissions giúp thu hẹp năng lực quản trị khi được dùng đúng với phiên bản và phạm vi hỗ trợ. Quyền hiệu lực phải được đánh giá từ toàn bộ đường cấp quyền và hành vi API thực tế; một permission hẹp hoặc một menu bị ẩn chưa đủ chứng minh danh tính đã bị giới hạn.