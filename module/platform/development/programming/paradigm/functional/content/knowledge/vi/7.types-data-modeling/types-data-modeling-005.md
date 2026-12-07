# Làm trạng thái không hợp lệ khó biểu diễn bằng thiết kế kiểu

Một mô hình dữ liệu tốt không chỉ giúp lưu thông tin. Nó còn cho biết **những trạng thái nào được phép tồn tại** và **những thao tác nào có nghĩa trên mỗi trạng thái**. Nếu một đối tượng có thể biểu diễn “đơn hàng đã thanh toán nhưng chưa được tạo”, “giao tận nơi mà không có địa chỉ”, hay “số lượng đặt hàng bằng -3”, hệ thống phải lặp lại những câu `if` kiểm tra khắp nơi. Chỉ cần một nhánh quên kiểm tra là trạng thái sai có thể lọt vào nghiệp vụ.

Trong lập trình hàm, một nguyên tắc thiết kế nổi bật là **make illegal states unrepresentable** — cố gắng thiết kế **miền giá trị của kiểu** sao cho những cấu hình vô nghĩa không thể tạo ra bằng những thao tác hợp lệ thông thường. Với Java, ta dùng `enum`, `record`, `sealed interface`, *sum/product types*, value object, smart constructor và các hàm chuyển trạng thái; tuy nhiên Java **không** có kiểu phụ thuộc tổng quát hay bảo đảm sở hữu tuyến tính, nên không phải mọi điều kiện nghiệp vụ đều được chứng minh ở compile time.

Bài thuộc chương **Kiểu và mô hình dữ liệu** của module **FUNCTIONAL_PROGRAMMING**. Nó kết nối tư duy hàm thuần, bất biến, hàm bậc cao và hợp thành với việc thiết kế dữ liệu: khi kiểu thể hiện đúng miền, các hàm nhận dữ liệu đó có ít trường hợp sai phải xử lý hơn. Chủ đề cũng tạo nền để hiểu `Option`/`Result`, *algebraic data types* (ADT), Functor/Monad và việc cô lập tác dụng phụ tại ranh giới hệ thống.

**Kết quả mong đợi:** Sau bài học, bạn có thể nhận ra mô hình “quá nhiều cờ và null”, biểu diễn lựa chọn bằng kiểu tổng, tổ hợp thông tin bằng kiểu tích, tạo value object qua constructor kiểm tra bất biến, chuyển dữ liệu đầu vào chưa được tin cậy thành dữ liệu miền hợp lệ, dùng kiểu để hạn chế thao tác ở trạng thái sai, kiểm thử luật bất biến, đồng thời biết **những gì kiểu không thể bảo đảm** trong hệ thống nhiều request và nhiều thread.

> **Thông điệp:** Đừng chỉ hỏi “tôi sẽ kiểm tra dữ liệu sai ở đâu?”. Hãy hỏi thêm **“vì sao kiểu này lại cho phép xây dữ liệu sai ngay từ đầu?”**. Đưa quy tắc ổn định vào cấu trúc kiểu; giữ những quy tắc phụ thuộc thời gian, database và quyền truy cập ở ranh giới có thể kiểm soát.

## 1. Phân biệt trạng thái có thể tạo với trạng thái có nghĩa

Xét một phiên bản đơn giản của đơn hàng:

~~~java
record OrderBad(
        String id,
        long amountCents,
        boolean pickup,
        boolean delivery,
        String deliveryStreet,
        String pickupStoreId,
        boolean paid,
        boolean cancelled
) {}
~~~

Chỉ cần nhìn chữ ký, ta có thể tạo:

~~~java
OrderBad impossible = new OrderBad(
        null,
        -10_000L,
        true,
        true,
        null,
        null,
        true,
        true
);
~~~

Không một quy tắc của Java `record` tự ngăn trạng thái này. Nhưng theo hợp đồng nghiệp vụ giả định:

- `id` phải có giá trị, không rỗng.
- `amountCents` phải dương.
- Đơn được **giao tận nơi hoặc nhận tại cửa hàng**, không phải cả hai.
- Giao tận nơi cần địa chỉ; nhận tại cửa hàng cần mã cửa hàng.
- Đơn **đã thanh toán** và **đã hủy trước khi thanh toán** không thể cùng là trạng thái hiện hành của một thực thể.

Trong `OrderBad`, người dùng API có thể biểu diễn nhiều giá trị không mang nghĩa hợp lệ. Khi số cờ tăng, số tổ hợp Boolean tăng theo hàm mũ:

\[
n\text{ cờ Boolean độc lập}\quad\Rightarrow\quad 2^n\text{ tổ hợp có thể biểu diễn}.
\]

Với bốn cờ có \(2^4=16\) tổ hợp; nếu nghiệp vụ chỉ chấp nhận ba, **13 tổ hợp không mong muốn** vẫn nằm trong miền kiểu. Tỉ lệ này là minh họa, không phải công thức nói mọi Boolean đều sai: chỉ khi chúng biểu diễn các lựa chọn loại trừ nhau thì cách dùng nhiều cờ tạo ra trạng thái vô nghĩa.

## 2. “Khó biểu diễn” khác “không thể sai trong mọi hoàn cảnh”

Một lời hứa hợp lý cần phân biệt ba tầng:

| Tầng | Ví dụ | Công cụ thường dùng |
| --- | --- | --- |
| **Cấu trúc/loại lựa chọn** | Hoặc giao, hoặc nhận tại quầy | `sealed interface` + các biến thể |
| **Bất biến trên giá trị** | Số tiền phải dương; ID không trắng | Value object + constructor/factory kiểm tra |
| **Quy tắc phụ thuộc bối cảnh** | Khách đủ hạn mức; tồn kho hiện tại; quyền thanh toán | Hàm nghiệp vụ, transaction, hệ thống quyền |

**Loại lựa chọn** thường có thể diễn đạt phần lớn ở compile time. **Bất biến giá trị** như “số tiền lớn hơn 0” thường phải kiểm tra runtime vì Java `long` vẫn chứa số âm. **Quy tắc phụ thuộc thế giới bên ngoài** phải được kiểm tra với trạng thái đáng tin cậy ở thời điểm phù hợp.

Do đó, mục tiêu không phải “xóa mọi lệnh `if`”, mà là:

1. Khi một giá trị đã được thẩm định thành kiểu miền, không cần lặp lại những kiểm tra cấu trúc ở mọi nơi.
2. Những nhánh không hợp lệ bị hạn chế ngay trong public API.
3. Những kiểm tra vẫn phải diễn ra có **vị trí và ý nghĩa rõ**.
4. Không tuyên bố compiler đã chứng minh điều gì mà hệ thống thực tế chưa bảo đảm.

## 3. Product type: chỉ ghép những dữ kiện thật sự đi cùng nhau

Một *product type* chứa **đồng thời** những thành phần. Trong Java, record là một cách biểu diễn trực tiếp:

~~~java
record Coordinates(double latitude, double longitude) {}

record Address(String street, String city) {}
~~~

Từ góc nhìn tập hợp, nếu trường đầu có miền \(A\), trường hai có miền \(B\), thì các cặp có miền:

\[
A\times B.
\]

Nhưng product type **không tự bảo đảm** mọi cặp giá trị hợp lệ. Với `Coordinates`, Java vẫn cho:

~~~java
new Coordinates(999.0, Double.NaN);
~~~

Phải bổ sung kiểm tra:

~~~java
record Coordinates(double latitude, double longitude) {
    Coordinates {
        if (!Double.isFinite(latitude)
                || !Double.isFinite(longitude)
                || latitude < -90.0 || latitude > 90.0
                || longitude < -180.0 || longitude > 180.0) {
            throw new IllegalArgumentException(
                    "Tọa độ không hợp lệ");
        }
    }
}
~~~

Chốt lại: **record tạo cấu trúc tích; constructor bảo vệ bất biến giá trị**. Chỉ viết `record` mà không thiết kế miền vẫn để trạng thái sai đi qua.

## 4. Sum type: mô hình hóa một trong nhiều lựa chọn

Một *sum type* diễn đạt **một trong các biến thể**, khác product type diễn đạt **có tất cả trường**.

Ví dụ một đơn hàng có hai cách nhận:

~~~java
sealed interface Fulfillment
        permits Delivery, Pickup {}

record Delivery(Address address)
        implements Fulfillment {}

record Pickup(String storeId)
        implements Fulfillment {}
~~~

Về mặt khái niệm:

\[
\operatorname{Fulfillment}
=
\operatorname{Delivery}(\operatorname{Address})
+
\operatorname{Pickup}(\operatorname{StoreId}).
\]

Ở đây dấu cộng là **lựa chọn kiểu tổng**, không phải phép cộng số học. Ta không cần hai cờ `isPickup`/`isDelivery` hay các trường “có khi null” thuộc hai nhánh.

Một giá trị `Fulfillment` sẽ là `Delivery` **hoặc** `Pickup`. Nó không thể đồng thời có cả hai nhánh thông qua cùng một object hợp lệ có kiểu đó. Nhưng vẫn cần bảo vệ `null` và các trường bên trong:

~~~java
import java.util.Objects;

record Address(String street, String city) {
    Address {
        Objects.requireNonNull(street);
        Objects.requireNonNull(city);
        if (street.isBlank() || city.isBlank()) {
            throw new IllegalArgumentException(
                    "Địa chỉ thiếu thông tin");
        }
    }
}

record StoreId(String value) {
    StoreId {
        Objects.requireNonNull(value);
        if (value.isBlank()) {
            throw new IllegalArgumentException(
                    "Mã cửa hàng rỗng");
        }
    }
}

record Delivery(Address address)
        implements Fulfillment {
    Delivery {
        Objects.requireNonNull(address);
    }
}

record Pickup(StoreId storeId)
        implements Fulfillment {
    Pickup {
        Objects.requireNonNull(storeId);
    }
}
~~~

Sau khi các constructor kiểm tra đúng, biểu thức kiểu miền bắt buộc người tạo chọn **đúng một phương thức** và cung cấp dữ liệu bắt buộc cho nhánh ấy.

## 5. Vì sao nhiều trường Optional chưa chắc là cách tốt?

Một thiết kế khác:

~~~java
import java.util.Optional;

record FulfillmentWithOptionals(
        boolean deliver,
        Optional<Address> deliveryAddress,
        Optional<StoreId> pickupStoreId
) {}
~~~

Có ba thành phần độc lập: một Boolean và hai Optional. Theo biểu diễn, vẫn có thể tạo:

~~~java
new FulfillmentWithOptionals(
        true,
        Optional.empty(),
        Optional.of(new StoreId("S-01"))
);
~~~

Đây là giao hàng nhưng không có địa chỉ và lại có mã quầy. `Optional` biểu diễn **sự vắng mặt**; nó không tự ràng buộc tương quan “nếu chọn Delivery thì Address phải có; nếu Pickup thì StoreId phải có”.

Khi lựa chọn là **loại trừ nhau**, sum type thường diễn đạt ý định trực tiếp hơn:

~~~java
Fulfillment shipping =
        new Delivery(new Address("12 Le Loi", "Da Nang"));

Fulfillment collection =
        new Pickup(new StoreId("STORE-01"));
~~~

`Optional` vẫn hữu ích cho các thuộc tính **thật sự tùy chọn** trong mọi nhánh, ví dụ ghi chú giao hàng. Không cần loại bỏ Optional hoàn toàn; cần đặt nó ở nơi “có hoặc không” là ý nghĩa nghiệp vụ thật.

## 6. Thay magic string bằng enum hoặc biến thể kiểu

Một model dùng chuỗi:

~~~java
record RawStatus(String status) {}

new RawStatus("PAIDD"); // Lỗi chính tả vẫn tạo được.
~~~

Nếu tập trạng thái hữu hạn và các trạng thái **không chứa dữ liệu khác nhau**, một `enum` có thể đủ:

~~~java
enum ReviewDecision {
    APPROVED,
    REJECTED,
    NEEDS_MORE_INFO
}
~~~

Nhưng nếu mỗi trường hợp yêu cầu dữ liệu khác nhau, enum đơn thuần có thể không đủ. Ví dụ:

- `Approved` cần `approvalReference`.
- `Rejected` cần `rejectionReason`.
- `NeedsMoreInfo` cần danh sách câu hỏi.

Một sum type chứa payload phù hợp hơn:

~~~java
import java.util.List;

sealed interface ReviewResult
        permits Approved, Rejected, NeedsMoreInfo {}

record Approved(String approvalReference)
        implements ReviewResult {}

record Rejected(String rejectionReason)
        implements ReviewResult {}

record NeedsMoreInfo(List<String> questions)
        implements ReviewResult {}
~~~

**Lưu ý:** những record này còn cần validate non-null, nonblank và defensive copy `questions`. Sum type bảo vệ **lựa chọn loại**; constructor bảo vệ **chi tiết mỗi loại**.

## 7. Bảo vệ bất biến của scalar bằng value object

Mô hình “primitive obsession” dùng nhiều `String` và `long` khó phân biệt:

~~~java
static void transfer(
        String sourceId,
        String destinationId,
        long cents
) {}
~~~

Compiler có thể chấp nhận đảo `sourceId` và `destinationId`; số tiền âm cũng hợp kiểu `long`.

Tạo kiểu có tên:

~~~java
import java.util.Objects;

record AccountId(String value) {
    AccountId {
        Objects.requireNonNull(value);
        if (value.isBlank()) {
            throw new IllegalArgumentException(
                    "AccountId rỗng");
        }
    }
}

record PositiveCents(long value) {
    PositiveCents {
        if (value <= 0L) {
            throw new IllegalArgumentException(
                    "Số tiền phải dương");
        }
    }
}
~~~

Khi đó:

~~~java
static void transfer(
        AccountId source,
        AccountId destination,
        PositiveCents amount
) {}
~~~

Caller không thể vô tình truyền `String` vào vị trí `AccountId` hay `long` âm trực tiếp vào `PositiveCents` mà không phải đi qua bước tạo value object.

**Giới hạn:** hai tham số `source` và `destination` vẫn cùng `AccountId` nên có thể bị đảo. Nếu nghiệp vụ cần phân biệt vai trò ở cấp compile time, có thể tạo `SourceAccountId` và `DestinationAccountId` hoặc một command record có field đặt tên; đừng tạo hai kiểu chỉ khác tên nếu khiến API khó dùng hơn lợi ích.

### Không mặc định mọi “0” đều sai

`PositiveCents` phù hợp cho một khoản thanh toán phải lớn hơn 0. Một số miền như **số dư** hoặc **mức giảm giá** có thể hợp lệ với 0; nên tạo kiểu/hợp đồng khác như `NonNegativeCents` thay vì lạm dụng một kiểu cho mọi số tiền.

## 8. Constructor kiểm tra bất biến: bảo vệ đúng nơi khởi tạo

Với Java 17 record, compact constructor giúp kiểm tra giá trị:

~~~java
import java.util.Objects;

record UserName(String value) {
    UserName {
        Objects.requireNonNull(value, "value");

        String normalized = value.strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException(
                    "Tên không được rỗng");
        }
        value = normalized;
    }
}
~~~

Khi gọi `new UserName("  An  ")`, trường `value` trong record được gán từ biến constructor đã chuẩn hóa. Sau đó mọi `UserName` tạo thành công đều có chuỗi không rỗng theo `strip`.

Hai chiến lược cần phân biệt:

- **Reject:** từ chối dữ liệu vi phạm điều kiện.
- **Normalize:** chuyển dữ liệu về dạng chuẩn rồi lưu.

Normalize không được xóa mất dữ liệu quan trọng một cách tùy tiện. Với ID phân biệt chữ hoa/thường hoặc chữ có dấu, không thể tự chuyển sang lower-case nếu hợp đồng chưa quy định.

### Có cần private constructor không?

Java record thường có constructor tương ứng với khả năng truy cập của record. Nếu bất biến chỉ được đặt ở một static factory nhưng constructor vẫn public và bỏ qua validation, caller có thể bypass factory.

Một nguyên tắc:

> **Mọi đường khởi tạo hợp lệ được công khai phải bảo vệ bất biến**.

Khi muốn chỉ có factory kiểm soát việc tạo và không muốn expose public constructor, một `final class` với constructor private có thể phù hợp hơn record. Tuy vậy serialization, ORM/reflection và các thư viện có quyền truy cập đặc biệt cần được xem xét ở ranh giới tin cậy; kiểu Java không phải lớp bảo mật tuyệt đối chống mọi cơ chế runtime.

## 9. Smart constructor: biến dữ liệu thô thành giá trị có nghĩa

Dữ liệu từ API, CSV, form hoặc database thường ở dạng chuỗi/chưa tin cậy:

~~~java
record RawPayment(String accountId, String amountText) {}
~~~

Không nên truyền trực tiếp `RawPayment` tới toàn bộ lõi nghiệp vụ rồi mỗi nơi tự parse lại. Một **smart constructor** nhận dữ liệu thô, validate và trả **một giá trị đã được kiểm tra** hoặc lỗi:

~~~text
RawPayment
   |
   +-- parse accountId
   +-- parse amountText
   +-- validate amount > 0
   |
   +-- SUCCESS --> Payment(AccountId, PositiveCents)
   |
   '-- FAILURE --> danh sách FieldIssue
~~~

Sau khi chuyển thành `Payment`, những hàm nhận kiểu `Payment` không còn cần kiểm tra lại “có phải một chuỗi số hay không?” hoặc “ID có rỗng không?”, miễn model được đóng kín và mọi constructor đều bảo vệ bất biến.

Không phải mọi dữ liệu invalid phải làm chương trình ném exception. Với lỗi nhập liệu dự kiến, trả một kiểu **Result/Validation** giúp caller báo được field và lý do để người dùng sửa.

## 10. Kiểu kết quả có lỗi: chọn đúng một nhánh

Nếu parser trả `null` khi thất bại, caller có thể quên kiểm tra. Nếu parser trả cả `value` và `error` như hai field độc lập, có thể tồn tại trạng thái “có cả kết quả lẫn lỗi”.

Một kiểu tổng thể hiện **thành công hoặc thất bại**:

~~~java
import java.util.List;
import java.util.Objects;

sealed interface Validation<T>
        permits Accepted, Rejected {}

record Accepted<T>(T value)
        implements Validation<T> {
    Accepted {
        Objects.requireNonNull(value);
    }
}

record Rejected<T>(List<FieldIssue> issues)
        implements Validation<T> {
    Rejected {
        issues = List.copyOf(issues);
        if (issues.isEmpty()) {
            throw new IllegalArgumentException(
                    "Rejected phải có ít nhất một lỗi");
        }
    }
}

record FieldIssue(
        String field,
        String code,
        String message
) {
    FieldIssue {
        Objects.requireNonNull(field);
        Objects.requireNonNull(code);
        Objects.requireNonNull(message);
        if (field.isBlank() || code.isBlank()) {
            throw new IllegalArgumentException(
                    "FieldIssue thiếu tên/mã");
        }
    }
}
~~~

Một giá trị `Validation<Payment>` chỉ có một trong hai hình dạng:

~~~text
Accepted(Payment(...))
Rejected([FieldIssue(...), ...])
~~~

Không có nhánh thứ ba “thành công nhưng kèm lỗi” trong cấu trúc này. Kiểu `Rejected` yêu cầu **ít nhất một issue**, ngăn thất bại không kèm nguyên nhân. Vì `List.copyOf` là shallow copy, phần tử `FieldIssue` cũng phải bất biến để giữ báo cáo lỗi ổn định — record ở đây chỉ chứa String bất biến.

### Fail-fast hay tích lũy?

Nếu hai trường input có thể kiểm tra độc lập (ví dụ tên và email), có thể **tích lũy** cả hai lỗi để người dùng sửa một lần. Nếu bước B cần giá trị hợp lệ của A (ví dụ cần token hợp lệ để truy cập một tài nguyên), thường phải **fail-fast theo quan hệ phụ thuộc**; không thể chạy validation dựa trên A chưa hợp lệ.

`Result/Either` được dùng trong các chuỗi tính toán phụ thuộc; `Validation` có thể tích lũy lỗi kiểm tra độc lập. Tên kiểu không tự quyết định cơ chế: cần thiết kế rõ phương thức `map`, `flatMap` hoặc `ap` và luật ghép của ứng dụng.

## 11. Dữ liệu ở biên và dữ liệu trong lõi không phải cùng kiểu

Một DTO nhận từ HTTP có thể dùng chuỗi và các trường nullable vì nó phản ánh **thế giới đầu vào không tin cậy**:

~~~java
record RawOrder(
        String id,
        String totalCents,
        String fulfillmentKind,
        String street,
        String city,
        String storeId
) {}
~~~

Điều này **không nhất thiết là sai thiết kế** ở tầng biên. DTO biểu diễn những gì người dùng đã gửi, bao gồm cả dữ liệu chưa hoàn chỉnh để thông báo lỗi. Vấn đề xảy ra nếu dùng nó như **kiểu miền đã hợp lệ** xuyên suốt hệ thống.

Một ranh giới rõ ràng:

~~~text
HTTP / CSV / User input
        |
        v
RawOrder (có thể sai, chứa null)
        |
        v
parse + validate + normalize
        |
        +--> Rejected<FieldIssue> -> trả lỗi an toàn
        |
        '--> Accepted<DraftOrder> -> domain core
                                |
                                v
                           pure functions
                                |
                                v
                         effectful adapters
~~~

Trong core, không cần lặp lại `if (order.fulfillmentKind().equals("DELIVERY"))` để quyết định nhánh. Thay vào đó, mô hình `Fulfillment` bảo đảm chỉ có một trong các biến thể hợp lệ.

## 12. Mô hình những trường phụ thuộc lựa chọn

Giả sử loại nhận hàng thay đổi dữ liệu bắt buộc. Mô hình xấu:

~~~java
record ShippingBad(
        String mode,
        String street,
        String city,
        String storeId
) {}
~~~

Các tổ hợp không mong muốn:

| mode | street/city | storeId | Có hợp lệ không? |
| --- | --- | --- | --- |
| DELIVERY | Đủ | Trống | Có |
| DELIVERY | Thiếu | Trống | Không |
| DELIVERY | Đủ | Có | Không nếu quy ước cấm field thừa |
| PICKUP | Trống | Có | Có |
| PICKUP | Đủ | Có | Không nếu quy ước cấm field thừa |
| UNKNOWN | Bất kỳ | Bất kỳ | Không |

Một sum type đưa quan hệ vào **cấu trúc**:

~~~java
sealed interface Fulfillment
        permits Delivery, Pickup {}

record Delivery(Address address)
        implements Fulfillment {}

record Pickup(StoreId storeId)
        implements Fulfillment {}
~~~

Những constructor của `Delivery`, `Pickup` phải kiểm tra `Objects.requireNonNull`, còn `Address`/`StoreId` phải kiểm tra giá trị của chúng. Sau đó không tồn tại object `Delivery` hợp lệ mà “bắt buộc có storeId” hay `Pickup` hợp lệ với “cần address”; đây là hai kiểu payload khác nhau ngay từ chữ ký.

**Còn một quyết định nghiệp vụ riêng:** Với DTO RawOrder có field `street` gửi kèm `PICKUP`, bạn **từ chối** field thừa hay **bỏ qua**? Kiểu miền loại bỏ khả năng lưu trạng thái mâu thuẫn, nhưng quy tắc chuyển từ DTO thô sang kiểu miền vẫn phải do parser xác định.

## 13. Trạng thái theo thời gian: đừng chỉ gắn thêm cờ Boolean

Một đơn hàng có vòng đời:

~~~text
Draft --submit--> Submitted --pay--> Paid
                       |
                       '--cancel--> Cancelled
~~~

Một thiết kế dùng `boolean submitted`, `boolean paid`, `boolean cancelled` tạo ra hàng loạt tổ hợp vô nghĩa: `paid=true` trong lúc `submitted=false`, hoặc `paid=true` và `cancelled=true` nếu hủy chỉ hợp lệ trước thanh toán.

Một mô hình tốt có thể biểu diễn **trạng thái hiện hành bằng một biến thể**:

~~~java
sealed interface OrderState
        permits Draft, Submitted, Paid, Cancelled {}

record Draft(/* nội dung chuẩn bị */)
        implements OrderState {}

record Submitted(Draft original)
        implements OrderState {}

record Paid(Submitted original, PaymentRef payment)
        implements OrderState {}

record Cancelled(Submitted original, CancelReason reason)
        implements OrderState {}
~~~

Đây là bản **phác thảo**; trong chương trình hoàn chỉnh ở mục 18, `Draft` và các value object được định nghĩa đầy đủ. Từ kiểu này, một OrderState hợp lệ chỉ là một trong bốn nhánh. Nhánh `Paid` luôn mang tham chiếu tới một `Submitted` và bằng chứng thanh toán; `Cancelled` mang lý do hủy.

**Cảnh báo quan trọng:** Việc tạo một object `Paid` không tự bảo đảm đã có giao dịch thanh toán thật trong database hay payment gateway. Kiểu chỉ mô tả **dữ liệu và quan hệ được cung cấp**; bằng chứng được tin cậy đến đâu còn phụ thuộc ranh giới và quyền tạo nó.

## 14. Typestate: chuyển trạng thái bằng hàm có kiểu đầu vào chặt

Một kiểu tổng `OrderState` giúp **phân biệt các biến thể**. Có thể tiến thêm bằng cách đặt **tham số đầu vào của thao tác** là đúng kiểu trạng thái được phép.

~~~java
static Submitted submit(Draft draft) {
    return new Submitted(draft);
}

static Paid pay(
        Submitted submitted,
        PaymentRef reference
) {
    return new Paid(submitted, reference);
}

static Cancelled cancel(
        Submitted submitted,
        CancelReason reason
) {
    return new Cancelled(submitted, reason);
}
~~~

Khi đó:

~~~java
Draft draft = ...;

// Không biên dịch vì pay cần Submitted, không nhận Draft:
// Paid paid = pay(draft, new PaymentRef("PAY-001"));

Submitted submitted = submit(draft);
Paid paid = pay(submitted, new PaymentRef("PAY-001"));
~~~

Đây là dạng **typestate** đơn giản: trạng thái hiện tại quyết định các phương thức hợp lệ. Nếu mọi thao tác đi qua API kiểu hóa, rất nhiều lỗi gọi nhầm trạng thái bị phát hiện ngay khi biên dịch.

### Những điều typestate Java chưa bảo đảm

Java không có **linear/affine ownership types** tổng quát, nên lời gọi `submit(draft)` **không tiêu thụ** object `draft`; caller vẫn giữ tham chiếu đó. Tương tự, caller có thể giữ `submitted`, gọi `pay(submitted,...)` hai lần hoặc vừa `pay` vừa `cancel` bằng cùng tham chiếu cũ. Các thao tác đó có thể tạo ra nhiều value object mô tả những lịch sử khác nhau.

Để bảo đảm **mỗi đơn chỉ được chuyển trạng thái một lần** trong hệ thống có concurrency, cần một **nguồn sự thật** và cơ chế như optimistic locking/version check, conditional update, transaction hoặc idempotency key. Typestate giúp xây API và phép tính thuần đúng hơn; nó **không thay thế atomic commit**.

## 15. Phân biệt “bất biến của object” và “bất biến của thực thể kinh doanh”

Một value object `Submitted` có thể bất biến: sau khi tạo, field của nó không thay đổi. Nhưng một thực thể nghiệp vụ “đơn hàng O-101” có thể tiến qua nhiều phiên bản:

~~~text
O-101 @ revision=1  -> Draft
O-101 @ revision=2  -> Submitted
O-101 @ revision=3  -> Paid
~~~

Những object đại diện từng phiên bản có thể đều bất biến, trong khi **trạng thái mới nhất của thực thể** thay đổi qua transaction.

Trong kiến trúc functional core / imperative shell:

- **Core thuần:** nhận state hiện hành đã được xác thực cùng event/command, quyết định state mới hoặc lỗi.
- **Shell hiệu ứng:** đọc record từ database, xác thực quyền, lấy version, gọi core rồi commit bằng điều kiện phiên bản.
- **Phần ghi nhận:** lưu event/log/transaction ID khi giao dịch thành công.

Mô hình này không biến tác dụng phụ thành hư vô. Nó làm rõ **đường biên nơi hiệu ứng thực sự xảy ra**, giúp kiểm thử quyết định miền mà không cần database.

## 16. Sealed type làm miền biến thể đóng, nhưng phải xử lý tất cả nhánh

Một `sealed interface` chỉ cho phép các subtype liệt kê trong `permits`, và các subtype trực tiếp phải khai báo cách kế thừa phù hợp (`final`, `sealed` hoặc `non-sealed`). Record là `final` ngầm định, rất tiện cho biến thể có dữ liệu.

Ví dụ với Java 17, không cần dùng pattern-matching `switch` dạng preview:

~~~java
static String describe(OrderState state) {
    if (state instanceof Draft draft) {
        return "Draft " + draft.id();
    }
    if (state instanceof Submitted submitted) {
        return "Submitted "
                + submitted.draft().id();
    }
    if (state instanceof Paid paid) {
        return "Paid "
                + paid.submitted().draft().id();
    }
    if (state instanceof Cancelled cancelled) {
        return "Cancelled "
                + cancelled.submitted().draft().id();
    }
    throw new IllegalStateException(
            "Trạng thái chưa được xử lý");
}
~~~

Đây là **mã minh họa ý tưởng**, còn `Draft` đầy đủ và `id()` xem mục 18. Với pattern matching `instanceof` đã có trong Java 17, ta truy cập đúng payload cho từng nhánh mà không ép kiểu thủ công.

**Điểm cần phân biệt:** Việc kiểu là sealed **không khiến một chuỗi `if/else` tự được compiler kiểm tra exhaustive** theo cách một số ngôn ngữ FP có pattern matching toàn phần. Pattern-matching `switch` cho sealed types có hỗ trợ tùy phiên bản Java; trong Java 17, một số cú pháp pattern `switch` là **preview**, không nên đưa thành code mặc định Java 17 nếu không bật preview. Khi thêm biến thể mới, cần xem xét lại mọi hàm xử lý trạng thái.

## 17. Những bất biến định lượng và liên trường không thể chỉ bằng tên kiểu

Giả sử một đơn hàng có `totalCents` và `currency`. Một value object có thể yêu cầu tổng dương:

~~~java
record PositiveCents(long value) {
    PositiveCents {
        if (value <= 0) {
            throw new IllegalArgumentException(
                    "Giá trị phải dương");
        }
    }
}
~~~

Nhưng những luật khác khó hơn:

- Tổng phải bằng tổng các dòng hàng trừ khuyến mại, cộng thuế và phí.
- Mọi dòng tiền phải cùng loại tiền tệ khi cộng.
- Mã sản phẩm phải tồn tại trong catalog được cấp phép.
- Số lượng đặt không vượt tồn kho tại thời điểm commit.
- Địa chỉ giao phải nằm trong vùng được hỗ trợ ở ngày giao.

Để kiểm tra **cùng tiền tệ**, có thể xây `Money(long minorUnits, Currency currency)` với `Currency` là enum và định nghĩa `add` từ chối trộn currency. Điều đó vẫn là một **runtime invariant**, trừ khi dùng các kiểu chuyên biệt cho từng loại tiền và giới hạn cách xây dựng. Java generics không tự biết rằng hai giá trị `String currencyCode` phải bằng nhau.

Khi tiền có số thập phân khác nhau theo loại tiền, không mặc định mọi currency dùng cùng scale hay chỉ dùng cents; `PositiveCents` trong ví dụ này là một miền tiền đơn giản đã cố định đơn vị. Thiết kế model phải dựa vào yêu cầu sản phẩm thật, không dựa trên giả định chung về mọi hệ thống thanh toán.

## 18. Java 17 hoàn chỉnh: từ dữ liệu thô tới kiểu miền hợp lệ

Bài toán: nhận một `RawOrder` có thể sai từ form/JSON rồi chuyển thành `Draft`. Đơn chỉ có **một cách nhận** (giao tận nơi hoặc lấy tại cửa hàng), tổng tiền phải dương. Sau khi parse thành công, API chỉ cho phép `submit(Draft)`, `pay(Submitted,...)` hoặc `cancel(Submitted,...)`.

Lưu mã sau vào **`LegalStatesDemo.java`**. Đoạn này độc lập, chỉ dùng JDK 17; các ví dụ `OrderState` ở mục 13–16 là cách lý giải, còn đây là phiên bản có thể đặt nguyên trong một tệp Java để thử.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class LegalStatesDemo {
    private LegalStatesDemo() {}

    // 1. Value objects: dữ liệu đã được kiểm tra.
    record OrderId(String value) {
        OrderId {
            Objects.requireNonNull(value, "orderId");
            if (value.isBlank()) {
                throw new IllegalArgumentException(
                        "Mã đơn không được rỗng");
            }
        }
    }

    record PositiveCents(long value) {
        PositiveCents {
            if (value <= 0L) {
                throw new IllegalArgumentException(
                        "Số tiền phải dương");
            }
        }
    }

    record Address(String street, String city) {
        Address {
            Objects.requireNonNull(street, "street");
            Objects.requireNonNull(city, "city");
            if (street.isBlank() || city.isBlank()) {
                throw new IllegalArgumentException(
                        "Địa chỉ không đầy đủ");
            }
        }
    }

    record StoreId(String value) {
        StoreId {
            Objects.requireNonNull(value, "storeId");
            if (value.isBlank()) {
                throw new IllegalArgumentException(
                        "Mã cửa hàng rỗng");
            }
        }
    }

    record PaymentRef(String value) {
        PaymentRef {
            Objects.requireNonNull(value, "paymentRef");
            if (value.isBlank()) {
                throw new IllegalArgumentException(
                        "Mã thanh toán rỗng");
            }
        }
    }

    record CancelReason(String value) {
        CancelReason {
            Objects.requireNonNull(value, "cancelReason");
            if (value.isBlank()) {
                throw new IllegalArgumentException(
                        "Lý do hủy rỗng");
            }
        }
    }

    // 2. Kiểu tổng cho một trong hai cách nhận.
    sealed interface Fulfillment
            permits Delivery, Pickup {}

    record Delivery(Address address)
            implements Fulfillment {
        Delivery {
            Objects.requireNonNull(address, "address");
        }
    }

    record Pickup(StoreId storeId)
            implements Fulfillment {
        Pickup {
            Objects.requireNonNull(storeId, "storeId");
        }
    }

    // 3. Kiểu tổng và typestate của vòng đời.
    sealed interface OrderState
            permits Draft, Submitted, Paid, Cancelled {}

    record Draft(
            OrderId id,
            PositiveCents amount,
            Fulfillment fulfillment
    ) implements OrderState {
        Draft {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(amount, "amount");
            Objects.requireNonNull(
                    fulfillment, "fulfillment");
        }
    }

    record Submitted(Draft draft)
            implements OrderState {
        Submitted {
            Objects.requireNonNull(draft, "draft");
        }
    }

    record Paid(
            Submitted submitted,
            PaymentRef payment
    ) implements OrderState {
        Paid {
            Objects.requireNonNull(
                    submitted, "submitted");
            Objects.requireNonNull(payment, "payment");
        }
    }

    record Cancelled(
            Submitted submitted,
            CancelReason reason
    ) implements OrderState {
        Cancelled {
            Objects.requireNonNull(
                    submitted, "submitted");
            Objects.requireNonNull(reason, "reason");
        }
    }

    // 4. Đầu vào thô tại ranh giới: có thể null/sai.
    record RawOrder(
            String id,
            String amountText,
            String fulfillmentKind,
            String street,
            String city,
            String storeId
    ) {}

    enum ErrorCode {
        MISSING_ORDER_ID,
        INVALID_AMOUNT,
        UNKNOWN_FULFILLMENT,
        MISSING_ADDRESS,
        MISSING_STORE_ID,
        UNEXPECTED_STORE_ID,
        UNEXPECTED_ADDRESS
    }

    record Issue(
            String field,
            ErrorCode code,
            String message
    ) {
        Issue {
            Objects.requireNonNull(field, "field");
            Objects.requireNonNull(code, "code");
            Objects.requireNonNull(message, "message");
            if (field.isBlank()) {
                throw new IllegalArgumentException(
                        "Tên field rỗng");
            }
        }
    }

    // 5. Một trong hai: giá trị hợp lệ hoặc lỗi.
    sealed interface Validation<T>
            permits Accepted, Rejected {}

    record Accepted<T>(T value)
            implements Validation<T> {
        Accepted {
            Objects.requireNonNull(value, "value");
        }
    }

    record Rejected<T>(List<Issue> issues)
            implements Validation<T> {
        Rejected {
            issues = List.copyOf(issues);
            if (issues.isEmpty()) {
                throw new IllegalArgumentException(
                        "Rejected phải có lỗi");
            }
        }
    }

    static String cleaned(String text) {
        if (text == null) {
            return null;
        }
        String stripped = text.strip();
        return stripped.isEmpty() ? null : stripped;
    }

    // 6. Smart constructor: parse/validate ở biên.
    static Validation<Draft> parse(RawOrder raw) {
        Objects.requireNonNull(raw, "raw");
        List<Issue> issues = new ArrayList<>();

        String id = cleaned(raw.id());
        if (id == null) {
            issues.add(new Issue(
                    "id",
                    ErrorCode.MISSING_ORDER_ID,
                    "Cần mã đơn"));
        }

        Long amount = null;
        String amountText = cleaned(raw.amountText());

        if (amountText == null) {
            issues.add(new Issue(
                    "amountText",
                    ErrorCode.INVALID_AMOUNT,
                    "Cần số tiền dương"));
        } else {
            try {
                long value = Long.parseLong(amountText);
                if (value <= 0L) {
                    issues.add(new Issue(
                            "amountText",
                            ErrorCode.INVALID_AMOUNT,
                            "Số tiền phải lớn hơn 0"));
                } else {
                    amount = value;
                }
            } catch (NumberFormatException invalid) {
                issues.add(new Issue(
                        "amountText",
                        ErrorCode.INVALID_AMOUNT,
                        "Số tiền phải là số nguyên long"));
            }
        }

        Fulfillment method = null;
        String kind = cleaned(raw.fulfillmentKind());
        String street = cleaned(raw.street());
        String city = cleaned(raw.city());
        String storeId = cleaned(raw.storeId());

        if ("DELIVERY".equals(kind)) {
            if (street == null || city == null) {
                issues.add(new Issue(
                        "street/city",
                        ErrorCode.MISSING_ADDRESS,
                        "Giao tận nơi cần địa chỉ"));
            }
            if (storeId != null) {
                issues.add(new Issue(
                        "storeId",
                        ErrorCode.UNEXPECTED_STORE_ID,
                        "Delivery không nhận storeId"));
            }
            if (street != null && city != null
                    && storeId == null) {
                method = new Delivery(
                        new Address(street, city));
            }
        } else if ("PICKUP".equals(kind)) {
            if (storeId == null) {
                issues.add(new Issue(
                        "storeId",
                        ErrorCode.MISSING_STORE_ID,
                        "Nhận tại quầy cần storeId"));
            }
            if (street != null || city != null) {
                issues.add(new Issue(
                        "street/city",
                        ErrorCode.UNEXPECTED_ADDRESS,
                        "Pickup không nhận địa chỉ giao"));
            }
            if (storeId != null
                    && street == null && city == null) {
                method = new Pickup(new StoreId(storeId));
            }
        } else {
            issues.add(new Issue(
                    "fulfillmentKind",
                    ErrorCode.UNKNOWN_FULFILLMENT,
                    "Chỉ chấp nhận DELIVERY hoặc PICKUP"));
        }

        if (!issues.isEmpty()) {
            return new Rejected<>(issues);
        }

        // Chỉ tới đây khi id, amount, method hợp lệ.
        return new Accepted<>(
                new Draft(
                        new OrderId(id),
                        new PositiveCents(amount),
                        method
                )
        );
    }

    // 7. Hàm chuyển trạng thái có kiểu đầu vào chặt.
    static Submitted submit(Draft draft) {
        return new Submitted(draft);
    }

    static Paid pay(
            Submitted submitted,
            PaymentRef payment
    ) {
        return new Paid(submitted, payment);
    }

    static Cancelled cancel(
            Submitted submitted,
            CancelReason reason
    ) {
        return new Cancelled(submitted, reason);
    }

    static String describe(OrderState state) {
        Objects.requireNonNull(state, "state");

        if (state instanceof Draft draft) {
            return "Draft " + draft.id().value();
        }
        if (state instanceof Submitted submitted) {
            return "Submitted "
                    + submitted.draft().id().value();
        }
        if (state instanceof Paid paid) {
            return "Paid "
                    + paid.submitted().draft().id().value();
        }
        if (state instanceof Cancelled cancelled) {
            return "Cancelled "
                    + cancelled.submitted().draft()
                            .id().value();
        }

        throw new IllegalStateException("Unknown state");
    }

    static void check(
            boolean condition,
            String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        RawOrder delivery = new RawOrder(
                "O-101",
                "15000",
                "DELIVERY",
                "28 Hai Ba Trung",
                "Ho Chi Minh City",
                null
        );

        Validation<Draft> parsed = parse(delivery);

        Draft expected = new Draft(
                new OrderId("O-101"),
                new PositiveCents(15_000L),
                new Delivery(new Address(
                        "28 Hai Ba Trung",
                        "Ho Chi Minh City"
                ))
        );

        check(parsed instanceof Accepted<?>,
                "Phải parse được đơn hợp lệ");

        if (parsed instanceof Accepted<?> accepted) {
            check(expected.equals(accepted.value()),
                    "Parser phải trả đúng Draft");
        }

        Submitted submitted = submit(expected);
        Paid paid = pay(
                submitted, new PaymentRef("P-001"));

        check(describe(paid).equals("Paid O-101"),
                "Đơn đã thanh toán");

        // Không biên dịch vì pay chỉ nhận Submitted:
        // pay(expected, new PaymentRef("P-002"));

        RawOrder invalid = new RawOrder(
                "",
                "-10",
                "PICKUP",
                "Extra street",
                null,
                null
        );

        Validation<Draft> rejected = parse(invalid);
        check(rejected instanceof Rejected<?>,
                "Dữ liệu sai phải tạo Rejected");

        if (rejected instanceof Rejected<?> failure) {
            check(failure.issues().size() >= 3,
                    "Phải báo nhiều lỗi độc lập");
        }

        Draft pickup = new Draft(
                new OrderId("O-102"),
                new PositiveCents(20_000L),
                new Pickup(new StoreId("STORE-01"))
        );

        Cancelled cancelled = cancel(
                submit(pickup),
                new CancelReason("Khách đổi kế hoạch")
        );

        check(describe(cancelled)
                        .equals("Cancelled O-102"),
                "Hủy đơn chưa thanh toán");

        System.out.println(
                "PASS: value objects, ADTs, validation, typestate"
        );
    }
}
~~~

### Những điều đoạn code bảo vệ

1. `Draft` không thể tạo hợp lệ nếu thiếu `OrderId`, `PositiveCents` hoặc `Fulfillment`.
2. `Delivery` bắt buộc có `Address`; `Pickup` bắt buộc có `StoreId`.
3. `Paid` chứa `Submitted` và `PaymentRef`; `Cancelled` chứa `Submitted` và `CancelReason`.
4. Hàm `pay` **không nhận `Draft`** theo chữ ký; gọi nhầm như comment không biên dịch.
5. `RawOrder` có thể sai vì nó nằm ở biên; `parse` trả `Accepted` hoặc `Rejected` và có thể tích lũy lỗi các trường độc lập.
6. Báo cáo lỗi `Rejected` là danh sách bất biến; `Issue` có mã lỗi ổn định phù hợp cho API/test.
7. `record` có equality theo value cho những field ở đây; các value object chứa String, số nguyên và record bất biến khác.

### Những gì chương trình chưa chứng minh

- **Đã thu được tiền thật:** `new PaymentRef("P-001")` chỉ là giá trị; cần tích hợp gateway, chữ ký/chứng cứ và quyền ở shell.
- **Chống thanh toán/hủy lặp:** caller còn tham chiếu `Submitted` có thể gọi nhiều lần. Cần transaction, concurrency control, version và idempotency.
- **Địa chỉ có tồn tại:** chuỗi không trắng chưa xác minh thực địa hay phạm vi vận chuyển.
- **Số tiền có đúng với giỏ hàng:** `PositiveCents` chỉ bảo vệ miền dương, không so với phép tính tổng các dòng hàng.
- **Chống mọi bypass:** reflection/serialization và mã cùng package có thể tạo object theo những đường khác; constructor vẫn kiểm tra một phần, nhưng authorization là vấn đề riêng.
- **Mọi quy tắc theo thời gian:** thanh toán quá hạn, tồn kho và hạn mức tài khoản là quy tắc runtime.

Đây là một **lõi mô hình hóa** để học cách khóa phần lớn trạng thái cấu trúc sai; không phải ứng dụng thanh toán production đầy đủ.

## 19. Đọc mô hình theo chiều “ít chỗ phải kiểm tra hơn”

So sánh hai chữ ký:

~~~java
// Trước: phải tự giải thích cờ và field null ở mỗi nơi.
static void charge(OrderBad order) { /* ... */ }

// Sau: hàm yêu cầu một trạng thái cụ thể.
static Paid pay(
        Submitted submitted,
        PaymentRef reference
) { /* ... */ }
~~~

Bản đầu cho phép nhận một object có thể đồng thời `paid=true` và `cancelled=true`, buộc `charge` tự xét mọi tổ hợp. Bản sau không cần tự hỏi **“đã submit hay chưa?”** vì kiểu `Submitted` đã nói rõ điều đó.

Nhưng nếu hàm `pay` yêu cầu quyền và thông tin tài khoản thực, nó vẫn phải kiểm tra **các điều kiện bên ngoài**, ví dụ chủ sở hữu đơn hoặc trạng thái transaction hiện hành. “Không cần kiểm tra lại cấu trúc” không có nghĩa “không cần xử lý lỗi nghiệp vụ”.


## 20. Bất biến sâu: field final không đủ nếu chứa đối tượng mutable

Một `record` có field `List<Line>` thường được xem là model dữ liệu bất biến. Nhưng nếu constructor lưu trực tiếp List mutable:

~~~java
import java.util.List;

record OrderLinesBad(List<String> items) {}

List<String> source =
        new java.util.ArrayList<>(List.of("A"));

OrderLinesBad order = new OrderLinesBad(source);
source.add("B");

System.out.println(order.items()); // [A, B]
~~~

Các trường record là `final` nhưng **thứ được giữ là một tham chiếu**, không phải snapshot nội dung. Khi một kiểu hứa bất biến, cần bảo vệ đường alias:

~~~java
import java.util.List;
import java.util.Objects;

record OrderLines(List<String> items) {
    OrderLines {
        Objects.requireNonNull(items, "items");
        items = List.copyOf(items);
        if (items.isEmpty()) {
            throw new IllegalArgumentException(
                    "Phải có ít nhất một dòng");
        }
    }
}
~~~

Với `String` bất biến, List snapshot ở trên đủ để giữ bất biến cấu trúc/nội dung. Nếu `Line` chứa `MutablePrice` hoặc object có setter, `List.copyOf` chỉ copy **cấu trúc List**, không sâu vào từng phần tử; phải snapshot từng item thành value object.

**Quy tắc:** Bất biến phải đúng cho **toàn bộ đồ thị dữ liệu có thể quan sát**, không chỉ field ngoài. Một hàm nghiệp vụ nhận `OrderLines` có thể được suy luận như hàm thuần nếu object và mọi thành phần cần dùng đều bất biến, không đọc state bên ngoài và không thực hiện side effect.

## 21. Không thay mọi null bằng Optional rồi tưởng mô hình đã đúng

Có hai ý nghĩa hoàn toàn khác của “không có dữ liệu”:

1. **Vắng mặt hợp lệ:** Người dùng có thể không nhập ghi chú. `Optional<String>` có thể phù hợp.
2. **Dữ liệu bắt buộc nhưng chưa hợp lệ:** Đơn `DELIVERY` không có `Address` phải là **lỗi parse/validation**, không trở thành một `Delivery(Optional.empty())` hợp lệ.

Một thiết kế không phù hợp:

~~~java
record DeliveryBad(
        java.util.Optional<Address> address
) {}
~~~

Nếu mọi `Delivery` cần address, `Optional` chỉ làm mở rộng miền kiểu tới trường hợp không có địa chỉ, rồi ép mọi caller phải xử lý trường hợp vốn không hợp lệ.

Nên viết:

~~~java
record Delivery(Address address) {
    Delivery {
        java.util.Objects.requireNonNull(
                address, "address");
    }
}
~~~

Với tính năng ghi chú giao có thể thiếu:

~~~java
record DeliveryNote(String text) {}

record DeliveryWithNote(
        Address address,
        java.util.Optional<DeliveryNote> note
) {
    DeliveryWithNote {
        java.util.Objects.requireNonNull(address);
        java.util.Objects.requireNonNull(note);
    }
}
~~~

Ở đây note tùy chọn **thật sự là một trạng thái có nghĩa**. Nhưng nhớ `Optional` là một object reference; Java vẫn có thể truyền `null` cho chính field Optional nếu constructor không từ chối.

### Khi dùng sealed type thay Optional?

- `Optional<T>` tương đương lựa chọn “None hoặc Some(T)” về mặt ý nghĩa.
- Khi các biến thể có **cách xử lý khác nhau hoặc payload khác nhau**, sealed type với tên miền như `Pickup`/`Delivery` thường diễn đạt rõ hơn.
- Không cần xây một sealed interface riêng cho mọi trường thật sự optional; tránh biến một model đơn giản thành quá nhiều class không có thông tin mới.

## 22. Chỉ phát sinh giá trị từ một điểm kiểm soát

Một kiểu `PositiveAmount` tốt hơn `long` thuần, nhưng người dùng vẫn có thể cố bypass qua những đường không mong muốn nếu API lộ nhiều đường tạo.

Phương án class với constructor private và static factory:

~~~java
import java.util.Objects;

public final class EmailAddress {
    private final String value;

    private EmailAddress(String value) {
        this.value = value;
    }

    public static EmailAddress parse(String raw) {
        Objects.requireNonNull(raw, "raw");

        String normalized = raw.strip();

        if (!normalized.contains("@")
                || normalized.startsWith("@")
                || normalized.endsWith("@")) {
            throw new IllegalArgumentException(
                    "Email không hợp lệ theo quy tắc mẫu");
        }

        return new EmailAddress(normalized);
    }

    public String value() {
        return value;
    }

    @Override
    public String toString() {
        return value;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof EmailAddress email
                && value.equals(email.value);
    }

    @Override
    public int hashCode() {
        return value.hashCode();
    }
}
~~~

**Chú ý:** validation email ở đây chỉ là **ví dụ đơn giản để học factory**, không phải bộ parser email chuẩn và không bảo đảm email tồn tại hay người dùng sở hữu địa chỉ. Quy tắc production cần chính sách domain, chuẩn/đặc thù hệ thống và bước xác minh ngoài.

Với constructor private, code Java thông thường bên ngoài không thể gọi `new EmailAddress("...")`; phải đi qua `parse`. Đây là **khả năng kiểm soát đường khởi tạo ở mức API**. Nó không tự thay thế xác thực quyền, không đảm bảo dữ liệu deserialization/ORM luôn đi qua factory, và không chống mọi cơ chế reflection/unsafe.

### Có nên để smart constructor trả exception hay Result?

Nếu input do lập trình viên gọi sai (vi phạm precondition nội bộ), exception có thể phù hợp. Nếu input đến từ người dùng và thất bại dự kiến, một factory kiểu:

~~~java
static Validation<EmailAddress> validateEmail(String raw) { ... }
~~~

có thể báo lỗi có cấu trúc hơn. Dù chọn cách nào, **chỉ giá trị đã qua kiểm tra** mới đi sâu vào core.

## 23. Enum hay sealed hierarchy: chọn mức biểu đạt đủ dùng

Giả sử một trường chỉ có ba giá trị, không mang payload:

~~~java
enum Currency {
    VND, USD, EUR
}
~~~

Dùng `enum` là đủ nếu không cần dữ liệu riêng cho mỗi biến thể. Nhưng một kết quả xác minh định danh có payload khác nhau:

~~~java
sealed interface VerificationResult
        permits Verified, Failed, Pending {}

record Verified(String reference)
        implements VerificationResult {}

record Failed(String code)
        implements VerificationResult {}

record Pending(long nextCheckAtEpochMillis)
        implements VerificationResult {}
~~~

Khi có payload, sealed hierarchy tránh các field kiểu “nếu `status==VERIFIED` thì `reference` không được null”.

| Nhu cầu | Lựa chọn nên cân nhắc |
| --- | --- |
| Tập tên cố định, không payload | `enum` |
| Mỗi lựa chọn có dữ liệu riêng | `sealed interface` + record/class |
| Mọi trường luôn đi cùng nhau | `record`/product type |
| Field thật sự có thể thiếu | `Optional<T>` |
| Input chưa hợp lệ | DTO thô + parser/Validation |
| Giá trị nguyên thủy có giới hạn | Value object + smart constructor |
| Thao tác chỉ ở một giai đoạn | Typestate/typed functions |

Không nhất thiết phải đưa mọi enum thành hierarchy; sự phức tạp của mô hình phải tương xứng với số trạng thái sai cần loại bỏ.

## 24. Xử lý exhaustive và sự phát triển phiên bản API

Một sealed hierarchy khép kín giúp người đọc biết tập biến thể hiện tại. Nhưng khi thêm biến thể mới, ví dụ thêm `LockerPickup`:

~~~text
Fulfillment:
  - Delivery(Address)
  - Pickup(StoreId)
  - LockerPickup(LockerId)
~~~

Các phần chịu ảnh hưởng:

- Parser từ DTO sang Fulfillment phải nhận thêm tag.
- Hàm hiển thị, định tuyến và tính phí phải xử lý biến thể mới.
- API/JSON serialization cần schema/version phù hợp.
- Test mẫu/generator phải sinh biến thể mới.
- Người dùng module cần cập nhật những chỗ xử lý tất cả nhánh.

Trong Java 17, pattern matching `instanceof` trong chuỗi `if` không bắt compiler bảo đảm exhaustive. Không nên thêm một `else return null` rồi bỏ qua biến thể không biết; có thể báo lỗi rõ hoặc dùng cơ chế exhaustive được hỗ trợ ở phiên bản Java phù hợp.

**Mối quan hệ với quy tắc thiết kế API:** Closed sum type giúp giảm trường hợp không biết ở runtime cho phiên bản đang sử dụng, nhưng thêm subtype vào thư viện public có thể là **thay đổi hợp đồng** đối với caller muốn xử lý mọi biến thể. Phải đánh giá version và migration, không chỉ thêm một dòng `permits`.

## 25. Đặc tả chuyển trạng thái: kiểu đúng chưa đủ để xử lý lệnh đúng

Typestate chỉ biểu diễn các phương thức có ý nghĩa theo **loại trạng thái**. Nó không trả lời mọi điều kiện nghiệp vụ:

~~~text
Submit Draft:
  - Có đủ sản phẩm?
  - Giá đã được chốt?
  - Người dùng có quyền?
  - Tài nguyên còn khả dụng?

Pay Submitted:
  - Có idempotency key?
  - Số tiền gateway xác nhận có khớp?
  - Đơn có bị hủy bởi transaction khác?
  - Version hiện tại còn là Submitted?

Cancel Submitted:
  - Còn trong thời hạn?
  - Có lý do hợp lệ?
  - Đã có commit thanh toán song song?
~~~

Nên chia hàm theo trách nhiệm:

~~~java
// PURE CORE: quyết định từ snapshot đầu vào.
static Validation<Paid> decidePaid(
        Submitted submitted,
        PaymentEvidence evidence
) { /* kiểm tra evidence, trả kết quả hoặc lỗi */ }

// IMPERATIVE SHELL: đọc DB, gọi gateway,
// kiểm tra quyền, commit nếu version không đổi.
static void executePayment(
        PaymentCommand command,
        Dependencies dependencies
) { /* I/O, transaction, retry/idempotency */ }
~~~

Đây là **chữ ký minh họa**, không phải implementation đầy đủ cho Java 17. `PaymentEvidence` và `Dependencies` phải được định nghĩa theo ứng dụng thực tế; giá trị có kiểu và validation của core không khiến dữ liệu bên ngoài tự đáng tin.

Đối với request thật, điều kiện như “chỉ một thanh toán thành công cho một đơn” thường cần **ràng buộc dữ liệu/transaction và idempotency ở hệ thống lưu trữ**, dù các value object trong memory đều bất biến.

## 26. Java không có kiểu phụ thuộc tổng quát: giới hạn cần thừa nhận

Một số bất biến phụ thuộc trực tiếp vào giá trị:

- `Vec<N,T>` có đúng N phần tử.
- `start <= end`.
- Giá trong một hóa đơn bằng tổng các dòng.
- Danh sách đã được sắp xếp theo comparator cố định.
- Hai chuỗi có cùng khóa tài khoản.
- Một tham chiếu `Submitted` chỉ có thể được tiêu thụ một lần.

Java generics không chứng minh những mệnh đề giá trị này theo kiểu phụ thuộc tổng quát như một số ngôn ngữ có hệ thống kiểu mạnh hơn. Dù thêm generic marker, runtime vẫn phải có validation ở một số nơi.

Ví dụ một kiểu khoảng:

~~~java
record ClosedRange(int from, int to) {
    ClosedRange {
        if (from > to) {
            throw new IllegalArgumentException(
                    "from phải <= to");
        }
    }
}
~~~

Sau constructor, mọi `ClosedRange` tạo được qua đường hợp lệ có `from <= to`; đó là **bất biến được kiểm tra runtime tại ranh giới**, không phải compiler tự suy ra mối quan hệ giữa hai biến int.

### Phantom/typestate generic có đáng dùng không?

Một cách khác là:

~~~java
sealed interface Phase
        permits DraftPhase, SubmittedPhase {}

final class DraftPhase implements Phase {}
final class SubmittedPhase implements Phase {}

// Phác thảo API:
// Order<DraftPhase> submit(...)
// Order<SubmittedPhase> pay(...)
~~~

Cách này có thể hạn chế lời gọi nhầm ở compile time khi thiết kế được đóng kín, nhưng không tự ngăn caller lưu bản tham chiếu cũ, raw type, unchecked cast hoặc tạo state giả qua API không được kiểm soát. Nó cũng có thể khiến API phức tạp hơn các record trạng thái riêng.

**Nguyên tắc:** Chọn kiểu đơn giản nhất đủ loại bỏ những lỗi có ý nghĩa. Đừng dựng hệ generic nhiều tầng chỉ để tránh một `if` rẻ và dễ kiểm tra ở ranh giới.

## 27. State machine qua event: tách sự kiện khỏi trạng thái

Một mô hình khác là giữ một hàm thuần:

\[
\operatorname{transition}:State\times Event
\rightarrow Result(State,Error).
\]

Ví dụ sự kiện:

~~~java
sealed interface OrderEvent
        permits SubmitRequested,
                PaymentConfirmed,
                CancellationRequested {}

record SubmitRequested() implements OrderEvent {}

record PaymentConfirmed(String paymentRef)
        implements OrderEvent {}

record CancellationRequested(String reason)
        implements OrderEvent {}
~~~

Lợi ích:

- Hàm chuyển trạng thái có thể được kiểm thử **không cần I/O**.
- Có thể mô phỏng các chuỗi event và phát hiện chuyển trạng thái không hợp lệ.
- Replay một chuỗi event hợp lệ giúp dựng state (khi contract/version ổn định).
- Các event có thể được kiểm toán riêng nếu lưu đúng transaction.

Nhưng một hàm nhận tổng quát `transition(OrderState,OrderEvent)` vẫn có thể nhận cặp **không hợp lệ** (ví dụ `Draft + PaymentConfirmed`), do đó nó phải trả `Rejected` hoặc một lỗi có kiểu, không thể hứa mọi cặp đều hợp lệ.

Kết hợp hai hướng:

- **Typed methods** như `pay(Submitted,...)` cho những thao tác được gọi từ core có kiểu.
- **State × Event -> Result** tại biên nhận dữ liệu động, nơi trạng thái/event được đọc từ database/queue và không thể biết cụ thể lúc biên dịch.

Đây là sự đánh đổi hữu ích giữa **an toàn kiểu tĩnh** và **tính linh hoạt khi tích hợp thế giới ngoài**.

## 28. Tác dụng phụ, tính thuần và khả năng suy luận

Một model dữ liệu có kiểu tốt hỗ trợ việc viết hàm thuần:

~~~java
static long totalWithFee(
        PositiveCents amount,
        long nonNegativeFee
) {
    if (nonNegativeFee < 0L) {
        throw new IllegalArgumentException(
                "Phí không được âm");
    }
    return Math.addExact(amount.value(), nonNegativeFee);
}
~~~

Hàm không đọc global state, không dùng clock, không sửa đối số. Với cùng hai giá trị hợp lệ, cùng miền không tràn, nó cho cùng kết quả.

Nhưng nếu kết quả cần được **mô hình hóa như số tiền dương**, nên trả `PositiveCents` hoặc một kiểu Money thích hợp thay vì mở lại miền kết quả bằng `long`:

~~~java
static PositiveCents totalPositive(
        PositiveCents amount,
        long nonNegativeFee
) {
    if (nonNegativeFee < 0) {
        throw new IllegalArgumentException(
                "Phí không được âm");
    }
    return new PositiveCents(
            Math.addExact(
                    amount.value(), nonNegativeFee));
}
~~~

Kiểu kết quả giúp **giữ bất biến qua phép biến đổi**, không chỉ tại input. Một pipeline tốt tránh việc “validate ở đầu, rồi dần dần chuyển toàn bộ về String/long tùy ý”.

**Cần thận trọng:** Khi `Math.addExact` ném do overflow, đó là một trường hợp phải quy định trong hợp đồng. Hàm thuần vẫn có thể ném exception trên input ngoài miền tính toán được định nghĩa; nếu muốn mô hình hóa thất bại như giá trị, dùng `Result/Validation` thay vì để callback ném không được kiểm soát.

## 29. Khi nào dữ liệu chưa được xác thực vẫn cần được lưu?

Đôi khi hệ thống cần lưu **bản nháp chưa đầy đủ** của form người dùng, ví dụ chưa có địa chỉ giao. Đừng ép mọi dữ liệu UI phải là `DraftOrder` “đã hoàn toàn hợp lệ” theo nghĩa sẵn sàng submit.

Có thể mô hình hóa **hai pha riêng**:

~~~text
EditingForm
    (có thể thiếu field, cần hiển thị lỗi)
        |
        | validate
        v
SubmitReadyOrder
    (đủ các trường và bất biến cần để submit)
        |
        | submit
        v
SubmittedOrder
~~~

Việc form đang chỉnh sửa có trường thiếu **không nhất thiết là một trạng thái bất hợp lệ**; đó có thể là trạng thái hợp lệ của **quy trình chỉnh sửa**. Sai thiết kế xảy ra khi nhầm kiểu form chưa đủ với kiểu đơn đã sẵn sàng thanh toán/giao hàng.

### Phân biệt miền theo giai đoạn

| Kiểu | Được phép thiếu? | Dùng ở đâu? |
| --- | --- | --- |
| `EditingForm` | Có, theo UI | Nhập và lưu nháp |
| `RawOrder` | Có hoặc sai | Biên HTTP/CSV |
| `Draft` đã validate | Không thiếu dữ liệu bắt buộc | Core chuẩn bị đơn |
| `Submitted` | Đủ dữ kiện đã submit | Core xử lý bước kế |
| `Paid` | Chứa chứng cứ theo hợp đồng | Báo cáo trạng thái đã thanh toán |

“Làm trạng thái không hợp lệ khó biểu diễn” luôn phụ thuộc **trạng thái đó không hợp lệ trong ngữ cảnh nào**. Một form đang chỉnh sửa có email chưa nhập có thể hợp lệ về UX; một payment command thiếu account ID thì không hợp lệ để thực thi.

## 30. Kiểm thử bất biến: thử tạo dữ liệu sai, không chỉ thử đường đúng

Một test chỉ tạo:

~~~java
var amount = new LegalStatesDemo.PositiveCents(100L);
~~~

chưa chứng minh được constructor từ chối số âm. Phải kiểm thử trực tiếp **đường tạo dữ liệu sai**:

~~~java
boolean rejected = false;

try {
    new LegalStatesDemo.PositiveCents(-100L);
} catch (IllegalArgumentException expected) {
    rejected = true;
}

if (!rejected) {
    throw new AssertionError(
            "PositiveCents đã nhận giá trị âm");
}
~~~

Ví dụ với constructor `Delivery`:

~~~java
boolean rejectedNullAddress = false;

try {
    new LegalStatesDemo.Delivery(null);
} catch (NullPointerException expected) {
    rejectedNullAddress = true;
}

if (!rejectedNullAddress) {
    throw new AssertionError(
            "Delivery đã nhận address=null");
}
~~~

Các kiểu nested trong `LegalStatesDemo` ở mục 18 có quyền truy cập package-private; các đoạn test này cần nằm **cùng package** với class demo hoặc được điều chỉnh quyền truy cập phù hợp. Không cần viết mọi test thành `main`; khi có JUnit thì đặt trong test class riêng.

### Bảng test nên có

| Bất biến | Mẫu hợp lệ | Mẫu sai cần bị từ chối |
| --- | --- | --- |
| `OrderId` khác trắng | `"O-001"` | `null`, `""`, `"   "` |
| `PositiveCents` dương | `1`, `15000` | `0`, `-1` |
| `Address` đủ trường | `"A","B"` | street/city null hoặc trắng |
| `Fulfillment` một biến thể | `Delivery(Address)` | `Delivery(null)` |
| `Draft` có ba field bắt buộc | Object hợp lệ | id/amount/method null |
| `RawOrder` parser | DELIVERY đủ field | DELIVERY thiếu street |
| `RawOrder` parser | PICKUP có store ID | PICKUP kèm địa chỉ giao |
| `Validation` exclusive | `Accepted(value)` | `Accepted(null)` |
| `Rejected` có lỗi | `Rejected([issue])` | `Rejected([])` |
| `pay` chỉ nhận Submitted | `pay(submitted,ref)` | `pay(draft,ref)` không compile |
| `OrderState` sum | Một biến thể đúng | Không tạo đồng thời Paid và Cancelled trong cùng một giá trị |

**Lưu ý:** “không compile” là một loại kiểm tra khác runtime test. Có thể lưu một *negative compilation fixture* hoặc kiểm tra chữ ký bằng review/API check; không nên đặt code cố ý không biên dịch vào source test thông thường rồi làm build luôn hỏng.

## 31. Property-based testing: sinh giá trị đúng miền để kiểm tra luật

Một generator kiểm tra `PositiveCents` nên sinh trực tiếp số dương cho các property trên **giá trị hợp lệ**. Với jqwik 1.x (cần cấu hình dependency và JUnit Platform), có thể viết:

~~~java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;

class DomainInvariantProperties {

    @Provide
    Arbitrary<Long> validAmounts() {
        return Arbitraries.longs()
                .between(1L, 1_000_000L);
    }

    @Property(tries = 250)
    void positiveAmountInvariant(
            @ForAll("validAmounts") long amount
    ) {
        var money =
                new LegalStatesDemo.PositiveCents(amount);

        if (money.value() <= 0L) {
            throw new AssertionError(
                    "PositiveCents không dương");
        }
    }

    @Property(tries = 250)
    void validPickupInputAccepted(
            @ForAll("validAmounts") long amount
    ) {
        var raw = new LegalStatesDemo.RawOrder(
                "O-TEST",
                Long.toString(amount),
                "PICKUP",
                null,
                null,
                "STORE-TEST"
        );

        var result = LegalStatesDemo.parse(raw);
        if (!(result instanceof LegalStatesDemo.Accepted<?>)) {
            throw new AssertionError(
                    "Input hợp lệ bị từ chối: " + result);
        }
    }
}
~~~

Generator trên chủ yếu sinh số tiền đa dạng; nó **chưa** kiểm tra hết ký tự ID, các tổ hợp field, vị trí null hoặc hai nhánh Fulfillment. Muốn tăng khả năng tìm lỗi, cần thêm generator có chủ đích cho:

- Delivery đủ dữ liệu.
- Pickup đủ dữ liệu.
- Missing/null/blank values ở từng field.
- Field trái nhánh (storeId trong Delivery; street trong Pickup).
- Amount 0, số âm, không phải số, vượt miền `long`.
- Nhiều lỗi đồng thời.
- Danh sách issues bị sửa từ nguồn sau khi `Rejected` được tạo.

**Phân biệt nhóm kiểm thử:** Để kiểm tra **luật trên kiểu hợp lệ**, generator phải sinh đúng miền. Để kiểm tra **parser/constructor từ chối input sai**, cần chủ động sinh input sai. Không coi exception khi tạo fixture invalid là phản ví dụ rằng `Draft` không đúng.

## 32. Shrinking: phản ví dụ nhỏ vẫn phải giữ điều kiện gây lỗi

Giả sử một parser bug chỉ xảy ra khi một đơn PICKUP **vừa có storeId vừa có street**, khiến parser lờ đi street. Đầu vào:

~~~text
RawOrder(
  id="O-101",
  amount="15000",
  kind="PICKUP",
  street="Some street",
  city="",
  storeId="S-01"
)
~~~

Một shrinker tốt có thể giảm id và amount nhưng vẫn giữ **storeId có giá trị** và **street có giá trị**, vì đó là điều kiện làm sai luật “PICKUP không nhận address”.

Nếu shrink làm `street=null`, lỗi biến mất; đó **không còn là phản ví dụ**, dù dữ liệu ngắn hơn. Quy trình property-based testing chỉ giữ ứng viên đơn giản hơn **khi property vẫn thất bại**.

Với kiểu trạng thái miền, shrinker cũng phải giữ cấu trúc hợp lệ nếu đang kiểm thử `pay(Submitted,...)`; một đề xuất chuyển `Submitted` thành `Draft` trong property ấy không đúng chữ ký, không phải phản ví dụ có nghĩa.

### Metamorphic properties

Không phải lúc nào cũng có oracle sẵn cho mọi output. Ta có thể kiểm tra quy luật **bảo toàn thông tin**:

- Parse một `RawOrder` hợp lệ rồi mô tả lại: `OrderId` và `amount` phải tương ứng input đã chuẩn hóa.
- `submit(draft).draft().equals(draft)` theo value equality.
- `pay(submitted,ref).submitted().equals(submitted)`.
- `cancel(submitted,reason).submitted().equals(submitted)`.
- Không có object `Rejected` nào có danh sách issues rỗng.
- Snapshot List trong `Rejected` không đổi sau khi caller sửa List nguồn.

Những property này xác minh hợp đồng **cấu trúc và giá trị**, không chứng minh transaction thanh toán thật.

## 33. Di chuyển từ mô hình nhiều cờ sang kiểu miền theo từng bước

Trong codebase lớn, không nhất thiết phải sửa mọi endpoint một lúc. Một lộ trình an toàn:

1. **Thu thập invariant thực tế**: từ domain experts, dữ liệu production, bug report và ràng buộc lưu trữ. Không tự suy rằng hai cờ luôn loại trừ nhau nếu có các quy tắc hoàn tiền/partial cancellation.
2. **Viết bảng trạng thái hiện tại**: nhánh nào hợp lệ, nhánh nào đang tồn tại do dữ liệu lịch sử, nhánh nào là lỗi.
3. **Thiết kế value objects** cho scalar quan trọng (ID, số lượng, tiền, thời điểm).
4. **Thiết kế sum types** cho các lựa chọn loại trừ nhau (Pickup/Delivery).
5. **Tạo parser/adapter** từ DTO/database row cũ sang model mới, trả lỗi có ngữ cảnh.
6. **Chuyển core functions** sang nhận kiểu đã được validate và trả kiểu kết quả chặt.
7. **Giữ adapter tại ranh giới cũ** để không buộc toàn bộ hệ thống thay đổi cùng lúc.
8. **Bổ sung test regression** cho các tổ hợp cờ sai đã từng gây bug.
9. **Định nghĩa migration dữ liệu**: các row cũ không hợp lệ cần quarantine, sửa hoặc biểu diễn trạng thái ngoại lệ có kiểm soát.
10. **Cập nhật API/schema/versioning** cho các event, JSON và database serialization.
11. **Đo sự thay đổi**: số vị trí còn `if (isPaid && !isCancelled)`, số NPE, số luồng xử lý nhầm nhánh.
12. **Dọn bỏ legacy model** chỉ khi các caller đã dùng adapter/new types theo kế hoạch.

Một trong những lỗi migration lớn nhất là **chuyển một hàng dữ liệu mơ hồ thành một trạng thái mới bằng giá trị mặc định tùy tiện**. Ví dụ, khi hai cờ Delivery/Pickup cùng true, không được tự chọn Pickup chỉ để parser không báo lỗi; có thể làm mất ý định người dùng hoặc gây sai giao hàng. Nếu không có quy tắc chuyển đổi đáng tin, cần giữ row trong khu vực cần xử lý thủ công hoặc báo issue.

## 34. Khi nào thiết kế kiểu tạo thêm độ phức tạp không đáng có?

Không phải mọi chuỗi đều cần một class, cũng không phải mọi hai cờ đều cần sealed hierarchy. Một số câu hỏi cần cân nhắc:

| Tiêu chí | Hướng thiết kế kiểu phong phú | Khi nên giữ đơn giản |
| --- | --- | --- |
| Trạng thái sai gây hậu quả lớn | Payment, quyền, booking, tồn kho | Dữ liệu hiển thị tạm không có tác dụng phụ |
| Quy tắc ổn định và lặp nhiều nơi | Đưa invariant vào value object/ADT | Quy tắc mới biến động, đang thử nghiệm |
| Nhiều nhánh mang payload khác nhau | Sealed type | Một enum đủ biểu diễn |
| Call site dễ đảo tham số | Kiểu ID chuyên biệt | Hàm private nhỏ và đã rõ |
| Input đa nguồn | Parser/Validation tập trung | Chỉ một caller đã có kiểu đúng |
| Trạng thái lifecycle rõ | Typestate/state machine | Chỉ một thao tác đơn lẻ |
| Hiệu năng và cấp phát nhạy cảm | Benchmark, primitive wrapper phù hợp | Không nên tối ưu trước khi đo |
| Tương thích framework | Adapter rõ ở biên | ORM/serializer có yêu cầu đặc biệt cần cân nhắc |
| Đội ngũ có thời gian đào tạo | Tài liệu, luật và ví dụ rõ | Generic/ADT quá phức tạp làm tăng bug |

Một thiết kế quá nhiều wrapper có thể tăng boilerplate, khó serialize, khó đặt generic, hoặc khiến việc debug qua framework khó hơn. Hãy ưu tiên những kiểu **loại bỏ được một lớp bug có thật**, chứ không chỉ tạo thêm tên.

**Cách đánh giá thực dụng:** Một kiểu mới nên trả lời được câu hỏi “nó bảo vệ invariant nào?”, “caller giờ không thể làm gì sai?”, “đâu là nơi validation còn phải xảy ra?”. Nếu không trả lời được, có thể đang thêm kiểu mà không làm rõ model.

## 35. Những hiểu lầm thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
| --- | --- |
| “Không dùng null là hết trạng thái sai.” | Các tổ hợp cờ, số âm, quan hệ liên trường vẫn có thể sai. |
| “Record là bất biến sâu.” | Record field có thể chứa List/array/object mutable. |
| “Sealed type kiểm tra mọi business rule.” | Nó chỉ đóng tập subtype; payload và runtime context cần kiểm tra. |
| “Enum không bao giờ đủ cho domain.” | Enum phù hợp tập tên hữu hạn không có payload riêng. |
| “Optional giúp các field phụ thuộc nhau hợp lệ.” | Optional biểu diễn vắng mặt, không ràng buộc tương quan giữa field. |
| “Dùng nhiều Boolean dễ hơn.” | Khi cờ loại trừ nhau, số tổ hợp sai có thể tăng rất nhanh. |
| “PositiveCents được compiler chứng minh >0.” | Constructor kiểm tra lúc chạy; Java long vẫn chứa số âm. |
| “Có factory parse nên constructor không cần validate.” | Nếu constructor public và bypass được, invariant vẫn bị phá. |
| “Có type Submitted nên không thanh toán lặp.” | Java không có tiêu thụ tuyến tính; cần atomic commit/idempotency. |
| “Paid object nghĩa gateway đã thu tiền.” | Một object value không là chứng cứ đối ngoại đáng tin nếu chưa xác minh. |
| “Không còn if trong core.” | Vẫn cần xử lý biến thể, lỗi biên và quy tắc phụ thuộc bối cảnh. |
| “Mỗi trạng thái business phải là một class mới.” | Chọn cấp độ chi tiết phù hợp; tránh bùng nổ kiểu. |
| “RawOrder chứa null nghĩa code luôn sai.” | Raw DTO có thể biểu diễn input chưa hợp lệ một cách chủ đích. |
| “Form chưa điền đủ là state invalid.” | EditingForm có thể hợp lệ ở giai đoạn UI. |
| “`List.copyOf` deep-copy mọi item.” | Nó chỉ copy cấu trúc List; cần item bất biến. |
| “Sealed Java 17 if-chain được compiler kiểm tra exhaustiveness.” | Không; pattern `switch` tùy phiên bản, Java 17 có preview. |
| “Curry/map/Monad sửa được kiểu miền sai.” | Hợp thành không cứu được một model cho phép trạng thái vô nghĩa. |
| “Validation luôn phải fail-fast.” | Kiểm tra độc lập có thể tích lũy lỗi; bước phụ thuộc có thể fail-fast. |
| “Mọi lỗi dữ liệu nên ném RuntimeException.” | Input sai dự kiến có thể biểu diễn bằng `Validation/Result`. |
| “Typed core thay thế authorization.” | Quyền và dữ liệu external cần kiểm tra ở ranh giới tin cậy. |
| “Đã bất biến trong RAM nên DB luôn nhất quán.” | Transaction, version và concurrency còn là trách nhiệm riêng. |

## 36. Checklist thiết kế kiểu cho một miền nghiệp vụ

1. **Liệt kê trạng thái hợp lệ bằng ngôn ngữ nghiệp vụ**, không bắt đầu bằng class.
2. **Tìm các cờ loại trừ nhau** và cân nhắc thay bằng một sum type.
3. **Tìm các field chỉ có nghĩa theo một nhánh** và chuyển chúng vào payload của nhánh đó.
4. **Tìm magic string/status code** có tập hữu hạn, dùng enum hoặc sealed type.
5. **Tìm scalar có invariant** như số dương, ngày hợp lệ, ID không trắng.
6. **Phân biệt raw/untrusted DTO và domain value** đã validate.
7. **Bảo vệ mọi đường khởi tạo** bằng constructor/factory thích hợp.
8. **Dùng immutable data** và defensive copy mọi tầng mutable cần thiết.
9. **Diễn đạt transition bằng chữ ký có kiểu** để ngăn gọi nhầm trạng thái.
10. **Xác định quy tắc vẫn phải kiểm tra runtime**: tồn kho, quyền, thời gian, database.
11. **Không nhầm state value với lịch sử transaction**; có thể cần revision và idempotency.
12. **Chọn semantics cho input thiếu hoặc field thừa** ngay tại parser.
13. **Báo lỗi có mã/field rõ ràng**, không chỉ message chung hoặc null.
14. **Xem xét thay đổi version** nếu sealed hierarchy/JSON schema được mở rộng.
15. **Test đường sai và đường đúng** trên constructor, parser và các chuyển trạng thái.
16. **Dùng property-based tests** để sinh nhiều giá trị hợp lệ và invalid theo mục tiêu.
17. **Đánh giá khả năng đọc và chi phí vận hành** trước khi thêm nhiều generic type.
18. **Giữ domain core có thể kiểm thử thuần**, để I/O, quyền và commit ở shell.

## 37. Bài tập vận dụng

Các bài tập sau đi từ **nhận diện miền sai** đến **thiết kế kiểu và chuyển trạng thái**. Mỗi bài nên có ít nhất một ví dụ hợp lệ, một ví dụ sai bị từ chối và một giải thích tại sao kiểu mới làm bug khó xảy ra hơn. Có thể dùng Java 17 với `record`, `sealed interface`, `enum` và `List.copyOf` như chương trình `LegalStatesDemo`.

**Bài 1 — nhiều cờ Boolean.** Một `DeliveryOption(boolean express, boolean standard, boolean pickup)` cho phép bao nhiêu tổ hợp? Nếu chỉ một phương án được chọn, đâu là vấn đề? Đề xuất một `enum` hoặc sum type.

**Bài 2 — null như lựa chọn giả.** Một `Order(String address, String storeId)` cho phép cả hai field cùng null hoặc cùng có giá trị. Viết một `sealed interface Fulfillment` với hai biến thể có payload đúng.

**Bài 3 — Product và sum.** Cho `record Point(int x,int y)` và `sealed interface Command permits Move,Stop`. Giải thích kiểu nào biểu diễn “có cả hai giá trị” và kiểu nào biểu diễn “một trong các trường hợp”.

**Bài 4 — scalar invariant.** Tạo `record PositiveQuantity(int value)` chỉ chấp nhận số dương. Viết test cho 1, 0 và -1.

**Bài 5 — đơn vị tiền.** Vì sao dùng `long cents` cho mọi currency có thể mơ hồ? Thiết kế `Money(long minorUnits,Currency currency)` và nêu nơi cần kiểm tra khi cộng hai Money.

**Bài 6 — constructor record.** Viết compact constructor cho `record UserName(String value)` để từ chối null/rỗng và chuẩn hóa khoảng trắng đầu/cuối. Có nên tự hạ chữ mọi UserName không?

**Bài 7 — Optional.** Một đơn `DELIVERY` bắt buộc có Address, nhưng `Optional<Address>` vẫn nhận empty. Thay bằng kiểu gì? Khi nào Optional thật sự hợp lý?

**Bài 8 — smart constructor.** Viết parser từ `String amountText` sang `Validation<PositiveCents>`, trả FieldIssue có code khi chuỗi không phải số hoặc số không dương.

**Bài 9 — tích lũy lỗi.** Form cần `userName` và `email` hợp lệ độc lập. Viết parser trả cả hai issue nếu cùng sai. Vì sao không cần dừng tại lỗi đầu tiên?

**Bài 10 — lỗi phụ thuộc.** Một bước truy cập tài khoản cần AccountId đã parse thành công. Nếu AccountId không hợp lệ, tại sao không nên tiếp tục gọi database rồi gom lỗi giả định?

**Bài 11 — sum type chứa payload.** Thiết kế `ReviewResult` gồm `Approved(reference)`, `Rejected(reason)` và `NeedsMoreInfo(questions)`. Viết constructor kiểm tra payload bắt buộc và defensive copy cho List.

**Bài 12 — typestate.** Tạo `Draft`, `Submitted`, `Paid` và các hàm `submit(Draft)`, `pay(Submitted,PaymentRef)`. Viết một lời gọi với Draft mà compiler từ chối.

**Bài 13 — giới hạn typestate.** Dù `pay` chỉ nhận Submitted, tại sao caller vẫn có thể gọi nó hai lần với cùng object? Cần cơ chế gì để bảo vệ transaction thật?

**Bài 14 — RawOrder.** Với `RawOrder("O-1","100","PICKUP","Some street",null,"S-1")`, theo hợp đồng parser của `LegalStatesDemo`, kết quả là Accepted hay Rejected? Vì sao?

**Bài 15 — dữ liệu sâu.** Một `record Cart(List<MutableItem> items)` dùng `List.copyOf`. Caller sửa `MutableItem.quantity`. Cart đã bất biến sâu chưa? Viết model snapshot phù hợp.

**Bài 16 — cập nhật trạng thái.** Với vòng đời `Draft -> Submitted -> Paid` hoặc `Submitted -> Cancelled`, mô hình event `PaymentConfirmed` đến khi trạng thái còn Draft. Hàm transition nên làm gì?

**Bài 17 — sealed Java 17.** Viết method `describe(Fulfillment)` bằng `instanceof` pattern matching. Vì sao một chuỗi `if` không bảo đảm exhaustive khi thêm biến thể?

**Bài 18 — UI form.** Một form người dùng nhập dở thiếu địa chỉ. Nó có nhất thiết là trạng thái bất hợp lệ? Đặt tên hai kiểu biểu diễn bản đang sửa và bản sẵn sàng submit.

**Bài 19 — property-based tests.** Đề xuất một generator sinh `RawOrder` hợp lệ và một generator sinh các lỗi số tiền, phương thức nhận hoặc field trái nhánh. Shrinker cần giữ điều gì để phản ví dụ vẫn có nghĩa?

**Bài 20 — thiết kế hệ thống.** Một dịch vụ thanh toán phải kiểm tra quyền, tồn kho, version hiện hành, trạng thái Submitted và xác nhận gateway. Phân chia trách nhiệm giữa kiểu miền, pure core, imperative shell, database transaction và idempotency key.

### Gợi ý đối chiếu

1. Có \(2^3=8\) tổ hợp; nếu chỉ một phương án, dùng enum hoặc biến thể riêng để không có hai cờ cùng true.
2. `Delivery(Address)` hoặc `Pickup(StoreId)`, mỗi constructor từ chối null.
3. Point là product type; Command là sum type.
4. `if (value <= 0) throw...` trong compact constructor; 1 hợp lệ, 0 và -1 bị từ chối.
5. Tiền tệ có scale/đơn vị khác nhau; add phải xác nhận currency tương thích và xử lý overflow/làm tròn theo miền.
6. `Objects.requireNonNull`, `strip`, `isBlank`; chỉ hạ chữ nếu nghiệp vụ cho phép.
7. `Delivery(Address)` với Address không null; Optional cho ghi chú/vắng mặt thực sự hợp lệ.
8. Bắt `NumberFormatException`, kiểm tra `>0`, trả `Accepted` hoặc `Rejected([Issue(...)])`.
9. Hai phép kiểm tra độc lập có thể tạo hai FieldIssue trong cùng Rejected.
10. Bước DB phụ thuộc ID hợp lệ, nên không thực hiện bước ấy khi tiền điều kiện sai; xử lý sai ngay tại biên.
11. Sealed + record các nhánh, constructor non-null/nonblank và `List.copyOf(questions)` với List không rỗng khi được yêu cầu.
12. `pay(new Draft(...), ref)` không khớp chữ ký `pay(Submitted,ref)`.
13. Java không có linear consumption; cần conditional update theo version, transaction, unique/idempotency key.
14. Rejected vì Pickup không được gửi street/city theo chính sách bài lab, dù storeId hợp lệ.
15. Chưa; List.copyOf không copy MutableItem. Chuyển từng item thành record giá trị rồi đóng băng danh sách.
16. Trả lỗi chuyển trạng thái không hợp lệ, không tự dựng Paid từ Draft.
17. `if (v instanceof Delivery d) ... else if (v instanceof Pickup p)...`; khi thêm subtype mới compiler không tự phát hiện một nhánh `if` bị thiếu.
18. EditingForm có thể thiếu field hợp lệ theo UX; SubmitReadyOrder/DraftOrder đã validate thì không được thiếu.
19. Sinh đúng cấu trúc cho nhóm valid; nhóm invalid giữ lỗi cần kiểm tra. Shrink phải còn làm property thất bại và đúng miền test.
20. Domain types bảo vệ cấu trúc/invariant ổn định; pure core tính quyết định; shell kiểm quyền/gateway; transaction/version/idempotency bảo đảm một lần commit đúng trạng thái.

## 38. Bài tập mở rộng: từ mô hình dữ liệu sang API đáng tin

Sau 20 bài cơ bản, có thể thực hiện một mini-project để kết nối toàn bộ kiến thức:

**Yêu cầu:** Thiết kế API tạo đơn hàng chỉ hỗ trợ `Delivery` hoặc `Pickup`, có tổng tiền dương, yêu cầu ít nhất một dòng hàng, có trạng thái `Draft`/`Submitted`/`Paid`/`Cancelled`, và trả lỗi parse có cấu trúc.

Các bước:

1. Định nghĩa `OrderId`, `Quantity`, `Money`, `Address`, `StoreId`. Nêu rõ bất biến mỗi kiểu.
2. Tạo `Fulfillment` sum type; mỗi biến thể chỉ chứa payload cần thiết.
3. Tạo `OrderLine` bất biến và `NonEmptyLines` từ List đã defensive copy.
4. Tính tổng đơn bằng hàm thuần, kiểm tra overflow/đơn vị tiền và quan hệ với số lượng.
5. Viết một `parse(RawOrder)` trả `Validation<Draft>`, có lỗi field và mã lỗi ổn định.
6. Viết `submit(Draft)`, `pay(Submitted,PaymentEvidence)` và `cancel(Submitted,CancelReason)` cho core; không cho API gọi nhầm Draft ở bước pay.
7. Ở shell, mô phỏng repository có revision, và bảo đảm commit chỉ thành công khi revision hiện tại đúng điều kiện.
8. Thêm request idempotency để retry payment không tạo giao dịch hai lần.
9. Kiểm thử hai loại: unit/property tests cho invariant và integration test cho version/transaction.
10. Viết tài liệu nêu **những lỗi vẫn có thể tồn tại dù đã dùng kiểu mạnh**.

**Tiêu chí hoàn thành:** Một lời gọi nghiệp vụ trong core không phải xử lý các tổ hợp cờ Delivery/Pickup vô nghĩa; constructor không nhận số lượng âm; input sai được báo đúng field; trạng thái sai không vượt qua chữ ký của các hàm chuyển; commit đồng thời được bảo vệ tại tầng lưu trữ; các hàm thuần có thể test không cần I/O.

Không cần đẩy mọi quy tắc vào Java generic. Một thiết kế có **ít kiểu nhưng biểu đạt đúng** thường tốt hơn rất nhiều kiểu chỉ đổi tên biến nguyên thủy mà không bảo vệ bất biến.

## 39. Tổng kết: dùng kiểu để thu hẹp miền sai, không thay thế sự thật runtime

~~~text
THẾ GIỚI BÊN NGOÀI
Raw DTO / form / database / message queue
            |
            | parse + validate + normalize
            v
      Validation<T>
        /       \
  Rejected     Accepted
    |              |
    v              v
Lỗi có kiểu     DOMAIN MODEL
               +-------------------------+
               | Product: các field      |
               | Sum: một trong các nhánh|
               | Value objects/invariant |
               | Immutable snapshots     |
               +-------------------------+
                          |
                 pure transitions
                          |
                 new typed state
                          |
                          v
                IMPERATIVE SHELL
                 I/O, quyền, DB,
                 transaction/version,
                 idempotency
~~~

**Ba tầng bảo vệ bổ trợ nhau:**

- **Hình dạng kiểu:** làm một số tổ hợp vô nghĩa khó/không thể tạo bằng các thao tác hợp lệ thông thường — dùng `sealed`, `record`, `enum` và chữ ký hàm.
- **Runtime validation:** kiểm tra giá trị, quan hệ liên trường, dữ liệu thô và mọi điều kiện không biểu đạt được bằng kiểu thông thường.
- **Ranh giới hiệu ứng:** xác thực quyền, kiểm tra trạng thái hiện hành, đồng bộ với nguồn sự thật, commit transaction và xử lý retry/idempotency.

Một mô hình như `Draft(PositiveCents,Fulfillment)` làm phép tính dễ suy luận hơn `OrderBad` chứa nhiều boolean và null. Nhưng nó chỉ mạnh bằng **các invariant thực sự được constructor bảo vệ**, tính bất biến của dữ liệu bên trong và hợp đồng caller tôn trọng. Dữ liệu chưa hoàn chỉnh ở UI vẫn có thể hợp lệ **trong miền EditingForm**, còn dữ liệu để thực thi phải có kiểu đã được validate.

**Ghi nhớ:** “Làm trạng thái không hợp lệ khó biểu diễn” không có nghĩa xóa toàn bộ kiểm tra ở runtime. Đó là nghệ thuật **đưa những quy tắc ổn định từ các câu `if` rải rác vào cấu trúc kiểu và đường tạo giá trị**, để các hàm nhận miền đầu vào rõ hơn và hệ thống báo lỗi sớm, đúng nơi. Khi quy tắc liên quan thời gian, database, quyền hoặc cạnh tranh đồng thời, hãy tiếp tục dùng transaction và validation thích hợp; kiểu mạnh giúp giảm lỗi lập trình nhưng không thay thế sự thật của thế giới bên ngoài.










