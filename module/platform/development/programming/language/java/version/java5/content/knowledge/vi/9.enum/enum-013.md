# Định danh ổn định khi trao đổi dữ liệu thay cho phụ thuộc `ordinal()`

## 1. Bối cảnh và mục tiêu

`enum` được đưa vào Java 5 để mô tả một tập giá trị hữu hạn, có tên và có kiểm tra kiểu. Trong nội bộ ứng dụng, `PaymentStatus.AUTHORIZED` là một giá trị rõ nghĩa. Nhưng khi trạng thái được đưa qua HTTP/JSON, message broker, cơ sở dữ liệu, file, cache dùng chung hoặc sự kiện tích hợp, **giá trị được ghi ra bên ngoài sẽ trở thành hợp đồng dữ liệu giữa các phiên bản phần mềm**.

Trong module `JAVA_VERSION_JAVA5`, bài này kết nối đặc tính enum của Java 5 với cách thiết kế API và lưu trữ vẫn dùng trong Java hiện đại. Quy tắc trọng tâm là **cấp cho từng giá trị enum một mã giao tiếp rõ ràng, duy nhất và ổn định**, thay vì dùng vị trí khai báo do `ordinal()` trả về.

Sau bài học, bạn có thể:

- Giải thích tác hại của việc lưu/truyền `ordinal()` khi enum được thêm, xóa hoặc sắp xếp lại.
- Phân biệt ý nghĩa của `ordinal()`, `name()`, `toString()` và mã tường minh như `"authorized"`.
- Viết chuyển đổi hai chiều giữa enum và mã giao tiếp, phát hiện mã trùng, xử lý `null`/mã lạ.
- Đưa mã ổn định vào JSON, DTO, cơ sở dữ liệu và kế hoạch thay đổi phiên bản.
- Thiết kế kiểm tra hợp đồng mà không lệ thuộc thứ tự khai báo.

## 2. Tại sao `ordinal()` không phải mã giao tiếp?

`ordinal()` là phương thức của `java.lang.Enum`. Nó trả về **chỉ số của hằng trong danh sách khai báo, bắt đầu từ 0**, không phải ID nghiệp vụ.

~~~java
enum PaymentStatus {
    PENDING, AUTHORIZED, CAPTURED, CANCELED
}

// Bên trong một phương thức:
System.out.println(PaymentStatus.PENDING.ordinal());    // 0
System.out.println(PaymentStatus.AUTHORIZED.ordinal()); // 1
~~~

Phiên bản mới cần thêm trạng thái `REVIEWING`:

~~~java
enum PaymentStatus {
    PENDING, REVIEWING, AUTHORIZED, CAPTURED, CANCELED
}
~~~

| Trạng thái | Ordinal ban đầu | Ordinal sau khi thêm |
| --- | ---: | ---: |
| `PENDING` | 0 | 0 |
| `REVIEWING` | Không có | 1 |
| `AUTHORIZED` | 1 | 2 |
| `CAPTURED` | 2 | 3 |
| `CANCELED` | 3 | 4 |

Nếu cơ sở dữ liệu từng lưu số `1` với ý nghĩa `AUTHORIZED`, ứng dụng mới dùng `PaymentStatus.values()[1]` sẽ đọc nhầm thành `REVIEWING`. Đáng lo nhất là sai lệch này có thể không sinh lỗi và tiếp tục đi vào luồng nghiệp vụ.

Những thao tác có thể phá hợp đồng ordinal là chèn hằng ở đầu/giữa, đổi thứ tự khai báo, xóa hằng. Chỉ thêm một hằng ở cuối thường không làm thay đổi chỉ số hằng cũ trong lần sửa đó, nhưng vẫn đặt ra một hạn chế ngầm dễ bị vi phạm khi bảo trì.

~~~java
int outboundCode = status.ordinal();              // Tránh dùng cho API, DB, message
PaymentStatus parsed = PaymentStatus.values()[n]; // Tránh đọc dữ liệu bên ngoài theo chỉ số
~~~

Lệnh đọc thứ hai còn có thể ném `ArrayIndexOutOfBoundsException` với số ngoài phạm vi. `ordinal()` vẫn là một đặc tính hợp lệ của enum; việc cần tránh là **biến vị trí khai báo thành định danh bền vững**. Không nên suy luận rằng mọi thư viện Java đều mặc định serialize enum theo ordinal: cách ánh xạ thực tế phụ thuộc công cụ và cấu hình.

## 3. Chọn biểu diễn nào cho một hợp đồng dài hạn?

| Cách biểu diễn | Bản chất | Rủi ro/khả năng ứng dụng |
| --- | --- | --- |
| `ordinal()` | Vị trí khai báo `0, 1, 2, ...` | **Không phù hợp** cho dữ liệu lưu lâu dài hoặc truyền liên dịch vụ |
| `name()` | Tên hằng chính xác, ví dụ `"AUTHORIZED"` | Ổn định khi chỉ đổi thứ tự; thay đổi khi đổi tên hằng |
| `toString()` | Mặc định giống `name()` nhưng có thể được ghi đè | Dễ bị thay thành nhãn hiển thị, không nên dùng làm hợp đồng |
| Trường `code` tường minh | Ví dụ `"authorized"` hoặc số được cấp phát cố định | **Nên chọn** khi cần tách hợp đồng ngoài khỏi tên/thứ tự hằng Java |

`name()` không phải luôn sai: một hệ thống có cam kết không đổi tên hằng có thể chủ động công bố tên enum như định dạng dữ liệu. Dù vậy, mã `code` riêng cho phép refactor tên hằng trong mã nguồn mà vẫn giữ nguyên chuỗi được trao đổi. Ngược lại, `toString()` thường dành cho trình bày và có thể thay đổi theo giao diện.

Mã không nhất thiết phải là chuỗi. Một enum như `AUTHORIZED(20)` cũng có thể ổn định nếu số `20` được cấp phát **tường minh** và không đổi; khác hẳn `ordinal()`. Chuỗi có ý nghĩa thường dễ đọc hơn trong JSON và log. Không nên dùng nhãn dịch như `"Đã chấp thuận"` làm mã kỹ thuật vì nhãn có thể thay đổi theo ngôn ngữ và sản phẩm.

## 4. Mẫu enum có mã bất biến và tra cứu ngược

Ví dụ sau dùng những cấu trúc Java còn hữu ích hiện nay: trường `final`, vòng `for-each`, `Map` và bộ kiểm tra trùng mã. Hãy đặt enum này trong file `PaymentStatus.java`:

~~~java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

public enum PaymentStatus {
    PENDING("pending"),
    AUTHORIZED("authorized"),
    CAPTURED("captured"),
    CANCELED("canceled");

    private final String code;
    private static final Map<String, PaymentStatus> BY_CODE = buildIndex();

    PaymentStatus(String code) {
        this.code = code;
    }

    public String code() {
        return code;
    }

    public static PaymentStatus fromCode(String code) {
        if (code == null) {
            throw new IllegalArgumentException("Payment status code is required");
        }
        PaymentStatus result = BY_CODE.get(code);
        if (result == null) {
            throw new IllegalArgumentException("Unsupported payment status: " + code);
        }
        return result;
    }

    private static Map<String, PaymentStatus> buildIndex() {
        Map<String, PaymentStatus> index = new HashMap<>();
        for (PaymentStatus status : values()) {
            PaymentStatus previous = index.put(status.code, status);
            if (previous != null) {
                throw new IllegalStateException(
                    "Duplicate payment status code: " + status.code
                );
            }
        }
        return Collections.unmodifiableMap(index);
    }
}
~~~

Lý do từng phần tồn tại:

1. `code` là trường `final`, được định nghĩa cùng mỗi hằng, không được tính từ vị trí hay tên hằng.
2. `fromCode()` kiểm tra `null` và mã lạ, rồi giải mã bằng bảng tra; không dùng `values()[index]`.
3. `buildIndex()` từ chối mã trùng, vì một mã không thể cùng lúc biểu thị hai trạng thái.
4. Bảng tra là `static final`, được xây dựng sau khi các hằng enum tồn tại và được công bố dưới dạng không thể sửa qua `Collections.unmodifiableMap`.

Mã này đáp ứng tra cứu nhanh khi đọc nhiều bản ghi. Với enum rất nhỏ và số lần chuyển đổi ít, một vòng lặp tìm theo `code` cũng có thể đủ; điều quan trọng là **tra theo mã được công bố**.

### Minh họa gửi và nhận dữ liệu

~~~java
public final class PaymentExchangeExample {
    public static void main(String[] args) {
        PaymentStatus internal = PaymentStatus.AUTHORIZED;
        String wireCode = internal.code();           // "authorized"
        PaymentStatus restored = PaymentStatus.fromCode(wireCode);

        System.out.println(restored == PaymentStatus.AUTHORIZED); // true
    }
}
~~~

Payload JSON theo hợp đồng này có thể là:

~~~json
{
  "paymentStatus": "authorized"
}
~~~

**Lưu ý về serializer:** Việc thêm trường `code` vào enum không khiến mọi thư viện JSON tự động dùng `code()`. Ví dụ, công cụ có thể mặc định ghi `name()` thành `"AUTHORIZED"`. Lớp tích hợp cần ánh xạ từ enum sang `code()` khi ghi và từ chuỗi về `fromCode()` khi đọc. Với Jackson, có thể dùng cơ chế `@JsonValue`/`@JsonCreator` theo phiên bản thư viện hoặc một serializer/deserializer thích hợp; với thư viện khác, áp dụng cơ chế tương đương. Luôn kiểm tra JSON thực tế sinh ra.

## 5. Định nghĩa quy tắc mã như một phần của API

Một mã ổn định cần những cam kết cụ thể:

| Thuộc tính | Quy tắc |
| --- | --- |
| Duy nhất | Hai hằng khác nhau không bao giờ cùng `code` |
| Không đổi ý nghĩa | Không dùng lại một mã cũ cho trạng thái nghiệp vụ khác |
| Không phụ thuộc mã nguồn | Không tính mã từ `ordinal()`, nhãn trình bày hoặc thứ tự khai báo |
| Cú pháp được thống nhất | Quy định phân biệt chữ hoa/thường, dấu cách và tập ký tự hợp lệ |
| Được công bố và kiểm tra | Có ví dụ payload, danh sách mã, chính sách thêm/bỏ mã và kiểm thử hợp đồng |
| Có quy định mã chưa biết | Mã lạ là lỗi, yêu cầu trì hoãn xử lý hay trạng thái chuyển tiếp? |

Trong ví dụ, `fromCode("AUTHORIZED")` sẽ báo lỗi vì hợp đồng công bố `"authorized"` chữ thường. Không tự sửa thành chữ thường ở mọi nơi nếu đặc tả không yêu cầu; điều đó có thể che lỗi phía gửi và gây cách hiểu khác nhau giữa các hệ thống.

Không nhập nhằng mã trạng thái với mô tả hiển thị. Có thể viết một hàm chuyển trạng thái thành văn bản cho UI, nhưng bản dịch `"Đã thu tiền"` không phải giá trị chuẩn hóa của `CAPTURED` trên đường truyền.

## 6. Xử lý `null`, mã lạ và dữ liệu từ phiên bản mới

Trường trạng thái có thể bị thiếu, là `null`, không hợp lệ hoặc chứa một mã mới do hệ thống phía gửi đã nâng cấp. Cần phân loại tình huống trước khi chọn phản ứng.

| Nguồn đầu vào | Cách xử lý phù hợp | Điều cần tránh |
| --- | --- | --- |
| Client gửi một mã không được hỗ trợ cho API nhập liệu | Từ chối bằng lỗi xác thực rõ ràng (thường HTTP 400) | Âm thầm đổi thành `PENDING` |
| Bản ghi kho dữ liệu nội bộ có mã lạ | Báo lỗi dữ liệu, ghi nhận để điều tra hoặc cách ly | Làm như bản ghi hợp lệ |
| Consumer cũ nhận mã mới trong sự kiện | Theo hợp đồng tương thích: lưu lại để xử lý sau, cách ly, cảnh báo hoặc có nhánh hỗ trợ unknown | Tự diễn giải trạng thái mới thành trạng thái đã biết có nghĩa khác |

Mẫu `fromCode(null)` ở phần 4 chủ động báo lỗi vì trạng thái thanh toán được xem là bắt buộc. Nếu một trường cụ thể cho phép trống, hãy xử lý ở DTO/adapter theo hợp đồng, thay vì ép toàn bộ API `fromCode` phải chấp nhận `null`. Với thao tác PATCH, **không gửi trường** và **gửi trường với `null`** còn có thể mang nghĩa khác nhau; kiểu enum nullable đơn lẻ chưa chắc lưu được thông tin sự hiện diện.

Đôi khi một hệ thống chuyển tiếp cần bảo toàn thông điệp có mã mới mà chưa hiểu nghĩa. Khi đó có thể giữ **mã chuỗi gốc** và trạng thái đã phân tích riêng biệt, để tránh mất dữ liệu do ép toàn bộ thành một hằng `UNKNOWN`. Nếu dùng `UNKNOWN`, phải quy định rất rõ giới hạn xử lý: một trạng thái lạ không được đi qua luồng thanh toán như trạng thái hợp lệ.

## 7. Tiến hóa enum và tương thích giữa các phiên bản

Ba tình huống thường gặp:

**Đổi thứ tự hằng.** Với mã tường minh, payload `"authorized"` không đổi. Với dữ liệu lưu ordinal, giá trị số có thể đổi nghĩa.

**Đổi tên hằng Java.** Ví dụ `AUTHORIZED("authorized")` được thay thành `APPROVED("authorized")`. Hợp đồng bên ngoài bằng mã vẫn đọc/ghi được `"authorized"`, nhưng các nơi tham chiếu `PaymentStatus.AUTHORIZED` trong Java vẫn phải sửa. Khả năng tương thích dữ liệu không đồng nghĩa khả năng tương thích API Java.

**Thêm trạng thái mới.** Ví dụ `REFUNDED("refunded")`. Consumer cũ chưa chắc hiểu chuỗi `"refunded"`, dù định dạng mã ổn định. Cần kế hoạch nâng cấp producer/consumer, xử lý mã lạ hoặc chính sách phiên bản hóa hợp đồng. Đặc biệt chú ý logic `switch` đang giả định tất cả trạng thái đều đã biết.

Một trường hợp khác là thay đổi ý nghĩa của mã cũ. Nếu `"authorized"` có nghĩa "đã được chấp thuận" thì không được âm thầm đổi thành "đã thu tiền"; hãy tạo mã mới cho nghĩa mới và có chính sách giữ/di chuyển dữ liệu lịch sử. **Không tái sử dụng mã đã loại bỏ cho nghĩa khác.**

Khi cần hỗ trợ hệ thống cũ, adapter có thể tạm chấp nhận alias `"auth"` ở đầu vào nhưng luôn xuất một mã chuẩn `"authorized"` ở đầu ra. Alias phải có phạm vi tương thích rõ ràng, được giám sát và loại bỏ theo kế hoạch; không nên biến nó thành hai giá trị nghiệp vụ song song.

## 8. Enum trong cơ sở dữ liệu và công cụ ánh xạ

| Cách lưu | Ví dụ | Khả năng chịu thay đổi |
| --- | --- | --- |
| Lưu ordinal | `1` | Dễ sai khi đổi thứ tự/chèn hằng |
| Lưu tên hằng `name()` | `"AUTHORIZED"` | Giữ được khi đổi thứ tự, dễ vỡ khi đổi tên |
| Lưu mã tường minh `code()` | `"authorized"` | Tách dữ liệu khỏi tên và thứ tự hằng Java |

Đối với Jakarta Persistence/JPA, `@Enumerated(EnumType.STRING)` dùng **tên hằng** để lưu, không có nghĩa sử dụng trường `code` tùy chỉnh. Nếu cần mã tường minh, hãy dùng converter/adapter phù hợp (chẳng hạn `AttributeConverter<PaymentStatus, String>`) để chuyển hai chiều qua `code()` và `fromCode()`. Tránh cấu hình nhiều cơ chế ánh xạ xung đột lên cùng thuộc tính. Kiểm tra cả lựa chọn mapping mặc định của ORM thay vì dự đoán mọi thư viện đều giống nhau.

Nếu dữ liệu luôn bắt buộc, có thể sử dụng cột `payment_status_code` với quy định `NOT NULL` và ràng buộc giá trị phù hợp. Nếu danh sách mã được chia sẻ giữa nhiều hệ thống, cần thống nhất quản trị mã và schema, không đổi mã chỉ vì muốn sửa tên hằng Java.

### Di chuyển từ cột ordinal cũ

Giả sử dữ liệu lịch sử đã lưu `0`, `1`, `2`, `3`. Chỉ chuyển đổi khi biết **đúng sơ đồ gán số của phiên bản đã ghi dữ liệu**. Ví dụ, nếu đã xác minh trong phiên bản lịch sử: `0=PENDING`, `1=AUTHORIZED`, `2=CAPTURED`, `3=CANCELED`, thì ánh xạ chính thức tương ứng là:

| Ordinal lịch sử | Mã mới |
| ---: | --- |
| 0 | `pending` |
| 1 | `authorized` |
| 2 | `captured` |
| 3 | `canceled` |

Các bước triển khai:

1. Xác minh lịch sử enum và dữ liệu thực tế. Nếu từng tồn tại nhiều phiên bản có thứ tự khác nhau, phân nhóm dữ liệu theo nguồn/thời điểm trước khi chuyển.
2. Thêm cột mã, backfill theo bảng ánh xạ **lịch sử đã xác nhận**; không lấy `values()[oldOrdinal]` từ phiên bản mới rồi suy ra code.
3. Kiểm tra số bản ghi theo trạng thái, giá trị ngoài miền, `NULL` và mâu thuẫn nghiệp vụ; đưa bản ghi không xác định vào luồng xử lý riêng.
4. Chuyển đường ghi/đọc sang cột mã theo kế hoạch triển khai có thể khôi phục; xác nhận các dịch vụ liên quan đã dùng định dạng mới.
5. Chỉ loại bỏ cột ordinal sau khi xác minh dữ liệu, hành vi nghiệp vụ và các ứng dụng liên quan.

Nếu không thể xác định ý nghĩa của số đã lưu, không nên tự đoán chỉ để hoàn tất migration.

## 9. Kiểm tra hợp đồng mã

Kiểm thử nên xác nhận **các mã cụ thể được công bố** và hành vi khi nhận dữ liệu lạ. Không kiểm tra dựa trên `ordinal()`, vì kiểm thử như vậy cũng sẽ đổi cùng với cách triển khai.

~~~java
public final class PaymentStatusContractCheck {
    public static void main(String[] args) {
        if (!"authorized".equals(PaymentStatus.AUTHORIZED.code())) {
            throw new AssertionError("Published code changed");
        }
        if (PaymentStatus.fromCode("captured") != PaymentStatus.CAPTURED) {
            throw new AssertionError("Decode failed");
        }

        boolean rejected = false;
        try {
            PaymentStatus.fromCode("future-new-status");
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        if (!rejected) {
            throw new AssertionError("Unknown codes must be rejected");
        }
    }
}
~~~

Trong dự án thực, thêm kiểm tra round-trip cho toàn bộ mã, `null`, mã trùng, chuyển đổi JSON/DB bằng thư viện đang dùng và khả năng đọc dữ liệu từ phiên bản khác. Một kiểm thử mã cố định có tác dụng phát hiện việc vô tình thay `"authorized"` bằng `"approved"` khi không có thay đổi hợp đồng được duyệt.

## 10. Bài tập thực hành

Một hệ thống giao hàng đang dùng enum:

~~~java
enum DeliveryStatus {
    CREATED, PICKED_UP, IN_TRANSIT, DELIVERED
}
~~~

Dịch vụ A lưu `DeliveryStatus.ordinal()`, dịch vụ B đọc số từ cơ sở dữ liệu. Phiên bản mới muốn thêm `RETURNED` và chuyển `IN_TRANSIT` lên trước `PICKED_UP`.

**Câu hỏi:** Số `1` của dữ liệu cũ có còn giữ nguyên nghĩa không? Hãy tạo mã cho các trạng thái, định nghĩa cách hệ thống cũ xử lý mã `"returned"`, và mô tả dữ liệu cần kiểm tra trước khi migration.

**Gợi ý:** Nếu danh sách mới là `CREATED, IN_TRANSIT, PICKED_UP, DELIVERED, RETURNED`, số `1` bị hiểu nhầm thành `IN_TRANSIT` thay vì `PICKED_UP`. Cần mã tường minh `CREATED("created")`, `PICKED_UP("picked_up")`, `IN_TRANSIT("in_transit")`, `DELIVERED("delivered")`, `RETURNED("returned")`. Bên nhận cũ cần chính sách mã chưa biết, tuyệt đối không mặc định `"returned"` là `"delivered"`. Migration phải dùng bảng đối chiếu thứ tự enum của đúng các phiên bản đã ghi dữ liệu.

## 11. Tổng kết áp dụng

Enum giúp chương trình biểu diễn tập trạng thái hữu hạn có kiểu, còn **mã giao tiếp** là một hợp đồng tồn tại ngoài mã nguồn. Hãy định nghĩa mã tường minh, duy nhất, giữ nguyên ý nghĩa theo thời gian; chuyển đổi qua adapter có kiểm tra mã lạ; và xác minh JSON, cơ sở dữ liệu cùng chính sách phiên bản hóa. `ordinal()` cho biết vị trí khai báo và có thể đổi khi sửa chương trình, vì vậy không nên dùng làm định danh lâu dài cho API, sự kiện hay dữ liệu bền vững.
