# Thứ tự kiểm tra, dừng sớm và tích lũy nhiều lỗi

Một hợp đồng (contract) xác định điều kiện mà dữ liệu hoặc một thao tác phải đáp ứng. Validation là quá trình kiểm tra các điều kiện đó trước khi hệ thống chấp nhận dữ liệu, thực hiện hành động hoặc công bố kết quả. Khi có nhiều điều kiện, câu hỏi không chỉ là kiểm tra điều gì mà còn là **kiểm tra theo thứ tự nào, khi nào nên dừng và khi nào nên trả về nhiều lỗi cùng lúc**.

Nếu dừng ngay ở lỗi đầu tiên, hệ thống tiết kiệm được một số công việc và tránh tiếp tục xử lý dữ liệu không hợp lệ. Nhưng người dùng có thể phải sửa từng lỗi qua nhiều lần gửi. Nếu luôn chạy mọi phép kiểm tra, hệ thống có thể tốn tài nguyên, gọi dịch vụ bên ngoài không cần thiết hoặc tạo ra lỗi dây chuyền từ dữ liệu vốn chưa đủ điều kiện. Một thiết kế thực tế thường kết hợp hai cách: tích lũy các lỗi độc lập trong cùng một tầng, sau đó dừng trước tầng tiếp theo nếu dữ liệu chưa đáp ứng điều kiện tiên quyết.

Đây cũng là một ví dụ của tư duy khai báo. Ta mô tả hợp đồng và các điều kiện cần thỏa mãn; bộ validation xác định phép kiểm tra nào áp dụng, cách tổng hợp kết quả và liệu dữ liệu có đủ điều kiện đi tiếp hay không.

## 1. Validation trong hợp đồng dữ liệu

Một hợp đồng dữ liệu mô tả những gì được chấp nhận tại ranh giới giữa hai thành phần. Hợp đồng có thể áp dụng cho:

- Request gửi đến API.
- Dữ liệu đọc từ file cấu hình.
- Bản ghi nhập từ CSV hoặc bảng tính.
- Thông điệp nhận từ queue.
- Kết quả trả về từ một dịch vụ phụ thuộc.
- Đối tượng được truyền giữa các lớp trong ứng dụng.

Ví dụ, một yêu cầu đăng ký tài khoản có thể đặt ra các điều kiện:

- Email phải được cung cấp và đúng định dạng được hỗ trợ.
- Mật khẩu phải đạt chính sách độ dài.
- Mật khẩu xác nhận phải khớp.
- Tuổi phải nằm trong phạm vi cho phép.
- Người dùng phải chấp thuận điều khoản.
- Email chưa được tài khoản khác sử dụng.

Các điều kiện này không cùng loại. Một số chỉ cần kiểm tra dữ liệu tại chỗ; một số cần so sánh nhiều trường; một số cần truy vấn cơ sở dữ liệu. Thứ tự kiểm tra nên phản ánh sự phụ thuộc và chi phí của chúng.

### 1.1. Design by Contract

Design by Contract mô tả hành vi của một thao tác qua ba nhóm điều kiện:

- **Precondition (tiền điều kiện):** điều phải đúng trước khi thao tác được gọi.
- **Postcondition (hậu điều kiện):** điều phải đúng sau khi thao tác hoàn thành thành công.
- **Invariant (bất biến):** điều luôn phải đúng đối với một đối tượng hoặc trạng thái trong suốt vòng đời được quy định.

Ví dụ thao tác rút tiền:

- Tiền điều kiện: tài khoản tồn tại, người gọi có quyền thực hiện, số tiền lớn hơn 0.
- Hậu điều kiện: nếu giao dịch thành công thì số dư mới bằng số dư cũ trừ số tiền rút và giao dịch được ghi nhận.
- Bất biến: số dư không âm nếu sản phẩm không cho phép thấu chi.

Validation thường kiểm tra tiền điều kiện và bất biến đầu vào. Hệ thống cũng cần bảo đảm hậu điều kiện sau khi thực hiện. Chỉ kiểm tra request trước khi xử lý chưa đủ để chứng minh thao tác đã hoàn thành đúng.

## 2. Vì sao thứ tự kiểm tra quan trọng?

Giả sử một request chứa 20 trường, có kiểm tra định dạng, kiểm tra liên trường và ba truy vấn đến dịch vụ bên ngoài. Nếu email còn thiếu, việc gọi dịch vụ kiểm tra trạng thái email là vô ích. Nếu JSON không phân tích được, không thể tin cậy các phép kiểm tra kiểu và nghiệp vụ dựa trên đối tượng chưa được tạo.

Thứ tự hợp lý giúp:

- Tránh thực hiện phép kiểm tra phụ thuộc vào dữ liệu chưa hợp lệ.
- Giảm truy vấn cơ sở dữ liệu và lời gọi mạng không cần thiết.
- Ngăn lỗi dây chuyền hoặc thông báo sai nguyên nhân.
- Giữ kết quả validation dễ dự đoán.
- Tạo trải nghiệm sửa lỗi tốt hơn.
- Đặt kiểm tra bảo mật ở đúng ranh giới.

Một nguyên tắc hữu ích là **kiểm tra điều kiện nền tảng trước, kiểm tra phụ thuộc sau**. Trong các phép kiểm tra độc lập ở cùng một tầng, có thể tích lũy nhiều lỗi để người dùng xử lý cùng lúc.

## 3. Các tầng validation thường gặp

Không có một pipeline bắt buộc cho mọi ứng dụng, nhưng có thể chia validation thành các tầng sau:

| Tầng | Nội dung | Ví dụ |
|---|---|---|
| 1. Phân tích đầu vào | Xác định dữ liệu có thể đọc và giải mã không | JSON hợp lệ, encoding đúng |
| 2. Cấu trúc và schema | Kiểm tra trường, kiểu và cấu trúc bắt buộc | Trường email là chuỗi, items là mảng |
| 3. Từng trường | Kiểm tra giá trị độc lập | Email đúng cú pháp, tuổi trong khoảng |
| 4. Liên trường | Kiểm tra quan hệ giữa nhiều giá trị | Mật khẩu và xác nhận khớp |
| 5. Nghiệp vụ | Kiểm tra quy tắc của miền | Đơn hàng có thể được đặt ở trạng thái hiện tại |
| 6. Trạng thái bên ngoài | Đối chiếu dữ liệu hoặc quyền với hệ thống khác | Email chưa được đăng ký, hạn mức còn đủ |
| 7. Ràng buộc lưu trữ | Bảo đảm bất biến tại nơi ghi dữ liệu | Unique constraint, foreign key; transaction bảo vệ tính nguyên tử của thay đổi |

### 3.1. Phân tích cú pháp và schema

Nếu request gửi JSON không hợp lệ:

~~~json
{
  "email": "a@example.test",
  "age":
}
~~~

parser không thể tạo đối tượng request hoàn chỉnh. Đây là lỗi phân tích đầu vào. Hệ thống thường phải dừng pipeline ở đây và trả lỗi cú pháp hoặc cấu trúc, vì các bước sau chưa có dữ liệu đáng tin cậy để làm việc.

Nếu JSON hợp lệ nhưng trường age là chuỗi trong khi schema yêu cầu số nguyên, đó là lỗi kiểu hoặc schema. Tùy parser và framework, lỗi này có thể xảy ra ngay khi deserialize hoặc ở bước validation schema.

### 3.2. Kiểm tra từng trường

Kiểm tra từng trường không cần giá trị của trường khác:

- Email không được rỗng.
- Tuổi phải là số nguyên trong khoảng cho phép.
- Mã bưu chính phải khớp định dạng của thị trường hỗ trợ.
- Số lượng phải lớn hơn 0.

Những phép kiểm tra độc lập này thường có thể chạy cùng một lượt và tích lũy lỗi.

### 3.3. Kiểm tra liên trường

Kiểm tra liên trường (cross-field validation) cần nhiều giá trị:

- Ngày kết thúc phải sau ngày bắt đầu.
- Mật khẩu xác nhận phải khớp mật khẩu.
- Nếu bật TLS thì phải có certificate.
- Tổng các dòng hàng phải khớp tổng đơn hàng theo quy tắc làm tròn.

Chỉ nên chạy khi các trường đầu vào liên quan đã được parse và có kiểu phù hợp. Nếu ngày bắt đầu không hợp lệ, so sánh ngày kết thúc với ngày bắt đầu có thể tạo thêm một lỗi gây nhiễu.

### 3.4. Kiểm tra nghiệp vụ và bên ngoài

Một số điều kiện cần ngữ cảnh nghiệp vụ hoặc dữ liệu ngoài request:

- Tài khoản có quyền đặt hàng trong khu vực này không?
- Sản phẩm còn được phép bán không?
- Mã giảm giá còn hiệu lực không?
- Email đã được đăng ký chưa?
- Hạn mức tín dụng có đủ không?

Các kiểm tra này có thể tốn thời gian, cần truy cập mạng hoặc phụ thuộc trạng thái thay đổi. Nên chạy sau khi các điều kiện cục bộ cần thiết đã hợp lệ.

## 4. Biểu diễn thứ tự và phụ thuộc

Pipeline có thể được hình dung như đồ thị phụ thuộc:

~~~text
Parse request
     |
     v
Validate schema
     |
     v
Validate từng trường
     |
     v
Validate liên trường
     |
     v
Validate nghiệp vụ
     |
     v
Kiểm tra trạng thái bên ngoài
     |
     v
Thực hiện thao tác / lưu dữ liệu
~~~

Đây là thứ tự khái quát. Trong thực tế, một số kiểm tra có thể độc lập và chạy song song; một số kiểm tra bảo mật phải được thực hiện trước khi tiết lộ thông tin về tài nguyên.

Một kiểm tra nên khai báo hoặc thể hiện rõ:

- Dữ liệu đầu vào mà nó cần.
- Những kiểm tra tiên quyết.
- Chi phí ước lượng hoặc loại tài nguyên sử dụng.
- Có tác dụng phụ hay chỉ đọc.
- Có thể chạy song song với phép kiểm tra nào.
- Mức độ nghiêm trọng của lỗi nếu điều kiện không thỏa.

Khi phụ thuộc được thể hiện rõ, hệ thống dễ sắp xếp thứ tự hơn là gọi một chuỗi hàm validation rời rạc không có hợp đồng.

## 5. Dừng sớm (fail-fast)

Fail-fast là chiến lược dừng xử lý ngay khi gặp một lỗi khiến các bước tiếp theo không còn ý nghĩa hoặc không an toàn.

Ví dụ:

~~~java
if (request == null) {
    throw new IllegalArgumentException("Request không được null");
}

if (request.email() == null || request.email().isBlank()) {
    throw new IllegalArgumentException("Email là bắt buộc");
}

if (!isValidEmail(request.email())) {
    throw new IllegalArgumentException("Email không hợp lệ");
}

if (!accountService.canRegister(request.email())) {
    throw new RegistrationException("Không thể đăng ký email này");
}

accountService.register(request);
~~~

Mã trên minh họa cách dừng theo từng điều kiện. Khi email thiếu, chương trình không tiếp tục kiểm tra định dạng hoặc gọi accountService.

### 5.1. Khi fail-fast phù hợp

- Dữ liệu không thể parse hoặc không thể chuyển thành kiểu cần thiết.
- Một tiền điều kiện bắt buộc không được đáp ứng.
- Hành động tiếp theo có chi phí cao và phụ thuộc kết quả trước.
- Tiếp tục có thể gây tác dụng phụ hoặc tạo trạng thái không nhất quán.
- Hệ thống cần trả lỗi đầu tiên để dừng một pipeline tự động.
- Một kiểm tra bảo mật thất bại và không được phép tiết lộ thêm thông tin.

### 5.2. Ưu điểm và giới hạn

Ưu điểm:

- Dễ hiểu luồng điều khiển.
- Giảm công việc sau lỗi.
- Tránh gọi dịch vụ không cần thiết.
- Phù hợp với thao tác có tính tuần tự hoặc có rủi ro.

Giới hạn:

- Người dùng có thể phải gửi lại nhiều lần để sửa từng lỗi.
- Các lỗi độc lập bị che khuất cho đến lần chạy sau.
- Nếu lỗi đầu tiên không phải lỗi quan trọng nhất, thông tin trả về có thể chưa hữu ích.
- Chuỗi if/throw dài có thể làm quy tắc validation phân tán.

Fail-fast không có nghĩa luôn chỉ trả về một lỗi. Có thể dừng giữa các tầng nhưng tích lũy tất cả lỗi độc lập trong một tầng trước khi quyết định có đi tiếp hay không.

## 6. Tích lũy nhiều lỗi (collect-all)

Collect-all là chiến lược tiếp tục kiểm tra các điều kiện độc lập sau khi phát hiện lỗi, rồi trả về một danh sách lỗi trong cùng một lần xử lý.

Ví dụ form đăng ký có email, mật khẩu, tuổi và điều khoản. Nếu email sai định dạng và tuổi ngoài phạm vi, người dùng có thể sửa cả hai ngay mà không cần gửi form nhiều lần.

~~~text
Input
  |
  +--> Email validation ------> EMAIL_INVALID
  |
  +--> Password validation ---> PASSWORD_TOO_SHORT
  |
  +--> Age validation ---------> AGE_OUT_OF_RANGE
  |
  +--> Consent validation -----> CONSENT_REQUIRED
                 |
                 v
          Tổng hợp lỗi
                 |
                 v
          Trả về một response
~~~

### 6.1. Khi collect-all phù hợp

- Biểu mẫu có nhiều trường độc lập.
- Kiểm tra file cấu hình có nhiều khóa.
- Import hàng loạt cần báo lỗi theo từng dòng.
- Kiểm tra schema hoặc dữ liệu trước khi phát hành.
- Công cụ dòng lệnh cần báo nhiều lỗi trong một lần chạy.
- Người dùng cần một danh sách việc phải sửa.

### 6.2. Ưu điểm và giới hạn

Ưu điểm:

- Giảm số vòng gửi/sửa.
- Giúp người dùng thấy bức tranh đầy đủ hơn.
- Phù hợp với báo cáo kiểm tra và công cụ authoring.
- Có thể nhóm lỗi theo trường, dòng hoặc quy tắc.

Giới hạn:

- Có thể tốn nhiều CPU, truy vấn hoặc lời gọi mạng.
- Một lỗi ban đầu có thể gây ra nhiều lỗi thứ cấp.
- Kết quả có thể khó hiểu nếu không nhóm và ưu tiên.
- Một số lỗi không an toàn để tiết lộ cho người gọi.
- Danh sách lỗi quá dài có thể làm response lớn và khó xử lý.

Collect-all nên áp dụng cho các phép kiểm tra độc lập và có ý nghĩa. Không nên chạy mọi phép kiểm tra bằng mọi giá.

## 7. Kết hợp hai chiến lược bằng stage barrier

Một thiết kế thường hiệu quả là **tích lũy lỗi trong từng tầng, nhưng dừng trước tầng tiếp theo nếu tầng hiện tại thất bại**. Có thể gọi đây là stage barrier (ranh giới giữa các giai đoạn).

Ví dụ:

1. Parse request. Nếu parse thất bại thì dừng.
2. Kiểm tra tất cả trường độc lập. Gom các lỗi của tầng này.
3. Nếu có lỗi chặn, trả danh sách và dừng.
4. Kiểm tra quan hệ giữa các trường đã hợp lệ.
5. Nếu có lỗi, trả danh sách và dừng.
6. Gọi các kiểm tra nghiệp vụ hoặc bên ngoài cần thiết.
7. Chỉ thực hiện hành động khi mọi điều kiện bắt buộc đều đạt.

~~~text
Parse
  |
  +-- lỗi --> Dừng và trả lỗi parse
  |
  v
Kiểm tra độc lập các trường
  |
  +-- có lỗi --> Trả toàn bộ lỗi trường
  |
  v
Kiểm tra liên trường
  |
  +-- có lỗi --> Trả toàn bộ lỗi liên trường
  |
  v
Kiểm tra nghiệp vụ / bên ngoài
  |
  +-- có lỗi --> Trả lỗi nghiệp vụ
  |
  v
Thực hiện thao tác
~~~

Cách này cân bằng trải nghiệm người dùng với chi phí xử lý. Nó cũng làm rõ rằng một lỗi có thể ngăn một tầng khác chạy, nhưng không nhất thiết ngăn mọi kiểm tra trong cùng tầng.

## 8. Ví dụ: validation form đăng ký

Giả sử request:

~~~json
{
  "email": "not-an-email",
  "password": "123",
  "confirmPassword": "456",
  "age": 14,
  "acceptedTerms": false
}
~~~

Các quy tắc:

- Email bắt buộc và phải có cú pháp hợp lệ.
- Mật khẩu có ít nhất 12 ký tự.
- Mật khẩu xác nhận phải khớp.
- Tuổi tối thiểu là 18.
- Điều khoản phải được chấp thuận.
- Email chưa được tài khoản khác sử dụng.

Có thể chia:

**Tầng trường độc lập**

- Email có tồn tại và đúng cú pháp không?
- Mật khẩu có đạt độ dài không?
- Tuổi có hợp lệ không?
- Điều khoản có được chấp thuận không?

**Tầng liên trường**

- Mật khẩu và xác nhận có khớp không? Chỉ kiểm tra nếu cả hai giá trị đã hiện diện và mật khẩu đủ điều kiện cơ bản.

**Tầng bên ngoài**

- Email đã được sử dụng chưa? Chỉ truy vấn sau khi email có định dạng hợp lệ và request vượt qua các điều kiện cần thiết.

Response tích lũy lỗi trường có thể là:

~~~json
{
  "errors": [
    {
      "path": "email",
      "code": "EMAIL_INVALID",
      "message": "Email không đúng định dạng."
    },
    {
      "path": "password",
      "code": "PASSWORD_TOO_SHORT",
      "message": "Mật khẩu phải có ít nhất 12 ký tự."
    },
    {
      "path": "age",
      "code": "AGE_BELOW_MINIMUM",
      "message": "Bạn phải đủ 18 tuổi."
    },
    {
      "path": "acceptedTerms",
      "code": "TERMS_REQUIRED",
      "message": "Bạn cần chấp thuận điều khoản."
    }
  ]
}
~~~

Ví dụ không trả lỗi xác nhận mật khẩu ở tầng liên trường vì mật khẩu gốc chưa đạt kiểm tra độ dài. Đây là lựa chọn nhằm tránh thêm lỗi thứ cấp. Một sản phẩm khác có thể quyết định vẫn báo cả hai lỗi nếu người dùng được lợi từ thông tin đó; quy tắc phải nhất quán và được kiểm thử.

## 9. Mô hình lỗi có cấu trúc

Không nên chỉ trả về một chuỗi văn bản tự do. Một lỗi validation có thể chứa:

| Trường | Mục đích |
|---|---|
| path | Vị trí trường hoặc đối tượng có lỗi |
| code | Mã lỗi ổn định cho máy xử lý |
| message | Mô tả dành cho người đọc |
| severity | Mức độ như error hoặc warning |
| source | Tầng hoặc quy tắc phát hiện lỗi |
| rejected value | Giá trị bị từ chối, chỉ dùng khi an toàn |

Ví dụ:

~~~json
{
  "path": "database.pool.maximumSize",
  "code": "POOL_SIZE_OUT_OF_RANGE",
  "message": "Số kết nối tối đa phải nằm trong khoảng cho phép.",
  "severity": "ERROR",
  "source": "CROSS_FIELD"
}
~~~

### 9.1. Mã lỗi ổn định, thông báo có thể thay đổi

Client có thể dựa vào code để hiển thị đúng trường, phân loại lỗi hoặc chọn hành động tiếp theo. Message có thể được bản địa hóa hoặc thay đổi câu chữ mà không làm hỏng tích hợp.

Không nên bắt client phân tích nội dung message để xác định loại lỗi.

### 9.2. Đường dẫn lỗi

Với đối tượng lồng nhau, path nên chỉ rõ vị trí:

~~~text
items[2].quantity
users[4].email
database.pool.maximumSize
~~~

Đường dẫn rõ giúp giao diện đánh dấu đúng input hoặc công cụ import chỉ đúng dòng và cột.

### 9.3. Không làm lộ dữ liệu nhạy cảm

Không nên đưa password, token, private key hoặc toàn bộ payload vào lỗi. Ngay cả rejected value cũng có thể chứa dữ liệu nhạy cảm. Chỉ lưu giá trị nếu cần thiết, an toàn và đã được giới hạn hoặc che.

## 10. Ví dụ triển khai bằng Java

Ví dụ sau dùng record của Java 16 trở lên để giữ dữ liệu request và lỗi. Ý tưởng có thể chuyển sang class thông thường nếu dự án dùng phiên bản Java cũ hơn.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.regex.Pattern;

record RegistrationInput(
    String email,
    String password,
    String confirmPassword,
    Integer age,
    Boolean acceptedTerms
) {}

record ValidationError(
    String path,
    String code,
    String message
) {}

class RegistrationValidator {
    private static final Pattern EMAIL_PATTERN =
        Pattern.compile("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$");

    List<ValidationError> validateLocal(RegistrationInput input) {
        List<ValidationError> errors = new ArrayList<>();

        if (input == null) {
            errors.add(new ValidationError(
                "$", "REQUEST_REQUIRED", "Request là bắt buộc."
            ));
            return List.copyOf(errors);
        }

        if (input.email() == null || input.email().isBlank()) {
            errors.add(new ValidationError(
                "email", "EMAIL_REQUIRED", "Email là bắt buộc."
            ));
        } else if (!EMAIL_PATTERN.matcher(input.email()).matches()) {
            errors.add(new ValidationError(
                "email", "EMAIL_INVALID", "Email không hợp lệ."
            ));
        }

        if (input.password() == null || input.password().isBlank()) {
            errors.add(new ValidationError(
                "password", "PASSWORD_REQUIRED",
                "Mật khẩu là bắt buộc."
            ));
        } else if (input.password().length() < 12) {
            errors.add(new ValidationError(
                "password", "PASSWORD_TOO_SHORT",
                "Mật khẩu phải có ít nhất 12 ký tự."
            ));
        }

        if (input.age() == null) {
            errors.add(new ValidationError(
                "age", "AGE_REQUIRED", "Tuổi là bắt buộc."
            ));
        } else if (input.age() < 18 || input.age() > 120) {
            errors.add(new ValidationError(
                "age", "AGE_OUT_OF_RANGE",
                "Tuổi phải nằm trong khoảng 18 đến 120."
            ));
        }

        if (!Boolean.TRUE.equals(input.acceptedTerms())) {
            errors.add(new ValidationError(
                "acceptedTerms", "TERMS_REQUIRED",
                "Bạn cần chấp thuận điều khoản."
            ));
        }

        return List.copyOf(errors);
    }

    List<ValidationError> validateRelationships(
        RegistrationInput input
    ) {
        List<ValidationError> errors = new ArrayList<>();
        boolean passwordUsable =
            input.password() != null && input.password().length() >= 12;
        boolean confirmationPresent =
            input.confirmPassword() != null
                && !input.confirmPassword().isBlank();

        if (passwordUsable && !confirmationPresent) {
            errors.add(new ValidationError(
                "confirmPassword", "CONFIRM_PASSWORD_REQUIRED",
                "Bạn cần nhập lại mật khẩu."
            ));
        } else if (passwordUsable
                && !Objects.equals(
                    input.password(), input.confirmPassword()
                )) {
            errors.add(new ValidationError(
                "confirmPassword", "PASSWORD_MISMATCH",
                "Mật khẩu xác nhận không khớp."
            ));
        }

        return List.copyOf(errors);
    }
}
~~~

Ở đây, phương thức validateLocal kiểm tra các trường độc lập và trả về toàn bộ lỗi của tầng. Phương thức validateRelationships được gọi sau khi tầng cục bộ đã thành công; nó chỉ so sánh mật khẩu khi mật khẩu đạt yêu cầu cơ bản và xác nhận đã có giá trị. Nếu mật khẩu đủ điều kiện nhưng trường xác nhận bị thiếu, phương thức trả lỗi bắt buộc riêng. Việc tách phương thức làm rõ tầng nào chịu trách nhiệm cho quy tắc nào.

Một service điều phối có thể áp dụng stage barrier:

~~~java
List<ValidationError> errors = validator.validateLocal(input);
if (!errors.isEmpty()) {
    return errors;
}

errors = validator.validateRelationships(input);
if (!errors.isEmpty()) {
    return errors;
}

// Chỉ gọi repository hoặc dịch vụ bên ngoài sau các tầng cục bộ.
if (accountRepository.existsByEmail(normalizeEmail(input.email()))) {
    return List.of(new ValidationError(
        "email", "EMAIL_ALREADY_USED",
        "Email không thể được sử dụng để đăng ký."
    ));
}

accountService.register(input);
return List.of();
~~~

Đoạn điều phối là mã minh họa; các kiểu trả về và dependency cần được định nghĩa trong ứng dụng. Quan trọng là thứ tự: kiểm tra cục bộ trước, kiểm tra liên trường sau, truy vấn trạng thái bên ngoài tiếp theo, rồi mới thực hiện thao tác tạo tài khoản.

### 10.1. Lưu ý về ví dụ email

Biểu thức chính quy ở trên chỉ là kiểm tra cú pháp đơn giản để minh họa pipeline. Nó không chứng minh địa chỉ email tồn tại, nhận được thư hoặc tuân thủ mọi trường hợp trong tiêu chuẩn email. Nếu nghiệp vụ cần xác nhận quyền sở hữu địa chỉ, phải dùng quy trình gửi liên kết hoặc mã xác minh.

## 11. Fail-fast và collect-all ở cấp biểu thức

Ngôn ngữ lập trình cũng có cơ chế đánh giá ngắn mạch (short-circuit evaluation). Ví dụ trong Java:

~~~java
if (request != null
        && request.email() != null
        && isValidEmail(request.email())) {
    // Có thể tiếp tục xử lý email.
}
~~~

Toán tử && không đánh giá vế sau nếu vế trước là false. Điều này phù hợp khi phép kiểm tra sau phụ thuộc vào kết quả trước hoặc có thể gây lỗi nếu dữ liệu null.

Ngược lại, nếu viết:

~~~java
boolean valid = checkEmail(input)
    & checkAge(input)
    & checkConsent(input);
~~~

toán tử & trên Boolean đánh giá cả hai vế; nó không có short-circuit như &&. Tuy nhiên, không nên dùng mẹo này để tích lũy lỗi nếu các hàm chỉ trả Boolean mà không cung cấp thông tin lỗi có cấu trúc.

Một bộ validation collect-all nên gọi từng validator độc lập và nối danh sách lỗi:

~~~java
List<ValidationError> errors = new ArrayList<>();
errors.addAll(validateEmail(input));
errors.addAll(validateAge(input));
errors.addAll(validateConsent(input));
~~~

Cách này thể hiện rõ ý định hơn việc dựa vào tác dụng phụ hoặc toán tử Boolean.

## 12. Kiểm tra độc lập và kiểm tra phụ thuộc

Trước khi chạy song song hoặc tích lũy lỗi, cần phân loại các phép kiểm tra:

**Độc lập:** kết quả của phép kiểm tra này không cần kết quả của phép kiểm tra khác. Ví dụ kiểm tra email có rỗng và tuổi có nằm trong khoảng.

**Phụ thuộc:** cần dữ liệu hoặc kết quả trước đó. Ví dụ so sánh ngày kết thúc với ngày bắt đầu, nhưng chỉ khi cả hai đã parse thành công.

**Có tác dụng phụ hoặc trạng thái thay đổi:** ví dụ đặt chỗ, giữ tồn kho hoặc trừ hạn mức. Đây không còn là validation thuần và cần xử lý giao dịch, idempotency hoặc cơ chế bù trừ.

Một validator tốt nên càng thuần (pure) càng tốt:

- Cùng đầu vào tạo cùng kết quả.
- Không ghi dữ liệu.
- Không gửi email hoặc tạo giao dịch.
- Không thay đổi trạng thái dùng chung.
- Có thể chạy lặp để kiểm thử.

Các kiểm tra phụ thuộc bên ngoài nên được tách rõ khỏi kiểm tra cấu trúc và kiểm tra giá trị cục bộ.

## 13. Sắp xếp theo chi phí và xác suất phát hiện lỗi

Trong cùng một tầng, nếu các phép kiểm tra độc lập, thứ tự có thể được tối ưu theo chi phí và giá trị phát hiện lỗi.

Ví dụ:

| Phép kiểm tra | Chi phí tương đối | Nên chạy |
|---|---|---|
| Kiểm tra null/rỗng | Rất thấp | Sớm |
| Parse số và kiểm tra giới hạn | Thấp | Sớm |
| Regex hoặc định dạng cục bộ | Thấp đến vừa | Trước kiểm tra mạng |
| Kiểm tra liên trường | Thấp đến vừa | Sau khi parse các trường liên quan |
| Truy vấn database | Cao hơn | Sau kiểm tra cục bộ |
| Gọi dịch vụ ngoài | Cao và có thể không ổn định | Khi thực sự cần |

Nếu mục tiêu là fail-fast, có thể ưu tiên phép kiểm tra rẻ và có khả năng phát hiện lỗi cao. Nhưng không nên sắp xếp chỉ theo chi phí nếu có phụ thuộc hoặc yêu cầu bảo mật.

Với collect-all, các phép kiểm tra độc lập có thể chạy cùng một tầng. Nếu chạy song song, cần tổng hợp kết quả theo thứ tự ổn định để response không thay đổi ngẫu nhiên giữa các lần chạy.

## 14. Kiểm tra bảo mật và tránh tiết lộ thông tin

Thứ tự validation có thể ảnh hưởng đến những gì người gọi suy ra từ response.

Ví dụ API tra cứu tài khoản không nên trả thông báo quá chi tiết cho người chưa được xác thực, vì có thể giúp dò xem một email hoặc tên người dùng có tồn tại hay không.

Một quy trình có thể cần:

1. Kiểm tra request đủ cấu trúc để xử lý.
2. Xác thực danh tính.
3. Kiểm tra quyền truy cập đối với thao tác hoặc tài nguyên.
4. Chỉ sau đó mới trả thông tin chi tiết mà người gọi được phép biết.

Trong một số API công khai, trả lỗi định dạng trước xác thực là chấp nhận được; trong API khác, chính sách bảo mật có thể yêu cầu phản hồi thống nhất. Không có thứ tự duy nhất phù hợp mọi hệ thống.

Ngoài ra:

- Không trả lại secret hoặc token trong rejected value.
- Không cho biết tài khoản tồn tại hay không nếu chính sách chống enumeration yêu cầu che giấu.
- Giới hạn kích thước request trước khi parse sâu để giảm nguy cơ tiêu thụ tài nguyên.
- Giới hạn số lỗi được trả về với payload lớn.
- Không dùng thông báo validation làm kênh tiết lộ stack trace hoặc chi tiết nội bộ.

## 15. Kiểm tra bên ngoài không thay thế ràng buộc cuối cùng

Giả sử ứng dụng kiểm tra email chưa tồn tại:

1. Request A truy vấn database và thấy email chưa được dùng.
2. Request B cũng truy vấn và thấy email chưa được dùng.
3. Cả hai cùng cố tạo tài khoản.

Nếu chỉ dựa vào bước validation đọc trước, cả hai request đều có thể vượt qua. Đây là race condition.

Ràng buộc unique trong database mới là cơ chế cuối cùng bảo đảm không có hai bản ghi trùng email. Validation truy vấn trước chỉ cải thiện thông báo; nó không thay thế constraint tại nơi lưu dữ liệu.

Tương tự:

- Kiểm tra tồn kho trước không bảo đảm hàng vẫn còn lúc trừ kho.
- Kiểm tra hạn mức trước không bảo đảm hạn mức chưa bị giao dịch khác sử dụng.
- Kiểm tra trạng thái đơn hàng trước không thay thế cập nhật có điều kiện hoặc transaction.

Khi dữ liệu có thể thay đổi đồng thời, cần dùng transaction, locking, compare-and-set hoặc constraint phù hợp. Sau khi thao tác ghi, vẫn phải xử lý xung đột có thể phát sinh.

## 16. Tích lũy lỗi trong import hàng loạt

Với file chứa hàng nghìn dòng, dừng ở lỗi đầu tiên thường không hữu ích. Người dùng cần biết dòng nào sai và có thể sửa nhiều dòng trong một lần.

Ví dụ:

~~~text
row 2: email không hợp lệ
row 5: tuổi ngoài phạm vi
row 8: thiếu mã khách hàng
row 8: ngày kết thúc trước ngày bắt đầu
~~~

Có thể xử lý theo từng dòng:

- Parse file và xác định vị trí dòng/cột.
- Validate độc lập từng trường trong dòng.
- Validate liên trường nếu dữ liệu liên quan đã hợp lệ.
- Tích lũy lỗi của dòng.
- Chuyển sang dòng tiếp theo nếu không có lỗi cấu trúc khiến parser mất đồng bộ.
- Giới hạn số lỗi và kích thước báo cáo.

Không phải lỗi parse nào cũng cho phép tiếp tục. Nếu dấu phân cách hoặc encoding bị hỏng khiến không xác định được ranh giới dòng/cột, cần dừng hoặc dùng chiến lược phục hồi có quy tắc rõ ràng.

### 16.1. Giới hạn số lỗi

Với file rất lớn, trả hàng triệu lỗi có thể làm cạn bộ nhớ hoặc tạo response quá lớn. Có thể:

- Giới hạn tối đa N lỗi.
- Báo tổng số dòng đã kiểm tra.
- Báo số dòng hợp lệ và không hợp lệ.
- Ghi lỗi chi tiết vào file kết quả có phân trang.
- Đưa ra cờ truncated khi đã đạt giới hạn báo cáo.

Giới hạn báo cáo không đồng nghĩa dừng kiểm tra. Hệ thống cần nói rõ đã ngừng thu thập lỗi hay vẫn kiểm tra toàn bộ nhưng chỉ trả một phần kết quả.

## 17. Warning, error và mức độ nghiêm trọng

Không phải mọi điều kiện không lý tưởng đều phải chặn thao tác.

- **Error:** vi phạm hợp đồng bắt buộc, không được tiếp tục.
- **Warning:** có thể tiếp tục nhưng người vận hành nên xem xét.
- **Info:** thông tin bổ sung, không biểu thị vi phạm.

Ví dụ file cấu hình:

- Port nằm ngoài phạm vi hợp lệ: error.
- Timeout hợp lệ nhưng cao hơn khuyến nghị: warning.
- Một khóa tùy chọn đang dùng default: info.

Chính sách cần quy định warning có làm pipeline thất bại hay không. Một số hệ thống CI cho phép đặt ngưỡng để warning trở thành lỗi khi cần.

## 18. Kết quả validation và trạng thái thao tác

Nên phân biệt:

- Validation thất bại: dữ liệu không thỏa hợp đồng.
- Validation thành công: dữ liệu đã vượt các kiểm tra được thực hiện.
- Thao tác thất bại sau validation: ví dụ database mất kết nối hoặc transaction bị conflict.
- Thao tác thành công: hậu điều kiện đã được bảo đảm theo hợp đồng.

Validation thành công không bảo đảm thao tác sẽ thành công. Trạng thái bên ngoài có thể thay đổi sau lúc kiểm tra, mạng có thể lỗi hoặc một ràng buộc ở tầng lưu trữ có thể từ chối ghi.

Vì vậy, API nên phân biệt lỗi đầu vào với lỗi xung đột trạng thái, lỗi quyền và lỗi hạ tầng. Điều này giúp client biết nên sửa request, thử lại hay yêu cầu người dùng thực hiện hành động khác.

## 19. Kiểm thử thứ tự và chính sách dừng

Không chỉ kiểm thử từng validator riêng lẻ. Cần kiểm thử cả cách điều phối.

### 19.1. Kiểm thử tích lũy lỗi

Cho nhiều trường độc lập sai cùng lúc. Xác minh tất cả lỗi dự kiến xuất hiện, mỗi lỗi có path và code đúng.

### 19.2. Kiểm thử stage barrier

Cho tầng trường có lỗi. Xác minh validator liên trường và repository không được gọi. Điều này kiểm tra hệ thống thực sự dừng ở ranh giới đã thiết kế.

### 19.3. Kiểm thử phụ thuộc

Cho ngày bắt đầu không parse được. Xác minh phép so sánh ngày kết thúc không tạo thêm lỗi giả.

### 19.4. Kiểm thử thứ tự

Dùng mock hoặc spy để xác minh:

- Parser chạy trước validator.
- Validator cục bộ chạy trước truy vấn bên ngoài.
- Không có lời gọi ghi dữ liệu khi validation thất bại.
- Các phép kiểm tra song song không làm thay đổi thứ tự lỗi trả về nếu hợp đồng yêu cầu thứ tự ổn định.

### 19.5. Kiểm thử cạnh tranh

Tạo hai request đồng thời cùng sử dụng một tài nguyên duy nhất. Xác minh constraint hoặc transaction tại nơi ghi dữ liệu bảo đảm chỉ một thao tác thành công theo quy tắc.

### 19.6. Kiểm thử giới hạn và bảo mật

Thử payload rất lớn, quá nhiều lỗi, secret sai, người gọi không có quyền và dữ liệu có ký tự đặc biệt. Xác minh hệ thống không rò rỉ thông tin hoặc tiêu thụ tài nguyên vượt giới hạn.

## 20. Các lỗi thiết kế thường gặp

**Dừng ngay sau mọi lỗi nhỏ.** Người dùng phải sửa từng trường qua nhiều lần gửi dù các lỗi hoàn toàn độc lập.

**Luôn chạy mọi validator.** Hệ thống gọi database hoặc dịch vụ ngoài ngay cả khi dữ liệu đầu vào không thể sử dụng.

**Kiểm tra liên trường khi dữ liệu chưa hợp lệ.** Điều này tạo ra lỗi thứ cấp khó hiểu.

**Gộp mọi lỗi thành một chuỗi.** Client không thể đánh dấu đúng trường hoặc xử lý lỗi theo code.

**Chỉ kiểm tra uniqueness trước khi ghi.** Request đồng thời vẫn có thể tạo dữ liệu trùng nếu database không có constraint.

**Đưa tác dụng phụ vào validator.** Chạy lại validation có thể gửi email, giữ chỗ hoặc thay đổi dữ liệu nhiều lần.

**Trả rejected value không lọc.** Response hoặc log có thể làm lộ mật khẩu và token.

**Không giới hạn số lỗi.** Một file lớn hoặc payload độc hại có thể tạo response quá lớn.

**Phụ thuộc thứ tự thực thi ngẫu nhiên.** Khi chạy song song, danh sách lỗi có thể thay đổi giữa các lần chạy và gây khó kiểm thử.

**Đồng nhất validation pass với thao tác thành công.** Trạng thái có thể thay đổi sau khi kiểm tra; cần xử lý lỗi tại nơi thực hiện giao dịch.

## 21. Quy trình thiết kế validation

Một quy trình thực tế có thể đi theo các bước:

1. Xác định hợp đồng đầu vào, đầu ra, tiền điều kiện, hậu điều kiện và bất biến.
2. Chia quy tắc thành parse, schema, trường, liên trường, nghiệp vụ và trạng thái bên ngoài.
3. Ghi rõ dữ liệu phụ thuộc và thứ tự tiên quyết của từng validator.
4. Phân loại phép kiểm tra độc lập, phụ thuộc, tốn kém và có tác dụng phụ.
5. Chọn fail-fast, collect-all hoặc stage barrier cho từng tầng.
6. Định nghĩa cấu trúc lỗi với path, code, message và severity.
7. Quy định giới hạn số lỗi, cách sắp xếp và cách che dữ liệu nhạy cảm.
8. Đặt kiểm tra bảo mật ở đúng ranh giới, tránh tiết lộ thông tin.
9. Dùng transaction và constraint tại nơi ghi dữ liệu cho bất biến cạnh tranh.
10. Kiểm thử cả validator riêng lẻ, thứ tự điều phối và hành vi khi lỗi.

## 22. Kết luận

Thứ tự validation nên phản ánh phụ thuộc giữa các điều kiện, chi phí thực hiện và yêu cầu bảo mật. Fail-fast phù hợp khi dữ liệu không thể tiếp tục xử lý hoặc hành động tiếp theo không an toàn. Collect-all hữu ích khi nhiều quy tắc độc lập có thể được kiểm tra cùng lúc và người dùng cần sửa nhiều lỗi trong một lần.

Stage barrier kết hợp hai cách: tích lũy lỗi trong từng tầng, nhưng dừng trước tầng tiếp theo khi điều kiện tiên quyết chưa đạt. Kết quả validation nên có cấu trúc ổn định, không làm lộ dữ liệu nhạy cảm và phân biệt rõ lỗi đầu vào với lỗi khi thực hiện thao tác. Với dữ liệu có thể thay đổi đồng thời, kiểm tra trước không thay thế transaction hoặc constraint tại nơi ghi. Khi hợp đồng, thứ tự và chính sách dừng được mô tả rõ, hệ thống dễ kiểm thử, dễ giải thích và đáng tin cậy hơn.
