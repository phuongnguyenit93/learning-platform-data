# Ràng buộc nhiều trường và điều kiện phụ thuộc trạng thái

Một trường dữ liệu có thể hợp lệ khi đứng riêng nhưng làm cho toàn bộ đối tượng trở nên không hợp lệ khi kết hợp với trường khác. Ngày kết thúc có thể đúng định dạng nhưng lại sớm hơn ngày bắt đầu. Địa chỉ giao hàng có thể là chuỗi hợp lệ nhưng bị thiếu khi phương thức nhận hàng là giao tận nơi. Một đơn hàng có thể chứa đủ thông tin để lưu ở trạng thái nháp nhưng chưa đủ điều kiện để chuyển sang trạng thái đã xác nhận.

Đây là các **ràng buộc nhiều trường (cross-field constraints)** và **điều kiện phụ thuộc trạng thái (state-dependent constraints)**. Chúng mô tả quan hệ giữa nhiều giá trị hoặc điều kiện phải đúng tại một trạng thái hay thời điểm chuyển trạng thái. Việc khai báo các quan hệ này giúp quy tắc nghiệp vụ rõ ràng, nhất quán và có thể kiểm thử.

Điểm cần phân biệt là một invariant mô tả điều luôn phải đúng đối với một đối tượng ở trạng thái hợp lệ; một transition guard mô tả điều kiện để một hành động được phép chuyển đối tượng từ trạng thái hiện tại sang trạng thái mới. Hai loại quy tắc liên quan nhưng không thể thay thế nhau.

## 1. Ràng buộc một trường và ràng buộc nhiều trường

Ràng buộc một trường kiểm tra một giá trị độc lập:

- Email có đúng định dạng mà hệ thống chấp nhận không?
- Số lượng có lớn hơn 0 không?
- Mã đơn hàng có đúng mẫu không?
- Trạng thái có thuộc tập giá trị được phép không?

Ràng buộc nhiều trường kiểm tra quan hệ giữa hai hoặc nhiều giá trị:

- Ngày kết thúc phải lớn hơn hoặc bằng ngày bắt đầu.
- Nếu phương thức nhận hàng là DELIVERY, phải có địa chỉ giao hàng.
- Nếu phương thức thanh toán là CARD, phải có token thanh toán.
- Giảm giá không được lớn hơn giá trị trước giảm.
- Nếu tài khoản ở trạng thái LOCKED, không được cho phép đăng nhập.

Ví dụ, cả hai ngày đều có thể parse thành LocalDate, nhưng cặp ngày vẫn không hợp lệ:

~~~java
LocalDate startDate = LocalDate.of(2026, 12, 12);
LocalDate endDate   = LocalDate.of(2026, 12, 10);

boolean startIsValid = startDate != null;
boolean endIsValid = endDate != null;
boolean rangeIsValid = !endDate.isBefore(startDate); // false
~~~

Kiểm tra từng trường riêng lẻ không phát hiện được lỗi thứ tự. Quy tắc cần nhận cả hai giá trị và đánh giá quan hệ giữa chúng.

## 2. Invariant, điều kiện có điều kiện và transition guard

Có thể chia quy tắc thành ba nhóm để dễ thiết kế:

| Nhóm | Câu hỏi | Ví dụ |
|---|---|---|
| Field constraint | Một trường có giá trị hợp lệ không? | quantity > 0. |
| Cross-field invariant | Các trường có nhất quán với nhau không? | endDate >= startDate; DELIVERY thì cần địa chỉ. |
| State/transition constraint | Quy tắc có đúng với trạng thái hiện tại và hành động sắp thực hiện không? | Chỉ SUBMITTED mới được chuyển sang APPROVED. |

### Invariant của đối tượng

Invariant phải đúng mỗi khi đối tượng được xem là hợp lệ. Ví dụ, một khoảng thời gian đã được tạo phải có ngày kết thúc không sớm hơn ngày bắt đầu. Invariant không phụ thuộc vào việc đối tượng được tạo qua màn hình, API hay batch job.

### Điều kiện có điều kiện

Một trường chỉ bắt buộc khi điều kiện khác đúng:

~~~text
fulfillmentMode = DELIVERY
    => deliveryAddress phải có nội dung

paymentMethod = CARD
    => paymentToken phải tồn tại
~~~

Đây là implication: nếu điều kiện bên trái đúng thì điều kiện bên phải phải đúng. Khi điều kiện không đúng, trường phụ thuộc có thể không cần thiết hoặc có thể bị cấm, tùy hợp đồng nghiệp vụ.

### Transition guard

Một đối tượng có thể hợp lệ ở trạng thái DRAFT dù chưa có dòng hàng. Nhưng lệnh SUBMIT chỉ được chấp nhận nếu đơn có ít nhất một dòng hàng, khách hàng đã được xác định và thông tin giao nhận đầy đủ.

Guard kiểm tra hành động chuyển trạng thái dựa trên trạng thái hiện tại, dữ liệu hiện có và ngữ cảnh lệnh. Nó không đơn giản là một phép kiểm tra field.

## 3. Mô hình hóa quan hệ giữa nhiều trường

Trước khi viết code hoặc schema, hãy diễn đạt quy tắc bằng câu điều kiện rõ ràng. Ví dụ hợp đồng đặt hàng:

| Điều kiện | Ràng buộc |
|---|---|
| Mọi đơn hàng | customerId phải có; danh sách dòng hàng không chứa số lượng âm. |
| fulfillmentMode = DELIVERY | Phải có địa chỉ giao hàng không rỗng. |
| fulfillmentMode = PICKUP | Phải có điểm nhận hàng; địa chỉ giao hàng không được dùng làm địa điểm nhận. |
| paymentMethod = CARD | Phải có payment token; không lưu số thẻ thô. |
| paymentMethod = CASH_ON_DELIVERY | Không yêu cầu token thanh toán trước. |
| endDate được cung cấp | Phải có startDate và endDate >= startDate. |
| Chuyển DRAFT → SUBMITTED | Đơn phải có ít nhất một dòng hàng và tổng tiền phải lớn hơn 0. |
| Chuyển SUBMITTED → CANCELLED | Phải thỏa chính sách hủy và lưu lý do nếu nghiệp vụ yêu cầu. |

Viết quy tắc thành bảng giúp phát hiện trường hợp chưa được định nghĩa: nếu fulfillmentMode bị thiếu thì xử lý thế nào? Nếu đơn ở trạng thái DRAFT không có địa chỉ thì có hợp lệ không? Nếu đơn đã thanh toán thì có cho phép sửa dòng hàng không?

Không nên vội viết một biểu thức Boolean dài. Trước tiên hãy xác định miền giá trị, điều kiện kích hoạt, ngoại lệ và trạng thái mà quy tắc áp dụng.

## 4. Ràng buộc nhiều trường trong JSON Schema

JSON Schema có thể biểu diễn một số điều kiện phụ thuộc trường bằng if, then và else. Ví dụ, địa chỉ chỉ bắt buộc khi phương thức nhận hàng là DELIVERY:

~~~json
{
  "type": "object",
  "properties": {
    "fulfillmentMode": {
      "enum": ["PICKUP", "DELIVERY"]
    },
    "deliveryAddress": {
      "type": "string",
      "minLength": 1
    }
  },
  "required": ["fulfillmentMode"],
  "if": {
    "properties": {
      "fulfillmentMode": {
        "const": "DELIVERY"
      }
    },
    "required": ["fulfillmentMode"]
  },
  "then": {
    "required": ["deliveryAddress"]
  }
}
~~~

Ý nghĩa:

- if kiểm tra điều kiện fulfillmentMode bằng DELIVERY.
- then yêu cầu có trường deliveryAddress khi điều kiện đúng.
- Nếu điều kiện không đúng, then không áp dụng.

minLength: 1 từ chối chuỗi rỗng, nhưng không tự loại bỏ chuỗi chỉ có khoảng trắng. Nếu hợp đồng yêu cầu địa chỉ phải có nội dung sau khi trim, cần bước chuẩn hóa hoặc validation bổ sung. JSON Schema kiểm tra cấu trúc dữ liệu; nó không tự gọi dịch vụ địa chỉ hoặc xác minh địa chỉ có tồn tại ngoài đời.

Có thể mô tả điều kiện ngược bằng else, hoặc kết hợp allOf, anyOf, oneOf, not và dependentRequired tùy quan hệ. Cần chú ý dependentRequired chỉ yêu cầu một số thuộc tính khác khi một thuộc tính xuất hiện; nó không phải phép thay thế tổng quát cho mọi điều kiện logic.

## 5. Ràng buộc nhiều trường trong Java Bean Validation

Với Jakarta Bean Validation, các annotation như NotNull, Positive, Size phù hợp với quy tắc một trường. Với quan hệ giữa nhiều trường, có thể dùng method constraint hoặc class-level custom constraint.

Ví dụ dùng AssertTrue để kiểm tra khoảng ngày:

~~~java
public class BookingRequest {
    @NotNull
    private LocalDate startDate;

    @NotNull
    private LocalDate endDate;

    @AssertTrue(message = "Ngày kết thúc phải từ ngày bắt đầu trở đi")
    public boolean isDateRangeValid() {
        // NotNull chịu trách nhiệm báo lỗi khi một ngày bị thiếu.
        if (startDate == null || endDate == null) {
            return true;
        }
        return !endDate.isBefore(startDate);
    }
}
~~~

Hai annotation NotNull xử lý việc thiếu ngày; AssertTrue xử lý quan hệ thứ tự. Trả true khi một trong hai ngày null tránh tạo thêm lỗi thứ tự gây nhiễu trong khi lỗi bắt buộc đã được báo riêng.

### Điều kiện có điều kiện

~~~java
public class OrderRequest {
    @NotNull
    private FulfillmentMode fulfillmentMode;

    private String deliveryAddress;

    @AssertTrue(message = "Đơn giao tận nơi phải có địa chỉ giao hàng")
    public boolean isDeliveryAddressValid() {
        return fulfillmentMode != FulfillmentMode.DELIVERY
            || (deliveryAddress != null
                && !deliveryAddress.isBlank());
    }
}
~~~

Khi fulfillmentMode là DELIVERY, địa chỉ phải khác null và không chỉ chứa khoảng trắng. Với PICKUP, điều kiện này không bắt buộc địa chỉ giao hàng.

Trong API thực tế, một class-level custom constraint thường phù hợp hơn khi cần:

- Gắn lỗi vào đúng property deliveryAddress.
- Trả mã lỗi ổn định cho client.
- Kiểm tra nhiều nhánh điều kiện.
- Tái sử dụng cùng quy tắc trên nhiều DTO.
- Tùy biến message và nhóm validation.

Method constraint với AssertTrue ngắn gọn, nhưng đường dẫn lỗi mặc định có thể gắn với tên method thay vì trường cụ thể. Custom validator có thể tạo ConstraintViolation với property path rõ hơn.

## 6. Ràng buộc ở tầng cơ sở dữ liệu

Validation ở ứng dụng giúp phản hồi sớm và đưa ra lỗi dễ hiểu. Cơ sở dữ liệu vẫn cần bảo vệ invariant quan trọng để các đường ghi khác nhau không lưu dữ liệu sai.

Ví dụ khoảng ngày với hai trường bắt buộc:

~~~sql
CREATE TABLE booking (
    id         BIGINT PRIMARY KEY,
    start_date DATE NOT NULL,
    end_date   DATE NOT NULL,
    CONSTRAINT booking_date_range
        CHECK (end_date >= start_date)
);
~~~

Ví dụ địa chỉ bắt buộc theo phương thức nhận hàng:

~~~sql
CREATE TABLE orders (
    id               BIGINT PRIMARY KEY,
    fulfillment_mode VARCHAR(20) NOT NULL,
    delivery_address TEXT,
    CONSTRAINT delivery_address_required
        CHECK (
            fulfillment_mode <> 'DELIVERY'
            OR (
                delivery_address IS NOT NULL
                AND length(trim(delivery_address)) > 0
            )
        )
);
~~~

fulfillment_mode là NOT NULL, nên điều kiện CHECK không bị bỏ qua do giá trị unknown. Trong SQL, CHECK thường chấp nhận biểu thức cho kết quả TRUE hoặc UNKNOWN; vì vậy cần hiểu ba giá trị logic của NULL khi thiết kế ràng buộc.

Nếu cả hai ngày có thể cùng vắng mặt nhưng không được chỉ có một ngày, có thể dùng:

~~~sql
CHECK (
    (start_date IS NULL AND end_date IS NULL)
    OR
    (
        start_date IS NOT NULL
        AND end_date IS NOT NULL
        AND end_date >= start_date
    )
)
~~~

### Giới hạn của CHECK

CHECK phù hợp với điều kiện trên một hàng dữ liệu. Nó thường không phải công cụ thích hợp để kiểm tra tổng số hàng ở bảng khác, tổng tồn kho trên nhiều bản ghi hoặc một quan hệ phụ thuộc vào kết quả truy vấn động. Các hệ quản trị có quy tắc riêng, nhưng không nên giả định CHECK có thể đảm bảo invariant xuyên nhiều hàng hoặc nhiều bảng.

Với ràng buộc xuyên hàng, hãy xem xét:

- UNIQUE, PRIMARY KEY, FOREIGN KEY hoặc exclusion constraint khi phù hợp.
- Transaction và khóa/serialization khi nhiều giao dịch có thể cập nhật cùng dữ liệu.
- Trigger hoặc stored procedure khi cần logic ở DBMS.
- Thiết kế dữ liệu để invariant có thể được biểu diễn bằng constraint chuẩn.

Ví dụ, kiểm tra "không có hai booking chồng lấn cùng phòng" không thể được bảo đảm an toàn chỉ bằng một lần SELECT ở ứng dụng rồi INSERT, vì hai transaction đồng thời có thể cùng thấy phòng còn trống. Cần constraint phù hợp của DBMS hoặc cơ chế khóa/transaction đủ mạnh.

## 7. Ràng buộc phụ thuộc trạng thái và state machine

Nhiều quy tắc chỉ có ý nghĩa khi biết đối tượng đang ở trạng thái nào. Một đơn hàng có thể đi qua:

~~~text
DRAFT -> SUBMITTED -> APPROVED -> FULFILLED
   |          |           |
   v          v           v
CANCELLED  REJECTED   CANCELLED (nếu policy cho phép)
~~~

Không phải mọi cạnh đều hợp lệ. Ví dụ, FULFILLED có thể là trạng thái cuối; không được chuyển ngược về DRAFT. APPROVED có thể chỉ được chuyển sang FULFILLED hoặc CANCELLED. Những điều kiện này thuộc về transition model.

Một bảng chuyển trạng thái làm rõ quy tắc:

| Trạng thái hiện tại | Lệnh | Trạng thái đích | Guard ví dụ |
|---|---|---|---|
| DRAFT | SUBMIT | SUBMITTED | Có ít nhất một item, khách hàng hợp lệ, địa chỉ/điểm nhận phù hợp. |
| SUBMITTED | APPROVE | APPROVED | Người duyệt có quyền, kiểm tra thanh toán và tồn kho đạt yêu cầu. |
| SUBMITTED | REJECT | REJECTED | Có quyền từ chối và lý do theo policy. |
| APPROVED | FULFILL | FULFILLED | Hàng đã được chuẩn bị và có dữ liệu giao nhận. |
| DRAFT | CANCEL | CANCELLED | Người tạo hoặc người có quyền được phép hủy. |
| FULFILLED | SUBMIT | Không hợp lệ | Trạng thái cuối không nhận lệnh submit. |

### Guard khác với invariant

Invariant có thể nói "đơn đã SUBMITTED phải có ít nhất một item". Guard của lệnh SUBMIT nói "chỉ cho phép chuyển từ DRAFT sang SUBMITTED nếu có item". Sau khi đơn đã SUBMITTED, invariant phải tiếp tục đúng trong mọi thao tác cập nhật tiếp theo.

Guard cũng có thể phụ thuộc vào actor, thời điểm hoặc dữ liệu bên ngoài. Ví dụ, người duyệt phải có quyền trong phạm vi tổ chức; thời hạn hủy chưa hết; hoặc kho vẫn còn đủ hàng tại thời điểm xác nhận.

## 8. Ví dụ kiểm tra chuyển trạng thái trong Java

Có thể mô tả transition bằng một hàm quyết định thuần nhận trạng thái hiện tại và lệnh:

~~~java
enum OrderStatus {
    DRAFT, SUBMITTED, APPROVED, REJECTED, FULFILLED, CANCELLED
}

enum OrderCommand {
    SUBMIT, APPROVE, REJECT, FULFILL, CANCEL
}

record OrderSnapshot(
    OrderStatus status,
    List<OrderLine> lines,
    String customerId,
    String deliveryAddress
) {}

List<String> validateTransition(
    OrderSnapshot order,
    OrderCommand command
) {
    List<String> errors = new ArrayList<>();

    switch (command) {
        case SUBMIT -> {
            if (order.status() != OrderStatus.DRAFT) {
                errors.add("Chỉ đơn DRAFT mới được gửi");
            }
            if (order.lines() == null || order.lines().isEmpty()) {
                errors.add("Đơn phải có ít nhất một dòng hàng");
            }
            if (order.customerId() == null
                    || order.customerId().isBlank()) {
                errors.add("Thiếu khách hàng");
            }
        }
        case APPROVE -> {
            if (order.status() != OrderStatus.SUBMITTED) {
                errors.add("Chỉ đơn SUBMITTED mới được duyệt");
            }
        }
        case FULFILL -> {
            if (order.status() != OrderStatus.APPROVED) {
                errors.add("Chỉ đơn APPROVED mới được giao");
            }
        }
        default -> {
            // Các lệnh khác cần guard riêng theo state machine.
        }
    }

    return errors;
}
~~~

Đây là ví dụ minh họa cách gom các guard; hệ thống thực tế nên tách từng transition thành rule hoặc policy dễ đọc, đồng thời kiểm tra quyền actor và các invariant của aggregate. Hàm này không tự lưu trạng thái và không gọi dịch vụ bên ngoài.

Sau khi guard thành công, command handler thực hiện chuyển trạng thái và lưu thay đổi trong transaction. Không nên cập nhật trạng thái trước rồi mới kiểm tra các điều kiện quan trọng.

## 9. Partial update và việc kiểm tra trạng thái cuối

API PATCH thường chỉ gửi các trường thay đổi. Nếu chỉ validate payload riêng lẻ, hệ thống có thể bỏ sót vi phạm do kết hợp với dữ liệu hiện có.

Ví dụ, booking đang có:

~~~json
{
  "startDate": "2026-12-10",
  "endDate": "2026-12-20"
}
~~~

Client gửi PATCH chỉ đổi startDate thành 2026-12-22. Payload mới chỉ có một ngày và bản thân ngày đó hợp lệ. Nhưng khi hợp nhất với trạng thái hiện tại, kết quả là endDate sớm hơn startDate.

Quy trình đúng:

1. Đọc aggregate hiện tại.
2. Áp dụng semantics của PATCH để tạo trạng thái ứng viên.
3. Phân biệt trường bị bỏ qua với trường được gửi rõ ràng là null để xóa.
4. Validate invariant trên toàn bộ trạng thái ứng viên.
5. Nếu hợp lệ, lưu thay đổi; nếu không, trả lỗi gắn với trường liên quan.

Không nên mặc định "không có field" và "field có giá trị null" là cùng một ý nghĩa. JSON Merge Patch, JSON Patch và API tùy chỉnh có semantics khác nhau; hợp đồng cần nói rõ cách xóa hoặc giữ nguyên giá trị.

Với cập nhật đồng thời, trạng thái đã đọc có thể cũ trước khi lưu. Dùng version/ETag hoặc optimistic locking để phát hiện xung đột; nếu version đổi, đọc lại và validate trên trạng thái mới.

## 10. Điều kiện phụ thuộc dữ liệu bên ngoài

Một số điều kiện trông giống validation nhiều trường nhưng thực chất phụ thuộc vào trạng thái bên ngoài:

- Mã coupon có còn hiệu lực và còn lượt sử dụng không?
- Tài khoản còn đủ hạn mức không?
- Kho có còn đủ số lượng tại thời điểm đặt hàng không?
- Người dùng có quyền phê duyệt tài nguyên trong tổ chức này không?
- Một địa chỉ có được nhà cung cấp vận chuyển chấp nhận không?

Không nên nhét mọi truy vấn này vào một validator thuần. Validator thuần nên cho cùng kết quả với cùng dữ liệu đầu vào; nó không nên tự gửi request, ghi log nghiệp vụ, giữ chỗ tồn kho hoặc thay đổi trạng thái.

Có thể tách thành:

1. Structural validation: kiểu và cấu trúc payload.
2. Domain validation: invariant trên dữ liệu hiện có.
3. Policy/authorization check: actor có được phép thực hiện lệnh không?
4. Availability check: tài nguyên bên ngoài có sẵn không?
5. Transactional command: khóa/giữ chỗ, cập nhật và commit theo cơ chế nhất quán.

Ví dụ, kiểm tra tồn kho bằng SELECT rồi sau đó mới trừ tồn kho có thể gặp race condition nếu hai đơn cùng mua đơn vị cuối cùng. Cần transaction với khóa phù hợp, atomic update có điều kiện hoặc cơ chế reservation để điều kiện vẫn đúng khi nhiều request đồng thời.

## 11. Validation theo tầng nhưng giữ một hợp đồng nhất quán

Một ứng dụng thường kiểm tra dữ liệu ở nhiều nơi:

| Tầng | Trách nhiệm |
|---|---|
| API/schema | Kiểm tra JSON hợp lệ, kiểu, trường bắt buộc và điều kiện hình thức. |
| DTO validation | Kiểm tra giới hạn đầu vào và quan hệ nhiều trường trong request. |
| Domain model | Bảo vệ invariant của đối tượng/aggregate ở mọi đường thay đổi. |
| Transition/policy layer | Kiểm tra trạng thái hiện tại, command, actor và điều kiện chuyển trạng thái. |
| Database | Bảo vệ các invariant có thể biểu diễn bằng constraint và tính nhất quán giao dịch. |

Lặp lại một quy tắc ở nhiều tầng có thể cần thiết vì mỗi tầng có vai trò khác nhau, nhưng phải thống nhất semantics. Ví dụ, nếu API cho phép ngày kết thúc bằng ngày bắt đầu nhưng database lại yêu cầu lớn hơn nghiêm ngặt, người dùng sẽ nhận lỗi khó hiểu ở bước lưu.

Hãy chọn nơi làm nguồn thực thi có thẩm quyền cho từng invariant. Các tầng ngoài có thể kiểm tra sớm để cải thiện trải nghiệm, còn domain và database bảo vệ tính đúng khi có nhiều đường ghi.

## 12. NULL, thiếu trường và logic ba giá trị

Điều kiện nhiều trường thường sai ở các trường hợp null hoặc không được gửi.

Trong SQL, biểu thức có NULL có thể trả về UNKNOWN thay vì TRUE/FALSE. CHECK constraint thường chấp nhận UNKNOWN; vì vậy điều kiện như end_date >= start_date không tự đảm bảo hai ngày đều có giá trị. Cần kết hợp NOT NULL hoặc CHECK biểu diễn rõ trường hợp được phép.

Trong JSON, cần phân biệt:

- Trường không xuất hiện.
- Trường xuất hiện với null.
- Chuỗi rỗng "".
- Chuỗi chỉ chứa khoảng trắng.
- Giá trị sai kiểu, chẳng hạn số thay cho chuỗi.

Trong Java, nullable reference có thể làm điều kiện ném NullPointerException nếu không kiểm tra. Với Optional, cần xác định rõ absence có hợp lệ hay không. Không nên dùng một giá trị mặc định giả để biến dữ liệu thiếu thành dữ liệu có vẻ hợp lệ.

Một cách viết quy tắc rõ ràng là định nghĩa từng nhánh:

~~~text
IF startDate is absent AND endDate is absent:
    hợp lệ nếu khoảng thời gian là tùy chọn
ELSE IF startDate is present AND endDate is present:
    yêu cầu endDate >= startDate
ELSE:
    không hợp lệ vì phải cung cấp cả hai
~~~

Diễn đạt bằng bảng hoặc decision table trước khi chuyển thành Boolean giúp tránh bỏ sót nhánh.

## 13. Trả lỗi validation có thể hành động được

Một lỗi như "request invalid" không giúp client biết phải sửa gì. Với ràng buộc nhiều trường, lỗi nên thể hiện:

- Mã lỗi ổn định.
- Trường hoặc nhóm trường liên quan.
- Quy tắc bị vi phạm.
- Giá trị hoặc điều kiện mong đợi ở mức an toàn để hiển thị.
- Ngữ cảnh trạng thái hoặc hành động nếu lỗi phụ thuộc transition.

Ví dụ:

~~~json
{
  "code": "DELIVERY_ADDRESS_REQUIRED",
  "field": "deliveryAddress",
  "message": "Đơn giao tận nơi cần có địa chỉ giao hàng"
}
~~~

Với lỗi ngày:

~~~json
{
  "code": "DATE_RANGE_INVALID",
  "fields": ["startDate", "endDate"],
  "message": "Ngày kết thúc phải từ ngày bắt đầu trở đi"
}
~~~

Không nên trả thông tin nhạy cảm như token, secret hoặc chi tiết nội bộ của policy. Nếu có nhiều lỗi độc lập, có thể trả danh sách để client hiển thị cùng lúc; với lỗi phụ thuộc vào nhau hoặc cần fail fast, cần quy định rõ thứ tự và mức ưu tiên.

## 14. Kiểm thử ràng buộc nhiều trường

Kiểm thử field riêng lẻ chưa đủ. Cần kiểm thử các tổ hợp điều kiện.

### Kiểm thử biên cho quan hệ ngày

| startDate | endDate | Kết quả mong đợi |
|---|---|---|
| 2026-12-10 | 2026-12-10 | Hợp lệ nếu cho phép cùng ngày. |
| 2026-12-10 | 2026-12-11 | Hợp lệ. |
| 2026-12-10 | 2026-12-09 | Không hợp lệ. |
| null | null | Theo hợp đồng: có thể hợp lệ nếu cả hai tùy chọn. |
| 2026-12-10 | null | Không hợp lệ nếu phải cung cấp theo cặp. |
| null | 2026-12-11 | Không hợp lệ nếu phải cung cấp theo cặp. |

### Kiểm thử điều kiện giao nhận

- DELIVERY và địa chỉ hợp lệ.
- DELIVERY nhưng thiếu địa chỉ.
- DELIVERY với chuỗi rỗng hoặc chỉ khoảng trắng.
- PICKUP không có địa chỉ giao hàng nhưng có điểm nhận.
- Giá trị fulfillment mode không được hỗ trợ.
- Thiếu fulfillment mode.

### Kiểm thử state transition

- Mọi transition được phép trong state machine.
- Mọi transition không được phép.
- Guard đúng/sai ở ranh giới, ví dụ đơn không có item và đơn có đúng một item.
- Actor có và không có quyền.
- Lệnh lặp lại sau khi transition đã thành công.
- Hai lệnh cạnh tranh cùng cập nhật một aggregate.

### Property-based và decision-table testing

Với invariant như endDate >= startDate, có thể sinh nhiều cặp ngày để kiểm tra tính chất: mọi cặp được chấp nhận đều phải thỏa quan hệ. Với điều kiện có nhiều nhánh, decision table hoặc pairwise testing giúp bao phủ các tổ hợp quan trọng mà không cần liệt kê mọi giá trị có thể.

Kiểm thử concurrency cần dùng transaction hoặc test tích hợp với database thực phù hợp; mock validator đơn lẻ không phát hiện được race condition giữa kiểm tra và ghi.

## 15. Quy trình thiết kế một hợp đồng nhiều trường

1. **Liệt kê trường và kiểu:** xác định required, optional, nullable và miền giá trị.
2. **Viết invariant:** diễn đạt quan hệ phải luôn đúng giữa các trường.
3. **Viết điều kiện có điều kiện:** nêu rõ điều kiện kích hoạt và hệ quả bắt buộc.
4. **Mô tả state machine:** liệt kê trạng thái, lệnh và transition được phép.
5. **Tách guard khỏi invariant:** xác định quy tắc kiểm tra snapshot và quy tắc chỉ áp dụng khi chuyển trạng thái.
6. **Xác định nguồn dữ liệu:** phân biệt dữ liệu trong request, aggregate hiện tại và trạng thái bên ngoài.
7. **Chọn tầng thực thi:** schema, domain validator, transition policy, transaction hoặc database constraint.
8. **Định nghĩa semantics của PATCH:** phân biệt bỏ qua, null và xóa giá trị.
9. **Thiết kế lỗi:** gắn mã lỗi và property path để client sửa được.
10. **Kiểm thử tổ hợp và cạnh tranh:** bao phủ nhánh điều kiện, transition, null và cập nhật đồng thời.

## Ghi nhớ

Ràng buộc nhiều trường mô tả quan hệ giữa các giá trị; điều kiện có điều kiện chỉ kích hoạt khi một trường hoặc biểu thức đạt tiêu chí; transition guard quyết định một hành động có được phép thay đổi trạng thái hay không. Hãy phân biệt invariant của snapshot với điều kiện chuyển trạng thái, validate trạng thái cuối sau khi áp dụng PATCH, và dùng transaction/constraint để bảo vệ dữ liệu trước cập nhật đồng thời. Một hợp đồng tốt xác định rõ null, trường bị thiếu, trạng thái, actor, lỗi và nơi thực thi có thẩm quyền.
