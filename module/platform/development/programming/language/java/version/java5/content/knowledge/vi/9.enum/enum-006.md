# Phương thức trừu tượng do từng hằng triển khai

## 1. Từ một tập hằng số đến một tập hành vi

`enum` xuất hiện từ Java 5 và vẫn là lựa chọn hữu ích khi chương trình có **một tập giá trị hữu hạn, được xác định trước**: trạng thái, mức ưu tiên, loại thao tác, quy tắc tính phí, kiểu xác thực, v.v. Bên cạnh việc định danh giá trị, mỗi hằng `enum` có thể **tự triển khai hành vi riêng** thông qua phương thức trừu tượng (*abstract method*) và phần thân riêng của hằng (*constant-specific class body*).

Ví dụ, thay vì để nhiều nơi trong chương trình tự viết `if`/`switch` nhằm xác định cách so sánh, ta có thể đặt logic ngay trong các hằng `LESS`, `EQUAL`, `GREATER`. Đoạn mã gọi chỉ cần biết kiểu `Comparison` và phương thức `test`; Java tự chọn phần triển khai ứng với hằng cụ thể.

Mẫu thiết kế này dựa trên **đa hình** (*polymorphism*). Nó vẫn áp dụng trong Java hiện đại khi các phương án thực sự cố định và hành vi gắn chặt với từng phương án.

Sau bài học, bạn có thể:

- Khai báo phương thức trừu tượng trong `enum` và cho từng hằng cài đặt bằng `@Override`.
- Giải thích vì sao mỗi hằng có thể có cách xử lý khác nhau nhưng cùng một kiểu `enum`.
- Kết hợp phương thức dùng chung, kiểm tra đầu vào và phương thức trừu tượng trong cùng một `enum`.
- Chọn cách dùng phù hợp, tránh đưa trạng thái có thể thay đổi vào các hằng dùng chung.

## 2. Ví dụ cơ bản: mỗi hằng tự quyết định phép so sánh

Tạo file `Comparison.java`:

```java
public enum Comparison {
    LESS {
        @Override
        public boolean test(int left, int right) {
            return left < right;
        }
    },
    EQUAL {
        @Override
        public boolean test(int left, int right) {
            return left == right;
        }
    },
    GREATER {
        @Override
        public boolean test(int left, int right) {
            return left > right;
        }
    };

    public abstract boolean test(int left, int right);
}
```

Sử dụng từ mã ứng dụng:

```java
Comparison condition = Comparison.GREATER;

boolean first = condition.test(10, 7); // true
boolean second = Comparison.LESS.test(10, 7); // false

for (Comparison option : Comparison.values()) {
    System.out.println(option + ": " + option.test(5, 5));
}
// LESS: false
// EQUAL: true
// GREATER: false
```

Các điểm cần quan sát:

1. `Comparison` công bố **hợp đồng** `public abstract boolean test(int left, int right)`. Đây là phương thức đối tượng, không có phần thân ở cấp `enum`.
2. Mỗi hằng có khối `{ ... }` chứa phương thức cùng chữ ký và `@Override`; nội dung triển khai tùy theo ý nghĩa của hằng.
3. Dấu `;` sau `GREATER { ... }` ngăn cách danh sách hằng với phần khai báo phương thức của `enum`.
4. Lời gọi `condition.test(10, 7)` được **phân phối động** đến phần triển khai của `GREATER`. Mã gọi không phải tự phân nhánh theo tên hằng.

`Comparison.GREATER` vẫn là một giá trị kiểu `Comparison`. Người sử dụng API không cần ép kiểu hoặc biết chi tiết lớp do trình biên dịch tạo ra.

## 3. Java biểu diễn phần thân riêng của hằng như thế nào?

Khi một hằng `enum` có phần thân `{ ... }`, Java xem phần thân đó là một khai báo lớp riêng cho hằng (*constant-specific class body*), tương tự một **lớp ẩn danh kế thừa kiểu enum**. Vì thế, từng hằng có thể ghi đè phương thức đối tượng bằng triển khai của mình.

```text
              Comparison
       abstract test(int, int)
                    |
         +----------+----------+
         |          |          |
        LESS       EQUAL      GREATER
       test():<   test():==   test():>
```

Đây là minh họa quan hệ triển khai, không phải các lớp con mà lập trình viên tự tạo và khởi tạo bằng `new`. Các hằng được định nghĩa trong mã nguồn `enum`; ứng dụng không thể tự tạo hằng thứ tư tại thời gian chạy.

Một số quy tắc quan trọng:

| Thành phần | Quy tắc |
| --- | --- |
| Phương thức trừu tượng | Có chữ ký, không có phần thân; được khai báo trong `enum` hoặc thừa hưởng từ interface. |
| Phần thân của hằng | Cho phép ghi đè và cung cấp phần triển khai cụ thể. |
| Số hằng phải triển khai | Nếu `enum` khai báo phương thức trừu tượng chưa có triển khai, **mọi hằng** đều phải cung cấp phần triển khai hợp lệ. |
| `@Override` | Giúp trình biên dịch phát hiện sai tên hoặc sai chữ ký khi triển khai. |
| Mức truy cập | Phương thức ghi đè không được giảm quyền truy cập. Ví dụ phương thức `public abstract` phải được ghi đè `public`. |
| `static`, `final`, `private` | Không được khai báo một phương thức vừa `abstract` vừa mang các modifier này. |

Ví dụ cố ý **không biên dịch** vì `SECOND` chưa triển khai `size()`:

```java
// enum InvalidSize {
//     FIRST {
//         @Override
//         public int size() {
//             return 1;
//         }
//     },
//     SECOND; // lỗi: thiếu phần triển khai size()
//
//     public abstract int size();
// }
```

Trường hợp `enum` có phương thức **không trừu tượng** thì khác: mỗi hằng có thể dùng chung triển khai mặc định; chỉ những hằng cần hành vi đặc biệt mới ghi đè. Phương thức trừu tượng được chọn khi muốn trình biên dịch **bắt buộc** người viết cung cấp hành vi riêng cho mọi hằng.

## 4. Ví dụ thực tế: quy tắc phí giao hàng

Giả sử cửa hàng có ba chính sách vận chuyển cố định:

- `STANDARD`: phí 30.000 đồng, miễn phí từ 500.000 đồng.
- `EXPRESS`: phí 60.000 đồng.
- `STORE_PICKUP`: khách tự nhận, không mất phí giao hàng.

Đầu vào là tổng giá trị đơn hàng, không âm, biểu diễn bằng `long` theo đơn vị đồng. Ta giữ kiểm tra đầu vào ở **một phương thức chung**, rồi để các hằng triển khai cách tính:

```java
public enum ShippingFeeRule {
    STANDARD {
        @Override
        protected long calculateFee(long orderTotalVnd) {
            return orderTotalVnd >= 500000L ? 0L : 30000L;
        }
    },
    EXPRESS {
        @Override
        protected long calculateFee(long orderTotalVnd) {
            return 60000L;
        }
    },
    STORE_PICKUP {
        @Override
        protected long calculateFee(long orderTotalVnd) {
            return 0L;
        }
    };

    // Điểm vào chung: luôn kiểm tra điều kiện trước khi tính phí.
    public final long feeFor(long orderTotalVnd) {
        if (orderTotalVnd < 0L) {
            throw new IllegalArgumentException(
                "Tong gia tri don hang phai khong am"
            );
        }

        return calculateFee(orderTotalVnd);
    }

    // Mỗi hằng bắt buộc định nghĩa cách tính phí.
    protected abstract long calculateFee(long orderTotalVnd);
}
```

Gọi từ bên ngoài:

```java
long total = 700000L;

long normalFee = ShippingFeeRule.STANDARD.feeFor(total);  // 0
long expressFee = ShippingFeeRule.EXPRESS.feeFor(total);  // 60000
long pickupFee = ShippingFeeRule.STORE_PICKUP.feeFor(total); // 0

ShippingFeeRule selectedRule = ShippingFeeRule.STANDARD;
long smallOrderFee = selectedRule.feeFor(100000L); // 30000

// selectedRule.feeFor(-1L); // ném IllegalArgumentException
```

Ở đây có hai tầng trách nhiệm:

| Thành phần | Trách nhiệm |
| --- | --- |
| `feeFor(...)` | Phương thức `public final` dùng chung cho mọi hằng; bảo vệ bất biến đầu vào và điều phối lời gọi. |
| `calculateFee(...)` | Phương thức `protected abstract`; mỗi hằng phải định nghĩa quy tắc của mình. |
| `STANDARD`, `EXPRESS`, `STORE_PICKUP` | Các giá trị cố định có hành vi tính phí tương ứng. |

Cách tổ chức này gần với *Template Method*: phương thức chung quyết định trình tự xử lý, còn từng hằng điền vào bước thay đổi. Dùng `final` cho `feeFor` giúp từng hằng không thể bỏ qua bước kiểm tra. Nếu có thêm quy tắc `SAME_DAY`, trình biên dịch sẽ yêu cầu hằng mới triển khai `calculateFee`.

Trong ví dụ này, mọi thông tin đầu vào được truyền qua đối số; `enum` không lưu đơn hàng hoặc phí vừa tính trong trường có thể thay đổi. Điều đó phù hợp với việc mỗi hằng `enum` là đối tượng dùng chung trong toàn bộ ứng dụng.

## 5. Vì sao cách này khác với `switch`?

Một phương án khác là đặt tất cả quy tắc vào một phương thức và phân nhánh:

```java
static long feeFor(ShippingFeeRule rule, long orderTotalVnd) {
    if (orderTotalVnd < 0L) {
        throw new IllegalArgumentException("Gia tri am");
    }

    switch (rule) {
        case STANDARD:
            return orderTotalVnd >= 500000L ? 0L : 30000L;
        case EXPRESS:
            return 60000L;
        case STORE_PICKUP:
            return 0L;
        default:
            throw new IllegalStateException("Quy tac khong duoc ho tro");
    }
}
```

Hai cách đều có thể đúng. Lợi thế của phương thức trừu tượng là **mã xử lý ở ngay nơi khai báo hằng**; cùng một `enum` có thể cung cấp nhiều hành vi mà mã gọi không phải biết cách phân nhánh. Khi bổ sung hằng mới, yêu cầu triển khai phương thức trừu tượng được kiểm tra lúc biên dịch.

Tuy nhiên, không phải `enum` nào cũng cần một phương thức trừu tượng. Nếu chỉ ánh xạ một giá trị đơn giản hoặc có một phép xử lý rất ngắn, một trường `final`, phương thức chung hoặc `switch` có thể dễ đọc hơn. Java hiện đại còn có *switch expression* với kiểm tra đầy đủ các nhánh `enum`, giúp việc xử lý tập lựa chọn cố định trở nên rõ ràng.

Lựa chọn nên dựa vào **số lượng hành vi, mức độ khác biệt giữa các hằng và nơi logic cần được bảo trì**, thay vì mặc định cách nào luôn tốt hơn.

## 6. Kết hợp với interface và đa hình

Một `enum` có thể `implements` interface. Khi interface yêu cầu một phương thức, các phần thân riêng của hằng cũng có thể cung cấp triển khai trực tiếp, cho phép truyền `enum` vào mã chỉ phụ thuộc interface.

Ví dụ với một hợp đồng kiểm tra giá trị:

```java
interface NumberRule {
    boolean matches(int value);
}

enum SignRule implements NumberRule {
    POSITIVE {
        @Override
        public boolean matches(int value) {
            return value > 0;
        }
    },
    ZERO {
        @Override
        public boolean matches(int value) {
            return value == 0;
        }
    },
    NEGATIVE {
        @Override
        public boolean matches(int value) {
            return value < 0;
        }
    };
}
```

Sử dụng thông qua interface:

```java
static boolean check(NumberRule rule, int number) {
    return rule.matches(number);
}

boolean valid = check(SignRule.POSITIVE, 15); // true
```

Trong trường hợp này, `SignRule` **thừa hưởng hợp đồng trừu tượng `matches` từ `NumberRule`**; mỗi hằng triển khai hợp đồng. Không bắt buộc phải khai báo lại `public abstract boolean matches(int value);` trong `enum`.

Điểm khác biệt khi dùng interface là mã gọi có thể nhận các lớp triển khai khác trong tương lai, không nhất thiết chỉ nhận `SignRule`. Nếu muốn giới hạn đầu vào chính xác ở ba giá trị cố định, nhận trực tiếp kiểu `SignRule` hoặc `ShippingFeeRule` thường rõ ràng hơn.

## 7. Các lỗi dễ gặp và cách xử lý

### 7.1. Quên triển khai ở một hằng

Khi `enum` có phương thức trừu tượng, không được để một hằng thiếu phần thân cần thiết. Trình biên dịch sẽ báo lỗi ngay lúc xây dựng chương trình. Đây là một trong những lợi ích quan trọng của mẫu này: các quy tắc cần thiết phải được định nghĩa đầy đủ.

### 7.2. Ghi đè sai chữ ký hoặc mức truy cập

```java
// Ví dụ sai, chỉ để phân tích:
// enum BadRule {
//     A {
//         @Override
//         protected int apply(long value) { // lỗi: giảm quyền từ public
//             return 1;
//         }
//     };
//
//     public abstract int apply(long value);
// }
```

Với phương thức `public abstract`, phần triển khai phải là `public`. Luôn ghi `@Override` để phát hiện trường hợp gõ sai tên hoặc thay đổi kiểu tham số.

### 7.3. Đặt trạng thái biến đổi vào hằng

Mỗi hằng `enum` là một đối tượng được dùng chung. Chẳng hạn, nếu `EXPRESS` có trường `lastOrderId` rồi cập nhật trường này cho từng yêu cầu, các luồng xử lý có thể ghi đè dữ liệu của nhau. Cách thiết kế phù hợp hơn là truyền dữ liệu của yêu cầu vào phương thức và trả về kết quả.

```java
// Hành vi không giữ dữ liệu của đơn hàng giữa các lần gọi:
long fee1 = ShippingFeeRule.EXPRESS.feeFor(120000L);
long fee2 = ShippingFeeRule.EXPRESS.feeFor(780000L);
```

Nếu cần cấu hình thường xuyên thay đổi theo cửa hàng, người dùng, thời điểm, cơ sở dữ liệu hoặc hệ thống bên ngoài, hãy cân nhắc đối tượng dịch vụ/strategy có dependency được truyền vào. Một bộ `enum` cố định sẽ không tự mở rộng để nhận thêm các chiến lược động ở thời gian chạy.

### 7.4. Nhầm tên hằng với định danh nghiệp vụ lâu dài

`name()` trả về tên hằng trong mã nguồn, ví dụ `STANDARD`. Nếu tên này được đưa trực tiếp vào cơ sở dữ liệu, API công khai hoặc thông điệp tích hợp, việc đổi tên hằng về sau có thể làm hỏng dữ liệu đã lưu và bên sử dụng API. Khi cần định danh ổn định, nên khai báo một mã nghiệp vụ riêng, bất biến:

```java
public enum PaymentChannel {
    CARD("card") {
        @Override
        public boolean requiresManualConfirmation() {
            return false;
        }
    },
    BANK_TRANSFER("bank_transfer") {
        @Override
        public boolean requiresManualConfirmation() {
            return true;
        }
    };

    private final String code;

    PaymentChannel(String code) {
        this.code = code;
    }

    public String code() {
        return code;
    }

    public abstract boolean requiresManualConfirmation();
}
```

Ở ví dụ này, `code()` dùng chung và đọc trường `final`, trong khi `requiresManualConfirmation()` được mỗi hằng triển khai. Khi ánh xạ mã từ nguồn không tin cậy, cần xử lý giá trị không biết tới một cách rõ ràng; không giả định mọi chuỗi đều hợp lệ với `valueOf()`.

## 8. Khi nào nên áp dụng?

| Nên cân nhắc phương thức trừu tượng của `enum` khi... | Cân nhắc cách khác khi... |
| --- | --- |
| Có tập lựa chọn nhỏ, hữu hạn và tương đối ổn định. | Các chiến lược có thể được cài thêm động hoặc theo plugin. |
| Mỗi giá trị có hành vi riêng, cùng một hợp đồng. | Chỉ có tên/mã/giá trị cấu hình; không có hành vi thực sự khác nhau. |
| Muốn trình biên dịch bắt buộc mọi hằng triển khai hành vi khi thêm hằng mới. | Quy tắc thay đổi thường xuyên theo dữ liệu, người dùng hoặc cấu hình bên ngoài. |
| Muốn đưa logic gần với giá trị và tránh phân nhánh lặp lại ở nhiều nơi. | Logic quá lớn, có nhiều dependency và cần các lớp dịch vụ riêng để bảo trì. |

Khi thiết kế, thường nên ưu tiên:

1. Đặt tên phương thức theo **hành vi nghiệp vụ** (`feeFor`, `matches`, `calculate`), tránh các tên chung chung như `execute` nếu không nói rõ ý nghĩa.
2. Giữ phần triển khai của từng hằng ngắn và dễ kiểm tra; đưa phần kiểm tra chung lên phương thức thông thường trong `enum`.
3. Ưu tiên dữ liệu bất biến; truyền dữ liệu thay đổi theo từng lần gọi bằng tham số.
4. Dùng kiểu trả về rõ ràng và quy ước đơn vị (ví dụ số tiền theo đồng) để tránh lỗi tích hợp.
5. Chọn interface nếu cần một hợp đồng dùng chung giữa `enum` và các đối tượng khác; dùng trực tiếp kiểu `enum` nếu tập giá trị cố định là một phần hợp đồng.

## 9. Tự luyện tập

### Bài 1: Dự đoán kết quả

```java
enum Direction {
    LEFT {
        @Override
        int move(int position) {
            return position - 1;
        }
    },
    RIGHT {
        @Override
        int move(int position) {
            return position + 1;
        }
    };

    abstract int move(int position);
}

Direction selected = Direction.RIGHT;
System.out.println(selected.move(8));
System.out.println(Direction.LEFT.move(8));
```

**Đáp án:** Hai dòng lần lượt in `9` và `7`. Mỗi lời gọi dùng triển khai `move` của hằng tương ứng.

### Bài 2: Xác định lỗi biên dịch

```java
// enum StatusAction {
//     START {
//         @Override
//         public String message() {
//             return "Bat dau";
//         }
//     },
//     STOP;
//
//     public abstract String message();
// }
```

**Đáp án:** `STOP` chưa triển khai `message()`. Để khắc phục, thêm phần thân cho `STOP` và cung cấp phương thức `public String message()`. Nếu không muốn mọi hằng bắt buộc triển khai, hãy cân nhắc đổi sang phương thức cụ thể có giá trị mặc định.

### Bài 3: Chọn cách thiết kế

Một ứng dụng có ba mức cố định `LOW`, `MEDIUM`, `HIGH`. Mỗi mức trả về một hệ số không đổi và không có logic riêng. Có nhất thiết phải tạo phương thức trừu tượng cho từng hằng không?

**Đáp án:** Không. Trường `private final int weight` được khởi tạo qua constructor `enum` cùng một phương thức getter là đủ. Phương thức trừu tượng hữu ích hơn khi mỗi hằng có **cách xử lý thực sự khác nhau**, không đơn thuần trả về một dữ liệu cấu hình.

## 10. Ghi nhớ và tài liệu tham khảo

Phương thức trừu tượng trong `enum` giúp định nghĩa **một hợp đồng hành vi chung** và yêu cầu **mọi hằng cung cấp cách thực hiện cụ thể**. Java chọn phần triển khai theo hằng ở thời gian chạy. Đây là cơ chế đa hình có giá trị lâu dài, bắt đầu từ Java 5 và vẫn được sử dụng trong những ứng dụng Java hiện đại có tập phương án cố định.

Tài liệu để đối chiếu quy tắc ngôn ngữ:

- [Java Language Specification, §8.9 — Enum Classes](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.9): khai báo `enum`, hằng, phương thức và phần thân riêng của hằng.
- [Java Language Specification, §8.9.1 — Enum Constants](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.9.1): phần thân của hằng `enum`.
- [Java Language Specification, §8.4.8 — Inheritance, Overriding, and Hiding](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.8): quy tắc ghi đè phương thức.
