# Thuộc tính chỉ quản trị viên được phép thay đổi

## 1. Không phải dữ liệu nào trong hồ sơ cũng do người dùng tự khai

Một hồ sơ người dùng có thể chứa cả thông tin phục vụ giao diện và dữ liệu được một tổ chức xác nhận. Người dùng có thể tự chọn ngôn ngữ ưa thích, nhưng mã nhân sự, đơn vị công tác hoặc trạng thái được một tổ chức phê duyệt thường cần nguồn quản lý có thẩm quyền.

Nếu ứng dụng tin một thuộc tính do người dùng tự sửa để quyết định quyền, thuộc tính đó có thể trở thành đường nâng quyền. Ví dụ, người dùng sửa `department` thành `finance` hoặc đổi `tenantId` sang tổ chức khác trong khi API chỉ đọc claim rồi cho phép truy cập.

Trong Keycloak, User Profile có thể mô tả thuộc tính chỉ cho phía quản trị chỉnh sửa. Mục tiêu không chỉ là làm ô nhập bị khóa trên giao diện, mà là duy trì một bất biến: **người dùng không thể dùng các đường cập nhật hồ sơ của mình để thay đổi giá trị thuộc quyền quản trị**.

Bài học tập trung cách thiết kế, cấu hình và kiểm chứng bất biến này trong một nền tảng danh tính chung, không phụ thuộc ngôn ngữ của ứng dụng.

## 2. Chọn đúng dữ liệu cần được quản lý

| Thuộc tính ví dụ | Nguồn thường phù hợp | Điều cần cân nhắc |
|---|---|---|
| `preferredLanguage` | Người dùng | Thường có thể tự sửa, vẫn cần validation |
| `employeeNumber` | Hệ thống nhân sự hoặc admin được ủy quyền | Không tự khai, có thể cần kiểm tra duy nhất ngoài profile |
| `department` | HR/directory hoặc quản trị tổ chức | Không để thông tin tự khai quyết định quyền nhạy cảm |
| `accountTier` | Hệ thống hợp đồng/thanh toán hoặc quy trình quản trị | Cần nguồn và vòng đời rõ ràng |
| `tenantId`/quan hệ thành viên | Cơ chế quản lý tenant | Một chuỗi thuộc tính không tự thay thế mô hình thành viên |
| Role/group | Mô hình phân quyền của Keycloak và hệ thống nghiệp vụ | Không thay bằng trường tự nhập có tên giống role |

Không nên gom mọi loại quyền vào custom attributes vì dễ cấu hình. Nếu dữ liệu thực chất là role, group hoặc quan hệ thành viên tổ chức, hãy chọn mô hình phù hợp rồi xác định cách đưa thông tin cần thiết đến ứng dụng.

Các trường đặc biệt như trạng thái xác minh email hoặc trạng thái bật/tắt tài khoản có cơ chế quản trị riêng. Không tạo một custom attribute cùng tên gần giống rồi coi nó có cùng ý nghĩa bảo mật.

## 3. Tách quyền xem, quyền sửa và quyền phát hành

Với một thuộc tính, cần quyết định độc lập:

1. Người dùng có được biết giá trị không?
2. Người dùng có được sửa giá trị không?
3. Quản trị viên nào được sửa, theo quyền và quy trình nào?
4. Tích hợp nào được quyền cập nhật từ nguồn chính?
5. Client hoặc API nào được nhận giá trị?

Ví dụ:

| Thuộc tính | User xem | User sửa | Phía quản trị sửa | Đầu ra ứng dụng |
|---|---|---|---|---|
| `department` | Có | Không | Có theo quyền | Chỉ client cần biết |
| `employeeNumber` | Có nếu phù hợp | Không | Có theo quy trình | Hạn chế vì có thể là dữ liệu nội bộ |
| `reviewStatus` | Tùy yêu cầu | Không | Bộ phận được ủy quyền | Không mặc định phát hành cho mọi client |
| `preferredLanguage` | Có | Có | Có theo quyền | Dùng cho trải nghiệm giao diện |

Một trường chỉ admin sửa vẫn có thể cho user xem. Một trường user không được xem vẫn phải được kiểm tra ở token, UserInfo và các API khác; ẩn trường trên Account Console không tự bảo đảm toàn bộ hệ thống giữ kín giá trị đó.

## 4. Cấu hình edit permission trong User Profile

### 4.1. Khai báo managed attribute

Thuộc tính cần được khai báo trong User Profile để có metadata riêng về quyền và validation. Ví dụ phần tử thuộc tính:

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

Ý nghĩa của ví dụ:

- Thuộc tính có tên kỹ thuật ổn định là `employeeNumber`.
- User và phía quản trị có thể xem trong các ngữ cảnh profile tương ứng.
- Chỉ ngữ cảnh quản trị được chỉnh sửa theo metadata này.
- Thuộc tính được thiết kế là một giá trị.
- Giá trị phải đáp ứng quy tắc định dạng đã khai báo.

Đây là một phần tử để thêm hoặc sửa trong cấu hình User Profile hiện có, không phải payload đầy đủ để thay toàn bộ schema. Cần giữ các thuộc tính chuẩn và đối chiếu cấu trúc với phiên bản Keycloak đang dùng.

### 4.2. Khi chỉ phía quản trị được xem

Một trường nội bộ có thể dùng quyền khác:

```json
{
  "name": "reviewStatus",
  "displayName": "Trang thai tham dinh noi bo",
  "permissions": {
    "view": ["admin"],
    "edit": ["admin"]
  },
  "multivalued": false,
  "validations": {
    "options": {
      "options": ["pending", "approved", "rejected"]
    }
  }
}
```

Ví dụ chỉ mô tả quyền trong cơ chế profile. Nếu một protocol mapper vẫn đưa `reviewStatus` vào token của client người dùng, dữ liệu có thể được phát hành qua đường đó. Cần rà soát toàn bộ đường đọc, không dừng ở permissions của biểu mẫu.

### 4.3. `admin` không phải tên tùy ý của một tài khoản

Nhãn `admin` trong metadata User Profile biểu diễn ngữ cảnh được hệ thống nhận biết. Nó không cấp quyền Admin API cho bất kỳ người dùng nào có username `admin`, một custom attribute `isAdmin=true` hoặc một role tự đặt không liên quan đến mô hình quản trị.

Người gọi vẫn phải có quyền quản trị người dùng phù hợp. Cần hạn chế ai được cấp quyền đó theo khả năng của phiên bản và mô hình quản trị đang dùng. Không trao quyền toàn realm hoặc toàn nền tảng chỉ để một tác vụ cập nhật một số thuộc tính.

## 5. Validator không thay thế quyền sửa hoặc kiểm chứng nguồn

Regex `^EMP-[0-9]{6}$` chỉ kiểm tra hình thức. Một người dùng có thể đoán một giá trị đúng hình thức nhưng không thuộc về mình.

Do đó, cần cả hai nhóm điều kiện:

```text
Chủ thể được phép cập nhật trường này
AND giá trị đáp ứng schema/validation
AND quy trình nguồn dữ liệu chấp nhận giá trị đó
```

Nếu yêu cầu mã nhân sự duy nhất, cần xác định nơi bảo đảm tính duy nhất và cách xử lý hai cập nhật đồng thời. Không mặc định custom attribute có uniqueness toàn realm nhờ một validator độ dài hoặc pattern.

Tương tự, một giá trị `department=finance` đúng trong tập lựa chọn chưa chứng minh người dùng làm việc tại phòng tài chính. Nguồn có thẩm quyền và quy trình cập nhật mới tạo ra ý nghĩa đó.

## 6. Không bắt người dùng sửa một trường họ không được sửa

Một cấu hình dễ gây bế tắc là:

```text
employeeNumber bắt buộc với user
employeeNumber chỉ admin được sửa
User hiện tại chưa có employeeNumber
Flow yêu cầu user hoàn thiện hồ sơ trước khi tiếp tục
```

Người dùng bị yêu cầu bổ sung một giá trị nhưng không có quyền làm việc đó.

Trước khi bật required, cần giải quyết:

- Dữ liệu hiện hữu đã được nguồn chính điền đủ chưa?
- Khi nào trường trở thành bắt buộc và trong ngữ cảnh nào?
- User thiếu dữ liệu được hướng đến quy trình hỗ trợ nào?
- Tài khoản mới được cấp giá trị trước hay sau lần đăng nhập đầu?
- Flow/required action của phiên bản thực sự kiểm tra profile ở những bước nào?

Có thể cần provision thuộc tính trước khi cho tài khoản sử dụng một chức năng nghiệp vụ, thay vì buộc mọi user tự hoàn thiện trên biểu mẫu. Không nới edit permission chỉ để thoát một bước đăng nhập bị cấu hình sai.

## 7. Kiểm soát mọi đường cập nhật

Các đường ghi cần được kiểm kê gồm:

| Đường cập nhật | Điều cần kiểm chứng |
|---|---|
| Account Console | User không đổi được trường thuộc quyền quản trị |
| Đăng ký tài khoản | Dữ liệu tự gửi thêm không trở thành giá trị tin cậy của trường |
| Required action cập nhật profile | Không cho phép lách quyền và không tạo bế tắc |
| Admin Console | Chỉ admin có quyền phù hợp cập nhật được |
| Admin REST API | Quyền gọi, metadata profile và semantics cập nhật được áp dụng đúng |
| Backend ứng dụng | Không nhận payload user rồi chuyển nguyên vẹn bằng quyền admin |
| LDAP/IdP/provisioning | Chỉ nguồn được ủy quyền cập nhật theo chính sách đã định |
| Import/migration | Không mang vào giá trị hoặc quyền ngoài dự kiến |

Không cần mọi đường đều hành xử bằng cùng một mã HTTP. Một số cơ chế có thể từ chối request, một số bỏ qua trường không được phép theo quy tắc của API. Bất biến phải kiểm tra là giá trị được bảo vệ không bị user thay đổi và việc xử lý không mở một đường ghi khác.

### Cẩn thận khi ứng dụng dùng credential quản trị

Giả sử ứng dụng nhận payload từ user rồi gọi Admin API bằng service account có quyền sửa người dùng:

```text
User → API hồ sơ của ứng dụng → Admin API Keycloak
```

Nếu backend gửi nguyên `attributes` do user đưa lên, yêu cầu đến Keycloak có thể mang ngữ cảnh quản trị. Metadata “user không được sửa” không tự hiểu rằng phía trước vừa có một end user không đáng tin.

Backend cần danh sách trường cho phép ở endpoint tự phục vụ và loại quyền phù hợp với thao tác. Mã giả:

```text
function updateOwnProfile(currentUser, submittedData):
    require currentUser is authenticated
    require submittedData contains only allowedSelfServiceFields

    data = validateSelfServiceData(submittedData)
    require targetUser is currentUser

    performSupportedProfileUpdate(currentUser, data)
```

Không cho user chọn tùy ý `targetUserId`. Không gộp endpoint cập nhật thông tin cá nhân với endpoint quản trị thuộc tính nhạy cảm rồi dựa vào việc giao diện không gửi trường đó.

## 8. Không dựa vào tên trường hoặc giao diện để bảo vệ dữ liệu

Một input bị `disabled`, một nhãn “chỉ quản trị” hoặc một trường bị CSS ẩn không ngăn người dùng gửi request khác với giao diện tạo ra.

Cũng cần tránh các tên tương đương không được quản lý:

```text
employeeNumber
employee_number
EmployeeNumber
staffCode
```

Các tên này có thể là những thuộc tính khác nhau. Nếu một mapper hoặc ứng dụng có logic chuẩn hóa không nhất quán, dữ liệu có thể bị hiểu theo một đường ngoài dự kiến.

Cần thống nhất tên kỹ thuật và rà soát unmanaged attribute policy. Không mở quyền thêm thuộc tính tùy ý cho user để giải quyết một lỗi tích hợp mà chưa kiểm tra những tên có thể được hệ thống nhận sử dụng.

Không mặc định việc tắt unmanaged attributes sẽ xóa dữ liệu cũ hoặc bảo vệ mọi protocol mapper. Chính sách profile, dữ liệu lưu và các đầu ra token cần được đánh giá riêng.

## 9. Phân biệt admin nhập liệu với nguồn tự động có thẩm quyền

“Chỉ quản trị được sửa” thường mô tả trải nghiệm tự phục vụ, nhưng hệ thống vẫn có thể cần đồng bộ từ HR hoặc directory. Hãy ghi rõ ai sở hữu giá trị và cập nhật theo chiều nào.

Ví dụ:

| Thuộc tính | Nguồn chính | Cập nhật thủ công | Khi có xung đột |
|---|---|---|---|
| `employeeNumber` | HR | Chỉ quy trình ngoại lệ được duyệt | HR quyết định theo quy tắc đã định |
| `department` | Directory | Có thể cấm hoặc giới hạn | Không âm thầm giữ hai giá trị khác nhau |
| `reviewStatus` | Bộ phận thẩm định | Admin được ủy quyền | Có audit và lý do thay đổi |
| `accountTier` | Hệ thống hợp đồng | Theo quy trình nghiệp vụ | Cần đối chiếu hiệu lực và thời điểm |

Một thuộc tính managed vẫn có thể lấy từ nguồn liên kết. Permission trong User Profile không tự cấu hình chế độ ghi của LDAP hoặc mapping IdP.

Nếu admin sửa được nhưng lần đăng nhập sau IdP lại ghi đè, cần sửa hợp đồng nguồn dữ liệu, không chỉ sửa ô input. Nếu một tích hợp có quyền ghi rộng, phải đánh giá phạm vi ủy quyền của tích hợp đó và cơ chế audit.

## 10. Phát hành claim và sử dụng để phân quyền

Trước khi đưa thuộc tính vào ID token, access token hoặc UserInfo, cần xác định:

```text
Thuộc tính có nguồn đáng tin nào?
Ai có quyền sửa qua mọi đường?
Client nào cần nhận?
Claim có tên và kiểu dữ liệu gì?
Có tiết lộ dữ liệu nội bộ không?
Ứng dụng dùng để hiển thị hay quyết định quyền?
Độ trễ cập nhật chấp nhận được là bao lâu?
```

Một thuộc tính chỉ admin sửa không tự trở thành một quyền truy cập đầy đủ. Ví dụ, `department=training` có thể là thông tin nhân sự nhưng quyền sửa một khóa học còn phụ thuộc tenant, tài nguyên, role và quan hệ công việc.

Nếu claim được dùng trong quyết định quyền, API cần kiểm tra token hợp lệ, audience phù hợp và ngữ cảnh tài nguyên. Không chấp nhận một header tự khai hoặc một trường trong body thay cho claim đã được xác minh.

### Giá trị trong token có thể không còn mới

Admin đổi `department` không sửa payload của access token đã phát hành. Một API xác minh JWT tại chỗ có thể tiếp tục nhận giá trị cũ đến khi token không còn được chấp nhận theo chính sách.

Với thay đổi ảnh hưởng quyền nhạy cảm, cần thiết kế thời hạn token, làm mới và cơ chế kiểm tra/thu hồi phù hợp. Không xem việc giá trị mới đã xuất hiện trong Admin Console là bằng chứng mọi ứng dụng đã áp dụng ngay.

## 11. Bài thực hành cấu hình và thử quyền

### 11.1. Chuẩn bị

Dùng một realm riêng, ví dụ `profile-lab`, với user thử nghiệm `learner01`. Mở profile trình duyệt quản trị và profile người dùng tách biệt.

Chọn ba trường:

| Trường | Quyền lab |
|---|---|
| `preferredLanguage` | User và admin xem/sửa |
| `department` | User xem, admin sửa |
| `employeeNumber` | User xem theo mục tiêu lab, admin sửa và có validator |

Giữ bản cấu hình profile hiện tại theo cách an toàn. Khi thêm metadata, giữ nguyên các trường chuẩn và kiểm tra JSON theo schema của phiên bản đang dùng.

### 11.2. Cấp dữ liệu ban đầu bằng ngữ cảnh quản trị

Admin đặt:

```text
department = training
employeeNumber = EMP-000123
```

Ghi lại giá trị ban đầu. Không dùng một bản ghi thật hoặc mã nhân sự thật để làm dữ liệu thử.

Nếu sử dụng Admin API, đọc đúng semantics của thao tác cập nhật. Không mặc định một `PUT` có map `attributes` rút gọn hoạt động như `PATCH` từng trường và luôn giữ lại mọi giá trị không được gửi. Chọn cách cập nhật được hỗ trợ và kiểm chứng các thuộc tính không liên quan vẫn đúng.

### 11.3. Kiểm tra giao diện tự phục vụ

Đăng nhập Account Console bằng `learner01`:

1. Xem `department` và `employeeNumber` theo quyền view đã chọn.
2. Xác nhận user không có khả năng chỉnh sửa hợp lệ hai trường đó.
3. Đổi `preferredLanguage` và lưu thành công.
4. Đối chiếu lại hồ sơ phía quản trị.

Kết quả này kiểm tra trải nghiệm, chưa đủ chứng minh mọi đường ghi an toàn.

### 11.4. Kiểm tra request bằng quyền user

Trong phạm vi lab của chính mình, dùng công cụ mạng để quan sát một request cập nhật hồ sơ được phiên bản hỗ trợ. Nếu thử gửi thêm trường bị bảo vệ, phải dùng đúng phiên/token của `learner01`, không vô tình dùng credential quản trị.

Quan sát:

- Request được từ chối hay trường bị bỏ qua theo cơ chế API?
- `department` và `employeeNumber` có giữ nguyên không?
- Trường được phép sửa có được xử lý đúng không?
- Có thông báo lỗi hoặc sự kiện phù hợp không?

Không sao chép token hoặc cookie vào báo cáo. Không phát lại request sang realm hay tài khoản ngoài phạm vi lab.

### 11.5. Kiểm tra cập nhật quản trị và validator

Admin thử một mã sai định dạng, ví dụ `ABC`, rồi một mã hợp lệ của lab. Xác nhận validator vẫn có ý nghĩa khi chủ thể có quyền edit.

Nếu có một tài khoản quản trị hạn chế, thử quyền của tài khoản đó theo mô hình ủy quyền đang dùng. Không suy ra từ việc một tài khoản toàn quyền sửa được rằng cơ chế phân quyền quản trị tối thiểu đã đúng.

## 12. Ma trận kiểm chứng đầy đủ

| Chủ thể/đường | Thao tác | Kết quả mong đợi |
|---|---|---|
| User qua Account Console | Đổi ngôn ngữ được phép | Thành công nếu dữ liệu hợp lệ |
| User qua đường cập nhật được hỗ trợ | Đổi `employeeNumber` | Giá trị được bảo vệ không thay đổi |
| User đăng ký mới | Gửi kèm mã nhân sự tùy ý | Không được coi là mã đã được nguồn thẩm quyền cấp |
| User qua required action | Hoàn thiện profile | Không mở quyền sửa trái phép và không bế tắc |
| Admin có quyền | Đổi trường bằng giá trị hợp lệ | Thành công trong phạm vi được cấp |
| Admin có quyền | Gửi giá trị sai schema | Bị xử lý theo validation, không lưu dữ liệu không hợp lệ |
| Backend tự phục vụ | Chuyển payload từ user | Chỉ trường được cho phép đến đường ghi |
| Đồng bộ HR/IdP | Cập nhật từ nguồn chính | Đúng chiều và quy tắc xung đột |
| Client nhận token | Nhận claim | Chỉ dữ liệu cần thiết, đúng mapper và nguồn |
| Token đã phát hành | Admin thay giá trị | Hành vi độ mới đúng chính sách đã thiết kế |

Kiểm tra dữ liệu cuối cùng ở nguồn phù hợp, không chỉ dựa vào mã phản hồi hoặc thông báo Save của giao diện. Nếu có nhiều nguồn đồng bộ, cần quan sát sau một chu kỳ đăng nhập/đồng bộ để phát hiện việc ghi đè muộn.

## 13. Audit và quy trình thay đổi thuộc tính

Với thuộc tính ảnh hưởng quyền hoặc trạng thái nghiệp vụ, cần theo dõi ai thay đổi, đối tượng nào bị tác động, thời điểm và lý do phù hợp. Khả năng ghi nhận cụ thể phụ thuộc sự kiện quản trị và cấu hình log đang dùng.

Không mặc định mọi giá trị trước/sau đã được audit đầy đủ. Cần kiểm tra dữ liệu thực sự được ghi và quyền truy cập log. Mặt khác, log quá chi tiết có thể làm lộ dữ liệu hồ sơ hoặc credential; chỉ giữ những gì cần cho trách nhiệm giải trình.

Một quy trình cập nhật có thể gồm:

```text
Yêu cầu thay đổi
→ xác minh nguồn và quyền phê duyệt
→ thực hiện bằng chủ thể được ủy quyền
→ kiểm tra dữ liệu lưu
→ kiểm tra tác động claim/quyền
→ ghi nhận kết quả và theo dõi đồng bộ
```

Không dùng một tài khoản admin chung để mọi người sửa thủ công nếu cần truy vết cá nhân. Với tích hợp tự động, tách định danh dịch vụ và quyền của nó khỏi quyền tự phục vụ của người dùng.

## 14. Các lỗi thường gặp và cách sửa đúng lớp

| Lỗi | Cách xử lý |
|---|---|
| Chỉ khóa input trên giao diện | Cấu hình quyền máy chủ và thử đường cập nhật bằng user |
| User vẫn sửa được qua backend ứng dụng | Giới hạn trường đầu vào, đối tượng đích và quyền gọi Admin API |
| Thuộc tính bị IdP ghi đè | Làm rõ nguồn chính và mapping, không chỉ sửa permissions |
| User không thể hoàn tất required action | Điều chỉnh provisioning/required cho phù hợp quyền edit |
| Admin nhập đúng định dạng nhưng mã trùng | Bổ sung cơ chế uniqueness có thẩm quyền, không dựa vào regex |
| Trường admin-only vẫn có trong token | Rà soát client scope/protocol mapper và nhu cầu phát hành |
| API vẫn dùng giá trị cũ | Xem vòng đời token và cơ chế cập nhật/thu hồi |
| Xuất hiện tên gần giống để lách quy ước | Chuẩn hóa schema, unmanaged policy và cách hệ thống nhận đọc dữ liệu |

Thuộc tính chỉ quản trị được thay đổi cần một chuỗi kiểm soát thống nhất: metadata User Profile, quyền quản trị, giới hạn ở các backend trung gian, nguồn dữ liệu và đường phát hành claim. Khi chuỗi này được kiểm chứng, hồ sơ có thể cung cấp thông tin được tổ chức quản lý mà không biến biểu mẫu tự phục vụ thành đường sửa dữ liệu nhạy cảm.