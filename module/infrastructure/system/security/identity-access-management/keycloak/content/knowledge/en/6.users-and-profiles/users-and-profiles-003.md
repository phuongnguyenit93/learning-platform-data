# User profile với thuộc tính được quản lý và không được quản lý

## 1. User profile là hợp đồng dữ liệu của hồ sơ người dùng

Một tài khoản Keycloak có thể chứa username, email, họ tên và nhiều thuộc tính bổ sung như phòng ban, mã nhân sự hoặc ngôn ngữ ưa thích. Nếu các thuộc tính được thêm tùy ý mà không có quy tắc, hệ thống dễ xuất hiện dữ liệu sai định dạng, trường trùng ý nghĩa hoặc thông tin nhạy cảm do người dùng tự sửa.

User Profile cung cấp một lớp khai báo để mô tả thuộc tính: tên, cách hiển thị, ai được xem/sửa, khi nào bắt buộc và cách kiểm tra giá trị. Trong mô hình này cần phân biệt:

- **Managed attribute:** thuộc tính đã được khai báo trong cấu hình User Profile.
- **Unmanaged attribute:** thuộc tính chưa được khai báo trong cấu hình đó.

Từ “managed” nói đến việc thuộc tính nằm trong hợp đồng profile. Nó không có nghĩa giá trị chắc chắn do quản trị viên nhập, cũng không có nghĩa dữ liệu không thể đến từ LDAP hoặc một nhà cung cấp danh tính.

Bài học áp dụng cho quản trị danh tính nói chung, không phụ thuộc ngôn ngữ của ứng dụng đọc hồ sơ hoặc token.

## 2. Ba câu hỏi khác nhau về một thuộc tính

Khi gặp một trường như `department`, cần tách ba câu hỏi:

| Câu hỏi | Ví dụ |
|---|---|
| Thuộc tính có được khai báo trong profile không? | `department` là managed hay unmanaged |
| Nguồn nào có thẩm quyền cung cấp giá trị? | Người dùng, quản trị viên, HR, LDAP hoặc IdP |
| Ai có thể nhận giá trị ở đầu ra? | Account Console, Admin API, token hoặc ứng dụng cụ thể |

Một thuộc tính có thể là managed, chỉ cho quản trị viên sửa, nhưng giá trị thực tế được đồng bộ từ hệ thống nhân sự. Một thuộc tính unmanaged có thể đã tồn tại từ trước và vẫn cần được kiểm kê. Việc thuộc tính hiển thị trong hồ sơ không có nghĩa nó tự động xuất hiện trong token.

Thiết kế tốt ghi rõ cả ba khía cạnh, thay vì chỉ thêm một trường vào giao diện.

## 3. Thuộc tính managed được mô tả bằng những gì?

Các nhóm cấu hình thường gồm:

| Nhóm | Ý nghĩa |
|---|---|
| `name` | Tên kỹ thuật dùng để tham chiếu thuộc tính |
| `displayName` | Nhãn hiển thị, có thể phối hợp cơ chế bản địa hóa |
| Kiểu đơn/đa giá trị | Một giá trị hay nhiều giá trị theo schema được hỗ trợ |
| `permissions` | Chủ thể nào được xem và chỉnh sửa qua cơ chế profile |
| `required` | Điều kiện yêu cầu thuộc tính phải có |
| `validations` | Quy tắc kiểm tra định dạng, độ dài hoặc tập giá trị |
| Annotations | Gợi ý trình bày trong giao diện hỗ trợ metadata đó |
| Group | Nhóm các trường trên biểu mẫu nếu cấu hình sử dụng |

Tên trường, cấu trúc JSON và khả năng giao diện cần được đối chiếu với phiên bản Keycloak đang dùng. Không coi một bản JSON lấy từ phiên bản khác là hợp đồng tương thích mặc định.

### Các trường chuẩn có vị trí riêng

Username, email, first name và last name thường là các trường chuẩn của hồ sơ. Khi thao tác với User Representation, một số trường này nằm ở cấp cao nhất, không phải tất cả đều được đặt vào map `attributes` như thuộc tính tự định nghĩa.

Ví dụ khái niệm:

```json
{
  "username": "learner01",
  "firstName": "An",
  "lastName": "Nguyen",
  "email": "learner01@example.test",
  "attributes": {
    "department": ["training"],
    "preferredLanguage": ["vi"]
  }
}
```

Đây là dữ liệu minh họa của một người dùng giả, không phải toàn bộ cấu hình User Profile. Với custom attributes, nhiều API biểu diễn giá trị dưới dạng mảng chuỗi ngay cả khi profile giới hạn thuộc tính đó là đơn giá trị. Không suy ra rằng một chuỗi chứa JSON sẽ tự trở thành một đối tượng có schema và phân quyền riêng.

## 4. Quyền xem và sửa phải được thiết kế độc lập

Ví dụ ba thuộc tính:

| Thuộc tính | Người dùng xem | Người dùng sửa | Quản trị viên xem/sửa |
|---|---|---|---|
| `preferredLanguage` | Có | Có | Có |
| `department` | Có | Không | Có theo quyền quản trị |
| `employeeNumber` | Có nếu phù hợp nghiệp vụ | Không | Có theo quy trình cấp mã |

Với các phiên bản hỗ trợ cấu trúc tương ứng, phần permissions có thể biểu diễn như sau:

```json
{
  "name": "department",
  "displayName": "Phong ban",
  "permissions": {
    "view": ["admin", "user"],
    "edit": ["admin"]
  },
  "multivalued": false,
  "validations": {
    "length": {
      "max": 64
    }
  }
}
```

Đoạn trên là một **phần tử thuộc tính** để xem xét trong cấu hình hiện có, không phải chỉ dẫn thay toàn bộ User Profile bằng một object rồi làm mất các trường chuẩn.

Các nhãn `user` và `admin` ở đây mô tả ngữ cảnh/chủ thể mà cơ chế User Profile nhận biết. Chúng không có nghĩa bất kỳ tài khoản nào nhìn thấy chữ “admin” trên một token đều có quyền sửa người dùng. Quyền gọi Admin API và quyền quản trị realm vẫn được kiểm tra theo mô hình quản trị tương ứng.

### Ẩn trên giao diện chưa đủ

Nếu một trường không được người dùng sửa, cần kiểm chứng hành vi tại các đường cập nhật được hỗ trợ, không chỉ xem ô input có bị ẩn hay khóa không.

Account Console, biểu mẫu đăng ký, required action, Admin API, nguồn liên kết và các cơ chế tích hợp có thể có ngữ cảnh khác nhau. Cần xác định đường nào dùng kiểm tra User Profile và đường nào có thẩm quyền cập nhật dữ liệu theo cơ chế riêng.

Không đưa quyết định bảo mật vào annotation giao diện. Một lựa chọn như kiểu input, thứ tự trường hoặc nhãn chỉ hỗ trợ trình bày; permissions và validation phía máy chủ mới là các điều kiện cần kiểm chứng.

## 5. Thuộc tính bắt buộc và kiểm tra giá trị

### 5.1. Required có thể phụ thuộc ngữ cảnh

Một thuộc tính có thể bắt buộc với người dùng nhưng không bắt buộc trong mọi thao tác quản trị, hoặc được yêu cầu khi một scope/điều kiện được cấu hình thỏa mãn. Khả năng cụ thể tùy phiên bản và schema User Profile.

Ví dụ phần tử thuộc tính cho ngôn ngữ ưa thích:

```json
{
  "name": "preferredLanguage",
  "displayName": "Ngon ngu uu tien",
  "permissions": {
    "view": ["admin", "user"],
    "edit": ["admin", "user"]
  },
  "required": {
    "roles": ["user"]
  },
  "multivalued": false,
  "validations": {
    "options": {
      "options": ["vi", "en"]
    }
  }
}
```

Không suy ra từ một field `required` rằng mọi tài khoản cũ sẽ tự bị chặn ở lần đăng nhập kế tiếp trong mọi cấu hình. Cần xem các flow, required action và cơ chế kiểm tra profile thực sự được bật cho phiên bản/môi trường đó.

Nếu mục tiêu là buộc người dùng hiện hữu hoàn thiện hồ sơ, phải thiết kế và thử đúng hành trình đó. Nếu một trường bắt buộc chỉ cho admin sửa nhưng admin chưa cấp giá trị, người dùng có thể mắc kẹt ở bước hoàn thiện không thể tự giải quyết.

### 5.2. Validator kiểm tra dữ liệu, không chứng minh thẩm quyền

Một mã nhân sự có thể được kiểm tra hình thức:

```json
{
  "name": "employeeNumber",
  "displayName": "Ma nhan su",
  "permissions": {
    "view": ["admin", "user"],
    "edit": ["admin"]
  },
  "multivalued": false,
  "validations": {
    "length": {
      "min": 1,
      "max": 32
    },
    "pattern": {
      "pattern": "^EMP-[0-9]{6}$"
    }
  }
}
```

Regex chỉ nói giá trị có dạng `EMP-` cùng sáu chữ số. Nó không chứng minh mã đó thuộc người đang đăng nhập và không tự bảo đảm duy nhất trên toàn realm.

Nếu nghiệp vụ yêu cầu uniqueness hoặc đối chiếu với hệ thống nhân sự, cần cơ chế quản lý có thẩm quyền và xử lý cạnh tranh phù hợp. Không mặc định custom attribute nhận được ràng buộc duy nhất chỉ vì đã khai báo managed.

Các quy tắc khác như độ dài, tập giá trị và số lượng giá trị cũng cần được kiểm tra trên đầu vào thật. Tránh những regex phức tạp không cần thiết và cân nhắc dữ liệu Unicode, khoảng trắng hoặc cách chuẩn hóa mà nghiệp vụ chấp nhận.

## 6. Unmanaged attributes là gì và vì sao chúng xuất hiện?

Một thuộc tính trở thành unmanaged khi tên của nó chưa nằm trong cấu hình User Profile hiện hành. Những nguồn thường gặp gồm:

- Thuộc tính đã được tạo trước khi áp dụng schema profile rõ ràng.
- Một công cụ quản trị hoặc tích hợp cũ thêm trường tùy ý.
- Dữ liệu được import từ hệ thống khác.
- Một mapper/provider sử dụng tên chưa được đưa vào hợp đồng profile.
- Nhóm ứng dụng dùng các tên khác nhau cho cùng một ý nghĩa.

Ví dụ có đồng thời:

```text
department
Department
department_name
orgDepartment
```

Chúng có thể là những tên kỹ thuật khác nhau dù người đọc nghĩ cùng nói về phòng ban. Nếu không quản lý, client này đọc trường này còn client khác đọc trường kia, dẫn đến dữ liệu và quyền không nhất quán.

Unmanaged không tự đồng nghĩa “không có giá trị” hoặc “được phép để người dùng sửa”. Đây là trạng thái cần được xử lý theo chính sách, không phải một cấp độ tin cậy.

## 7. Các chính sách cho unmanaged attributes

Các phiên bản có hỗ trợ cơ chế tương ứng thường cung cấp các lựa chọn khái niệm sau:

| Chính sách | Cách hiểu |
|---|---|
| `DISABLED` | Không cho unmanaged attributes tham gia như các thuộc tính được phép qua cơ chế profile |
| `ENABLED` | Cho phép truy cập unmanaged attributes trong các ngữ cảnh mà chính sách hỗ trợ |
| `ADMIN_VIEW` | Chỉ phía quản trị được xem unmanaged attributes, không mở chỉnh sửa qua chính sách này |
| `ADMIN_EDIT` | Phía quản trị có thể xem và sửa unmanaged attributes |

Cần đọc đúng semantics của phiên bản đang dùng, đặc biệt về việc chấp nhận/lưu đầu vào và dữ liệu đã tồn tại. Không giả định giá trị mặc định giống nhau ở mọi bản phát hành.

Ví dụ một field cấu hình:

```json
{
  "unmanagedAttributePolicy": "ADMIN_VIEW"
}
```

Đây là phần minh họa của cấu hình, không phải payload đầy đủ để thay toàn bộ User Profile.

### Chọn chính sách theo giai đoạn

Trong quá trình chuyển từ hồ sơ tự do sang schema, một giai đoạn chỉ cho quản trị xem có thể giúp kiểm kê dữ liệu cũ mà chưa tiếp tục cho thêm tùy ý. Khi đã có hợp đồng đầy đủ, chính sách chặt hơn có thể phù hợp.

Nếu một nhóm vẫn cần admin sửa dữ liệu cũ chưa khai báo, phải ghi rõ đó là giai đoạn chuyển tiếp và ai chịu trách nhiệm đưa những trường cần giữ vào schema. Không để một ngoại lệ tạm thời trở thành kho thuộc tính không có chủ sở hữu.

Mở rộng chính sách cho người dùng có thể làm xuất hiện những đầu vào mà ứng dụng chưa dự kiến. Cần đánh giá các mapper, quy tắc phân quyền và chỗ sử dụng custom attributes trước khi cho phép.

### Thay chính sách không phải một lệnh dọn dữ liệu

Tắt truy cập unmanaged attributes không nên được xem như bằng chứng đã xóa mọi bản sao dữ liệu khỏi database, backup, token hoặc hệ thống nhận. Hành vi lưu/cập nhật cụ thể phải được kiểm chứng theo phiên bản và đường thao tác.

Nếu cần xóa dữ liệu không còn được phép giữ, hãy thiết kế một quy trình dọn và kiểm chứng riêng. Nếu chỉ cần không cho người dùng sửa, đừng dùng việc “không thấy trên UI” để kết luận dữ liệu đã biến mất.

## 8. Profile không thay cho quyền sở hữu nguồn dữ liệu

Giả sử `department` lấy từ LDAP. Khai báo nó là managed giúp mô tả view/edit/validation trong profile, nhưng nguồn liên kết còn có chế độ đọc/ghi và mapping riêng.

Cần có một bảng thẩm quyền:

| Thuộc tính | Nguồn chính | Ai sửa qua profile? | Khi đồng bộ xung đột |
|---|---|---|---|
| `preferredLanguage` | Người dùng | User và admin theo quyền | Theo quy ước đã chọn |
| `department` | HR/directory | Thường không cho user tự sửa | Nguồn có thẩm quyền quyết định |
| `employeeNumber` | HR | Admin được ủy quyền hoặc tích hợp | Không ghi đè bằng dữ liệu tự khai |
| Thuộc tính lấy từ IdP | IdP theo hợp đồng tin cậy | Tùy nghiệp vụ | Cần xác định mapper và thời điểm cập nhật |

Nếu cho người dùng sửa một giá trị nhưng lần đăng nhập sau mapper lại ghi đè, trải nghiệm sẽ khó hiểu. Nếu tin dữ liệu tự khai rồi đồng bộ ngược về nguồn chính, rủi ro có thể lớn hơn một lỗi hiển thị.

“Managed attribute” và “federated user” không loại trừ nhau. Một khái niệm nói về schema, khái niệm kia nói về nguồn/lưu trữ danh tính. Cả hai cần được thiết kế cùng nhau.

## 9. Đưa thuộc tính vào token là một quyết định riêng

Khai báo một trường trong User Profile không tự có nghĩa nó xuất hiện ở ID token, access token hoặc UserInfo. Các client scope và protocol mapper quyết định cách đưa dữ liệu ra những đầu ra tương ứng.

Ngược lại, không giả định đặt quyền view chỉ cho admin sẽ tự chặn mọi protocol mapper hoặc tích hợp đọc dữ liệu đó. Phải kiểm tra các đường phát hành và đọc dữ liệu thực tế.

Một hợp đồng claim cần nêu:

```text
Thuộc tính nguồn
Ai có quyền thay giá trị
Claim đầu ra và kiểu dữ liệu
Client/scope được phép nhận
Loại token hoặc endpoint nhận dữ liệu
Mức độ nhạy cảm
Độ mới cần thiết
Ứng dụng sẽ dùng để hiển thị hay quyết định quyền
```

Ví dụ, `preferredLanguage` có thể chỉ phục vụ giao diện. `employeeNumber` có thể là dữ liệu nội bộ không cần đưa vào token của mọi ứng dụng. Một thuộc tính `tenantId` hoặc `accessLevel` có thể ảnh hưởng phân quyền nên không được để user tự đổi chỉ vì giao diện muốn có trường đó.

Không coi thuộc tính chuỗi là bằng chứng thành viên tổ chức nếu chưa có nguồn cấp và quy tắc đối chiếu tài nguyên. API vẫn phải xác minh token và kiểm tra quyền trong đúng tenant.

### Dữ liệu trong token có thể cũ

Thay một thuộc tính trong hồ sơ không viết lại JWT đã phát hành. Ứng dụng có thể tiếp tục thấy giá trị cũ cho đến khi nhận token mới hoặc tra nguồn dữ liệu phù hợp.

Nếu một thuộc tính ảnh hưởng quyền nhạy cảm và cần cập nhật nhanh, phải đánh giá thời hạn token và cách hệ thống nhận kiểm tra trạng thái. Không giải quyết bằng cách đưa ngày càng nhiều dữ liệu vào token rồi coi token là cơ sở dữ liệu hồ sơ tức thời.

## 10. Chuyển thuộc tính cũ sang managed

Một kế hoạch chuyển đổi nên bắt đầu từ kiểm kê, không phải lập tức bật required cho mọi trường.

### Bước 1: tìm các tên và đường sử dụng

Xác định thuộc tính nào tồn tại, có bao nhiêu dạng tên, nguồn nào ghi và client nào đang đọc. Không xuất toàn bộ dữ liệu người dùng vào một file chia sẻ để làm danh sách.

### Bước 2: xác định hợp đồng chuẩn

Với mỗi thuộc tính cần giữ, chốt:

```text
Tên kỹ thuật ổn định
Ý nghĩa và nguồn có thẩm quyền
Đơn hay đa giá trị
Quyền view/edit
Validator
Điều kiện required
Đầu ra claim nếu có
Chủ sở hữu vận hành
```

### Bước 3: đánh giá dữ liệu hiện hữu

Dữ liệu cũ có thể vi phạm validator mới: mã quá dài, nhiều giá trị trong trường đơn, giá trị ngoài danh sách hoặc trường rỗng. Nếu bật schema nghiêm ngặt ngay, người dùng hoặc admin có thể không lưu được hồ sơ.

Cần phân biệt dữ liệu cần làm sạch tự động, dữ liệu cần nguồn chính sửa và dữ liệu cần người dùng xác nhận. Không tự đoán giá trị của trường có ý nghĩa quyền hoặc nhận dạng.

### Bước 4: áp dụng theo giai đoạn

Có thể khai báo thuộc tính và giới hạn edit trước, kiểm tra đường đọc/ghi, làm sạch dữ liệu rồi mới bật required trong các ngữ cảnh cần thiết. Nếu muốn yêu cầu hoàn thiện ở lần đăng nhập, cấu hình đúng cơ chế flow/required action của phiên bản đang dùng.

### Bước 5: xử lý unmanaged còn lại

Chọn chính sách phù hợp và lập kế hoạch cho các trường không còn dùng. Đổi tên có thể cần chuyển dữ liệu và cập nhật mapper; tạo một tên mới không tự chuyển giá trị từ tên cũ.

### Bước 6: kiểm chứng ứng dụng nhận

Đối chiếu Account Console, Admin API, đăng ký, hoàn thiện profile, đồng bộ và các token/endpoint được phép phát hành. Không chỉ kiểm tra một biểu mẫu.

## 11. Bài thực hành trên realm riêng

### 11.1. Chuẩn bị

Dùng realm lab như `profile-lab` và một user thử nghiệm `learner01`. Có một hồ sơ trình duyệt cho admin và một hồ sơ cho user để tránh nhầm phiên.

Ghi lại cấu hình User Profile hiện tại theo cách không làm lộ dữ liệu người dùng. Khi dùng trình chỉnh JSON, giữ nguyên các thuộc tính chuẩn và chỉ thêm/chỉnh phần cần học. Không dán các đoạn ví dụ rút gọn để thay toàn bộ cấu hình.

### 11.2. Tạo ba managed attributes

Tạo hoặc cập nhật:

| Thuộc tính | Cấu hình lab |
|---|---|
| `preferredLanguage` | User/admin xem và sửa, một giá trị, thuộc `vi` hoặc `en` |
| `department` | User xem, admin sửa, giới hạn độ dài |
| `employeeNumber` | User không tự sửa, kiểm tra dạng `EMP-` cùng sáu chữ số |

Chưa bật required cho mọi trường ngay. Đầu tiên kiểm tra khả năng nhập và quyền; sau đó bật required có chủ đích cho một trường và quan sát đúng flow.

### 11.3. Kiểm tra theo vai trò và đầu vào

Trong ngữ cảnh user:

1. Đổi `preferredLanguage` sang một giá trị hợp lệ.
2. Thử giá trị ngoài tập cho phép bằng đường cập nhật được hỗ trợ của lab.
3. Xác nhận `department` không được user tự sửa.
4. Xác nhận trường ẩn hoặc khóa trên UI không phải bằng chứng duy nhất cho quyền máy chủ.

Trong ngữ cảnh quản trị:

1. Đặt `department` cho user.
2. Thử `employeeNumber` sai định dạng, quan sát lỗi validation.
3. Đặt một giá trị hợp lệ rồi xem lại hồ sơ user.
4. Kiểm tra role quản trị cần thiết, không dùng quyền toàn nền tảng cho mọi phép thử nếu không cần.

Không ghi mật khẩu, token hoặc thông tin người dùng thật vào kết quả lab.

### 11.4. Quan sát một unmanaged attribute

Trong một lab có dữ liệu thử phù hợp, có thể dùng thuộc tính `legacyCode` chưa khai báo để so sánh các chính sách unmanaged. Cách tạo/quan sát phải theo API hoặc công cụ được phiên bản đó hỗ trợ; không chỉnh trực tiếp database để né cơ chế profile.

Đổi từng chính sách một, kiểm tra user/admin được xem hoặc sửa gì, rồi ghi kết quả. Không kỳ vọng một giá trị bị từ chối qua profile sẽ vẫn được lưu chỉ vì công cụ đã gửi HTTP request.

Sau đó khai báo `legacyCode` thành managed với quyền cụ thể và quan sát nó được xử lý theo metadata riêng. Kiểm tra cả giá trị hiện hữu, không chỉ trường mới tạo.

## 12. Ma trận kiểm chứng

| Trường hợp | Câu hỏi cần trả lời |
|---|---|
| User xem managed attribute | Có phù hợp quyền view không? |
| User sửa trường admin-only | Máy chủ có từ chối/bảo toàn đúng dữ liệu theo cơ chế hỗ trợ không? |
| Admin sửa managed attribute | Quyền quản trị và validator đều được áp dụng đúng không? |
| Giá trị sai định dạng | Có bị từ chối với thông báo phù hợp không? |
| Thiếu trường required | Ngữ cảnh nào yêu cầu và user có khả năng hoàn thiện không? |
| Unmanaged attribute | Chính sách hiện tại cho phép ngữ cảnh nào xem/sửa? |
| Đồng bộ/IdP | Nguồn có thẩm quyền có ghi đè hoặc xung đột không? |
| Token/UserInfo | Chỉ các client/scope dự kiến nhận dữ liệu không? |
| Dữ liệu cũ | Có còn lưu/cần dọn ở những nơi nào? |
| Nâng phiên bản | Schema, mặc định và hành vi có thay đổi không? |

Khi kiểm tra quyền sửa, nên đối chiếu dữ liệu sau thao tác và mã lỗi/response theo API thực tế. Không chỉ dựa vào việc nút Save đã được bấm hoặc một request đã rời trình duyệt.

## 13. Những lỗi thiết kế thường gặp

**Khai báo managed rồi coi dữ liệu là đáng tin.** Schema và regex không chứng minh người dùng có thẩm quyền tự khai một mã nhân sự, tenant hoặc quyền truy cập.

**Cho user sửa trường dùng để phân quyền.** Một trường như `accessLevel` có thể trở thành đường nâng quyền nếu mapper/API tin nó mà không có nguồn quản lý phù hợp.

**Dùng annotation để bảo vệ trường.** Giao diện không thay cho kiểm tra quyền ở đường cập nhật.

**Bật required trước khi xử lý dữ liệu và quyền edit.** Người dùng có thể bị yêu cầu bổ sung một trường mà chính họ không được sửa.

**Mở unmanaged để tránh mọi lỗi tích hợp.** Cách này có thể tiếp tục tăng dữ liệu không có hợp đồng và mở đầu vào ngoài dự kiến.

**Tắt unmanaged rồi coi là đã xóa dữ liệu.** Cần kiểm kê lưu trữ, backup, mappers và hệ thống nhận riêng.

**Đưa mọi thuộc tính vào mọi token.** Điều đó tăng phạm vi lộ dữ liệu, kích thước token và sự phụ thuộc giữa các hệ thống.

**Cho rằng đổi profile tự cập nhật mọi token cũ.** Token đã phát hành có vòng đời riêng và có thể chứa dữ liệu cũ.

## 14. Hợp đồng profile có thể vận hành lâu dài

Mỗi managed attribute nên có chủ sở hữu, ý nghĩa ổn định, nguồn cấp, quyền đọc/ghi và cách phát hành dữ liệu rõ ràng. Các unmanaged attributes cần được xem như phần cần kiểm kê hoặc ngoại lệ có kiểm soát, không phải vùng dữ liệu tự do mặc định.

User Profile giúp Keycloak đưa cấu trúc và kiểm tra vào hồ sơ. Để hợp đồng đó an toàn, phải nối nó với quản trị nguồn danh tính, các đường cập nhật và chính sách dữ liệu của ứng dụng nhận. Khi các phần này nhất quán, hồ sơ vừa dễ quản trị vừa tránh biến dữ liệu tự khai thành quyền truy cập không được kiểm soát.