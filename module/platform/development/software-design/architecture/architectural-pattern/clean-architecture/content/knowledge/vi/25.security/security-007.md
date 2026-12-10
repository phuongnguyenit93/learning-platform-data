# Áp dụng nguyên tắc dữ liệu tối thiểu trong DTO, log và kết quả trả ra

Nguyên tắc dữ liệu tối thiểu yêu cầu mỗi thành phần chỉ thu thập, xử lý, lưu giữ và truyền đi dữ liệu cần thiết cho một mục đích đã xác định. Trong Clean Architecture, nguyên tắc này được thực hiện tại các ranh giới: DTO đầu vào, mô hình dữ liệu của use case, DTO đầu ra và cổng ghi log. Mỗi ranh giới có hợp đồng riêng giúp giảm nguy cơ lộ thông tin và hạn chế sự phụ thuộc giữa nghiệp vụ với giao thức, framework hoặc cấu trúc lưu trữ.

## 1. Xác định dữ liệu cần thiết tại từng ranh giới

Trước khi thiết kế một DTO hoặc bản ghi log, hãy trả lời ba câu hỏi:

1. Thành phần nhận dữ liệu cần thực hiện công việc gì?
2. Những trường nào thực sự cần cho công việc đó?
3. Dữ liệu sẽ được giữ hoặc truyền đi trong bao lâu, và ai cần truy cập?

Phạm vi dữ liệu thường khác nhau theo từng ranh giới:

| Ranh giới | Dữ liệu nên chứa | Dữ liệu cần tránh |
| --- | --- | --- |
| Request DTO | Trường người gọi được phép cung cấp cho thao tác | Toàn bộ entity, thuộc tính nội bộ, thông tin xác thực không cần thiết |
| Input model của use case | Giá trị cần để thực thi quy tắc nghiệp vụ | Header, cookie, đối tượng request của framework |
| Output model và response DTO | Thông tin người gọi cần để tiếp tục công việc | Mật khẩu, token, dữ liệu nội bộ hoặc trường của hệ thống lưu trữ |
| Log | Mã tương quan, hành động, kết quả và định danh cần cho vận hành hoặc kiểm toán | Body đầy đủ, bí mật, dữ liệu cá nhân không có mục đích rõ ràng |

Không áp dụng máy móc một danh sách trường cho mọi nơi. Entity miền có thể cần nhiều thông tin để bảo đảm quy tắc nghiệp vụ; response hoặc log thường chỉ cần một phần nhỏ trong số đó.

## 2. Giới hạn DTO đầu vào

DTO ở adapter giao tiếp mô tả hợp đồng mà giao diện bên ngoài được phép gửi. Chỉ khai báo các trường cần cho thao tác và kiểm tra dữ liệu ngay tại ranh giới. Sau đó, controller ánh xạ dữ liệu sang input model mà use case hiểu được.

Ví dụ với thao tác đổi địa chỉ email:

```java
// DTO thuộc adapter HTTP
public record ChangeEmailRequest(String newEmail) {}

// Input model thuộc ranh giới ứng dụng
public record ChangeEmailInput(UserId userId, Email newEmail) {}
```

Controller lấy định danh người dùng từ ngữ cảnh đã xác thực, kiểm tra định dạng request rồi tạo input model:

```java
var input = new ChangeEmailInput(
    authenticatedUser.userId(),
    Email.of(request.newEmail())
);
changeEmailUseCase.execute(input);
```

Không nhận trực tiếp một `User` entity hoặc bản ghi ORM làm request. Cách đó có thể cho phép bên ngoài gán các trường như vai trò, trạng thái tài khoản hoặc mã định danh nội bộ. Ánh xạ tường minh giúp kiểm soát trường nào được phép đi qua boundary. Quy tắc nghiệp vụ như email có được phép thay đổi hay không vẫn phải được kiểm tra trong use case hoặc domain, nơi sở hữu chính sách đó.

## 3. Giới hạn dữ liệu đầu ra

Output model biểu diễn kết quả mà use case cần cung cấp cho adapter. Presenter hoặc adapter tiếp tục ánh xạ kết quả này thành response DTO phù hợp với giao thức bên ngoài.

```java
public record UserProfileOutput(
    UserId userId,
    String displayName
) {}

// DTO trả về qua HTTP
public record UserProfileResponse(
    String id,
    String displayName
) {}
```

Presenter chỉ đưa hai trường cần thiết vào response. Không tuần tự hóa trực tiếp entity hoặc đối tượng ORM: chúng có thể chứa mật khẩu đã băm, token, cờ nội bộ, quan hệ dữ liệu hoặc trường mới được thêm về sau. Khi hợp đồng API thay đổi, hãy cập nhật DTO và kiểm thử hợp đồng một cách có chủ đích.

Thông báo lỗi cũng là dữ liệu đầu ra. Trả về mã lỗi ổn định và thông điệp đủ để người gọi xử lý; không gửi stack trace, câu lệnh SQL, đường dẫn máy chủ, khóa cấu hình hoặc chi tiết nội bộ. Chi tiết kỹ thuật cần điều tra nên được lưu trong hệ thống log có kiểm soát truy cập.

## 4. Ghi log theo danh sách cho phép

Log phục vụ vận hành, điều tra sự cố và kiểm toán, nhưng bản thân log cũng là một nơi lưu trữ dữ liệu. Hãy xác định trước các trường được phép ghi và ưu tiên metadata có giá trị chẩn đoán.

```java
logger.info(
    "email_change_completed userId={} result={} correlationId={}",
    userId,
    "success",
    correlationId
);
```

Tránh ghi toàn bộ request, response, entity hoặc header:

```java
// Không nên: có thể làm lộ email, token hoặc dữ liệu nhạy cảm khác.
logger.info("request={}", request);
logger.debug("authorization={}", authorizationHeader);
```

Nếu cần log sự kiện kiểm toán, hãy chọn các thuộc tính như chủ thể thực hiện, hành động, đối tượng bị tác động, thời điểm, kết quả và mã tương quan. Không ghi mật khẩu, token truy cập, khóa bí mật hoặc nội dung xác thực. Chỉ che dữ liệu sau khi đã ghi log là quá muộn; dữ liệu nhạy cảm cần được loại khỏi thông điệp ngay từ nguồn.

Khi cần liên kết sự kiện qua nhiều dịch vụ, có thể dùng mã định danh nội bộ hoặc giá trị giả danh phù hợp. Giá trị băm không mặc nhiên làm dữ liệu trở nên vô danh, nhất là khi không gian giá trị nhỏ hoặc có thể đối chiếu. Cần giới hạn quyền đọc log và thời gian lưu theo mục đích sử dụng.

## 5. Đặt trách nhiệm đúng lớp trong Clean Architecture

Luồng dữ liệu điển hình có thể biểu diễn như sau:

```mermaid
flowchart LR
    A[HTTP Controller] --> B[Request DTO]
    B --> C[Input Port]
    C --> D[Use Case]
    D --> E[Output Port]
    E --> F[Presenter]
    F --> G[Response DTO]
    D --> H[Repository Port]
    H --> I[Persistence Adapter]
    D --> J[Audit Port]
    J --> K[Logging Adapter]
```

- **Controller và presenter** quản lý DTO gắn với giao thức, xác thực đầu vào ở mức cấu trúc và ánh xạ dữ liệu qua boundary.
- **Use case** nhận input model tối thiểu để thực thi chính sách ứng dụng, rồi tạo output model chỉ chứa kết quả cần thiết.
- **Domain** giữ dữ liệu và hành vi cần cho quy tắc nghiệp vụ; không phụ thuộc DTO HTTP hoặc logger cụ thể.
- **Persistence adapter** chuyển đổi giữa bản ghi lưu trữ và mô hình mà ứng dụng cần. Không để cấu trúc bảng hoặc entity ORM rò rỉ qua boundary.
- **Logging adapter** nhận sự kiện đã được giới hạn trường. Nếu use case cần phát sinh sự kiện kiểm toán, nó phụ thuộc vào một port phù hợp thay vì gọi trực tiếp thư viện log hoặc framework.

Việc tách mô hình đầu vào, mô hình đầu ra và mô hình lưu trữ có thể tạo thêm mã ánh xạ, nhưng giúp mỗi hợp đồng thay đổi độc lập và làm rõ dữ liệu nào được phép đi qua từng ranh giới.

## 6. Kiểm chứng nguyên tắc dữ liệu tối thiểu

Hãy đưa các yêu cầu dữ liệu vào kiểm thử và quy trình review:

- Kiểm thử request DTO chỉ chấp nhận các trường được định nghĩa cho thao tác; không cho phép người gọi tự gán thuộc tính nội bộ.
- Kiểm thử response để xác nhận chỉ có các trường trong hợp đồng công khai, kể cả khi entity được bổ sung thuộc tính mới.
- Dùng appender giả hoặc bộ thu log trong kiểm thử để xác nhận token, mật khẩu và dữ liệu nhạy cảm không xuất hiện trong thông điệp.
- Kiểm thử use case với input/output model để xác nhận chính sách nghiệp vụ không phụ thuộc DTO của framework.
- Kiểm tra quyền truy cập, thời hạn lưu log và việc loại bỏ dữ liệu khi mục đích sử dụng kết thúc.

Một checklist ngắn cho mỗi boundary là: **mục đích đã rõ, trường dữ liệu đã được giới hạn, ánh xạ được thực hiện tường minh, dữ liệu nhạy cảm được loại bỏ, và có kiểm thử ngăn việc rò rỉ**. Khi yêu cầu nghiệp vụ hoặc hợp đồng bên ngoài thay đổi, rà soát lại danh sách trường thay vì mở rộng DTO hoặc log theo mặc định.
