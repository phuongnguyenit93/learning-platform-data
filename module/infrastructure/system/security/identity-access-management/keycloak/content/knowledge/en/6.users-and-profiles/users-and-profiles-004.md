# Quyền đọc, quyền sửa và kiểm tra hợp lệ thuộc tính

Thuộc tính hồ sơ có thể chỉ phục vụ hiển thị, nhưng cũng có thể được dùng để chọn tenant, xác định đơn vị công tác hoặc tạo claim trong token. Vì vậy, mỗi thuộc tính cần được thiết kế với ba câu hỏi: ai được nhìn thấy, ai được thay đổi và giá trị nào được chấp nhận. Một trường có mặt trên giao diện không tự có chính sách an toàn; một trường bị ẩn cũng không tự được bảo vệ ở tầng API.

Bài học sử dụng cơ chế User Profile của Keycloak để tổ chức các quyền và validation này. Nội dung áp dụng cho các ứng dụng tích hợp danh tính nói chung, không phụ thuộc ngôn ngữ hay framework.

## 1. Tách ba lớp kiểm soát

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Quyền đọc | Chủ thể có được nhận giá trị thuộc tính không? | Người dùng được xem mã nhân viên của mình |
| Quyền sửa | Chủ thể có được đặt hoặc thay đổi giá trị không? | Chỉ quy trình quản trị được sửa mã nhân viên |
| Kiểm tra hợp lệ | Giá trị có đúng schema và quy tắc đầu vào không? | Mã phải theo mẫu `EMP-123456` |

Ba lớp không thay thế nhau:

- Một giá trị đúng định dạng vẫn có thể được gửi bởi người không có quyền sửa.
- Người có quyền sửa vẫn có thể gửi giá trị sai định dạng.
- Người được xem chưa chắc được sửa.
- Một thuộc tính không hiển thị trên form vẫn có thể xuất hiện trong request nếu client cố tình gửi.

Hệ thống cần thực thi chính sách tại server. Giao diện giúp người dùng thao tác đúng, còn server quyết định dữ liệu có được đọc hoặc ghi hay không.

## 2. Bắt đầu từ bảng thiết kế thuộc tính

Trước khi cấu hình User Profile, lập một bảng nhỏ:

| Thuộc tính | Mục đích | Nguồn quyết định | User tự xem | User tự sửa | Kiểm tra đầu vào |
| --- | --- | --- | --- | --- | --- |
| `displayName` hoặc dữ liệu tên theo mô hình | Hiển thị | Người dùng hoặc quy trình đã chọn | Có | Theo chính sách | Giới hạn độ dài và ký tự phù hợp |
| `employeeCode` | Liên kết nhân sự | Hệ thống nhân sự hoặc quản trị được phép | Có | Không | Mẫu mã và đối chiếu nguồn |
| `departmentCode` | Thông tin tổ chức | Nguồn tổ chức | Theo nhu cầu | Không | Tập mã hợp lệ và quy tắc nguồn |
| `preferredContactChannel` | Lựa chọn liên lạc | Người dùng | Có | Có | Một trong các giá trị được hỗ trợ |
| `tenantId` nếu mô hình sử dụng | Ngữ cảnh tenant | Quy trình có thẩm quyền | Theo nhu cầu | Không tự gán | Đối chiếu quyền thành viên |

Các tên là ví dụ thiết kế. Không tạo một trường chỉ vì bảng có nó; mỗi thuộc tính cần có mục đích sử dụng và người chịu trách nhiệm.

Đặc biệt, dữ liệu tham gia quyết định quyền không nên do người dùng tự khai báo rồi được hệ thống tin ngay. Nếu ai cũng sửa được `departmentCode`, một API dùng trường này để cấp quyền quản lý phòng ban có thể nhận dữ liệu không đủ tin cậy.

## 3. User Profile quản lý schema hồ sơ

Trong phần User Profile của realm, quản trị viên có thể định nghĩa thuộc tính, quyền theo ngữ cảnh, trạng thái bắt buộc, validation và các thông tin phục vụ hiển thị theo khả năng phiên bản.

Các thành phần cần phân biệt:

```text
Tên thuộc tính
    -> Tên kỹ thuật dùng trong dữ liệu

Tên hiển thị
    -> Nhãn người dùng đọc được

Quyền view / edit
    -> Ngữ cảnh nào được xem hoặc sửa

Required
    -> Khi nào cần có giá trị

Validators
    -> Giá trị nào được chấp nhận

Annotations và thông tin giao diện
    -> Cách form trình bày thuộc tính khi được hỗ trợ
```

Một annotation giúp chọn kiểu trường nhập không thay thế validation. Ví dụ, dropdown ở giao diện chưa đủ để ngăn một client gửi giá trị ngoài danh sách.

## 4. Hiểu ngữ cảnh `user` và `admin`

Trong cấu hình User Profile, quyền thường được mô tả bằng các ngữ cảnh như `user` và `admin`.

- `user` liên quan đến thao tác hồ sơ của người dùng trong những luồng được hỗ trợ, chẳng hạn tự cập nhật tài khoản.
- `admin` liên quan đến ngữ cảnh quản trị.

Các từ này không phải một danh sách role nghiệp vụ tùy ý. Đặt `edit` cho `admin` không tự tạo hoặc cấp role quản trị cho ai.

Ví dụ ý định:

```json
{
  "permissions": {
    "view": ["admin", "user"],
    "edit": ["admin"]
  }
}
```

Nghĩa là thuộc tính có thể được đọc trong cả hai ngữ cảnh nhưng chỉ được sửa trong ngữ cảnh quản trị theo cơ chế được hỗ trợ. Người gọi quản trị vẫn cần quyền truy cập đối tượng và thao tác tương ứng.

### 4.1. Không nhầm với quyền quản trị chi tiết

Nếu yêu cầu là “nhóm nhân sự được sửa mã nhân viên, nhóm hỗ trợ chỉ được sửa số điện thoại”, cấu hình `admin` và `user` đơn thuần chưa tự thể hiện đầy đủ sự phân chia giữa các nhóm quản trị đó.

Cần đánh giá khả năng quản trị chi tiết được hỗ trợ, quy trình hoặc một dịch vụ trung gian có chính sách phù hợp. Không viết tên role `hr-admin` vào một vị trí chỉ chấp nhận ngữ cảnh rồi giả định nó trở thành điều kiện kiểm tra role.

### 4.2. Quyền đọc hồ sơ không phải chính sách phát hành token

Một thuộc tính được ẩn khỏi form người dùng vẫn có thể bị đưa vào token nếu mapper và client scope được cấu hình phát hành nó.

Do đó, cần kiểm soát riêng:

1. Ai được đọc hoặc sửa dữ liệu hồ sơ.
2. Client nào được nhận dữ liệu qua token, UserInfo hoặc giao diện tương ứng.
3. API nào thực sự cần sử dụng dữ liệu.
4. Nơi nào lưu log hoặc bản xuất có chứa thuộc tính.

Không coi `view` là một cơ chế mã hóa hoặc một quy tắc tự động bao phủ mọi đầu ra của hệ thống.

## 5. Ví dụ thuộc tính chỉ quản trị được sửa

Giả sử `employeeCode` do quy trình nhân sự cấp. Người dùng được xem để đối chiếu nhưng không tự thay đổi.

Một phần cấu hình minh họa:

```json
{
  "name": "employeeCode",
  "displayName": "Mã nhân viên",
  "multivalued": false,
  "permissions": {
    "view": ["admin", "user"],
    "edit": ["admin"]
  },
  "validations": {
    "length": {
      "min": 8,
      "max": 16
    },
    "pattern": {
      "pattern": "^EMP-[0-9]{4,12}$"
    }
  }
}
```

Đây là một thuộc tính nằm trong cấu hình User Profile, không phải toàn bộ cấu hình để nhập đè vào realm. Tên trường và validator phải được đối chiếu với phiên bản đang triển khai.

Giá trị như `EMP-123456` đạt hình thức của ví dụ. Nhưng định dạng đúng không chứng minh đó là mã nhân viên có thật hoặc thuộc đúng người. Việc đối chiếu với nguồn nhân sự là một quy tắc bổ sung.

### 5.1. Đừng áp một điều kiện bắt buộc mà user không thể hoàn tất

Nếu `employeeCode` chỉ admin được sửa nhưng bị yêu cầu bắt buộc trong một luồng người dùng mới, người dùng có thể bị chặn ở một form mà họ không được nhập giá trị cần thiết.

Có thể cần cấp phát thuộc tính trước khi kích hoạt tài khoản, chọn điều kiện required phù hợp hoặc thiết kế lại quy trình tiếp nhận. Không giải quyết bằng cách tạm cho mọi user tự sửa mã rồi tin giá trị đó ở API.

## 6. Ví dụ thuộc tính người dùng tự sửa được

`preferredContactChannel` là lựa chọn giữa các kênh mà hệ thống thực sự hỗ trợ. Nó có thể do người dùng tự thay đổi.

```json
{
  "name": "preferredContactChannel",
  "displayName": "Kênh liên lạc ưu tiên",
  "multivalued": false,
  "permissions": {
    "view": ["admin", "user"],
    "edit": ["admin", "user"]
  },
  "validations": {
    "options": {
      "options": ["email", "sms"]
    }
  }
}
```

Nếu cấu hình giao diện hỗ trợ danh sách chọn, có thể trình bày thành các lựa chọn dễ hiểu. Validator phía server vẫn cần giữ danh sách giá trị hợp lệ.

Chọn `sms` không tự chứng minh số điện thoại đã được xác minh hoặc dịch vụ SMS đã hoạt động. Các điều kiện đó thuộc một quy trình riêng. Tương tự, không dùng một tùy chọn hiển thị để vô tình bỏ qua yêu cầu MFA hoặc kênh khôi phục đã được tổ chức quy định.

## 7. Chọn validation theo ý nghĩa dữ liệu

### 7.1. Required khác với kiểm tra một giá trị đã có

Quy tắc bắt buộc trả lời liệu thuộc tính phải có trong ngữ cảnh nào. Validator như pattern hoặc length trả lời giá trị được cung cấp có đúng không.

Một thuộc tính tùy chọn có thể được bỏ trống nhưng khi có giá trị vẫn phải đúng định dạng. Ngược lại, chỉ thêm một pattern chưa chắc đã thể hiện yêu cầu phải có giá trị trong mọi luồng.

Các điều kiện required có thể liên quan ngữ cảnh hoặc scope theo tính năng phiên bản. Cần kiểm tra hành vi của từng form và API, không suy từ nhãn giao diện duy nhất.

### 7.2. Độ dài

Giới hạn độ dài giúp kiểm soát dữ liệu không hợp lý và tài nguyên cần xử lý. Tuy nhiên, “độ dài” có thể được tính theo cách không hoàn toàn giống số ký tự người dùng nhìn thấy, nhất là với Unicode và ký tự tổ hợp.

Với tiếng Việt và những ngôn ngữ cần hỗ trợ, thử các giá trị thực tế thay vì chỉ kiểm tra chuỗi ASCII. Không đặt một giới hạn quá ngắn khiến tên hợp lệ bị từ chối.

### 7.3. Pattern

Dùng pattern cho dữ liệu có cấu trúc rõ, như mã nội bộ. Pattern phải phù hợp với cơ chế biểu thức chính quy của nền tảng và được kiểm tra cả đầu vào bất thường.

Không dùng một pattern tự viết quá chặt cho tên người để loại bỏ dấu, khoảng trắng hoặc các dạng tên hợp lệ khác. Không áp một biểu thức phức tạp chưa được đánh giá lên đầu vào không giới hạn, vì chi phí xử lý cũng là một yếu tố vận hành.

### 7.4. Danh sách giá trị

Với enum hoặc tập mã nhỏ, danh sách cho phép dễ đánh giá hơn việc nhận mọi chuỗi rồi để ứng dụng xử lý sau. Tuy nhiên, cần có quy trình cập nhật khi mã mới xuất hiện.

Nếu danh sách phụ thuộc dữ liệu nghiệp vụ thay đổi thường xuyên, cần xác định hệ thống nào sở hữu nó. Không duy trì nhiều bản sao lệch nhau trong User Profile và các ứng dụng mà không có quy trình đồng bộ.

### 7.5. Định dạng không phải bằng chứng sở hữu

Email có hình thức hợp lệ chưa chắc là hộp thư người dùng kiểm soát. URL có đúng định dạng chưa chắc là một đích được phép để server truy cập. Mã tenant có trong danh sách chưa chứng minh user thuộc tenant đó.

Validation là một phần của chất lượng dữ liệu, không thay thế xác minh sở hữu và phân quyền nghiệp vụ.

## 8. Thuộc tính đơn trị và đa trị

Một thuộc tính đơn trị có một giá trị theo schema hồ sơ. Một thuộc tính đa trị có thể chứa nhiều giá trị theo cấu hình và validation tương ứng.

Ở một số biểu diễn Admin API, thuộc tính tùy chỉnh vẫn được thể hiện bằng danh sách ngay cả khi schema chỉ cho một giá trị:

```json
{
  "attributes": {
    "employeeCode": ["EMP-123456"],
    "preferredContactChannel": ["email"]
  }
}
```

Đây là biểu diễn dữ liệu user, khác với đoạn schema User Profile ở trên. Không thay đổi kiểu dữ liệu dựa vào cách field xuất hiện trên form mà không xem hợp đồng API.

Khi thiết kế đa trị, cần xét:

- Có chấp nhận danh sách rỗng không?
- Có cho phép giá trị trùng không?
- Thứ tự có ý nghĩa không?
- Có giới hạn số phần tử không?
- Mỗi phần tử và cả tập hợp có cần quy tắc riêng không?
- Mapper sẽ tạo claim dạng chuỗi hay mảng?

Client và API cần thống nhất kiểu claim; không viết logic chỉ xử lý trường hợp một phần tử rồi thất bại khi danh sách có hai giá trị.

## 9. Thuộc tính không được quản lý

Một realm có thể có chính sách đối với các thuộc tính chưa được khai báo trong User Profile, thường gọi là unmanaged attributes. Khả năng cho phép, hạn chế đọc hoặc hạn chế sửa tùy thuộc cấu hình được hỗ trợ.

Cần quyết định có chủ đích:

```text
Thuộc tính nào thuộc schema chính thức?
Dữ liệu cũ chưa khai báo sẽ được giữ và nhìn thấy ra sao?
User hoặc admin có thể gửi thuộc tính lạ không?
Mapper có đang đọc một thuộc tính ngoài schema không?
```

Nếu cho phép nhận mọi thuộc tính lạ, client có thể gửi những tên không được dự tính. Nếu siết chính sách mà chưa kiểm kê dữ liệu cũ, các quy trình đang phụ thuộc chúng có thể bị ảnh hưởng.

Không bật chính sách rộng chỉ để một request thiếu schema được chấp nhận. Khai báo thuộc tính và quyền phù hợp nếu đó là dữ liệu cần được quản lý chính thức.

## 10. Nguồn liên kết đặt thêm giới hạn

Khi user đến từ LDAP hoặc một nguồn bên ngoài, provider có thể đặt thuộc tính ở trạng thái chỉ đọc hoặc đồng bộ theo hướng cụ thể.

Cho phép `edit` trong User Profile không tự làm nguồn bên ngoài nhận ghi. Ngược lại, một tác vụ đồng bộ được cho phép có thể cập nhật dữ liệu theo quy trình khác với thao tác tự sửa của người dùng.

Với mỗi thuộc tính liên kết, ghi nhận:

| Câu hỏi | Ví dụ cần làm rõ |
| --- | --- |
| Ai là nguồn chuẩn? | Nhân sự giữ mã nhân viên |
| Keycloak có ghi ngược được không? | Provider cho phép hay từ chối ghi |
| Khi nguồn thay đổi thì sao? | Đồng bộ cập nhật ở thời điểm nào |
| Khi có xung đột thì sao? | Giá trị cục bộ bị thay thế hay được giữ |
| Ai được sửa lỗi? | Đội vận hành nguồn hoặc quản trị realm |

Đừng sửa thủ công liên tục để chống lại một tiến trình đồng bộ được thiết kế làm nguồn chuẩn. Cần sửa chính sách hoặc dữ liệu ở đúng nơi quyết định.

## 11. Kiểm tra server bằng cả giao diện và API

Một trường không có nút sửa trên Account Console mới là bằng chứng ở giao diện. Cần kiểm tra cả việc một client cố tình gửi trường đó.

Ma trận tối thiểu:

| Chủ thể / thao tác | Thuộc tính `employeeCode` | Thuộc tính `preferredContactChannel` |
| --- | --- | --- |
| User xem hồ sơ của mình | Nhìn thấy nếu chính sách view cho phép | Nhìn thấy |
| User dùng form để sửa | Không có khả năng sửa theo chính sách | Sửa được với giá trị hợp lệ |
| User tự gửi request có trường bảo vệ | Giá trị bảo vệ không bị thay trái phép | Vẫn phải qua validation |
| Admin có quyền quản trị phù hợp | Sửa được theo chính sách và nguồn dữ liệu | Sửa được theo chính sách |
| Admin thiếu quyền đối tượng | Không được vượt quyền chỉ vì context là admin | Không được vượt quyền |
| Gửi định dạng sai | Bị từ chối hoặc xử lý theo hợp đồng, không lưu dữ liệu sai | Giá trị ngoài enum không được chấp nhận |

Khi thử gửi thuộc tính không được sửa, mã lỗi hoặc cách bỏ qua trường có thể tùy endpoint và phiên bản. Tiêu chí chính là dữ liệu được bảo vệ không thay đổi trái phép. Đọc lại trạng thái từ nguồn đáng tin sau request để xác nhận.

### 11.1. Kiểm tra ranh giới qua token và UserInfo

Sau khi sửa hồ sơ, lấy token mới theo luồng phù hợp rồi kiểm tra:

- Thuộc tính nào thực sự được phát hành?
- Có dữ liệu không cần thiết trong token của một client khác không?
- Kiểu dữ liệu có đúng hợp đồng không?
- Token cũ có còn giữ giá trị trước thay đổi không?

Token đã phát hành có thể giữ claim cũ đến khi được thay mới hoặc hết hạn theo chính sách. Đổi quyền sửa hồ sơ không tự làm mọi token đang tồn tại đổi nội dung.

Nếu một claim được dùng để phân quyền, API phải biết độ mới và mức tin cậy cần thiết, không chỉ biết claim có mặt.

## 12. Áp dụng schema mới cho người dùng hiện có

Thêm một thuộc tính bắt buộc hoặc siết pattern có thể làm những user cũ không còn đáp ứng. Tác động có thể xuất hiện khi đăng nhập, cập nhật hồ sơ hoặc thực hiện thao tác quản trị, tùy luồng.

Một quy trình chuyển đổi có thể gồm:

1. Kiểm kê giá trị hiện tại và nguồn sở hữu.
2. Xác định user thiếu dữ liệu hoặc sai định dạng.
3. Chuẩn bị cách bổ sung và chuẩn hóa có đối soát.
4. Kiểm tra trên dữ liệu thử nghiệm đại diện.
5. Triển khai quyền đọc và sửa trước theo kế hoạch.
6. Áp điều kiện bắt buộc hoặc validation chặt hơn ở thời điểm phù hợp.
7. Theo dõi những luồng bị chặn và có cách hỗ trợ người dùng.

Không dùng một tài khoản mới đã đủ dữ liệu để kết luận toàn bộ người dùng cũ không bị tác động.

### 12.1. Chuẩn hóa phải có ý nghĩa rõ

Ví dụ, bỏ khoảng trắng ở đầu cuối của mã nội bộ có thể hợp lý nếu được quy định. Nhưng tự chuyển mọi tên người sang chữ không dấu sẽ làm mất thông tin.

Không âm thầm sửa một giá trị chỉ để nó qua validation nếu việc sửa thay đổi ý nghĩa. Với dữ liệu ảnh hưởng quyền hoặc liên kết nhân sự, cần đối chiếu nguồn.

## 13. Thông báo lỗi và bảo vệ dữ liệu

Thông báo validation nên giúp người dùng sửa lỗi:

```text
Mã nhân viên phải có dạng EMP- và từ 4 đến 12 chữ số.
```

Nó không cần lộ pattern nội bộ phức tạp, danh sách tài khoản khác hoặc dữ liệu thuộc người dùng khác.

Với nhiều locale, giữ thuật ngữ và placeholder nhất quán. Form nên hiển thị lỗi gần trường tương ứng và hỗ trợ cách tương tác cần thiết như bàn phím hoặc công cụ đọc màn hình.

Nhật ký phục vụ điều tra nên ghi trường nào bị từ chối, loại lỗi và mã truy vết phù hợp. Tránh ghi nguyên toàn bộ hồ sơ, giấy tờ, token hoặc secret chỉ để biết một validator thất bại.

## 14. Bài thực hành đề xuất

Trên realm thử nghiệm:

1. Khai báo `employeeCode` với quyền user xem nhưng không sửa.
2. Khai báo `preferredContactChannel` cho phép user tự sửa với một tập giá trị.
3. Tạo user có giá trị khởi tạo hợp lệ bằng quy trình quản trị.
4. Mở hồ sơ bằng user thường, quan sát trường đọc và trường sửa.
5. Thử sửa lựa chọn liên lạc bằng một giá trị hợp lệ.
6. Thử gửi một giá trị ngoài tập cho phép.
7. Thử gửi thay đổi mã nhân viên bằng danh tính user thường.
8. Đọc lại cả hai thuộc tính để xác nhận kết quả thực tế.
9. Kiểm tra token hoặc UserInfo theo mapper đã được cấu hình.
10. Thử một user cũ thiếu giá trị để đánh giá điều kiện bắt buộc nếu bài có áp dụng.

Chỉ sử dụng tài khoản và dữ liệu lab. Không thay schema của một realm đang phục vụ người dùng thật để thử quyền sửa thuộc tính.

## 15. Tiêu chí hoàn thành

Một thiết kế đạt yêu cầu khi:

- Mỗi thuộc tính có mục đích, nguồn sở hữu và mức nhạy cảm rõ ràng.
- Quyền view và edit được đặt có chủ đích cho các ngữ cảnh được hỗ trợ.
- Quyền quản trị đối tượng vẫn được kiểm tra ngoài cấu hình User Profile.
- Validation phản ánh ý nghĩa dữ liệu và được thực thi ở server.
- User không tự thay được những thuộc tính quyết định quyền mà họ không có thẩm quyền.
- Chính sách unmanaged attributes và nguồn liên kết được hiểu rõ.
- Việc phát hành claim được kiểm soát riêng với quyền hồ sơ.
- Dữ liệu và luồng của user hiện có đã được xem xét khi schema thay đổi.

Quyền đọc, quyền sửa và validation cùng tạo thành hợp đồng cho dữ liệu danh tính. Khi hợp đồng đó được thực thi xuyên suốt giao diện, API, nguồn liên kết và token, ứng dụng có thể sử dụng thuộc tính với mức tin cậy rõ ràng hơn và giảm nguy cơ biến dữ liệu người dùng tự khai thành đặc quyền.