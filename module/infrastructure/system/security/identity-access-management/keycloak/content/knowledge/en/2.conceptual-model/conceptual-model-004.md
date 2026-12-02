# Realm role, client role và group

Một hệ thống có thể có hàng nghìn người dùng nhưng chỉ vài chục loại quyền nghiệp vụ. Nếu gán mọi quyền trực tiếp cho từng người, việc chuyển bộ phận, nghỉ việc hoặc thay đổi chính sách sẽ khó kiểm soát. Keycloak cung cấp role và group để tổ chức bài toán này, nhưng chúng giải quyết các câu hỏi khác nhau.

**Role biểu diễn một vai trò hoặc quyền có ý nghĩa đối với hệ thống; group tổ chức tập người dùng và các ánh xạ quyền áp dụng cho họ.** Realm role và client role khác nhau ở không gian định nghĩa. Ứng dụng và API cần biết chính xác role thuộc phạm vi nào trước khi sử dụng nó để quyết định truy cập.

## 1. So sánh ba khái niệm

| Khái niệm | Phạm vi | Ví dụ | Mục đích thường gặp |
| --- | --- | --- | --- |
| Realm role | Được định nghĩa ở cấp realm | `employee`, `partner` | Vai trò có ý nghĩa chung trong miền danh tính |
| Client role | Được định nghĩa trong một client của realm | `invoice-api:read`, `invoice-api:approve` | Vai trò thuộc hợp đồng quyền của một ứng dụng hoặc dịch vụ |
| Group | Tập người dùng trong realm, có thể tổ chức phân cấp | `/employees/finance` | Quản lý người dùng theo tổ chức và gán role theo nhóm |

Cách viết `invoice-api:approve` trong bài nhằm hiển thị cả client và tên role. Đây là ký hiệu giải thích, không có nghĩa tên role lưu trong Keycloak bắt buộc chứa dấu `:`.

Realm role không mặc định là quyền quản trị toàn server. Tên `admin` cũng không tự có sức mạnh đặc biệt đối với ứng dụng; ý nghĩa phụ thuộc role nào, nằm ở đâu và thành phần nào thực thi chính sách tương ứng.

Client role cũng không nhất thiết chỉ phục vụ một giao diện web. Một client có thể đại diện cho API; client giao diện đăng nhập cho người dùng có thể nhận access token chứa các role phù hợp của API theo cấu hình cấp token.

## 2. Không gian tên là một phần của ý nghĩa quyền

Giả sử có hai client:

```text
Client invoice-api:
    read
    approve

Client inventory-api:
    read
    adjust-stock
```

Hai role cùng tên `read` vẫn là hai quyền khác nhau. API hóa đơn cần kiểm tra role `read` trong phạm vi `invoice-api`; không tìm mọi chuỗi `read` trong token rồi coi là đủ quyền.

Tương tự, một realm role tên `read` và một client role tên `read` không phải cùng đối tượng. Contract tích hợp nên ghi đầy đủ:

```text
Issuer tin cậy: realm workforce
API nhận token: invoice-api
Claim quyền: resource_access.invoice-api.roles
Role yêu cầu để duyệt: approve
Điều kiện bổ sung: đúng đơn vị và đúng hạn mức
```

Contract này còn phải bao gồm xác minh token và audience. Có một claim tên đúng chưa chứng minh token hợp lệ hoặc được phát hành cho API hiện tại.

## 3. Group giúp quản lý tập người dùng

Thay vì gán quyền đọc hóa đơn cho từng nhân viên kế toán, có thể tạo group và gán role cho group:

```mermaid
flowchart LR
    L[Lan] --> G[Group employees/finance]
    M[Minh] --> G
    G --> E[Realm role employee]
    G --> R[Client invoice-api: read]
```

Người dùng trở thành thành viên group sẽ nhận các role mapping từ group. Một người có thể thuộc nhiều group; quyền hiệu lực cần được xem xét từ tất cả nguồn liên quan.

Group có thể có group con. Ví dụ:

```text
/employees
    /finance
        /approvers
    /sales
```

Với group realm phân cấp, group con và người dùng thuộc group con có thể thừa hưởng role mapping từ group cha. Keycloak mô tả quan hệ kế thừa này trong [phần Groups của Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/index.html#groups).

Vì vậy, gán một role mạnh ở group cha ảnh hưởng nhiều người hơn so với chỉ gán ở một group lá. Chuyển một group sang nhánh khác cũng có thể đổi tập quyền hiệu lực; đây là thay đổi phân quyền, không chỉ chỉnh hình thức cây tổ chức.

## 4. Gán trực tiếp và gán gián tiếp

Một người dùng có thể nhận cùng role từ nhiều đường:

| Nguồn | Ví dụ |
| --- | --- |
| Gán trực tiếp | Lan được gán `invoice-api:read` |
| Group đang tham gia | Lan thuộc `/employees/finance`, group có `invoice-api:read` |
| Kế thừa group cha | Group `/employees` có realm role `employee` |
| Composite role | Role `invoice-approver` bao gồm `invoice-api:read` và `invoice-api:approve` |
| Quy trình provisioning hoặc liên kết danh tính | Một quy trình gán role/group theo nguồn danh tính được quản lý |

Nếu bỏ role gán trực tiếp mà group vẫn cấp role đó, người dùng vẫn có quyền hiệu lực. Nếu rời một group nhưng còn thuộc group khác cấp cùng role, quyền cũng có thể còn.

Khi kiểm tra “đã thu hồi quyền chưa”, cần tìm tất cả đường cấp quyền. Chỉ nhìn danh sách gán trực tiếp là chưa đủ.

## 5. Composite role gom các role liên quan

Composite role là một role có chứa các role khác. Nó giúp biểu diễn một gói năng lực dùng lại, chẳng hạn:

```text
Realm role invoice-approver (composite)
    ├── Client role invoice-api:read
    └── Client role invoice-api:approve
```

Khi cấp composite role này cho người dùng hoặc group, các role được bao gồm trở thành một phần của tập quyền hiệu lực theo cấu hình. Composite có thể kết hợp role cấp realm và role của client trong cùng miền quản lý phù hợp.

Group và composite đều có thể làm quyền được cấp gián tiếp, nhưng cách dùng có ý nghĩa khác nhau:

| Nhu cầu | Công cụ phù hợp để cân nhắc |
| --- | --- |
| Quản lý những người thuộc phòng kế toán | Group |
| Định nghĩa gói năng lực “người duyệt hóa đơn” | Composite role |
| Biểu diễn quyền cụ thể tại API hóa đơn | Client role |
| Biểu diễn vai trò dùng chung toàn miền danh tính | Realm role |

Không nên lồng composite quá sâu đến mức không ai giải thích được quyền tới từ đâu. Thay một role con trong composite có thể thay quyền cho mọi người đang nhận composite đó, kể cả qua group.

## 6. Mô hình quyền hiệu lực: hợp nhiều đường cấp

Một mô hình tư duy đơn giản:

```text
Role được gán cho người dùng
    + role từ các group liên quan và kế thừa
    + role được mở rộng từ composite
    = tập role hiệu lực
```

Dấu `+` biểu diễn việc hợp tập quyền, không phải phép cộng số học. Không giả định rằng một group “hạn chế” sẽ tự phủ định role mà group khác đã cấp. Nếu cần chính sách từ chối, hạn mức hoặc điều kiện theo ngữ cảnh, phải thiết kế và thực thi trong cơ chế authorization phù hợp.

Ví dụ Lan thuộc group `finance-readers` và `finance-approvers`. Nếu group thứ nhất cấp `read`, group thứ hai cấp `approve`, Lan có thể nhận cả hai. Đổi tên group thứ nhất thành `read-only` không làm role `approve` biến mất.

Đây là lý do cần tách **membership của người dùng**, **định nghĩa gói role** và **chính sách quyền tại API** thành các phần có thể kiểm tra riêng.

## 7. Role hiệu lực và role xuất hiện trong token

Một người có role trong Keycloak chưa chắc mọi token được cấp cho họ đều chứa role đó. Kết quả còn phụ thuộc role scope mapping, client scope, protocol mapper và cấu hình của luồng cấp token.

Có thể hình dung hai bước:

```text
Tập role hiệu lực của người dùng
        ↓ giới hạn theo phạm vi cấp token
Role được phép đưa vào kết quả cho client hiện tại
        ↓ protocol mapper và loại token
Claim thực tế trong token hoặc assertion
```

Role scope mapping giới hạn role được đưa vào token; mapper quyết định cách thông tin được biểu diễn. Tham khảo [Role Scope Mappings](https://www.keycloak.org/docs/latest/server_admin/index.html#role-scope-mappings).

Ví dụ access token đã lược bỏ dữ liệu không liên quan:

```json
{
  "iss": "https://login.example.test/realms/workforce",
  "aud": ["invoice-api"],
  "realm_access": {
    "roles": ["employee", "invoice-approver"]
  },
  "resource_access": {
    "invoice-api": {
      "roles": ["read", "approve"]
    }
  }
}
```

Đây là payload minh họa cách biểu diễn thường gặp khi các mapper tương ứng được áp dụng. Nó không phải token để sử dụng và không bảo đảm mọi cấu hình Keycloak sẽ sinh đúng các claim này. Claim về group cũng không tự xuất hiện chỉ vì người dùng đã tham gia group; cần contract và mapping tương ứng nếu ứng dụng sử dụng group claim.

Không suy ra OAuth `scope` và role luôn là cùng một khái niệm. `scope` là một phần hợp đồng giao thức; role là mô hình quyền được cấu hình. Chúng có thể liên hệ qua cấu hình nhưng không hoán đổi tùy ý.

## 8. Từ role tới quyết định truy cập tài nguyên

API không nên chỉ kiểm tra `approve` rồi duyệt bất kỳ hóa đơn nào:

```text
canApprove(caller, invoice):
    yêu cầu token hợp lệ cho invoice-api
    yêu cầu caller có client role invoice-api:approve
    yêu cầu caller được phép thao tác trên đơn vị sở hữu invoice
    yêu cầu invoice đang chờ duyệt
    yêu cầu số tiền không vượt hạn mức của caller
```

Mã giả thể hiện chính sách, không thay thế thư viện xác minh token. Trong một triển khai cụ thể, hạn mức và phạm vi đơn vị có thể lấy từ dữ liệu nghiệp vụ hoặc một nguồn chính sách được quản lý.

Role thích hợp cho năng lực tương đối ổn định như đọc, duyệt hoặc quản trị một loại tài nguyên. Tạo một role mới cho mọi hóa đơn có thể làm bùng nổ số role và khó quản lý vòng đời. Khi quyền phụ thuộc hàng triệu tài nguyên, cần mô hình phù hợp hơn cho quan hệ sở hữu, thuộc tính hoặc chính sách theo tài nguyên.

Group cũng không tự tạo cách ly tenant. Người thuộc group của tenant A phải bị chặn khi truy cập tài nguyên tenant B tại server, dù đã có role đúng loại hành động.

## 9. Tình huống xuyên suốt: cấp và thu hồi quyền kế toán

Giả sử cấu hình:

```text
/employees
    role: employee

/employees/finance
    role: invoice-api:read

/employees/finance/approvers
    role: invoice-approver (composite)
        ├── invoice-api:read
        └── invoice-api:approve
```

Lan chỉ thuộc group `approvers` ở cuối cây. Tập quyền cần đánh giá gồm role được cấp ở group đó, các role thừa hưởng theo cây và role được mở rộng từ composite.

| Thay đổi | Kết quả cần kiểm tra |
| --- | --- |
| Lan rời group `approvers` và vào `finance` | Mất nguồn cấp `approve`, vẫn nhận `read` nếu không có nguồn cấp khác |
| Xóa role `approve` gán trực tiếp cho Lan | Chưa đủ thu hồi nếu composite hoặc group vẫn cấp |
| Bỏ `approve` khỏi composite | Ảnh hưởng mọi người đang nhận composite qua bất kỳ đường nào |
| Gán `approve` ở group `/employees` | Có thể mở rộng quyền tới nhiều nhánh ngoài dự kiến |
| Bỏ role khỏi cấu hình hiện tại | Token đã phát hành cần được xử lý theo vòng đời và cơ chế kiểm tra thực tế |

Khi người dùng đổi bộ phận, quy trình cần đồng bộ membership, gán trực tiếp còn sót và các nguồn tự động hóa. Nếu nguồn provisioning bên ngoài vẫn áp lại quyền cũ, một lần sửa thủ công trong Keycloak có thể không tồn tại lâu dài.

## 10. Default role và default group cần quyền tối thiểu

Các cấu hình mặc định có thể giúp onboarding nhất quán, nhưng đồng thời mở rộng phạm vi người nhận quyền. Trước khi đưa một role vào mặc định, cần trả lời:

- Những loại người dùng nào được quy trình tạo/import hiện tại áp dụng cấu hình đó?
- Role có cho phép truy cập dữ liệu nhạy cảm hoặc quản trị không?
- Group mặc định có kế thừa role từ group cha không?
- Composite được gán mặc định có thể thay đổi nội dung về sau không?
- Hệ thống có phát hiện được quyền mới được mở rộng tới người dùng cũ hoặc mới không?

Không dùng role nghiệp vụ mạnh như `invoice-api:approve` làm lựa chọn mặc định chỉ để tránh màn hình thiếu quyền trong lab. Cấu hình onboarding phải được thử với tài khoản mới và các đường tạo danh tính thực tế của môi trường.

## 11. Quy trình thực hành trong lab

1. Tạo một realm lab và một client đại diện API, chẳng hạn `invoice-api`.
2. Tạo client role `read` và `approve`; tạo realm role `employee`.
3. Tạo group `finance`, gán `employee` và `invoice-api:read` cho group.
4. Tạo composite role `invoice-approver` gồm `invoice-api:read` và `invoice-api:approve`.
5. Tạo group con `approvers`, gán composite rồi đưa một người dùng giả vào group con.
6. Quan sát quyền hiệu lực và giải thích từng đường cấp.
7. Cấu hình phạm vi token/mapper phù hợp với client đăng nhập rồi kiểm tra claim thực tế.
8. Với API lab, kiểm thử tài khoản thiếu role, sai tenant và token sai audience.
9. Thu hồi quyền theo từng nguồn; lấy kết quả cấp token mới và kiểm tra riêng tác động của token cũ theo chính sách đã thiết kế.

Không cần nhiều tài khoản để thấy vấn đề: một người có quyền từ hai nguồn đã đủ minh họa vì sao việc thu hồi cần truy nguyên đường cấp.

## 12. Những nguyên tắc thiết kế có thể kiểm chứng

- Ghi rõ realm và client chứa mỗi role quan trọng.
- Dùng group để quản lý tập người dùng; dùng role để mô tả năng lực có ý nghĩa trong hợp đồng quyền.
- Giữ composite đủ đơn giản để giải thích tác động của một thay đổi.
- Đánh giá quyền hiệu lực từ mọi nguồn, kể cả kế thừa và tự động hóa.
- Giới hạn thông tin quyền trong token theo nhu cầu của client và API.
- Thực thi quyền ở phía server, đồng thời kiểm tra tài nguyên và tenant.
- Khi thu hồi quyền, kiểm tra cả cấu hình hiện tại và vòng đời bằng chứng đã phát hành.

Một mô hình tốt giúp trả lời được ba câu hỏi cho mọi quyền: **ai nhận quyền, qua đường nào và thành phần nào dùng quyền đó để cho phép hành động cụ thể**. Nếu không truy ra được đường cấp, mô hình chưa đủ rõ để quản trị an toàn khi số người dùng và ứng dụng tăng lên.