# Chỉ số đối số và tái sử dụng đối số

## 1. Vì sao cần chỉ số đối số?

Các API định dạng của Java như `String.format`, `Formatter.format` và `PrintStream.printf` dùng format specifier để chọn dữ liệu, chuyển đổi kiểu và điều khiển cách hiển thị. Khi một thông báo có nhiều giá trị, ta thường muốn đổi thứ tự hiển thị, dùng lại cùng một giá trị ở nhiều vị trí hoặc tránh phải truyền lặp dữ liệu.

Java Formatter hỗ trợ ba cách tham chiếu đối số:

- **Implicit indexing:** dùng đối số kế tiếp theo thứ tự trong danh sách.
- **Explicit indexing:** chỉ định vị trí bằng `n$`, bắt đầu từ 1.
- **Relative indexing:** dùng cờ `<` để tái sử dụng đối số của format specifier có đối số ngay trước đó.

Ba cách này giúp một template có thể trình bày lại dữ liệu mà không cần tạo danh sách đối số mới. Chúng cũng hữu ích khi định dạng thông báo đa ngôn ngữ, log, báo cáo hoặc chuỗi có cùng giá trị xuất hiện nhiều lần.

## 2. Cấu trúc format specifier

Dạng tổng quát của một format specifier:

```text
%[argument_index$][flags][width][.precision][tT]conversion
```

Các thành phần:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| `%` | Bắt đầu format specifier | `%s` |
| `argument_index$` | Chọn đối số theo vị trí, bắt đầu từ 1 | `%2$s` |
| `flags` | Điều khiển dấu, căn lề, padding hoặc tái sử dụng | `%-10s`, `%<s` |
| `width` | Độ rộng tối thiểu | `%8d` |
| `precision` | Độ chính xác hoặc số ký tự tối đa tùy conversion | `%.2f`, `%.5s` |
| `tT` | Tiền tố cho conversion ngày giờ | `%1$tF` |
| `conversion` | Kiểu chuyển đổi | `s`, `d`, `f`, `x` |

Chỉ số đối số và cờ tái sử dụng quyết định **lấy giá trị nào**. Flags, width, precision và conversion quyết định **hiển thị giá trị đó ra sao**.

Ví dụ:

```java
String message = String.format(
        "User=%2$s, attempts=%1$04d",
        7,
        "linh"
);
System.out.println(message);
// User=linh, attempts=0007
```

Đối số thứ nhất là số lần thử; đối số thứ hai là tên người dùng. Format string đổi thứ tự hiển thị bằng explicit index.

## 3. Implicit indexing: lấy đối số kế tiếp

Nếu format specifier không có chỉ số và không có cờ `<`, Formatter dùng cơ chế implicit indexing. Đối số được lấy lần lượt từ vị trí đầu tiên.

```java
String message = String.format(
        "Name=%s, age=%d, active=%b",
        "An",
        28,
        true
);

System.out.println(message);
// Name=An, age=28, active=true
```

Các conversion có đối số tiêu thụ vị trí implicit kế tiếp:

1. `%s` lấy đối số thứ nhất.
2. `%d` lấy đối số thứ hai.
3. `%b` lấy đối số thứ ba.

Nếu format string có nhiều specifier hơn số đối số, Formatter ném `MissingFormatArgumentException`.

Implicit indexing ngắn gọn và phù hợp khi template dùng mỗi đối số đúng một lần theo thứ tự tự nhiên.

## 4. Explicit indexing: chọn đối số bằng n$

Explicit index có dạng `%n$`, trong đó `n` là vị trí bắt đầu từ 1:

```java
String message = String.format(
        "%2$s (%1$d years)",
        5,
        "Java"
);

System.out.println(message);
// Java (5 years)
```

Trong ví dụ:

- `%2$s` lấy đối số thứ hai.
- `%1$d` lấy đối số thứ nhất.
- Đối số có thể được tham chiếu theo bất kỳ thứ tự nào.
- Một đối số có thể được dùng nhiều lần.

Explicit index hữu ích khi:

- Cùng một giá trị xuất hiện ở nhiều vị trí.
- Template cần đổi thứ tự theo ngôn ngữ.
- Một thông báo có cấu trúc phức tạp.
- Muốn tránh phụ thuộc vào thứ tự tiêu thụ ngầm của các specifier.

Chỉ số là one-based: đối số đầu tiên là `1$`, không phải `0$`.

## 5. Tái sử dụng đối số bằng cờ <

Cờ `<` yêu cầu format specifier hiện tại dùng lại đối số của format specifier có đối số ngay trước đó. Cờ này không ghi một chỉ số mới.

```java
String message = String.format(
        "Name=%s, uppercase=%<S, quoted=[%<s]",
        "Linh"
);

System.out.println(message);
// Name=Linh, uppercase=LINH, quoted=[Linh]
```

Diễn giải:

- `%s` dùng đối số đầu tiên.
- `%<S` dùng lại chính đối số vừa dùng, nhưng conversion `S` chuyển kết quả sang chữ hoa.
- `%<s` tiếp tục dùng lại cùng đối số đó.

Không cần truyền ba lần chuỗi `"Linh"`. Một đối số được tham chiếu nhiều lần.

Cờ `<` đặc biệt hữu ích khi một giá trị cần nhiều cách biểu diễn liên tiếp, chẳng hạn tên thường/tên hoa, số thập phân/số hex hoặc ngày ở nhiều định dạng.

## 6. Explicit index kết hợp với relative indexing

Cờ `<` cũng có thể tái sử dụng đối số được chọn bằng explicit index:

```java
String message = String.format(
        java.util.Locale.US,
        "Amount=%1$,.2f; rounded=%<.0f",
        1234567.89
);

System.out.println(message);
// Amount=1,234,567.89; rounded=1234568
```

Ở đây:

- `%1$,.2f` chọn đối số thứ nhất, định dạng hai chữ số thập phân và dùng dấu phân nhóm.
- `%<.0f` dùng lại đối số của specifier trước, làm tròn về không chữ số thập phân.

Khi đã chọn đối số bằng `n$`, có thể dùng `<` ở specifier kế tiếp để giữ cùng đối số nhưng đổi flags, width, precision hoặc conversion tương thích.

Trong mỗi specifier, hãy chọn explicit index hoặc cờ `<`; không ghi đồng thời cả hai cách chọn đối số trong cùng một specifier.

## 7. Relative indexing dùng đối số của specifier trước, không phải đối số trước trong mảng

Cờ `<` không có nghĩa là lùi một vị trí trong danh sách đối số. Nó dùng lại **đối số mà format specifier có đối số gần nhất trước đó đã tham chiếu**.

```java
String message = String.format(
        "%3$s | %<S | %1$d",
        12,
        "unused",
        "ready"
);

System.out.println(message);
// ready | READY | 12
```

- `%3$s` chọn đối số thứ ba.
- `%<S` dùng lại đối số thứ ba, không phải đối số thứ hai.
- `%1$d` sau đó chọn đối số thứ nhất.

Do đó, relative indexing bám theo tham chiếu gần nhất, không dựa trên vị trí số học của đối số.

Để dễ đọc, nên đặt specifier dùng `<` ngay sau specifier đã chọn đối số mà nó cần tái sử dụng.

## 8. Ba cách đánh chỉ số có thể được trộn, nhưng cần cẩn thận

Formatter cho phép implicit indexing, explicit indexing và relative indexing cùng xuất hiện trong một format string. Tuy nhiên, implicit index có bộ đếm riêng: explicit index và relative index không làm tăng vị trí implicit kế tiếp.

```java
String message = String.format(
        "explicit=%2$s, implicit=%s, repeat=%<s, first=%1$s",
        "A",
        "B"
);

System.out.println(message);
// explicit=B, implicit=A, repeat=A, first=A
```

Cách diễn giải:

1. `%2$s` chọn đối số thứ hai theo explicit index.
2. `%s` vẫn lấy đối số implicit đầu tiên.
3. `%<s` dùng lại đối số của specifier ngay trước, tức đối số implicit đầu tiên.
4. `%1$s` chọn explicit index thứ nhất.

Mặc dù hợp lệ, việc trộn nhiều chế độ làm template khó kiểm tra. Với format string có nhiều đối số, nên ưu tiên dùng explicit index nhất quán để người đọc thấy rõ từng giá trị đến từ đâu.

## 9. Implicit index không bị tăng bởi specifier không nhận đối số

Hai format specifier phổ biến không lấy đối số:

- `%%`: in ký tự phần trăm.
- `%n`: in ký tự xuống dòng phù hợp với nền tảng.

Chúng không tiêu thụ vị trí implicit:

```java
String message = String.format(
        "Progress: %s%% %nNext: %s",
        "75",
        "complete"
);

System.out.print(message);
```

Ở đây:

- `%s` đầu tiên lấy đối số thứ nhất.
- `%%` in dấu phần trăm và không lấy đối số.
- `%n` xuống dòng và không lấy đối số.
- `%s` cuối lấy đối số thứ hai.

Không nhầm số lượng dấu `%` xuất hiện trong format string với số đối số cần truyền. Chỉ các conversion có đối số mới tiêu thụ đối số.

## 10. Tái sử dụng cùng đối số với conversion khác nhau

Một đối số có thể được định dạng theo nhiều conversion tương thích với kiểu của nó:

```java
int number = 255;

String message = String.format(
        "decimal=%1$d, hex=%<x, octal=%<o",
        number
);

System.out.println(message);
// decimal=255, hex=ff, octal=377
```

Cả ba specifier đều dùng cùng đối số:

- `%1$d`: số nguyên thập phân.
- `%<x`: số nguyên hệ 16.
- `%<o`: số nguyên hệ 8.

Một ví dụ khác với ngày giờ:

```java
import java.util.Date;

Date now = new Date();

String message = String.format(
        "date=%1$tF, time=%<tT",
        now
);
```

`%1$tF` và `%<tT` cùng dùng một đối tượng ngày giờ, nhưng tạo hai cách biểu diễn khác nhau.

Không phải conversion nào cũng tương thích với mọi kiểu dữ liệu. Nếu cùng một đối số được tái sử dụng với conversion không hợp lệ, Formatter ném exception thay vì tự chuyển kiểu tùy ý.

## 11. Tái sử dụng không tạo bản sao đối số

Relative indexing chỉ tham chiếu lại cùng giá trị trong danh sách đối số. Nó không clone object và không chụp snapshot trạng thái object.

```java
StringBuilder text = new StringBuilder("start");

String message = String.format(
        "first=%1$s, again=%<s",
        text
);
```

Cả hai specifier tham chiếu cùng object `StringBuilder`. Việc định dạng gọi cách chuyển object thành chuỗi theo conversion `s`; nó không biến object thành hai bản sao độc lập.

Nếu object mutable bị thread khác thay đổi đồng thời trong lúc định dạng, nội dung được hiển thị phụ thuộc trạng thái object và cách `toString()` được cài đặt. Formatter không tự đồng bộ object được truyền vào.

Khi cần log trạng thái nhất quán, hãy tạo snapshot bất biến hoặc lấy dữ liệu dưới cơ chế đồng bộ thích hợp trước khi định dạng.

## 12. Đối số không được chọn không bắt buộc phải dùng

Explicit indexing cho phép bỏ qua một số đối số:

```java
String message = String.format(
        "id=%1$d, owner=%3$s",
        42,
        "not displayed",
        "Mai"
);

System.out.println(message);
// id=42, owner=Mai
```

Đối số thứ hai không được tham chiếu trong format string. Formatter không yêu cầu mọi đối số đều phải được sử dụng.

Điều ngược lại không đúng: nếu một specifier tham chiếu vị trí không tồn tại, sẽ có lỗi thiếu đối số. Ví dụ `%4$s` cần ít nhất bốn đối số.

Việc bỏ qua đối số có thể hữu ích khi dùng chung một danh sách dữ liệu cho nhiều template, nhưng nên tránh truyền nhiều giá trị không liên quan khiến lời gọi khó đọc.

## 13. Thiếu đối số và sai kiểu conversion

Formatter kiểm tra số lượng và kiểu dữ liệu tại runtime.

```java
String.format("%2$s", "only-one");
// MissingFormatArgumentException

String.format("%d", "not-a-number");
// IllegalFormatConversionException
```

Các lỗi thường gặp:

| Exception | Nguyên nhân thường gặp |
|---|---|
| `MissingFormatArgumentException` | Specifier cần đối số nhưng không có đối số tương ứng hoặc không có đối số trước để tái sử dụng |
| `IllegalFormatConversionException` | Kiểu đối số không tương thích với conversion |
| `IllegalFormatFlagsException` | Tổ hợp flags không hợp lệ đối với format specifier |
| `UnknownFormatConversionException` | Conversion không được hỗ trợ |
| `DuplicateFormatFlagsException` | Một flag bị lặp theo cách không hợp lệ |

Đừng bắt `IllegalFormatException` rồi bỏ qua để che lỗi template. Format string thường là hằng hoặc cấu hình; nên kiểm tra template bằng unit test và xử lý lỗi cấu hình ở ranh giới phù hợp.

## 14. Cờ < cần một đối số trước đó để tái sử dụng

Cờ `<` chỉ hợp lệ khi có một format specifier có đối số trước đó để làm nguồn tái sử dụng.

```java
String.format("%<s", "value");
// MissingFormatArgumentException
```

Không có đối số trước để tham chiếu nên Formatter không thể thực hiện yêu cầu.

Một ví dụ khác:

```java
String.format("%% %<s", "value");
```

`%%` chỉ in dấu phần trăm, không chọn đối số. Vì vậy, nó không thiết lập một đối số để `%<s` dùng lại; specifier relative không có nguồn hợp lệ.

Quy tắc dễ nhớ: đặt `<` sau một specifier thực sự đã chọn đối số. Không dùng nó sau `%%` hoặc `%n` để mong tái sử dụng một đối số.

## 15. Nên chọn explicit index hoặc cờ < cho mỗi specifier

Explicit index chọn đối số bằng vị trí; cờ `<` chọn lại đối số của specifier có đối số trước đó. Để template dễ đọc và tránh cấu trúc tham chiếu khó hiểu, hãy chọn một cách cho mỗi specifier.

Hai cách viết hợp lệ:

```java
String byIndex = String.format("%1$s", "value");
String byReuse = String.format("%s %<s", "value");
```

Cách đầu chọn explicit index. Cách sau chọn đối số implicit đầu tiên rồi tái sử dụng bằng `<`.

## 16. Argument index là một phần của template, không phải index của mảng Java

Đối số được đánh số theo vị trí trong danh sách varargs mà lời gọi Formatter nhận được. Chỉ số trong format string bắt đầu từ 1; index của mảng Java bắt đầu từ 0.

```java
Object[] arguments = {
        "Mai",
        31,
        true
};

String message = String.format(
        "name=%1$s age=%2$d active=%3$b",
        arguments
);
```

Mapping:

| Format index | Java array index | Giá trị |
|---:|---:|---|
| `1$` | `0` | `"Mai"` |
| `2$` | `1` | `31` |
| `3$` | `2` | `true` |

Đây là điểm dễ nhầm khi format string được tạo từ metadata hoặc danh sách trường. Nếu chuyển index từ code sang format template, nhớ đổi từ zero-based sang one-based.

## 17. Varargs và trường hợp truyền một mảng như một đối số

Các API như `String.format(String, Object...)` nhận đối số dạng varargs. Nếu truyền một mảng `Object[]`, compiler có thể dùng chính mảng đó làm danh sách varargs, nghĩa là các phần tử của mảng trở thành các đối số riêng.

```java
Object[] values = { "A", "B" };

String message = String.format("%1$s-%2$s", values);
// A-B
```

Nếu muốn truyền chính mảng như **một đối tượng duy nhất**, ép kiểu mảng thành `Object`:

```java
Object[] values = { "A", "B" };

String message = String.format("%1$s", (Object) values);
```

Conversion `%s` sẽ gọi biểu diễn chuỗi của array object, không tự in các phần tử đẹp như danh sách. Nếu muốn nội dung dễ đọc, dùng `Arrays.toString(values)` hoặc tạo chuỗi trước khi gọi Formatter.

Khi viết API wrapper nhận `Object... args`, cần giữ rõ ý nghĩa: caller đang truyền danh sách đối số hay một array như một giá trị.

## 18. String.format, Formatter.format và printf dùng cùng quy tắc

Các API định dạng phổ biến dùng cùng cú pháp argument index và relative reuse:

```java
String text = String.format(
        "value=%1$d, hex=%<x",
        255
);

java.util.Formatter formatter = new java.util.Formatter();
try {
    formatter.format("value=%1$d, hex=%<x", 255);
    String buffered = formatter.toString();
} finally {
    formatter.close();
}

System.out.printf(
        "value=%1$d, hex=%<x%n",
        255
);
```

Khác biệt chủ yếu nằm ở đích output:

- `String.format`: trả về String.
- `Formatter.format`: ghi vào Appendable/đích mà Formatter quản lý.
- `PrintStream.printf`: ghi trực tiếp ra PrintStream như `System.out`.

Không phải học lại cú pháp argument index cho từng API. Tuy nhiên, cần quản lý lifecycle của Formatter nếu nó giữ resource như stream hoặc writer; không đóng một Formatter đang bọc output mà code khác còn cần dùng.

## 19. Dùng explicit index cho thông báo đa ngôn ngữ

Khi template được dịch, thứ tự từ trong câu có thể đổi. Explicit index cho phép giữ mapping dữ liệu ổn định trong khi đổi vị trí hiển thị.

```java
Object[] args = { "Lan", 3, "reports" };

String english = String.format(
        "%1$s has %2$d new %3$s",
        args
);

String alternateOrder = String.format(
        "%3$s: %2$d new items for %1$s",
        args
);
```

Cả hai template đều tham chiếu cùng ba đối số, nhưng thứ tự câu khác nhau.

Với ứng dụng quốc tế hóa thực tế, cân nhắc dùng `ResourceBundle` để quản lý template theo locale và `String.format(Locale, ...)` khi cần kiểm soát locale của conversion. Explicit index giúp template dịch linh hoạt, nhưng không thay thế quy trình dịch và kiểm thử từng locale.

## 20. Locale không làm thay đổi cách chọn đối số

Locale ảnh hưởng cách biểu diễn một số giá trị, chẳng hạn dấu thập phân, dấu phân nhóm hoặc tên tháng. Nó không làm thay đổi quy tắc argument index.

```java
import java.util.Locale;

double amount = 12345.67;

String us = String.format(
        Locale.US,
        "amount=%1$,.2f, again=%<.2f",
        amount
);

String germany = String.format(
        Locale.GERMANY,
        "amount=%1$,.2f, again=%<.2f",
        amount
);
```

Cả hai format string đều chọn cùng đối số thứ nhất và tái sử dụng nó ở specifier thứ hai. Dấu phân nhóm và dấu thập phân có thể khác theo locale.

Nếu kết quả được dùng cho giao thức máy-máy, file có định dạng cố định hoặc dữ liệu cần parse ổn định, hãy chọn locale rõ ràng thay vì phụ thuộc locale mặc định của môi trường.

## 21. Tái sử dụng đối số không đồng nghĩa tái sử dụng kết quả đã định dạng

Mỗi format specifier vẫn thực hiện conversion riêng. Cờ `<` tái sử dụng **đối số đầu vào**, không lưu kết quả conversion trước để copy nguyên văn.

```java
String message = String.format(
        "raw=%1$s, upper=%<S, clipped=%<.3s",
        "Java"
);

System.out.println(message);
// raw=Java, upper=JAVA, clipped=Jav
```

Ba conversion cùng đọc một đối số nhưng tạo ba biểu diễn khác nhau. Width, precision, flags và conversion của mỗi specifier được áp dụng độc lập.

Điều này giúp tái sử dụng dữ liệu mà vẫn tạo nhiều cách hiển thị. Nếu cần một phép biến đổi nghiệp vụ chỉ tính một lần, hãy tính kết quả trong code rồi truyền giá trị đã tính vào Formatter.

## 22. Thiết kế format string dễ bảo trì

Một số quy tắc giúp template rõ ràng:

- Dùng implicit indexing cho chuỗi ngắn, đơn giản và mỗi đối số chỉ dùng một lần theo thứ tự.
- Dùng explicit indexing cho template có đổi thứ tự, đối số được dùng nhiều lần hoặc cần hỗ trợ dịch.
- Dùng `<` khi specifier mới ngay sau cần tái sử dụng đối số vừa tham chiếu.
- Tránh trộn ba chế độ trong template dài nếu không có lý do.
- Chọn conversion tương thích với kiểu thực tế.
- Đặt format string thành hằng hoặc template được kiểm thử, không ghép tùy tiện từ dữ liệu người dùng.
- Kiểm thử trường hợp thiếu đối số, sai kiểu và các locale cần hỗ trợ.
- Khi template được lưu ngoài code, xác thực nó trước khi dùng trong luồng xử lý quan trọng.

Một template có thể hợp lệ về cú pháp nhưng sai ý nghĩa, ví dụ dùng nhầm `%2$s` cho trường tên và `%1$s` cho trường trạng thái. Unit test nên kiểm tra cả output mong muốn, không chỉ việc không ném exception.

## 23. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Dùng `0$` cho đối số đầu tiên | Index không hợp lệ | Dùng `1$` |
| Nghĩ `<` lùi một vị trí trong mảng | Tái sử dụng nhầm giá trị | Nó dùng lại đối số của specifier có đối số trước đó |
| Dùng `<` ở đầu format string | Không có đối số trước để tham chiếu | Chọn đối số trước bằng implicit hoặc explicit index |
| Dùng `<` sau `%%` hoặc `%n` | Specifier trước không chọn đối số | Đặt relative specifier sau specifier có đối số |
| Dùng explicit index và `<` cùng một specifier | Cấu trúc tham chiếu khó hiểu, dễ lệch ý định | Chọn một cách tham chiếu |
| Nghĩ explicit index làm tăng implicit cursor | Các specifier implicit lấy nhầm vị trí | Nhớ implicit indexing có bộ đếm riêng |
| Quên %% không nhận đối số | Lệch mapping đối số | Chỉ conversion có đối số mới tiêu thụ argument |
| Nhầm format index với array index | Lấy sai phần tử | Format index bắt đầu từ 1, array index từ 0 |
| Truyền Object[] mà muốn xem nó là một đối số | Mảng bị trải thành danh sách varargs | Ép kiểu `(Object) array` |
| Tái sử dụng đối số với conversion không tương thích | IllegalFormatConversionException | Chọn conversion đúng kiểu |
| Nghĩ `<` tái sử dụng chuỗi kết quả cũ | Hiểu sai semantics | Mỗi specifier chạy conversion riêng trên cùng đối số |
| Dùng locale mặc định cho output cố định | Output khác giữa môi trường | Truyền Locale rõ ràng |
| Cho dữ liệu người dùng điều khiển format string | Exception hoặc định dạng ngoài ý muốn | Giữ template được kiểm soát và xác thực |

## 24. Bài thực hành

**Bối cảnh:** Một hệ thống tạo thông báo báo cáo, log và thông báo cho người dùng bằng cùng một danh sách dữ liệu. Cần sắp xếp lại trường và tái sử dụng giá trị mà không nhân bản danh sách đối số.

### Bài A — Implicit và explicit index

1. Tạo template dùng `%s`, `%d`, `%b`.
2. Chuyển template sang explicit index.
3. Đổi thứ tự hiển thị nhưng giữ nguyên danh sách đối số.
4. Bỏ qua một đối số không cần hiển thị.
5. Giải thích vì sao chỉ số bắt đầu từ 1.

### Bài B — Relative reuse

1. Định dạng một chuỗi bằng `%s`.
2. Dùng `%<S` để hiển thị lại chữ hoa.
3. Dùng `%<.3s` để cắt ngắn cùng đối số.
4. Tái sử dụng một số nguyên theo decimal/hex/octal.
5. Thử đặt `%<s` ở đầu template và giải thích exception.

### Bài C — Trộn ba chế độ indexing

1. Tạo template có explicit index, implicit index và relative index.
2. Dự đoán đối số mà mỗi specifier sử dụng.
3. Chạy format và đối chiếu kết quả.
4. Thay đổi thứ tự specifier và dự đoán lại implicit cursor.
5. Viết lại template bằng explicit index nhất quán để dễ bảo trì.

### Bài D — Đối số mảng và varargs

1. Tạo `Object[]` gồm tên, tuổi và trạng thái.
2. Truyền mảng trực tiếp vào `String.format`.
3. Dùng `%1$s`, `%2$d`, `%3$b` để truy cập từng phần tử.
4. Ép kiểu mảng thành `Object` để truyền cả array như một đối số.
5. So sánh hai cách gọi và giải thích varargs.

### Bài E — Template đa ngôn ngữ

1. Tạo một mảng đối số cho thông báo người dùng.
2. Viết hai format string có thứ tự trường khác nhau bằng explicit index.
3. Dùng Locale.US và Locale.GERMANY cho một giá trị số.
4. Kiểm thử output chính xác ở từng locale.
5. Tạo test cho MissingFormatArgumentException và IllegalFormatConversionException.

**Tiêu chí hoàn thành:** giải thích đúng ba chế độ indexing, dự đoán chính xác đối số được chọn, sử dụng `<` đúng vị trí, hiểu tương tác với varargs/array và xây dựng template có thể kiểm thử.

## 25. Ghi nhớ trọng tâm

- Format specifier có dạng `%[argument_index$][flags][width][.precision][tT]conversion`.
- Explicit index dùng `n$`, bắt đầu từ 1; đối số đầu tiên là `1$`.
- Implicit indexing lấy đối số kế tiếp; bộ đếm implicit riêng không bị explicit index hoặc relative index làm tăng.
- Cờ `<` tái sử dụng đối số của format specifier có đối số ngay trước đó; nó không lùi một vị trí trong mảng.
- Một đối số có thể được tham chiếu nhiều lần với conversion, width hoặc precision khác nhau.
- `%%` và `%n` không tiêu thụ đối số.
- Nên chọn explicit index hoặc `<` cho mỗi specifier; `<` cần một specifier có đối số trước đó.
- Formatter so sánh vị trí đối số theo danh sách varargs; format index one-based khác array index zero-based.
- Khi truyền `Object[]` vào varargs, mảng thường được dùng làm danh sách đối số; ép `(Object) array` nếu muốn truyền chính mảng như một giá trị.
- Relative reuse không clone object và không lưu kết quả conversion trước; mỗi specifier định dạng lại cùng đối số.
- Dùng explicit index nhất quán cho template phức tạp hoặc đa ngôn ngữ; dùng implicit indexing cho trường hợp đơn giản.
- Chọn Locale rõ ràng khi output cần ổn định giữa các môi trường và kiểm thử template để phát hiện lỗi runtime.

### Tài liệu tham khảo chuẩn

- [Java SE API — Formatter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Formatter.html)
- [Java SE API — String.format](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html#format(java.lang.String,java.lang.Object...))
- [Java SE API — PrintStream.printf](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/PrintStream.html#printf(java.lang.String,java.lang.Object...))
- [Java SE API — IllegalFormatException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/IllegalFormatException.html)
- [Java SE API — Locale](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Locale.html)
