# Thân lớp riêng của từng hằng `enum` trong Java

Trong Java, mỗi hằng của một `enum` không chỉ là một tên đại diện cho giá trị cố định: nó còn là **một đối tượng**. Một hằng có thể khai báo **thân lớp riêng** (*constant-specific class body*) để định nghĩa hoặc ghi đè hành vi chỉ áp dụng cho hằng đó. Cơ chế này đặc biệt hữu ích khi một tập lựa chọn hữu hạn có cùng giao diện thao tác nhưng mỗi lựa chọn thực hiện thao tác theo cách khác nhau.

Đây là kiến thức thuộc chủ đề **Enum** trong module `JAVA_VERSION_JAVA5`. Enum được đưa vào Java từ phiên bản 5, và việc gắn hành vi cho từng hằng vẫn là kỹ thuật thực tiễn trong Java hiện đại, nhất là khi mô hình hóa quy tắc nghiệp vụ, phép toán, chính sách tính phí hoặc trạng thái có hành vi xác định. Bài tập trung vào cách dùng vẫn còn phù hợp hiện nay.

## 1. Thân lớp riêng của hằng enum là gì?

Một `enum` thông thường có thể khai báo các hằng đơn giản:

```java
enum Priority {
    LOW, MEDIUM, HIGH
}
```

Khi cần hành vi riêng, đặt một cặp dấu ngoặc nhọn `{ ... }` ngay sau tên hằng:

```java
enum Operation {
    ADD {
        @Override
        public int apply(int left, int right) {
            return left + right;
        }
    },
    SUBTRACT {
        @Override
        public int apply(int left, int right) {
            return left - right;
        }
    };

    public abstract int apply(int left, int right);
}
```

Sử dụng:

```java
System.out.println(Operation.ADD.apply(6, 2));      // 8
System.out.println(Operation.SUBTRACT.apply(6, 2)); // 4
```

`apply(int, int)` là một **phương thức thực thể trừu tượng** được khai báo ở enum. Cả `ADD` và `SUBTRACT` đều phải cung cấp cách thực hiện của riêng mình. Java chọn cách thực hiện tương ứng với đối tượng hằng khi gọi phương thức; đây là cơ chế **đa hình** (*polymorphism*).

Về ngữ nghĩa ngôn ngữ, mỗi hằng có thân lớp riêng tạo ra một **lớp con vô danh** của kiểu enum bao ngoài. Vì thế, `ADD` và `SUBTRACT` đều có kiểu sử dụng là `Operation`, nhưng có thể thực thi các phiên bản `apply` khác nhau. Lập trình viên không cần và cũng không thể tự tạo thêm đối tượng bằng `new Operation(...)`.

### Cấu trúc cần nhớ

```java
enum Example {
    FIRST {
        @Override
        void execute() {
            System.out.println("FIRST");
        }
    },
    SECOND {
        @Override
        void execute() {
            System.out.println("SECOND");
        }
    };

    abstract void execute();
}
```

- Thân lớp riêng nằm **sau tên từng hằng**, trước dấu phẩy phân cách hằng.
- Khi sau danh sách hằng còn có phương thức, trường dữ liệu hoặc constructor, cần dấu `;` kết thúc danh sách hằng.
- Phương thức được ghi đè phải là phương thức thực thể có thể override; không thể override `static`, `private` hoặc `final`.
- Nên dùng `@Override` để trình biên dịch kiểm tra chữ ký phương thức và tránh lỗi gõ nhầm.
- Thân lớp của hằng có thể dùng các trường và phương thức hợp lệ của enum theo quy tắc truy cập Java thông thường.

## 2. Hai cách tổ chức hành vi: bắt buộc và tùy chọn

Có hai cách phổ biến để dùng constant-specific class body.

### 2.1. Khai báo phương thức `abstract`: tất cả hằng phải triển khai

Ví dụ `Operation` ở trên dùng:

```java
public abstract int apply(int left, int right);
```

Vì `apply` không có cài đặt mặc định, mọi hằng phải cung cấp cách thực hiện thông qua thân lớp riêng. Nếu thêm `MULTIPLY` nhưng quên triển khai `apply`, trình biên dịch sẽ báo lỗi. Đây là một ràng buộc hữu ích: khi mở rộng tập hằng, người sửa code buộc phải xét hành vi của hằng mới.

### 2.2. Cài đặt mặc định: chỉ một số hằng cần ghi đè

```java
enum MessageStyle {
    PLAIN,
    PREFIXED {
        @Override
        public String render(String message) {
            return "[APP] " + message;
        }
    };

    public String render(String message) {
        return message;
    }
}
```

```java
System.out.println(MessageStyle.PLAIN.render("Ready"));    // Ready
System.out.println(MessageStyle.PREFIXED.render("Ready")); // [APP] Ready
```

`PLAIN` dùng cách thực hiện chung trong enum; `PREFIXED` ghi đè để thêm tiền tố. Phương thức có cài đặt mặc định phù hợp khi **phần lớn hằng thật sự có cùng hành vi**, tránh khai báo nhiều thân lớp chỉ để lặp lại mã. Không nên chọn cài đặt mặc định tùy tiện nếu mỗi hằng bắt buộc phải có quy tắc riêng.

| Tiêu chí | Phương thức `abstract` | Phương thức có cài đặt mặc định |
| --- | --- | --- |
| Hằng có cần thân lớp riêng không? | Có, để triển khai phương thức trừu tượng | Chỉ những hằng cần hành vi khác biệt |
| Khi thêm hằng mới | Phải triển khai hành vi | Có thể kế thừa hành vi chung |
| Phù hợp | Mỗi lựa chọn cần quy tắc riêng | Có quy tắc chung và vài ngoại lệ |
| Rủi ro cần lưu ý | Dễ lặp mã nếu nhiều hằng giống nhau | Dễ quên override khi hằng mới thực ra cần xử lý riêng |

## 3. Ví dụ thực tế: mỗi phương thức giao hàng có cách tính phí riêng

Giả sử ứng dụng có hai lựa chọn giao hàng: tiêu chuẩn và nhanh. Cả hai đều nhận trọng lượng kiện hàng, nhưng công thức tính phí khác nhau. Ta cần một API thống nhất, đồng thời kiểm tra đầu vào một lần để mọi lựa chọn tuân theo cùng quy tắc.

Ví dụ sau dùng cú pháp Java có từ Java 5 và vẫn chạy được trên Java hiện đại:

```java
public class ShippingDemo {
    enum ShippingMode {
        STANDARD("Tiêu chuẩn") {
            @Override
            protected long calculateValidFee(int weightKg) {
                return 20000L + 5000L * weightKg;
            }
        },
        EXPRESS("Giao nhanh") {
            @Override
            protected long calculateValidFee(int weightKg) {
                return 50000L + 12000L * weightKg;
            }
        };

        private final String displayName;

        ShippingMode(String displayName) {
            this.displayName = displayName;
        }

        public String displayName() {
            return displayName;
        }

        public final long shippingFee(int weightKg) {
            if (weightKg <= 0) {
                throw new IllegalArgumentException(
                    "Trọng lượng phải lớn hơn 0 kg"
                );
            }
            return calculateValidFee(weightKg);
        }

        protected abstract long calculateValidFee(int weightKg);
    }

    public static void main(String[] args) {
        int weightKg = 2;

        for (ShippingMode mode : ShippingMode.values()) {
            System.out.println(mode.displayName()
                + ": " + mode.shippingFee(weightKg) + " VND");
        }

        ShippingMode selectedMode = ShippingMode.EXPRESS;
        System.out.println(selectedMode.shippingFee(2));
    }
}
```

Kết quả:

```text
Tiêu chuẩn: 30000 VND
Giao nhanh: 74000 VND
74000
```

Phân tích thiết kế:

1. `STANDARD` và `EXPRESS` mang **dữ liệu chung** là `displayName`, được truyền vào constructor của enum.
2. Mỗi hằng có **hành vi riêng** bằng cách override `calculateValidFee(int)`.
3. `shippingFee(int)` kiểm tra trọng lượng chung và được đánh dấu `final`, để thân lớp riêng không bỏ qua bước kiểm tra này.
4. `calculateValidFee(int)` là `abstract`, khiến mọi hằng phải khai báo công thức tính phí.
5. Biến `selectedMode` có kiểu `ShippingMode`; khi gọi `shippingFee`, phương thức nội bộ được điều phối đến công thức của chính hằng `EXPRESS`.

Trong ứng dụng thực tế, biểu phí có thể phụ thuộc vào địa chỉ, thời điểm hoặc cấu hình bên ngoài. Khi biểu phí thay đổi thường xuyên, nên đưa dữ liệu giá ra cấu hình hoặc dịch vụ chuyên trách; constant-specific class body phù hợp hơn với **những khác biệt thuật toán có tập lựa chọn ổn định**.

## 4. Hiểu rõ kiểu đối tượng và cơ chế gọi phương thức

Một điểm dễ gây ngạc nhiên là khi hằng có thân lớp riêng, lớp thực thi của hằng không giống hoàn toàn lớp `ShippingMode`:

```java
ShippingDemo.ShippingMode mode = ShippingDemo.ShippingMode.EXPRESS;

System.out.println(mode instanceof ShippingDemo.ShippingMode); // true
System.out.println(mode.getDeclaringClass()
    == ShippingDemo.ShippingMode.class);                       // true
System.out.println(mode.getClass()
    == ShippingDemo.ShippingMode.class);                       // false
```

`getClass()` cho biết lớp thực thi cụ thể. Với hằng có thân lớp riêng, đó là lớp con vô danh do trình biên dịch tạo ra. `getDeclaringClass()` trả về kiểu enum khai báo hằng, nên phù hợp nếu cần biết **kiểu enum gốc**.

Các hằng vẫn có đầy đủ đặc tính thông thường của enum:

```java
ShippingDemo.ShippingMode.EXPRESS.name();    // "EXPRESS"
ShippingDemo.ShippingMode.EXPRESS.ordinal(); // 1
ShippingDemo.ShippingMode.values();          // Mảng các hằng theo thứ tự khai báo
ShippingDemo.ShippingMode.valueOf("STANDARD");
```

Khi so sánh các hằng enum, có thể dùng `==` vì mỗi hằng biểu diễn một đối tượng duy nhất của kiểu enum tương ứng:

```java
if (mode == ShippingDemo.ShippingMode.EXPRESS) {
    System.out.println("Đã chọn giao nhanh");
}
```

Không nên dựa vào tên lớp con vô danh hoặc kết quả `ordinal()` để biểu diễn quy tắc nghiệp vụ hay lưu trữ định danh lâu dài: chúng phụ thuộc vào chi tiết triển khai hoặc thứ tự khai báo và dễ thay đổi khi sửa mã. Thân lớp riêng không làm enum trở thành một tập đối tượng có thể khởi tạo tùy ý; tập hằng vẫn do khai báo enum quyết định.

## 5. Những ràng buộc và lỗi thường gặp

### 5.1. Quên triển khai phương thức trừu tượng cho một hằng

Đoạn sau **không biên dịch**:

```java
enum InvalidOperation {
    ADD {
        @Override
        int apply(int x, int y) {
            return x + y;
        }
    },
    MULTIPLY; // Thiếu phần triển khai apply

    abstract int apply(int x, int y);
}
```

Khi enum khai báo phương thức `abstract`, mọi hằng cần triển khai phương thức đó. Cách sửa là thêm thân lớp cho `MULTIPLY` cùng phương thức `apply`, hoặc chuyển sang một cài đặt mặc định nếu điều đó phản ánh đúng nghiệp vụ.

### 5.2. Ghi đè nhầm phương thức hoặc sai phạm vi truy cập

```java
enum ValidAction {
    RUN {
        @Override
        public void execute() {
            System.out.println("Running");
        }
    };

    public abstract void execute();
}
```

Phương thức override phải có chữ ký tương thích và không được hạ mức truy cập: nếu khai báo chung là `public`, phiên bản trong thân lớp hằng cũng phải là `public`. `@Override` giúp phát hiện sai chữ ký ngay lúc biên dịch. Constructor của enum dùng để khởi tạo trường chung; thân lớp riêng **không tự khai báo constructor**, và không thể khởi tạo enum bằng `new` từ bên ngoài.

### 5.3. Dùng trường thay đổi được trong enum

Mỗi hằng enum là một đối tượng được dùng lại trên nhiều nơi trong chương trình. Nếu thêm bộ đếm hoặc dữ liệu trạng thái có thể sửa trực tiếp vào thân lớp hằng, trạng thái đó có thể được chia sẻ giữa nhiều luồng và nhiều yêu cầu:

```java
// Không nên dùng trạng thái này để lưu số yêu cầu riêng cho từng người dùng:
// enum Mode { A { private int requestCount; ... } }
```

Ưu tiên giữ enum **bất biến**: trường dữ liệu `private final`, hành vi không phụ thuộc vào trạng thái có thể thay đổi. Trạng thái của từng request, người dùng hoặc giao dịch nên thuộc về các đối tượng dịch vụ hay request tương ứng. Nếu thật sự phải chia sẻ trạng thái, cần thiết kế đồng bộ và vòng đời rõ ràng.

### 5.4. Gọi phương thức có thể override từ constructor của enum

Tránh gọi phương thức được override bởi thân lớp hằng từ constructor hay trong quá trình khởi tạo trường của enum. Lúc đó phần trạng thái riêng của lớp con có thể chưa được khởi tạo xong; lời gọi đa hình có thể thấy giá trị mặc định chưa mong muốn. Hãy dùng constructor để thiết lập dữ liệu chung, rồi gọi hành vi riêng sau khi hằng đã được khởi tạo hoàn chỉnh.

### 5.5. Lạm dụng thân lớp cho quy tắc quá lớn

Nếu mỗi hằng chứa hàng trăm dòng, nhiều phụ thuộc dịch vụ, truy cập cơ sở dữ liệu hoặc cấu hình thay đổi liên tục, enum trở nên khó bảo trì và kiểm thử riêng. Khi đó nên giữ enum làm **định danh lựa chọn**, đồng thời đưa thuật toán phức tạp vào những lớp triển khai một interface hoặc một dịch vụ chuyên trách.

## 6. Khi nào nên dùng thân lớp riêng, khi nào nên dùng cách khác?

| Bài toán | Lựa chọn phù hợp | Lý do |
| --- | --- | --- |
| Tập phép toán cố định, mỗi phép có cùng chữ ký nhưng tính khác nhau | Enum có phương thức `abstract` và thân lớp riêng | Mọi hằng phải khai báo đúng hành vi |
| Phần lớn hằng xử lý như nhau, chỉ vài hằng là ngoại lệ | Enum có phương thức mặc định và override theo hằng | Giảm lặp mã, thể hiện ngoại lệ rõ |
| Mỗi hằng chỉ mang mã, nhãn, hoặc thông số cố định | Enum với trường `private final` và constructor | Không cần tạo lớp con vô danh cho dữ liệu đơn giản |
| Chỉ ánh xạ vài hằng sang giá trị tại một vị trí sử dụng | `switch` trên enum hoặc bảng ánh xạ | Có thể dễ đọc hơn khi quy tắc rất ngắn |
| Bộ thuật toán mở rộng động, cần inject nhiều phụ thuộc | Interface/Strategy và các lớp triển khai | Tách hành vi phức tạp khỏi tập hằng cố định |

Thân lớp riêng của enum gần với **Strategy pattern cho một tập chiến lược đóng**: tên chiến lược và cách thực hiện đi cùng nhau, còn mã sử dụng chỉ cần gọi một phương thức thống nhất. Với tập biến thể được thêm bởi plugin hoặc phải cấu hình độc lập khi chạy, các lớp Strategy thông thường linh hoạt hơn.

## 7. Bài thực hành: dự đoán và mở rộng hành vi

Đọc đoạn sau rồi dự đoán kết quả:

```java
enum NotificationChannel {
    EMAIL {
        @Override
        String format(String content) {
            return "Email: " + content;
        }
    },
    SMS {
        @Override
        String format(String content) {
            return "SMS: " + content;
        }
    };

    abstract String format(String content);
}

class NotificationDemo {
    public static void main(String[] args) {
        NotificationChannel channel = NotificationChannel.SMS;

        System.out.println(channel.format("Đơn hàng đã được xác nhận"));
        System.out.println(channel.getDeclaringClass()
            == NotificationChannel.class);
    }
}
```

Kết quả:

```text
SMS: Đơn hàng đã được xác nhận
true
```

Giải thích: biến `channel` có kiểu `NotificationChannel`, nhưng tham chiếu tới hằng `SMS`, nên lời gọi `format` chạy phần triển khai của `SMS`. `getDeclaringClass()` vẫn trả về `NotificationChannel.class`.

**Bài mở rộng:** thêm hằng `PUSH` định dạng nội dung thành `"Push: " + content`. Vì `format` là phương thức `abstract`, người viết bắt buộc phải cung cấp phần triển khai trong thân lớp `PUSH`. Sau đó duyệt `NotificationChannel.values()` và gọi `format("Xin chào")` để kiểm tra cả ba hằng. Đây là cách dễ thấy giá trị của việc ràng buộc hành vi tại thời điểm biên dịch.

## 8. Ghi nhớ khi áp dụng trong Java hiện đại

1. Dùng **thân lớp riêng** khi enum có tập hằng xác định và các hằng cần hành vi khác nhau trên cùng một API.
2. Dùng **phương thức `abstract`** để buộc tất cả hằng tự triển khai; dùng phương thức có cài đặt chung nếu thực sự tồn tại hành vi mặc định.
3. Giữ các bước kiểm tra và quy tắc chung trong phương thức của enum; cân nhắc đánh dấu `final` nếu không muốn từng hằng thay đổi chúng.
4. Giữ trạng thái enum bất biến, tránh phụ thuộc vào `getClass()` của lớp con vô danh hoặc `ordinal()` trong logic ứng dụng.
5. Khi thuật toán hoặc phụ thuộc trở nên phức tạp, cân nhắc chuyển sang các lớp Strategy hay dịch vụ riêng để giữ mã dễ phát triển và kiểm thử.

Khả năng gắn hành vi riêng cho mỗi hằng cho thấy enum trong Java là **một kiểu đối tượng có thể tham gia đa hình**, chứ không chỉ là danh sách hằng số. Hiểu cơ chế này giúp mô hình hóa các biến thể nghiệp vụ một cách tường minh, kiểm tra được ở thời điểm biên dịch và vẫn phù hợp khi phát triển ứng dụng Java ngày nay.
