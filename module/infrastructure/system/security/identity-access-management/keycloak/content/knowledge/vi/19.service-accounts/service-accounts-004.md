# Client scope và role scope ảnh hưởng token máy với máy

Một service account có role đúng nhưng token vẫn thiếu quyền là tình huống thường gặp khi tích hợp máy với máy. Chiều ngược lại cũng nguy hiểm: workload chỉ cần đọc dữ liệu nhưng token lại mang nhiều role hơn dự kiến vì phạm vi phát hành quá rộng.

Trong Keycloak, cần phân biệt role của service account, role scope mapping, client scope, protocol mapper và chuỗi `scope` trong OAuth. Các thành phần này phối hợp để quyết định token được phát hành có nội dung gì. Không thành phần nào tự thay thế việc API xác minh token và thực thi quyền.

Bài học tập trung vào luồng Client Credentials, áp dụng cho mọi nền tảng ứng dụng sử dụng Keycloak.

## 1. Năm khái niệm cần tách riêng

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| Role gán cho service account | Danh tính máy đang có những quyền role nào? | `billing-api:invoice-read` |
| Role scope mapping | Những role nào được phép tham gia phạm vi phát hành token của client? | Cho phép `invoice-read`, không mở toàn bộ role |
| Client scope | Nhóm cấu hình nào được áp dụng cho client và yêu cầu token? | Một nhóm mapper cùng role scope cho tích hợp hóa đơn |
| Protocol mapper | Dữ liệu nào được đưa vào claim nào? | Phát role vào `resource_access` hoặc thêm audience |
| OAuth `scope` | Bên gọi yêu cầu phạm vi nào theo hợp đồng của authorization server? | `scope=billing-export` |

Một client scope trong Keycloak có thể chứa mapper và role scope mapping. Nó không chỉ là một chuỗi được đưa vào claim `scope`.

Một role có tên `invoice-read` cũng không tự biến thành một OAuth scope cùng tên. Nếu API dùng scope để quyết định quyền, ý nghĩa đó phải được cấu hình và thống nhất rõ ràng.

### 1.1. Vì sao sự phân biệt này quan trọng?

Giả sử token endpoint trả access token thành công nhưng API báo thiếu `invoice-read`. Nguyên nhân có thể là:

- Role chưa được gán cho service account.
- Role bị loại khỏi phạm vi phát hành.
- Client scope chứa cấu hình cần thiết chưa được áp dụng.
- Mapper phát role không hoạt động trên access token.
- API đọc claim khác với claim được phát hành.
- Token có role nhưng audience không phù hợp.

Thêm một chuỗi vào tham số `scope` không tự giải quyết tất cả các nguyên nhân trên.

## 2. Danh tính trong luồng Client Credentials

Với Client Credentials, bên gọi xác thực client của nó với Keycloak. Token được phát hành cho danh tính service account liên quan, không sử dụng role của một người dùng đang ngồi trước trình duyệt.

```mermaid
flowchart LR
    C[Client của workload] -->|Client authentication| K[Keycloak]
    S[Service account và role được cấp] --> K
    P[Client scope, role scope và mapper] --> K
    K --> T[Access token]
    T --> A[API xác minh và thực thi quyền]
```

Do đó, khi kiểm tra role, phải mở đúng role mapping của service account. Gán role cho một người dùng quản trị có cùng tên hoặc cho tài khoản của người vận hành không cấp quyền cho job máy.

Client ID dùng để xin token và client đại diện cho API nhận token cũng cần được phân biệt. Ví dụ `report-job` là bên gọi, còn `billing-api` là tài nguyên đích.

## 3. Giao giữa quyền đã cấp và phạm vi phát hành

Khi Full Scope Allowed bị tắt và sử dụng cơ chế role mapping chuẩn, một mô hình khái niệm cho các role hiệu lực là:

```text
R_danh_tinh = các role hiệu lực mà service account có

R_pham_vi = các role được phép bởi role scope mapping của client
            và những client scope thực sự được áp dụng

R_hieu_luc = R_danh_tinh ∩ R_pham_vi
```

Composite role cần được tính theo các role hiệu lực mà nó bao gồm. Không chỉ so tên role được nhìn thấy ở một màn hình gán quyền trực tiếp.

Role scope là giới hạn phát hành, không phải thao tác cấp role mới cho service account. Nếu service account không có `invoice-write`, thêm role đó vào role scope không tự tạo quyền `invoice-write` cho danh tính máy.

### 3.1. Ví dụ đơn giản

Giả sử:

```text
Service account có:
  billing-api:invoice-read
  billing-api:invoice-export

Role scope cho phép:
  billing-api:invoice-read
  billing-api:invoice-write
```

Phần giao là:

```text
billing-api:invoice-read
```

`invoice-export` bị giới hạn bởi phạm vi phát hành. `invoice-write` không được cấp cho danh tính nên không thể xuất hiện nhờ role scope chuẩn.

Sau bước này, mapper vẫn quyết định các role hiệu lực được biểu diễn thế nào trong token. Có role hiệu lực không đồng nghĩa mọi loại token đều tự có cùng claim role.

### 3.2. Role scope mapping có tính cộng phạm vi

Các role scope được áp dụng thường góp thêm vào tập role được phép, không phải mỗi scope là một lớp phủ định độc lập.

Nếu role `invoice-export` đã được cho phép trực tiếp trên client, việc không yêu cầu một optional client scope cũng chứa role đó chưa chắc loại được nó. Nó vẫn có đường vào phạm vi từ cấu hình trực tiếp.

Vì vậy, muốn biết vì sao một role xuất hiện, phải tìm mọi nguồn cho phép nó: client, các client scope áp dụng và composite role liên quan.

## 4. Client scope mặc định và tùy chọn

Một client scope có thể được liên kết với client theo cách mặc định hoặc tùy chọn.

| Kiểu liên kết | Cách được áp dụng | Hệ quả |
|---|---|---|
| Default | Được đưa vào tập cấu hình áp dụng theo cơ chế của Keycloak mà không cần bên gọi yêu cầu tên scope đó mỗi lần | Không thể coi việc bỏ tên khỏi request là đã tắt scope mặc định |
| Optional | Bên gọi yêu cầu qua tham số `scope`, và scope phải hợp lệ, được liên kết cùng đáp ứng điều kiện áp dụng | Không phải tên scope bất kỳ đều có thể tự yêu cầu |

Một số client scope có role scope mapping được dùng để kiểm tra chủ thể có được sử dụng scope đó hay không. Cần đánh giá cả điều kiện này đối với service account, thay vì coi danh sách tên optional scope là tập luôn hoạt động với mọi danh tính.

### 4.1. Bên gọi không thể tự tạo client scope

Một request có:

```text
grant_type=client_credentials&scope=administration-all
```

không tự tạo một client scope mới hoặc cấp quyền quản trị. Scope phải được authorization server hiểu và cho phép theo cấu hình.

Cách trả lỗi hoặc phản ánh scope không có hiệu lực cần được kiểm tra trên phiên bản cùng cấu hình triển khai. Tiêu chí bảo mật là một chuỗi do bên gọi gửi không được tự mở rộng quyền ngoài chính sách.

### 4.2. Optional không phải một ranh giới bí mật

Nếu một optional scope được cấp cho client và service account đủ điều kiện sử dụng, workload có credential của client có thể yêu cầu nó. Không dựa vào giả định rằng mã chương trình thông thường sẽ không gửi tên scope nhạy cảm.

Khi đánh giá mức quyền tối đa của một danh tính máy, phải xét toàn bộ các scope nó có thể yêu cầu, không chỉ token mà job đang dùng ở thời điểm kiểm tra.

## 5. Full Scope Allowed tác động thế nào?

Full Scope Allowed làm thay đổi cách giới hạn role scope. Khi cho phép đầy đủ phạm vi role, token có thể đưa vào nhiều role mà service account đang có, tùy mapper và cấu hình liên quan, thay vì chỉ phần được giới hạn như trong ví dụ giao tập hợp.

Tùy chọn này không tự gán thêm role mà service account chưa có. Nhưng nó có thể làm một role được cấp cho mục đích khác cũng xuất hiện trong token hiện tại.

### 5.1. Ví dụ quyền bị phát hành rộng hơn dự kiến

Service account có:

```text
invoice-read
invoice-export
```

Người quản trị muốn token thông thường chỉ có `invoice-read`, còn `invoice-export` chỉ xuất hiện khi yêu cầu optional scope tương ứng.

Nếu Full Scope Allowed vẫn cho phép toàn bộ role và mapper phát role tương ứng đang hoạt động, `invoice-export` có thể xuất hiện mà không cần optional scope đó làm cổng giới hạn.

Muốn đạt mô hình thu hẹp theo yêu cầu, cần kiểm tra đồng thời:

- Full Scope Allowed.
- Role scope mapping trực tiếp trên client.
- Role scope của các scope mặc định và tùy chọn.
- Mapper đang phát role.
- Role hiệu lực của service account, bao gồm composite role.

Không chỉ nhìn một optional scope rồi kết luận role đã được bảo vệ bởi việc phải yêu cầu scope.

## 6. Mapper quyết định token biểu diễn dữ liệu ra sao

Sau khi xác định tập dữ liệu và role hiệu lực, protocol mapper quyết định claim được phát hành.

Ví dụ:

```text
Role hiệu lực billing-api:invoice-read
  → Mapper role
  → resource_access.billing-api.roles chứa invoice-read
```

Nếu mapper không được áp dụng cho access token, role có thể không xuất hiện ở vị trí API mong đợi. Nếu mapper dùng tên claim khác, API cần hợp đồng tương ứng.

Trong nhiều cấu hình, các mapper role được nhóm trong một client scope dùng chung. Nếu nhóm đó không được áp dụng, chỉ gán role hoặc role scope sẽ chưa đủ để tạo claim mong muốn.

### 6.1. Không coi role scope là bộ lọc cho mọi claim tùy ý

Cơ chế giao role áp dụng cho việc đánh giá role chuẩn. Một mapper tùy chỉnh, mapper hardcode hoặc thuộc tính khác được ứng dụng hiểu là quyền có thể tạo dữ liệu cấp quyền theo đường khác.

Ví dụ, nếu một mapper phát claim `can_approve=true` từ một thuộc tính không được kiểm soát, việc role scope chỉ cho phép `invoice-read` không tự loại claim đó.

Khi đánh giá quyền tối thiểu, kiểm tra mọi claim mà API sử dụng để cấp quyền, không chỉ các mảng role mặc định.

### 6.2. Claim `scope` không phải bản kê mọi mapper đã chạy

Một client scope có thể có cấu hình quyết định tên của nó có được đưa vào chuỗi `scope` trong token hay không. Vì vậy:

```text
Không thấy tên client scope trong claim scope
  ≠ Chắc chắn client scope không được áp dụng
```

Ngược lại, thấy tên scope chưa chứng minh mọi role hoặc mọi claim mong đợi đã được phát hành. Phải kiểm tra token thực tế và điều kiện của từng mapper.

## 7. Ví dụ cấu hình thu hẹp token theo nhu cầu

Giả sử `report-job` cần đọc hóa đơn thường xuyên và thỉnh thoảng cần xuất dữ liệu. Nó không được ghi hoặc xóa hóa đơn.

### 7.1. Quyền của service account

```text
Client bên gọi: report-job
Service account có:
  billing-api:invoice-read
  billing-api:invoice-export

Không có:
  billing-api:invoice-write
  billing-api:invoice-delete
```

Tắt Full Scope Allowed cho mô hình thu hẹp này. Không thêm role scope trực tiếp khác làm mở lại quyền ngoài ý định.

### 7.2. Các client scope tự định nghĩa

| Client scope minh họa | Liên kết | Role scope mapping | Cấu hình bổ sung |
|---|---|---|---|
| `m2m-base` | Default | Không dùng để mở thêm role nghiệp vụ | Mapper phát role theo mô hình đã chọn và audience `billing-api` |
| `billing-read` | Default | `billing-api:invoice-read` | Cho phép tên scope xuất hiện trong claim `scope` theo cấu hình |
| `billing-export` | Optional | `billing-api:invoice-export` | Cho phép tên scope xuất hiện trong claim `scope` theo cấu hình |
| `billing-write` | Optional, chỉ để minh họa kiểm thử âm | `billing-api:invoice-write` | Không cấp role này cho service account |

Các tên trong bảng không phải scope có sẵn bắt buộc của Keycloak. Đây là cấu hình ví dụ cần được tạo và kiểm thử theo khả năng phiên bản.

Trong cấu hình sản xuất, không cần liên kết `billing-write` nếu client không có nhu cầu đó. Dòng này chỉ giúp minh họa rằng scope được biết đến không tự cấp role còn thiếu.

### 7.3. Token khi không yêu cầu optional scope

Request body rút gọn:

```text
grant_type=client_credentials
```

Client authentication được thực hiện riêng bằng cơ chế đã cấu hình, qua HTTPS. Với hợp đồng ví dụ, tập claim mong đợi có dạng:

```json
{
  "aud": "billing-api",
  "scope": "billing-read",
  "resource_access": {
    "billing-api": {
      "roles": ["invoice-read"]
    }
  }
}
```

Đây là phần dữ liệu được trích ra để minh họa; token thực tế còn cần issuer, subject, thời hạn, chữ ký hoặc cơ chế xác minh phù hợp.

### 7.4. Token khi yêu cầu quyền xuất dữ liệu

Request body rút gọn:

```text
grant_type=client_credentials&scope=billing-export
```

Các claim mục tiêu:

```json
{
  "aud": "billing-api",
  "scope": "billing-read billing-export",
  "resource_access": {
    "billing-api": {
      "roles": ["invoice-read", "invoice-export"]
    }
  }
}
```

Thứ tự role hoặc tên scope không nên là điều kiện nghiệp vụ; xử lý chúng như các tập giá trị theo hợp đồng.

### 7.5. Yêu cầu scope ghi dữ liệu

Nếu bên gọi yêu cầu `billing-write`, điều đó không được làm xuất hiện role `invoice-write` vì service account không có role đó. Scope có thể không có hiệu lực hoặc request được xử lý theo chính sách lỗi của cấu hình thực tế; cần quan sát cả response lẫn token.

Tiêu chí cốt lõi là API không chấp nhận thao tác ghi khi bằng chứng quyền không đủ. Đừng chỉ kiểm tra token endpoint có trả lỗi hay không.

## 8. Audience và role scope có liên quan nhưng không đồng nhất

Audience xác định tài nguyên mà token dự kiến được sử dụng. Role scope giới hạn role có thể được phát hành. Một token có role đúng nhưng audience sai vẫn cần bị API từ chối.

Keycloak có thể thêm audience qua mapper cấu hình rõ ràng hoặc cơ chế phân giải audience dựa trên role, nếu mapper tương ứng được áp dụng. Không giả định gán một client role bất kỳ sẽ luôn tự tạo audience mong muốn.

Ví dụ cần phân biệt:

```text
resource_access.billing-api.roles có invoice-read
```

và:

```text
aud có billing-api
```

API cần kiểm tra theo hợp đồng cả hai phần khi chúng được sử dụng. `azp` hoặc client ID bên gọi không thay thế audience.

### 8.1. Thu hẹp audience cũng quan trọng

Một token mang nhiều audience có thể được chấp nhận ở nhiều API hơn dự định. Nếu một job chỉ gọi `billing-api`, cân nhắc chỉ phát audience cần thiết và tách danh tính khi các đường gọi có ranh giới quyền khác nhau.

Thêm audience không cấp role nghiệp vụ, nhưng mở rộng tập resource server có thể coi mình là bên nhận hợp lệ. Vì vậy, audience mapper cũng cần được rà soát cùng role mapper.

## 9. Composite role và quyền phát sinh gián tiếp

Service account có thể được gán một composite role như:

```text
report-operator
  ├─ billing-api:invoice-read
  └─ billing-api:invoice-export
```

Một thay đổi ở composite có thể làm tập role hiệu lực thay đổi mà người vận hành không sửa trực tiếp service account.

Tương tự, composite trong role scope có thể mở thêm phạm vi. Khi đánh giá token, cần mở rộng cả hai phía:

```text
Role hiệu lực của danh tính
Role hiệu lực được phạm vi cho phép
```

Không dùng một composite quản trị rộng cho job chỉ vì trong đó có role cần dùng. Một thay đổi hợp lệ cho nhóm quản trị có thể vô tình tác động đến danh tính máy.

Các composite cùng client scope dùng chung nên có chủ sở hữu và quy trình đánh giá ảnh hưởng trước khi sửa.

## 10. Client scope dùng chung làm tăng phạm vi ảnh hưởng của thay đổi

Một client scope có thể được gắn cho nhiều client. Sửa mapper, audience hoặc role scope trong cấu hình dùng chung có thể thay token của nhiều workload cùng lúc.

Ví dụ:

```text
m2m-common
  → report-job
  → inventory-sync
  → partner-export
```

Nếu thêm một thuộc tính nhạy cảm hoặc một audience vào `m2m-common`, cả ba client có thể chịu ảnh hưởng theo cách scope được áp dụng.

Một quy trình thay đổi nên trả lời:

1. Những client nào đang liên kết scope này?
2. Liên kết là default hay optional?
3. Service account nào đủ điều kiện sử dụng?
4. Những claim, role và audience nào thay đổi?
5. API nào có thể nhận hoặc diễn giải token khác đi?

Không đánh giá thay đổi chỉ bằng một token của client đang được sửa.

## 11. Quy trình chẩn đoán khi token thiếu role

Đi từ nguồn quyền đến nơi thực thi:

### Bước 1: Kiểm tra đúng principal

Xác nhận request thực sự dùng `client_credentials` và client authentication của đúng workload. Kiểm tra subject, issuer và client liên quan trong token bằng công cụ an toàn.

Không mở role mapping của một người dùng thông thường rồi coi đó là role của service account.

### Bước 2: Kiểm tra role hiệu lực

Xác nhận service account có role trực tiếp hoặc thông qua composite. Phân biệt realm role và client role, cùng client sở hữu role.

Hai client có thể đều có role tên `read`; đó không phải một role duy nhất trên toàn realm.

### Bước 3: Kiểm tra phạm vi phát hành

Xem Full Scope Allowed, role scope trực tiếp và các client scope default hoặc optional thực sự áp dụng. Tìm cả các đường cấp phạm vi gián tiếp qua composite.

### Bước 4: Kiểm tra mapper

Mapper phát role có nằm trong tập cấu hình áp dụng không? Nó có phát vào access token không? Tên claim và cấu trúc có đúng hợp đồng API không?

Nếu scope có điều kiện áp dụng theo role, xác nhận service account thỏa điều kiện đó.

### Bước 5: Xin token mới

Một token đã ký không tự cập nhật sau khi sửa role hoặc mapper. Dùng token mới để kiểm tra cấu hình mới; không chỉ giải mã lại token cũ.

### Bước 6: Kiểm tra tại API

Nếu token đã đúng mà vẫn bị từ chối, kiểm tra audience, issuer, thời hạn và cách API đọc role hoặc scope. Không cấp thêm quyền để che một lỗi đọc sai claim.

## 12. Quy trình chẩn đoán khi token có quá nhiều quyền

Khi một role ngoài ý định xuất hiện, kiểm tra theo thứ tự:

- Service account có role đó trực tiếp hay qua composite nào?
- Full Scope Allowed có mở toàn bộ phạm vi không?
- Role scope trực tiếp trên client có cho phép role đó không?
- Scope mặc định nào đang mở phạm vi?
- Optional scope nào đã được yêu cầu và có hiệu lực?
- Một composite trong role scope có chứa role đó không?
- Mapper nào đang phát claim mà API hiểu là quyền?

Không chỉ xóa tên role khỏi một scope nếu role vẫn có đường được cho phép từ nơi khác. Cần kiểm tra token mới sau thay đổi và chạy lại các trường hợp phải bị từ chối.

Với claim tùy chỉnh, kiểm tra cả nguồn dữ liệu và quyền sửa thuộc tính. Role scope không bảo vệ một claim cấp quyền được tạo qua một đường không dựa trên role chuẩn.

## 13. Ma trận kiểm thử cần có

| Trường hợp | Điều cần chứng minh |
|---|---|
| Không yêu cầu optional scope | Chỉ có quyền theo cấu hình mặc định và phạm vi đã chọn |
| Yêu cầu optional scope được cấp | Nhận thêm đúng quyền hoặc claim tương ứng |
| Yêu cầu scope chưa liên kết | Không mở quyền ngoài chính sách |
| Scope cho phép role nhưng service account thiếu role | Không tự sinh role còn thiếu |
| Service account có role nhưng role scope loại trừ | Role không được phát qua mapper role chuẩn của mô hình |
| Bật Full Scope Allowed trong môi trường thử | Hiểu rõ phần quyền được phát rộng thêm |
| Bỏ mapper role khỏi tập áp dụng | Hiểu rõ role hiệu lực và claim thực tế khác nhau thế nào |
| Tên scope không được đưa vào claim `scope` | Không kết luận sai rằng scope không áp dụng |
| Audience thiếu hoặc sai | API từ chối token |
| Thay composite hoặc scope dùng chung | Đánh giá được các client bị ảnh hưởng |
| Token cũ sau khi gỡ quyền | Hành vi phù hợp chính sách token và thu hồi đã xác định |
| Cùng role nhưng tenant khác | API vẫn kiểm tra phạm vi tài nguyên |

Phép thử cuối cùng phải gọi đúng endpoint API, bao gồm thao tác bị cấm. Chỉ nhìn XML hoặc JSON của token chưa chứng minh API thực thi chính sách đúng.

## 14. Quyền tối đa của credential cần được đánh giá riêng

Workload thường chỉ xin scope đọc không có nghĩa credential của nó chỉ có quyền đọc. Nếu credential có thể xin optional scope xuất dữ liệu, người giữ credential có thể khai thác quyền đó.

Khi cần ranh giới mạnh hơn giữa hai loại thao tác, cân nhắc client và service account riêng:

```text
report-reader
  → chỉ đọc

report-exporter
  → quyền xuất đã được phê duyệt riêng
```

Quyết định tách cần dựa vào chủ sở hữu, môi trường chạy, mức nhạy cảm và quy trình vận hành. Optional scope hữu ích để tạo token có phạm vi hẹp theo yêu cầu; nó không tự tạo một bước phê duyệt con người hay một bí mật thứ hai.

Cũng cần giới hạn token theo tenant hoặc tài nguyên tại API khi có yêu cầu. Role scope chủ yếu làm việc với role, không tự lọc hàng dữ liệu trong cơ sở dữ liệu ứng dụng.

## 15. Thay đổi scope và thu hồi quyền

Sửa role mapping, client scope hoặc mapper chủ yếu ảnh hưởng đến các token được phát hành theo cấu hình mới. Access token đã phát hành không tự bị sửa claim.

Nếu API xác minh token tự chứa cục bộ và token vẫn còn hạn, quyền cũ có thể tiếp tục được chấp nhận theo chính sách hiện có. Cần xác định thời hạn token cùng cơ chế thu hồi hoặc kiểm tra quyền hiện hành phù hợp cho thao tác nhạy cảm.

Khi một scope dùng chung vô tình phát hành quyền quá rộng, quy trình xử lý cần gồm:

1. Chặn cấu hình cấp quyền sai cho token mới.
2. Xác định các client và token có thể bị ảnh hưởng.
3. Đánh giá credential, workload cùng cửa sổ sử dụng token.
4. Thực hiện biện pháp giới hạn token cũ theo khả năng hệ thống.
5. Kiểm tra API và dữ liệu đã được truy cập.

Không coi xóa một optional scope khỏi client là đã làm mọi token cũ mất quyền tức thời.

## 16. Tình huống thực tế

Một job có service account được cấp `invoice-read` và `invoice-export`. Nhóm tích hợp tạo optional scope `billing-export`, nghĩ rằng token mặc định chỉ có quyền đọc. Tuy nhiên, API nhận token mặc định vẫn thấy cả hai role.

Điều tra cho thấy Full Scope Allowed đang mở toàn bộ role và mapper phát role vẫn hoạt động. Optional scope chưa trở thành giới hạn phát hành như nhóm kỳ vọng.

Họ tắt Full Scope Allowed cho mô hình này, rà soát role scope trực tiếp cùng các scope mặc định, giữ role đọc ở phạm vi mặc định và role xuất ở optional scope. Sau đó họ xin token mới với và không với `scope=billing-export`, xác minh tập role cùng audience và gọi thử API đọc, xuất, ghi.

Quyền ghi vẫn bị từ chối vì service account không có role ghi. Nhóm cũng ghi nhận rằng credential của job có khả năng xin quyền xuất; nếu cần tách người vận hành hoặc môi trường thực thi, họ sẽ dùng một client riêng thay vì chỉ dựa vào tên optional scope.

## 17. Tiêu chí hoàn thành

Một thiết kế token máy với máy rõ ràng cần có:

- Danh sách role hiệu lực của service account.
- Tập role scope từ client, các scope áp dụng và composite liên quan.
- Quyết định rõ về Full Scope Allowed.
- Phân biệt scope mặc định, tùy chọn và điều kiện được áp dụng.
- Hợp đồng mapper cho role, audience và claim cấp quyền khác.
- Bằng chứng token mới có đúng tập quyền trong từng request scope.
- API kiểm tra issuer, audience, thời hạn, quyền và tài nguyên.
- Đánh giá mức quyền tối đa của credential cùng ảnh hưởng đến client dùng chung.
- Chính sách đối với token đã phát hành khi quyền thay đổi.

Client scope và role scope giúp Keycloak kiểm soát cách quyền của danh tính máy được biểu diễn trong token. Khi hiểu rõ các lớp này, người thiết kế có thể phát hành token đủ cho công việc, kiểm tra được nguyên nhân thiếu quyền và tránh mở rộng quyền ngoài ý định.